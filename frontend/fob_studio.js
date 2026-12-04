/* Dedicated Standalone Foot Over Bridge (FOB) Studio — 100% Isolated Section (v6.32.0 — K-105).
 * Calibrated directly on GMDA Gurugram 4-FOB Packages (Raheja Mall, HUDA City Center, Sector-14, Sheetla Mata Mandir).
 * Zero shared mutable state with the Highway Bridge workspace (P / res / Stage-1..3 stay 100% untouched).
 */
(function () {
  "use strict";

  const F = {
    open: false,
    loadedMeta: false,
    presets: [],
    sections: [],
    steelGrades: [],
    sheets: [],
    sorSchedules: [],
    cfg: null,
    res: null,
    activeTab: "views", // views | checks | substruct | boq | cad
    cadPreview: null,
    cadLoading: false,
    busy: false,
    timer: null,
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
      .fob-top{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 16px;background:linear-gradient(135deg,#0f2b46,#0f4c5c);color:#fff;flex-wrap:wrap;box-shadow:0 2px 10px rgba(15,23,42,.2)}
      .fob-brand{display:flex;align-items:center;gap:10px}
      .fob-badge{background:#14b8a6;color:#042f2e;font-weight:800;font-size:11px;padding:3px 8px;border-radius:999px;letter-spacing:.3px}
      .fob-presets{display:flex;gap:6px;flex-wrap:wrap}
      .fob-pbtn{background:rgba(255,255,255,.12);color:#f8fafc;border:1px solid rgba(255,255,255,.24);border-radius:7px;padding:5px 10px;font-size:11.5px;font-weight:600;cursor:pointer}
      .fob-pbtn:hover,.fob-pbtn.is-active{background:#14b8a6;color:#042f2e;border-color:#14b8a6}
      .fob-actions{display:flex;gap:7px;align-items:center;flex-wrap:wrap}
      .fob-btn{border:1px solid #cbd5e1;background:#fff;color:#0f172a;border-radius:7px;padding:6px 11px;font-size:12px;font-weight:700;cursor:pointer}
      .fob-btn.pri{background:#0284c7;color:#fff;border-color:#0284c7}
      .fob-btn.ok{background:#0f766e;color:#fff;border-color:#0f766e}
      .fob-btn.back{background:#334155;color:#fff;border-color:#475569}
      .fob-btn:hover{filter:brightness(1.06)}
      .fob-body{flex:1;min-height:0;display:grid;grid-template-columns:320px minmax(0,1fr);overflow:hidden}
      .fob-side{background:#fff;border-right:1px solid #cbd5e1;overflow-y:auto;padding:12px}
      .fob-sec{border:1px solid #e2e8f0;border-radius:9px;margin-bottom:10px;background:#f8fafc}
      .fob-sec summary{padding:8px 10px;font-size:12px;font-weight:800;color:#0f2b46;cursor:pointer;list-style:none}
      .fob-sec-in{padding:4px 10px 10px;display:grid;grid-template-columns:1fr 1fr;gap:7px}
      .fob-fld{display:flex;flex-direction:column;gap:2px}
      .fob-fld.full{grid-column:1 / -1}
      .fob-fld label{font-size:10.5px;font-weight:700;color:#475569}
      .fob-fld input,.fob-fld select{padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;background:#fff;color:#0f172a;width:100%;box-sizing:border-box}
      .fob-main{display:flex;flex-direction:column;min-width:0;overflow:hidden}
      .fob-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;padding:10px 14px;background:#fff;border-bottom:1px solid #e2e8f0}
      .fob-kpi{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:7px 10px}
      .fob-kpi span{display:block;font-size:10.5px;color:#64748b;font-weight:600}
      .fob-kpi b{font-size:15px;color:#0f2b46}
      .fob-tabs{display:flex;gap:6px;padding:8px 14px;background:#fff;border-bottom:1px solid #cbd5e1;flex-wrap:wrap}
      .fob-tab{border:1px solid #cbd5e1;background:#f8fafc;color:#334155;border-radius:7px;padding:6px 12px;font-size:12px;font-weight:700;cursor:pointer}
      .fob-tab.is-active{background:#0f2b46;color:#fff;border-color:#0f2b46}
      .fob-pane{flex:1;overflow-y:auto;padding:14px}
      .fob-card{background:#fff;border:1px solid #cbd5e1;border-radius:10px;padding:12px 14px;margin-bottom:12px}
      .fob-card h3{margin:0 0 8px;font-size:13.5px;color:#0f2b46}
      .fob-tbl{width:100%;border-collapse:collapse;font-size:11.8px}
      .fob-tbl th{background:#0f2b46;color:#fff;text-align:left;padding:6px 8px;border:1px solid #0f2b46}
      .fob-tbl td{padding:5px 8px;border:1px solid #e2e8f0}
      .fob-tbl tr:nth-child(even) td{background:#f8fafc}
      .fob-pill{display:inline-block;padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:800}
      .fob-pill.ok{background:#dcfce7;color:#166534}
      .fob-pill.warn{background:#fef3c7;color:#92400e}
      .fob-pill.fail{background:#fee2e2;color:#991b1b}
      .fob-grid2{display:grid;grid-template-columns:1.55fr 1fr;gap:12px}
      @media (max-width:1020px){.fob-body{grid-template-columns:1fr}.fob-grid2{grid-template-columns:1fr}.fob-kpis{grid-template-columns:repeat(2,1fr)}}
    `;
    document.head.appendChild(st);
  }

  async function apiJson(url, payload) {
    const opts = payload !== undefined
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }
      : { method: "GET" };
    const r = await fetch(url, opts);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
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

  async function runAnalyze() {
    if (!F.cfg) return;
    F.busy = true;
    try {
      F.res = await apiJson("/api/fob/analyze", F.cfg);
      F.cfg = Object.assign({}, F.cfg, F.res.config);
    } catch (e) {
      console.error("FOB analyze failed:", e);
    } finally {
      F.busy = false;
      renderMainOnly();
    }
  }

  function scheduleAnalyze() {
    clearTimeout(F.timer);
    F.timer = setTimeout(runAnalyze, 180);
  }

  async function loadSheetPreview(sheetId) {
    if (!F.cfg) return;
    F.cadLoading = true;
    renderPane();
    try {
      F.cadPreview = await apiJson("/api/fob/drawings/sheet", Object.assign({}, F.cfg, { sheet_id: sheetId }));
    } catch (e) {
      console.error("FOB CAD preview failed:", e);
    } finally {
      F.cadLoading = false;
      renderPane();
    }
  }

  function renderFull() {
    const ov = ensureOverlay();
    const c = F.cfg || {};
    const secOpts = (cur) => (F.sections || []).map(s => `<option value="${esc(s)}"${s === cur ? " selected" : ""}>${esc(s)}</option>`).join("");
    const sorOpts = (cur) => (F.sorSchedules || []).map(s => `<option value="${esc(s.sor_id)}"${s.sor_id === cur ? " selected" : ""}>${esc(s.sor_name)}</option>`).join("");
    const spans = Array.isArray(c.span_lengths_m) ? c.span_lengths_m : [27.47, 26.79];

    ov.innerHTML = `
      <div class="fob-top">
        <div class="fob-brand">
          <span style="font-size:20px">🚶</span>
          <div>
            <div style="font-weight:800;font-size:15px">Foot Over Bridge (FOB) Studio <span class="fob-badge">ISOLATED MODULE · GMDA / HSR STD</span></div>
            <div style="font-size:11px;color:#cbd5e1">Tubular SHS/CHS Trusses · Staircases · Escalators · Lifts · Base Plates · RCDC Footings · 10-Sheet BOQ · 5-Sheet CAD</div>
          </div>
        </div>
        <div class="fob-presets">
          ${(F.presets || []).map(p => `<button type="button" class="fob-pbtn${c.preset_id === p.preset_id ? " is-active" : ""}" data-fob-preset="${esc(p.preset_id)}">${esc(p.preset_id.replace(/_/g, " ").toUpperCase())}</button>`).join("")}
        </div>
        <div class="fob-actions">
          <button type="button" class="fob-btn ok" id="fob-dl-xlsx">📊 10-Sheet BOQ Excel</button>
          <button type="button" class="fob-btn pri" id="fob-dl-zip">📐 5-Sheet CAD ZIP</button>
          <button type="button" class="fob-btn" id="fob-dl-pdf">📄 DBR Report PDF</button>
          <button type="button" class="fob-btn back" id="fob-btn-close">← Back to Highway Bridge App</button>
        </div>
      </div>
      <div class="fob-body">
        <aside class="fob-side" id="fob-side-form">
          <details class="fob-sec" open>
            <summary>1. FOB Layout &amp; Spans</summary>
            <div class="fob-sec-in">
              <div class="fob-fld full"><label>Project Name</label><input type="text" data-fk="project_name" value="${esc(c.project_name || "")}"></div>
              <div class="fob-fld full"><label>Plan Layout Type</label>
                <select data-fk="layout_plan">
                  <option value="I_plan"${c.layout_plan === "I_plan" ? " selected" : ""}>I-Plan (Single-Side Wings — Raheja Mall)</option>
                  <option value="H_plan"${c.layout_plan === "H_plan" ? " selected" : ""}>H-Plan (4-Sided Butterfly — Sec-14 / Sheetla)</option>
                  <option value="L_skywalk"${c.layout_plan === "L_skywalk" ? " selected" : ""}>L-Plan Skywalk Arm (HUDA City Center)</option>
                </select>
              </div>
              <div class="fob-fld"><label>No. of Main Spans</label><select data-fk="n_spans" data-num="int"><option value="1"${c.n_spans === 1 ? " selected" : ""}>1 Span</option><option value="2"${c.n_spans === 2 ? " selected" : ""}>2 Spans</option><option value="3"${c.n_spans === 3 ? " selected" : ""}>3 Spans</option></select></div>
              <div class="fob-fld"><label>Walkway Width B (m)</label><input type="number" step="0.1" data-fk="walkway_width_m" data-num="flt" value="${c.walkway_width_m ?? 3.0}"></div>
              <div class="fob-fld"><label>Span 1 Length (m)</label><input type="number" step="0.1" data-fspan="0" value="${spans[0] ?? 27.47}"></div>
              ${(c.n_spans || 2) >= 2 ? `<div class="fob-fld"><label>Span 2 Length (m)</label><input type="number" step="0.1" data-fspan="1" value="${spans[1] ?? 26.79}"></div>` : ""}
              ${(c.n_spans || 2) >= 3 ? `<div class="fob-fld"><label>Span 3 Length (m)</label><input type="number" step="0.1" data-fspan="2" value="${spans[2] ?? 24.0}"></div>` : ""}
              ${c.layout_plan === "L_skywalk" ? `<div class="fob-fld"><label>Skywalk Arm (m)</label><input type="number" step="0.5" data-fk="skywalk_arm_m" data-num="flt" value="${c.skywalk_arm_m ?? 23.7}"></div>` : ""}
              <div class="fob-fld"><label>End Landing (m)</label><input type="number" step="0.2" data-fk="landing_len_m" data-num="flt" value="${c.landing_len_m ?? 4.0}"></div>
              <div class="fob-fld"><label>Clear Headroom (m)</label><input type="number" step="0.1" data-fk="clear_headroom_m" data-num="flt" value="${c.clear_headroom_m ?? 6.6}"></div>
              <div class="fob-fld"><label>Truss Depth (m)</label><input type="number" step="0.1" data-fk="truss_depth_m" data-num="flt" value="${c.truss_depth_m ?? 3.0}"></div>
              <div class="fob-fld"><label>Panel Spacing (m)</label><input type="number" step="0.05" data-fk="panel_spacing_m" data-num="flt" value="${c.panel_spacing_m ?? 2.28}"></div>
            </div>
          </details>

          <details class="fob-sec" open>
            <summary>2. Access: Stairs, Escalators, Lifts &amp; Canopy</summary>
            <div class="fob-sec-in">
              <div class="fob-fld"><label>Staircases (Nos)</label><select data-fk="n_stairs" data-num="int">${[0, 2, 4].map(n => `<option value="${n}"${c.n_stairs === n ? " selected" : ""}>${n}</option>`).join("")}</select></div>
              <div class="fob-fld"><label>Stair Width (m)</label><input type="number" step="0.1" data-fk="stair_width_m" data-num="flt" value="${c.stair_width_m ?? 2.4}"></div>
              <div class="fob-fld"><label>Escalators 1000mm</label><select data-fk="n_escalators" data-num="int">${[0, 2, 4].map(n => `<option value="${n}"${c.n_escalators === n ? " selected" : ""}>${n} Nos</option>`).join("")}</select></div>
              <div class="fob-fld"><label>Passenger Lifts</label><select data-fk="n_lifts" data-num="int">${[0, 2, 4].map(n => `<option value="${n}"${c.n_lifts === n ? " selected" : ""}>${n} Nos</option>`).join("")}</select></div>
              <div class="fob-fld full"><label>Canopy / Roof Type</label>
                <select data-fk="roof_type">
                  <option value="arch_galvalume"${c.roof_type === "arch_galvalume" ? " selected" : ""}>Arch Galvalume Sheet (1.0mm BMT)</option>
                  <option value="pitched_sheet"${c.roof_type === "pitched_sheet" ? " selected" : ""}>Pitched Pre-Coated Sheet</option>
                  <option value="open"${c.roof_type === "open" ? " selected" : ""}>Open Sky (No Roof)</option>
                </select>
              </div>
              <div class="fob-fld full"><label>Decking Type</label>
                <select data-fk="deck_type">
                  <option value="ss409m_chequered_6mm"${c.deck_type === "ss409m_chequered_6mm" ? " selected" : ""}>6mm SS 409M Chequered Plate</option>
                  <option value="ms_chequered_10mm"${c.deck_type === "ms_chequered_10mm" ? " selected" : ""}>10mm MS Chequered Plate</option>
                </select>
              </div>
              <div class="fob-fld full"><label>Railing Type</label>
                <select data-fk="railing_type">
                  <option value="ss304_tubular"${c.railing_type === "ss304_tubular" ? " selected" : ""}>SS Grade 304 Tubular Railing</option>
                  <option value="ms_railing"${c.railing_type === "ms_railing" ? " selected" : ""}>Mild Steel Railing (HSR 27.43)</option>
                </select>
              </div>
            </div>
          </details>

          <details class="fob-sec">
            <summary>3. Steel SHS/CHS Sections &amp; Grade</summary>
            <div class="fob-sec-in">
              <div class="fob-fld full"><label>Steel Grade</label>
                <select data-fk="steel_grade">${(F.steelGrades || []).map(g => `<option value="${esc(g.id)}"${c.steel_grade === g.id ? " selected" : ""}>${esc(g.label)}</option>`).join("")}</select>
              </div>
              <div class="fob-fld full"><label>Main Portal Column</label><select data-fk="col_section">${secOpts(c.col_section)}</select></div>
              <div class="fob-fld full"><label>Truss Chords (Top/Bot)</label><select data-fk="chord_section">${secOpts(c.chord_section)}</select></div>
              <div class="fob-fld full"><label>Truss Diagonals / Webs</label><select data-fk="web_section">${secOpts(c.web_section)}</select></div>
              <div class="fob-fld full"><label>Column / Portal Bracing</label><select data-fk="bracing_section">${secOpts(c.bracing_section)}</select></div>
              <div class="fob-fld full"><label>Roof Purlins</label><select data-fk="purlin_section">${secOpts(c.purlin_section)}</select></div>
            </div>
          </details>

          <details class="fob-sec">
            <summary>4. Loads, Geotech &amp; Independent Founding Depths</summary>
            <div class="fob-sec-in">
              <div class="fob-fld"><label>Pedestrian LL (kN/m²)</label><input type="number" step="0.5" data-fk="pedestrian_ll_kpa" data-num="flt" value="${c.pedestrian_ll_kpa ?? 5.0}"></div>
              <div class="fob-fld"><label>Wind Vb (m/s)</label><select data-fk="wind_vb_ms" data-num="flt">${[33, 39, 44, 47, 50].map(v => `<option value="${v}"${Number(c.wind_vb_ms) === v ? " selected" : ""}>${v} m/s</option>`).join("")}</select></div>
              <div class="fob-fld"><label>Seismic Zone</label><select data-fk="seismic_zone">${["II", "III", "IV", "V"].map(z => `<option value="${z}"${c.seismic_zone === z ? " selected" : ""}>Zone ${z}</option>`).join("")}</select></div>
              <div class="fob-fld"><label>Soil SBC (kPa)</label><input type="number" step="10" data-fk="sbc_kpa" data-num="flt" value="${c.sbc_kpa ?? 120}"></div>
              <div class="fob-fld"><label>Main End Df (m)</label><input type="number" step="0.1" data-fk="df_main_m" data-num="flt" value="${c.df_main_m ?? 2.0}"></div>
              <div class="fob-fld"><label>Mid Pier Df (m)</label><input type="number" step="0.1" data-fk="df_mid_m" data-num="flt" value="${c.df_mid_m ?? 2.0}"></div>
              <div class="fob-fld"><label>Stair Footing Df (m)</label><input type="number" step="0.1" data-fk="df_stair_m" data-num="flt" value="${c.df_stair_m ?? 2.0}"></div>
              <div class="fob-fld"><label>Foundation Mix (MPa)</label><select data-fk="fck_fnd_mpa" data-num="int">${[25, 30, 35, 40].map(g => `<option value="${g}"${c.fck_fnd_mpa === g ? " selected" : ""}>M${g}</option>`).join("")}</select></div>
            </div>
          </details>

          <details class="fob-sec">
            <summary>5. SOR Schedule &amp; GMDA Overheads</summary>
            <div class="fob-sec-in">
              <div class="fob-fld full"><label>KB SOR Rate Schedule</label><select data-fk="sor_id">${sorOpts(c.sor_id)}</select></div>
              <div class="fob-fld"><label>GST (%)</label><input type="number" step="0.5" data-fk="gst_pct" data-num="flt" value="${c.gst_pct ?? 18}"></div>
              <div class="fob-fld"><label>Utility Shifting (%)</label><input type="number" step="0.5" data-fk="utility_pct" data-num="flt" value="${c.utility_pct ?? 5}"></div>
              <div class="fob-fld"><label>Contingency (%)</label><input type="number" step="0.2" data-fk="contingency_pct" data-num="flt" value="${c.contingency_pct ?? 2.8}"></div>
              <div class="fob-fld"><label>Escalation (%)</label><input type="number" step="0.5" data-fk="escalation_pct" data-num="flt" value="${c.escalation_pct ?? 10}"></div>
            </div>
          </details>
        </aside>

        <section class="fob-main">
          <div class="fob-kpis" id="fob-kpis"></div>
          <div class="fob-tabs" id="fob-tabs">
            <button type="button" class="fob-tab${F.activeTab === "views" ? " is-active" : ""}" data-ftab="views">📐 Elevation, Plan &amp; Section</button>
            <button type="button" class="fob-tab${F.activeTab === "checks" ? " is-active" : ""}" data-ftab="checks">✅ IS:800 Steel, Wind &amp; Vibration</button>
            <button type="button" class="fob-tab${F.activeTab === "substruct" ? " is-active" : ""}" data-ftab="substruct">🏗️ RCDC Footings, Pedestals &amp; Base Plates</button>
            <button type="button" class="fob-tab${F.activeTab === "boq" ? " is-active" : ""}" data-ftab="boq">💰 GMDA 10-Sheet BOQ &amp; Cost</button>
            <button type="button" class="fob-tab${F.activeTab === "cad" ? " is-active" : ""}" data-ftab="cad">📦 5-Sheet GFC CAD &amp; DBR Report</button>
          </div>
          <div class="fob-pane" id="fob-pane"></div>
        </section>
      </div>
    `;

    // Wire events
    ov.querySelector("#fob-btn-close").onclick = () => closeStudio();
    ov.querySelector("#fob-dl-xlsx").onclick = () => downloadPost("/api/fob/boq/xlsx", F.cfg, "FOB_10Sheet_BOQ.xlsx");
    ov.querySelector("#fob-dl-zip").onclick = () => downloadPost("/api/fob/drawings/zip", F.cfg, "FOB_5Sheet_GFC_CAD.zip");
    ov.querySelector("#fob-dl-pdf").onclick = () => downloadPost("/api/fob/report", Object.assign({}, F.cfg, { format: "pdf" }), "FOB_DBR_Report.pdf");

    ov.querySelectorAll("[data-fob-preset]").forEach(btn => {
      btn.onclick = () => {
        const pid = btn.dataset.fobPreset;
        const found = (F.presets || []).find(x => x.preset_id === pid);
        if (found) {
          F.cfg = JSON.parse(JSON.stringify(found));
          F.cadPreview = null;
          renderFull();
          runAnalyze();
        }
      };
    });

    ov.querySelectorAll("[data-ftab]").forEach(btn => {
      btn.onclick = () => {
        F.activeTab = btn.dataset.ftab;
        ov.querySelectorAll("[data-ftab]").forEach(b => b.classList.toggle("is-active", b.dataset.ftab === F.activeTab));
        renderPane();
        if (F.activeTab === "cad" && !F.cadPreview) loadSheetPreview("FOB-SUB-01");
      };
    });

    const side = ov.querySelector("#fob-side-form");
    side.addEventListener("input", onSideEdit);
    side.addEventListener("change", onSideEdit);
    renderMainOnly();
  }

  function onSideEdit(e) {
    const t = e.target;
    if (!t || !F.cfg) return;
    if (t.dataset.fspan != null) {
      const idx = Number(t.dataset.fspan);
      const val = parseFloat(t.value);
      if (Number.isFinite(val) && val >= 8) {
        if (!Array.isArray(F.cfg.span_lengths_m)) F.cfg.span_lengths_m = [25, 25];
        F.cfg.span_lengths_m[idx] = val;
        scheduleAnalyze();
      }
      return;
    }
    const k = t.dataset.fk;
    if (!k) return;
    let v = t.value;
    if (t.dataset.num === "int") v = parseInt(v, 10);
    else if (t.dataset.num === "flt") v = parseFloat(v);
    if ((t.dataset.num === "int" || t.dataset.num === "flt") && !Number.isFinite(v)) return;
    F.cfg[k] = v;
    if (k === "n_spans" || k === "layout_plan") {
      if (k === "n_spans") {
        const arr = Array.isArray(F.cfg.span_lengths_m) ? F.cfg.span_lengths_m.slice() : [25];
        while (arr.length < v) arr.push(arr[arr.length - 1] || 24);
        F.cfg.span_lengths_m = arr.slice(0, v);
      }
      if (k === "layout_plan" && v === "L_skywalk" && (!F.cfg.skywalk_arm_m || F.cfg.skywalk_arm_m < 5)) {
        F.cfg.skywalk_arm_m = 23.7;
      }
      renderFull();
    }
    scheduleAnalyze();
  }

  function renderMainOnly() {
    const kEl = document.getElementById("fob-kpis");
    if (kEl && F.res) {
      const g = F.res.geometry, q = F.res.quantities, b = F.res.boq, s = F.res.summary;
      const stPill = s.all_pass ? `<span class="fob-pill ok">ALL PASS</span>` : `<span class="fob-pill fail">${s.fails} CHECK(S)</span>`;
      kEl.innerHTML = `
        <div class="fob-kpi"><span>Status &amp; Vibration</span><b>${stPill} · ${s.fn_vert_hz} Hz</b></div>
        <div class="fob-kpi"><span>Total FOB Length × B</span><b>${g.total_length_m} m × ${g.walkway_width_m} m</b></div>
        <div class="fob-kpi"><span>Structural Steel (${esc(F.cfg.steel_grade)})</span><b>${q.total_struct_steel_mt} MT</b></div>
        <div class="fob-kpi"><span>Foundation RCC / Rebar</span><b>${q.rcc_sub_fnd_m3} m³ / ${q.rebar_fnd_mt} MT</b></div>
        <div class="fob-kpi"><span>GMDA Project Cost (${esc(b.sor_id)})</span><b style="color:#0f766e">₹ ${b.grand_total_cr.toFixed(3)} Cr</b></div>
      `;
    }
    renderPane();
  }

  function renderPane() {
    const pEl = document.getElementById("fob-pane");
    if (!pEl) return;
    if (!F.res) {
      pEl.innerHTML = `<div class="fob-card">Calculating Foot Over Bridge design...</div>`;
      return;
    }
    const r = F.res, c = r.config, ld = r.loads, b = r.boq;

    if (F.activeTab === "views") {
      pEl.innerHTML = `
        <div class="fob-card">
          <h3>Longitudinal Elevation (Section A-A) — Spans: ${r.geometry.spans_m.map(x => x + "m").join(" + ")} | Headroom +${r.geometry.clear_headroom_m}m | Roof +${r.geometry.roof_apex_level_m}m</h3>
          ${r.svgs.elevation_svg}
        </div>
        <div class="fob-grid2">
          <div class="fob-card"><h3>Key Plan &amp; Foundation Footprint (${esc(c.layout_plan.replace("_", " ").toUpperCase())})</h3>${r.svgs.plan_svg}</div>
          <div class="fob-card"><h3>Braced Portal Cross-Section (Sec B-B)</h3>${r.svgs.xsec_svg}</div>
        </div>
      `;
      return;
    }

    if (F.activeTab === "checks") {
      pEl.innerHTML = `
        <div class="fob-card">
          <h3>IS:875 Part 3 (2015) Wind &amp; IS:1893:2016 Seismic Summary</h3>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;font-size:12px">
            <div style="background:#f0f9ff;padding:8px 10px;border-radius:7px;border:1px solid #bae6fd">
              <b>Gravity &amp; Pedestrian Loads</b><br>Truss SW: ${ld.sw_truss_kN_m} kN/m · Deck DL: ${ld.dl_deck_kN_m} kN/m<br>Pedestrian LL (${c.pedestrian_ll_kpa} kN/m²): ${ld.ll_ped_kN_m} kN/m<br><b>Factored ULS w_u = ${ld.w_uls_kN_m} kN/m</b>
            </div>
            <div style="background:#f0fdf4;padding:8px 10px;border-radius:7px;border:1px solid #bbf7d0">
              <b>IS:875 Pt.3 Wind Load (Cat.${c.terrain_cat})</b><br>Vb = ${ld.wind_Vb_ms} m/s · k2 = ${ld.wind_k2} → Vz = ${ld.wind_Vz_ms} m/s<br>Pz = ${ld.wind_Pz_kpa} kN/m² → <b>Pd = ${ld.wind_Pd_kpa} kN/m²</b><br>Truss Wind Force = ${ld.wind_line_kN_m} kN/m
            </div>
            <div style="background:#fefce8;padding:8px 10px;border-radius:7px;border:1px solid #fde68a">
              <b>IS:1893 Seismic (Zone ${ld.seismic_zone})</b><br>Z = ${ld.seismic_Z} · I = 1.2 · R = 5.0 → <b>Ah = ${ld.seismic_Ah}</b><br>Seismic Weight W = ${ld.seismic_W_kN.toLocaleString()} kN<br><b>Design Base Shear Vb = ${ld.seismic_Vb_kN.toLocaleString()} kN</b>
            </div>
          </div>
        </div>
        <div class="fob-card">
          <h3>IS:800:2007 Tubular SHS/CHS Member Design, Deflection &amp; Pedestrian Comfort Checks</h3>
          <table class="fob-tbl">
            <thead><tr><th>Mark</th><th>Structural Member / Check</th><th>Section / Basis</th><th>Demand</th><th>Capacity / Limit</th><th>D/C</th><th>Status</th></tr></thead>
            <tbody>${r.member_checks.map(m => `<tr><td><b>${esc(m.mark)}</b></td><td>${esc(m.member)}</td><td>${esc(m.section)}</td><td>${esc(m.demand)}</td><td>${esc(m.capacity)}</td><td><b>${m.dc.toFixed(3)}</b></td><td><span class="fob-pill ${m.status === "PASS" ? "ok" : (m.status === "WARN" ? "warn" : "fail")}">${esc(m.status)}</span></td></tr>`).join("")}</tbody>
          </table>
        </div>
      `;
      return;
    }

    if (F.activeTab === "substruct") {
      pEl.innerHTML = `
        <div class="fob-card">
          <h3>RCDC Isolated &amp; Combined Footing Schedule (SBC, 1-Way Shear, Punching @ d/2 &amp; Column Bearing Transfer)</h3>
          <table class="fob-tbl">
            <thead><tr><th>Mark</th><th>Purpose</th><th>Nos</th><th>L×B×D (mm)</th><th>Df</th><th>p_max / SBC</th><th>1-Way τv/τc</th><th>Punch τv/τc</th><th>Bearing Pu/Cap</th><th>R1 / R2</th><th>Status</th></tr></thead>
            <tbody>${r.footings.map(f => `<tr><td><b>${esc(f.mark)}</b></td><td>${esc(f.purpose)}</td><td>${f.nos}</td><td>${f.L_mm}×${f.B_mm}×${f.D_mm}</td><td><b>${f.df_m}m</b></td><td>${f.p_max_kpa}/${f.sbc_kpa}</td><td>${f.tv_1way}/${f.tc_1way}</td><td>${f.tv_punch}/${f.tc_punch}</td><td>${f.Pu_kN}/${f.brg_cap_kN} kN</td><td>${esc(f.r1)}</td><td><span class="fob-pill ${f.status === "PASS" ? "ok" : "fail"}">${esc(f.status)}</span></td></tr>`).join("")}</tbody>
          </table>
        </div>
        <div class="fob-grid2">
          <div class="fob-card">
            <h3>Pedestal Schedule (P1, P2) &amp; Plinth Beams (PB1, PB2)</h3>
            <table class="fob-tbl">
              <thead><tr><th>Mark</th><th>Size (mm)</th><th>Nos / Len</th><th>Main Rebar</th><th>Ties / Stirrups</th></tr></thead>
              <tbody>
                ${r.pedestals.map(p => `<tr><td><b>${esc(p.mark)}</b></td><td>${esc(p.size_mm)}</td><td>${p.nos} nos (H=${p.H_m}m)</td><td>${esc(p.main_rebar)}</td><td>${esc(p.ties)}</td></tr>`).join("")}
                ${r.plinth_beams.map(p => `<tr><td><b>${esc(p.mark)}</b></td><td>${esc(p.size_mm)}</td><td>${p.total_len_m} m</td><td>${esc(p.top_rf)} T / ${esc(p.bot_rf)} B</td><td>${esc(p.stirrups)}</td></tr>`).join("")}
              </tbody>
            </table>
          </div>
          <div class="fob-card">
            <h3>Base Plates (SP:40 / IS:800) &amp; Connection Plates (CP1–CP4)</h3>
            <table class="fob-tbl">
              <thead><tr><th>Mark</th><th>Plate (mm)</th><th>Bolts</th><th>Weld / Bearing</th><th>Status</th></tr></thead>
              <tbody>
                ${r.base_plates.map(bp => `<tr><td><b>${esc(bp.mark)}</b></td><td>${esc(bp.plate_mm)}</td><td>${esc(bp.bolts)}</td><td>${esc(bp.weld_mm || "")} · ${bp.brg_mpa}/${bp.brg_lim_mpa} MPa</td><td><span class="fob-pill ok">${esc(bp.status)}</span></td></tr>`).join("")}
                ${(r.connection_plates || []).map(cp => `<tr><td><b>${esc(cp.mark)}</b></td><td>${esc(cp.plate_mm)}</td><td>${esc(cp.bolts)}</td><td>${esc(cp.location)}</td><td><span class="fob-pill ok">${esc(cp.status)}</span></td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
      return;
    }

    if (F.activeTab === "boq") {
      pEl.innerHTML = `
        <div class="fob-card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
            <h3 style="margin:0">Abstract of FOB Cost — ${esc(b.sor_name)}</h3>
            <button type="button" class="fob-btn ok" id="fob-dl-xlsx-2">⬇ Download 10-Sheet Live-Formula Excel (.xlsx)</button>
          </div>
          <table class="fob-tbl">
            <thead><tr><th>S.No</th><th>SOR Code</th><th>Description of Item</th><th>Unit</th><th style="text-align:right">Qty</th><th style="text-align:right">Rate (₹)</th><th style="text-align:right">Amount (₹)</th></tr></thead>
            <tbody>
              ${b.items.map(it => `<tr><td>${esc(it.sno)}</td><td><code>${esc(it.sor_code)}</code></td><td>${esc(it.desc)}</td><td>${esc(it.unit)}</td><td style="text-align:right">${Number(it.qty).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td><td style="text-align:right">${Number(it.rate).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td><td style="text-align:right"><b>${Number(it.amount).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</b></td></tr>`).join("")}
              <tr style="background:#e2e8f0"><td colspan="6"><b>SUB-TOTAL CIVIL COST ('A')</b></td><td style="text-align:right"><b>₹ ${Number(b.civil_subtotal_inr).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</b></td></tr>
              ${b.overheads.map(ov => `<tr><td></td><td></td><td colspan="3">${esc(ov.label)}</td><td style="text-align:right">${ov.pct}%</td><td style="text-align:right">₹ ${Number(ov.amount).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td></tr>`).join("")}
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
      pEl.innerHTML = `
        <div class="fob-card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
            <h3 style="margin:0">5-Sheet GMDA FOB GFC CAD Package (DXF + PDF) &amp; Structural DBR Report</h3>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="fob-btn pri" id="fob-cad-zip2">⬇ Download All 5 Sheets ZIP (DXF+PDF)</button>
              <button type="button" class="fob-btn ok" id="fob-rep-pdf2">⬇ Download DBR PDF</button>
              <button type="button" class="fob-btn" id="fob-rep-html2">⬇ Download DBR HTML</button>
            </div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">
            ${(F.sheets || []).map(sh => `<button type="button" class="fob-tab${F.cadPreview && F.cadPreview.sheet_id === sh.id ? " is-active" : ""}" data-fob-sh="${esc(sh.id)}">${esc(sh.id)} (${esc(sh.group)})</button>`).join("")}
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
      pEl.querySelectorAll("[data-fob-sh]").forEach(btn => {
        btn.onclick = () => loadSheetPreview(btn.dataset.fobSh);
      });
      const z2 = pEl.querySelector("#fob-cad-zip2");
      if (z2) z2.onclick = () => downloadPost("/api/fob/drawings/zip", F.cfg, "FOB_5Sheet_GFC_CAD.zip");
      const r2 = pEl.querySelector("#fob-rep-pdf2");
      if (r2) r2.onclick = () => downloadPost("/api/fob/report", Object.assign({}, F.cfg, { format: "pdf" }), "FOB_DBR_Report.pdf");
      const rh = pEl.querySelector("#fob-rep-html2");
      if (rh) rh.onclick = () => downloadPost("/api/fob/report", Object.assign({}, F.cfg, { format: "html" }), "FOB_DBR_Report.html");
    }
  }

  async function openStudio() {
    const ov = ensureOverlay();
    F.open = true;
    ov.classList.add("is-open");
    if (!F.loadedMeta) {
      ov.innerHTML = `<div style="margin:auto;font-weight:700;color:#0f2b46">Loading Dedicated Foot Over Bridge (FOB) Studio...</div>`;
      try {
        const meta = await apiJson("/api/fob/presets");
        F.presets = meta.presets || [];
        F.sections = meta.sections || [];
        F.steelGrades = meta.steel_grades || [];
        F.sheets = meta.sheets || [];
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
    const ov = document.getElementById("dl-fob-overlay");
    if (ov) ov.classList.remove("is-open");
  }

  window.DL_FOB_STUDIO = { open: openStudio, close: closeStudio, state: F };
})();
