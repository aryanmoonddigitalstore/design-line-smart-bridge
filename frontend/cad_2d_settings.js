/* Design Line Smart Bridge — Unified 2D CAD Drawing Settings Panel (v6.24.0 / K-94)
 * Shared by Stage-3 CAD Drawing Studio (Slicer + Formal 9-Sheet GFC) AND Rebar Studio 2D View.
 */
(function () {
  "use strict";

  const LS_KEY = "dl_cad_2d_settings_v1";

  const DEFAULTS = {
    preset: "irc_pwd_clean",
    plot_theme: "color_white",
    show_lineweights: false,
    bar_lineweight_mode: "constant",
    bar_lineweight_mm: 0.18,
    bar_svg_stroke_px: 1.35,
    concrete_lineweight_mm: 0.30,
    bar_color_main: "#C81E1E",
    bar_color_sec: "#0F8A43",
    bar_color_stirrup: "#1D4ED8",
    bar_color_skin: "#9333EA",
    bar_color_top_dash: "#0E7490",
    bar_color_dot: "#C81E1E",
    top_bar_linetype: "DASHED",
    bar_dot_mode: "constant",
    bar_dot_dia_mm: 22.0,
    bar_dot_paper_mm: 0.62,
    bar_dot_scale: 1.0,
    bar_dot_fill: "solid",
    bar_dot_color_mode: "by_role",
    callout_leader_tip: "narrow_arrow",
    callout_arrow_length_scale: 1.0,
    callout_arrow_aspect: 0.20,
    callout_bubble_shape: "circle",
    callout_bubble_scale: 0.88,
    callout_text_scale: 0.95,
    callout_color: "#1E293B",
    callout_show_shape_tag: true,
    dim_arrow_style: "narrow_arrow",
    dim_text_scale: 1.0,
    dim_arrow_scale: 0.85,
    dim_color: "#0369A1",
    dim_text_color: "#0F172A",
    dim_text_pos: "above",
    dim_units: "mm",
    dim_precision: 0,
    dim_ext_scale: 1.0,
    use_template_drafting_2d: true,
    stirrup_elev_mode: "sp34_representative",
    show_concrete_hatch: false,
    show_centerlines: true,
    show_level_flags: true,
    show_ast_stamp: true,
  };

  const PRESETS = {
    irc_pwd_clean: {
      label: "IRC / PWD Clean (Default)",
      desc: "Constant 0.18 mm color-coded bars, sleek narrow arrowheads & crisp constant cut dots.",
      overrides: {
        preset: "irc_pwd_clean", plot_theme: "color_white", bar_lineweight_mode: "constant",
        bar_lineweight_mm: 0.18, bar_svg_stroke_px: 1.35, concrete_lineweight_mm: 0.30,
        bar_dot_mode: "constant", bar_dot_dia_mm: 22, bar_dot_paper_mm: 0.62, bar_dot_scale: 1.0,
        bar_dot_fill: "solid", bar_dot_color_mode: "by_role",
        callout_leader_tip: "narrow_arrow", callout_arrow_length_scale: 1.0, callout_arrow_aspect: 0.20,
        callout_bubble_shape: "circle", callout_bubble_scale: 0.88, callout_text_scale: 0.95,
        dim_arrow_style: "narrow_arrow", dim_text_scale: 1.0, dim_arrow_scale: 0.85,
        use_template_drafting_2d: true, stirrup_elev_mode: "sp34_representative", show_concrete_hatch: false,
      },
    },
    ultra_fine_cad: {
      label: "Ultra-Fine Dense Cage (0.13 mm)",
      desc: "Razor-thin 0.13 mm bars, smaller dots & slim arrowheads for congested pier-caps.",
      overrides: {
        preset: "ultra_fine_cad", plot_theme: "color_white", bar_lineweight_mode: "constant",
        bar_lineweight_mm: 0.13, bar_svg_stroke_px: 1.05, concrete_lineweight_mm: 0.25,
        bar_dot_mode: "constant", bar_dot_dia_mm: 16, bar_dot_paper_mm: 0.48, bar_dot_scale: 0.82,
        bar_dot_fill: "solid", bar_dot_color_mode: "by_role",
        callout_leader_tip: "narrow_arrow", callout_arrow_length_scale: 0.88, callout_arrow_aspect: 0.16,
        callout_bubble_shape: "circle", callout_bubble_scale: 0.78, callout_text_scale: 0.88,
        dim_arrow_style: "arch_tick", dim_text_scale: 0.92, dim_arrow_scale: 0.78,
        use_template_drafting_2d: true, stirrup_elev_mode: "sp34_representative", show_concrete_hatch: false,
      },
    },
    presentation_bold: {
      label: "Presentation Review (0.25 mm)",
      desc: "Bolder 0.25 mm lines, slightly larger dots & readable bubbles for client reviews.",
      overrides: {
        preset: "presentation_bold", plot_theme: "color_white", bar_lineweight_mode: "constant",
        bar_lineweight_mm: 0.25, bar_svg_stroke_px: 1.75, concrete_lineweight_mm: 0.35,
        bar_dot_mode: "constant", bar_dot_dia_mm: 26, bar_dot_paper_mm: 0.78, bar_dot_scale: 1.15,
        bar_dot_fill: "solid", bar_dot_color_mode: "by_role",
        callout_leader_tip: "narrow_arrow", callout_arrow_length_scale: 1.15, callout_arrow_aspect: 0.22,
        callout_bubble_shape: "circle", callout_bubble_scale: 1.0, callout_text_scale: 1.08,
        dim_arrow_style: "closed_arrow", dim_text_scale: 1.10, dim_arrow_scale: 1.0,
        use_template_drafting_2d: true, stirrup_elev_mode: "sp34_representative", show_concrete_hatch: false,
      },
    },
    monochrome_print: {
      label: "Monochrome Black CTB (Print)",
      desc: "Black ink on white sheet with constant 0.18 mm bars & crisp narrow arrows.",
      overrides: {
        preset: "monochrome_print", plot_theme: "monochrome_ctb", bar_lineweight_mode: "constant",
        bar_lineweight_mm: 0.18, bar_svg_stroke_px: 1.35, concrete_lineweight_mm: 0.30,
        bar_dot_mode: "constant", bar_dot_dia_mm: 22, bar_dot_paper_mm: 0.60, bar_dot_scale: 1.0,
        bar_dot_fill: "solid", bar_dot_color_mode: "uniform",
        callout_leader_tip: "narrow_arrow", callout_arrow_length_scale: 1.0, callout_arrow_aspect: 0.19,
        callout_bubble_shape: "circle", callout_bubble_scale: 0.88, callout_text_scale: 0.95,
        dim_arrow_style: "narrow_arrow", dim_text_scale: 1.0, dim_arrow_scale: 0.85,
        use_template_drafting_2d: true, stirrup_elev_mode: "sp34_representative", show_concrete_hatch: false,
      },
    },
  };

  let _cur = Object.assign({}, DEFAULTS);
  const _listeners = [];

  function _loadLocal() {
    try {
      const raw = localStorage.getItem(LS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object") {
          _cur = Object.assign({}, DEFAULTS, parsed);
        }
      }
    } catch (_) {}
  }

  function _saveLocal() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(_cur)); } catch (_) {}
  }

  function _notify() {
    const snap = get();
    _listeners.forEach(fn => { try { fn(snap); } catch (_) {} });
    try { window.dispatchEvent(new CustomEvent("dl-cad-settings-changed", { detail: snap })); } catch (_) {}
  }

  function get() {
    return Object.assign({}, DEFAULTS, _cur);
  }

  function getSignature() {
    const s = get();
    return [
      s.plot_theme, s.bar_lineweight_mode, s.bar_lineweight_mm, s.bar_svg_stroke_px,
      s.concrete_lineweight_mm, s.bar_color_main, s.bar_color_sec, s.bar_color_stirrup,
      s.bar_color_skin, s.bar_color_top_dash, s.bar_color_dot, s.top_bar_linetype,
      s.bar_dot_mode, s.bar_dot_dia_mm, s.bar_dot_paper_mm, s.bar_dot_scale, s.bar_dot_fill, s.bar_dot_color_mode,
      s.callout_leader_tip, s.callout_arrow_length_scale, s.callout_arrow_aspect,
      s.callout_bubble_shape, s.callout_bubble_scale, s.callout_text_scale, s.callout_color, s.callout_show_shape_tag,
      s.dim_arrow_style, s.dim_text_scale, s.dim_arrow_scale, s.dim_color, s.dim_text_color,
      s.dim_text_pos, s.dim_units, s.dim_precision, s.dim_ext_scale,
      s.use_template_drafting_2d, s.stirrup_elev_mode, s.show_concrete_hatch, s.show_centerlines, s.show_level_flags, s.show_ast_stamp,
    ].join("|");
  }

  function getSummaryBadges() {
    const s = get();
    const tipMap = { narrow_arrow: "Narrow Arrow", open_arrow: "Open Arrow", arch_tick: "Arch Tick", micro_dot: "Micro Dot", none: "No Tip" };
    return [
      `Bars: ${s.bar_lineweight_mode === "constant" ? `Const ${s.bar_lineweight_mm}mm` : "By-Role"}`,
      `Dots: ${s.bar_dot_mode === "constant" ? `Const Ø${Math.round(s.bar_dot_dia_mm)}mm` : "Dia-Scaled"} (${s.bar_dot_fill})`,
      `Leader: ${tipMap[s.callout_leader_tip] || "Narrow Arrow"}`,
      `Dim: ${s.dim_arrow_style.replace("_", " ")} (${s.dim_units})`,
      s.use_template_drafting_2d ? "Template 2D Meta: ON" : "Template 2D Meta: OFF",
    ];
  }

  async function loadFromServer() {
    try {
      const r = await fetch("/api/stage3/cad-settings", { credentials: "same-origin" });
      if (!r.ok) return get();
      const d = await r.json();
      if (d && d.ok && d.settings && typeof d.settings === "object") {
        _cur = Object.assign({}, DEFAULTS, d.settings);
        _saveLocal();
        _notify();
      }
    } catch (_) {}
    return get();
  }

  async function save(patch, opts) {
    const o = opts || {};
    if (o.resetDefaults) {
      _cur = Object.assign({}, DEFAULTS);
    } else if (patch && typeof patch === "object") {
      _cur = Object.assign({}, DEFAULTS, _cur, patch);
    }
    _saveLocal();
    _notify();
    try {
      const r = await fetch("/api/stage3/cad-settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ settings: _cur, reset_defaults: Boolean(o.resetDefaults) }),
      });
      if (r.ok) {
        const d = await r.json();
        if (d && d.ok && d.settings) {
          _cur = Object.assign({}, DEFAULTS, d.settings);
          _saveLocal();
          _notify();
        }
      }
    } catch (_) {}
    return get();
  }

  function onChange(fn) {
    if (typeof fn === "function") _listeners.push(fn);
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function _renderLiveSwatchSvg(draft) {
    const mono = draft.plot_theme === "monochrome_ctb";
    const cMain = mono ? "#111827" : draft.bar_color_main;
    const cSec = mono ? "#111827" : draft.bar_color_sec;
    const cTie = mono ? "#111827" : draft.bar_color_stirrup;
    const cCall = mono ? "#111827" : draft.callout_color;
    const cDim = mono ? "#111827" : draft.dim_color;
    const cDimT = mono ? "#111827" : draft.dim_text_color;
    const sw = Math.max(0.7, Math.min(3.0, Number(draft.bar_svg_stroke_px || 1.35)));
    const concSw = Math.max(1.0, (Number(draft.concrete_lineweight_mm || 0.30) / 0.30) * 1.8);
    const dotR = draft.bar_dot_mode === "proportional"
      ? [3.2, 4.4, 2.5].map(v => Math.max(1.6, Math.min(6.2, v * Number(draft.bar_dot_scale || 1))))
      : [1, 1, 1].map(() => Math.max(1.6, Math.min(6.2, Number(draft.bar_dot_paper_mm || 0.62) * 5.0 * Number(draft.bar_dot_scale || 1))));
    const dotCols = draft.bar_dot_color_mode === "by_role" ? [cMain, cMain, cSec] : [(mono ? "#111827" : draft.bar_color_dot), (mono ? "#111827" : draft.bar_color_dot), (mono ? "#111827" : draft.bar_color_dot)];
    const hollow = draft.bar_dot_fill === "hollow";

    // Arrowhead geometry pointing left at (128, 72) from (172, 46)
    const tipX = 132, tipY = 72, frX = 166, frY = 44;
    const dx = frX - tipX, dy = frY - tipY, dist = Math.hypot(dx, dy) || 1;
    const ux = dx / dist, uy = dy / dist, px = -uy, py = ux;
    const aLen = Math.max(5, 11 * Number(draft.callout_arrow_length_scale || 1));
    const aHw = Math.max(1.1, aLen * Number(draft.callout_arrow_aspect || 0.20));
    const b1x = tipX + ux * aLen + px * aHw, b1y = tipY + uy * aLen + py * aHw;
    const b2x = tipX + ux * aLen - px * aHw, b2y = tipY + uy * aLen - py * aHw;
    let tipEl = "";
    if (draft.callout_leader_tip === "narrow_arrow") {
      tipEl = `<polygon points="${tipX},${tipY} ${b1x.toFixed(1)},${b1y.toFixed(1)} ${b2x.toFixed(1)},${b2y.toFixed(1)}" fill="${cCall}"/>`;
    } else if (draft.callout_leader_tip === "open_arrow") {
      tipEl = `<polyline points="${b1x.toFixed(1)},${b1y.toFixed(1)} ${tipX},${tipY} ${b2x.toFixed(1)},${b2y.toFixed(1)}" fill="none" stroke="${cCall}" stroke-width="1.3"/>`;
    } else if (draft.callout_leader_tip === "arch_tick") {
      tipEl = `<line x1="${(tipX - 4).toFixed(1)}" y1="${(tipY + 4).toFixed(1)}" x2="${(tipX + 4).toFixed(1)}" y2="${(tipY - 4).toFixed(1)}" stroke="${cCall}" stroke-width="1.5"/>`;
    } else if (draft.callout_leader_tip === "micro_dot") {
      tipEl = `<circle cx="${tipX}" cy="${tipY}" r="${Math.max(1.4, 2.0 * Number(draft.callout_arrow_length_scale || 1)).toFixed(1)}" fill="${cCall}"/>`;
    }

    const bubR = 9.0 * Number(draft.callout_bubble_scale || 0.88);
    const tSc = Number(draft.callout_text_scale || 0.95);
    const bx = 192 + bubR;
    let bubEl = "";
    if (draft.callout_bubble_shape === "hexagon") {
      const hp = Array.from({ length: 6 }, (_, k) => `${(bx + bubR * 1.08 * Math.cos(k * Math.PI / 3)).toFixed(1)},${(44 + bubR * 1.08 * Math.sin(k * Math.PI / 3)).toFixed(1)}`).join(" ");
      bubEl = `<polygon points="${hp}" fill="#fff" stroke="${cCall}" stroke-width="1.25"/><text x="${bx.toFixed(1)}" y="${(44 + 3 * tSc).toFixed(1)}" fill="${cCall}" font-size="${(8.5 * tSc).toFixed(1)}" font-weight="800" font-family="monospace" text-anchor="middle">B1</text>`;
    } else if (draft.callout_bubble_shape === "none") {
      bubEl = "";
    } else {
      bubEl = `<circle cx="${bx.toFixed(1)}" cy="44" r="${bubR.toFixed(1)}" fill="#fff" stroke="${cCall}" stroke-width="1.25"/><text x="${bx.toFixed(1)}" y="${(44 + 3 * tSc).toFixed(1)}" fill="${cCall}" font-size="${(8.5 * tSc).toFixed(1)}" font-weight="800" font-family="monospace" text-anchor="middle">B1</text>`;
    }
    const specX = draft.callout_bubble_shape === "none" ? 196 : (bx + bubR + 6);
    const specTxt = `${draft.callout_bubble_shape === "none" ? "[B1] " : ""}T25 | 6 nos${draft.callout_show_shape_tag ? " [U-Bar]" : ""}`;

    const dSc = Number(draft.dim_text_scale || 1.0);
    const dLbl = draft.dim_units === "m" ? `${(0.45).toFixed(Math.max(2, Number(draft.dim_precision || 0)))} m` : (Number(draft.dim_precision || 0) > 0 ? (450).toFixed(Number(draft.dim_precision)) : "450");
    const dimTicks = draft.dim_arrow_style === "arch_tick"
      ? `<line x1="25" y1="108" x2="33" y2="100" stroke="${cDim}" stroke-width="1.4"/><line x1="133" y1="108" x2="141" y2="100" stroke="${cDim}" stroke-width="1.4"/>`
      : (draft.dim_arrow_style === "small_dot"
        ? `<circle cx="29" cy="104" r="2.2" fill="${cDim}"/><circle cx="137" cy="104" r="2.2" fill="${cDim}"/>`
        : `<polygon points="29,104 38,101.8 38,106.2" fill="${cDim}"/><polygon points="137,104 128,101.8 128,106.2" fill="${cDim}"/>`);

    return `<svg viewBox="0 0 360 120" style="width:100%;height:112px;display:block;background:#ffffff;border:1px solid #cbd5e1;border-radius:7px">
      <defs><pattern id="cadPrevHatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="7" stroke="#94a3b8" stroke-width="0.6"/></pattern></defs>
      <rect x="29" y="18" width="108" height="68" fill="${draft.show_concrete_hatch ? "url(#cadPrevHatch)" : "#ffffff"}" stroke="#0f172a" stroke-width="${concSw.toFixed(2)}"/>
      ${draft.show_centerlines ? `<line x1="83" y1="9" x2="83" y2="92" stroke="${mono ? "#334155" : "#dc2626"}" stroke-width="0.8" stroke-dasharray="8,2,2,2"/>` : ""}
      <rect x="38" y="26" width="90" height="52" rx="4" fill="none" stroke="${cTie}" stroke-width="${sw.toFixed(2)}"/>
      <line x1="42" y1="33" x2="124" y2="33" stroke="${mono ? "#111827" : draft.bar_color_top_dash}" stroke-width="${sw.toFixed(2)}" ${draft.top_bar_linetype === "DASHED" ? 'stroke-dasharray="5,3"' : ""}/>
      <circle cx="48" cy="72" r="${dotR[0].toFixed(1)}" fill="${hollow ? "#fff" : dotCols[0]}" stroke="${hollow ? dotCols[0] : "#fff"}" stroke-width="${hollow ? "1.3" : "0.6"}"/>
      <circle cx="83" cy="72" r="${dotR[1].toFixed(1)}" fill="${hollow ? "#fff" : dotCols[1]}" stroke="${hollow ? dotCols[1] : "#fff"}" stroke-width="${hollow ? "1.3" : "0.6"}"/>
      <circle cx="118" cy="72" r="${dotR[2].toFixed(1)}" fill="${hollow ? "#fff" : dotCols[2]}" stroke="${hollow ? dotCols[2] : "#fff"}" stroke-width="${hollow ? "1.3" : "0.6"}"/>
      <polyline points="${tipX},${tipY} ${frX},${frY} 192,44" fill="none" stroke="${cCall}" stroke-width="1.0"/>
      ${tipEl}
      ${bubEl}
      <text x="${specX.toFixed(1)}" y="${(44 + 3 * tSc).toFixed(1)}" fill="#0f172a" font-size="${(8.6 * tSc).toFixed(1)}" font-weight="700" font-family="monospace">${esc(specTxt)}</text>
      <line x1="29" y1="90" x2="29" y2="108" stroke="${cDim}" stroke-width="0.75"/>
      <line x1="137" y1="90" x2="137" y2="108" stroke="${cDim}" stroke-width="0.75"/>
      <line x1="29" y1="104" x2="137" y2="104" stroke="${cDim}" stroke-width="0.9"/>
      ${dimTicks}
      <text x="83" y="${draft.dim_text_pos === "centered" ? "107" : "100"}" fill="${cDimT}" font-size="${(8.8 * dSc).toFixed(1)}" font-weight="800" font-family="monospace" text-anchor="middle">${esc(dLbl)}</text>
      <text x="352" y="16" fill="#64748b" font-size="8" font-weight="700" font-family="monospace" text-anchor="end">LIVE 2D STYLE PREVIEW · ${draft.bar_lineweight_mode === "constant" ? `CONST ${draft.bar_lineweight_mm}mm` : "BY-ROLE"}</text>
    </svg>`;
  }

  function openModal(opts) {
    const o = opts || {};
    const existing = document.getElementById("dl-cad-settings-modal");
    if (existing) existing.remove();

    let draft = get();
    const wrap = document.createElement("div");
    wrap.id = "dl-cad-settings-modal";
    wrap.className = "dl-cad-modal-backdrop";

    function renderInner() {
      const presetBtns = Object.keys(PRESETS).map(pk => {
        const pr = PRESETS[pk];
        const act = draft.preset === pk ? "is-active" : "";
        return `<button type="button" class="dl-cad-preset-btn ${act}" data-cad-preset="${pk}" title="${esc(pr.desc)}">${esc(pr.label)}</button>`;
      }).join("");

      wrap.innerHTML = `
        <div class="dl-cad-modal-card" role="dialog" aria-label="2D CAD Drawing Settings">
          <div class="dl-cad-modal-hdr">
            <div>
              <div style="font-size:15px;font-weight:800;color:#0f2b46">⚙ Detailed 2D CAD Drawing Settings (DXF · PDF · Live SVG)</div>
              <div style="font-size:11.5px;color:#475569;margin-top:2px">Applies live across Stage-3 Section Slicer, all 15 Formal GFC Sheets (SH01–SH15) &amp; Rebar Studio 2D Drawings</div>
            </div>
            <button type="button" class="m-btn sm" id="dl-cad-close-x">✕</button>
          </div>

          <div class="dl-cad-modal-body">
            <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px">
              <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
                <span style="font-size:11.5px;font-weight:700;color:#334155">Presets:</span>
                ${presetBtns}
              </div>
              <div style="display:flex;gap:8px;align-items:center;font-size:11.5px">
                <label style="display:inline-flex;align-items:center;gap:4px;font-weight:700">Plot:
                  <select class="dl-cad-in" data-ck="plot_theme">
                    <option value="color_white" ${draft.plot_theme === "color_white" ? "selected" : ""}>Color on White</option>
                    <option value="monochrome_ctb" ${draft.plot_theme === "monochrome_ctb" ? "selected" : ""}>Monochrome Black CTB</option>
                  </select>
                </label>
                <label style="display:inline-flex;align-items:center;gap:4px;font-weight:600;cursor:pointer">
                  <input type="checkbox" data-ck="show_lineweights" ${draft.show_lineweights ? "checked" : ""}> DXF $LWDISPLAY
                </label>
              </div>
            </div>

            <div id="dl-cad-live-swatch" style="margin-bottom:12px">${_renderLiveSwatchSvg(draft)}</div>

            <div class="dl-cad-grid-2">
              <!-- SECTION 1: BAR LINES & COLORS -->
              <div class="dl-cad-sec">
                <div class="dl-cad-sec-t">1. Bar Lines &amp; Role Colors (Constant Size · Color-Coded)</div>
                <div class="dl-cad-row">
                  <label>Bar Lineweight Mode</label>
                  <select class="dl-cad-in" data-ck="bar_lineweight_mode">
                    <option value="constant" ${draft.bar_lineweight_mode === "constant" ? "selected" : ""}>Constant Size (Recommended — Color Differentiates Only)</option>
                    <option value="by_role" ${draft.bar_lineweight_mode === "by_role" ? "selected" : ""}>Subtle Hierarchy By Role</option>
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>Bar DXF Thickness: <b data-lbl="bar_lineweight_mm">${Number(draft.bar_lineweight_mm).toFixed(2)} mm</b></label>
                  <select class="dl-cad-in" data-ck="bar_lineweight_mm" data-num="1">
                    ${[0.09, 0.13, 0.15, 0.18, 0.20, 0.25, 0.30, 0.35].map(v => `<option value="${v}" ${Math.abs(Number(draft.bar_lineweight_mm) - v) < 0.01 ? "selected" : ""}>${v.toFixed(2)} mm${v === 0.18 ? " (IRC Clean)" : ""}</option>`).join("")}
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>2D Preview Stroke: <b data-lbl="bar_svg_stroke_px">${Number(draft.bar_svg_stroke_px).toFixed(2)} px</b></label>
                  <input type="range" min="0.7" max="2.6" step="0.05" value="${draft.bar_svg_stroke_px}" data-ck="bar_svg_stroke_px" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Concrete Outline: <b data-lbl="concrete_lineweight_mm">${Number(draft.concrete_lineweight_mm).toFixed(2)} mm</b></label>
                  <select class="dl-cad-in" data-ck="concrete_lineweight_mm" data-num="1">
                    ${[0.18, 0.25, 0.30, 0.35, 0.40, 0.50].map(v => `<option value="${v}" ${Math.abs(Number(draft.concrete_lineweight_mm) - v) < 0.01 ? "selected" : ""}>${v.toFixed(2)} mm</option>`).join("")}
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>Top / Far-Face Linetype</label>
                  <select class="dl-cad-in" data-ck="top_bar_linetype">
                    <option value="DASHED" ${draft.top_bar_linetype === "DASHED" ? "selected" : ""}>DASHED (IS/IRC Standard)</option>
                    <option value="CONTINUOUS" ${draft.top_bar_linetype === "CONTINUOUS" ? "selected" : ""}>CONTINUOUS</option>
                  </select>
                </div>
                <div class="dl-cad-colors">
                  <label><span>Main</span><input type="color" value="${draft.bar_color_main}" data-ck="bar_color_main"></label>
                  <label><span>Sec / Dist</span><input type="color" value="${draft.bar_color_sec}" data-ck="bar_color_sec"></label>
                  <label><span>Stirrup</span><input type="color" value="${draft.bar_color_stirrup}" data-ck="bar_color_stirrup"></label>
                  <label><span>Skin / Link</span><input type="color" value="${draft.bar_color_skin}" data-ck="bar_color_skin"></label>
                  <label><span>Top Bar</span><input type="color" value="${draft.bar_color_top_dash}" data-ck="bar_color_top_dash"></label>
                  <label><span>Dot (Uni)</span><input type="color" value="${draft.bar_color_dot}" data-ck="bar_color_dot"></label>
                </div>
              </div>

              <!-- SECTION 2: CUT-BAR DOT SETTINGS -->
              <div class="dl-cad-sec">
                <div class="dl-cad-sec-t">2. Cut-Bar Dot Settings (Section Piercing Bars)</div>
                <div class="dl-cad-row">
                  <label>Bar Dot Sizing Mode</label>
                  <select class="dl-cad-in" data-ck="bar_dot_mode">
                    <option value="constant" ${draft.bar_dot_mode === "constant" ? "selected" : ""}>Constant Crisp Dot Size (Recommended)</option>
                    <option value="proportional" ${draft.bar_dot_mode === "proportional" ? "selected" : ""}>Proportional to Bar Diameter</option>
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>1:1 Model Dot Dia: <b data-lbl="bar_dot_dia_mm">${Math.round(draft.bar_dot_dia_mm)} mm</b></label>
                  <input type="range" min="10" max="42" step="1" value="${draft.bar_dot_dia_mm}" data-ck="bar_dot_dia_mm" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>A3 Sheet Dot Dia: <b data-lbl="bar_dot_paper_mm">${Number(draft.bar_dot_paper_mm).toFixed(2)} mm</b></label>
                  <input type="range" min="0.30" max="1.40" step="0.04" value="${draft.bar_dot_paper_mm}" data-ck="bar_dot_paper_mm" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Global Bar Dot Scale: <b data-lbl="bar_dot_scale">${Number(draft.bar_dot_scale).toFixed(2)}×</b></label>
                  <input type="range" min="0.50" max="1.80" step="0.05" value="${draft.bar_dot_scale}" data-ck="bar_dot_scale" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Bar Dot Fill Style</label>
                  <select class="dl-cad-in" data-ck="bar_dot_fill">
                    <option value="solid" ${draft.bar_dot_fill === "solid" ? "selected" : ""}>Solid Filled Circle</option>
                    <option value="hollow" ${draft.bar_dot_fill === "hollow" ? "selected" : ""}>Hollow Crisp Ring</option>
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>Bar Dot Color Mode</label>
                  <select class="dl-cad-in" data-ck="bar_dot_color_mode">
                    <option value="by_role" ${draft.bar_dot_color_mode === "by_role" ? "selected" : ""}>Match Bar Role Color (Main/Sec/Skin)</option>
                    <option value="uniform" ${draft.bar_dot_color_mode === "uniform" ? "selected" : ""}>Single Uniform Dot Color</option>
                  </select>
                </div>
              </div>

              <!-- SECTION 3: CALLOUT LABELS & NARROW ARROWHEADS -->
              <div class="dl-cad-sec">
                <div class="dl-cad-sec-t">3. Bar Callout Labels &amp; Narrow Arrowheads</div>
                <div class="dl-cad-row">
                  <label>Leader Tip Style</label>
                  <select class="dl-cad-in" data-ck="callout_leader_tip">
                    <option value="narrow_arrow" ${draft.callout_leader_tip === "narrow_arrow" ? "selected" : ""}>Sleek Narrow Closed Arrowhead (Default)</option>
                    <option value="open_arrow" ${draft.callout_leader_tip === "open_arrow" ? "selected" : ""}>Open V-Arrowhead</option>
                    <option value="arch_tick" ${draft.callout_leader_tip === "arch_tick" ? "selected" : ""}>45° Architectural Tick</option>
                    <option value="micro_dot" ${draft.callout_leader_tip === "micro_dot" ? "selected" : ""}>Small Micro Dot</option>
                    <option value="none" ${draft.callout_leader_tip === "none" ? "selected" : ""}>None (Bare Line)</option>
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>Arrowhead Length: <b data-lbl="callout_arrow_length_scale">${Number(draft.callout_arrow_length_scale).toFixed(2)}×</b></label>
                  <input type="range" min="0.50" max="1.80" step="0.05" value="${draft.callout_arrow_length_scale}" data-ck="callout_arrow_length_scale" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Arrow Narrowness: <b data-lbl="callout_arrow_aspect">${Number(draft.callout_arrow_aspect).toFixed(2)}</b></label>
                  <input type="range" min="0.12" max="0.36" step="0.02" value="${draft.callout_arrow_aspect}" data-ck="callout_arrow_aspect" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Mark Bubble Shape</label>
                  <select class="dl-cad-in" data-ck="callout_bubble_shape">
                    <option value="circle" ${draft.callout_bubble_shape === "circle" ? "selected" : ""}>Circle (Standard IRC)</option>
                    <option value="hexagon" ${draft.callout_bubble_shape === "hexagon" ? "selected" : ""}>Hexagon Tag</option>
                    <option value="none" ${draft.callout_bubble_shape === "none" ? "selected" : ""}>Compact Text Only [B1]</option>
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>Bubble Size: <b data-lbl="callout_bubble_scale">${Number(draft.callout_bubble_scale).toFixed(2)}×</b></label>
                  <input type="range" min="0.60" max="1.40" step="0.04" value="${draft.callout_bubble_scale}" data-ck="callout_bubble_scale" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Label Text Size: <b data-lbl="callout_text_scale">${Number(draft.callout_text_scale).toFixed(2)}×</b></label>
                  <input type="range" min="0.70" max="1.40" step="0.05" value="${draft.callout_text_scale}" data-ck="callout_text_scale" data-num="1">
                </div>
                <div class="dl-cad-row" style="gap:10px">
                  <label style="display:inline-flex;align-items:center;gap:5px">Leader Color <input type="color" value="${draft.callout_color}" data-ck="callout_color"></label>
                  <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer">
                    <input type="checkbox" data-ck="callout_show_shape_tag" ${draft.callout_show_shape_tag ? "checked" : ""}> Show Shape Tag ([U-Bar])
                  </label>
                </div>
              </div>

              <!-- SECTION 4: DIMENSION STYLES (DIMSTYLE) -->
              <div class="dl-cad-sec">
                <div class="dl-cad-sec-t">4. Dimension Styles (AutoCAD DIMSTYLE)</div>
                <div class="dl-cad-row">
                  <label>Dim Arrow / Tick Style</label>
                  <select class="dl-cad-in" data-ck="dim_arrow_style">
                    <option value="narrow_arrow" ${draft.dim_arrow_style === "narrow_arrow" ? "selected" : ""}>Narrow Closed Arrowhead</option>
                    <option value="arch_tick" ${draft.dim_arrow_style === "arch_tick" ? "selected" : ""}>45° Architectural Slash Tick</option>
                    <option value="closed_arrow" ${draft.dim_arrow_style === "closed_arrow" ? "selected" : ""}>Standard Closed Arrow</option>
                    <option value="small_dot" ${draft.dim_arrow_style === "small_dot" ? "selected" : ""}>Small Dot Tick</option>
                  </select>
                </div>
                <div class="dl-cad-row">
                  <label>Dim Text Height: <b data-lbl="dim_text_scale">${Number(draft.dim_text_scale).toFixed(2)}×</b></label>
                  <input type="range" min="0.65" max="1.50" step="0.05" value="${draft.dim_text_scale}" data-ck="dim_text_scale" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Dim Arrow Size: <b data-lbl="dim_arrow_scale">${Number(draft.dim_arrow_scale).toFixed(2)}×</b></label>
                  <input type="range" min="0.50" max="1.60" step="0.05" value="${draft.dim_arrow_scale}" data-ck="dim_arrow_scale" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Extension Line Scale: <b data-lbl="dim_ext_scale">${Number(draft.dim_ext_scale).toFixed(2)}×</b></label>
                  <input type="range" min="0.50" max="1.60" step="0.05" value="${draft.dim_ext_scale}" data-ck="dim_ext_scale" data-num="1">
                </div>
                <div class="dl-cad-row">
                  <label>Text Placement &amp; Units</label>
                  <div style="display:flex;gap:6px">
                    <select class="dl-cad-in" data-ck="dim_text_pos">
                      <option value="above" ${draft.dim_text_pos === "above" ? "selected" : ""}>Above Line</option>
                      <option value="centered" ${draft.dim_text_pos === "centered" ? "selected" : ""}>Centered</option>
                    </select>
                    <select class="dl-cad-in" data-ck="dim_units">
                      <option value="mm" ${draft.dim_units === "mm" ? "selected" : ""}>mm</option>
                      <option value="m" ${draft.dim_units === "m" ? "selected" : ""}>meters (m)</option>
                    </select>
                    <select class="dl-cad-in" data-ck="dim_precision" data-num="1" title="Decimal places">
                      ${[0, 1, 2, 3].map(p => `<option value="${p}" ${Number(draft.dim_precision) === p ? "selected" : ""}>.${p} dec</option>`).join("")}
                    </select>
                  </div>
                </div>
                <div class="dl-cad-row" style="gap:10px">
                  <label style="display:inline-flex;align-items:center;gap:5px">Dim Line <input type="color" value="${draft.dim_color}" data-ck="dim_color"></label>
                  <label style="display:inline-flex;align-items:center;gap:5px">Dim Text <input type="color" value="${draft.dim_text_color}" data-ck="dim_text_color"></label>
                </div>
              </div>
            </div>

            <!-- SECTION 5: TEMPLATE 2D DRAFTING METADATA & VISIBILITY -->
            <div class="dl-cad-sec" style="margin-top:10px">
              <div class="dl-cad-sec-t">5. Template 2D Drafting Metadata (drafting_2d) &amp; Sheet Elements</div>
              <div style="display:flex;flex-wrap:wrap;gap:14px;align-items:center;font-size:12px">
                <label style="display:inline-flex;align-items:center;gap:5px;font-weight:700;cursor:pointer" title="Read per-bar dot vs profile vs zone-range rules directly from active rebar template">
                  <input type="checkbox" data-ck="use_template_drafting_2d" ${draft.use_template_drafting_2d ? "checked" : ""}> Use Template 2D View Rules (Dot / Profile / Zone)
                </label>
                <label style="display:inline-flex;align-items:center;gap:5px">Stirrup Elev Mode:
                  <select class="dl-cad-in" data-ck="stirrup_elev_mode">
                    <option value="sp34_representative" ${draft.stirrup_elev_mode === "sp34_representative" ? "selected" : ""}>SP:34 Representative + Range Arrow</option>
                    <option value="all_stirrups" ${draft.stirrup_elev_mode === "all_stirrups" ? "selected" : ""}>Show All Stirrups</option>
                    <option value="range_arrow_only" ${draft.stirrup_elev_mode === "range_arrow_only" ? "selected" : ""}>Range Arrow + End Bars Only</option>
                  </select>
                </label>
                <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer"><input type="checkbox" data-ck="show_concrete_hatch" ${draft.show_concrete_hatch ? "checked" : ""}> Concrete Section Hatch</label>
                <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer"><input type="checkbox" data-ck="show_centerlines" ${draft.show_centerlines ? "checked" : ""}> Centerlines (C/L)</label>
                <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer"><input type="checkbox" data-ck="show_level_flags" ${draft.show_level_flags ? "checked" : ""}> RL Level Flags</label>
                <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer"><input type="checkbox" data-ck="show_ast_stamp" ${draft.show_ast_stamp ? "checked" : ""}> IRC:112 Ast Stamp</label>
              </div>
            </div>
          </div>

          <div class="dl-cad-modal-ftr">
            <button type="button" class="m-btn sm" id="dl-cad-reset-btn">↺ Reset IRC/PWD Defaults</button>
            <div style="display:flex;gap:8px">
              <button type="button" class="m-btn sm" id="dl-cad-cancel-btn">Cancel</button>
              <button type="button" class="m-btn primary" id="dl-cad-apply-btn">✓ Save &amp; Apply to All 2D Drawings</button>
            </div>
          </div>
        </div>`;

      // Bind preset buttons
      wrap.querySelectorAll("[data-cad-preset]").forEach(btn => {
        btn.onclick = () => {
          const pk = btn.dataset.cadPreset;
          if (PRESETS[pk]) {
            draft = Object.assign({}, draft, PRESETS[pk].overrides);
            renderInner();
          }
        };
      });

      // Live bindings for all controls
      wrap.querySelectorAll("[data-ck]").forEach(el => {
        const k = el.dataset.ck;
        const evName = (el.type === "range" || el.type === "color") ? "input" : "change";
        el.addEventListener(evName, () => {
          let val;
          if (el.type === "checkbox") val = el.checked;
          else if (el.dataset.num) val = Number(el.value);
          else val = el.value;
          draft[k] = val;
          if (k !== "preset") draft.preset = "custom";
          const lbl = wrap.querySelector(`[data-lbl="${k}"]`);
          if (lbl) {
            if (k === "bar_dot_dia_mm") lbl.textContent = `${Math.round(val)} mm`;
            else if (k.endsWith("_mm")) lbl.textContent = `${Number(val).toFixed(2)} mm`;
            else if (k.endsWith("_px")) lbl.textContent = `${Number(val).toFixed(2)} px`;
            else if (k.endsWith("_scale")) lbl.textContent = `${Number(val).toFixed(2)}×`;
            else lbl.textContent = Number(val).toFixed(2);
          }
          const swBox = wrap.querySelector("#dl-cad-live-swatch");
          if (swBox) swBox.innerHTML = _renderLiveSwatchSvg(draft);
        });
      });

      const closeFn = () => wrap.remove();
      wrap.querySelector("#dl-cad-close-x").onclick = closeFn;
      wrap.querySelector("#dl-cad-cancel-btn").onclick = closeFn;
      wrap.querySelector("#dl-cad-reset-btn").onclick = () => {
        draft = Object.assign({}, DEFAULTS);
        renderInner();
      };
      wrap.querySelector("#dl-cad-apply-btn").onclick = async () => {
        const saved = await save(draft);
        wrap.remove();
        if (typeof o.onApply === "function") o.onApply(saved);
        if (typeof window.toast === "function") {
          window.toast("✓ Saved 2D CAD Drawing Settings — applied to Slicer, GFC Sheets & Rebar Studio 2D!");
        }
      };
    }

    wrap.addEventListener("click", e => {
      if (e.target === wrap) wrap.remove();
    });
    renderInner();
    document.body.appendChild(wrap);
  }

  _loadLocal();
  setTimeout(() => { loadFromServer(); }, 350);

  window.DL_CAD_SETTINGS = {
    DEFAULTS,
    PRESETS,
    get,
    save,
    loadFromServer,
    getSignature,
    getSummaryBadges,
    onChange,
    openModal,
  };
})();
