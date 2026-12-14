/* Multi-Project Workspace (+ New Project, Switcher) & Complete Project Sharing by Email (K-156, v6.49.0).
 * Works seamlessly in BOTH Cloud Mode (authenticated user email) and Local Mode.
 */
(function () {
  "use strict";

  const LS_ACTIVE_PROJ = "dl_active_project_id_v1";

  const wsState = {
    activeProject: null,      // { id, name, owner_email, access_role, shares, ... }
    myProjects: [],
    sharedWithMe: [],
    currentUserEmail: "",
    saving: false,
    dirty: false,
    autoSaveTimer: null,
    bootstrapped: false,
  };

  // Fresh clean engineering starting templates per bridge type for `+ New Project`
  const BRIDGE_START_PRESETS = {
    psci:   { label: "PSC I-Girder (Default 16-Sheet Consultant Pack)", total: 45, spans: 1, width: 8.4, cw: 7.5, found: "open", foundAbut: "open", foundPier: "open", fckG: 50, fckD: 40, fckS: 35, zone: 4, sbcOv: 350, river: true },
    tbeam:  { label: "RCC T-Beam Girder Bridge",                        total: 36, spans: 2, width: 10.5, cw: 7.5, found: "open", foundAbut: "open", foundPier: "open", fckG: 35, fckD: 35, fckS: 35, zone: 4, sbcOv: 280, river: true },
    slab:   { label: "RCC Solid Slab Bridge",                           total: 12, spans: 1, width: 10.5, cw: 7.5, found: "open", foundAbut: "open", foundPier: "open", fckG: 35, fckD: 35, fckS: 35, zone: 4, sbcOv: 250, river: true },
    boxb:   { label: "RCC Box Culvert / Minor Bridge",                  total: 10, spans: 2, width: 12.0, cw: 7.5, found: "open", foundAbut: "open", foundPier: "open", fckG: 35, fckD: 35, fckS: 35, zone: 4, sbcOv: 200, river: true },
    box:    { label: "PSC Box Girder Bridge",                           total: 90, spans: 2, width: 12.0, cw: 7.5, found: "pile12", foundAbut: "pile12", foundPier: "pile12", fckG: 50, fckD: 45, fckS: 40, zone: 4, sbcOv: 300, river: true },
    splate: { label: "Steel Plate Composite Girder Bridge",             total: 60, spans: 2, width: 12.0, cw: 7.5, found: "open", foundAbut: "open", foundPier: "open", fckG: 40, fckD: 40, fckS: 35, zone: 4, sbcOv: 300, river: true },
    truss:  { label: "Steel Truss Bridge",                              total: 60, spans: 1, width: 10.5, cw: 7.5, found: "pile12", foundAbut: "pile12", foundPier: "pile12", fckG: 40, fckD: 40, fckS: 35, zone: 4, sbcOv: 300, river: true },
    arch:   { label: "Arch Bridge",                                     total: 80, spans: 1, width: 10.5, cw: 7.5, found: "open", foundAbut: "open", foundPier: "open", fckG: 45, fckD: 40, fckS: 40, zone: 4, sbcOv: 450, river: true },
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function showToast(msg) {
    if (typeof window.toast === "function") {
      try { window.toast(msg); return; } catch (_) {}
    }
    let t = document.getElementById("dl-pw-toast");
    if (!t) {
      t = document.createElement("div");
      t.id = "dl-pw-toast";
      t.style.cssText = "position:fixed;bottom:20px;left:50%;transform:translateX(-50%);z-index:100020;background:#0f2b46;color:#fff;padding:9px 18px;border-radius:999px;font:600 12.5px system-ui,sans-serif;box-shadow:0 8px 28px rgba(0,0,0,0.28);transition:opacity .2s";
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.style.opacity = "1";
    clearTimeout(t._tm);
    t._tm = setTimeout(() => { t.style.opacity = "0"; }, 3200);
  }

  async function api(url, opts) {
    const r = await fetch(url, Object.assign({ credentials: "same-origin" }, opts || {}));
    const txt = await r.text();
    let d = {};
    try { d = JSON.parse(txt); } catch (_) {}
    if (!r.ok) {
      throw new Error(d.detail || `HTTP ${r.status}`);
    }
    return d;
  }

  function injectStyles() {
    if (document.getElementById("dl-pw-css")) return;
    const st = document.createElement("style");
    st.id = "dl-pw-css";
    st.textContent = `
      #dl-proj-bar{display:inline-flex;align-items:center;gap:5px;margin-right:4px;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
      .dl-pw-btn{display:inline-flex;align-items:center;gap:4px;padding:4px 9px;border-radius:7px;font-size:11.5px;font-weight:700;cursor:pointer;border:1px solid #cbd5e1;background:#ffffff;color:#0f2b46;white-space:nowrap;line-height:1.25;transition:.14s}
      .dl-pw-btn:hover{background:#f1f5f9;border-color:#94a3b8}
      .dl-pw-btn.proj{max-width:210px;border-color:#0f766e;background:#f0fdfa;color:#0f5156}
      .dl-pw-btn.proj .dl-pw-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:130px;display:inline-block}
      .dl-pw-btn.new{border-color:#0f766e;background:#0f766e;color:#ffffff}
      .dl-pw-btn.new:hover{background:#0d635c}
      .dl-pw-btn.share{border-color:#4338ca;background:#eef2ff;color:#3730a3}
      .dl-pw-btn.share:hover{background:#e0e7ff}
      .dl-pw-cnt{display:inline-flex;align-items:center;justify-content:center;min-width:16px;height:16px;padding:0 4px;border-radius:999px;background:#4338ca;color:#fff;font-size:10px;font-weight:800}
      .dl-pw-backdrop{position:fixed;inset:0;z-index:99995;background:rgba(15,23,42,0.56);display:flex;align-items:center;justify-content:center;padding:16px;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
      .dl-pw-modal{width:100%;max-width:680px;max-height:88vh;display:flex;flex-direction:column;background:#fff;border-radius:14px;box-shadow:0 24px 64px rgba(0,0,0,0.34);overflow:hidden;border:1px solid #cbd5e1}
      .dl-pw-modal.sm{max-width:500px}
      .dl-pw-hd{display:flex;justify-content:space-between;align-items:center;padding:13px 18px;background:#0f2b46;color:#fff;flex-shrink:0}
      .dl-pw-hd h3{margin:0;font-size:15px;font-weight:800;display:flex;align-items:center;gap:8px}
      .dl-pw-close{background:none;border:none;color:#cbd5e1;font-size:22px;cursor:pointer;line-height:1;padding:0 4px}
      .dl-pw-close:hover{color:#fff}
      .dl-pw-bd{padding:16px 18px;overflow:auto;flex:1}
      .dl-pw-ft{padding:11px 18px;background:#f8fafc;border-top:1px solid #e2e8f0;display:flex;justify-content:flex-end;align-items:center;gap:8px;flex-shrink:0}
      .dl-pw-tabs{display:flex;gap:6px;margin-bottom:14px;border-bottom:1px solid #e2e8f0;padding-bottom:8px}
      .dl-pw-tab{padding:6px 12px;border-radius:8px;border:1px solid transparent;background:transparent;font-size:12.5px;font-weight:700;color:#475569;cursor:pointer}
      .dl-pw-tab.active{background:#0f2b46;color:#fff}
      .dl-pw-list{display:flex;flex-direction:column;gap:8px}
      .dl-pw-item{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;border:1px solid #e2e8f0;border-radius:10px;background:#fff;transition:.12s}
      .dl-pw-item.active-row{border-color:#0f766e;background:#f0fdfa}
      .dl-pw-item:hover{border-color:#94a3b8}
      .dl-pw-meta{min-width:0;flex:1}
      .dl-pw-title{font-size:13.5px;font-weight:800;color:#0f172a;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
      .dl-pw-sub{font-size:11.5px;color:#475569;margin-top:3px;line-height:1.35}
      .dl-pw-acts{display:flex;gap:5px;flex-wrap:wrap;justify-content:flex-end}
      .dl-pw-pill{display:inline-block;padding:2px 7px;border-radius:999px;font-size:10px;font-weight:700}
      .dl-pw-pill.own{background:#dcfce7;color:#166534}
      .dl-pw-pill.edit{background:#dbeafe;color:#1e40af}
      .dl-pw-pill.view{background:#fef3c7;color:#92400e}
      .dl-pw-pill.sh{background:#eef2ff;color:#3730a3}
      .dl-pw-field{margin-bottom:12px}
      .dl-pw-field label{display:block;font-size:12px;font-weight:700;color:#334155;margin-bottom:4px}
      .dl-pw-field input,.dl-pw-field select,.dl-pw-field textarea{width:100%;box-sizing:border-box;padding:8px 11px;border:1px solid #cbd5e1;border-radius:8px;font-size:13px;color:#0f172a;background:#f8fafc;min-height:0 !important}
      .dl-pw-field input:focus,.dl-pw-field select:focus{outline:none;border-color:#0f766e;background:#fff;box-shadow:0 0 0 3px rgba(15,118,110,0.12)}
      .dl-pw-grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
      .dl-pw-msg{font-size:12px;font-weight:600;padding:8px 10px;border-radius:8px;margin-bottom:10px;display:none}
      .dl-pw-msg.ok{display:block;background:#dcfce7;color:#166534;border:1px solid #86efac}
      .dl-pw-msg.err{display:block;background:#fee2e2;color:#991b1b;border:1px solid #fca5a5}
      .dl-pw-share-row{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 10px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;margin-bottom:6px;font-size:12px}
      #dl-pw-lock-banner{display:none;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:8px 16px;background:linear-gradient(90deg,#fef3c7 0%,#ffedd5 100%);border-bottom:2px solid #f59e0b;color:#78350f;font:600 12.5px/1.35 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
      #dl-pw-lock-banner.visible{display:flex}
      .dl-pw-btn.warn{border-color:#d97706;background:#fffbeb;color:#92400e}
      .dl-pw-btn.warn:hover{background:#fef3c7}
      .dl-pw-btn.ret{border-color:#15803d;background:#16a34a;color:#fff}
      .dl-pw-btn.ret:hover{background:#15803d}
    `;
    document.head.appendChild(st);
  }

  function buildBridgeSummary(pObj) {
    const p = pObj || (typeof P !== "undefined" ? P : {}) || {};
    const bt = String(p.type || "psci").toUpperCase();
    const sp = Number(p.spans || 1);
    const tot = Number(p.total || 45);
    const each = sp > 0 ? +(tot / sp).toFixed(1) : tot;
    const w = Number(p.W || p.width || 8.4).toFixed(1);
    return `${sp}×${each}m ${bt} · ${w}m Wide`;
  }

  function defaultProjectName(pObj) {
    const wm = window.DL_MIDAS && window.DL_MIDAS.getWorkspaceMeta ? window.DL_MIDAS.getWorkspaceMeta() : {};
    const metaTitle = wm.gfcMeta && wm.gfcMeta.project_title ? String(wm.gfcMeta.project_title).trim() : "";
    if (metaTitle && metaTitle.toLowerCase() !== "auto") return metaTitle.slice(0, 120);
    return buildBridgeSummary(pObj);
  }

  function captureFullProjectState() {
    const pCopy = (typeof P !== "undefined" && P) ? JSON.parse(JSON.stringify(P)) : {};
    const rCopy = (typeof R !== "undefined" && R) ? JSON.parse(JSON.stringify(R)) : {};
    const aCopy = (typeof A !== "undefined" && A) ? JSON.parse(JSON.stringify(A)) : {};
    const shapes = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
      ? window.DLComponentShapes.get()
      : {};
    const cadSettings = (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.get === "function")
      ? window.DL_CAD_SETTINGS.get()
      : {};
    const rebarWorkspace = (window.DL_REBAR && typeof window.DL_REBAR.exportProjectRebarState === "function")
      ? window.DL_REBAR.exportProjectRebarState(pCopy)
      : { default_templates: {}, custom_templates: [], auto_optimized: {} };
    const importedLsp = (window.DL_IMPORTED_LSP_STORE && typeof window.DL_IMPORTED_LSP_STORE === "object")
      ? JSON.parse(JSON.stringify(window.DL_IMPORTED_LSP_STORE))
      : {};
    const st3 = (window.DL_3D && typeof window.DL_3D.getState === "function") ? window.DL_3D.getState() : null;
    const viewer3dPrefs = st3 ? {
      viewMode: st3.viewMode || "3d",
      showRebar: Boolean(st3.showRebar),
      xray: Boolean(st3.xray),
      rebarFilters: st3.rebarFilters ? Object.assign({}, st3.rebarFilters) : null,
    } : {};
    const wm = (window.DL_MIDAS && typeof window.DL_MIDAS.getWorkspaceMeta === "function")
      ? window.DL_MIDAS.getWorkspaceMeta()
      : {};
    const rebarSnap = (window.DL_MIDAS && typeof window.DL_MIDAS.getActiveRebarTemplates === "function")
      ? window.DL_MIDAS.getActiveRebarTemplates()
      : {};
    let compareSlots = {};
    try {
      if (window.DL_STAGE1 && typeof window.DL_STAGE1.getCompareSlots === "function") {
        compareSlots = JSON.parse(JSON.stringify(window.DL_STAGE1.getCompareSlots() || {}));
      }
    } catch (_) {}
    let savedStage1Auto = null;
    try {
      const rawS1 = localStorage.getItem("setu_p_v1") || localStorage.getItem("dlsb_stage1_v1");
      if (rawS1) savedStage1Auto = rawS1;
    } catch (_) {}
    return {
      schema_version: "1.2",
      bridge_type: String(pCopy.type || "psci").toLowerCase(),
      summary_label: buildBridgeSummary(pCopy),
      midas_run_id: String(wm.activeRunId || ""),
      payload: {
        P: pCopy,
        R: rCopy,
        A: aCopy,
        compare_slots: compareSlots,
        stage1_autosave_raw: savedStage1Auto,
        component_shapes: shapes,
        cad_settings: cadSettings,
        rebar_workspace: rebarWorkspace,
        imported_lsp_store: importedLsp,
        viewer_3d_prefs: viewer3dPrefs,
        gfc_meta: wm.gfcMeta || {},
        handover_sor_id: wm.handoverSorId || "haryana_hsr_ch27",
        active_run_id: String(wm.activeRunId || ""),
        active_tab: wm.activeTab || "checks",
        rebar_templates_snapshot: rebarSnap,
        check_extra_fos: (window.DL_CHECK_EXTRA_FOS && typeof window.DL_CHECK_EXTRA_FOS.getMap === "function")
          ? window.DL_CHECK_EXTRA_FOS.getMap()
          : {},
      },
    };
  }

  async function applyFullProjectState(projObj, { resetToBlankPreset = null } = {}) {
    const pay = (projObj && projObj.payload && typeof projObj.payload === "object") ? projObj.payload : {};
    if (resetToBlankPreset) {
      // Fresh clean Stage-1 defaults for the chosen bridge type (zero leftover overrides!)
      const baseP = (typeof P !== "undefined" && P) ? JSON.parse(JSON.stringify(P)) : {};
      // Strip stale manual/project-specific overrides so every New Project is 100% clean
      [
        "rebarTplCfg", "pierDepths", "pfB", "pfL", "pfT", "pfN", "pfLen", "pfNW", "pfD", "pfDf", "pfRl",
        "afB", "afL", "afT", "afN", "afLen", "afNW", "afD", "afDf", "afRlL", "afRlR",
        "midasNgOv", "midasDsOv", "Dman", "stWebThkMm", "stTopFlgWMm", "stTopFlgThkMm", "stBotFlgWMm", "stBotFlgThkMm",
      ].forEach(k => { delete baseP[k]; });
      const freshP = Object.assign(baseP, resetToBlankPreset, {
        _auto: true,
        dAuto: true,
        spanAuto: false,
        steelSecAuto: true,
        rebarTplCfg: {},
      });
      // Reset Default Active Rebar Templates cleanly to Built-in Consultant Defaults for New Project
      if (window.DL_REBAR && typeof window.DL_REBAR.applyProjectRebarState === "function") {
        window.DL_REBAR.applyProjectRebarState({ default_templates: {}, custom_templates: [], auto_optimized: {} }, { persistLocal: true });
      }
      window.DL_IMPORTED_LSP_STORE = {};
      if (typeof applyProject === "function") {
        applyProject({
          app: "Design Line Smart Bridge",
          version: 1,
          saved: new Date().toISOString(),
          P: freshP,
          R: {},
          A: {},
        });
      }
      if (window.DLComponentShapes && typeof window.DLComponentShapes.reset === "function") {
        await window.DLComponentShapes.reset();
      }
      if (window.DL_MIDAS && typeof window.DL_MIDAS.setWorkspaceMeta === "function") {
        await window.DL_MIDAS.setWorkspaceMeta({
          resetMeta: true,
          projectTitle: projObj ? projObj.name : "",
          handoverSorId: "haryana_hsr_ch27",
          activeRunId: "",
        });
      }
      if (window.DL_CHECK_EXTRA_FOS && typeof window.DL_CHECK_EXTRA_FOS.setMap === "function") {
        window.DL_CHECK_EXTRA_FOS.setMap({});
      }
    } else if (pay.P && typeof pay.P === "object" && Object.keys(pay.P).length > 0) {
      // 1. Restore Sender's Default Active & Custom Rebar Templates FIRST so Stage-1 & 3D resolve 1:1!
      const isViewOnly = Boolean(projObj && projObj.access_role === "view");
      if (window.DL_REBAR && typeof window.DL_REBAR.applyProjectRebarState === "function") {
        const rbState = pay.rebar_workspace || { default_templates: {}, custom_templates: [], auto_optimized: {} };
        window.DL_REBAR.applyProjectRebarState(rbState, { persistLocal: !isViewOnly });
      }
      // 2. Restore Imported 3D .LSP Component Templates (if any)
      if (pay.imported_lsp_store && typeof pay.imported_lsp_store === "object") {
        window.DL_IMPORTED_LSP_STORE = JSON.parse(JSON.stringify(pay.imported_lsp_store));
      } else {
        window.DL_IMPORTED_LSP_STORE = {};
      }
      // 3. Restore Stage-1 Design State (P, R, A including rebarTplCfg)
      if (typeof applyProject === "function") {
        applyProject({
          app: "Design Line Smart Bridge",
          version: 1,
          saved: new Date().toISOString(),
          P: pay.P,
          R: pay.R || {},
          A: pay.A || {},
        });
      }
      // 4. Restore ALL 3D Component Shape Settings
      if (pay.component_shapes && window.DLComponentShapes && typeof window.DLComponentShapes.set === "function") {
        await window.DLComponentShapes.set(pay.component_shapes);
      }
      // 5. Restore ALL 2D CAD Drawing Settings
      if (pay.cad_settings && Object.keys(pay.cad_settings).length > 0 && window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.save === "function") {
        try { await window.DL_CAD_SETTINGS.save(pay.cad_settings); } catch (_) {}
      }
      // 6. Restore Titleblock, Client, Firm, SOR Basis & Linked MIDAS Civil NX Run
      if (window.DL_MIDAS && typeof window.DL_MIDAS.setWorkspaceMeta === "function") {
        await window.DL_MIDAS.setWorkspaceMeta({
          gfcMeta: pay.gfc_meta || { project_title: projObj.name || "" },
          handoverSorId: pay.handover_sor_id || "haryana_hsr_ch27",
          activeRunId: pay.active_run_id || projObj.midas_run_id || "",
        });
      }
      // 7. Restore 3D Viewer Display Toggles (Rebar / X-Ray / View Mode)
      if (pay.viewer_3d_prefs && window.DL_MIDAS && typeof window.DL_MIDAS.setViewportMode === "function") {
        try {
          window.DL_MIDAS.setViewportMode({
            mode: pay.viewer_3d_prefs.viewMode || "3d",
            rebar: pay.viewer_3d_prefs.showRebar,
            xray: pay.viewer_3d_prefs.xray,
          });
        } catch (_) {}
      }
      // 8. Restore Check-Panel-Only Individual Extra FOS (top-level payload key, NEVER inside P)
      if (window.DL_CHECK_EXTRA_FOS && typeof window.DL_CHECK_EXTRA_FOS.setMap === "function") {
        window.DL_CHECK_EXTRA_FOS.setMap(pay.check_extra_fos || {});
      }
    } else if (window.DL_CHECK_EXTRA_FOS && typeof window.DL_CHECK_EXTRA_FOS.setMap === "function") {
      window.DL_CHECK_EXTRA_FOS.setMap(pay.check_extra_fos || {});
    }
    if (typeof renderInputs === "function") renderInputs();
    if (typeof renderTabs === "function") renderTabs();
    if (typeof renderBody === "function") renderBody();
    if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
      setTimeout(() => { try { window.DL_3D.refresh(); } catch (_) {} }, 60);
    }
    if (window.DL_DUAL_CHECK_PANEL && typeof window.DL_DUAL_CHECK_PANEL.refresh === "function") {
      setTimeout(() => { try { window.DL_DUAL_CHECK_PANEL.refresh(); } catch (_) {} }, 90);
    }
  }

  async function refreshProjectLists() {
    try {
      const data = await api("/api/projects");
      if (data && data.ok) {
        wsState.currentUserEmail = data.current_user_email || "";
        wsState.myProjects = Array.isArray(data.my_projects) ? data.my_projects : [];
        wsState.sharedWithMe = Array.isArray(data.shared_with_me) ? data.shared_with_me : [];
        renderProjectBar();
      }
    } catch (_) {}
  }

  async function saveCurrentProject({ silent = false, createIfMissing = true, forcedName = null } = {}) {
    const snap = captureFullProjectState();
    const cur = wsState.activeProject;
    if (cur && (cur.locked_by_other || cur.access_role === "view")) {
      const holder = cur.active_editor_email || cur.owner_email || "another user";
      if (!silent) {
        showLockWarning(holder);
      }
      return cur;
    }
    wsState.saving = true;
    try {
      if (cur && cur.id) {
        const res = await api(`/api/projects/${encodeURIComponent(cur.id)}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: forcedName || cur.name,
            bridge_type: snap.bridge_type,
            summary_label: snap.summary_label,
            midas_run_id: snap.midas_run_id,
            payload: snap.payload,
          }),
        });
        wsState.activeProject = res.project;
        wsState.dirty = false;
        try { localStorage.setItem(LS_ACTIVE_PROJ, res.project.id); } catch (_) {}
        await refreshProjectLists();
        if (!silent) showToast(`Saved "${res.project.name}" ✓`);
        return res.project;
      }
      if (!createIfMissing) return null;
      const pname = forcedName || defaultProjectName(snap.payload.P);
      const res = await api("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: pname,
          bridge_type: snap.bridge_type,
          summary_label: snap.summary_label,
          midas_run_id: snap.midas_run_id,
          payload: snap.payload,
        }),
      });
      wsState.activeProject = res.project;
      wsState.dirty = false;
      try { localStorage.setItem(LS_ACTIVE_PROJ, res.project.id); } catch (_) {}
      await refreshProjectLists();
      if (!silent) showToast(`Project saved: "${res.project.name}" ✓`);
      return res.project;
    } catch (e) {
      if (!silent) showToast(`Save error: ${e.message}`);
      throw e;
    } finally {
      wsState.saving = false;
      renderProjectBar();
    }
  }

  async function openProjectById(projectId) {
    const res = await api(`/api/projects/${encodeURIComponent(projectId)}`);
    if (!res || !res.ok || !res.project) throw new Error("Could not load project.");
    wsState.activeProject = res.project;
    wsState.dirty = false;
    try { localStorage.setItem(LS_ACTIVE_PROJ, res.project.id); } catch (_) {}
    await applyFullProjectState(res.project);
    renderProjectBar();
    showToast(`Opened "${res.project.name}"${res.project.access_role === "view" ? " (View Only)" : ""}`);
    return res.project;
  }

  function showLockWarning(holderEmail) {
    const holder = holderEmail || (wsState.activeProject && wsState.activeProject.active_editor_email) || "another user";
    showToast(`⚠️ Locked! Currently being worked on by ${holder}. Only one user can edit a project at a time.`);
    const ban = document.getElementById("dl-pw-lock-banner");
    if (ban) {
      ban.style.boxShadow = "0 0 0 3px rgba(245,158,11,0.55)";
      setTimeout(() => { ban.style.boxShadow = ""; }, 1200);
    }
  }

  function renderLockBanner() {
    injectStyles();
    let ban = document.getElementById("dl-pw-lock-banner");
    const cur = wsState.activeProject;
    const isLocked = Boolean(cur && cur.locked_by_other);
    if (!isLocked) {
      if (ban) ban.classList.remove("visible");
      return;
    }
    if (!ban) {
      ban = document.createElement("div");
      ban.id = "dl-pw-lock-banner";
      const jBar = document.getElementById("dl-journey") || document.querySelector("header");
      if (jBar && jBar.parentNode) jBar.parentNode.insertBefore(ban, jBar.nextSibling);
      else document.body.insertBefore(ban, document.body.firstChild);
    }
    const holder = cur.active_editor_email || cur.owner_email || "another user";
    const isOwner = cur.access_role === "owner";
    ban.classList.add("visible");
    ban.innerHTML = `
      <div>
        <b>🔒 Single-User Work Lock Active:</b> This project is currently being worked on by <b>${esc(holder)}</b>.
        Only one user can edit a project at a time. Wait for them to return it, or make your own copy.
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap">
        ${isOwner ? `<button type="button" class="dl-pw-btn warn" id="dl-pw-reclaim-btn">⚡ Reclaim Control</button>` : ""}
        <button type="button" class="dl-pw-btn" id="dl-pw-banner-copy">📋 Make My Copy</button>
      </div>
    `;
    const rBtn = ban.querySelector("#dl-pw-reclaim-btn");
    if (rBtn) {
      rBtn.onclick = async () => {
        if (!window.confirm(`Reclaim active editing control from ${holder}? They will no longer be able to save edits until you hand it back.`)) return;
        try {
          const res = await api(`/api/projects/${encodeURIComponent(cur.id)}/handoff`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ reclaim: true, note: "Control reclaimed by owner" }),
          });
          await openProjectById(cur.id);
          await refreshProjectLists();
          showToast("✓ Editing control reclaimed! You can now edit and save.");
        } catch (e) { showToast(`Reclaim error: ${e.message}`); }
      };
    }
    const cBtn = ban.querySelector("#dl-pw-banner-copy");
    if (cBtn) {
      cBtn.onclick = async () => {
        try {
          const res = await api(`/api/projects/${encodeURIComponent(cur.id)}/duplicate`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({}),
          });
          await refreshProjectLists();
          await openProjectById(res.project.id);
          showToast(`Created your own editable copy: "${res.project.name}" ✓`);
        } catch (e) { showToast(`Copy error: ${e.message}`); }
      };
    }
  }

  function renderProjectBar() {
    injectStyles();
    const strip = document.getElementById("midas-status-strip");
    if (!strip) return;
    let bar = document.getElementById("dl-proj-bar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "dl-proj-bar";
      strip.insertBefore(bar, strip.firstChild);
    }
    const cur = wsState.activeProject;
    const curName = cur ? cur.name : "Current Project";
    const shCnt = wsState.sharedWithMe.length;
    const lockTag = (cur && cur.locked_by_other) ? " 🔒" : (cur && cur.access_role !== "owner" && cur.is_active_editor ? " 🟢" : "");
    const shareLbl = (cur && cur.access_role !== "owner" && cur.is_active_editor) ? "↩ Hand Back" : "↗ Share";
    bar.innerHTML = `
      <button type="button" class="dl-pw-btn proj" id="dl-pw-open-list" title="Manage Projects &amp; Shared with Me">
        <span>📁</span>
        <span class="dl-pw-name">${esc(curName)}${esc(lockTag)}</span>
        ${shCnt > 0 ? `<span class="dl-pw-cnt" title="${shCnt} project(s) shared with you">${shCnt}</span>` : ""}
        <span style="opacity:.65;font-size:10px">▾</span>
      </button>
      <button type="button" class="dl-pw-btn new" id="dl-pw-btn-new" title="Start a clean New Bridge Project">+ New</button>
      <button type="button" class="dl-pw-btn ${shareLbl.startsWith("↩") ? "ret" : "share"}" id="dl-pw-btn-share" title="Share or Hand Over Complete Project by Email">${shareLbl}</button>
    `;
    bar.querySelector("#dl-pw-open-list").onclick = () => openProjectsModal("my");
    bar.querySelector("#dl-pw-btn-new").onclick = () => openNewProjectModal();
    bar.querySelector("#dl-pw-btn-share").onclick = () => openShareModal(null);
    renderLockBanner();
  }

  // -------------------------------------------------------------------------
  // Modal 1: + New Bridge Project
  // -------------------------------------------------------------------------
  function openNewProjectModal() {
    injectStyles();
    const existing = document.getElementById("dl-pw-new-ov");
    if (existing) existing.remove();
    const ov = document.createElement("div");
    ov.id = "dl-pw-new-ov";
    ov.className = "dl-pw-backdrop";
    const typeOpts = Object.entries(BRIDGE_START_PRESETS)
      .map(([k, v]) => `<option value="${k}" ${k === "psci" ? "selected" : ""}>${esc(v.label)}</option>`)
      .join("");
    ov.innerHTML = `
      <div class="dl-pw-modal sm">
        <div class="dl-pw-hd">
          <h3>✨ Start New Bridge Project</h3>
          <button type="button" class="dl-pw-close" id="dl-pwn-x">&times;</button>
        </div>
        <form id="dl-pwn-form">
          <div class="dl-pw-bd">
            <div class="dl-pw-msg" id="dl-pwn-msg"></div>
            <div class="dl-pw-field">
              <label for="dl-pwn-name">Project Name</label>
              <input type="text" id="dl-pwn-name" required placeholder="e.g. 1x45m PSC I-Girder Bridge — Site 01">
            </div>
            <div class="dl-pw-field">
              <label for="dl-pwn-type">Bridge Type</label>
              <select id="dl-pwn-type">${typeOpts}</select>
            </div>
            <div class="dl-pw-grid2">
              <div class="dl-pw-field">
                <label for="dl-pwn-spans">Number of Spans</label>
                <input type="number" id="dl-pwn-spans" min="1" max="20" step="1" value="1">
              </div>
              <div class="dl-pw-field">
                <label for="dl-pwn-spanlen">Single Span Length (m)</label>
                <input type="number" id="dl-pwn-spanlen" min="4" max="200" step="0.5" value="45">
              </div>
            </div>
            <div class="dl-pw-grid2">
              <div class="dl-pw-field">
                <label for="dl-pwn-width">Overall Deck Width (m)</label>
                <input type="number" id="dl-pwn-width" min="4.5" max="30" step="0.1" value="8.4">
              </div>
              <div class="dl-pw-field">
                <label for="dl-pwn-client">Client / Department (Optional)</label>
                <input type="text" id="dl-pwn-client" placeholder="e.g. PWD (B&amp;R) / NHAI">
              </div>
            </div>
            <label style="display:flex;align-items:center;gap:7px;font-size:12px;color:#334155;cursor:pointer;margin-top:2px">
              <input type="checkbox" id="dl-pwn-savecur" checked style="width:auto">
              <span>Auto-save my current open project before switching</span>
            </label>
          </div>
          <div class="dl-pw-ft">
            <button type="button" class="dl-pw-btn" id="dl-pwn-cancel">Cancel</button>
            <button type="submit" class="dl-pw-btn new" id="dl-pwn-create" style="padding:7px 16px">✨ Create &amp; Open Project</button>
          </div>
        </form>
      </div>
    `;
    document.body.appendChild(ov);
    const close = () => ov.remove();
    ov.querySelector("#dl-pwn-x").onclick = close;
    ov.querySelector("#dl-pwn-cancel").onclick = close;
    ov.onclick = e => { if (e.target === ov) close(); };

    const selType = ov.querySelector("#dl-pwn-type");
    selType.onchange = () => {
      const pr = BRIDGE_START_PRESETS[selType.value] || BRIDGE_START_PRESETS.psci;
      ov.querySelector("#dl-pwn-spans").value = String(pr.spans);
      ov.querySelector("#dl-pwn-spanlen").value = String(+(pr.total / pr.spans).toFixed(1));
      ov.querySelector("#dl-pwn-width").value = String(pr.width);
    };

    ov.querySelector("#dl-pwn-form").onsubmit = async ev => {
      ev.preventDefault();
      const btn = ov.querySelector("#dl-pwn-create");
      const msg = ov.querySelector("#dl-pwn-msg");
      msg.className = "dl-pw-msg";
      btn.disabled = true;
      btn.textContent = "Creating...";
      try {
        if (ov.querySelector("#dl-pwn-savecur").checked && (!wsState.activeProject || wsState.activeProject.access_role !== "view")) {
          try { await saveCurrentProject({ silent: true, createIfMissing: Boolean(wsState.activeProject || wsState.dirty) }); } catch (_) {}
        }
        const bt = selType.value || "psci";
        const base = BRIDGE_START_PRESETS[bt] || BRIDGE_START_PRESETS.psci;
        const nSp = Math.max(1, Math.min(20, parseInt(ov.querySelector("#dl-pwn-spans").value, 10) || 1));
        const spL = Math.max(4, Math.min(200, parseFloat(ov.querySelector("#dl-pwn-spanlen").value) || 45));
        const wM = Math.max(4.5, Math.min(30, parseFloat(ov.querySelector("#dl-pwn-width").value) || 8.4));
        const projName = ov.querySelector("#dl-pwn-name").value.trim() || `${nSp}x${spL}m ${bt.toUpperCase()} Bridge`;
        const clientTxt = ov.querySelector("#dl-pwn-client").value.trim();

        const blankPreset = Object.assign({}, base, {
          type: bt,
          spans: nSp,
          total: +(nSp * spL).toFixed(2),
          W: wM,
          width: wM,
          lanes: wM >= 13.5 ? 4 : (wM >= 10.5 ? 3 : (wM >= 7.0 ? 2 : 1)),
          foot: 0,
          wcOv: +Math.max(4.25, wM - 1.0).toFixed(2),
          cw: +Math.max(4.25, wM - 1.0).toFixed(2),
        });
        await applyFullProjectState({ name: projName }, { resetToBlankPreset: blankPreset });
        if (clientTxt && window.DL_MIDAS && window.DL_MIDAS.setWorkspaceMeta) {
          await window.DL_MIDAS.setWorkspaceMeta({
            gfcMeta: {
              project_title: projName,
              client_name: clientTxt,
              consultant_name: "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
              drawing_prefix: "",
            },
          });
        }
        const snap = captureFullProjectState();
        const res = await api("/api/projects", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: projName,
            bridge_type: bt,
            summary_label: snap.summary_label,
            midas_run_id: "",
            payload: snap.payload,
          }),
        });
        wsState.activeProject = res.project;
        wsState.dirty = false;
        try { localStorage.setItem(LS_ACTIVE_PROJ, res.project.id); } catch (_) {}
        await refreshProjectLists();
        close();
        showToast(`New project created: "${res.project.name}" ✓`);
      } catch (e) {
        msg.className = "dl-pw-msg err";
        msg.textContent = e.message;
        btn.disabled = false;
        btn.textContent = "✨ Create & Open Project";
      }
    };
  }

  // -------------------------------------------------------------------------
  // Modal 2: Share Complete Project by User Email
  // -------------------------------------------------------------------------
  async function openShareModal(targetProject) {
    injectStyles();
    const existing = document.getElementById("dl-pw-share-ov");
    if (existing) existing.remove();

    let proj = targetProject || wsState.activeProject;
    if (!proj) {
      try {
        proj = await saveCurrentProject({ silent: true, createIfMissing: true });
      } catch (e) {
        showToast(`Could not prepare project for sharing: ${e.message}`);
        return;
      }
    } else if (wsState.activeProject && proj.id === wsState.activeProject.id && !proj.locked_by_other && proj.access_role !== "view") {
      try { proj = await saveCurrentProject({ silent: true, createIfMissing: true }); } catch (_) {}
    }

    // Fetch latest project & shares from server
    try {
      const fresh = await api(`/api/projects/${encodeURIComponent(proj.id)}`);
      if (fresh && fresh.ok && fresh.project) proj = fresh.project;
    } catch (_) {}

    const isOwner = proj.access_role === "owner";
    const isActiveWorker = Boolean(proj.is_active_editor);
    const activeHolder = proj.active_editor_email || proj.owner_email;
    const canHandOver = isOwner || isActiveWorker;
    const histRows = Array.isArray(proj.handoff_history) ? proj.handoff_history.slice(-6).reverse() : [];

    const ov = document.createElement("div");
    ov.id = "dl-pw-share-ov";
    ov.className = "dl-pw-backdrop";
    ov.innerHTML = `
      <div class="dl-pw-modal sm">
        <div class="dl-pw-hd">
          <h3>${isActiveWorker && !isOwner ? "↩ Hand Back / Pass Project" : "↗ Share &amp; Hand Over Complete Project"}</h3>
          <button type="button" class="dl-pw-close" id="dl-pws-x">&times;</button>
        </div>
        <div class="dl-pw-bd">
          <div style="padding:9px 12px;border-radius:9px;background:#f0fdfa;border:1px solid #99f6e4;margin-bottom:12px">
            <div style="font-size:13px;font-weight:800;color:#0f5156">📁 ${esc(proj.name)}</div>
            <div style="font-size:11.5px;color:#115e59;margin-top:2px">
              ${esc(proj.summary_label || proj.bridge_type)} · Shares complete 3D design, all inputs &amp; check fixes, <b>default active &amp; custom rebar templates</b>, 3D component shapes, 2D CAD settings, titleblock/SOR &amp; linked MIDAS run.
            </div>
            <div style="font-size:11.5px;margin-top:6px;padding-top:5px;border-top:1px dashed #5eead4;color:#0f2b46">
              <b>Active Worker Lock:</b> ${isActiveWorker ? `<span style="color:#15803d;font-weight:800">🟢 You (${esc(activeHolder)})</span>` : `<span style="color:#b45309;font-weight:800">🔒 ${esc(activeHolder)}</span>`}
              &nbsp;·&nbsp; <b>Original Owner:</b> ${esc(proj.owner_email)}
            </div>
          </div>
          <div class="dl-pw-msg" id="dl-pws-msg"></div>

          ${isActiveWorker && !isOwner ? `
            <div style="padding:10px 12px;border-radius:10px;background:#f0fdf4;border:1px solid #86efac;margin-bottom:12px">
              <div style="font-size:12.5px;font-weight:800;color:#166534;margin-bottom:6px">Finished your work? Return back to Original Owner in 1 click:</div>
              <div class="dl-pw-field" style="margin-bottom:8px">
                <input type="text" id="dl-pws-ret-note" placeholder="Optional handover note (e.g. Completed checks &amp; rebar)">
              </div>
              <button type="button" class="dl-pw-btn ret" id="dl-pws-return-owner" style="width:100%;justify-content:center;padding:8px 14px;font-size:12.5px">
                ↩ Return Complete Project to ${esc(proj.owner_email)}
              </button>
            </div>
          ` : ""}

          ${isOwner && !isActiveWorker ? `
            <div style="padding:10px 12px;border-radius:10px;background:#fffbeb;border:1px solid #fcd34d;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
              <div style="font-size:12px;color:#92400e">
                <b>🔒 Currently with ${esc(activeHolder)}.</b> Need editing access back now?
              </div>
              <button type="button" class="dl-pw-btn warn" id="dl-pws-reclaim">⚡ Reclaim Control</button>
            </div>
          ` : ""}

          ${!canHandOver ? `
            <div style="padding:10px;border-radius:8px;background:#fef3c7;color:#92400e;font-size:12.5px">
              Only the current active worker (<b>${esc(activeHolder)}</b>) or original owner (<b>${esc(proj.owner_email)}</b>) can hand over or share this project. Click <b>Make My Copy</b> in Projects to fork your own copy.
            </div>
          ` : `
            <form id="dl-pws-form">
              <div class="dl-pw-field">
                <label for="dl-pws-email">${isActiveWorker && !isOwner ? "Or Forward Complete Work to Another User's Email" : "Colleague / Recipient Email Address"}</label>
                <input type="email" id="dl-pws-email" required placeholder="engineer@company.com" autocomplete="email">
              </div>
              <div class="dl-pw-grid2">
                <div class="dl-pw-field">
                  <label for="dl-pws-perm">Sharing Mode (Single-User Lock)</label>
                  <select id="dl-pws-perm">
                    <option value="handover" selected>🔁 Hand Over Work (Transfer Active Lock)</option>
                    ${isOwner ? `<option value="view">👁 Share View-Only (I Keep Active Lock)</option>` : ""}
                  </select>
                </div>
                <div class="dl-pw-field">
                  <label for="dl-pws-note">Handover Note (Optional)</label>
                  <input type="text" id="dl-pws-note" placeholder="e.g. Please check A1 footing">
                </div>
              </div>
              <button type="submit" class="dl-pw-btn share" id="dl-pws-submit" style="width:100%;justify-content:center;padding:9px 14px;font-size:13px;background:#4338ca;color:#fff;border-color:#4338ca">
                ↗ Share / Hand Over Complete Project
              </button>
            </form>
            <div style="margin-top:14px">
              <div style="font-size:12px;font-weight:800;color:#334155;margin-bottom:6px">People with Access</div>
              <div id="dl-pws-list"></div>
            </div>
          `}

          ${histRows.length ? `
            <div style="margin-top:12px;padding-top:10px;border-top:1px solid #e2e8f0">
              <div style="font-size:11.5px;font-weight:800;color:#475569;margin-bottom:5px">Recent Handover Trail</div>
              ${histRows.map(h => `<div style="font-size:11px;color:#475569;margin-bottom:3px">• <b>${esc(h.from_email)}</b> → <b>${esc(h.to_email)}</b> ${h.note ? `("${esc(h.note)}")` : ""} <span style="opacity:.7">${esc(String(h.at || "").replace("T"," ").replace("Z",""))}</span></div>`).join("")}
            </div>
          ` : ""}
        </div>
        <div class="dl-pw-ft">
          <button type="button" class="dl-pw-btn" id="dl-pws-done">Close</button>
        </div>
      </div>
    `;
    document.body.appendChild(ov);
    const close = () => ov.remove();
    ov.querySelector("#dl-pws-x").onclick = close;
    ov.querySelector("#dl-pws-done").onclick = close;
    ov.onclick = e => { if (e.target === ov) close(); };

    let curShares = Array.isArray(proj.shares) ? proj.shares : [];

    function renderShareList() {
      const host = ov.querySelector("#dl-pws-list");
      if (!host) return;
      if (!curShares.length) {
        host.innerHTML = `<div style="font-size:12px;color:#64748b;padding:6px 0">Not shared with anyone yet. Enter an email above to share immediately.</div>`;
        return;
      }
      host.innerHTML = curShares.map(s => `
        <div class="dl-pw-share-row">
          <div>
            <b>${esc(s.shared_with_email)}</b>
            <span class="dl-pw-pill ${s.permission === "edit" ? "edit" : "view"}" style="margin-left:5px">${s.permission === "edit" ? "Can Edit" : "View Only"}</span>
            ${s.note ? `<div style="font-size:11px;color:#64748b;margin-top:2px">"${esc(s.note)}"</div>` : ""}
          </div>
          <button type="button" class="dl-pw-btn" data-revoke-email="${esc(s.shared_with_email)}" style="color:#b91c1c;border-color:#fca5a5">Revoke</button>
        </div>
      `).join("");
      host.querySelectorAll("[data-revoke-email]").forEach(b => {
        b.onclick = async () => {
          const em = b.getAttribute("data-revoke-email");
          try {
            const res = await api(`/api/projects/${encodeURIComponent(proj.id)}/share`, {
              method: "DELETE",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ email: em }),
            });
            curShares = res.shares || [];
            renderShareList();
            refreshProjectLists();
            showToast(`Removed access for ${em}`);
          } catch (e) {
            const msg = ov.querySelector("#dl-pws-msg");
            msg.className = "dl-pw-msg err";
            msg.textContent = e.message;
          }
        };
      });
    }

    renderShareList();

    const retBtn = ov.querySelector("#dl-pws-return-owner");
    if (retBtn) {
      retBtn.onclick = async () => {
        retBtn.disabled = true;
        retBtn.textContent = "Returning...";
        try {
          if (wsState.activeProject && wsState.activeProject.id === proj.id) {
            await saveCurrentProject({ silent: true, createIfMissing: false });
          }
          const rNote = (ov.querySelector("#dl-pws-ret-note") || {}).value || "Work completed & returned to original owner";
          const res = await api(`/api/projects/${encodeURIComponent(proj.id)}/handoff`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ target_email: proj.owner_email, note: String(rNote).trim() }),
          });
          if (wsState.activeProject && wsState.activeProject.id === proj.id && res.project) {
            wsState.activeProject = Object.assign({}, wsState.activeProject, res.project);
          }
          await refreshProjectLists();
          renderProjectBar();
          close();
          showToast(`✓ Returned complete project back to ${proj.owner_email}!`);
        } catch (e) {
          const msg = ov.querySelector("#dl-pws-msg");
          msg.className = "dl-pw-msg err";
          msg.textContent = e.message;
          retBtn.disabled = false;
          retBtn.textContent = `↩ Return Complete Project to ${proj.owner_email}`;
        }
      };
    }

    const recBtn = ov.querySelector("#dl-pws-reclaim");
    if (recBtn) {
      recBtn.onclick = async () => {
        try {
          const res = await api(`/api/projects/${encodeURIComponent(proj.id)}/handoff`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ reclaim: true, note: "Reclaimed by owner" }),
          });
          if (wsState.activeProject && wsState.activeProject.id === proj.id && res.project) {
            wsState.activeProject = Object.assign({}, wsState.activeProject, res.project);
          }
          await refreshProjectLists();
          renderProjectBar();
          close();
          showToast("✓ Editing control reclaimed!");
        } catch (e) {
          const msg = ov.querySelector("#dl-pws-msg");
          msg.className = "dl-pw-msg err";
          msg.textContent = e.message;
        }
      };
    }

    const form = ov.querySelector("#dl-pws-form");
    if (form) {
      form.onsubmit = async ev => {
        ev.preventDefault();
        const btn = ov.querySelector("#dl-pws-submit");
        const msg = ov.querySelector("#dl-pws-msg");
        msg.className = "dl-pw-msg";
        const email = ov.querySelector("#dl-pws-email").value.trim();
        const modeVal = ov.querySelector("#dl-pws-perm").value;
        const note = ov.querySelector("#dl-pws-note").value.trim();
        const isHandover = modeVal === "handover";
        btn.disabled = true;
        btn.textContent = isHandover ? "Handing over..." : "Sharing...";
        try {
          if (wsState.activeProject && wsState.activeProject.id === proj.id && !wsState.activeProject.locked_by_other) {
            await saveCurrentProject({ silent: true, createIfMissing: false });
          }
          const res = await api(`/api/projects/${encodeURIComponent(proj.id)}/share`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              email,
              permission: isHandover ? "edit" : "view",
              hand_over_work: isHandover,
              note,
            }),
          });
          curShares = res.shares || [];
          if (wsState.activeProject && wsState.activeProject.id === proj.id && res.project) {
            wsState.activeProject = Object.assign({}, wsState.activeProject, res.project);
          }
          renderShareList();
          await refreshProjectLists();
          renderProjectBar();
          ov.querySelector("#dl-pws-email").value = "";
          ov.querySelector("#dl-pws-note").value = "";
          msg.className = "dl-pw-msg ok";
          msg.textContent = isHandover
            ? `✓ Complete project handed over to ${email}! They now hold the Single-User Work Lock and can resume all inputs, check fixes, templates & settings (and return it when done).`
            : `✓ Shared View-Only with ${email} (you still hold the Active Work Lock).`;
        } catch (e) {
          msg.className = "dl-pw-msg err";
          msg.textContent = e.message;
        } finally {
          btn.disabled = false;
          btn.textContent = "↗ Share / Hand Over Complete Project";
        }
      };
    }
  }

  // -------------------------------------------------------------------------
  // Modal 3: Projects Workspace Switcher (My Projects + Shared with Me)
  // -------------------------------------------------------------------------
  async function openProjectsModal(initialTab) {
    injectStyles();
    const existing = document.getElementById("dl-pw-list-ov");
    if (existing) existing.remove();
    await refreshProjectLists();

    let activeTab = initialTab === "shared" ? "shared" : "my";
    const ov = document.createElement("div");
    ov.id = "dl-pw-list-ov";
    ov.className = "dl-pw-backdrop";
    document.body.appendChild(ov);
    const close = () => ov.remove();

    function render() {
      const my = wsState.myProjects || [];
      const sh = wsState.sharedWithMe || [];
      const curId = wsState.activeProject ? wsState.activeProject.id : "";
      const listHtml = (activeTab === "my" ? my : sh).map(p => {
        const isAct = p.id === curId;
        const upd = String(p.updated_at || "").replace("T", " ").replace("Z", " UTC");
        const isOwned = activeTab === "my";
        return `
          <div class="dl-pw-item ${isAct ? "active-row" : ""}">
            <div class="dl-pw-meta">
              <div class="dl-pw-title">
                <span>${esc(p.name)}</span>
                ${isAct ? `<span class="dl-pw-pill own">Active</span>` : ""}
                ${isOwned && p.share_count > 0 ? `<span class="dl-pw-pill sh">Shared (${p.share_count})</span>` : ""}
                ${!isOwned ? `<span class="dl-pw-pill ${p.permission === "edit" ? "edit" : "view"}">${p.permission === "edit" ? "Can Edit" : "View Only"}</span>` : ""}
              </div>
              <div class="dl-pw-sub">
                ${esc(p.summary_label || p.bridge_type)}
                ${!isOwned ? ` · Shared by <b>${esc(p.shared_by_email || p.owner_email)}</b>` : ""}
                ${p.share_note ? ` · "${esc(p.share_note)}"` : ""}
                · Updated ${esc(upd)}
              </div>
            </div>
            <div class="dl-pw-acts">
              ${!isAct ? `<button type="button" class="dl-pw-btn new" data-open-pid="${esc(p.id)}">Open</button>` : ""}
              ${isOwned ? `<button type="button" class="dl-pw-btn share" data-share-pid="${esc(p.id)}">↗ Share</button>` : ""}
              <button type="button" class="dl-pw-btn" data-dup-pid="${esc(p.id)}">${isOwned ? "Duplicate" : "Make My Copy"}</button>
              <button type="button" class="dl-pw-btn" data-del-pid="${esc(p.id)}" style="color:#b91c1c;border-color:#fca5a5">${isOwned ? "Delete" : "Remove"}</button>
            </div>
          </div>
        `;
      }).join("");

      const emptyMsg = activeTab === "my"
        ? "No saved projects yet. Click <b>💾 Save Current</b> or <b>+ New Project</b> above!"
        : `No projects shared with <b>${esc(wsState.currentUserEmail || "your email")}</b> yet. When another user shares a project using your email, it appears here immediately.`;

      ov.innerHTML = `
        <div class="dl-pw-modal">
          <div class="dl-pw-hd">
            <h3>📁 Bridge Projects Workspace</h3>
            <button type="button" class="dl-pw-close" id="dl-pwl-x">&times;</button>
          </div>
          <div class="dl-pw-bd">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px">
              <div class="dl-pw-tabs" style="margin:0;border:none;padding:0">
                <button type="button" class="dl-pw-tab ${activeTab === "my" ? "active" : ""}" id="dl-pwt-my">My Projects (${my.length})</button>
                <button type="button" class="dl-pw-tab ${activeTab === "shared" ? "active" : ""}" id="dl-pwt-sh">Shared with Me (${sh.length})</button>
              </div>
              <div style="display:flex;gap:6px">
                <button type="button" class="dl-pw-btn" id="dl-pwl-savecur">💾 Save Current</button>
                <button type="button" class="dl-pw-btn new" id="dl-pwl-new">+ New Project</button>
              </div>
            </div>
            <div class="dl-pw-list">${listHtml || `<div style="padding:24px;text-align:center;color:#64748b;font-size:13px;border:1px dashed #cbd5e1;border-radius:10px">${emptyMsg}</div>`}</div>
          </div>
          <div class="dl-pw-ft">
            <span style="margin-right:auto;font-size:11.5px;color:#64748b">Account: <b>${esc(wsState.currentUserEmail || "local@workspace")}</b></span>
            <button type="button" class="dl-pw-btn" id="dl-pwl-close">Close</button>
          </div>
        </div>
      `;

      ov.querySelector("#dl-pwl-x").onclick = close;
      ov.querySelector("#dl-pwl-close").onclick = close;
      ov.onclick = e => { if (e.target === ov) close(); };
      ov.querySelector("#dl-pwt-my").onclick = () => { activeTab = "my"; render(); };
      ov.querySelector("#dl-pwt-sh").onclick = () => { activeTab = "shared"; render(); };
      ov.querySelector("#dl-pwl-new").onclick = () => { close(); openNewProjectModal(); };
      ov.querySelector("#dl-pwl-savecur").onclick = async () => {
        try {
          await saveCurrentProject({ silent: false, createIfMissing: true });
          render();
        } catch (_) {}
      };
      ov.querySelectorAll("[data-open-pid]").forEach(b => {
        b.onclick = async () => {
          try {
            await openProjectById(b.getAttribute("data-open-pid"));
            close();
          } catch (e) { showToast(`Open failed: ${e.message}`); }
        };
      });
      ov.querySelectorAll("[data-share-pid]").forEach(b => {
        b.onclick = () => {
          const pid = b.getAttribute("data-share-pid");
          const pObj = wsState.myProjects.find(x => x.id === pid);
          close();
          openShareModal(pObj);
        };
      });
      ov.querySelectorAll("[data-dup-pid]").forEach(b => {
        b.onclick = async () => {
          try {
            const res = await api(`/api/projects/${encodeURIComponent(b.getAttribute("data-dup-pid"))}/duplicate`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({}),
            });
            await refreshProjectLists();
            activeTab = "my";
            render();
            showToast(`Copied "${res.project.name}" into My Projects ✓`);
          } catch (e) { showToast(`Copy failed: ${e.message}`); }
        };
      });
      ov.querySelectorAll("[data-del-pid]").forEach(b => {
        b.onclick = async () => {
          const pid = b.getAttribute("data-del-pid");
          if (!window.confirm(activeTab === "my" ? "Delete this project permanently?" : "Remove this shared project from your list?")) return;
          try {
            await api(`/api/projects/${encodeURIComponent(pid)}`, { method: "DELETE" });
            if (wsState.activeProject && wsState.activeProject.id === pid) {
              wsState.activeProject = null;
              try { localStorage.removeItem(LS_ACTIVE_PROJ); } catch (_) {}
            }
            await refreshProjectLists();
            render();
            showToast("Project removed ✓");
          } catch (e) { showToast(`Delete failed: ${e.message}`); }
        };
      });
    }

    render();
  }

  function scheduleAutoSave() {
    if (wsState.activeProject && wsState.activeProject.locked_by_other) {
      showLockWarning(wsState.activeProject.active_editor_email);
      return;
    }
    wsState.dirty = true;
    if (!wsState.activeProject || wsState.activeProject.access_role === "view") return;
    clearTimeout(wsState.autoSaveTimer);
    wsState.autoSaveTimer = setTimeout(() => {
      if (wsState.dirty && wsState.activeProject && !wsState.activeProject.locked_by_other && wsState.activeProject.access_role !== "view" && !wsState.saving) {
        saveCurrentProject({ silent: true, createIfMissing: false }).catch(() => {});
      }
    }, 4000);
  }

  async function bootProjectWorkspace() {
    if (wsState.bootstrapped) return;
    wsState.bootstrapped = true;
    // Wait briefly until midas-status-strip mounts
    for (let i = 0; i < 20; i++) {
      if (document.getElementById("midas-status-strip")) break;
      await new Promise(r => setTimeout(r, 150));
    }
    renderProjectBar();
    await refreshProjectLists();
    // Mark dirty on input/change events in left panel for gentle autosave of open saved projects
    document.addEventListener("change", ev => {
      if (ev.target && ev.target.closest && ev.target.closest("#controls, .panel, #dl-shell")) {
        scheduleAutoSave();
      }
    });
    window.addEventListener("dl:check-extra-fos-changed", () => {
      scheduleAutoSave();
    });
    // Restore last opened project ID metadata cleanly if present in list
    try {
      const lastId = localStorage.getItem(LS_ACTIVE_PROJ);
      if (lastId) {
        const hit = wsState.myProjects.find(x => x.id === lastId) || wsState.sharedWithMe.find(x => x.id === lastId);
        if (hit) {
          wsState.activeProject = hit;
          renderProjectBar();
        }
      }
    } catch (_) {}
  }

  window.DL_PROJECTS = {
    getState: () => Object.assign({}, wsState),
    openProjectsModal,
    openNewProjectModal,
    openShareModal,
    saveCurrentProject,
    openProjectById,
    refresh: refreshProjectLists,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(bootProjectWorkspace, 250));
  } else {
    setTimeout(bootProjectWorkspace, 250);
  }
})();
