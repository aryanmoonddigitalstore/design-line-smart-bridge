/* ============================================================================
 * Design Line Smart Bridge — 3D Component Shape Settings Panel (v6.43.0 / K-145)
 * Dedicated sub-setting panel opened from Settings -> Component Shapes.
 * Allows selecting standard default 3D component shapes with crisp SVG previews,
 * instant live 3D bridge update, localStorage + backend persistence, and 1:1
 * sync with 3D BIM DXF & Rebar cover envelopes.
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "dl_component_shapes_v1";

  const DEFAULTS = {
    preset: "nhai_irc_standard",
    footing_profile: "sloped",
    footing_abut_symmetry: "asymmetric",
    footing_edge_ratio: 0.50,
    abut_cap_profile: "curved",
    abut_cap_front_proj_mm: 350,
    abut_seismic_stoppers: true,
    abut_approach_corbel: true,
    wing_wall_type: "return_parallel",
    return_wall_bottom: "sloped",
    return_wall_section: "tapered",
    pier_cap_profile: "curved",
    pier_wall_cutwater: "semicircular",
    pier_col_collar: true,
    bearing_style: "auto",
    pedestal_chamfer: true,
    psc_girder_profile: "3zone",
    deck_overhang_profile: "tapered_camber",
    end_diaph_jack_pads: true,
    box_culvert_haunches: true,
  };

  const PRESETS = {
    nhai_irc_standard: {
      label: "NHAI / IRC Curved",
      overrides: Object.assign({}, DEFAULTS),
    },
    pwd_sub01_chamfered: {
      label: "PWD / SUB01 Chamfered",
      overrides: Object.assign({}, DEFAULTS, {
        preset: "pwd_sub01_chamfered",
        abut_cap_profile: "chamfered",
        abut_cap_front_proj_mm: 250,
        wing_wall_type: "splayed_30",
        return_wall_bottom: "stepped",
        pier_cap_profile: "chamfered",
        pier_wall_cutwater: "pointed",
      }),
    },
    compact_flat_box: {
      label: "Flat Box (Conceptual)",
      overrides: Object.assign({}, DEFAULTS, {
        preset: "compact_flat_box",
        footing_profile: "flat",
        footing_abut_symmetry: "symmetric",
        abut_cap_profile: "flat",
        abut_cap_front_proj_mm: 150,
        abut_seismic_stoppers: false,
        abut_approach_corbel: false,
        return_wall_bottom: "full_depth",
        return_wall_section: "uniform",
        pier_cap_profile: "flat",
        pier_wall_cutwater: "square",
        pier_col_collar: false,
        bearing_style: "elastomeric",
        pedestal_chamfer: false,
        psc_girder_profile: "uniform",
        deck_overhang_profile: "flat_uniform",
        end_diaph_jack_pads: false,
        box_culvert_haunches: false,
      }),
    },
  };

  const VALID_ENUMS = {
    footing_profile: ["sloped", "stepped", "flat"],
    footing_abut_symmetry: ["asymmetric", "symmetric"],
    abut_cap_profile: ["curved", "chamfered", "flat"],
    wing_wall_type: ["return_parallel", "splayed_30", "splayed_45", "straight_90", "none"],
    return_wall_bottom: ["sloped", "stepped", "full_depth"],
    return_wall_section: ["tapered", "uniform"],
    pier_cap_profile: ["curved", "chamfered", "flat"],
    pier_wall_cutwater: ["semicircular", "pointed", "square"],
    bearing_style: ["auto", "pot_ptfe", "elastomeric"],
    psc_girder_profile: ["3zone", "uniform"],
    deck_overhang_profile: ["tapered_camber", "flat_uniform"],
  };

  const BOOL_KEYS = [
    "abut_seismic_stoppers",
    "abut_approach_corbel",
    "pier_col_collar",
    "pedestal_chamfer",
    "end_diaph_jack_pads",
    "box_culvert_haunches",
  ];

  function normalize(raw) {
    const out = Object.assign({}, DEFAULTS);
    if (raw && typeof raw === "object") {
      if (raw.preset && PRESETS[raw.preset]) {
        Object.assign(out, PRESETS[raw.preset].overrides);
      }
      Object.keys(VALID_ENUMS).forEach(k => {
        if (raw[k] != null) {
          const v = String(raw[k]).trim().toLowerCase();
          if (VALID_ENUMS[k].includes(v)) out[k] = v;
        }
      });
      BOOL_KEYS.forEach(k => {
        if (raw[k] != null) out[k] = Boolean(raw[k]);
      });
      if (raw.footing_edge_ratio != null) {
        const rv = Number(raw.footing_edge_ratio);
        if (Number.isFinite(rv)) out.footing_edge_ratio = Math.round(Math.max(0.35, Math.min(0.80, rv)) * 100) / 100;
      }
      if (raw.abut_cap_front_proj_mm != null) {
        const pv = Math.round(Number(raw.abut_cap_front_proj_mm));
        if (Number.isFinite(pv)) out.abut_cap_front_proj_mm = Math.max(100, Math.min(600, pv));
      }
    }
    let matched = "custom";
    Object.keys(PRESETS).forEach(pid => {
      const ov = PRESETS[pid].overrides;
      if (Object.keys(ov).every(k => k === "preset" || out[k] === ov[k])) matched = pid;
    });
    out.preset = matched;
    return out;
  }

  function loadLocal() {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) return normalize(JSON.parse(raw));
    } catch (_) {}
    return normalize(DEFAULTS);
  }

  function saveLocal(cfg) {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(cfg));
    } catch (_) {}
  }

  let current = loadLocal();

  function triggerLiveRefresh() {
    try {
      window.dispatchEvent(new CustomEvent("dl-component-shapes-changed", { detail: Object.assign({}, current) }));
    } catch (_) {}
    try {
      if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
        window.DL_3D.refresh();
      }
    } catch (_) {}
  }

  // Hydrate silently from backend settings on startup (desktop mode sync)
  async function syncFromServer() {
    try {
      const r = await fetch("/api/settings/component-shapes", { credentials: "same-origin" });
      if (!r.ok) return;
      const d = await r.json();
      if (d && d.ok && d.settings) {
        const hasLocal = Boolean(window.localStorage.getItem(STORAGE_KEY));
        if (!hasLocal) {
          current = normalize(d.settings);
          saveLocal(current);
          triggerLiveRefresh();
        }
      }
    } catch (_) {}
  }

  async function persistToServer(cfg, resetFlag) {
    try {
      const r = await fetch("/api/settings/component-shapes", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ settings: cfg, reset_defaults: Boolean(resetFlag) }),
      });
      if (r.ok) {
        const d = await r.json();
        if (d && d.ok && d.settings) return normalize(d.settings);
      }
    } catch (_) {}
    return cfg;
  }

  function getSummaryTags(cfg) {
    const s = cfg || current;
    const fLbl = s.footing_profile === "sloped" ? "Sloped Footing" : s.footing_profile === "stepped" ? "Stepped Footing" : "Flat Footing";
    const aLbl = s.abut_cap_profile === "curved" ? "Curved OT Abut Cap" : s.abut_cap_profile === "chamfered" ? "45° Haunch Abut Cap" : "Flat Abut Cap";
    const pLbl = s.pier_cap_profile === "curved" ? "Curved Pier Cap" : s.pier_cap_profile === "chamfered" ? "Tapered Pier Cap" : "Flat Pier Cap";
    const bLbl = s.bearing_style === "auto" ? "Auto POT/Elasto" : s.bearing_style === "pot_ptfe" ? "POT-PTFE" : "Elastomeric";
    const gLbl = s.psc_girder_profile === "3zone" ? "3-Zone PSC" : "Uniform PSC";
    return [fLbl, aLbl, pLbl, bLbl, gLbl];
  }

  function getPresetLabel(cfg) {
    const s = cfg || current;
    return (PRESETS[s.preset] && PRESETS[s.preset].label) || "Custom Profile";
  }

  // Crisp inline SVG architectural mini-silhouettes (68x36 viewBox)
  const SVG = {
    ft_sloped: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M27,4 H41 V16 H44 L62,25 V32 H6 V25 L24,16 H27 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><line x1="3" y1="33.5" x2="65" y2="33.5" stroke="#64748b" stroke-width="1.4"/></svg>`,
    ft_stepped: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M27,4 H41 V16 H48 V24 H62 V32 H6 V24 H20 V16 H27 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><line x1="3" y1="33.5" x2="65" y2="33.5" stroke="#64748b" stroke-width="1.4"/></svg>`,
    ft_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M27,4 H41 V18 H62 V32 H6 V18 H27 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><line x1="3" y1="33.5" x2="65" y2="33.5" stroke="#64748b" stroke-width="1.4"/></svg>`,

    ab_curved: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M48,3 H54 V12 H61 V16 L54,20 V15 H54 V34 H36 V34 H26 V23 Q26,16 14,16 V9 H48 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><rect x="24" y="5" width="12" height="4" fill="#0f766e" rx="0.8"/></svg>`,
    ab_chamfered: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M48,3 H54 V12 H61 V16 L54,20 V15 H54 V34 H26 V22 L15,15 V9 H48 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><rect x="24" y="5" width="12" height="4" fill="#0f766e" rx="0.8"/></svg>`,
    ab_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M48,3 H54 V34 H26 V16 H20 V9 H48 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><rect x="24" y="5" width="12" height="4" fill="#0f766e" rx="0.8"/></svg>`,

    pc_curved: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M6,7 H62 V13 Q44,14 41,22 V34 H27 V22 Q24,14 6,13 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    pc_chamfered: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M6,7 H62 V13 L41,21 V34 H27 V21 L6,13 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    pc_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M6,7 H62 V17 H41 V34 H27 V17 H6 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,

    cw_semi: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="14" y="10" width="40" height="16" rx="8" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6"/></svg>`,
    cw_pointed: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="8,18 18,10 50,10 60,18 50,26 18,26" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    cw_square: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="14" y="10" width="40" height="16" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6"/></svg>`,

    rw_sloped: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="10,6 58,6 58,17 10,32" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    rw_stepped: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="10,6 58,6 58,16 38,16 38,24 24,24 24,32 10,32" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    rw_full: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="10" y="6" width="48" height="26" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6"/></svg>`,

    ww_return: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><rect x="34" y="10" width="24" height="3.2" fill="#1e40af"/><rect x="34" y="22.8" width="24" height="3.2" fill="#1e40af"/></svg>`,
    ww_splay30: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="34,10 58,3 59.5,5.8 34,13.2" fill="#1e40af"/><polygon points="34,26 58,33 59.5,30.2 34,22.8" fill="#1e40af"/></svg>`,
    ww_splay45: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="34,10 52,1 54.5,3.5 34,13.5" fill="#1e40af"/><polygon points="34,26 52,35 54.5,32.5 34,22.5" fill="#1e40af"/></svg>`,
    ww_straight: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="28" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><rect x="30" y="2" width="4" height="8" fill="#1e40af"/><rect x="30" y="26" width="4" height="8" fill="#1e40af"/></svg>`,

    brg_auto: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="14" y="8" width="40" height="3.5" fill="#1e40af"/><ellipse cx="34" cy="17" rx="13" ry="5" fill="#93c5fd" stroke="#1e40af" stroke-width="1.5"/><rect x="14" y="21" width="40" height="3.5" fill="#1e40af"/><polygon points="12,25 56,25 59,32 9,32" fill="#dbeafe" stroke="#1e40af" stroke-width="1.4"/></svg>`,
    brg_pot: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="15" y="7" width="38" height="3.5" fill="#0f766e"/><rect x="21" y="11" width="26" height="10" rx="4" fill="#99f6e4" stroke="#0f766e" stroke-width="1.6"/><rect x="15" y="21" width="38" height="3.5" fill="#0f766e"/><rect x="11" y="25" width="46" height="7" fill="#dbeafe" stroke="#1e40af" stroke-width="1.4"/></svg>`,
    brg_elasto: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="16" y="10" width="36" height="12" fill="#334155" stroke="#0f172a" stroke-width="1.4"/><line x1="16" y1="14" x2="52" y2="14" stroke="#94a3b8" stroke-width="1"/><line x1="16" y1="18" x2="52" y2="18" stroke="#94a3b8" stroke-width="1"/><rect x="11" y="23" width="46" height="8" fill="#dbeafe" stroke="#1e40af" stroke-width="1.4"/></svg>`,

    psc_3zone: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="6" y="7" width="12" height="22" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="18,7 26,11 26,25 18,29" fill="#bfdbfe" stroke="#1e40af" stroke-width="1.3"/><rect x="26" y="12" width="16" height="12" fill="#dbeafe" stroke="#1e40af" stroke-width="1.3"/><rect x="26" y="7" width="16" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="26" y="25" width="16" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="42,11 50,7 50,29 42,25" fill="#bfdbfe" stroke="#1e40af" stroke-width="1.3"/><rect x="50" y="7" width="12" height="22" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/></svg>`,
    psc_uni: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="6" y="7" width="56" height="4.5" fill="#93c5fd" stroke="#1e40af" stroke-width="1.3"/><rect x="6" y="11.5" width="56" height="13" fill="#dbeafe" stroke="#1e40af" stroke-width="1.3"/><rect x="6" y="24.5" width="56" height="4.5" fill="#93c5fd" stroke="#1e40af" stroke-width="1.3"/></svg>`,

    dk_camber: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="5,13 34,8 63,13 63,18 49,22 19,22 5,18" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><rect x="19" y="22" width="5" height="9" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="44" y="22" width="5" height="9" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/></svg>`,
    dk_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="5" y="11" width="58" height="8" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5"/><rect x="19" y="19" width="5" height="11" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="44" y="19" width="5" height="11" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/></svg>`,
  };

  function injectStylesOnce() {
    if (document.getElementById("dl-shape-settings-css")) return;
    const st = document.createElement("style");
    st.id = "dl-shape-settings-css";
    st.textContent = `
      .dl-shp-presets{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
      .dl-shp-preset-btn{padding:6px 12px;border-radius:8px;border:1px solid var(--line,#cbd5e1);background:var(--panel,#fff);color:var(--ink,#0f172a);font-size:12px;font-weight:700;cursor:pointer;transition:all .14s}
      .dl-shp-preset-btn:hover{border-color:#2563eb;color:#1d4ed8}
      .dl-shp-preset-btn.active{background:#1e40af;border-color:#1e40af;color:#fff}
      .dl-shp-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
      @media(max-width:780px){.dl-shp-grid{grid-template-columns:1fr}}
      .dl-shp-sec{border:1px solid var(--line,#e2e8f0);border-radius:10px;padding:11px 13px;background:var(--panel,#fff);display:flex;flex-direction:column;gap:9px}
      .dl-shp-sec-hdr{display:flex;justify-content:space-between;align-items:center;font-size:12.5px;font-weight:800;color:var(--ink,#0f172a);border-bottom:1px solid var(--line,#e2e8f0);padding-bottom:6px}
      .dl-shp-choices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}
      .dl-shp-choices.cols-2{grid-template-columns:repeat(2,minmax(0,1fr))}
      .dl-shp-opt{border:1.5px solid var(--line,#cbd5e1);border-radius:8px;padding:7px 6px;background:var(--bg,#f8fafc);cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:4px;text-align:center;transition:all .14s}
      .dl-shp-opt:hover{border-color:#3b82f6;background:#eff6ff}
      .dl-shp-opt.active{border-color:#1d4ed8;background:#dbeafe;box-shadow:0 0 0 1px #1d4ed8 inset}
      .dl-shp-opt span{font-size:11px;font-weight:700;color:var(--ink,#0f172a);line-height:1.2}
      .dl-shp-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:space-between;font-size:11.5px;font-weight:600;color:var(--ink2,#475569)}
      .dl-shp-row select{padding:4px 8px;border:1px solid var(--line,#cbd5e1);border-radius:6px;background:var(--panel,#fff);color:var(--ink,#0f172a);font-size:11.5px;font-weight:700}
      .dl-shp-toggles{display:flex;gap:12px;flex-wrap:wrap;padding-top:2px}
      .dl-shp-chk{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;font-weight:700;color:var(--ink,#0f172a);cursor:pointer}
      .dl-shp-chk input{accent-color:#1d4ed8;width:14px;height:14px;cursor:pointer}
    `;
    document.head.appendChild(st);
  }

  function renderChoiceCards(key, options, draft, colsClass) {
    return `<div class="dl-shp-choices ${colsClass || ""}" data-shape-key="${key}">
      ${options.map(o => `
        <button type="button" class="dl-shp-opt ${draft[key] === o.val ? "active" : ""}" data-key="${key}" data-val="${o.val}">
          ${o.svg || ""}
          <span>${o.label}</span>
        </button>
      `).join("")}
    </div>`;
  }

  function openModal(opts) {
    injectStylesOnce();
    const existing = document.getElementById("dl-shape-settings-modal");
    if (existing) existing.remove();

    const onBackToSettings = opts && typeof opts.onBack === "function" ? opts.onBack : null;
    let draft = normalize(current);

    const ov = document.createElement("div");
    ov.className = "dl-modal";
    ov.id = "dl-shape-settings-modal";
    ov.style.zIndex = "10080";

    function renderBody() {
      ov.innerHTML = `
        <div class="dl-modal-card" style="width:min(960px,96vw);max-height:92vh">
          <div class="dl-modal-hdr">
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              ${onBackToSettings ? `<button type="button" class="m-btn sm" id="dl-shp-back">← Settings</button>` : ""}
              <strong style="font-size:15.5px">📐 3D Component Shape Settings</strong>
              <span class="m-badge ok" id="dl-shp-preset-badge">${getPresetLabel(draft)}</span>
            </div>
            <button type="button" class="dl-icon-btn" id="dl-shp-close-x">✕</button>
          </div>

          <div class="dl-modal-body" style="display:flex;flex-direction:column;gap:12px">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
              <div class="dl-shp-presets">
                ${Object.keys(PRESETS).map(pid => `
                  <button type="button" class="dl-shp-preset-btn ${draft.preset === pid ? "active" : ""}" data-preset="${pid}">${PRESETS[pid].label}</button>
                `).join("")}
              </div>
              <button type="button" class="m-btn sm" id="dl-shp-reset">↺ Reset Defaults</button>
            </div>

            <div class="dl-shp-grid">
              <!-- 1. Open / Raft Footing -->
              <div class="dl-shp-sec">
                <div class="dl-shp-sec-hdr"><span>1. Open / Raft Footing</span><span class="m-badge">IRC:78</span></div>
                ${renderChoiceCards("footing_profile", [
                  { val: "sloped", label: "Sloped Frustum", svg: SVG.ft_sloped },
                  { val: "stepped", label: "Stepped Tier", svg: SVG.ft_stepped },
                  { val: "flat", label: "Flat Box", svg: SVG.ft_flat },
                ], draft)}
                <div class="dl-shp-row">
                  <label>Abutment Toe/Heel
                    <select data-select-key="footing_abut_symmetry">
                      <option value="asymmetric" ${draft.footing_abut_symmetry === "asymmetric" ? "selected" : ""}>Asymmetric (28% Toe / 62% Heel)</option>
                      <option value="symmetric" ${draft.footing_abut_symmetry === "symmetric" ? "selected" : ""}>Symmetric (50% / 50%)</option>
                    </select>
                  </label>
                  <label>Edge Depth
                    <select data-select-key="footing_edge_ratio">
                      <option value="0.45" ${draft.footing_edge_ratio === 0.45 ? "selected" : ""}>0.45 × H</option>
                      <option value="0.50" ${draft.footing_edge_ratio === 0.50 ? "selected" : ""}>0.50 × H</option>
                      <option value="0.60" ${draft.footing_edge_ratio === 0.60 ? "selected" : ""}>0.60 × H</option>
                    </select>
                  </label>
                </div>
              </div>

              <!-- 2. Abutment Top / Cap & Dirt Wall -->
              <div class="dl-shp-sec">
                <div class="dl-shp-sec-hdr"><span>2. Abutment Cap &amp; Dirt Wall</span><span class="m-badge">SUB01</span></div>
                ${renderChoiceCards("abut_cap_profile", [
                  { val: "curved", label: "Curved OT Fillet", svg: SVG.ab_curved },
                  { val: "chamfered", label: "45° Haunch", svg: SVG.ab_chamfered },
                  { val: "flat", label: "Flat Box", svg: SVG.ab_flat },
                ], draft)}
                <div class="dl-shp-row">
                  <label>Front Overhang
                    <select data-select-key="abut_cap_front_proj_mm">
                      <option value="150" ${draft.abut_cap_front_proj_mm === 150 ? "selected" : ""}>Compact (150 mm)</option>
                      <option value="250" ${draft.abut_cap_front_proj_mm === 250 ? "selected" : ""}>PWD (250 mm)</option>
                      <option value="350" ${draft.abut_cap_front_proj_mm === 350 ? "selected" : ""}>Standard (350 mm)</option>
                      <option value="500" ${draft.abut_cap_front_proj_mm === 500 ? "selected" : ""}>Wide (500 mm)</option>
                    </select>
                  </label>
                </div>
                <div class="dl-shp-toggles">
                  <label class="dl-shp-chk"><input type="checkbox" data-bool-key="abut_seismic_stoppers" ${draft.abut_seismic_stoppers ? "checked" : ""}> Seismic Stoppers</label>
                  <label class="dl-shp-chk"><input type="checkbox" data-bool-key="abut_approach_corbel" ${draft.abut_approach_corbel ? "checked" : ""}> 300×300 Approach Corbel</label>
                </div>
              </div>

              <!-- 3. Pier Cap & Pier Shaft -->
              <div class="dl-shp-sec">
                <div class="dl-shp-sec-hdr"><span>3. Pier Cap &amp; Shaft</span><span class="m-badge">IRC:78</span></div>
                ${renderChoiceCards("pier_cap_profile", [
                  { val: "curved", label: "Curved OT Arch", svg: SVG.pc_curved },
                  { val: "chamfered", label: "Linear Taper", svg: SVG.pc_chamfered },
                  { val: "flat", label: "Flat Cap", svg: SVG.pc_flat },
                ], draft)}
                ${renderChoiceCards("pier_wall_cutwater", [
                  { val: "semicircular", label: "Semi-Circular", svg: SVG.cw_semi },
                  { val: "pointed", label: "Pointed 60°", svg: SVG.cw_pointed },
                  { val: "square", label: "Square Ends", svg: SVG.cw_square },
                ], draft)}
                <div class="dl-shp-toggles">
                  <label class="dl-shp-chk"><input type="checkbox" data-bool-key="pier_col_collar" ${draft.pier_col_collar ? "checked" : ""}> Column Base Collar &amp; Capital Flare</label>
                </div>
              </div>

              <!-- 4. Wing Walls & Return Walls -->
              <div class="dl-shp-sec">
                <div class="dl-shp-sec-hdr"><span>4. Wing Walls &amp; Return Walls</span><span class="m-badge">IRC:78</span></div>
                ${renderChoiceCards("wing_wall_type", [
                  { val: "return_parallel", label: "Parallel Return", svg: SVG.ww_return },
                  { val: "splayed_30", label: "Splayed 30° Wing", svg: SVG.ww_splay30 },
                  { val: "splayed_45", label: "Splayed 45° Wing", svg: SVG.ww_splay45 },
                ], draft)}
                <div class="dl-shp-row">
                  <label>Other Wing Layouts
                    <select data-select-key="wing_wall_type">
                      <option value="return_parallel" ${draft.wing_wall_type === "return_parallel" ? "selected" : ""}>Parallel Return Wall (0°)</option>
                      <option value="splayed_30" ${draft.wing_wall_type === "splayed_30" ? "selected" : ""}>Splayed Flared Wing Wall (30°)</option>
                      <option value="splayed_45" ${draft.wing_wall_type === "splayed_45" ? "selected" : ""}>Wide Splayed Wing Wall (45°)</option>
                      <option value="straight_90" ${draft.wing_wall_type === "straight_90" ? "selected" : ""}>Straight Transverse Wing Wall (90°)</option>
                      <option value="none" ${draft.wing_wall_type === "none" ? "selected" : ""}>None (Open Spill-Through)</option>
                    </select>
                  </label>
                </div>
                ${renderChoiceCards("return_wall_bottom", [
                  { val: "sloped", label: "Sloped 1:1.5", svg: SVG.rw_sloped },
                  { val: "stepped", label: "Stepped 2-Tier", svg: SVG.rw_stepped },
                  { val: "full_depth", label: "Full Depth", svg: SVG.rw_full },
                ], draft)}
                <div class="dl-shp-row">
                  <label>Wall Thickness Profile
                    <select data-select-key="return_wall_section">
                      <option value="tapered" ${draft.return_wall_section === "tapered" ? "selected" : ""}>Tapered Earth-Face (450→750 mm)</option>
                      <option value="uniform" ${draft.return_wall_section === "uniform" ? "selected" : ""}>Uniform Thickness (400 mm)</option>
                    </select>
                  </label>
                </div>
              </div>

              <!-- 5. Bearings & Pedestals -->
              <div class="dl-shp-sec">
                <div class="dl-shp-sec-hdr"><span>5. Bearings &amp; Pedestals</span><span class="m-badge">IRC:83</span></div>
                ${renderChoiceCards("bearing_style", [
                  { val: "auto", label: "Auto (≥22m POT)", svg: SVG.brg_auto },
                  { val: "pot_ptfe", label: "POT-PTFE Drum", svg: SVG.brg_pot },
                  { val: "elastomeric", label: "Elastomeric Pad", svg: SVG.brg_elasto },
                ], draft)}
                <div class="dl-shp-toggles">
                  <label class="dl-shp-chk"><input type="checkbox" data-bool-key="pedestal_chamfer" ${draft.pedestal_chamfer ? "checked" : ""}> Chamfered Bearing Pedestals (45°)</label>
                </div>
              </div>

              <!-- 6. Superstructure & Culverts -->
              <div class="dl-shp-sec">
                <div class="dl-shp-sec-hdr"><span>6. Girders, Deck &amp; Culvert</span><span class="m-badge">IRC:112</span></div>
                ${renderChoiceCards("psc_girder_profile", [
                  { val: "3zone", label: "3-Zone PSC Loft", svg: SVG.psc_3zone },
                  { val: "uniform", label: "Uniform I-Beam", svg: SVG.psc_uni },
                ], draft, "cols-2")}
                ${renderChoiceCards("deck_overhang_profile", [
                  { val: "tapered_camber", label: "Camber + Tapered", svg: SVG.dk_camber },
                  { val: "flat_uniform", label: "Flat Uniform Deck", svg: SVG.dk_flat },
                ], draft, "cols-2")}
                <div class="dl-shp-toggles">
                  <label class="dl-shp-chk"><input type="checkbox" data-bool-key="end_diaph_jack_pads" ${draft.end_diaph_jack_pads ? "checked" : ""}> End Diaphragm Jack Pads</label>
                  <label class="dl-shp-chk"><input type="checkbox" data-bool-key="box_culvert_haunches" ${draft.box_culvert_haunches ? "checked" : ""}> Box 45° Haunches &amp; Wing Walls</label>
                </div>
              </div>
            </div>

            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;padding-top:4px;border-top:1px solid var(--line,#e2e8f0)">
              <button type="button" class="m-btn sm" id="dl-shp-cancel">Close</button>
              <button type="button" class="m-btn sm primary" id="dl-shp-save" style="padding:7px 18px;font-weight:700">Save Default Shapes</button>
            </div>
          </div>
        </div>
      `;

      wireHandlers();
    }

    function applyLiveDraft(nextDraft) {
      draft = normalize(nextDraft);
      current = Object.assign({}, draft);
      saveLocal(current);
      triggerLiveRefresh();
      renderBody();
    }

    function closeModal() {
      document.removeEventListener("keydown", onEsc);
      ov.remove();
    }
    const onEsc = e => { if (e.key === "Escape") closeModal(); };
    document.addEventListener("keydown", onEsc);
    ov.onclick = e => { if (e.target === ov) closeModal(); };

    function wireHandlers() {
      const cx = ov.querySelector("#dl-shp-close-x");
      if (cx) cx.onclick = closeModal;
      const cc = ov.querySelector("#dl-shp-cancel");
      if (cc) cc.onclick = closeModal;
      const bk = ov.querySelector("#dl-shp-back");
      if (bk && onBackToSettings) bk.onclick = () => { closeModal(); onBackToSettings(); };

      ov.querySelectorAll("[data-preset]").forEach(btn => {
        btn.onclick = () => {
          const pid = btn.getAttribute("data-preset");
          if (PRESETS[pid]) applyLiveDraft(PRESETS[pid].overrides);
        };
      });

      const rst = ov.querySelector("#dl-shp-reset");
      if (rst) rst.onclick = () => applyLiveDraft(DEFAULTS);

      ov.querySelectorAll(".dl-shp-opt").forEach(btn => {
        btn.onclick = () => {
          const k = btn.getAttribute("data-key");
          const v = btn.getAttribute("data-val");
          const nxt = Object.assign({}, draft, { [k]: v });
          delete nxt.preset;
          applyLiveDraft(nxt);
        };
      });

      ov.querySelectorAll("[data-select-key]").forEach(sel => {
        sel.onchange = () => {
          const k = sel.getAttribute("data-select-key");
          const rawV = sel.value;
          const v = (k === "footing_edge_ratio" || k === "abut_cap_front_proj_mm") ? Number(rawV) : rawV;
          const nxt = Object.assign({}, draft, { [k]: v });
          delete nxt.preset;
          applyLiveDraft(nxt);
        };
      });

      ov.querySelectorAll("[data-bool-key]").forEach(chk => {
        chk.onchange = () => {
          const k = chk.getAttribute("data-bool-key");
          const nxt = Object.assign({}, draft, { [k]: Boolean(chk.checked) });
          delete nxt.preset;
          applyLiveDraft(nxt);
        };
      });

      const sv = ov.querySelector("#dl-shp-save");
      if (sv) {
        sv.onclick = async () => {
          sv.disabled = true;
          sv.textContent = "Saving...";
          current = normalize(draft);
          saveLocal(current);
          await persistToServer(current, false);
          triggerLiveRefresh();
          if (typeof window.toast === "function") window.toast("Default 3D component shapes saved!");
          closeModal();
        };
      }
    }

    document.body.appendChild(ov);
    renderBody();
  }

  window.DLComponentShapes = {
    DEFAULTS: Object.assign({}, DEFAULTS),
    PRESETS: PRESETS,
    get: () => Object.assign({}, current),
    set: async function (patch) {
      const nxt = Object.assign({}, current, patch || {});
      if (!patch || !patch.preset) delete nxt.preset;
      current = normalize(nxt);
      saveLocal(current);
      triggerLiveRefresh();
      await persistToServer(current, false);
      return Object.assign({}, current);
    },
    applyPreset: async function (presetId) {
      if (!PRESETS[presetId]) return Object.assign({}, current);
      current = normalize(PRESETS[presetId].overrides);
      saveLocal(current);
      triggerLiveRefresh();
      await persistToServer(current, false);
      return Object.assign({}, current);
    },
    reset: async function () {
      current = normalize(DEFAULTS);
      saveLocal(current);
      triggerLiveRefresh();
      await persistToServer(current, true);
      return Object.assign({}, current);
    },
    getPresetLabel,
    getSummaryTags,
    openModal,
  };

  // Sync saved desktop defaults on initial load
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => { syncFromServer(); });
  } else {
    syncFromServer();
  }
})();
