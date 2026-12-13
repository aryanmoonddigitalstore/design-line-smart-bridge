/* Dedicated Standalone Foot Over Bridge (FOB) & Skywalk Suite — 100% Isolated Section (v6.85.0 — K-237).
 * Features:
 *   - 9 Structural Types (Warren/Pratt/Howe Truss, Plate Girder, Steel Box, Bowstring Arch, Cable-Stayed, Composite, PSC)
 *   - 6 Plan Layouts (H / I / Inline-Split / U / Z / L-Skywalk) + Skew + 4 Crossing Modes (incl. 25kV Railway OHE)
 *   - 8 Real Presets (Raheja, HUDA, Sec-14 H, Sheetla Mata, CD Chowk 50.75m, Sec-14 29m Clear, Medanta, NHAI Bowstring 42m)
 *   - Live 2D Views + Interactive Three.js 3D WebGL Viewer + Pure 3D AutoCAD DXF
 *   - IRC:103-2022, Harmonised Guidelines 2021, IRC:6 Cl.206/222, IS:800, IS:875 (incl. Hoarding), EN 1990 Vibration (fv/fh)
 *   - Live MIDAS Civil NX 3D FEA + 24-Mode Eigenvalue Verification + Standalone .mct Export
 *   - 8-Sheet GFC & Shop Fabrication CAD (DXF + PDF) + 10-Sheet Live-Formula BOQ Excel + DBR PDF/HTML
 */
