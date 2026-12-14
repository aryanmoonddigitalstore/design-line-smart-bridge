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
    wing_top_profile: "sloped",
    wing_base_profile: "stepped",
    wing_footing_section: "t_shaped",
    wing_slope_ratio: 1.5,
    return_wall_section: "tapered",
    wing_len_mode: "auto",
    wing_len_manual_m: 4.0,
    wing_top_thk_mm: 450,
    wing_stone_pitching: true,
    pier_cap_profile: "curved",
    pier_wall_cutwater: "semicircular",
    pier_col_collar: true,
    pier_cap_seat_mode: "auto",
    pier_cap_step_threshold_mm: 400,
    pile_edge_overhang_mm: 150,
    pile_spacing_factor: 3.0,
    bearing_style: "auto",
    pedestal_chamfer: true,
    psc_girder_profile: "3zone",
    deck_overhang_profile: "tapered_camber",
    deck_camber_type: "two_way",
    deck_camber_pct: 2.5,
    end_diaph_jack_pads: true,
    box_culvert_haunches: true,
  };

  const PRESETS = {
    nhai_irc_standard: {
      label: "NHAI / IRC Cantilever",
      overrides: Object.assign({}, DEFAULTS),
    },
    katra_sub01_boxu: {
      label: "📐 15-Sheet PSC Sample (SUB01 Raft + Return)",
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
        wing_top_profile: "sloped",
        wing_base_profile: "stepped",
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
    wing_wall_type: ["return_parallel", "splayed_30", "splayed_45", "straight_90", "l_shaped", "none"],
    return_wall_bottom: ["sloped", "stepped", "full_depth"],
    wing_top_profile: ["sloped", "stepped", "level"],
    wing_base_profile: ["stepped", "uniform_abut", "bank_level"],
    wing_footing_section: ["t_shaped", "l_shaped"],
    return_wall_section: ["tapered", "uniform"],
    wing_len_mode: ["auto", "manual"],
    pier_cap_profile: ["curved", "chamfered", "flat"],
    pier_wall_cutwater: ["semicircular", "pointed", "square"],
    pier_cap_seat_mode: ["auto", "stepped_cap", "tall_pedestal"],
    bearing_style: ["auto", "pot_ptfe", "spherical", "elastomeric"],
    psc_girder_profile: ["3zone", "uniform"],
    deck_overhang_profile: ["tapered_camber", "flat_uniform"],
    deck_camber_type: ["two_way", "one_way_left", "one_way_right"],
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
        ["wing_len_manual_m", 2.5, 12.0, 10],
        ["wing_slope_ratio", 1.25, 2.50, 100],
        ["approach_slab_len_m", 0.0, 6.0, 10],
        ["deck_camber_pct", 1.5, 4.0, 10],
        ["pile_spacing_factor", 2.5, 4.0, 10],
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
        ["pier_cap_step_threshold_mm", 150, 800],
        ["pile_edge_overhang_mm", 150, 500],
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

  // K-250 (v6.91.0): IRC:78 / IS:2911 Code-Compliant Pile Spacing, Edge Overhang & Cap Depth Helper
  function resolvePileCodeGeom(dp, soil, ovhMm, sFactor) {
    const d = Math.max(0.4, Number(dp) || 1.2);
    const soilKey = String(soil || "medium").trim().toLowerCase();
    const sMinM = soilKey === "rock" ? +(2.5 * d).toFixed(3) : +(3.0 * d).toFixed(3);
    const sFacUse = (Number.isFinite(Number(sFactor)) && Number(sFactor) > 0) ? Number(sFactor) : 3.0;
    const sCodeM = +Math.max(sMinM, sFacUse * d).toFixed(3);
    const ovhMinM = +Math.max(0.15, ((Number.isFinite(Number(ovhMm)) && Number(ovhMm) > 0) ? Number(ovhMm) : 150) / 1000).toFixed(3);
    const edgeCodeM = +(Math.ceil((0.5 * d + ovhMinM) * 20 - 1e-6) / 20).toFixed(3);
    const tcMinM = +Math.max(1.5, 1.5 * d).toFixed(2);
    return { sMinM, sCodeM, ovhMinM, edgeCodeM, tcMinM };
  }

  // K-249 (v6.91.0): Stepped-Seat Transition Pier Geometry Helper (Auto Stepped Cap vs Tall Pedestal)
  function resolvePierSeatGeom(zSofL, zSofR, brgHL, brgHR, pedHMin, mode, threshMm) {
    const sofL = Number.isFinite(Number(zSofL)) ? Number(zSofL) : (Number.isFinite(Number(zSofR)) ? Number(zSofR) : 100.0);
    const sofR = Number.isFinite(Number(zSofR)) ? Number(zSofR) : sofL;
    const bHL = (Number.isFinite(Number(brgHL)) && Number(brgHL) >= 0) ? Number(brgHL) : 0.14;
    const bHR = (Number.isFinite(Number(brgHR)) && Number(brgHR) >= 0) ? Number(brgHR) : bHL;
    const pMin = (Number.isFinite(Number(pedHMin)) && Number(pedHMin) > 0.05) ? Number(pedHMin) : 0.30;
    const m = String(mode || "auto").trim().toLowerCase();
    const thM = clamp((Number.isFinite(Number(threshMm)) && Number(threshMm) > 0) ? Number(threshMm) : 400, 150, 800) / 1000;

    const z_ped_top_left_m = +(sofL - bHL).toFixed(3);
    const z_ped_top_right_m = +(sofR - bHR).toFixed(3);
    const delta_seat_m = +Math.abs(z_ped_top_right_m - z_ped_top_left_m).toFixed(3);
    const is_transition = delta_seat_m > 0.015;
    const step_side = !is_transition ? "none" : (z_ped_top_left_m > z_ped_top_right_m ? "left" : "right");

    let is_stepped_cap = false;
    if (is_transition) {
      if (m === "stepped_cap") is_stepped_cap = true;
      else if (m === "tall_pedestal") is_stepped_cap = false;
      else is_stepped_cap = delta_seat_m > thM + 1e-6;
    }
    const seat_mode_eff = !is_transition ? "level" : (is_stepped_cap ? "stepped_cap" : "tall_pedestal");

    const z_cap_top_low_m = +(Math.min(z_ped_top_left_m, z_ped_top_right_m) - pMin).toFixed(3);
    const cap_step_m = is_stepped_cap ? delta_seat_m : 0.0;
    const z_cap_top_high_m = +(z_cap_top_low_m + cap_step_m).toFixed(3);
    const z_cap_top_left_m = is_stepped_cap ? (step_side === "left" ? z_cap_top_high_m : z_cap_top_low_m) : z_cap_top_low_m;
    const z_cap_top_right_m = is_stepped_cap ? (step_side === "right" ? z_cap_top_high_m : z_cap_top_low_m) : z_cap_top_low_m;
    const ped_h_left_m = +Math.max(0.05, z_ped_top_left_m - z_cap_top_left_m).toFixed(3);
    const ped_h_right_m = +Math.max(0.05, z_ped_top_right_m - z_cap_top_right_m).toFixed(3);

    return {
      z_ped_top_left_m,
      z_ped_top_right_m,
      delta_seat_m,
      is_transition,
      is_stepped_cap,
      step_side,
      cap_step_m,
      z_cap_top_left_m,
      z_cap_top_right_m,
      z_cap_top_low_m,
      z_cap_top_high_m,
      ped_h_left_m,
      ped_h_right_m,
      seat_mode_eff,
    };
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

    // 4. Rule-based Wing / Return Wall Length (Exact IRC:78 1:S_H slope & approach slab alignment!)
    const slopeRatio = clamp(Number(shp.wing_slope_ratio || 1.5), 1.25, 2.50);
    const apprLenM = Math.round(clamp(shp.approach_slab_len_m, 0, 6) * 100) / 100;
    let rwLenM = 0;
    let ruleNote = "";
    if (wwType === "return_parallel") {
      if (rwBot === "full_depth") {
        // Seated on footing heel & covers approach slab cleanly
        const maxOnHeel = Math.max(apprLenM >= 3.0 ? 3.50 : 2.50, heelAvailM - 0.5 * stemThkM);
        rwLenM = autoOn ? maxOnHeel : clamp(shp.wing_len_manual_m, 2.0, 10.0);
        ruleNote = "Box-U Full-Depth on Heel (GAD-1 / SUB01)";
      } else {
        // Cantilever return wall: covers approach slab cleanly (3.5-4.8m Auto)
        rwLenM = autoOn
          ? clamp(0.55 * hEmb + 1.25, Math.max(3.50, apprLenM), 4.80)
          : clamp(shp.wing_len_manual_m, 2.50, 6.00);
        ruleNote = `Cantilever 1:${slopeRatio.toFixed(2).replace(/\.00$/, ".0")} (IRC:78)`;
      }
    } else if (wwType === "splayed_30" || wwType === "splayed_45" || wwType === "straight_90" || wwType === "l_shaped") {
      // Exact 1:S_H coping slope length: 0.80m top shoulder + (H_drop * slopeRatio); L-shaped = Arm1 (Approach) + Arm2 (90 deg Wing)
      const hDrop = Math.max(1.4, hEmb + 0.25);
      const lAuto = wwType === "l_shaped"
        ? clamp(Math.max(3.50, apprLenM) + Math.min(6.5, hDrop * slopeRatio * 0.65), 4.50, 12.00)
        : clamp(0.80 + hDrop * slopeRatio, 4.00, 12.00);
      rwLenM = autoOn ? lAuto : clamp(shp.wing_len_manual_m, 2.50, 12.00);
      ruleNote = wwType === "l_shaped"
        ? `L-Shaped: Arm1 ${Math.max(3.50, apprLenM).toFixed(1)}m Return + 90° Sloped Wing (1:${slopeRatio.toFixed(1)})`
        : `Smooth 1:${slopeRatio.toFixed(2).replace(/\.00$/, ".0")} Top + IRC:78 Stepped Bottom Fdn`;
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
      approach_slab_len_m: apprLenM,
      wing_slope_ratio: Math.round(slopeRatio * 100) / 100,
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
  let _syncingStage1 = false;

  function _syncStage1FromShapes(patch, prevCfg) {
    if (_syncingStage1 || !patch || typeof patch !== "object") return false;
    let liveP = null;
    try {
      if (typeof P === "object" && P) liveP = P;
      else if (typeof window !== "undefined" && window.P && typeof window.P === "object") liveP = window.P;
    } catch (_) {}
    if (!liveP) return false;

    const CONCRETE_BRGS = ["elastomeric", "pot_ptfe", "spherical"];
    let changed = false;
    _syncingStage1 = true;
    try {
      if (Object.prototype.hasOwnProperty.call(patch, "bearing_style") && patch.bearing_style != null) {
        const bs = String(current.bearing_style || "").toLowerCase();
        if (CONCRETE_BRGS.includes(bs) && liveP.brgType !== bs) {
          liveP.brgType = bs;
          changed = true;
        }
      }
      if (Object.prototype.hasOwnProperty.call(patch, "approach_slab_len_m") && patch.approach_slab_len_m != null) {
        const curLen = Number(current.approach_slab_len_m);
        const prevLen = prevCfg ? Number(prevCfg.approach_slab_len_m) : NaN;
        if (Number.isFinite(curLen)) {
          if (curLen <= 0 && liveP.approachSlab !== false) {
            liveP.approachSlab = false;
            changed = true;
          } else if (curLen > 0 && (prevLen <= 0 || Object.keys(patch).length <= 6) && liveP.approachSlab !== true) {
            liveP.approachSlab = true;
            changed = true;
          }
        }
      }
      if (
        Object.prototype.hasOwnProperty.call(patch, "pier_cap_seat_mode") ||
        Object.prototype.hasOwnProperty.call(patch, "pier_cap_step_threshold_mm") ||
        Object.prototype.hasOwnProperty.call(patch, "pile_edge_overhang_mm") ||
        Object.prototype.hasOwnProperty.call(patch, "pile_spacing_factor")
      ) {
        changed = true;
      }
      if (changed) {
        if (typeof calc === "function") calc();
        if (typeof renderInputs === "function") renderInputs();
        if (typeof renderBody === "function") renderBody();
      }
    } catch (_) {
    } finally {
      _syncingStage1 = false;
    }
    return changed;
  }

  function triggerLiveRefresh() {
    try {
      window.dispatchEvent(new CustomEvent("dl-component-shapes-changed", { detail: Object.assign({}, current) }));
    } catch (_) {}
    try {
      window.dispatchEvent(new CustomEvent("dl:context-changed", { detail: { source: "component-shapes" } }));
    } catch (_) {}
    try {
      if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
        window.DL_3D.refresh();
      }
    } catch (_) {}
    // K-231: Immediately re-render Stage-1 Inline 2D SVG (Cross-Section, Elevation & Foundation Plan) on ANY shape change!
    try {
      const rLive = (typeof res !== "undefined" && res) ? res : null;
      const skEl = document.getElementById("sketch");
      if (skEl && rLive && (typeof tab === "undefined" || tab !== "psc")) {
        if (rLive.long && typeof window.sketchLong === "function") skEl.innerHTML = window.sketchLong(rLive);
        else if (rLive.P && rLive.P.type === "boxb" && typeof window.sketchBox === "function") skEl.innerHTML = window.sketchBox(rLive);
        else if (typeof window.sketch === "function") skEl.innerHTML = window.sketch(rLive);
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
    const wMap = { return_parallel: "Parallel Return", splayed_30: "Splayed 30° Wing", splayed_45: "Splayed 45° Wing", straight_90: "Straight 90° Wing", l_shaped: "L-Shaped Wing", none: "No Wing" };
    const bLbl = s.bearing_style === "auto" ? "Auto (Input)" : s.bearing_style === "pot_ptfe" ? "POT-PTFE" : s.bearing_style === "spherical" ? "Spherical" : "Elastomeric";
    const cLbl = s.deck_camber_type === "one_way_left" ? `1-Way Left (${Number(s.deck_camber_pct || 2.5).toFixed(1)}%)` : s.deck_camber_type === "one_way_right" ? `1-Way Right (${Number(s.deck_camber_pct || 2.5).toFixed(1)}%)` : `2-Way Crown (${Number(s.deck_camber_pct || 2.5).toFixed(1)}%)`;
    return [fLbl, aLbl, wMap[s.wing_wall_type] || "Return Wall", bLbl, cLbl, s.auto_size_rules ? "IRC Auto-Size" : "Custom Size"];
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

    wb_stepped: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="50" y="6" width="7" height="27" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="8,19 42,7 50,7 50,30 37,30 37,26 23,26 23,22 8,22" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><path d="M7,22 H23 V26 H37 V30 H52 V33 H35 V29 H21 V25 H7 Z" fill="#93c5fd" stroke="#1e40af" stroke-width="1.1" stroke-linejoin="round"/></svg>`,
    wb_uniform: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="50" y="6" width="7" height="27" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="8,19 42,7 50,7 50,29 8,29" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><rect x="6" y="29" width="48" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.1"/></svg>`,
    wb_bank: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="50" y="6" width="7" height="27" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="8,19 42,7 48,7 48,22 8,22" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><rect x="6" y="22" width="43" height="3.5" fill="#93c5fd" stroke="#1e40af" stroke-width="1.1"/></svg>`,

    wt_sloped: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="48" y="6" width="8" height="26" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="10,22 40,8 48,8 48,28 10,28" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><rect x="8" y="28" width="44" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.1"/></svg>`,
    wt_stepped: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="48" y="6" width="8" height="26" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="10,22 20,22 20,18 30,18 30,13 39,13 39,8 48,8 48,28 10,28" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><rect x="8" y="28" width="44" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.1"/></svg>`,
    wt_level: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="48" y="6" width="8" height="26" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="10" y="8" width="38" height="20" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5"/><rect x="8" y="28" width="44" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.1"/></svg>`,

    ww_return: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><rect x="34" y="10" width="24" height="3.2" fill="#1e40af"/><rect x="34" y="22.8" width="24" height="3.2" fill="#1e40af"/></svg>`,
    ww_splay30: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="34,10 58,3 59.5,5.8 34,13.2" fill="#1e40af"/><polygon points="34,26 58,33 59.5,30.2 34,22.8" fill="#1e40af"/></svg>`,
    ww_splay45: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="26" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="34,10 52,1 54.5,3.5 34,13.5" fill="#1e40af"/><polygon points="34,26 52,35 54.5,32.5 34,22.5" fill="#1e40af"/></svg>`,
    ww_straight: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="28" y="10" width="8" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><rect x="30" y="2" width="4" height="8" fill="#1e40af"/><rect x="30" y="26" width="4" height="8" fill="#1e40af"/></svg>`,
    ww_lshaped: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="22" y="11" width="8" height="14" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><path d="M30,11 H47 V3 H50.5 V14.2 H30 Z" fill="#1e40af"/><path d="M30,25 H47 V33 H50.5 V21.8 H30 Z" fill="#1e40af"/></svg>`,
    ww_none: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="28" y="10" width="12" height="16" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4" stroke-dasharray="2,2"/></svg>`,

    brg_auto: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="14" y="8" width="40" height="3.5" fill="#1e40af"/><ellipse cx="34" cy="17" rx="13" ry="5" fill="#93c5fd" stroke="#1e40af" stroke-width="1.5"/><rect x="14" y="21" width="40" height="3.5" fill="#1e40af"/><polygon points="12,25 56,25 59,32 9,32" fill="#dbeafe" stroke="#1e40af" stroke-width="1.4"/></svg>`,
    brg_pot: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="15" y="7" width="38" height="3.5" fill="#0f766e"/><rect x="21" y="11" width="26" height="10" rx="4" fill="#99f6e4" stroke="#0f766e" stroke-width="1.6"/><rect x="15" y="21" width="38" height="3.5" fill="#0f766e"/><rect x="11" y="25" width="46" height="7" fill="#dbeafe" stroke="#1e40af" stroke-width="1.4"/></svg>`,
    brg_spherical: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="12" y="6" width="44" height="4" fill="#92400e"/><path d="M18,21 Q34,8 50,21 Z" fill="#fbbf24" stroke="#92400e" stroke-width="1.6"/><rect x="12" y="21" width="44" height="4" fill="#92400e"/><rect x="9" y="26" width="50" height="6.5" fill="#dbeafe" stroke="#1e40af" stroke-width="1.4"/></svg>`,
    brg_elasto: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="16" y="10" width="36" height="12" fill="#334155" stroke="#0f172a" stroke-width="1.4"/><line x1="16" y1="14" x2="52" y2="14" stroke="#94a3b8" stroke-width="1"/><line x1="16" y1="18" x2="52" y2="18" stroke="#94a3b8" stroke-width="1"/><rect x="11" y="23" width="46" height="8" fill="#dbeafe" stroke="#1e40af" stroke-width="1.4"/></svg>`,

    psc_3zone: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="6" y="7" width="12" height="22" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/><polygon points="18,7 26,11 26,25 18,29" fill="#bfdbfe" stroke="#1e40af" stroke-width="1.3"/><rect x="26" y="12" width="16" height="12" fill="#dbeafe" stroke="#1e40af" stroke-width="1.3"/><rect x="26" y="7" width="16" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="26" y="25" width="16" height="4" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><polygon points="42,11 50,7 50,29 42,25" fill="#bfdbfe" stroke="#1e40af" stroke-width="1.3"/><rect x="50" y="7" width="12" height="22" fill="#93c5fd" stroke="#1e40af" stroke-width="1.4"/></svg>`,
    psc_uni: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="6" y="7" width="56" height="4.5" fill="#93c5fd" stroke="#1e40af" stroke-width="1.3"/><rect x="6" y="11.5" width="56" height="13" fill="#dbeafe" stroke="#1e40af" stroke-width="1.3"/><rect x="6" y="24.5" width="56" height="4.5" fill="#93c5fd" stroke="#1e40af" stroke-width="1.3"/></svg>`,

    dk_camber: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="5,13 34,8 63,13 63,18 49,22 19,22 5,18" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><rect x="19" y="22" width="5" height="9" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="44" y="22" width="5" height="9" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/></svg>`,
    dk_flat: `<svg viewBox="0 0 68 36" width="68" height="36"><rect x="5" y="11" width="58" height="8" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5"/><rect x="19" y="19" width="5" height="11" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="44" y="19" width="5" height="11" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/></svg>`,
    dk_two_way: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="5,14 34,8 63,14 63,20 34,14 5,20" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><line x1="34" y1="3" x2="34" y2="33" stroke="#94a3b8" stroke-dasharray="2,2" stroke-width="1"/><path d="M29,7 L14,10 M39,7 L54,10" stroke="#dc2626" stroke-width="1.4" stroke-linecap="round"/><rect x="16" y="20" width="5" height="10" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="47" y="20" width="5" height="10" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/></svg>`,
    dk_one_left: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="5,17 63,8 63,14 5,23" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><path d="M54,6 L14,12" stroke="#dc2626" stroke-width="1.6" stroke-linecap="round"/><polygon points="10,13 16,10 16,14" fill="#dc2626"/><rect x="16" y="21" width="5" height="9" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="47" y="16" width="5" height="14" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><line x1="6" y1="31" x2="62" y2="31" stroke="#0f766e" stroke-width="1.4"/></svg>`,
    dk_one_right: `<svg viewBox="0 0 68 36" width="68" height="36"><polygon points="5,8 63,17 63,23 5,14" fill="#dbeafe" stroke="#1e40af" stroke-width="1.5" stroke-linejoin="round"/><path d="M14,6 L54,12" stroke="#dc2626" stroke-width="1.6" stroke-linecap="round"/><polygon points="58,13 52,10 52,14" fill="#dc2626"/><rect x="16" y="16" width="5" height="14" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><rect x="47" y="21" width="5" height="9" fill="#93c5fd" stroke="#1e40af" stroke-width="1.2"/><line x1="6" y1="31" x2="62" y2="31" stroke="#0f766e" stroke-width="1.4"/></svg>`,
  };

  function injectStylesOnce() {
    if (document.getElementById("dl-shape-settings-css")) return;
    const st = document.createElement("style");
    st.id = "dl-shape-settings-css";
    st.textContent = `
      .dl-shp-topbar{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding-bottom:8px;border-bottom:1px solid var(--border,var(--line,#e2e8f0))}
      .dl-shp-presets{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
      .dl-shp-preset-btn{height:var(--dl-ctl-h-sm,28px);padding:0 11px;border-radius:7px;border:1px solid var(--border,var(--line,#cbd5e1));background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a));font-size:var(--dl-fs-label,12px);font-weight:700;cursor:pointer;transition:all .14s}
      .dl-shp-preset-btn:hover{border-color:var(--green,#0a6b48);color:var(--green,#0a6b48)}
      .dl-shp-preset-btn.active{background:var(--green,#0a6b48);border-color:var(--green,#0a6b48);color:var(--green-ink,#ffffff)}
      .dl-shp-tabs{display:flex;gap:6px;flex-wrap:wrap;background:var(--bg,var(--paper,#f1f5f9));padding:5px;border-radius:9px;border:1px solid var(--border,var(--line,#e2e8f0))}
      .dl-shp-tab{flex:1;min-width:115px;height:var(--dl-ctl-h-sm,28px);padding:0 10px;border:none;border-radius:7px;background:transparent;color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-label,12px);font-weight:700;cursor:pointer;transition:all .14s;text-align:center}
      .dl-shp-tab:hover{color:var(--text,var(--ink,#0f172a));background:var(--card,var(--panel,#ffffff))}
      .dl-shp-tab.active{background:var(--card,var(--panel,#ffffff));color:var(--green,#0a6b48);box-shadow:0 1px 3px rgba(15,23,42,.12)}
      .dl-shp-livebar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;padding:8px 10px;border-radius:8px;background:var(--greenSoft,#f0fdf4);border:1px solid var(--green,#bbf7d0);font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#0f172a));font-weight:700}
      .dl-shp-livebar.manual{background:var(--amberSoft,#fffbeb);border-color:var(--amber,#fde68a);color:var(--text,var(--ink,#0f172a))}
      .dl-shp-livebar .dl-kpi-strip{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
      .dl-shp-livebar .dl-kpi-chip{display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:999px;background:var(--card,var(--panel,#ffffff));border:1px solid var(--border,var(--line,#e2e8f0));font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));white-space:nowrap}
      .dl-shp-livebar .dl-kpi-chip small{font-size:var(--dl-fs-micro,11px);color:var(--muted,var(--ink2,#475569));font-weight:600}
      .dl-shp-pane{display:flex;flex-direction:column;gap:12px;min-height:270px}
      .dl-shp-card{border:1px solid var(--border,var(--line,#e2e8f0));border-radius:10px;padding:12px 14px;background:var(--card,var(--panel,#ffffff));display:flex;flex-direction:column;gap:10px}
      .dl-shp-card-hdr{display:flex;justify-content:space-between;align-items:center;font-size:var(--dl-fs-subhead,14px);font-weight:800;color:var(--text,var(--ink,#0f172a))}
      .dl-shp-choices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
      .dl-shp-choices.cols-2,.dl-cs-grid.cols-2{grid-template-columns:repeat(2,minmax(0,1fr))}
      .dl-shp-choices.cols-4,.dl-cs-grid.cols-4{grid-template-columns:repeat(4,minmax(0,1fr))}
      .dl-shp-choices.cols-5,.dl-cs-grid.cols-5{grid-template-columns:repeat(3,minmax(0,1fr))}
      @media(max-width:740px){.dl-shp-choices.cols-4,.dl-cs-grid.cols-4,.dl-shp-choices.cols-5,.dl-cs-grid.cols-5{grid-template-columns:repeat(2,minmax(0,1fr))}}
      .dl-shp-opt{border:1.5px solid var(--border,var(--line,#cbd5e1));border-radius:8px;padding:8px 6px;background:var(--bg,var(--paper,#f8fafc));cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:5px;text-align:center;transition:all .14s}
      .dl-shp-opt:hover{border-color:var(--green,#0a6b48);background:var(--greenSoft,#eff6ff)}
      .dl-shp-opt.active{border-color:var(--green,#0a6b48);background:var(--greenSoft,#dbeafe);box-shadow:0 0 0 1px var(--green,#0a6b48) inset}
      .dl-shp-opt span{font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));line-height:1.25}
      .dl-shp-ctrl-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
      @media(max-width:680px){.dl-shp-ctrl-grid{grid-template-columns:1fr}}
      .dl-shp-ctrl{display:flex;flex-direction:column;gap:4px;font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--muted,var(--ink2,#475569));background:var(--bg,var(--paper,#f8fafc));padding:8px 10px;border-radius:8px;border:1px solid var(--border,var(--line,#e2e8f0))}
      .dl-shp-ctrl-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
      .dl-shp-ctrl-val{color:var(--green,#0a6b48);font-weight:800}
      .dl-shp-ctrl select,.dl-shp-ctrl input[type="range"]{width:100%;cursor:pointer}
      .dl-shp-ctrl select{height:var(--dl-ctl-h,34px);min-height:0;padding:0 8px;border:1px solid var(--border,var(--line,#cbd5e1));border-radius:6px;background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a));font-size:var(--dl-fs-body,13px);font-weight:600}
      .dl-shp-toggles{display:flex;gap:16px;flex-wrap:wrap}
      .dl-shp-chk{display:inline-flex;align-items:center;gap:6px;font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));cursor:pointer}
      .dl-shp-chk input{accent-color:var(--green,#0a6b48);width:15px;height:15px;cursor:pointer}
    `;
    document.head.appendChild(st);
  }

  function renderChoiceCards(key, options, draft, colsClass) {
    return `<div class="dl-shp-choices dl-cs-grid ${colsClass || ""}" data-shape-key="${key}">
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

  function _extractBridgeCtxFromLive(geoOpt) {
    const geo = geoOpt || (window.DL_3D && window.DL_3D.getState && window.DL_3D.getState().canonicalGeo) || null;
    if (geo) {
      const p0 = geo.piers && geo.piers[0];
      const a0 = geo.abutments && geo.abutments[0];
      let soilKey = (geo.soil && String(geo.soil).toLowerCase()) || "medium";
      try {
        const pLive = (typeof P === "object" && P) ? P : ((typeof window !== "undefined" && window.P) || {});
        if (!geo.soil && pLive && pLive.soil) soilKey = String(pLive.soil).toLowerCase();
      } catch (_) {}
      return {
        bridge_type: geo.bridge_type || "tbeam",
        num_spans: geo.num_spans || 2,
        deck_w_m: (geo.deck && geo.deck.overall_width_m) || 8.5,
        soil: soilKey,
        piers: Array.isArray(geo.piers) ? geo.piers : [],
        pier_type: p0 ? p0.pier_type : "multi",
        pier_fnd: p0 && p0.foundation ? p0.foundation.kind : "open",
        pier_fnd_w_m: p0 && p0.foundation ? p0.foundation.cap_w_long_m : 4.2,
        pier_fnd_l_m: p0 && p0.foundation ? p0.foundation.cap_l_trans_m : 8.5,
        pier_fnd_h_m: p0 && p0.foundation ? Math.max(0.5, p0.foundation.cap_top_rl_m - p0.foundation.cap_bot_rl_m) : 1.4,
        pier_col_dia_m: p0 ? p0.col_dia_m : 1.2,
        pier_shaft_h_m: p0 && p0.foundation ? Math.max(1.5, p0.z_cap_bot_m - p0.foundation.cap_top_rl_m) : 5.0,
        pier_cap_w_m: p0 ? p0.cap_w_long_m : 2.1,
        pier_cap_l_m: p0 ? p0.cap_l_trans_m : 8.0,
        pier_cap_h_m: p0 ? p0.cap_h_m : 1.2,
        abut_type: a0 ? a0.abutment_type : "wall",
        abut_fnd: a0 && a0.foundation ? a0.foundation.kind : "open",
        abut_fnd_w_m: a0 && a0.foundation ? a0.foundation.cap_w_long_m : 4.8,
        abut_fnd_l_m: a0 && a0.foundation ? a0.foundation.cap_l_trans_m : 8.5,
        abut_fnd_h_m: a0 && a0.foundation ? Math.max(0.5, a0.foundation.cap_top_rl_m - a0.foundation.cap_bot_rl_m) : 1.3,
        abut_stem_t_m: a0 ? a0.stem_thk_m : 1.05,
        abut_cap_w_m: a0 ? (a0.cap_front_proj_m + a0.cap_back_proj_m) : 2.0,
        abut_cap_h_m: a0 ? Math.max(0.5, a0.z_cap_top_m - a0.z_cap_bot_m) : 1.0,
        frl_m: a0 ? a0.frl_m : 109.5,
        gl_m: a0 ? a0.gl_m : 105.0,
        abut_fnd_top_rl_m: a0 && a0.foundation ? a0.foundation.cap_top_rl_m : 103.5,
        h_emb_m: a0 ? Math.max(1.5, a0.frl_m - a0.gl_m) : 4.5,
      };
    }
    let r = {};
    try { r = (typeof res === "object" && res) ? res : ((typeof window.res !== "undefined" && window.res) ? window.res : {}); } catch (_) { r = {}; }
    let P0 = r.P;
    if (!P0) { try { P0 = (typeof P === "object" && P) ? P : (typeof window.P !== "undefined" ? window.P : {}); } catch (_) { P0 = {}; } }
    return {
      bridge_type: String(P0.type || "tbeam").toLowerCase(),
      num_spans: Number(P0.spans || 2),
      deck_w_m: 8.5,
      soil: String(P0.soil || "medium").toLowerCase(),
      piers: [],
      pier_type: String(P0.pier || "multi").toLowerCase(),
      pier_fnd: String(P0.foundPier || P0.found || "open").toLowerCase(),
      abut_type: String(P0.abutType || "wall").toLowerCase(),
      abut_fnd: String(P0.foundAbut || P0.found || "open").toLowerCase(),
      h_emb_m: Math.max(1.5, Number(P0.H || 6) * 0.6),
    };
  }

  function validateCombinations(geoOpt, rawShapes) {
    const shp = normalize(rawShapes || current);
    const ctx = _extractBridgeCtxFromLive(geoOpt);
    const warns = [];
    if (ctx.bridge_type === "boxb") {
      warns.push({
        level: "info",
        code: "BOXB_RIGID_FRAME",
        title: "Box Culvert uses Monolithic Rigid Frame + 30° Flared Wing Walls",
        detail: "Pier/Abutment cap overrides do not apply to closed RCC box culverts; 45° internal haunches & 30° wing walls are active.",
        fix_patch: null,
      });
      return warns;
    }
    if (ctx.num_spans > 1 && ctx.pier_type === "wall") {
      const ovhEach = 0.5 * ((ctx.pier_cap_w_m || 2.1) - (ctx.pier_col_dia_m || 1.2));
      if (shp.pier_cap_profile === "curved" && ovhEach < 0.25) {
        warns.push({
          level: "warning",
          code: "WALL_PIER_TIGHT_OVERHANG",
          title: "Solid Wall Pier + Curved OT Cap has very small longitudinal overhang",
          detail: `Wall thickness (${(ctx.pier_col_dia_m || 1.2).toFixed(2)} m) is close to cap width (${(ctx.pier_cap_w_m || 2.1).toFixed(2)} m). Use 45° Chamfered or Flat Wall Pier Cap.`,
          fix_patch: { pier_cap_profile: "chamfered" },
        });
      } else if (shp.pier_cap_profile === "curved") {
        warns.push({
          level: "info",
          code: "WALL_PIER_LONG_CORBEL",
          title: "Solid Wall Pier Cap uses Longitudinal OT Corbel (0 mm flush on full wall)",
          detail: "Transverse cantilever taper is automatically bypassed on solid wall piers so the cap seats flush across the entire wall + cutwater.",
          fix_patch: null,
        });
      }
    }
    if (ctx.abut_type === "spill" && shp.wing_wall_type === "return_parallel" && shp.return_wall_bottom === "full_depth") {
      warns.push({
        level: "warning",
        code: "SPILL_ABUT_BOXU_MISMATCH",
        title: "Spill-Through Abutment should not use Box-U Full-Depth Solid Return Wall",
        detail: "Open spill-through abutments allow earth spill between columns. Switch to Cantilever Sloped Return Wall (3.5–4.5 m).",
        fix_patch: { return_wall_bottom: "sloped" },
      });
    }
    if (ctx.abut_type === "spill" && (shp.wing_wall_type === "splayed_30" || shp.wing_wall_type === "splayed_45" || shp.wing_wall_type === "straight_90")) {
      warns.push({
        level: "warning",
        code: "SPILL_ABUT_SPLAYED_WING",
        title: "Spill-Through Abutment combined with Full-Height Splayed Wing Wall",
        detail: "Spill-through abutments normally use short cantilevered return walls rather than full-height retaining splayed wing walls.",
        fix_patch: { wing_wall_type: "return_parallel", return_wall_bottom: "sloped" },
      });
    }
    if ((ctx.abut_fnd === "pile" || ctx.abut_fnd === "well") && shp.wing_wall_type === "return_parallel" && shp.return_wall_bottom === "full_depth") {
      warns.push({
        level: "warning",
        code: "PILE_ABUT_BOXU_MISMATCH",
        title: "Pile/Well Abutment combined with Box-U Full-Depth Return Wall",
        detail: "Full-depth Box-U return walls require an extended Open/Raft footing heel. On Pile/Well abutments use Cantilever Sloped Return Wall or Splayed 30° Wing Wall on ground strip footing.",
        fix_patch: { return_wall_bottom: "sloped" },
      });
    }
    if ((ctx.pier_fnd === "pile" || ctx.pier_fnd === "well") && (ctx.abut_fnd === "pile" || ctx.abut_fnd === "well") && shp.footing_profile === "sloped") {
      warns.push({
        level: "info",
        code: "PILE_WELL_UNIFORM_CAP",
        title: "Pile / Well Caps use Uniform Structural Depth (75 mm chamfer)",
        detail: "Sloped frustum top applies only to Open/Raft Footings. Pile & Well Caps keep uniform thickness for punching shear per IRC:78.",
        fix_patch: null,
      });
    }
    if (shp.wing_wall_type === "return_parallel" && shp.return_wall_bottom !== "full_depth" && (!shp.auto_size_rules || shp.wing_len_mode === "manual") && Number(shp.wing_len_manual_m) > 5.5) {
      warns.push({
        level: "warning",
        code: "CANTILEVER_RW_OVERLENGTH",
        title: `Cantilever Return Wall (${Number(shp.wing_len_manual_m).toFixed(1)} m) exceeds IRC 5.5 m limit`,
        detail: "Enable Auto IRC Rule (3.5–4.5 m) or switch to Box-U Full-Depth / Splayed Wing Wall.",
        fix_patch: { auto_size_rules: true, wing_len_mode: "auto" },
      });
    }
    if (ctx.abut_fnd === "open" && (shp.wing_wall_type === "splayed_30" || shp.wing_wall_type === "splayed_45" || shp.wing_wall_type === "straight_90" || shp.wing_wall_type === "l_shaped") && shp.wing_base_profile === "bank_level") {
      warns.push({
        level: "warning",
        code: "OPEN_ABUT_SHALLOW_WING_FDN",
        title: "Shallow Bank Wing Footing next to Deeper Open Abutment Footing",
        detail: "Per IRC:78, wing wall footing next to an Open Footing abutment should start flush at Abutment Founding RL and step up safely (≤ 1V:2H).",
        fix_patch: { wing_base_profile: "stepped" },
      });
    }
    if ((shp.wing_wall_type === "splayed_30" || shp.wing_wall_type === "splayed_45" || shp.wing_wall_type === "straight_90") && (!shp.auto_size_rules || shp.wing_len_mode === "manual") && Number(shp.wing_len_manual_m) < Math.max(3.0, 1.15 * (ctx.h_emb_m || 4.5))) {
      warns.push({
        level: "warning",
        code: "SPLAYED_WING_TOO_SHORT",
        title: `Splayed Wing Wall (${Number(shp.wing_len_manual_m).toFixed(1)} m) too short for ${(ctx.h_emb_m || 4.5).toFixed(1)} m embankment`,
        detail: `Minimum length for 1:1.5 embankment slope is ~${Math.max(3.5, 1.35 * (ctx.h_emb_m || 4.5)).toFixed(1)} m.`,
        fix_patch: { auto_size_rules: true, wing_len_mode: "auto" },
      });
    }
    // K-249: Warn when Tall Pedestal mode is forced on a transition pier with > 450 mm bearing-seat step
    let maxDeltaSeatM = 0;
    if (Array.isArray(ctx.piers) && ctx.piers.length) {
      ctx.piers.forEach(pr => {
        if (!pr) return;
        const dS = Number.isFinite(Number(pr.delta_seat_m))
          ? Math.abs(Number(pr.delta_seat_m))
          : (pr.z_soffit_left_m != null && pr.z_soffit_right_m != null
            ? Math.abs(Number(pr.z_soffit_right_m) - Number(pr.z_soffit_left_m))
            : (pr.soffit_left_m != null && pr.soffit_right_m != null
              ? Math.abs(Number(pr.soffit_right_m) - Number(pr.soffit_left_m))
              : Number(pr.cap_step_m || 0)));
        if (dS > maxDeltaSeatM) maxDeltaSeatM = dS;
      });
    } else {
      try {
        const rLive = (typeof res === "object" && res) ? res : ((typeof window !== "undefined" && window.res) || null);
        const sls = rLive && rLive.siteCtx && Array.isArray(rLive.siteCtx.supportLevels) ? rLive.siteCtx.supportLevels : [];
        sls.slice(1, -1).forEach(sl => {
          const dS = sl && Number.isFinite(Number(sl.delta_seat_m))
            ? Number(sl.delta_seat_m)
            : (sl && sl.soffit_left_m != null && sl.soffit_right_m != null ? Math.abs(Number(sl.soffit_right_m) - Number(sl.soffit_left_m)) : 0);
          if (dS > maxDeltaSeatM) maxDeltaSeatM = dS;
        });
      } catch (_) {}
    }
    if (maxDeltaSeatM > 0.45 && shp.pier_cap_seat_mode === "tall_pedestal") {
      warns.push({
        level: "warning",
        code: "TALL_PEDESTAL_TRANSITION_PIER",
        title: `Tall Pedestal (${maxDeltaSeatM.toFixed(2)} m step) exceeds 450 mm IRC:78 transition pier limit`,
        detail: "Tall pedestals (> 450 mm) attract high seismic shear & tension at the bearing seat. Switch to Auto Stepped Pier Cap for monolithic concrete benching.",
        fix_patch: { pier_cap_seat_mode: "auto" },
      });
    }
    // K-250: Info/Warning if 2.5D pile spacing selected on non-rock strata
    if ((ctx.pier_fnd === "pile" || ctx.abut_fnd === "pile") && Number(shp.pile_spacing_factor || 3.0) < 3.0 && ctx.soil !== "rock") {
      warns.push({
        level: "warning",
        code: "PILE_SPACING_25D_NON_ROCK",
        title: "2.5D Pile Spacing is allowed only for end-bearing rock piles (IRC:78 Cl. 709.3.3)",
        detail: `Current stratum is '${ctx.soil || "medium"}'. Standard friction/soil piles require ≥ 3.0D c/c spacing (enforced automatically by solver).`,
        fix_patch: { pile_spacing_factor: 3.0 },
      });
    }
    return warns;
  }

  function computeShapeQuantities(geoOpt, rawShapes) {
    const shp = normalize(rawShapes || current);
    const ctx = _extractBridgeCtxFromLive(geoOpt);
    const nSpans = Math.max(1, ctx.num_spans || 2);
    const nPiers = ctx.bridge_type === "boxb" ? 0 : Math.max(0, nSpans - 1);
    const nAbuts = ctx.bridge_type === "boxb" ? 0 : 2;
    const deckW = Math.max(4.5, ctx.deck_w_m || 8.5);
    const edgeR = shp.footing_edge_ratio || 0.50;
    const collarM = (shp.footing_collar_mm || 220) / 1000;

    function frustumVol(bW, bL, tW, tL, hTot, prof) {
      const aBot = Math.max(0.1, bW * bL);
      const vFlat = aBot * hTot;
      if (prof === "flat") return [vFlat, vFlat];
      const hEdge = Math.max(0.35, Math.min(hTot, hTot * edgeR));
      const hSlp = Math.max(0, hTot - hEdge);
      const aTop = Math.max(0.1, Math.min(bW, tW) * Math.min(bL, tL));
      if (prof === "stepped") return [aBot * hEdge + aTop * hSlp, vFlat];
      return [aBot * hEdge + (hSlp / 3) * (aBot + aTop + Math.sqrt(aBot * aTop)), vFlat];
    }

    let pFndV = 0, pFndFlatV = 0, pCapV = 0, pCapFlatV = 0, pCutV = 0, pStepBenchV = 0;
    if (nPiers > 0) {
      const pFW = ctx.pier_fnd_w_m || 4.2, pFL = ctx.pier_fnd_l_m || deckW, pFH = ctx.pier_fnd_h_m || 1.4;
      const pD = ctx.pier_col_dia_m || 1.2, pSH = ctx.pier_shaft_h_m || 5.0;
      const pCW = ctx.pier_cap_w_m || 2.1, pCL = ctx.pier_cap_l_m || (deckW - 0.4), pCH = ctx.pier_cap_h_m || 1.2;
      if (ctx.pier_fnd === "open") {
        const topL = Math.min(pFL - 0.3, (ctx.pier_type === "wall" ? pCL * 0.80 : pCL * 0.60) + 2 * collarM);
        const [v1, vf1] = frustumVol(pFW, pFL, pD + 2 * collarM, topL, pFH, shp.footing_profile);
        pFndV = nPiers * v1; pFndFlatV = nPiers * vf1;
      } else {
        pFndFlatV = nPiers * pFW * pFL * pFH;
        pFndV = pFndFlatV * (shp.footing_profile !== "flat" ? 0.985 : 1.0);
      }
      const capFlat1 = pCW * pCL * pCH;
      let capFac = 1.0;
      if (shp.pier_cap_profile !== "flat") {
        if (ctx.pier_type === "wall") {
          const ovhF = Math.max(0, (pCW - pD) / Math.max(0.5, pCW));
          capFac = 1.0 - ovhF * (shp.pier_cap_profile === "curved" ? 0.32 : 0.28);
        } else {
          const cantF = (ctx.pier_type === "hammer" || ctx.pier_type === "circ") ? 0.48 : 0.28;
          capFac = 1.0 - cantF * (shp.pier_cap_profile === "curved" ? 0.34 : 0.28);
        }
      }
      // K-249: Sum stepped-cap bench concrete volume across all geo.piers (or supportLevels fallback)
      if (Array.isArray(ctx.piers) && ctx.piers.length) {
        ctx.piers.forEach(pr => {
          if (!pr || pr.pier_type === "pylon") return;
          let stepM = Number(pr.cap_step_m || 0);
          if (!(stepM > 0.01) && pr.z_soffit_left_m != null && pr.z_soffit_right_m != null) {
            const sg = resolvePierSeatGeom(pr.z_soffit_left_m, pr.z_soffit_right_m, 0.14, 0.14, 0.35, shp.pier_cap_seat_mode, shp.pier_cap_step_threshold_mm);
            stepM = sg.is_stepped_cap ? sg.cap_step_m : 0;
          } else if (shp.pier_cap_seat_mode === "tall_pedestal") {
            stepM = 0;
          }
          if (stepM > 0.01) {
            pStepBenchV += 0.5 * (pr.cap_w_long_m || pCW) * (pr.cap_l_trans_m || pCL) * stepM;
          }
        });
      }
      pCapV = nPiers * capFlat1 * capFac + pStepBenchV;
      pCapFlatV = nPiers * capFlat1 + pStepBenchV;
      if (ctx.pier_type === "wall" || ctx.pier_type === "hammer") {
        const rW = 0.5 * pD;
        if (shp.pier_wall_cutwater === "pointed") pCutV = nPiers * (pD * 1.45 * rW) * pSH;
        else if (shp.pier_wall_cutwater === "semicircular") pCutV = nPiers * (Math.PI * rW * rW) * pSH;
        else pCutV = nPiers * (pD * pD) * pSH;
      }
    }

    let aFndV = 0, aFndFlatV = 0, aCapV = 0, aCapFlatV = 0, wingWallV = 0, wingFndV = 0, wingPccV = 0, rwLenEff = 0;
    if (nAbuts > 0) {
      const aFW = ctx.abut_fnd_w_m || 4.8, aFL = ctx.abut_fnd_l_m || deckW, aFH = ctx.abut_fnd_h_m || 1.3;
      const aST = ctx.abut_stem_t_m || 1.05, aCW = ctx.abut_cap_w_m || 2.0, aCH = ctx.abut_cap_h_m || 1.0;
      if (ctx.abut_fnd === "open") {
        const [v1, vf1] = frustumVol(aFW, aFL, aST + 2 * collarM, aFL - 0.4, aFH, shp.footing_profile);
        aFndV = nAbuts * v1; aFndFlatV = nAbuts * vf1;
      } else {
        aFndFlatV = nAbuts * aFW * aFL * aFH;
        aFndV = aFndFlatV * (shp.footing_profile !== "flat" ? 0.985 : 1.0);
      }
      const abD = computeAutoAbutmentDims({
        frl_m: ctx.frl_m || 109.5, gl_m: ctx.gl_m || 105.0, fnd_top_rl_m: ctx.abut_fnd_top_rl_m || 103.5,
        stem_thk_m: aST, fnd_w_long_m: aFW, fnd_u_offset_m: shp.footing_abut_symmetry === "asymmetric" ? 0.8 : 0.0, sgn_back: -1,
      }, shp);
      rwLenEff = abD.rw_len_m;
      const tAvg = 0.5 * (abD.rw_t_top_m + abD.rw_t_bot_m);
      const hAb = abD.h_abut_m, hEmb = abD.h_emb_m;
      const acFlat1 = aCW * deckW * aCH;
      const acFac = shp.abut_cap_profile === "flat" ? 1.0 : (shp.abut_cap_profile === "curved" ? 0.80 : 0.84);
      aCapV = nAbuts * acFlat1 * acFac;
      aCapFlatV = nAbuts * acFlat1;

      const wwT = shp.wing_wall_type;
      let pitchAreaM2 = 0, toeWallM3 = 0, apronM3 = 0;
      if (wwT === "return_parallel" && rwLenEff > 0.1) {
        if (shp.return_wall_bottom === "full_depth") {
          wingWallV = 4 * rwLenEff * (hAb + 0.90) * tAvg;
        } else if (shp.return_wall_bottom === "stepped") {
          const h1 = Math.min(hAb * 0.72, 3.6), h2 = Math.max(1.4, h1 * 0.58);
          wingWallV = 4 * 0.5 * rwLenEff * (h1 + h2) * tAvg;
        } else {
          const hR = Math.min(hAb * 0.72, 3.8), hT = Math.max(1.25, hR - rwLenEff / 1.65);
          wingWallV = 4 * rwLenEff * 0.5 * (hR + hT) * tAvg;
        }
        if (shp.wing_stone_pitching) {
          const hC = Math.max(1.2, hEmb);
          const rL = Math.min(1.5 * hC, Math.max(2.2, rwLenEff + 0.8));
          const rT = Math.min(2.0 * hC, 14.0);
          const arcQ = 0.25 * Math.PI * (3 * (rL + rT) - Math.sqrt((3 * rL + rT) * (rL + 3 * rT)));
          const slantL = Math.hypot(0.5 * (rL + rT), hC);
          pitchAreaM2 = 4 * 0.5 * arcQ * slantL;
          toeWallM3 = 4 * arcQ * 0.45 * 0.95;
          apronM3 = 4 * arcQ * 1.30 * 0.45;
          wingFndV += toeWallM3;
        }
      } else if ((wwT === "splayed_30" || wwT === "splayed_45" || wwT === "straight_90" || wwT === "l_shaped") && rwLenEff > 0.1) {
        const topF = wwT === "l_shaped" ? Math.max(3.5, abD.approach_slab_len_m || 3.5) : Math.min(0.85, rwLenEff * 0.20);
        const wSlope = clamp(Number(shp.wing_slope_ratio || 1.5), 1.25, 2.50);
        const wBaseP = shp.wing_base_profile || "stepped";
        const wTopP = shp.wing_top_profile || "sloped";
        const glM = ctx.gl_m || 105.0;
        const aFndTop = ctx.abut_fnd_top_rl_m || (glM - 1.5);
        const hR = (ctx.abut_fnd === "open" && wBaseP !== "bank_level") ? (hAb + 0.85) : (hEmb + 1.55);
        const baseRise = (ctx.abut_fnd === "open" && wBaseP === "stepped") ? Math.max(0, (glM - 1.35) - (aFndTop - aFH)) : 0;
        const topDrop = wTopP === "level" ? 0 : Math.max(0, (rwLenEff - topF) / wSlope);
        const hT = Math.max(1.15, hR - topDrop - baseRise);
        wingWallV = 4 * (topF * hR + Math.max(0, rwLenEff - topF) * 0.5 * (hR + hT)) * tAvg;
        const fW = abD.rw_t_bot_m + 1.10;
        const fH = ctx.abut_fnd === "open" ? clamp(aFH * 0.65, 0.55, 0.85) : 0.60;
        const riserV = baseRise > 0.35 ? (0.35 * baseRise * fW) : 0;
        wingFndV = 4 * ((rwLenEff + 0.35) * fW * fH + riserV);
        wingPccV = 4 * (rwLenEff + 0.55) * (fW + 0.30) * 0.15;
      }
      ctx._pitchAreaM2 = pitchAreaM2; ctx._toeWallM3 = toeWallM3; ctx._apronM3 = apronM3;
    }

    const subShaped = pFndV + pCapV + aFndV + aCapV + wingWallV + wingFndV;
    const subFlat = pFndFlatV + pCapFlatV + aFndFlatV + aCapFlatV + wingWallV + wingFndV;
    const dConc = subShaped - subFlat;
    const wingRebarMt = wingWallV * 0.110 + wingFndV * 0.085;
    const dRebarMt = dConc * 0.095;
    const r2 = v => Math.round(v * 100) / 100;
    return {
      preset: shp.preset,
      pier_footings_m3: r2(pFndV),
      pier_caps_m3: r2(pCapV),
      pier_stepped_bench_m3: r2(pStepBenchV),
      pier_cutwaters_m3: r2(pCutV),
      abut_footings_m3: r2(aFndV),
      abut_caps_m3: r2(aCapV),
      wing_return_walls_m3: r2(wingWallV),
      wing_strip_footings_m3: r2(wingFndV),
      wing_pcc_m3: r2(wingPccV),
      wing_wall_len_m: r2(rwLenEff),
      quarter_cone_pitching_m2: Math.round((ctx._pitchAreaM2 || 0) * 10) / 10,
      curved_toe_wall_m3: r2(ctx._toeWallM3 || 0),
      boulder_apron_m3: r2(ctx._apronM3 || 0),
      shaped_substructure_m3: r2(subShaped),
      flat_baseline_m3: r2(subFlat),
      delta_vs_flat_m3: r2(dConc),
      delta_vs_flat_pct: subFlat > 0.1 ? Math.round((1000 * dConc) / subFlat) / 10 : 0,
      wing_rebar_mt: r2(wingRebarMt),
      delta_rebar_mt: r2(dRebarMt),
    };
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
        const isLShaped = draft.wing_wall_type === "l_shaped";
        const isSplayed = draft.wing_wall_type === "splayed_30" || draft.wing_wall_type === "splayed_45" || draft.wing_wall_type === "straight_90" || isLShaped;
        const isManualLen = draft.wing_len_mode === "manual" || !draft.auto_size_rules;
        return `
          <div class="dl-shp-card">
            <div class="dl-shp-card-hdr"><span>Wing Wall / Return Wall Layout</span><span class="m-badge">IRC:78 / GAD-1</span></div>
            ${renderChoiceCards("wing_wall_type", [
              { val: "return_parallel", label: "Parallel Return", svg: SVG.ww_return },
              { val: "splayed_30", label: "Splayed 30°", svg: SVG.ww_splay30 },
              { val: "splayed_45", label: "Splayed 45°", svg: SVG.ww_splay45 },
              { val: "straight_90", label: "Straight 90°", svg: SVG.ww_straight },
              { val: "l_shaped", label: "L-Shaped Return+Wing", svg: SVG.ww_lshaped },
              { val: "none", label: "None", svg: SVG.ww_none },
            ], draft, "cols-5")}
            ${!isNone ? `
              ${isParallel ? renderChoiceCards("return_wall_bottom", [
                { val: "sloped", label: "Cantilever Sloped Bottom", svg: SVG.rw_sloped },
                { val: "stepped", label: "Cantilever Stepped", svg: SVG.rw_stepped },
                { val: "full_depth", label: "Full-Depth on Heel (GAD-1)", svg: SVG.rw_full },
              ], draft) : `
              <div style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a));margin-top:2px" title="Per IRC:78, steps belong in the foundation footing while the top coping slopes smoothly.">Bottom Foundation Profile</div>
              ${renderChoiceCards("wing_base_profile", [
                { val: "stepped", label: "Stepped Foundation (IRC Std)", svg: SVG.wb_stepped },
                { val: "uniform_abut", label: "Uniform at Abutment Fdn RL", svg: SVG.wb_uniform },
                { val: "bank_level", label: "Independent Bank Footing", svg: SVG.wb_bank },
              ], draft)}
              <div style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a));margin-top:2px">Top Coping Profile</div>
              ${renderChoiceCards("wing_top_profile", [
                { val: "sloped", label: `Smooth Sloped (1:${Number(draft.wing_slope_ratio || 1.5).toFixed(2).replace(/\.00$/, ".0")})`, svg: SVG.wt_sloped },
                { val: "level", label: "Level Full-Height Top", svg: SVG.wt_level },
                { val: "stepped", label: "Gentle 4-Step Coping", svg: SVG.wt_stepped },
              ], draft)}`}
              <div class="dl-shp-ctrl-grid">
                <div class="dl-shp-ctrl">
                  <div class="dl-shp-ctrl-top">
                    <span>Wall Length</span>
                    <span class="dl-shp-ctrl-val" data-val-for="wing_len_manual_m">${autoD.rw_len_m.toFixed(2)} m (${!isManualLen ? "Auto" : "Manual"})</span>
                  </div>
                  <select data-select-key="wing_len_mode" style="margin-bottom:4px" ${!draft.auto_size_rules ? "disabled" : ""}>
                    <option value="auto" ${draft.wing_len_mode === "auto" ? "selected" : ""}>Auto by IRC Rules</option>
                    <option value="manual" ${draft.wing_len_mode === "manual" ? "selected" : ""}>Manual Length Override</option>
                  </select>
                  ${isManualLen ? `<input type="range" min="2.5" max="12.0" step="0.5" value="${draft.wing_len_manual_m}" data-range-key="wing_len_manual_m">` : `<div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">${autoD.rule_note}</div>`}
                </div>
                <div class="dl-shp-ctrl">
                  <div class="dl-shp-ctrl-top">
                    <span>Slope Ratio (1V : H)</span>
                    <span class="dl-shp-ctrl-val" data-val-for="wing_slope_ratio">1 : ${Number(draft.wing_slope_ratio || 1.5).toFixed(2).replace(/\.00$/, ".0")}</span>
                  </div>
                  <select data-select-key="wing_slope_ratio" style="margin-bottom:4px" title="${isSplayed ? "Controls top coping slope & auto wall length" : "Controls cantilever underside slope"}">
                    <option value="1.5" ${Math.abs(Number(draft.wing_slope_ratio || 1.5) - 1.5) < 0.05 ? "selected" : ""}>1 : 1.5 (IRC Standard)</option>
                    <option value="1.75" ${Math.abs(Number(draft.wing_slope_ratio || 1.5) - 1.75) < 0.05 ? "selected" : ""}>1 : 1.75 (Medium Soil)</option>
                    <option value="2.0" ${Math.abs(Number(draft.wing_slope_ratio || 1.5) - 2.0) < 0.05 ? "selected" : ""}>1 : 2.0 (Soft / Flood Bank)</option>
                  </select>
                  <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">${isSplayed ? "Top coping slope & auto length" : "Cantilever underside slope"}</div>
                </div>
                <div class="dl-shp-ctrl">
                  <div class="dl-shp-ctrl-top">
                    <span>Wall Section</span>
                    <span class="dl-shp-ctrl-val">${draft.return_wall_section === "uniform" ? "Uniform" : "Tapered"}</span>
                  </div>
                  <select data-select-key="return_wall_section">
                    <option value="tapered" ${draft.return_wall_section === "tapered" ? "selected" : ""}>Tapered Earth-Face</option>
                    <option value="uniform" ${draft.return_wall_section === "uniform" ? "selected" : ""}>Uniform Thickness</option>
                  </select>
                </div>
                ${isSplayed ? `<div class="dl-shp-ctrl">
                  <div class="dl-shp-ctrl-top">
                    <span>Strip Footing</span>
                    <span class="dl-shp-ctrl-val">${draft.wing_footing_section === "l_shaped" ? "L-Base" : "Inverted-T"}</span>
                  </div>
                  <select data-select-key="wing_footing_section">
                    <option value="t_shaped" ${draft.wing_footing_section !== "l_shaped" ? "selected" : ""}>Inverted-T (Toe + Heel)</option>
                    <option value="l_shaped" ${draft.wing_footing_section === "l_shaped" ? "selected" : ""}>L-Base (Heel Only)</option>
                  </select>
                </div>` : ""}
                <div class="dl-shp-ctrl">
                  <div class="dl-shp-ctrl-top">
                    <span>Top Thickness (Base ${Math.round(autoD.rw_t_bot_m * 1000)} mm)</span>
                    <span class="dl-shp-ctrl-val" data-val-for="wing_top_thk_mm">${draft.wing_top_thk_mm} mm</span>
                  </div>
                  <input type="range" min="350" max="600" step="25" value="${draft.wing_top_thk_mm}" data-range-key="wing_top_thk_mm">
                </div>
              </div>
              ${isParallel ? `
              <div class="dl-shp-toggles">
                <label class="dl-shp-chk" title="Quarter-cone stone pitching (1:1.5 / 1:2) with curved toe wall and boulder apron (GAD-1)"><input type="checkbox" data-bool-key="wing_stone_pitching" ${draft.wing_stone_pitching ? "checked" : ""}> Quarter-Cone Pitching + Toe Wall &amp; Apron</label>
              </div>` : `<div style="font-size:var(--dl-fs-label,12px);color:var(--green,#0f766e);font-weight:600" title="Root foundation starts flush with Abutment Founding RL (0mm air gap) and steps safely per IRC:78 (<= 1V:2H).">✓ Flush root footing · 1:${Number(draft.wing_slope_ratio || 1.5).toFixed(2).replace(/\.00$/, ".0")} top coping (IRC:78)</div>`}
            ` : ""}
          </div>`;
      }

      if (activeTab === "pier") {
        const seatMode = draft.pier_cap_seat_mode || "auto";
        const stepThr = Math.round(Number(draft.pier_cap_step_threshold_mm || 400));
        const ovhMm = Math.round(Number(draft.pile_edge_overhang_mm || 150));
        const sFac = Number(draft.pile_spacing_factor || 3.0);
        const pgPrev12 = resolvePileCodeGeom(1.2, "medium", ovhMm, sFac);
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
          </div>
          <div class="dl-shp-card">
            <div class="dl-shp-card-hdr"><span>Transition Pier Seat (Varying Spans) &amp; IRC:78 Pile Code Defaults</span><span class="m-badge">IRC:78 Cl. 709</span></div>
            <div class="dl-shp-ctrl-grid">
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top">
                  <span>Transition Pier Seat (Varying Spans)</span>
                  <span class="dl-shp-ctrl-val">${seatMode === "stepped_cap" ? "Stepped Cap" : seatMode === "tall_pedestal" ? "Tall Pedestal" : `Auto > ${stepThr}mm`}</span>
                </div>
                <select data-select-key="pier_cap_seat_mode">
                  <option value="auto" ${seatMode === "auto" ? "selected" : ""}>Auto: Stepped Cap &gt; ${stepThr}mm</option>
                  <option value="stepped_cap" ${seatMode === "stepped_cap" ? "selected" : ""}>Always Stepped Cap</option>
                  <option value="tall_pedestal" ${seatMode === "tall_pedestal" ? "selected" : ""}>Tall Pedestal</option>
                </select>
              </div>
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top">
                  <span>Stepped Cap Auto Threshold</span>
                  <span class="dl-shp-ctrl-val">${stepThr} mm</span>
                </div>
                <input type="range" min="150" max="800" step="25" value="${stepThr}" data-range-key="pier_cap_step_threshold_mm" ${seatMode !== "auto" ? "disabled" : ""}>
              </div>
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top">
                  <span>Pile Cap Edge Overhang (Clear Beyond Outer Face)</span>
                  <span class="dl-shp-ctrl-val">${ovhMm} mm (e=${pgPrev12.edgeCodeM.toFixed(2)}m @ Ø1.2m)</span>
                </div>
                <select data-select-key="pile_edge_overhang_mm">
                  <option value="150" ${ovhMm === 150 ? "selected" : ""}>150 mm (IRC:78 Cl. 709.5.1 Min)</option>
                  <option value="200" ${ovhMm === 200 ? "selected" : ""}>200 mm (Enhanced Cover)</option>
                  <option value="250" ${ovhMm === 250 ? "selected" : ""}>250 mm (Marine / River Extra Cover)</option>
                  <option value="300" ${ovhMm === 300 ? "selected" : ""}>300 mm (Heavy Corner Shear Cover)</option>
                </select>
              </div>
              <div class="dl-shp-ctrl">
                <div class="dl-shp-ctrl-top">
                  <span>Pile c/c Spacing Factor</span>
                  <span class="dl-shp-ctrl-val">${sFac.toFixed(1)}D (${pgPrev12.sCodeM.toFixed(2)}m @ Ø1.2m)</span>
                </div>
                <select data-select-key="pile_spacing_factor">
                  <option value="3.0" ${Math.abs(sFac - 3.0) < 0.05 ? "selected" : ""}>3.0D (IRC:78 Cl. 709.3.3 Standard / Friction)</option>
                  <option value="2.5" ${Math.abs(sFac - 2.5) < 0.05 ? "selected" : ""}>2.5D (End-Bearing / Rock Only)</option>
                  <option value="3.5" ${Math.abs(sFac - 3.5) < 0.05 ? "selected" : ""}>3.5D (Wide Group Efficiency)</option>
                </select>
              </div>
            </div>
          </div>`;
      }

      // super (Bearings & Deck)
      return `
        <div class="dl-shp-card">
          <div class="dl-shp-card-hdr"><span>Bearings, Girders, Deck &amp; Culvert</span><span class="m-badge">IRC:83 / IRC:112</span></div>
          ${renderChoiceCards("bearing_style", [
            { val: "auto", label: "Auto (Input)", svg: SVG.brg_auto },
            { val: "pot_ptfe", label: "POT-PTFE Drum", svg: SVG.brg_pot },
            { val: "spherical", label: "Spherical Dome", svg: SVG.brg_spherical },
            { val: "elastomeric", label: "Elastomeric Pad", svg: SVG.brg_elasto },
          ], draft, "cols-4")}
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
          <div style="border-top:1px solid var(--border,var(--line,#e2e8f0));padding-top:9px;margin-top:2px">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
              <span style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a))">🛣️ Deck Crossfall / Camber <span title="Single bridge uses 2-way crown; Twin LHS/RHS carriageway uses 1-way slope with stepped bearing pedestals." style="cursor:help;opacity:.7">(?)</span></span>
              <span class="m-badge" style="font-size:var(--dl-fs-micro,11px)">${draft.deck_camber_type === "one_way_left" ? "1-Way LHS" : draft.deck_camber_type === "one_way_right" ? "1-Way RHS" : "2-Way Crown"}</span>
            </div>
            ${renderChoiceCards("deck_camber_type", [
              { val: "two_way", label: "2-Way Crown", svg: SVG.dk_two_way },
              { val: "one_way_left", label: "1-Way Left (LHS)", svg: SVG.dk_one_left },
              { val: "one_way_right", label: "1-Way Right (RHS)", svg: SVG.dk_one_right },
            ], draft)}
            <div class="dl-shp-ctrl" style="margin-top:8px">
              <div class="dl-shp-ctrl-top">
                <span>Deck Crossfall Slope (%)</span>
                <span class="dl-shp-ctrl-val" data-val-for="deck_camber_pct">${Number(draft.deck_camber_pct || 2.5).toFixed(1)} %</span>
              </div>
              <input type="range" min="1.5" max="4.0" step="0.5" value="${Number(draft.deck_camber_pct || 2.5)}" data-range-key="deck_camber_pct" ${draft.deck_overhang_profile === "flat_uniform" ? "disabled" : ""}>
              <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))" title="${draft.deck_camber_type === "two_way" ? "Crowned at Bridge CL with drainage spouts on BOTH sides." : "1-Way twin-carriageway crossfall: girders stay constant depth, bearing pedestals step up smoothly across cap, drainage spouts on LOW side only."}">${draft.deck_camber_type === "two_way" ? "Crowned at CL · spouts both sides" : "1-Way crossfall · stepped pedestals · low-side spouts"}</div>
            </div>
          </div>
          <div class="dl-shp-toggles">
            <label class="dl-shp-chk"><input type="checkbox" data-bool-key="pedestal_chamfer" ${draft.pedestal_chamfer ? "checked" : ""}> 45° Chamfered Pedestals</label>
            <label class="dl-shp-chk"><input type="checkbox" data-bool-key="end_diaph_jack_pads" ${draft.end_diaph_jack_pads ? "checked" : ""}> End Diaphragm Jack Pads</label>
            <label class="dl-shp-chk"><input type="checkbox" data-bool-key="box_culvert_haunches" ${draft.box_culvert_haunches ? "checked" : ""}> Box 45° Haunches &amp; Wings</label>
          </div>
        </div>`;
    }

    function renderBody() {
      const autoD = getLiveAutoReadout(draft);
      const warns = validateCombinations(null, draft);
      const qtys = computeShapeQuantities(null, draft);
      const warnHtml = warns.length ? `
        <div style="display:flex;flex-direction:column;gap:5px">
          ${warns.map((w, wi) => {
            const isWarn = w.level === "warning" || w.level === "error";
            const bg = isWarn ? "var(--amberSoft,#fffbeb)" : "var(--bg,var(--paper,#f0f9ff))";
            const bd = isWarn ? "var(--amber,#f59e0b)" : "var(--border,var(--line,#bae6fd))";
            const fg = isWarn ? "var(--amber,#92400e)" : "var(--text,var(--ink,#0369a1))";
            return `
              <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 10px;border-radius:8px;background:${bg};border:1px solid ${bd};color:${fg};font-size:var(--dl-fs-label,12px);line-height:1.35">
                <div><strong>${isWarn ? "⚠" : "ℹ"} ${w.title}</strong><div style="opacity:.88;font-size:var(--dl-fs-label,12px);margin-top:1px">${w.detail}</div></div>
                ${w.fix_patch ? `<button type="button" class="m-btn sm primary" data-fix-idx="${wi}" style="flex-shrink:0;height:var(--dl-ctl-h-sm,28px);padding:0 10px;font-size:var(--dl-fs-label,12px)">Auto-Fix</button>` : ""}
              </div>`;
          }).join("")}
        </div>` : "";
      const qtyHtml = `
        <div class="dl-kpi-strip" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px;padding:8px 10px;border-radius:8px;background:var(--bg,var(--paper,#f8fafc));border:1px solid var(--border,var(--line,#cbd5e1));font-size:var(--dl-fs-label,12px)">
          <div class="dl-kpi-chip" style="display:flex;flex-direction:column;align-items:flex-start;gap:2px"><span style="color:var(--muted,var(--ink2,#64748b))">Footings &amp; Caps</span><strong style="color:var(--text,var(--ink,#0f172a))">${(qtys.pier_footings_m3 + qtys.pier_caps_m3 + qtys.abut_footings_m3 + qtys.abut_caps_m3).toFixed(1)} m³</strong></div>
          <div class="dl-kpi-chip" style="display:flex;flex-direction:column;align-items:flex-start;gap:2px"><span style="color:var(--muted,var(--ink2,#64748b))">Wing/Return Walls</span><strong style="color:var(--text,var(--ink,#0f172a))">${qtys.wing_return_walls_m3.toFixed(1)} m³${qtys.wing_strip_footings_m3 > 0 ? ` (+${qtys.wing_strip_footings_m3.toFixed(1)} fnd)` : ""}</strong></div>
          <div class="dl-kpi-chip" style="display:flex;flex-direction:column;align-items:flex-start;gap:2px"><span style="color:var(--muted,var(--ink2,#64748b))">Shape Δ vs Flat</span><strong style="color:${qtys.delta_vs_flat_m3 <= 0 ? "var(--green,#0f766e)" : "var(--amber,#b45309)"}">${qtys.delta_vs_flat_m3 >= 0 ? "+" : ""}${qtys.delta_vs_flat_m3.toFixed(1)} m³ (${qtys.delta_vs_flat_pct >= 0 ? "+" : ""}${qtys.delta_vs_flat_pct}%)</strong></div>
          <div class="dl-kpi-chip" style="display:flex;flex-direction:column;align-items:flex-start;gap:2px"><span style="color:var(--muted,var(--ink2,#64748b))">Wing Rebar / Prot.</span><strong style="color:var(--text,var(--ink,#0f172a))">${qtys.wing_rebar_mt.toFixed(2)} MT${qtys.wing_pcc_m3 > 0 ? ` · ${qtys.wing_pcc_m3.toFixed(1)} m³ PCC` : ""}${qtys.quarter_cone_pitching_m2 > 0 ? ` · ${qtys.quarter_cone_pitching_m2.toFixed(0)} m² Pitch` : ""}</strong></div>
        </div>`;
      ov.innerHTML = `
        <div class="dl-modal-card" style="width:min(880px,96vw);max-height:92vh;display:flex;flex-direction:column;overflow:hidden">
          <div class="dl-modal-hdr" style="flex-shrink:0">
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              ${onBackToSettings ? `<button type="button" class="m-btn sm" id="dl-shp-back">← Settings</button>` : ""}
              <strong style="font-size:var(--dl-fs-head,16px)">📐 3D Component Shape Settings</strong>
              <span class="m-badge ok" id="dl-shp-preset-badge">${getPresetLabel(draft)}</span>
            </div>
            <button type="button" class="dl-icon-btn" id="dl-shp-close-x">✕</button>
          </div>

          <div class="dl-modal-body" style="display:flex;flex-direction:column;gap:10px;overflow-y:auto;flex:1 1 auto;min-height:0;padding-bottom:14px">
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
              <div class="dl-kpi-strip">
                <span class="dl-kpi-chip">${draft.auto_size_rules ? "⚡ IRC Auto" : "🔧 Manual"}</span>
                <span class="dl-kpi-chip"><small>Wall L</small> ${autoD.rw_len_m.toFixed(2)} m (${Math.round(autoD.rw_t_top_m * 1000)}→${Math.round(autoD.rw_t_bot_m * 1000)}mm)</span>
                <span class="dl-kpi-chip"><small>Cap Front</small> +${Math.round(autoD.front_ovh_m * 1000)} mm</span>
                <span class="dl-kpi-chip"><small>Ftg Edge</small> ${draft.footing_edge_ratio.toFixed(2)}×H</span>
              </div>
              <span class="dl-kpi-chip" style="opacity:.92" title="${autoD.rule_note}">${autoD.rule_note}</span>
            </div>

            ${warnHtml}
            ${qtyHtml}

            <div class="dl-shp-tabs">
              ${TABS.map(t => `<button type="button" class="dl-shp-tab ${activeTab === t.id ? "active" : ""}" data-tab="${t.id}">${t.label}</button>`).join("")}
            </div>

            <div class="dl-shp-pane">${renderTabContent(autoD)}</div>
          </div>

          <div style="flex-shrink:0;display:flex;justify-content:flex-end;align-items:center;gap:8px;padding:10px 18px;border-top:1px solid var(--border,var(--line,#e2e8f0));background:var(--card,var(--panel,#ffffff))">
            <button type="button" class="m-btn sm" id="dl-shp-cancel">Close</button>
            <button type="button" class="m-btn sm primary" id="dl-shp-save" style="height:var(--dl-ctl-h,34px);padding:0 18px;font-weight:700">Save Default Shapes</button>
          </div>
        </div>
      `;
      wireHandlers(warns);
    }

    function applyLiveDraft(nextDraft, explicitPatch) {
      const prev = Object.assign({}, current);
      draft = normalize(nextDraft);
      current = Object.assign({}, draft);
      saveLocal(current);
      if (explicitPatch) _syncStage1FromShapes(explicitPatch, prev);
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

    function wireHandlers(warns) {
      const cx = ov.querySelector("#dl-shp-close-x");
      if (cx) cx.onclick = closeModal;
      const cc = ov.querySelector("#dl-shp-cancel");
      if (cc) cc.onclick = closeModal;
      const bk = ov.querySelector("#dl-shp-back");
      if (bk && onBackToSettings) bk.onclick = () => { closeModal(); onBackToSettings(); };

      ov.querySelectorAll("[data-fix-idx]").forEach(btn => {
        btn.onclick = () => {
          const idx = Number(btn.getAttribute("data-fix-idx"));
          const w = warns && warns[idx];
          if (w && w.fix_patch) {
            const nxt = Object.assign({}, draft, w.fix_patch);
            delete nxt.preset;
            applyLiveDraft(nxt);
          }
        };
      });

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
          applyLiveDraft(nxt, { [k]: v });
        };
      });

      ov.querySelectorAll("[data-select-key]").forEach(sel => {
        sel.onchange = () => {
          const k = sel.getAttribute("data-select-key");
          const rawVal = (k === "wing_slope_ratio" || k === "pile_edge_overhang_mm" || k === "pile_spacing_factor")
            ? Number(sel.value)
            : sel.value;
          const nxt = Object.assign({}, draft, { [k]: rawVal });
          delete nxt.preset;
          applyLiveDraft(nxt, { [k]: rawVal });
        };
      });

      let _rngTimer = null;
      ov.querySelectorAll("[data-range-key]").forEach(rng => {
        rng.oninput = () => {
          const k = rng.getAttribute("data-range-key");
          const nv = Number(rng.value);
          const nxt = Object.assign({}, draft, { [k]: nv });
          delete nxt.preset;
          draft = normalize(nxt);
          current = Object.assign({}, draft);
          saveLocal(current);
          const ctrl = rng.closest(".dl-shp-ctrl");
          const vEl = ctrl && ctrl.querySelector(".dl-shp-ctrl-val");
          if (vEl) {
            if (k === "footing_edge_ratio") vEl.textContent = `${nv.toFixed(2)} × H`;
            else if (k === "footing_collar_mm" || k === "abut_cap_front_proj_mm" || k === "wing_top_thk_mm" || k === "pier_cap_step_threshold_mm") vEl.textContent = `${Math.round(nv)} mm`;
            else if (k === "approach_slab_len_m") vEl.textContent = `${nv.toFixed(1)} m`;
            else if (k === "wing_len_manual_m") vEl.textContent = `${nv.toFixed(2)} m (Manual)`;
          }
          if (_rngTimer) clearTimeout(_rngTimer);
          _rngTimer = setTimeout(() => { triggerLiveRefresh(); }, 45);
        };
        rng.onchange = () => {
          if (_rngTimer) { clearTimeout(_rngTimer); _rngTimer = null; }
          const k = rng.getAttribute("data-range-key");
          const nv = Number(rng.value);
          const nxt = Object.assign({}, draft, { [k]: nv });
          delete nxt.preset;
          applyLiveDraft(nxt, { [k]: nv });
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
    resolvePileCodeGeom,
    resolvePierSeatGeom,
    validateCombinations,
    computeShapeQuantities,
    set: async function (patch) {
      const prev = Object.assign({}, current);
      const nxt = Object.assign({}, current, patch || {});
      if (!patch || !patch.preset) delete nxt.preset;
      current = normalize(nxt);
      saveLocal(current);
      _syncStage1FromShapes(patch, prev);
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
