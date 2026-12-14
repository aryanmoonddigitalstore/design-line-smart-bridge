/* ==========================================================================
 * Design Line Smart Bridge — v4.11 Multi-Template Economical RCC Rebar Engine
 * File: frontend/rebar_templates.js (window.DL_REBAR)
 *
 * Implements K-29 & K-32.3:
 *  1. Built-in Indian PWD / MORTH / IRC:112-2020 / SP:34 RCC Rebar Templates
 *     for every RCC bridge component (Deck Slab, RCC Girder / Solid Slab,
 *     Box Culvert Frame, Pier Cap, Pier / Pylon Stem, Foundation & Piles,
 *     Abutment & Walls) — automatically hiding non-RCC steel girders on steel bridges!
 *  2. Auto Economical Optimizer: sweeps every template + custom templates across
 *     allowed bar diameters (Ø10–Ø36), spacings / bar counts, and curtailment /
 *     crank cut-off lengths (verified against BMD + Ld + d shift rule per IRC:112
 *     Cl. 15.2.3 & crack/vibrator spacing) to select minimum steel weight (kg).
 *  3. Manual Template + Bar Dia / Spacing / Cut-Off Length Overrides.
 *  4. User-friendly "+ Add Custom RCC Template" Builder persisted in localStorage.
 *  5. Live 1:1 3D Rebar (Lines) sync via window.DL_REBAR.resolveForBridge(r, P).
 * ========================================================================== */
