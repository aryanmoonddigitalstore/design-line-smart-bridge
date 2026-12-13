/* Dual-Stage Transparent Concrete & Steel Check + Correction Panel (v6.56.0 — K-177 & K-180).
 *
 * Mounts transparently at TWO stages:
 *   1. Stage 1 (Preliminary Design — inside Checks tab)
 *   2. Stage 2 (Post-MIDAS Civil NX Output — inside MIDAS tab)
 *
 * Features:
 *   - K-177: MIDAS Civil NX Direct IRC:112 Ast_req Primary Vetting Source (upload .CSV/.XLSX/.JSON
 *            or auto-read from live MIDAS run), with clear Vetted vs Fallback badge.
 *   - K-180: Concrete + Steel BOTH checked transparently with PRE-FILLED EDITABLE INPUTS
 *            (auto-recommended safe value ready for 1-click Apply, OR edit any Dia/Spacing/Dimension freely).
 *   - Full Auto-Cascade Propagation: Applying Concrete or Steel updates P, 3D Bridge, 3D Rebar Studio,
 *     Paired 2D Sheets, BBS, Estimate, Checks, and refreshes the board live.
 */
(function () {
  "use strict";

  const _state = {
    prelim: { data: null, loading: false, error: "", subTab: "all", steelFilter: "ALL", compFilter: "ALL", applyingId: "" },
    post_midas: { data: null, loading: false, error: "", subTab: "all", steelFilter: "ALL", compFilter: "ALL", applyingId: "" },
  };

  const _hosts = { prelim: null, post_midas: null };
  const _reqSeq = { prelim: 0, post_midas: 0 };

  function _resolveHost(stageKey) {
    const key = stageKey === "post_midas" ? "post_midas" : "prelim";
    let h = _hosts[key];
    if (!h || !document.body.contains(h)) {
      h = document.getElementById(key === "post_midas" ? "dl-dual-check-midas" : "dl-dual-check-prelim") || null;
      if (h) _hosts[key] = h;
    }
    return h;
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function _getLiveP() {
    let out = {};
    try {
      if (typeof P !== "undefined" && P && typeof P === "object") out = Object.assign({}, P);
    } catch (_) {}
    if (!Object.keys(out).length && window.P && typeof window.P === "object") out = Object.assign({}, window.P);
    // Attach true Stage-1 calculated superstructure & substructure dims so Checks & Steel Board never show stale values!
    try {
      const r = window._dlLastRes || (typeof lastRes !== "undefined" ? lastRes : null);
      const S = r && r.S ? r.S : null;
      if (S) {
        if (Number(S.Dsup || S.D) > 0) out._liveS_D = Number(S.Dsup || S.D);
        if (Number(S.Dg) > 0) out._liveS_Dg = Number(S.Dg);
        if (Number(S.ds) > 0) out._liveS_ds = Number(S.ds);
        if (Number(S.bw) > 0) out._liveS_bw = Number(S.bw);
        if (Number(S.nG) > 0) out._liveS_nG = Number(S.nG);
        if (Number(S.nStr) > 0) out._liveS_nStr = Number(S.nStr);
        if (S.steelGrade) out._liveS_steelGrade = String(S.steelGrade);
        const secS = S.sec || S;
        if (Number(secS.hw) > 0) out._liveS_hw = Number(secS.hw);
        if (Number(secS.tw) > 0) out._liveS_tw_mm = Math.round(Number(secS.tw) < 0.2 ? Number(secS.tw) * 1000 : Number(secS.tw));
        if (Number(secS.bft) > 0) out._liveS_bft_mm = Math.round(Number(secS.bft) < 5 ? Number(secS.bft) * 1000 : Number(secS.bft));
        if (Number(secS.tft) > 0) out._liveS_tft_mm = Math.round(Number(secS.tft) < 0.2 ? Number(secS.tft) * 1000 : Number(secS.tft));
        if (Number(secS.bfb) > 0) out._liveS_bfb_mm = Math.round(Number(secS.bfb) < 5 ? Number(secS.bfb) * 1000 : Number(secS.bfb));
        if (Number(secS.tfb) > 0) out._liveS_tfb_mm = Math.round(Number(secS.tfb) < 0.2 ? Number(secS.tfb) * 1000 : Number(secS.tfb));
      }
      const pier = r && r.pier ? r.pier : null;
      if (pier) {
        if (pier.best && Number(pier.best.d) > 0) out._livePierD = Number(pier.best.d);
        if (Number((pier.best && pier.best.hcol) || pier.H) > 0) out._livePierH = Number((pier.best && pier.best.hcol) || pier.H);
        if (Number(pier.capD) > 0) out._liveCapD = Number(pier.capD);
        if (pier.fnd && Number(pier.fnd.tc || pier.fnd.t) > 0) out._liveFndD = Number(pier.fnd.tc || pier.fnd.t);
      }
      const ab = r && r.ab ? r.ab : null;
      if (ab) {
        if (Number(ab.H) > 0) out._liveAbH = Number(ab.H);
        if (Number(ab.ts) > 0) out._liveAbT = Number(ab.ts);
        if (!out._liveFndD && ab.f && Number(ab.f.tc || ab.f.t) > 0) out._liveFndD = Number(ab.f.tc || ab.f.t);
      }
    } catch (_) {}
    return out;
  }

  function _getActiveMidasRun() {
    if (window.DL_MIDAS && typeof window.DL_MIDAS.getActiveRun === "function") {
      try { return window.DL_MIDAS.getActiveRun() || null; } catch (_) {}
    }
    if (window._dlLastMidasRun && typeof window._dlLastMidasRun === "object") return window._dlLastMidasRun;
    return null;
  }

  function _getStage1Checks() {
    try {
      if (window._dlLastRes && Array.isArray(window._dlLastRes.checks)) return window._dlLastRes.checks;
      if (typeof lastRes !== "undefined" && lastRes && Array.isArray(lastRes.checks)) return lastRes.checks;
    } catch (_) {}
    return [];
  }

  function _getStudioOverrides() {
    try {
      if (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.getLiveStudioOverrideMap === "function") {
        return window.DL_REBAR_STUDIO.getLiveStudioOverrideMap() || {};
      }
    } catch (_) {}
    return {};
  }

  async function _applyConcreteCascade(patch) {
    if (!patch || typeof patch !== "object") return;
    const liveP = _getLiveP();
    const cleanPatch = {};
    const STRING_KEYS = new Set(["steelGrade", "rebarGrade", "exposure", "foundPier", "foundAbut", "found"]);
    const STEEL_PLATE_KEYS = ["stWebThkMm", "stTopFlgWMm", "stTopFlgThkMm", "stBotFlgWMm", "stBotFlgThkMm"];
    Object.keys(patch).forEach(k => {
      const v = patch[k];
      if (typeof v === "boolean") cleanPatch[k] = v;
      else if (STRING_KEYS.has(k) && typeof v === "string" && v.trim()) cleanPatch[k] = v.trim();
      else if (v !== "" && v != null && !Number.isNaN(Number(v))) cleanPatch[k] = Number(v);
    });
    if (STEEL_PLATE_KEYS.some(k => cleanPatch[k] != null)) {
      cleanPatch.steelSecAuto = false;
    }
    // K-245 (v6.88.0): Sync concrete dimension aliases & disable auto-locks so Stage-1, 3D & next MIDAS pass all receive the edit!
    if (cleanPatch.pierD != null && cleanPatch.pColD == null) cleanPatch.pColD = cleanPatch.pierD;
    if (cleanPatch.pColD != null && cleanPatch.pierD == null) cleanPatch.pierD = cleanPatch.pColD;
    if (cleanPatch.abT != null && cleanPatch.abutT == null) cleanPatch.abutT = cleanPatch.abT;
    if (cleanPatch.abutT != null && cleanPatch.abT == null) cleanPatch.abT = cleanPatch.abutT;
    if (cleanPatch.pfN != null || cleanPatch.pfD != null || cleanPatch.pfT != null || cleanPatch.pfLen != null || cleanPatch.pfB != null || cleanPatch.pfL != null) {
      cleanPatch.pfAuto = false;
    }
    if (cleanPatch.afN != null || cleanPatch.afD != null || cleanPatch.afT != null || cleanPatch.afLen != null || cleanPatch.afB != null || cleanPatch.afL != null) {
      cleanPatch.afAuto = false;
    }
    const _pileOptForDia = dVal => (dVal <= 1.05 ? "pile10" : (dVal <= 1.35 ? "pile12" : (dVal <= 1.70 ? "pile15" : "pile20")));
    const _curFP = String(liveP.foundPier || liveP.found || "auto").toLowerCase();
    const _curFA = String(liveP.foundAbut || liveP.found || "auto").toLowerCase();
    if (cleanPatch.pfD != null && cleanPatch.foundPier == null && (_curFP.includes("pile") || _curFP === "auto")) {
      cleanPatch.foundPier = _pileOptForDia(Number(cleanPatch.pfD));
    }
    if (cleanPatch.afD != null && cleanPatch.foundAbut == null && (_curFA.includes("pile") || _curFA === "auto")) {
      cleanPatch.foundAbut = _pileOptForDia(Number(cleanPatch.afD));
    }
    // Sync single-span abutment pile overrides when user edits pfN / pfD
    if (Number(liveP.spans || 1) <= 1) {
      if (cleanPatch.pfN != null && cleanPatch.afN == null) { cleanPatch.afN = cleanPatch.pfN; cleanPatch.afAuto = false; }
      if (cleanPatch.pfD != null && cleanPatch.afD == null) {
        cleanPatch.afD = cleanPatch.pfD;
        cleanPatch.afAuto = false;
        if (cleanPatch.foundAbut == null && (_curFA.includes("pile") || _curFA === "auto")) {
          cleanPatch.foundAbut = _pileOptForDia(Number(cleanPatch.pfD));
        }
      }
    }
    // K-198 / K-202: Applying Overall Superstructure Depth (Dman / dOv) switches Stage-1 to manual depth (dAuto=false)
    // and sets Dman + dOv cleanly without leaving a stale P.girderDepth (all 3 PSC engines derive Dg = D_overall - ds automatically!).
    if (cleanPatch.Dman != null || cleanPatch.dOv != null) {
      const dOvVal = Number(cleanPatch.Dman != null ? cleanPatch.Dman : cleanPatch.dOv);
      cleanPatch.dAuto = false;
      cleanPatch.Dman = dOvVal;
      cleanPatch.dOv = dOvVal;
      try { if (typeof P !== "undefined" && P) delete P.girderDepth; if (window.P) delete window.P.girderDepth; } catch (_) {}
    }
    if (cleanPatch.ds != null) {
      cleanPatch.midasDsOv = Number(cleanPatch.ds);
      try { if (typeof P !== "undefined" && P) delete P.girderDepth; if (window.P) delete window.P.girderDepth; } catch (_) {}
    }
    if (!Object.keys(cleanPatch).length) return;

    // 1. Apply to live P & UI controls via existing Stage-1 / MIDAS patchers
    if (window.DL_STAGE1 && typeof window.DL_STAGE1.applyPatch === "function") {
      window.DL_STAGE1.applyPatch(cleanPatch);
    } else if (window.DL_BRIDGE && typeof window.DL_BRIDGE.applySetuPatch === "function") {
      window.DL_BRIDGE.applySetuPatch(cleanPatch);
    } else if (typeof window.applySetuPatch === "function") {
      window.applySetuPatch(cleanPatch);
    } else {
      try {
        if (typeof P !== "undefined" && P) Object.assign(P, cleanPatch);
        if (window.P) Object.assign(window.P, cleanPatch);
      } catch (_) {}
      Object.keys(cleanPatch).forEach(k => {
        if (typeof window.setP === "function") {
          try { window.setP(k, cleanPatch[k]); } catch (_) {}
        }
        const el = document.getElementById(k) || document.querySelector(`[data-k="${k}"]`);
        if (el) {
          if (el.type === "checkbox") el.checked = Boolean(cleanPatch[k]);
          else el.value = String(cleanPatch[k]);
          el.dispatchEvent(new Event("change", { bubbles: true }));
        }
      });
      if (typeof window.calc === "function") window.calc();
      else if (typeof calc === "function") calc();
      if (typeof window.renderBody === "function") window.renderBody();
      else if (typeof renderBody === "function") renderBody();
    }

    // 2. Cascade to 3D Rebar Studio, Main 3D Viewer & Paired 2D Sheets
    try {
      if (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.notifyCascadeChange === "function") {
        window.DL_REBAR_STUDIO.notifyCascadeChange("concrete", cleanPatch);
      }
    } catch (_) {}
    try {
      if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
        window.DL_3D.refresh();
      }
    } catch (_) {}
    try {
      window.dispatchEvent(new CustomEvent("dl:context-changed", { detail: { kind: "concrete", patch: cleanPatch } }));
    } catch (_) {}
    try {
      if (window.DL_TEMPLATE_BUNDLE_MGR && typeof window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible === "function") {
        window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible();
      }
    } catch (_) {}

    if (typeof window.toast === "function") {
      const summary = Object.entries(cleanPatch).map(([k, v]) => `${k}=${v}`).join(", ");
      window.toast(`✓ Applied concrete change (${summary}) — 3D, Rebar, Paired 2D Sheets & Checks auto-updated!`);
    }

    // 3. Re-fetch both mounted check panels immediately so user sees FAIL -> PASS live
    await refreshStage("prelim");
    await refreshStage("post_midas");
  }

  async function _applySteelCascade(decisions, stageKey) {
    if (!Array.isArray(decisions) || !decisions.length) return;
    const st = _state[stageKey];
    // Supersede any in-flight stale pre-Apply board fetches immediately
    _reqSeq.prelim++;
    _reqSeq.post_midas++;
    st.applyingId = decisions.length === 1 ? (decisions[0].row_id || "one") : "__ALL__";
    _renderHost(stageKey);
    try {
      const resp = await fetch("/api/rebar-studio/apply-bar-decision", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          decisions,
          studio_overrides: _getStudioOverrides(),
        }),
      });
      const out = await resp.json();
      if (!resp.ok || !out.ok) throw new Error(out.detail || "Failed to apply steel change");

      // K-213 / K-234: Refresh REAL client rebar store (DL_REBAR) + clear stale manual mode + refresh board FIRST, then cascade 3D/2D!
      try {
        const pLive = (typeof P !== "undefined" && P) ? P : window.P;
        if (pLive && pLive.rebarTplCfg && Array.isArray(out.applied_components)) {
          out.applied_components.forEach(ac => {
            if (ac && ac.bridge_component && pLive.rebarTplCfg[ac.bridge_component]) {
              pLive.rebarTplCfg[ac.bridge_component] = { mode: "auto", templateId: "", customSizing: false };
            }
          });
        }
      } catch (_) {}
      try {
        if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
          await window.DL_REBAR.loadServerTemplates({ skip3dRefresh: true });
        }
      } catch (_) {}
      try {
        if (typeof window.calc === "function") window.calc();
        else if (typeof calc === "function") calc();
      } catch (_) {}

      st.applyingId = "";
      await Promise.all([refreshStage("prelim"), refreshStage("post_midas")]);

      try {
        if (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.notifyCascadeChange === "function") {
          window.DL_REBAR_STUDIO.notifyCascadeChange("steel", out);
        }
      } catch (_) {}
      try {
        if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
          window.DL_3D.refresh();
        }
      } catch (_) {}
      try {
        window.dispatchEvent(new CustomEvent("dl:context-changed", { detail: { kind: "steel", applied: out.applied_changes || [] } }));
      } catch (_) {}
      try {
        if (window.DL_TEMPLATE_BUNDLE_MGR && typeof window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible === "function") {
          window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible();
        }
      } catch (_) {}

      if (typeof window.toast === "function") {
        const ch = (out.applied_changes || []).slice(0, 2).join("; ");
        window.toast(`✓ Applied steel update (${ch || out.applied_count + " bar(s)"}) — 3D, Paired 2D Sheets & BBS synced!`);
      }
    } catch (err) {
      st.applyingId = "";
      st.error = String(err && err.message || err);
      _renderHost(stageKey);
    }
  }

  async function _uploadMidasDesignAst(file, stageKey) {
    if (!file) return;
    const st = _state[stageKey];
    st.loading = true;
    st.error = "";
    _renderHost(stageKey);
    try {
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let bin = "";
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      const b64 = btoa(bin);
      const Pobj = _getLiveP();
      const resp = await fetch("/api/midas/import-design-ast", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: file.name,
          content_b64: b64,
          bridge_type: String(Pobj.type || ""),
        }),
      });
      const out = await resp.json();
      if (!resp.ok || !out.ok) throw new Error(out.detail || "Could not parse MIDAS Design Ast file");
      if (typeof window.toast === "function") {
        window.toast(`✓ Imported MIDAS Civil NX IRC:112 Ast_req for ${(out.imported_components || []).length} component(s)!`);
      }
      await refreshStage("prelim");
      await refreshStage("post_midas");
    } catch (err) {
      st.loading = false;
      st.error = String(err && err.message || err);
      _renderHost(stageKey);
    }
  }

  async function _clearMidasDesignAst(stageKey) {
    try {
      await fetch("/api/midas/design-ast", { method: "DELETE" });
      if (typeof window.toast === "function") window.toast("Cleared uploaded MIDAS Ast_req — reverted to Preliminary IRC:112 fallback.");
      await refreshStage("prelim");
      await refreshStage("post_midas");
    } catch (_) {}
  }

  async function refreshStage(stageKey) {
    const key = stageKey === "post_midas" ? "post_midas" : "prelim";
    const host = _resolveHost(key);
    if (!host) return;
    const seq = ++_reqSeq[key];
    const st = _state[key];
    st.loading = true;
    st.error = "";
    _renderHost(key);

    try {
      const resp = await fetch("/api/rebar-studio/bar-decision-board", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          stage: key === "post_midas" ? "post_midas" : "preliminary",
          P: _getLiveP(),
          active_run: key === "post_midas" ? _getActiveMidasRun() : null,
          stage1_checks: _getStage1Checks(),
          studio_overrides: _getStudioOverrides(),
        }),
      });
      const data = await resp.json();
      if (seq !== _reqSeq[key]) return;
      if (!resp.ok || !data.ok) throw new Error(data.detail || "Failed to load check board");
      st.data = data;
      st.loading = false;
      _renderHost(key);
    } catch (err) {
      if (seq !== _reqSeq[key]) return;
      st.loading = false;
      st.error = String(err && err.message || err);
      _renderHost(key);
    }
  }

  function _renderHost(stageKey) {
    const host = _resolveHost(stageKey);
    if (!host) return;
    const st = _state[stageKey];
    const isMidas = stageKey === "post_midas";
    const data = st.data;
    const cc = data && data.concrete_checks ? data.concrete_checks : null;
    const sum = data && data.summary ? data.summary : null;
    const mast = data && data.midas_ast_status ? data.midas_ast_status : null;

    const stageBadge = isMidas
      ? `<span class="dl-dc-stage-pill is-midas">STAGE 2 · POST-MIDAS CIVIL NX CHECK</span>`
      : `<span class="dl-dc-stage-pill is-prelim">STAGE 1 · PRELIMINARY DESIGN CHECK</span>`;

    let vettingPill = "";
    if (mast && mast.using_midas_vetted_ast) {
      vettingPill = `<span class="dl-dc-vet-pill is-vetted">✓ Vetting Source: MIDAS Civil NX IRC:112 Design (${esc(mast.filename || "Live API")})</span>`;
    } else if (isMidas && mast && (mast.using_midas_fea_forces || mast.has_live_midas_run)) {
      vettingPill = `<span class="dl-dc-vet-pill is-vetted">✓ Post-MIDAS Source: Live MIDAS Civil NX 3D FEA (${(mast.fea_verified_components || []).length} Component(s) Checked)</span>`;
    } else if (isMidas) {
      vettingPill = `<span class="dl-dc-vet-pill is-fallback">⚠ Awaiting MIDAS Run — Run Civil NX Verification above or Import MIDAS Ast_req (showing Preliminary IRC estimate)</span>`;
    } else {
      vettingPill = `<span class="dl-dc-vet-pill is-fallback">ℹ Stage-1 Preliminary Check (${cc && cc.is_steel_superstructure ? "IRC:22 / IRC:24 / IS:800 + IRC:112 / IRC:78" : "IRC:112 / IRC:6 / IRC:78"})</span>`;
    }

    const sec1Title = (cc && cc.is_steel_superstructure)
      ? "🏗️ Concrete & Structural Steel Checks"
      : "🧱 Concrete Checks";

    let html = `<div class="dl-dc-panel" data-dc-stage="${esc(stageKey)}">
      <div class="dl-dc-hdr">
        <div class="dl-dc-hdr-left">
          ${stageBadge}
          <h4 class="dl-dc-title">Transparent Concrete, Structural Steel &amp; Rebar Check Panel</h4>
          <div class="dl-dc-sub">Every check before &amp; after MIDAS is transparent. Input boxes are <b>pre-filled with auto-recommended safe values</b> — click <b>Apply</b> directly OR edit any dimension, steel grade/plate, bar dia, or spacing freely. All 3D, Paired 2D Sheets, BBS &amp; Checks auto-update.</div>
        </div>
        <div class="dl-dc-hdr-actions">
          <input type="file" class="dl-dc-ast-file" accept=".csv,.xlsx,.xlsm,.json" style="display:none"/>
          <button type="button" class="m-btn sm dl-dc-btn-import-ast" style="border-color:#0f766e;color:#0f766e;font-weight:700" title="Import MIDAS Civil NX IRC:112 RC/PSC Design Result Table (.CSV / .XLSX / .JSON)">📥 Import MIDAS Ast_req</button>
          ${(mast && mast.has_uploaded_midas_ast) ? `<button type="button" class="m-btn sm dl-dc-btn-clear-ast" title="Clear uploaded MIDAS Ast_req">✕ Clear MIDAS Ast</button>` : ""}
          <button type="button" class="m-btn sm dl-dc-btn-refresh">↻ Refresh</button>
        </div>
      </div>

      <div class="dl-dc-source-bar">
        ${vettingPill}
        ${sum ? `<div class="dl-dc-kpis">
          ${sum.structural_steel_count > 0 ? `<span class="dl-dc-kpi ${sum.structural_steel_fail_count > 0 ? "is-fail" : "is-ok"}">Struct. Steel: ${sum.structural_steel_fail_count > 0 ? `${sum.structural_steel_fail_count} Fail` : "Safe"}</span>` : ""}
          <span class="dl-dc-kpi ${sum.concrete_fail_count > 0 ? "is-fail" : "is-ok"}">Member Checks: ${sum.concrete_fail_count > 0 ? `${sum.concrete_fail_count} Fail` : "All Safe"}</span>
          <span class="dl-dc-kpi ${sum.less_steel_count > 0 ? "is-fail" : "is-ok"}">Rebar Less: ${sum.less_steel_count}</span>
          <span class="dl-dc-kpi is-warn">Rebar More: ${sum.more_steel_count}</span>
          <span class="dl-dc-kpi is-ok">Optimal: ${sum.optimal_count}</span>
        </div>` : ""}
      </div>`;

    if (st.error) {
      html += `<div class="dl-dc-err">⚠ ${esc(st.error)}</div>`;
    }
    if (st.loading && !data) {
      html += `<div class="dl-dc-loading">⏳ Checking Concrete dimensions &amp; every active component's Steel bars...</div></div>`;
      host.innerHTML = html;
      _bindHostEvents(stageKey);
      return;
    }
    if (!data) {
      html += `<div class="dl-dc-loading"><button type="button" class="m-btn sm primary dl-dc-btn-refresh">▶ Run Concrete &amp; Steel Check</button></div></div>`;
      host.innerHTML = html;
      _bindHostEvents(stageKey);
      return;
    }

    // Sub-tab selector: All | Concrete | Steel
    const cFail = cc ? cc.summary.fail_count : 0;
    const sLess = sum ? sum.less_steel_count : 0;
    const sMore = sum ? sum.more_steel_count : 0;
    html += `<div class="dl-dc-tabs">
      <button type="button" class="dl-dc-tab ${st.subTab === "all" ? "is-on" : ""}" data-dc-sub="all">All Checks (Member + Rebar)</button>
      <button type="button" class="dl-dc-tab ${st.subTab === "concrete" ? "is-on" : ""}" data-dc-sub="concrete">${sec1Title} (${cc ? cc.rows.length : 0}${cFail ? ` · ${cFail} Fail` : ""})</button>
      <button type="button" class="dl-dc-tab ${st.subTab === "steel" ? "is-on" : ""}" data-dc-sub="steel">🔩 Bar-by-Bar Rebar (${data.rows.length}${sLess ? ` · ${sLess} Less` : ""}${sMore ? ` · ${sMore} More` : ""})</button>
    </div>`;

    // =========================================================================
    // PART 1: CONCRETE & STRUCTURAL STEEL MEMBER CHECK TABLE (PRE-FILLED EDITABLE)
    // =========================================================================
    if (st.subTab === "all" || st.subTab === "concrete") {
      const cRows = (cc && Array.isArray(cc.rows)) ? cc.rows : [];
      html += `<div class="dl-dc-sec">
        <div class="dl-dc-sec-hdr">
          <span>${sec1Title}, Dimensions, Grades &amp; Stability (${cRows.length} Checks)</span>
          <span class="dl-dc-sec-note">Edit any pre-filled value or click Apply directly — cascades automatically to 3D, Rebar, 2D &amp; Checks.</span>
        </div>
        <div class="dl-dc-table-wrap">
          <table class="dl-dc-table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Component &amp; Check</th>
                <th>Demand vs Capacity</th>
                <th>Transparent Decision</th>
                <th>Editable Values (Pre-Filled) &amp; Apply</th>
              </tr>
            </thead>
            <tbody>
              ${cRows.map(r => {
                const isStRow = r.category === "structural_steel";
                const badge = r.status === "FAIL"
                  ? `<span class="dl-dc-pill is-fail">🔴 FAIL</span>`
                  : (r.status === "EXCESS" ? `<span class="dl-dc-pill is-warn">🟡 EXCESS</span>` : `<span class="dl-dc-pill is-ok">🟢 SAFE</span>`);
                const fieldsHtml = (r.editable_fields || []).map(f => {
                  const isStr = f.value_type === "string" || (Array.isArray(f.options) && f.options.some(o => Number.isNaN(Number(o))));
                  if (f.type === "select" && Array.isArray(f.options)) {
                    const pfx = f.prefix != null ? String(f.prefix) : (isStr ? "" : "M");
                    return `<label class="dl-dc-inp-grp"><span>${esc(f.label)}</span>
                      <select class="dl-dc-inp" data-cf-key="${esc(f.key)}" data-cf-type="${isStr ? "string" : "number"}">
                        ${f.options.map(opt => {
                          const isSel = isStr ? (String(opt) === String(f.recommended_value)) : (Number(opt) === Number(f.recommended_value));
                          return `<option value="${esc(opt)}" ${isSel ? "selected" : ""}>${esc(pfx)}${esc(opt)}</option>`;
                        }).join("")}
                      </select>
                    </label>`;
                  }
                  return `<label class="dl-dc-inp-grp"><span>${esc(f.label)}</span>
                    <input type="number" class="dl-dc-inp" data-cf-key="${esc(f.key)}" data-cf-type="number" value="${esc(f.recommended_value)}" min="${esc(f.min)}" max="${esc(f.max)}" step="${esc(f.step)}" style="width:74px"/>
                  </label>`;
                }).join("");
                const subPills = Array.isArray(r.sub_checks) && r.sub_checks.length
                  ? `<div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:4px">${r.sub_checks.map(sc => `<span class="dl-dc-micro" style="padding:1px 5px;border-radius:4px;border:1px solid ${sc.status === "FAIL" ? "#ef4444" : "#cbd5e1"};color:${sc.status === "FAIL" ? "#b91c1c" : "var(--ink2)"}">${esc(sc.name)}: ${(Number(sc.dc || 0) * 100).toFixed(0)}%</span>`).join("")}</div>`
                  : "";
                return `<tr class="dl-dc-row-${esc(String(r.status || "ok").toLowerCase())}" data-conc-row="${esc(r.row_id)}">
                  <td>${badge}<div class="dl-dc-micro">D/C ${Number(r.dc || 0).toFixed(2)}</div>${isStRow ? `<div class="dl-dc-micro" style="color:#0369a1;font-weight:700">🏗️ STEEL</div>` : ""}</td>
                  <td><b>${esc(r.component_name)}</b><div class="dl-dc-micro">${esc(r.check_name)}</div><div class="dl-dc-src">${esc(r.source_label)}</div></td>
                  <td class="mono" style="font-size:11px"><div>${esc(r.demand_text)}</div><div style="color:var(--ink2)">${esc(r.capacity_text)}</div></td>
                  <td style="font-size:11.5px;line-height:1.4">${esc(r.statement)}${subPills}<div class="dl-dc-cascade">⚡ ${esc(r.cascade_note)}</div></td>
                  <td>
                    <div class="dl-dc-edit-box">
                      ${fieldsHtml}
                      <button type="button" class="m-btn sm ${r.status === "FAIL" ? "primary" : ""} dl-dc-apply-conc">✓ Apply</button>
                    </div>
                  </td>
                </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
      </div>`;
    }

    // =========================================================================
    // PART 2: BAR-BY-BAR STEEL CHECK TABLE (PRE-FILLED EDITABLE DIA + SPACING)
    // =========================================================================
    if (st.subTab === "all" || st.subTab === "steel") {
      const allRows = Array.isArray(data.rows) ? data.rows : [];
      const comps = Array.isArray(data.components) ? data.components : [];
      const filtered = allRows.filter(r => {
        if (st.steelFilter !== "ALL" && r.status !== st.steelFilter) return false;
        const rCompKey = r.bridge_component || r.component;
        if (st.compFilter !== "ALL" && rCompKey !== st.compFilter && r.component !== st.compFilter) return false;
        if (st.compFilter === "cross_girder" && r.bridge_component === "cross_girder_int") return false;
        return true;
      });
      const actionableCount = allRows.filter(r => (r.status === "LESS" || r.status === "MORE") && r.proposed_action).length;

      html += `<div class="dl-dc-sec">
        <div class="dl-dc-sec-hdr">
          <span>🔩 2. All-Components Bar-by-Bar Steel Check (${filtered.length} of ${allRows.length} Bars)</span>
          <div class="dl-dc-filters">
            <button type="button" class="dl-dc-fpill ${st.steelFilter === "ALL" ? "is-on" : ""}" data-dc-sf="ALL">All (${allRows.length})</button>
            <button type="button" class="dl-dc-fpill ${st.steelFilter === "LESS" ? "is-on" : ""}" data-dc-sf="LESS">🔴 Less (${sum.less_steel_count})</button>
            <button type="button" class="dl-dc-fpill ${st.steelFilter === "MORE" ? "is-on" : ""}" data-dc-sf="MORE">🟡 More (${sum.more_steel_count})</button>
            <button type="button" class="dl-dc-fpill ${st.steelFilter === "OPTIMAL" ? "is-on" : ""}" data-dc-sf="OPTIMAL">🟢 Optimal (${sum.optimal_count})</button>
            <select class="dl-dc-comp-sel">
              <option value="ALL">All Components (${comps.length})</option>
              ${comps.map(c => {
                const cKey = c.bridge_component || c.component;
                return `<option value="${esc(cKey)}" ${st.compFilter === cKey ? "selected" : ""}>${esc(c.component_name)}</option>`;
              }).join("")}
            </select>
            ${actionableCount > 0 ? `<button type="button" class="m-btn sm primary dl-dc-apply-all-steel" ${st.applyingId ? "disabled" : ""}>⚡ Apply All Recommended (${actionableCount})</button>` : ""}
          </div>
        </div>
        <div class="dl-dc-table-wrap">
          <table class="dl-dc-table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Component &amp; Bar (3D Colour · Code)</th>
                <th>Current &amp; Ast (Prov / Req)</th>
                <th>Transparent Decision Statement</th>
                <th>Editable Dia &amp; Spacing/Nos (Pre-Filled) · Apply</th>
              </tr>
            </thead>
            <tbody>
              ${filtered.map(r => {
                const ed = r.editable_defaults || {};
                const pill = r.status === "LESS"
                  ? `<span class="dl-dc-pill is-fail">🔴 LESS</span>`
                  : (r.status === "MORE"
                    ? `<span class="dl-dc-pill is-warn">🟡 MORE</span>`
                    : (r.status === "LOCKED" ? `<span class="dl-dc-pill">🔒 PT</span>` : `<span class="dl-dc-pill is-ok">🟢 OPTIMAL</span>`));
                const srcTag = r.ast_vetted
                  ? `<span class="dl-dc-src is-vetted">✓ ${esc(r.force_source)}</span>`
                  : `<span class="dl-dc-src">${esc(r.force_source)}</span>`;
                const isBusy = st.applyingId === r.row_id || st.applyingId === "__ALL__";
                const mz = r.mid_zone_check;
                const mzHtml = mz
                  ? `<div class="dl-dc-micro" style="color:${mz.status === "FAIL" ? "#b91c1c" : "var(--ink2)"}">Mid @${esc(mz.mid_pitch_mm)} c/c: ${Number(mz.asv_mid_prov || 0).toFixed(0)}/${Number(mz.asv_mid_req || 0).toFixed(0)} (D/C ${Number(mz.dc_mid || 0).toFixed(2)})</div>`
                  : "";
                const errWarns = (r.compliance_warnings || []).filter(w => w && w.severity === "error" && w.code !== "LOCKED_PT" && w.code !== "BELOW_REQUIRED_STEEL");
                const warnHtml = errWarns.length
                  ? `<div style="margin-top:3px;display:flex;flex-wrap:wrap;gap:3px">${errWarns.map(w => `<span style="font-size:10px;padding:1px 5px;border-radius:4px;background:#fef2f2;color:#b91c1c;border:1px solid #fca5a5" title="${esc(w.message)}">⚠ ${esc(w.code)}</span>`).join("")}</div>`
                  : "";
                const midEditHtml = (!ed.locked && ed.edit_kind === "stirrup" && ed.rec_mid_pitch_mm != null)
                  ? `<label class="dl-dc-inp-grp"><span>Mid c/c</span>
                      <input type="number" class="dl-dc-inp dl-dc-bar-mid" value="${esc(ed.rec_mid_pitch_mm)}" min="50" max="300" step="5" style="width:58px"/>
                    </label>`
                  : "";
                const editControls = ed.locked
                  ? `<span class="dl-dc-micro">PT Tendon Locked</span>`
                  : `<div class="dl-dc-edit-box">
                      <label class="dl-dc-inp-grp"><span>Dia</span>
                        <select class="dl-dc-inp dl-dc-bar-dia">
                          ${(ed.allowed_dias || [8, 10, 12, 16, 20, 25, 28, 32]).map(d => `<option value="${d}" ${Number(d) === Number(ed.rec_dia_mm || r.current_dia_mm) ? "selected" : ""}>${d}Ø</option>`).join("")}
                        </select>
                      </label>
                      <label class="dl-dc-inp-grp"><span>${esc(ed.edit_kind === "stirrup" ? "End c/c" : (ed.qty_unit || "mm c/c"))}</span>
                        <input type="number" class="dl-dc-inp dl-dc-bar-qty" value="${esc(ed.rec_qty_or_spacing || r.current_qty_or_spacing)}" min="${esc(ed.min_qty_or_spacing || 50)}" max="${esc(ed.max_qty_or_spacing || 300)}" step="${esc(ed.step_qty_or_spacing || 5)}" style="width:62px"/>
                      </label>
                      ${midEditHtml}
                      <button type="button" class="m-btn sm ${r.status === "LESS" ? "primary" : ""}" data-dc-apply-bar="${esc(r.row_id)}" ${isBusy ? "disabled" : ""}>${isBusy ? "⏳" : "✓ Apply"}</button>
                    </div>`;
                return `<tr class="dl-dc-row-${esc(String(r.status || "ok").toLowerCase())}" data-bar-row="${esc(r.row_id)}">
                  <td>${pill}<div class="dl-dc-micro">D/C ${Number(r.dc || 0).toFixed(2)}</div></td>
                  <td>
                    <b>${esc(r.component_name)}</b>
                    <div class="dl-dc-micro">${esc(r.part_desc)}</div>
                    <div class="dl-dc-bar-id">
                      <span class="dl-dc-dot" style="background:${esc(r.color_hex)}"></span>
                      <span>${esc(r.color_name)}</span>
                      <span class="dl-dc-code">${esc(r.mark)}</span>
                    </div>
                  </td>
                  <td class="mono" style="font-size:11px">
                    <div><b>${esc(r.current_provision)}</b></div>
                    <div>Prov ${Number(r.ast_prov || 0).toFixed(0)} / Req ${Number(r.ast_req || 0).toFixed(0)} ${esc(r.unit)}</div>
                    ${mzHtml}
                    <div>${srcTag}</div>
                  </td>
                  <td style="font-size:11.5px;line-height:1.4">${esc(r.decision_statement)}${warnHtml}</td>
                  <td>${editControls}</td>
                </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
      </div>`;
    }

    html += `</div>`;
    host.innerHTML = html;
    _bindHostEvents(stageKey);
  }

  function _bindHostEvents(stageKey) {
    const host = _hosts[stageKey];
    if (!host) return;
    const st = _state[stageKey];

    const refBtn = host.querySelector(".dl-dc-btn-refresh");
    if (refBtn) refBtn.onclick = () => refreshStage(stageKey);

    const impBtn = host.querySelector(".dl-dc-btn-import-ast");
    const fileInp = host.querySelector(".dl-dc-ast-file");
    if (impBtn && fileInp) {
      impBtn.onclick = () => { fileInp.value = ""; fileInp.click(); };
      fileInp.onchange = () => {
        if (fileInp.files && fileInp.files[0]) _uploadMidasDesignAst(fileInp.files[0], stageKey);
      };
    }
    const clrBtn = host.querySelector(".dl-dc-btn-clear-ast");
    if (clrBtn) clrBtn.onclick = () => _clearMidasDesignAst(stageKey);

    host.querySelectorAll("[data-dc-sub]").forEach(btn => {
      btn.onclick = () => {
        st.subTab = btn.getAttribute("data-dc-sub") || "all";
        _renderHost(stageKey);
      };
    });

    host.querySelectorAll("[data-dc-sf]").forEach(btn => {
      btn.onclick = () => {
        st.steelFilter = btn.getAttribute("data-dc-sf") || "ALL";
        _renderHost(stageKey);
      };
    });

    const compSel = host.querySelector(".dl-dc-comp-sel");
    if (compSel) {
      compSel.onchange = () => {
        st.compFilter = compSel.value || "ALL";
        _renderHost(stageKey);
      };
    }

    // Concrete & Structural Steel Apply (reads user's exact edited input values — pre-filled with recommendation)
    host.querySelectorAll(".dl-dc-apply-conc").forEach(btn => {
      btn.onclick = () => {
        const tr = btn.closest("tr");
        if (!tr) return;
        const patch = {};
        tr.querySelectorAll("[data-cf-key]").forEach(inp => {
          const k = inp.getAttribute("data-cf-key");
          if (!k) return;
          const vType = inp.getAttribute("data-cf-type");
          patch[k] = (vType === "string") ? String(inp.value || "").trim() : Number(inp.value);
        });
        _applyConcreteCascade(patch);
      };
    });

    // Single Bar Steel Apply (reads user's exact edited Dia + Spacing/Count + Mid-Pitch from inputs!)
    host.querySelectorAll("[data-dc-apply-bar]").forEach(btn => {
      btn.onclick = () => {
        const rid = btn.getAttribute("data-dc-apply-bar");
        const row = (st.data && st.data.rows || []).find(x => x.row_id === rid);
        const tr = btn.closest("tr");
        if (!row || !tr) return;
        const diaEl = tr.querySelector(".dl-dc-bar-dia");
        const qtyEl = tr.querySelector(".dl-dc-bar-qty");
        const midEl = tr.querySelector(".dl-dc-bar-mid");
        const newDia = diaEl ? Number(diaEl.value) : row.current_dia_mm;
        const newQtyOrSp = qtyEl ? Number(qtyEl.value) : row.current_qty_or_spacing;
        const ed = row.editable_defaults || {};
        const act = { new_dia: newDia };
        if (ed.edit_kind === "count") act.new_count = newQtyOrSp;
        else act.new_spacing = newQtyOrSp;
        if (midEl && Number(midEl.value) >= 50) act.new_midPitchMm = Number(midEl.value);
        if (row.proposed_action && row.proposed_action.new_legs != null) act.new_legs = Number(row.proposed_action.new_legs);

        _applySteelCascade([{
          row_id: row.row_id,
          component: row.component,
          bridge_component: row.bridge_component,
          template_id: row.template_id,
          layer_id: row.layer_id,
          mark: row.mark,
          params_used: row.params_used,
          proposed_action: act,
        }], stageKey);
      };
    });

    // Apply All Recommended Steel
    const allBtn = host.querySelector(".dl-dc-apply-all-steel");
    if (allBtn) {
      allBtn.onclick = () => {
        const rows = (st.data && st.data.rows || []).filter(r => (r.status === "LESS" || r.status === "MORE") && r.proposed_action);
        if (!rows.length) return;
        _applySteelCascade(rows.map(r => ({
          row_id: r.row_id,
          component: r.component,
          bridge_component: r.bridge_component,
          template_id: r.template_id,
          layer_id: r.layer_id,
          mark: r.mark,
          params_used: r.params_used,
          proposed_action: r.proposed_action,
        })), stageKey);
      };
    }
  }

  function mount(hostEl, stageKey) {
    if (!hostEl) return;
    const key = stageKey === "post_midas" ? "post_midas" : "prelim";
    _hosts[key] = hostEl;
    _renderHost(key);
    refreshStage(key);
  }

  function scrollToPanel(stageKey, compFilter) {
    const key = stageKey === "post_midas" ? "post_midas" : "prelim";
    const st = _state[key];
    if (compFilter && st) {
      st.compFilter = String(compFilter);
      _renderHost(key);
    }
    const host = _hosts[key];
    if (host) {
      host.scrollIntoView({ behavior: "smooth", block: "start" });
      host.classList.add("dl-input-pulse");
      setTimeout(() => host.classList.remove("dl-input-pulse"), 2000);
    }
  }

  async function applyAllDeficits(stageKey, compFilter) {
    const key = stageKey === "post_midas" ? "post_midas" : "prelim";
    const st = _state[key];
    if (!st.data || !Array.isArray(st.data.rows)) {
      await refreshStage(key);
    }
    const rowsAll = (st.data && Array.isArray(st.data.rows)) ? st.data.rows : [];
    const wantComp = compFilter && compFilter !== "ALL" ? String(compFilter) : "";
    const lessRows = rowsAll.filter(r =>
      r.status === "LESS" && r.proposed_action && (!wantComp || r.component === wantComp || r.bridge_component === wantComp)
    );
    if (!lessRows.length) return { appliedCount: 0 };
    await _applySteelCascade(lessRows.map(r => ({
      row_id: r.row_id,
      component: r.component,
      bridge_component: r.bridge_component,
      template_id: r.template_id,
      layer_id: r.layer_id,
      mark: r.mark,
      params_used: r.params_used,
      proposed_action: r.proposed_action,
    })), key);
    return { appliedCount: lessRows.length };
  }

  window.DL_DUAL_CHECK_PANEL = {
    mount,
    refreshStage,
    refresh: () => { refreshStage("prelim"); refreshStage("post_midas"); },
    refreshAll: () => { refreshStage("prelim"); refreshStage("post_midas"); },
    applyConcreteCascade: _applyConcreteCascade,
    scrollToPanel,
    applyAllDeficits,
  };
})();
