/**
 * Design Line Smart Bridge — Full-Page Custom Drawing Sheet Studio & Sheet Groups Composer (v6.29.0 — K-100)
 *
 * Features:
 *  - Dedicated Full-Page CAD Sheet Layout Studio with smooth cursor-centered Zoom (25%-400%),
 *    Space/Middle-Mouse/Hand Pan, Live mm Rulers, Grid Snap (5/10/25 mm), and Magnetic Alignment Guides.
 *  - Interactive Mouse Box Drawing (click-drag rectangle), Drag-to-Move, 8-Handle Resize, Undo/Redo,
 *    Align/Match tools, and 8 Consultant Box Types (Live 3D/Rebar CAD View, IS:2502 BBS Table, BOQ Table,
 *    Salient Data Table, General Notes, IRC:112 Ast Scorecard, Formal Title Block, Custom Note + North Arrow).
 *  - Existing Default GAD-1 / GAD-2 / SH03..SH07 sheets are 100% editable (with 1-click Reset to Default).
 *  - Strict Bridge-Type Scoping: Templates & Groups belong to ONE specific Bridge Type (never mixed globally),
 *    with explicit "Clone & Customize for Another Bridge Type" auto-remapping.
 *  - Sheet Groups (Drawing Sets): Organize sheets into ordered sets and generate/download collectively as
 *    1 Combined Multi-Page Vector PDF Book + Complete AutoCAD R2018 DXF/PDF/BBS ZIP Pack!
 */
