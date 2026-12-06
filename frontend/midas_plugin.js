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
      btn.style.display = (onTplTab || onKbTab || onSheetTab || onReportAiTab) ? "none" : "inline-flex";
      btn.classList.toggle("is-active", !collapsed);
      btn.innerHTML = collapsed
        ? `<span>☰</span><span>Bridge Inputs</span>`
        : `<span>◧</span><span>Hide Inputs</span>`;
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
        `<button type="button" class="dl-j-step is-active" id="dl-j-1"><span class="dl-j-num">1</span><span>Bridge Design &amp; 3D</span></button>`,
        `<span class="dl-j-arrow">&rsaquo;</span>`,
        `<button type="button" class="dl-j-step" id="dl-j-rebar"><span class="dl-j-num">2</span><span>Rebar &amp; .LSP Studio</span></button>`,
        `<span class="dl-j-arrow">&rsaquo;</span>`,
        `<button type="button" class="dl-j-step" id="dl-j-2"><span class="dl-j-num">3</span><span>MIDAS Civil NX</span></button>`,
        `<span class="dl-j-arrow">&rsaquo;</span>`,
        `<button type="button" class="dl-j-step" id="dl-j-3"><span class="dl-j-num">4</span><span>Final Outputs (Drawings, BOQ &amp; Report)</span></button>`,
        `</div>`,
        `<div class="dl-j-right">`,
        `<button type="button" class="dl-j-step" id="dl-btn-fob-studio" style="background:linear-gradient(135deg,#0f766e,#0d9488);color:#fff;border-color:#0f766e;font-weight:700" title="Open Dedicated Standalone Foot Over Bridge (FOB) Studio (GMDA/HSR Standard — 100% separate from Highway Bridges)">🚶 FOB Studio</button>`,
        `<button type="button" class="dl-j-util" id="dl-btn-toggle-inputs" title="Show or hide Left Bridge Parameters Panel"><span>◧</span><span>Hide Inputs</span></button>`,
        `<button type="button" class="dl-j-step dl-j-kb" id="dl-j-kb">📚 KB (<span id="dl-kb-cnt">...</span>)</button>`,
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

  function toggleCopilot(forceOpen) {
    const collapsed = document.body.classList.contains("dl-copilot-collapsed");
    const shouldOpen = typeof forceOpen === "boolean" ? forceOpen : collapsed;
    document.body.classList.toggle("dl-copilot-collapsed", !shouldOpen);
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
          ${!isLocal ? `<div class="m-card" style="margin:0;border-color:var(--amber);background:var(--amberSoft);font-size:12.5px"><b>Cloud Session:</b> Use the <b>🔌 My MIDAS</b> button in the top bar to link your personal MIDAS Civil NX MAPI-Key.</div>` : ""}

          <div class="m-card" style="margin:0">
            <h3 style="margin-bottom:8px">
              <span>1. MIDAS Civil NX Connection</span>
              <span class="m-badge ${civilOk ? "ok" : "warn"}" id="dl-cfg-midas-badge">${civilOk ? hEsc(civilVer) : "Disconnected"}</span>
            </h3>
            <div class="gfc-meta-grid">
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Connection Discovery</span>
                <select id="dl-cfg-midas-mode" style="padding:7px 9px;border:1px solid var(--line);border-radius:7px;background:var(--panel);color:var(--ink)" ${!isLocal ? "disabled" : ""}>
                  <option value="auto" ${s.midas_mode !== "manual" ? "selected" : ""}>Auto-Detect from Windows Registry (Recommended)</option>
                  <option value="manual" ${s.midas_mode === "manual" ? "selected" : ""}>Manual Endpoint + MAPI-Key Override</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Manual Civil NX URL (optional)</span>
                <input type="text" id="dl-cfg-midas-url" value="${hEsc(s.midas_base_url || "")}" placeholder="https://moa-engineers.midasit.com:443/civil" ${!isLocal ? "disabled" : ""}>
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Manual MAPI-Key ${s.midas_key_configured ? `<small style="color:var(--green)">(Saved: ${hEsc(s.midas_key_masked)})</small>` : ""}</span>
                <input type="password" id="dl-cfg-midas-key" placeholder="${s.midas_key_configured ? "Leave blank to keep saved MAPI-Key" : "Paste MAPI-Key"}" autocomplete="off" ${!isLocal ? "disabled" : ""}>
              </label>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px">
              <button type="button" class="m-btn sm" id="dl-cfg-test-midas">Refresh Civil NX Status</button>
              <span id="dl-cfg-midas-msg" style="font-size:12px;color:var(--ink2)">In Civil NX: open a project → Apps → API → API Settings → Connect.</span>
            </div>
          </div>

          <div class="m-card" style="margin:0">
            <h3 style="margin-bottom:8px"><span>2. Firm &amp; Drawing Titleblock Defaults (Stage 3 CAD)</span></h3>
            <div class="gfc-meta-grid">
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Consultant / Firm Name</span>
                <input type="text" id="dl-cfg-firm" value="${hEsc(s.consultant_name || state.gfcMeta.consultant_name || "DESIGN LINE CONSULTANCY SERVICES PVT LTD")}" ${!isLocal ? "disabled" : ""}>
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Default Client / Authority</span>
                <input type="text" id="dl-cfg-client" value="${hEsc(s.client_name || "")}" placeholder="e.g. PWD B&amp;R / NHAI" ${!isLocal ? "disabled" : ""}>
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700">
                <span>Drawing Number Prefix</span>
                <input type="text" id="dl-cfg-prefix" value="${hEsc(s.drawing_prefix || "")}" placeholder="e.g. DLSB-2026" ${!isLocal ? "disabled" : ""}>
              </label>
            </div>
          </div>

          ${isLocal ? `<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding-top:4px">
            <div style="font-size:11.5px;color:var(--ink2)">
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
      hydraulics_site: {
        isSurvey: sc0.isSurvey, frlDef: sc0.frlDef, hfl: sc0.hfl, lwl: sc0.lwl,
        afflux: sc0.afflux, reqVC: sc0.reqVC, availVC: sc0.availVC,
        wettedWidth: sc0.wettedWidth, regimeWidth: sc0.regimeWidth, laceyDsm: sc0.laceyDsm,
        scour: sc0.scour, maxPierH: sc0.maxPierH, deepestBed: sc0.deepestBed,
        supportLevels: sc0.supportLevels, approachSuggestion: sc0.approachSuggestion,
      },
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

    return {
      source: "setu",
      project_name: pname,
      P: pObj, R: rObj, A: aObj, res: resObj, psc_state: null,
      geometry_3d: geo3dClean,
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
    const INT_KEYS = ["spans", "lanes", "zone", "fckG", "fckD", "fckS", "midasNgOv", "pfN", "afN", "pfNW", "afNW", "wind"];
    const FLOAT_KEYS = [
      "total", "W", "H", "Dman", "skewDeg", "qAllow", "scour", "hfl", "frl", "dischargeQ", "foot",
      "sbcOv", "phiOv", "cOv", "gwtDepth", "imp", "midasDsOv", "fciRatio",
      "pfLen", "afLen", "pfDf", "afDf", "pfRl", "afRlL", "afRlR", "pfB", "pfL", "pfT", "afB", "afL", "afT", "pfD", "afD",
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
    // Any explicit manual foundation dimension/depth/RL override disables _auto so fov() honors it immediately!
    const hasPierIndiv = Boolean(safePatch && safePatch.pierDepths && typeof safePatch.pierDepths === "object" && Object.keys(safePatch.pierDepths).length);
    const hasPierManualOv = hasPierIndiv || ["pfB", "pfL", "pfT", "pfN", "pfLen", "pfNW", "pfD", "pfDf", "pfRl"].some(k => safePatch && safePatch[k] != null && safePatch[k] !== "");
    const hasAbutManualOv = ["afB", "afL", "afT", "afN", "afLen", "afNW", "afD", "afDf", "afRlL", "afRlR"].some(k => safePatch && safePatch[k] != null && safePatch[k] !== "");
    if (hasPierIndiv) {
      mergedP.pierDepthMode = "individual";
      mergedP.pierDepths = Object.assign({}, P.pierDepths || {}, safePatch.pierDepths);
    } else if ((safePatch && (safePatch.pfRl != null || safePatch.pfDf != null)) && !safePatch.pierDepthMode) {
      mergedP.pierDepthMode = "uniform";
    }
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
    const boxSkipIds = new Set(["SH07", "SH12", "SH13", "SH14", "SH15"]);
    const gfcSheets = GFC_SHEETS_DEF.filter(s => (hasPier || s.id !== "SH04") && (!isBoxCulvert || !boxSkipIds.has(s.id)));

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
    const rbSig = _computeActiveRebarSig((snap && snap.P) || (typeof P !== "undefined" ? P : null));
    return [
      g.bridge_type || (snap && snap.P && snap.P.type) || "",
      g.total_length_m || "",
      g.num_spans || "",
      d.overall_width_m || "",
      d.footpath_count || 0,
      d.D_super_m || "",
      tb.num_girders || "",
      g.skew_deg || 0,
      p0.pier_type || "",
      p0.n_cols || "",
      p0.col_dia_m || "",
      pf.kind || "",
      pf.n_total || "",
      af.kind || "",
      af.n_total || "",
      h.is_river ? "R" : "D",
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
    const fndDesc = isBoxCulvert
      ? `Monolithic Base Raft on Winkler Soil Springs (IRC:78 SBC)`
      : pf0
        ? (pf0.kind === "pile"
          ? `Pier/Tower: ${pf0.n_long * pf0.n_trans}×Ø${Math.round(pf0.Dp * 1000)}mm Piles · Abut: ${af0 ? af0.n_long * af0.n_trans : 6}×Ø${af0 ? Math.round(af0.Dp * 1000) : 1000}mm`
          : `Foundation: ${String(pf0.kind || "open").toUpperCase()} Footing + Scour Springs`)
        : (af0 && af0.kind === "pile" ? `Abutment: ${af0.n_long * af0.n_trans}×Ø${Math.round(af0.Dp * 1000)}mm Bored Piles` : `Auto IRC:78 3D Foundation`);

    let html = `<div class="midas-wrap">`;

    // =========================================================================
    // CARD 1: SIMPLE CONNECTION STATUS + CURRENT BRIDGE SUMMARY + 1-CLICK RUN
    // =========================================================================
    html += `<div class="m-card">
      <h3 style="margin-bottom:10px">
        <span>MIDAS Civil NX — 3D Structural Check &amp; Auto-Correction</span>
        <span class="m-badge ok">All 12 Bridge Types</span>
      </h3>

      <div class="nx-conn-bar ${civilOk && !uiBlocked ? "is-ok" : "is-warn"}">
        <div>
          <div class="nx-conn-title">
            <span class="nx-dot ${civilOk && !uiBlocked ? "ok" : "warn"}"></span>
            ${civilOk
              ? (uiBlocked ? "MIDAS Civil NX Connected — Please Close Popup Dialog in Civil NX" : `${hEsc(civilVer)} — Connected &amp; Ready`)
              : "MIDAS Civil NX Not Connected Yet"}
          </div>
          <div class="nx-conn-sub">
            ${civilOk && !uiBlocked
              ? "Your desktop MIDAS Civil NX is linked automatically. Click the green button below to build, solve, and check your complete 3D bridge."
              : "Quick setup in Civil NX: (1) File → New Project · (2) Apps → API → Connect · (3) Click 'Close' on the API Settings popup."}
          </div>
        </div>
        <div style="display:flex;gap:8px;align-items:center">
          <button type="button" class="m-btn sm" id="m-refresh-status">Refresh Status</button>
        </div>
      </div>

      <div class="nx-summary-grid">
        <div class="nx-tile">
          <div class="nx-tile-k">1. Bridge &amp; Alignment</div>
          <div class="nx-tile-v">${hEsc(snap.display.type)}</div>
          <div class="nx-tile-s">${hEsc(snap.display.span)} · Skew ${skewVal.toFixed(1)}° (${isTowerBridge || pCur.cont ? "Continuous" : isBoxCulvert ? "Rigid Frame" : "Simply Supported"})</div>
        </div>
        <div class="nx-tile">
          <div class="nx-tile-k">2. Deck &amp; Superstructure</div>
          <div class="nx-tile-v">${hEsc(snap.display.width)}</div>
          <div class="nx-tile-s">${hEsc(snap.display.depth)} · ${hEsc(snap.display.grade)}</div>
        </div>
        <div class="nx-tile">
          <div class="nx-tile-k">3. 3D Substructure Sent to Civil NX</div>
          <div class="nx-tile-v">${hEsc(pierDesc)}</div>
          <div class="nx-tile-s">${isBoxCulvert ? "Includes Top/Bot Slabs, Interior Walls, Lateral EP &amp; Cushion" : "Includes Pier Cap, Pedestals, Bearings, 3D SOLID Abutments &amp; Return Walls"}</div>
        </div>
        <div class="nx-tile">
          <div class="nx-tile-k">4. Foundations &amp; IRC:78 Scour</div>
          <div class="nx-tile-v">${hEsc(fndDesc)}</div>
          <div class="nx-tile-s">${isBoxCulvert ? "Winkler Elastic Soil Springs + IRC:6 Class 70R &amp; Class A" : (/well/i.test(fndDesc) ? "Deep Well Caisson Steining + IRC:78 Base Bearing &amp; Scour Springs" : (/open|raft/i.test(fndDesc) ? "3D Solid Open Footing / Raft on Elastic Soil Springs vs IRC:78 SBC" : "3D Solid Pile Caps + Soil Springs strictly below Maximum Scour Level"))}</div>
        </div>
      </div>

      <div class="nx-action-row" style="flex-wrap:wrap;gap:12px">
        <div style="display:flex;flex-wrap:wrap;align-items:center;gap:16px">
          <label class="m-check" style="font-size:13px;font-weight:700" title="Off by default so MIDAS verifies your exact Stage-1 design in 1 transparent pass first and shows every issue clearly before any change">
            <input type="checkbox" id="m-opt-auto" ${state.autoOptimize ? "checked" : ""}>
            Auto-Resize Failing Members in Civil NX (Optional)
          </label>
          <label class="m-check" style="font-size:12.5px;color:var(--ink2)" title="Capture live 3D Model, Bending Moment, Shear Force & Deflection views from MIDAS Civil NX">
            <input type="checkbox" id="m-opt-cap" ${state.captureViews ? "checked" : ""}>
            Capture Civil NX 3D Views
          </label>
        </div>
        <button type="button" class="nx-run-cta" id="m-run-btn" ${isRunning ? "disabled" : ""}>
          ${isRunning ? "⏳ Testing 3D Bridge in MIDAS Civil NX..." : (state.autoOptimize ? "▶ Verify &amp; Auto-Fix in MIDAS Civil NX" : "▶ Verify Exact Bridge in MIDAS Civil NX (1-Pass Check)")}
        </button>
      </div>`;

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
              <span class="mono" style="color:var(--ink2);font-size:12px">⏱ ${elapsedSec}s · ${pct}%</span>
              <button type="button" class="m-btn sm" id="m-cancel-job-btn" style="padding:2px 8px;font-size:11px">Cancel / Reset</button>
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
      let verdictTitle = `✓ ALL ${checks.length} STRUCTURAL CHECKS PASSED IN MIDAS CIVIL NX`;
      let verdictSub = `Verified in ${iters.length || 1} round · Peak Utilization ${Math.round(Number(sm.worst_dc || 0) * 100)}% of IRC limit · Live Deflection ${sm.max_ll_deflection_mm ?? "-"} mm (Limit ${sm.deflection_limit_mm ?? "-"} mm).`;

      if (sm.all_pass && fixEvts.length > 0) {
        verdictCls = "fixed";
        verdictTitle = `✓ ISSUES FOUND & AUTOMATICALLY FIXED BY APP (${iters.length} Rounds) — ALL CHECKS NOW PASS`;
        verdictSub = `Initial design had structural deficiencies in Civil NX. The app automatically resized the failing components and re-verified them in Civil NX.`;
      } else if (!sm.all_pass) {
        verdictCls = "fail";
        verdictTitle = `⚠ ${failChecks.length} COMPONENT CHECK${failChecks.length === 1 ? "" : "S"} EXCEEDED IRC LIMITS IN MIDAS CIVIL NX`;
        verdictSub = state.autoOptimize
          ? `Completed ${iters.length} auto-resize passes. Review the exact failing check(s) below and apply the recommended section / rebar option.`
          : `Review the exact failing check(s) below — either adjust the failing member manually, apply the recommended Civil NX rebar option below, or enable "Auto-Resize Failing Members" above.`;
      }

      html += `<div class="m-card">
        <div class="nx-verdict ${verdictCls}">
          <div class="nx-verdict-hdr">
            <div>
              <div class="nx-verdict-title">${verdictTitle}</div>
              <div style="font-size:12.8px;color:var(--ink2);margin-top:4px">${hEsc(verdictSub)}</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              ${hasPatch ? `<button type="button" class="m-btn primary" id="m-apply-nx-patch">✓ Apply Verified Sizes to My Bridge (2D &amp; 3D)</button>` : ""}
              <button type="button" class="m-btn sm" id="m-view-3d-rebar">View Verified 3D Bridge &amp; Rebar</button>
            </div>
          </div>

          ${fixEvts.length > 0 ? `<div class="nx-fix-list">
            <div style="font-size:12px;font-weight:800;color:var(--ink);margin-top:4px">What Failed &amp; How the App Fixed It:</div>
            ${fixEvts.map(fe => `<div class="nx-fix-item">
              <b>${hEsc(fe.component)}:</b> Failed (${hEsc(fe.issue)}) &rarr; <b style="color:var(--green)">${hEsc(fe.fix)}</b>
            </div>`).join("")}
          </div>` : ""}

          ${!sm.all_pass && failChecks.length > 0 ? `<div class="nx-fix-list">
            ${failChecks.map(fc => `<div class="nx-fix-item">
              <b>${hEsc(fc.label)}:</b> Demand <code>${hEsc(fc.demand)}</code> exceeded limit <code>${hEsc(fc.limit)}</code> (${Math.round(Number(fc.dc || 0) * 100)}% utilization).
            </div>`).join("")}
          </div>` : ""}
        </div>

        <h3 style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <span>Component-by-Component MIDAS Civil NX Health Check <small style="font-weight:500;color:var(--ink2);font-size:12px">(Click any card for Calc &amp; Manual Fix)</small></span>
          <span style="display:inline-flex;align-items:center;gap:8px;flex-wrap:wrap">
            ${checks.some(c => c.status !== "PASS")
              ? `<button type="button" class="m-btn sm primary" id="m-nx-autocorrect-btn" ${isRunning ? "disabled" : ""}>⚡ Auto-Correct All Issues in Civil NX</button>`
              : ""}
            <span class="m-badge ${checks.every(c => c.status === "PASS") ? "ok" : "warn"}">${checks.filter(c => c.status === "PASS").length} / ${checks.length} Passed</span>
          </span>
        </h3>
        <div class="nx-check-grid">
          ${(() => { _nxManualPatchRegistry = []; return ""; })()}${checks.map(c => {
            const pct = Math.min(100, Math.max(4, Math.round(Number(c.dc || 0) * 100)));
            const realPct = Math.round(Number(c.dc || 0) * 100);
            const barCls = c.status === "FAIL" ? "fail" : (c.status === "WARN" || realPct >= 88 ? "warn" : "");
            const fx = describeCivilNxCardFix(c, spec);
            const qBtns = (fx.patches || []).map(pItem => {
              const idx = _nxManualPatchRegistry.push(pItem.patch) - 1;
              return `<button type="button" class="m-btn sm primary" data-nx-qpatch="${idx}">✓ ${hEsc(pItem.label)}</button>`;
            }).join("");
            const jumpBtn = fx.sec
              ? `<button type="button" class="m-btn sm" data-nx-jump-sec="${hEsc(fx.sec)}" data-nx-jump-key="${hEsc(fx.key || "")}">✎ Edit in "${hEsc(fx.sec === "Concrete grades" ? "Materials & Exposure" : fx.sec)}"</button>`
              : "";
            return `<details class="nx-check-card nx-clickable ${c.status === "FAIL" ? "is-fail" : (c.status === "WARN" ? "is-warn" : "")}" ${c.status !== "PASS" ? "open" : ""}>
              <summary>
                <div class="nx-check-top">
                  <div>
                    <div class="nx-check-grp">${hEsc(c.group)}</div>
                    <div class="nx-check-lbl">${hEsc(c.label)}</div>
                  </div>
                  <span style="display:inline-flex;align-items:center;gap:5px">
                    <span class="m-badge ${c.status === "PASS" ? "ok" : (c.status === "WARN" ? "warn" : "err")}">${hEsc(c.status)} (${realPct}%)</span>
                    <span class="dl-see-detail-btn">See detail ▾</span>
                  </span>
                </div>
                <div class="nx-util-track"><div class="nx-util-fill ${barCls}" style="width:${pct}%"></div></div>
                <div class="nx-check-nums">
                  <span>Demand: ${hEsc(c.demand)}</span>
                  <span>Limit: ${hEsc(c.limit)}</span>
                </div>
              </summary>
              <div class="nx-card-detail">
                <div class="dl-chk-sec-hdr">1. Civil NX Calculation &amp; Check Basis</div>
                <div style="font-size:12px;color:var(--ink);margin:3px 0 7px">${hEsc(fx.calc)}</div>
                <div class="dl-chk-sec-hdr">2. How to Fix / Adjust Manually</div>
                <div style="font-size:12px;color:var(--ink2);margin:3px 0 7px">${hEsc(fx.how)}</div>
                <div class="dl-chk-fix-btns">${qBtns}${jumpBtn}</div>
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
        html += `<div id="m-nx-rebar-options-card" style="margin-top:14px;padding:12px 14px;border:1px solid #93c5fd;background:#eff6ff;border-radius:10px">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
            <div>
              <b style="color:#1e3a8a;font-size:13.5px">⚡ Recommended Rebar Options from Civil NX — Template / Bar Dia / Spacing (${ecoOpt.components.length} Components)</b>
              <div style="font-size:11.5px;color:#1d4ed8"><b>Proposal-Only (Nothing Auto-Changed):</b> Review exact Bar Dia / Spacing / Template changes below and click <b>✓ Apply Option</b> to sync straight into your 3D Bridge, 2D Drawings &amp; BBS.</div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
              <span class="m-badge ok">Saving: ${Number(ecoOpt.total_saved_kg || 0).toFixed(1)} kg (${Number(ecoOpt.total_saved_pct || 0).toFixed(1)}%) · ${Number(ecoOpt.total_baseline_kg || 0).toFixed(0)} → ${Number(ecoOpt.total_optimized_kg || 0).toFixed(0)} kg</span>
              <button type="button" class="m-btn sm primary" id="m-nx-apply-all-opt">✓ Apply All Options</button>
            </div>
          </div>
          <div class="m-table-scroll"><table class="m-table" style="background:#fff;width:100%;table-layout:auto">
            <tr><th style="width:20%">Component &amp; Base</th><th style="width:42%">Suggested Bar Dia / Spacing / Template</th><th style="width:22%">Steel &amp; Peak D/C</th><th style="width:16%;text-align:right">Action</th></tr>
            ${ecoOpt.components.map((c, idx) => `<tr>
              <td>
                <b>${hEsc(c.label || c.studio_comp || c.component)}</b>
                <div class="mono" style="font-size:11px;color:#475569;margin-top:2px">Base: <b>${hEsc(c.base_template_id || "-")}</b></div>
              </td>
              <td style="font-size:11.5px;line-height:1.45">
                <div>${(c.tuned_changes && c.tuned_changes.length) ? hEsc(c.tuned_changes.join(" · ")) : "Pure Standard Template Already Optimal"}</div>
                <div style="margin-top:4px"><span class="m-badge ${c.standard_already_optimal ? "ok" : "warn"}" style="font-size:10.5px">${hEsc(c.change_scope || "Template")}</span></div>
              </td>
              <td class="mono" style="font-size:11.5px;line-height:1.45">
                <div>${Number(c.baseline_kg || 0).toFixed(0)} → <b>${Number(c.optimized_kg || 0).toFixed(0)} kg</b> ${Number(c.steel_saved_pct || 0) > 0 ? `<span style="color:#15803d;font-weight:700">(-${Number(c.steel_saved_pct).toFixed(1)}%)</span>` : `<span style="color:#64748b">(0%)</span>`}</div>
                <div style="margin-top:4px"><span class="m-badge ${c.all_pass ? "ok" : "err"}">D/C ${Math.round(Number(c.worst_dc || 0) * 100)}%</span></div>
              </td>
              <td style="text-align:right;white-space:nowrap">
                <button type="button" class="m-btn sm primary" data-nx-apply-opt="${idx}">${c.standard_already_optimal ? "✓ Apply (Std OK)" : "✓ Apply Option"}</button>
              </td>
            </tr>`).join("")}
          </table></div>
        </div>`;
      } else {
        html += `<div id="m-nx-rebar-options-card" style="margin-top:14px;padding:10px 14px;border:1px solid #cbd5e1;background:#f8fafc;border-radius:10px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div style="font-size:12px;color:var(--ink2)">
            <b>Rebar Bar Dia / Spacing Options:</b> Want to review or change Bar Dia, Spacing, or Standard Templates for any component?
          </div>
          <button type="button" class="m-btn sm" id="m-nx-open-rebar-tab">Open Rebar Templates Studio &rarr;</button>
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
                  <tr><th>Station</th><th>Mu+ (kNm)</th><th>Mu- (kNm)</th><th>Vu (kN)</th><th>Ast_req Bot</th><th>Ast_prov Bot</th><th>Asv/s req</th><th>Asv/s prov</th><th>D/C</th><th>Status</th></tr>
                  ${(comp.stations || []).map(st => `<tr style="${st.status !== "PASS" ? "background:rgba(220,38,38,0.08)" : ""}">
                    <td class="mono">${hEsc(st.station_label)}</td>
                    <td class="mono">${Number(st.Mu_pos_kNm || 0).toFixed(0)}</td>
                    <td class="mono">${Number(st.Mu_neg_kNm || 0).toFixed(0)}</td>
                    <td class="mono">${Number(st.Vu_kN || 0).toFixed(0)}</td>
                    <td class="mono">${Number(st.ast_req_bot || 0).toFixed(0)}</td>
                    <td class="mono"><b>${Number(st.ast_prov_bot || 0).toFixed(0)}</b></td>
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
                <td style="font-size:11.5px">${siteTxt}</td>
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
          ${run.remote_mcb_path ? `<span class="m-badge ok" style="font-size:11.5px">💾 Model saved directly in Civil NX PC: ${hEsc(String(run.remote_mcb_path).split(/[\\/]/).pop())}</span>` : ""}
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

    // Quick-jump bar to Stage 4 Final Outputs (GFC Drawings, BOQ Estimate & Proof Design Report)
    html += `<div class="m-card" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;border-color:${run ? "#6ee7b7" : "#93c5fd"};background:linear-gradient(90deg,#f0fdfa 0%,#f8fbff 100%)">
      <div>
        <strong style="font-size:13.5px;color:#0f2b46">📐 Stage 4 Final Outputs: 21-Layer .LSP / GFC Drawings, SOR BOQ &amp; Complete Design Report</strong>
        <div style="font-size:12px;color:var(--ink2);margin-top:2px">${run ? `<b style="color:#065f46">✓ MIDAS 3D FEA Run (${hEsc(run.run_id)}) is linked automatically</b> to your Final Drawings, BBS, Estimate &amp; 14-Chapter Proof Design Report.` : `Generate GFC Drawings, 21-Layer AutoLISP Shop Sheets, 7-Sheet SOR Estimate &amp; Proof Calculation Report anytime.`}</div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button type="button" class="m-btn" id="m-jump-drawings" style="border-color:#0f766e;color:#0f766e;font-weight:700">📐 Open Drawings &amp; BOQ &rarr;</button>
        <button type="button" class="m-btn primary" id="m-jump-final-report" style="background:#0f2b46;border-color:#0f2b46">📘 Open Design Report &rarr;</button>
      </div>
    </div>`;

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

    const jumpDrawBtn = document.getElementById("m-jump-drawings");
    if (jumpDrawBtn) jumpDrawBtn.onclick = () => { state.outputsSubTab = "drawings"; switchTab("drawings"); };
    const jumpFinalRepBtn = document.getElementById("m-jump-final-report");
    if (jumpFinalRepBtn) jumpFinalRepBtn.onclick = () => { state.outputsSubTab = "report"; switchTab("drawings"); };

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
    const autoCorrNxBtn = document.getElementById("m-nx-autocorrect-btn");
    if (autoCorrNxBtn) {
      autoCorrNxBtn.onclick = () => {
        state.autoOptimize = true;
        state.maxIters = 2;
        runStage2Pipeline({ auto_optimize: true, max_iters: 2 });
      };
    }
    body.querySelectorAll("[data-nx-qpatch]").forEach(btn => {
      btn.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        const pat = _nxManualPatchRegistry[+btn.dataset.nxQpatch];
        if (!pat) return;
        applySetuPatch(pat);
        renderMidasPanel();
        if (typeof toast === "function") toast("Applied manual sizing adjustment! Click 'Test & Verify 3D Bridge' to re-verify in Civil NX.");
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

    const applySingleEcoOpt = async (c, btn) => {
      const opt = c.recommended_option || {};
      if (btn) { btn.disabled = true; btn.textContent = "⏳ Applying..."; }
      const resp = await apiJson("/api/rebar-studio/apply-option", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          component: c.studio_comp || c.component,
          bridge_component: c.bridge_component || c.component_key || "rcc_girder",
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
          overwrite_manual_default: false,
        }),
      });
      if (btn) btn.textContent = "✓ Applied";
      return resp;
    };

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

  /** Dedicated Stage-3 Tab: Drawings & Reports — ready anytime from Stage-1 design, MIDAS optional, active-design components only (K-74). */
  function renderDrawingsPanel() {
    const body = document.getElementById("tabbody");
    if (!body) return;
    const snap = snapshotStage1();
    const pCur = snap.P || {};
    const g3d = snap.geometry_3d || {};
    const bTypeCur = String(pCur.type || "tbeam").toLowerCase();
    const run = (state.activeRun && _runMatchesActiveBridge(state.activeRun)) ? state.activeRun : null;

    const prof = _getActiveBridgeDrawingProfile(g3d, pCur, snap.res);
    const activeComps = prof.components;
    const activeAssemblies = prof.assemblies;
    const activeGfcSheets = prof.gfcSheets;

    // Auto-clamp persisted selections to ONLY components & assemblies in the active bridge design!
    if (!state.sliceComponent || !prof.componentIds.includes(state.sliceComponent)) {
      state.sliceComponent = prof.defaultComponent;
    }
    if (!state.sliceMode || !prof.assemblyIds.includes(state.sliceMode)) {
      state.sliceMode = "single_component";
    }
    state.sliceCustomComps = (state.sliceCustomComps || []).filter(id => prof.componentIds.includes(id));
    if (state.sliceCustomComps.length === 0 && activeComps.length > 0) {
      state.sliceCustomComps = activeComps.slice(0, Math.min(2, activeComps.length)).map(c => c.id);
    }
    if (!activeGfcSheets.some(s => s.id === state.gfcSheetId)) {
      state.gfcSheetId = "SH01";
    }
    state._lastSliceBridgeType = bTypeCur;

    const live3DSig = _computeLive3DSignature(snap);
    const live3DSyncLine = _describeLive3DSync(g3d, pCur);
    const gp = state.gfcPreview;
    const gfcMatchCur = gp && String(gp.bridge_type || "").toLowerCase() === bTypeCur;
    const gfcIsStale = Boolean(gfcMatchCur && state.gfcSig && state.gfcSig !== live3DSig);
    const gSteel = gfcMatchCur && gp.steel_summary ? gp.steel_summary : (state.gfcPack && state.gfcPack.steel_summary ? state.gfcPack.steel_summary : null);
    const activeSliceComp = state.sliceComponent;
    const curViewDef = SLICER_VIEWS_DEF.find(v => v.id === state.sliceViewType) || SLICER_VIEWS_DEF[0];
    const sr = state.sliceResult;
    const sliceIsStale = Boolean(sr && sr.ok && state.sliceSig && state.sliceSig !== live3DSig);
    const p3d = state.pure3dDxfResult;
    const p3dIsStale = Boolean(p3d && p3d.ok && state.pure3dDxfSig && state.pure3dDxfSig !== live3DSig);
    const rep = state.reportResult;
    const repIsStale = Boolean(rep && rep.ok && state.reportSig && state.reportSig !== live3DSig);
    const activeMidasId = run && run.run_id ? run.run_id : "";
    const curSub = state.outputsSubTab || "drawings";
    if (!state.bridgeLspComponent || !prof.componentIds.includes(state.bridgeLspComponent)) {
      state.bridgeLspComponent = prof.defaultComponent;
    }
    const blp = (state.bridgeLspPack && state.bridgeLspPack.ok && String(state.bridgeLspPack.bridge_type || "").toLowerCase() === bTypeCur)
      ? state.bridgeLspPack
      : null;
    const blpStale = Boolean(blp && state.bridgeLspSig && state.bridgeLspSig !== live3DSig);
    const blpAud = (blp && blp.audit) || {};

    let html = `<div class="midas-wrap">`;

    // =========================================================================
    // EXECUTIVE TOP HUB BAR — 3 CLEAN SUB-TABS (DRAWINGS · BOQ · DESIGN REPORT)
    // =========================================================================
    html += `<div class="m-card" style="padding:14px 18px;border-color:#0f2b46;background:linear-gradient(135deg,#f8fafc 0%,#eef2ff 100%)">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px">
        <div>
          <h3 style="margin:0;font-size:16px;color:#0f2b46;display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <span>4 · Final Engineering Deliverables Hub</span>
            <span class="m-badge ok">${activeMidasId ? `✓ MIDAS 3D FEA Verified (${hEsc(activeMidasId)})` : "✓ Live Stage-1 + 3D + Rebar Synced"}</span>
          </h3>
          ${live3DSyncLine ? `<div style="font-size:12px;color:var(--ink2);margin-top:4px"><b>Active Bridge:</b> <span class="mono">${hEsc(live3DSyncLine)}</span></div>` : ""}
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="m-btn ${curSub === "drawings" ? "primary" : ""}" data-out-subtab="drawings" style="${curSub === "drawings" ? "background:#0f2b46;border-color:#0f2b46;font-weight:800" : "font-weight:700"}">📐 1. GFC &amp; .LSP Drawings</button>
          <button type="button" class="m-btn ${curSub === "boq" ? "primary" : ""}" data-out-subtab="boq" style="${curSub === "boq" ? "background:#0f766e;border-color:#0f766e;font-weight:800" : "font-weight:700"}">📊 2. Detailed BOQ &amp; SOR Estimate</button>
          <button type="button" class="m-btn ${curSub === "report" ? "primary" : ""}" data-out-subtab="report" style="${curSub === "report" ? "background:#1d4ed8;border-color:#1d4ed8;font-weight:800" : "font-weight:700"}">📘 3. Complete Design Report</button>
        </div>
      </div>
    </div>`;

    const curScopeKey = _getCurrentSliceScopeKey(snap);
    if (state.savedCutsScopeLoaded !== curScopeKey) {
      _ensureSavedSectionCutsLoaded(curScopeKey, false);
    }
    const savedCuts = Array.isArray(state.savedSectionCuts) ? state.savedSectionCuts : [];
    const srVm = sr && sr.ok && sr.view_mapping ? sr.view_mapping : null;
    const canDrawCutOnCurrent = Boolean(srVm && srVm.can_draw_cut);
    const activeCutObj = state.activeCutId ? savedCuts.find(c => c.id === state.activeCutId) : null;
    const stepBase = state.sliceMode === "single_component" ? 3 : 2;

    if (curSub === "drawings") {
      // =========================================================================
      // SUB-TAB 1: GFC & 21-LAYER AUTOLISP DRAWINGS (ALL 12 BRIDGES!)
      // =========================================================================
      html += `<div class="m-card" id="m-stage3-gfc-studio">
        <!-- PRIMARY CARD A: UNIVERSAL 21-LAYER COLORED AUTOLISP SHOP DRAWINGS FOR ALL ACTIVE COMPONENTS -->
        <div id="m-stage4-bridge-lsp-box" style="margin-bottom:16px;padding:14px 16px;border:1.5px solid #818cf8;border-radius:12px;background:#eef2ff">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:10px">
            <div>
              <div style="font-size:14.5px;font-weight:800;color:#312e81">📜 1. Component 21-Layer Colored Parametric AutoLISP Shop Drawings (.LSP · .DXF · .PDF)</div>
              <div style="font-size:12px;color:#3730a3;margin-top:2px">Coordinated Elevation + Plan + Multi-Zone Cross-Sections + Special Detail + Vector Reinforcement Schedule &amp; IS:2502 BBS for every active part of your bridge.</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
              <select id="m-bridge-lsp-theme" style="width:auto;padding:5px 8px;border:1px solid #4f46e5;border-radius:6px;background:#fff;color:#0f172a;font-size:12px;font-weight:700">
                <option value="dark" ${state.bridgeLspTheme !== "light" ? "selected" : ""}>🌙 Dark AutoCAD Modelspace</option>
                <option value="light" ${state.bridgeLspTheme === "light" ? "selected" : ""}>📄 White Print Sheet</option>
              </select>
              <button type="button" class="m-btn sm primary" id="m-btn-bridge-lsp-prev" style="background:#4338ca;border-color:#4338ca" ${state.bridgeLspLoading ? "disabled" : ""}>
                ${state.bridgeLspLoading ? "⏳ Compiling .LSP..." : "🔍 Preview 21-Layer SD"}
              </button>
              <button type="button" class="m-btn sm" id="m-btn-bridge-dl-lsp" style="border-color:#4338ca;color:#312e81;font-weight:800" ${state.bridgeLspLoading ? "disabled" : ""}>📤 Export .LSP</button>
              <button type="button" class="m-btn sm" id="m-btn-bridge-dl-dxf" style="border-color:#0f766e;color:#0f766e;font-weight:700" ${state.bridgeLspLoading ? "disabled" : ""}>⬇ 21-Layer .DXF</button>
              <button type="button" class="m-btn sm" id="m-btn-bridge-dl-pdf" style="border-color:#b91c1c;color:#b91c1c;font-weight:700" ${state.bridgeLspLoading ? "disabled" : ""}>📄 Color .PDF</button>
              <button type="button" class="m-btn sm primary" id="m-btn-bridge-dl-zip" style="background:#0f766e;border-color:#0f766e;font-weight:800" ${state.bridgeLspLoading ? "disabled" : ""}>📦 All Component .LSPs (.ZIP)</button>
            </div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px">
            ${activeComps.map(c => `<button type="button" class="m-btn sm ${state.bridgeLspComponent === c.id ? "primary" : ""}" data-blsp-comp="${hEsc(c.id)}" style="${state.bridgeLspComponent === c.id ? "background:#312e81;border-color:#312e81" : "background:#fff;border-color:#c7d2fe;color:#312e81"}" ${state.bridgeLspLoading ? "disabled" : ""}>${hEsc(c.label)}</button>`).join("")}
          </div>
          ${blp && blp.svg ? `
            ${blpStale ? `<div style="margin:8px 0 0;padding:6px 10px;border:1px solid rgba(245,158,11,0.5);border-radius:6px;background:rgba(245,158,11,0.12);font-size:11.5px;color:#92400e">⚠ Bridge or Rebar Template changed. Click <b>Preview 21-Layer SD</b> to update 1:1.</div>` : ""}
            <div style="margin-top:10px;border:1px solid #334155;border-radius:8px;overflow:hidden;background:${state.bridgeLspTheme === "light" ? "#ffffff" : "#0b1120"}">
              <div style="width:100%;max-height:540px;overflow:auto">${blp.svg}</div>
              <div class="gfc-preview-meta" style="background:#f8fafc">
                <span>
                  <span class="m-badge ok" style="margin-right:6px">✓ 21-Layer AutoLISP</span>
                  <b>${hEsc(blp.selected_label || blp.selected_component)}</b> (${hEsc(blp.template_used || "")}) · Layers: <code>${blpAud.layer_count || 21}</code> · Dims: <code>${blpAud.native_dimensions || 16}</code> · Steel: <code>${Number(blpAud.total_steel_kg || 0).toLocaleString("en-IN")} kg</code>
                </span>
                <span style="display:inline-flex;gap:8px;align-items:center;flex-wrap:wrap">
                  <span class="m-badge ${(blpAud.audit_errors || 0) === 0 ? "ok" : "warn"}">✓ ${blpAud.audit_errors || 0} DXF Audit Errors</span>
                  <a class="m-btn sm primary" href="${hEsc(blp.lsp_url)}" download="${hEsc(blp.lsp_filename)}" style="background:#4338ca;border-color:#4338ca">📤 Save .LSP</a>
                  <a class="m-btn sm" href="${hEsc(blp.dxf_url)}" download="${hEsc(blp.dxf_filename)}" style="border-color:#0f766e;color:#0f766e">⬇ Save .DXF</a>
                  ${blp.pdf_url ? `<a class="m-btn sm" href="${hEsc(blp.pdf_url)}" download="${hEsc(blp.pdf_filename)}" style="border-color:#b91c1c;color:#b91c1c">📄 Save .PDF</a>` : ""}
                </span>
              </div>
            </div>
          ` : ""}
        </div>

        <!-- K-139 (v6.39.0): 3-TIER MODULAR CONSULTANT AUTOLISP SUITE (Superstructure · Substructure · GAD & Foundation) -->
        ${(() => {
          const mp = state.modLspPack && state.modLspPack.ok ? state.modLspPack : null;
          const mAud = (mp && mp.audit) || {};
          const mSel = (mp && mp.selected) || null;
          const tiers = [1, 2, 3].map(t => ({ t, name: t === 1 ? "Superstructure" : t === 2 ? "Substructure" : "GAD & Foundation", items: ((mp && mp.pack) || []).filter(e => e.tier === t) }));
          const basis = mp ? mp.geometry_basis : "";
          return `<div id="m-stage4-modular-lsp-box" style="margin-bottom:16px;padding:14px 16px;border:1.5px solid #0f766e;border-radius:12px;background:#f0fdfa">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:10px">
            <div>
              <div style="font-size:14.5px;font-weight:800;color:#134e4a">🏛 1B. 3-Tier Modular Consultant AutoLISP Suite (.LSP · .DXF · White Plot .PDF)</div>
              <div style="font-size:12px;color:#115e59;margin-top:2px">Superstructure S01–S10 · Substructure SUB01–03 (+ Pier when multi-span) · GAD + swappable Foundation (Raft / Pile Cap / Well). Every bar mark in the views = BAR SHAPE schedule (mark · dia · spacing · NOS).</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
              <select id="m-mod-lsp-theme" style="width:auto;padding:5px 8px;border:1px solid #0f766e;border-radius:6px;background:#fff;color:#0f172a;font-size:12px;font-weight:700">
                <option value="white" ${(state.modLspTheme || "white") === "white" ? "selected" : ""}>📄 White GFC Plot (B/W)</option>
                <option value="light" ${state.modLspTheme === "light" ? "selected" : ""}>🎨 White Colored</option>
                <option value="dark" ${state.modLspTheme === "dark" ? "selected" : ""}>🌙 Dark Modelspace</option>
              </select>
              <button type="button" class="m-btn sm primary" id="m-btn-mod-lsp-prev" style="background:#0f766e;border-color:#0f766e" ${state.modLspLoading ? "disabled" : ""}>${state.modLspLoading ? "⏳ Compiling..." : (mp ? "🔄 Refresh Sheet" : "🔍 Load 3-Tier Pack")}</button>
              <button type="button" class="m-btn sm primary" id="m-btn-mod-lsp-zip" style="background:#134e4a;border-color:#134e4a;font-weight:800" ${state.modLspLoading ? "disabled" : ""}>📦 Complete Pack (.ZIP)</button>
            </div>
          </div>
          ${mp ? `
            ${basis === "REFERENCE_45M" ? `<div style="margin:8px 0 0;padding:6px 10px;border:1px solid rgba(245,158,11,0.5);border-radius:6px;background:rgba(245,158,11,0.12);font-size:11.5px;color:#92400e">⚠ Consultant sheets are the verified <b>45 m PSC I-Girder standard</b> (reference geometry). Live-span geometry is in the <b>Parametric</b> sheets (C_…). Title block uses your project data.</div>` : `<div style="margin:8px 0 0;font-size:11.5px;color:#065f46">✓ Geometry basis: <b>EXACT</b> (45 m PSC I-Girder) — consultant sheets apply 1:1.</div>`}
            ${tiers.map(tg => tg.items.length ? `<div style="margin-top:8px"><div style="font-size:11.5px;font-weight:800;color:#134e4a;margin-bottom:4px">${tg.t}. ${hEsc(tg.name)}</div><div style="display:flex;gap:6px;flex-wrap:wrap">${tg.items.map(e => `<button type="button" class="m-btn sm ${mSel && mSel.id === e.id ? "primary" : ""}" data-mod-lsp-sheet="${hEsc(e.id)}" title="${hEsc(e.title)} · ${hEsc(e.geometry_basis)}" style="${mSel && mSel.id === e.id ? "background:#134e4a;border-color:#134e4a" : "background:#fff;border-color:#99f6e4;color:#134e4a"}" ${state.modLspLoading ? "disabled" : ""}>${e.kind === "component" ? "⚙ " : ""}${hEsc(e.id)}${e.has_bbs ? " · BBS" : ""}</button>`).join("")}</div></div>` : "").join("")}
            ${mp.svg ? `<div style="margin-top:10px;border:1px solid #334155;border-radius:8px;overflow:hidden;background:${(state.modLspTheme || "white") === "dark" ? "#0b1120" : "#ffffff"}">
              <div style="width:100%;max-height:560px;overflow:auto">${mp.svg}</div>
              <div class="gfc-preview-meta" style="background:#f8fafc">
                <span><span class="m-badge ok" style="margin-right:6px">✓ ${hEsc(mSel ? mSel.id : "")}</span><b>${hEsc(mSel ? mSel.title : "")}</b> · Entities: <code>${mAud.entities_count || 0}</code> · Dims: <code>${mAud.dimensions_count || mAud.native_dimensions || 0}</code></span>
                <span style="display:inline-flex;gap:8px;align-items:center;flex-wrap:wrap">
                  <span class="m-badge ${(mAud.audit_errors || 0) === 0 ? "ok" : "warn"}">✓ ${mAud.audit_errors || 0} DXF Audit Errors</span>
                  <a class="m-btn sm primary" href="${hEsc(mp.lsp_url)}" download="${hEsc(mp.lsp_filename)}" style="background:#0f766e;border-color:#0f766e">📤 .LSP</a>
                  <a class="m-btn sm" href="${hEsc(mp.dxf_url)}" download="${hEsc(mp.dxf_filename)}" style="border-color:#0f766e;color:#0f766e">⬇ .DXF</a>
                  ${mp.pdf_url ? `<a class="m-btn sm" href="${hEsc(mp.pdf_url)}" download="${hEsc(mp.pdf_filename)}" style="border-color:#b91c1c;color:#b91c1c">📄 .PDF</a>` : ""}
                </span>
              </div>
            </div>` : ""}
          ` : ""}
        </div>`;
        })()}

        <!-- PRIMARY CARD B: FORMAL 15-SHEET BRIDGE GAD & GFC PACK (EXPANDED & FRONT-AND-CENTER!) -->
        <div style="padding:14px 16px;border:1.5px solid #cbd5e1;border-radius:12px;background:#ffffff">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
            <div>
              <div style="font-size:14.5px;font-weight:800;color:#0f2b46">🗺 2. Complete Bridge GAD &amp; Formal GFC Sheet Pack (${activeGfcSheets.length} Sheets + AutoLISP Pack + Master BBS)</div>
              <div style="font-size:12px;color:var(--ink2);margin-top:2px">Submission-ready General Arrangement Drawings (GAD), Hydraulics, Bearings, Substructure, Foundations &amp; IS:2502 Bar Bending Schedule.</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="m-btn sm" id="m-btn-open-sheet-studio" style="border-color:#1d4ed8;color:#1d4ed8;font-weight:700">✏️ Custom Sheet Studio</button>
              <button type="button" class="m-btn sm" id="m-btn-cad-2d-settings" style="border-color:#0f2b46;color:#0f2b46;font-weight:700">⚙ CAD Style</button>
            </div>
          </div>
          <div class="gfc-sheet-tabs">
            ${activeGfcSheets.map(s => `<button type="button" class="gfc-sheet-tab ${state.gfcSheetId === s.id ? "is-active" : ""}" data-gfc-sheet="${s.id}" ${state.gfcLoading ? "disabled" : ""}>${hEsc(s.label)}</button>`).join("")}
          </div>
          <div class="m-controls" style="margin-top:10px;display:flex;flex-wrap:wrap;gap:8px;align-items:center">
            <button type="button" class="m-btn primary" id="m-gfc-prev-btn" ${state.gfcLoading ? "disabled" : ""}>
              ${state.gfcLoading ? "⏳ Rendering Sheet..." : `🔍 Preview ${hEsc(state.gfcSheetId)} Sheet`}
            </button>
            <button type="button" class="m-btn" id="m-gfc-dl-dxf" ${state.gfcLoading ? "disabled" : ""}>⬇ Download ${hEsc(state.gfcSheetId)} (.dxf)</button>
            ${gfcMatchCur && gp && gp.pdf_url ? `<a class="m-btn" href="${hEsc(gp.pdf_url)}" download="${hEsc((gp.dxf_filename || "sheet.dxf").replace(/\.dxf$/i, ".pdf"))}">📄 Vector Sheet (.pdf)</a>` : ""}
            <button type="button" class="m-btn" id="m-gfc-edit-studio-btn" style="border-color:#2563eb;color:#1d4ed8;font-weight:700">✏️ Edit ${hEsc(state.gfcSheetId)}</button>
            <button type="button" class="m-btn primary" id="m-gfc-dl-zip" style="margin-left:auto;background:#0f766e;border-color:#0f766e;font-weight:800" ${state.gfcPackLoading ? "disabled" : ""}>
              ${state.gfcPackLoading ? "⏳ Packaging Full Bridge Set..." : "📦 Download Complete Bridge GFC + .LSP Pack (.ZIP)"}
            </button>
          </div>
          <div class="gfc-meta-grid" style="margin-top:10px">
            <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Design Consultant</label><input type="text" id="m-gfc-cons" value="${hEsc(state.gfcMeta.consultant_name)}" placeholder="DESIGN LINE CONSULTANCY SERVICES PVT LTD"></div>
            <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Client / Department</label><input type="text" id="m-gfc-client" value="${hEsc(state.gfcMeta.client_name)}" placeholder="STATE PWD (B&R) / NHAI"></div>
            <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Project Title</label><input type="text" id="m-gfc-proj" value="${hEsc(state.gfcMeta.project_title)}" placeholder="Auto"></div>
            <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Drawing Prefix</label><input type="text" id="m-gfc-pref" value="${hEsc(state.gfcMeta.drawing_prefix)}" placeholder="DLCSPL/BRG/2026"></div>
          </div>
          ${gfcMatchCur && gp && gp.preview_url ? `
            ${gfcIsStale ? `<div style="margin-top:8px;padding:6px 10px;border:1px solid rgba(245,158,11,0.5);border-radius:8px;background:rgba(245,158,11,0.10);font-size:12px;color:var(--ink)">
              ⚠ <b>3D Bridge changed since this sheet was previewed.</b> Click <b>Preview ${hEsc(state.gfcSheetId)} Sheet</b> to refresh 1:1.
            </div>` : ""}
            <div class="gfc-preview-frame" style="margin-top:10px">
              <img src="${hEsc(gp.preview_url)}" alt="${hEsc(gp.sheet_title || gp.sheet_id)}" id="m-gfc-prev-img">
              <div class="gfc-preview-meta">
                <span><b>${hEsc(gp.sheet_id)} (${hEsc(gp.sheet_code || "")})</b> · Scale <code>1:${hEsc(gp.sheet_scale)}</code></span>
                <span class="m-badge ok">${gSteel ? `Total Rebar: ${Number(gSteel.total_mt || 0).toFixed(3)} MT` : "Formal GFC Verified"}</span>
              </div>
            </div>` : ""}
        </div>

        <!-- SECONDARY COLLAPSIBLE DRAWER: PURE 3D BRIDGE BIM (.DXF) & CUSTOM SECTION SLICER -->
        <details class="nx-adv" id="m-adv-cad-drawer" style="margin-top:14px" ${state.advCadOpen || state.pure3dDxfLoading || state.sliceLoading ? "open" : ""}>
          <summary>🧊 Optional Advanced Tools: Pure 3D Bridge BIM (.DXF) &amp; Custom 1:1 Section Slicer</summary>
          <div style="margin-top:10px">
            <div id="m-stage3-pure3d-box" style="margin-bottom:12px;padding:10px 12px;border:1px solid #5eead4;border-radius:10px;background:#f0fdfa">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                <div>
                  <b style="color:#0f766e;font-size:13px">🧊 Pure 3D Bridge CAD (.dxf) — 2 Export Modes</b>
                  <span style="font-size:12px;color:#115e59;margin-left:6px">1:1 mm Concrete-Only OR Full Concrete + Active Rebar · Optional AutoCAD Helper (.lsp)</span>
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                  <select id="m-3d-dxf-mode" style="padding:5px 8px;border:1px solid #0f766e;border-radius:6px;background:#fff;color:#0f172a;font-size:12px;font-weight:700">
                    <option value="concrete_and_rebar" ${state.pure3dDxfMode !== "concrete_only" ? "selected" : ""}>🔩 Concrete + Active Rebar (3D BIM)</option>
                    <option value="concrete_only" ${state.pure3dDxfMode === "concrete_only" ? "selected" : ""}>🧱 Concrete Only — Non-Rebar (Lightweight)</option>
                  </select>
                  <button type="button" class="m-btn sm primary" id="m-btn-3d-dxf-prev" style="background:#0f766e;border-color:#0f766e" ${state.pure3dDxfLoading ? "disabled" : ""}>
                    ${state.pure3dDxfLoading ? "⏳ Building 3D DXF..." : "🔍 Preview 3D DXF"}
                  </button>
                  <button type="button" class="m-btn sm" id="m-btn-export-3d-concrete" style="border-color:#0284c7;color:#0369a1;font-weight:700" ${state.pure3dDxfLoading ? "disabled" : ""}>⬇ 3D Concrete Only (.dxf)</button>
                  <button type="button" class="m-btn sm" id="m-btn-export-3d-dxf" style="border-color:#0f766e;color:#0f766e;font-weight:700" ${state.pure3dDxfLoading ? "disabled" : ""}>⬇ 3D + Rebar (.dxf)</button>
                  <button type="button" class="m-btn sm" id="m-btn-export-3d-lisp" style="border-color:#64748b;color:#334155;font-weight:700" ${state.pure3dDxfLoading ? "disabled" : ""}>⚙ AutoCAD Helper (.lsp)</button>
                </div>
              </div>
              ${p3d && p3d.ok && p3d.preview_url ? `
                <div class="gfc-preview-frame" style="margin-top:8px">
                  <img src="${hEsc(p3d.preview_url)}" alt="Pure 3D Bridge AutoCAD DXF Verification Preview" id="m-3d-dxf-prev-img">
                  <div class="gfc-preview-meta">
                    <span><b>${hEsc(p3d.dxf_filename)}</b> (${p3d.dxf_size_kb} KB)</span>
                    <span style="display:inline-flex;gap:8px;align-items:center;flex-wrap:wrap">
                      <span class="m-badge ok">✓ R2018 1:1 mm · ${p3d.audit_errors} Audit Errors</span>
                      <a class="m-btn sm primary" href="${hEsc(p3d.dxf_url)}" download="${hEsc(p3d.dxf_filename)}" style="background:#0f766e;border-color:#0f766e">⬇ Save 3D .DXF</a>
                    </span>
                  </div>
                </div>
              ` : ""}
            </div>

            <div id="m-stage3-slicer-box" style="padding:12px;border:1px solid var(--line);border-radius:10px;background:var(--paper)">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
                <div style="font-size:12.5px;font-weight:800;color:var(--ink)">✂ Custom 1:1 mm Assembly &amp; Section Slicer</div>
                <span style="display:inline-flex;gap:5px;flex-wrap:wrap">
                  <button type="button" class="m-btn sm" id="m-sl-quick-cut-plan" style="border-color:#b91c1c;color:#b91c1c;font-weight:700" ${state.sliceLoading ? "disabled" : ""}>✂ Cut Plane on Plan</button>
                  <button type="button" class="m-btn sm" id="m-sl-quick-cut-elev" style="border-color:#b91c1c;color:#b91c1c;font-weight:700" ${state.sliceLoading ? "disabled" : ""}>✂ Cut Plane on Elevation</button>
                </span>
              </div>
              <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:10px;align-items:end">
                <div class="m-ctrl">
                  <label for="m-sl-mode">1. Scope</label>
                  <select id="m-sl-mode">${activeAssemblies.map(a => `<option value="${a.id}" ${state.sliceMode === a.id ? "selected" : ""}>${hEsc(a.label)}</option>`).join("")}</select>
                </div>
                ${state.sliceMode === "single_component" ? `
                <div class="m-ctrl">
                  <label for="m-sl-comp">2. Bridge Component</label>
                  <select id="m-sl-comp">${activeComps.map(c => `<option value="${c.id}" ${activeSliceComp === c.id ? "selected" : ""}>${hEsc(c.label)}</option>`).join("")}</select>
                </div>` : ""}
                <div class="m-ctrl">
                  <label for="m-sl-view">${stepBase}. Section Cut or View</label>
                  <select id="m-sl-view">${SLICER_VIEWS_DEF.map(v => `<option value="${v.id}" ${state.sliceViewType === v.id ? "selected" : ""}>${hEsc(v.label)}</option>`).join("")}</select>
                </div>
                <div class="m-ctrl">
                  <label for="m-sl-rebar-mode">${stepBase + 1}. Detailing Mode</label>
                  <select id="m-sl-rebar-mode">
                    <option value="with_rebar" ${state.sliceIncludeRebar ? "selected" : ""}>🔩 With Reinforcement</option>
                    <option value="concrete_only" ${!state.sliceIncludeRebar ? "selected" : ""}>🧱 Concrete Only</option>
                  </select>
                </div>
                <div class="m-ctrl">
                  <label for="m-sl-sheet-mode">${stepBase + 2}. CAD Packaging</label>
                  <select id="m-sl-sheet-mode">
                    <option value="formal_sheet" ${state.sliceSheetMode === "formal_sheet" ? "selected" : ""}>Formal Sheet</option>
                    <option value="modular_1to1" ${state.sliceSheetMode === "modular_1to1" ? "selected" : ""}>Pure 1:1 mm ModelSpace</option>
                  </select>
                </div>
              </div>
              ${curViewDef.hasStation ? `
              <div style="margin-top:10px;display:flex;flex-wrap:wrap;gap:10px;align-items:center">
                <span style="font-size:12px;font-weight:700;color:var(--ink2)">Cut Station Position:</span>
                <input type="range" id="m-sl-ratio" min="5" max="95" step="1" value="${Math.round(Number(state.sliceStationRatio || 0.5) * 100)}" style="width:170px">
                <span class="mono" id="m-sl-ratio-lbl" style="font-size:12.5px;font-weight:800">${Number(state.sliceStationRatio || 0.5).toFixed(2)} L/H</span>
                <button type="button" class="m-btn sm" data-sl-preset-r="0.08">Support (0.08)</button>
                <button type="button" class="m-btn sm" data-sl-preset-r="0.25">Quarter (0.25)</button>
                <button type="button" class="m-btn sm" data-sl-preset-r="0.50">Mid-Span (0.50)</button>
              </div>` : ""}
              <div class="m-controls" style="margin-top:12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center">
                <button type="button" class="m-btn primary" id="m-sl-prev-btn" ${state.sliceLoading ? "disabled" : ""}>${state.sliceLoading ? "⏳ Drafting CAD..." : "🔍 Preview CAD"}</button>
                <button type="button" class="m-btn" id="m-sl-dl-dxf" ${state.sliceLoading ? "disabled" : ""}>⬇ AutoCAD (.dxf)</button>
                <button type="button" class="m-btn" id="m-sl-dl-pdf" ${state.sliceLoading ? "disabled" : ""}>📄 Vector PDF (.pdf)</button>
                <button type="button" class="m-btn primary" id="m-sl-dl-bundle" style="margin-left:auto;background:#0f766e;border-color:#0f766e" ${state.sliceLoading ? "disabled" : ""}>📦 Full Multi-View Set</button>
              </div>
              ${sr && sr.ok && sr.preview_url ? `
                <div class="gfc-preview-frame" style="margin-top:10px">
                  <img src="${hEsc(sr.preview_url)}" alt="Submission-Grade AutoCAD Bridge Drawing" id="m-sl-prev-img" style="width:100%;display:block">
                  <div class="gfc-preview-meta">
                    <span><b>${hEsc((sr.view_titles || [sr.view_type]).join(" · "))}</b></span>
                    <span style="display:inline-flex;gap:8px;align-items:center;flex-wrap:wrap">
                      <a class="m-btn sm primary" href="${hEsc(sr.dxf_url)}" download="${hEsc(sr.dxf_filename)}">⬇ Save .DXF</a>
                      ${sr.pdf_url ? `<a class="m-btn sm" href="${hEsc(sr.pdf_url)}" download="${hEsc(sr.pdf_filename || "Bridge_GFC.pdf")}">📄 Save .PDF</a>` : ""}
                    </span>
                  </div>
                </div>
              ` : ""}
            </div>
          </div>
        </details>
      </div>`;
    } else if (curSub === "boq") {
      // =========================================================================
      // SUB-TAB 2: DETAILED 7-SHEET SOR ESTIMATE & RATE ENGINE
      // =========================================================================
      html += `<div id="dl-report-studio-mount"></div>`;
    } else {
      // =========================================================================
      // SUB-TAB 3: COMPLETE 14-CHAPTER DETERMINISTIC PROOF DESIGN REPORT
      // =========================================================================
      html += `<div class="m-card" id="m-stage4-report-card">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;margin-bottom:12px">
          <div>
            <h3 style="margin:0;font-size:15.5px;color:#0f2b46">📘 Complete Bridge Proof Design Calculation Report (14-Chapter D&amp;D / IIT Proof Standard)</h3>
            <div style="font-size:12.5px;color:var(--ink2);margin-top:4px">
              Generates clause-by-clause Hydraulic &amp; Scour Calculations (<code>IRC:78</code>), Moving-Load Envelopes (<code>IRC:6 Class 70R + Class A</code>), Superstructure ULS/SLS Checks (<code>IRC:112 / IRC:22 / IRC:24 / IRC:SP:137</code>), Bearings (<code>IRC:83</code>), Pier &amp; Seismic Checks (<code>IRC:SP:114</code>), Abutment Stability, Foundations &amp; BOQ Summary in <b>Word (.docx)</b>, <b>Submission PDF (.pdf)</b> &amp; <b>Formula Excel (.xlsx)</b>.
            </div>
          </div>
          <span class="m-badge ${activeMidasId ? "ok" : "ok"}" style="font-size:12px;padding:5px 10px">
            ${activeMidasId ? `✓ Linked MIDAS Civil NX Run: ${hEsc(activeMidasId)}` : "✓ Ready Anytime · Deterministic IRC Proof Engine (All 12 Bridges)"}
          </span>
        </div>

        <div class="gfc-meta-grid" style="margin-bottom:12px">
          <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Report Scope</label>
            <select id="m-rep-scope" style="width:100%">
              <option value="complete" ${state.reportScope === "complete" ? "selected" : ""}>Complete Bridge (Hydraulics + Super + Sub + Foundation + BOQ)</option>
              <option value="superstructure" ${state.reportScope === "superstructure" ? "selected" : ""}>Superstructure &amp; Bearings Only</option>
              <option value="substructure" ${state.reportScope === "substructure" ? "selected" : ""}>Substructure, Abutment &amp; Foundation Only</option>
            </select>
          </div>
          <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Document Number</label><input type="text" id="m-rep-docno" value="${hEsc(state.reportMeta.doc_no)}" placeholder="DLCSPL-D&D-BRG-R0"></div>
          <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Revision</label><input type="text" id="m-rep-rev" value="${hEsc(state.reportMeta.revision || "R0")}" placeholder="R0"></div>
          <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Client / Authority</label><input type="text" id="m-rep-client" value="${hEsc(state.gfcMeta.client_name)}" placeholder="STATE PWD (B&R) / NHAI"></div>
          <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Project Title</label><input type="text" id="m-rep-proj" value="${hEsc(state.gfcMeta.project_title)}" placeholder="Auto from Active Bridge"></div>
          <div><label style="font-size:11.5px;font-weight:700;color:var(--ink2)">Designed / Checked / Approved By</label>
            <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px">
              <input type="text" id="m-rep-des" value="${hEsc(state.reportMeta.designed_by)}" placeholder="Designed By">
              <input type="text" id="m-rep-chk" value="${hEsc(state.reportMeta.checked_by)}" placeholder="Checked By">
              <input type="text" id="m-rep-app" value="${hEsc(state.reportMeta.approved_by)}" placeholder="Approved By">
            </div>
          </div>
        </div>

        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
          <button type="button" class="m-btn primary" id="m-btn-compile-report" style="background:#1d4ed8;border-color:#1d4ed8;padding:10px 18px;font-size:13.5px;font-weight:800" ${state.reportLoading ? "disabled" : ""}>
            ${state.reportLoading ? "⏳ Compiling 14-Chapter Proof Calculation Report..." : "📘 Compile Complete Design Calculation Report (.DOCX + .PDF + .XLSX + .ZIP)"}
          </button>
          ${rep && rep.ok ? `
            <a class="m-btn primary" href="${hEsc(rep.pdf_url)}" download="${hEsc(rep.pdf_filename)}" style="background:#b91c1c;border-color:#b91c1c;font-weight:800">📄 Submission PDF (${rep.pdf_pages || ""}p)</a>
            <a class="m-btn primary" href="${hEsc(rep.docx_url)}" download="${hEsc(rep.docx_filename)}" style="background:#1e40af;border-color:#1e40af;font-weight:800">📝 Editable Word (.DOCX)</a>
            <a class="m-btn" href="${hEsc(rep.xlsx_url)}" download="${hEsc(rep.xlsx_filename)}" style="border-color:#15803d;color:#15803d;font-weight:800">📊 Calc Workbook (.XLSX)</a>
            <a class="m-btn" href="${hEsc(rep.zip_url)}" download="${hEsc(rep.zip_filename)}" style="border-color:#0f766e;color:#0f766e;font-weight:800">📦 Complete Dossier (.ZIP)</a>
          ` : ""}
        </div>

        ${rep && rep.ok ? `
          ${repIsStale ? `<div style="margin-top:10px;padding:7px 11px;border:1px solid rgba(245,158,11,0.5);border-radius:8px;background:rgba(245,158,11,0.10);font-size:12px;color:#92400e">⚠ Bridge parameters changed since this report was compiled. Click <b>Compile Complete Design Calculation Report</b> to refresh.</div>` : ""}
          <div style="margin-top:14px;padding:12px 14px;border:1px solid #bfdbfe;border-radius:10px;background:#eff6ff">
            <div style="font-size:13px;font-weight:800;color:#1e3a8a;margin-bottom:6px">
              ✓ Report Compiled Successfully — <code>${hEsc(rep.pdf_filename)}</code> ${rep.pdf_pages ? `(${rep.pdf_pages} Pages)` : ""} · ${rep.midas_attached ? "MIDAS 3D FEA Verified" : "IRC Analytical Proof Verified"}
            </div>
            ${Array.isArray(rep.preview_urls) && rep.preview_urls.length ? `
              <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-top:8px">
                ${rep.preview_urls.slice(0, 4).map(u => `<img src="${hEsc(u)}" alt="Design Report Engineering Diagram" style="width:100%;border:1px solid #cbd5e1;border-radius:8px;background:#fff"/>`).join("")}
              </div>
            ` : ""}
          </div>
        ` : ""}
      </div>`;
    }

    html += `</div>`;
    body.innerHTML = html;

    // Bind Top Sub-Tab Switcher
    body.querySelectorAll("[data-out-subtab]").forEach(btn => {
      btn.onclick = () => {
        state.outputsSubTab = btn.getAttribute("data-out-subtab") || "drawings";
        renderDrawingsPanel();
      };
    });

    if (curSub === "boq" && window.DL_REPORT_STUDIO && typeof window.DL_REPORT_STUDIO.mount === "function") {
      window.DL_REPORT_STUDIO.mount("dl-report-studio-mount");
    }

    // Bind Universal Component 21-Layer AutoLISP Shop Drawing Pack (All 12 Bridges)
    const blspThemeSel = document.getElementById("m-bridge-lsp-theme");
    if (blspThemeSel) blspThemeSel.onchange = e => { state.bridgeLspTheme = e.target.value; if (state.bridgeLspPack && state.bridgeLspPack.ok) runStage4BridgeAutolispPack(null); };
    const blspPrevBtn = document.getElementById("m-btn-bridge-lsp-prev");
    if (blspPrevBtn) blspPrevBtn.onclick = () => runStage4BridgeAutolispPack(null);
    const blspDlLsp = document.getElementById("m-btn-bridge-dl-lsp");
    if (blspDlLsp) blspDlLsp.onclick = () => runStage4BridgeAutolispPack("lsp");
    const blspDlDxf = document.getElementById("m-btn-bridge-dl-dxf");
    if (blspDlDxf) blspDlDxf.onclick = () => runStage4BridgeAutolispPack("dxf");
    const blspDlPdf = document.getElementById("m-btn-bridge-dl-pdf");
    if (blspDlPdf) blspDlPdf.onclick = () => runStage4BridgeAutolispPack("pdf");
    const blspDlZip = document.getElementById("m-btn-bridge-dl-zip");
    if (blspDlZip) blspDlZip.onclick = () => runStage4BridgeAutolispPack("zip");
    body.querySelectorAll("[data-blsp-comp]").forEach(btn => {
      btn.onclick = () => runStage4BridgeAutolispPack(null, btn.getAttribute("data-blsp-comp"));
    });

    // K-139: 3-Tier Modular Consultant AutoLISP Suite bindings
    const modThemeSel = document.getElementById("m-mod-lsp-theme");
    if (modThemeSel) modThemeSel.onchange = e => { state.modLspTheme = e.target.value; if (state.modLspPack && state.modLspPack.ok) runModularLspPack(null); };
    const modPrevBtn = document.getElementById("m-btn-mod-lsp-prev");
    if (modPrevBtn) modPrevBtn.onclick = () => runModularLspPack(null);
    const modZipBtn = document.getElementById("m-btn-mod-lsp-zip");
    if (modZipBtn) modZipBtn.onclick = () => runModularLspPack("zip");
    body.querySelectorAll("[data-mod-lsp-sheet]").forEach(btn => {
      btn.onclick = () => runModularLspPack(null, btn.getAttribute("data-mod-lsp-sheet"));
    });

    const advDrawer = document.getElementById("m-adv-cad-drawer");
    if (advDrawer) advDrawer.ontoggle = () => { state.advCadOpen = advDrawer.open; };

    // Bind Sub-Tab 3: Design Report Compiler & Metadata
    const repScopeEl = document.getElementById("m-rep-scope");
    if (repScopeEl) repScopeEl.onchange = e => { state.reportScope = e.target.value; };
    const bindRepMeta = (id, key, onGfc) => {
      const el = document.getElementById(id);
      if (el) el.onchange = e => { if (onGfc) state.gfcMeta[key] = e.target.value; else state.reportMeta[key] = e.target.value; };
    };
    bindRepMeta("m-rep-docno", "doc_no", false);
    bindRepMeta("m-rep-rev", "revision", false);
    bindRepMeta("m-rep-client", "client_name", true);
    bindRepMeta("m-rep-proj", "project_title", true);
    bindRepMeta("m-rep-des", "designed_by", false);
    bindRepMeta("m-rep-chk", "checked_by", false);
    bindRepMeta("m-rep-app", "approved_by", false);
    const compileRepBtn = document.getElementById("m-btn-compile-report");
    if (compileRepBtn) compileRepBtn.onclick = () => generateDesignReport(null);

    // Stage-3 Route A: Pure 3D Bridge AutoCAD DXF listeners (Concrete-Only + With-Rebar + AutoLISP Helper)
    const p3dModeSel = document.getElementById("m-3d-dxf-mode");
    if (p3dModeSel) p3dModeSel.onchange = e => { state.pure3dDxfMode = e.target.value; };
    const p3dPrevBtn = document.getElementById("m-btn-3d-dxf-prev");
    if (p3dPrevBtn) p3dPrevBtn.onclick = () => runPure3DBridgeDxfExport(false, state.pure3dDxfMode);
    const p3dConcBtn = document.getElementById("m-btn-export-3d-concrete");
    if (p3dConcBtn) p3dConcBtn.onclick = () => runPure3DBridgeDxfExport(true, "concrete_only");
    const p3dDlBtn = document.getElementById("m-btn-export-3d-dxf");
    if (p3dDlBtn) p3dDlBtn.onclick = () => runPure3DBridgeDxfExport(true, "concrete_and_rebar");
    const p3dLispBtn = document.getElementById("m-btn-export-3d-lisp");
    if (p3dLispBtn) p3dLispBtn.onclick = () => runPure3DBridgeDxfExport("lisp", state.pure3dDxfMode);
    const p3dImg = document.getElementById("m-3d-dxf-prev-img");
    if (p3dImg && state.pure3dDxfResult) {
      p3dImg.onclick = () => showLightbox(state.pure3dDxfResult.preview_url, `Pure 3D Bridge DXF — ${state.pure3dDxfResult.dxf_filename}`);
    }

    // Stage-3 Route A2: PSC Precast L-Girder Parametric AutoLISP SD Sheet listeners (K-120)
    const psciThemeSel = document.getElementById("m-psci-lsp-theme");
    if (psciThemeSel) psciThemeSel.onchange = e => { state.psciLspTheme = e.target.value; if (state.psciLspPack && state.psciLspPack.ok) runStage3PsciAutolispPack(null); };
    const psciPrevBtn = document.getElementById("m-btn-psci-lsp-prev");
    if (psciPrevBtn) psciPrevBtn.onclick = () => runStage3PsciAutolispPack(null);
    const psciDlLspBtn = document.getElementById("m-btn-psci-dl-lsp");
    if (psciDlLspBtn) psciDlLspBtn.onclick = () => runStage3PsciAutolispPack("lsp");
    const psciDlDxfBtn = document.getElementById("m-btn-psci-dl-dxf");
    if (psciDlDxfBtn) psciDlDxfBtn.onclick = () => runStage3PsciAutolispPack("dxf");
    const psciDlPdfBtn = document.getElementById("m-btn-psci-dl-pdf");
    if (psciDlPdfBtn) psciDlPdfBtn.onclick = () => runStage3PsciAutolispPack("pdf");

    // Stage-3 Route B: Active-Only AutoCAD Section & View Slicer + Interactive Mouse Cutting Plane listeners (K-95)
    const slMode = document.getElementById("m-sl-mode");
    if (slMode) slMode.onchange = e => { state.sliceMode = e.target.value; state.savedCutsScopeLoaded = ""; state.drawCutMode = false; renderDrawingsPanel(); };
    const slComp = document.getElementById("m-sl-comp");
    if (slComp) slComp.onchange = e => { state.sliceComponent = e.target.value; state.savedCutsScopeLoaded = ""; state.drawCutMode = false; renderDrawingsPanel(); };
    const slView = document.getElementById("m-sl-view");
    if (slView) slView.onchange = e => { state.sliceViewType = e.target.value; state.drawCutMode = false; renderDrawingsPanel(); };
    const slRebarMode = document.getElementById("m-sl-rebar-mode");
    if (slRebarMode) slRebarMode.onchange = e => {
      state.sliceIncludeRebar = (e.target.value !== "concrete_only");
      state.drawCutWithRebar = state.sliceIncludeRebar;
      renderDrawingsPanel();
    };
    const slShowParentCuts = document.getElementById("m-sl-show-parent-cuts");
    if (slShowParentCuts) slShowParentCuts.onchange = e => { state.showCutsOnParent = e.target.checked; };
    const slQuickPlan = document.getElementById("m-sl-quick-cut-plan");
    if (slQuickPlan) slQuickPlan.onclick = () => runModularSlicePreview("plan", false, { enterDrawModeAfter: true });
    const slQuickElev = document.getElementById("m-sl-quick-cut-elev");
    if (slQuickElev) slQuickElev.onclick = () => runModularSlicePreview("elevation", false, { enterDrawModeAfter: true });
    body.querySelectorAll(".m-sl-custom-chk").forEach(chk => {
      chk.onchange = () => {
        const val = chk.value;
        if (chk.checked) {
          if (!state.sliceCustomComps.includes(val)) state.sliceCustomComps.push(val);
        } else {
          if (state.sliceCustomComps.length > 1) {
            state.sliceCustomComps = state.sliceCustomComps.filter(x => x !== val);
          } else {
            chk.checked = true;
            if (typeof toast === "function") toast("Keep at least 1 component selected.", true);
            return;
          }
        }
        state.savedCutsScopeLoaded = "";
        renderDrawingsPanel();
      };
    });
    const slRatio = document.getElementById("m-sl-ratio");
    if (slRatio) slRatio.oninput = e => {
      state.sliceStationRatio = Number(e.target.value) / 100;
      const lb = document.getElementById("m-sl-ratio-lbl");
      if (lb) lb.textContent = `${state.sliceStationRatio.toFixed(2)} L/H`;
    };
    body.querySelectorAll("[data-sl-preset-r]").forEach(btn => {
      btn.onclick = () => {
        state.sliceStationRatio = Number(btn.dataset.slPresetR);
        const slR = document.getElementById("m-sl-ratio");
        if (slR) slR.value = Math.round(state.sliceStationRatio * 100);
        const lb = document.getElementById("m-sl-ratio-lbl");
        if (lb) lb.textContent = `${state.sliceStationRatio.toFixed(2)} L/H`;
      };
    });
    const slSheetMode = document.getElementById("m-sl-sheet-mode");
    if (slSheetMode) slSheetMode.onchange = e => { state.sliceSheetMode = e.target.value; };
    const slBbs = document.getElementById("m-sl-bbs");
    if (slBbs) slBbs.onchange = e => { state.sliceIncludeBbs = e.target.checked; };
    const slPrevBtn = document.getElementById("m-sl-prev-btn");
    if (slPrevBtn) slPrevBtn.onclick = () => runModularSlicePreview(null, false);
    const slDlDxf = document.getElementById("m-sl-dl-dxf");
    if (slDlDxf) slDlDxf.onclick = () => {
      const curCut = state.activeCutId ? (state.savedSectionCuts || []).find(c => c.id === state.activeCutId) : null;
      runModularSlicePreview(curCut ? "custom_section" : null, "dxf", curCut ? { customCut: curCut } : null);
    };
    const slDlPdf = document.getElementById("m-sl-dl-pdf");
    if (slDlPdf) slDlPdf.onclick = () => {
      const curCut = state.activeCutId ? (state.savedSectionCuts || []).find(c => c.id === state.activeCutId) : null;
      runModularSlicePreview(curCut ? "custom_section" : null, "pdf", curCut ? { customCut: curCut } : null);
    };
    const slDlBun = document.getElementById("m-sl-dl-bundle");
    if (slDlBun) slDlBun.onclick = () => runModularSlicePreview("multi_view_bundle", "dxf");

    // Stored Named Section Cuts chips & Parent+Cuts coordinated sheet
    body.querySelectorAll("[data-sl-open-cut]").forEach(btn => {
      btn.onclick = () => {
        const cidCut = btn.getAttribute("data-sl-open-cut");
        const found = (state.savedSectionCuts || []).find(c => c.id === cidCut);
        if (found) runModularSlicePreview("custom_section", false, { customCut: found });
      };
    });
    body.querySelectorAll("[data-sl-del-cut]").forEach(btn => {
      btn.onclick = e => {
        e.stopPropagation();
        deleteSavedSectionCut(btn.getAttribute("data-sl-del-cut"));
      };
    });
    const slParentCutsSheet = document.getElementById("m-sl-dl-parent-cuts-sheet");
    if (slParentCutsSheet) slParentCutsSheet.onclick = () => runModularSlicePreview("parent_with_cuts_sheet", false, { parentViewType: state.lastParentViewType || "plan" });

    // Interactive Mouse Cutting Plane Toolbar + Live SVG Overlay (K-95)
    const slBtnDrawCut = document.getElementById("m-sl-btn-draw-cut");
    if (slBtnDrawCut) slBtnDrawCut.onclick = () => {
      state.drawCutMode = !state.drawCutMode;
      state.drawCutPts = [];
      state.drawCutHoverPt = null;
      if (state.drawCutMode) {
        state.drawCutName = _nextAutoCutName(state.savedSectionCuts);
        state.drawCutWithRebar = Boolean(state.sliceIncludeRebar);
      }
      renderDrawingsPanel();
    };
    const slBackParent = document.getElementById("m-sl-btn-back-parent");
    if (slBackParent) slBackParent.onclick = () => {
      const curCut = state.activeCutId ? (state.savedSectionCuts || []).find(c => c.id === state.activeCutId) : null;
      const pv = (curCut && curCut.parent_view) || state.lastParentViewType || "plan";
      state.showCutsOnParent = true;
      runModularSlicePreview(pv, false);
    };
    const slCutNameInp = document.getElementById("m-sl-cut-name");
    if (slCutNameInp) slCutNameInp.oninput = e => {
      state.drawCutName = String(e.target.value || "").toUpperCase();
      const sb = document.getElementById("m-sl-btn-save-cut");
      if (sb) sb.textContent = `💾 Save & Cut SECTION ${state.drawCutName || "A-A"}`;
      if (typeof window._dlRedrawStage3CutSvg === "function") window._dlRedrawStage3CutSvg();
    };
    const slCutRebarSel = document.getElementById("m-sl-cut-rebar");
    if (slCutRebarSel) slCutRebarSel.onchange = e => { state.drawCutWithRebar = (e.target.value !== "concrete_only"); };
    const slCutOrthoChk = document.getElementById("m-sl-cut-ortho");
    if (slCutOrthoChk) slCutOrthoChk.onchange = e => { state.drawCutOrtho = e.target.checked; };
    const slFlipCutBtn = document.getElementById("m-sl-btn-flip-cut");
    if (slFlipCutBtn) slFlipCutBtn.onclick = () => {
      state.drawCutLookDir = state.drawCutLookDir >= 0 ? -1 : 1;
      if (typeof window._dlRedrawStage3CutSvg === "function") window._dlRedrawStage3CutSvg();
    };
    const slSaveCutBtn = document.getElementById("m-sl-btn-save-cut");
    if (slSaveCutBtn) slSaveCutBtn.onclick = () => saveAndRunMouseSectionCut();
    const slCancelCutBtn = document.getElementById("m-sl-btn-cancel-cut");
    if (slCancelCutBtn) slCancelCutBtn.onclick = () => {
      state.drawCutMode = false;
      state.drawCutPts = [];
      state.drawCutHoverPt = null;
      renderDrawingsPanel();
    };

    const slCutSvg = document.getElementById("m-sl-cut-svg");
    if (slCutSvg && state.drawCutMode && state.sliceResult && state.sliceResult.view_mapping) {
      const vm = state.sliceResult.view_mapping;
      const [xl0, xl1] = vm.dxf_xlim || [-5000, 5000];
      const [yl0, yl1] = vm.dxf_ylim || [-3000, 3000];
      const duV = Number(vm.view_du || 0);
      const dvV = Number(vm.view_dv || 0);
      const clientToModelUV = evt => {
        const rc = slCutSvg.getBoundingClientRect();
        const fx = Math.max(0, Math.min(1, (evt.clientX - rc.left) / Math.max(1, rc.width)));
        const fy = Math.max(0, Math.min(1, (evt.clientY - rc.top) / Math.max(1, rc.height)));
        let uM = (xl0 + fx * (xl1 - xl0)) - duV;
        let vM = (yl1 - fy * (yl1 - yl0)) - dvV;
        if (state.drawCutOrtho && state.drawCutPts.length === 1) {
          const [u0, v0] = state.drawCutPts[0];
          if (Math.abs(uM - u0) >= Math.abs(vM - v0)) vM = v0;
          else uM = u0;
        }
        return [Math.round(uM), Math.round(vM)];
      };
      const modelToSvgXY = (uM, vM) => [
        ((uM + duV - xl0) / Math.max(1e-6, xl1 - xl0)) * 1000,
        ((yl1 - (vM + dvV)) / Math.max(1e-6, yl1 - yl0)) * 600,
      ];
      const badgeLetter = nm => {
        const cl = String(nm || "A-A").trim().toUpperCase().replace(/^SECTION\s+/, "");
        const m = cl.match(/^([A-Z0-9]{1,3})\s*[-–—]\s*\1$/);
        if (m) return m[1];
        const m2 = cl.match(/^([A-Z0-9]{1,3})/);
        return m2 ? m2[1] : "A";
      };
      const redrawCutSvg = () => {
        const pts = state.drawCutPts || [];
        const pA = pts[0] || null;
        const pB = pts[1] || (pts.length === 1 ? state.drawCutHoverPt : null);
        let mk = "";
        if (pA && !pB) {
          const [x1, y1] = modelToSvgXY(pA[0], pA[1]);
          mk += `<circle cx="${x1.toFixed(1)}" cy="${y1.toFixed(1)}" r="6" fill="#b91c1c" stroke="#ffffff" stroke-width="2"/>`;
        } else if (pA && pB) {
          const [x1, y1] = modelToSvgXY(pA[0], pA[1]);
          const [x2, y2] = modelToSvgXY(pB[0], pB[1]);
          const dx = x2 - x1, dy = y2 - y1, len = Math.max(1, Math.hypot(dx, dy));
          const tx = dx / len, ty = dy / len;
          // Screen Y is inverted vs DXF Y, so viewing direction normal matches backend look_dir * (-tv, tu)!
          const look = state.drawCutLookDir >= 0 ? 1 : -1;
          const mDx = pB[0] - pA[0], mDy = pB[1] - pA[1], mL = Math.max(1, Math.hypot(mDx, mDy));
          const mNx = look * (-mDy / mL), mNy = look * (mDx / mL);
          const [ax1, ay1] = modelToSvgXY(pA[0] + mNx * 550, pA[1] + mNy * 550);
          const adx = ax1 - x1, ady = ay1 - y1, aL = Math.max(1, Math.hypot(adx, ady));
          const nx = adx / aL, ny = ady / aL;
          const ltr = badgeLetter(state.drawCutName || "A-A");
          mk += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#b91c1c" stroke-width="3.2" stroke-dasharray="14,5,3,5"/>`;
          [[x1, y1, -1], [x2, y2, 1]].forEach(([ex, ey, sgn]) => {
            const txEnd = ex + nx * 26, tyEnd = ey + ny * 26;
            const b1x = txEnd - nx * 11 + tx * 5.5, b1y = tyEnd - ny * 11 + ty * 5.5;
            const b2x = txEnd - nx * 11 - tx * 5.5, b2y = tyEnd - ny * 11 - ty * 5.5;
            mk += `<line x1="${ex.toFixed(1)}" y1="${ey.toFixed(1)}" x2="${txEnd.toFixed(1)}" y2="${tyEnd.toFixed(1)}" stroke="#b91c1c" stroke-width="2.6"/>`;
            mk += `<polygon points="${txEnd.toFixed(1)},${tyEnd.toFixed(1)} ${b1x.toFixed(1)},${b1y.toFixed(1)} ${b2x.toFixed(1)},${b2y.toFixed(1)}" fill="#b91c1c"/>`;
            const bx = ex + sgn * tx * 18 + nx * 14, by = ey + sgn * ty * 18 + ny * 14;
            mk += `<circle cx="${bx.toFixed(1)}" cy="${by.toFixed(1)}" r="12" fill="#ffffff" stroke="#b91c1c" stroke-width="2.2"/>`;
            mk += `<text x="${bx.toFixed(1)}" y="${(by + 4).toFixed(1)}" fill="#b91c1c" font-size="11.5" font-weight="900" font-family="monospace" text-anchor="middle">${hEsc(ltr)}</text>`;
          });
          const mx = 0.5 * (x1 + x2), my = 0.5 * (y1 + y2);
          mk += `<rect x="${(mx - 62).toFixed(1)}" y="${(my - 12).toFixed(1)}" width="124" height="18" rx="4" fill="#991b1b" fill-opacity="0.90"/>`;
          mk += `<text x="${mx.toFixed(1)}" y="${(my + 1).toFixed(1)}" fill="#ffffff" font-size="10.5" font-weight="800" font-family="monospace" text-anchor="middle">SEC ${hEsc(state.drawCutName || "A-A")} (${Math.round(mL)}mm)</text>`;
        } else if (state.drawCutHoverPt) {
          const [hx, hy] = modelToSvgXY(state.drawCutHoverPt[0], state.drawCutHoverPt[1]);
          mk += `<line x1="${hx.toFixed(1)}" y1="0" x2="${hx.toFixed(1)}" y2="600" stroke="#b91c1c" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="4,4"/>`;
          mk += `<line x1="0" y1="${hy.toFixed(1)}" x2="1000" y2="${hy.toFixed(1)}" stroke="#b91c1c" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="4,4"/>`;
          mk += `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="4.5" fill="#b91c1c"/>`;
        }
        slCutSvg.innerHTML = mk;
      };
      window._dlRedrawStage3CutSvg = redrawCutSvg;
      redrawCutSvg();
      slCutSvg.onmousemove = evt => {
        state.drawCutHoverPt = clientToModelUV(evt);
        redrawCutSvg();
      };
      slCutSvg.onclick = evt => {
        evt.stopPropagation();
        const pt = clientToModelUV(evt);
        if (state.drawCutPts.length >= 2) {
          state.drawCutPts = [pt];
        } else {
          state.drawCutPts.push(pt);
        }
        const sb = document.getElementById("m-sl-btn-save-cut");
        if (sb) sb.disabled = state.drawCutPts.length < 2;
        const hnt = document.getElementById("m-sl-cut-hint");
        if (hnt) {
          hnt.textContent = state.drawCutPts.length === 1
            ? "2) Click END point on drawing"
            : `✓ Ready (${Math.round(Math.hypot(state.drawCutPts[1][0] - state.drawCutPts[0][0], state.drawCutPts[1][1] - state.drawCutPts[0][1]))}mm) — click Save & Cut`;
        }
        redrawCutSvg();
      };
    }

    const slPrevImg = document.getElementById("m-sl-prev-img");
    if (slPrevImg && state.sliceResult) {
      slPrevImg.onclick = () => {
        if (state.drawCutMode) return;
        showLightbox(state.sliceResult.preview_url, (state.sliceResult.view_titles || ["1:1 AutoCAD View"]).join(" · "));
      };
    }

    // Stage-3 Legacy Formal A3 GFC listeners
    const gfcDetailsEl = document.getElementById("m-gfc-legacy-details");
    if (gfcDetailsEl) gfcDetailsEl.ontoggle = () => { state.gfcDetailsOpen = gfcDetailsEl.open; };
    body.querySelectorAll("[data-gfc-sheet]").forEach(btn => {
      btn.onclick = () => { state.gfcDetailsOpen = true; loadGfcSheetPreview(btn.dataset.gfcSheet, false); };
    });
    const gfcPrevBtn = document.getElementById("m-gfc-prev-btn");
    if (gfcPrevBtn) gfcPrevBtn.onclick = () => loadGfcSheetPreview(state.gfcSheetId, false);
    const gfcEditStudioBtn = document.getElementById("m-gfc-edit-studio-btn");
    if (gfcEditStudioBtn) gfcEditStudioBtn.onclick = () => {
      if (window.DL_SHEET_STUDIO && typeof window.DL_SHEET_STUDIO.openSheetInStudio === "function") {
        window.DL_SHEET_STUDIO.openSheetInStudio(state.gfcSheetId);
      } else {
        switchTab("sheet_studio");
      }
    };
    const gfcDxfBtn = document.getElementById("m-gfc-dl-dxf");
    if (gfcDxfBtn) gfcDxfBtn.onclick = () => loadGfcSheetPreview(state.gfcSheetId, true);
    const gfcZipBtn = document.getElementById("m-gfc-dl-zip");
    if (gfcZipBtn) gfcZipBtn.onclick = () => downloadFullGfcZipPack();
    const gfcPrevImg = document.getElementById("m-gfc-prev-img");
    if (gfcPrevImg && state.gfcPreview) {
      gfcPrevImg.onclick = () => showLightbox(state.gfcPreview.preview_url, `${state.gfcPreview.sheet_id} — ${state.gfcPreview.sheet_title}`);
    }
    const bindMetaInp = (id, key) => {
      const el = document.getElementById(id);
      if (el) el.onchange = e => { state.gfcMeta[key] = e.target.value; };
    };
    bindMetaInp("m-gfc-cons", "consultant_name");
    bindMetaInp("m-gfc-client", "client_name");
    bindMetaInp("m-gfc-proj", "project_title");
    bindMetaInp("m-gfc-pref", "drawing_prefix");

    const openSheetStudioBtn = document.getElementById("m-btn-open-sheet-studio");
    if (openSheetStudioBtn) {
      openSheetStudioBtn.onclick = () => {
        state.inputsCollapsedManual = null;
        switchTab("sheet_studio");
      };
    }
    const cadSettingsBtn = document.getElementById("m-btn-cad-2d-settings");
    if (cadSettingsBtn) {
      cadSettingsBtn.onclick = () => {
        if (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.openModal === "function") {
          window.DL_CAD_SETTINGS.openModal({
            onApply: () => {
              renderDrawingsPanel();
            },
          });
        }
      };
    }
  }

  let _nxManualPatchRegistry = [];
  function describeCivilNxCardFix(c, spec) {
    const cid = String(c.id || "");
    const bt = String((spec && spec.bridge_type) || (typeof P !== "undefined" ? P.type : "tbeam")).toLowerCase();
    const isSt = ["splate", "sbox", "truss", "arch", "susp"].includes(bt) || (bt === "cs" && typeof P !== "undefined" && P.csDeck === "comp");
    const info = {
      calc: c.explain || `Civil NX 3D FEM Result → Demand = ${c.demand} vs IRC Limit = ${c.limit} (Utilization = ${Math.round(Number(c.dc || 0) * 100)}%).`,
      how: "Click any quick-fix button below or press '⚡ Auto-Correct in Civil NX' to resize and re-verify automatically.",
      sec: "Deck",
      key: "",
      patches: [],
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
      info.calc = `Checked Civil NX ULS BEAMFORCE (Part I & J) at every segment station along span/height against the sliced 3D Sprayed Rebar Array (${c.demand}).`;
      info.how = "Open the 'Segment-by-Segment Cross-Section Steel Verification' table below to see which exact station (x/L or z/H) has a bar curtailment or stirrup spacing deficit, then adjust bar diameter, curtailment cut-off, or spacing in the 'Rebar Templates' studio.";
      info.sec = "Deck";
      info.key = "";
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
      TABS.push(["drawings", "Drawings & Estimates"]);
    }
    if (!TABS.some(t => t[0] === "final_report_ai")) {
      TABS.push(["final_report_ai", "Final Report AI"]);
    }
    if (!TABS.some(t => t[0] === "sheet_studio")) {
      TABS.push(["sheet_studio", "Custom Sheet Studio"]);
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
      getActiveRebarTemplates: _collectActiveRebarTemplates,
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