(function () {
  "use strict";

  const CUSTOM_STORE_KEY = "dlsb.customRebarTemplates.v1";
  const DEFAULT_STORE_KEY = "dlsb.defaultRebarTemplates.v1";
  const PI = Math.PI;
  const STEEL_DENSITY = 7850; // kg/m3
  const ALL_DIAS = [10, 12, 16, 20, 25, 28, 32, 36];

  let _customTemplatesCache = null;
  let _defaultTemplateMap = null;
  let _autoOptimizedMap = {};
  let _serverHydrated = false;

  const barAreaMm2 = d => (PI * d * d) / 4;
  const barUnitKgPerM = d => (barAreaMm2(d) * 1e-6) * STEEL_DENSITY; // ~ d^2 / 162.2
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const esc = s => String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  // Exposure -> Clear Cover (mm) per IRC:112-2020 Table 14.2
  function clearCoverMm(exposure, isSub) {
    const ex = String(exposure || "moderate").toLowerCase();
    const base = ex === "mild" ? 35 : ex === "severe" ? 45 : ex === "very_severe" ? 50 : ex === "extreme" ? 75 : 40;
    return isSub ? Math.max(base + 15, 50) : base;
  }

  // IRC:112-2020 Cl. 15.2.2 Design Anchorage Length Ld (mm)
  function calcLdMm(diaMm, fck, fy) {
    const fyk = Number(fy || 500);
    const fyd = fyk / 1.15;
    const fctd = (0.7 * 0.3 * Math.pow(Math.max(20, Number(fck || 35)), 2 / 3)) / 1.5;
    const eta1 = 1.0; // good bond
    const eta2 = diaMm <= 32 ? 1.0 : (132 - diaMm) / 100;
    const fbd = Math.max(1.8, 2.25 * eta1 * eta2 * fctd);
    return Math.ceil((diaMm * fyd) / (4 * fbd));
  }

  // IS:2502 end-anchorage extra length per bar end (m)
  function hookExtraPerEndM(hookType, diaMm, fck, fy) {
    const dM = diaMm / 1000;
    if (hookType === "180") return 16 * dM;
    if (hookType === "135") return Math.max(12 * dM, 0.10);
    if (hookType === "straight_ld") return 0.35 * (calcLdMm(diaMm, fck, fy) / 1000);
    return Math.max(12 * dM, 0.12); // standard 90-deg L-bend
  }

  // IRC:112-2020 Rectangular / Flanged ULS Flexural Ast_req (mm2)
  function calcFlexuralAstMm2(Mu_kNm, b_mm, d_mm, fck, fy) {
    const M = Math.max(0, Number(Mu_kNm || 0)) * 1e6; // N.mm
    const b = Math.max(150, Number(b_mm || 1000));
    const d = Math.max(80, Number(d_mm || 200));
    const fc = Math.max(20, Number(fck || 35));
    const fyk = Math.max(415, Number(fy || 500));
    const fyd = fyk / 1.15;
    const fctm = 0.30 * Math.pow(fc, 2 / 3);
    const rhoMin = Math.max((0.26 * fctm) / fyk, 0.0013);
    const astMin = rhoMin * b * d;
    if (M <= 1e3) return astMin;
    const k = M / (b * d * d * fc);
    const kLim = 0.167;
    let z = d * 0.90;
    if (k <= kLim) {
      z = Math.min(0.95 * d, d * (0.5 + Math.sqrt(Math.max(0.02, 0.25 - k / 1.134))));
    } else {
      z = 0.80 * d;
    }
    return Math.max(astMin, M / (fyd * z));
  }

  // =========================================================================
  // 1. RCC COMPONENT DEFINITIONS & DYNAMIC FILTER PER BRIDGE TYPE
  // =========================================================================
  const COMPONENT_DEFS = {
    deck_slab: {
      key: "deck_slab",
      title: "RCC Deck Slab",
      subtitle: "Transverse Main Mesh, Hogging Over-Girder Steel & Longitudinal Distribution",
      sizingMode: "spacing", // bars spaced per m
      icon: "▦",
    },
    rcc_girder: {
      key: "rcc_girder",
      title: "RCC / PSC Main Girder / Box / Solid Slab",
      subtitle: "Longitudinal Flexural Layers, Curtailment / 45° Bent-Up, End-Block & Zoned Shear Stirrups",
      sizingMode: "auto_member", // count for girder, spacing for solid slab
      icon: "═",
    },
    cross_girder: {
      key: "cross_girder",
      title: "End & Int Cross-Girder / Diaphragm",
      subtitle: "Transverse Jacking Diaphragm Flexural U-Bars & 135° Closed Stirrups",
      sizingMode: "count",
      icon: "┼",
    },
    box_culvert: {
      key: "box_culvert",
      title: "RCC Box Culvert Rigid Frame",
      subtitle: "Top Slab, Bottom Raft, Barrel Walls & 45° Corner Haunch Bars (SP:34 / IRC:112)",
      sizingMode: "spacing",
      icon: "▭",
    },
    pier_cap: {
      key: "pier_cap",
      title: "RCC Pier Cap / Crosshead",
      subtitle: "Cantilever Top Hogging U-Bars, Tapered Soffit Bars & Closed 135° Stirrups",
      sizingMode: "count",
      icon: "⊤",
    },
    pier_stem: {
      key: "pier_stem",
      title: "RCC Pier / Pylon Shaft",
      subtitle: "Vertical Biaxial Main Cage, Mid-Height Cut-Off & Ductile Hinge Confinement (IRC:SP:114)",
      sizingMode: "count",
      icon: "║",
    },
    foundation: {
      key: "foundation",
      title: "RCC Foundation & Bored Piles",
      subtitle: "2-Way Footing / Pile-Cap U-Mats & Bored Pile Cages (< IRC:78 Scour Level)",
      sizingMode: "spacing",
      icon: "⏚",
    },
    abutment: {
      key: "abutment",
      title: "RCC Abutment, Dirt & Return Walls",
      subtitle: "Earth-Face Stem Verticals, Cubic Pressure Cut-Off, Dirt-Wall U-Bars & Return Cage",
      sizingMode: "spacing",
      icon: "⫿",
    },
  };

  function activeComponentsForBridge(r, P0) {
    const p = P0 || (r && r.P) || (typeof P !== "undefined" ? P : {});
    const tp = String(p.type || "tbeam");
    const nS = Math.max(1, Number((r && r.nS) || p.spans || 1));

    if (tp === "boxb") {
      return ["box_culvert"];
    }
    const list = [];
    // Orthotropic steel suspension deck has no RCC deck slab; all other 10 bridge types use an RCC / composite concrete deck!
    if (tp !== "susp") {
      list.push("deck_slab");
    }
    // Pure truss/arch/suspension/steel-cable-stayed girders have no RCC/composite girder studio card;
    // Composite Steel Plate/Box bridges (`splate`, `sbox`) expose `composite_steel_girder` (CSG-01 + Composite Deck)!
    const isPureSteelNoGirder = tp === "truss" || tp === "arch" || tp === "susp" || (tp === "cs" && p.csDeck === "comp");
    if (!isPureSteelNoGirder) {
      list.push("rcc_girder");
    }
    if (tp === "tbeam" || tp === "psci") {
      list.push("cross_girder");
    }
    const hasIntermediatePiers = (nS > 1 && tp !== "arch") || tp === "cs" || tp === "extra" || tp === "susp";
    if (hasIntermediatePiers) {
      if (tp !== "cs" && tp !== "susp") {
        list.push("pier_cap");
      }
      list.push("pier_stem");
    }
    list.push("foundation", "abutment");
    return list;
  }

  // =========================================================================
  // 2. BUILT-IN 53-TEMPLATE MULTI-ARRANGEMENT CATALOG (ALL 13 STUDIO COMPONENTS)
  //    Single-sourced 1:1 from app/rebar_builtin_catalog.py -> rebar_builtin_catalog.js
  // =========================================================================
  const LEGACY_TEMPLATE_ALIASES = (typeof window !== "undefined" && window.DL_REBAR_LEGACY_ALIASES && typeof window.DL_REBAR_LEGACY_ALIASES === "object")
    ? window.DL_REBAR_LEGACY_ALIASES
    : {
        "DS-T1": "SL-02", "DS-T2": "SL-01", "DS-T3": "SL-03",
        "GR-T1": "TB-02", "GR-T2": "TB-01", "GR-T3": "TB-03",
        "CG-T1": "CG-01", "BC-T1": "BX-01", "BC-T2": "BX-02",
        "PC-T1": "PC-01", "PC-T2": "PC-02", "PS-T1": "CR-01",
        "PS-T2": "CR-02", "FD-T1": "PL-01", "FD-T2": "PL-02",
        "AB-T1": "AB-02", "AB-T2": "AB-01",
      };

  const BUILTIN_TEMPLATES = (typeof window !== "undefined" && Array.isArray(window.DL_REBAR_BUILTIN_CATALOG) && window.DL_REBAR_BUILTIN_CATALOG.length)
    ? window.DL_REBAR_BUILTIN_CATALOG
    : [];

  function resolveTemplateId(tid) {
    const clean = String(tid || "").trim();
    return LEGACY_TEMPLATE_ALIASES[clean] || clean;
  }

  function resolveStudioCompForBridge(compKey, r, P0) {
    const p = P0 || (r && r.P) || (typeof P !== "undefined" ? P : {}) || {};
    const bt = String(p.type || "tbeam").toLowerCase();
    if (compKey === "deck_slab") return "solid_slab";
    if (compKey === "rcc_girder") {
      if (bt === "slab") return "solid_slab";
      if (bt === "psci") return "psci_girder";
      if (bt === "splate" || bt === "sbox" || bt === "composite") return "composite_steel_girder";
      if (bt === "box" || bt === "extra" || (bt === "cs" && p.csDeck !== "comp")) return "psc_box_1cell";
      return "tbeam_3g";
    }
    if (compKey === "cross_girder") return "cross_girder";
    if (compKey === "box_culvert") return "box_2cell";
    if (compKey === "pier_cap") return "pier_cap";
    if (compKey === "pier_stem") {
      const ptype = String((r && r.pier && r.pier.ptype) || p.pier || "circ").toLowerCase();
      if (bt === "cs" || bt === "extra" || bt === "susp") return "pier_rect";
      return (ptype === "wall" || ptype === "rect" || ptype === "hammer") ? "pier_rect" : "pier_circ";
    }
    if (compKey === "foundation") {
      const fKind = String((r && r.pier && r.pier.fnd && r.pier.fnd.kind) || (r && r.ab && r.ab.f && r.ab.f.kind) || p.foundPier || p.found || "pile").toLowerCase();
      if (fKind.includes("well")) return "well_caisson";
      if (fKind.includes("open") || fKind.includes("raft")) return "open_footing";
      return "pile_cap";
    }
    if (compKey === "abutment") return "abutment";
    return "tbeam_3g";
  }

  // =========================================================================
  // 3. SERVER-BACKED CUSTOM TEMPLATES & DEFAULT TEMPLATE PERSISTENCE (v5.9)
  // =========================================================================
  function _studioEnvMm(studioComp, params) {
    const p = params || {};
    const cid = String(studioComp || "tbeam_3g");
    if (cid === "pier_rect") return [Number(p.bx || 1400), Number(p.by || 1000), Number(p.hz || 6000)];
    if (cid === "pier_circ") { const d = Number(p.dia || 1400); return [d, d, Number(p.hz || 6500)]; }
    if (cid === "tbeam_3g") return [Number(p.deckW || 8500), Number(p.span || 18000), Number(p.girderD || 1600)];
    if (cid === "psci_girder") return [Number(p.deckW || 8500), Number(p.span || 28000), Number(p.girderD || 1850)];
    if (cid === "psc_box_1cell") return [Number(p.deckW || 10500), Number(p.span || 35000), Number(p.boxD || 2100)];
    if (cid === "cross_girder") return [Number(p.cgL || 6200), Number(p.cgW || 350), Number(p.cgD || 1350)];
    if (cid === "box_2cell") {
      const nC = Math.max(1, Math.round(Number(p.nCells || 2)));
      const cw = Number(p.cellW || 4000), ch = Number(p.cellH || 3500), wt = Number(p.wallT || 450);
      return [nC * cw + (nC + 1) * wt, Number(p.barrel || 12000), ch + 2 * wt];
    }
    if (cid === "pier_cap") return [Number(p.capL || 8500), Number(p.capW || 2100), Number(p.capD || 1600)];
    if (cid === "pile_cap") return [Number(p.pcX || 5400), Number(p.pcY || 5400), Number(p.pcD || 1600)];
    if (cid === "open_footing") return [Number(p.ftX || 4800), Number(p.ftY || 8200), Number(p.ftD || 1200)];
    if (cid === "well_caisson") { const wd = Number(p.wellDia || 7000); return [wd, wd, Number(p.wellH || 14000) + Number(p.capD || 1800)]; }
    if (cid === "abutment") return [Number(p.abT || 1000), Number(p.abL || 8500), Number(p.abH || 5000)];
    return [Number(p.slW || 8500), Number(p.slL || 10000), Number(p.slD || 750)];
  }

  function _enrichCustomGroupsNorm(studioComp, params, cgs) {
    if (!Array.isArray(cgs) || !cgs.length) return [];
    const [wx0, ly0, hz0] = _studioEnvMm(studioComp, params);
    const wx = Math.max(200, wx0), ly = Math.max(200, ly0), hz = Math.max(150, hz0);
    return cgs.map(cg => {
      if (!cg || typeof cg !== "object") return null;
      if (Array.isArray(cg.polylines_norm_3d) && cg.polylines_norm_3d.length) return cg;
      const rawP = Array.isArray(cg.polylines_3d_mm) ? cg.polylines_3d_mm : [];
      const normP = rawP.map(poly =>
        Array.isArray(poly)
          ? poly.map(pt => [+(Number(pt[0] || 0) / wx).toFixed(5), +(Number(pt[1] || 0) / ly).toFixed(5), +(Number(pt[2] || 0) / hz).toFixed(5)])
          : []
      ).filter(p => p.length >= 2);
      return { ...cg, ref_dims_mm: { W: wx, L: ly, H: hz }, polylines_norm_3d: normP };
    }).filter(Boolean);
  }

  function getDefaultTemplates() {
    if (_defaultTemplateMap !== null) return { ..._defaultTemplateMap };
    try {
      const raw = localStorage.getItem(DEFAULT_STORE_KEY);
      const parsed = raw ? JSON.parse(raw) : {};
      _defaultTemplateMap = (parsed && typeof parsed === "object") ? parsed : {};
    } catch (_) {
      _defaultTemplateMap = {};
    }
    return { ..._defaultTemplateMap };
  }

  function getDefaultTemplateForComp(compKey) {
    const m = getDefaultTemplates();
    return resolveTemplateId(m[compKey] || "");
  }

  function getAutoOptimizedTemplates() {
    return { ...(_autoOptimizedMap || {}) };
  }

  function getAutoOptimizedForComp(compKey, studioComp) {
    const ao = _autoOptimizedMap && _autoOptimizedMap[compKey];
    if (!ao || typeof ao !== "object") return null;
    if (studioComp && ao.studioComp && ao.studioComp !== studioComp) return null;
    return ao;
  }

  function setAutoOptimizedMap(mapObj) {
    _autoOptimizedMap = (mapObj && typeof mapObj === "object") ? { ...mapObj } : {};
    if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
      try { window.DL_3D.refresh(); } catch (_) {}
    }
  }

  async function clearAutoOptimized(compKey) {
    const target = compKey || "all";
    if (target === "all") _autoOptimizedMap = {};
    else if (_autoOptimizedMap) delete _autoOptimizedMap[target];
    if (typeof fetch === "function") {
      try {
        const r = await fetch("/api/rebar-studio/auto-optimized/" + encodeURIComponent(target), { method: "DELETE" });
        if (r.ok) {
          const j = await r.json();
          if (j && j.auto_optimized) _autoOptimizedMap = { ...j.auto_optimized };
        }
      } catch (_) {}
    }
    if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
      try { window.DL_3D.refresh(); } catch (_) {}
    }
    return getAutoOptimizedTemplates();
  }

  function setDefaultTemplate(compKey, tplId, syncBridge = true) {
    if (!COMPONENT_DEFS[compKey]) return getDefaultTemplates();
    const m = getDefaultTemplates();
    const cleanId = resolveTemplateId(tplId);
    if (cleanId) m[compKey] = cleanId;
    else delete m[compKey];
    _defaultTemplateMap = m;
    try {
      localStorage.setItem(DEFAULT_STORE_KEY, JSON.stringify(m));
    } catch (_) {}

    if (typeof fetch === "function") {
      fetch("/api/rebar-studio/defaults", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ component: compKey, template_id: cleanId }),
      }).catch(() => {});
    }

    if (syncBridge && typeof P !== "undefined" && P) {
      if (!P.rebarTplCfg || typeof P.rebarTplCfg !== "object") P.rebarTplCfg = {};
      if (cleanId) {
        P.rebarTplCfg[compKey] = { mode: "default", templateId: cleanId, customSizing: false };
      } else {
        P.rebarTplCfg[compKey] = { mode: "auto", templateId: "", customSizing: false };
      }
      if (typeof autosave === "function") autosave();
    }
    return { ...m };
  }

  function exportProjectRebarState(pObj) {
    const defs = getDefaultTemplates();
    const autoOpt = getAutoOptimizedTemplates();
    const allCustom = getCustomTemplates();
    const refIds = new Set(Object.values(defs || {}).map(x => String(x || "")).filter(Boolean));
    const cfg = (pObj && pObj.rebarTplCfg && typeof pObj.rebarTplCfg === "object") ? pObj.rebarTplCfg : {};
    Object.values(cfg).forEach(entry => {
      if (entry && entry.templateId) refIds.add(String(entry.templateId));
    });
    // Include all custom templates referenced by active defaults/config (plus up to 12 most recent user custom templates)
    const picked = [];
    const seen = new Set();
    allCustom.forEach(t => {
      if (t && t.id && refIds.has(String(t.id)) && !seen.has(String(t.id))) {
        seen.add(String(t.id));
        picked.push(JSON.parse(JSON.stringify(t)));
      }
    });
    allCustom.slice(0, 12).forEach(t => {
      if (t && t.id && !seen.has(String(t.id))) {
        seen.add(String(t.id));
        picked.push(JSON.parse(JSON.stringify(t)));
      }
    });
    return {
      default_templates: JSON.parse(JSON.stringify(defs || {})),
      custom_templates: picked,
      auto_optimized: JSON.parse(JSON.stringify(autoOpt || {})),
    };
  }

  function applyProjectRebarState(snap, opts) {
    const o = opts || {};
    const s = snap && typeof snap === "object" ? snap : {};
    // 1. Merge any referenced custom templates from the opened/shared project so IDs always resolve 1:1
    if (Array.isArray(s.custom_templates) && s.custom_templates.length > 0) {
      const cur = getCustomTemplates().slice();
      const byId = new Map(cur.map(t => [String(t.id), t]));
      s.custom_templates.forEach(t => {
        if (t && t.id) byId.set(String(t.id), JSON.parse(JSON.stringify(t)));
      });
      _customTemplatesCache = Array.from(byId.values());
      if (o.persistLocal !== false) {
        try { localStorage.setItem(CUSTOM_STORE_KEY, JSON.stringify(_customTemplatesCache.slice(0, 40))); } catch (_) {}
      }
    }
    // 2. Replace active Default Template map so shared/opened project's starred defaults activate 1:1 immediately!
    const nextDefs = (s.default_templates && typeof s.default_templates === "object")
      ? JSON.parse(JSON.stringify(s.default_templates))
      : {};
    _defaultTemplateMap = nextDefs;
    if (o.persistLocal !== false) {
      try { localStorage.setItem(DEFAULT_STORE_KEY, JSON.stringify(nextDefs)); } catch (_) {}
    }
    // 3. Apply any Civil NX auto-optimized rebar adjustments from the project
    setAutoOptimizedMap((s.auto_optimized && typeof s.auto_optimized === "object") ? s.auto_optimized : {});
    if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
      try { window.DL_3D.refresh(); } catch (_) {}
    }
    return { default_templates: { ..._defaultTemplateMap }, custom_count: (_customTemplatesCache || []).length };
  }

  function _strideSample(arr, maxN) {
    if (!Array.isArray(arr) || arr.length <= maxN) return Array.isArray(arr) ? arr : [];
    if (maxN <= 1) return [arr[0]];
    const out = [];
    for (let i = 0; i < maxN; i++) {
      out.push(arr[Math.round((i * (arr.length - 1)) / (maxN - 1))]);
    }
    return out;
  }

  function _isCorruptedHalfCustomTpl(t) {
    if (!t || typeof t !== "object") return true;
    const nm = String(t.name || "");
    if (/^Pytest\b|^Test PWD Custom/i.test(nm)) return true;
    const cgs = Array.isArray(t.customGroups3D) ? t.customGroups3D : [];
    const hasSpray = (Array.isArray(t.sprayGroups) && t.sprayGroups.length > 0)
      || (t.studioState && Array.isArray(t.studioState.sprayGroups) && t.studioState.sprayGroups.length > 0)
      || (Array.isArray(t.customSprayGroups) && t.customSprayGroups.length > 0)
      || (t.studioState && Array.isArray(t.studioState.customSprayGroups) && t.studioState.customSprayGroups.length > 0);
    if (!hasSpray && cgs.length) {
      for (const cg of cgs) {
        const polys = Array.isArray(cg && cg.polylines_norm_3d) ? cg.polylines_norm_3d : [];
        if (polys.length >= 12) {
          let minX = 9, maxX = -9, minY = 9, maxY = -9;
          for (const p of polys) {
            if (!Array.isArray(p)) continue;
            for (const pt of p) {
              if (!Array.isArray(pt) || pt.length < 2) continue;
              if (pt[0] < minX) minX = pt[0];
              if (pt[0] > maxX) maxX = pt[0];
              if (pt[1] < minY) minY = pt[1];
              if (pt[1] > maxY) maxY = pt[1];
            }
          }
          if ((minY < -0.35 && maxY < 0.15) || (minX < -0.35 && maxX < 0.15)) return true;
        }
      }
    }
    return false;
  }

  function getCustomTemplates() {
    if (_customTemplatesCache !== null) return _customTemplatesCache;
    try {
      const raw = localStorage.getItem(CUSTOM_STORE_KEY);
      if (!raw) {
        _customTemplatesCache = [];
        return _customTemplatesCache;
      }
      const arr = JSON.parse(raw);
      const filtered = Array.isArray(arr)
        ? arr.filter(t => t && t.id && (t.component || t.comp) && COMPONENT_DEFS[t.component || t.comp] && !_isCorruptedHalfCustomTpl(t)).map(t => ({
            ...t,
            component: t.component || t.comp,
          }))
        : [];
      _customTemplatesCache = filtered;
      if (Array.isArray(arr) && filtered.length !== arr.length) {
        try { localStorage.setItem(CUSTOM_STORE_KEY, JSON.stringify(filtered)); } catch (_) {}
      }
      return _customTemplatesCache;
    } catch (_) {
      _customTemplatesCache = [];
      return _customTemplatesCache;
    }
  }

  function saveCustomTemplates(arr) {
    _customTemplatesCache = (Array.isArray(arr) ? arr : []).filter(t => !_isCorruptedHalfCustomTpl(t));
    // Compact localStorage backup using UNIFORM STRIDE (never .slice(0, 18) which truncates the right half of every span!)
    try {
      const compactForLs = _customTemplatesCache.slice(0, 40).map(t => {
        const cgs = Array.isArray(t.customGroups3D)
          ? t.customGroups3D.map(cg => ({
              ...cg,
              polylines_3d_mm: _strideSample(cg.polylines_3d_mm, 24),
              polylines_norm_3d: _strideSample(cg.polylines_norm_3d, 24),
            }))
          : [];
        return { ...t, customGroups3D: cgs };
      });
      localStorage.setItem(CUSTOM_STORE_KEY, JSON.stringify(compactForLs));
    } catch (_) {}
  }

  async function loadServerTemplates(opts) {
    if (typeof fetch !== "function") return;
    try {
      const r = await fetch("/api/rebar-studio/templates");
      if (!r.ok) return;
      const j = await r.json();
      const srvList = Array.isArray(j.custom_templates) ? j.custom_templates : [];
      const localList = getCustomTemplates();
      const mergedMap = new Map();
      srvList.forEach(t => {
        const ck = t.component || t.comp;
        if (t && t.id && COMPONENT_DEFS[ck] && !_isCorruptedHalfCustomTpl(t)) {
          mergedMap.set(t.id, { ...t, component: ck, custom: true });
        }
      });
      localList.forEach(t => {
        if (t && t.id && !mergedMap.has(t.id) && !_isCorruptedHalfCustomTpl(t)) {
          mergedMap.set(t.id, t);
          // Backfill local-only template up to server quietly
          fetch("/api/rebar-studio/templates", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ template: t }),
          }).catch(() => {});
        }
      });
      _customTemplatesCache = Array.from(mergedMap.values());
      if (j.default_templates && typeof j.default_templates === "object") {
        _defaultTemplateMap = { ...getDefaultTemplates(), ...j.default_templates };
        try { localStorage.setItem(DEFAULT_STORE_KEY, JSON.stringify(_defaultTemplateMap)); } catch (_) {}
      }
      if (j.auto_optimized && typeof j.auto_optimized === "object") {
        _autoOptimizedMap = { ...j.auto_optimized };
      }
      _serverHydrated = true;
      if (!(opts && opts.skip3dRefresh) && window.DL_3D && typeof window.DL_3D.refresh === "function") {
        try { window.DL_3D.refresh(); } catch (_) {}
      }
    } catch (_) {}
  }

  function addCustomTemplate(input, opts = {}) {
    const rawComp = input.component || input.comp || "deck_slab";
    const comp = COMPONENT_DEFS[rawComp] ? rawComp : "deck_slab";
    const pat = ["uniform_straight", "alternate_curtailed", "cranked_45", "continuous_hogging", "staggered_height_cutoff", "band_concentrated"].includes(input.pattern)
      ? input.pattern
      : "alternate_curtailed";
    const dias = Array.isArray(input.allowedDias) && input.allowedDias.length
      ? input.allowedDias.map(Number).filter(d => ALL_DIAS.includes(d)).sort((a, b) => a - b)
      : [12, 16, 20, 25];
    const hasCurt = pat !== "uniform_straight";
    const share = hasCurt ? clamp(Number(input.curtailShare ?? 0.45), 0.15, 0.60) : 0.0;
    const cMin = hasCurt ? clamp(Number(input.cutMin ?? 0.16), 0.08, 0.45) : 0.0;
    const cMax = hasCurt ? clamp(Math.max(cMin + 0.04, Number(input.cutMax ?? 0.32)), 0.12, 0.50) : 0.0;
    const minSp = clamp(Number(input.minSpacingMm || 100), 75, 220);
    const maxSp = clamp(Math.max(minSp + 20, Number(input.maxSpacingMm || 200)), 100, 300);
    const id = input.id || ("CUST-" + Date.now().toString(36).toUpperCase().slice(-5));
    const stComp = input.studioComp || (input.studioState && input.studioState.activeComp) || resolveStudioCompForBridge(comp, null, null);
    const stParams = (input.studioState && input.studioState.params) || null;
    const enrichedCgs = _enrichCustomGroupsNorm(stComp, stParams, input.customGroups3D || []);
    const topSpray = Array.isArray(input.sprayGroups)
      ? JSON.parse(JSON.stringify(input.sprayGroups))
      : ((input.studioState && Array.isArray(input.studioState.sprayGroups)) ? JSON.parse(JSON.stringify(input.studioState.sprayGroups)) : []);
    const topCustomSpray = Array.isArray(input.customSprayGroups)
      ? JSON.parse(JSON.stringify(input.customSprayGroups))
      : ((input.studioState && Array.isArray(input.studioState.customSprayGroups)) ? JSON.parse(JSON.stringify(input.studioState.customSprayGroups)) : []);

    const tpl = {
      id,
      custom: true,
      aiCreated: Boolean(input.aiCreated),
      component: comp,
      comp,
      name: String(input.name || "Custom PWD/IRC Template").trim().slice(0, 72) || ("Custom Template " + id),
      codeRef: String(input.codeRef || "Custom Rule (IRC:112 / IS:2502 Checked)").slice(0, 72),
      pattern: pat,
      curtailShare: share,
      cutMin: cMin,
      cutMax: cMax,
      crankDeg: pat === "cranked_45" ? (Number(input.crankDeg) === 60 ? 60 : 45) : 0,
      hookType: ["90", "135", "180", "straight_ld"].includes(input.hookType) ? input.hookType : "90",
      stirrupZone: input.stirrupZone === "zoned_3" ? "zoned_3" : "uniform",
      allowedDias: dias.length ? dias : [16, 20, 25],
      minSpacingMm: minSp,
      maxSpacingMm: maxSp,
      preferredDiaMm: input.preferredDiaMm || null,
      preferredQty: input.preferredQty || null,
      preferredMode: input.preferredMode || null,
      studioComp: stComp,
      studioState: input.studioState ? JSON.parse(JSON.stringify(input.studioState)) : null,
      customShape3D: Array.isArray(input.customShape3D)
        ? JSON.parse(JSON.stringify(input.customShape3D))
        : ((input.studioState && Array.isArray(input.studioState.customShape3D)) ? JSON.parse(JSON.stringify(input.studioState.customShape3D)) : []),
      sprayGroups: topSpray,
      customSprayGroups: topCustomSpray,
      customGroups3D: enrichedCgs,
      desc: String(input.desc || `Custom ${pat.replace(/_/g, " ")} arrangement (${dias.map(d => "Ø" + d).join("/")}, ${minSp}–${maxSp} mm).`).slice(0, 220),
    };
    const list = getCustomTemplates().filter(t => t.id !== id);
    list.unshift(tpl);
    saveCustomTemplates(list);

    const setAsDef = Boolean(opts && opts.setAsDefault);
    if (setAsDef) {
      setDefaultTemplate(comp, id, true);
    }
    if (typeof fetch === "function" && !(opts && opts.skipServerPersist)) {
      fetch("/api/rebar-studio/templates", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ template: tpl, set_as_default: setAsDef }),
      }).catch(() => {});
    }
    return tpl;
  }

  function deleteCustomTemplate(id) {
    const next = getCustomTemplates().filter(t => t.id !== id);
    saveCustomTemplates(next);
    const defMap = getDefaultTemplates();
    Object.keys(defMap).forEach(ck => {
      if (defMap[ck] === id) setDefaultTemplate(ck, "", false);
    });
    if (typeof fetch === "function") {
      fetch(`/api/rebar-studio/templates/${encodeURIComponent(id)}`, { method: "DELETE" }).catch(() => {});
    }
    if (typeof P !== "undefined" && P && P.rebarTplCfg && typeof P.rebarTplCfg === "object") {
      Object.keys(P.rebarTplCfg).forEach(k => {
        if (P.rebarTplCfg[k] && P.rebarTplCfg[k].templateId === id) {
          P.rebarTplCfg[k].mode = "auto";
          P.rebarTplCfg[k].templateId = "";
        }
      });
    }
    return next;
  }

  function _studioCompOfTpl(t) {
    if (!t || typeof t !== "object") return "";
    return String(t.studioComp || (t.studioState && t.studioState.activeComp) || "").trim();
  }

  function _isCustomEligibleForAuto(t, activeStudioComp) {
    if (!t || typeof t !== "object") return false;
    if (!t.custom) return true;
    if (_isCorruptedHalfCustomTpl(t)) return false;
    const nm = String(t.name || "");
    if (/\b(blank|empty|cleared|near-blank)\b/i.test(nm)) return false;
    const tSc = _studioCompOfTpl(t);
    if (!tSc || (activeStudioComp && tSc !== activeStudioComp)) return false;
    const st = t.studioState && typeof t.studioState === "object" ? t.studioState : null;
    const visLayers = (st && Array.isArray(st.layers)) ? st.layers.filter(l => l && l.visible !== false) : [];
    const rawExtra = Array.isArray(t.customSprayGroups) && t.customSprayGroups.length
      ? t.customSprayGroups
      : (st && Array.isArray(st.customSprayGroups) && st.customSprayGroups.length
        ? st.customSprayGroups
        : (!visLayers.length && Array.isArray(t.sprayGroups) ? t.sprayGroups : []));
    const visExtra = (rawExtra || []).filter(sg => sg && sg.visible !== false);
    const allVis = [...visLayers, ...visExtra];
    if (allVis.length < 2) return false;

    if (tSc === "psci_girder" || tSc === "psc_box_1cell") {
      const hasPt = allVis.some(it => String(it.role || "").toLowerCase() === "pt_tendon" || /pt|parabolic/i.test(String(it.shape || "")));
      if (!hasPt) return false;
    }
    if (["tbeam_3g", "psci_girder", "psc_box_1cell", "cross_girder", "pier_cap", "pier_circ", "pier_rect"].includes(tSc)) {
      const hasShearTie = allVis.some(it => {
        const rl = String(it.role || "").toLowerCase();
        const sh = String(it.shape || "");
        return ["tie", "helix", "stirrup", "diamond_tie", "link"].includes(rl) || /51|77|31|tie|stirrup|helical/i.test(sh);
      });
      if (!hasShearTie) return false;
    }
    return true;
  }

  // Evaluate true 3D Spray steel weight factor of a Custom Template vs Built-in reference at identical main dia/qty
  // so custom secondary/distribution/mouse-drawn bar savings or additions compete 100% fairly in Auto mode!
  function _getCustomSprayWeightFactor(tpl, dem) {
    if (!tpl || !tpl.custom || typeof window === "undefined" || !window.DL_REBAR_SPRAY) return 1.0;
    const S = window.DL_REBAR_SPRAY;
    const sc = (dem && dem._studioComp) || _studioCompOfTpl(tpl);
    if (!sc) return 1.0;
    const refBuilt = BUILTIN_TEMPLATES.find(b => b.studioComp === sc && b.pattern === (tpl.pattern || "alternate_curtailed"))
      || BUILTIN_TEMPLATES.find(b => b.studioComp === sc);
    if (!refBuilt || !refBuilt.studioState) return 1.0;
    try {
      const pRef = refBuilt.defaultParams || (tpl.studioState && tpl.studioState.params) || {};
      const covRef = Number((tpl.studioState && tpl.studioState.cover) || tpl.cover || refBuilt.cover || 45);
      const refDia = (dem && dem.mode === "spacing") ? 16 : 25;
      const refQty = (dem && dem.mode === "spacing") ? 150 : 12;

      const evalNorm = tObj => {
        const st = (tObj && tObj.studioState) || {};
        const lys = Array.isArray(st.layers) ? JSON.parse(JSON.stringify(st.layers)).filter(l => l && l.visible !== false) : [];
        lys.forEach((l, idx) => {
          if (l.role === "main" || (idx === 0 && l.role !== "tie" && l.role !== "haunch")) {
            l.dia = refDia;
            l.altDia = 0;
            l.qty = refQty;
          } else if (l.role === "curtailed" && String(l.mode || "").toLowerCase() === "spacing") {
            l.dia = refDia;
            l.altDia = 0;
            l.qty = refQty;
          }
        });
        const compSgs = lys.length
          ? S.compileLayersToSprayGroups(
              sc, pRef, covRef, lys,
              st.activePattern || tObj.pattern || "uniform_straight",
              st.cutRatio != null ? Number(st.cutRatio) : Number(tObj.cutRatio || 0.20),
              st.stirrupZone || tObj.stirrupZone || "zoned_3"
            )
          : [];
        const rawExtra = Array.isArray(tObj.customSprayGroups) && tObj.customSprayGroups.length
          ? tObj.customSprayGroups
          : (Array.isArray(st.customSprayGroups) && st.customSprayGroups.length
            ? st.customSprayGroups
            : (!lys.length && Array.isArray(tObj.sprayGroups) ? tObj.sprayGroups : []));
        const extraSgs = JSON.parse(JSON.stringify(rawExtra || [])).filter(sg => sg && sg.visible !== false);
        let tunedFirstExtra = false;
        if (!lys.length && extraSgs.length) {
          extraSgs.forEach(sg => {
            const rl = String(sg.role || "").toLowerCase();
            if (!tunedFirstExtra && rl !== "tie" && rl !== "diamond_tie" && rl !== "link" && rl !== "haunch") {
              sg.dia_mm = refDia;
              if (sg.gap) {
                if (sg.gap.mode === "count") sg.gap.count = refQty;
                else sg.gap.gap_mm = refQty;
              }
              tunedFirstExtra = true;
            }
          });
        }
        const allSg = [...compSgs, ...extraSgs];
        if (!allSg.length) return 0;
        const ev3 = S.evaluateSprayGroups3D(sc, pRef, covRef, allSg, 4);
        return Number(ev3 && ev3.total_steel_kg) || 0;
      };

      const wRef = evalNorm(refBuilt);
      const wCust = evalNorm(tpl);
      if (wRef > 1.0 && wCust > 1.0) {
        return clamp(wCust / wRef, 0.55, 2.25);
      }
    } catch (_) {}
    return 1.0;
  }

  // Clone a winning Custom Template in Auto mode with its Auto-selected `diaMm` & `spacingMm` / `count`
  // synced into `studioState.layers`, `customSprayGroups` & `sprayGroups` so 3D, Report & GFC Drawings match 1:1!
  function _applyAutoEvToCustomTemplate(tpl, ev, dem, activeStudioComp) {
    if (!tpl || !ev) return tpl;
    const cloned = JSON.parse(JSON.stringify(tpl));
    const sc = activeStudioComp || _studioCompOfTpl(cloned) || "solid_slab";
    if (!cloned.studioState || typeof cloned.studioState !== "object") {
      cloned.studioState = {
        activeComp: sc,
        cover: cloned.cover || 45,
        activePattern: ev.pattern || cloned.pattern || "uniform_straight",
        cutRatio: ev.cutRatio != null ? ev.cutRatio : (cloned.cutMin || 0.20),
        stirrupZone: cloned.stirrupZone || "zoned_3",
        layers: [],
        customSprayGroups: [],
      };
    }
    const st = cloned.studioState;
    if (ev.cutRatio != null && st.activePattern !== "uniform_straight") {
      st.cutRatio = ev.cutRatio;
      cloned.cutRatio = ev.cutRatio;
    }
    const lys = Array.isArray(st.layers) ? st.layers : [];
    let mainUpdated = false;
    lys.forEach((ly, idx) => {
      if (!ly || ly.visible === false) return;
      const rl = String(ly.role || "").toLowerCase();
      const lMode = String(ly.mode || dem.mode || "spacing").toLowerCase();
      if (!mainUpdated && (rl === "main" || (idx === 0 && rl !== "tie" && rl !== "diamond_tie" && rl !== "link" && rl !== "haunch" && rl !== "cb_long"))) {
        ly.dia = ev.diaMm;
        ly.altDia = 0;
        if (lMode === "spacing" && ev.spacingMm > 0) ly.qty = ev.spacingMm;
        else if (lMode === "count" && ev.count > 0) ly.qty = ev.count;
        mainUpdated = true;
      } else if (rl === "curtailed" && lMode === "spacing" && ev.spacingMm > 0) {
        ly.dia = ev.diaMm;
        ly.altDia = 0;
        ly.qty = ev.spacingMm;
      } else if (rl === "deck_tr" && (sc === "pile_cap" || sc === "open_footing") && lMode === "spacing" && ev.spacingMm > 0) {
        ly.dia = ev.diaMm;
        ly.altDia = 0;
        ly.qty = ev.spacingMm;
      } else if (rl === "tie" && ev.stirrupSupMm > 0) {
        ly.endPitchMm = ev.stirrupSupMm;
        ly.midPitchMm = ev.stirrupMidMm || ev.stirrupSupMm;
        ly.qty = ev.stirrupSupMm;
      }
    });

    const tuneSprayArr = arr => {
      if (!Array.isArray(arr) || !arr.length) return;
      let tunedMainSg = mainUpdated;
      arr.forEach(sg => {
        if (!sg || sg.visible === false) return;
        const rl = String(sg.role || "").toLowerCase();
        if (!tunedMainSg && rl !== "tie" && rl !== "diamond_tie" && rl !== "link" && rl !== "haunch" && rl !== "cb_long") {
          sg.dia_mm = ev.diaMm;
          if (sg.gap) {
            if (sg.gap.mode === "count" && ev.count > 0) sg.gap.count = ev.count;
            else if (ev.spacingMm > 0) sg.gap.gap_mm = ev.spacingMm;
          }
          tunedMainSg = true;
        }
      });
    };
    tuneSprayArr(cloned.customSprayGroups);
    tuneSprayArr(st.customSprayGroups);

    if (typeof window !== "undefined" && window.DL_REBAR_SPRAY) {
      try {
        const S = window.DL_REBAR_SPRAY;
        const pUse = st.params || cloned.defaultParams || {};
        const covUse = Number(st.cover || cloned.cover || 45);
        const compSg = lys.length
          ? S.compileLayersToSprayGroups(
              sc, pUse, covUse, lys,
              st.activePattern || cloned.pattern || "uniform_straight",
              st.cutRatio != null ? Number(st.cutRatio) : 0.20,
              st.stirrupZone || cloned.stirrupZone || "zoned_3"
            )
          : [];
        const extraSg = Array.isArray(cloned.customSprayGroups) && cloned.customSprayGroups.length
          ? cloned.customSprayGroups
          : (Array.isArray(st.customSprayGroups) ? st.customSprayGroups : []);
        if (compSg.length || extraSg.length) {
          const mergedSg = [...compSg, ...extraSg];
          cloned.sprayGroups = mergedSg;
          st.sprayGroups = JSON.parse(JSON.stringify(mergedSg));
        }
      } catch (_) {}
    }
    cloned._autoTunedCustom = true;
    return cloned;
  }

  function getTemplatesForComponent(compKey, studioCompFilter) {
    const sc = String(studioCompFilter || "").trim();
    const builtins = sc
      ? BUILTIN_TEMPLATES.filter(t => t.studioComp === sc)
      : BUILTIN_TEMPLATES.filter(t => (Array.isArray(t.bridgeKeys) ? t.bridgeKeys.includes(compKey) : t.component === compKey));
    const customs = getCustomTemplates().filter(t => {
      const tSc = _studioCompOfTpl(t);
      if (sc) return tSc === sc;
      return t.component === compKey;
    });
    return builtins.concat(customs);
  }

  function isPrimaryDefaultTemplate(tpl) {
    if (!tpl || typeof tpl !== "object" || tpl.custom) return false;
    if (tpl.uiVisibility === "primary_default") return true;
    if (tpl.uiVisibility === "internal_preset") return false;
    if (typeof window !== "undefined" && window.DL_REBAR_PRIMARY_DEFAULT_IDS && typeof window.DL_REBAR_PRIMARY_DEFAULT_IDS.has === "function") {
      return window.DL_REBAR_PRIMARY_DEFAULT_IDS.has(String(tpl.id || ""));
    }
    return Boolean(tpl.isDefault);
  }

  function _extractRebarResolveCtx(compKey, bridgeCtx) {
    const bc = (bridgeCtx && typeof bridgeCtx === "object") ? bridgeCtx : {};
    const pObj = bc.P || ((bc.type || bc.foundAbut || bc.found || bc.rebarTplCfg) ? bc : null) || (typeof P !== "undefined" && P ? P : {});
    const rObj = bc.res || bc.r || (typeof res !== "undefined" && res ? res : {});
    const paramsObj = (bc.params && typeof bc.params === "object") ? bc.params : {};
    let geoObj = bc.geometry_3d || null;
    if (!geoObj && typeof window !== "undefined" && window.DL_3D && typeof window.DL_3D.getLastGeo === "function") {
      try { geoObj = window.DL_3D.getLastGeo(); } catch (_) {}
    }
    let capStepH = Number(bc.capStepH != null ? bc.capStepH : (paramsObj.capStepH != null ? paramsObj.capStepH : 0));
    if (!isFinite(capStepH)) capStepH = 0;
    const pierCapProfile = String(bc.pier_cap_profile || paramsObj.pier_cap_profile || (pObj && pObj.pier_cap_profile) || "").trim().toLowerCase();
    let isSteppedCap = Boolean(bc.is_stepped_cap || capStepH > 10 || pierCapProfile === "stepped");
    if (!isSteppedCap && geoObj && Array.isArray(geoObj.piers)) {
      for (const pr of geoObj.piers) {
        if (!pr) continue;
        const stMm = Math.round(Number(pr.cap_step_m || 0) * 1000);
        if (pr.is_stepped_cap || stMm > 10) {
          isSteppedCap = true;
          if (stMm > capStepH) capStepH = stMm;
        }
      }
    }
    const abFndKind = String(
      bc.foundAbut ||
      (geoObj && Array.isArray(geoObj.abutments) && geoObj.abutments[0] && geoObj.abutments[0].foundation && geoObj.abutments[0].foundation.kind) ||
      (rObj && rObj.ab && rObj.ab.f && rObj.ab.f.kind) ||
      (pObj && (pObj.foundAbut || pObj.af || pObj.found)) ||
      ""
    ).toLowerCase();
    const isPiledAbut = bc.is_piled_abut != null ? Boolean(bc.is_piled_abut) : abFndKind.includes("pile");
    return {
      capStepH,
      pier_cap_profile: pierCapProfile,
      is_stepped_cap: isSteppedCap,
      is_piled_abut: isPiledAbut,
      P: pObj,
      res: rObj,
      geometry_3d: geoObj,
    };
  }

  function getVisibleTemplatesForComponent(compKey, studioComp, bridgeCtx) {
    const ctx = _extractRebarResolveCtx(compKey, bridgeCtx);
    const sc = String(studioComp || "").trim() || resolveStudioCompForBridge(compKey, ctx.res, ctx.P);
    const btNow = String((ctx.P && ctx.P.type) || "").toLowerCase();
    const bcForResolve = (sc === "solid_slab" && btNow === "slab") ? "solid_slab" : compKey;

    const matchingBuiltins = sc
      ? BUILTIN_TEMPLATES.filter(t => t && t.studioComp === sc)
      : BUILTIN_TEMPLATES.filter(t => t && (Array.isArray(t.bridgeKeys) ? t.bridgeKeys.includes(compKey) : t.component === compKey));

    let activeDefaultTpl = null;
    if (matchingBuiltins.length) {
      if (typeof window !== "undefined" && typeof window.DL_REBAR_RESOLVE_ACTIVE_DEFAULT === "function") {
        try {
          const resolved = window.DL_REBAR_RESOLVE_ACTIVE_DEFAULT(bcForResolve, sc, ctx);
          if (resolved && (!sc || resolved.studioComp === sc)) {
            activeDefaultTpl = resolved;
          }
        } catch (_) {}
      }
      if (!activeDefaultTpl) {
        const hit = matchingBuiltins.find(t => isPrimaryDefaultTemplate(t))
          || matchingBuiltins.find(t => t.isDefault)
          || matchingBuiltins[0];
        if (hit) activeDefaultTpl = JSON.parse(JSON.stringify(hit));
      }
    }

    const out = [];
    const seenIds = new Set();
    if (activeDefaultTpl && activeDefaultTpl.id) {
      out.push({ ...activeDefaultTpl, _isActiveDefault: true });
      seenIds.add(String(activeDefaultTpl.id));
    }

    // Back-compat: if a legacy saved project explicitly pinned an older secondary built-in ID as default/manual,
    // include ONLY that pinned legacy template marked "(Legacy Project Default)" without cluttering with other presets.
    const defId = getDefaultTemplateForComp(compKey);
    const cfgEntry = ctx.P && ctx.P.rebarTplCfg && ctx.P.rebarTplCfg[compKey];
    const pinnedManualId = (cfgEntry && (cfgEntry.mode === "manual" || cfgEntry.mode === "default") && cfgEntry.templateId)
      ? resolveTemplateId(cfgEntry.templateId)
      : "";
    [defId, pinnedManualId].filter(Boolean).forEach(pid => {
      if (seenIds.has(String(pid))) return;
      const leg = matchingBuiltins.find(t => t && t.id === pid);
      if (leg) {
        out.push({
          ...JSON.parse(JSON.stringify(leg)),
          isLegacyPinnedDefault: true,
          legacyBadge: "(Legacy Project Default)",
        });
        seenIds.add(String(leg.id));
      }
    });

    const customs = getCustomTemplates().filter(t => {
      const tSc = _studioCompOfTpl(t);
      if (sc) return tSc === sc;
      return t.component === compKey;
    });
    customs.forEach(ct => {
      if (ct && ct.id && !seenIds.has(String(ct.id))) {
        out.push(ct);
        seenIds.add(String(ct.id));
      }
    });
    return out;
  }

  // =========================================================================
  // 4. IRC:112 DEMAND & GEOMETRY EXTRACTOR PER COMPONENT
  // =========================================================================
  function computeComponentDemand(compKey, r, P0) {
    const p = P0 || (r && r.P) || (typeof P !== "undefined" ? P : {});
    const tp = String(p.type || "tbeam");
    const S = (r && r.S) || {};
    const sk = (r && r.sk) || {};
    const fy = p.rebarGrade === "Fe550D" ? 550 : 500;
    const fyd = fy / 1.15;
    const exp = p.exposure || "moderate";
    const W = Math.max(4.5, Number(p.W || 8.5));
    const nS = Math.max(1, Number((r && r.nS) || p.spans || 1));
    const totalLen = Math.max(6, Number((r && r.totals && r.totals.deckArea ? r.totals.deckArea / W : p.total) || p.total || 30));
    const Ls = Math.max(5, Number((r && r.Ls) || totalLen / nS));
    const skewRad = (clamp(Number(p.skewDeg || 0), 0, 45) * PI) / 180;
    const secSkew = 1 / Math.max(0.65, Math.cos(skewRad));

    // Check if Stage-2 Civil NX FEM schedule is available for this bridge type
    const nxRun = window.DL_LAST_NX_RUN && window.DL_LAST_NX_RUN.bridge_type === tp ? window.DL_LAST_NX_RUN : null;
    const nxSched = nxRun && nxRun.rebar_schedule ? nxRun.rebar_schedule : null;

    if (compKey === "deck_slab") {
      const fck = Number(p.fckD || 35);
      const cov = clearCoverMm(exp, false);
      const dsM = tp === "slab"
        ? Math.max(0.45, Number(S.D || 0.75))
        : clamp(Number((p.midasDsOv > 0.12 ? p.midasDsOv : S.ds) || sk.ds || 0.24), 0.18, 0.50);
      const nG = Math.max(2, Math.round(Number((p.midasNgOv >= 2 ? p.midasNgOv : S.nG) || 4)));
      const spG = clamp(Number(S.sp || (W - 1.2) / Math.max(1, nG - 1)), 1.4, 4.5);
      const dEffMm = Math.max(110, dsM * 1000 - cov - 8);
      // Transverse wheel dispersion + dead load bending per 1m width (IRC:6 70R wheel 100 kN w/ impact)
      const wDl = 25 * dsM + 22 * ((Number(p.midasWcMm || 65)) / 1000);
      const Mu_sag = tp === "slab"
        ? (1.35 * wDl * Ls * Ls) / 16
        : 1.35 * ((wDl * spG * spG) / 10) + 1.5 * (18.5 * spG + 14.0);
      const Mu_hog = Mu_sag * 0.92;
      let astReqSpan = calcFlexuralAstMm2(Mu_sag, 1000, dEffMm, fck, fy);
      if (nxSched && nxSched.deck_slab && nxSched.deck_slab.ast_req_mm2_m > 0) {
        astReqSpan = Math.max(astReqSpan * 0.85, Number(nxSched.deck_slab.ast_req_mm2_m));
      }
      const astReqHog = calcFlexuralAstMm2(Mu_hog, 1000, dEffMm, fck, fy);
      const astDist = Math.max(0.20 * astReqSpan, 1.2 * dsM * 1000 * 0.5);
      return {
        compKey, mode: "spacing", fck, fy, covMm: cov,
        memberCount: 1, // whole deck
        spanRunM: totalLen, // longitudinal run of deck
        crossWidthM: W,     // transverse bar length
        baySpanM: spG,
        depthM: dsM,
        dEffMm,
        Mu_kNm: +Mu_sag.toFixed(1),
        Vu_kN: +(2.2 * Mu_sag / Math.max(1.2, spG)).toFixed(1),
        astReqMain: Math.round(astReqSpan), // mm2/m transverse bottom
        astReqTop: Math.round(astReqHog),   // mm2/m transverse top
        astReqDist: Math.round(astDist),    // mm2/m longitudinal
        momentShape: "parabolic",           // M(x)/Mmax = 4*u*(1-u)
        source: nxSched && nxSched.deck_slab ? "MIDAS Civil NX + IRC:112" : "Stage-1 IRC:6 + IRC:112",
      };
    }

    if (compKey === "rcc_girder") {
      const isSlab = tp === "slab";
      const isPT = tp === "psci" || tp === "box" || tp === "extra" || tp === "cs";
      const fck = Number(p.fckG || 40);
      const cov = clearCoverMm(exp, false) + (isSlab ? 0 : 5);
      const D = Math.max(isSlab ? 0.55 : 1.25, Number(S.D || sk.Dd || Ls / 14));
      const dsM = isSlab ? D : clamp(Number(S.ds || 0.24), 0.18, 0.45);
      const nG = isSlab ? 1 : (tp === "box" || tp === "extra" || tp === "cs" ? Math.max(2, (S.cells || 1) + 1) : Math.max(2, Math.round(Number((p.midasNgOv >= 2 ? p.midasNgOv : S.nG) || 4))));
      const bwMm = isSlab ? 1000 : Math.round(clamp(Number(S.bw || (tp === "tbeam" ? 0.36 : 0.32)), 0.24, 0.65) * 1000);
      const bfMm = isSlab ? 1000 : Math.round(Math.min(W / nG, bwMm / 1000 + 1.4) * 1000);
      const dEffMm = Math.max(350, D * 1000 - cov - 28);
      const Mu_raw = Number(S.Mu || (isSlab ? 85 * Ls * 1.1 : 165 * Ls * 1.35));
      const Vu_raw = Number(S.Vu || (4.0 * Mu_raw) / Math.max(6, Ls));
      let astReq = isPT
        ? Math.max(0.0022 * bwMm * dEffMm, calcFlexuralAstMm2(Mu_raw * 0.18, bfMm, dEffMm, fck, fy))
        : calcFlexuralAstMm2(Mu_raw, bfMm, dEffMm, fck, fy);
      if (!isSlab && nxSched && nxSched.main_girder && nxSched.main_girder.ast_req_mm2 > 0) {
        astReq = Math.max(astReq * 0.85, Number(nxSched.main_girder.ast_req_mm2));
      }
      // Shear stirrup demand Asv/s (mm2/mm) per girder web (IRC:112 Cl. 10.3.3, cot theta = 1.5)
      const zV = 0.9 * dEffMm;
      const vRdc = 0.12 * Math.min(2.0, 1 + Math.sqrt(200 / dEffMm)) * Math.pow(100 * 0.012 * fck, 1 / 3) * bwMm * dEffMm * 1e-3; // kN
      const VuSup = Math.max(Vu_raw, vRdc * 1.15);
      const asvPerMmSup = Math.max((0.08 * Math.sqrt(fck) * bwMm) / fy, ((VuSup * 1e3) / (zV * fyd * 1.5)));
      const asvPerMmMid = Math.max((0.08 * Math.sqrt(fck) * bwMm) / fy, asvPerMmSup * 0.48);

      return {
        compKey,
        mode: isSlab ? "spacing" : "count",
        isSlab,
        isPT,
        fck, fy, covMm: cov,
        memberCount: isSlab ? nS : nS * nG,
        girderCountPerSpan: nG,
        spanCount: nS,
        lenM: Ls,
        widthM: isSlab ? W : bwMm / 1000,
        bulbWidthMm: isSlab ? 1000 : Math.round(bwMm * 1.55),
        depthM: D,
        dsM,
        dEffMm,
        Mu_kNm: +Mu_raw.toFixed(0),
        Vu_kN: +Vu_raw.toFixed(0),
        astReqMain: Math.round(astReq), // mm2/m for slab OR mm2 per girder/web
        asvPerMmSup: +asvPerMmSup.toFixed(3),
        asvPerMmMid: +asvPerMmMid.toFixed(3),
        momentShape: "parabolic",
        source: (!isSlab && nxSched && nxSched.main_girder) ? "MIDAS Civil NX + IRC:112" : (isPT ? "IRC:112 Untensioned + Shear (PT Supplement)" : "Stage-1 IRC:6 + IRC:112"),
      };
    }

    if (compKey === "cross_girder") {
      const fck = Number(p.fckG || 35);
      const cov = clearCoverMm(exp, false) + 5;
      const nG = Math.max(3, Math.round(Number((p.midasNgOv >= 2 ? p.midasNgOv : S.nG) || 4)));
      const D = Math.max(1.0, Number(S.D || 1.55) * 0.85);
      const cgBMm = 300;
      const dEff = D * 1000 - cov - 20;
      const nDiagPerSpan = Ls > 24 ? 5 : 4;
      const Mu_cg = 0.22 * Number(S.Mu || 1800) * (W / Math.max(6, Ls));
      const astReq = Math.max(0.002 * cgBMm * dEff, calcFlexuralAstMm2(Mu_cg, cgBMm * 2.2, dEff, fck, fy));
      return {
        compKey, mode: "count", fck, fy, covMm: cov,
        memberCount: nS * nDiagPerSpan,
        lenM: Math.max(4.5, W - 0.8),
        widthM: cgBMm / 1000,
        bulbWidthMm: cgBMm,
        depthM: D,
        dEffMm: dEff,
        Mu_kNm: +Mu_cg.toFixed(0),
        Vu_kN: +((2.4 * Mu_cg) / Math.max(2.0, W / Math.max(2, nG - 1))).toFixed(0),
        astReqMain: Math.round(astReq),
        asvPerMmSup: 0.95,
        asvPerMmMid: 0.55,
        momentShape: "parabolic",
        source: "IRC:112 End & Intermediate Cross-Girder Diaphragm",
      };
    }

    if (compKey === "box_culvert") {
      const fck = Number(p.fckG || 35);
      const cov = clearCoverMm(exp, true);
      const nCells = Math.max(1, Math.round(Number(sk.n || p.spans || 2)));
      const tsM = clamp(Number(sk.ts || 0.45), 0.25, 1.2);
      const tbM = clamp(Number(sk.tb || tsM), 0.28, 1.3);
      const twM = clamp(Number(sk.tw || 0.40), 0.25, 1.1);
      const HcM = clamp(Number(sk.Hc || p.boxH || 3.0), 1.2, 8.0);
      const fillM = Math.max(0, Number(p.cover || 0));
      const cellL = Math.max(2.0, (totalLen - twM) / nCells);
      const wTot = 1.35 * (25 * tsM + 20 * fillM) + 1.5 * (75 / Math.max(1.8, 1.2 + 2 * fillM));
      const Mu_frame = (wTot * cellL * cellL) / 10.5;
      const dEff = tsM * 1000 - cov - 10;
      const astReq = calcFlexuralAstMm2(Mu_frame, 1000, dEff, fck, fy);
      return {
        compKey, mode: "spacing", fck, fy, covMm: cov,
        nCells, tsM, tbM, twM, HcM,
        lenM: totalLen,
        widthM: W * secSkew,
        dEffMm: dEff,
        Mu_kNm: +Mu_frame.toFixed(1),
        Vu_kN: +(wTot * cellL * 0.5).toFixed(1),
        astReqMain: Math.round(astReq),
        momentShape: "parabolic",
        source: "SP:34 + IRC:112 Rigid Box Frame",
      };
    }

    if (compKey === "pier_cap") {
      const fck = Number(p.fckS || 35);
      const cov = clearCoverMm(exp, true);
      const nPiers = Math.max(1, nS - 1);
      const capLenM = (W + 0.4) * secSkew;
      const capWM = clamp(Number((r && r.pier && r.pier.best && r.pier.best.bCap) || 1.6), 1.2, 3.0);
      const capHM = clamp(Number((r && r.pier && r.pier.best && r.pier.best.hCap) || 1.35), 0.95, 2.6);
      const cantM = Math.max(1.2, capLenM * 0.26);
      const Vbrg = Math.max(1400, 38 * Ls * (W / 8.5));
      const Mu_cap = 1.35 * Vbrg * cantM * 0.65;
      const dEff = capHM * 1000 - cov - 16;
      const astReqTop = calcFlexuralAstMm2(Mu_cap, capWM * 1000, dEff, fck, fy);
      const asvPerMm = Math.max((0.08 * Math.sqrt(fck) * capWM * 1000) / fy, (Vbrg * 1.35 * 1e3) / (0.9 * dEff * fyd * 1.4));
      return {
        compKey, mode: "count", fck, fy, covMm: cov,
        memberCount: nPiers,
        lenM: capLenM,
        widthM: capWM,
        bulbWidthMm: Math.round((capWM - 0.14) * 1000),
        depthM: capHM,
        dEffMm: dEff,
        Mu_kNm: +Mu_cap.toFixed(0),
        Vu_kN: +(Vbrg * 1.35).toFixed(0),
        astReqMain: Math.round(astReqTop),
        asvPerMmSup: +asvPerMm.toFixed(3),
        asvPerMmMid: +(asvPerMm * 0.65).toFixed(3),
        momentShape: "cantilever",
        source: "IRC:112 Pier Cap Cantilever + Shear",
      };
    }

    if (compKey === "pier_stem") {
      const fck = Number(p.fckS || 35);
      const cov = clearCoverMm(exp, true) + 10;
      const isPylon = tp === "cs" || tp === "extra" || tp === "susp";
      const nSupports = isPylon ? 2 : Math.max(1, nS - 1);
      const pierBest = (r && r.pier && r.pier.best) || {};
      const pierType = isPylon ? "pylon" : String(p.pier || "circ");
      const colsPerSupport = isPylon ? 2 : (pierType === "multi" ? Math.max(2, Math.round(W / 4.2)) : 1);
      const colDiaM = clamp(Number(pierBest.D || pierBest.t || (isPylon ? 3.2 : 1.5)), 1.0, 6.0);
      const wallLenM = pierType === "wall" ? W * secSkew * 0.85 : colDiaM;
      const HshaftM = clamp(Number((r && r.siteCtx && r.siteCtx.maxPierH) || p.H || (isPylon ? 28 : 8.5)), 4.0, 95.0);
      const AgMm2 = pierType === "wall"
        ? wallLenM * colDiaM * 1e6
        : (isPylon ? colDiaM * (colDiaM * 0.78) * 1e6 : (PI / 4) * colDiaM * colDiaM * 1e6);
      const rhoStage1 = clamp(Number((r && r.pier && r.pier.pm && r.pier.pm.rho) || 0.0115), 0.008, 0.038);
      let astPerShaft = Math.max(0.008 * AgMm2, (rhoStage1 * AgMm2) / Math.max(1, pierType === "multi" ? 1 : 1));
      if (nxSched && nxSched.pier_shaft && nxSched.pier_shaft.ast_req_mm2 > 0) {
        astPerShaft = Math.max(0.008 * AgMm2, Number(nxSched.pier_shaft.ast_req_mm2));
      }
      const perimMm = pierType === "wall"
        ? 2 * (wallLenM + colDiaM) * 1000
        : PI * Math.max(0.6, colDiaM - 0.15) * 1000;
      return {
        compKey, mode: "count", pierType, fck, fy, covMm: cov,
        memberCount: nSupports * colsPerSupport,
        nSupports, colsPerSupport,
        colDiaM, wallLenM,
        bulbWidthMm: Math.round(perimMm),
        lenM: HshaftM + 1.3, // includes starter & cap anchorage
        depthM: colDiaM,
        dEffMm: Math.round(colDiaM * 820),
        Mu_kNm: Math.round(Number(pierBest.cM1 || 2600)),
        Vu_kN: Math.round(Number(pierBest.cN1 || 5800)),
        astReqMain: Math.round(astPerShaft),
        asvPerMmSup: 1.45,
        asvPerMmMid: 0.85,
        momentShape: "cantilever_base",
        source: nxSched && nxSched.pier_shaft ? "MIDAS Civil NX P-M + IRC:SP:114" : "Stage-1 Biaxial P-M + IRC:112 Cl. 16.2",
      };
    }

    if (compKey === "foundation") {
      const fck = Number(p.fckS || 35);
      const cov = 75; // IRC:78 / IRC:112 foundation minimum clear cover
      const fP = (r && r.pier && r.pier.fnd) || (r && r.towerFound) || null;
      const fA = (r && r.ab && r.ab.f) || null;
      const fRef = fP || fA || { kind: "pile", B: 5.4, L: W * secSkew, t: 1.5, n: 6, Dp: 1.2, Ltot: 16 };
      const isPile = fRef.kind === "pile";
      const capBM = clamp(Number(fRef.B || fRef.Bx || 5.2), 2.8, 18.0);
      const capLM = clamp(Number(fRef.Lx || fRef.L || W * secSkew), 5.0, 28.0);
      const capTM = clamp(Number(fRef.t || fRef.d || 1.5), 0.8, 3.6);
      const nFndGroups = (nS > 1 ? (nS - 1) : 0) + 2; // piers + 2 abutments
      const dEff = capTM * 1000 - cov - 16;
      const qNet = isPile ? 420 : Math.max(180, Number((r && r.soilEff && r.soilEff.sbc) || 250));
      const lvCant = Math.max(1.0, capBM * 0.36);
      const Mu_mat = 1.5 * qNet * lvCant * lvCant * 0.5;
      const astReqMat = calcFlexuralAstMm2(Mu_mat, 1000, dEff, fck, fy);
      const Dp = clamp(Number(fRef.Dp || 1.2), 0.8, 2.2);
      const pileLenM = clamp(Number(fRef.Ltot || 16), 8, 45);
      const nPilesPerGroup = isPile ? Math.max(4, Math.round(Number(fRef.nSkew || fRef.n || 6))) : 0;
      const agPileMm2 = (PI / 4) * Dp * Dp * 1e6;
      const astPileMin = 0.004 * agPileMm2; // IRC:78 Cl. 709.3.2 min 0.4% Ag
      return {
        compKey, mode: "spacing", isPile, fck, fy, covMm: cov,
        memberCount: nFndGroups,
        capBM, capLM, capTM,
        Dp, pileLenM,
        totalPiles: nFndGroups * nPilesPerGroup,
        dEffMm: dEff,
        Mu_kNm: +Mu_mat.toFixed(0),
        Vu_kN: Math.round(qNet * capBM),
        astReqMain: Math.round(astReqMat), // mm2/m bottom mat
        astReqPile: Math.round(astPileMin * 1.45), // upper seismic/scour zone pile flexural demand
        astReqPileLower: Math.round(astPileMin),
        momentShape: "cantilever",
        source: isPile ? "IRC:78 Cl. 709 Bored Piles + Cap Strut-Tie" : "IRC:78 Open/Raft Footing Flexure",
      };
    }

    // --- abutment ---
    const fck = Number(p.fckS || 35);
    const cov = clearCoverMm(exp, true) + 10;
    const abWidthM = W * secSkew;
    const HstemM = clamp(Number((r && r.ab && r.ab.H) || p.H || 7.2), 3.2, 16.0);
    const stemThkM = clamp(Number((r && r.ab && r.ab.ts) || Math.max(0.55, HstemM * 0.11)), 0.45, 1.80);
    const dEff = stemThkM * 1000 - cov - 12;
    // Active Ka = 0.31, gamma = 19 kN/m3, live load surcharge = 1.2m (22.8 kPa)
    const Ka = p.abutType === "spill" ? 0.18 : 0.31;
    const Mu_earth = 1.5 * (Ka * 19 * Math.pow(HstemM, 3) / 6 + Ka * 22.8 * Math.pow(HstemM, 2) / 2);
    const astReqEarth = calcFlexuralAstMm2(Mu_earth, 1000, dEff, fck, fy);
    const astReqFront = Math.max(0.0015 * 1000 * dEff, astReqEarth * 0.32);
    return {
      compKey, mode: "spacing", fck, fy, covMm: cov,
      memberCount: 2, // A1 & A2
      widthM: abWidthM,
      lenM: HstemM,
      stemThkM,
      rwLenM: clamp(HstemM * 0.65, 3.0, 8.5),
      dEffMm: dEff,
      Mu_kNm: +Mu_earth.toFixed(0),
      Vu_kN: +((2.8 * Mu_earth) / Math.max(2.5, HstemM)).toFixed(0),
      astReqMain: Math.round(astReqEarth), // mm2/m earth-face base
      astReqSecondary: Math.round(astReqFront),
      momentShape: "cubic_earth", // M(z) proportional to z^3!
      source: "IRC:6 Active Earth + Surcharge + IRC:112",
    };
  }

  // =========================================================================
  // 5. TEMPLATE WEIGHT & SAFETY EVALUATOR + PARAMETRIC OPTIMIZER
  // =========================================================================
  // Computes exact steel weight (kg) & safety verification for one candidate (diaMm, pitchOrCount, cutRatio)
  function evaluateCandidate(tpl, dem, diaMm, pitchOrCount, cutRatio) {
    const aBar = barAreaMm2(diaMm);
    const unitKg = barUnitKgPerM(diaMm);
    const ldM = calcLdMm(diaMm, dem.fck, dem.fy) / 1000;
    const dShiftM = (dem.dEffMm || 300) / 1000;
    const hkEndM = hookExtraPerEndM(tpl.hookType || "90", diaMm, dem.fck, dem.fy);
    const pat = tpl.pattern || "uniform_straight";
    const share = pat === "uniform_straight" ? 0.0 : clamp(Number(tpl.curtailShare || 0.45), 0, 0.65);

    let astProv = 0;
    let spacingMm = null;
    let count = null;
    let clearGapMm = 120;

    if (dem.mode === "spacing") {
      spacingMm = Math.round(pitchOrCount);
      astProv = (1000 / spacingMm) * aBar;
      clearGapMm = spacingMm - diaMm;
    } else {
      count = Math.max(4, Math.round(pitchOrCount));
      astProv = count * aBar;
      const nPerLayer = Math.min(count, Math.max(4, Math.ceil(count / 2)));
      clearGapMm = ((dem.bulbWidthMm || 500) - 2 * dem.covMm) / Math.max(1, nPerLayer - 1) - diaMm;
    }

    // Check 1: Peak ULS flexural demand & practical vibrator clear gap (>= max(dia + 20, 38 mm))
    const peakOk = astProv >= dem.astReqMain * 0.995;
    const gapOk = clearGapMm >= Math.max(diaMm + 18, 36);

    // Check 2: Curtailment / Crank BMD + Tension-Shift (a_l + Ld) safety check per IRC:112 Cl. 15.2.3
    let cutSafe = true;
    const thrFrac = 1 - share;
    const astThrough = astProv * thrFrac;
    if (share > 0.01) {
      if (dem.compKey === "deck_slab") {
        // Transverse bay span spG: cutRatio is fraction from girder face where bottom curtailed/cranked bar stops/bends
        const uEff = clamp(cutRatio + (ldM * 0.5) / Math.max(1.4, dem.baySpanM), 0.05, 0.48);
        const mFracAtCut = pat === "cranked_45" ? (4 * uEff * (1 - uEff) * 0.72) : (4 * uEff * (1 - uEff));
        cutSafe = astThrough >= dem.astReqMain * mFracAtCut * 0.98;
      } else if (dem.compKey === "rcc_girder" || dem.compKey === "box_culvert") {
        // Simply-supported / continuous parabolic envelope: M(x)/Mmax = 4*u*(1-u) evaluated at u = cutRatio + (d + Ld)/L
        const Lref = dem.lenM || 20;
        const uCheck = clamp(cutRatio + (dShiftM + ldM * 0.65) / Lref, 0.05, 0.49);
        const mFrac = 4 * uCheck * (1 - uCheck);
        cutSafe = astThrough >= dem.astReqMain * mFrac * 0.98;
      } else if (dem.compKey === "pier_cap") {
        // Cantilever top hogging decays linearly-to-quadratically toward tip: M(u_from_tip) = u^1.65
        const uFromTip = clamp(cutRatio + ldM / Math.max(2.0, dem.lenM * 0.35), 0.10, 0.85);
        const mFrac = Math.pow(uFromTip, 1.65);
        cutSafe = astThrough >= dem.astReqMain * mFrac * 0.98;
      } else if (dem.compKey === "pier_stem") {
        // Cantilever pier seismic moment from bearing top: M(z_from_top)/M_base = z_from_top / H (evaluated at cut-off + Ld)
        const fracFromTop = clamp(1 - cutRatio + ldM / Math.max(4.0, dem.lenM), 0.20, 0.92);
        const mFrac = Math.max(0.35, fracFromTop * 0.92);
        cutSafe = astThrough >= dem.astReqMain * mFrac * 0.98;
      } else if (dem.compKey === "foundation") {
        // Band-concentrated mat + lower pile cut-off below fixity depth (0.45*Lpile): lower pile needs >= 0.4% Ag
        cutSafe = !dem.isPile || (dem.astReqPile * thrFrac >= dem.astReqPileLower * 0.95);
      } else if (dem.compKey === "abutment") {
        // Cubic active earth + surcharge moment at depth z = (1 - cutRatio)*H + Ld from top: M(z)/M_base ~ (z/H)^2.5
        const zRatioFromTop = clamp(1 - cutRatio + ldM / Math.max(3.2, dem.lenM), 0.20, 0.95);
        const mFrac = Math.pow(zRatioFromTop, 2.35);
        cutSafe = astThrough >= dem.astReqMain * mFrac * 0.98;
      }
    }

    // 3. Exact Component Steel Weight Calculation (kg)
    let weightKg = 0;
    let stirrupSupMm = 150;
    let stirrupMidMm = 150;

    if (dem.compKey === "deck_slab") {
      const nTransPos = Math.ceil((dem.spanRunM * 1000) / spacingMm);
      const lFullU = dem.crossWidthM - 0.08 + 2 * Math.max(0.14, dem.depthM - 0.08) + 2 * hkEndM;
      let wtTrans = 0;
      if (pat === "uniform_straight") {
        // Full bottom U + Full top U at every station
        wtTrans = nTransPos * 2 * lFullU * unitKg;
      } else if (pat === "cranked_45") {
        // 50% straight bottom U + 50% cranked bars (saves ~32% of separate top hogging layer, adds diagonal 0.414*h per girder crossing)
        const nCrankBends = 4;
        const lCrank = dem.crossWidthM - 0.08 + nCrankBends * 0.42 * Math.max(0.12, dem.depthM - 0.09) + 2 * hkEndM;
        const lNomTop = dem.crossWidthM * 0.42; // nominal top continuity / overhang bars where crank isn't present
        wtTrans = nTransPos * ((1 - share) * lFullU + share * lCrank + (1 - share * 0.72) * lFullU * 0.62 + 0.12 * lNomTop) * unitKg;
      } else {
        // Alternate curtailed bottom + concentrated over-girder top strips
        const lCurtBot = dem.crossWidthM * clamp(1 - 0.75 * cutRatio, 0.55, 0.92);
        const lTopHog = dem.crossWidthM * clamp(0.42 + 0.55 * cutRatio + (2 * ldM) / dem.crossWidthM, 0.48, 0.90);
        wtTrans = nTransPos * (((1 - share) * lFullU + share * lCurtBot) + ((1 - share) * lFullU * 0.55 + share * lTopHog)) * unitKg;
      }
      // Longitudinal distribution bars (top + bottom layers, Ø12/Ø10)
      const diaDist = diaMm >= 20 ? 12 : 10;
      const spDist = clamp(Math.floor((barAreaMm2(diaDist) * 1000) / Math.max(180, dem.astReqDist)), 140, 220);
      const nLong = Math.ceil((dem.crossWidthM * 1000) / spDist) * 2;
      const wtLong = nLong * (dem.spanRunM + 0.6) * barUnitKgPerM(diaDist);
      weightKg = wtTrans + wtLong;

    } else if (dem.compKey === "rcc_girder") {
      if (dem.isSlab) {
        const nBarsAcross = Math.ceil((dem.widthM * 1000) / spacingMm);
        const lThr = dem.lenM + 2 * hkEndM;
        const lSec = pat === "uniform_straight"
          ? lThr
          : pat === "cranked_45"
            ? (dem.lenM + 2 * 0.42 * (dem.depthM - 0.10) + 2 * hkEndM)
            : (dem.lenM * clamp(1 - 2 * cutRatio, 0.38, 0.88) + 2 * ldM);
        const wtMainPerSpan = nBarsAcross * ((1 - share) * lThr + share * lSec) * unitKg;
        // Top longitudinal mesh (reduced when cranked_45 provides support top steel!)
        const topMul = pat === "cranked_45" ? 0.52 : 0.82;
        const wtTopAndDist = dem.widthM * dem.lenM * 14.5 * topMul;
        weightKg = dem.spanCount * (wtMainPerSpan + wtTopAndDist);
      } else {
        const nThr = Math.ceil(count * (1 - share));
        const nSec = count - nThr;
        const lThr = dem.lenM + 2 * hkEndM;
        let lSec = lThr;
        let crankShearGain = 0;
        if (pat === "alternate_curtailed") {
          lSec = Math.max(dem.lenM * 0.35, dem.lenM * (1 - 2 * cutRatio) + 2 * (ldM + dShiftM * 0.5));
        } else if (pat === "cranked_45" && nSec > 0) {
          const rise = Math.max(0.4, dem.depthM - dem.dsM - 0.18);
          const sinA = tpl.crankDeg === 60 ? 0.866 : 0.707;
          const diagExtra = 2 * rise * (1 / sinA - 1);
          lSec = dem.lenM + diagExtra + 2 * hkEndM;
          crankShearGain = 0.28; // inclined bars reduce end-zone vertical stirrup demand by ~28%
        }
        const wtMainOne = (nThr * lThr + nSec * lSec) * unitKg;
        // Hanger + web skin bars (2-Ø16 top hangers + 4-Ø12 skin)
        const wtSkinOne = (2 * barUnitKgPerM(16) + 4 * barUnitKgPerM(12)) * (dem.lenM + 0.4);
        // Closed 2-legged Ø12 shear stirrups (uniform vs 3-zone!)
        const aLegs = 2 * barAreaMm2(12); // 226 mm2
        const asvSupEff = dem.asvPerMmSup * (1 - crankShearGain);
        stirrupSupMm = clamp(Math.floor((aLegs / Math.max(0.35, asvSupEff)) / 10) * 10, 90, 200);
        stirrupMidMm = tpl.stirrupZone === "zoned_3"
          ? clamp(Math.floor((aLegs / Math.max(0.25, dem.asvPerMmMid)) / 10) * 10, stirrupSupMm, 260)
          : stirrupSupMm;
        const nStSup = Math.ceil((0.44 * dem.lenM * 1000) / stirrupSupMm);
        const nStMid = Math.ceil((0.56 * dem.lenM * 1000) / stirrupMidMm);
        const lStirrup = 2 * ((dem.widthM || 0.36) + (dem.depthM - 0.10)) + 0.24;
        const wtStOne = (nStSup + nStMid) * lStirrup * barUnitKgPerM(12);
        weightKg = dem.memberCount * (wtMainOne + wtSkinOne + wtStOne);
      }

    } else if (dem.compKey === "cross_girder") {
      const lBar = dem.lenM + 2 * hkEndM;
      const wtLong = (count + Math.max(3, Math.ceil(count * 0.75))) * lBar * unitKg;
      stirrupSupMm = 125;
      stirrupMidMm = tpl.stirrupZone === "zoned_3" ? 175 : 125;
      const nSt = Math.ceil((dem.lenM * 1000) / ((stirrupSupMm + stirrupMidMm) * 0.5));
      const lSt = 2 * ((dem.widthM || 0.30) + (dem.depthM - 0.10)) + 0.24;
      weightKg = dem.memberCount * (wtLong + nSt * lSt * barUnitKgPerM(10));

    } else if (dem.compKey === "box_culvert") {
      const nSlices = Math.ceil((dem.widthM * 1000) / spacingMm);
      const lSlabFull = dem.lenM + 2 * 0.55;
      const lSlabCurt = dem.lenM * clamp(1 - 1.5 * cutRatio, 0.48, 0.86) + 2 * ldM;
      const lAvgSlab = (1 - share) * lSlabFull + share * lSlabCurt;
      // Top outer + inner + Bottom outer + inner + Walls + 45-deg haunches
      const wtSlabs = nSlices * 4 * lAvgSlab * unitKg;
      const wtWalls = nSlices * 2 * (dem.nCells + 1) * (dem.HcM + dem.tsM + dem.tbM + 0.6) * barUnitKgPerM(Math.max(12, diaMm - 4));
      const wtHaunchAndDist = dem.nCells * 4 * nSlices * 1.15 * barUnitKgPerM(16) + dem.widthM * dem.lenM * 16;
      weightKg = wtSlabs + wtWalls + wtHaunchAndDist;

    } else if (dem.compKey === "pier_cap") {
      const nThr = Math.ceil(count * (1 - share));
      const nCurt = count - nThr;
      const lTopFull = dem.lenM + 2 * Math.max(0.35, dem.depthM * 0.55);
      const lTopCurt = dem.lenM * clamp(1 - 1.35 * cutRatio, 0.45, 0.85) + 2 * ldM;
      const nBot = Math.max(4, Math.ceil(count * 0.55));
      const lBot = dem.lenM * 0.92 + 0.6;
      const wtFlex = (nThr * lTopFull + nCurt * lTopCurt + nBot * lBot) * unitKg;
      const aLegs = 4 * barAreaMm2(12); // 4-legged pier cap stirrups
      stirrupSupMm = clamp(Math.floor((aLegs / Math.max(0.5, dem.asvPerMmSup)) / 10) * 10, 90, 180);
      stirrupMidMm = tpl.stirrupZone === "zoned_3" ? Math.min(220, Math.round(stirrupSupMm * 1.45)) : stirrupSupMm;
      const nSt = Math.ceil((0.5 * dem.lenM * 1000) / stirrupSupMm) + Math.ceil((0.5 * dem.lenM * 1000) / stirrupMidMm);
      const lSt = 2 * (dem.widthM + dem.depthM - 0.24) + 0.35;
      weightKg = dem.memberCount * (wtFlex + nSt * lSt * barUnitKgPerM(12));

    } else if (dem.compKey === "pier_stem") {
      const nFull = Math.ceil(count * (1 - share));
      const nCut = count - nFull;
      const lFull = dem.lenM + 2 * hkEndM + 0.35;
      const lCut = Math.max(dem.lenM * 0.45, dem.lenM * clamp(cutRatio + 0.28, 0.45, 0.85) + ldM + hkEndM);
      const wtVert = (nFull * lFull + nCut * lCut) * unitKg;
      // Spiral / confinement ties: plastic hinge zones (top + bottom 1.5*D @ 100mm) vs mid-height (@ 175mm when zoned_3)
      const hHinge = Math.min(dem.lenM * 0.45, 3.0 * dem.colDiaM);
      const hMid = Math.max(0, dem.lenM - hHinge);
      stirrupSupMm = 100;
      stirrupMidMm = tpl.stirrupZone === "zoned_3" ? 180 : 120;
      const nTurns = (hHinge * 1000) / stirrupSupMm + (hMid * 1000) / stirrupMidMm;
      const lTurn = (dem.bulbWidthMm / 1000) + 0.25;
      weightKg = dem.memberCount * (wtVert + nTurns * lTurn * barUnitKgPerM(16));

    } else if (dem.compKey === "foundation") {
      // 2-way Pile Cap / Footing U-Mats
      const bandFac = pat === "band_concentrated" ? 0.84 : 1.0; // band concentration saves ~16% outer strip redundancy
      const nLongBars = Math.ceil((dem.capLM * 1000) / spacingMm);
      const nTransBars = Math.ceil((dem.capBM * 1000) / spacingMm);
      const lLongU = dem.capBM + 2 * Math.min(0.65, dem.capTM - 0.16);
      const lTransU = dem.capLM + 2 * Math.min(0.65, dem.capTM - 0.16);
      // Bottom mat (100% / band) + Top mat (60% shrinkage/strut mat)
      const wtCapOne = (nLongBars * lLongU + nTransBars * lTransU) * (bandFac + 0.58) * unitKg;
      let wtPilesAll = 0;
      if (dem.isPile && dem.totalPiles > 0) {
        const dPileBar = Math.max(20, Math.min(28, diaMm));
        const nPileBars = Math.max(8, Math.ceil(dem.astReqPile / barAreaMm2(dPileBar)));
        const nPFull = Math.ceil(nPileBars * (1 - share));
        const nPCut = nPileBars - nPFull;
        const lPFull = dem.pileLenM + 1.25; // Ld into cap
        const lPCut = pat === "band_concentrated"
          ? Math.max(dem.pileLenM * 0.48, dem.pileLenM * clamp(cutRatio + 0.18, 0.45, 0.80) + ldM + 1.1)
          : lPFull;
        const wtSpiral = ((dem.pileLenM * 1000) / (tpl.stirrupZone === "zoned_3" ? 165 : 130)) * (PI * (dem.Dp - 0.15)) * barUnitKgPerM(12);
        wtPilesAll = dem.totalPiles * ((nPFull * lPFull + nPCut * lPCut) * barUnitKgPerM(dPileBar) + wtSpiral);
      }
      weightKg = dem.memberCount * wtCapOne + wtPilesAll;

    } else {
      // Abutment stem + dirt wall + return walls
      const nEarth = Math.ceil((dem.widthM * 1000) / spacingMm);
      const nFull = Math.ceil(nEarth * (1 - share));
      const nCut = nEarth - nFull;
      const lFull = dem.lenM + 0.95; // heel hook + cap hook
      const lCut = pat === "staggered_height_cutoff"
        ? Math.max(dem.lenM * 0.42, dem.lenM * clamp(1 - cutRatio, 0.42, 0.78) + ldM + 0.65)
        : lFull;
      const wtEarth = (nFull * lFull + nCut * lCut) * unitKg;
      // Front face (Ø16/Ø20) + horizontal binders + dirt wall + 2 return walls
      const dFront = Math.max(12, Math.min(20, diaMm - 4));
      const spFront = clamp(Math.floor((barAreaMm2(dFront) * 1000) / Math.max(220, dem.astReqSecondary)), 140, 220);
      const wtFrontAndBind = Math.ceil((dem.widthM * 1000) / spFront) * (dem.lenM + 0.7) * barUnitKgPerM(dFront)
        + Math.ceil((dem.lenM * 1000) / 180) * 2 * dem.widthM * barUnitKgPerM(12);
      const wtDirtAndReturn = (dem.widthM * 42) + (2 * dem.rwLenM * dem.lenM * 0.65 * 36);
      weightKg = dem.memberCount * (wtEarth + wtFrontAndBind + wtDirtAndReturn);
    }

    const pass = Boolean(peakOk && gapOk && cutSafe);
    return {
      templateId: tpl.id,
      templateName: tpl.name,
      custom: Boolean(tpl.custom),
      pattern: pat,
      curtailShare: share,
      crankDeg: tpl.crankDeg || 0,
      hookType: tpl.hookType || "90",
      stirrupZone: tpl.stirrupZone || "uniform",
      diaMm,
      spacingMm,
      count,
      cutRatio: +cutRatio.toFixed(2),
      ldMm: calcLdMm(diaMm, dem.fck, dem.fy),
      stirrupSupMm,
      stirrupMidMm,
      astReqMm2: dem.astReqMain,
      astProvMm2: Math.round(astProv),
      utilPct: +((dem.astReqMain / Math.max(1, astProv)) * 100).toFixed(1),
      clearGapMm: Math.round(clearGapMm),
      peakOk,
      gapOk,
      cutSafe,
      pass,
      weightKg: Math.round(weightKg),
    };
  }

  // Finds the minimum-weight passing arrangement for a template (or evaluates manual dia/spacing/cutRatio override)
  function optimizeTemplate(tpl, dem, manualOv) {
    const hasManual = manualOv && (manualOv.diaMm > 0 || manualOv.spacingMm > 0 || manualOv.count > 0 || manualOv.cutRatio != null);
    if (hasManual) {
      const dUse = Number(manualOv.diaMm) > 0 ? Number(manualOv.diaMm) : (tpl.allowedDias[Math.floor(tpl.allowedDias.length / 2)] || 20);
      let pcUse;
      if (dem.mode === "spacing") {
        pcUse = Number(manualOv.spacingMm) > 0
          ? clamp(Number(manualOv.spacingMm), 70, 300)
          : clamp(Math.floor((barAreaMm2(dUse) * 1000) / Math.max(1, dem.astReqMain) / 5) * 5, tpl.minSpacingMm || 100, tpl.maxSpacingMm || 220);
      } else {
        pcUse = Number(manualOv.count) > 0
          ? clamp(Math.round(Number(manualOv.count)), 4, 64)
          : Math.max(4, Math.ceil(dem.astReqMain / barAreaMm2(dUse)));
      }
      const cUse = tpl.pattern === "uniform_straight"
        ? 0.0
        : (manualOv.cutRatio != null && manualOv.cutRatio !== "" ? clamp(Number(manualOv.cutRatio), 0.08, 0.50) : +(((tpl.cutMin || 0.16) + (tpl.cutMax || 0.30)) / 2).toFixed(2));
      return evaluateCandidate(tpl, dem, dUse, pcUse, cUse);
    }

    // Parametric Auto-Sweep across all allowed diameters, spacings/counts & cut-off ratios!
    const baseDias = Array.isArray(tpl.allowedDias) && tpl.allowedDias.length ? tpl.allowedDias : [16, 20, 25];
    // K-110: For Custom Templates in Auto mode, merge practical IRC diameters so Auto can freely step up/down Dia as well as Spacing!
    const dias = tpl.custom
      ? Array.from(new Set([...baseDias, ...(dem.mode === "spacing" ? [12, 16, 20, 25] : [16, 20, 25, 28, 32])])).sort((a, b) => a - b)
      : baseDias;
    const customWtFactor = tpl.custom ? _getCustomSprayWeightFactor(tpl, dem) : 1.0;
    const cutCandidates = [];
    if (tpl.pattern === "uniform_straight") {
      cutCandidates.push(0.0);
    } else {
      const rawLo = clamp(Number(tpl.cutMin || 0.14), 0.08, 0.46);
      const lo = tpl.custom ? Math.min(0.14, rawLo) : rawLo;
      const rawHi = clamp(Number(tpl.cutMax || 0.32), lo, 0.50);
      const hi = tpl.custom ? Math.max(0.30, rawHi) : rawHi;
      for (let c = lo; c <= hi + 1e-6; c += 0.02) cutCandidates.push(+c.toFixed(2));
    }

    let bestPass = null;
    let bestFallback = null;

    for (const d of dias) {
      const aB = barAreaMm2(d);
      const pitchList = [];
      if (dem.mode === "spacing") {
        const minSp = tpl.custom
          ? Math.min(90, Math.max(75, Number(tpl.minSpacingMm || 90)))
          : Math.max(75, Number(tpl.minSpacingMm || 95));
        const maxSp = tpl.custom
          ? Math.max(220, Math.min(250, Number(tpl.maxSpacingMm || 220)))
          : Math.min(250, Number(tpl.maxSpacingMm || 220));
        // Include standard Indian site pitches (100/125/150/175/200 mm) first + nearby 5mm steps
        [100, 125, 150, 175, 200].forEach(spStd => {
          if (spStd >= minSp && spStd <= maxSp) pitchList.push(spStd);
        });
        const spExact = Math.floor(((aB * 1000) / Math.max(1, dem.astReqMain)) / 5) * 5;
        for (let sp = minSp; sp <= maxSp; sp += 10) {
          if (!pitchList.includes(sp)) pitchList.push(sp);
        }
        if (spExact >= minSp && spExact <= maxSp && !pitchList.includes(spExact)) {
          pitchList.push(spExact);
          if (spExact - 5 >= minSp && !pitchList.includes(spExact - 5)) pitchList.push(spExact - 5);
        }
      } else {
        const minCnt = dem.compKey === "pier_stem" ? 8 : 4;
        const reqCnt = Math.max(minCnt, Math.ceil(dem.astReqMain / aB));
        // Even counts preferred for symmetric cages!
        const evenReq = reqCnt % 2 === 0 ? reqCnt : reqCnt + 1;
        pitchList.push(reqCnt, evenReq, evenReq + 2);
      }

      for (const pc of pitchList) {
        for (const cr of cutCandidates) {
          const evRaw = evaluateCandidate(tpl, dem, d, pc, cr);
          const ev = tpl.custom && Math.abs(customWtFactor - 1.0) > 0.005
            ? { ...evRaw, weightKg: Math.max(1, Math.round(evRaw.weightKg * customWtFactor)) }
            : evRaw;
          if (ev.pass) {
            if (!bestPass || ev.weightKg < bestPass.weightKg || (ev.weightKg === bestPass.weightKg && ev.utilPct > bestPass.utilPct)) {
              bestPass = ev;
            }
          } else if (!bestFallback || (ev.peakOk && !bestFallback.peakOk) || ev.weightKg < bestFallback.weightKg) {
            bestFallback = ev;
          }
        }
      }
    }

    // If max allowed dia in template was slightly small for extreme spans, try stepping up one diameter from ALL_DIAS so Auto never leaves a component under-reinforced
    if (!bestPass) {
      for (const dExtra of ALL_DIAS) {
        if (dias.includes(dExtra)) continue;
        const aB = barAreaMm2(dExtra);
        const pc = dem.mode === "spacing"
          ? clamp(Math.floor(((aB * 1000) / Math.max(1, dem.astReqMain)) / 5) * 5, 85, 220)
          : Math.max(6, Math.ceil(dem.astReqMain / aB) + (Math.ceil(dem.astReqMain / aB) % 2));
        for (const cr of cutCandidates) {
          const ev = evaluateCandidate(tpl, dem, dExtra, pc, cr);
          if (ev.pass && (!bestPass || ev.weightKg < bestPass.weightKg)) bestPass = ev;
        }
      }
    }

    return bestPass || bestFallback;
  }

  function formatArrangementSummary(ev, dem) {
    if (!ev) return "—";
    const mainStr = dem.mode === "spacing"
      ? `Ø${ev.diaMm} @ ${ev.spacingMm} mm c/c`
      : `${ev.count}–Ø${ev.diaMm}`;
    if (ev.pattern === "uniform_straight") {
      return `${mainStr} (100% Full-Length, ${ev.hookType}° Hooks${ev.stirrupZone === "zoned_3" ? `, Stirrups @ ${ev.stirrupSupMm}/${ev.stirrupMidMm} mm` : ""})`;
    }
    const pct = Math.round(ev.curtailShare * 100);
    if (ev.pattern === "continuous_hogging") {
      return `${mainStr} (Continuous Top Hogging + ${ev.cutRatio > 0 ? `${pct}% Curtailed @ ${ev.cutRatio}·L` : "Full Bottom"}, Ld=${ev.ldMm} mm)`;
    }
    if (ev.pattern === "cranked_45") {
      return `${mainStr} (${100 - pct}% Straight + ${pct}% ${ev.crankDeg || 45}° Cranked @ ${ev.cutRatio}·L, Ld=${ev.ldMm} mm)`;
    }
    if (ev.pattern === "staggered_height_cutoff") {
      return `${mainStr} (${100 - pct}% Full-Height + ${pct}% Cut-Off @ ${ev.cutRatio}·H + Ld ${ev.ldMm} mm)`;
    }
    if (ev.pattern === "band_concentrated") {
      return `${mainStr} (Column/Pile Band Strip + ${pct}% Lower Pile Cut-Off @ ${ev.cutRatio}·Lp)`;
    }
    return `${mainStr} (${100 - pct}% Through + ${pct}% Curtailed @ ${ev.cutRatio}·L + Ld ${ev.ldMm} mm)`;
  }

  // =========================================================================
  // 6. FULL BRIDGE RESOLVER (CALLED BY UI TAB + 3D REBAR VIEWER)
  // =========================================================================
  function resolveForBridge(r, P0) {
    const p = P0 || (r && r.P) || (typeof P !== "undefined" ? P : {});
    const cfgMap = (p && p.rebarTplCfg && typeof p.rebarTplCfg === "object") ? p.rebarTplCfg : {};
    const activeKeys = activeComponentsForBridge(r, p);

    const byComponent = {};
    let totalChosenKg = 0;
    let totalBaselineKg = 0;

    for (const compKey of activeKeys) {
      const def = COMPONENT_DEFS[compKey];
      const dem = computeComponentDemand(compKey, r, p);
      const activeStudioComp = resolveStudioCompForBridge(compKey, r, p);
      dem._studioComp = activeStudioComp;
      const templates = getTemplatesForComponent(compKey, activeStudioComp);
      const allCompTemplates = getTemplatesForComponent(compKey);
      const userCfg = cfgMap[compKey] || { mode: "auto" };

      // Optimize every template (Built-in + User Custom!) in Auto competition
      const ranked = templates.map(tpl => {
        const autoEv = optimizeTemplate(tpl, dem, null);
        return { tpl, ev: autoEv };
      }).filter(x => x.ev);

      ranked.sort((a, b) => {
        if (a.ev.pass !== b.ev.pass) return a.ev.pass ? -1 : 1;
        return a.ev.weightKg - b.ev.weightKg;
      });

      const baselineItem = ranked.find(x => !x.tpl.custom && x.tpl.pattern === "uniform_straight")
        || ranked.find(x => x.tpl.pattern === "uniform_straight")
        || ranked[ranked.length - 1];
      const baselineKg = baselineItem ? baselineItem.ev.weightKg : 1000;

      // K-110: Auto Economical Mode evaluates BOTH verified Built-in templates AND eligible user Custom Templates matching `activeStudioComp`!
      const autoRanked = ranked.filter(x => _isCustomEligibleForAuto(x.tpl, activeStudioComp));
      const autoWinner = autoRanked[0] || ranked[0];
      let chosenTpl = autoWinner ? autoWinner.tpl : templates[0];
      let chosenEv = autoWinner ? autoWinner.ev : null;
      let selMode = "auto";
      const defTplId = getDefaultTemplateForComp(compKey);
      const wantManualId = resolveTemplateId(userCfg.templateId);

      const findTplById = tid => templates.find(t => t.id === tid)
        || allCompTemplates.find(t => t.id === tid)
        || BUILTIN_TEMPLATES.find(t => t.id === tid)
        || getCustomTemplates().find(t => t.id === tid);

      const manualMatchRaw = (userCfg.mode === "manual" || userCfg.mode === "default") && wantManualId
        ? findTplById(wantManualId)
        : null;
      const manualMatchSc = manualMatchRaw ? _studioCompOfTpl(manualMatchRaw) : "";
      const manualMatch = (manualMatchRaw && (!manualMatchSc || manualMatchSc === activeStudioComp))
        ? manualMatchRaw
        : null;

      const defMatchRaw = (userCfg.mode !== "force_auto" && defTplId)
        ? findTplById(defTplId)
        : null;
      const defMatchSc = defMatchRaw ? _studioCompOfTpl(defMatchRaw) : "";
      const defMatch = (defMatchRaw && (!defMatchSc || defMatchSc === activeStudioComp))
        ? defMatchRaw
        : null;

      if (manualMatch) {
        selMode = (defMatch && defMatch.id === manualMatch.id) ? "default" : "manual";
        chosenTpl = manualMatch;
        const prefOv = (!userCfg.customSizing && manualMatch.preferredDiaMm > 0)
          ? {
              diaMm: manualMatch.preferredDiaMm,
              spacingMm: manualMatch.preferredMode === "spacing" ? manualMatch.preferredQty : 0,
              count: manualMatch.preferredMode === "count" ? manualMatch.preferredQty : 0,
            }
          : null;
        const hasCustomNums = userCfg.customSizing && (userCfg.diaMm > 0 || userCfg.spacingMm > 0 || userCfg.count > 0 || userCfg.cutRatio != null);
        chosenEv = optimizeTemplate(manualMatch, dem, hasCustomNums ? userCfg : prefOv);
      } else if (defMatch) {
        // User starred a permanent Default Template (`★ Default`) matching activeStudioComp
        selMode = "default";
        chosenTpl = defMatch;
        const prefOv = defMatch.preferredDiaMm > 0
          ? {
              diaMm: defMatch.preferredDiaMm,
              spacingMm: defMatch.preferredMode === "spacing" ? defMatch.preferredQty : 0,
              count: defMatch.preferredMode === "count" ? defMatch.preferredQty : 0,
            }
          : null;
        chosenEv = optimizeTemplate(defMatch, dem, prefOv);
      } else {
        // K-155/K-158/K-258: Auto-select each component's canonical Shape-Synced Active Default unless user clicked Auto Economical (`force_auto`)!
        const resCtxNow = _extractRebarResolveCtx(compKey, { P: p, res: r });
        const abFndKindNow = String((r && r.ab && r.ab.f && r.ab.f.kind) || p.foundAbut || p.af || p.found || "").toLowerCase();
        const BUILTIN_DEFAULT_BY_STUDIO = {
          tbeam_3g: "TB-01",
          psci_girder: "PI-01",
          composite_steel_girder: "CSG-01",
          psc_box_1cell: "PB-01",
          cross_girder: "CG-01",
          // Girder decks span transversely between girders -> transverse-main deck SL-06; solid-slab bridges keep SL-01.
          solid_slab: ["psci", "tbeam", "splate", "sbox"].includes(String(p.type || "").toLowerCase()) ? "SL-06" : "SL-01",
          box_2cell: "BX-01",
          pier_cap: resCtxNow.is_stepped_cap ? "PC-05" : "PC-01",
          pier_rect: "PR-01",
          pier_circ: "CR-01",
          pile_cap: "PL-01",
          open_footing: "OF-01",
          well_caisson: "WL-01",
          abutment: abFndKindNow.includes("pile") ? "AB-02" : "AB-01",
        };
        let stdDefId = BUILTIN_DEFAULT_BY_STUDIO[activeStudioComp] || "";
        if (typeof window !== "undefined" && typeof window.DL_REBAR_RESOLVE_ACTIVE_DEFAULT === "function") {
          try {
            const bcRes = (activeStudioComp === "solid_slab" && String(p.type || "").toLowerCase() === "slab") ? "solid_slab" : compKey;
            const actRes = window.DL_REBAR_RESOLVE_ACTIVE_DEFAULT(bcRes, activeStudioComp, resCtxNow);
            if (actRes && actRes.id && actRes.studioComp === activeStudioComp) {
              stdDefId = actRes.id;
            }
          } catch (_) {}
        }
        const stdDefEntry = stdDefId ? ranked.find(x => x.tpl && x.tpl.id === stdDefId) : null;

        // Non-destructive MIDAS-NX `auto_optimized` overlay (unless a newly created Custom Template in Auto is even lighter & passes!)
        const autoOptMatch = getAutoOptimizedForComp(compKey, activeStudioComp);
        const autoOptEv = autoOptMatch ? (optimizeTemplate(autoOptMatch, dem, null) || chosenEv) : null;
        const customBeatsAutoOpt = Boolean(
          autoOptMatch &&
          chosenTpl &&
          chosenTpl.custom &&
          chosenEv &&
          chosenEv.pass &&
          autoOptEv &&
          chosenEv.weightKg < autoOptEv.weightKg - 1
        );
        if (autoOptMatch && autoOptMatch.userExplicitDecision) {
          selMode = "auto_optimized";
          chosenTpl = autoOptMatch;
          chosenEv = autoOptEv;
        } else if (stdDefEntry && userCfg.mode !== "force_auto") {
          selMode = "default";
          chosenTpl = stdDefEntry.tpl;
          chosenEv = stdDefEntry.ev;
        } else if (autoOptMatch && !customBeatsAutoOpt) {
          selMode = "auto_optimized";
          chosenTpl = autoOptMatch;
          chosenEv = autoOptEv;
        } else if (chosenTpl && chosenTpl.custom && chosenEv) {
          chosenTpl = _applyAutoEvToCustomTemplate(chosenTpl, chosenEv, dem, activeStudioComp);
        }
      }

      // Apply live in-progress Rebar Studio layer edits non-destructively (1:1 live sync with Main 3D Model!)
      if (
        chosenTpl &&
        userCfg &&
        userCfg.liveStudioState &&
        typeof userCfg.liveStudioState === "object" &&
        (!userCfg.liveStudioState.activeComp || userCfg.liveStudioState.activeComp === activeStudioComp)
      ) {
        const ls = userCfg.liveStudioState;
        const mergedSt = Object.assign({}, chosenTpl.studioState || {}, {
          activeComp: ls.activeComp || activeStudioComp,
          cover: ls.cover != null ? Number(ls.cover) : (chosenTpl.studioState && chosenTpl.studioState.cover),
          activePattern: ls.activePattern || (chosenTpl.studioState && chosenTpl.studioState.activePattern) || chosenTpl.pattern,
          cutRatio: ls.cutRatio != null ? Number(ls.cutRatio) : (chosenTpl.studioState && chosenTpl.studioState.cutRatio),
          stirrupZone: ls.stirrupZone || (chosenTpl.studioState && chosenTpl.studioState.stirrupZone) || chosenTpl.stirrupZone,
          layers: Array.isArray(ls.layers) ? ls.layers : (chosenTpl.studioState && chosenTpl.studioState.layers),
          customSprayGroups: Array.isArray(ls.customSprayGroups) ? ls.customSprayGroups : (chosenTpl.studioState && chosenTpl.studioState.customSprayGroups) || [],
        });
        chosenTpl = Object.assign({}, chosenTpl, {
          cover: mergedSt.cover || chosenTpl.cover,
          pattern: mergedSt.activePattern || chosenTpl.pattern,
          cutRatio: mergedSt.cutRatio != null ? mergedSt.cutRatio : chosenTpl.cutRatio,
          stirrupZone: mergedSt.stirrupZone || chosenTpl.stirrupZone,
          customSprayGroups: mergedSt.customSprayGroups,
          studioState: mergedSt,
          _hasLiveStudioEdits: true,
        });
      }

      const chosenKg = chosenEv ? chosenEv.weightKg : baselineKg;
      totalChosenKg += chosenKg;
      totalBaselineKg += baselineKg;

      byComponent[compKey] = {
        key: compKey,
        studioComp: activeStudioComp,
        def,
        demand: dem,
        mode: selMode,
        defaultTemplateId: defTplId,
        userCfg,
        chosenTpl,
        chosen: chosenEv ? { ...chosenEv, weightKg: chosenKg } : chosenEv,
        summaryText: formatArrangementSummary(chosenEv, dem),
        baselineKg,
        savedKg: baselineKg - chosenKg,
        savedPct: baselineKg > 0 ? +(((baselineKg - chosenKg) / baselineKg) * 100).toFixed(1) : 0,
        ranked: ranked.map(x => {
          const tunedCust = (x.tpl.custom && selMode === "auto" && x.ev)
            ? _applyAutoEvToCustomTemplate(x.tpl, x.ev, dem, activeStudioComp)
            : x.tpl;
          return {
            id: x.tpl.id,
            name: x.tpl.name,
            arrangementTag: x.tpl.arrangementTag || "",
            studioComp: x.tpl.studioComp || activeStudioComp,
            studioState: tunedCust.studioState || null,
            customSprayGroups: tunedCust.customSprayGroups || x.tpl.customSprayGroups || [],
            concreteGrade: x.tpl.concreteGrade || (x.tpl.studioState && x.tpl.studioState.concreteGrade) || "",
            cover: x.tpl.cover || (x.tpl.studioState && x.tpl.studioState.cover) || 0,
            desc: x.tpl.desc || "",
            codeRef: x.tpl.codeRef,
            linkedLspTemplates: Array.isArray(x.tpl.linkedLspTemplates) ? x.tpl.linkedLspTemplates : [],
            lspSheetIds: Array.isArray(x.tpl.lspSheetIds) ? x.tpl.lspSheetIds : [],
            consultantPackId: x.tpl.consultantPackId || "",
            custom: Boolean(x.tpl.custom),
            isDefault: Boolean((defMatch && defMatch.id === x.tpl.id) || (!defMatch && chosenTpl && chosenTpl.id === x.tpl.id && selMode === "default")),
            isBuiltinStd: Boolean(x.tpl.isDefault),
            pattern: x.tpl.pattern,
            ev: x.ev,
            summary: formatArrangementSummary(x.ev, dem),
            deltaPct: baselineKg > 0 ? +(((x.ev.weightKg - baselineKg) / baselineKg) * 100).toFixed(1) : 0,
          };
        }),
      };
    }

    const totalSavedKg = totalBaselineKg - totalChosenKg;
    return {
      bridgeType: String(p.type || "tbeam"),
      activeKeys,
      byComponent,
      totalChosenKg,
      totalChosenMt: +(totalChosenKg / 1000).toFixed(2),
      totalBaselineKg,
      totalBaselineMt: +(totalBaselineKg / 1000).toFixed(2),
      totalSavedKg,
      totalSavedPct: totalBaselineKg > 0 ? +((totalSavedKg / totalBaselineKg) * 100).toFixed(1) : 0,
    };
  }

  // =========================================================================
  // 7. INTERACTIVE "REBAR TEMPLATES" TAB UI + CUSTOM TEMPLATE BUILDER
  // =========================================================================
  let _builderOpen = false;
  let _builderDraft = {
    component: "deck_slab",
    name: "",
    pattern: "alternate_curtailed",
    curtailShare: 0.45,
    cutMin: 0.16,
    cutMax: 0.30,
    crankDeg: 45,
    hookType: "90",
    stirrupZone: "zoned_3",
    allowedDias: [12, 16, 20, 25],
    minSpacingMm: 100,
    maxSpacingMm: 200,
  };

  function patternBadgeLabel(pat) {
    if (pat === "cranked_45") return "45° Cranked (Shape D)";
    if (pat === "alternate_curtailed") return "BMD Curtailed (+Ld)";
    if (pat === "continuous_hogging") return "Continuous Hogging";
    if (pat === "staggered_height_cutoff") return "Staggered Height Cut-Off";
    if (pat === "band_concentrated") return "Band Strip + Pile Cut-Off";
    return "Uniform Full-Length";
  }

  // Exact IS:2502 / SP:34 / IRC:112 2D Vector Bar-Shape Preview Badge for every RCC Component & Template!
  function renderIS2502ShapeBadgeSVG(compKey, tpl) {
    const pat = (tpl && tpl.pattern) || "uniform_straight";
    let mainPaths = "";
    let auxPaths = "";
    let lbl = "IS:2502 Shape C";

    if (compKey === "cross_girder") {
      mainPaths = `<path d="M12,26 L12,38 L116,38 L116,26 M12,20 L12,10 L116,10 L116,20" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>`;
      auxPaths = `<path d="M142,22 L149,13 L147,9 L133,9 L131,12 L131,36 L133,39 L147,39 L149,36 L149,12 L147,9 L140,18" fill="none" stroke="#0284c7" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`;
      lbl = "Cross-Girder C + 135° E";
    } else if (compKey === "box_culvert") {
      // Top U + Bottom Toe U + Inward End-Wall C + 45° Corner Haunches + Straight Curtailment
      mainPaths = `<path d="M16,18 L16,8 L112,8 L112,18" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M10,34 L10,40 L118,40 L118,34" fill="none" stroke="#15803d" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M28,37 L18,37 L18,11 L28,11 M100,37 L110,37 L110,11 L100,11" fill="none" stroke="#0284c7" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`;
      auxPaths = `<path d="M20,20 L26,14 L34,14 M94,14 L102,14 L108,20" fill="none" stroke="#7c3aed" stroke-width="1.6" stroke-linecap="round"/>` +
        (pat === "alternate_curtailed" ? `<line x1="30" y1="13" x2="98" y2="13" stroke="#dc2626" stroke-width="1.6" stroke-dasharray="4 2"/>` : "");
      lbl = pat === "alternate_curtailed" ? "Shape C + A + 45° H" : "Shape C (Inward) + 45° H";
    } else if (pat === "cranked_45") {
      mainPaths = `<path d="M10,20 L10,10 L30,10 L44,34 L84,34 L98,10 L118,10 L118,20" fill="none" stroke="#dc2626" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12,26 L12,38 L116,38 L116,26" fill="none" stroke="#0284c7" stroke-width="1.6" stroke-opacity="0.8" stroke-linecap="round" stroke-linejoin="round"/>`;
      if (compKey === "rcc_girder") {
        auxPaths = `<path d="M142,22 L149,13 L147,9 L133,9 L131,12 L131,36 L133,39 L147,39 L149,36 L149,12 L147,9 L140,18" fill="none" stroke="#0284c7" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`;
        lbl = "Shape D (45°) + 135° E";
      } else {
        lbl = "IS:2502 Shape D (45°)";
      }
    } else if (pat === "alternate_curtailed") {
      // Full-length Shape-C U-bar + Straight Shape-A internal curtailed bar (NO mid-span 90° hook!)
      mainPaths = `<path d="M10,24 L10,36 L118,36 L118,24" fill="none" stroke="#dc2626" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="28" y1="29" x2="100" y2="29" stroke="#dc2626" stroke-width="2" stroke-linecap="round"/>`;
      auxPaths = compKey === "rcc_girder" || compKey === "pier_cap"
        ? `<path d="M142,22 L149,13 L147,9 L133,9 L131,12 L131,36 L133,39 L147,39 L149,36 L149,12 L147,9 L140,18" fill="none" stroke="#0284c7" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`
        : `<line x1="14" y1="11" x2="46" y2="11" stroke="#0284c7" stroke-width="1.8" stroke-linecap="round"/><line x1="82" y1="11" x2="114" y2="11" stroke="#0284c7" stroke-width="1.8" stroke-linecap="round"/>`;
      lbl = compKey === "rcc_girder" || compKey === "pier_cap" ? "Shape C + A + 135° E" : "Shape C + Straight A";
    } else if (pat === "staggered_height_cutoff") {
      // Full-height Stem/Pier L-bar with INWARD top hook + 50% straight mid-height cut-off bar!
      mainPaths = `<path d="M18,39 L38,39 L38,9 L52,9" fill="none" stroke="#15803d" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M66,39 L84,39 L84,21" fill="none" stroke="#dc2626" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>`;
      auxPaths = compKey === "pier_stem"
        ? `<path d="M116,38 L108,34 L128,28 L108,22 L128,16 L108,10 L120,7" fill="none" stroke="#0284c7" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>`
        : `<path d="M106,30 L106,10 L122,10 L122,30 L114,30" fill="none" stroke="#0284c7" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>`;
      lbl = compKey === "pier_stem" ? "Inward Hook + Spiral 135°" : "Shape C/B + Cut-Off + Dirt U";
    } else if (pat === "band_concentrated") {
      // 2-Way Cap U-Mat + Straight Pile Bars (Inward 90° Cap Hook + 50% Lower Cut-Off)
      mainPaths = `<path d="M10,16 L10,24 L74,24 L74,16" fill="none" stroke="#15803d" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M98,41 L98,11 L108,11" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M124,29 L124,11 L114,11" fill="none" stroke="#0284c7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>`;
      lbl = "U-Mat + Inward Pile L";
    } else {
      // Uniform Full-Length Shape-C U-Bar (+ 135° Closed Stirrup / Helix where applicable)
      mainPaths = `<path d="M12,18 L12,10 L114,10 L114,18" fill="none" stroke="#0284c7" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12,26 L12,36 L114,36 L114,26" fill="none" stroke="#dc2626" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>`;
      if (compKey === "rcc_girder" || compKey === "pier_cap") {
        auxPaths = `<path d="M142,22 L149,13 L147,9 L133,9 L131,12 L131,36 L133,39 L147,39 L149,36 L149,12 L147,9 L140,18" fill="none" stroke="#0284c7" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`;
        lbl = "Shape C + Closed 135° E";
      } else if (compKey === "pier_stem" || compKey === "foundation") {
        auxPaths = `<path d="M132,39 L132,11 L142,11 M148,39 L148,11 L138,11" fill="none" stroke="#15803d" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>`;
        lbl = "Shape C + Inward 90° L";
      }
    }

    const wSvg = auxPaths ? 160 : 128;
    return `<div style="display:flex;align-items:center;gap:8px;padding:3px 8px;border:1px solid #cbd5e1;border-radius:6px;background:#ffffff;flex-shrink:0" title="Verified IS:2502 / IRC:112 Bar Shape">
      <svg width="${wSvg}" height="46" viewBox="0 0 ${wSvg} 46" style="display:block">${mainPaths}${auxPaths}</svg>
      <div style="font-size:10.5px;line-height:1.25;color:#334155"><b>IS:2502 Shape</b><br><span class="mono">${esc(lbl)}</span></div>
    </div>`;
  }

  function renderTabHTML(r) {
    const p = (r && r.P) || (typeof P !== "undefined" ? P : {});
    const rep = resolveForBridge(r, p);
    const customList = getCustomTemplates();
    const tpLabel = (typeof TYPES !== "undefined" && TYPES[rep.bridgeType] && TYPES[rep.bridgeType].label) || rep.bridgeType.toUpperCase();

    if (!rep.activeKeys.length) {
      return `<div class="rb-wrap"><div class="rb-hero"><b>No RCC Components Active</b><p>Switch to a bridge with RCC deck, girders, piers, or foundations.</p></div></div>`;
    }

    const savSign = rep.totalSavedKg >= 0 ? `−${(rep.totalSavedKg / 1000).toFixed(2)} MT (${rep.totalSavedPct}% lighter)` : `+${(Math.abs(rep.totalSavedKg) / 1000).toFixed(2)} MT`;

    const builderHTML = _builderOpen ? `
      <div class="rb-builder-card" id="rb-builder-card">
        <div class="rb-builder-hdr">
          <div>
            <b>➕ Create New Custom RCC Rebar Template</b>
            <div class="rb-sub">Define your own PWD / Project detailing arrangement for any RCC component — Auto mode will automatically test its diameters, spacings &amp; cut-off lengths for minimum steel!</div>
          </div>
          <button type="button" class="tbtn" id="rb-close-builder">Close ✕</button>
        </div>
        <div class="rb-form-grid">
          <label>RCC Component
            <select id="rb-b-comp">
              ${Object.values(COMPONENT_DEFS).map(cd => `<option value="${cd.key}" ${_builderDraft.component === cd.key ? "selected" : ""}>${esc(cd.title)}</option>`).join("")}
            </select>
          </label>
          <label>Template Name
            <input type="text" id="rb-b-name" placeholder="e.g. Haryana PWD 50% Cranked Ø16/20" value="${esc(_builderDraft.name)}">
          </label>
          <label>Bar Arrangement Pattern
            <select id="rb-b-pat">
              <option value="alternate_curtailed" ${_builderDraft.pattern === "alternate_curtailed" ? "selected" : ""}>Alternate Curtailed Extra Bars (BMD + Ld)</option>
              <option value="cranked_45" ${_builderDraft.pattern === "cranked_45" ? "selected" : ""}>Alternate 45° / 60° Cranked Bent-Up (IS:2502 Shape D)</option>
              <option value="continuous_hogging" ${_builderDraft.pattern === "continuous_hogging" ? "selected" : ""}>Continuous Multi-Span Heavy Hogging Top</option>
              <option value="staggered_height_cutoff" ${_builderDraft.pattern === "staggered_height_cutoff" ? "selected" : ""}>Staggered Stem / Shaft Height Cut-Off</option>
              <option value="band_concentrated" ${_builderDraft.pattern === "band_concentrated" ? "selected" : ""}>Column / Pile Band Strip + Lower Cage Cut-Off</option>
              <option value="uniform_straight" ${_builderDraft.pattern === "uniform_straight" ? "selected" : ""}>Uniform Full-Length Straight Bars</option>
            </select>
          </label>
          <label>Curtailed / Cranked Bar Share (%)
            <input type="number" id="rb-b-share" min="0" max="60" step="5" value="${Math.round((_builderDraft.curtailShare || 0.45) * 100)}">
          </label>
          <label>Cut-Off / Crank Start Ratio (Min – Max of Span/H)
            <div style="display:flex;gap:6px">
              <input type="number" id="rb-b-cmin" min="0.08" max="0.45" step="0.02" value="${_builderDraft.cutMin}" title="Min cut-off ratio">
              <input type="number" id="rb-b-cmax" min="0.12" max="0.50" step="0.02" value="${_builderDraft.cutMax}" title="Max cut-off ratio">
            </div>
          </label>
          <label>Spacing Bounds (Min mm – Max mm)
            <div style="display:flex;gap:6px">
              <input type="number" id="rb-b-smin" min="75" max="220" step="5" value="${_builderDraft.minSpacingMm}">
              <input type="number" id="rb-b-smax" min="100" max="300" step="10" value="${_builderDraft.maxSpacingMm}">
            </div>
          </label>
          <label>End Hook (IS:2502)
            <select id="rb-b-hook">
              <option value="90" ${_builderDraft.hookType === "90" ? "selected" : ""}>90° Standard L-Bend (12d)</option>
              <option value="135" ${_builderDraft.hookType === "135" ? "selected" : ""}>135° Seismic Hook</option>
              <option value="180" ${_builderDraft.hookType === "180" ? "selected" : ""}>180° Semi-Circular U-Hook</option>
              <option value="straight_ld" ${_builderDraft.hookType === "straight_ld" ? "selected" : ""}>Straight Bond Anchorage (Ld)</option>
            </select>
          </label>
          <label>Shear Stirrup / Spiral Zoning
            <select id="rb-b-stzone">
              <option value="zoned_3" ${_builderDraft.stirrupZone === "zoned_3" ? "selected" : ""}>3-Zone Dense Support / Hinge + Relaxed Mid</option>
              <option value="uniform" ${_builderDraft.stirrupZone === "uniform" ? "selected" : ""}>Uniform Constant Pitch</option>
            </select>
          </label>
        </div>
        <div style="margin-top:8px">
          <div style="font-size:11.5px;font-weight:600;color:#27443a;margin-bottom:4px">Allowed Bar Diameters (Auto sweeps these Ø mm to minimize steel):</div>
          <div class="rb-dia-pills" id="rb-b-dias">
            ${ALL_DIAS.map(d => `<label class="rb-dia-pill"><input type="checkbox" value="${d}" ${_builderDraft.allowedDias.includes(d) ? "checked" : ""}> Ø${d} mm</label>`).join("")}
          </div>
        </div>
        <div class="rb-builder-actions">
          <button type="button" class="dl-autocorrect-btn" id="rb-save-custom-btn">✓ Save Custom Template &amp; Run Economy Check</button>
          ${customList.length ? `<span class="rb-sub">${customList.length} custom template(s) saved on this PC.</span>` : ""}
        </div>
      </div>` : "";

    const cardsHTML = rep.activeKeys.map(ck => {
      const item = rep.byComponent[ck];
      const ev = item.chosen;
      const dem = item.demand;
      const allTpls = getTemplatesForComponent(ck);
      const isMan = item.mode === "manual";
      const customSz = Boolean(isMan && item.userCfg && item.userCfg.customSizing);

      const rowsHTML = item.ranked.map((rk, idx) => {
        const isSel = item.chosenTpl && rk.id === item.chosenTpl.id;
        return `<tr class="${isSel ? "rb-row-sel" : ""}">
          <td><b>${idx === 0 ? "🏆 " : ""}${esc(rk.name)}</b>${rk.custom ? ` <span class="rb-tag-cust">Custom</span>` : ""}<div class="rb-muted">${esc(rk.codeRef)}</div></td>
          <td>${esc(patternBadgeLabel(rk.pattern))}</td>
          <td class="mono">${esc(rk.summary)}</td>
          <td class="n mono">${rk.ev.astProvMm2} / ${rk.ev.astReqMm2}</td>
          <td class="n mono"><b>${(rk.ev.weightKg / 1000).toFixed(2)} MT</b><div class="rb-muted">${rk.deltaPct <= 0 ? rk.deltaPct + "%" : "+" + rk.deltaPct + "%"}</div></td>
          <td>
            <button type="button" class="tbtn rb-use-tpl-btn" data-rb-comp="${ck}" data-rb-use="${rk.id}">${isSel && isMan ? "Selected" : "Use"}</button>
            ${rk.custom ? `<button type="button" class="tbtn rb-del-tpl-btn" data-rb-del="${rk.id}" title="Delete custom template">🗑</button>` : ""}
          </td>
        </tr>`;
      }).join("");

      return `<div class="rb-comp-card ${ev && !ev.pass ? "rb-card-fail" : ""}">
        <div class="rb-comp-top">
          <div>
            <div class="rb-comp-title"><span>${item.def.icon}</span> <b>${esc(item.def.title)}</b>
              <span class="rb-mode-pill ${isMan ? "man" : "auto"}">${isMan ? "MANUAL TEMPLATE" : "AUTO ECONOMICAL #1"}</span>
              ${ev ? `<span class="badge ${ev.pass ? "ok" : "fail"}">${ev.pass ? `PASS · ${ev.utilPct}% Util` : "CHECK CAPACITY / GAP"}</span>` : ""}
            </div>
            <div class="rb-sub">${esc(item.def.subtitle)} · Basis: <b>${esc(dem.source)}</b> (fck M${dem.fck}, ${p.rebarGrade || "Fe500D"}, cover ${dem.covMm} mm)</div>
          </div>
          <div class="rb-wt-box">
            <div class="rb-wt-main">${(ev ? ev.weightKg / 1000 : 0).toFixed(2)} MT <span class="rb-muted">(${ev ? ev.weightKg : 0} kg)</span></div>
            <div class="rb-wt-save ${item.savedKg >= 0 ? "pos" : "neg"}">${item.savedKg >= 0 ? `Saves ${item.savedKg} kg (${item.savedPct}%) vs Uniform` : `+${Math.abs(item.savedKg)} kg vs Uniform`}</div>
          </div>
        </div>

        <div class="rb-chosen-strip" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
          <div style="min-width:220px;flex:1">
            <div><b>Chosen Template:</b> ${esc(item.chosenTpl ? item.chosenTpl.name : "—")}</div>
            <div class="mono" style="margin-top:2px"><b>3D Bar Arrangement:</b> ${esc(item.summaryText)} · <b>Req:</b> ${dem.astReqMain} ${dem.mode === "spacing" ? "mm²/m" : "mm²"} → <b>Prov:</b> ${ev ? ev.astProvMm2 : 0} ${dem.mode === "spacing" ? "mm²/m" : "mm²"}</div>
          </div>
          ${renderIS2502ShapeBadgeSVG(ck, item.chosenTpl)}
        </div>

        <div class="rb-controls-row">
          <label>Selection Mode &amp; Template
            <select data-rb-sel-tpl="${ck}">
              <option value="__auto__" ${!isMan ? "selected" : ""}>⚡ Auto — Pick Most Economical Template &amp; Bar Size</option>
              ${allTpls.map(t => `<option value="${t.id}" ${isMan && item.chosenTpl && item.chosenTpl.id === t.id ? "selected" : ""}>Manual: ${esc(t.name)}${t.custom ? " [Custom]" : ""}</option>`).join("")}
            </select>
          </label>
          ${isMan ? `
            <label style="max-width:170px">Bar Sizing inside Template
              <select data-rb-szmode="${ck}">
                <option value="auto" ${!customSz ? "selected" : ""}>Auto Best Ø &amp; Cut-Off</option>
                <option value="custom" ${customSz ? "selected" : ""}>Manual Ø / Pitch / Length</option>
              </select>
            </label>
            ${customSz ? `
              <label style="max-width:95px">Bar Ø (mm)
                <select data-rb-dia="${ck}">
                  ${ALL_DIAS.map(d => `<option value="${d}" ${(ev && ev.diaMm === d) ? "selected" : ""}>Ø${d}</option>`).join("")}
                </select>
              </label>
              ${dem.mode === "spacing" ? `
                <label style="max-width:115px">Spacing (mm)
                  <input type="number" min="75" max="300" step="5" data-rb-sp="${ck}" value="${ev ? ev.spacingMm : 150}">
                </label>` : `
                <label style="max-width:110px">Bars Count
                  <input type="number" min="4" max="64" step="2" data-rb-cnt="${ck}" value="${ev ? ev.count : 10}">
                </label>`}
              ${item.chosenTpl && item.chosenTpl.pattern !== "uniform_straight" ? `
                <label style="max-width:125px">Cut-Off Ratio
                  <input type="number" min="0.08" max="0.48" step="0.02" data-rb-cut="${ck}" value="${ev ? ev.cutRatio : 0.20}">
                </label>` : ""}
            ` : ""}
          ` : ""}
        </div>

        <details class="rb-rank-details">
          <summary>Compare all ${item.ranked.length} templates tested for ${esc(item.def.title)} (Auto Economy Ranking ▾)</summary>
          <table class="rb-rank-tbl">
            <tr><th>Template</th><th>Arrangement</th><th>Optimal Bar Ø, Pitch &amp; Cut-Off</th><th>Prov / Req</th><th>Steel Weight</th><th>Action</th></tr>
            ${rowsHTML}
          </table>
        </details>
      </div>`;
    }).join("");

    return `<div class="rb-wrap">
      <div class="rb-hero">
        <div class="rb-hero-top">
          <div>
            <div class="rb-eyebrow">IRC:112-2020 · IS:2502 · MORTH / PWD ECONOMICAL REBAR ENGINE</div>
            <h3 style="margin:2px 0 4px">Multi-Template RCC Rebar Optimizer — ${esc(tpLabel)}</h3>
            <div class="rb-sub">In <b>Auto</b> mode, every RCC component tests all templates across bar diameters (Ø10–Ø36), spacings, and BMD + Ld curtailment lengths to choose the lowest-weight valid cage. Non-RCC steel girders are hidden automatically on steel bridges.</div>
          </div>
          <div class="rb-hero-kpis">
            <div class="rb-kpi"><span>Optimized RCC Steel</span><b>${rep.totalChosenMt.toFixed(2)} MT</b></div>
            <div class="rb-kpi"><span>Uniform Baseline</span><b>${rep.totalBaselineMt.toFixed(2)} MT</b></div>
            <div class="rb-kpi rb-kpi-green"><span>Template Economy</span><b>${savSign}</b></div>
          </div>
        </div>
        <div class="rb-hero-btns">
          <button type="button" class="dl-autocorrect-btn" id="rb-open-builder-btn">${_builderOpen ? "▾ Hide Custom Template Builder" : "➕ Add New Custom RCC Template"}</button>
          <button type="button" class="tbtn" id="rb-open-3d-studio-btn" style="border-color:#0284c7;color:#0284c7;font-weight:700">🧊 Open 3D Rebar Studio &amp; 2D GFC DXF</button>
          <button type="button" class="tbtn" id="rb-view-3d-rebar-btn">🔍 View Live in 3D Rebar (Lines)</button>
          <button type="button" class="tbtn" id="rb-reset-all-auto-btn">⚡ Set All Components to Auto Economical</button>
        </div>
      </div>
      ${builderHTML}
      <div class="rb-cards-list">${cardsHTML}</div>
    </div>`;
  }

  function refreshRebarEverywhere() {
    if (typeof autosave === "function") autosave();
    if (typeof keepBody !== "undefined") keepBody = false;
    if (typeof calc === "function") calc();
    if (typeof renderBody === "function") renderBody();
    if (window.DL_3D && typeof window.DL_3D.refresh === "function") {
      try { window.DL_3D.refresh(); } catch (_) {}
    }
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
  }

  function ensureCfgObj(compKey) {
    if (typeof P === "undefined" || !P) return {};
    if (!P.rebarTplCfg || typeof P.rebarTplCfg !== "object") P.rebarTplCfg = {};
    if (!P.rebarTplCfg[compKey]) P.rebarTplCfg[compKey] = { mode: "auto" };
    return P.rebarTplCfg[compKey];
  }

  function bindTabEvents(tb) {
    if (!tb) return;
    const openB = tb.querySelector("#rb-open-builder-btn");
    if (openB) openB.onclick = () => { _builderOpen = !_builderOpen; renderBody(); };
    const closeB = tb.querySelector("#rb-close-builder");
    if (closeB) closeB.onclick = () => { _builderOpen = false; renderBody(); };

    const resetBtn = tb.querySelector("#rb-reset-all-auto-btn");
    if (resetBtn) {
      resetBtn.onclick = () => {
        if (typeof P !== "undefined" && P) P.rebarTplCfg = {};
        refreshRebarEverywhere();
        if (typeof toast === "function") toast("All RCC components reset to Auto Most-Economical Template selection.");
      };
    }

    const openStudioBtn = tb.querySelector("#rb-open-3d-studio-btn");
    if (openStudioBtn) {
      openStudioBtn.onclick = () => {
        if (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.openStudioForBridgeComponent === "function") {
          window.DL_REBAR_STUDIO.openStudioForBridgeComponent("rcc_girder");
        }
      };
    }

    const view3dBtn = tb.querySelector("#rb-view-3d-rebar-btn");
    if (view3dBtn) {
      view3dBtn.onclick = () => {
        if (window.DL_3D && typeof window.DL_3D.setViewMode === "function") {
          window.DL_3D.setViewMode("3d");
          const st = window.DL_3D.getState && window.DL_3D.getState();
          if (st && !st.showRebar) {
            const bReb = document.getElementById("dl-3d-rebar");
            if (bReb) bReb.click();
          }
          if (st && !st.xray) {
            const bXr = document.getElementById("dl-3d-xray");
            if (bXr) bXr.click();
          }
          if (window.DL_3D.refresh) window.DL_3D.refresh();
        }
        const sk = document.getElementById("dl-3d-panel") || document.getElementById("sketch") || document.querySelector(".sketchbox");
        if (sk) sk.scrollIntoView({ behavior: "smooth", block: "center" });
        if (typeof toast === "function") toast("Switched top viewport to 3D Rebar (Lines) synced with your chosen RCC templates!");
      };
    }

    const saveCustBtn = tb.querySelector("#rb-save-custom-btn");
    if (saveCustBtn) {
      saveCustBtn.onclick = () => {
        const comp = (tb.querySelector("#rb-b-comp") || {}).value || "deck_slab";
        const name = (tb.querySelector("#rb-b-name") || {}).value || "";
        const pat = (tb.querySelector("#rb-b-pat") || {}).value || "alternate_curtailed";
        const sharePct = Number((tb.querySelector("#rb-b-share") || {}).value || 45);
        const cmin = Number((tb.querySelector("#rb-b-cmin") || {}).value || 0.16);
        const cmax = Number((tb.querySelector("#rb-b-cmax") || {}).value || 0.30);
        const smin = Number((tb.querySelector("#rb-b-smin") || {}).value || 100);
        const smax = Number((tb.querySelector("#rb-b-smax") || {}).value || 200);
        const hook = (tb.querySelector("#rb-b-hook") || {}).value || "90";
        const stzone = (tb.querySelector("#rb-b-stzone") || {}).value || "zoned_3";
        const dias = Array.from(tb.querySelectorAll("#rb-b-dias input:checked")).map(el => Number(el.value));

        const created = addCustomTemplate({
          component: comp,
          name: name || `Custom ${COMPONENT_DEFS[comp].title} (${patternBadgeLabel(pat)})`,
          pattern: pat,
          curtailShare: sharePct / 100,
          cutMin: cmin,
          cutMax: cmax,
          hookType: hook,
          stirrupZone: stzone,
          allowedDias: dias.length ? dias : [12, 16, 20, 25],
          minSpacingMm: smin,
          maxSpacingMm: smax,
        });
        _builderDraft.component = comp;
        _builderDraft.name = "";
        _builderOpen = false;
        // Select newly created custom template or leave in Auto if user wants — let's keep Auto if it wins, or select it so user immediately sees their new template active!
        const cObj = ensureCfgObj(comp);
        cObj.mode = "manual";
        cObj.templateId = created.id;
        cObj.customSizing = false;
        refreshRebarEverywhere();
        if (typeof toast === "function") toast(`Added custom RCC template "${created.name}" and synced to 3D Rebar!`);
      };
    }

    tb.querySelectorAll("[data-rb-sel-tpl]").forEach(sel => {
      sel.onchange = () => {
        const ck = sel.dataset.rbSelTpl;
        const val = sel.value;
        const cObj = ensureCfgObj(ck);
        if (val === "__auto__") {
          cObj.mode = "auto";
          cObj.templateId = "";
          cObj.customSizing = false;
        } else {
          cObj.mode = "manual";
          cObj.templateId = val;
          cObj.customSizing = false;
        }
        refreshRebarEverywhere();
      };
    });

    tb.querySelectorAll("[data-rb-szmode]").forEach(sel => {
      sel.onchange = () => {
        const ck = sel.dataset.rbSzmode;
        const cObj = ensureCfgObj(ck);
        cObj.customSizing = sel.value === "custom";
        if (!cObj.customSizing) {
          delete cObj.diaMm; delete cObj.spacingMm; delete cObj.count; delete cObj.cutRatio;
        }
        refreshRebarEverywhere();
      };
    });

    tb.querySelectorAll("[data-rb-dia]").forEach(el => {
      el.onchange = () => { ensureCfgObj(el.dataset.rbDia).diaMm = Number(el.value); refreshRebarEverywhere(); };
    });
    tb.querySelectorAll("[data-rb-sp]").forEach(el => {
      el.onchange = () => { ensureCfgObj(el.dataset.rbSp).spacingMm = Number(el.value); refreshRebarEverywhere(); };
    });
    tb.querySelectorAll("[data-rb-cnt]").forEach(el => {
      el.onchange = () => { ensureCfgObj(el.dataset.rbCnt).count = Number(el.value); refreshRebarEverywhere(); };
    });
    tb.querySelectorAll("[data-rb-cut]").forEach(el => {
      el.onchange = () => { ensureCfgObj(el.dataset.rbCut).cutRatio = Number(el.value); refreshRebarEverywhere(); };
    });

    tb.querySelectorAll("[data-rb-use]").forEach(btn => {
      btn.onclick = () => {
        const ck = btn.dataset.rbComp;
        const cObj = ensureCfgObj(ck);
        cObj.mode = "manual";
        cObj.templateId = btn.dataset.rbUse;
        cObj.customSizing = false;
        refreshRebarEverywhere();
      };
    });

    tb.querySelectorAll("[data-rb-del]").forEach(btn => {
      btn.onclick = () => {
        deleteCustomTemplate(btn.dataset.rbDel);
        refreshRebarEverywhere();
        if (typeof toast === "function") toast("Custom RCC template deleted.");
      };
    });
  }

  function registerTab() {
    if (typeof TABS !== "undefined" && Array.isArray(TABS)) {
      if (!TABS.some(t => t && t[0] === "rebar_tpl")) {
        const midasIdx = TABS.findIndex(t => t && t[0] === "midas");
        if (midasIdx >= 0) TABS.splice(midasIdx, 0, ["rebar_tpl", "Rebar Templates"]);
        else TABS.push(["rebar_tpl", "Rebar Templates"]);
        if (typeof renderTabs === "function") renderTabs();
      }
    }
  }

  window.DL_REBAR = {
    COMPONENT_DEFS,
    BUILTIN_TEMPLATES,
    LEGACY_TEMPLATE_ALIASES,
    resolveTemplateId,
    resolveStudioCompForBridge,
    activeComponentsForBridge,
    getCustomTemplates,
    addCustomTemplate,
    deleteCustomTemplate,
    loadServerTemplates,
    getDefaultTemplates,
    getDefaultTemplateForComp,
    setDefaultTemplate,
    exportProjectRebarState,
    applyProjectRebarState,
    getAutoOptimizedTemplates,
    getAutoOptimizedForComp,
    setAutoOptimizedMap,
    clearAutoOptimized,
    getTemplatesForComponent,
    getVisibleTemplatesForComponent,
    isPrimaryDefaultTemplate,
    computeComponentDemand,
    optimizeTemplate,
    resolveForBridge,
    renderTabHTML,
    bindTabEvents,
    registerTab,
  };
  window.DL_REBAR_TEMPLATES = window.DL_REBAR;

  if (typeof document !== "undefined") {
    const bootRebar = () => {
      registerTab();
      loadServerTemplates();
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bootRebar);
    else bootRebar();
  }
})();
