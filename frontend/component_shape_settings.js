/* ============================================================================
 * Design Line Smart Bridge — 3D Component Shape Settings Studio (v6.44.0 / K-146)
 * Dedicated tabbed sub-setting panel opened from Settings -> Component Shapes.
 * Features:
 *   - 4 Consultant Presets (NHAI Cantilever, Katra/SUB01 Box-U, River Splayed 30°, Flat)
 *   - 5 Clean Tabs (Footings, Abutment & Cap, Wing & Return Walls, Pier & Cap, Bearings & Deck)
 *   - Rule-based IRC:78/MoRTH Auto-Dimensioning (`auto_size_rules`) + live dimension readout
 *   - Per-component Auto vs Custom sliders + instant live 3D bridge refresh
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "dl_component_shapes_v2";

  const DEFAULTS = {
    preset: "nhai_irc_standard",
    auto_size_rules: true,
    footing_profile: "sloped",
    footing_abut_symmetry: "asymmetric",
    footing_edge_ratio: 0.50,
    footing_collar_mm: 220,
    abut_cap_profile: "curved",
    abut_cap_front_proj_mm: 200,
    abut_cap_front_auto: true,
    abut_seismic_stoppers: true,
    abut_approach_corbel: true,
    approach_slab_len_m: 3.5,
    wing_wall_type: "return_parallel",
    return_wall_bottom: "sloped",
    return_wall_section: "tapered",
    wing_len_mode: "auto",
    wing_len_manual_m: 4.0,
    wing_top_thk_mm: 450,
    wing_stone_pitching: false,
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
      label: "NHAI / IRC Cantilever",
      overrides: Object.assign({}, DEFAULTS),
    },
    katra_sub01_boxu: {
      label: "Katra / SUB01 Box-U",
      overrides: Object.assign({}, DEFAULTS, {
        preset: "katra_sub01_boxu",
        abut_cap_profile: "chamfered",
        abut_cap_front_proj_mm: 150,
        abut_cap_front_auto: false,
        wing_wall_type: "return_parallel",
        return_wall_bottom: "full_depth",
        return_wall_section: "tapered",
        wing_stone_pitching: true,
        pier_cap_profile: "chamfered",
        pier_wall_cutwater: "semicircular",
      }),
    },
    pwd_sub01_chamfered: {
      label: "River / Splayed 30° Wing",
      overrides: Object.assign({}, DEFAULTS, {
        preset: "pwd_sub01_chamfered",
        abut_cap_profile: "curved",
        abut_cap_front_proj_mm: 220,
        abut_cap_front_auto: true,
        wing_wall_type: "splayed_30",
        return_wall_bottom: "full_depth",
        return_wall_section: "tapered",
        wing_stone_pitching: false,
        pier_cap_profile: "curved",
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
        abut_cap_front_auto: false,
        abut_seismic_stoppers: false,
        abut_approach_corbel: false,
        wing_wall_type: "return_parallel",
        return_wall_bottom: "full_depth",
        return_wall_section: "uniform",
        wing_stone_pitching: false,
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
    wing_len_mode: ["auto", "manual"],
    pier_cap_profile: ["curved", "chamfered", "flat"],
    pier_wall_cutwater: ["semicircular", "pointed", "square"],
    bearing_style: ["auto", "pot_ptfe", "elastomeric"],
    psc_girder_profile: ["3zone", "uniform"],
    deck_overhang_profile: ["tapered_camber", "flat_uniform"],
  };

  const BOOL_KEYS = [
    "auto_size_rules",
    "abut_cap_front_auto",
    "abut_seismic_stoppers",
    "abut_approach_corbel",
    "wing_stone_pitching",
    "pier_col_collar",
    "pedestal_chamfer",
    "end_diaph_jack_pads",
    "box_culvert_haunches",
  ];

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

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
      [
        ["footing_edge_ratio", 0.35, 0.80, 100],
        ["wing_len_manual_m", 2.5, 10.0, 10],
        ["approach_slab_len_m", 0.0, 6.0, 10],
      ].forEach(([k, lo, hi, mul]) => {
        if (raw[k] != null) {
          const nv = Number(raw[k]);
          if (Number.isFinite(nv)) out[k] = Math.round(clamp(nv, lo, hi) * mul) / mul;
        }
      });
      [
        ["abut_cap_front_proj_mm", 100, 600],
        ["footing_collar_mm", 150, 350],
        ["wing_top_thk_mm", 300, 600],
      ].forEach(([k, lo, hi]) => {
        if (raw[k] != null) {
          const nv = Math.round(Number(raw[k]));
          if (Number.isFinite(nv)) out[k] = clamp(nv, lo, hi);
        }
      });
    }
    let matched = "custom";
    Object.keys(PRESETS).forEach(pid => {
      const ov = PRESETS[pid].overrides;
      if (Object.keys(ov).every(k => k === "preset" || out[k] === ov[k])) matched = pid;
    });
    out.preset = matched;
    return out;
  }

  // Exact JS mirror of Python `compute_auto_abutment_wall_dims` (IRC:78 / MoRTH / SUB01 rules)
  function computeAutoAbutmentDims(args, shapesIn) {
    const shp = normalize(shapesIn || current);
    const frlM = Number(args.frl_m != null ? args.frl_m : 108.0);
    const glM = Number(args.gl_m != null ? args.gl_m : frlM - 4.5);
    const fndTopM = Number(args.fnd_top_rl_m != null ? args.fnd_top_rl_m : glM - 1.5);
    const stemThkM = clamp(Number(args.stem_thk_m || 1.0), 0.70, 2.0);
    const fndWLongM = Math.max(2.6, Number(args.fnd_w_long_m || 4.8));
    const fndUOffM = Number(args.fnd_u_offset_m || 0.0);
    const sgnBack = Number(args.sgn_back || -1.0) >= 0 ? 1 : -1;

    const hEmb = Math.max(1.5, frlM - glM);
    const hAbut = Math.max(2.2, frlM - fndTopM);
    const wwType = shp.wing_wall_type;
    const rwBot = shp.return_wall_bottom;
    const autoOn = Boolean(shp.auto_size_rules) && shp.wing_len_mode === "auto";

    // 1. Realistic span-side front cap overhang (150-220mm Auto, NOT a giant symmetric pier mushroom!)
    const frontOvhM = (shp.abut_cap_front_auto && shp.auto_size_rules)
      ? (shp.abut_cap_profile === "chamfered" ? 0.15 : shp.abut_cap_profile === "flat" ? 0.12 : 0.22)
      : clamp(Number(shp.abut_cap_front_proj_mm || 200) / 1000, 0.10, 0.60);

    // 2. Wall thickness (450mm top -> tapered earth face up to 850mm)
    const tTopM = clamp(Number(shp.wing_top_thk_mm || 450) / 1000, 0.30, 0.60);
    const tBotM = shp.return_wall_section !== "uniform"
      ? Math.round(clamp(tTopM + 0.055 * hAbut, tTopM + 0.15, 0.85) * 1000) / 1000
      : tTopM;

    // 3. Available footing heel length from abutment CL to back edge of footing
    const heelAvailM = (fndUOffM * sgnBack >= 0)
      ? Math.max(1.2, Math.abs(fndUOffM) + 0.5 * fndWLongM)
      : Math.max(1.2, 0.5 * fndWLongM - Math.abs(fndUOffM));

    // 4. Rule-based Wing / Return Wall Length
    let rwLenM = 0;
    let ruleNote = "";
    if (wwType === "return_parallel") {
      if (rwBot === "full_depth") {
        // Seated 100% on footing heel (zero floating concrete!)
        const maxOnHeel = Math.max(2.2, heelAvailM - 0.5 * stemThkM);
        rwLenM = autoOn ? maxOnHeel : Math.min(clamp(shp.wing_len_manual_m, 2.0, 10.0), maxOnHeel + 0.5);
        ruleNote = "Seated flush on Footing Heel (GAD-1 / SUB01)";
      } else {
        // Cantilever return wall: strictly 3.5-4.5m in Auto (aligns with 3.5m Approach Slab!)
        rwLenM = autoOn
          ? clamp(0.55 * hEmb + 1.25, 3.50, 4.50)
          : clamp(shp.wing_len_manual_m, 2.50, 6.00);
        ruleNote = "Cantilever 3.5–4.5 m (IRC:78 / MNB)";
      }
    } else if (wwType === "splayed_30" || wwType === "splayed_45" || wwType === "straight_90") {
      const slopeFac = wwType === "splayed_30" ? 1.50 : 1.35;
      rwLenM = autoOn
        ? clamp(slopeFac * hEmb, 3.50, 8.00)
        : clamp(shp.wing_len_manual_m, 2.50, 10.00);
      ruleNote = `1:1.5 Embankment Retention L = ${slopeFac.toFixed(2)}×H_emb`;
    } else {
      ruleNote = "Open Spill-Through (No Walls)";
    }

    return {
      front_ovh_m: Math.round(frontOvhM * 1000) / 1000,
      cap_front_proj_m: Math.round((0.5 * stemThkM + frontOvhM) * 1000) / 1000,
      rw_len_m: Math.round(rwLenM * 100) / 100,
      rw_t_top_m: Math.round(tTopM * 1000) / 1000,
      rw_t_bot_m: Math.round(tBotM * 1000) / 1000,
      heel_avail_m: Math.round(heelAvailM * 100) / 100,
      approach_slab_len_m: Math.round(clamp(shp.approach_slab_len_m, 0, 6) * 100) / 100,
      h_emb_m: Math.round(hEmb * 100) / 100,
      h_abut_m: Math.round(hAbut * 100) / 100,
      rule_note: ruleNote,
    };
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

  async function syncFromServer() {
    try {
      const r = await fetch("/api/settings/component-shapes", { credentials: "same-origin" });
      if (!r.ok) return;
      const d = await r.json();
      if (d && d.ok && d.settings && !window.localStorage.getItem(STORAGE_KEY)) {
        current = normalize(d.settings);
        saveLocal(current);
        triggerLiveRefresh();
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
    const aLbl = s.abut_cap_profile === "curved" ? "Curved OT Cap" : s.abut_cap_profile === "chamfered" ? "45° Haunch Cap" : "Flat Cap";
    const wMap = { return_parallel: "Parallel Return", splayed_30: "Splayed 30° Wing", splayed_45: "Splayed 45° Wing", straight_90: "Straight 90° Wing", none: "No Wing" };
    const bLbl = s.bearing_style === "auto" ? "Auto POT/Elasto" : s.bearing_style === "pot_ptfe" ? "POT-PTFE" : "Elastomeric";
    return [fLbl, aLbl, wMap[s.wing_wall_type] || "Return Wall", bLbl, s.auto_size_rules ? "IRC Auto-Size" : "Custom Size"];
  }

  function getPresetLabel(cfg) {
    const s = cfg || current;
    return (PRESETS[s.preset] && PRESETS[s.preset].label) || "Custom Profile";
  }

  // Crisp SVG engineering silhouettes (68x36)
  const SVG = {
    ft_sloped: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M27,4 H41 V16 H44 L62,25 V32 H6 V25 L24,16 H27 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><line x1="3" y1="33.5" x2="65" y2="33.5" stroke="#64748b" stroke-width="1.4"/></svg>`,
    ft_stepped: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M27,4 H41 V16 H48 V24 H62 V32 H6 V24 H20 V16 H27 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><line x1="3" y1="33.5" x2="65" y2="33.5" stroke="#64748b" stroke-width="1.4"/></svg>`,
    ft_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M27,4 H41 V18 H62 V32 H6 V18 H27 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><line x1="3" y1="33.5" x2="65" y2="33.5" stroke="#64748b" stroke-width="1.4"/></svg>`,

    ab_curved: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M48,3 H54 V12 H61 V16 L54,20 V16 H54 V34 H30 V22 Q30,16 21,16 V9 H48 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><rect x="28" y="5" width="12" height="4" fill="#0f766e" rx="0.8"/></svg>`,
    ab_chamfered: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M48,3 H54 V12 H61 V16 L54,20 V16 H54 V34 H30 V21 L22,15 V9 H48 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><rect x="28" y="5" width="12" height="4" fill="#0f766e" rx="0.8"/></svg>`,
    ab_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M48,3 H54 V34 H30 V16 H24 V9 H48 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/><rect x="28" y="5" width="12" height="4" fill="#0f766e" rx="0.8"/></svg>`,

    pc_curved: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M6,7 H62 V13 Q44,14 41,22 V34 H27 V22 Q24,14 6,13 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    pc_chamfered: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M6,7 H62 V13 L41,21 V34 H27 V21 L6,13 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    pc_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><path d="M6,7 H62 V17 H41 V34 H27 V17 H6 Z" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,

    cw_semi: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="14" y="10" width="40" height="16" rx="8" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6"/></svg>`,
    cw_pointed: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="8,18 18,10 50,10 60,18 50,26 18,26" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
    cw_square: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="14" y="10" width="40" height="16" fill="#dbeafe" stroke="#1e40af" stroke-width="1.6"/></svg>`,

    rw_sloped: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="46" y="7" width="8" height="25" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="14,7 46,7 46,24 14,15" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/></svg>`,
    rw_stepped: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="46" y="7" width="8" height="25" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="14,7 46,7 46,24 30,24 30,17 14,17" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/></svg>`,
    rw_full: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="10" y="26" width="48" height="6" fill="#93c5fd" stroke="#1e40af" stroke-width="1.3"/><rect x="12" y="7" width="40" height="19" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5"/></svg>`,

    ww_return: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><rect x="34" y="10" width="24" height="3.2" fill="#1e40af"/><rect x="34" y="22.8" width="24" height="3.2" fill="#1e40af"/></svg>`,
    ww_splay30: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="34,10 58,3 59.5,5.8 34,13.2" fill="#1e40af"/><polygon points="34,26 58,33 59.5,30.2 34,22.8" fill="#1e40af"/></svg>`,
    ww_splay45: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="34,10 52,1 54.5,3.5 34,13.5" fill="#1e40af"/><polygon points="34,26 52,35 54.5,32.5 34,22.5" fill="#1e40af"/></svg>`,
    ww_straight: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="28" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><rect x="30" y="2" width="4" height="8" fill="#1e40af"/><rect x="30" y="26" width="4" height="8" fill="#1e40af"/></svg>`,
    ww_none: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="28" y="10" width="12" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4" stroke-dasharray="2,2"/></svg>`,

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
      .dl-shp-topbar{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding-bottom:8px;border-bottom:1px solid var(--line,#e2e8f0)}
      .dl-shp-presets{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
      .dl-shp-preset-btn{padding:5px 11px;border-radius:7px;border:1px solid var(--line,#cbd5e1);background:var(--panel,#fff);color:var(--ink,#0f172a);font-size:11.5px;font-weight:700;cursor:pointer;transition:all .14s}
      .dl-shp-preset-btn:hover{border-color:#2563eb;color:#1d4ed8}
      .dl-shp-preset-btn.active{background:#1e40af;border-color:#1e40af;color:#fff}
      .dl-shp-tabs{display:flex;gap:6px;flex-wrap:wrap;background:var(--bg,#f1f5f9);padding:5px;border-radius:9px}
      .dl-shp-tab{flex:1;min-width:115px;padding:7px 10px;border:none;border-radius:7px;background:transparent;color:var(--ink2,#475569);font-size:12px;font-weight:700;cursor:pointer;transition:all .14s;text-align:center}
      .dl-shp-tab:hover{color:var(--ink,#0f172a);background:rgba(255,255,255,.6)}
      .dl-shp-tab.active{background:#fff;color:#1e40af;box-shadow:0 1px 3px rgba(15,23,42,.12)}
      .dl-shp-livebar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;padding:8px 12px;border-radius:8px;background:#f0fdf4;border:1px solid #bbf7d0;font-size:11.5px;color:#14532d;font-weight:700}
      .dl-shp-livebar.manual{background:#fffbeb;border-color:#fde68a;color:#92400e}
      .dl-shp-pane{display:flex;flex-direction:column;gap:12px;min-height:270px}
      .dl-shp-card{border:1px solid var(--line,#e2e8f0);border-radius:10px;padding:12px 14px;background:var(--panel,#fff);display:flex;flex-direction:column;gap:10px}
      .dl-shp-card-hdr{display:flex;justify-content:space-between;align-items:center;font-size:12.5px;font-weight:800;color:var(--ink,#0f172a)}
      .dl-shp-choices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
      .dl-shp-choices.cols-2{grid-template-columns:repeat(2,minmax(0,1fr))}
      .dl-shp-choices.cols-5{grid-template-columns:repeat(5,minmax(0,1fr))}
      @media(max-width:740px){.dl-shp-choices.cols-5{grid-template-columns:repeat(2,minmax(0,1fr))}}
      .dl-shp-opt{border:1.5px solid var(--line,#cbd5e1);border-radius:8px;padding:8px 6px;background:var(--bg,#f8fafc);cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:5px;text-align:center;transition:all .14s}
      .dl-shp-opt:hover{border-color:#3b82f6;background:#eff6ff}
      .dl-shp-opt.active{border-color:#1d4ed8;background:#dbeafe;box-shadow:0 0 0 1px #1d4ed8 inset}
      .dl-shp-opt span{font-size:11px;font-weight:700;color:var(--ink,#0f172a);line-height:1.2}
      .dl-shp-ctrl-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
      @media(max-width:680px){.dl-shp-ctrl-grid{grid-template-columns:1fr}}
      .dl-shp-ctrl{display:flex;flex-direction:column;gap:4px;font-size:11.5px;font-weight:700;color:var(--ink2,#475569);background:var(--bg,#f8fafc);padding:8px 10px;border-radius:8px;border:1px solid var(--line,#e2e8f0)}
      .dl-shp-ctrl-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
      .dl-shp-ctrl-val{color:#1e40af;font-weight:800}
      .dl-shp-ctrl select,.dl-shp-ctrl input[type="range"]{width:100%;cursor:pointer}
      .dl-shp-ctrl select{padding:5px 8px;border:1px solid var(--line,#cbd5e1);border-radius:6px;background:#fff;color:var(--ink,#0f172a);font-size:11.5px;font-weight:700}
      .dl-shp-toggles{display:flex;gap:16px;flex-wrap:wrap}
      .dl-shp-chk{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;color:var(--ink,#0f172a);cursor:pointer}
      .dl-shp-chk input{accent-color:#1d4ed8;width:15px;height:15px;cursor:pointer}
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

  function getLiveAutoReadout(draft) {
    try {
      const g = window.DL_3D && window.DL_3D.getState && window.DL_3D.getState().canonicalGeo;
      const ab = g && g.abutments && g.abutments[0];
      if (ab) {
        return computeAutoAbutmentDims({
          frl_m: ab.frl_m,
          gl_m: ab.gl_m,
          fnd_top_rl_m: ab.foundation ? ab.foundation.cap_top_rl_m : ab.gl_m - 1.5,
          stem_thk_m: ab.stem_thk_m,
          fnd_w_long_m: ab.foundation ? ab.foundation.cap_w_long_m : 4.8,
          fnd_u_offset_m: ab.foundation ? ab.foundation.u_offset_m : 0,
          sgn_back: ab.backfill_sgn,
        }, draft);
      }
    } catch (_) {}
    return computeAutoAbutmentDims({ frl_m: 108, gl_m: 103.5, fnd_top_rl_m: 101.5, stem_thk_m: 1.0, fnd_w_long_m: 5.0, fnd_u_offset_m: -0.9, sgn_back: -1 }, draft);
  }

  function openModal(opts) {
    injectStylesOnce();
    const existing = document.getElementById("dl-shape-settings-modal");
    if (existing) existing.remove();

    const onBackToSettings = opts && typeof opts.onBack === "function" ? opts.onBack : null;
    let draft = normalize(current);
    let activeTab = (opts && opts.tab) || "wings"; // Open directly to Wing/Return or Footings cleanly
    if (!opts || !opts.tab) activeTab = "footings";

    const ov = document.createElement("div");
    ov.className = "dl-modal";
    ov.id = "dl-shape-settings-modal";
    ov.style.zIndex = "10080";

    const TABS = [
      { id: "footings", label: "🏗️ Footings" },
      { id: "abutment", label: "🧱 Abutment & Cap" },
      { id: "wings", label: "📐 Wing & Return Walls" },
      { id: "pier", label: "🏛️ Pier & Cap" },
      { id: "super", label: "⚙️ Bearings & Deck" },
    ];

    function renderTabContent(autoD) {
      if (activeTab === "footings") {
        return `
          <div class="dl-shp-card">
            <div class="dl-shp-card-hdr"><span>Open / Raft Footing Top Profile</span><span class="m-badge">IRC:78 / FDN01</span></div>
            ${renderChoiceCards("footing_profile", [
              { val: "sloped", label: "Sloped Frustum", svg: SVG.ft_sloped },
              { val: "stepped", label: "Stepped Tier", svg: SVG.ft_stepped },
              { val: "flat", label: "Flat Box", svg: SVG.ft_flat },
            ], draft)}
            <div class="dl-shp-ctrl-grid">
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top"><span>Abutment Toe / Heel Balance</span></div>
                <select data-select-key="footing_abut_symmetry">
                  <option value="asymmetric" ${draft.footing_abut_symmetry === "asymmetric" ? "selected" : ""}>Asymmetric Heel (IRC Retaining Rule)</option>
                  <option value="symmetric" ${draft.footing_abut_symmetry === "symmetric" ? "selected" : ""}>Symmetric Centered (50% / 50%)</option>
                </select>
              </div>
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top"><span>Outer Edge Depth Ratio (h_min / h_max)</span><span class="dl-shp-ctrl-val">${draft.footing_edge_ratio.toFixed(2)} × H</span></div>
                <input type="range" min="0.40" max="0.75" step="0.05" value="${draft.footing_edge_ratio}" data-range-key="footing_edge_ratio">
              </div>
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top"><span>Stem Shuttering Collar Bench</span><span class="dl-shp-ctrl-val">${draft.footing_collar_mm} mm</span></div>
                <input type="range" min="150" max="350" step="10" value="${draft.footing_collar_mm}" data-range-key="footing_collar_mm">
              </div>
            </div>
          </div>`;
      }

      if (activeTab === "abutment") {
        return `
          <div class="dl-shp-card">
            <div class="dl-shp-card-hdr"><span>Abutment Cap Underside Separation</span><span class="m-badge">SUB01 / GAD-2</span></div>
            ${renderChoiceCards("abut_cap_profile", [
              { val: "curved", label: "Curved OT Fillet", svg: SVG.ab_curved },
              { val: "chamfered", label: "45° Corbel Haunch", svg: SVG.ab_chamfered },
              { val: "flat", label: "Flat Box Cap", svg: SVG.ab_flat },
            ], draft)}
            <div class="dl-shp-ctrl-grid">
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top">
                  <span>Span-Side Front Overhang</span>
                  <span class="dl-shp-ctrl-val">${Math.round(autoD.front_ovh_m * 1000)} mm ${draft.abut_cap_front_auto && draft.auto_size_rules ? "(Auto)" : ""}</span>
                </div>
                <label class="dl-shp-chk" style="margin-bottom:4px">
                  <input type="checkbox" data-bool-key="abut_cap_front_auto" ${draft.abut_cap_front_auto ? "checked" : ""}> Auto by IRC Rule (150–220 mm)
                </label>
                <input type="range" min="100" max="450" step="25" value="${draft.abut_cap_front_proj_mm}" data-range-key="abut_cap_front_proj_mm" ${draft.abut_cap_front_auto && draft.auto_size_rules ? "disabled" : ""}>
              </div>
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top"><span>Approach Slab Length</span><span class="dl-shp-ctrl-val">${draft.approach_slab_len_m.toFixed(1)} m</span></div>
                <input type="range" min="0" max="6.0" step="0.5" value="${draft.approach_slab_len_m}" data-range-key="approach_slab_len_m">
              </div>
            </div>
            <div class="dl-shp-toggles">
              <label class="dl-shp-chk"><input type="checkbox" data-bool-key="abut_seismic_stoppers" ${draft.abut_seismic_stoppers ? "checked" : ""}> Seismic Stoppers &amp; Buffer Pads</label>
              <label class="dl-shp-chk"><input type="checkbox" data-bool-key="abut_approach_corbel" ${draft.abut_approach_corbel ? "checked" : ""}> 300×300 Approach Corbel Bracket</label>
            </div>
          </div>`;
      }

      if (activeTab === "wings") {
        const isParallel = draft.wing_wall_type === "return_parallel";
        const isNone = draft.wing_wall_type === "none";
        return `
          <div class="dl-shp-card">
            <div class="dl-shp-card-hdr"><span>Wing Wall / Return Wall Layout</span><span class="m-badge">IRC:78 / GAD-1</span></div>
            ${renderChoiceCards("wing_wall_type", [
              { val: "return_parallel", label: "Parallel Return", svg: SVG.ww_return },
              { val: "splayed_30", label: "Splayed 30°", svg: SVG.ww_splay30 },
              { val: "splayed_45", label: "Splayed 45°", svg: SVG.ww_splay45 },
              { val: "straight_90", label: "Straight 90°", svg: SVG.ww_straight },
              { val: "none", label: "None", svg: SVG.ww_none },
            ], draft, "cols-5")}
            ${!isNone ? `
              ${isParallel ? renderChoiceCards("return_wall_bottom", [
                { val: "sloped", label: "Cantilever Sloped (3.5–4.5m)", svg: SVG.rw_sloped },
                { val: "stepped", label: "Cantilever Stepped", svg: SVG.rw_stepped },
                { val: "full_depth", label: "Full-Depth on Heel (GAD-1)", svg: SVG.rw_full },
              ], draft) : ""}
              <div class="dl-shp-ctrl-grid">
                <div class="dl-shp-ctrl">
                  <div class="dl-shp-ctrl-top">
                    <span>Wall Length</span>
                    <span class="dl-shp-ctrl-val">${autoD.rw_len_m.toFixed(2)} m (${draft.wing_len_mode === "auto" && draft.auto_size_rules ? "Auto" : "Manual"})</span>
                  </div>
                  <select data-select-key="wing_len_mode" style="margin-bottom:4px">
                    <option value="auto" ${draft.wing_len_mode === "auto" ? "selected" : ""}>Auto by IRC Rules (${autoD.rule_note})</option>
                    <option value="manual" ${draft.wing_len_mode === "manual" ? "selected" : ""}>Manual Length Override</option>
                  </select>
                  ${draft.wing_len_mode === "manual" || !draft.auto_size_rules ? `<input type="range" min="2.5" max="10.0" step="0.5" value="${draft.wing_len_manual_m}" data-range-key="wing_len_manual_m">` : ""}
                </div>
                <div class="dl-shp-ctrl">
                  <div class="dl-shp-ctrl-top">
                    <span>Wall Section &amp; Thickness</span>
                    <span class="dl-shp-ctrl-val">${Math.round(autoD.rw_t_top_m * 1000)}→${Math.round(autoD.rw_t_bot_m * 1000)} mm</span>
                  </div>
                  <select data-select-key="return_wall_section" style="margin-bottom:4px">
                    <option value="tapered" ${draft.return_wall_section === "tapered" ? "selected" : ""}>Tapered Earth-Face (Auto Batter)</option>
                    <option value="uniform" ${draft.return_wall_section === "uniform" ? "selected" : ""}>Uniform Thickness</option>
                  </select>
                  <input type="range" min="350" max="600" step="25" value="${draft.wing_top_thk_mm}" data-range-key="wing_top_thk_mm">
                </div>
              </div>
              <div class="dl-shp-toggles">
                <label class="dl-shp-chk"><input type="checkbox" data-bool-key="wing_stone_pitching" ${draft.wing_stone_pitching ? "checked" : ""}> 1:1.5 Quarter-Cone Stone Pitching &amp; Toe Wall (GAD-1)</label>
              </div>
            ` : ""}
          </div>`;
      }

      if (activeTab === "pier") {
        return `
          <div class="dl-shp-card">
            <div class="dl-shp-card-hdr"><span>Pier Cap Profile &amp; Wall Cutwaters</span><span class="m-badge">IRC:78</span></div>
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
              <label class="dl-shp-chk"><input type="checkbox" data-bool-key="pier_col_collar" ${draft.pier_col_collar ? "checked" : ""}> Circular Column Base Plinth Collar &amp; Flared Capital</label>
            </div>
          </div>`;
      }

      // super (Bearings & Deck)
      return `
        <div class="dl-shp-card">
          <div class="dl-shp-card-hdr"><span>Bearings, Girders, Deck &amp; Culvert</span><span class="m-badge">IRC:83 / IRC:112</span></div>
          ${renderChoiceCards("bearing_style", [
            { val: "auto", label: "Auto (≥22m POT)", svg: SVG.brg_auto },
            { val: "pot_ptfe", label: "POT-PTFE Drum", svg: SVG.brg_pot },
            { val: "elastomeric", label: "Elastomeric Pad", svg: SVG.brg_elasto },
          ], draft)}
          <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px">
            ${renderChoiceCards("psc_girder_profile", [
              { val: "3zone", label: "3-Zone PSC Loft", svg: SVG.psc_3zone },
              { val: "uniform", label: "Uniform I-Beam", svg: SVG.psc_uni },
            ], draft, "cols-2")}
            ${renderChoiceCards("deck_overhang_profile", [
              { val: "tapered_camber", label: "Camber + Taper", svg: SVG.dk_camber },
              { val: "flat_uniform", label: "Flat Deck", svg: SVG.dk_flat },
            ], draft, "cols-2")}
          </div>
          <div class="dl-shp-toggles">
            <label class="dl-shp-chk"><input type="checkbox" data-bool-key="pedestal_chamfer" ${draft.pedestal_chamfer ? "checked" : ""}> 45° Chamfered Pedestals</label>
            <label class="dl-shp-chk"><input type="checkbox" data-bool-key="end_diaph_jack_pads" ${draft.end_diaph_jack_pads ? "checked" : ""}> End Diaphragm Jack Pads</label>
            <label class="dl-shp-chk"><input type="checkbox" data-bool-key="box_culvert_haunches" ${draft.box_culvert_haunches ? "checked" : ""}> Box 45° Haunches &amp; Wing Walls</label>
          </div>
        </div>`;
    }

    function renderBody() {
      const autoD = getLiveAutoReadout(draft);
      ov.innerHTML = `
        <div class="dl-modal-card" style="width:min(880px,96vw);max-height:92vh">
          <div class="dl-modal-hdr">
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              ${onBackToSettings ? `<button type="button" class="m-btn sm" id="dl-shp-back">← Settings</button>` : ""}
              <strong style="font-size:15.5px">📐 3D Component Shape Settings</strong>
              <span class="m-badge ok" id="dl-shp-preset-badge">${getPresetLabel(draft)}</span>
            </div>
            <button type="button" class="dl-icon-btn" id="dl-shp-close-x">✕</button>
          </div>

          <div class="dl-modal-body" style="display:flex;flex-direction:column;gap:11px">
            <div class="dl-shp-topbar">
              <div class="dl-shp-presets">
                ${Object.keys(PRESETS).map(pid => `
                  <button type="button" class="dl-shp-preset-btn ${draft.preset === pid ? "active" : ""}" data-preset="${pid}">${PRESETS[pid].label}</button>
                `).join("")}
              </div>
              <div style="display:flex;align-items:center;gap:10px">
                <label class="dl-shp-chk" title="Automatically adjust wall lengths, cap overhang & thicknesses per IRC:78 rules">
                  <input type="checkbox" data-bool-key="auto_size_rules" ${draft.auto_size_rules ? "checked" : ""}> ⚡ IRC Auto-Size
                </label>
                <button type="button" class="m-btn sm" id="dl-shp-reset">↺ Reset</button>
              </div>
            </div>

            <div class="dl-shp-livebar ${draft.auto_size_rules ? "" : "manual"}">
              <span>${draft.auto_size_rules ? "⚡ IRC Auto-Dimensions:" : "🔧 Manual Mode:"} Wall L = ${autoD.rw_len_m.toFixed(2)} m (${Math.round(autoD.rw_t_top_m * 1000)}→${Math.round(autoD.rw_t_bot_m * 1000)} mm) · Cap Front +${Math.round(autoD.front_ovh_m * 1000)} mm · Footing Edge ${draft.footing_edge_ratio.toFixed(2)}×H</span>
              <span style="opacity:.85">${autoD.rule_note}</span>
            </div>

            <div class="dl-shp-tabs">
              ${TABS.map(t => `<button type="button" class="dl-shp-tab ${activeTab === t.id ? "active" : ""}" data-tab="${t.id}">${t.label}</button>`).join("")}
            </div>

            <div class="dl-shp-pane">${renderTabContent(autoD)}</div>

            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;padding-top:6px;border-top:1px solid var(--line,#e2e8f0)">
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

      ov.querySelectorAll("[data-tab]").forEach(btn => {
        btn.onclick = () => { activeTab = btn.getAttribute("data-tab"); renderBody(); };
      });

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
          const nxt = Object.assign({}, draft, { [k]: sel.value });
          delete nxt.preset;
          applyLiveDraft(nxt);
        };
      });

      ov.querySelectorAll("[data-range-key]").forEach(rng => {
        rng.onchange = () => {
          const k = rng.getAttribute("data-range-key");
          const nxt = Object.assign({}, draft, { [k]: Number(rng.value) });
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
    computeAutoAbutmentDims,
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

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => { syncFromServer(); });
  } else {
    syncFromServer();
  }
})();