(function () {
  "use strict";

  const F = {
    open: false,
    loadedMeta: false,
    presets: [],
    structuralTypes: [],
    layoutTypes: [],
    crossingTypes: [],
    supportTypes: [],
    sections: [],
    steelGrades: [],
    sheets: [],
    allSheets: [],
    sorSchedules: [],
    cfg: null,
    res: null,
    activeTab: "views", // views | view3d | checks | midas | substruct | boq | cad
    cadPreview: null,
    cadLoading: false,
    busy: false,
    timer: null,
    reqSeq: 0,
    cadSeq: 0,
    midasStatus: null,
    midasRunning: false,
    midasProgress: 0,
    midasMsg: "",
    midasLogs: [],
    midasResult: null,
    midasError: null,
    view3dExpanded: false,
  };

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function injectCss() {
    if (document.getElementById("dl-fob-studio-css")) return;
    const st = document.createElement("style");
    st.id = "dl-fob-studio-css";
    st.textContent = `
      #dl-fob-overlay{position:fixed;inset:0;z-index:99990;background:#f1f5f9;display:none;flex-direction:column;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#0f172a}
      #dl-fob-overlay.is-open{display:flex}
      .fob-top{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 14px;background:linear-gradient(135deg,#0f2b46,#0f4c5c);color:#fff;flex-wrap:wrap;box-shadow:0 2px 10px rgba(15,23,42,.2)}
      .fob-brand{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
      .fob-badge{background:#14b8a6;color:#042f2e;font-weight:800;font-size:10.5px;padding:3px 8px;border-radius:999px;letter-spacing:.3px}
      .fob-presets{display:flex;gap:5px;flex-wrap:wrap;align-items:center}
      .fob-pselect{background:#0f2b46;color:#fff;border:1px solid rgba(255,255,255,.35);border-radius:7px;padding:5px 9px;font-size:12px;font-weight:700;cursor:pointer;max-width:290px}
      .fob-actions{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
      .fob-btn{border:1px solid #cbd5e1;background:#fff;color:#0f172a;border-radius:7px;padding:6px 10px;font-size:11.8px;font-weight:700;cursor:pointer}
      .fob-btn.pri{background:#0284c7;color:#fff;border-color:#0284c7}
      .fob-btn.ok{background:#0f766e;color:#fff;border-color:#0f766e}
      .fob-btn.midas{background:#7c3aed;color:#fff;border-color:#7c3aed}
      .fob-btn.back{background:#334155;color:#fff;border-color:#475569}
      .fob-btn:hover{filter:brightness(1.06)}
      .fob-btn:disabled{opacity:.55;cursor:not-allowed}
      .fob-body{flex:1;min-height:0;display:grid;grid-template-columns:340px minmax(0,1fr);overflow:hidden}
      .fob-side{background:#fff;border-right:1px solid #cbd5e1;overflow-y:auto;padding:10px}
      .fob-sec{border:1px solid #e2e8f0;border-radius:9px;margin-bottom:8px;background:#f8fafc}
      .fob-sec summary{padding:7px 10px;font-size:11.8px;font-weight:800;color:#0f2b46;cursor:pointer;list-style:none}
      .fob-sec-in{padding:4px 10px 10px;display:grid;grid-template-columns:1fr 1fr;gap:7px}
      .fob-fld{display:flex;flex-direction:column;gap:2px}
      .fob-fld.full{grid-column:1 / -1}
      .fob-fld label{font-size:10.3px;font-weight:700;color:#475569}
      .fob-fld input,.fob-fld select{padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;font-size:11.8px;background:#fff;color:#0f172a;width:100%;box-sizing:border-box}
      .fob-chk{display:flex;align-items:center;gap:6px;font-size:11.5px;font-weight:700;color:#1e293b;margin-top:4px;cursor:pointer}
      .fob-chk input{width:auto}
      .fob-main{display:flex;flex-direction:column;min-width:0;overflow:hidden}
      .fob-kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;padding:9px 14px;background:#fff;border-bottom:1px solid #e2e8f0}
      .fob-kpi{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:6px 9px}
      .fob-kpi span{display:block;font-size:10px;color:#64748b;font-weight:600}
      .fob-kpi b{font-size:14px;color:#0f2b46}
      .fob-tabs{display:flex;gap:5px;padding:7px 14px;background:#fff;border-bottom:1px solid #cbd5e1;flex-wrap:wrap}
      .fob-tab{border:1px solid #cbd5e1;background:#f8fafc;color:#334155;border-radius:7px;padding:5px 11px;font-size:11.8px;font-weight:700;cursor:pointer}
      .fob-tab.is-active{background:#0f2b46;color:#fff;border-color:#0f2b46}
      .fob-pane{flex:1;overflow-y:auto;padding:13px}
      .fob-card{background:#fff;border:1px solid #cbd5e1;border-radius:10px;padding:12px 14px;margin-bottom:12px}
      .fob-card h3{margin:0 0 8px;font-size:13.5px;color:#0f2b46}
      .fob-tbl{width:100%;border-collapse:collapse;font-size:11.6px}
      .fob-tbl th{background:#0f2b46;color:#fff;text-align:left;padding:6px 8px;border:1px solid #0f2b46}
      .fob-tbl td{padding:5px 8px;border:1px solid #e2e8f0}
      .fob-tbl tr:nth-child(even) td{background:#f8fafc}
      .fob-pill{display:inline-block;padding:2px 7px;border-radius:999px;font-size:10.3px;font-weight:800}
      .fob-pill.ok{background:#dcfce7;color:#166534}
      .fob-pill.warn{background:#fef3c7;color:#92400e}
      .fob-pill.fail{background:#fee2e2;color:#991b1b}
      .fob-grid2{display:grid;grid-template-columns:1.55fr 1fr;gap:12px}
      .fob-3d-wrap{width:100%;height:540px;border:1px solid #cbd5e1;border-radius:10px;overflow:hidden;background:#eef4fb;position:relative;transition:height .2s ease}
      .fob-3d-wrap.is-expanded{height:76vh}
      .fob-3d-bar{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:7px}
      .fob-3d-layers{display:flex;gap:5px;flex-wrap:wrap;align-items:center;margin-bottom:8px;padding:6px 8px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px}
      .fob-ltog{border:1px solid #cbd5e1;background:#fff;color:#334155;border-radius:999px;padding:3px 9px;font-size:11px;font-weight:700;cursor:pointer}
      .fob-ltog.is-on{background:#0f2b46;color:#fff;border-color:#0f2b46}
      .fob-ltog.is-xray{background:#7c3aed;color:#fff;border-color:#7c3aed}
      .fob-3d-hud{margin-top:7px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;font-size:11.2px;color:#334155;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:6px 10px}
      .fob-prog{height:8px;background:#e2e8f0;border-radius:999px;overflow:hidden;margin:8px 0}
      .fob-prog > div{height:100%;background:linear-gradient(90deg,#7c3aed,#0284c7);transition:width .25s ease}
      @media (max-width:1080px){.fob-body{grid-template-columns:1fr}.fob-grid2{grid-template-columns:1fr}.fob-kpis{grid-template-columns:repeat(3,1fr)}}
    `;
    document.head.appendChild(st);
  }

  async function apiJson(url, payload) {
    const opts = payload !== undefined
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }
      : { method: "GET" };
    const r = await fetch(url, opts);
    const txt = await r.text();
    let j = {};
    try { j = JSON.parse(txt); } catch (_) {}
    if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
    return j;
  }

  async function downloadPost(url, payload, fallbackName) {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!r.ok) {
      alert(`Download failed (${r.status})`);
      return;
    }
    const blob = await r.blob();
    const cd = r.headers.get("content-disposition") || "";
    const m = /filename="?([^"]+)"?/i.exec(cd);
    const fn = m ? m[1] : fallbackName;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = fn;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
  }

  function ensureOverlay() {
    injectCss();
    let ov = document.getElementById("dl-fob-overlay");
    if (!ov) {
      ov = document.createElement("div");
      ov.id = "dl-fob-overlay";
      document.body.appendChild(ov);
    }
    return ov;
  }

  async function checkMidasStatus() {
    try {
      const st = await apiJson("/api/midas/status");
      F.midasStatus = st.civil_api || { ok: false, status: "disconnected" };
    } catch (e) {
      F.midasStatus = { ok: false, status: "disconnected", error: e.message };
    }
    if (F.activeTab === "midas") renderMain();
  }

  async function runMidasFobChecks() {
    if (!F.cfg || F.midasRunning) return;
    F.midasRunning = true;
    F.midasError = null;
    F.midasProgress = 5;
    F.midasMsg = "Submitting 3D FOB model to MIDAS Civil NX...";
    F.midasLogs = [];
    renderMain();
    try {
      const start = await apiJson("/api/fob/midas/run", F.cfg);
      const jid = start.job_id;
      for (let i = 0; i < 180; i++) {
        await new Promise((res) => setTimeout(res, 1100));
        const st = await apiJson(`/api/fob/midas/status/${encodeURIComponent(jid)}`);
        F.midasProgress = st.progress_pct || 0;
        F.midasMsg = st.message || "";
        F.midasLogs = st.logs || [];
        if (st.state === "completed") {
          F.midasResult = st.result;
          F.midasRunning = false;
          renderMain();
          return;
        }
        if (st.state === "failed") {
          F.midasError = st.error || st.message || "MIDAS Civil NX run failed.";
          F.midasRunning = false;
          renderMain();
          return;
        }
        if (F.activeTab === "midas") renderMain();
      }
      F.midasError = "Timed out waiting for MIDAS Civil NX response.";
    } catch (e) {
      F.midasError = e.message;
    } finally {
      F.midasRunning = false;
      renderMain();
    }
  }

  async function runAnalyze() {
    if (!F.cfg) return;
    const seq = ++F.reqSeq;
    F.busy = true;
    try {
      const res = await apiJson("/api/fob/analyze", F.cfg);
      if (seq !== F.reqSeq) return;
      F.res = res;
      F.cfg = Object.assign({}, F.res.config);
      F.cadPreview = null;
      renderMain();
      if (F.activeTab === "cad") loadSheetPreview("FOB-SUP-01");
    } catch (e) {
      if (seq === F.reqSeq) console.error("[FOB Studio]", e);
    } finally {
      if (seq === F.reqSeq) F.busy = false;
    }
  }

  function scheduleAnalyze() {
    clearTimeout(F.timer);
    F.timer = setTimeout(runAnalyze, 200);
  }

  async function loadSheetPreview(sheetId) {
    if (!F.cfg) return;
    const cseq = ++F.cadSeq;
    F.cadLoading = true;
    renderMain();
    try {
      const payload = Object.assign({}, F.cfg, { sheet_id: sheetId });
      const res = await apiJson("/api/fob/drawings/sheet", payload);
      if (cseq !== F.cadSeq) return;
      F.cadPreview = res;
    } catch (e) {
      if (cseq === F.cadSeq) {
        F.cadPreview = null;
        console.error("[FOB CAD]", e);
      }
    } finally {
      if (cseq === F.cadSeq) {
        F.cadLoading = false;
        renderMain();
      }
    }
  }

  function renderFull() {
    const ov = ensureOverlay();
    const cfg = F.cfg || {};
    const secOpts = (cur) =>
      (F.sections || []).map((s) => `<option value="${esc(s)}"${s === cur ? " selected" : ""}>${esc(s)}</option>`).join("");
    const gradeOpts = (cur) =>
      (F.steelGrades || []).map((g) => `<option value="${esc(g.id)}"${g.id === cur ? " selected" : ""}>${esc(g.label)}</option>`).join("");
    const sorOpts = (cur) =>
      (F.sorSchedules || []).map((s) => `<option value="${esc(s.sor_id)}"${s.sor_id === cur ? " selected" : ""}>${esc(s.name)}</option>`).join("");
    const ftypeOpts = (cur) =>
      (F.structuralTypes || []).map((t) => `<option value="${esc(t.id)}"${t.id === cur ? " selected" : ""}>${esc(t.label)} (${esc(t.span_range)})</option>`).join("");
    const layoutOpts = (cur) =>
      (F.layoutTypes || []).map((l) => `<option value="${esc(l.id)}"${l.id === cur ? " selected" : ""}>${esc(l.label)}</option>`).join("");
    const crossOpts = (cur) =>
      (F.crossingTypes || []).map((c) => `<option value="${esc(c.id)}"${c.id === cur ? " selected" : ""}>${esc(c.label)}</option>`).join("");
    const supOpts = (cur) =>
      (F.supportTypes && F.supportTypes.length ? F.supportTypes : [
        { id: "twin_braced_portal", label: "Twin-Column X-Braced Steel Portal" },
        { id: "single_median_pier", label: "Single-Post Median T-Pier / Hammerhead" },
        { id: "rcc_pier", label: "RCC Circular Pier + Cap (M35)" },
      ]).map((s) => `<option value="${esc(s.id)}"${s.id === cur ? " selected" : ""}>${esc(s.label)}</option>`).join("");

    const spansStr = (cfg.span_lengths_m || [26, 26]).join(", ");

    ov.innerHTML = `
      <div class="fob-top">
        <div class="fob-brand">
          <button type="button" class="fob-btn back" id="fob-go-launcher" title="Return to Bridge Suite Start Screen">🏠 All Modules</button>
          <button type="button" class="fob-btn back" id="fob-close" title="Switch to National & Highway Road Bridges">🛣️ Road Bridges</button>
          <span style="font-size:15px;font-weight:800">🚶 Foot Over Bridges (FOB) &amp; Skywalk Suite</span>
          <span class="fob-badge">IRC:103 · IS:800 · MIDAS Civil NX</span>
        </div>
        <div class="fob-presets">
          <select id="fob-preset-select" class="fob-pselect" title="Load real calibrated FOB project preset">
            ${(F.presets || []).map((p) => `<option value="${esc(p.preset_id)}"${p.preset_id === cfg.preset_id ? " selected" : ""}>★ ${esc(p.project_name.replace(/^Construction of /i, "").slice(0, 56))}</option>`).join("")}
          </select>
        </div>
        <div class="fob-actions">
          <button type="button" class="fob-btn midas" id="fob-top-midas">⚡ MIDAS Check</button>
          <button type="button" class="fob-btn ok" id="fob-dl-xlsx">⬇ BOQ (.xlsx)</button>
          <button type="button" class="fob-btn pri" id="fob-dl-zip8">⬇ 8-Sheet CAD</button>
          <button type="button" class="fob-btn" id="fob-dl-pdf">⬇ DBR (.pdf)</button>
        </div>
      </div>
      <div class="fob-body">
        <aside class="fob-side" id="fob-inputs">
          <details class="fob-sec" open>
            <summary>1. FOB Structural Type, Crossing &amp; Layout</summary>
            <div class="fob-sec-in">
              <div class="fob-fld full"><label>Project Title</label><input id="fi-name" value="${esc(cfg.project_name || "")}"></div>
              <div class="fob-fld full"><label>FOB Structural System (9 Types)</label><select id="fi-ftype">${ftypeOpts(cfg.fob_type || "warren_truss")}</select></div>
              <div class="fob-fld full"><label>Crossing Environment (IRC:103 / RDSO OHE)</label><select id="fi-cross">${crossOpts(cfg.crossing_type || "national_highway")}</select></div>
              <div class="fob-fld full"><label>Plan Layout Topology (6 Layouts)</label><select id="fi-layout">${layoutOpts(cfg.layout_plan || "I_plan")}</select></div>
              <div class="fob-fld"><label>No. of Main Spans</label><input type="number" min="1" max="4" id="fi-nspans" value="${cfg.n_spans || 2}"></div>
              <div class="fob-fld"><label>Skew Angle (deg)</label><input type="number" step="1" min="0" max="35" id="fi-skew" value="${cfg.skew_deg || 0}"></div>
              <div class="fob-fld full"><label>Span Lengths (m, comma-separated)</label><input id="fi-spans" value="${esc(spansStr)}"></div>
              <div class="fob-fld"><label>End Landing (m)</label><input type="number" step="0.25" id="fi-land" value="${cfg.landing_len_m || 4.0}"></div>
              <div class="fob-fld"><label>Skywalk Arm (m)</label><input type="number" step="1" id="fi-arm" value="${cfg.skywalk_arm_m || 0}"></div>
            </div>
          </details>

          <details class="fob-sec" open>
            <summary>2. Walkway Geometry, Deck, Canopy &amp; Hoarding</summary>
            <div class="fob-sec-in">
              <div class="fob-fld"><label>Walkway Width B (m)</label><input type="number" step="0.1" id="fi-w" value="${cfg.walkway_width_m || 3.0}"></div>
              <div class="fob-fld"><label>Road/Track Clear Ht (m)</label><input type="number" step="0.1" id="fi-hclr" value="${cfg.clear_headroom_m || 6.6}"></div>
              <div class="fob-fld"><label>Truss/Girder Depth (m)</label><input type="number" step="0.1" id="fi-htr" value="${cfg.truss_depth_m || 3.0}"></div>
              <div class="fob-fld"><label>Panel Spacing (m)</label><input type="number" step="0.05" id="fi-pan" value="${cfg.panel_spacing_m || 2.2}"></div>
              <div class="fob-fld"><label>Arch Rise (m)</label><input type="number" step="0.2" id="fi-archr" value="${cfg.arch_rise_m || 6.2}"></div>
              <div class="fob-fld"><label>Pylon Ht (Cable-Stayed)</label><input type="number" step="0.5" id="fi-pylon" value="${cfg.pylon_height_m || 15.0}"></div>
              <div class="fob-fld full"><label>Decking System</label>
                <select id="fi-deck">
                  <option value="ss409m_chequered_6mm"${cfg.deck_type === "ss409m_chequered_6mm" ? " selected" : ""}>SS 409M Chequered Plate 6mm</option>
                  <option value="ms_chequered_6mm"${cfg.deck_type === "ms_chequered_6mm" ? " selected" : ""}>MS Chequered Plate 6mm (CD Chowk / Sec-14 R1)</option>
                  <option value="ms_chequered_10mm"${cfg.deck_type === "ms_chequered_10mm" ? " selected" : ""}>MS Chequered Plate 10mm (Sheetla Mata)</option>
                  <option value="composite_rcc_125mm"${cfg.deck_type === "composite_rcc_125mm" ? " selected" : ""}>125mm M35 Composite RCC Slab + Anti-Skid Tiles</option>
                </select>
              </div>
              <div class="fob-fld"><label>Canopy / Roof</label>
                <select id="fi-roof">
                  <option value="arch_galvalume"${cfg.roof_type === "arch_galvalume" ? " selected" : ""}>Arch Galvalume</option>
                  <option value="pitched_sheet"${cfg.roof_type === "pitched_sheet" ? " selected" : ""}>Pitched Sheet</option>
                  <option value="polycarbonate_skylight"${cfg.roof_type === "polycarbonate_skylight" ? " selected" : ""}>Polycarbonate Skylight</option>
                  <option value="open"${cfg.roof_type === "open" ? " selected" : ""}>Open Sky (No Roof)</option>
                </select>
              </div>
              <div class="fob-fld"><label>Hoarding Ht (m)</label><input type="number" step="0.2" id="fi-hoardh" value="${cfg.hoarding_height_m || 1.6}"></div>
              <div class="fob-fld full">
                <label class="fob-chk"><input type="checkbox" id="fi-hoard"${cfg.has_hoarding ? " checked" : ""}> Advertisement Hoarding / Side Cladding (IS:875 Wind)</label>
              </div>
            </div>
          </details>

          <details class="fob-sec" open>
            <summary>3. Universal Access: Stairs, Ramps, Escalators &amp; Lifts</summary>
            <div class="fob-sec-in">
              <div class="fob-fld"><label>Staircases (Nos)</label><input type="number" min="0" max="4" id="fi-nst" value="${cfg.n_stairs ?? 2}"></div>
              <div class="fob-fld"><label>Stair Width (m)</label><input type="number" step="0.1" id="fi-stw" value="${cfg.stair_width_m || 2.2}"></div>
              <div class="fob-fld"><label>Riser (mm, ≤150)</label><input type="number" step="5" id="fi-riser" value="${cfg.stair_riser_mm || 150}"></div>
              <div class="fob-fld"><label>Tread (mm, ≥300)</label><input type="number" step="10" id="fi-tread" value="${cfg.stair_tread_mm || 300}"></div>
              <div class="fob-fld"><label>Accessible Ramps (Nos)</label><input type="number" min="0" max="4" id="fi-nramp" value="${cfg.n_ramps ?? 0}"></div>
              <div class="fob-fld"><label>Ramp Slope (1:N)</label>
                <select id="fi-rgrad">
                  <option value="12"${Number(cfg.ramp_gradient) === 12 ? " selected" : ""}>1:12 (Max HG 2021)</option>
                  <option value="15"${Number(cfg.ramp_gradient || 15) === 15 ? " selected" : ""}>1:15 (Standard)</option>
                  <option value="20"${Number(cfg.ramp_gradient) === 20 ? " selected" : ""}>1:20 (Preferred IRC:103)</option>
                </select>
              </div>
              <div class="fob-fld"><label>Escalators (1000mm)</label><input type="number" min="0" max="4" id="fi-nesc" value="${cfg.n_escalators ?? 2}"></div>
              <div class="fob-fld"><label>Glass Lifts (Nos)</label><input type="number" min="0" max="4" id="fi-nlft" value="${cfg.n_lifts ?? 0}"></div>
              <div class="fob-fld"><label>Ramp Width (m)</label><input type="number" step="0.1" min="1.2" max="3.0" id="fi-rw" value="${cfg.ramp_width_m || 1.8}"></div>
            </div>
          </details>

          <details class="fob-sec">
            <summary>4. Steel Sections &amp; Material Grades</summary>
            <div class="fob-sec-in">
              <div class="fob-fld full"><label>Primary Steel Grade</label><select id="fi-grade">${gradeOpts(cfg.steel_grade)}</select></div>
              <div class="fob-fld full"><label>Main Portal Column / Pylon</label><select id="fi-col">${secOpts(cfg.col_section)}</select></div>
              <div class="fob-fld full"><label>Main Chords / Arch Rib / Girder</label><select id="fi-chd">${secOpts(cfg.chord_section)}</select></div>
              <div class="fob-fld full"><label>Web Diagonals / Hangers</label><select id="fi-web">${secOpts(cfg.web_section)}</select></div>
              <div class="fob-fld full"><label>Portal &amp; Wind Bracing</label><select id="fi-brc">${secOpts(cfg.bracing_section)}</select></div>
              <div class="fob-fld full"><label>Railing Type</label>
                <select id="fi-rail">
                  <option value="ss304_tubular"${cfg.railing_type === "ss304_tubular" ? " selected" : ""}>SS-304 Tubular Dual Handrail</option>
                  <option value="ms_tubular"${cfg.railing_type === "ms_tubular" ? " selected" : ""}>MS 40NB/25NB Pipe Railing (HSR 27.43)</option>
                </select>
              </div>
            </div>
          </details>

          <details class="fob-sec">
            <summary>5. Loads, Wind, Seismic &amp; Cl. 222 Collision</summary>
            <div class="fob-sec-in">
              <div class="fob-fld"><label>Pedestrian LL (kN/m²)</label><input type="number" step="0.5" id="fi-ll" value="${cfg.pedestrian_ll_kpa || 5.0}"></div>
              <div class="fob-fld"><label>Railing Horiz (kN/m)</label><input type="number" step="0.25" id="fi-rh" value="${cfg.railing_horiz_kn_m || 1.5}"></div>
              <div class="fob-fld full">
                <label class="fob-chk"><input type="checkbox" id="fi-llred"${cfg.apply_irc6_ll_reduction ? " checked" : ""}> Apply IRC:6 Cl.206.3 Span LL Reduction</label>
              </div>
              <div class="fob-fld"><label>Wind Vb (m/s)</label><input type="number" step="1" id="fi-vb" value="${cfg.wind_vb_ms || 47}"></div>
              <div class="fob-fld"><label>Seismic Zone</label>
                <select id="fi-zone">
                  ${["II", "III", "IV", "V"].map((z) => `<option value="${z}"${z === cfg.seismic_zone ? " selected" : ""}>Zone ${z}</option>`).join("")}
                </select>
              </div>
              <div class="fob-fld"><label>Pier Road Offset (m)</label><input type="number" step="0.5" id="fi-poff" value="${cfg.pier_road_offset_m ?? 2.5}"></div>
              <div class="fob-fld"><label>Terrain Cat (1–4)</label><input type="number" min="1" max="4" id="fi-tcat" value="${cfg.terrain_cat || 2}"></div>
              <div class="fob-fld full">
                <label class="fob-chk"><input type="checkbox" id="fi-pprot"${cfg.pier_crash_protected !== false ? " checked" : ""}> Median Pier Crash-Barrier Protected (IRC:6 Cl.222)</label>
              </div>
            </div>
          </details>

          <details class="fob-sec">
            <summary>6. Support Pier, Substructure, Piles &amp; SOR</summary>
            <div class="fob-sec-in">
              <div class="fob-fld full"><label>Support / Pier System (3 Types)</label><select id="fi-sup">${supOpts(cfg.support_type || "twin_braced_portal")}</select></div>
              <div class="fob-fld full"><label>Foundation System</label>
                <select id="fi-fnd">
                  <option value="open_footing"${cfg.foundation_type === "open_footing" ? " selected" : ""}>Isolated &amp; Combined Open Footings (RCDC)</option>
                  <option value="raft"${cfg.foundation_type === "raft" ? " selected" : ""}>Combined Raft Foundation (Low SBC)</option>
                  <option value="bored_piles"${cfg.foundation_type === "bored_piles" ? " selected" : ""}>Bored Cast-in-Situ RCC Piles + Caps (IS:2911)</option>
                </select>
              </div>
              <div class="fob-fld"><label>Soil SBC (kPa)</label><input type="number" step="10" id="fi-sbc" value="${cfg.sbc_kpa || 120}"></div>
              <div class="fob-fld"><label>Concrete fck (MPa)</label><input type="number" step="5" id="fi-fck" value="${cfg.fck_fnd_mpa || 35}"></div>
              <div class="fob-fld"><label>Pile Dia (mm)</label><input type="number" step="50" id="fi-pdia" value="${cfg.pile_dia_mm || 750}"></div>
              <div class="fob-fld"><label>Pile Len (m)</label><input type="number" step="1" id="fi-plen" value="${cfg.pile_len_m || 14}"></div>
              <div class="fob-fld"><label>Main Df (m)</label><input type="number" step="0.1" id="fi-dfm" value="${cfg.df_main_m || 2.0}"></div>
              <div class="fob-fld"><label>Mid Pier Df (m)</label><input type="number" step="0.1" id="fi-dfmid" value="${cfg.df_mid_m || 2.0}"></div>
              <div class="fob-fld full"><label>BOQ SOR Schedule</label><select id="fi-sor">${sorOpts(cfg.sor_id || "haryana_hsr_gmda_2024")}</select></div>
            </div>
          </details>
        </aside>
        <section class="fob-main">
          <div class="fob-kpis" id="fob-kpis"></div>
          <div class="fob-tabs" id="fob-tabs">
            <button type="button" class="fob-tab${F.activeTab === "views" ? " is-active" : ""}" data-ftab="views">📐 2D Views</button>
            <button type="button" class="fob-tab${F.activeTab === "view3d" ? " is-active" : ""}" data-ftab="view3d">🧊 3D Model</button>
            <button type="button" class="fob-tab${F.activeTab === "checks" ? " is-active" : ""}" data-ftab="checks">✅ Code Checks &amp; Vibration</button>
            <button type="button" class="fob-tab${F.activeTab === "midas" ? " is-active" : ""}" data-ftab="midas">⚡ MIDAS Civil NX</button>
            <button type="button" class="fob-tab${F.activeTab === "substruct" ? " is-active" : ""}" data-ftab="substruct">🏗️ Substructure &amp; Plates</button>
            <button type="button" class="fob-tab${F.activeTab === "boq" ? " is-active" : ""}" data-ftab="boq">💰 10-Sheet BOQ</button>
            <button type="button" class="fob-tab${F.activeTab === "cad" ? " is-active" : ""}" data-ftab="cad">📄 8-Sheet CAD &amp; DBR</button>
          </div>
          <div class="fob-pane" id="fob-pane"></div>
        </section>
      </div>
    `;

    ov.querySelector("#fob-go-launcher").onclick = () => {
      if (window.DL_SUITE_LAUNCHER) window.DL_SUITE_LAUNCHER.openLauncher();
      else closeStudio();
    };
    ov.querySelector("#fob-close").onclick = () => {
      if (window.DL_SUITE_LAUNCHER) window.DL_SUITE_LAUNCHER.openRoadBridges();
      else closeStudio();
    };
    ov.querySelector("#fob-preset-select").onchange = (ev) => {
      const pid = ev.target.value;
      const hit = F.presets.find((p) => p.preset_id === pid);
      if (hit) {
        F.cfg = JSON.parse(JSON.stringify(hit));
        F.midasResult = null;
        renderFull();
        runAnalyze();
      }
    };
    ov.querySelector("#fob-top-midas").onclick = () => {
      F.activeTab = "midas";
      ov.querySelectorAll("[data-ftab]").forEach((x) => x.classList.toggle("is-active", x.dataset.ftab === "midas"));
      checkMidasStatus();
      renderMain();
    };
    ov.querySelector("#fob-dl-xlsx").onclick = () => downloadPost("/api/fob/boq/xlsx", F.cfg, `FOB_10Sheet_BOQ_${F.cfg.preset_id || "custom"}.xlsx`);
    ov.querySelector("#fob-dl-zip8").onclick = () => downloadPost("/api/fob/drawings/zip", Object.assign({}, F.cfg, { include_fabrication: true }), `FOB_8Sheet_GFC_Fab_CAD_${F.cfg.preset_id || "custom"}.zip`);
    ov.querySelector("#fob-dl-pdf").onclick = () => downloadPost("/api/fob/report", Object.assign({}, F.cfg, { format: "pdf", midas_results: F.midasResult }), `FOB_DBR_Report_${F.cfg.preset_id || "custom"}.pdf`);

    ov.querySelectorAll("[data-ftab]").forEach((b) => {
      b.onclick = () => {
        F.activeTab = b.dataset.ftab;
        ov.querySelectorAll("[data-ftab]").forEach((x) => x.classList.toggle("is-active", x === b));
        renderMain();
        if (F.activeTab === "cad" && !F.cadPreview) loadSheetPreview("FOB-SUP-01");
        if (F.activeTab === "midas" && !F.midasStatus) checkMidasStatus();
      };
    });

    const syncInputs = () => {
      const spRaw = String(ov.querySelector("#fi-spans").value || "")
        .split(",")
        .map((x) => parseFloat(x.trim()))
        .filter((x) => Number.isFinite(x) && x > 5);
      const nSp = Math.max(1, Math.min(4, parseInt(ov.querySelector("#fi-nspans").value, 10) || 2));
      const spans = spRaw.length ? spRaw.slice(0, nSp) : [25.0];
      while (spans.length < nSp) spans.push(spans[spans.length - 1]);

      Object.assign(F.cfg, {
        project_name: ov.querySelector("#fi-name").value,
        fob_type: ov.querySelector("#fi-ftype").value,
        crossing_type: ov.querySelector("#fi-cross").value,
        layout_plan: ov.querySelector("#fi-layout").value,
        n_spans: nSp,
        span_lengths_m: spans,
        skew_deg: parseFloat(ov.querySelector("#fi-skew").value) || 0,
        landing_len_m: parseFloat(ov.querySelector("#fi-land").value) || 4.0,
        skywalk_arm_m: parseFloat(ov.querySelector("#fi-arm").value) || 0.0,
        walkway_width_m: parseFloat(ov.querySelector("#fi-w").value) || 3.0,
        clear_headroom_m: parseFloat(ov.querySelector("#fi-hclr").value) || 6.6,
        truss_depth_m: parseFloat(ov.querySelector("#fi-htr").value) || 3.0,
        panel_spacing_m: parseFloat(ov.querySelector("#fi-pan").value) || 2.2,
        arch_rise_m: parseFloat(ov.querySelector("#fi-archr").value) || 6.2,
        pylon_height_m: parseFloat(ov.querySelector("#fi-pylon").value) || 15.0,
        deck_type: ov.querySelector("#fi-deck").value,
        roof_type: ov.querySelector("#fi-roof").value,
        has_hoarding: ov.querySelector("#fi-hoard").checked,
        hoarding_height_m: parseFloat(ov.querySelector("#fi-hoardh").value) || 1.6,
        n_stairs: parseInt(ov.querySelector("#fi-nst").value, 10) || 0,
        stair_width_m: parseFloat(ov.querySelector("#fi-stw").value) || 2.2,
        stair_riser_mm: parseInt(ov.querySelector("#fi-riser").value, 10) || 150,
        stair_tread_mm: parseInt(ov.querySelector("#fi-tread").value, 10) || 300,
        n_ramps: parseInt(ov.querySelector("#fi-nramp").value, 10) || 0,
        ramp_gradient: parseInt(ov.querySelector("#fi-rgrad").value, 10) || 15,
        ramp_width_m: parseFloat(ov.querySelector("#fi-rw").value) || 1.8,
        n_escalators: parseInt(ov.querySelector("#fi-nesc").value, 10) || 0,
        n_lifts: parseInt(ov.querySelector("#fi-nlft").value, 10) || 0,
        steel_grade: ov.querySelector("#fi-grade").value,
        col_section: ov.querySelector("#fi-col").value,
        chord_section: ov.querySelector("#fi-chd").value,
        web_section: ov.querySelector("#fi-web").value,
        bracing_section: ov.querySelector("#fi-brc").value,
        railing_type: ov.querySelector("#fi-rail").value,
        pedestrian_ll_kpa: parseFloat(ov.querySelector("#fi-ll").value) || 5.0,
        railing_horiz_kn_m: parseFloat(ov.querySelector("#fi-rh").value) || 1.5,
        apply_irc6_ll_reduction: ov.querySelector("#fi-llred").checked,
        wind_vb_ms: parseFloat(ov.querySelector("#fi-vb").value) || 47,
        seismic_zone: ov.querySelector("#fi-zone").value,
        pier_road_offset_m: parseFloat(ov.querySelector("#fi-poff").value) || 2.5,
        terrain_cat: parseInt(ov.querySelector("#fi-tcat").value, 10) || 2,
        pier_crash_protected: ov.querySelector("#fi-pprot").checked,
        support_type: ov.querySelector("#fi-sup").value,
        foundation_type: ov.querySelector("#fi-fnd").value,
        sbc_kpa: parseFloat(ov.querySelector("#fi-sbc").value) || 120,
        fck_fnd_mpa: parseInt(ov.querySelector("#fi-fck").value, 10) || 35,
        fck_ped_mpa: parseInt(ov.querySelector("#fi-fck").value, 10) || 35,
        pile_dia_mm: parseInt(ov.querySelector("#fi-pdia").value, 10) || 750,
        pile_len_m: parseFloat(ov.querySelector("#fi-plen").value) || 14,
        df_main_m: parseFloat(ov.querySelector("#fi-dfm").value) || 2.0,
        df_mid_m: parseFloat(ov.querySelector("#fi-dfmid").value) || 2.0,
        sor_id: ov.querySelector("#fi-sor").value,
      });
      scheduleAnalyze();
    };
    ov.querySelectorAll("#fob-inputs input, #fob-inputs select").forEach((inp) => {
      inp.addEventListener("change", syncInputs);
      if (inp.tagName === "INPUT" && inp.type !== "checkbox") inp.addEventListener("input", syncInputs);
    });
  }

  function pill(st) {
    const s = String(st || "PASS").toUpperCase();
    const cls = s === "PASS" ? "ok" : s === "WARN" || s === "CHECK" ? "warn" : "fail";
    return `<span class="fob-pill ${cls}">${esc(s)}</span>`;
  }

  function renderMain() {
    const ov = document.getElementById("dl-fob-overlay");
    if (!ov || !F.res) return;
    const r = F.res;
    const geo = r.geometry;
    const qty = r.quantities;
    const boq = r.boq;
    const sum = r.summary;
    const vib = r.vibration || {};

    const kEl = ov.querySelector("#fob-kpis");
    if (kEl) {
      kEl.innerHTML = `
        <div class="fob-kpi"><span>System &amp; Length</span><b>${esc(geo.fob_type.replace("_", " ").toUpperCase())} · ${geo.total_length_m.toFixed(1)}m</b></div>
        <div class="fob-kpi"><span>Structural Steel</span><b>${qty.total_struct_steel_mt.toFixed(2)} MT</b></div>
        <div class="fob-kpi"><span>RCC / Rebar</span><b>${qty.rcc_sub_fnd_m3.toFixed(1)} m³ / ${qty.rebar_fnd_mt.toFixed(2)} MT</b></div>
        <div class="fob-kpi"><span>Deflection δ / Lim</span><b>${sum.delta_ll_mm} / ${sum.def_lim_mm} mm</b></div>
        <div class="fob-kpi"><span>Vibration fv / fh</span><b>${(vib.fn_vert_hz || 0).toFixed(2)} / ${(vib.fn_lat_hz || 0).toFixed(2)} Hz</b></div>
        <div class="fob-kpi"><span>Est. Total Cost</span><b>₹ ${boq.grand_total_cr.toFixed(3)} Cr ${sum.fails === 0 ? "✅" : "⚠️"}</b></div>
      `;
    }

    const pEl = ov.querySelector("#fob-pane");
    if (!pEl) return;

    if (F.activeTab === "views") {
      pEl.innerHTML = `
        <div class="fob-card">
          <h3>Longitudinal Elevation (Section A-A) — ${esc(r.config.fob_type.replace("_", " ").toUpperCase())} · Spans ${geo.spans_m.join("m + ")}m · Clear Headroom +${geo.clear_headroom_m.toFixed(2)}m</h3>
          ${r.svgs.elevation_svg}
        </div>
        <div class="fob-grid2">
          <div class="fob-card"><h3>Key, Access &amp; Foundation Plan (${esc(r.config.layout_plan.toUpperCase())})</h3>${r.svgs.plan_svg}</div>
          <div class="fob-card"><h3>Portal Cross-Section (Section B-B)</h3>${r.svgs.xsec_svg}</div>
        </div>
      `;
      return;
    }

    if (F.activeTab === "view3d") {
      const st3 = window.DL_FOB_3D && window.DL_FOB_3D.getState ? window.DL_FOB_3D.getState() : { xray: false, vis: { canopy: true, access: true, railings: true, foundations: true, hoarding: true, env: true } };
      pEl.innerHTML = `
        <div class="fob-card">
          <div class="fob-3d-bar">
            <h3 style="margin:0">🧊 1:1 Engineering 3D WebGL FOB Model — ${esc(r.config.fob_type.replace(/_/g, " ").toUpperCase())} (${esc(r.config.layout_plan.replace(/_/g, " ").toUpperCase())})</h3>
            <div style="display:flex;gap:5px;flex-wrap:wrap">
              <button type="button" class="fob-btn" data-v3="iso">Isometric</button>
              <button type="button" class="fob-btn" data-v3="elev">Elevation</button>
              <button type="button" class="fob-btn" data-v3="plan">Top Plan</button>
              <button type="button" class="fob-btn" data-v3="end">Portal End</button>
              <button type="button" class="fob-btn" data-v3="access">🪜 Access Close-Up</button>
              <button type="button" class="fob-btn midas" data-v3="substruct">🧱 Subsurface / Piles</button>
              <button type="button" class="fob-btn" data-v3="walk">🚶 Walkthrough</button>
              <button type="button" class="fob-btn" id="fob-3d-expand">${F.view3dExpanded ? "🗗 Compact" : "⛶ Expand"}</button>
              <button type="button" class="fob-btn pri" id="fob-dl-3ddxf">⬇ Pure 3D DXF</button>
            </div>
          </div>
          <div class="fob-3d-layers">
            <span style="font-size:10.8px;font-weight:800;color:#475569;margin-right:3px">3D Layers:</span>
            <button type="button" class="fob-ltog${st3.xray ? " is-xray" : ""}" data-l3="xray">🔍 X-Ray Ground (Piles/Pits)</button>
            <button type="button" class="fob-ltog${st3.vis.canopy ? " is-on" : ""}" data-l3="canopy">🏠 Canopy</button>
            <button type="button" class="fob-ltog${st3.vis.access ? " is-on" : ""}" data-l3="access">🪜 Stairs/Esc/Ramp/Lift</button>
            <button type="button" class="fob-ltog${st3.vis.railings ? " is-on" : ""}" data-l3="railings">🛡️ Railings/OHE</button>
            <button type="button" class="fob-ltog${st3.vis.foundations ? " is-on" : ""}" data-l3="foundations">🧱 Footings &amp; Piles</button>
            <button type="button" class="fob-ltog${st3.vis.hoarding ? " is-on" : ""}" data-l3="hoarding">🪧 Hoarding</button>
            <button type="button" class="fob-ltog${st3.vis.env ? " is-on" : ""}" data-l3="env">🛣️ Road / Tracks</button>
          </div>
          <div class="fob-3d-wrap${F.view3dExpanded ? " is-expanded" : ""}" id="fob-3d-canvas"></div>
          <div class="fob-3d-hud">
            <span><b>Synced 1:1:</b> ${esc(r.config.support_type.replace(/_/g, " ").toUpperCase())} · ${esc(r.config.foundation_type.replace(/_/g, " ").toUpperCase())}${r.config.foundation_type === "bored_piles" ? ` (Ø${r.config.pile_dia_mm}×${r.config.pile_len_m}m)` : ""} · Spans [${geo.spans_m.join("+")}m] · Skew ${r.config.skew_deg}° · ${r.config.n_stairs} Stairs · ${r.config.n_escalators} Esc · ${r.config.n_ramps} Ramps · ${r.config.n_lifts} Lifts</span>
            <span style="color:#64748b">Left-Drag Orbit · Right/Shift-Drag Pan · Scroll Zoom</span>
          </div>
        </div>
      `;
      const syncLayerPills = () => {
        if (!window.DL_FOB_3D || !window.DL_FOB_3D.getState) return;
        const cur = window.DL_FOB_3D.getState();
        pEl.querySelectorAll("[data-l3]").forEach((btn) => {
          const k = btn.dataset.l3;
          if (k === "xray") btn.classList.toggle("is-xray", !!cur.xray);
          else btn.classList.toggle("is-on", !!cur.vis[k]);
        });
      };
      pEl.querySelectorAll("[data-v3]").forEach((b) => {
        b.onclick = () => {
          if (window.DL_FOB_3D) {
            window.DL_FOB_3D.setView(b.dataset.v3);
            syncLayerPills();
          }
        };
      });
      pEl.querySelectorAll("[data-l3]").forEach((b) => {
        b.onclick = () => {
          if (!window.DL_FOB_3D) return;
          const k = b.dataset.l3;
          const cur = window.DL_FOB_3D.getState();
          const next = k === "xray" ? !cur.xray : !cur.vis[k];
          window.DL_FOB_3D.setLayer(k, next);
          syncLayerPills();
        };
      });
      const expBtn = pEl.querySelector("#fob-3d-expand");
      if (expBtn) {
        expBtn.onclick = () => {
          F.view3dExpanded = !F.view3dExpanded;
          const wrap = pEl.querySelector("#fob-3d-canvas");
          if (wrap) wrap.classList.toggle("is-expanded", F.view3dExpanded);
          expBtn.textContent = F.view3dExpanded ? "🗗 Compact" : "⛶ Expand";
          setTimeout(() => { if (window.DL_FOB_3D) window.DL_FOB_3D.resize(); }, 230);
        };
      }
      const b3d = pEl.querySelector("#fob-dl-3ddxf");
      if (b3d) b3d.onclick = () => downloadPost("/api/fob/3d-dxf", F.cfg, `FOB_Pure_3D_${F.cfg.preset_id || "custom"}.dxf`);
      setTimeout(() => {
        const host = pEl.querySelector("#fob-3d-canvas");
        if (host && window.DL_FOB_3D) {
          window.DL_FOB_3D.mount(host, r);
          syncLayerPills();
        }
      }, 20);
      return;
    }

    if (F.activeTab === "checks") {
      const ld = r.loads;
      pEl.innerHTML = `
        <div class="fob-card">
          <h3>Gravity (IRC:6 Cl.206), Wind (IS:875 Pt.3-2015) &amp; Seismic (IS:1893:2016) Design Loads</h3>
          <div style="font-size:12px;line-height:1.65;color:#1e293b">
            <b>Gravity &amp; Pedestrian LL:</b> Effective Crowd LL = <b>${ld.ped_ll_eff_kpa} kN/m²</b> (${ld.ll_ped_kN_m} kN/m) · Self-Wt = ${ld.sw_truss_kN_m} kN/m · Deck/Roof DL = ${ld.dl_deck_kN_m} kN/m → <b>ULS w<sub>u</sub> = ${ld.w_uls_kN_m} kN/m</b> (IRC:6 Cl.208.4 Impact = 0).<br>
            <b>Wind (IS:875 Pt.3):</b> V<sub>b</sub>=${ld.wind_Vb_ms} m/s → V<sub>z</sub>=${ld.wind_Vz_ms} m/s → P<sub>z</sub>=${ld.wind_Pz_kpa} kPa → <b>P<sub>d</sub>=${ld.wind_Pd_kpa} kPa</b> → Lateral Wind = <b>${ld.wind_line_kN_m} kN/m</b> ${r.config.has_hoarding ? "(incl. Advertisement Hoarding)" : ""}.<br>
            <b>Seismic (IS:1893):</b> Zone ${ld.seismic_zone} (Z=${ld.seismic_Z}) · A<sub>h</sub>=<b>${ld.seismic_Ah}</b> · Seismic Wt W=${ld.seismic_W_kN.toLocaleString()} kN → <b>V<sub>b</sub>=${ld.seismic_Vb_kN} kN</b>.
          </div>
        </div>
        <div class="fob-card">
          <h3>Dynamic Pedestrian Vibration Comfort (EN 1990 Annex A2 / SETRA / HIVOSS)</h3>
          <div style="font-size:12px;line-height:1.6;background:#eff6ff;border-left:4px solid #0284c7;padding:8px 12px;border-radius:6px">
            <b>Vertical Frequency f<sub>v</sub>:</b> ${vib.fn_vert_hz} Hz (Threshold ≥ 5.0 Hz) · Peak a<sub>v</sub> = <b>${vib.acc_vert_ms2} m/s²</b> (EN 1990 Limit ≤ 0.70 m/s²)<br>
            <b>Lateral Frequency f<sub>h</sub>:</b> ${vib.fn_lat_hz} Hz (Lock-in Threshold ≥ 2.5 Hz) · Peak a<sub>h</sub> = <b>${vib.acc_lat_ms2} m/s²</b> (EN 1990 Limit ≤ 0.20 m/s²)<br>
            <b>Comfort Verdict:</b> <b style="color:#0f2b46">${esc(vib.comfort_class || "")}</b> (Damping ξ = ${(vib.damping_ratio * 100).toFixed(1)}%) — <i>Run the ⚡ MIDAS Civil NX tab for exact 3D Lanczos Eigenvalue modal verification!</i>
          </div>
        </div>
        <div class="fob-card">
          <h3>Structural Steel / Composite / Arch / Collision Checks (IS:800:2007 · IRC:24 · IRC:6 Cl.222)</h3>
          <table class="fob-tbl">
            <thead><tr><th>Mark</th><th>Member / Criterion</th><th>Section / Basis</th><th>Demand</th><th>Capacity / Limit</th><th>D/C</th><th>Status</th></tr></thead>
            <tbody>${r.member_checks.map((m) => `<tr><td><b>${esc(m.mark)}</b></td><td>${esc(m.member)}</td><td>${esc(m.section)}</td><td>${esc(m.demand)}</td><td>${esc(m.capacity)}</td><td><b>${Number(m.dc).toFixed(3)}</b></td><td>${pill(m.status)}</td></tr>`).join("")}</tbody>
          </table>
        </div>
        <div class="fob-card">
          <h3>IRC:103-2022 &amp; Harmonised Guidelines 2021 Universal Accessibility Audit</h3>
          <table class="fob-tbl">
            <thead><tr><th>Code Clause</th><th>Parameter</th><th>Provided</th><th>Minimum Requirement</th><th>Status</th></tr></thead>
            <tbody>${(r.irc103_checks || []).map((c) => `<tr><td><b>${esc(c.clause)}</b></td><td>${esc(c.parameter)}</td><td>${esc(c.provided)}</td><td>${esc(c.required)}</td><td>${pill(c.status)}</td></tr>`).join("")}</tbody>
          </table>
        </div>
      `;
      return;
    }

    if (F.activeTab === "midas") {
      const ms = F.midasStatus;
      const connected = ms && ms.ok;
      const mr = F.midasResult;
      pEl.innerHTML = `
        <div class="fob-card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
            <div>
              <h3 style="margin:0 0 4px">⚡ MIDAS Civil NX Live 3D FEA, Modal Vibration (EIGV) &amp; IS:800 Verification</h3>
              <div style="font-size:12px;color:#475569">
                Connection: ${connected
                  ? `<span class="fob-pill ok">CONNECTED · ${esc(ms.version || "MIDAS Civil NX")}</span>`
                  : `<span class="fob-pill warn">NOT CONNECTED · ${esc((ms && ms.error) || "Open Civil NX -> Apps -> API -> Connect")}</span>`}
              </div>
            </div>
            <div style="display:flex;gap:7px;flex-wrap:wrap">
              <button type="button" class="fob-btn" id="fob-midas-ping">🔄 Refresh Status</button>
              <button type="button" class="fob-btn ok" id="fob-midas-mct">⬇ Export .mct File (Offline Import)</button>
              <button type="button" class="fob-btn midas" id="fob-midas-run"${F.midasRunning ? " disabled" : ""}>${F.midasRunning ? "⏳ Running 3D FEA..." : "▶ Build &amp; Run 3D FEA + Modal in MIDAS Civil NX"}</button>
            </div>
          </div>
          ${F.midasRunning ? `<div class="fob-prog"><div style="width:${F.midasProgress}%"></div></div><div style="font-size:11.5px;color:#475569;font-weight:700">${F.midasProgress}% — ${esc(F.midasMsg)}</div>` : ""}
          ${F.midasError ? `<div style="margin-top:8px;padding:8px 11px;border-radius:7px;background:#fee2e2;color:#991b1b;font-size:12px;font-weight:700">⚠️ ${esc(F.midasError)}<br><span style="font-weight:500">Tip: You can still click "⬇ Export .mct File" above to import this exact 3D FOB model directly into MIDAS Civil NX anytime.</span></div>` : ""}
        </div>

        ${mr ? `
          <div class="fob-card">
            <h3>Live MIDAS Civil NX 3D FEA Summary (${mr.model_stats.nodes} Nodes · ${mr.model_stats.elements} Elements · ${mr.model_stats.supports} Supports)</h3>
            <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:10px">
              <div class="fob-kpi"><span>DL+SIDL Reaction ΣFz</span><b>${mr.equilibrium.sum_dl_sidl_Fz_kN} kN</b></div>
              <div class="fob-kpi"><span>Max Col ULS Pu / Mu</span><b>${mr.equilibrium.max_col_Pu_kN} kN / ${mr.equilibrium.max_col_Mu_kNm} kNm</b></div>
              <div class="fob-kpi"><span>MIDAS LL Deflection</span><b>${mr.deflections.ll_vert_mm} / ${mr.deflections.ll_limit_mm} mm</b></div>
              <div class="fob-kpi"><span>MIDAS 3D Modes fv / fh</span><b>${mr.modal.fv_hz ?? "—"} / ${mr.modal.fh_hz ?? "—"} Hz</b></div>
            </div>
            <table class="fob-tbl">
              <thead><tr><th>Mark</th><th>Live MIDAS FEA Check</th><th>Section / Basis</th><th>Live FEA Demand</th><th>Code Capacity / Limit</th><th>D/C</th><th>Status</th></tr></thead>
              <tbody>${mr.fea_checks.map((c) => `<tr><td><b>${esc(c.mark)}</b></td><td>${esc(c.member)}</td><td>${esc(c.section)}</td><td>${esc(c.demand)}</td><td>${esc(c.capacity)}</td><td><b>${Number(c.dc).toFixed(3)}</b></td><td>${pill(c.status)}</td></tr>`).join("")}</tbody>
            </table>
          </div>
          ${mr.modal.modes && mr.modal.modes.length ? `
            <div class="fob-card">
              <h3>MIDAS Civil NX 3D Eigenvalue Modal Frequencies &amp; Mass Participation</h3>
              <table class="fob-tbl">
                <thead><tr><th>Mode</th><th>Frequency (Hz)</th><th>Period (s)</th><th>Transverse Y Mass (%)</th><th>Vertical Z Mass (%)</th></tr></thead>
                <tbody>${mr.modal.modes.map((m) => `<tr><td><b>Mode ${m.mode}</b></td><td>${m.freq_hz}</td><td>${m.period_s}</td><td>${m.mass_y_pct}%</td><td>${m.mass_z_pct}%</td></tr>`).join("")}</tbody>
              </table>
            </div>
          ` : ""}
        ` : `
          <div class="fob-card" style="background:#f8fafc">
            <h3>What MIDAS Civil NX Builds &amp; Verifies Automatically for Your Active FOB</h3>
            <ul style="margin:6px 0;padding-left:18px;font-size:12.2px;line-height:1.7;color:#334155">
              <li><b>Full 3D Structural Model:</b> Exact nodes, columns, portal X-bracing, top/bottom chords (or parabolic arch ribs + hangers / stay pylons + cables / plate-box girders), floor cross-beams &amp; skew offset.</li>
              <li><b>All Code Loads:</b> Self-weight × 1.10, Deck/Canopy SIDL, IRC:6 Pedestrian Crowd LL (5.0 kN/m² or Cl.206.3 reduced), IS:875 Wind (incl. Advertisement Hoarding), IS:1893 Response Spectrum (EQX/EQY), and IRC:6 Cl.222 Pier Collision.</li>
              <li><b>24-Mode Lanczos Eigenvalue (<code>EIGV</code>):</b> Extracts true 3D vertical <code>f_v (≥ 5.0 Hz)</code> &amp; lateral <code>f_h (≥ 2.5 Hz)</code> pedestrian comfort frequencies directly from Civil NX!</li>
              <li><b>Live IS:800 D/C &amp; Report Sync:</b> Live FEA member forces, L/400 deflection, H/300 wind drift &amp; support reactions automatically embed into your exported FOB DBR Report!</li>
            </ul>
          </div>
        `}
      `;
      pEl.querySelector("#fob-midas-ping").onclick = checkMidasStatus;
      pEl.querySelector("#fob-midas-mct").onclick = () => downloadPost("/api/fob/midas/mct", F.cfg, `FOB_MIDAS_CivilNX_${F.cfg.preset_id || "custom"}.mct`);
      pEl.querySelector("#fob-midas-run").onclick = runMidasFobChecks;
      return;
    }

    if (F.activeTab === "substruct") {
      pEl.innerHTML = `
        <div class="fob-card">
          <h3>Base Plates (SP:40 / IS:800 Cl.7.4), Anchor Bolts &amp; Shop Connection / Splice Plates (CP1–CP4)</h3>
          <table class="fob-tbl">
            <thead><tr><th>Mark</th><th>Location</th><th>Plate (mm)</th><th>Bolts</th><th>Embed / Len</th><th>Weld / Stiffeners</th><th>Bearing</th><th>Status</th></tr></thead>
            <tbody>${r.base_plates.map((b) => `<tr><td><b>${esc(b.mark)}</b></td><td>${esc(b.location)}</td><td>${esc(b.plate_mm)}</td><td>${esc(b.bolts)}</td><td>H=${b.embed_mm} / L=${b.anc_len_mm}mm</td><td>${esc(b.weld_mm)} · ${esc(b.stiffener)}</td><td>${b.brg_mpa} ≤ ${b.brg_lim_mpa} MPa</td><td>${pill(b.status)}</td></tr>`).join("")}</tbody>
          </table>
          <table class="fob-tbl" style="margin-top:10px">
            <thead><tr><th>Mark</th><th>Connection / Splice Joint</th><th>Plate (mm)</th><th>HSFG Bolts</th><th>Stiffeners / Welds</th><th>Status</th></tr></thead>
            <tbody>${(r.connection_plates || []).map((c) => `<tr><td><b>${esc(c.mark)}</b></td><td>${esc(c.location)}</td><td>${esc(c.plate_mm)}</td><td>${esc(c.bolts)}</td><td>${esc(c.stiffener)}</td><td>${pill(c.status)}</td></tr>`).join("")}</tbody>
          </table>
        </div>
        <div class="fob-card">
          <h3>Foundation Schedule (${esc(r.config.foundation_type.replace("_", " ").toUpperCase())} — IS:456 / IS:2911)</h3>
          <table class="fob-tbl">
            <thead><tr><th>Mark</th><th>Purpose</th><th>Nos</th><th>L×B×D (mm)</th><th>Df</th><th>p / Cap</th><th>1-Way τv/τc</th><th>Punch τv/τc</th><th>Rebar R1/R2</th><th>Status</th></tr></thead>
            <tbody>${r.footings.map((f) => `<tr><td><b>${esc(f.mark)}</b></td><td>${esc(f.purpose)}</td><td>${f.nos}</td><td>${f.L_mm}×${f.B_mm}×${f.D_mm}</td><td>${f.df_m}m</td><td>${f.p_max_kpa}/${f.sbc_kpa}</td><td>${f.tv_1way}/${f.tc_1way}</td><td>${f.tv_punch}/${f.tc_punch}</td><td>${esc(f.r1)}</td><td>${pill(f.status)}</td></tr>`).join("")}</tbody>
          </table>
        </div>
        <div class="fob-card">
          <h3>RCC Pedestals (P1, P2) &amp; Plinth Beams (PB1, PB2 — 0.25L / 0.15L)</h3>
          <table class="fob-tbl">
            <thead><tr><th>Mark</th><th>Size (mm)</th><th>Count / Len</th><th>Main Rebar</th><th>Ties / Stirrups</th><th>Concrete (m³)</th></tr></thead>
            <tbody>
              ${r.pedestals.map((p) => `<tr><td><b>${esc(p.mark)}</b></td><td>${esc(p.size_mm)}</td><td>${p.nos} Nos (H=${p.H_m}m)</td><td>${esc(p.main_rebar)}</td><td>${esc(p.ties)}</td><td>${p.vol_tot_m3}</td></tr>`).join("")}
              ${r.plinth_beams.map((p) => `<tr><td><b>${esc(p.mark)}</b></td><td>${esc(p.size_mm)}</td><td>${p.total_len_m} m</td><td>Top ${esc(p.top_rf)} / Bot ${esc(p.bot_rf)}</td><td>${esc(p.stirrups)}</td><td>${p.vol_m3}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      `;
      return;
    }

    if (F.activeTab === "boq") {
      const b = r.boq;
      pEl.innerHTML = `
        <div class="fob-card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
            <h3 style="margin:0">GMDA / HSR FOB BOQ Abstract &amp; Cost Summary (${esc(b.sor_name)})</h3>
            <button type="button" class="fob-btn ok" id="fob-dl-xlsx-2">⬇ Download 10-Sheet Live-Formula Excel (.xlsx)</button>
          </div>
          <table class="fob-tbl">
            <thead><tr><th>S.No</th><th>SOR Code</th><th>Description of Item</th><th>Unit</th><th style="text-align:right">Qty</th><th style="text-align:right">Rate (₹)</th><th style="text-align:right">Amount (₹)</th></tr></thead>
            <tbody>
              ${b.items.map((it) => `<tr><td>${esc(it.sno)}</td><td><code>${esc(it.sor_code)}</code></td><td>${esc(it.desc)}</td><td>${esc(it.unit)}</td><td style="text-align:right">${Number(it.qty).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td><td style="text-align:right">${Number(it.rate).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td><td style="text-align:right"><b>${Number(it.amount).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</b></td></tr>`).join("")}
              <tr style="background:#e2e8f0"><td colspan="6"><b>SUB-TOTAL CIVIL COST ('A')</b></td><td style="text-align:right"><b>₹ ${Number(b.civil_subtotal_inr).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</b></td></tr>
              ${b.overheads.map((ov) => `<tr><td></td><td></td><td colspan="3">${esc(ov.label)}</td><td style="text-align:right">${ov.pct}%</td><td style="text-align:right">₹ ${Number(ov.amount).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td></tr>`).join("")}
              <tr style="background:#dbeafe;font-size:13px"><td colspan="6"><b>GRAND TOTAL PROJECT COST (SAY ₹ ${b.grand_total_cr.toFixed(3)} CRORES)</b></td><td style="text-align:right"><b>₹ ${Number(b.grand_total_inr).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</b></td></tr>
            </tbody>
          </table>
        </div>
      `;
      const b2 = pEl.querySelector("#fob-dl-xlsx-2");
      if (b2) b2.onclick = () => downloadPost("/api/fob/boq/xlsx", F.cfg, "FOB_10Sheet_BOQ.xlsx");
      return;
    }

    if (F.activeTab === "cad") {
      const shList = (F.allSheets && F.allSheets.length) ? F.allSheets : (F.sheets || []);
      pEl.innerHTML = `
        <div class="fob-card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
            <h3 style="margin:0">8-Sheet FOB GFC + Shop Fabrication CAD (DXF + PDF), Pure 3D DXF &amp; Structural DBR</h3>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="fob-btn pri" id="fob-cad-zip8">⬇ Complete 8-Sheet ZIP (GFC+Fab)</button>
              <button type="button" class="fob-btn" id="fob-cad-zip5">⬇ Core 5-Sheet ZIP</button>
              <button type="button" class="fob-btn" id="fob-cad-3d">⬇ Pure 3D DXF</button>
              <button type="button" class="fob-btn ok" id="fob-rep-pdf2">⬇ DBR PDF</button>
              <button type="button" class="fob-btn" id="fob-rep-html2">⬇ DBR HTML</button>
            </div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">
            ${shList.map((sh) => `<button type="button" class="fob-tab${F.cadPreview && F.cadPreview.sheet_id === sh.id ? " is-active" : ""}" data-fob-sh="${esc(sh.id)}">${esc(sh.id)} (${esc(sh.group)})</button>`).join("")}
          </div>
          ${F.cadLoading
            ? `<div style="padding:32px;text-align:center;color:#475569;font-weight:700">Generating vector CAD sheet preview (DXF + PDF + PNG)...</div>`
            : F.cadPreview
              ? `<div>
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;font-size:12px">
                    <b>${esc(F.cadPreview.sheet_id)}: ${esc(F.cadPreview.title)}</b>
                    <div style="display:flex;gap:6px">
                      <a class="fob-btn pri" href="${esc(F.cadPreview.dxf_url)}" download style="text-decoration:none">⬇ DXF</a>
                      <a class="fob-btn ok" href="${esc(F.cadPreview.pdf_url)}" target="_blank" style="text-decoration:none">⬇ PDF</a>
                    </div>
                  </div>
                  <img src="${esc(F.cadPreview.png_url)}" alt="${esc(F.cadPreview.sheet_id)}" style="width:100%;height:auto;border:1px solid #cbd5e1;border-radius:8px;background:#fff">
                </div>`
              : `<div style="padding:20px;color:#64748b">Click any sheet tab above to render a live 0-error CAD preview.</div>`}
        </div>
      `;
      pEl.querySelectorAll("[data-fob-sh]").forEach((btn) => {
        btn.onclick = () => loadSheetPreview(btn.dataset.fobSh);
      });
      const z8 = pEl.querySelector("#fob-cad-zip8");
      if (z8) z8.onclick = () => downloadPost("/api/fob/drawings/zip", Object.assign({}, F.cfg, { include_fabrication: true }), "FOB_8Sheet_GFC_Fab_CAD.zip");
      const z5 = pEl.querySelector("#fob-cad-zip5");
      if (z5) z5.onclick = () => downloadPost("/api/fob/drawings/zip", Object.assign({}, F.cfg, { include_fabrication: false }), "FOB_5Sheet_GFC_CAD.zip");
      const b3 = pEl.querySelector("#fob-cad-3d");
      if (b3) b3.onclick = () => downloadPost("/api/fob/3d-dxf", F.cfg, "FOB_Pure_3D.dxf");
      const r2 = pEl.querySelector("#fob-rep-pdf2");
      if (r2) r2.onclick = () => downloadPost("/api/fob/report", Object.assign({}, F.cfg, { format: "pdf", midas_results: F.midasResult }), "FOB_DBR_Report.pdf");
      const rh = pEl.querySelector("#fob-rep-html2");
      if (rh) rh.onclick = () => downloadPost("/api/fob/report", Object.assign({}, F.cfg, { format: "html", midas_results: F.midasResult }), "FOB_DBR_Report.html");
    }
  }

  async function openStudio() {
    const ov = ensureOverlay();
    F.open = true;
    ov.classList.add("is-open");
    if (!F.loadedMeta) {
      ov.innerHTML = `<div style="margin:auto;font-weight:700;color:#0f2b46">Loading Dedicated Foot Over Bridge (FOB) &amp; Skywalk Suite...</div>`;
      try {
        const meta = await apiJson("/api/fob/presets");
        F.presets = meta.presets || [];
        F.structuralTypes = meta.structural_types || [];
        F.layoutTypes = meta.layout_types || [];
        F.crossingTypes = meta.crossing_types || [];
        F.supportTypes = meta.support_types || [];
        F.sections = meta.sections || [];
        F.steelGrades = meta.steel_grades || [];
        F.sheets = meta.sheets || [];
        F.allSheets = meta.all_sheets || meta.sheets || [];
        F.sorSchedules = meta.sor_schedules || [];
        F.cfg = JSON.parse(JSON.stringify(F.presets[0] || { preset_id: "raheja_mall" }));
        F.loadedMeta = true;
      } catch (e) {
        ov.innerHTML = `<div style="margin:auto;color:#dc2626">Failed to load FOB Studio: ${esc(e.message)}</div>`;
        return;
      }
    }
    renderFull();
    await runAnalyze();
  }

  function closeStudio() {
    F.open = false;
    if (window.DL_FOB_3D) window.DL_FOB_3D.dispose();
    const ov = document.getElementById("dl-fob-overlay");
    if (ov) ov.classList.remove("is-open");
  }

  window.DL_FOB_STUDIO = { open: openStudio, close: closeStudio, state: F };
})();