(() => {
  "use strict";

  const BOX_KIND_META = {
    cad_view:      { icon: "📐", label: "Bridge CAD View",    accent: "#2563eb", bg: "rgba(37,99,235,0.07)" },
    bbs_table:     { icon: "📋", label: "IS:2502 BBS Table",  accent: "#7c3aed", bg: "rgba(124,58,237,0.07)" },
    boq_table:     { icon: "📊", label: "BOQ / Quantities",   accent: "#0d9488", bg: "rgba(13,148,136,0.07)" },
    salient_table: { icon: "📑", label: "Salient Features",   accent: "#0369a1", bg: "rgba(3,105,161,0.07)" },
    general_notes: { icon: "📝", label: "General Notes",      accent: "#b45309", bg: "rgba(180,83,9,0.07)" },
    ast_scorecard: { icon: "🛡", label: "IRC:112 Scorecard",  accent: "#15803d", bg: "rgba(21,128,61,0.07)" },
    titleblock:    { icon: "🏷", label: "Title Block",        accent: "#0f172a", bg: "rgba(15,23,42,0.08)" },
    custom_text:   { icon: "📌", label: "Custom Note / North",accent: "#475569", bg: "rgba(71,85,105,0.07)" },
  };

  const COMPONENT_OPTIONS = [
    { id: "psci_girder",   label: "PSC Precast I-Girder + PT" },
    { id: "tbeam_3g",      label: "RCC T-Beam / Steel Composite" },
    { id: "psc_box_1cell", label: "PSC Single-Cell Box Girder" },
    { id: "solid_slab",    label: "Solid / PSC Slab & Barrier" },
    { id: "cross_girder",  label: "Cross-Girder / Diaphragm" },
    { id: "box_2cell",     label: "Multi-Cell RCC Box Culvert" },
    { id: "pier_cap",      label: "Pier Cap (Cantilever)" },
    { id: "pier_circ",     label: "Circular Pier Column" },
    { id: "pier_rect",     label: "Wall / Rectangular Pier" },
    { id: "pile_cap",      label: "Pile Cap & Bored Piles" },
    { id: "open_footing",  label: "Open / Raft Footing" },
    { id: "well_caisson",  label: "Circular Well Caisson" },
    { id: "abutment",      label: "Abutment & Dirt Wall" },
  ];

  const SCOPE_OPTIONS = [
    { id: "full_bridge_assembly", label: "Full Active Bridge Assembly" },
    { id: "single_component",     label: "Single Bridge Component" },
    { id: "pier_assembly",        label: "Pier Assembly (Cap + Column + Fnd)" },
    { id: "super_pier_assembly",  label: "Superstructure + Pier Junction" },
    { id: "abutment_assembly",    label: "Abutment + Foundation Assembly" },
    { id: "custom",               label: "Custom Multi-Component Mix" },
  ];

  const VIEW_OPTIONS = [
    { id: "elevation",               label: "Longitudinal Elevation" },
    { id: "plan",                    label: "Top Plan View" },
    { id: "cross_section",           label: "Cross-Section (at Station)" },
    { id: "longitudinal_section",    label: "Longitudinal Section (Cut X)" },
    { id: "side_view",               label: "Side / End View" },
    { id: "horizontal_plan_section", label: "Horizontal Plan Cut (at Z)" },
  ];

  const SCALE_DENOMS = [20, 25, 30, 40, 50, 75, 100, 125, 150, 200, 250];

  const PAPER_PRESETS = {
    A0: { w: 1189, h: 841 },
    A1: { w: 841,  h: 594 },
    A2: { w: 594,  h: 420 },
    A3: { w: 420,  h: 297 },
    A4: { w: 297,  h: 210 },
  };

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function uid(prefix) {
    return `${prefix}_${Math.random().toString(36).slice(2, 8)}`;
  }

  // The Stage-1 state `P` is a top-level `let` in the main page script, so it is NOT a `window` property.
  function liveP() {
    try { if (typeof P === "object" && P) return P; } catch (_) {}
    return (typeof window.P === "object" && window.P) ? window.P : null;
  }

  function detectActiveBridgeType() {
    try {
      const pLive = liveP();
      if (pLive && pLive.type) {
        return String(pLive.type).toLowerCase().trim();
      }
      if (window.DL_3D && typeof window.DL_3D.extractCanonicalGeometry === "function") {
        const g = window.DL_3D.extractCanonicalGeometry();
        if (g && g.bridge_type) return String(g.bridge_type).toLowerCase().trim();
      }
    } catch (_) {}
    return "psci";
  }

  function buildLiveBridgePayload() {
    let bridge_params = {};
    let geometry_3d = {};
    let rebar_templates = {};
    try {
      const pLive = liveP();
      if (pLive) bridge_params = deepClone(pLive);
    } catch (_) {}
    try {
      if (window.DL_3D && typeof window.DL_3D.extractCanonicalGeometry === "function") {
        geometry_3d = window.DL_3D.extractCanonicalGeometry() || {};
      }
    } catch (_) {}
    try {
      if (window.DL_BRIDGE && typeof window.DL_BRIDGE.getActiveRebarTemplates === "function") {
        rebar_templates = window.DL_BRIDGE.getActiveRebarTemplates() || {};
      } else if (window.DL_REBAR && typeof window.DL_REBAR.resolveForBridge === "function") {
        const rb = window.DL_REBAR.resolveForBridge(bridge_params, geometry_3d);
        if (rb && rb.byComponent) {
          Object.entries(rb.byComponent).forEach(([k, v]) => {
            if (v && v.chosenTpl) rebar_templates[k] = v.chosenTpl;
          });
        }
      }
    } catch (_) {}
    let cad_settings = null;
    try {
      if (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.get === "function") {
        cad_settings = window.DL_CAD_SETTINGS.get();
      }
    } catch (_) {}
    return { bridge_params, geometry_3d, rebar_templates, cad_settings };
  }

  async function apiJson(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const text = await res.text();
    let data = null;
    try { data = JSON.parse(text); } catch (_) {}
    if (!res.ok) {
      const msg = (data && (data.detail || data.error)) || text || `HTTP ${res.status}`;
      throw new Error(msg);
    }
    return data;
  }

  function notify(msg, isErr = false) {
    if (typeof window.toast === "function") {
      window.toast(msg, isErr);
      return;
    }
    console[isErr ? "error" : "log"]("[SheetStudio]", msg);
  }

  // =========================================================================
  // STUDIO STATE
  // =========================================================================
  const st = {
    bridgeType: "psci",
    bridgeMeta: { label: "PSC I-Girder Bridge", short: "PSC I-Girder", super_comp: "psci_girder" },
    bridgeTypesMeta: {},
    otherBridgeCatalog: [],
    sheets: [],
    groups: [],
    savedCuts: [],

    activeSheetId: null,
    activeSheet: null, // live editable copy
    dirty: false,
    selectedBoxId: null,
    activeGroupId: null,
    leftTab: "sheets", // "sheets" | "groups"
    showOtherBridges: false,

    // Canvas Navigation & Drawing Tools
    tool: "select", // "select" | "draw" | "pan"
    drawKind: "cad_view",
    zoom: 1.0, // px per mm multiplied by base fit
    pxPerMm: 1.0, // computed actual px per mm on screen!
    panX: 36,
    panY: 32,
    snapMm: 5,
    showRulers: true,
    showGrid: true,

    // Live CAD Preview overlay
    previewResult: null,
    showPreviewOverlay: false,
    previewOpacity: 0.92,
    hideBoxesOverPreview: false,
    rendering: false,

    // Group Build Result
    groupResult: null,
    groupRendering: false,

    // Undo / Redo Stacks (snapshots of activeSheet.boxes)
    undoStack: [],
    redoStack: [],

    // Drag / Resize / Draw transient state
    dragOp: null,
    snapGuides: [], // [{axis: 'x'|'y', mm: number}]
    cursorMm: { x: 0, y: 0, inside: false },
    spaceDown: false,

    // Clone Modal
    cloneModal: null, // { mode: 'sheet'|'group', sourceId, sourceName, sourceBt }
    pendingOpenSheetId: null,
    hostEl: null,
    loadedForBt: null,
  };

  function pushUndo() {
    if (!st.activeSheet) return;
    st.undoStack.push(deepClone(st.activeSheet.boxes));
    if (st.undoStack.length > 40) st.undoStack.shift();
    st.redoStack = [];
    st.dirty = true;
  }

  function doUndo() {
    if (!st.activeSheet || !st.undoStack.length) return;
    st.redoStack.push(deepClone(st.activeSheet.boxes));
    st.activeSheet.boxes = st.undoStack.pop();
    st.dirty = true;
    renderCanvasOnly();
    renderInspectorOnly();
    updateTopDirtyBadge();
  }

  function doRedo() {
    if (!st.activeSheet || !st.redoStack.length) return;
    st.undoStack.push(deepClone(st.activeSheet.boxes));
    st.activeSheet.boxes = st.redoStack.pop();
    st.dirty = true;
    renderCanvasOnly();
    renderInspectorOnly();
    updateTopDirtyBadge();
  }

  function snapVal(v) {
    if (!st.snapMm || st.snapMm <= 0) return Math.round(v * 2) / 2;
    return Math.round(v / st.snapMm) * st.snapMm;
  }

  function getSelectedBox() {
    if (!st.activeSheet || !st.selectedBoxId) return null;
    return (st.activeSheet.boxes || []).find(b => b.id === st.selectedBoxId) || null;
  }

  function selectSheet(sheetId, skipFit = false) {
    const found = st.sheets.find(s => s.id === sheetId) || st.sheets[0];
    if (!found) {
      st.activeSheetId = null;
      st.activeSheet = null;
      st.selectedBoxId = null;
      return;
    }
    st.activeSheetId = found.id;
    st.activeSheet = deepClone(found);
    st.selectedBoxId = (st.activeSheet.boxes && st.activeSheet.boxes[0]) ? st.activeSheet.boxes[0].id : null;
    st.undoStack = [];
    st.redoStack = [];
    st.dirty = false;
    st.previewResult = null;
    st.showPreviewOverlay = false;
    if (!skipFit) {
      requestAnimationFrame(() => fitSheetToViewport());
    }
  }

  async function loadCatalogForBridge(bt, preferredSheetNoOrId = null) {
    const targetBt = String(bt || detectActiveBridgeType() || "psci").toLowerCase().trim();
    const data = await apiJson(`/api/stage3/custom-sheets?bridge_type=${encodeURIComponent(targetBt)}`);
    st.bridgeType = data.bridge_type;
    st.bridgeMeta = data.bridge_meta || st.bridgeMeta;
    st.bridgeTypesMeta = data.bridge_types_meta || {};
    st.otherBridgeCatalog = data.other_bridge_catalog || [];
    st.sheets = data.sheets || [];
    st.groups = data.groups || [];
    st.loadedForBt = st.bridgeType;

    // Also load saved mouse cutting planes so user can place any Named Cut into a box!
    try {
      const cRes = await apiJson("/api/stage3/section-cuts");
      st.savedCuts = (cRes && cRes.cuts) || [];
    } catch (_) {
      st.savedCuts = [];
    }

    if (!st.activeGroupId || !st.groups.some(g => g.id === st.activeGroupId)) {
      st.activeGroupId = st.groups[0] ? st.groups[0].id : null;
    }

    let pickId = null;
    if (preferredSheetNoOrId) {
      const m = st.sheets.find(s => s.id === preferredSheetNoOrId || s.sheet_no === preferredSheetNoOrId || s.source_builtin_id === preferredSheetNoOrId);
      if (m) pickId = m.id;
    }
    if (!pickId && st.activeSheetId && st.sheets.some(s => s.id === st.activeSheetId)) {
      pickId = st.activeSheetId;
    }
    if (!pickId && st.sheets[0]) {
      pickId = st.sheets[0].id;
    }
    selectSheet(pickId);
  }

  // =========================================================================
  // VIEWPORT ZOOM & PAN MATH (TRUE CURSOR-CENTERED CAD ZOOM!)
  // =========================================================================
  function getViewportRect() {
    const vp = document.getElementById("cs-viewport");
    if (!vp) return { width: 920, height: 640 };
    const r = vp.getBoundingClientRect();
    return { width: Math.max(320, r.width), height: Math.max(260, r.height) };
  }

  function fitSheetToViewport() {
    if (!st.activeSheet) return;
    const { width, height } = getViewportRect();
    const rulerOff = st.showRulers ? 26 : 0;
    const availW = Math.max(200, width - rulerOff - 52);
    const availH = Math.max(180, height - rulerOff - 52);
    const sw = Number(st.activeSheet.width_mm || 841);
    const sh = Number(st.activeSheet.height_mm || 594);
    const baseFit = Math.min(availW / sw, availH / sh);
    st.pxPerMm = Math.max(0.25, Math.min(4.5, baseFit));
    st.zoom = 1.0;
    const drawW = sw * st.pxPerMm;
    const drawH = sh * st.pxPerMm;
    st.panX = rulerOff + Math.round((width - rulerOff - drawW) * 0.5);
    st.panY = rulerOff + Math.round((height - rulerOff - drawH) * 0.5);
    applyViewportTransform();
  }

  function zoomToSelectedBox() {
    const bx = getSelectedBox();
    if (!bx || !st.activeSheet) return fitSheetToViewport();
    const { width, height } = getViewportRect();
    const rulerOff = st.showRulers ? 26 : 0;
    const availW = Math.max(200, width - rulerOff - 80);
    const availH = Math.max(180, height - rulerOff - 80);
    const targetPxPerMm = Math.max(0.35, Math.min(5.0, Math.min(availW / bx.w_mm, availH / bx.h_mm)));
    const sw = Number(st.activeSheet.width_mm || 841);
    const sh = Number(st.activeSheet.height_mm || 594);
    const baseFit = Math.min((width - rulerOff - 52) / sw, (height - rulerOff - 52) / sh);
    st.pxPerMm = targetPxPerMm;
    st.zoom = targetPxPerMm / Math.max(0.1, baseFit);
    const cx = bx.x_mm + bx.w_mm * 0.5;
    const cy = bx.y_mm + bx.h_mm * 0.5;
    st.panX = rulerOff + (width - rulerOff) * 0.5 - cx * st.pxPerMm;
    st.panY = rulerOff + (height - rulerOff) * 0.5 - cy * st.pxPerMm;
    applyViewportTransform();
  }

  function zoomAtClientPoint(factor, clientX, clientY) {
    const vp = document.getElementById("cs-viewport");
    if (!vp || !st.activeSheet) return;
    const rect = vp.getBoundingClientRect();
    const vx = clientX != null ? (clientX - rect.left) : rect.width * 0.5;
    const vy = clientY != null ? (clientY - rect.top) : rect.height * 0.5;
    const oldScale = st.pxPerMm;
    const sw = Number(st.activeSheet.width_mm || 841);
    const sh = Number(st.activeSheet.height_mm || 594);
    const rulerOff = st.showRulers ? 26 : 0;
    const baseFit = Math.min((rect.width - rulerOff - 52) / sw, (rect.height - rulerOff - 52) / sh);
    const newScale = Math.max(baseFit * 0.25, Math.min(baseFit * 5.0, oldScale * factor));
    const ratio = newScale / Math.max(1e-5, oldScale);
    st.panX = vx - (vx - st.panX) * ratio;
    st.panY = vy - (vy - st.panY) * ratio;
    st.pxPerMm = newScale;
    st.zoom = newScale / Math.max(1e-5, baseFit);
    applyViewportTransform();
  }

  function clientToPaperMm(clientX, clientY) {
    const vp = document.getElementById("cs-viewport");
    if (!vp) return { x: 0, y: 0 };
    const rect = vp.getBoundingClientRect();
    const vx = clientX - rect.left;
    const vy = clientY - rect.top;
    return {
      x: (vx - st.panX) / Math.max(1e-5, st.pxPerMm),
      y: (vy - st.panY) / Math.max(1e-5, st.pxPerMm),
    };
  }

  function applyViewportTransform() {
    const stage = document.getElementById("cs-paper-stage");
    if (stage && st.activeSheet) {
      const sw = Number(st.activeSheet.width_mm || 841);
      const sh = Number(st.activeSheet.height_mm || 594);
      stage.style.width = `${(sw * st.pxPerMm).toFixed(2)}px`;
      stage.style.height = `${(sh * st.pxPerMm).toFixed(2)}px`;
      stage.style.transform = `translate(${st.panX.toFixed(1)}px, ${st.panY.toFixed(1)}px)`;
    }
    const zLbl = document.getElementById("cs-zoom-pct");
    if (zLbl) zLbl.textContent = `${Math.round(st.zoom * 100)}%`;
    renderRulers();
  }

  function renderRulers() {
    const topR = document.getElementById("cs-ruler-top");
    const leftR = document.getElementById("cs-ruler-left");
    if (!topR || !leftR || !st.activeSheet) return;
    if (!st.showRulers) {
      topR.style.display = "none";
      leftR.style.display = "none";
      return;
    }
    topR.style.display = "block";
    leftR.style.display = "block";
    const { width, height } = getViewportRect();
    const stepMm = st.pxPerMm < 0.45 ? 100 : (st.pxPerMm < 0.9 ? 50 : (st.pxPerMm < 2.0 ? 25 : 10));
    const sw = Number(st.activeSheet.width_mm || 841);
    const sh = Number(st.activeSheet.height_mm || 594);

    let topSvg = `<svg width="${width}" height="24" xmlns="http://www.w3.org/2000/svg">`;
    for (let m = 0; m <= sw; m += stepMm) {
      const px = st.panX + m * st.pxPerMm;
      if (px < 24 || px > width) continue;
      const major = (m % (stepMm * 2) === 0);
      topSvg += `<line x1="${px.toFixed(1)}" y1="${major ? 8 : 15}" x2="${px.toFixed(1)}" y2="24" stroke="#64748b" stroke-width="1"/>`;
      if (major) topSvg += `<text x="${(px + 3).toFixed(1)}" y="11" fill="#cbd5e1" font-size="9" font-family="monospace">${m}</text>`;
    }
    if (st.cursorMm.inside) {
      const cx = st.panX + st.cursorMm.x * st.pxPerMm;
      topSvg += `<line x1="${cx.toFixed(1)}" y1="0" x2="${cx.toFixed(1)}" y2="24" stroke="#38bdf8" stroke-width="1.5"/>`;
    }
    topSvg += `</svg>`;
    topR.innerHTML = topSvg;

    let leftSvg = `<svg width="24" height="${height}" xmlns="http://www.w3.org/2000/svg">`;
    for (let m = 0; m <= sh; m += stepMm) {
      const py = st.panY + m * st.pxPerMm;
      if (py < 24 || py > height) continue;
      const major = (m % (stepMm * 2) === 0);
      leftSvg += `<line x1="${major ? 8 : 15}" y1="${py.toFixed(1)}" x2="24" y2="${py.toFixed(1)}" stroke="#64748b" stroke-width="1"/>`;
      if (major) leftSvg += `<text x="2" y="${(py - 2).toFixed(1)}" fill="#cbd5e1" font-size="8.5" font-family="monospace">${m}</text>`;
    }
    if (st.cursorMm.inside) {
      const cy = st.panY + st.cursorMm.y * st.pxPerMm;
      leftSvg += `<line x1="0" y1="${cy.toFixed(1)}" x2="24" y2="${cy.toFixed(1)}" stroke="#38bdf8" stroke-width="1.5"/>`;
    }
    leftSvg += `</svg>`;
    leftR.innerHTML = leftSvg;
  }

  // =========================================================================
  // BOX CREATION, ALIGNMENT & MAGNETIC SNAPPING
  // =========================================================================
  function createDefaultBox(kind, rectMm) {
    const sup = (st.bridgeMeta && st.bridgeMeta.super_comp) || "psci_girder";
    const meta = BOX_KIND_META[kind] || BOX_KIND_META.cad_view;
    const n = (st.activeSheet && st.activeSheet.boxes ? st.activeSheet.boxes.length : 0) + 1;
    const base = {
      id: uid("bx"),
      kind,
      label: kind === "cad_view" ? `BRIDGE VIEW #${n}` : meta.label.toUpperCase(),
      subtitle: "",
      x_mm: Math.round(rectMm.x),
      y_mm: Math.round(rectMm.y),
      w_mm: Math.round(Math.max(40, rectMm.w)),
      h_mm: Math.round(Math.max(25, rectMm.h)),
      show_frame: true,
      show_title: kind !== "titleblock",
      scope: kind === "cad_view" ? "single_component" : "full_bridge_assembly",
      components: [sup],
      view_type: "cross_section",
      station_ratio: 0.50,
      include_rebar: true,
      scale_mode: "auto",
      scale_denom: 50,
      show_dims: true,
      show_callouts: true,
      show_cut_planes: true,
      saved_cut_id: "",
      bbs_scope: "active_bridge",
      bbs_max_cols: 0,
      notes_lines: [],
      custom_text: kind === "custom_text" ? "CUSTOM NOTE:\n1. ALL DIMENSIONS IN MM.\n2. VERIFY LEVELS ON SITE." : "",
      show_north_arrow: kind === "custom_text",
    };
    return base;
  }

  function quickAddBox(kind) {
    if (!st.activeSheet) return;
    pushUndo();
    const sw = Number(st.activeSheet.width_mm || 841);
    const sh = Number(st.activeSheet.height_mm || 594);
    const m = Number(st.activeSheet.margin_mm || 12) + 6;
    const defW = kind === "titleblock" ? Math.min(sw - 2 * m, 800) : Math.min(280, (sw - 2 * m) * 0.42);
    const defH = kind === "titleblock" ? 80 : Math.min(200, (sh - 2 * m) * 0.38);
    const off = ((st.activeSheet.boxes.length % 5) * 18);
    const x = Math.min(sw - m - defW, m + off);
    const y = kind === "titleblock" ? Math.max(m, sh - m - defH) : Math.min(sh - m - defH, m + off);
    const nb = createDefaultBox(kind, { x, y, w: defW, h: defH });
    st.activeSheet.boxes.push(nb);
    st.selectedBoxId = nb.id;
    st.tool = "select";
    renderCanvasOnly();
    renderInspectorOnly();
    updateTopDirtyBadge();
    notify(`Added ${BOX_KIND_META[kind].label} box — drag/resize freely or edit properties on the right.`);
  }

  function deleteSelectedBox() {
    if (!st.activeSheet || !st.selectedBoxId) return;
    pushUndo();
    st.activeSheet.boxes = st.activeSheet.boxes.filter(b => b.id !== st.selectedBoxId);
    st.selectedBoxId = st.activeSheet.boxes[0] ? st.activeSheet.boxes[0].id : null;
    renderCanvasOnly();
    renderInspectorOnly();
    updateTopDirtyBadge();
  }

  function duplicateSelectedBox() {
    const bx = getSelectedBox();
    if (!bx || !st.activeSheet) return;
    pushUndo();
    const cp = deepClone(bx);
    cp.id = uid("bx");
    cp.label = `${bx.label} (Copy)`;
    cp.x_mm = Math.min(st.activeSheet.width_mm - cp.w_mm - 12, bx.x_mm + 20);
    cp.y_mm = Math.min(st.activeSheet.height_mm - cp.h_mm - 12, bx.y_mm + 20);
    st.activeSheet.boxes.push(cp);
    st.selectedBoxId = cp.id;
    renderCanvasOnly();
    renderInspectorOnly();
    updateTopDirtyBadge();
  }

  function alignSelectedBox(mode) {
    const bx = getSelectedBox();
    if (!bx || !st.activeSheet) return;
    pushUndo();
    const sw = Number(st.activeSheet.width_mm);
    const sh = Number(st.activeSheet.height_mm);
    const m = Number(st.activeSheet.margin_mm || 12) + 6;
    const usableW = sw - 2 * m;
    const usableH = sh - 2 * m;
    if (mode === "left") bx.x_mm = m;
    else if (mode === "right") bx.x_mm = sw - m - bx.w_mm;
    else if (mode === "center_h") bx.x_mm = Math.round((sw - bx.w_mm) * 0.5);
    else if (mode === "top") bx.y_mm = m;
    else if (mode === "bottom") bx.y_mm = sh - m - bx.h_mm;
    else if (mode === "center_v") bx.y_mm = Math.round((sh - bx.h_mm) * 0.5);
    else if (mode === "full_w") { bx.x_mm = m; bx.w_mm = usableW; }
    else if (mode === "half_l") { bx.x_mm = m; bx.w_mm = Math.round(usableW * 0.5 - 4); }
    else if (mode === "half_r") { bx.w_mm = Math.round(usableW * 0.5 - 4); bx.x_mm = sw - m - bx.w_mm; }
    else if (mode === "bot_strip") { bx.x_mm = m; bx.w_mm = usableW; bx.h_mm = 84; bx.y_mm = sh - m - 84; }
    renderCanvasOnly();
    renderInspectorOnly();
    updateTopDirtyBadge();
  }

  function computeMagneticSnap(targetId, x, y, w, h) {
    const guides = [];
    const tol = 7.0;
    const sw = Number(st.activeSheet.width_mm);
    const sh = Number(st.activeSheet.height_mm);
    const m = Number(st.activeSheet.margin_mm || 12) + 6;
    const xRefs = [m, sw - m, sw * 0.5];
    const yRefs = [m, sh - m, sh * 0.5];
    (st.activeSheet.boxes || []).forEach(o => {
      if (o.id === targetId) return;
      xRefs.push(o.x_mm, o.x_mm + o.w_mm, o.x_mm + o.w_mm * 0.5);
      yRefs.push(o.y_mm, o.y_mm + o.h_mm, o.y_mm + o.h_mm * 0.5);
    });

    let sx = x, sy = y;
    for (const rx of xRefs) {
      if (Math.abs(sx - rx) <= tol) { sx = rx; guides.push({ axis: "x", mm: rx }); break; }
      if (Math.abs((sx + w) - rx) <= tol) { sx = rx - w; guides.push({ axis: "x", mm: rx }); break; }
    }
    for (const ry of yRefs) {
      if (Math.abs(sy - ry) <= tol) { sy = ry; guides.push({ axis: "y", mm: ry }); break; }
      if (Math.abs((sy + h) - ry) <= tol) { sy = ry - h; guides.push({ axis: "y", mm: ry }); break; }
    }
    st.snapGuides = guides;
    return { x: sx, y: sy };
  }

  // =========================================================================
  // BACKEND ACTIONS: SAVE, RESET, DELETE, CLONE TO BRIDGE, RENDER, GROUP PACK
  // =========================================================================
  async function saveCurrentSheet(asNew = false) {
    if (!st.activeSheet) return;
    const toSave = deepClone(st.activeSheet);
    if (asNew) {
      const newNm = window.prompt("New Custom Sheet Name:", `${toSave.name} (Custom)`);
      if (!newNm || !newNm.trim()) return;
      const newNo = window.prompt("Sheet No (e.g. CS01, GAD-3):", `CS0${(st.sheets.length + 1)}`);
      toSave.id = uid(`cs_${st.bridgeType}`);
      toSave.name = newNm.trim();
      toSave.sheet_no = (newNo && newNo.trim()) ? newNo.trim().toUpperCase() : "CS01";
      toSave.is_builtin = false;
      toSave.is_customized = false;
      toSave.source_builtin_id = "";
    }
    try {
      const res = await apiJson("/api/stage3/custom-sheets/save", {
        method: "POST",
        body: JSON.stringify({ sheet: toSave }),
      });
      st.sheets = res.sheets || st.sheets;
      st.activeSheetId = res.sheet.id;
      st.activeSheet = deepClone(res.sheet);
      st.dirty = false;
      renderAll();
      notify(`✓ Saved "${res.sheet.name}" strictly for ${st.bridgeMeta.short}!`);
    } catch (err) {
      notify(`Save failed: ${err.message}`, true);
    }
  }

  async function resetCurrentBuiltin() {
    if (!st.activeSheet || !st.activeSheet.is_builtin) return;
    if (!window.confirm(`Reset "${st.activeSheet.sheet_no}" back to its factory GAD/GFC layout?`)) return;
    try {
      const res = await apiJson("/api/stage3/custom-sheets/reset-builtin", {
        method: "POST",
        body: JSON.stringify({ sheet_id: st.activeSheet.id }),
      });
      st.sheets = res.sheets || st.sheets;
      selectSheet(res.sheet.id, true);
      renderAll();
      notify(`↺ Restored ${res.sheet.sheet_no} to factory default.`);
    } catch (err) {
      notify(`Reset failed: ${err.message}`, true);
    }
  }

  async function deleteSheetById(sheetId) {
    const sh = st.sheets.find(s => s.id === sheetId);
    if (!sh) return;
    const msg = sh.is_builtin
      ? `Reset customized built-in "${sh.sheet_no}" back to factory default?`
      : `Delete custom sheet "${sh.name}" permanently?`;
    if (!window.confirm(msg)) return;
    try {
      const res = await apiJson(`/api/stage3/custom-sheets/${encodeURIComponent(sheetId)}?bridge_type=${encodeURIComponent(st.bridgeType)}`, {
        method: "DELETE",
      });
      st.sheets = res.sheets || [];
      st.groups = res.groups || st.groups;
      if (st.activeSheetId === sheetId) {
        selectSheet(st.sheets[0] ? st.sheets[0].id : null);
      }
      renderAll();
      notify(sh.is_builtin ? "↺ Reset built-in sheet." : "🗑 Deleted custom sheet.");
    } catch (err) {
      notify(`Delete failed: ${err.message}`, true);
    }
  }

  async function createNewBlankSheet() {
    const nm = window.prompt(`New Blank Sheet Name (for ${st.bridgeMeta.short} only):`, `${st.bridgeMeta.short} Custom Detail Sheet`);
    if (!nm || !nm.trim()) return;
    const no = `CS${String(st.sheets.length + 1).padStart(2, "0")}`;
    const blank = {
      id: uid(`cs_${st.bridgeType}`),
      sheet_no: no,
      name: nm.trim(),
      bridge_type: st.bridgeType,
      paper_size: "A1",
      orientation: "landscape",
      width_mm: 841,
      height_mm: 594,
      margin_mm: 12,
      show_border: true,
      show_zone_grid: true,
      boxes: [
        createDefaultBox("titleblock", { x: 18, y: 492, w: 805, h: 84 }),
      ],
    };
    try {
      const res = await apiJson("/api/stage3/custom-sheets/save", {
        method: "POST",
        body: JSON.stringify({ sheet: blank }),
      });
      st.sheets = res.sheets || st.sheets;
      selectSheet(res.sheet.id);
      renderAll();
      notify(`✓ Created blank sheet "${res.sheet.name}" — draw boxes with your mouse or use Quick-Add!`);
    } catch (err) {
      notify(`Create failed: ${err.message}`, true);
    }
  }

  async function renderLiveSheet(downloadMode = null) {
    if (!st.activeSheet || st.rendering) return;
    st.rendering = true;
    updateRenderButtons();
    try {
      const liveBridge = buildLiveBridgePayload();
      const res = await apiJson("/api/stage3/custom-sheets/render", {
        method: "POST",
        body: JSON.stringify({
          sheet: st.activeSheet,
          bridge_type: st.bridgeType,
          ...liveBridge,
          dpi: downloadMode ? 200 : 175,
        }),
      });
      st.previewResult = res;
      st.showPreviewOverlay = true;
      renderTopToolbar();
      renderCanvasOnly();
      updateRenderButtons();

      if (downloadMode === "dxf" && res.dxf_url) {
        triggerDownload(res.dxf_url, res.dxf_filename);
        notify(`✓ Downloaded AutoCAD R2018 DXF (${res.box_count} boxes, 0 DXF errors)!`);
      } else if (downloadMode === "pdf" && res.pdf_url) {
        triggerDownload(res.pdf_url, res.pdf_filename);
        notify(`✓ Downloaded Vector PDF (${res.paper_size}, ${res.box_count} boxes)!`);
      } else if (downloadMode === "png" && res.preview_url) {
        triggerDownload(res.preview_url, res.png_filename);
      } else {
        notify(`✓ Live CAD Preview rendered (${res.box_count} boxes · ${res.audit.entity_count} CAD entities · 0 errors)!`);
      }
    } catch (err) {
      notify(`Sheet render failed: ${err.message}`, true);
    } finally {
      st.rendering = false;
      updateRenderButtons();
    }
  }

  function triggerDownload(url, filename) {
    const a = document.createElement("a");
    a.href = url;
    a.download = filename || "sheet";
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  async function saveActiveGroup(grpObj) {
    try {
      const res = await apiJson("/api/stage3/custom-sheets/groups/save", {
        method: "POST",
        body: JSON.stringify({ group: grpObj }),
      });
      st.groups = res.groups || st.groups;
      st.activeGroupId = res.group.id;
      renderLeftSidebar();
      notify(`✓ Saved Sheet Group "${res.group.name}" (${res.group.sheet_ids.length} sheets)!`);
    } catch (err) {
      notify(`Save Group failed: ${err.message}`, true);
    }
  }

  async function createNewGroup() {
    const nm = window.prompt(`New Sheet Group Name (for ${st.bridgeMeta.short}):`, `${st.bridgeMeta.short} Custom Submission Set`);
    if (!nm || !nm.trim()) return;
    const defaultIds = st.sheets.slice(0, Math.min(2, st.sheets.length)).map(s => s.id);
    await saveActiveGroup({
      id: uid(`grp_${st.bridgeType}`),
      name: nm.trim(),
      bridge_type: st.bridgeType,
      description: `Custom collective drawing pack for ${st.bridgeMeta.short}.`,
      sheet_ids: defaultIds,
    });
  }

  async function deleteGroupById(gid) {
    const g = st.groups.find(x => x.id === gid);
    if (!g) return;
    if (!window.confirm(g.is_builtin ? `Reset built-in group "${g.name}"?` : `Delete sheet group "${g.name}"?`)) return;
    try {
      const res = await apiJson(`/api/stage3/custom-sheets/groups/${encodeURIComponent(gid)}?bridge_type=${encodeURIComponent(st.bridgeType)}`, {
        method: "DELETE",
      });
      st.groups = res.groups || [];
      if (st.activeGroupId === gid) st.activeGroupId = st.groups[0] ? st.groups[0].id : null;
      renderLeftSidebar();
      notify("✓ Group updated.");
    } catch (err) {
      notify(`Delete group failed: ${err.message}`, true);
    }
  }

  async function buildAndDownloadGroup(groupId) {
    const grp = st.groups.find(g => g.id === groupId);
    if (!grp || !grp.sheet_ids || !grp.sheet_ids.length) {
      notify("Select a group with at least 1 sheet first!", true);
      return;
    }
    // If current active sheet has unsaved edits and belongs to this group, save first so group gets latest!
    if (st.dirty && st.activeSheet && grp.sheet_ids.includes(st.activeSheet.id)) {
      await saveCurrentSheet(false);
    }
    st.groupRendering = true;
    renderLeftSidebar();
    try {
      const liveBridge = buildLiveBridgePayload();
      const res = await apiJson("/api/stage3/custom-sheets/render-group", {
        method: "POST",
        body: JSON.stringify({
          group_id: grp.id,
          bridge_type: st.bridgeType,
          ...liveBridge,
        }),
      });
      st.groupResult = res;
      renderLeftSidebar();
      notify(`✓ Collective Group Built: ${res.sheet_count} sheets (Combined PDF Book + All DXFs ZIP · ${res.total_dxf_audit_errors} errors)!`);
    } catch (err) {
      notify(`Group build failed: ${err.message}`, true);
    } finally {
      st.groupRendering = false;
      renderLeftSidebar();
    }
  }

  async function executeCloneToBridge(sourceId, mode, targetBt, newName) {
    try {
      const body = mode === "group"
        ? { source_group_id: sourceId, target_bridge_type: targetBt, new_name: newName }
        : { source_sheet_id: sourceId, target_bridge_type: targetBt, new_name: newName };
      const res = await apiJson("/api/stage3/custom-sheets/clone-to-bridge", {
        method: "POST",
        body: JSON.stringify(body),
      });
      st.cloneModal = null;
      if (targetBt === st.bridgeType) {
        if (res.sheets) st.sheets = res.sheets;
        if (res.groups) st.groups = res.groups;
        if (res.sheet) selectSheet(res.sheet.id);
        if (res.group) { st.activeGroupId = res.group.id; st.leftTab = "groups"; }
      } else {
        // Refresh other bridge catalog so count updates
        const cat = await apiJson(`/api/stage3/custom-sheets?bridge_type=${encodeURIComponent(st.bridgeType)}`);
        st.otherBridgeCatalog = cat.other_bridge_catalog || st.otherBridgeCatalog;
      }
      renderAll();
      const tLbl = (st.bridgeTypesMeta[targetBt] && st.bridgeTypesMeta[targetBt].short) || targetBt.toUpperCase();
      notify(`✓ Cloned & remapped for ${tLbl}! Switch bridge type to ${tLbl} anytime to use or customize it.`);
    } catch (err) {
      notify(`Clone failed: ${err.message}`, true);
    }
  }

  // =========================================================================
  // RENDERERS: TOP BAR, LEFT SIDEBAR, CENTER CANVAS, RIGHT INSPECTOR, MODAL
  // =========================================================================
  function updateTopDirtyBadge() {
    const b = document.getElementById("cs-dirty-badge");
    if (b) {
      b.style.display = st.dirty ? "inline-flex" : "none";
    }
  }

  function updateRenderButtons() {
    const pBtn = document.getElementById("cs-btn-preview");
    const dBtn = document.getElementById("cs-btn-dl-dxf");
    const fBtn = document.getElementById("cs-btn-dl-pdf");
    if (pBtn) {
      pBtn.disabled = st.rendering;
      pBtn.textContent = st.rendering ? "⏳ Drafting CAD..." : (st.showPreviewOverlay ? "🔄 Refresh Preview" : "👁 Live CAD Preview");
    }
    if (dBtn) dBtn.disabled = st.rendering;
    if (fBtn) fBtn.disabled = st.rendering;
  }

  function renderTopToolbar() {
    const el = document.getElementById("cs-topbar-host");
    if (!el) return;
    const sh = st.activeSheet;
    const btShort = (st.bridgeMeta && st.bridgeMeta.short) || st.bridgeType.toUpperCase();
    el.innerHTML = `
      <div class="cs-topbar">
        <div class="cs-tb-grp">
          <span class="cs-bt-badge" title="Templates & Groups here are strictly dedicated to ${esc(btShort)}">🌉 ${esc(btShort)} Only</span>
          <button type="button" class="cs-tbtn" id="cs-btn-clone-other" title="Clone & remap this sheet for another bridge type">🔀 Clone to Other Bridge</button>
          <span id="cs-dirty-badge" class="cs-dirty-pill" style="display:${st.dirty ? "inline-flex" : "none"}">● Unsaved</span>
        </div>

        <div class="cs-tb-grp">
          <button type="button" class="cs-tbtn ${st.tool === "select" ? "is-on" : ""}" data-cs-tool="select" title="Select, Move & Resize Boxes (V)">↖ Select</button>
          <button type="button" class="cs-tbtn ${st.tool === "draw" ? "is-on" : ""}" data-cs-tool="draw" title="Click & Drag on Sheet to Draw a New Box (B)">＋ Draw Box</button>
          <button type="button" class="cs-tbtn ${st.tool === "pan" ? "is-on" : ""}" data-cs-tool="pan" title="Pan Canvas (or hold Space / Middle-Mouse)">✋ Pan</button>
          <span class="cs-sep"></span>
          <button type="button" class="cs-tbtn icon" id="cs-btn-undo" title="Undo (Ctrl+Z)" ${st.undoStack.length ? "" : "disabled"}>↶</button>
          <button type="button" class="cs-tbtn icon" id="cs-btn-redo" title="Redo (Ctrl+Y)" ${st.redoStack.length ? "" : "disabled"}>↷</button>
          <button type="button" class="cs-tbtn icon" id="cs-btn-dup" title="Duplicate Selected Box (Ctrl+D)">⧉</button>
          <button type="button" class="cs-tbtn icon danger" id="cs-btn-del" title="Delete Selected Box (Del)">🗑</button>
        </div>

        <div class="cs-tb-grp">
          <select id="cs-sel-paper" class="cs-tsel" title="ISO Sheet Paper Size">
            ${["A0", "A1", "A2", "A3", "A4", "CUSTOM"].map(ps => `<option value="${ps}" ${sh && sh.paper_size === ps ? "selected" : ""}>${ps}</option>`).join("")}
          </select>
          <select id="cs-sel-snap" class="cs-tsel" title="Grid Snap (mm)">
            ${[0, 5, 10, 25].map(sn => `<option value="${sn}" ${st.snapMm === sn ? "selected" : ""}>${sn ? `${sn}mm` : "Free"}</option>`).join("")}
          </select>
          <button type="button" class="cs-tbtn icon" id="cs-btn-zout" title="Zoom Out">−</button>
          <span id="cs-zoom-pct" class="cs-zoom-pill" title="Click to Reset Fit">${Math.round(st.zoom * 100)}%</span>
          <button type="button" class="cs-tbtn icon" id="cs-btn-zin" title="Zoom In">+</button>
          <button type="button" class="cs-tbtn" id="cs-btn-zfit" title="Fit Full Sheet to Viewport">⊡ Fit</button>
          <button type="button" class="cs-tbtn" id="cs-btn-zbox" title="Zoom to Selected Box">🎯 Box</button>
          <button type="button" class="cs-tbtn icon" id="cs-btn-fs" title="Toggle Monitor Full-Screen">⛶</button>
        </div>

        <div class="cs-tb-grp cs-tb-right">
          <button type="button" class="cs-tbtn" id="cs-btn-save" title="Save edits to this sheet">💾 Save</button>
          <button type="button" class="cs-tbtn" id="cs-btn-saveas" title="Save as a new custom sheet">Save As</button>
          <button type="button" class="cs-tbtn primary" id="cs-btn-preview" ${st.rendering ? "disabled" : ""}>${st.rendering ? "⏳ Drafting CAD..." : (st.showPreviewOverlay ? "🔄 Refresh Preview" : "👁 Live CAD Preview")}</button>
          <button type="button" class="cs-tbtn accent" id="cs-btn-dl-dxf" ${st.rendering ? "disabled" : ""} title="Auto-draw all boxes & download AutoCAD R2018 DXF">⬇ .DXF</button>
          <button type="button" class="cs-tbtn accent2" id="cs-btn-dl-pdf" ${st.rendering ? "disabled" : ""} title="Auto-draw all boxes & download Vector PDF">📄 .PDF</button>
        </div>
      </div>

      <div class="cs-quickbar">
        <span class="cs-qb-lbl">ADD BOX:</span>
        ${Object.entries(BOX_KIND_META).map(([k, m]) => `
          <button type="button" class="cs-qbtn" data-cs-addbox="${k}" style="--qb-c:${m.accent}" title="Insert ${esc(m.label)} box onto sheet">
            <span>${m.icon}</span><span>+ ${esc(m.label)}</span>
          </button>
        `).join("")}
        ${st.showPreviewOverlay && st.previewResult ? `
          <span class="cs-qb-prevctl">
            <label style="display:inline-flex;align-items:center;gap:4px;font-size:11px;font-weight:700;color:#0f172a">
              <input type="checkbox" id="cs-chk-hide-boxes" ${st.hideBoxesOverPreview ? "checked" : ""}> Clean Preview
            </label>
            <input type="range" id="cs-rng-prev-op" min="15" max="100" value="${Math.round(st.previewOpacity * 100)}" style="width:68px" title="CAD Preview Overlay Opacity">
            <button type="button" class="cs-qbtn" id="cs-btn-close-prev" style="--qb-c:#dc2626">✕ Edit Boxes</button>
          </span>
        ` : ""}
      </div>
    `;

    el.querySelectorAll("[data-cs-tool]").forEach(btn => {
      btn.onclick = () => { st.tool = btn.dataset.csTool; renderTopToolbar(); renderCanvasOnly(); };
    });
    el.querySelectorAll("[data-cs-addbox]").forEach(btn => {
      btn.onclick = () => quickAddBox(btn.dataset.csAddbox);
    });
    const bUndo = el.querySelector("#cs-btn-undo"); if (bUndo) bUndo.onclick = doUndo;
    const bRedo = el.querySelector("#cs-btn-redo"); if (bRedo) bRedo.onclick = doRedo;
    const bDup = el.querySelector("#cs-btn-dup"); if (bDup) bDup.onclick = duplicateSelectedBox;
    const bDel = el.querySelector("#cs-btn-del"); if (bDel) bDel.onclick = deleteSelectedBox;
    const bZout = el.querySelector("#cs-btn-zout"); if (bZout) bZout.onclick = () => zoomAtClientPoint(0.8);
    const bZin = el.querySelector("#cs-btn-zin"); if (bZin) bZin.onclick = () => zoomAtClientPoint(1.25);
    const bZfit = el.querySelector("#cs-btn-zfit"); if (bZfit) bZfit.onclick = fitSheetToViewport;
    const bZpct = el.querySelector("#cs-zoom-pct"); if (bZpct) bZpct.onclick = fitSheetToViewport;
    const bZbox = el.querySelector("#cs-btn-zbox"); if (bZbox) bZbox.onclick = zoomToSelectedBox;
    const bFs = el.querySelector("#cs-btn-fs");
    if (bFs) bFs.onclick = () => {
      const root = document.getElementById("cs-studio-root");
      if (!root) return;
      if (!document.fullscreenElement) root.requestFullscreen?.().catch(() => {});
      else document.exitFullscreen?.().catch(() => {});
    };
    const bSave = el.querySelector("#cs-btn-save"); if (bSave) bSave.onclick = () => saveCurrentSheet(false);
    const bSaveAs = el.querySelector("#cs-btn-saveas"); if (bSaveAs) bSaveAs.onclick = () => saveCurrentSheet(true);
    const bPrev = el.querySelector("#cs-btn-preview"); if (bPrev) bPrev.onclick = () => renderLiveSheet(null);
    const bDxf = el.querySelector("#cs-btn-dl-dxf"); if (bDxf) bDxf.onclick = () => renderLiveSheet("dxf");
    const bPdf = el.querySelector("#cs-btn-dl-pdf"); if (bPdf) bPdf.onclick = () => renderLiveSheet("pdf");
    const bClone = el.querySelector("#cs-btn-clone-other");
    if (bClone) bClone.onclick = () => {
      if (!st.activeSheet) return;
      st.cloneModal = { mode: "sheet", sourceId: st.activeSheet.id, sourceName: st.activeSheet.name, sourceBt: st.bridgeType };
      renderCloneModal();
    };
    const sPap = el.querySelector("#cs-sel-paper");
    if (sPap) sPap.onchange = () => {
      if (!st.activeSheet) return;
      const ps = sPap.value;
      st.activeSheet.paper_size = ps;
      if (PAPER_PRESETS[ps]) {
        const p = PAPER_PRESETS[ps];
        st.activeSheet.width_mm = st.activeSheet.orientation === "portrait" ? p.h : p.w;
        st.activeSheet.height_mm = st.activeSheet.orientation === "portrait" ? p.w : p.h;
      }
      st.dirty = true;
      fitSheetToViewport();
      renderCanvasOnly();
      renderInspectorOnly();
      updateTopDirtyBadge();
    };
    const sSnap = el.querySelector("#cs-sel-snap");
    if (sSnap) sSnap.onchange = () => { st.snapMm = Number(sSnap.value || 0); renderCanvasOnly(); };
    const chkHide = el.querySelector("#cs-chk-hide-boxes");
    if (chkHide) chkHide.onchange = () => { st.hideBoxesOverPreview = chkHide.checked; renderCanvasOnly(); };
    const rngOp = el.querySelector("#cs-rng-prev-op");
    if (rngOp) rngOp.oninput = () => {
      st.previewOpacity = Number(rngOp.value) / 100;
      const im = document.getElementById("cs-live-preview-img");
      if (im) im.style.opacity = String(st.previewOpacity);
    };
    const btnCloseP = el.querySelector("#cs-btn-close-prev");
    if (btnCloseP) btnCloseP.onclick = () => { st.showPreviewOverlay = false; renderTopToolbar(); renderCanvasOnly(); };
  }

  function renderLeftSidebar() {
    const el = document.getElementById("cs-left-host");
    if (!el) return;
    const btShort = (st.bridgeMeta && st.bridgeMeta.short) || st.bridgeType.toUpperCase();
    const activeGrp = st.groups.find(g => g.id === st.activeGroupId) || st.groups[0] || null;

    let bodyHtml = "";
    if (st.leftTab === "sheets") {
      bodyHtml = `
        <div class="cs-side-actions">
          <button type="button" class="cs-sbtn primary" id="cs-btn-new-sheet">+ New Blank Sheet</button>
        </div>
        <div class="cs-side-note">Showing templates exclusively for <b>${esc(btShort)}</b> (${st.sheets.length} sheets). Edit any default GAD sheet or create custom layouts!</div>
        <div class="cs-sheet-list">
          ${st.sheets.map(s => {
            const isAct = s.id === st.activeSheetId;
            const badge = s.is_builtin
              ? (s.is_customized ? `<span class="cs-tag edited">GAD Edited</span>` : `<span class="cs-tag builtin">Default GAD</span>`)
              : `<span class="cs-tag custom">Custom</span>`;
            return `
              <div class="cs-sheet-card ${isAct ? "is-active" : ""}" data-cs-pick-sheet="${esc(s.id)}">
                <div class="cs-sc-top">
                  <span class="cs-sc-no">${esc(s.sheet_no)}</span>
                  ${badge}
                  <span class="cs-sc-sz">${esc(s.paper_size)} · ${s.boxes.length} box${s.boxes.length === 1 ? "" : "es"}</span>
                </div>
                <div class="cs-sc-name">${esc(s.name)}</div>
                <div class="cs-sc-acts">
                  <button type="button" class="cs-mini" data-cs-clone-sh="${esc(s.id)}" title="Clone & customize for another bridge type">🔀 Clone</button>
                  ${s.is_builtin && s.is_customized ? `<button type="button" class="cs-mini warn" data-cs-reset-sh="${esc(s.id)}" title="Reset to factory GAD layout">↺ Reset</button>` : ""}
                  ${!s.is_builtin ? `<button type="button" class="cs-mini danger" data-cs-del-sh="${esc(s.id)}" title="Delete custom sheet">🗑</button>` : ""}
                </div>
              </div>
            `;
          }).join("")}
        </div>

        <div class="cs-other-wrap">
          <button type="button" class="cs-other-toggle" id="cs-btn-toggle-other">
            <span>${st.showOtherBridges ? "▾" : "▸"} Clone Template from Other Bridge Types</span>
          </button>
          ${st.showOtherBridges ? `
            <div class="cs-other-list">
              <div style="font-size:10.5px;color:#64748b;margin-bottom:6px">Templates of other bridges stay separate — click <b>Import Copy</b> to customize one for <b>${esc(btShort)}</b>:</div>
              ${st.otherBridgeCatalog.map(ob => `
                <details class="cs-ob-det">
                  <summary>${esc(ob.short)} (${ob.sheets.length} sheets · ${ob.groups.length} groups)</summary>
                  <div class="cs-ob-items">
                    ${ob.sheets.map(os => `
                      <div class="cs-ob-row">
                        <span><b>${esc(os.sheet_no)}</b> ${esc(os.name.slice(0, 26))}</span>
                        <button type="button" class="cs-mini" data-cs-import-sh="${esc(os.id)}">+ Import Copy</button>
                      </div>
                    `).join("")}
                  </div>
                </details>
              `).join("")}
            </div>
          ` : ""}
        </div>
      `;
    } else {
      // SHEET GROUPS TAB
      const sheetById = Object.fromEntries(st.sheets.map(s => [s.id, s]));
      const gr = st.groupResult && st.groupResult.group_id === (activeGrp && activeGrp.id) ? st.groupResult : null;
      bodyHtml = `
        <div class="cs-side-actions">
          <button type="button" class="cs-sbtn primary" id="cs-btn-new-group">+ New Sheet Group</button>
        </div>
        <div class="cs-side-note">Bundle multiple <b>${esc(btShort)}</b> sheets into a Group to generate 1 Collective PDF Book + All DXFs together!</div>
        <div class="cs-grp-list">
          ${st.groups.map(g => `
            <div class="cs-grp-card ${activeGrp && g.id === activeGrp.id ? "is-active" : ""}" data-cs-pick-grp="${esc(g.id)}">
              <div class="cs-sc-top">
                <span class="cs-tag ${g.is_builtin ? "builtin" : "custom"}">${g.is_builtin ? "Default Pack" : "Custom Group"}</span>
                <span class="cs-sc-sz">${g.sheet_ids.length} sheets</span>
              </div>
              <div class="cs-sc-name">${esc(g.name)}</div>
            </div>
          `).join("")}
        </div>

        ${activeGrp ? `
          <div class="cs-grp-editor">
            <div class="cs-ge-hdr">EDIT GROUP (${activeGrp.sheet_ids.length} SHEETS)</div>
            <label class="cs-flbl">Group Name</label>
            <input type="text" class="cs-finp" id="cs-ge-name" value="${esc(activeGrp.name)}">
            <label class="cs-flbl" style="margin-top:6px">Ordered Sheets in Group</label>
            <div class="cs-ge-order">
              ${activeGrp.sheet_ids.map((sid, idx) => {
                const so = sheetById[sid];
                if (!so) return "";
                return `
                  <div class="cs-ge-row">
                    <span class="cs-ge-idx">${idx + 1}.</span>
                    <span class="cs-ge-lbl" title="${esc(so.name)}"><b>${esc(so.sheet_no)}</b> ${esc(so.name.slice(0, 22))}</span>
                    <button type="button" class="cs-mini" data-cs-gup="${idx}" ${idx === 0 ? "disabled" : ""}>↑</button>
                    <button type="button" class="cs-mini" data-cs-gdn="${idx}" ${idx === activeGrp.sheet_ids.length - 1 ? "disabled" : ""}>↓</button>
                    <button type="button" class="cs-mini danger" data-cs-grm="${esc(sid)}">✕</button>
                  </div>
                `;
              }).join("") || `<div style="font-size:11px;color:#64748b;padding:4px">No sheets added yet.</div>`}
            </div>
            <label class="cs-flbl" style="margin-top:6px">Add Sheet to Group</label>
            <div style="display:flex;gap:4px">
              <select class="cs-finp" id="cs-ge-add-sel" style="flex:1">
                ${st.sheets.filter(s => !activeGrp.sheet_ids.includes(s.id)).map(s => `<option value="${esc(s.id)}">${esc(s.sheet_no)} · ${esc(s.name.slice(0, 28))}</option>`).join("") || `<option value="">All sheets already included</option>`}
              </select>
              <button type="button" class="cs-sbtn" id="cs-ge-add-btn" style="width:auto;padding:4px 8px">+ Add</button>
            </div>
            <div style="display:flex;gap:5px;margin-top:8px">
              <button type="button" class="cs-sbtn" id="cs-ge-save" style="flex:1">💾 Save Group</button>
              <button type="button" class="cs-sbtn" id="cs-ge-clone" title="Clone entire group to another bridge type" style="width:auto;padding:5px 8px">🔀</button>
              <button type="button" class="cs-sbtn danger" id="cs-ge-del" style="width:auto;padding:5px 8px" title="Delete or reset group">🗑</button>
            </div>
            <button type="button" class="cs-sbtn build" id="cs-ge-build" style="margin-top:8px" ${st.groupRendering ? "disabled" : ""}>
              ${st.groupRendering ? "⏳ Building Collective Group..." : `📦 Generate & Download Group (${activeGrp.sheet_ids.length} Sheets)`}
            </button>
            ${gr && gr.ok ? `
              <div class="cs-grp-dlbox">
                <div style="font-weight:800;font-size:11px;color:#14532d;margin-bottom:5px">✓ Group Ready (${gr.sheet_count} Sheets · ${gr.total_dxf_audit_errors} Errors)</div>
                <a class="cs-sbtn primary" href="${esc(gr.combined_pdf_url)}" download="${esc(gr.combined_pdf_filename)}" style="display:block;text-align:center;text-decoration:none;margin-bottom:5px">📕 Combined Multi-Page PDF Book</a>
                <a class="cs-sbtn" href="${esc(gr.zip_url)}" download="${esc(gr.zip_filename)}" style="display:block;text-align:center;text-decoration:none;margin-bottom:5px">📦 Complete Pack (.zip · All DXF+PDF+BBS)</a>
                <a class="cs-sbtn" href="${esc(gr.csv_url)}" download="${esc(gr.csv_filename)}" style="display:block;text-align:center;text-decoration:none">📊 Master BBS (.csv)</a>
              </div>
            ` : ""}
          </div>
        ` : ""}
      `;
    }

    el.innerHTML = `
      <div class="cs-side-tabs">
        <button type="button" class="cs-stab ${st.leftTab === "sheets" ? "is-on" : ""}" data-cs-ltab="sheets">📄 Sheets (${st.sheets.length})</button>
        <button type="button" class="cs-stab ${st.leftTab === "groups" ? "is-on" : ""}" data-cs-ltab="groups">📦 Groups (${st.groups.length})</button>
      </div>
      <div class="cs-side-body">${bodyHtml}</div>
    `;

    el.querySelectorAll("[data-cs-ltab]").forEach(b => {
      b.onclick = () => { st.leftTab = b.dataset.csLtab; renderLeftSidebar(); };
    });
    const bNewSh = el.querySelector("#cs-btn-new-sheet");
    if (bNewSh) bNewSh.onclick = createNewBlankSheet;
    el.querySelectorAll("[data-cs-pick-sheet]").forEach(card => {
      card.onclick = e => {
        if (e.target.closest("button")) return;
        selectSheet(card.dataset.csPickSheet);
        renderAll();
      };
    });
    el.querySelectorAll("[data-cs-clone-sh]").forEach(b => {
      b.onclick = e => {
        e.stopPropagation();
        const sh = st.sheets.find(x => x.id === b.dataset.csCloneSh);
        if (!sh) return;
        st.cloneModal = { mode: "sheet", sourceId: sh.id, sourceName: sh.name, sourceBt: st.bridgeType };
        renderCloneModal();
      };
    });
    el.querySelectorAll("[data-cs-reset-sh]").forEach(b => {
      b.onclick = e => { e.stopPropagation(); selectSheet(b.dataset.csResetSh, true); resetCurrentBuiltin(); };
    });
    el.querySelectorAll("[data-cs-del-sh]").forEach(b => {
      b.onclick = e => { e.stopPropagation(); deleteSheetById(b.dataset.csDelSh); };
    });
    const bOther = el.querySelector("#cs-btn-toggle-other");
    if (bOther) bOther.onclick = () => { st.showOtherBridges = !st.showOtherBridges; renderLeftSidebar(); };
    el.querySelectorAll("[data-cs-import-sh]").forEach(b => {
      b.onclick = () => executeCloneToBridge(b.dataset.csImportSh, "sheet", st.bridgeType, "");
    });

    // Group listeners
    const bNewG = el.querySelector("#cs-btn-new-group");
    if (bNewG) bNewG.onclick = createNewGroup;
    el.querySelectorAll("[data-cs-pick-grp]").forEach(c => {
      c.onclick = () => { st.activeGroupId = c.dataset.csPickGrp; renderLeftSidebar(); };
    });
    if (activeGrp) {
      const gNameInp = el.querySelector("#cs-ge-name");
      if (gNameInp) gNameInp.oninput = () => { activeGrp.name = gNameInp.value; };
      el.querySelectorAll("[data-cs-gup]").forEach(b => {
        b.onclick = () => {
          const i = Number(b.dataset.csGup);
          if (i > 0) {
            const tmp = activeGrp.sheet_ids[i - 1];
            activeGrp.sheet_ids[i - 1] = activeGrp.sheet_ids[i];
            activeGrp.sheet_ids[i] = tmp;
            renderLeftSidebar();
          }
        };
      });
      el.querySelectorAll("[data-cs-gdn]").forEach(b => {
        b.onclick = () => {
          const i = Number(b.dataset.csGdn);
          if (i < activeGrp.sheet_ids.length - 1) {
            const tmp = activeGrp.sheet_ids[i + 1];
            activeGrp.sheet_ids[i + 1] = activeGrp.sheet_ids[i];
            activeGrp.sheet_ids[i] = tmp;
            renderLeftSidebar();
          }
        };
      });
      el.querySelectorAll("[data-cs-grm]").forEach(b => {
        b.onclick = () => {
          activeGrp.sheet_ids = activeGrp.sheet_ids.filter(x => x !== b.dataset.csGrm);
          renderLeftSidebar();
        };
      });
      const bAddG = el.querySelector("#cs-ge-add-btn");
      if (bAddG) bAddG.onclick = () => {
        const sel = el.querySelector("#cs-ge-add-sel");
        if (sel && sel.value && !activeGrp.sheet_ids.includes(sel.value)) {
          activeGrp.sheet_ids.push(sel.value);
          renderLeftSidebar();
        }
      };
      const bSaveG = el.querySelector("#cs-ge-save");
      if (bSaveG) bSaveG.onclick = () => saveActiveGroup(activeGrp);
      const bDelG = el.querySelector("#cs-ge-del");
      if (bDelG) bDelG.onclick = () => deleteGroupById(activeGrp.id);
      const bCloneG = el.querySelector("#cs-ge-clone");
      if (bCloneG) bCloneG.onclick = () => {
        st.cloneModal = { mode: "group", sourceId: activeGrp.id, sourceName: activeGrp.name, sourceBt: st.bridgeType };
        renderCloneModal();
      };
      const bBuildG = el.querySelector("#cs-ge-build");
      if (bBuildG) bBuildG.onclick = () => buildAndDownloadGroup(activeGrp.id);
    }
  }

  function renderBoxSummaryText(b) {
    if (b.kind === "cad_view") {
      const sc = b.scope === "single_component" ? (b.components && b.components[0] ? b.components[0] : "comp") : b.scope.replace("_assembly", "");
      const mode = b.include_rebar ? "Rebar + Marks" : "Concrete GAD + Hatch";
      const scale = b.scale_mode === "fixed" ? `1:${b.scale_denom}` : "Auto Scale";
      const cutTag = b.saved_cut_id ? " · Saved Mouse Cut" : "";
      return `${sc.toUpperCase()} · ${b.view_type.replace(/_/g, " ")}${cutTag} · ${mode} · ${scale}`;
    }
    if (b.kind === "bbs_table") return `IS:2502 Bar Bending Schedule · Scope: ${b.bbs_scope}`;
    if (b.kind === "boq_table") return "Live Concrete (m³) + HYSD + PT HTS Quantities";
    if (b.kind === "salient_table") return "Bridge Span, Width, Loading, Grades & Levels";
    if (b.kind === "general_notes") return `${(b.notes_lines && b.notes_lines.length) || "Auto"} IRC / MoRTH Design Notes`;
    if (b.kind === "ast_scorecard") return "IRC:112 / MIDAS Segment Ast D/C Verification";
    if (b.kind === "titleblock") return `${(st.activeSheet.titleblock_meta && st.activeSheet.titleblock_meta.consultant_name) || "DESIGN LINE CONSULTANCY SERVICES PVT LTD"} · ${(st.activeSheet.titleblock_meta && st.activeSheet.titleblock_meta.drawing_no) || ""}`;
    return b.show_north_arrow ? "Custom Note + Vector North Arrow" : "Custom Engineering Text Box";
  }

  function renderCanvasOnly() {
    const stage = document.getElementById("cs-paper-stage");
    const vp = document.getElementById("cs-viewport");
    if (!stage || !vp || !st.activeSheet) return;
    vp.dataset.tool = st.tool;

    const sh = st.activeSheet;
    const sw = Number(sh.width_mm || 841);
    const shH = Number(sh.height_mm || 594);
    const m = Number(sh.margin_mm || 12);
    const mPctX = (m / sw) * 100;
    const mPctY = (m / shH) * 100;

    // Subtle millimeter drafting grid inside sheet
    const gridPx = Math.max(8, (st.snapMm || 10) * st.pxPerMm * 2);
    stage.style.backgroundImage = (st.showGrid && !(st.showPreviewOverlay && st.hideBoxesOverPreview))
      ? `linear-gradient(to right, rgba(148,163,184,0.16) 1px, transparent 1px), linear-gradient(to bottom, rgba(148,163,184,0.16) 1px, transparent 1px)`
      : "none";
    stage.style.backgroundSize = `${gridPx.toFixed(1)}px ${gridPx.toFixed(1)}px`;

    let html = "";
    // Inner margin border preview
    if (sh.show_border && !(st.showPreviewOverlay && st.hideBoxesOverPreview)) {
      html += `<div class="cs-margin-frame" style="left:${mPctX}%;top:${mPctY}%;right:${mPctX}%;bottom:${mPctY}%"></div>`;
    }

    // Live Rendered AutoCAD Preview Overlay (exact 1:1 alignment!)
    if (st.showPreviewOverlay && st.previewResult && st.previewResult.preview_url) {
      html += `<img id="cs-live-preview-img" src="${esc(st.previewResult.preview_url)}" alt="Live Composed Sheet Preview" style="position:absolute;inset:0;width:100%;height:100%;object-fit:fill;opacity:${st.previewOpacity};pointer-events:none;z-index:2">`;
    }

    // User-Drawn Interactive Viewport Boxes
    if (!(st.showPreviewOverlay && st.hideBoxesOverPreview)) {
      (sh.boxes || []).forEach(b => {
        const meta = BOX_KIND_META[b.kind] || BOX_KIND_META.cad_view;
        const isSel = b.id === st.selectedBoxId;
        const lP = (b.x_mm / sw) * 100;
        const tP = (b.y_mm / shH) * 100;
        const wP = (b.w_mm / sw) * 100;
        const hP = (b.h_mm / shH) * 100;
        const bgStyle = st.showPreviewOverlay ? "rgba(255,255,255,0.08)" : meta.bg;
        html += `
          <div class="cs-box ${isSel ? "is-selected" : ""}" data-cs-box="${esc(b.id)}"
               style="left:${lP.toFixed(3)}%;top:${tP.toFixed(3)}%;width:${wP.toFixed(3)}%;height:${hP.toFixed(3)}%;--bx-c:${meta.accent};background:${bgStyle}">
            <div class="cs-box-hdr">
              <span class="cs-box-tag">${meta.icon} ${esc(b.label)}</span>
              <span class="cs-box-dim">${Math.round(b.w_mm)}×${Math.round(b.h_mm)} mm</span>
            </div>
            ${!st.showPreviewOverlay ? `<div class="cs-box-body"><div class="cs-box-sub">${esc(renderBoxSummaryText(b))}</div></div>` : ""}
            ${isSel ? `
              <div class="cs-hdl nw" data-cs-hdl="nw"></div>
              <div class="cs-hdl n"  data-cs-hdl="n"></div>
              <div class="cs-hdl ne" data-cs-hdl="ne"></div>
              <div class="cs-hdl e"  data-cs-hdl="e"></div>
              <div class="cs-hdl se" data-cs-hdl="se"></div>
              <div class="cs-hdl s"  data-cs-hdl="s"></div>
              <div class="cs-hdl sw" data-cs-hdl="sw"></div>
              <div class="cs-hdl w"  data-cs-hdl="w"></div>
            ` : ""}
          </div>
        `;
      });
    }

    // Active Draw-Box Ghost Rectangle
    if (st.dragOp && st.dragOp.type === "draw" && st.dragOp.curRect) {
      const r = st.dragOp.curRect;
      html += `
        <div class="cs-draw-ghost" style="left:${(r.x / sw * 100).toFixed(3)}%;top:${(r.y / shH * 100).toFixed(3)}%;width:${(r.w / sw * 100).toFixed(3)}%;height:${(r.h / shH * 100).toFixed(3)}%">
          <span>${Math.round(r.w)} × ${Math.round(r.h)} mm</span>
        </div>
      `;
    }

    // Magnetic Alignment Snap Guides
    (st.snapGuides || []).forEach(g => {
      if (g.axis === "x") {
        html += `<div class="cs-guide-v" style="left:${(g.mm / sw * 100).toFixed(3)}%"></div>`;
      } else {
        html += `<div class="cs-guide-h" style="top:${(g.mm / shH * 100).toFixed(3)}%"></div>`;
      }
    });

    stage.innerHTML = html;
    applyViewportTransform();
  }

  function renderInspectorOnly() {
    const el = document.getElementById("cs-right-host");
    if (!el || !st.activeSheet) return;
    const sh = st.activeSheet;
    const bx = getSelectedBox();

    if (!bx) {
      // SHEET & TITLEBLOCK GLOBAL INSPECTOR
      const tb = sh.titleblock_meta || {};
      el.innerHTML = `
        <div class="cs-insp-hdr">📄 SHEET PROPERTIES</div>
        <div class="cs-insp-body">
          <div class="cs-fgrid">
            <div style="grid-column:span 2"><label class="cs-flbl">Sheet Name</label><input class="cs-finp" id="cs-sh-name" value="${esc(sh.name)}"></div>
            <div><label class="cs-flbl">Sheet No.</label><input class="cs-finp" id="cs-sh-no" value="${esc(sh.sheet_no)}"></div>
            <div><label class="cs-flbl">Orientation</label>
              <select class="cs-finp" id="cs-sh-ori">
                <option value="landscape" ${sh.orientation === "landscape" ? "selected" : ""}>Landscape</option>
                <option value="portrait" ${sh.orientation === "portrait" ? "selected" : ""}>Portrait</option>
              </select>
            </div>
            <div><label class="cs-flbl">Width (mm)</label><input type="number" class="cs-finp" id="cs-sh-w" value="${sh.width_mm}" min="210" max="2000"></div>
            <div><label class="cs-flbl">Height (mm)</label><input type="number" class="cs-finp" id="cs-sh-h" value="${sh.height_mm}" min="210" max="1500"></div>
            <div><label class="cs-flbl">Margin (mm)</label><input type="number" class="cs-finp" id="cs-sh-m" value="${sh.margin_mm}" min="5" max="30"></div>
            <div style="display:flex;align-items:end;gap:8px;padding-bottom:4px">
              <label class="cs-fchk"><input type="checkbox" id="cs-sh-brd" ${sh.show_border ? "checked" : ""}> Border</label>
              <label class="cs-fchk"><input type="checkbox" id="cs-sh-zn" ${sh.show_zone_grid ? "checked" : ""}> Zones</label>
            </div>
          </div>

          <div class="cs-insp-sub">🏷 TITLE BLOCK METADATA</div>
          <div class="cs-fgrid">
            <div style="grid-column:span 2"><label class="cs-flbl">Design Consultant</label><input class="cs-finp" data-tbk="consultant_name" value="${esc(tb.consultant_name)}"></div>
            <div style="grid-column:span 2"><label class="cs-flbl">Client / Authority</label><input class="cs-finp" data-tbk="client_name" value="${esc(tb.client_name)}"></div>
            <div style="grid-column:span 2"><label class="cs-flbl">Project Title</label><input class="cs-finp" data-tbk="project_title" value="${esc(tb.project_title)}"></div>
            <div style="grid-column:span 2"><label class="cs-flbl">Drawing Title</label><input class="cs-finp" data-tbk="drawing_title" value="${esc(tb.drawing_title)}"></div>
            <div><label class="cs-flbl">Drawing No.</label><input class="cs-finp" data-tbk="drawing_no" value="${esc(tb.drawing_no)}"></div>
            <div><label class="cs-flbl">Rev / Scale</label><input class="cs-finp" data-tbk="revision" value="${esc(tb.revision)}"></div>
            <div><label class="cs-flbl">Designed By</label><input class="cs-finp" data-tbk="designed_by" value="${esc(tb.designed_by)}"></div>
            <div><label class="cs-flbl">Checked By</label><input class="cs-finp" data-tbk="checked_by" value="${esc(tb.checked_by)}"></div>
          </div>

          <div style="margin-top:12px">
            <button type="button" class="cs-sbtn" id="cs-btn-open-cadset">⚙ 2D CAD Drawing Style Settings</button>
          </div>
        </div>
      `;
      const wireSh = (id, fn) => { const n = el.querySelector(id); if (n) n.oninput = n.onchange = () => { fn(n); st.dirty = true; updateTopDirtyBadge(); renderCanvasOnly(); }; };
      wireSh("#cs-sh-name", n => { sh.name = n.value; });
      wireSh("#cs-sh-no", n => { sh.sheet_no = n.value.toUpperCase(); });
      wireSh("#cs-sh-ori", n => {
        if (sh.orientation !== n.value) {
          sh.orientation = n.value;
          const tmp = sh.width_mm; sh.width_mm = sh.height_mm; sh.height_mm = tmp;
          fitSheetToViewport();
          renderInspectorOnly();
        }
      });
      wireSh("#cs-sh-w", n => { sh.paper_size = "CUSTOM"; sh.width_mm = Math.max(210, Number(n.value || 841)); fitSheetToViewport(); });
      wireSh("#cs-sh-h", n => { sh.paper_size = "CUSTOM"; sh.height_mm = Math.max(210, Number(n.value || 594)); fitSheetToViewport(); });
      wireSh("#cs-sh-m", n => { sh.margin_mm = Math.max(5, Math.min(30, Number(n.value || 12))); });
      wireSh("#cs-sh-brd", n => { sh.show_border = n.checked; });
      wireSh("#cs-sh-zn", n => { sh.show_zone_grid = n.checked; });
      el.querySelectorAll("[data-tbk]").forEach(inp => {
        inp.oninput = () => { sh.titleblock_meta[inp.dataset.tbk] = inp.value; st.dirty = true; updateTopDirtyBadge(); };
      });
      const bCad = el.querySelector("#cs-btn-open-cadset");
      if (bCad) bCad.onclick = () => { if (window.DL_CAD_SETTINGS && window.DL_CAD_SETTINGS.openModal) window.DL_CAD_SETTINGS.openModal(); };
      return;
    }

    // SELECTED BOX INSPECTOR
    const meta = BOX_KIND_META[bx.kind] || BOX_KIND_META.cad_view;
    let kindFields = "";
    if (bx.kind === "cad_view") {
      const hasStation = ["cross_section", "longitudinal_section", "horizontal_plan_section"].includes(bx.view_type);
      kindFields = `
        <div class="cs-insp-sub">📐 BRIDGE VIEW SETTINGS</div>
        <div class="cs-fgrid">
          <div style="grid-column:span 2"><label class="cs-flbl">Scope / Bridge Assembly</label>
            <select class="cs-finp" id="cs-bx-scope">
              ${SCOPE_OPTIONS.map(o => `<option value="${o.id}" ${bx.scope === o.id ? "selected" : ""}>${esc(o.label)}</option>`).join("")}
            </select>
          </div>
          ${bx.scope === "single_component" ? `
            <div style="grid-column:span 2"><label class="cs-flbl">Bridge Component</label>
              <select class="cs-finp" id="cs-bx-comp">
                ${COMPONENT_OPTIONS.map(o => `<option value="${o.id}" ${(bx.components && bx.components[0] === o.id) ? "selected" : ""}>${esc(o.label)}</option>`).join("")}
              </select>
            </div>
          ` : ""}
          ${bx.scope === "custom" ? `
            <div style="grid-column:span 2"><label class="cs-flbl">Select Multiple Components</label>
              <div class="cs-comp-chips">
                ${COMPONENT_OPTIONS.map(o => `<label class="cs-fchk"><input type="checkbox" class="cs-bx-mcomp" value="${o.id}" ${(bx.components || []).includes(o.id) ? "checked" : ""}> ${esc(o.label.slice(0, 18))}</label>`).join("")}
              </div>
            </div>
          ` : ""}
          <div style="grid-column:span 2"><label class="cs-flbl">View / Section Type</label>
            <select class="cs-finp" id="cs-bx-view">
              ${VIEW_OPTIONS.map(o => `<option value="${o.id}" ${bx.view_type === o.id ? "selected" : ""}>${esc(o.label)}</option>`).join("")}
            </select>
          </div>
          ${st.savedCuts.length ? `
            <div style="grid-column:span 2"><label class="cs-flbl">Or Use Saved Mouse Cutting Plane</label>
              <select class="cs-finp" id="cs-bx-cut">
                <option value="">(None — Use Standard View Above)</option>
                ${st.savedCuts.map(c => `<option value="${esc(c.id)}" ${bx.saved_cut_id === c.id ? "selected" : ""}>✂ SECTION ${esc(c.name)} (${c.with_rebar ? "Rebar" : "Concrete"})</option>`).join("")}
              </select>
            </div>
          ` : ""}
          ${hasStation && !bx.saved_cut_id ? `
            <div style="grid-column:span 2"><label class="cs-flbl">Section Station: <b>${Number(bx.station_ratio || 0.5).toFixed(2)} L/H</b></label>
              <input type="range" id="cs-bx-stat" min="5" max="95" value="${Math.round(Number(bx.station_ratio || 0.5) * 100)}" style="width:100%">
            </div>
          ` : ""}
          <div style="grid-column:span 2"><label class="cs-flbl">Detailing Mode</label>
            <select class="cs-finp" id="cs-bx-rebar">
              <option value="1" ${bx.include_rebar ? "selected" : ""}>🔩 With Reinforcement (Bars + Bar Marks)</option>
              <option value="0" ${!bx.include_rebar ? "selected" : ""}>🧱 Concrete / GAD Only (ANSI31 Hatch + Dims)</option>
            </select>
          </div>
          <div><label class="cs-flbl">Scale Mode</label>
            <select class="cs-finp" id="cs-bx-smode">
              <option value="auto" ${bx.scale_mode === "auto" ? "selected" : ""}>Auto Fit Box</option>
              <option value="fixed" ${bx.scale_mode === "fixed" ? "selected" : ""}>Fixed Scale</option>
            </select>
          </div>
          <div><label class="cs-flbl">Scale 1:N</label>
            <select class="cs-finp" id="cs-bx-sden" ${bx.scale_mode === "auto" ? "disabled" : ""}>
              ${SCALE_DENOMS.map(d => `<option value="${d}" ${Number(bx.scale_denom) === d ? "selected" : ""}>1 : ${d}</option>`).join("")}
            </select>
          </div>
          <div style="grid-column:span 2;display:flex;flex-wrap:wrap;gap:10px;padding-top:3px">
            <label class="cs-fchk"><input type="checkbox" id="cs-bx-dims" ${bx.show_dims !== false ? "checked" : ""}> Dimensions</label>
            <label class="cs-fchk"><input type="checkbox" id="cs-bx-co" ${bx.show_callouts !== false ? "checked" : ""}> Bar Marks</label>
            <label class="cs-fchk"><input type="checkbox" id="cs-bx-cp" ${bx.show_cut_planes !== false ? "checked" : ""}> Cut Lines</label>
          </div>
        </div>
      `;
    } else if (bx.kind === "bbs_table") {
      kindFields = `
        <div class="cs-insp-sub">📋 IS:2502 BBS SETTINGS</div>
        <div class="cs-fgrid">
          <div style="grid-column:span 2"><label class="cs-flbl">BBS Component Scope</label>
            <select class="cs-finp" id="cs-bx-bbssc">
              <option value="active_bridge" ${bx.bbs_scope === "active_bridge" ? "selected" : ""}>All Active Bridge Components (Master BBS)</option>
              ${COMPONENT_OPTIONS.map(o => `<option value="${o.id}" ${bx.bbs_scope === o.id ? "selected" : ""}>${esc(o.label)}</option>`).join("")}
            </select>
          </div>
          <div style="grid-column:span 2"><label class="cs-flbl">Table Columns</label>
            <select class="cs-finp" id="cs-bx-bbscol">
              <option value="0" ${!bx.bbs_max_cols ? "selected" : ""}>Auto (1–3 Cols based on Box Width)</option>
              <option value="1" ${bx.bbs_max_cols === 1 ? "selected" : ""}>Single Column (1)</option>
              <option value="2" ${bx.bbs_max_cols === 2 ? "selected" : ""}>Two Side-by-Side Columns (2)</option>
              <option value="3" ${bx.bbs_max_cols === 3 ? "selected" : ""}>Three Columns (3)</option>
            </select>
          </div>
        </div>
      `;
    } else if (bx.kind === "general_notes") {
      kindFields = `
        <div class="cs-insp-sub">📝 GENERAL NOTES (1 PER LINE)</div>
        <textarea class="cs-ftext" id="cs-bx-notes" rows="9" placeholder="Leave blank for automatic IRC/MoRTH notes...">${esc((bx.notes_lines || []).join("\n"))}</textarea>
      `;
    } else if (bx.kind === "custom_text") {
      kindFields = `
        <div class="cs-insp-sub">📌 CUSTOM TEXT & SYMBOLS</div>
        <textarea class="cs-ftext" id="cs-bx-ctxt" rows="7">${esc(bx.custom_text || "")}</textarea>
        <label class="cs-fchk" style="margin-top:6px"><input type="checkbox" id="cs-bx-north" ${bx.show_north_arrow ? "checked" : ""}> 🧭 Draw Vector North Arrow</label>
      `;
    } else if (bx.kind === "titleblock") {
      const tb = sh.titleblock_meta || {};
      kindFields = `
        <div class="cs-insp-sub">🏷 TITLE BLOCK FIELDS</div>
        <div class="cs-fgrid">
          <div style="grid-column:span 2"><label class="cs-flbl">Consultant</label><input class="cs-finp" data-tbk="consultant_name" value="${esc(tb.consultant_name)}"></div>
          <div style="grid-column:span 2"><label class="cs-flbl">Client / Dept</label><input class="cs-finp" data-tbk="client_name" value="${esc(tb.client_name)}"></div>
          <div style="grid-column:span 2"><label class="cs-flbl">Project Title</label><input class="cs-finp" data-tbk="project_title" value="${esc(tb.project_title)}"></div>
          <div style="grid-column:span 2"><label class="cs-flbl">Drawing Title</label><input class="cs-finp" data-tbk="drawing_title" value="${esc(tb.drawing_title)}"></div>
          <div><label class="cs-flbl">Drawing No.</label><input class="cs-finp" data-tbk="drawing_no" value="${esc(tb.drawing_no)}"></div>
          <div><label class="cs-flbl">Revision</label><input class="cs-finp" data-tbk="revision" value="${esc(tb.revision)}"></div>
        </div>
      `;
    }

    el.innerHTML = `
      <div class="cs-insp-hdr">
        <span>${meta.icon} BOX INSPECTOR</span>
        <button type="button" class="cs-mini" id="cs-btn-desel" title="Show Sheet Properties">Sheet Props</button>
      </div>
      <div class="cs-insp-body">
        <div class="cs-fgrid">
          <div style="grid-column:span 2"><label class="cs-flbl">Box Content Type</label>
            <select class="cs-finp" id="cs-bx-kind">
              ${Object.entries(BOX_KIND_META).map(([k, m]) => `<option value="${k}" ${bx.kind === k ? "selected" : ""}>${m.icon} ${esc(m.label)}</option>`).join("")}
            </select>
          </div>
          <div style="grid-column:span 2"><label class="cs-flbl">Box Header Title</label><input class="cs-finp" id="cs-bx-lbl" value="${esc(bx.label)}"></div>
          <div><label class="cs-flbl">X (mm)</label><input type="number" class="cs-finp" id="cs-bx-x" value="${bx.x_mm}" step="1"></div>
          <div><label class="cs-flbl">Y (mm)</label><input type="number" class="cs-finp" id="cs-bx-y" value="${bx.y_mm}" step="1"></div>
          <div><label class="cs-flbl">Width (mm)</label><input type="number" class="cs-finp" id="cs-bx-w" value="${bx.w_mm}" min="25" step="1"></div>
          <div><label class="cs-flbl">Height (mm)</label><input type="number" class="cs-finp" id="cs-bx-h" value="${bx.h_mm}" min="18" step="1"></div>
          <div style="grid-column:span 2;display:flex;gap:10px">
            <label class="cs-fchk"><input type="checkbox" id="cs-bx-frm" ${bx.show_frame !== false ? "checked" : ""}> Frame Border</label>
            <label class="cs-fchk"><input type="checkbox" id="cs-bx-tit" ${bx.show_title !== false ? "checked" : ""}> Title Header</label>
          </div>
        </div>

        <div class="cs-align-row">
          <button type="button" class="cs-mini" data-cs-al="left" title="Align Left Margin">⟸</button>
          <button type="button" class="cs-mini" data-cs-al="center_h" title="Center Horizontally">↔</button>
          <button type="button" class="cs-mini" data-cs-al="right" title="Align Right Margin">⟹</button>
          <button type="button" class="cs-mini" data-cs-al="top" title="Align Top">⇑</button>
          <button type="button" class="cs-mini" data-cs-al="bottom" title="Align Bottom">⇓</button>
          <button type="button" class="cs-mini" data-cs-al="half_l" title="Left Half Width">L½</button>
          <button type="button" class="cs-mini" data-cs-al="half_r" title="Right Half Width">R½</button>
          <button type="button" class="cs-mini" data-cs-al="full_w" title="Full Usable Width">Full W</button>
        </div>

        ${kindFields}
      </div>
    `;

    const bDesel = el.querySelector("#cs-btn-desel");
    if (bDesel) bDesel.onclick = () => { st.selectedBoxId = null; renderCanvasOnly(); renderInspectorOnly(); };
    el.querySelectorAll("[data-cs-al]").forEach(b => { b.onclick = () => alignSelectedBox(b.dataset.csAl); });

    const wire = (sel, ev, fn, rerenderInsp = false) => {
      const n = el.querySelector(sel);
      if (!n) return;
      n[ev] = () => {
        fn(n);
        st.dirty = true;
        updateTopDirtyBadge();
        renderCanvasOnly();
        if (rerenderInsp) renderInspectorOnly();
      };
    };
    wire("#cs-bx-kind", "onchange", n => { pushUndo(); bx.kind = n.value; bx.show_title = n.value !== "titleblock"; }, true);
    wire("#cs-bx-lbl", "oninput", n => { bx.label = n.value; });
    wire("#cs-bx-x", "oninput", n => { bx.x_mm = Math.max(0, Math.min(sh.width_mm - bx.w_mm, Number(n.value || 0))); });
    wire("#cs-bx-y", "oninput", n => { bx.y_mm = Math.max(0, Math.min(sh.height_mm - bx.h_mm, Number(n.value || 0))); });
    wire("#cs-bx-w", "oninput", n => { bx.w_mm = Math.max(25, Math.min(sh.width_mm - bx.x_mm, Number(n.value || 40))); });
    wire("#cs-bx-h", "oninput", n => { bx.h_mm = Math.max(18, Math.min(sh.height_mm - bx.y_mm, Number(n.value || 25))); });
    wire("#cs-bx-frm", "onchange", n => { bx.show_frame = n.checked; });
    wire("#cs-bx-tit", "onchange", n => { bx.show_title = n.checked; });

    // CAD View specific bindings
    wire("#cs-bx-scope", "onchange", n => {
      bx.scope = n.value;
      if (bx.scope === "single_component" && (!bx.components || !bx.components.length)) {
        bx.components = [st.bridgeMeta.super_comp || "psci_girder"];
      }
    }, true);
    wire("#cs-bx-comp", "onchange", n => { bx.components = [n.value]; });
    el.querySelectorAll(".cs-bx-mcomp").forEach(chk => {
      chk.onchange = () => {
        bx.components = Array.from(el.querySelectorAll(".cs-bx-mcomp:checked")).map(x => x.value);
        st.dirty = true; updateTopDirtyBadge(); renderCanvasOnly();
      };
    });
    wire("#cs-bx-view", "onchange", n => { bx.view_type = n.value; }, true);
    wire("#cs-bx-cut", "onchange", n => { bx.saved_cut_id = n.value; }, true);
    wire("#cs-bx-stat", "oninput", n => {
      bx.station_ratio = Number(n.value || 50) / 100;
      const lbl = n.previousElementSibling;
      if (lbl) lbl.innerHTML = `Section Station: <b>${bx.station_ratio.toFixed(2)} L/H</b>`;
    });
    wire("#cs-bx-rebar", "onchange", n => { bx.include_rebar = n.value === "1"; });
    wire("#cs-bx-smode", "onchange", n => { bx.scale_mode = n.value; }, true);
    wire("#cs-bx-sden", "onchange", n => { bx.scale_denom = Number(n.value || 50); });
    wire("#cs-bx-dims", "onchange", n => { bx.show_dims = n.checked; });
    wire("#cs-bx-co", "onchange", n => { bx.show_callouts = n.checked; });
    wire("#cs-bx-cp", "onchange", n => { bx.show_cut_planes = n.checked; });

    // BBS / Notes / Custom / Titleblock bindings
    wire("#cs-bx-bbssc", "onchange", n => { bx.bbs_scope = n.value; });
    wire("#cs-bx-bbscol", "onchange", n => { bx.bbs_max_cols = Number(n.value || 0); });
    wire("#cs-bx-notes", "oninput", n => { bx.notes_lines = n.value.split(/\r?\n/).map(x => x.trim()).filter(Boolean); });
    wire("#cs-bx-ctxt", "oninput", n => { bx.custom_text = n.value; });
    wire("#cs-bx-north", "onchange", n => { bx.show_north_arrow = n.checked; });
    el.querySelectorAll("[data-tbk]").forEach(inp => {
      inp.oninput = () => { sh.titleblock_meta[inp.dataset.tbk] = inp.value; st.dirty = true; updateTopDirtyBadge(); renderCanvasOnly(); };
    });
  }

  function renderCloneModal() {
    let modal = document.getElementById("cs-clone-modal");
    if (!st.cloneModal) {
      if (modal) modal.remove();
      return;
    }
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "cs-clone-modal";
      modal.className = "cs-modal-backdrop";
      document.body.appendChild(modal);
    }
    const cm = st.cloneModal;
    const btOpts = Object.entries(st.bridgeTypesMeta).map(([k, v]) => `<option value="${k}" ${k !== cm.sourceBt ? "" : ""}>${esc(v.label)}${k === cm.sourceBt ? " (Current)" : ""}</option>`).join("");
    modal.innerHTML = `
      <div class="cs-modal-box">
        <h3 style="margin:0 0 8px;font-size:15px">🔀 Clone &amp; Customize ${cm.mode === "group" ? "Sheet Group" : "Sheet"} for Another Bridge Type</h3>
        <p style="font-size:12px;color:#475569;margin:0 0 10px">
          Templates are strictly bridge-specific. Cloning <b>${esc(cm.sourceName)}</b> automatically remaps all superstructure views &amp; BBS to your target bridge type so you can customize it cleanly!
        </p>
        <label class="cs-flbl">Target Bridge Type</label>
        <select class="cs-finp" id="cs-cl-bt" style="margin-bottom:8px">${btOpts}</select>
        <label class="cs-flbl">New ${cm.mode === "group" ? "Group" : "Sheet"} Name (Optional)</label>
        <input type="text" class="cs-finp" id="cs-cl-nm" placeholder="Auto-named for target bridge type" style="margin-bottom:12px">
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="cs-sbtn" id="cs-cl-cancel" style="width:auto;padding:6px 14px">Cancel</button>
          <button type="button" class="cs-sbtn primary" id="cs-cl-go" style="width:auto;padding:6px 16px">✓ Clone &amp; Remap</button>
        </div>
      </div>
    `;
    modal.querySelector("#cs-cl-cancel").onclick = () => { st.cloneModal = null; renderCloneModal(); };
    modal.querySelector("#cs-cl-go").onclick = () => {
      const tbt = modal.querySelector("#cs-cl-bt").value;
      const nm = modal.querySelector("#cs-cl-nm").value;
      executeCloneToBridge(cm.sourceId, cm.mode, tbt, nm);
    };
  }

  function renderAll() {
    renderTopToolbar();
    renderLeftSidebar();
    renderCanvasOnly();
    renderInspectorOnly();
    renderCloneModal();
  }

  // =========================================================================
  // INTERACTIVE POINTER ENGINE: ZOOM, PAN, DRAW BOX, MOVE & 8-HANDLE RESIZE
  // =========================================================================
  function bindViewportInteractions() {
    const vp = document.getElementById("cs-viewport");
    if (!vp || vp.dataset.bound === "1") return;
    vp.dataset.bound = "1";

    // Smooth cursor-centered Wheel Zoom!
    vp.addEventListener("wheel", e => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.12 : (1 / 1.12);
      zoomAtClientPoint(factor, e.clientX, e.clientY);
    }, { passive: false });

    vp.addEventListener("mousedown", e => {
      if (!st.activeSheet) return;
      const sh = st.activeSheet;
      // Middle mouse or Space or Pan tool -> Pan!
      if (e.button === 1 || st.spaceDown || st.tool === "pan") {
        e.preventDefault();
        st.dragOp = { type: "pan", startX: e.clientX, startY: e.clientY, origPanX: st.panX, origPanY: st.panY };
        return;
      }
      if (e.button !== 0) return;

      // Draw Box Mode -> Click & Drag rectangle in paper mm!
      if (st.tool === "draw") {
        e.preventDefault();
        const p0 = clientToPaperMm(e.clientX, e.clientY);
        const sx = Math.max(0, Math.min(sh.width_mm - 20, snapVal(p0.x)));
        const sy = Math.max(0, Math.min(sh.height_mm - 20, snapVal(p0.y)));
        st.dragOp = { type: "draw", sx, sy, curRect: { x: sx, y: sy, w: 40, h: 30 } };
        renderCanvasOnly();
        return;
      }

      // Check Resize Handle
      const hdl = e.target.closest("[data-cs-hdl]");
      if (hdl) {
        e.preventDefault();
        const bx = getSelectedBox();
        if (!bx) return;
        pushUndo();
        const p0 = clientToPaperMm(e.clientX, e.clientY);
        st.dragOp = {
          type: "resize",
          dir: hdl.dataset.csHdl,
          boxId: bx.id,
          startMm: p0,
          orig: { x: bx.x_mm, y: bx.y_mm, w: bx.w_mm, h: bx.h_mm },
        };
        return;
      }

      // Check Box Selection & Move
      const boxEl = e.target.closest("[data-cs-box]");
      if (boxEl) {
        e.preventDefault();
        const bid = boxEl.dataset.csBox;
        st.selectedBoxId = bid;
        const bx = getSelectedBox();
        renderCanvasOnly();
        renderInspectorOnly();
        if (bx) {
          const p0 = clientToPaperMm(e.clientX, e.clientY);
          st.dragOp = {
            type: "move",
            boxId: bx.id,
            startMm: p0,
            orig: { x: bx.x_mm, y: bx.y_mm, w: bx.w_mm, h: bx.h_mm },
            moved: false,
          };
        }
        return;
      }

      // Clicked empty canvas -> deselect box & show Sheet Properties
      st.selectedBoxId = null;
      renderCanvasOnly();
      renderInspectorOnly();
    });

    window.addEventListener("mousemove", e => {
      const vpEl = document.getElementById("cs-viewport");
      if (!vpEl || !st.activeSheet) return;
      const rect = vpEl.getBoundingClientRect();
      const inside = e.clientX >= rect.left && e.clientX <= rect.right && e.clientY >= rect.top && e.clientY <= rect.bottom;
      const pm = clientToPaperMm(e.clientX, e.clientY);
      st.cursorMm = { x: pm.x, y: pm.y, inside };
      const hud = document.getElementById("cs-cursor-hud");
      if (hud && inside) {
        hud.textContent = `X: ${pm.x.toFixed(1)} mm · Y: ${pm.y.toFixed(1)} mm | Sheet: ${st.activeSheet.paper_size} (${st.activeSheet.width_mm}×${st.activeSheet.height_mm} mm)`;
      }
      if (inside) renderRulers();

      if (!st.dragOp) return;
      const op = st.dragOp;
      const sh = st.activeSheet;

      if (op.type === "pan") {
        st.panX = op.origPanX + (e.clientX - op.startX);
        st.panY = op.origPanY + (e.clientY - op.startY);
        applyViewportTransform();
        return;
      }

      if (op.type === "draw") {
        const ex = Math.max(0, Math.min(sh.width_mm, snapVal(pm.x)));
        const ey = Math.max(0, Math.min(sh.height_mm, snapVal(pm.y)));
        const x = Math.min(op.sx, ex);
        const y = Math.min(op.sy, ey);
        const w = Math.max(25, Math.abs(ex - op.sx));
        const h = Math.max(18, Math.abs(ey - op.sy));
        op.curRect = { x, y, w, h };
        renderCanvasOnly();
        return;
      }

      const bx = (sh.boxes || []).find(b => b.id === op.boxId);
      if (!bx) return;
      const dx = pm.x - op.startMm.x;
      const dy = pm.y - op.startMm.y;

      if (op.type === "move") {
        if (!op.moved && (Math.abs(dx) > 1.5 || Math.abs(dy) > 1.5)) {
          pushUndo();
          op.moved = true;
        }
        if (op.moved) {
          let nx = snapVal(op.orig.x + dx);
          let ny = snapVal(op.orig.y + dy);
          const sn = computeMagneticSnap(bx.id, nx, ny, bx.w_mm, bx.h_mm);
          bx.x_mm = Math.max(0, Math.min(sh.width_mm - bx.w_mm, Math.round(sn.x * 10) / 10));
          bx.y_mm = Math.max(0, Math.min(sh.height_mm - bx.h_mm, Math.round(sn.y * 10) / 10));
          renderCanvasOnly();
          const ix = document.getElementById("cs-bx-x"); if (ix) ix.value = bx.x_mm;
          const iy = document.getElementById("cs-bx-y"); if (iy) iy.value = bx.y_mm;
          updateTopDirtyBadge();
        }
        return;
      }

      if (op.type === "resize") {
        const d = op.dir;
        let x = op.orig.x, y = op.orig.y, w = op.orig.w, h = op.orig.h;
        if (d.includes("e")) w = Math.max(25, snapVal(op.orig.w + dx));
        if (d.includes("s")) h = Math.max(18, snapVal(op.orig.h + dy));
        if (d.includes("w")) {
          const right = op.orig.x + op.orig.w;
          const nx = Math.min(right - 25, Math.max(0, snapVal(op.orig.x + dx)));
          x = nx; w = right - nx;
        }
        if (d.includes("n")) {
          const bot = op.orig.y + op.orig.h;
          const ny = Math.min(bot - 18, Math.max(0, snapVal(op.orig.y + dy)));
          y = ny; h = bot - ny;
        }
        bx.x_mm = Math.max(0, Math.round(x * 10) / 10);
        bx.y_mm = Math.max(0, Math.round(y * 10) / 10);
        bx.w_mm = Math.min(sh.width_mm - bx.x_mm, Math.round(w * 10) / 10);
        bx.h_mm = Math.min(sh.height_mm - bx.y_mm, Math.round(h * 10) / 10);
        renderCanvasOnly();
        const ix = document.getElementById("cs-bx-x"); if (ix) ix.value = bx.x_mm;
        const iy = document.getElementById("cs-bx-y"); if (iy) iy.value = bx.y_mm;
        const iw = document.getElementById("cs-bx-w"); if (iw) iw.value = bx.w_mm;
        const ih = document.getElementById("cs-bx-h"); if (ih) ih.value = bx.h_mm;
        updateTopDirtyBadge();
      }
    });

    window.addEventListener("mouseup", () => {
      if (!st.dragOp) return;
      const op = st.dragOp;
      st.dragOp = null;
      st.snapGuides = [];
      if (op.type === "draw" && op.curRect && st.activeSheet) {
        pushUndo();
        const nb = createDefaultBox(st.drawKind || "cad_view", op.curRect);
        st.activeSheet.boxes.push(nb);
        st.selectedBoxId = nb.id;
        st.tool = "select";
        renderTopToolbar();
        renderCanvasOnly();
        renderInspectorOnly();
        updateTopDirtyBadge();
      } else {
        renderCanvasOnly();
      }
    });
  }

  // Global keyboard shortcuts active ONLY when Sheet Studio is visible
  let keysBound = false;
  function bindKeysOnce() {
    if (keysBound) return;
    keysBound = true;
    window.addEventListener("keydown", e => {
      const root = document.getElementById("cs-studio-root");
      if (!root || root.offsetParent === null) return;
      const tag = (e.target && e.target.tagName) ? e.target.tagName.toUpperCase() : "";
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      if (e.code === "Space") { st.spaceDown = true; e.preventDefault(); return; }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); doUndo(); return; }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") { e.preventDefault(); doRedo(); return; }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "d") { e.preventDefault(); duplicateSelectedBox(); return; }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); saveCurrentSheet(false); return; }
      if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); deleteSelectedBox(); return; }
      if (e.key.toLowerCase() === "v") { st.tool = "select"; renderTopToolbar(); renderCanvasOnly(); return; }
      if (e.key.toLowerCase() === "b") { st.tool = "draw"; renderTopToolbar(); renderCanvasOnly(); return; }

      const bx = getSelectedBox();
      if (bx && ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) {
        e.preventDefault();
        const step = e.shiftKey ? 1 : (st.snapMm || 5);
        pushUndo();
        if (e.key === "ArrowLeft") bx.x_mm = Math.max(0, bx.x_mm - step);
        if (e.key === "ArrowRight") bx.x_mm = Math.min(st.activeSheet.width_mm - bx.w_mm, bx.x_mm + step);
        if (e.key === "ArrowUp") bx.y_mm = Math.max(0, bx.y_mm - step);
        if (e.key === "ArrowDown") bx.y_mm = Math.min(st.activeSheet.height_mm - bx.h_mm, bx.y_mm + step);
        renderCanvasOnly();
        renderInspectorOnly();
        updateTopDirtyBadge();
      }
    });
    window.addEventListener("keyup", e => {
      if (e.code === "Space") st.spaceDown = false;
    });
  }

  // =========================================================================
  // PUBLIC MOUNT ENTRYPOINT (CALLED BY midas_plugin.js ON `tab === "sheet_studio"`)
  // =========================================================================
  async function renderSheetStudioTab(bodyEl, opts = {}) {
    if (!bodyEl) return;
    st.hostEl = bodyEl;
    bindKeysOnce();

    bodyEl.innerHTML = `
      <div id="cs-studio-root" class="cs-studio-root">
        <div id="cs-topbar-host"></div>
        <div class="cs-workspace">
          <aside id="cs-left-host" class="cs-left"></aside>
          <main class="cs-center">
            <div id="cs-viewport" class="cs-viewport" data-tool="select">
              <div id="cs-ruler-top" class="cs-ruler-top"></div>
              <div id="cs-ruler-left" class="cs-ruler-left"></div>
              <div class="cs-ruler-corner">mm</div>
              <div id="cs-paper-stage" class="cs-paper-stage"></div>
            </div>
            <div class="cs-statusbar">
              <span id="cs-cursor-hud">Loading Bridge Sheet Library...</span>
              <span>Wheel: Zoom · Space/Mid-Drag: Pan · Drag Box: Move · 8 Handles: Resize · Ctrl+Z/Y: Undo/Redo</span>
            </div>
          </main>
          <aside id="cs-right-host" class="cs-right"></aside>
        </div>
      </div>
    `;

    bindViewportInteractions();
    const curBt = detectActiveBridgeType();
    const wantSheet = opts.sheetId || st.pendingOpenSheetId || null;
    st.pendingOpenSheetId = null;

    try {
      await loadCatalogForBridge(curBt, wantSheet);
      renderAll();
      requestAnimationFrame(() => fitSheetToViewport());
    } catch (err) {
      const hud = document.getElementById("cs-cursor-hud");
      if (hud) hud.textContent = `Error loading Sheet Studio: ${err.message}`;
      notify(`Sheet Studio load error: ${err.message}`, true);
    }
  }

  function openSheetInStudio(sheetNoOrId) {
    st.pendingOpenSheetId = sheetNoOrId || null;
    if (window.DL_BRIDGE && typeof window.DL_BRIDGE.switchTab === "function") {
      window.DL_BRIDGE.switchTab("sheet_studio");
    }
  }

  window.DL_SHEET_STUDIO = {
    renderSheetStudioTab,
    openSheetInStudio,
    getState: () => st,
    fitSheetToViewport,
  };
})();
