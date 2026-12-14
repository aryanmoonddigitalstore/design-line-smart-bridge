/* ==========================================================================
 * Design Line Smart Bridge — v4.15 Unified Full-Width 3D Rebar Template System,
 * Default-Template 3D Visualizer, Code-Running Template AI & AutoCAD R2018 GFC DXF
 * File: frontend/rebar_studio_panel.js (window.DL_REBAR_STUDIO)
 *
 * Implements Directives K-35, K-36 & K-37:
 *   - Opens in 100% Full-Width Studio mode on the single `Rebar Templates` tab
 *   - Immediately displays the 3D Concrete Component + existing Default Template Rebar
 *     (`THREE.LineSegments` IS:2502 vector polylines — ZERO solid tubes per K-26.3!)
 *   - Clicking any Component or Default/Custom Template updates the 3D cage live
 *   - Dedicated spacious `Template AI` panel runs backend Python template code with
 *     complete IRC:112 / IS:2502 / SP:34 / IRC:SP:114 / IRC:78 rules, registers the
 *     new template, and immediately shows it in the template list & 3D viewport!
 * ========================================================================== */
(function () {
  "use strict";

  const PI = Math.PI;
  const esc = s => String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const unitWt = d => (d * d) / 162.162;
  const roundUp25 = mm => Math.ceil(Math.max(300, mm) / 25) * 25 / 1000;

  // =========================================================================
  // 1. ALL 13 IRC:112 / IRC:78 / IRC:SP:114 / IS:2502 / MoRTH COMPONENTS (K-56)
  // =========================================================================
  const COMPONENTS = {
    tbeam_3g: {
      id: "tbeam_3g", name: "Multi-Girder RCC T-Beam & Deck Slab", short: "RCC T-Beam & Deck", bridgeKey: "rcc_girder",
      defaultCover: 45,
      params: [
        { key: "deckW", label: "Deck Width W (mm)", min: 6500, max: 16000, step: 250, val: 8500 },
        { key: "girderD", label: "Total Depth D (mm)", min: 1000, max: 2800, step: 50, val: 1600 },
        { key: "webB", label: "Web Width bw (mm)", min: 300, max: 650, step: 25, val: 400 },
        { key: "slabT", label: "Deck Slab ts (mm)", min: 200, max: 360, step: 10, val: 225 },
        { key: "span", label: "Span Length L (mm)", min: 10000, max: 32000, step: 500, val: 18000 },
        { key: "nGirders", label: "No. of Girders", min: 2, max: 6, step: 1, val: 3 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "B1", role: "main", desc: "Bottom Layer-1 Through Flexural U-Bars", shape: "21 (U-Bar)", dia: 32, altDia: 0, mode: "count", qty: 4, visible: true, color: "#ef4444" },
        { id: "L2", mark: "B2", role: "curtailed", desc: "Bottom Layer-2 BMD Curtailed Bars (IRC:112)", shape: "00 (Straight)", dia: 25, altDia: 0, mode: "count", qty: 4, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "B3", role: "top_bar", desc: "Top Web Hanger & Support Hogging U-Bars", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "count", qty: 4, visible: true, color: "#06b6d4" },
        { id: "L4", mark: "S1", role: "tie", desc: "4-Legged 3-Zone Closed 135° Shear Stirrups", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 175, legs: 4, visible: true, color: "#3b82f6" },
        { id: "L5", mark: "B4", role: "skin", desc: "Web Both-Face Skin Bars (IRC:112 Cl. 16.5.5)", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "count", qty: 6, visible: true, color: "#10b981" },
        { id: "L6", mark: "D1", role: "deck_tr", desc: "Deck Slab Transverse 2-Mat Main U-Bars", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 140, visible: true, color: "#a855f7" },
        { id: "L7", mark: "D2", role: "link", desc: "Deck Slab Longitudinal Distribution 2-Mat", shape: "00 (Straight)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#14b8a6" },
      ],
    },
    solid_slab: {
      id: "solid_slab", name: "RCC Solid Slab Deck + Crash Barrier", short: "Deck / Solid Slab", bridgeKey: "deck_slab",
      defaultCover: 40,
      params: [
        { key: "slW", label: "Deck Width W (mm)", min: 6500, max: 18000, step: 250, val: 8500 },
        { key: "slD", label: "Slab Thickness D (mm)", min: 200, max: 1100, step: 10, val: 230 },
        { key: "slL", label: "Span Length L (mm)", min: 4000, max: 60000, step: 500, val: 45000 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "SL1", role: "main", desc: "Bottom Main Longitudinal (50% 45° Cranked)", shape: "41 (45° Crank)", dia: 25, altDia: 0, mode: "spacing", qty: 100, visible: true, color: "#ef4444" },
        { id: "L2", mark: "SL2", role: "curtailed", desc: "Top Longitudinal Continuity & Hogging U-Mat", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "SL3", role: "deck_tr", desc: "Top & Bot Transverse Dist. 2-Mat (>=20% Main)", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#3b82f6" },
        { id: "L4", mark: "SL4", role: "top_bar", desc: "Free-Edge / Kerb Stiffening Beam Bars", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "count", qty: 6, visible: true, color: "#06b6d4" },
        { id: "L5", mark: "CB1", role: "haunch", desc: "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#10b981" },
        { id: "L6", mark: "CB2", role: "cb_long", desc: "M40 Crash Barrier Longitudinal Bars (8/Side)", shape: "00 (Straight)", dia: 12, altDia: 0, mode: "count", qty: 8, visible: true, color: "#0ea5e9" },
      ],
    },
    box_2cell: {
      id: "box_2cell", name: "2-Cell RCC Box Culvert / Bridge", short: "Box Culvert", bridgeKey: "box_culvert",
      defaultCover: 75,
      params: [
        { key: "cellW", label: "Clear Cell Width (mm)", min: 2000, max: 6000, step: 250, val: 4000 },
        { key: "cellH", label: "Clear Cell Height (mm)", min: 2000, max: 5500, step: 250, val: 3500 },
        { key: "wallT", label: "Wall / Slab Thick (mm)", min: 300, max: 750, step: 25, val: 450 },
        { key: "barrel", label: "Barrel Length (mm)", min: 7500, max: 20000, step: 500, val: 12000 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "C1", role: "main", desc: "Top & Bot Slab Outer-Face Main U-Mats", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#ef4444" },
        { id: "L2", mark: "C2", role: "curtailed", desc: "Top Soffit & Bot Raft Inner-Face Tension Mats", shape: "00 (Straight)", dia: 20, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "C3", role: "tie", desc: "Wall Verticals (Both Faces, SP:34 Inward Hook)", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "spacing", qty: 140, visible: true, color: "#3b82f6" },
        { id: "L4", mark: "C4", role: "haunch", desc: "45° Diagonal Corner Haunch Bars (8 Corners)", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#10b981" },
        { id: "L5", mark: "C5", role: "skin", desc: "Barrel Longitudinal Distribution (4 Slab Mats)", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#a855f7" },
        { id: "L6", mark: "C6", role: "link", desc: "Support Shear-Zone Vertical Cross-Links (MNB)", shape: "31 (Crosstie)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#06b6d4" },
      ],
    },
    pier_cap: {
      id: "pier_cap", name: "Tapered Hammerhead Pier Cap", short: "Pier Cap", bridgeKey: "pier_cap",
      defaultCover: 50,
      params: [
        { key: "capL", label: "Cap Length L (mm)", min: 5000, max: 14000, step: 250, val: 8500 },
        { key: "capW", label: "Cap Width W (mm)", min: 1400, max: 3200, step: 100, val: 2100 },
        { key: "capD", label: "Root Depth D (mm)", min: 1000, max: 2600, step: 100, val: 1600 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "PC1", role: "main", desc: "Top Cantilever Hogging Layer-1 Main U-Bars", shape: "21 (U-Bar)", dia: 32, altDia: 0, mode: "count", qty: 16, visible: true, color: "#ef4444" },
        { id: "L2", mark: "PC2", role: "top_bar", desc: "Top Cantilever Hogging Layer-2 Over-Pier Bars", shape: "00 (Straight)", dia: 25, altDia: 0, mode: "count", qty: 10, visible: true, color: "#06b6d4" },
        { id: "L3", mark: "PC3", role: "curtailed", desc: "Bottom Tapered Soffit Main Flexural U-Bars", shape: "21 (U-Bar)", dia: 25, altDia: 0, mode: "count", qty: 12, visible: true, color: "#f59e0b" },
        { id: "L4", mark: "PC4", role: "tie", desc: "4-Legged 3-Zone Closed 135° Shear Stirrups", shape: "51 (135° Tie)", dia: 16, altDia: 0, mode: "spacing", qty: 110, endPitchMm: 110, midPitchMm: 160, legs: 4, visible: true, color: "#3b82f6" },
        { id: "L5", mark: "PC5", role: "skin", desc: "Both-Face Deep-Beam Side Crack-Control Bars", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "count", qty: 8, visible: true, color: "#10b981" },
        { id: "L6", mark: "PC6", role: "haunch", desc: "Top Bearing Dispersion / Pedestal Bursting Mesh", shape: "51 (135° Tie)", dia: 10, altDia: 0, mode: "spacing", qty: 100, visible: true, color: "#a855f7" },
      ],
    },
    pier_circ: {
      id: "pier_circ", name: "Circular RCC Pier Column", short: "Circular Pier", bridgeKey: "pier_stem",
      defaultCover: 50,
      params: [
        { key: "dia", label: "Column Diameter Ø (mm)", min: 800, max: 3200, step: 50, val: 1400 },
        { key: "hz", label: "Clear Height H (mm)", min: 2500, max: 16000, step: 250, val: 6500 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "M1", role: "main", desc: "Outer Radial Main Verticals (0.96% rho, L-Hook)", shape: "11 (L-Hook)", dia: 28, altDia: 0, mode: "count", qty: 24, visible: true, color: "#ef4444" },
        { id: "L2", mark: "M2", role: "inner_ring", desc: "Inner Core Secondary / Stiffener Vertical Ring", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "count", qty: 12, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "T1", role: "tie", desc: "Plastic-Hinge 3-Zone Confining Helical Spiral", shape: "77 (Helical)", dia: 12, altDia: 0, mode: "spacing", qty: 85, endPitchMm: 85, midPitchMm: 150, visible: true, color: "#3b82f6" },
        { id: "L4", mark: "T2", role: "diamond_tie", desc: "Internal Core 135° Seismic Diamond Ties", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 175, visible: true, color: "#10b981" },
      ],
    },
    pier_rect: {
      id: "pier_rect", name: "Rectangular / Wall Pier Column", short: "Rect / Wall Pier", bridgeKey: "pier_stem",
      defaultCover: 50,
      params: [
        { key: "bx", label: "Width B (mm)", min: 600, max: 18000, step: 50, val: 1400 },
        { key: "by", label: "Depth D (mm)", min: 600, max: 3500, step: 50, val: 1000 },
        { key: "hz", label: "Clear Height H (mm)", min: 2500, max: 16000, step: 250, val: 6000 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "M1", role: "main", desc: "Perimeter Main Verticals (0.98% rho, Inward L)", shape: "11 (L-Hook)", dia: 25, altDia: 0, mode: "count", qty: 28, visible: true, color: "#ef4444" },
        { id: "L2", mark: "T1", role: "tie", desc: "Plastic-Hinge 3-Zone Outer Closed 135° Ties", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 90, endPitchMm: 90, midPitchMm: 150, visible: true, color: "#3b82f6" },
        { id: "L3", mark: "T2", role: "diamond_tie", desc: "Inner Overlapping 135° Seismic Diamond Ties", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 90, endPitchMm: 90, midPitchMm: 150, visible: true, color: "#f59e0b" },
        { id: "L4", mark: "T3", role: "link", desc: "Orthogonal 135° Seismic Core Cross-Links", shape: "31 (Crosstie)", dia: 12, altDia: 0, mode: "spacing", qty: 90, endPitchMm: 90, midPitchMm: 150, visible: true, color: "#10b981" },
      ],
    },
    pile_cap: {
      id: "pile_cap", name: "RCC Pile Cap & Bored Piles", short: "Foundation & Piles", bridgeKey: "foundation",
      defaultCover: 75,
      params: [
        { key: "pcX", label: "Cap Length Lx (mm)", min: 2200, max: 24000, step: 100, val: 5100 },
        { key: "pcY", label: "Cap Width Ly (mm)", min: 2200, max: 24000, step: 100, val: 5100 },
        { key: "pcD", label: "Cap Thickness D (mm)", min: 1000, max: 3600, step: 100, val: 1800 },
        { key: "pileDia", label: "Pile Diameter Ø (mm)", min: 800, max: 2200, step: 100, val: 1200 },
        { key: "pileLen", label: "Bored Pile Length (mm)", min: 3000, max: 45000, step: 500, val: 12000 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "F1", role: "main", desc: "Bottom X-Dir Heavy Main U-Mat (Strut-Tie)", shape: "21 (U-Bar)", dia: 28, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#ef4444" },
        { id: "L2", mark: "F2", role: "deck_tr", desc: "Bottom Y-Dir Heavy Main U-Mat (Strut-Tie)", shape: "21 (U-Bar)", dia: 28, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "F3", role: "curtailed", desc: "Top X-Dir Uplift & Shrinkage U-Mat", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#a855f7" },
        { id: "L4", mark: "F4", role: "top_bar", desc: "Top Y-Dir Uplift & Shrinkage U-Mat", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#ec4899" },
        { id: "L5", mark: "F5", role: "link", desc: "Side-Face Perimeter Bursting & Shrinkage Binders", shape: "51 (135° Tie)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#06b6d4" },
        { id: "L6", mark: "PP1", role: "skin", desc: "4×DIA 1200 Bored Pile Verticals (0.87% rho)", shape: "11 (L-Hook)", dia: 25, altDia: 0, mode: "count", qty: 20, visible: true, color: "#10b981" },
        { id: "L7", mark: "PP2", role: "tie", desc: "Bored Pile 3-Zone Confining Helical Spiral", shape: "77 (Helical)", dia: 12, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 175, visible: true, color: "#3b82f6" },
      ],
    },
    abutment: {
      id: "abutment", name: "Concentric Wall Abutment & Dirt Wall", short: "Wall Abutment", bridgeKey: "abutment",
      defaultCover: 75,
      params: [
        { key: "abL", label: "Wall Width W (mm)", min: 6000, max: 14000, step: 250, val: 8500 },
        { key: "abH", label: "Stem Height H (mm)", min: 2800, max: 9500, step: 250, val: 5000 },
        { key: "abT", label: "Stem Thick ts (mm)", min: 600, max: 1600, step: 50, val: 1000 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "A1", role: "main", desc: "Earth-Face Primary Verticals (50% Cut-Off)", shape: "11 (L-Hook)", dia: 28, altDia: 20, mode: "spacing", qty: 125, visible: true, color: "#ef4444" },
        { id: "L2", mark: "A2", role: "curtailed", desc: "Stream/Front-Face Secondary Verticals (L-Hook)", shape: "11 (L-Hook)", dia: 20, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "A3", role: "tie", desc: "Both-Face Full-Height Horizontal Binders", shape: "11 (L-Hook)", dia: 16, altDia: 0, mode: "spacing", qty: 125, endPitchMm: 125, midPitchMm: 125, visible: true, color: "#3b82f6" },
        { id: "L4", mark: "A4", role: "link", desc: "Through-Stem 135° Shear & Anti-Buckling Links", shape: "31 (Crosstie)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#a855f7" },
        { id: "L5", mark: "A5", role: "top_bar", desc: "Abutment Seat Cap Top & Bot Longitudinal Bars", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "count", qty: 10, visible: true, color: "#06b6d4" },
        { id: "L6", mark: "DW1", role: "haunch", desc: "Dirt-Wall U-Hairpin (Above Corbel) + Bracket", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#10b981" },
      ],
    },
    psci_girder: {
      id: "psci_girder", name: "Precast 3-Zone PSC L-Girder / I-Beam", short: "PSC I-Girder", bridgeKey: "rcc_girder",
      defaultCover: 40,
      params: [
        { key: "deckW", label: "Bridge Deck Width W (mm)", min: 6500, max: 16000, step: 200, val: 8400 },
        { key: "girderD", label: "Composite Depth D (mm)", min: 1200, max: 3600, step: 20, val: 3020 },
        { key: "webB", label: "Mid-Web Width bw (mm)", min: 220, max: 500, step: 10, val: 300 },
        { key: "bulbW", label: "Bottom Bulb / End-Block Width (mm)", min: 500, max: 1200, step: 20, val: 900 },
        { key: "topFlangeW", label: "Top Flange Width btf (mm)", min: 650, max: 1400, step: 25, val: 1000 },
        { key: "slabT", label: "Deck Slab ts (mm)", min: 180, max: 360, step: 10, val: 220 },
        { key: "span", label: "Girder Length L (mm)", min: 11500, max: 55000, step: 500, val: 44500 },
        { key: "endBlockL", label: "Solid End-Block L_eb (mm)", min: 1200, max: 3200, step: 100, val: 2300 },
        { key: "taperL", label: "Web Taper Zone L_tap (mm)", min: 1000, max: 3000, step: 100, val: 2000 },
        { key: "nGirders", label: "No. of L-Girders", min: 2, max: 6, step: 1, val: 3 },
      ],
      defaultLayers: () => [
        { id: "L0", mark: "PT1", role: "pt_tendon", desc: "Splayed Parabolic PT Cables (6×19T15.2 LRPC, ±200mm Bulb Splay)", shape: "PT (Parabolic)", dia: 16, altDia: 0, mode: "count", qty: 6, strandsPerCable: 19, visible: true, color: "#d946ef" },
        { id: "L1", mark: "a1", role: "tie", desc: "Web 3-Zone Stirrups: 4L Varying (a3 @100) → 2L (a2 @100 / a1 @150)", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 150, legs: 4, visible: true, color: "#ec4899" },
        { id: "L2", mark: "d1", role: "tf_hairpin", desc: "Top-Flange Transverse Hairpins (d3 @100 / d2 @150 / d1 @200)", shape: "21 (U-Bar)", dia: 10, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 200, visible: true, color: "#8b5cf6" },
        { id: "L3", mark: "e1", role: "shear_loop", desc: "Composite Deck Shear-Connector Loops (e3 @100 / e2 @150 / e1 @200)", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 200, legs: 2, visible: true, color: "#3b82f6" },
        { id: "L4", mark: "b1", role: "top_bar", desc: "Top Flange Top Longitudinal Bars (10 Nos)", shape: "00 (Straight)", dia: 12, altDia: 0, mode: "count", qty: 10, visible: true, color: "#06b6d4" },
        { id: "L5", mark: "c1", role: "tf_soffit", desc: "Top Flange Sloped Underside Bars (2×5 Nos)", shape: "00 (Straight)", dia: 10, altDia: 0, mode: "count", qty: 10, visible: true, color: "#0ea5e9" },
        { id: "L6", mark: "g1", role: "main", desc: "Bottom Bulb Soffit Main Longitudinal Bars (6 Nos)", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "count", qty: 6, visible: true, color: "#ef4444" },
        { id: "L7", mark: "k1", role: "bulb_side", desc: "Bottom Bulb Side & End-Block Splice Bars (k1+k1a, 2×6 Nos, 600 Lap)", shape: "00 (Straight)", dia: 10, altDia: 0, mode: "count", qty: 12, visible: true, color: "#e11d48" },
        { id: "L8", mark: "j1", role: "bulb_link", desc: "Bottom Bulb Splayed Confinement Links (j3 @100 / j2 @150 / j1 @200)", shape: "51 (135° Tie)", dia: 10, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 200, visible: true, color: "#f97316" },
        { id: "L9", mark: "h1", role: "eb_outer_skin", desc: "End-Block & Taper Cranked Outer-Face Bars (2×12 Nos + 600 Ld)", shape: "41 (45° Crank)", dia: 12, altDia: 0, mode: "count", qty: 24, visible: true, color: "#dc2626" },
        { id: "L10", mark: "i1", role: "skin", desc: "Web Both-Face Continuous Longitudinal Skin Bars (2×12 Nos)", shape: "00 (Straight)", dia: 10, altDia: 0, mode: "count", qty: 24, visible: true, color: "#f59e0b" },
        { id: "L11", mark: "m1", role: "bearing_mesh", desc: "Bearing 2-Layer Serpentine Mesh Type 'm1' (8Ø @ 75 c/c, 675×675)", shape: "21 (U-Bar)", dia: 8, altDia: 0, mode: "spacing", qty: 75, visible: true, color: "#eab308" },
        { id: "L12", mark: "PB1", role: "haunch", desc: "End-Block T20 Helical Anchorage Bursting Spirals (IRC:SP:105)", shape: "77 (Helical)", dia: 20, altDia: 0, mode: "spacing", qty: 60, visible: true, color: "#10b981" },
      ],
    },
    psc_box_1cell: {
      id: "psc_box_1cell", name: "Hollow Single-Cell PSC Box Girder", short: "PSC Box Girder", bridgeKey: "rcc_girder",
      defaultCover: 45,
      params: [
        { key: "deckW", label: "Top Deck Width W (mm)", min: 7500, max: 16500, step: 250, val: 10500 },
        { key: "boxD", label: "Box Depth D (mm)", min: 1500, max: 4200, step: 50, val: 2100 },
        { key: "botW", label: "Bottom Soffit Width (mm)", min: 3400, max: 9000, step: 100, val: 5200 },
        { key: "webT", label: "Web Thickness (mm)", min: 320, max: 700, step: 20, val: 420 },
        { key: "topT", label: "Top Slab Thick (mm)", min: 220, max: 450, step: 10, val: 260 },
        { key: "botT", label: "Bottom Slab Thick (mm)", min: 220, max: 500, step: 10, val: 260 },
        { key: "span", label: "Span Length L (mm)", min: 22000, max: 65000, step: 500, val: 35000 },
      ],
      defaultLayers: () => [
        { id: "L0", mark: "PT1", role: "pt_tendon", desc: "Twin-Web Parabolic PT Cables (4/Web = 8×19T15.2 LRPC)", shape: "PT (Parabolic)", dia: 16, altDia: 0, mode: "count", qty: 4, strandsPerCable: 19, visible: true, color: "#d946ef" },
        { id: "L1", mark: "BX1", role: "main", desc: "Bottom Soffit Slab Longitudinal 2-Mat Bars", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#ef4444" },
        { id: "L2", mark: "BX2", role: "top_bar", desc: "Top Deck & Cantilever Longitudinal 2-Mat", shape: "00 (Straight)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#06b6d4" },
        { id: "L3", mark: "BX3", role: "deck_tr", desc: "Top Cantilever Deck Transverse 2-Mat U-Bars", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 140, visible: true, color: "#a855f7" },
        { id: "L4", mark: "BX4", role: "curtailed", desc: "Bottom Soffit Slab Transverse 2-Mat U-Bars", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#f59e0b" },
        { id: "L5", mark: "BX5", role: "tie", desc: "Twin Web 4-Leg 3-Zone Closed 135° Stirrups", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 175, legs: 4, visible: true, color: "#3b82f6" },
        { id: "L6", mark: "BX6", role: "skin", desc: "Twin Web Both-Face Longitudinal Skin Bars", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "count", qty: 12, visible: true, color: "#10b981" },
        { id: "L7", mark: "BX7", role: "haunch", desc: "45° Internal Box Corner Haunch Bars (4 Nos)", shape: "00 (Straight)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#ec4899" },
      ],
    },
    cross_girder: {
      id: "cross_girder", name: "RCC End / Int Cross-Girder & Diaphragm", short: "Cross-Girder", bridgeKey: "cross_girder",
      defaultCover: 45,
      params: [
        { key: "cgL", label: "Clear Width L (mm)", min: 3000, max: 16000, step: 250, val: 6200 },
        { key: "cgD", label: "Diaphragm Depth D (mm)", min: 700, max: 3200, step: 20, val: 2540 },
        { key: "cgW", label: "Diaphragm Width b (mm)", min: 250, max: 600, step: 25, val: 400 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "CG1", role: "main", desc: "Bottom Main Flexural & Jacking U-Bars", shape: "21 (U-Bar)", dia: 25, altDia: 0, mode: "count", qty: 6, visible: true, color: "#ef4444" },
        { id: "L2", mark: "CG2", role: "top_bar", desc: "Top Support Continuity Hogging U-Bars", shape: "21 (U-Bar)", dia: 20, altDia: 0, mode: "count", qty: 4, visible: true, color: "#06b6d4" },
        { id: "L3", mark: "CG3", role: "tie", desc: "4-Legged 3-Zone Closed 135° Shear Stirrups", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 100, endPitchMm: 100, midPitchMm: 150, legs: 4, visible: true, color: "#3b82f6" },
        { id: "L4", mark: "CG4", role: "skin", desc: "Both-Face Side Crack-Control Skin Bars", shape: "00 (Straight)", dia: 12, altDia: 0, mode: "count", qty: 6, visible: true, color: "#10b981" },
        { id: "L5", mark: "CG5", role: "link", desc: "Horizontal 135° Diaphragm Web Cross-Links", shape: "31 (Crosstie)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#f59e0b" },
      ],
    },
    open_footing: {
      id: "open_footing", name: "RCC Open Spread Footing / Raft + Starters", short: "Open Footing", bridgeKey: "foundation",
      defaultCover: 75,
      params: [
        { key: "ftX", label: "Footing Width Lx (mm)", min: 2800, max: 9000, step: 200, val: 4800 },
        { key: "ftY", label: "Footing Length Ly (mm)", min: 4000, max: 14000, step: 250, val: 8200 },
        { key: "ftD", label: "Footing Depth D (mm)", min: 700, max: 2200, step: 50, val: 1200 },
        { key: "pedW", label: "Pier Starter Width (mm)", min: 900, max: 2800, step: 100, val: 1600 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "OF1", role: "main", desc: "Footing Bottom X-Dir Main Flexural U-Mat", shape: "21 (U-Bar)", dia: 25, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#ef4444" },
        { id: "L2", mark: "OF2", role: "deck_tr", desc: "Footing Bottom Y-Dir Main Flexural U-Mat", shape: "21 (U-Bar)", dia: 25, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "OF3", role: "curtailed", desc: "Footing Top X-Dir Uplift & Temp. U-Mat", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#a855f7" },
        { id: "L4", mark: "OF4", role: "top_bar", desc: "Footing Top Y-Dir Uplift & Temp. U-Mat", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#ec4899" },
        { id: "L5", mark: "OF5", role: "link", desc: "Perimeter Side-Face Crack-Control Binders", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#06b6d4" },
        { id: "L6", mark: "OF6", role: "skin", desc: "Pier Starter Dowels (90° L-Base on Bot Mat)", shape: "11 (L-Hook)", dia: 25, altDia: 0, mode: "count", qty: 20, visible: true, color: "#10b981" },
      ],
    },
    composite_steel_girder: {
      id: "composite_steel_girder", name: "Composite Steel Plate Girder & RCC Deck", short: "Composite Steel Girder", bridgeKey: "rcc_girder",
      defaultCover: 40,
      params: [
        { key: "deckW", label: "Deck Width W (mm)", min: 6500, max: 18000, step: 250, val: 11850 },
        { key: "girderD", label: "Steel Girder Depth Ds (mm)", min: 1000, max: 3200, step: 50, val: 2100 },
        { key: "slabT", label: "Composite Deck Slab ts (mm)", min: 200, max: 320, step: 10, val: 250 },
        { key: "span", label: "Span Length L (mm)", min: 12000, max: 60000, step: 500, val: 36000 },
        { key: "nGirders", label: "No. of Steel Girders", min: 2, max: 6, step: 1, val: 4 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "DS-1", role: "deck_tr", desc: "Composite Deck Top Transverse Main U-Bars", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#dc2626" },
        { id: "L2", mark: "DS-2", role: "main", desc: "Composite Deck Bottom Transverse Main U-Bars", shape: "21 (U-Bar)", dia: 16, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#2563eb" },
        { id: "L3", mark: "DS-4", role: "top_bar", desc: "Deck Top Longitudinal Distribution Bars", shape: "21 (U-Bar)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#16a34a" },
        { id: "L4", mark: "DS-5", role: "link", desc: "Deck Bottom Longitudinal Distribution Bars", shape: "00 (Straight)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#0284c7" },
        { id: "L5", mark: "DS-15", role: "cb_loop", desc: "M40 New Jersey Crash Barrier Stirrups (IRC:5)", shape: "21 (U-Bar)", dia: 12, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#ec4899" },
        { id: "L6", mark: "DS-14", role: "cb_long", desc: "M40 Crash Barrier Longitudinal Bars", shape: "00 (Straight)", dia: 12, altDia: 0, mode: "count", qty: 10, visible: true, color: "#db2777" },
      ],
    },
    well_caisson: {
      id: "well_caisson", name: "Circular Hollow RCC Well Foundation & Cap", short: "Well Foundation", bridgeKey: "foundation",
      defaultCover: 75,
      params: [
        { key: "wellDia", label: "Outer Well Dia Ø (mm)", min: 4500, max: 12000, step: 250, val: 7000 },
        { key: "steinT", label: "Steining Thickness (mm)", min: 750, max: 2200, step: 50, val: 1100 },
        { key: "wellH", label: "Steining Height H (mm)", min: 6000, max: 26000, step: 500, val: 14000 },
        { key: "capD", label: "Well Cap Thick D (mm)", min: 1200, max: 2800, step: 100, val: 1800 },
      ],
      defaultLayers: () => [
        { id: "L1", mark: "WL1", role: "main", desc: "Outer Steining Vertical Ring Bars (IRC:78)", shape: "11 (L-Hook)", dia: 25, altDia: 0, mode: "count", qty: 64, visible: true, color: "#ef4444" },
        { id: "L2", mark: "WL2", role: "inner_ring", desc: "Inner Steining Vertical Ring (Outward Cap L)", shape: "11 (L-Hook)", dia: 20, altDia: 0, mode: "count", qty: 48, visible: true, color: "#f59e0b" },
        { id: "L3", mark: "WL3", role: "tie", desc: "Outer Steining Full-Height Circular Hoops", shape: "51 (135° Tie)", dia: 16, altDia: 0, mode: "spacing", qty: 125, endPitchMm: 125, midPitchMm: 125, visible: true, color: "#3b82f6" },
        { id: "L4", mark: "WL4", role: "link", desc: "Inner Steining Full-Height Circular Hoops", shape: "51 (135° Tie)", dia: 12, altDia: 0, mode: "spacing", qty: 150, visible: true, color: "#06b6d4" },
        { id: "L5", mark: "WL5", role: "deck_tr", desc: "Solid Well Cap X-Dir Heavy 2-Mat (Bot & Top)", shape: "21 (U-Bar)", dia: 28, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#10b981" },
        { id: "L6", mark: "WL6", role: "top_bar", desc: "Solid Well Cap Y-Dir Heavy 2-Mat (Bot & Top)", shape: "21 (U-Bar)", dia: 28, altDia: 0, mode: "spacing", qty: 125, visible: true, color: "#a855f7" },
      ],
    },
  };

  const BRIDGE_COMP_LABELS = {
    deck_slab: { title: "Deck Slab", icon: "▭" },
    rcc_girder: { title: "Main Girder / Box / Slab", icon: "⊤" },
    cross_girder: { title: "Cross-Girder / Diaphragm", icon: "┼" },
    box_culvert: { title: "RCC Box Cells", icon: "⊞" },
    pier_cap: { title: "Pier Cap", icon: "⏥" },
    pier_stem: { title: "Pier Column / Stem", icon: "║" },
    foundation: { title: "Foundation (Pile/Open/Well)", icon: "⏚" },
    abutment: { title: "Abutment & Dirt Wall", icon: "⫿" },
  };

  // Axis-locked Building-Block Roles per Component (RebarTemplateSpec v2 — 100% synced with Python!)
  const COMPONENT_ROLES = {
    tbeam_3g: [
      { role: "main", label: "Bottom Main Layer-1 (Through / U-Hook)", mode: "count", shape: "21 (U-Bar)", color: "#ef4444" },
      { role: "curtailed", label: "Bottom Layer-2 (Curtailed / 45° Crank)", mode: "count", shape: "00 (Straight)", color: "#f59e0b" },
      { role: "top_bar", label: "Top Hanger / Hogging Bars", mode: "count", shape: "21 (U-Bar)", color: "#06b6d4" },
      { role: "tie", label: "Web Shear Closed 135° Stirrups (2L/4L/6L)", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
      { role: "skin", label: "Web Side-Face Skin Bars (IRC:112)", mode: "count", shape: "00 (Straight)", color: "#10b981" },
      { role: "deck_tr", label: "Deck Slab Top & Bot Transverse Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#a855f7" },
      { role: "link", label: "Deck Slab Longitudinal Distribution 2-Mat", mode: "spacing", shape: "00 (Straight)", color: "#14b8a6" },
      { role: "cb_loop", label: "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", mode: "spacing", shape: "21 (U-Bar)", color: "#ec4899" },
      { role: "cb_long", label: "M40 Crash Barrier Longitudinal Bars (6/Side)", mode: "count", shape: "00 (Straight)", color: "#0ea5e9" },
    ],
    solid_slab: [
      { role: "pt_tendon", label: "Post-Tensioned Parabolic PT Tendons (7T15.2 LRPC)", mode: "spacing", shape: "PT (Parabolic)", color: "#d946ef" },
      { role: "main", label: "Bottom Main Flexural Mat (Straight / Crank)", mode: "spacing", shape: "41 (45° Crank)", color: "#ef4444" },
      { role: "curtailed", label: "Top Hogging / Longitudinal Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#f59e0b" },
      { role: "top_bar", label: "Free-Edge / Kerb Stiffening Beam Bars", mode: "count", shape: "21 (U-Bar)", color: "#06b6d4" },
      { role: "deck_tr", label: "Transverse Distribution 2-Mat (>=20% Main)", mode: "spacing", shape: "00 (Straight)", color: "#3b82f6" },
      { role: "deck_tr_top", label: "Deck Slab Top Transverse Main Mat (d1)", mode: "spacing", shape: "21 (U-Bar)", color: "#3b82f6" },
      { role: "deck_tr_bot", label: "Deck Slab Bottom Transverse Main Mat (d3)", mode: "spacing", shape: "21 (U-Bar)", color: "#2563eb" },
      { role: "end_edge", label: "Expansion-Joint End & Edge U-Hairpins (d7/d8)", mode: "spacing", shape: "21 (U-Bar)", color: "#14b8a6" },
      { role: "end_burst", label: "End-Zone PT Anchorage Bursting Ties (135°)", mode: "spacing", shape: "51 (135° Tie)", color: "#8b5cf6" },
      { role: "haunch", label: "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", mode: "spacing", shape: "21 (U-Bar)", color: "#10b981" },
      { role: "cb_long", label: "M40 Crash Barrier Longitudinal Bars (8/Side)", mode: "count", shape: "00 (Straight)", color: "#0ea5e9" },
    ],
    box_2cell: [
      { role: "main", label: "Top & Bot Slab Outer-Face Main U-Mats", mode: "spacing", shape: "21 (U-Bar)", color: "#ef4444" },
      { role: "curtailed", label: "Top Soffit & Bot Raft Inner-Face Tension Mats", mode: "spacing", shape: "00 (Straight)", color: "#f59e0b" },
      { role: "tie", label: "Outer & Inner Wall Verticals (Inward SP:34)", mode: "spacing", shape: "21 (U-Bar)", color: "#3b82f6" },
      { role: "haunch", label: "45° Diagonal Corner Haunch Bars (8 Corners)", mode: "spacing", shape: "00 (Straight)", color: "#10b981" },
      { role: "skin", label: "Barrel Longitudinal Distribution (4 Slab Mats)", mode: "spacing", shape: "00 (Straight)", color: "#a855f7" },
      { role: "link", label: "Support Shear-Zone Vertical Cross-Links (MNB)", mode: "spacing", shape: "31 (Crosstie)", color: "#06b6d4" },
      { role: "wall_dist", label: "Wall Both-Face Horizontal Distribution Bars", mode: "spacing", shape: "00 (Straight)", color: "#ec4899" },
    ],
    pier_cap: [
      { role: "main", label: "Top Cantilever Hogging Layer-1 U-Bars", mode: "count", shape: "21 (U-Bar)", color: "#ef4444" },
      { role: "top_bar", label: "Top Cantilever Hogging Layer-2 Over-Pier Bars", mode: "count", shape: "00 (Straight)", color: "#06b6d4" },
      { role: "curtailed", label: "Tapered Soffit Bottom Main U-Bars", mode: "count", shape: "21 (U-Bar)", color: "#f59e0b" },
      { role: "tie", label: "Closed 135° Shear Stirrups (2L/4L/6L)", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
      { role: "skin", label: "Side-Face Deep-Beam Crack-Control Bars", mode: "count", shape: "00 (Straight)", color: "#10b981" },
      { role: "haunch", label: "Top Bearing Dispersion / Pedestal Bursting Mesh", mode: "spacing", shape: "51 (135° Tie)", color: "#a855f7" },
      { role: "ped_cage", label: "250 mm Bearing Pedestal Closed Bursting Cages", mode: "spacing", shape: "51 (135° Tie)", color: "#ec4899" },
    ],
    pier_circ: [
      { role: "main", label: "Outer Ring Vertical Bars (Inward 90° L)", mode: "count", shape: "11 (L-Hook)", color: "#ef4444" },
      { role: "inner_ring", label: "Inner 2nd Concentric Ring Verticals", mode: "count", shape: "00 (Straight)", color: "#f59e0b" },
      { role: "tie", label: "Plastic-Hinge 3-Zone Helical Spiral / Hoops", mode: "spacing", shape: "77 (Helical)", color: "#3b82f6" },
      { role: "diamond_tie", label: "Internal Seismic Cross / Diamond Core Ties", mode: "spacing", shape: "51 (135° Tie)", color: "#10b981" },
      { role: "hinge_hoop", label: "Plastic-Hinge Extra Master Confinement Hoops", mode: "spacing", shape: "51 (135° Tie)", color: "#a855f7" },
    ],
    pier_rect: [
      { role: "main", label: "Perimeter Face Vertical Bars (Inward 90° L)", mode: "count", shape: "11 (L-Hook)", color: "#ef4444" },
      { role: "tie", label: "Plastic-Hinge 3-Zone Outer Closed 135° Ties", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
      { role: "diamond_tie", label: "Inner Overlapping 135° Seismic Diamond Ties", mode: "spacing", shape: "51 (135° Tie)", color: "#f59e0b" },
      { role: "link", label: "Orthogonal 135° Seismic Core Cross-Links", mode: "spacing", shape: "31 (Crosstie)", color: "#10b981" },
      { role: "cap_grid", label: "Base Hinge & Cap-Interface Anti-Bursting Grid", mode: "spacing", shape: "51 (135° Tie)", color: "#a855f7" },
    ],
    pile_cap: [
      { role: "main", label: "Pile-Cap Bottom X-Dir Heavy U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#ef4444" },
      { role: "deck_tr", label: "Pile-Cap Bottom Y-Dir Heavy U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#f59e0b" },
      { role: "curtailed", label: "Pile-Cap Top X-Dir Uplift U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#a855f7" },
      { role: "top_bar", label: "Pile-Cap Top Y-Dir Uplift U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#ec4899" },
      { role: "link", label: "Side-Face Perimeter Bursting & Shrinkage Binders", mode: "spacing", shape: "51 (135° Tie)", color: "#06b6d4" },
      { role: "chair_link", label: "Vertical Mat-Support & Punching Shear Chairs", mode: "spacing", shape: "31 (Crosstie)", color: "#84cc16" },
      { role: "skin", label: "Bored Pile Main Verticals (Inward 90° Ld)", mode: "count", shape: "11 (L-Hook)", color: "#10b981" },
      { role: "tie", label: "Bored Pile 3-Zone Helical Spiral (135° Hooks)", mode: "spacing", shape: "77 (Helical)", color: "#3b82f6" },
    ],
    abutment: [
      { role: "main", label: "Earth-Face Stem Verticals (s1/s1a 50% Cut-Off)", mode: "spacing", shape: "11 (L-Hook)", color: "#ef4444" },
      { role: "curtailed", label: "River/Front-Face Stem Verticals (s1b L-Hook)", mode: "spacing", shape: "11 (L-Hook)", color: "#f59e0b" },
      { role: "end_vert", label: "Shaft Transverse End-Face Verticals (s2)", mode: "count", shape: "21 (U-Bar)", color: "#fb923c" },
      { role: "tie", label: "Both-Face Full-Height Horizontal Binders", mode: "spacing", shape: "11 (L-Hook)", color: "#3b82f6" },
      { role: "earth_horz", label: "Earth-Face Horizontal Binder U-Bars (s3)", mode: "spacing", shape: "11 (L-Hook)", color: "#3b82f6" },
      { role: "front_horz", label: "Front/Other-Face Horizontal Binders (s3a)", mode: "spacing", shape: "11 (L-Hook)", color: "#60a5fa" },
      { role: "link", label: "Through-Stem 135° Shear & Anti-Buckling Links (s4)", mode: "spacing", shape: "31 (Crosstie)", color: "#a855f7" },
      { role: "top_bar", label: "Abutment Seat Cap Top & Bot Longitudinal Bars (c1/c2)", mode: "count", shape: "21 (U-Bar)", color: "#06b6d4" },
      { role: "cap_side", label: "Abutment Cap Front & Rear Face Skin U-Bars (c3/c4)", mode: "count", shape: "21 (U-Bar)", color: "#22d3ee" },
      { role: "cap_tie", label: "Abutment Seat Cap Closed 135° Shear Stirrups (c5)", mode: "spacing", shape: "51 (135° Tie)", color: "#ec4899" },
      { role: "haunch", label: "Corbel-Safe Dirt-Wall Earth-Face Verticals (d1)", mode: "spacing", shape: "21 (U-Bar)", color: "#10b981" },
      { role: "dw_front", label: "Dirt-Wall Front-Face Verticals & Bracket Diagonal (d2/d8)", mode: "spacing", shape: "11 (L-Hook)", color: "#34d399" },
      { role: "dw_dist", label: "Dirt-Wall Both-Face Horizontal Distribution (d3..d7)", mode: "spacing", shape: "00 (Straight)", color: "#84cc16" },
      { role: "ped_vert", label: "Bearing Pedestal Orthogonal Vertical U-Bars (p1/p2)", mode: "spacing", shape: "21 (U-Bar)", color: "#e11d48" },
      { role: "ped_tie", label: "Bearing Pedestal Horizontal Ties & Mesh (p3/m1)", mode: "spacing", shape: "51 (135° Tie)", color: "#f43f5e" },
      { role: "ret_vert", label: "Return Wall Earth & Outer Face Verticals (r2/r3/r3a)", mode: "spacing", shape: "11 (L-Hook)", color: "#14b8a6" },
      { role: "ret_horz", label: "Return Wall Earth & Outer Face Horizontals (r1/r4..r11)", mode: "spacing", shape: "11 (L-Hook)", color: "#0d9488" },
      { role: "stopper_cage", label: "Seismic Stoppers Anchor & Stirrup Cages (Ts/Ls/m2)", mode: "spacing", shape: "51 (135° Tie)", color: "#eab308" },
    ],
    psci_girder: [
      { role: "pt_tendon", label: "Splayed Parabolic PT Cables (12T15.2 / 19T15.2 LRPC)", mode: "count", shape: "PT (Parabolic)", color: "#d946ef" },
      { role: "tie", label: "Web 3-Zone Varying Stirrups a3(4L)→a2→a1(2L)", mode: "spacing", shape: "51 (135° Tie)", color: "#ec4899" },
      { role: "tf_hairpin", label: "Top-Flange Transverse Hairpins (d1/d2/d3)", mode: "spacing", shape: "21 (U-Bar)", color: "#8b5cf6" },
      { role: "shear_loop", label: "Composite Deck Shear-Connector Loops (e1/e2/e3)", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
      { role: "top_bar", label: "Top Flange Top Longitudinal Bars (b1)", mode: "count", shape: "00 (Straight)", color: "#06b6d4" },
      { role: "tf_soffit", label: "Top Flange Sloped Underside Bars (c1)", mode: "count", shape: "00 (Straight)", color: "#0ea5e9" },
      { role: "main", label: "Bottom Bulb Soffit Main Bars (g1)", mode: "count", shape: "00 (Straight)", color: "#ef4444" },
      { role: "bulb_side", label: "Bottom Bulb Side & Splice Bars (k1 + k1a Lap)", mode: "count", shape: "00 (Straight)", color: "#e11d48" },
      { role: "bulb_link", label: "Bottom Bulb Splayed Confinement Links (j1/j2/j3)", mode: "spacing", shape: "51 (135° Tie)", color: "#f97316" },
      { role: "eb_outer_skin", label: "End-Block & Taper Cranked Outer Bars (h1)", mode: "count", shape: "41 (45° Crank)", color: "#dc2626" },
      { role: "skin", label: "Web Both-Face Longitudinal Skin Bars (i1)", mode: "count", shape: "00 (Straight)", color: "#f59e0b" },
      { role: "bearing_mesh", label: "Bearing 2-Layer Serpentine Mesh Type 'm1' (8Ø @ 75)", mode: "spacing", shape: "21 (U-Bar)", color: "#eab308" },
      { role: "haunch", label: "End-Block Helical Bursting Spirals (PB1)", mode: "spacing", shape: "77 (Helical)", color: "#10b981" },
    ],
    psc_box_1cell: [
      { role: "pt_tendon", label: "Twin-Web Parabolic PT Cables (19T15.2 LRPC)", mode: "count", shape: "PT (Parabolic)", color: "#d946ef" },
      { role: "main", label: "Bottom Soffit Slab Longitudinal 2-Mat Bars", mode: "spacing", shape: "00 (Straight)", color: "#ef4444" },
      { role: "top_bar", label: "Top Deck & Cantilever Longitudinal 2-Mat", mode: "spacing", shape: "00 (Straight)", color: "#06b6d4" },
      { role: "deck_tr", label: "Top Cantilever Deck Transverse 2-Mat U-Bars", mode: "spacing", shape: "21 (U-Bar)", color: "#a855f7" },
      { role: "curtailed", label: "Bottom Soffit Slab Transverse 2-Mat U-Bars", mode: "spacing", shape: "21 (U-Bar)", color: "#f59e0b" },
      { role: "tie", label: "Twin Web 4-Leg 3-Zone Closed 135° Stirrups", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
      { role: "skin", label: "Twin Web Both-Face Longitudinal Skin Bars", mode: "count", shape: "00 (Straight)", color: "#10b981" },
      { role: "haunch", label: "45° Internal Box Corner Haunch Bars (4 Nos)", mode: "spacing", shape: "00 (Straight)", color: "#ec4899" },
      { role: "cb_loop", label: "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", mode: "spacing", shape: "21 (U-Bar)", color: "#f43f5e" },
      { role: "cb_long", label: "M40 Crash Barrier Longitudinal Bars (6/Side)", mode: "count", shape: "00 (Straight)", color: "#0ea5e9" },
    ],
    cross_girder: [
      { role: "main", label: "Bottom Main Flexural & Jacking U-Bars", mode: "count", shape: "21 (U-Bar)", color: "#ef4444" },
      { role: "top_bar", label: "Top Support Continuity Hogging U-Bars", mode: "count", shape: "21 (U-Bar)", color: "#06b6d4" },
      { role: "tie", label: "4-Legged 3-Zone Closed 135° Shear Stirrups", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
      { role: "skin", label: "Both-Face Side Crack-Control Skin Bars", mode: "count", shape: "00 (Straight)", color: "#10b981" },
      { role: "link", label: "Horizontal 135° Diaphragm Web Cross-Links", mode: "spacing", shape: "31 (Crosstie)", color: "#f59e0b" },
      { role: "jack_mesh", label: "100T Jacking Pad Anti-Splitting Mesh (005 Std)", mode: "spacing", shape: "51 (135° Tie)", color: "#a855f7" },
      { role: "deck_cont", label: "Top Monolithic Deck & Exp-Joint Edge U-Bars", mode: "spacing", shape: "21 (U-Bar)", color: "#ec4899" },
    ],
    open_footing: [
      { role: "main", label: "Footing Bottom X-Dir Main Hooked U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#ef4444" },
      { role: "deck_tr", label: "Footing Bottom Y-Dir Main Hooked U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#f59e0b" },
      { role: "curtailed", label: "Footing Top X-Dir Uplift & Temp. U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#a855f7" },
      { role: "top_bar", label: "Footing Top Y-Dir Uplift & Temp. U-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#ec4899" },
      { role: "link", label: "Perimeter Side-Face Crack-Control Binders", mode: "spacing", shape: "51 (135° Tie)", color: "#06b6d4" },
      { role: "skin", label: "Pier / Wall Starter Dowels (90° L-Base)", mode: "count", shape: "11 (L-Hook)", color: "#10b981" },
      { role: "ped_tie", label: "Pedestal Neck Closed 135° Confining Stirrups", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
    ],
    well_caisson: [
      { role: "main", label: "Outer Steining Vertical Ring Bars (Inward L)", mode: "count", shape: "11 (L-Hook)", color: "#ef4444" },
      { role: "inner_ring", label: "Inner Steining Vertical Ring Bars", mode: "count", shape: "11 (L-Hook)", color: "#f59e0b" },
      { role: "tie", label: "Outer Steining Full-Height Circular Hoops", mode: "spacing", shape: "51 (135° Tie)", color: "#3b82f6" },
      { role: "link", label: "Inner Steining Full-Height Circular Hoops", mode: "spacing", shape: "51 (135° Tie)", color: "#06b6d4" },
      { role: "deck_tr", label: "Solid Well Cap X-Dir Heavy 2-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#10b981" },
      { role: "top_bar", label: "Solid Well Cap Y-Dir Heavy 2-Mat", mode: "spacing", shape: "21 (U-Bar)", color: "#a855f7" },
      { role: "curb_diag", label: "37° Tapered Well Curb Cutting-Edge Diagonals", mode: "count", shape: "11 (L-Hook)", color: "#ec4899" },
      { role: "rad_link", label: "Radial Through-Steining Bond Cross-Links", mode: "count", shape: "31 (Crosstie)", color: "#84cc16" },
    ],
    composite_steel_girder: [
      { role: "deck_tr", label: "Composite Deck Top Transverse Main U-Bars (DS-1)", mode: "spacing", shape: "21 (U-Bar)", color: "#dc2626" },
      { role: "main", label: "Composite Deck Bottom Transverse Main U-Bars (DS-2)", mode: "spacing", shape: "21 (U-Bar)", color: "#2563eb" },
      { role: "top_bar", label: "Deck Top Longitudinal Distribution Bars (DS-4)", mode: "spacing", shape: "21 (U-Bar)", color: "#16a34a" },
      { role: "link", label: "Deck Bottom Longitudinal Distribution Bars (DS-5)", mode: "spacing", shape: "00 (Straight)", color: "#0284c7" },
      { role: "cb_loop", label: "M40 New Jersey Crash Barrier Stirrups (DS-15)", mode: "spacing", shape: "21 (U-Bar)", color: "#ec4899" },
      { role: "cb_long", label: "M40 Crash Barrier Longitudinal Bars (DS-14)", mode: "count", shape: "00 (Straight)", color: "#db2777" },
    ],
  };

  function normalizeLayerBlock(l, idx, cid) {
    const roles = COMPONENT_ROLES[cid] || COMPONENT_ROLES.tbeam_3g;
    const rDef = roles.find(r => r.role === l.role) || roles[0];
    const mode = l.mode === "count" || l.mode === "spacing" ? l.mode : rDef.mode;
    const qty = Number(l.qty) || (mode === "spacing" ? 150 : 6);
    const endP = Number(l.endPitchMm) || (mode === "spacing" ? qty : 120);
    const midP = Number(l.midPitchMm) || Math.min(300, Math.round((endP * 1.45) / 10) * 10);
    const legs = Number(l.legs) >= 6 ? 6 : (Number(l.legs) >= 3 ? 4 : (cid === "tbeam_3g" || cid === "pier_cap" ? 4 : 2));
    const defStrands = rDef.role === "pt_tendon" ? (cid === "psc_box_1cell" ? 19 : (cid === "solid_slab" ? 7 : 12)) : 0;
    const strandsPerCable = rDef.role === "pt_tendon" ? Math.max(1, Math.round(Number(l.strandsPerCable || l.strands_per_cable || defStrands))) : undefined;
    return {
      ...l,
      id: l.id || `L${idx + 1}`,
      mark: l.mark || `B${idx + 1}`,
      role: rDef.role,
      desc: l.desc || rDef.label,
      shape: l.shape || rDef.shape,
      dia: Number(l.dia) || 20,
      altDia: Number(l.altDia) || 0,
      mode,
      qty,
      endPitchMm: endP,
      midPitchMm: midP,
      legs,
      ...(strandsPerCable ? { strandsPerCable } : {}),
      visible: l.visible !== false,
      color: l.color || rDef.color,
    };
  }

  // =========================================================================
  // 2. UNIFIED STUDIO STATE
  // =========================================================================
  const state = {
    initializedFromBridge: false,
    activeBridgeComp: "deck_slab",
    activeComp: "tbeam_3g",
    concreteGrade: "M35",
    steelGrade: "Fe500D",
    cover: 45,
    params: {},
    layers: [],
    customShape3D: [],
    customSprayGroups: [],
    customGroups3D: [],
    showSprayPaths: false,
    activePattern: "alternate_curtailed",
    cutRatio: 0.20,
    curtailShare: 0.45,
    stirrupZone: "zoned_3",
    activeTemplateName: "",
    activeTemplateCodeRef: "",
    activeTemplateId: "",
    lastCreatedTplId: "",
    manualSaveName: "",
    manualSetDefault: true,
    _suppressExternalRerender: false,
    _rafCagePending: false,
    showAllShapes: false,
    leftSubTab: "templates", // "templates" (clean template + 3D .LSP import mode per K-140)
    activeView: "3d",        // "3d" | "decision" | "bbs" | "ast"
    decisionBoardResult: null,
    decisionBoardLoading: false,
    decisionFilterStatus: "ALL", // "ALL" | "LESS" | "MORE" | "OPTIMAL"
    decisionFilterComp: "ALL",
    decisionApplyingId: "",
    cutDepthRatio: 0.50,     // Multi-depth / station slice ratio [0.02..0.98]
    view2dFilter: "secA",    // "secA" | "all" | "plan" | "elevation" | "secB"
    view2dSingleBar: true,   // true = Single Representative Bar + Array Path (IS:2502); false = Full Array
    view2dTheme: "dark",     // "dark" (AutoCAD Modelspace) | "light" (White CAD Print)
    concreteOpacity: 0.22,
    sendingAi: false,
    thinkingLevel: (function () {
      try {
        const v = localStorage.getItem("dl.tpl_ai.thinking_level") || "standard";
        return ["fast", "standard", "high", "max"].includes(v) ? v : "standard";
      } catch (_) {
        return "standard";
      }
    })(),
    aiHistory: [],
    aiQueued: [],
    historyStack: [],
    aiLog: [
      {
        sender: "ai",
        title: "Template AI",
        streaming: false,
        plainText:
          "नमस्ते! आप बाईं ओर से कोई भी टेम्पलेट चुन सकते हैं, ⛶ Add / Remove Bars से फुल-स्क्रीन माउस से सरिये या डॉट्स जोड़-हटा सकते हैं, या यहाँ हिंदी या इंग्लिश में लिखकर या बोलकर तुरंत नया 3D Rebar Template बनवा सकते हैं।",
        html:
          "नमस्ते! आप बाईं ओर से कोई भी टेम्पलेट चुन सकते हैं, <b><code>⛶ Add / Remove Bars</code></b> से फुल-स्क्रीन माउस द्वारा सरिये या डॉट्स जोड़/हटा सकते हैं, या यहाँ हिंदी/English में लिखकर (या <b>🎙 Speak</b> से बोलकर) तुरंत नया <b>3D Rebar Template</b> बनवा सकते हैं।",
      },
    ],
  };

  // Seed initial defaults immediately so state.params is NEVER empty before bridge sync
  const _initComp = COMPONENTS.tbeam_3g;
  _initComp.params.forEach(pm => { state.params[pm.key] = pm.val; });
  state.layers = _initComp.defaultLayers();

  function getBridgeCtx() {
    return {
      P: typeof P !== "undefined" ? P : (typeof window.P !== "undefined" ? window.P : null),
      res: typeof res !== "undefined" ? res : (typeof window.res !== "undefined" ? window.res : null),
    };
  }

  function _liveSprayWeightForTemplate(tpl, studioComp, paramsObj) {
    if (!tpl || !tpl.studioState || !window.DL_REBAR_SPRAY) return null;
    const st = tpl.studioState;
    if (st.activeComp && st.activeComp !== studioComp) return null;
    try {
      const pUse = (paramsObj && Object.keys(paramsObj).length) ? paramsObj : (tpl.defaultParams || {});
      const covUse = Number(st.cover || tpl.cover || 50);
      const layersUse = Array.isArray(st.layers) ? st.layers : [];
      const compiled = layersUse.length
        ? window.DL_REBAR_SPRAY.compileLayersToSprayGroups(
            studioComp, pUse, covUse, layersUse,
            st.activePattern || tpl.pattern || "uniform_straight",
            st.cutRatio != null ? Number(st.cutRatio) : Number(tpl.cutRatio || 0.20),
            st.stirrupZone || tpl.stirrupZone || "zoned_3"
          )
        : [];
      const extraSg = Array.isArray(tpl.customSprayGroups) && tpl.customSprayGroups.length
        ? tpl.customSprayGroups
        : (Array.isArray(st.customSprayGroups) && st.customSprayGroups.length
          ? st.customSprayGroups
          : (!layersUse.length && Array.isArray(tpl.sprayGroups) ? tpl.sprayGroups : []));
      const allSg = [...compiled, ...extraSg];
      if (!allSg.length) return null;
      const ev = window.DL_REBAR_SPRAY.evaluateSprayGroups3D(studioComp, pUse, covUse, allSg, 10);
      const wtKg = Math.round(Number(ev.total_steel_kg || 0));
      const volM3 = Math.max(0.01, Number(ev.concrete_m3 || 1));
      return {
        weightKg: wtKg,
        ratioKgM3: +(wtKg / volM3).toFixed(1),
        groupCount: (ev.groups_eval || []).length,
      };
    } catch (_) {
      return null;
    }
  }

  function getComponentReport(bk, rep, rObj, pObj, studioCompOverride) {
    const targetSc = String(studioCompOverride || state.activeComp || "").trim();
    const useBridgeRep = rep && rep.byComponent && rep.byComponent[bk]
      && (!targetSc || rep.byComponent[bk].studioComp === targetSc);
    if (useBridgeRep) {
      const bRep = rep.byComponent[bk];
      const scNow = bRep.studioComp || targetSc;
      // Enrich ranked cards with live 3D spray weight/ratio against active preview params so every bar arrangement shows exact kg/m3!
      const pForSpray = (scNow === state.activeComp) ? state.params : null;
      const enrichedRanked = (bRep.ranked || []).map(rk => {
        const liveSp = _liveSprayWeightForTemplate(rk, scNow, pForSpray);
        return liveSp ? { ...rk, liveSpray: liveSp } : rk;
      });
      return { ...bRep, ranked: enrichedRanked };
    }
    if (!window.DL_REBAR || typeof window.DL_REBAR.getTemplatesForComponent !== "function") return null;
    try {
      const tpls = window.DL_REBAR.getTemplatesForComponent(bk, targetSc) || [];
      if (!tpls.length) return null;
      const dem = window.DL_REBAR.computeComponentDemand(bk, rObj || {}, pObj || {});
      const cfg = (pObj && pObj.rebarTplCfg && pObj.rebarTplCfg[bk]) || { mode: "auto" };
      const defId = window.DL_REBAR.getDefaultTemplateForComp ? window.DL_REBAR.getDefaultTemplateForComp(bk) : "";
      const wantManId = window.DL_REBAR.resolveTemplateId ? window.DL_REBAR.resolveTemplateId(cfg.templateId) : cfg.templateId;
      const pForSpray = (targetSc === state.activeComp) ? state.params : null;
      const ranked = tpls.map(t => {
        const ev = window.DL_REBAR.optimizeTemplate(t, dem, null);
        const liveSp = _liveSprayWeightForTemplate(t, targetSc || t.studioComp, pForSpray);
        const mainStr = dem.mode === "spacing" ? `Ø${ev.diaMm} @ ${ev.spacingMm} mm c/c` : `${ev.count}-Ø${ev.diaMm}`;
        const cutStr = t.pattern !== "uniform_straight" && ev.cutRatio > 0 ? ` · Cut ${ev.cutRatio.toFixed(2)}` : "";
        return {
          ...t,
          isDefault: Boolean(defId && defId === t.id),
          ev,
          liveSpray: liveSp,
          summary: mainStr + cutStr,
        };
      });
      // Sort by Default star first, then passing & lowest weight so Custom + Built-in compete fairly in Auto mode (K-110)!
      ranked.sort((a, b) => {
        if (Boolean(a.isDefault) !== Boolean(b.isDefault)) return a.isDefault ? -1 : 1;
        const aPass = Boolean(a.ev && a.ev.pass);
        const bPass = Boolean(b.ev && b.ev.pass);
        if (aPass !== bPass) return aPass ? -1 : 1;
        return Number((a.ev && a.ev.weightKg) || 1e9) - Number((b.ev && b.ev.weightKg) || 1e9);
      });
      const bestAutoPool = ranked.slice().sort((a, b) => {
        const aPass = Boolean(a.ev && a.ev.pass);
        const bPass = Boolean(b.ev && b.ev.pass);
        if (aPass !== bPass) return aPass ? -1 : 1;
        return Number((a.ev && a.ev.weightKg) || 1e9) - Number((b.ev && b.ev.weightKg) || 1e9);
      });
      let chosenEntry = bestAutoPool[0] || ranked[0];
      let modeOut = "auto";
      if ((cfg.mode === "manual" || cfg.mode === "default") && wantManId) {
        const found = ranked.find(x => x.id === wantManId);
        if (found) {
          chosenEntry = found;
          modeOut = (defId && defId === found.id) ? "default" : "manual";
        }
      } else if (cfg.mode !== "force_auto" && defId) {
        const foundDef = ranked.find(x => x.id === defId);
        if (foundDef) {
          chosenEntry = foundDef;
          modeOut = "default";
        }
      }
      return {
        mode: modeOut,
        studioComp: targetSc,
        demand: dem,
        ranked,
        chosenTpl: chosenEntry,
        chosen: chosenEntry ? chosenEntry.ev : null,
      };
    } catch (_) {
      return null;
    }
  }

  function pushHistory() {
    state.historyStack.push({
      activeBridgeComp: state.activeBridgeComp,
      activeComp: state.activeComp,
      concreteGrade: state.concreteGrade,
      steelGrade: state.steelGrade,
      cover: state.cover,
      params: JSON.parse(JSON.stringify(state.params || {})),
      layers: JSON.parse(JSON.stringify(state.layers || [])),
      customSprayGroups: JSON.parse(JSON.stringify(state.customSprayGroups || [])),
      customGroups3D: (state.customGroups3D || []).slice(),
      activePattern: state.activePattern,
      cutRatio: state.cutRatio,
      stirrupZone: state.stirrupZone,
      activeTemplateName: state.activeTemplateName,
      activeTemplateId: state.activeTemplateId,
    });
    if (state.historyStack.length > 8) state.historyStack.shift();
  }

  function getActiveCompiledSprayGroups() {
    const S = window.DL_REBAR_SPRAY;
    if (!S) return (state.customSprayGroups || []).slice();
    const baseGroups = S.compileLayersToSprayGroups(
      state.activeComp,
      state.params,
      state.cover,
      state.layers,
      state.activePattern,
      state.cutRatio,
      state.stirrupZone
    );
    const extraGroups = (state.customSprayGroups || []).map((sg, i) =>
      S.normalizeRawSprayGroup(sg, baseGroups.length + i, state.activeComp, state.params, state.cover)
    );
    return [...baseGroups, ...extraGroups];
  }

  function applyQuickPresetRecipe(presetKey) {
    pushHistory();
    const cid = state.activeComp;
    const compDef = COMPONENTS[cid];
    state.layers = compDef.defaultLayers().map((l, i) => normalizeLayerBlock(l, i, cid));
    state.customShape3D = [];
    state.customSprayGroups = [];
    state.customGroups3D = [];

    if (presetKey === "economical") {
      state.activePattern = "alternate_curtailed";
      state.cutRatio = 0.22;
      state.stirrupZone = "zoned_3";
      if (state.layers[0]) state.layers[0].altDia = state.layers[0].dia >= 25 ? 20 : 12;
      state.manualSaveName = `${compDef.short} Economical Alternate Cut-Off`;
    } else if (presetKey === "seismic_v") {
      state.concreteGrade = "M40";
      state.steelGrade = "Fe500D";
      state.stirrupZone = "zoned_3";
      state.layers.forEach(ly => {
        if (ly.role === "tie") {
          ly.dia = Math.max(12, ly.dia);
          ly.qty = 95;
          ly.endPitchMm = 95;
          ly.midPitchMm = 140;
          ly.legs = (cid === "tbeam_3g" || cid === "pier_cap") ? 4 : 2;
        }
      });
      if (cid === "pier_rect" || cid === "pier_circ") {
        state.layers.push(normalizeLayerBlock({
          mark: "DT1",
          role: "diamond_tie",
          desc: "Inner Seismic Diamond Confinement Tie (IRC:SP:114)",
          shape: "51 (135° Tie)",
          dia: 12,
          mode: "spacing",
          qty: 100,
          endPitchMm: 100,
          midPitchMm: 150,
          color: "#10b981",
        }, state.layers.length, cid));
      }
      state.manualSaveName = `${compDef.short} Seismic Zone V Ductile (IRC:SP:114)`;
    } else if (presetKey === "cranked_45") {
      state.activePattern = "cranked_45";
      state.cutRatio = 0.20;
      state.layers.forEach(ly => {
        if (ly.role === "curtailed" || (ly.role === "main" && cid === "solid_slab")) {
          ly.shape = "41 (45° Crank)";
          ly.visible = true;
        }
      });
      state.manualSaveName = `${compDef.short} SP:34 45° Cranked Hogging Cage`;
    } else if (presetKey === "heavy_2layer") {
      state.concreteGrade = "M40";
      state.activePattern = "alternate_curtailed";
      state.stirrupZone = "zoned_3";
      if (state.layers[0]) state.layers[0].dia = Math.min(36, state.layers[0].dia + 4 <= 24 ? 25 : 32);
      const extraRole = cid === "pier_circ" ? "inner_ring" : (cid === "tbeam_3g" || cid === "solid_slab" ? "top_bar" : "diamond_tie");
      const validRoles = COMPONENT_ROLES[cid] || [];
      const pickR = validRoles.find(r => r.role === extraRole) || validRoles[0];
      state.layers.push(normalizeLayerBlock({
        mark: `X${state.layers.length + 1}`,
        role: pickR.role,
        desc: pickR.label,
        shape: pickR.shape,
        dia: 20,
        mode: pickR.mode,
        qty: pickR.mode === "spacing" ? 125 : 6,
        color: "#06b6d4",
      }, state.layers.length, cid));
      state.manualSaveName = `${compDef.short} Heavy High-Capacity Cage`;
    }
    state.showSprayPaths = true;
    rerenderTabbody();
    notify(`Applied "${state.manualSaveName}" (Bar Line + Array Path + Gap ready to tweak or save!).`);
  }

  function notify(msg) {
    if (typeof toast === "function") toast(msg);
    else if (typeof window.toast === "function") window.toast(msg);
  }

  function studioCompForBridgeComp(bridgeCompKey) {
    const { P: pObj, res: r } = getBridgeCtx();
    const bt = String((pObj && pObj.type) || "tbeam").toLowerCase();
    if (bridgeCompKey === "deck_slab") {
      return "solid_slab";
    }
    if (bridgeCompKey === "rcc_girder") {
      if (bt === "slab") return "solid_slab";
      if (bt === "psci") return "psci_girder";
      if (bt === "splate" || bt === "sbox" || bt === "composite") return "composite_steel_girder";
      if (bt === "box" || bt === "extra" || (bt === "cs" && pObj && pObj.csDeck !== "comp")) return "psc_box_1cell";
      return "tbeam_3g";
    }
    if (bridgeCompKey === "cross_girder") return "cross_girder";
    if (bridgeCompKey === "box_culvert") return "box_2cell";
    if (bridgeCompKey === "pier_cap") return "pier_cap";
    if (bridgeCompKey === "pier_stem") {
      const ptype = (r && r.pier && r.pier.ptype) || (pObj && pObj.pier) || "circ";
      if (bt === "cs" || bt === "extra" || bt === "susp") return "pier_rect";
      return ptype === "wall" || ptype === "rect" || ptype === "hammer" ? "pier_rect" : "pier_circ";
    }
    if (bridgeCompKey === "foundation") {
      const fKind = String((r && r.pier && r.pier.fnd && r.pier.fnd.kind) || (r && r.ab && r.ab.f && r.ab.f.kind) || (pObj && (pObj.foundPier || pObj.found)) || "pile").toLowerCase();
      if (fKind.includes("well")) return "well_caisson";
      if (fKind.includes("open") || fKind.includes("raft")) return "open_footing";
      return "pile_cap";
    }
    if (bridgeCompKey === "abutment") return "abutment";
    return "tbeam_3g";
  }

  // =========================================================================
  // 3. SYNC BRIDGE GEOMETRY + EXISTING DEFAULT / CUSTOM TEMPLATE INTO 3D!
  // =========================================================================
  function loadBridgeComponentAndTemplate(bridgeCompKey, explicitStudioComp) {
    const { P: pObj, res: r } = getBridgeCtx();
    const S = r && r.S ? r.S : null;
    const sk = r && r.sk ? r.sk : null;
    const pier = r && r.pier ? r.pier : null;
    const ab = r && r.ab ? r.ab : null;

    state.activeBridgeComp = bridgeCompKey || state.activeBridgeComp || "deck_slab";
    let cid = explicitStudioComp || studioCompForBridgeComp(state.activeBridgeComp);
    if (!COMPONENTS[cid]) cid = "tbeam_3g";

    const compDef = COMPONENTS[cid];
    state.activeComp = cid;
    const pCov = (pObj && (Number(pObj.clearCover) || Number(pObj.coverG))) || 0;
    state.cover = (pCov >= 25 && pCov <= 100) ? pCov : compDef.defaultCover;
    state.params = {};
    compDef.params.forEach(pm => { state.params[pm.key] = pm.val; });
    state.layers = compDef.defaultLayers().map((ly, i) => normalizeLayerBlock(ly, i, cid));
    state.customShape3D = [];
    state.customSprayGroups = [];
    state.customGroups3D = [];

    if (pObj) {
      const isPsciType = String(pObj.type || "").toLowerCase() === "psci";
      const isSupGirder = ["tbeam_3g", "psci_girder", "psc_box_1cell"].includes(cid) || (cid === "cross_girder" && !isPsciType);
      const fckVal = isSupGirder
        ? (pObj.fckG || pObj.fckD || 35)
        : ((cid === "solid_slab" || cid === "cross_girder") ? (pObj.fckD || 40) : (pObj.fckS || 35));
      state.concreteGrade = "M" + clamp(Math.round(Number(fckVal) / 5) * 5, 25, 60);
      const rgStr = String(pObj.rebarGrade || "Fe500D");
      state.steelGrade = rgStr.includes("550") ? "Fe550D" : (rgStr.includes("415") ? "Fe415" : "Fe500D");

      const W_mm = Math.round((pObj.W || 8.5) * 1000);
      const span_m = (r && r.Lmax) || (pObj.total && (pObj.spans || (r && r.nS)) ? pObj.total / (pObj.spans || (r && r.nS)) : 18);
      const L_mm = Math.round(span_m * 1000);
      // K-198/K-199: Respect Stage-1 dAuto vs manual Dman/dOv + live S.D across ALL superstructure components!
      const liveDepthM = (pObj.dAuto === false && Number(pObj.Dman || pObj.dOv) > 0)
        ? Number(pObj.Dman || pObj.dOv)
        : ((S && (S.Dsup || S.D)) || Number(pObj.Dman || pObj.dOv) || 0);
      const liveDsM = Number(pObj.midasDsOv || (S && S.ds) || pObj.ds || 0);

      if (cid === "tbeam_3g") {
        state.params.deckW = clamp(W_mm, 6500, 16000);
        state.params.span = clamp(L_mm, 10000, 32000);
        state.params.girderD = clamp(Math.round((liveDepthM || 1.6) * 1000), 1000, 2800);
        state.params.webB = clamp(Math.round(((S && S.bw) || pObj.bw || 0.30) * 1000), 250, 650);
        state.params.slabT = clamp(Math.round((liveDsM || 0.21) * 1000), 180, 360);
        state.params.nGirders = clamp(Math.round(pObj.midasNgOv || (S && S.nG) || pObj.nG || 4), 2, 6);
      } else if (cid === "composite_steel_girder") {
        state.params.deckW = clamp(W_mm, 6500, 18000);
        state.params.span = clamp(L_mm, 12000, 60000);
        const steelDsMm = liveDepthM ? Math.round((liveDepthM - (liveDsM || 0.25)) * 1000) : 2100;
        state.params.girderD = clamp(steelDsMm, 1000, 3200);
        state.params.slabT = clamp(Math.round((liveDsM || 0.25) * 1000), 200, 320);
        state.params.nGirders = clamp(Math.round(pObj.midasNgOv || (S && S.nG) || pObj.nG || 4), 2, 6);
      } else if (cid === "solid_slab") {
        state.params.slW = clamp(W_mm, 6500, 18000);
        state.params.slL = clamp(L_mm, 4000, 60000);
        const isDeckOnGirder = pObj.type !== "slab";
        const dSl = isDeckOnGirder
          ? ((liveDsM || 0.23) * 1000)
          : ((liveDepthM || 0.75) * 1000);
        state.params.slD = clamp(Math.round(dSl), 200, 1100);
      } else if (cid === "box_2cell") {
        if (sk && pObj.type === "boxb") {
          state.params.cellW = clamp(Math.round((sk.Bc || 4.0) * 1000), 2000, 6000);
          state.params.cellH = clamp(Math.round((sk.Hc || 3.5) * 1000), 2000, 5500);
          state.params.wallT = clamp(Math.round((sk.tw || 0.45) * 1000), 300, 750);
        }
        state.params.barrel = clamp(W_mm, 7500, 20000);
      } else if (cid === "pier_circ") {
        const liveShpP = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
          ? (window.DLComponentShapes.get() || {})
          : ((pObj && pObj.componentShapes) || {});
        let liveGeoP = null;
        try { if (window.DL_3D && typeof window.DL_3D.getLastGeo === "function") liveGeoP = window.DL_3D.getLastGeo(); } catch (_) {}
        const livePier0 = (liveGeoP && Array.isArray(liveGeoP.piers) && liveGeoP.piers[0]) || null;
        const dColM = (livePier0 && livePier0.col_dia_m) || Number(pObj.pierD) || (pier && pier.best && pier.best.d) || 1.4;
        const hColM = (livePier0 && livePier0.shaft_h_m) || (pier && pier.best && pier.best.hcol) || (pier && pier.H) || 6.5;
        state.params.dia = clamp(Math.round(dColM * 1000), 800, 3200);
        state.params.hz = clamp(Math.round(hColM * 1000), 2500, 16000);
        state.params.pier_type = String((livePier0 && livePier0.pier_type) || (pier && pier.ptype) || pObj.pier || "circ");
        const capHCirc = Number((livePier0 && livePier0.cap_h_m) || (pier && pier.capD) || 1.4);
        state.params.capEmbedMm = Math.round(Math.max(0, Math.min(capHCirc - 0.15, 0.90) * 1000));
        if (liveShpP.pier_cap_profile) state.params.pier_cap_profile = String(liveShpP.pier_cap_profile);
      } else if (cid === "pier_rect") {
        const liveShpR = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
          ? (window.DLComponentShapes.get() || {})
          : ((pObj && pObj.componentShapes) || {});
        let liveGeoR = null;
        try { if (window.DL_3D && typeof window.DL_3D.getLastGeo === "function") liveGeoR = window.DL_3D.getLastGeo(); } catch (_) {}
        const livePierR = (liveGeoR && Array.isArray(liveGeoR.piers) && liveGeoR.piers[0]) || null;
        const rawBxM = (livePierR && (livePierR.wall_len_skew_m || livePierR.wall_len_trans_m))
          || (pier && pier.best && (pier.best.Lw || pier.best.b))
          || Math.max(1.8, (pObj.W || 8.5) * 0.85);
        const rawByM = (livePierR && livePierR.col_dia_m) || Number(pObj.pierD) || (pier && pier.best && pier.best.d) || 1.0;
        const rawHzM = (livePierR && livePierR.shaft_h_m) || (pier && pier.best && pier.best.hcol) || (pier && pier.H) || 6.0;
        // K-258: No artificial 4000 mm clamp on wall piers — sync full live concrete width (e.g. 6000–12000+ mm)!
        state.params.bx = clamp(Math.round(rawBxM * 1000), 600, 24000);
        state.params.by = clamp(Math.round(rawByM * 1000), 600, 3500);
        state.params.hz = clamp(Math.round(rawHzM * 1000), 2500, 16000);
        state.params.pier_wall_cutwater = String(liveShpR.pier_wall_cutwater || pObj.pierWallCutwater || "semicircular");
        state.params.pier_type = String((livePierR && livePierR.pier_type) || (pier && pier.ptype) || pObj.pier || "wall");
        const capHR = Number((livePierR && livePierR.cap_h_m) || (pier && pier.capD) || 1.4);
        state.params.capEmbedMm = Math.round(Math.max(0, Math.min(capHR - 0.15, 0.90) * 1000));
      } else if (cid === "pier_cap") {
        const liveShpC = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
          ? (window.DLComponentShapes.get() || {})
          : ((pObj && pObj.componentShapes) || {});
        let liveGeoC = null;
        try { if (window.DL_3D && typeof window.DL_3D.getLastGeo === "function") liveGeoC = window.DL_3D.getLastGeo(); } catch (_) {}
        const piers3d = (liveGeoC && Array.isArray(liveGeoC.piers)) ? liveGeoC.piers : [];
        const pierRef = piers3d.find(pr => pr && (pr.is_stepped_cap || Number(pr.cap_step_m || 0) > 0.01)) || piers3d[0] || null;
        const capLMm = (pierRef && (pierRef.cap_l_skew_m || pierRef.cap_l_trans_m))
          ? Math.round((pierRef.cap_l_skew_m || pierRef.cap_l_trans_m) * 1000)
          : (W_mm - 500);
        const capWMm = (pierRef && pierRef.cap_w_long_m)
          ? Math.round(pierRef.cap_w_long_m * 1000)
          : Math.round(((pier && pier.best && pier.best.bc) || 2.1) * 1000);
        const capDMm = (pierRef && pierRef.cap_h_m)
          ? Math.round(pierRef.cap_h_m * 1000)
          : Math.round(((pier && pier.capD) || 1.6) * 1000);
        state.params.capL = clamp(capLMm, 3000, 24000);
        state.params.capW = clamp(capWMm, 1200, 4500);
        state.params.capD = clamp(capDMm, 800, 3200);
        state.params.pier_cap_profile = String(liveShpC.pier_cap_profile || pObj.pierCapProfile || "curved");
        state.params.pier_type = String((pierRef && pierRef.pier_type) || (pier && pier.ptype) || pObj.pier || "circ");
        state.params.capStepH = Math.round(Math.max(0, Number((pierRef && pierRef.cap_step_m) || 0) * 1000));
        state.params.stepSide = String((pierRef && pierRef.step_side && pierRef.step_side !== "none") ? pierRef.step_side : "right");
        state.params.pedHL = Math.round(Math.max(120, Number((pierRef && pierRef.ped_h_left_m) || 0.25) * 1000));
        state.params.pedHR = Math.round(Math.max(120, Number((pierRef && pierRef.ped_h_right_m) || 0.25) * 1000));
        state.params.pierTwinOff = Math.round(Math.max(0, Number((pierRef && pierRef.pier_twin_offset_m) || (liveGeoC && liveGeoC.bearings && liveGeoC.bearings.pier_twin_offset_m) || 0) * 1000));
      } else if (cid === "pile_cap") {
        const liveShpF = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
          ? (window.DLComponentShapes.get() || {})
          : ((pObj && pObj.componentShapes) || {});
        let liveGeoF = null;
        try { if (window.DL_3D && typeof window.DL_3D.getLastGeo === "function") liveGeoF = window.DL_3D.getLastGeo(); } catch (_) {}
        const f3dPier = (liveGeoF && Array.isArray(liveGeoF.piers) && liveGeoF.piers[0] && liveGeoF.piers[0].foundation && liveGeoF.piers[0].foundation.kind === "pile")
          ? liveGeoF.piers[0].foundation
          : null;
        const f3dAb = (liveGeoF && Array.isArray(liveGeoF.abutments) && liveGeoF.abutments[0] && liveGeoF.abutments[0].foundation && liveGeoF.abutments[0].foundation.kind === "pile")
          ? liveGeoF.abutments[0].foundation
          : null;
        const f3d = f3dPier || f3dAb || null;
        const fPierP = (pier && pier.fnd && pier.fnd.kind === "pile") ? pier.fnd : null;
        const fAbP = (ab && ab.f && ab.f.kind === "pile") ? ab.f : null;
        const f = fPierP || fAbP || (pier && pier.fnd) || (ab && ab.f);
        const isPierSrc = Boolean(f3dPier || fPierP || !(f3dAb || fAbP));
        const ovhMm = Math.max(150, Number(liveShpF.pile_edge_overhang_mm || 150));
        const pDiaMm = clamp(Math.round((Number(isPierSrc ? pObj.pfD : pObj.afD) || (f3d && f3d.Dp) || (f && f.Dp) || 1.2) * 1000), 600, 2200);
        const defPitchMm = Math.round(3.0 * pDiaMm);
        const nLong = Math.max(1, Math.round(Number((f3d && f3d.n_long) || (f && (isPierSrc ? Math.min(f.nx || 2, f.ny || 2) : (f.ny || 2))) || 2)));
        const nTrans = Math.max(1, Math.round(Number((f3d && f3d.n_trans) || (f && (isPierSrc ? Math.max(f.nx || 2, f.ny || 2) : (f.nx || 2))) || 2)));
        const pitchLongMm = Math.round(Number((f3d && f3d.pitch_long_m) ? f3d.pitch_long_m * 1000 : defPitchMm));
        const pitchTransMm = Math.round(Number((f3d && f3d.pitch_trans_m) ? f3d.pitch_trans_m * 1000 : defPitchMm));
        const minPcX = (nLong > 1 ? (nLong - 1) * pitchLongMm : 0) + pDiaMm + 2 * ovhMm;
        const minPcY = (nTrans > 1 ? (nTrans - 1) * pitchTransMm : 0) + pDiaMm + 2 * ovhMm;
        let pcXmm = f3d && f3d.cap_w_long_m ? Math.round(f3d.cap_w_long_m * 1000) : minPcX;
        let pcYmm = f3d && f3d.cap_l_trans_m ? Math.round(f3d.cap_l_trans_m * 1000) : minPcY;
        if (!f3d && f && f.kind === "pile") {
          const longM = isPierSrc ? Math.min(Number(f.Lx || 5.1), Number(f.Ly || 5.1)) : Number(f.Ly || 5.1);
          const transM = isPierSrc ? Math.max(Number(f.Lx || 5.1), Number(f.Ly || 5.1)) : Number(f.Lx || 5.1);
          pcXmm = Math.max(minPcX, Math.round(longM * 1000));
          pcYmm = Math.max(minPcY, Math.round(transM * 1000));
        }
        const pcDmm = Math.round(((f3d && f3d.cap_h_m) || (f && f.tc) || Math.max(1.5, 1.5 * (pDiaMm / 1000))) * 1000);
        const pLenMm = Math.round((Number(isPierSrc ? pObj.pfLen : pObj.afLen) || (f3d && f3d.pile_len_m) || (f && (f.Ltot || f.Le)) || 12.0) * 1000);
        const pileCentersMm = [];
        for (let ix = 0; ix < nLong; ix++) {
          const ux = nLong > 1 ? (ix - (nLong - 1) / 2) * pitchLongMm : 0;
          for (let iy = 0; iy < nTrans; iy++) {
            const vy = nTrans > 1 ? (iy - (nTrans - 1) / 2) * pitchTransMm : 0;
            pileCentersMm.push([Math.round(ux), Math.round(vy)]);
          }
        }
        state.params.pcX = clamp(pcXmm, 2200, 24000);
        state.params.pcY = clamp(pcYmm, 2200, 24000);
        state.params.pcD = clamp(pcDmm, 1000, 3600);
        state.params.pileDia = pDiaMm;
        state.params.pileLen = clamp(pLenMm, 4000, 45000);
        state.params.nLong = nLong;
        state.params.nTrans = nTrans;
        state.params.pitchLongMm = pitchLongMm;
        state.params.pitchTransMm = pitchTransMm;
        state.params.pileCentersMm = pileCentersMm;
        state.params.nPiles = pileCentersMm.length;
        state.params.ovhMm = ovhMm;
      } else if (cid === "abutment" && ab) {
        state.params.abL = clamp(W_mm, 6000, 14000);
        state.params.abH = clamp(Math.round((ab.H || 5.0) * 1000), 2800, 9500);
        state.params.abT = clamp(Math.round((ab.ts || 1.0) * 1000), 600, 1600);
        if (String((pObj && pObj.type) || "").toLowerCase() === "psci") {
          state.params.hasSub01Details = true;
          state.params.capH = 600;
          state.params.frontProj = 100;
          state.params.corbB = 900;
          state.params.dirtWallT = 300;
          state.params.dirtWallH = clamp(Math.round((liveDepthM || 2.52) * 1000), 1600, 3250);
          state.params.returnWallL = 9000;
          state.params.rwTopT = 450;
          state.params.rwBotT = 850;
        }
        state.params.brgType = String((pObj && pObj.brgType) || "auto");
      } else if (cid === "psci_girder") {
        const gLenMm = Math.max(11500, L_mm - 500);
        const isLongPsc = L_mm >= 35000;
        const pscDepthM = liveDepthM || (Number(pObj.girderDepth) > 0 ? (Number(pObj.girderDepth) + (liveDsM || 0.23)) : (isLongPsc ? 3.03 : 1.95));
        state.params.deckW = clamp(W_mm, 6500, 18000);
        state.params.span = clamp(gLenMm, 11500, 55000);
        state.params.girderD = clamp(Math.round(pscDepthM * 1000), 1200, 3600);
        state.params.webB = clamp(Math.round(((S && S.bw) || pObj.bw || 0.30) * 1000), 220, 500);
        state.params.bulbW = clamp(Number(pObj.bw_end) || 900, 500, 1200);
        state.params.topFlangeW = clamp(Number(pObj.bf_top) || 1000, 650, 1400);
        state.params.slabT = clamp(Math.round((liveDsM || 0.23) * 1000), 180, 360);
        state.params.endBlockL = clamp(Number(pObj.L_end_solid) || (isLongPsc ? 2300 : 1800), 1200, 3200);
        state.params.taperL = clamp(Number(pObj.L_taper) || (isLongPsc ? 2000 : 1500), 1000, 3000);
        state.params.nGirders = clamp(Math.round(pObj.midasNgOv || (S && S.nG) || (W_mm <= 9500 ? 3 : 4)), 2, 6);
      } else if (cid === "psc_box_1cell") {
        state.params.deckW = clamp(W_mm, 7500, 16500);
        state.params.span = clamp(L_mm, 22000, 65000);
        state.params.boxD = clamp(Math.round((liveDepthM || 2.1) * 1000), 1500, 4200);
        state.params.botW = clamp(Math.round(W_mm * 0.50), 3400, 9000);
      } else if (cid === "cross_girder") {
        const dgMm = Math.round(((liveDepthM || 1.6) - (liveDsM || 0.23)) * 1000);
        state.params.cgL = clamp(W_mm - 1800, 3000, 16000);
        state.params.cgD = clamp(isPsciType ? Math.max(700, dgMm - 260) : dgMm, 700, 3200);
        state.params.cgW = isPsciType ? 400 : 350;
      } else if (cid === "open_footing") {
        const fPierO = (pier && pier.fnd && (pier.fnd.kind === "open" || pier.fnd.kind === "raft")) ? pier.fnd : null;
        const fAbO = (ab && ab.f && (ab.f.kind === "open" || ab.f.kind === "raft")) ? ab.f : null;
        const f = fPierO || fAbO || (pier && pier.fnd) || (ab && ab.f);
        if (f) {
          state.params.ftX = clamp(Math.round((f.B || f.Lx || 4.8) * 1000), 2200, 18000);
          state.params.ftY = clamp(Math.round((f.Lt || f.L || f.Ly || W_mm / 1000) * 1000), 3500, 24000);
          state.params.ftD = clamp(Math.round((Number(fPierO ? pObj.pfT : pObj.afT) || f.tf || f.t || f.tc || 1.2) * 1000), 700, 3200);
        }
        if (String((pObj && pObj.type) || "").toLowerCase() === "psci") {
          state.params.isSlopedRaft = true;
          state.params.edgeD = Math.max(500, Math.round(0.5 * (state.params.ftD || 2000)));
          state.params.toeL = Math.round(0.20 * (state.params.ftX || 12500));
          state.params.stemT = clamp(Math.round(((ab && ab.ts) || 1.0) * 1000), 700, 1600);
        }
      } else if (cid === "well_caisson") {
        const f = (pier && pier.fnd) || (ab && ab.f);
        if (f) {
          state.params.wellDia = clamp(Math.round((f.D || f.Dw || 7.0) * 1000), 4500, 12000);
          state.params.wellH = clamp(Math.round((f.H || f.Df || 14.0) * 1000), 6000, 26000);
        }
      }
    }

    // Map the active Default, Built-In (53 Arrangements), or Custom Template from DL_REBAR onto the 3D layers!
    if (window.DL_REBAR) {
      try {
        const rep = (typeof window.DL_REBAR.resolveForBridge === "function" && r && pObj)
          ? window.DL_REBAR.resolveForBridge(r, pObj)
          : null;
        const compRep = getComponentReport(state.activeBridgeComp, rep, r, pObj, cid);
        if (compRep && compRep.chosenTpl && compRep.chosen) {
          applyResolvedTemplateToLayers(compRep.chosenTpl, compRep.chosen);
        }
        // Preserve any unsaved live Studio edits stored on this component so returning from Main 3D / switching tabs never resets 3D or 2D!
        const cfgEntry = pObj && pObj.rebarTplCfg && pObj.rebarTplCfg[state.activeBridgeComp];
        const lss = cfgEntry && cfgEntry.liveStudioState;
        if (lss && lss.activeComp === state.activeComp && Array.isArray(lss.layers)) {
          state.cover = Number(lss.cover || state.cover);
          if (lss.activePattern) state.activePattern = lss.activePattern;
          if (lss.cutRatio != null) state.cutRatio = Number(lss.cutRatio);
          if (lss.stirrupZone) state.stirrupZone = lss.stirrupZone;
          state.layers = lss.layers.map((ly, i) => normalizeLayerBlock(ly, i, state.activeComp));
          state.customSprayGroups = Array.isArray(lss.customSprayGroups)
            ? JSON.parse(JSON.stringify(lss.customSprayGroups))
            : [];
        }
      } catch (_) {}
    }

    if (threeCtx) {
      threeCtx.autoFrame = true;
    }
  }

  function applyResolvedTemplateToLayers(tpl, ev) {
    if (!tpl) return;
    state.activeTemplateId = tpl.id || "";
    state.activeTemplateName = tpl.name || "";
    state.activeTemplateCodeRef = tpl.codeRef || "";
    state.activePattern = tpl.pattern || "alternate_curtailed";
    state.cutRatio = Number(ev && ev.cutRatio != null ? ev.cutRatio : (tpl.cutMin || 0.20));
    state.curtailShare = Number(tpl.curtailShare != null ? tpl.curtailShare : 0.45);
    state.stirrupZone = tpl.stirrupZone || "uniform";

    // If this is a saved Custom / v2 / v3 Spray-Group Template, restore reinforcement blocks & sprayGroups while keeping live bridge dimensions intact!
    if (tpl.studioState && (!tpl.studioComp || tpl.studioComp === state.activeComp)) {
      const st = tpl.studioState;
      if (st.concreteGrade) state.concreteGrade = st.concreteGrade;
      if (st.steelGrade) state.steelGrade = st.steelGrade;
      if (st.cover) state.cover = Number(st.cover);
      if (st.activePattern) state.activePattern = st.activePattern;
      if (st.cutRatio != null) state.cutRatio = Number(st.cutRatio);
      if (st.stirrupZone) state.stirrupZone = st.stirrupZone;
      const savedCustomSpray = Array.isArray(tpl.customSprayGroups)
        ? tpl.customSprayGroups
        : (Array.isArray(st.customSprayGroups) ? st.customSprayGroups : []);
      const savedShape3D = Array.isArray(tpl.customShape3D)
        ? tpl.customShape3D
        : (Array.isArray(st.customShape3D) ? st.customShape3D : []);
      state.customShape3D = JSON.parse(JSON.stringify(savedShape3D));
      if (Array.isArray(st.layers)) {
        state.layers = st.layers.map((ly, i) => normalizeLayerBlock(ly, i, state.activeComp));
        state.customSprayGroups = JSON.parse(JSON.stringify(savedCustomSpray));
      } else if (Array.isArray(tpl.sprayGroups) && tpl.sprayGroups.length) {
        state.layers = [];
        state.customSprayGroups = JSON.parse(JSON.stringify(tpl.sprayGroups));
      } else {
        state.customSprayGroups = JSON.parse(JSON.stringify(savedCustomSpray));
      }
      state.customGroups3D = (tpl.specVersion >= 2 || st.specVersion >= 2 || state.customSprayGroups.length > 0)
        ? []
        : (Array.isArray(tpl.customGroups3D) ? JSON.parse(JSON.stringify(tpl.customGroups3D)) : []);
      return;
    }

    state.customShape3D = [];
    state.customSprayGroups = [];
    state.customGroups3D = [];
    const compDef = COMPONENTS[state.activeComp];
    if (compDef && typeof compDef.defaultLayers === "function") {
      state.layers = compDef.defaultLayers().map((ly, i) => normalizeLayerBlock(ly, i, state.activeComp));
    }
    const pat = state.activePattern;

    // Built-in presets ONLY adjust detailing pattern (cranked vs curtailed vs straight + stirrup zoning)
    // and NEVER stomp/downgrade the K-56 IRC:112 / IRC:78 / MoRTH researched default bar sizes, counts, or spacings!
    if (state.activeComp === "solid_slab" && state.layers[0]) {
      state.layers[0].shape = pat === "cranked_45" ? "41 (45° Crank)" : (tpl.hookType === "straight_ld" ? "00 (Straight)" : "21 (U-Bar)");
    } else if (state.activeComp === "tbeam_3g") {
      const lCurt = state.layers.find(l => l.role === "curtailed");
      if (lCurt) {
        lCurt.visible = true;
        lCurt.shape = pat === "cranked_45" ? "41 (45° Crank)" : "00 (Straight)";
      }
    }
  }

  function ensureInitializedFromBridge() {
    if (state.initializedFromBridge) return;
    const { P: pObj } = getBridgeCtx();
    if (pObj && window.DL_REBAR && typeof window.DL_REBAR.activeComponentsForBridge === "function") {
      const act = window.DL_REBAR.activeComponentsForBridge(pObj.type || "tbeam");
      const firstComp = act.includes("rcc_girder") ? "rcc_girder" : (act[0] || "deck_slab");
      loadBridgeComponentAndTemplate(firstComp);
      state.initializedFromBridge = true;
    } else {
      loadBridgeComponentAndTemplate("rcc_girder", "tbeam_3g");
      state.initializedFromBridge = true;
    }
  }

  // =========================================================================
  // 4. DETERMINISTIC BBS + VECTOR SHAPE SVG + IRC:112 CALCULATOR
  // =========================================================================
  function shapeMiniSvg(shapeCode) {
    const sc = String(shapeCode || "00").toUpperCase();
    let d = "M 6,14 L 58,14";
    let col = "#2563eb";
    if (sc.startsWith("PT") || sc.includes("PARABOL")) { d = "M 5,6 Q 32,27 59,6"; col = "#d946ef"; }
    else if (sc.startsWith("11")) d = "M 10,5 L 10,21 Q 10,23 12,23 L 56,23";
    else if (sc.startsWith("21")) d = "M 8,6 L 8,21 Q 8,23 10,23 L 54,23 Q 56,23 56,21 L 56,6";
    else if (sc.startsWith("41")) d = "M 5,11 L 5,6 L 17,6 L 25,22 L 39,22 L 47,6 L 59,6 L 59,11";
    else if (sc.startsWith("51")) d = "M 42,13 L 47,6 L 17,6 L 17,22 L 47,22 L 47,8 L 40,15";
    else if (sc.startsWith("31")) d = "M 14,19 L 8,14 L 56,14 L 50,9";
    else if (sc.startsWith("77")) d = "M 6,14 C 11,4 16,24 21,14 C 26,4 31,24 36,14 C 41,4 46,24 51,14 L 58,9";
    return `<svg viewBox="0 0 64 28" width="64" height="26" style="display:block"><path d="${d}" fill="none" stroke="${col}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  }

  function computeEngineeringModel() {
    const cid = state.activeComp;
    const p = state.params;
    const cov = Number(state.cover) || 50;
    let concVol = 6.0, spanOrH = 6000, widthMm = 1200, depthMm = 1200;

    if (cid === "tbeam_3g") {
      const nG = p.nGirders || 3;
      const webH = Math.max(400, p.girderD - p.slabT);
      concVol = ((p.deckW * p.slabT + nG * p.webB * webH) * p.span) / 1e9;
      spanOrH = p.span; widthMm = p.deckW; depthMm = p.girderD;
    } else if (cid === "composite_steel_girder") {
      const dsC = p.slabT || 250, wC = p.deckW || 11850, lC = p.span || 36000;
      concVol = (wC * dsC * lC) / 1e9;
      spanOrH = lC; widthMm = wC; depthMm = dsC;
    } else if (cid === "psci_girder") {
      concVol = (window.DL_REBAR_SPRAY && typeof window.DL_REBAR_SPRAY.concreteVolumeM3 === "function")
        ? window.DL_REBAR_SPRAY.concreteVolumeM3("psci_girder", p)
        : 185.0;
      spanOrH = p.span || 44500; widthMm = p.deckW || 8400; depthMm = p.girderD || 3020;
    } else if (cid === "psc_box_1cell") {
      const deckW = p.deckW || 10500, botW = p.botW || 5200, boxD = p.boxD || 2100;
      const tTop = p.topT || p.topSlabT || 260, tBot = p.botT || p.botSlabT || 260, tWeb = p.webT || 420;
      const areaBox = deckW * tTop + botW * tBot + 2 * tWeb * Math.max(400, boxD - tTop - tBot);
      concVol = (areaBox * (p.span || 35000)) / 1e9;
      spanOrH = p.span || 35000; widthMm = deckW; depthMm = boxD;
    } else if (cid === "cross_girder") {
      const cgL = p.cgL || 6200, cgW = p.cgW || p.cgB || 350, cgD = p.cgD || 1350;
      concVol = (cgL * cgW * cgD) / 1e9;
      spanOrH = cgL; widthMm = cgW; depthMm = cgD;
    } else if (cid === "pier_rect") {
      const lC = Math.max(p.bx || 1400, p.by || 1000), tC = Math.min(p.bx || 1400, p.by || 1000);
      const rawCwV = String(p.pier_wall_cutwater || p.pierWallCutwater || "none").toLowerCase();
      let areaRectMm2 = lC * tC;
      if (rawCwV.includes("semi") || rawCwV.includes("round") || rawCwV.includes("circ") || rawCwV.includes("cutwater")) {
        areaRectMm2 = Math.max(0, lC - tC) * tC + PI * Math.pow(0.5 * tC, 2);
      } else if (rawCwV.includes("point") || rawCwV.includes("tri") || rawCwV.includes("prow")) {
        const noseC = Math.min(0.45 * lC, 0.5 * tC * Math.sqrt(3));
        areaRectMm2 = Math.max(0, lC - 2 * noseC) * tC + noseC * tC;
      }
      concVol = (areaRectMm2 * p.hz) / 1e9;
      spanOrH = p.hz; widthMm = p.bx; depthMm = p.by;
    } else if (cid === "pier_circ") {
      concVol = (PI * Math.pow(p.dia / 2, 2) * p.hz) / 1e9;
      spanOrH = p.hz; widthMm = p.dia; depthMm = p.dia;
    } else if (cid === "box_2cell") {
      const tw = 2 * p.cellW + 3 * p.wallT, th = p.cellH + 2 * p.wallT;
      concVol = ((tw * th - 2 * p.cellW * p.cellH) * p.barrel) / 1e9;
      spanOrH = p.barrel; widthMm = tw; depthMm = th;
    } else if (cid === "pier_cap") {
      const profV = String(p.pier_cap_profile || "").toLowerCase();
      const ptV = String(p.pier_type || "").toLowerCase();
      const fillFac = (profV === "flat" || ptV === "wall") ? 1.0 : 0.82;
      const stepHV = Math.max(0, Number(p.capStepH || 0));
      concVol = (p.capL * p.capW * p.capD * fillFac + (stepHV > 10 ? 0.5 * p.capL * p.capW * stepHV : 0)) / 1e9;
      spanOrH = p.capL; widthMm = p.capW; depthMm = p.capD;
    } else if (cid === "pile_cap") {
      const pLen = p.pileLen || 12000;
      const nPilesVol = (Array.isArray(p.pileCentersMm) && p.pileCentersMm.length)
        ? p.pileCentersMm.length
        : Math.max(1, Math.round(Number(p.nPiles || ((Number(p.nLong) || 2) * (Number(p.nTrans) || 2)))));
      concVol = (p.pcX * p.pcY * p.pcD + nPilesVol * PI * Math.pow((p.pileDia || 1200) / 2, 2) * pLen) / 1e9;
      spanOrH = p.pcX; widthMm = p.pcY; depthMm = p.pcD;
    } else if (cid === "open_footing") {
      concVol = ((p.ftX || 4800) * (p.ftY || 8200) * (p.ftD || 1200)) / 1e9;
      spanOrH = p.ftX || 4800; widthMm = p.ftY || 8200; depthMm = p.ftD || 1200;
    } else if (cid === "well_caisson") {
      const Ro = (p.wellDia || 7000) / 2, stT = p.steinT || p.steiningT || 1100;
      const Ri = Math.max(600, Ro - stT);
      const vStein = PI * (Ro * Ro - Ri * Ri) * (p.wellH || 14000);
      const vCap = PI * Ro * Ro * (p.capD || 1800);
      concVol = (vStein + vCap) / 1e9;
      spanOrH = p.wellH || 14000; widthMm = p.wellDia || 7000; depthMm = stT;
    } else if (cid === "abutment") {
      concVol = ((p.abL * p.abH * p.abT) + (p.abL * 900 * (p.abT + 570)) + (p.abL * 1800 * 350)) / 1e9;
      spanOrH = p.abH; widthMm = p.abL; depthMm = p.abT;
    } else {
      concVol = ((p.slW * p.slD + 2 * 0.72 * 450 * 950) * p.slL) / 1e9;
      spanOrH = p.slL; widthMm = p.slW; depthMm = p.slD;
    }

    const bbsRows = [];
    let totalSteelKg = 0;
    let hysdSteelKg = 0;
    let ptStrandKg = 0;
    const nG = p.nGirders || 3;
    const useSprayEngineForLayers = !!window.DL_REBAR_SPRAY;

    if (useSprayEngineForLayers) {
      const compiledBase = window.DL_REBAR_SPRAY.compileLayersToSprayGroups(cid, p, cov, state.layers, state.activePattern, state.cutRatio, state.stirrupZone);
      const spBase = window.DL_REBAR_SPRAY.evaluateSprayGroups3D(cid, p, cov, compiledBase, 44);
      (spBase.groups_eval || []).forEach((ge, sIdx) => {
        const lIdx = state.layers.findIndex(l => l.mark === ge.mark);
        totalSteelKg += ge.total_wt_kg;
        if (ge.steel_class === "PRESTRESSED_HTS" || ge.role === "pt_tendon") ptStrandKg += ge.total_wt_kg;
        else hysdSteelKg += ge.total_wt_kg;
        const isPt = ge.steel_class === "PRESTRESSED_HTS" || ge.role === "pt_tendon";
        bbsRows.push({
          layerIdx: lIdx >= 0 ? lIdx : sIdx,
          color: ge.color,
          mark: ge.mark,
          role: ge.role,
          steelClass: ge.steel_class || (isPt ? "PRESTRESSED_HTS" : "UNTENSIONED_HYSD"),
          zoneTag: ge.zone_tag || (isPt ? "PRESTRESSED HTS" : ""),
          ptSpecLabel: ge.pt_spec_label || "",
          desc: ge.desc,
          shape: ge.shape,
          diaLabel: isPt && ge.pt_spec_label ? ge.pt_spec_label : (ge.alt_dia_mm > 0 ? `T${ge.dia_mm}/T${ge.alt_dia_mm}` : `T${ge.dia_mm}`),
          count: ge.sprayed_count,
          spacingLabel: ge.gap_label,
          cutM: ge.cut_length_m,
          uwt: ge.unit_wt_kg_m,
          wt: ge.total_wt_kg,
        });
      });
    } else state.layers.forEach((layer, idx) => {
      if (!layer.visible) return;
      const effDia = layer.altDia > 0 ? (layer.dia + layer.altDia) / 2 : layer.dia;
      let count = 1, cutMm = spanOrH - 2 * cov;

      const nPilesFb = (Array.isArray(p.pileCentersMm) && p.pileCentersMm.length)
        ? p.pileCentersMm.length
        : Math.max(1, Math.round(Number(p.nPiles || ((Number(p.nLong) || 2) * (Number(p.nTrans) || 2)))));
      if (layer.mode === "count") {
        count = cid === "tbeam_3g" && (layer.role === "main" || layer.role === "curtailed" || layer.role === "top_bar" || layer.role === "skin")
          ? layer.qty * nG
          : (cid === "pile_cap" && layer.role === "skin" ? layer.qty * nPilesFb : layer.qty);
      } else {
        const effSp = (layer.role === "tie" || layer.role === "diamond_tie") && state.stirrupZone === "zoned_3" && layer.endPitchMm && layer.midPitchMm
          ? 0.44 * Number(layer.endPitchMm) + 0.56 * Number(layer.midPitchMm)
          : (Number(layer.qty) || 150);
        const sp = Math.max(60, effSp);
        const legLoopMult = (layer.role === "tie" && (cid === "tbeam_3g" || cid === "pier_cap")) ? Math.max(1, Math.floor((Number(layer.legs) || 2) / 2)) : 1;
        if (layer.role === "tie" || layer.role === "link" || layer.role === "diamond_tie") {
          if (cid === "pier_circ" && layer.role === "tie" && String(layer.shape || "").startsWith("77")) count = 1;
          else if (cid === "pile_cap" && layer.role === "tie") count = nPilesFb;
          else {
            const mult = cid === "tbeam_3g" ? nG * legLoopMult : (cid === "box_2cell" ? 6 : (layer.role === "link" || cid === "pier_cap" ? 2 * legLoopMult : 1));
            count = (Math.floor((spanOrH - 2 * cov) / sp) + 1) * mult;
          }
        } else if (layer.role === "deck_tr" || layer.role === "top_bar") {
          count = (Math.floor((spanOrH - 2 * cov) / sp) + 1) * (cid === "pile_cap" ? 1 : 2);
        } else if (layer.role === "haunch") {
          count = (Math.floor(((cid === "abutment" ? widthMm : spanOrH) - 2 * cov) / sp) + 1) * (cid === "box_2cell" ? 8 : 2);
        } else {
          count = (Math.floor((widthMm - 2 * cov) / sp) + 1) * (cid === "box_2cell" ? 4 : 1);
        }
      }

      if (layer.role === "main" || layer.role === "inner_ring" || layer.role === "top_bar") {
        const baseSpan = (cid === "box_2cell" ? widthMm : spanOrH) - 2 * cov;
        const patFactor = state.activePattern === "staggered_height_cutoff" && layer.role === "main" ? (1 - 0.16) : (state.activePattern === "alternate_curtailed" && cid === "solid_slab" ? (1 - 0.14) : 1.0);
        cutMm = baseSpan * patFactor + (layer.shape.includes("21") ? 650 : (layer.shape.includes("41") ? 580 : 350));
      } else if (layer.role === "curtailed") {
        cutMm = cid === "abutment" ? (spanOrH + 1450) : (cid === "pile_cap" ? (widthMm + 800) : spanOrH * clamp(1 - 2 * state.cutRatio + 0.12, 0.50, 0.92));
      } else if (layer.role === "tie" || layer.role === "diamond_tie") {
        if (cid === "pier_circ" && layer.role === "tie" && String(layer.shape || "").startsWith("77")) {
          const effP = state.stirrupZone === "zoned_3" && layer.endPitchMm && layer.midPitchMm ? (0.44 * layer.endPitchMm + 0.56 * layer.midPitchMm) : layer.qty;
          const turns = (spanOrH - 2 * cov) / Math.max(70, effP) + 3;
          cutMm = turns * PI * (p.dia - 2 * cov) + 24 * layer.dia;
        } else if (cid === "pier_circ" && layer.role === "diamond_tie") {
          cutMm = 2.83 * (p.dia - 2 * cov) + 20 * layer.dia;
        } else if (cid === "pile_cap") {
          const turns = 12000 / Math.max(90, layer.qty) + 3;
          cutMm = turns * PI * ((p.pileDia || 1200) - 150) + 24 * layer.dia;
        } else if (cid === "tbeam_3g") {
          cutMm = 2 * ((p.webB - 2 * cov) + (p.girderD - 2 * cov)) + 20 * layer.dia;
        } else if (cid === "box_2cell") {
          cutMm = (p.cellH + 2 * p.wallT - 2 * cov) + 600;
        } else if (layer.role === "diamond_tie") {
          cutMm = 2 * Math.hypot(widthMm - 2 * cov, depthMm - 2 * cov) + 20 * layer.dia;
        } else {
          cutMm = 2 * ((widthMm - 2 * cov) + (depthMm - 2 * cov)) + 20 * layer.dia;
        }
      } else if (layer.role === "link") {
        cutMm = cid === "abutment" ? 2900 : (cid === "pile_cap" ? 2 * (spanOrH + widthMm - 4 * cov) : (Math.min(widthMm, depthMm) - 2 * cov) + 20 * layer.dia);
      } else if (layer.role === "skin" && cid === "pile_cap") {
        cutMm = 12000 + p.pcD + 260;
      } else if (layer.role === "deck_tr") {
        cutMm = widthMm - 2 * cov + 260;
      } else if (layer.role === "haunch") {
        cutMm = cid === "box_2cell" ? 1150 : (cid === "pier_cap" ? 1450 : 3250);
      }

      const cutM = roundUp25(cutMm);
      const uwt = unitWt(effDia);
      const wt = count * cutM * uwt;
      totalSteelKg += wt;
      bbsRows.push({
        layerIdx: idx,
        color: layer.color,
        mark: layer.mark,
        desc: layer.desc + (layer.altDia > 0 ? ` (T${layer.dia}+T${layer.altDia} Alt)` : ""),
        shape: layer.shape,
        diaLabel: layer.altDia > 0 ? `T${layer.dia}/T${layer.altDia}` : `T${layer.dia}`,
        count,
        spacingLabel: layer.mode === "spacing" ? `${layer.qty} c/c` : "Fixed",
        cutM,
        uwt,
        wt,
      });
    });

    // Evaluate any explicit `Bar Line + Array Path + Gap` groups (`state.customSprayGroups`) against LIVE dimensions!
    if (window.DL_REBAR_SPRAY && Array.isArray(state.customSprayGroups) && state.customSprayGroups.length) {
      const spEv = window.DL_REBAR_SPRAY.evaluateSprayGroups3D(cid, p, cov, state.customSprayGroups, 260);
      (spEv.groups_eval || []).forEach((ge, sIdx) => {
        totalSteelKg += ge.total_wt_kg;
        const isPt = ge.steel_class === "PRESTRESSED_HTS" || ge.role === "pt_tendon";
        if (isPt) ptStrandKg += ge.total_wt_kg;
        else hysdSteelKg += ge.total_wt_kg;
        bbsRows.push({
          layerIdx: -100 - sIdx,
          sprayIdx: sIdx,
          color: ge.color,
          mark: ge.mark,
          role: ge.role,
          steelClass: ge.steel_class || (isPt ? "PRESTRESSED_HTS" : "UNTENSIONED_HYSD"),
          zoneTag: ge.zone_tag || (isPt ? "PRESTRESSED HTS" : ""),
          ptSpecLabel: ge.pt_spec_label || "",
          desc: ge.desc,
          shape: ge.shape,
          diaLabel: isPt && ge.pt_spec_label ? ge.pt_spec_label : (ge.alt_dia_mm > 0 ? `T${ge.dia_mm}/T${ge.alt_dia_mm}` : `T${ge.dia_mm}`),
          count: ge.sprayed_count,
          spacingLabel: ge.gap_label,
          cutM: ge.cut_length_m,
          uwt: ge.unit_wt_kg_m,
          wt: ge.total_wt_kg,
        });
      });
    }

    (state.customGroups3D || []).forEach(cg => {
      const wt = Number(cg.total_wt_kg || 0);
      totalSteelKg += wt;
      hysdSteelKg += wt;
      bbsRows.push({
        layerIdx: -1,
        color: cg.color || "#06b6d4",
        mark: cg.mark || "AI1",
        desc: cg.desc || "Custom AI Bar Group",
        shape: cg.shape || "51 (135° Tie)",
        diaLabel: `T${cg.dia_mm || 12}`,
        count: cg.count || 1,
        spacingLabel: cg.spacing_mm ? `${cg.spacing_mm} c/c` : "Custom",
        cutM: Number(cg.cut_length_m || 1.0),
        uwt: Number(cg.unit_wt_kg_m || 0.888),
        wt,
      });
    });

    const compiledSpray = getActiveCompiledSprayGroups();
    const ratioKgM3 = concVol > 0 ? totalSteelKg / concVol : 0;
    const minCoverReq = (cid === "box_2cell" || cid === "pile_cap" || cid === "open_footing" || cid === "well_caisson" || cid === "abutment") ? 75 : (cid === "psci_girder" ? 40 : (cid === "tbeam_3g" || cid === "solid_slab" || cid === "psc_box_1cell" || cid === "cross_girder" ? 45 : 50));
    const ircOk = cov >= minCoverReq && ratioKgM3 >= 35 && ratioKgM3 <= 365;
    return { concVol, totalSteelKg, hysdSteelKg, ptStrandKg, ratioKgM3, minCoverReq, ircOk, bbsRows, compiledSpray };
  }

  // =========================================================================
  // 5. PURE VECTOR `THREE.LineSegments` 3D CAGE VIEWER (ZERO SOLID TUBES!)
  // =========================================================================
  let threeCtx = null;

  function makeMandrelClosedLoopXZ(x0, z0, x1, z1, y, dM) {
    const R = Math.min(Math.max(2 * dM, 0.024), 0.20 * Math.min(Math.abs(x1 - x0), Math.abs(z1 - z0)));
    const hk = Math.min(0.32 * Math.min(Math.abs(x1 - x0), Math.abs(z1 - z0)), Math.max(10 * dM, 0.075)) * 0.7071;
    const xc = x1 - R, zc = z1 - R;
    return [
      [xc + R * 0.7071 - hk, y - 0.5 * dM, zc + R * 0.7071 - hk],
      [xc + R * 0.7071, y - 0.2 * dM, zc + R * 0.7071],
      [xc, y, z1], [x0 + R, y, z1], [x0, y, z1 - R],
      [x0, y, z0 + R], [x0 + R, y, z0], [x1 - R, y, z0],
      [x1, y, z0 + R], [x1, y + 0.2 * dM, zc],
      [xc - R * 0.7071, y + 0.5 * dM, zc + R * 0.7071],
      [xc - R * 0.7071 - hk, y + 0.5 * dM, zc + R * 0.7071 - hk],
    ];
  }

  function makeMandrelClosedStirrupXY(x0, y0, x1, y1, z, dM) {
    const R = Math.min(Math.max(2 * dM, 0.024), 0.20 * Math.min(Math.abs(x1 - x0), Math.abs(y1 - y0)));
    const hk = Math.min(0.32 * Math.min(Math.abs(x1 - x0), Math.abs(y1 - y0)), Math.max(10 * dM, 0.075)) * 0.7071;
    const xc = x1 - R, yc = y1 - R;
    return [
      [xc + R * 0.7071 - hk, yc + R * 0.7071 - hk, z - 0.5 * dM],
      [xc + R * 0.7071, yc + R * 0.7071, z - 0.2 * dM],
      [xc, y1, z], [x0 + R, y1, z], [x0, y1 - R, z],
      [x0, y0 + R, z], [x0 + R, y0, z], [x1 - R, y0, z],
      [x1, y0 + R, z], [x1, yc, z + 0.2 * dM],
      [xc - R * 0.7071, yc + R * 0.7071, z + 0.5 * dM],
      [xc - R * 0.7071 - hk, yc + R * 0.7071 - hk, z + 0.5 * dM],
    ];
  }

  function makeSpiral3D(cx, cz, radius, y0, y1, pitchM, dM, zoned) {
    const hk = Math.min(radius * 0.45, Math.max(10 * dM, 0.075));
    const pts = [
      [cx + radius - hk * 0.82, y0, cz - hk * 0.48],
      [cx + radius - hk * 0.22, y0, cz - hk * 0.18],
    ];
    const seg = 20;
    for (let k = 0; k <= seg; k++) {
      const a = (2 * PI * k) / seg;
      pts.push([cx + radius * Math.cos(a), y0, cz + radius * Math.sin(a)]);
    }
    let yCur = y0;
    let angle = 0;
    const hTot = Math.max(0.2, y1 - y0);
    while (yCur < y1 - 1e-4) {
      const inHinge = zoned && ((yCur - y0) < 0.22 * hTot || (y1 - yCur) < 0.22 * hTot);
      const dyStep = (inHinge ? pitchM * 0.65 : pitchM * 1.15) / seg;
      yCur = Math.min(y1, yCur + Math.max(0.004, dyStep));
      angle += (2 * PI) / seg;
      pts.push([cx + radius * Math.cos(angle), yCur, cz + radius * Math.sin(angle)]);
      if (pts.length > 900) break;
    }
    for (let k = 1; k <= seg; k++) {
      const a = angle + (2 * PI * k) / seg;
      pts.push([cx + radius * Math.cos(a), y1, cz + radius * Math.sin(a)]);
    }
    pts.push([cx + (radius - hk * 0.80) * Math.cos(angle + 0.35), y1, cz + (radius - hk * 0.80) * Math.sin(angle + 0.35)]);
    return pts;
  }

  function zonedPositions(zStart, zEnd, supStep, midStep, isZoned) {
    const span = zEnd - zStart;
    if (span <= 1e-4) return [0.5 * (zStart + zEnd)];
    const eg = Math.max(0.05, Number(supStep) || 0.15);
    const mg = Math.max(0.05, Number(isZoned ? midStep : supStep) || eg);
    if (!isZoned || Math.abs(eg - mg) < 0.004) {
      const n = Math.max(1, Math.min(240, Math.ceil(span / eg - 1e-6)));
      return Array.from({ length: n + 1 }, (_, i) => zStart + (i * span) / n);
    }
    const zLen = Math.max(eg, 0.24 * span);
    if (2 * zLen >= span - mg) {
      const n = Math.max(1, Math.min(240, Math.ceil(span / eg - 1e-6)));
      return Array.from({ length: n + 1 }, (_, i) => zStart + (i * span) / n);
    }
    const nEnd = Math.max(1, Math.ceil(zLen / eg - 1e-6));
    const midLen = span - 2 * zLen;
    const nMid = Math.max(1, Math.ceil(midLen / mg - 1e-6));
    const out = [];
    for (let i = 0; i < nEnd; i++) out.push(zStart + (i * zLen) / nEnd);
    for (let i = 0; i < nMid; i++) out.push(zStart + zLen + (i * midLen) / nMid);
    for (let i = 0; i <= nEnd; i++) out.push(zEnd - zLen + (i * zLen) / nEnd);
    return out;
  }

  function addPolylineBatch(rootGroup, polylinesByColor) {
    const THREE = window.THREE;
    Object.keys(polylinesByColor).forEach(col => {
      const polys = polylinesByColor[col];
      if (!polys || !polys.length) return;
      const pos = [];
      for (let p = 0; p < polys.length; p++) {
        const pts = polys[p];
        for (let i = 0; i < pts.length - 1; i++) {
          pos.push(pts[i][0], pts[i][1], pts[i][2], pts[i + 1][0], pts[i + 1][1], pts[i + 1][2]);
        }
      }
      if (!pos.length) return;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      const mat = new THREE.LineBasicMaterial({ color: new THREE.Color(col), linewidth: 1.6 });
      const segs = new THREE.LineSegments(geo, mat);
      segs.userData = { kind: "rebar", color: col };
      rootGroup.add(segs);
    });
  }

  function addConcBox(rootGroup, w, h, d, x, y, z, concMat) {
    const THREE = window.THREE;
    const geo = new THREE.BoxGeometry(w, h, d);
    const mesh = new THREE.Mesh(geo, concMat);
    mesh.position.set(x, y, z);
    mesh.userData = { kind: "concrete" };
    rootGroup.add(mesh);
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(geo),
      new THREE.LineBasicMaterial({ color: 0x64748b, transparent: true, opacity: 0.55 })
    );
    edges.position.set(x, y, z);
    edges.userData = { kind: "conc_edge" };
    rootGroup.add(edges);
  }

  function ensureThreeMounted(hostEl) {
    const THREE = window.THREE;
    if (!THREE || !hostEl) return;
    if (threeCtx && threeCtx.renderer) {
      if (threeCtx.renderer.domElement.parentElement !== hostEl) {
        hostEl.innerHTML = "";
        hostEl.appendChild(threeCtx.renderer.domElement);
      }
      resizeThree();
      requestAnimationFrame(resizeThree);
      setTimeout(resizeThree, 40);
      return;
    }
    const w = Math.max(420, hostEl.clientWidth || 760);
    const h = Math.max(420, hostEl.clientHeight || 540);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0f172a);

    const camera = new THREE.PerspectiveCamera(38, w / h, 0.05, 280);
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    renderer.domElement.style.display = "block";
    hostEl.innerHTML = "";
    hostEl.appendChild(renderer.domElement);

    scene.add(new THREE.HemisphereLight(0xffffff, 0x94a3b8, 1.0));
    const dir = new THREE.DirectionalLight(0xffffff, 0.8);
    dir.position.set(14, 20, 16);
    scene.add(dir);

    const grid = new THREE.GridHelper(30, 30, 0x334155, 0x1e293b);
    scene.add(grid);
    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    threeCtx = {
      scene, camera, renderer, rootGroup, grid,
      theta: 0.72, phi: 1.08, radius: 11.2, autoFrame: true,
      needsRender: true,
      target: new THREE.Vector3(0, 1.5, 0),
      dragging: false, panning: false, last: { x: 0, y: 0 },
    };

    const dom = renderer.domElement;
    dom.addEventListener("pointerdown", e => {
      threeCtx.dragging = true;
      threeCtx.panning = e.button === 2 || e.shiftKey;
      threeCtx.last = { x: e.clientX, y: e.clientY };
      try { dom.setPointerCapture(e.pointerId); } catch (_) {}
    });
    dom.addEventListener("pointermove", e => {
      if (!threeCtx.dragging) return;
      const dx = e.clientX - threeCtx.last.x;
      const dy = e.clientY - threeCtx.last.y;
      threeCtx.last = { x: e.clientX, y: e.clientY };
      if (threeCtx.panning) {
        threeCtx.target.y += dy * 0.014;
        threeCtx.target.x -= dx * 0.014 * Math.cos(threeCtx.theta);
        threeCtx.target.z += dx * 0.014 * Math.sin(threeCtx.theta);
      } else {
        threeCtx.theta -= dx * 0.008;
        threeCtx.phi = clamp(threeCtx.phi - dy * 0.008, 0.12, PI - 0.12);
      }
      updateThreeCamera();
    });
    dom.addEventListener("pointerup", () => { threeCtx.dragging = false; });
    dom.addEventListener("pointercancel", () => { threeCtx.dragging = false; });
    dom.addEventListener("contextmenu", e => e.preventDefault());
    dom.addEventListener("wheel", e => {
      e.preventDefault();
      threeCtx.radius = clamp(threeCtx.radius * (1 + e.deltaY * 0.001), 1.8, 60);
      updateThreeCamera();
    }, { passive: false });

    window.addEventListener("resize", () => requestAnimationFrame(resizeThree));
    (function loop() {
      requestAnimationFrame(loop);
      if (
        threeCtx &&
        threeCtx.needsRender &&
        threeCtx.renderer &&
        document.body.classList.contains("dl-fullwidth-studio") &&
        document.body.contains(threeCtx.renderer.domElement)
      ) {
        threeCtx.needsRender = false;
        threeCtx.renderer.render(threeCtx.scene, threeCtx.camera);
      }
    })();
  }

  function resizeThree() {
    if (!threeCtx || !threeCtx.renderer) return;
    const host = threeCtx.renderer.domElement.parentElement;
    if (!host || host.clientWidth < 20 || host.clientHeight < 20) return;
    threeCtx.camera.aspect = host.clientWidth / host.clientHeight;
    threeCtx.camera.updateProjectionMatrix();
    threeCtx.renderer.setSize(host.clientWidth, host.clientHeight);
    threeCtx.needsRender = true;
  }

  function updateThreeCamera() {
    if (!threeCtx) return;
    const { camera, target, radius, phi, theta } = threeCtx;
    camera.position.set(
      target.x + radius * Math.sin(phi) * Math.sin(theta),
      target.y + radius * Math.cos(phi),
      target.z + radius * Math.sin(phi) * Math.cos(theta)
    );
    camera.lookAt(target);
    threeCtx.needsRender = true;
  }

  function scheduleRebuild3DCage() {
    if (state._rafCagePending) return;
    state._rafCagePending = true;
    requestAnimationFrame(() => {
      state._rafCagePending = false;
      if (state.activeView === "3d") rebuild3DCage();
    });
  }

  function disposeGroupTree(grp) {
    if (!grp) return;
    grp.traverse(obj => {
      if (obj === grp) return;
      if (obj.geometry && typeof obj.geometry.dispose === "function") {
        obj.geometry.dispose();
      }
      if (obj.material) {
        if (Array.isArray(obj.material)) obj.material.forEach(m => m && m.dispose && m.dispose());
        else if (typeof obj.material.dispose === "function") obj.material.dispose();
      }
    });
    while (grp.children.length) grp.remove(grp.children[0]);
  }

  // K-214 + K-217 + K-218: Unified 100% 2D <-> 3D Native Rebar Cage Cache (Zero Python<->JS Geometry Drift!)
  const _NATIVE_3D_COMPS = new Set(["psci_girder", "cross_girder", "solid_slab", "abutment", "tbeam_3g", "pile_cap", "pier_rect", "pier_cap", "composite_steel_girder"]);
  const _native3DCageCache = { key: "", data: null, pendingKey: "", timer: null };

  function _buildNative3DCageKey(cid, p) {
    const P_live = (typeof P !== "undefined" && P) ? P : ((typeof window !== "undefined" && window.P) ? window.P : {});
    const res_live = (typeof res !== "undefined" && res) ? res : ((typeof window !== "undefined" && window.res) ? window.res : {});
    const pfL = (res_live && res_live.pier && res_live.pier.fnd) || {};
    const afL = (res_live && res_live.ab && res_live.ab.f) || {};
    const shapeCfg = (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
      ? window.DLComponentShapes.get() : {};
    const layersSig = (state.layers || []).map(l => `${l.mark || l.id}:${l.dia}:${l.qty}:${l.endPitchMm || ""}:${l.midPitchMm || ""}:${l.visible !== false ? 1 : 0}`).join("|");
    return [
      cid,
      state.activeTemplateId || "",
      state.cover || 50,
      P_live.type || "",
      P_live.foundAbut || P_live.found || "",
      P_live.foundPier || P_live.found || "",
      P_live.abutType || P_live.abut || "",
      P_live.pierType || P_live.pier || "",
      P_live.pfN || "", P_live.pfLen || "", P_live.pfD || "", P_live.pfB || "", P_live.pfL || "", P_live.pfT || "",
      P_live.afN || "", P_live.afLen || "", P_live.afD || "", P_live.afB || "", P_live.afL || "", P_live.afT || "",
      P_live.fm || "",
      `${pfL.kind || ""}:${pfL.Dp || ""}:${pfL.nx || ""}x${pfL.ny || ""}:${pfL.Ltot || pfL.Df || ""}`,
      `${afL.kind || ""}:${afL.Dp || ""}:${afL.nx || ""}x${afL.ny || ""}:${afL.Ltot || afL.Df || ""}`,
      JSON.stringify(p || {}),
      JSON.stringify(shapeCfg || {}),
      layersSig,
    ].join("::");
  }

  function _getOrFetchNative3DCage(cid, p) {
    if (!_NATIVE_3D_COMPS.has(cid)) return null;
    const key = _buildNative3DCageKey(cid, p);
    if (_native3DCageCache.key === key && _native3DCageCache.data) {
      return _native3DCageCache.data;
    }
    if (_native3DCageCache.pendingKey === key) return null;
    _native3DCageCache.pendingKey = key;
    if (_native3DCageCache.timer) clearTimeout(_native3DCageCache.timer);
    _native3DCageCache.timer = setTimeout(() => {
      const P_live = (typeof P !== "undefined" && P) ? P : ((typeof window !== "undefined" && window.P) ? window.P : {});
      const res_live = (typeof res !== "undefined" && res) ? res : ((typeof window !== "undefined" && window.res) ? window.res : {});
      const shapeCfg = (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
        ? window.DLComponentShapes.get() : {};
      let geoSnap = null;
      try {
        if (window.DL_3D && typeof window.DL_3D.extractCanonicalGeometry === "function") {
          const g0 = window.DL_3D.extractCanonicalGeometry(res_live);
          if (g0) {
            geoSnap = Object.assign({}, g0, {
              hydraulics_site: Object.assign({}, g0.hydraulics_site, { bed_fn: undefined, scour_fn: undefined }),
              raw_S: undefined, raw_sk: undefined,
            });
          }
        }
      } catch (_) {}
      fetch(`/api/components/${encodeURIComponent(cid)}/rebar-3d-cage`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          P: P_live,
          res: res_live,
          geometry_3d: geoSnap,
          params: p || {},
          layers: state.layers || [],
          cover: Number(state.cover) || 50,
          active_template_id: state.activeTemplateId || "",
          shape_cfg: shapeCfg,
          include_footing: true,
          include_crash_barrier: true,
        }),
      })
        .then(r => (r.ok ? r.json() : null))
        .then(data => {
          if (_native3DCageCache.pendingKey !== key) return;
          _native3DCageCache.pendingKey = "";
          if (data && data.ok) {
            _native3DCageCache.key = key;
            _native3DCageCache.data = data;
            if (state.activeComp === cid && (state.activeView === "3d" || state.activeView === "split")) {
              rebuild3DCage();
            }
          }
        })
        .catch(() => {
          if (_native3DCageCache.pendingKey === key) _native3DCageCache.pendingKey = "";
        });
    }, 60);
    return null;
  }

  function rebuild3DCage(previewOpts = null) {
    if (!threeCtx || !window.THREE) return;
    const THREE = window.THREE;
    threeCtx.scene.background = new THREE.Color(0x0f172a);

    const rg = threeCtx.rootGroup;
    disposeGroupTree(rg);

    const cid = state.activeComp;
    const p = state.params;
    const cov = (Number(state.cover) || 50) / 1000;
    const pat = state.activePattern || "alternate_curtailed";
    const cutR = clamp(Number(state.cutRatio || 0.20), 0.10, 0.44);
    const isZoned = state.stirrupZone === "zoned_3";
    const effOpac = (previewOpts && previewOpts.opacityOverride != null)
      ? clamp(Number(previewOpts.opacityOverride), 0, 0.95)
      : state.concreteOpacity;

    const concMat = new THREE.MeshStandardMaterial({
      color: 0x94a3b8,
      transparent: true,
      opacity: effOpac,
      visible: effOpac > 0.01,
      roughness: 0.65,
      depthWrite: effOpac > 0.85,
    });
    threeCtx.concMat = concMat;

    const batches = {};
    const pushPoly = (col, pts) => {
      if (!batches[col]) batches[col] = [];
      batches[col].push(pts);
    };
    const getLayers = role => state.layers.filter(l => l.role === role && l.visible);
    const visStep = (spMm, visLenM, maxLines = 54) => Math.max((Number(spMm) || 150) / 1000, Math.max(0.055, visLenM / maxLines));
    const addConcMesh = (geo, x = 0, y = 0, z = 0, withEdges = false) => {
      const m = new THREE.Mesh(geo, concMat);
      m.position.set(x, y, z);
      m.userData = { kind: "concrete" };
      rg.add(m);
      if (withEdges) {
        const ed = new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: 0x64748b, transparent: true, opacity: 0.5 }));
        ed.position.set(x, y, z);
        ed.userData = { kind: "conc_edge" };
        rg.add(ed);
      }
    };

    let idealRadius = 11.0;
    let spanVisScale = 1.0;
    const pLenPileCap = 3.2;

    // Resolve Unified 2D<->3D Native Rebar Cage BEFORE building 3D concrete envelopes (K-221) so concrete
    // geometry ALWAYS matches the exact bar cage dimensions (0.0 mm drift across ALL templates & bridge types!).
    const visP = cid === "pile_cap" ? { ...p, pileLen: pLenPileCap * 1000 } : p;
    const nativeCage = (!previewOpts || !previewOpts.forceSprayOnly) ? _getOrFetchNative3DCage(cid, visP) : null;
    const usedNative3D = Boolean(nativeCage && nativeCage.native_3d_cage && Array.isArray(nativeCage.studio_groups) && nativeCage.studio_groups.length > 0);
    const cDims = usedNative3D ? (nativeCage.concrete_dims_mm || {}) : {};
    const isNativePilePier = usedNative3D && String(nativeCage.pier_engine || "") === "PR-01+PF-02";
    const isNativePileAbut = usedNative3D && String(nativeCage.abutment_engine || "") === "AB-02+PF-01";

    // Helper to append IRC:5 Fig. 7 / MoRTH Type-A New Jersey Profiled Crash Barriers on BOTH Deck Edges
    const addCrashBarriers3D = (deckW_m, deckTop_m, len_m, cbW_m = 0.45, cbH_m = 0.95, zCenter_m = 0) => {
      [-1, 1].forEach(sgn => {
        const s = -sgn;
        const xOut = sgn * (deckW_m / 2);
        const nj = new THREE.Shape();
        nj.moveTo(xOut, deckTop_m);
        nj.lineTo(xOut + s * cbW_m, deckTop_m);
        nj.lineTo(xOut + s * cbW_m, deckTop_m + 0.075);
        nj.lineTo(xOut + s * (0.52 * cbW_m), deckTop_m + 0.330);
        nj.lineTo(xOut + s * (0.38 * cbW_m), deckTop_m + cbH_m);
        nj.lineTo(xOut, deckTop_m + cbH_m);
        nj.closePath();
        const cbGeo = new THREE.ExtrudeGeometry(nj, { depth: len_m, bevelEnabled: false });
        cbGeo.translate(0, 0, zCenter_m - len_m / 2);
        addConcMesh(cbGeo, 0, 0, 0, true);
      });
    };

    // Helper: Build exact 3-Zone Precast Bulb-T / Bulb-I Girder (End-Block -> 3-Step Taper -> Mid-Span Bulb-I)
    const add3ZoneBulbGirder3D = (gx, len_m, eb_m, tap_m, Dg_m, topFw_m, wb_m, bulbW_m, zBot_m, zBotH_m, zTopF_m, zTopH_m) => {
      const midLen = Math.max(0.4, len_m - 2 * (eb_m + tap_m));
      const makeProf = wWebHere => {
        const wCl = Math.max(wb_m, Math.min(Math.max(bulbW_m, topFw_m), wWebHere));
        const sh = new THREE.Shape();
        sh.moveTo(gx - 0.5 * topFw_m, Dg_m);
        sh.lineTo(gx + 0.5 * topFw_m, Dg_m);
        sh.lineTo(gx + 0.5 * topFw_m, zTopF_m);
        sh.lineTo(gx + 0.5 * wCl, zTopH_m);
        sh.lineTo(gx + 0.5 * wCl, zBotH_m);
        sh.lineTo(gx + 0.5 * bulbW_m, zBot_m);
        sh.lineTo(gx + 0.5 * bulbW_m, 0);
        sh.lineTo(gx - 0.5 * bulbW_m, 0);
        sh.lineTo(gx - 0.5 * bulbW_m, zBot_m);
        sh.lineTo(gx - 0.5 * wCl, zBotH_m);
        sh.lineTo(gx - 0.5 * wCl, zTopH_m);
        sh.lineTo(gx - 0.5 * topFw_m, zTopF_m);
        sh.closePath();
        return sh;
      };
      const midGeo = new THREE.ExtrudeGeometry(makeProf(wb_m), { depth: midLen, bevelEnabled: false });
      midGeo.translate(0, 0, -midLen / 2);
      addConcMesh(midGeo, 0, 0, 0, true);
      for (let ts = 0; ts < 3; ts++) {
        const segD = Math.max(0.05, tap_m / 3);
        const wTap = bulbW_m + ((ts + 0.5) / 3) * (wb_m - bulbW_m);
        const tapL = new THREE.ExtrudeGeometry(makeProf(wTap), { depth: segD, bevelEnabled: false });
        tapL.translate(0, 0, -0.5 * len_m + eb_m + ts * segD);
        addConcMesh(tapL, 0, 0, 0, true);
        const tapR = new THREE.ExtrudeGeometry(makeProf(wTap), { depth: segD, bevelEnabled: false });
        tapR.translate(0, 0, 0.5 * len_m - eb_m - (ts + 1) * segD);
        addConcMesh(tapR, 0, 0, 0, true);
      }
      const ebL = new THREE.ExtrudeGeometry(makeProf(bulbW_m), { depth: eb_m, bevelEnabled: false });
      ebL.translate(0, 0, -0.5 * len_m);
      addConcMesh(ebL, 0, 0, 0, true);
      const ebR = new THREE.ExtrudeGeometry(makeProf(bulbW_m), { depth: eb_m, bevelEnabled: false });
      ebR.translate(0, 0, 0.5 * len_m - eb_m);
      addConcMesh(ebR, 0, 0, 0, true);
    };

    // Helper: Exact Shared Pile + Pile Cap + Semicircular-Cutwater Wall Pier + Flared Pier Cap (`PR-01+PF-02`)
    const addNativePilePierConcrete3D = cd => {
      const Lx = (cd.L_pcap_LL || 5100) / 1000, Wy = (cd.W_pcap_TT || 12300) / 1000, Dc = (cd.D_pcap || 1800) / 1000;
      const Dp = (cd.D_pile || 1200) / 1000, Sp = (cd.S_pile || 3600) / 1000, ep = (cd.e_pile || 750) / 1000;
      const Npx = Math.max(1, Math.round(cd.N_px || 2)), Npy = Math.max(1, Math.round(cd.N_py || 4));
      const LpVis = (cd.L_pile_vis || 4500) / 1000;
      const fndKindP = String(cd.found_pier || "pile").toLowerCase();
      const Tp = (cd.T_pier || 1200) / 1000, Rcw = (cd.R_cw || Tp * 0.5) / 1000;
      const Ls = (cd.L_pier_straight || 9000) / 1000, Wpt = (cd.W_pier_tot || (Ls + 2 * Rcw)) / 1000;
      const Hp = (cd.H_pier || 5500) / 1000;
      const Wpc = (cd.W_piercap_LL || 2200) / 1000, Hpc = (cd.H_piercap || 750) / 1000;
      const Hbev = (cd.H_piercap_bevel || 450) / 1000;
      // 1. Bored Piles (-LpVis .. 0) — only when live foundation is pile (K-236)
      if (fndKindP === "pile") {
        for (let ix = 0; ix < Npx; ix++) {
          const px = Npx === 1 ? 0 : (-0.5 * Lx + ep + ix * Sp);
          for (let iy = 0; iy < Npy; iy++) {
            const pz = Npy === 1 ? 0 : (-0.5 * Wy + ep + iy * Sp);
            addConcMesh(new THREE.CylinderGeometry(Dp * 0.5, Dp * 0.5, LpVis, 24), px, -0.5 * LpVis, pz, false);
          }
        }
      }
      // 2. Pile Cap (0 .. Dc)
      addConcBox(rg, Lx, Dc, Wy, 0, 0.5 * Dc, 0, concMat);
      // 3. Semicircular-Cutwater Wall Pier Stadium Extrusion (Dc .. Dc + Hp)
      // Three.js Shape in (x, y) rotated -PI/2 around X maps shape(x, y) -> world(x, z_ext, -y)
      const stSh = new THREE.Shape();
      const segs = 16;
      for (let k = 0; k <= segs; k++) {
        const a = -0.5 * Math.PI + (k * Math.PI) / segs;
        const sx = Rcw * Math.sin(a), sy = 0.5 * Ls + Rcw * Math.cos(a);
        if (k === 0) stSh.moveTo(sx, sy); else stSh.lineTo(sx, sy);
      }
      for (let k = 0; k <= segs; k++) {
        const a = 0.5 * Math.PI + (k * Math.PI) / segs;
        stSh.lineTo(Rcw * Math.sin(a), -0.5 * Ls + Rcw * Math.cos(a));
      }
      stSh.closePath();
      const stGeo = new THREE.ExtrudeGeometry(stSh, { depth: Hp, bevelEnabled: false });
      stGeo.rotateX(-Math.PI / 2);
      stGeo.translate(0, Dc, 0);
      addConcMesh(stGeo, 0, 0, 0, true);
      // 4. Flared Pier Cap (Dc + Hp .. Dc + Hp + Hpc) along Z = -Wpt/2 .. +Wpt/2
      const pcSh = new THREE.Shape();
      pcSh.moveTo(-0.5 * Tp, Dc + Hp);
      pcSh.lineTo(0.5 * Tp, Dc + Hp);
      pcSh.lineTo(0.5 * Wpc, Dc + Hp + Hbev);
      pcSh.lineTo(0.5 * Wpc, Dc + Hp + Hpc);
      pcSh.lineTo(-0.5 * Wpc, Dc + Hp + Hpc);
      pcSh.lineTo(-0.5 * Wpc, Dc + Hp + Hbev);
      pcSh.closePath();
      const pcGeo = new THREE.ExtrudeGeometry(pcSh, { depth: Wpt, bevelEnabled: false });
      pcGeo.translate(0, 0, -0.5 * Wpt);
      addConcMesh(pcGeo, 0, 0, 0, true);
      // 5. Bearing Pedestals on Pier Cap Top
      const nPed = Math.max(2, Math.round(cd.n_girders || 4));
      const spPed = (cd.girder_spacing || 2850) / 1000;
      const pedL = (cd.ped_L_LL || 2000) / 1000, pedW = (cd.ped_W_TT || 1000) / 1000, pedH = (cd.ped_H || 300) / 1000;
      for (let gi = 0; gi < nPed; gi++) {
        const pz = -0.5 * (nPed - 1) * spPed + gi * spPed;
        if (Math.abs(pz) + 0.5 * pedW <= 0.5 * Wpt + 0.05) {
          addConcBox(rg, Math.min(pedL, Wpc - 0.1), pedH, pedW, 0, Dc + Hp + Hpc + 0.5 * pedH, pz, concMat);
        }
      }
      const totH = Dc + Hp + Hpc;
      threeCtx.target.set(0, 0.5 * (totH - LpVis * 0.5), 0);
      idealRadius = Math.max(13.5, Math.max(Wy, totH + LpVis) * 1.18);
    };

    // Helper: Exact Shared Pile + Pile Cap + Wall Abutment + Solid Return Walls + Dirt Wall (`AB-02+PF-01`)
    const addNativePileAbutmentConcrete3D = cd => {
      const Lx = (cd.L_pcap_LL || 8700) / 1000, Wy = (cd.W_pcap_TT || 12300) / 1000, Dc = (cd.D_pcap || 1800) / 1000;
      const Dp = (cd.D_pile || 1200) / 1000, Sp = (cd.S_pile || 3600) / 1000, ep = (cd.e_pile || 750) / 1000;
      const Npx = Math.max(2, Math.round(cd.N_px || 3)), Npy = Math.max(2, Math.round(cd.N_py || 4));
      const LpVis = (cd.L_pile_vis || 4500) / 1000;
      const Ts = (cd.T_stem || 1200) / 1000, Hs = (cd.H_stem || 5200) / 1000, Wa = (cd.W_abut || 11850) / 1000;
      const Wc = (cd.W_cap || 1650) / 1000, Hc = (cd.H_cap || 600) / 1000, Hbev = (cd.H_cap_bevel || 300) / 1000;
      const Td = (cd.T_dirt || 300) / 1000, Hd = (cd.H_dirt || 2150) / 1000;
      const Tr = (cd.T_ret || 500) / 1000, Lr = (cd.L_ret || 3750) / 1000;
      const cbP = (cd.corbel_proj || 200) / 1000, cbH = (cd.corbel_h || 300) / 1000;
      // 1. Bored Piles (-LpVis .. 0)
      for (let ix = 0; ix < Npx; ix++) {
        const px = -0.5 * Lx + ep + ix * Sp;
        for (let iy = 0; iy < Npy; iy++) {
          const pz = -0.5 * Wy + ep + iy * Sp;
          addConcMesh(new THREE.CylinderGeometry(Dp * 0.5, Dp * 0.5, LpVis, 24), px, -0.5 * LpVis, pz, false);
        }
      }
      // 2. Pile Cap (0 .. Dc)
      addConcBox(rg, Lx, Dc, Wy, 0, 0.5 * Dc, 0, concMat);
      // 3. Wall Stem + Flared Abutment Cap + Dirt Wall + Approach Corbel (extruded across Wa)
      const abSh = new THREE.Shape();
      abSh.moveTo(-0.5 * Ts, Dc);
      abSh.lineTo(0.5 * Ts, Dc);
      abSh.lineTo(0.5 * Ts, Dc + Hs);
      abSh.lineTo(0.5 * Wc, Dc + Hs + Hbev);
      abSh.lineTo(0.5 * Wc, Dc + Hs + Hc);
      abSh.lineTo(-0.5 * Wc + Td, Dc + Hs + Hc);
      abSh.lineTo(-0.5 * Wc + Td, Dc + Hs + Hc + Hd);
      abSh.lineTo(-0.5 * Wc, Dc + Hs + Hc + Hd);
      abSh.lineTo(-0.5 * Wc, Dc + Hs + Hc + Hd - 0.30);
      abSh.lineTo(-0.5 * Wc - cbP, Dc + Hs + Hc + Hd - 0.30);
      abSh.lineTo(-0.5 * Wc - cbP, Dc + Hs + Hc + Hd - 0.30 - cbH);
      abSh.lineTo(-0.5 * Wc, Dc + Hs + Hc + Hd - 0.30 - cbH - cbP);
      abSh.lineTo(-0.5 * Wc, Dc + Hs + Hbev);
      abSh.lineTo(-0.5 * Ts, Dc + Hs);
      abSh.closePath();
      const abGeo = new THREE.ExtrudeGeometry(abSh, { depth: Wa, bevelEnabled: false });
      abGeo.translate(0, 0, -0.5 * Wa);
      addConcMesh(abGeo, 0, 0, 0, true);
      // 4. Solid Parallel Return Walls on BOTH ends + 450x450 Corner Haunches (matching Bars 24..29 1:1!)
      const rwH = Hs + Hc + Hd;
      const rwLen = Math.min(Lr, Math.max(1.5, 0.5 * Lx - 0.5 * Ts));
      [-1, 1].forEach(side => {
        const zCtr = side * (0.5 * Wa - 0.5 * Tr);
        addConcBox(rg, rwLen, rwH, Tr, -0.5 * Ts - 0.5 * rwLen, Dc + 0.5 * rwH, zCtr, concMat);
        // 450x450 Corner Haunch between stem earth face (-Ts/2) and return wall inner face
        const zIn = side * (0.5 * Wa - Tr);
        const hSh = new THREE.Shape();
        hSh.moveTo(-0.5 * Ts, -zIn);
        hSh.lineTo(-0.5 * Ts - 0.45, -zIn);
        hSh.lineTo(-0.5 * Ts, -(zIn - side * 0.45));
        hSh.closePath();
        const hGeo = new THREE.ExtrudeGeometry(hSh, { depth: rwH, bevelEnabled: false });
        hGeo.rotateX(-Math.PI / 2);
        hGeo.translate(0, Dc, 0);
        addConcMesh(hGeo, 0, 0, 0, true);
      });
      const totH = Dc + Hs + Hc + Hd;
      threeCtx.target.set(-0.8, 0.5 * (totH - LpVis * 0.4), 0);
      idealRadius = Math.max(15.5, Math.max(Wy, Lx, totH + LpVis) * 1.15);
    };

    // 1. Build crisp semi-transparent 3D Concrete Envelopes (Imported Custom 3D .LSP Shape OR Built-in Bridge Components!)
    if (Array.isArray(state.customShape3D) && state.customShape3D.length > 0) {
      let minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9, minZ = 1e9, maxZ = -1e9;
      const trackPt = (tx, ty, tz) => {
        if (tx < minX) minX = tx; if (tx > maxX) maxX = tx;
        if (ty < minY) minY = ty; if (ty > maxY) maxY = ty;
        if (tz < minZ) minZ = tz; if (tz > maxZ) maxZ = tz;
      };
      state.customShape3D.forEach(s => {
        const t = String(s.type || "BOX").toUpperCase();
        if (t === "BOX") {
          const x0 = Number(s.x0 || 0) / 1000, x1 = Number(s.x1 || 0) / 1000;
          const y0 = Number(s.y0 || 0) / 1000, y1 = Number(s.y1 || 0) / 1000;
          const z0 = Number(s.z0 || 0) / 1000, z1 = Number(s.z1 || 0) / 1000;
          addConcBox(rg, Math.max(0.02, Math.abs(x1 - x0)), Math.max(0.02, Math.abs(z1 - z0)), Math.max(0.02, Math.abs(y1 - y0)), 0.5 * (x0 + x1), 0.5 * (z0 + z1), 0.5 * (y0 + y1), concMat);
          trackPt(x0, z0, y0); trackPt(x1, z1, y1);
        } else if (t === "EXTRUDE_Y" && Array.isArray(s.profile) && s.profile.length >= 3) {
          const y0 = Number(s.y0 || 0) / 1000, y1 = Number(s.y1 || 0) / 1000;
          const sh = new THREE.Shape();
          s.profile.forEach((pt, idx) => {
            const px = Number(pt[0] || 0) / 1000, pz = Number(pt[1] || 0) / 1000;
            if (idx === 0) sh.moveTo(px, pz); else sh.lineTo(px, pz);
            trackPt(px, pz, y0); trackPt(px, pz, y1);
          });
          sh.closePath();
          const ex = new THREE.ExtrudeGeometry(sh, { depth: Math.max(0.02, Math.abs(y1 - y0)), bevelEnabled: false });
          ex.translate(0, 0, Math.min(y0, y1));
          addConcMesh(ex, 0, 0, 0, true);
        } else if (t === "EXTRUDE_X" && Array.isArray(s.profile) && s.profile.length >= 3) {
          const x0 = Number(s.x0 || 0) / 1000, x1 = Number(s.x1 || 0) / 1000;
          const sh = new THREE.Shape();
          s.profile.forEach((pt, idx) => {
            const py = Number(pt[0] || 0) / 1000, pz = Number(pt[1] || 0) / 1000;
            if (idx === 0) sh.moveTo(py, pz); else sh.lineTo(py, pz);
            trackPt(x0, pz, py); trackPt(x1, pz, py);
          });
          sh.closePath();
          const ex = new THREE.ExtrudeGeometry(sh, { depth: Math.max(0.02, Math.abs(x1 - x0)), bevelEnabled: false });
          ex.rotateY(-Math.PI / 2);
          ex.translate(Math.max(x0, x1), 0, 0);
          addConcMesh(ex, 0, 0, 0, true);
        } else if (t === "EXTRUDE_Z" && Array.isArray(s.profile) && s.profile.length >= 3) {
          const z0 = Number(s.z0 || 0) / 1000, z1 = Number(s.z1 || 0) / 1000;
          const sh = new THREE.Shape();
          s.profile.forEach((pt, idx) => {
            const px = Number(pt[0] || 0) / 1000, py = Number(pt[1] || 0) / 1000;
            if (idx === 0) sh.moveTo(px, py); else sh.lineTo(px, py);
            trackPt(px, z0, py); trackPt(px, z1, py);
          });
          sh.closePath();
          const ex = new THREE.ExtrudeGeometry(sh, { depth: Math.max(0.02, Math.abs(z1 - z0)), bevelEnabled: false });
          ex.rotateX(-Math.PI / 2);
          ex.translate(0, Math.min(z0, z1), 0);
          addConcMesh(ex, 0, 0, 0, true);
        } else if (t === "CYLINDER" || t === "ANNULAR_CYL") {
          const cx = Number(s.cx || 0) / 1000, cy = Number(s.cy || 0) / 1000;
          const z0 = Number(s.z0 || 0) / 1000, z1 = Number(s.z1 || 0) / 1000;
          const rad = Number(s.radius || s.r_out || 500) / 1000;
          const h = Math.max(0.05, Math.abs(z1 - z0));
          addConcMesh(new THREE.CylinderGeometry(rad, rad, h, Number(s.segs || 24)), cx, 0.5 * (z0 + z1), cy, false);
          trackPt(cx - rad, z0, cy - rad); trackPt(cx + rad, z1, cy + rad);
        }
      });
      if (maxX > minX) {
        threeCtx.target.set(0.5 * (minX + maxX), 0.5 * (minY + maxY), 0.5 * (minZ + maxZ));
        idealRadius = Math.max(6.0, Math.hypot(maxX - minX, maxY - minY, maxZ - minZ) * 1.15);
      }
    } else if (isNativePilePier && (cid === "pier_rect" || cid === "pier_cap" || cid === "pile_cap" || cid === "pile_pier")) {
      addNativePilePierConcrete3D(cDims);
    } else if (cid === "pier_rect") {
      const bx = (p.bx || 1400) / 1000, by = (p.by || 1000) / 1000, hz = (p.hz || 6000) / 1000;
      const rawCw3 = String(p.pier_wall_cutwater || p.pierWallCutwater || p.cutwater || "none").trim().toLowerCase();
      const cw3 = (rawCw3.includes("semi") || rawCw3.includes("round") || rawCw3.includes("circ") || rawCw3.includes("cutwater"))
        ? "semicircular"
        : ((rawCw3.includes("point") || rawCw3.includes("tri") || rawCw3.includes("60") || rawCw3.includes("prow")) ? "pointed" : "none");
      if (cw3 === "semicircular" || cw3 === "pointed") {
        const longIsX = bx >= by;
        const lConc = Math.max(bx, by), tConc = Math.min(bx, by), rConc = 0.5 * tConc;
        const to2D = (u, v) => (longIsX ? [u, v] : [v, u]);
        const pts2 = [];
        if (cw3 === "semicircular") {
          const uBodyHalf = Math.max(0, 0.5 * lConc - rConc);
          const nArc = 16;
          for (let k = 0; k <= nArc; k++) {
            const th = -0.5 * Math.PI + (k * Math.PI) / nArc;
            pts2.push(to2D(uBodyHalf + rConc * Math.cos(th), rConc * Math.sin(th)));
          }
          for (let k = 0; k <= nArc; k++) {
            const th = 0.5 * Math.PI + (k * Math.PI) / nArc;
            pts2.push(to2D(-uBodyHalf + rConc * Math.cos(th), rConc * Math.sin(th)));
          }
        } else {
          const noseConc = Math.min(0.45 * lConc, rConc * 1.7320508075688772);
          const hwConc = Math.max(0, 0.5 * lConc - noseConc);
          [
            [hwConc, -rConc],
            [0.5 * lConc, 0],
            [hwConc, rConc],
            [-hwConc, rConc],
            [-0.5 * lConc, 0],
            [-hwConc, -rConc],
          ].forEach(([u, v]) => pts2.push(to2D(u, v)));
        }
        const cwShape = new THREE.Shape();
        pts2.forEach(([sx, sy], idx) => {
          if (idx === 0) cwShape.moveTo(sx, sy);
          else cwShape.lineTo(sx, sy);
        });
        cwShape.closePath();
        const cwGeo = new THREE.ExtrudeGeometry(cwShape, { depth: hz, bevelEnabled: false });
        cwGeo.rotateX(-Math.PI / 2);
        addConcMesh(cwGeo, 0, 0, 0, true);
      } else {
        addConcBox(rg, bx, hz, by, 0, hz / 2, 0, concMat);
      }
      threeCtx.target.set(0, hz / 2, 0);
      idealRadius = Math.max(6.5, Math.max(bx, by, hz) * 1.35);
    } else if (cid === "pier_circ") {
      const r = p.dia / 2000, hz = p.hz / 1000;
      addConcMesh(new THREE.CylinderGeometry(r, r, hz, 32), 0, hz / 2, 0, false);
      threeCtx.target.set(0, hz / 2, 0);
      idealRadius = Math.max(6.5, hz * 1.45);
    } else if (cid === "tbeam_3g") {
      // K-221: Authentic 3-Zone Precast RCC Bulb-T Girders (Solid End-Block -> Taper -> Bulb-T) + Composite Deck Slab + NJ Crash Barriers!
      // Matches 002 Dimension Details.dxf & build_tbeam_3d_rebar_cage 1:1 with ZERO bars outside concrete!
      const W = ((usedNative3D && cDims.deck_w) || p.deckW || 8500) / 1000;
      const st = ((usedNative3D && cDims.deck_t) || p.slabT || 210) / 1000;
      const Dg = usedNative3D && cDims.D_girder
        ? cDims.D_girder / 1000
        : Math.max(0.75, ((p.girderD || 1600) / 1000) - st);
      const Dtot = Dg + st;
      const wb = ((usedNative3D && cDims.bw_mid) || p.webB || 300) / 1000;
      const bulbW = ((usedNative3D && cDims.bw_bulb) || Math.max(550, wb * 1000 + 325)) / 1000;
      const topFw = ((usedNative3D && cDims.bf_top) || Math.max(800, bulbW * 1000 + 150)) / 1000;
      const L_full = Math.max(1.0, ((usedNative3D && cDims.L_girder) || p.span || 18000) / 1000);
      const L = Math.min(L_full, 15.0);
      spanVisScale = L / L_full;
      const ebLen = Math.min(((usedNative3D && cDims.L_end_solid) || 1778) / 1000, 0.22 * L_full) * spanVisScale;
      const tapLen = Math.min(((usedNative3D && cDims.L_taper) || 975) / 1000, 0.18 * L_full) * spanVisScale;
      const hbV = ((usedNative3D && cDims.h_bulb_vert) || 250) / 1000;
      const hbS = ((usedNative3D && cDims.h_bulb_splay) || 150) / 1000;
      const tTop = ((usedNative3D && cDims.t_top_avg) || 150) / 1000;
      const hTh = ((usedNative3D && cDims.h_top_haunch) || 100) / 1000;
      const nG = Math.max(2, Math.round((usedNative3D && cDims.n_girders) || p.nGirders || 4));
      const gxs = (usedNative3D && Array.isArray(cDims.girder_xs) && cDims.girder_xs.length >= 2)
        ? cDims.girder_xs.map(v => Number(v) / 1000)
        : Array.from({ length: nG }, (_, i) => {
            const sp = (W - 1.6) / Math.max(1, nG - 1);
            return -0.5 * (nG - 1) * sp + i * sp;
          });
      // 1. All nG 3-Zone Bulb-T Precast Concrete Girders (Y = 0 .. Dg)
      gxs.forEach(gx => {
        add3ZoneBulbGirder3D(gx, L, ebLen, tapLen, Dg, topFw, wb, bulbW, hbV, hbV + hbS, Dg - tTop, Dg - tTop - hTh);
      });
      // 2. Composite Cast-in-Situ Deck Slab (Y = Dg .. Dg + st) + IRC:5 New Jersey Crash Barriers
      addConcBox(rg, W, st, L, 0, Dg + 0.5 * st, 0, concMat);
      const cbW_tb = ((usedNative3D && cDims.cb_w) || 450) / 1000;
      addCrashBarriers3D(W, Dtot, L, cbW_tb, 0.90);
      threeCtx.target.set(0, Dtot * 0.5 + 0.15, 0);
      idealRadius = Math.max(11.5, Math.max(W, L) * 1.15);
    } else if (cid === "composite_steel_girder") {
      // K-221: Authentic Welded Steel Plate I-Girders + End XG + K-Bracing + Composite RCC Deck Slab + NJ Crash Barriers!
      const W = ((usedNative3D && cDims.deck_w) || p.deckW || 11850) / 1000;
      const Ds = ((usedNative3D && cDims.D_steel) || p.girderD || 2100) / 1000;
      const st = ((usedNative3D && cDims.deck_t) || p.slabT || 250) / 1000;
      const Dtot = Ds + st;
      const L_full = Math.max(1.0, ((usedNative3D && cDims.L_slab) || p.span || 36000) / 1000);
      const L = Math.min(L_full, 15.0);
      spanVisScale = L / L_full;
      const bfT = ((usedNative3D && cDims.bf_top) || 500) / 1000;
      const tfT = ((usedNative3D && cDims.tf_top) || 25) / 1000;
      const bfB = ((usedNative3D && cDims.bf_bot) || 600) / 1000;
      const tfB = ((usedNative3D && cDims.tf_bot) || 32) / 1000;
      const twS = ((usedNative3D && cDims.tw) || 16) / 1000;
      const hWeb = Math.max(0.4, Ds - tfT - tfB);
      const nG = Math.max(2, Math.round((usedNative3D && cDims.n_girders) || p.nGirders || 4));
      const gxs = (usedNative3D && Array.isArray(cDims.girder_xs) && cDims.girder_xs.length >= 2)
        ? cDims.girder_xs.map(v => Number(v) / 1000)
        : Array.from({ length: nG }, (_, i) => {
            const sp = (W - 1.9) / Math.max(1, nG - 1);
            return -0.5 * (nG - 1) * sp + i * sp;
          });
      const steelPlateMat = new THREE.MeshStandardMaterial({
        color: 0x3b82f6,
        transparent: true,
        opacity: Math.max(0.32, Math.min(0.68, effOpac + 0.18)),
        metalness: 0.55,
        roughness: 0.35,
      });
      const addSteelBox = (sx, sy, sz, x, y, z) => {
        const g = new THREE.BoxGeometry(sx, sy, sz);
        const m = new THREE.Mesh(g, steelPlateMat);
        m.position.set(x, y, z);
        m.userData = { kind: "concrete" };
        rg.add(m);
        const ed = new THREE.LineSegments(new THREE.EdgesGeometry(g), new THREE.LineBasicMaterial({ color: 0x60a5fa, transparent: true, opacity: 0.6 }));
        ed.position.set(x, y, z);
        ed.userData = { kind: "conc_edge" };
        rg.add(ed);
      };
      const brgOff = (((usedNative3D && cDims.brg_to_exp) || 500) - 0.5 * ((usedNative3D && cDims.exp_gap) || 50)) / 1000 * spanVisScale;
      const LsteelVis = Math.max(1.0, L - 2 * brgOff);
      gxs.forEach(gx => {
        addSteelBox(bfB, tfB, LsteelVis, gx, 0.5 * tfB, 0);
        addSteelBox(twS, hWeb, LsteelVis, gx, tfB + 0.5 * hWeb, 0);
        addSteelBox(bfT, tfT, LsteelVis, gx, Ds - 0.5 * tfT, 0);
      });
      // Composite RCC Deck Slab (Y = Ds .. Dtot) + IRC:5 NJ Crash Barriers
      addConcBox(rg, W, st, L, 0, Ds + 0.5 * st, 0, concMat);
      const cbW_cs = ((usedNative3D && cDims.cb_w) || 500) / 1000;
      addCrashBarriers3D(W, Dtot, L, cbW_cs, 0.90);
      threeCtx.target.set(0, Dtot * 0.55, 0);
      idealRadius = Math.max(12.5, Math.max(W, L) * 1.15);
    } else if (cid === "box_2cell") {
      // True nCells RCC Box Culvert with 45° Internal Corner Haunches (300x300mm, HRRDA_GAD2.dxf)
      const nC = Math.max(1, Math.min(4, Math.round(p.nCells || 2)));
      const cw = p.cellW / 1000, ch = p.cellH / 1000, wt = p.wallT / 1000;
      const L_full = Math.max(1.0, (p.barrel || p.barrelL || 12000) / 1000);
      const L = Math.min(L_full, 8.0);
      spanVisScale = L / L_full;
      const W = nC * cw + (nC + 1) * wt, H = ch + 2 * wt;
      const hn = Math.min(0.30, 0.12 * cw);
      const bxShape = new THREE.Shape();
      bxShape.moveTo(-W / 2, 0); bxShape.lineTo(W / 2, 0); bxShape.lineTo(W / 2, H); bxShape.lineTo(-W / 2, H); bxShape.closePath();
      for (let c = 0; c < nC; c++) {
        const vx0 = -W / 2 + wt + c * (cw + wt), vx1 = vx0 + cw;
        const hole = new THREE.Path();
        hole.moveTo(vx0 + hn, wt);
        hole.lineTo(vx1 - hn, wt);
        hole.lineTo(vx1, wt + hn);
        hole.lineTo(vx1, wt + ch - hn);
        hole.lineTo(vx1 - hn, wt + ch);
        hole.lineTo(vx0 + hn, wt + ch);
        hole.lineTo(vx0, wt + ch - hn);
        hole.lineTo(vx0, wt + hn);
        hole.closePath();
        bxShape.holes.push(hole);
      }
      const bxGeo = new THREE.ExtrudeGeometry(bxShape, { depth: L, bevelEnabled: false });
      bxGeo.translate(0, 0, -L / 2);
      addConcMesh(bxGeo, 0, 0, 0, true);
      threeCtx.target.set(0, H / 2, 0);
      idealRadius = Math.max(11.5, W * 1.25);
    } else if (cid === "pier_cap") {
      // K-258: True flat / chamfered / curved / stepped pier cap concrete matching rebar_spray_engine.js 1:1!
      const L = (p.capL || 8500) / 1000, W = (p.capW || 2100) / 1000, D = (p.capD || 1600) / 1000;
      const stepH = Math.max(0, Number(p.capStepH || 0) / 1000);
      const isStepped = stepH > 0.01;
      const isLeftStep = String(p.stepSide || "right").trim().toLowerCase() === "left";
      const rawProf3 = String(p.pier_cap_profile || p.pierCapProfile || "").trim().toLowerCase();
      const rawPt3 = String(p.pier_type || p.pierType || "").trim().toLowerCase();
      const capProf3 = rawProf3 === "flat"
        ? "flat"
        : ((rawProf3 === "curved" || rawProf3 === "hammer")
          ? (rawPt3 === "wall" ? "flat" : "curved")
          : (rawProf3 === "chamfered"
            ? (rawPt3 === "wall" ? "flat" : "chamfered")
            : (rawPt3 === "wall" ? "flat" : "chamfered")));
      const dTip = Math.max(0.75, 0.52 * D), rHalf = 0.22 * L;
      const makeCapShape = topY => {
        const sh = new THREE.Shape();
        sh.moveTo(-L / 2, topY);
        sh.lineTo(L / 2, topY);
        if (capProf3 === "flat") {
          sh.lineTo(L / 2, 0);
          sh.lineTo(-L / 2, 0);
        } else if (capProf3 === "curved") {
          const nCurve = 12;
          for (let k = 0; k <= nCurve; k++) {
            const frac = 1 - k / nCurve;
            const x = rHalf + frac * (0.5 * L - rHalf);
            const ySof = Math.sqrt(Math.max(0, 1 - (1 - frac) * (1 - frac))) * (D - dTip);
            sh.lineTo(x, ySof);
          }
          sh.lineTo(-rHalf, 0);
          for (let k = 1; k <= nCurve; k++) {
            const frac = k / nCurve;
            const x = -(rHalf + frac * (0.5 * L - rHalf));
            const ySof = Math.sqrt(Math.max(0, 1 - (1 - frac) * (1 - frac))) * (D - dTip);
            sh.lineTo(x, ySof);
          }
        } else {
          sh.lineTo(L / 2, D - dTip);
          sh.lineTo(rHalf, 0);
          sh.lineTo(-rHalf, 0);
          sh.lineTo(-L / 2, D - dTip);
        }
        sh.closePath();
        return sh;
      };
      if (isStepped) {
        const lowGeo = new THREE.ExtrudeGeometry(makeCapShape(D), { depth: W * 0.5, bevelEnabled: false });
        lowGeo.translate(0, 0, isLeftStep ? 0 : -W * 0.5);
        addConcMesh(lowGeo, 0, 0, 0, true);
        const hiGeo = new THREE.ExtrudeGeometry(makeCapShape(D + stepH), { depth: W * 0.5, bevelEnabled: false });
        hiGeo.translate(0, 0, isLeftStep ? -W * 0.5 : 0);
        addConcMesh(hiGeo, 0, 0, 0, true);
      } else {
        const exGeo = new THREE.ExtrudeGeometry(makeCapShape(D), { depth: W, bevelEnabled: false });
        exGeo.translate(0, 0, -W / 2);
        addConcMesh(exGeo, 0, 0, 0, true);
      }
      // Bearing Pedestals (single row or twin stepped rows matching rebar_spray_engine.js 1:1!)
      const nPed = L >= 7.5 ? 4 : 3;
      const pedW = Math.max(0.25, Number(p.pedW || 650) / 1000);
      const pedHL = Math.max(0.12, Number(p.pedHL != null ? p.pedHL : (p.pedH || 250)) / 1000);
      const pedHR = Math.max(0.12, Number(p.pedHR != null ? p.pedHR : (p.pedH || 250)) / 1000);
      const twinOffM = Math.max(0, Number(p.pierTwinOff || 0) / 1000);
      const spPed = (L - 1.5) / Math.max(1, nPed - 1);
      if (isStepped || twinOffM > 0.01) {
        const pedL = Math.min(0.60, Math.max(0.28, 0.44 * W - 0.12));
        let effTwin = twinOffM > 0.01 ? twinOffM : Math.min(0.28 * W, Math.max(0.35, 0.25 * W));
        effTwin = Math.min(effTwin, Math.max(0.5 * pedL + 0.04, 0.5 * W - 0.5 * pedL - 0.06));
        const dLeft = isLeftStep ? (D + stepH) : D;
        const dRight = isLeftStep ? D : (D + stepH);
        for (let pi = 0; pi < nPed; pi++) {
          const px = -0.5 * (nPed - 1) * spPed + pi * spPed;
          addConcBox(rg, pedW, pedHL, pedL, px, dLeft + pedHL / 2, -effTwin, concMat);
          addConcBox(rg, pedW, pedHR, pedL, px, dRight + pedHR / 2, +effTwin, concMat);
        }
      } else {
        const pedL = Math.min(0.65, W * 0.34);
        for (let pi = 0; pi < nPed; pi++) {
          const px = -0.5 * (nPed - 1) * spPed + pi * spPed;
          addConcBox(rg, pedW, pedHL, pedL, px, D + pedHL / 2, 0, concMat);
        }
      }
      threeCtx.target.set(0, (D + stepH * 0.5) / 2 + 0.1, 0);
      idealRadius = Math.max(8.5, L * 1.15);
    } else if (cid === "pile_cap") {
      // K-258: Exact multi-pile grid at 3.0*Dp (3600 mm c/c for Dp=1200), 150 mm outer edge & 75 mm pile embedment!
      const lx = (p.pcX || 5100) / 1000, ly = (p.pcY || 5100) / 1000, d = (p.pcD || 1800) / 1000, dp = (p.pileDia || 1200) / 1000;
      const pLen = pLenPileCap;
      addConcBox(rg, lx, d, ly, 0, pLen + d / 2, 0, concMat);
      let pileCentersM = [];
      if (Array.isArray(p.pileCentersMm) && p.pileCentersMm.length) {
        pileCentersM = p.pileCentersMm.map(c => [Number(c[0]) / 1000, Number(c[1]) / 1000]);
      } else if (Number(p.nLong) >= 1 || Number(p.nTrans) >= 1) {
        const nL = Math.max(1, Math.round(Number(p.nLong || 2)));
        const nT = Math.max(1, Math.round(Number(p.nTrans || 2)));
        const ovhM = Math.max(0.15, Number(p.ovhMm || p.pileOvhMm || 150) / 1000);
        const edgeM = 0.5 * dp + ovhM;
        const pLm = nL > 1 ? Math.min(Number(p.pitchLongMm || (3.0 * dp * 1000)) / 1000, Math.max(dp, (lx - 2 * edgeM) / (nL - 1))) : 0;
        const pTm = nT > 1 ? Math.min(Number(p.pitchTransMm || (3.0 * dp * 1000)) / 1000, Math.max(dp, (ly - 2 * edgeM) / (nT - 1))) : 0;
        for (let ix = 0; ix < nL; ix++) {
          const px = nL > 1 ? (ix - (nL - 1) / 2) * pLm : 0;
          for (let iy = 0; iy < nT; iy++) {
            const pz = nT > 1 ? (iy - (nT - 1) / 2) * pTm : 0;
            pileCentersM.push([px, pz]);
          }
        }
      } else {
        const ovhM = Math.max(0.15, Number(p.ovhMm || p.pileOvhMm || 150) / 1000);
        const edgeM = 0.5 * dp + ovhM;
        const pOffX = Math.max(0, Math.min(1.5 * dp, lx / 2 - edgeM));
        const pOffZ = Math.max(0, Math.min(1.5 * dp, ly / 2 - edgeM));
        const xs = pOffX < 0.65 * dp ? [0] : [-pOffX, +pOffX];
        const zs = pOffZ < 0.65 * dp ? [0] : [-pOffZ, +pOffZ];
        zs.forEach(pz => xs.forEach(px => pileCentersM.push([px, pz])));
      }
      const embedM = 0.075; // IRC:78 75 mm concrete pile embedment into pile-cap soffit
      pileCentersM.forEach(([px, pz]) => {
        addConcMesh(new THREE.CylinderGeometry(dp / 2, dp / 2, pLen + embedM, 24), px, (pLen + embedM) / 2, pz, false);
      });
      threeCtx.target.set(0, pLen * 0.75, 0);
      idealRadius = Math.max(9.5, Math.max(lx, ly) * 1.6);
    } else if (cid === "abutment" && isNativePileAbut) {
      addNativePileAbutmentConcrete3D(cDims);
    } else if (cid === "abutment") {
      const hasSub01 = Boolean(p.hasSub01Details || usedNative3D);
      const L = ((usedNative3D && cDims.deck_w) || p.abL || 8500) / 1000;
      const H = ((usedNative3D && cDims.H_shaft_clr) || p.abH || 5000) / 1000;
      const T = ((usedNative3D && cDims.ab_t) || p.abT || 1000) / 1000;
      const capH = ((usedNative3D && cDims.cap_d) || p.capH || (hasSub01 ? 600 : 900)) / 1000;
      const dwH = ((usedNative3D && cDims.H_dw) || p.dirtWallH || (hasSub01 ? 2520 : 1800)) / 1000;
      const dwT = ((usedNative3D && cDims.dw_t) || p.dirtWallT || (hasSub01 ? 300 : 350)) / 1000;
      const corbB = ((usedNative3D && cDims.cap_back_proj) || p.corbB || (hasSub01 ? 900 : 420)) / 1000;
      const frontP = ((usedNative3D && cDims.cap_front_proj) || p.frontProj || (hasSub01 ? 100 : 150)) / 1000;
      const yCapMid = H + (hasSub01 ? 0.35 : 0.5) * capH;
      const rearHaunchX = hasSub01 ? Math.min(0.57, Math.max(0.15, corbB - dwT)) : 0;
      const rearHaunchZ = hasSub01 ? 0.60 : 0;
      const shape = new THREE.Shape();
      if (hasSub01) {
        // Exact SUB01 SECTION A-A: Rectangular cap + 570x600 triangular rear under-cap haunch + Dirt Wall + 300x300 Approach Bracket
        shape.moveTo(0, 0); shape.lineTo(T, 0); shape.lineTo(T, H); shape.lineTo(T + frontP, H);
        shape.lineTo(T + frontP, H + capH); shape.lineTo(-corbB + dwT, H + capH); shape.lineTo(-corbB + dwT, H + capH + dwH);
        shape.lineTo(-corbB, H + capH + dwH); shape.lineTo(-corbB, H + capH + dwH - 0.30);
        shape.lineTo(-corbB - 0.30, H + capH + dwH - 0.30); shape.lineTo(-corbB - 0.30, H + capH + dwH - 0.60);
        shape.lineTo(-corbB, H + capH + dwH - 0.90); shape.lineTo(-corbB, H);
        shape.lineTo(-rearHaunchX, H); shape.lineTo(0, Math.max(0.2, H - rearHaunchZ)); shape.closePath();
      } else {
        shape.moveTo(0, 0); shape.lineTo(T, 0); shape.lineTo(T, H); shape.lineTo(T + frontP, yCapMid);
        shape.lineTo(T + frontP, H + capH); shape.lineTo(-corbB + dwT, H + capH); shape.lineTo(-corbB + dwT, H + capH + dwH);
        shape.lineTo(-corbB, H + capH + dwH); shape.lineTo(-corbB, H + capH + dwH - 0.30);
        shape.lineTo(-corbB - 0.30, H + capH + dwH - 0.30); shape.lineTo(-corbB - 0.30, H + capH + dwH - 0.60);
        shape.lineTo(-corbB, H + capH + dwH - 0.90); shape.lineTo(-corbB, yCapMid); shape.lineTo(0, H); shape.closePath();
      }
      const exGeo = new THREE.ExtrudeGeometry(shape, { depth: L, bevelEnabled: false });
      exGeo.translate(-T / 2, 0, -L / 2);
      addConcMesh(exGeo, 0, 0, 0, true);
      if (hasSub01) {
        // K-214: Also draw translucent Sloped Open Raft Footing concrete envelope beneath Z=0 so ALL 55/55 marks (f1..f7) sit strictly inside concrete!
        const lToeM = Number((usedNative3D && cDims.L_toe) || p.toeL || 2500) / 1000;
        const lHeelM = Number((usedNative3D && cDims.L_heel) || p.returnWallL || 9000) / 1000;
        const fmM = Number((usedNative3D && cDims.ftg_d_max) || p.ftD || 2000) / 1000;
        const feM = Number((usedNative3D && cDims.ftg_d_edge) || p.edgeD || 1000) / 1000;
        const ftgSh = new THREE.Shape();
        // Studio X: +X = Front/Toe, -X = Back/Heel; Y = vertical (0 at Shaft Base -> -fmM at Founding Level)
        ftgSh.moveTo(0.5 * T + lToeM, -fmM);
        ftgSh.lineTo(-0.5 * T - lHeelM, -fmM);
        ftgSh.lineTo(-0.5 * T - lHeelM, -(fmM - feM));
        ftgSh.lineTo(-0.5 * T, 0);
        ftgSh.lineTo(0.5 * T, 0);
        ftgSh.lineTo(0.5 * T + lToeM, -(fmM - feM));
        ftgSh.closePath();
        const ftgGeo = new THREE.ExtrudeGeometry(ftgSh, { depth: L, bevelEnabled: false });
        ftgGeo.translate(0, 0, -0.5 * L);
        addConcMesh(ftgGeo, 0, 0, 0, true);
        // Exact SUB01 v3: 3 Bearing Pedestals (210/285/210) + Live 3D Bearings (POT-PTFE / Elastomeric / Spherical) = 350/425/350 mm!
        const spG = Math.min(3.0, (L - 2.0) / 2);
        const xBrg = 0.5 * T + frontP - 0.65; // 650mm from front nose
        const _pBrgObj = (typeof P !== "undefined" && P) ? P : (typeof window !== "undefined" ? window.P : null);
        const liveBrgRaw = String((_pBrgObj && _pBrgObj.brgType) || p.brgType || "auto").toLowerCase();
        const activeBrgKind = liveBrgRaw === "elastomeric" ? "elastomeric" : (liveBrgRaw === "spherical" ? "spherical" : "pot_ptfe");
        const brgH_m = activeBrgKind === "elastomeric" ? 0.08 : (activeBrgKind === "spherical" ? 0.19 : 0.14);
        const steelMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.65, roughness: 0.32 });
        const neoMat = new THREE.MeshStandardMaterial({ color: 0x111827, metalness: 0.15, roughness: 0.72 });
        const bronzeMat = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.60, roughness: 0.28 });
        const elPadMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.10, roughness: 0.65 });
        const jackMat = new THREE.MeshStandardMaterial({ color: 0xc026d3, metalness: 0.20, roughness: 0.55 });
        [[-spG, 0.350], [0, 0.425], [spG, 0.350]].forEach(([zPed, hTot]) => {
          const hpConc = Math.max(0.15, hTot - brgH_m);
          addConcBox(rg, 0.90, hpConc, 0.90, xBrg, H + capH + 0.5 * hpConc, zPed, concMat);
          const yPedTop = H + capH + hpConc;
          if (activeBrgKind === "elastomeric") {
            addConcBox(rg, 0.52, 0.015, 0.36, xBrg, yPedTop + 0.0075, zPed, steelMat);
            addConcBox(rg, 0.50, brgH_m - 0.015, 0.32, xBrg, yPedTop + 0.015 + 0.5 * (brgH_m - 0.015), zPed, neoMat);
          } else if (activeBrgKind === "spherical") {
            addConcBox(rg, 0.66, 0.035, 0.66, xBrg, yPedTop + 0.0175, zPed, steelMat);
            const calMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, brgH_m - 0.07, 24), bronzeMat);
            calMesh.position.set(xBrg, yPedTop + 0.035 + 0.5 * (brgH_m - 0.07), zPed);
            rg.add(calMesh);
            addConcBox(rg, 0.66, 0.035, 0.66, xBrg, yPedTop + brgH_m - 0.0175, zPed, steelMat);
          } else {
            addConcBox(rg, 0.60, 0.030, 0.60, xBrg, yPedTop + 0.015, zPed, steelMat);
            const potMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, brgH_m - 0.06, 22), steelMat);
            potMesh.position.set(xBrg, yPedTop + 0.030 + 0.5 * (brgH_m - 0.06), zPed);
            rg.add(potMesh);
            addConcBox(rg, 0.60, 0.030, 0.60, xBrg, yPedTop + brgH_m - 0.015, zPed, steelMat);
          }
        });
        // 2 Longitudinal Seismic Stoppers (520x750x1200) at Y = +-1500 flush against Dirt Wall + 14mm Elastomer Pad
        const xLs = -0.5 * T - corbB + dwT + 0.26;
        [-0.5 * spG, +0.5 * spG].forEach(zLs => {
          addConcBox(rg, 0.52, 1.20, 0.75, xLs, H + capH + 0.60, zLs, concMat);
          addConcBox(rg, 0.014, 0.138, 0.69, xLs + 0.267, H + capH + 1.20 - 0.094, zLs, elPadMat);
          // 2 Flat Jacking Pad Zones (450x450) at Y = +-1500, X = CL Bearing
          addConcBox(rg, 0.45, 0.012, 0.45, xBrg, H + capH + 0.006, zLs, jackMat);
        });
        // 2 Transverse Seismic Stoppers (800(X) x 700(Y) x 550(H)) at BOTH OUTER CAP ENDS + 14mm Inner Elastomer Pad
        const yTsOuter = 0.5 * L - 0.35;
        [-1, 1].forEach(sgn => {
          const zTs = sgn * yTsOuter;
          addConcBox(rg, 0.80, 0.55, 0.70, xBrg, H + capH + 0.275, zTs, concMat);
          addConcBox(rg, 0.74, 0.138, 0.014, xBrg, H + capH + 0.55 - 0.094, zTs - sgn * 0.357, elPadMat);
        });
        // 2 Monolithic Tapered Return Walls (flush from Shaft Earth Face -T/2, ZERO 900mm gap!) + 300x300 Corner Haunches
        const rwL = ((usedNative3D && cDims.L_heel) || p.returnWallL || 9000) / 1000;
        const rwTopT = ((usedNative3D && cDims.ret_t_top) || p.rwTopT || 450) / 1000;
        const rwBotT = ((usedNative3D && cDims.ret_t_bot) || p.rwBotT || 850) / 1000;
        const rwH = H + capH + dwH;
        const xShaftBack = -0.5 * T;
        const xCapBack = -0.5 * T - corbB;
        const rwBackLen = Math.max(0.5, rwL - corbB);
        const tAtCap = rwBotT + (rwTopT - rwBotT) * (H / Math.max(0.5, rwH));
        [-1, 1].forEach(side => {
          // Main return wall behind cap/dirt wall (full height)
          const rwSh = new THREE.Shape();
          if (side < 0) {
            rwSh.moveTo(-0.5 * L, 0); rwSh.lineTo(-0.5 * L + rwBotT, 0);
            rwSh.lineTo(-0.5 * L + rwTopT, rwH); rwSh.lineTo(-0.5 * L, rwH); rwSh.closePath();
          } else {
            rwSh.moveTo(0.5 * L - rwBotT, 0); rwSh.lineTo(0.5 * L, 0);
            rwSh.lineTo(0.5 * L, rwH); rwSh.lineTo(0.5 * L - rwTopT, rwH); rwSh.closePath();
          }
          const rwGeo = new THREE.ExtrudeGeometry(rwSh, { depth: rwBackLen, bevelEnabled: false });
          rwGeo.rotateY(-Math.PI / 2);
          rwGeo.translate(xCapBack, 0, 0);
          addConcMesh(rwGeo, 0, 0, 0, true);
          // Monolithic shaft-connector segment under cap (eliminates 900mm gap!)
          const connSh = new THREE.Shape();
          if (side < 0) {
            connSh.moveTo(-0.5 * L, 0); connSh.lineTo(-0.5 * L + rwBotT, 0);
            connSh.lineTo(-0.5 * L + tAtCap, H); connSh.lineTo(-0.5 * L, H); connSh.closePath();
          } else {
            connSh.moveTo(0.5 * L - rwBotT, 0); connSh.lineTo(0.5 * L, 0);
            connSh.lineTo(0.5 * L, H); connSh.lineTo(0.5 * L - tAtCap, H); connSh.closePath();
          }
          const connGeo = new THREE.ExtrudeGeometry(connSh, { depth: corbB, bevelEnabled: false });
          connGeo.rotateY(-Math.PI / 2);
          connGeo.translate(xShaftBack, 0, 0);
          addConcMesh(connGeo, 0, 0, 0, true);
          // 300x300 Shaft-to-Return-Wall Corner Haunch
          const hSh = new THREE.Shape();
          const yIn = side * (0.5 * L - rwBotT);
          hSh.moveTo(xShaftBack, yIn);
          hSh.lineTo(xShaftBack - 0.30, yIn);
          hSh.lineTo(xShaftBack, yIn - side * 0.30);
          hSh.closePath();
          const hGeo = new THREE.ExtrudeGeometry(hSh, { depth: H, bevelEnabled: false });
          hGeo.rotateX(-Math.PI / 2);
          addConcMesh(hGeo, 0, 0, 0, true);
        });
      }
      threeCtx.target.set(hasSub01 ? -2.2 : 0, (H + capH + (hasSub01 ? 0.5 * dwH : 0)) * 0.5, 0);
      idealRadius = Math.max(hasSub01 ? 16.5 : 10.5, L * (hasSub01 ? 1.85 : 1.15));
    } else if (cid === "psci_girder") {
      // Authentic 3-Zone Precast PSC L-Girder (exact 1:1 with `cDims` + subtle translucent Composite Deck Interface!)
      const W = ((usedNative3D && cDims.deck_w) || p.deckW || 8400) / 1000;
      const st = ((usedNative3D && cDims.deck_t) || p.slabT || 220) / 1000;
      const webH = (usedNative3D && cDims.D) ? (cDims.D / 1000) : Math.max(0.6, ((p.girderD || 3020) / 1000) - st);
      const D = webH + st;
      const wb = ((usedNative3D && cDims.bw_mid) || p.webB || 300) / 1000;
      const bulbW = ((usedNative3D && cDims.bw_end) || p.bulbW || 900) / 1000;
      const topFw = ((usedNative3D && cDims.bf_top) || p.topFlangeW || Math.max(p.bulbW || 900, (p.webB || 300) + 340)) / 1000;
      const L_full = ((usedNative3D && cDims.L) || p.span || 44500) / 1000;
      const L = Math.min(L_full, 15.0);
      spanVisScale = L / L_full;
      const zBot = ((usedNative3D && cDims.tb_edge) || 250) / 1000;
      const zBotH = zBot + (((usedNative3D && cDims.tb_haunch) || 300) / 1000);
      const zTopF = webH - (((usedNative3D && cDims.tf_edge) || 150) / 1000);
      const zTopH = zTopF - (((usedNative3D && cDims.tf_haunch) || 150) / 1000);
      const nG = Math.max(2, Math.round((usedNative3D && cDims.n_girders) || p.nGirders || 3));
      const gxs = (usedNative3D && Array.isArray(cDims.girder_xs) && cDims.girder_xs.length >= 2)
        ? cDims.girder_xs.map(v => Number(v) / 1000)
        : Array.from({ length: nG }, (_, i) => {
            const sp = (W - 1.6) / Math.max(1, nG - 1);
            return -0.5 * (nG - 1) * sp + i * sp;
          });
      const ebLen = Math.min(((usedNative3D && cDims.L_end_solid) || p.endBlockL || 2300) / 1000, 0.22 * L_full) * spanVisScale;
      const tapLen = Math.min(((usedNative3D && cDims.L_taper) || p.taperL || 2000) / 1000, 0.20 * L_full) * spanVisScale;
      gxs.forEach(gx => {
        add3ZoneBulbGirder3D(gx, L, ebLen, tapLen, webH, topFw, wb, bulbW, zBot, zBotH, zTopF, zTopH);
      });
      // Subtle translucent Composite Deck Interface slab (encloses projecting composite shear stirrups a1..a3 / e1..e3!)
      const deckGhostMat = new THREE.MeshStandardMaterial({
        color: 0x94a3b8,
        transparent: true,
        opacity: Math.min(0.12, effOpac * 0.5),
        visible: effOpac > 0.01,
        depthWrite: false,
      });
      addConcBox(rg, W, st, L, 0, webH + 0.5 * st, 0, deckGhostMat);
      threeCtx.target.set(0, D / 2 + 0.2, 0); idealRadius = Math.max(11.5, W * 1.3);
    } else if (cid === "psc_box_1cell") {
      // Authentic Single-Cell Sloped-Web PSC Box Girder with Tapered Cantilevers + 45° Internal Haunches + Crash Barriers
      const W = (p.deckW || 10500) / 1000, D = (p.boxD || 2100) / 1000, botW = (p.botW || 5200) / 1000, wt = (p.webT || 420) / 1000;
      const tt = (p.topT || 260) / 1000, bt = (p.botT || 260) / 1000, L_full = (p.span || 35000) / 1000, L = Math.min(L_full, 12.0);
      spanVisScale = L / L_full;
      const hw = 0.5 * W, hb = 0.5 * botW;
      const hTopBox = hb + 0.16 * (hw - hb);
      const htT = 0.28, htB = 0.20;
      const boxShape = new THREE.Shape();
      boxShape.moveTo(-hw, D);
      boxShape.lineTo(hw, D);
      boxShape.lineTo(hw, D - 0.72 * tt);
      boxShape.lineTo(hTopBox, D - tt);
      boxShape.lineTo(hb, 0);
      boxShape.lineTo(-hb, 0);
      boxShape.lineTo(-hTopBox, D - tt);
      boxShape.lineTo(-hw, D - 0.72 * tt);
      boxShape.closePath();
      const hole = new THREE.Path();
      hole.moveTo(-hb + wt + htB, bt);
      hole.lineTo(hb - wt - htB, bt);
      hole.lineTo(hb - wt, bt + htB);
      hole.lineTo(hTopBox - wt, D - tt - htT);
      hole.lineTo(hTopBox - wt - htT, D - tt);
      hole.lineTo(-hTopBox + wt + htT, D - tt);
      hole.lineTo(-hTopBox + wt, D - tt - htT);
      hole.lineTo(-hb + wt, bt + htB);
      hole.closePath();
      boxShape.holes.push(hole);
      const boxGeo = new THREE.ExtrudeGeometry(boxShape, { depth: L, bevelEnabled: false });
      boxGeo.translate(0, 0, -L / 2);
      addConcMesh(boxGeo, 0, 0, 0, true);
      addCrashBarriers3D(W, D, L);
      threeCtx.target.set(0, D / 2 + 0.2, 0); idealRadius = Math.max(12.5, W * 1.25);
    } else if (cid === "cross_girder") {
      // Authentic End Diaphragm / Cross-Girder per 005 Cross Girder.dxf & 02 PSC GAD2 (Deck Flange + Exp Joint Recess + 100T Jacking Pads + Girder Soffit Clearance!)
      const cl = (p.cgL || 6200) / 1000, cd = (p.cgD || 1350) / 1000, cwG = (p.cgW || 350) / 1000;
      const slabT = Math.min(0.24, Math.max(0.20, 0.17 * cd));
      const deckW_cg = cl + 1.2;
      const extSpanY = 0.55, extOutY = 0.32, ejW = 0.12, ejH = 0.10;
      // 1. Extrude Y-Z End Diaphragm T-Section with Expansion Joint Recess along X ([-cl/2 .. +cl/2])
      const cgSec = new THREE.Shape();
      cgSec.moveTo(-cwG / 2, 0);
      cgSec.lineTo(cwG / 2, 0);
      cgSec.lineTo(cwG / 2, cd - slabT - 0.08);
      cgSec.lineTo(cwG / 2 + extSpanY, cd - slabT);
      cgSec.lineTo(cwG / 2 + extSpanY, cd);
      cgSec.lineTo(-cwG / 2 - extOutY + ejW, cd);
      cgSec.lineTo(-cwG / 2 - extOutY + ejW, cd - ejH);
      cgSec.lineTo(-cwG / 2 - extOutY, cd - ejH);
      cgSec.lineTo(-cwG / 2 - extOutY, cd - slabT);
      cgSec.lineTo(-cwG / 2, cd - slabT);
      cgSec.closePath();
      const cgGeo = new THREE.ExtrudeGeometry(cgSec, { depth: cl, bevelEnabled: false });
      cgGeo.rotateY(-Math.PI / 2);
      cgGeo.translate(cl / 2, 0, 0);
      addConcMesh(cgGeo, 0, 0, 0, true);
      // 2. Cantilever deck overhang beyond outer girders + 100T Jacking Pads (stepping 0.10 m below Z=0 inboard of girders)
      const ovh = 0.60;
      const zDeckCtr = (extSpanY - extOutY) / 2;
      addConcBox(rg, ovh, slabT, cwG + extSpanY + extOutY, -cl / 2 - ovh / 2, cd - slabT / 2, zDeckCtr, concMat);
      addConcBox(rg, ovh, slabT, cwG + extSpanY + extOutY,  cl / 2 + ovh / 2, cd - slabT / 2, zDeckCtr, concMat);
      const nG_cg = cl >= 7.0 ? 4 : 3;
      const spG_cg = (cl - 0.70) / Math.max(1, nG_cg - 1);
      const gxs_cg = Array.from({ length: nG_cg }, (_, i) => -0.5 * (nG_cg - 1) * spG_cg + i * spG_cg);
      // Subtle translucent main-girder intersection stubs showing 250 mm bearing clearance below diaphragm soffit
      const stubMat = new THREE.MeshPhysicalMaterial({ color: 0x94a3b8, transparent: true, opacity: Math.min(0.18, effOpac * 0.65), depthWrite: false, side: THREE.DoubleSide });
      gxs_cg.forEach((gx, gi) => {
        addConcBox(rg, 0.42, cd + 0.25, cwG + 0.55, gx, (cd - 0.25) / 2, 0.18, stubMat);
        // 100T Jacking Pad Seats inboard of each girder (500 mm wide x 100 mm step below diaphragm soffit)
        if (gi < nG_cg - 1) {
          addConcBox(rg, 0.48, 0.10, cwG, gx + 0.52, -0.05, 0, concMat);
          addConcBox(rg, 0.48, 0.10, cwG, gxs_cg[gi + 1] - 0.52, -0.05, 0, concMat);
        }
      });
      addCrashBarriers3D(deckW_cg, cd, cwG + extSpanY + extOutY, 0.45, 0.95, zDeckCtr);
      threeCtx.target.set(0, cd / 2 + 0.15, 0); idealRadius = Math.max(7.8, deckW_cg * 1.25);
    } else if (cid === "open_footing") {
      const fx = (p.ftX || 4800) / 1000, fyW = (p.ftY || 8200) / 1000, fd = (p.ftD || 1200) / 1000, pedW = (p.pedW || 1600) / 1000;
      const pccMat = new THREE.MeshPhysicalMaterial({ color: 0x94a3b8, transparent: true, opacity: Math.min(0.24, effOpac), depthWrite: false });
      if (p.isSlopedRaft) {
        // Authentic SUB01 / FDN01 Asymmetric Sloped Tapered Raft (2000->1000mm, Toe 2500 + Stem 1000 + Heel 9000) + 100mm M15 PCC!
        const ed = (p.edgeD || 0.5 * (p.ftD || 2000)) / 1000;
        const toeL = (p.toeL || 0.20 * (p.ftX || 12500)) / 1000;
        const stemT = (p.stemT || 1000) / 1000;
        const xSt0 = -0.5 * fx + toeL, xSt1 = xSt0 + stemT;
        const rfSh = new THREE.Shape();
        rfSh.moveTo(-0.5 * fx, 0);
        rfSh.lineTo(+0.5 * fx, 0);
        rfSh.lineTo(+0.5 * fx, ed);
        rfSh.lineTo(xSt1, fd);
        rfSh.lineTo(xSt0, fd);
        rfSh.lineTo(-0.5 * fx, ed);
        rfSh.closePath();
        const rfGeo = new THREE.ExtrudeGeometry(rfSh, { depth: fyW, bevelEnabled: false });
        rfGeo.translate(0, 0, -0.5 * fyW);
        addConcMesh(rfGeo, 0, 0, 0, true);
        addConcBox(rg, stemT, 0.70, fyW, 0.5 * (xSt0 + xSt1), fd + 0.35, 0, concMat);
        addConcBox(rg, fx + 0.30, 0.10, fyW + 0.30, 0, -0.05, 0, pccMat);
      } else {
        addConcBox(rg, fx, fd, fyW, 0, fd / 2, 0, concMat);
        addConcBox(rg, pedW, 0.55, fyW * 0.65, 0, fd + 0.275, 0, concMat);
        addConcBox(rg, fx + 0.20, 0.15, fyW + 0.20, 0, -0.075, 0, pccMat);
      }
      threeCtx.target.set(0, fd * 0.6, 0); idealRadius = Math.max(10.5, Math.max(fx, fyW) * 1.25);
    } else if (cid === "well_caisson") {
      // Authentic Circular Well Caisson: Solid Well Cap + Hollow Steining + Tapered 37° Well Curb & Cutting Edge (IRC:78)
      const wd = (p.wellDia || 7000) / 1000, stT = (p.steinT || 1100) / 1000, wh = (p.wellH || 14000) / 1000, cd = (p.capD || 1800) / 1000;
      const rO = wd / 2, rI = Math.max(0.5, rO - stT), curbH = Math.min(2.0, 0.22 * wh), rCut = Math.max(rI + 0.2, rO - 0.18);
      addConcMesh(new THREE.CylinderGeometry(rO, rO, cd, 32), 0, wh + cd / 2, 0, true);
      const lathePts = [
        new THREE.Vector2(rO, 0),
        new THREE.Vector2(rO, wh),
        new THREE.Vector2(rI, wh),
        new THREE.Vector2(rI, curbH),
        new THREE.Vector2(rCut, 0),
        new THREE.Vector2(rO, 0),
      ];
      addConcMesh(new THREE.LatheGeometry(lathePts, 36), 0, 0, 0, false);
      threeCtx.target.set(0, (wh + cd) * 0.5, 0); idealRadius = Math.max(16.0, (wh + cd) * 1.15);
    } else {
      const W = ((usedNative3D && cDims.deck_w) || p.slW || 8500) / 1000;
      const D = ((usedNative3D && cDims.deck_t) || p.slD || 230) / 1000;
      const L_full = Math.max(1.0, ((usedNative3D && cDims.L_slab) || p.slL || 18000) / 1000);
      const L = Math.min(L_full, 10.0);
      spanVisScale = L / L_full;
      const cbW = ((usedNative3D && cDims.cb_w) || p.cbW || 450) / 1000;
      const cbH = (p.cbH || 950) / 1000;
      const camPct = usedNative3D ? Number(cDims.camber_pct || 2.5) : 0;
      const camDrop = (camPct / 100) * (W / 2);
      const lipO = usedNative3D ? ((Number(cDims.lip_overhang || 500) / 1000) * spanVisScale) : 0;
      const lipD = usedNative3D ? (Number(cDims.lip_depth || 380) / 1000) : D;
      if (usedNative3D && camPct > 0.01) {
        // Exact 2.5% Cambered Composite Deck Slab + Thickened Expansion-Joint End Lips (matching d1..d8 + CB1/CB2 1:1!)
        const slSh = new THREE.Shape();
        slSh.moveTo(-W / 2, -camDrop);
        slSh.lineTo(0, 0);
        slSh.lineTo(W / 2, -camDrop);
        slSh.lineTo(W / 2, D - camDrop);
        slSh.lineTo(0, D);
        slSh.lineTo(-W / 2, D - camDrop);
        slSh.closePath();
        const slGeo = new THREE.ExtrudeGeometry(slSh, { depth: L, bevelEnabled: false });
        slGeo.translate(0, 0, -L / 2);
        addConcMesh(slGeo, 0, 0, 0, true);
        if (lipO > 0.02 && lipD > D + 0.02) {
          const lipDrop = lipD - D;
          const lipSh = new THREE.Shape();
          lipSh.moveTo(-W / 2, -camDrop - lipDrop);
          lipSh.lineTo(0, -lipDrop);
          lipSh.lineTo(W / 2, -camDrop - lipDrop);
          lipSh.lineTo(W / 2, -camDrop);
          lipSh.lineTo(0, 0);
          lipSh.lineTo(-W / 2, -camDrop);
          lipSh.closePath();
          const lipGeoL = new THREE.ExtrudeGeometry(lipSh, { depth: lipO, bevelEnabled: false });
          lipGeoL.translate(0, 0, -L / 2);
          addConcMesh(lipGeoL, 0, 0, 0, true);
          const lipGeoR = new THREE.ExtrudeGeometry(lipSh, { depth: lipO, bevelEnabled: false });
          lipGeoR.translate(0, 0, L / 2 - lipO);
          addConcMesh(lipGeoR, 0, 0, 0, true);
        }
        const yCbBase = D - (camPct / 100) * (W / 2 - cbW / 2);
        addCrashBarriers3D(W, yCbBase, L, cbW, cbH);
      } else {
        addConcBox(rg, W, D, L, 0, D / 2, 0, concMat);
        addCrashBarriers3D(W, D, L, cbW, cbH);
      }
      threeCtx.target.set(0, D / 2 + 0.35, 0);
      idealRadius = Math.max(9.5, W * 1.2);
    }

    // 2. Unified 100% 2D<->3D Native Rebar Cage (Zero Python<->JS Concrete-vs-Rebar Drift!)
    //    Falls back smoothly to `DL_REBAR_SPRAY` for non-native / incompatible shapes.
    const toThreePt = pt => {
      const yOff = (cid === "pile_cap" && !isNativePilePier) ? pLenPileCap : 0;
      return [Number(pt[0]) / 1000, Number(pt[2]) / 1000 + yOff, (Number(pt[1]) / 1000) * spanVisScale];
    };
    if (usedNative3D) {
      if (cid === "psci_girder") {
        // Replicate exact 29-mark + PT1 single-girder native 3D cage into EVERY L-Girder drawn in Studio!
        const gxsMm = (Array.isArray(cDims.girder_xs) && cDims.girder_xs.length >= 2)
          ? cDims.girder_xs.map(Number)
          : (() => {
              const nG_st = Math.max(2, Number(visP.nGirders || cDims.n_girders || 3));
              const W_st = Number(cDims.deck_w || visP.deckW || 8400);
              const spG_st = (W_st - 1600) / Math.max(1, nG_st - 1);
              return Array.from({ length: nG_st }, (_, gi) => -0.5 * (nG_st - 1) * spG_st + gi * spG_st);
            })();
        gxsMm.forEach(gxMm => {
          nativeCage.studio_groups.forEach(sg => {
            const col = sg.color || "#38bdf8";
            (sg.polylines_3d_mm || []).forEach(poly => {
              if (Array.isArray(poly) && poly.length >= 2) {
                pushPoly(col, poly.map(pt => toThreePt([Number(pt[0]) + gxMm, Number(pt[1]), Number(pt[2])])));
              }
            });
          });
        });
      } else if (cid === "tbeam_3g") {
        // K-221: Replicate exact 22-mark Bulb-T single-girder native 3D cage into EVERY Bulb-T Girder at exact `girder_xs`!
        const gxsMm = (Array.isArray(cDims.girder_xs) && cDims.girder_xs.length >= 2)
          ? cDims.girder_xs.map(Number)
          : (() => {
              const nG_st = Math.max(2, Number(cDims.n_girders || visP.nGirders || 4));
              const W_st = Number(cDims.deck_w || visP.deckW || 8500);
              const spG_st = (W_st - 1600) / Math.max(1, nG_st - 1);
              return Array.from({ length: nG_st }, (_, gi) => -0.5 * (nG_st - 1) * spG_st + gi * spG_st);
            })();
        gxsMm.forEach(gxMm => {
          nativeCage.studio_groups.forEach(sg => {
            const col = sg.color || "#38bdf8";
            (sg.polylines_3d_mm || []).forEach(poly => {
              if (Array.isArray(poly) && poly.length >= 2) {
                pushPoly(col, poly.map(pt => toThreePt([Number(pt[0]) + gxMm, Number(pt[1]), Number(pt[2])])));
              }
            });
          });
        });
      } else if (cid === "cross_girder") {
        const clSt = Number(visP.cgL || 6200);
        const cdSt = Number(visP.cgD || 1350);
        const cwSt = Number(visP.cgW || 350);
        const isIntV = String(nativeCage.variant || "end") === "int";
        const wNat = Math.max(1000, Number(cDims.deck_w || clSt));
        const hNat = Math.max(400, Number(isIntV ? cDims.H_int : cDims.H_end) || cdSt);
        const bwNat = Math.max(150, Number(isIntV ? cDims.int_xg_w : cDims.end_xg_w) || cwSt);
        const sx = clSt / wNat;
        const sy = cwSt / bwNat;
        const sz = cdSt / hNat;
        nativeCage.studio_groups.forEach(sg => {
          const col = sg.color || "#38bdf8";
          (sg.polylines_3d_mm || []).forEach(poly => {
            if (Array.isArray(poly) && poly.length >= 2) {
              pushPoly(col, poly.map(pt => toThreePt([Number(pt[0]) * sx, Number(pt[1]) * sy, Number(pt[2]) * sz])));
            }
          });
        });
      } else {
        // `solid_slab`, `abutment` (AB-01 & AB-02), `pile_pier`/`pier_rect`/`pier_cap`/`pile_cap` (PR-01), `composite_steel_girder` map 1:1!
        nativeCage.studio_groups.forEach(sg => {
          const col = sg.color || "#38bdf8";
          (sg.polylines_3d_mm || []).forEach(poly => {
            if (Array.isArray(poly) && poly.length >= 2) {
              pushPoly(col, poly.map(toThreePt));
            }
          });
        });
      }
    } else if (window.DL_REBAR_SPRAY) {
      const allSprayNow = getActiveCompiledSprayGroups();
      if (allSprayNow.length) {
        const spEv = window.DL_REBAR_SPRAY.evaluateSprayGroups3D(cid, visP, state.cover || 50, allSprayNow, 260);
        (spEv.groups_eval || []).forEach(ge => {
          const col = ge.color || "#38bdf8";
          (ge.polylines_3d_mm || []).forEach(poly => {
            if (Array.isArray(poly) && poly.length >= 2) {
              pushPoly(col, poly.map(toThreePt));
            }
          });
        });
      }
    }
    // Live K-214 2D<->3D parity badge in Rebar Studio 3D HUD (if badge host exists)
    try {
      const vpEl = threeCtx && threeCtx.renderer && threeCtx.renderer.domElement && threeCtx.renderer.domElement.parentElement;
      if (vpEl) {
        let badge = vpEl.querySelector(".rs-k214-parity-badge");
        if (usedNative3D) {
          if (!badge) {
            badge = document.createElement("div");
            badge.className = "rs-k214-parity-badge";
            badge.style.cssText = "position:absolute;top:8px;left:10px;z-index:12;background:rgba(15,23,42,0.86);color:#34d399;border:1px solid #10b981;border-radius:6px;padding:3px 8px;font:700 11px/1.35 system-ui,sans-serif;pointer-events:none;box-shadow:0 2px 6px rgba(0,0,0,0.35)";
            vpEl.style.position = vpEl.style.position || "relative";
            vpEl.appendChild(badge);
          }
          const extraTxt = cid === "psci_girder" ? " + PT1" : (cid === "solid_slab" ? " + CB1/CB2" : "");
          badge.textContent = `✓ 100% 2D↔3D Native Cage · ${nativeCage.mark_count}/${nativeCage.mark_count} Bar Marks${extraTxt}`;
          badge.style.display = "block";
        } else if (badge) {
          badge.style.display = "none";
        }
      }
    } catch (_) {}

    // Legacy `customGroups3D` backwards compatibility
    (state.customGroups3D || []).forEach(cg => {
      const col = cg.color || "#06b6d4";
      (cg.polylines_3d_mm || []).forEach(poly => {
        const ptsM = poly.map(pt => {
          const yOff = (cid === "pile_cap" && pt[2] >= -50) ? pLenPileCap : 0;
          return [pt[0] / 1000, pt[2] / 1000 + yOff, (pt[1] / 1000) * spanVisScale];
        });
        if (ptsM.length >= 2) pushPoly(col, ptsM);
      });
    });

    // 2B. Live Uncommitted Mouse-Designer Draft Bar / Dots + Cyan 3D Editable Array Path Overlay (K-85!)
    const draftPathVerts = [];
    if (previewOpts && previewOpts.extraDraftGroup && window.DL_REBAR_SPRAY) {
      const draftEv = window.DL_REBAR_SPRAY.evaluateSprayGroups3D(cid, visP, state.cover || 50, [previewOpts.extraDraftGroup], 220);
      (draftEv.groups_eval || []).forEach(ge => {
        const col = ge.color || "#ec4899";
        (ge.polylines_3d_mm || []).forEach(poly => {
          if (Array.isArray(poly) && poly.length >= 2) {
            pushPoly(col, poly.map(toThreePt));
          }
        });
        if (previewOpts.showDraftPath !== false && Array.isArray(ge.array_path_mm) && ge.array_path_mm.length >= 2) {
          const ap3 = ge.array_path_mm.map(toThreePt);
          for (let i = 0; i < ap3.length - 1; i++) {
            draftPathVerts.push(ap3[i][0], ap3[i][1] + 0.006, ap3[i][2], ap3[i + 1][0], ap3[i + 1][1] + 0.006, ap3[i + 1][2]);
          }
        }
      });
    }

    addPolylineBatch(rg, batches);

    // Live Translucent Cyan Multi-Depth Cutting Plane inside 3D Cage (`state.activeView === "split"`, K-125!)
    if (state.activeView === "split") {
      const rCut3 = clamp(Number(state.cutDepthRatio != null ? state.cutDepthRatio : 0.5), 0.02, 0.98);
      let planeGeo = null, px = 0, py = 0, pz = 0, rx = 0, ry = 0;
      if (cid === "pier_circ" || cid === "pier_rect" || cid === "well_caisson") {
        const totH = cid === "well_caisson" ? ((visP.wellH || 14000) + (visP.capD || 1800)) / 1000 : (visP.hz || 6500) / 1000;
        const wSpan = cid === "well_caisson" ? ((visP.wellD || 7000) / 1000) * 1.35 : ((visP.bx || visP.dia || 1600) / 1000) * 1.65;
        planeGeo = new THREE.PlaneGeometry(wSpan, wSpan);
        rx = -PI / 2;
        py = rCut3 * totH;
      } else if (cid === "pier_cap" || cid === "cross_girder") {
        const xSpan = (visP.capL || visP.cgL || 8500) / 1000;
        const hSpan = ((visP.capD || visP.cgD || 1600) / 1000) * 1.45;
        const zSpan = ((visP.capW || visP.cgW || 2100) / 1000) * 1.85;
        planeGeo = new THREE.PlaneGeometry(zSpan, hSpan);
        ry = PI / 2;
        px = (-0.5 + rCut3) * xSpan;
        py = hSpan * 0.42;
      } else {
        const yFull = (visP.span || visP.slL || visP.barrel || visP.abL || visP.pcY || visP.ftY || 18000) / 1000;
        const wSpan = ((visP.deckW || visP.slW || visP.pcX || visP.ftX || visP.abT || 8500) / 1000) * 1.18;
        const hSpan = ((visP.girderD || visP.boxD || visP.slD || visP.abH || visP.pcD || visP.ftD || 2200) / 1000) * 1.38;
        planeGeo = new THREE.PlaneGeometry(wSpan, hSpan);
        pz = (-0.5 + rCut3) * yFull * spanVisScale;
        py = (cid === "pile_cap" ? pLenPileCap : 0) + hSpan * 0.42;
      }
      if (planeGeo) {
        const pMat = new THREE.MeshBasicMaterial({ color: 0x06b6d4, transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false });
        const pMesh = new THREE.Mesh(planeGeo, pMat);
        pMesh.position.set(px, py, pz);
        pMesh.rotation.set(rx, ry, 0);
        rg.add(pMesh);
        const eGeo = new THREE.EdgesGeometry(planeGeo);
        const eLine = new THREE.LineSegments(eGeo, new THREE.LineBasicMaterial({ color: 0x22d3ee }));
        eLine.position.copy(pMesh.position);
        eLine.rotation.copy(pMesh.rotation);
        rg.add(eLine);
      }
    }

    if (draftPathVerts.length) {
      const gDP = new THREE.BufferGeometry();
      gDP.setAttribute("position", new THREE.Float32BufferAttribute(draftPathVerts, 3));
      const lsDP = new THREE.LineSegments(gDP, new THREE.LineBasicMaterial({ color: 0x22d3ee }));
      lsDP.userData = { kind: "draft_path" };
      rg.add(lsDP);
    }

    // Optional `Bar Line + Array Path + Gap` Visual Overlay (`state.showSprayPaths` — gold Master Bar + cyan Array Path!)
    if (state.showSprayPaths && window.DL_REBAR_SPRAY) {
      const allSg = getActiveCompiledSprayGroups();
      const evGuide = window.DL_REBAR_SPRAY.evaluateSprayGroups3D(cid, visP, state.cover, allSg, 12);
      const guideVertsM = [];
      const guideVertsP = [];
      (evGuide.groups_eval || []).forEach(ge => {
        const mb = (ge.master_bar_mm || []).map(toThreePt);
        for (let i = 0; i < mb.length - 1; i++) {
          guideVertsM.push(mb[i][0], mb[i][1] + 0.004, mb[i][2], mb[i + 1][0], mb[i + 1][1] + 0.004, mb[i + 1][2]);
        }
        const apPts = (ge.array_path_mm || []).map(toThreePt);
        for (let i = 0; i < apPts.length - 1; i++) {
          guideVertsP.push(apPts[i][0], apPts[i][1] + 0.008, apPts[i][2], apPts[i + 1][0], apPts[i + 1][1] + 0.008, apPts[i + 1][2]);
        }
      });
      if (guideVertsM.length) {
        const gM = new THREE.BufferGeometry();
        gM.setAttribute("position", new THREE.Float32BufferAttribute(guideVertsM, 3));
        const lsM = new THREE.LineSegments(gM, new THREE.LineBasicMaterial({ color: 0xfde047 }));
        lsM.userData = { kind: "spray_guide" };
        rg.add(lsM);
      }
      if (guideVertsP.length) {
        const gP = new THREE.BufferGeometry();
        gP.setAttribute("position", new THREE.Float32BufferAttribute(guideVertsP, 3));
        const lsP = new THREE.LineSegments(gP, new THREE.LineBasicMaterial({ color: 0x22d3ee }));
        lsP.userData = { kind: "spray_guide" };
        rg.add(lsP);
      }
    }
    threeCtx.idealRadius = idealRadius;
    if (threeCtx.autoFrame) {
      threeCtx.radius = idealRadius;
      threeCtx.autoFrame = false;
    }
    updateThreeCamera();
    if (threeCtx.renderer) {
      threeCtx.renderer.render(threeCtx.scene, threeCtx.camera);
    }
  }

  function auditLiveThreeSceneBounds() {
    const THREE = window.THREE;
    if (!threeCtx || !THREE || !threeCtx.rootGroup) {
      return { ok: true, totalVertices: 0, rebarGroups: 0, issues: [] };
    }
    threeCtx.rootGroup.updateMatrixWorld(true);
    const concBox = new THREE.Box3();
    let hasConc = false;
    const rebarSegs = [];
    threeCtx.rootGroup.traverse(obj => {
      if (obj.userData && obj.userData.kind === "concrete" && obj.isMesh) {
        concBox.expandByObject(obj);
        hasConc = true;
      } else if (obj.userData && obj.userData.kind === "rebar" && obj.isLineSegments) {
        rebarSegs.push(obj);
      }
    });
    if (!hasConc) return { ok: true, totalVertices: 0, rebarGroups: rebarSegs.length, issues: [] };

    const issues = [];
    const tol = 0.018;
    const cid = state.activeComp;
    const p = state.params;
    let totalVertices = 0;
    let boxOverhangLogged = false;
    let compDefectLogged = false;

    rebarSegs.forEach(seg => {
      const attr = seg.geometry && seg.geometry.getAttribute("position");
      if (!attr) return;
      for (let i = 0; i < attr.count; i++) {
        totalVertices++;
        const vx = attr.getX(i), vy = attr.getY(i), vz = attr.getZ(i);
        if (!boxOverhangLogged && (
          vx < concBox.min.x - tol || vx > concBox.max.x + tol ||
          vy < concBox.min.y - tol || vy > concBox.max.y + tol ||
          vz < concBox.min.z - tol || vz > concBox.max.z + tol
        )) {
          issues.push(`3D_WEBGL_OVERHANG: Rebar vertex (${(vx * 1000).toFixed(0)}, ${(vz * 1000).toFixed(0)}, ${(vy * 1000).toFixed(0)} mm) protrudes outside concrete envelope!`);
          boxOverhangLogged = true;
        }
        if (!compDefectLogged) {
          if (cid === "pier_circ" && Math.hypot(vx, vz) > (p.dia / 2000) + tol) {
            issues.push(`3D_WEBGL_RADIAL_PROTRUSION: Bar radius ${(Math.hypot(vx, vz) * 1000).toFixed(0)}mm > circular pier R=${(p.dia / 2).toFixed(0)}mm.`);
            compDefectLogged = true;
          } else if (cid === "tbeam_3g") {
            const natC = _native3DCageCache.data && _native3DCageCache.data.component_id === "tbeam_3g" ? _native3DCageCache.data.concrete_dims_mm : null;
            const W = ((natC && natC.deck_w) || p.deckW || 8500) / 1000;
            const st = ((natC && natC.deck_t) || p.slabT || 210) / 1000;
            const Dg = (natC && natC.D_girder) ? (natC.D_girder / 1000) : Math.max(0.4, (p.girderD / 1000) - st);
            const wb = ((natC && natC.bw_mid) || p.webB || 300) / 1000;
            const bMax = Math.max(((natC && natC.bw_bulb) || (wb * 1000 + 325)) / 1000, ((natC && natC.bf_top) || 800) / 1000);
            const nG = Math.max(2, Math.round((natC && natC.n_girders) || p.nGirders || 3));
            const gxs = (natC && Array.isArray(natC.girder_xs) && natC.girder_xs.length >= 2)
              ? natC.girder_xs.map(v => Number(v) / 1000)
              : Array.from({ length: nG }, (_, g) => -0.5 * (nG - 1) * ((W - 1.6) / Math.max(1, nG - 1)) + g * ((W - 1.6) / Math.max(1, nG - 1)));
            if (vy < Dg - 0.018) {
              let inAnyGirder = false;
              for (let g = 0; g < gxs.length; g++) {
                if (Math.abs(vx - gxs[g]) <= bMax / 2 + 0.018) { inAnyGirder = true; break; }
              }
              if (!inAnyGirder) {
                issues.push(`3D_WEBGL_OPEN_AIR: Bar at x=${(vx * 1000).toFixed(0)}mm, height=${(vy * 1000).toFixed(0)}mm hangs in open air outside Bulb-T girders!`);
                compDefectLogged = true;
              }
            }
          }
        }
      }
    });

    return {
      ok: issues.length === 0 && totalVertices > 0,
      totalVertices,
      rebarGroups: rebarSegs.length,
      concBoundsM: {
        min: [+concBox.min.x.toFixed(3), +concBox.min.y.toFixed(3), +concBox.min.z.toFixed(3)],
        max: [+concBox.max.x.toFixed(3), +concBox.max.y.toFixed(3), +concBox.max.z.toFixed(3)],
      },
      issues,
    };
  }

  function capture3DTemplateMontageAsync() {
    return new Promise(resolve => {
      if (!threeCtx || !threeCtx.renderer || !threeCtx.scene || !threeCtx.camera) {
        resolve("");
        return;
      }
      requestAnimationFrame(() => {
        try {
          const saved = {
            theta: threeCtx.theta,
            phi: threeCtx.phi,
            radius: threeCtx.radius,
            opac: threeCtx.concMat ? threeCtx.concMat.opacity : state.concreteOpacity,
          };
          if (threeCtx.concMat) threeCtx.concMat.opacity = 0.24;

          const outC = document.createElement("canvas");
          outC.width = 960;
          outC.height = 300;
          const ctx = outC.getContext("2d");
          ctx.fillStyle = "#0f172a";
          ctx.fillRect(0, 0, outC.width, outC.height);

          const boundsAudit = auditLiveThreeSceneBounds();
          ctx.fillStyle = boundsAudit.ok ? "#34d399" : "#fca5a5";
          ctx.font = "bold 12px monospace";
          ctx.fillText(
            `LIVE 3D WEBGL CAPTURE — ${state.activeComp.toUpperCase()} (${state.activeTemplateName || "Active Cage"}) | ${boundsAudit.ok ? "0 PROTRUSIONS ✓" : boundsAudit.issues.length + " ISSUE(S)"}`,
            12,
            20
          );

          const views = [
            { label: "1. 3D ISOMETRIC", theta: 0.72, phi: 1.06, rMul: 0.96 },
            { label: "2. FRONT / SECTION", theta: 0.0, phi: PI / 2, rMul: 0.90 },
            { label: "3. SIDE / ELEVATION", theta: PI / 2, phi: PI / 2, rMul: 0.94 },
          ];
          const baseR = threeCtx.idealRadius || saved.radius || 10.5;
          const cellW = 304, cellH = 248, topY = 36;

          views.forEach((vw, idx) => {
            const cx = 12 + idx * (cellW + 12);
            threeCtx.theta = vw.theta;
            threeCtx.phi = vw.phi;
            threeCtx.radius = baseR * vw.rMul;
            updateThreeCamera();
            threeCtx.renderer.render(threeCtx.scene, threeCtx.camera);

            ctx.strokeStyle = "#334155";
            ctx.lineWidth = 1;
            ctx.strokeRect(cx - 1, topY - 1, cellW + 2, cellH + 2);
            ctx.drawImage(threeCtx.renderer.domElement, cx, topY, cellW, cellH);

            ctx.fillStyle = "rgba(15, 23, 42, 0.82)";
            ctx.fillRect(cx + 6, topY + 6, 158, 19);
            ctx.fillStyle = "#e2e8f0";
            ctx.font = "bold 10.5px monospace";
            ctx.fillText(vw.label, cx + 11, topY + 19);
          });

          threeCtx.theta = saved.theta;
          threeCtx.phi = saved.phi;
          threeCtx.radius = saved.radius;
          if (threeCtx.concMat) threeCtx.concMat.opacity = saved.opac;
          updateThreeCamera();
          threeCtx.renderer.render(threeCtx.scene, threeCtx.camera);

          if (typeof outC.toBlob === "function") {
            outC.toBlob(blob => {
              resolve(blob ? URL.createObjectURL(blob) : "");
            }, "image/jpeg", 0.82);
          } else {
            resolve(outC.toDataURL("image/jpeg", 0.78));
          }
        } catch (_) {
          resolve("");
        }
      });
    });
  }

  // =========================================================================
  // 6. 2D DIMENSIONED MULTI-VIEW GFC SVG + 21-LAYER AUTOLISP SD RENDERER
  // =========================================================================
  function _effectivePsciSdTheme() {
    if (state._userSet2dTheme) return state.view2dTheme || "dark";
    return "dark";
  }

  function _computePsciLspKey() {
    return JSON.stringify({
      comp: state.activeComp,
      p: state.params,
      c: state.cover,
      cg: state.concreteGrade,
      sg: state.steelGrade,
      th: _effectivePsciSdTheme(),
      nm: state.activeTemplateName || "",
      ly: (state.layers || []).map(l => [l.mark, l.role, l.dia, l.altDia, l.mode, l.qty, l.endPitchMm, l.midPitchMm, l.legs, l.strandsPerCable, l.visible]),
    });
  }

  let _psciSdReqSeq = 0;
  async function refreshPsciSdSvgAsync(targetKey) {
    const mySeq = ++_psciSdReqSeq;
    try {
      const resp = await fetch("/api/rebar-studio/psci-sd-svg", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...currentPayload(), theme: _effectivePsciSdTheme() }),
      });
      if (!resp.ok) return;
      const data = await resp.json();
      if (mySeq !== _psciSdReqSeq || !data || !data.ok || !data.svg) return;
      state._psciSdSvgCache = data.svg;
      state._psciSdSvgKey = targetKey;
      state._psciSdAudit = data.audit || null;
      const lspHost = document.getElementById("rs-lsp-svg-host");
      if (lspHost && state.activeView === "lsp_sd") {
        lspHost.innerHTML = data.svg;
      }
      const svgHost = document.getElementById("rs-svg-host");
      if (svgHost && state.activeView === "lsp_sd") {
        svgHost.innerHTML = data.svg;
      }
    } catch (_) {}
  }

  async function handleImportLspFile(file) {
    if (!file) return;
    try {
      const lspText = await file.text();
      notify(`⏳ Parsing Pure 3D AutoLISP "${file.name}" (3D Concrete Shape + 3D Rebar Cage)...`);
      const resp = await fetch("/api/rebar-studio/import-lsp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lsp_text: lspText,
          filename: file.name,
          component: state.activeComp,
          save_as_custom: false,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error((data && data.detail) || "Invalid 3D .lsp file");
      pushHistory();
      const tpl = data.template;
      const impComp = String(tpl.studioComp || state.activeComp || "abutment");
      const impBk = String(tpl.component || (COMPONENTS[impComp] && COMPONENTS[impComp].bridgeKey) || state.activeBridgeComp || "abutment");
      state.activeComp = impComp;
      state.activeBridgeComp = impBk;
      const st = tpl.studioState || {};
      state.concreteGrade = st.concreteGrade || tpl.concreteGrade || "M35";
      state.steelGrade = st.steelGrade || tpl.steelGrade || "Fe500D";
      state.cover = Number(st.cover || tpl.cover || 50);
      state.activePattern = st.activePattern || tpl.pattern || "uniform_straight";
      state.stirrupZone = st.stirrupZone || tpl.stirrupZone || "uniform";
      if (data.params && typeof data.params === "object") {
        Object.assign(state.params, data.params);
      }
      state.customShape3D = Array.isArray(data.shape_3d)
        ? JSON.parse(JSON.stringify(data.shape_3d))
        : (Array.isArray(tpl.customShape3D) ? JSON.parse(JSON.stringify(tpl.customShape3D)) : []);
      const impSpray = Array.isArray(tpl.customSprayGroups) && tpl.customSprayGroups.length
        ? JSON.parse(JSON.stringify(tpl.customSprayGroups))
        : [];
      if (impSpray.length > 0) {
        // Pure 3D .LSP carries complete Bar Line + Array Path + Gap in customSprayGroups — keep state.layers empty to avoid 2x double-counting!
        state.layers = [];
        state.customSprayGroups = impSpray;
      } else {
        state.layers = (st.layers || []).map((ly, i) => normalizeLayerBlock(ly, i, impComp));
        state.customSprayGroups = [];
      }
      state.customGroups3D = [];
      window.DL_IMPORTED_LSP_STORE = window.DL_IMPORTED_LSP_STORE || {};
      window.DL_IMPORTED_LSP_STORE[impComp] = {
        filename: file.name,
        component: impComp,
        bridge_component: impBk,
        format: data.format || "DL-3D-TEMPLATE-LSP-2.0",
        content: lspText,
        imported_at: new Date().toISOString(),
      };
      const saved = saveCurrentManualArrangementAsTemplate(tpl.name, true);
      if (threeCtx) threeCtx.autoFrame = true;
      rerenderTabbody();
      notify(`✓ Imported 3D Template "${saved.name}" (${state.customShape3D.length} 3D Concrete Solids + ${data.layers_count} 3D Bar Groups) & synced to 3D Bridge + Handover!`);
    } catch (err) {
      notify("AutoLISP Upload failed: " + err.message);
    }
  }

  function _componentAxisLengthMm(cid, p) {
    const pr = p || {};
    if (cid === "pier_circ" || cid === "pier_rect") return Number(pr.hz || 6500);
    if (cid === "well_caisson") return Number(pr.wellH || 14000) + Number(pr.capD || 1800);
    if (cid === "pier_cap" || cid === "cross_girder") return Number(pr.capL || pr.cgL || 8500);
    return Number(pr.span || pr.slL || pr.barrel || pr.abL || pr.pcY || pr.ftY || 18000);
  }

  function render2DGfcSvg(eng, viewOverride) {
    const comp = COMPONENTS[state.activeComp] || { name: state.activeComp };
    const cid = state.activeComp;
    const isLspView = viewOverride === "lsp_sd" || state.activeView === "lsp_sd";
    if (isLspView) {
      const G0 = typeof window !== "undefined" ? window.DL_REBAR_2D_GFC : null;
      if (G0 && typeof G0.buildMultiViewModel === "function") {
        state._last2dModel = G0.buildMultiViewModel(cid, state.params, Number(state.cover) || 40, getActiveCompiledSprayGroups(), {
          singleBarMode: state.view2dSingleBar !== false,
          cutRatio: state.cutDepthRatio,
          extraGroups3D: state.customGroups3D || [],
        });
      }
      const keyNow = _computePsciLspKey();
      if (state._psciSdSvgCache && state._psciSdSvgKey === keyNow) {
        return state._psciSdSvgCache;
      }
      refreshPsciSdSvgAsync(keyNow);
      if (state._psciSdSvgCache && state._psciSdSvgKey && state._psciSdSvgKey.includes(`"comp":"${cid}"`)) {
        return state._psciSdSvgCache;
      }
      return `<div style="padding:36px;text-align:center;background:#11161d;color:#6ee7b7;border-radius:8px;font-family:monospace">⏳ Compiling 21-Layer Colored Parametric AutoLISP SD Sheet for <b>${esc(comp.name)}</b>...</div>`;
    }
    const visP = cid === "pile_cap" ? { ...state.params, pileLen: 3200 } : state.params;
    const G = typeof window !== "undefined" ? window.DL_REBAR_2D_GFC : null;
    if (G && typeof G.buildMultiViewModel === "function" && typeof G.renderMultiViewSvg === "function") {
      const sgs = getActiveCompiledSprayGroups();
      const vFilter = viewOverride || (state.activeView === "split" ? "secA" : (state.view2dFilter || "secA"));
      const model = G.buildMultiViewModel(cid, visP, Number(state.cover) || 50, sgs, {
        singleBarMode: state.view2dSingleBar !== false,
        cutRatio: state.cutDepthRatio != null ? state.cutDepthRatio : 0.50,
        extraGroups3D: state.customGroups3D || [],
      });
      if (eng) {
        model.total_steel_kg = Number(eng.totalSteelKg != null ? eng.totalSteelKg : model.total_steel_kg);
        model.concrete_m3 = Number(eng.concVol != null ? eng.concVol : model.concrete_m3);
      }
      state._last2dModel = model;
      if (cid !== "solid_slab" && state.view2dFilter === "detailCB") {
        state.view2dFilter = "all";
      }
      return G.renderMultiViewSvg(model, {
        viewFilter: vFilter,
        theme: state.view2dTheme || "dark",
        concreteGrade: state.concreteGrade,
        steelGrade: state.steelGrade,
        templateName: state.activeTemplateName || comp.name,
        cadSettings: (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.get === "function") ? window.DL_CAD_SETTINGS.get() : null,
      });
    }
    return `<div style="padding:24px;text-align:center;color:var(--ink2)">2D GFC Multi-View Engine loading…</div>`;
  }

  function renderTemplateDrafting2DMapHtml() {
    const model = state._last2dModel;
    const grps = (model && Array.isArray(model.groups_eval)) ? model.groups_eval : [];
    if (!grps.length) return "";
    const badge = v => {
      const r = String((v && v.repr) || "profile").toLowerCase();
      const vis = (v && v.visual) || r;
      if (r === "dot") return `<span class="dl-d2d-badge dl-d2d-dot">● Dot</span> <span style="opacity:.8">${esc(vis)}</span>`;
      if (r === "zone_range") return `<span class="dl-d2d-badge dl-d2d-zone">↔ Zone</span> <span style="opacity:.8">${esc(vis)}</span>`;
      if (r === "hidden") return `<span class="dl-d2d-badge dl-d2d-hidden">✕ Hidden</span>`;
      return `<span class="dl-d2d-badge dl-d2d-profile">━ Profile</span> <span style="opacity:.8">${esc(vis)}</span>`;
    };
    const rows = grps.map(g => {
      const d2 = g.drafting_2d || {};
      const vs = d2.views || {};
      return `<tr>
        <td><b>${esc(g.mark)}</b></td>
        <td>T${Number(g.dia_mm || 16)} · ${esc(String(g.desc || "").slice(0, 26))}</td>
        <td><code>${esc(d2.bar_axis || "-")}</code></td>
        <td>${badge(vs.cross_section)}</td>
        <td>${badge(vs.elevation)}</td>
        <td>${badge(vs.plan)}</td>
        <td><b>${esc(d2.shape_tag || g.shape || "")}</b></td>
      </tr>`;
    }).join("");
    return `<details class="dl-d2d-map" open>
      <summary style="cursor:pointer;font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a))">📐 Template 2D Drafting Info (${grps.length} Bar Groups)</summary>
      <div style="overflow-x:auto;margin-top:6px">
        <table>
          <thead><tr><th>Mark</th><th>Bar Group</th><th>3D Axis</th><th>Cross-Section (XZ)</th><th>Elevation (YZ)</th><th>Plan (XY)</th><th>Shape</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </details>`;
  }

  function ensureMouseDesignerState() {
    const MD = typeof window !== "undefined" ? window.DL_REBAR_MOUSE_DESIGNER : null;
    if (!MD) return null;
    if (!state.mouseDesigner || state.mouseDesigner.compId !== state.activeComp) {
      state.mouseDesigner = MD.createInitialState(state.activeComp, state.cover);
      state.mouseDesigner.draftMark = `U${(state.customSprayGroups || []).length + 1}`;
    }
    return state.mouseDesigner;
  }

  function renderMouseDesignerHtml() {
    const MD = typeof window !== "undefined" ? window.DL_REBAR_MOUSE_DESIGNER : null;
    const ds = ensureMouseDesignerState();
    if (!MD || !ds) return `<div style="padding:24px;text-align:center;color:var(--ink2)">Visual Mouse Bar Designer loading…</div>`;
    // Populate available bridge components for direct in-fullscreen component switching (K-97)
    const { P: pObj, R: rObj } = getBridgeCtx();
    const _resFndP = String((rObj && rObj.pier && rObj.pier.fnd && rObj.pier.fnd.kind) || (pObj && (pObj.foundPier || pObj.found)) || "").toLowerCase();
    const _resFndA = String((rObj && rObj.ab && rObj.ab.f && rObj.ab.f.kind) || (pObj && (pObj.foundAbut || pObj.found)) || "").toLowerCase();
    const activeSet = (!state.showAllShapes && pObj && window.DL_REBAR && typeof window.DL_REBAR.resolveForBridge === "function")
      ? Object.keys(COMPONENTS).filter(id => {
          const c = COMPONENTS[id];
          if (id === state.activeComp) return true;
          const bt = String(pObj.type || "tbeam").toLowerCase();
          if (id === "box_2cell") return bt === "box";
          if (id === "solid_slab") return bt === "slab" || bt === "voided";
          if (id === "psci_girder") return bt === "psci";
          if (id === "composite_steel_girder") return bt === "splate" || bt === "sbox" || bt === "composite";
          if (id === "psc_box_1cell") return bt === "pscbox" || bt === "balcant";
          if (id === "tbeam_3g") return bt === "tbeam" || bt === "arch" || bt === "truss" || bt === "cstay" || bt === "susp";
          if (id === "open_footing") return _resFndP.includes("open") || _resFndP.includes("raft") || _resFndA.includes("open") || _resFndA.includes("raft");
          if (id === "well_caisson") return _resFndP.includes("well") || _resFndA.includes("well");
          if (id === "pile_cap") return _resFndP.includes("pile") || _resFndA.includes("pile");
          return Boolean(c);
        })
      : Object.keys(COMPONENTS);
    state.availableComponents = activeSet.map(id => ({ id, label: COMPONENTS[id] ? COMPONENTS[id].short : id }));
    state.activeCompLabel = COMPONENTS[state.activeComp] ? COMPONENTS[state.activeComp].short : state.activeComp;
    return MD.renderDesignerPanelHTML(ds, state, getActiveCompiledSprayGroups());
  }

  function openFullScreenMouseDesigner() {
    const ds = ensureMouseDesignerState();
    if (ds && !ds._userSetLayout) {
      ds.viewLayout = "split";
      ds.show3dPreview = true;
    }
    state.activeView = "mouse";
    rerenderTabbody();
  }

  // =========================================================================
  // 7. EXPORTS & CODE-RUNNING TEMPLATE AI (`POST /api/rebar-ai/suggest`)
  // =========================================================================
  function currentPayload() {
    return {
      component: state.activeComp,
      activeComp: state.activeComp,
      concreteGrade: state.concreteGrade,
      steelGrade: state.steelGrade,
      cover: state.cover,
      params: state.params,
      layers: state.layers,
      customShape3D: state.customShape3D || [],
      customSprayGroups: state.customSprayGroups || [],
      sprayGroups: getActiveCompiledSprayGroups(),
      customGroups3D: state.customGroups3D || [],
      activePattern: state.activePattern || "uniform_straight",
      cutRatio: Number(state.cutRatio != null ? state.cutRatio : 0.20),
      stirrupZone: state.stirrupZone || "zoned_3",
      templateId: state.activeTemplateId || "",
      templateName: state.activeTemplateName || "",
      codeRef: state.activeTemplateCodeRef || "",
      singleBarMode: state.view2dSingleBar !== false,
      cad_settings: (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.get === "function") ? window.DL_CAD_SETTINGS.get() : {},
    };
  }

  async function downloadServerFile(endpoint, fallbackName, bodyObj) {
    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyObj || currentPayload()),
      });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const blob = await resp.blob();
      const cd = resp.headers.get("Content-Disposition") || "";
      const m = cd.match(/filename="([^"]+)"/);
      const fname = (m && m[1]) || fallbackName;
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = fname;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 300);
      notify(`Downloaded ${fname}`);
    } catch (err) {
      notify("Export failed: " + err.message);
    }
  }

  function formatAiMd(text) {
    return esc(text || "")
      .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\r?\n/g, "<br>");
  }

  function syncBridgeStateQuietly(refreshMain3D = false) {
    state._suppressExternalRerender = true;
    try {
      if (typeof autosave === "function") autosave();
      if (typeof calc === "function") calc();
    } finally {
      state._suppressExternalRerender = false;
    }
    if (refreshMain3D && window.DL_3D && typeof window.DL_3D.refresh === "function") {
      try { window.DL_3D.refresh(); } catch (_) {}
    }
  }

  function jumpToMain3DRebarView() {
    syncBridgeStateQuietly(true);
    if (window.DL_BRIDGE && typeof window.DL_BRIDGE.switchTab === "function") {
      window.DL_BRIDGE.switchTab("checks");
    }
    setTimeout(() => {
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
      const p3 = document.getElementById("dl-3d-panel") || document.querySelector(".sketchbox");
      if (p3 && p3.scrollIntoView) p3.scrollIntoView({ behavior: "smooth", block: "center" });
      notify("Showing your active Rebar Templates live on the Full 1:1 3D Bridge!");
    }, 45);
  }

  function saveCurrentManualArrangementAsTemplate(customName, makeDefault) {
    const compKey = state.activeBridgeComp || COMPONENTS[state.activeComp].bridgeKey || "rcc_girder";
    const eng = computeEngineeringModel();
    const sprayList = getActiveCompiledSprayGroups();
    const firstGrp = state.layers[0] || (sprayList[0] ? { dia: sprayList[0].dia_mm, qty: sprayList[0].gap.gap_mm || sprayList[0].gap.count, mode: sprayList[0].gap.mode === "count" ? "count" : "spacing" } : { dia: 20, qty: 150, mode: "spacing" });
    const cleanName = String(customName || "").trim() || `${COMPONENTS[state.activeComp].short} Spray Template (${sprayList.length} Groups · T${firstGrp.dia})`;
    const studioSnap = {
      specVersion: 3,
      activeComp: state.activeComp,
      concreteGrade: state.concreteGrade,
      steelGrade: state.steelGrade,
      cover: state.cover,
      activePattern: state.activePattern,
      cutRatio: state.cutRatio,
      stirrupZone: state.stirrupZone,
      params: JSON.parse(JSON.stringify(state.params || {})),
      layers: JSON.parse(JSON.stringify(state.layers || [])),
      customShape3D: JSON.parse(JSON.stringify(state.customShape3D || [])),
      customSprayGroups: JSON.parse(JSON.stringify(state.customSprayGroups || [])),
      sprayGroups: JSON.parse(JSON.stringify(sprayList)),
    };
    const allDias = Array.from(new Set([
      ...state.layers.map(l => Number(l.dia)),
      ...sprayList.map(s => Number(s.dia_mm)),
    ].filter(Boolean)));
    const saved = window.DL_REBAR.addCustomTemplate(
      {
        specVersion: 3,
        component: compKey,
        studioComp: state.activeComp,
        name: cleanName,
        codeRef: `${state.concreteGrade} / ${state.steelGrade} · Cover ${state.cover}mm · Bar+Path+Gap (IRC:112)`,
        pattern: state.activePattern || "alternate_curtailed",
        curtailShare: state.curtailShare || 0.45,
        cutMin: Math.max(0.10, Number(state.cutRatio || 0.20) - 0.04),
        cutMax: Math.min(0.45, Number(state.cutRatio || 0.20) + 0.06),
        stirrupZone: state.stirrupZone || "zoned_3",
        allowedDias: allDias.length ? allDias : [20],
        preferredDiaMm: Number(firstGrp.dia || 20),
        preferredQty: Number(firstGrp.qty || 150),
        preferredMode: firstGrp.mode || "spacing",
        studioState: studioSnap,
        customShape3D: JSON.parse(JSON.stringify(state.customShape3D || [])),
        sprayGroups: JSON.parse(JSON.stringify(sprayList)),
        customSprayGroups: JSON.parse(JSON.stringify(state.customSprayGroups || [])),
        customGroups3D: [],
        totalSteelKg: +eng.totalSteelKg.toFixed(2),
        steelRatioKgM3: +eng.ratioKgM3.toFixed(2),
        concreteM3: +eng.concVol.toFixed(3),
        irc112Pass: Boolean(eng.ircOk),
      },
      { setAsDefault: Boolean(makeDefault) }
    );
    state.activeTemplateId = saved.id;
    state.activeTemplateName = saved.name;
    state.lastCreatedTplId = saved.id;
    const { P: pObj } = getBridgeCtx();
    if (pObj) {
      if (!pObj.rebarTplCfg || typeof pObj.rebarTplCfg !== "object") pObj.rebarTplCfg = {};
      pObj.rebarTplCfg[compKey] = {
        mode: makeDefault ? "default" : "manual",
        templateId: saved.id,
        customSizing: false,
      };
    }
    syncBridgeStateQuietly(true);
    state.leftSubTab = "templates";
    rerenderTabbody();
    notify(makeDefault ? `Saved "${saved.name}" & set as ★ Default Template!` : `Saved "${saved.name}" & applied to bridge!`);
    return saved;
  }

  function applyTemplateDataFromBackend(data) {
    const st = data.state || {};
    if (st.activeComp && COMPONENTS[st.activeComp]) {
      state.activeComp = st.activeComp;
      state.activeBridgeComp = COMPONENTS[st.activeComp].bridgeKey || state.activeBridgeComp;
    }
    if (st.concreteGrade) state.concreteGrade = st.concreteGrade;
    if (st.steelGrade) state.steelGrade = st.steelGrade;
    if (st.cover) state.cover = Number(st.cover);
    if (st.params) state.params = st.params;
    const hasCustom3D = Array.isArray(data.custom_groups_3d) && data.custom_groups_3d.length > 0;
    const incomingSpray = Array.isArray(data.custom_spray_groups)
      ? data.custom_spray_groups
      : (Array.isArray(st.customSprayGroups) ? st.customSprayGroups : null);
    if (Array.isArray(st.layers)) {
      const pal = ["#ef4444", "#f59e0b", "#3b82f6", "#10b981", "#a855f7", "#06b6d4"];
      state.layers = st.layers.map((l, idx) => normalizeLayerBlock({
        ...l,
        color: l.color || pal[idx % pal.length],
        visible: l.visible !== false,
      }, idx, state.activeComp));
    }
    if (incomingSpray) {
      state.customSprayGroups = JSON.parse(JSON.stringify(incomingSpray));
    } else if (data.created_template && Array.isArray(data.created_template.customSprayGroups)) {
      state.customSprayGroups = JSON.parse(JSON.stringify(data.created_template.customSprayGroups));
    }
    if (Array.isArray(data.custom_groups_3d)) {
      state.customGroups3D = data.custom_groups_3d;
    }

    let savedTpl = null;
    if (data.created_template && window.DL_REBAR && typeof window.DL_REBAR.addCustomTemplate === "function") {
      const ct = data.created_template;
      state.activePattern = ct.pattern || state.activePattern;
      state.cutRatio = Number(ct.cutMin || 0.20);
      state.stirrupZone = ct.stirrupZone || "zoned_3";
      state.activeTemplateName = ct.name || "AI Custom Template";
      state.activeTemplateCodeRef = ct.codeRef || "IRC:112 / IS:2502";

      // Backend already persisted to server store (`skipServerPersist: true` avoids duplicate POST)
      savedTpl = window.DL_REBAR.addCustomTemplate(
        {
          ...ct,
          component: ct.comp || ct.component || state.activeBridgeComp,
          aiCreated: true,
        },
        { skipServerPersist: true }
      );
      state.activeTemplateId = savedTpl.id;
      state.lastCreatedTplId = savedTpl.id;
      state.leftSubTab = "templates";
      if (state.activeView !== "2d" && state.activeView !== "bbs") state.activeView = "3d";

      const { P: pObj } = getBridgeCtx();
      if (pObj) {
        if (!pObj.rebarTplCfg || typeof pObj.rebarTplCfg !== "object") pObj.rebarTplCfg = {};
        const bKey = savedTpl.component;
        pObj.rebarTplCfg[bKey] = { mode: "manual", templateId: savedTpl.id, customSizing: false };
        state.activeBridgeComp = bKey;
        syncBridgeStateQuietly(true);
      }
    } else {
      syncLiveStudioEditsToBridgeCfg(true);
    }
    if (threeCtx) threeCtx.autoFrame = true;
    return savedTpl;
  }

  function getTemplateAiSpeechText(m) {
    if (!m) return "";
    if (m.plainText && String(m.plainText).trim()) return String(m.plainText).trim();
    const rawHtml = String(m.html || "")
      .replace(/<details\b[^>]*>[\s\S]*?<\/details>/gi, " ")
      .replace(/<[^>]+>/g, " ");
    return rawHtml.replace(/\s+/g, " ").trim();
  }

  function renderTemplateAiMsgHeader(m, idx) {
    if (!m || m.sender !== "ai") return "";
    const vKey = `tpl:${idx}`;
    const isSpk = Boolean(window.DL_VOICE && window.DL_VOICE.isSpeaking(vKey));
    const isLoad = Boolean(window.DL_VOICE && window.DL_VOICE.isSpeakingLoading(vKey));
    const listenBtn = !m.streaming
      ? `<button type="button" class="dl-msg-listen-btn ${isSpk ? "is-speaking" : ""}" data-rs-listen-idx="${idx}" data-voice-key="${vKey}" title="Template AI का जवाब सुनें / रोकें">${isLoad ? "⏳ Loading..." : (isSpk ? "⏹ Stop" : "🔊 Listen")}</button>`
      : "";
    return `<div class="dl-rs-msg-hdr"><span style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--green)">✦ ${esc(m.title || "Template AI")}</span>${listenBtn}</div>`;
  }

  function syncTemplateAiVoiceUi() {
    if (!window.DL_VOICE) return;
    const snap = window.DL_VOICE.getSnapshot();
    const micBtn = document.getElementById("rs-ai-mic-btn");
    if (micBtn) {
      const listening = snap.listeningScope === "template_ai";
      const transcribing = snap.transcribingScope === "template_ai";
      micBtn.classList.toggle("is-listening", listening);
      micBtn.textContent = transcribing ? "⏳ ..." : (listening ? "⏹ Listening" : "🎙 Speak");
      micBtn.title = listening ? "बोलना रोकने के लिए दबाएँ (Stop Speak)" : "बोलकर सरिया निर्देश दें (Voice Input — Speak)";
    }
    const vLangBtn = document.getElementById("rs-ai-vlang-btn");
    if (vLangBtn) {
      vLangBtn.textContent = snap.lang === "en-IN" ? "EN" : "हिं";
      vLangBtn.title = snap.lang === "en-IN" ? "Voice Language: English (India) — Click for Hindi" : "Voice Language: हिंदी / Hinglish — Click for English";
    }
    const autoBtn = document.getElementById("rs-ai-auto-listen-btn");
    if (autoBtn) {
      const on = Boolean(snap.autoListen && snap.autoListen.template_ai);
      autoBtn.classList.toggle("is-auto-on", on);
      autoBtn.textContent = on ? "🔊 Auto ●" : "🔊 Auto";
    }
    const logEl = document.getElementById("rs-ai-log");
    if (logEl) {
      logEl.querySelectorAll(".dl-msg-listen-btn").forEach(btn => {
        const key = btn.dataset.voiceKey || "";
        const active = Boolean(key && snap.speakingKey === key);
        const loading = Boolean(active && snap.speakingLoading);
        btn.classList.toggle("is-speaking", active);
        btn.textContent = loading ? "⏳ Loading..." : (active ? "⏹ Stop" : "🔊 Listen");
      });
    }
  }

  function updateAiLogDomOnly() {
    const logEl = document.getElementById("rs-ai-log");
    if (!logEl) return;
    logEl.innerHTML = state.aiLog.map((m, idx) => `
      <div class="dl-rs-msg ${m.sender === "user" ? "usr" : ""}" data-ai-msg-idx="${idx}">
        ${renderTemplateAiMsgHeader(m, idx)}
        <div class="dl-rs-msg-body">${m.html}</div>
      </div>`).join("");
    bindAiLogInlineButtons(logEl);
    syncTemplateAiVoiceUi();
    logEl.scrollTop = logEl.scrollHeight;
  }

  function updateSingleAiMsgDom(msgIdx) {
    const logEl = document.getElementById("rs-ai-log");
    if (!logEl) return;
    const m = state.aiLog[msgIdx];
    if (!m) return;
    let rowEl = logEl.querySelector(`[data-ai-msg-idx="${msgIdx}"]`);
    if (!rowEl) {
      rowEl = document.createElement("div");
      rowEl.className = `dl-rs-msg ${m.sender === "user" ? "usr" : ""}`;
      rowEl.setAttribute("data-ai-msg-idx", String(msgIdx));
      rowEl.innerHTML = `${renderTemplateAiMsgHeader(m, msgIdx)}<div class="dl-rs-msg-body"></div>`;
      logEl.appendChild(rowEl);
    } else if (m.sender === "ai") {
      const hdrEl = rowEl.querySelector(".dl-rs-msg-hdr");
      if (hdrEl) {
        hdrEl.outerHTML = renderTemplateAiMsgHeader(m, msgIdx);
      }
    }
    const bodyEl = rowEl.querySelector(".dl-rs-msg-body");
    if (bodyEl) bodyEl.innerHTML = m.html;
    bindAiLogInlineButtons(rowEl);
    syncTemplateAiVoiceUi();
    logEl.scrollTop = logEl.scrollHeight;
  }

  function bindAiLogInlineButtons(rootEl) {
    if (!rootEl) return;
    rootEl.querySelectorAll("[data-rs-listen-idx]").forEach(btn => {
      btn.onclick = () => {
        if (!window.DL_VOICE) return;
        const mIdx = Number(btn.dataset.rsListenIdx);
        const msg = state.aiLog[mIdx];
        const spoken = getTemplateAiSpeechText(msg);
        if (!spoken) return;
        window.DL_VOICE.toggleSpeak(spoken, { scope: "template_ai", key: `tpl:${mIdx}` });
      };
    });
    rootEl.querySelectorAll("[data-rs-chat-set-def]").forEach(btn => {
      btn.onclick = () => {
        const tid = btn.dataset.rsChatSetDef;
        const ck = btn.dataset.rsChatComp || state.activeBridgeComp;
        if (window.DL_REBAR && typeof window.DL_REBAR.setDefaultTemplate === "function") {
          window.DL_REBAR.setDefaultTemplate(ck, tid, true);
          syncBridgeStateQuietly(false);
          btn.textContent = "★ Set as Default ✓";
          btn.disabled = true;
          refreshLeftAndCenterInPlace();
          notify("Set as ★ Default Template! It will appear in the Main 3D Bridge View.");
        }
      };
    });
    rootEl.querySelectorAll("[data-rs-chat-view-3d]").forEach(btn => {
      btn.onclick = () => jumpToMain3DRebarView();
    });
  }

  function refreshLeftAndCenterInPlace() {
    // Update left component/template cards, header subtitle, 3D cage, and legend WITHOUT wiping `#rs-ai-log` or `#rs-ai-inp`!
    const tb = document.getElementById("tabbody");
    if (!tb || !document.getElementById("dl-rebar-studio-root")) return;
    const savedLogHtml = document.getElementById("rs-ai-log")?.innerHTML;
    const savedInpVal = document.getElementById("rs-ai-inp")?.value || "";
    const hadFocus = document.activeElement && document.activeElement.id === "rs-ai-inp";
    rerenderTabbody();
    const newInp = document.getElementById("rs-ai-inp");
    if (newInp) {
      newInp.value = savedInpVal;
      if (hadFocus) newInp.focus();
    }
    if (savedLogHtml && state.sendingAi) {
      const logEl = document.getElementById("rs-ai-log");
      if (logEl) {
        logEl.innerHTML = savedLogHtml;
        bindAiLogInlineButtons(logEl);
        logEl.scrollTop = logEl.scrollHeight;
      }
    }
  }

  async function sendRebarAiPrompt(rawPrompt, opts = {}) {
    const q = String(rawPrompt || "").trim();
    if (!q) return;
    const isAutoFixTurn = Boolean(opts && opts._isAutoFixTurn);
    const inpEl = document.getElementById("rs-ai-inp");
    if (!isAutoFixTurn && inpEl && inpEl.value.trim() === q) inpEl.value = "";

    if (!isAutoFixTurn) {
      state.aiLog.push({ sender: "user", title: "You", html: esc(q) });
      updateSingleAiMsgDom(state.aiLog.length - 1);
    }

    if (state.sendingAi && !isAutoFixTurn) {
      state.aiQueued.push(q);
      return;
    }

    if (!isAutoFixTurn) pushHistory();
    state.sendingAi = true;
    const liveMsg = {
      sender: "ai",
      title: isAutoFixTurn ? "Template AI · 3D Self-Correction" : "Template AI",
      streaming: true,
      plainText: "",
      html: `<i style="color:var(--ink2)">${isAutoFixTurn ? "Capturing 3D feedback &amp; correcting bar alignment..." : "Thinking..."}</i>`,
    };
    state.aiLog.push(liveMsg);
    const liveMsgIdx = state.aiLog.length - 1;
    updateSingleAiMsgDom(liveMsgIdx);

    let streamedText = "";
    let streamedReasoning = "";
    let doneData = null;
    let appliedTpl = null;
    let backendVisualAudit = null;
    let autoFollowupPrompt = "";

    // FIX B-2: ZERO synchronous WebGL PNG capture before sending! Only send snapshot if auto-fixing an explicit visual defect.
    const preWebglSnap = (opts && opts.webglSnapshotB64) || undefined;
    const preBounds = (opts && opts.webglBoundsIssues) || auditLiveThreeSceneBounds().issues;

    const renderThoughtHtml = (rTxt, isStreaming) => {
      if (!rTxt || !rTxt.trim()) return "";
      return `<details class="dl-thought-box" ${isStreaming ? "open" : ""} style="margin-bottom:8px"><summary>🧠 Thought Process${isStreaming ? " — Reasoning..." : ""}</summary><div class="dl-thought-body">${esc(rTxt)}</div></details>`;
    };

    try {
      const resp = await fetch("/api/rebar-ai/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: q,
          thinking_level: state.thinkingLevel || "standard",
          state: currentPayload(),
          spray_groups: getActiveCompiledSprayGroups(),
          custom_spray_groups: state.customSprayGroups || [],
          custom_groups_3d: state.customGroups3D || [],
          bridge_comp: state.activeBridgeComp,
          llm_history: state.aiHistory,
          webgl_snapshot_b64: preWebglSnap,
          webgl_bounds_issues: preBounds && preBounds.length ? preBounds : undefined,
        }),
      });
      if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buf = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let sepIdx;
        while ((sepIdx = buf.indexOf("\n\n")) >= 0) {
          const frame = buf.slice(0, sepIdx);
          buf = buf.slice(sepIdx + 2);
          let evName = "message";
          let dataLine = "";
          frame.split(/\r?\n/).forEach(l => {
            if (l.startsWith("event:")) evName = l.slice(6).trim();
            else if (l.startsWith("data:")) dataLine += l.slice(5).trim();
          });
          if (!dataLine) continue;
          let parsed = null;
          try { parsed = JSON.parse(dataLine); } catch (_) { continue; }

          if (evName === "reasoning" && parsed.text) {
            streamedReasoning += parsed.text;
            liveMsg.html = `${renderThoughtHtml(streamedReasoning, !streamedText)}${streamedText ? `<div>${formatAiMd(streamedText)}</div>` : ""}`;
            updateSingleAiMsgDom(liveMsgIdx);
          } else if (evName === "delta" && parsed.text) {
            streamedText += parsed.text;
            liveMsg.html = `${renderThoughtHtml(streamedReasoning, false)}<div>${formatAiMd(streamedText)}</div>`;
            updateSingleAiMsgDom(liveMsgIdx);
          } else if (evName === "step" && parsed.label) {
            if (!streamedText) {
              liveMsg.html = `${renderThoughtHtml(streamedReasoning, false)}<i style="color:var(--ink2)">&#9881; ${esc(parsed.label)}...</i>`;
              updateSingleAiMsgDom(liveMsgIdx);
            }
          } else if (evName === "visual_audit") {
            backendVisualAudit = parsed;
          } else if (evName === "template_ready") {
            appliedTpl = applyTemplateDataFromBackend(parsed);
            if (parsed.visual_audit) backendVisualAudit = parsed.visual_audit;
            // Rebuild 3D cage OR live 2D Multi-View SVG immediately without wiping chat DOM!
            if (state.activeView === "3d") {
              rebuild3DCage();
            } else if (state.activeView === "2d") {
              const svgHost = document.getElementById("rs-svg-host");
              if (svgHost) svgHost.innerHTML = render2DGfcSvg(computeEngineeringModel());
            }
          } else if (evName === "done") {
            doneData = parsed;
          }
        }
      }

      if (doneData) {
        if (Array.isArray(doneData.llm_history)) state.aiHistory = doneData.llm_history;
        if (doneData.visual_audit) backendVisualAudit = doneData.visual_audit;
        if (!appliedTpl && doneData.created_template) {
          appliedTpl = applyTemplateDataFromBackend(doneData);
        }

        // Refresh Left Template list & 3D cage once cleanly without losing chat/input state!
        let postSnapUrl = "";
        let postBounds = { ok: true, issues: [] };
        if (appliedTpl || backendVisualAudit) {
          refreshLeftAndCenterInPlace();
          postBounds = auditLiveThreeSceneBounds();
          // Lightweight non-blocking Blob URL montage (zero 800KB base64 string in DOM!)
          postSnapUrl = (backendVisualAudit && backendVisualAudit.snapshot_url) || (await capture3DTemplateMontageAsync());
        }

        const finalReply = doneData.reply || streamedText || "";
        const sm = doneData.summary || {};
        const codeBlock = doneData.executed_code
          ? `<details style="margin-top:8px"><summary style="cursor:pointer;font-size:var(--dl-fs-label,12px);font-weight:700;color:#0284c7">View Executed Python Code</summary><pre style="margin:6px 0 0;padding:8px;border-radius:6px;background:#0f172a;color:#e2e8f0;font-size:var(--dl-fs-label,12px);overflow-x:auto">${esc(doneData.executed_code)}</pre></details>`
          : "";
        const isAlreadyDef = appliedTpl && window.DL_REBAR && window.DL_REBAR.getDefaultTemplateForComp && window.DL_REBAR.getDefaultTemplateForComp(appliedTpl.component) === appliedTpl.id;
        const newBadge = appliedTpl
          ? `<div class="dl-rs-new-banner">
              <div>✓ <b>New Template Active:</b> ${esc(appliedTpl.name)}</div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px">
                <button type="button" class="dl-rs-btn dl-rs-btn-star" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)" data-rs-chat-set-def="${esc(appliedTpl.id)}" data-rs-chat-comp="${esc(appliedTpl.component)}" ${isAlreadyDef ? "disabled" : ""}>${isAlreadyDef ? "★ Default ✓" : "★ Set Default"}</button>
                <button type="button" class="dl-rs-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)" data-rs-chat-view-3d="1">👁 Main 3D</button>
              </div>
            </div>`
          : "";
        const statRow = appliedTpl
          ? `<div class="dl-rs-ai-stat">Concrete: <b>${Number(sm.concrete_m3 || 0).toFixed(2)} m³</b> · Steel: <b>${Number(sm.total_steel_kg || 0).toFixed(1)} kg</b> (${Number(sm.steel_ratio_kg_m3 || 0).toFixed(1)} kg/m³) · IRC:112: <b style="color:${sm.irc112_pass ? "var(--green,#059669)" : "var(--amber,#d97706)"}">${sm.irc112_pass ? "PASS" : "CHECK"}</b></div>`
          : "";

        const snapImgSrc = postSnapUrl || (backendVisualAudit && backendVisualAudit.snapshot_url) || "";
        const allOkVis = postBounds.ok && (!backendVisualAudit || backendVisualAudit.visual_ok !== false);
        const visFeedbackHtml = snapImgSrc
          ? `<details style="margin-top:8px"><summary style="cursor:pointer;font-size:var(--dl-fs-label,12px);font-weight:700;color:${allOkVis ? "var(--green,#059669)" : "var(--amber,#d97706)"}">📸 3D Visual Check ${allOkVis ? "Verified" : "Inspecting"}</summary><div style="margin-top:6px"><img src="${snapImgSrc}" alt="3D Rebar Inspection Montage" loading="lazy" style="width:100%;border-radius:7px;border:1px solid var(--border,var(--line,#334155));display:block"/></div></details>`
          : "";

        const finalReasoning = (doneData && doneData.reasoning) || streamedReasoning || "";
        liveMsg.streaming = false;
        liveMsg.plainText = finalReply;
        liveMsg.html = `${renderThoughtHtml(finalReasoning, false)}<div>${formatAiMd(finalReply)}</div>${newBadge}${statRow}${visFeedbackHtml}${codeBlock}`;
        updateSingleAiMsgDom(liveMsgIdx);

        if (finalReply && !isAutoFixTurn && window.DL_VOICE && window.DL_VOICE.isAutoListen("template_ai")) {
          window.DL_VOICE.speak(finalReply, { scope: "template_ai", key: `tpl:${liveMsgIdx}` });
        }

        if (!postBounds.ok && !isAutoFixTurn && appliedTpl) {
          autoFollowupPrompt = `Visual 3D WebGL inspection detected bar placement issue(s): ${postBounds.issues.join("; ")}. Call capture_and_inspect_3d_template and rebuild the template using semantic axis-locked methods (tb.place_longitudinal_bars / tb.place_transverse_bars / tb.place_closed_stirrups) so 0 bars protrude outside concrete.`;
          state._pendingAutoFixIssues = postBounds.issues;
        }
      }
    } catch (err) {
      liveMsg.streaming = false;
      liveMsg.plainText = err.message || "";
      liveMsg.html = `<span style="color:#dc2626">${esc(err.message)}</span>`;
      updateSingleAiMsgDom(liveMsgIdx);
    } finally {
      liveMsg.streaming = false;
      state.sendingAi = false;
      updateSingleAiMsgDom(liveMsgIdx);
      if (autoFollowupPrompt) {
        const issFix = state._pendingAutoFixIssues || [];
        state._pendingAutoFixIssues = [];
        await sendRebarAiPrompt(autoFollowupPrompt, {
          _isAutoFixTurn: true,
          webglBoundsIssues: issFix,
        });
      } else if (state.aiQueued.length > 0) {
        const nextQ = state.aiQueued.shift();
        sendRebarAiPrompt(nextQ);
      }
    }
  }

  // =========================================================================
  // 8. FULL-WIDTH SCOPED CSS & UNIFIED 3-COLUMN STUDIO RENDERER
  // =========================================================================
  function injectStudioCSS() {
    if (document.getElementById("dl-rebar-studio-css")) return;
    const st = document.createElement("style");
    st.id = "dl-rebar-studio-css";
    st.textContent = `
      .dl-rs-wrap { border:1px solid var(--border,var(--line,#e2e8f0)); border-radius:14px; background:var(--card,var(--panel,#ffffff)); overflow:hidden; margin-top:4px; box-shadow:0 6px 24px rgba(15,23,42,0.06); }
      .dl-rs-top { display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:nowrap; padding:8px 12px; background:var(--bg,var(--paper,#f8fafc)); border-bottom:1px solid var(--border,var(--line,#e2e8f0)); min-height:46px; }
      .dl-rs-title { font-size:var(--dl-fs-subhead,14px); font-weight:800; color:var(--text,var(--ink,#0f172a)); margin:0; display:flex; align-items:center; gap:7px; flex-wrap:nowrap; min-width:0; }
      .dl-rs-sub { font-size:var(--dl-fs-label,12px); color:var(--muted,var(--ink2,#475569)); margin-top:3px; }
      .dl-rs-btns { display:flex; align-items:center; gap:6px; flex-wrap:nowrap; flex-shrink:0; }
      .dl-rs-btn { display:inline-flex; align-items:center; justify-content:center; gap:4px; height:var(--dl-ctl-h-sm,28px); min-height:0; padding:0 10px; border-radius:7px; border:1px solid var(--border,var(--line,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); color:var(--text,var(--ink,#0f172a)); font-size:var(--dl-fs-label,12px); font-weight:600; cursor:pointer; transition:all 0.14s ease; white-space:nowrap; }
      .dl-rs-btn:hover { border-color:var(--green); color:var(--green); }
      .dl-rs-btn-pri { background:var(--green); border-color:var(--green); color:var(--green-ink,#ffffff) !important; }
      .dl-rs-btn-pri:hover { opacity:0.92; }
      .dl-rs-btn-back { background:var(--bg,var(--paper,#f8fafc)); border:1.5px solid var(--muted,var(--ink2,#475569)); color:var(--text,var(--ink,#0f172a)); font-weight:700; }
      .dl-rs-grid { display:grid; grid-template-columns: 296px minmax(0, 1fr); min-height:600px; }
      @media (max-width: 1024px) and (min-width: 681px) { .dl-rs-grid { grid-template-columns: 248px minmax(0, 1fr); } }
      @media (max-width: 680px) { .dl-rs-grid { grid-template-columns: 1fr; } }
      .dl-rs-left { border-right:1px solid var(--border,var(--line,#e2e8f0)); display:flex; flex-direction:column; background:var(--bg,var(--paper,#f8fafc)); min-width:0; max-height:640px; }
      .dl-rs-center { display:flex; flex-direction:column; min-width:0; background:var(--card,var(--panel,#ffffff)); }
      .dl-rs-split { display:grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr); min-height:540px; background:#0f172a; }
      @media (max-width: 1120px) { .dl-rs-split { grid-template-columns: 1fr; } }
      .dl-rs-split-right { border-left:1px solid rgba(148,163,184,0.22); background:#0f172a; padding:10px; display:flex; flex-direction:column; min-width:0; overflow:auto; max-height:540px; }
      .dl-rs-depthbar { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; padding:8px 16px; border-bottom:1px solid var(--border,var(--line,#e2e8f0)); background:linear-gradient(90deg, rgba(6,182,212,0.10), rgba(15,118,110,0.06)); font-size:var(--dl-fs-label,12px); }
      .dl-rs-more-menu { position:relative; display:inline-block; }
      .dl-rs-more-menu > summary { list-style:none; }
      .dl-rs-more-menu > summary::-webkit-details-marker { display:none; }
      .dl-rs-more-pop { position:absolute; right:0; top:calc(100% + 6px); z-index:45; background:var(--card,var(--panel,#ffffff)); border:1px solid var(--border,var(--line,#e2e8f0)); border-radius:10px; padding:6px; box-shadow:0 10px 28px rgba(15,23,42,0.16); display:flex; flex-direction:column; gap:5px; min-width:190px; }
      .dl-rs-sec-hdr { padding:9px 12px 6px; font-size:var(--dl-fs-label,12px); font-weight:800; letter-spacing:0.04em; text-transform:uppercase; color:var(--muted,var(--ink2,#475569)); display:flex; justify-content:space-between; align-items:center; }
      .dl-rs-comp-list { display:grid; grid-template-columns:1fr; gap:5px; padding:0 10px 8px; border-bottom:1px solid var(--border,var(--line2,#e2e8f0)); max-height:210px; overflow-y:auto; }
      .dl-rs-ccard { padding:6px 9px; border-radius:7px; border:1px solid var(--border,var(--line,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); color:var(--text,var(--ink,#0f172a)); font-size:var(--dl-fs-label,12px); font-weight:600; text-align:left; cursor:pointer; display:flex; flex-direction:column; gap:1px; }
      .dl-rs-ccard small { font-size:var(--dl-fs-label,12px); color:var(--muted,var(--ink2,#475569)); font-weight:500; }
      .dl-rs-ccard.on { border-color:var(--green); background:var(--greenSoft); color:var(--green); font-weight:800; box-shadow:0 2px 8px rgba(10,107,72,0.10); }
      .dl-rs-subtabs { display:grid; grid-template-columns:1fr 1fr; border-bottom:1px solid var(--border,var(--line,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); }
      .dl-rs-stbtn { padding:9px 8px; font-size:var(--dl-fs-label,12px); font-weight:700; background:none; border:0; border-bottom:2.5px solid transparent; color:var(--muted,var(--ink2,#475569)); cursor:pointer; }
      .dl-rs-stbtn.on { color:var(--green); border-bottom-color:var(--green); background:var(--bg,var(--paper,#f8fafc)); }
      .dl-rs-scroll { padding:12px; overflow-y:auto; max-height:470px; display:flex; flex-direction:column; gap:9px; flex:1; }
      .dl-rs-tpl-card { padding:10px 12px; border-radius:10px; border:1px solid var(--border,var(--line,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); cursor:pointer; transition:all 0.14s ease; }
      .dl-rs-tpl-card:hover { border-color:var(--green); }
      .dl-rs-tpl-card.on { border:2px solid var(--green); background:var(--greenSoft); }
      .dl-rs-tpl-card.is-new { box-shadow:0 0 0 2px rgba(16,185,129,0.28); }
      .dl-rs-pill { display:inline-block; padding:2px 7px; border-radius:99px; font-size:var(--dl-fs-micro,11px); font-weight:800; background:var(--green); color:var(--green-ink,#ffffff); }
      .dl-rs-pill-new { background:#0284c7; color:#ffffff; }
      .dl-rs-pill-star { background:#d97706; color:#ffffff; }
      .dl-rs-btn-star { border-color:var(--border,var(--line,#e2e8f0)) !important; color:var(--muted,var(--ink2,#475569)) !important; background:var(--bg,var(--paper,#f8fafc)) !important; font-weight:600 !important; }
      .dl-rs-btn-star:hover { border-color:#d97706 !important; color:var(--amber,#b45309) !important; background:var(--amberSoft,#fffbeb) !important; }
      .dl-rs-btn-star.is-def { background:#d97706 !important; border-color:#b45309 !important; color:#ffffff !important; font-weight:800 !important; }
      .dl-rs-btn-3d { background:#1d4ed8 !important; border-color:#1d4ed8 !important; color:#ffffff !important; font-weight:700 !important; }
      .dl-rs-vbar { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; padding:8px 14px; border-bottom:1px solid var(--border,var(--line,#e2e8f0)); background:var(--bg,var(--paper,#f8fafc)); }
      .dl-rs-3dhost { width:100%; height:540px; position:relative; overflow:hidden; background:#0f172a; }
      .dl-rs-legend { display:flex; flex-wrap:wrap; gap:7px; padding:10px 14px; border-top:1px solid var(--border,var(--line,#e2e8f0)); background:var(--bg,var(--paper,#f8fafc)); align-items:center; }
      .dl-rs-leg-pill { display:inline-flex; align-items:center; gap:6px; padding:4px 9px; border-radius:99px; border:1px solid var(--border,var(--line,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); font-size:var(--dl-fs-label,12px); color:var(--text,var(--ink,#0f172a)); cursor:pointer; }
      .dl-rs-leg-pill.off { opacity:0.42; text-decoration:line-through; }
      .dl-rs-ai-hdr { padding:14px 16px; border-bottom:1px solid var(--border,var(--line,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); display:flex; justify-content:space-between; align-items:center; gap:8px; }
      .dl-rs-ai-log { padding:16px; overflow-y:auto; max-height:465px; display:flex; flex-direction:column; gap:12px; flex:1; }
      .dl-rs-msg { padding:12px 14px; border-radius:12px; font-size:var(--dl-fs-body,13px); line-height:1.54; border:1px solid var(--border,var(--line2,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); color:var(--text,var(--ink,#0f172a)); box-shadow:0 1px 4px rgba(15,23,42,0.04); }
      .dl-rs-msg.usr { background:var(--green); color:var(--green-ink,#ffffff); border-color:var(--green); align-self:flex-end; max-width:88%; border-radius:12px 12px 3px 12px; }
      .dl-rs-new-banner { margin-top:8px; padding:7px 10px; border-radius:8px; background:var(--greenSoft); border:1px solid var(--green); color:var(--green); font-size:var(--dl-fs-label,12px); }
      .dl-rs-ai-stat { margin-top:8px; padding:6px 9px; border-radius:6px; background:var(--bg,var(--paper,#f8fafc)); font-family:var(--mono,monospace); font-size:var(--dl-fs-label,12px); color:var(--text,var(--ink,#0f172a)); }
      .dl-rs-ai-chips { padding:8px 14px 0; display:flex; flex-wrap:wrap; gap:6px; }
      .dl-rs-chip { padding:5px 10px; border-radius:99px; border:1px solid var(--border,var(--line,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); color:var(--text,var(--ink,#0f172a)); font-size:var(--dl-fs-label,12px); cursor:pointer; }
      .dl-rs-chip:hover { border-color:var(--green); background:var(--greenSoft); color:var(--green); }
      .dl-rs-ai-form { padding:12px 14px 14px; border-top:1px solid var(--border,var(--line2,#e2e8f0)); background:var(--card,var(--panel,#ffffff)); display:flex; flex-direction:column; gap:8px; }
      .dl-rs-ai-form textarea { width:100%; min-height:60px; max-height:120px; resize:vertical; padding:9px 12px; border-radius:10px; border:1px solid var(--border,var(--line,#e2e8f0)); background:var(--bg,var(--paper,#f8fafc)); color:var(--text,var(--ink,#0f172a)); font-size:var(--dl-fs-body,13px); line-height:1.45; }
      .dl-rs-ai-form textarea:focus { outline:none; border-color:var(--green); }
      .dl-rs-lcard { border:1px solid var(--border,var(--line,#e2e8f0)); border-radius:9px; padding:9px 10px; background:var(--card,var(--panel,#ffffff)); }
      .dl-rs-lcard select, .dl-rs-lcard input[type="number"], .dl-rs-lcard input[type="text"] { height:var(--dl-ctl-h-sm,28px) !important; min-height:0 !important; padding:2px 7px !important; font-size:var(--dl-fs-label,12px) !important; border:1px solid var(--border,var(--line,#e2e8f0)); border-radius:6px; background:var(--bg,var(--paper,#f8fafc)); color:var(--text,var(--ink,#0f172a)); box-sizing:border-box; }
    `;
    document.head.appendChild(st);
  }

  function contextualPromptsForComp(cid) {
    if (cid === "pier_circ" || cid === "pier_rect") {
      return [
        "Make Seismic Zone V pier template with 24-T28 & spiral @ 95mm",
        "Switch to Rectangular Pier 1.5x1.0m with inner diamond seismic ties",
        "Create staggered mid-height cut-off template per IRC:SP:114",
      ];
    }
    if (cid === "box_2cell") {
      return [
        "Make 2-cell box template with T20 @ 125mm slab & inward end-wall hooks",
        "Optimize alternate curtailed slab bars for minimum steel per SP:34",
        "Upgrade box culvert cover to 75mm and M40 concrete",
      ];
    }
    if (cid === "pile_cap" || cid === "abutment") {
      return [
        "Optimize earth-face 50% staggered cut-off template per IRC:112",
        "Upgrade foundation cage to T25 @ 125mm U-mat & 16-T25 pile bars",
        "Apply Seismic Zone V confinement @ 100mm c/c",
      ];
    }
    return [
      "Create SP:34 45° cranked bar template with T20 @ 125mm c/c",
      "Make 2-layer curtailed T-beam with 6-T32, 4-T25 & 3-zone stirrups @ 100",
      "Optimize economical alternate bar diameters per IRC:112",
    ];
  }

  function renderTabHTML(passedRes) {
    ensureInitializedFromBridge();
    injectStudioCSS();

    const ctx = getBridgeCtx();
    const pObj = ctx.P;
    const r = passedRes || ctx.res;
    const rep = (window.DL_REBAR && typeof window.DL_REBAR.resolveForBridge === "function" && r && pObj)
      ? window.DL_REBAR.resolveForBridge(r, pObj)
      : null;

    const eng = computeEngineeringModel();
    const comp = COMPONENTS[state.activeComp];

    // 1. Bridge Components List (synced to active bridge, with crystal-clear Girder vs Cast-in-Situ Deck ownership!)
    const activeBt = String((pObj && pObj.type) || "tbeam").toLowerCase();
    const isGirderBridgeUi = ["tbeam", "psci", "box", "extra"].includes(activeBt);
    let compCardsHtml = "";
    if (!state.showAllShapes && rep && Array.isArray(rep.activeKeys) && rep.activeKeys.length > 0) {
      compCardsHtml = rep.activeKeys.map(bk => {
        const bItem = rep.byComponent[bk];
        const info = BRIDGE_COMP_LABELS[bk] || { title: bk, icon: "▦" };
        let cardTitle = info.title;
        let ownerNote = "";
        if (bk === "rcc_girder") {
          cardTitle = activeBt === "psci" ? "PSC I-Girder + PT Cables" : ((activeBt === "box" || activeBt === "extra") ? "PSC Box + PT Cables" : "RCC T-Beam Girder");
        } else if (bk === "deck_slab" && isGirderBridgeUi) {
          cardTitle = "Deck Slab & Crash Barrier";
          ownerNote = " · Cast-in-Situ RCC";
        } else if (bk === "deck_slab" && activeBt === "slab") {
          cardTitle = "Solid / PSC Slab Deck";
        }
        const isSel = state.activeBridgeComp === bk;
        const mtTxt = bItem && bItem.chosen ? `${(bItem.chosen.weightKg / 1000).toFixed(2)} MT` : "";
        const modeTag = bItem && bItem.mode === "default"
          ? " · ★ Default"
          : (bItem && bItem.mode === "manual" ? " · ✓ Custom" : " · Auto #1");
        return `<button type="button" class="dl-rs-ccard ${isSel ? "on" : ""}" data-rs-bcomp="${bk}">
          <span>${esc(cardTitle)}</span>
          <small>${esc(mtTxt)}${esc(ownerNote)}${modeTag}</small>
        </button>`;
      }).join("");
    } else {
      compCardsHtml = Object.values(COMPONENTS).map(c => `
        <button type="button" class="dl-rs-ccard ${c.id === state.activeComp ? "on" : ""}" data-rs-scomp="${c.id}">
          <span>${esc(c.short)}</span>
          <small>Cover ${c.defaultCover} mm</small>
        </button>`).join("");
    }

    // 2. Single Canonical Active Default Template + User Saved Custom Templates (K-258)
    const compRep = getComponentReport(state.activeBridgeComp, rep, r, pObj, state.activeComp);
    const curDefId = (window.DL_REBAR && window.DL_REBAR.getDefaultTemplateForComp)
      ? window.DL_REBAR.getDefaultTemplateForComp(state.activeBridgeComp)
      : "";
    const visibleRaw = (window.DL_REBAR && typeof window.DL_REBAR.getVisibleTemplatesForComponent === "function")
      ? (window.DL_REBAR.getVisibleTemplatesForComponent(state.activeBridgeComp, state.activeComp, { P: pObj, res: r, params: state.params }) || [])
      : ((compRep && Array.isArray(compRep.ranked)) ? compRep.ranked.slice(0, 1) : []);
    const rankedById = new Map(((compRep && compRep.ranked) || []).map(x => [String(x.id), x]));
    const visibleItems = visibleRaw.map(t => {
      const rk = rankedById.get(String(t.id));
      if (rk) {
        return {
          ...rk,
          _isActiveDefault: Boolean(t._isActiveDefault),
          isLegacyPinnedDefault: Boolean(t.isLegacyPinnedDefault),
          legacyBadge: t.legacyBadge || "",
        };
      }
      const liveSp = _liveSprayWeightForTemplate(t, state.activeComp, state.params);
      return {
        ...t,
        liveSpray: liveSp,
        ev: { weightKg: liveSp ? liveSp.weightKg : 0 },
        _isActiveDefault: Boolean(t._isActiveDefault),
        isLegacyPinnedDefault: Boolean(t.isLegacyPinnedDefault),
        legacyBadge: t.legacyBadge || "",
      };
    });
    const activeDefaultItem = visibleItems.find(x => x._isActiveDefault && !x.custom) || visibleItems.find(x => !x.custom && !x.isLegacyPinnedDefault) || null;
    const legacyPinnedItems = visibleItems.filter(x => x.isLegacyPinnedDefault && !x.custom);
    const customSavedItems = visibleItems.filter(x => Boolean(x.custom));
    const visibleTplCount = visibleItems.length;

    const cfgActiveNow = pObj && pObj.rebarTplCfg && pObj.rebarTplCfg[state.activeBridgeComp];
    const hasLiveEditsNow = Boolean(cfgActiveNow && cfgActiveNow.liveStudioState && cfgActiveNow.liveStudioState.activeComp === state.activeComp);
    const activeInVisible = Boolean(state.activeTemplateId && visibleItems.some(x => x.id === state.activeTemplateId));
    const chosenInVisible = Boolean(compRep && compRep.chosenTpl && visibleItems.some(x => x.id === compRep.chosenTpl.id));
    const effectiveActiveId = activeInVisible
      ? state.activeTemplateId
      : (chosenInVisible ? compRep.chosenTpl.id : (activeDefaultItem ? activeDefaultItem.id : (visibleItems[0] ? visibleItems[0].id : "")));
    const isUsingCustomOrEdited = Boolean(
      hasLiveEditsNow ||
      (activeDefaultItem && effectiveActiveId && effectiveActiveId !== activeDefaultItem.id) ||
      (curDefId && activeDefaultItem && curDefId !== activeDefaultItem.id) ||
      (compRep && compRep.mode === "auto_optimized")
    );

    const renderTplCardHtml = (rk, kind) => {
      const isChosen = Boolean(effectiveActiveId && effectiveActiveId === rk.id);
      const isNew = state.lastCreatedTplId && state.lastCreatedTplId === rk.id;
      const isDef = Boolean(
        (kind === "primary" && (!curDefId || curDefId === rk.id)) ||
        (curDefId && curDefId === rk.id)
      );
      const spInfo = rk.liveSpray || null;
      const wtDisp = spInfo ? `${spInfo.weightKg.toLocaleString()} kg` : (rk.ev && rk.ev.weightKg ? `${(rk.ev.weightKg / 1000).toFixed(2)} MT` : "");
      const fullNm = String(rk.name || "");
      const headNm = fullNm.includes("—") ? fullNm.split("—")[0].trim() : fullNm;
      const shortNm = headNm.replace(/\s*\[[^\]]+\]\s*/g, "").trim().slice(0, 42);
      const badgeHtml = kind === "primary"
        ? `<div style="margin-top:4px;display:flex;align-items:center;gap:4px;flex-wrap:wrap">
             <span style="display:inline-block;padding:2px 7px;border-radius:4px;font-size:var(--dl-fs-micro,11px);font-weight:800;background:var(--amberSoft,#fef3c7);color:var(--amber,#92400e);border:1px solid var(--amber,#f59e0b)">★ Active Default · Shape-Synced 3D + 2D</span>
           </div>`
        : (kind === "legacy"
          ? `<div style="margin-top:4px;display:flex;align-items:center;gap:4px;flex-wrap:wrap">
               <span style="display:inline-block;padding:2px 7px;border-radius:4px;font-size:var(--dl-fs-micro,11px);font-weight:800;background:var(--bg,var(--paper,#f1f5f9));color:var(--muted,var(--ink2,#475569));border:1px solid var(--border,var(--line,#cbd5e1))">(Legacy Project Default)</span>
             </div>`
          : `<div style="margin-top:4px;display:flex;align-items:center;gap:4px;flex-wrap:wrap">
               <span style="display:inline-block;padding:1px 6px;border-radius:4px;font-size:var(--dl-fs-micro,11px);font-weight:800;background:var(--greenSoft,#ecfdf5);color:var(--green,#047857);border:1px solid var(--green,#6ee7b7)">💾 Custom Template</span>
             </div>`);
      return `
        <div class="dl-rs-tpl-card ${isChosen ? "on" : ""} ${isNew ? "is-new" : ""}" data-rs-pick-tpl="${esc(rk.id)}" data-rs-pick-comp="${esc(state.activeBridgeComp)}" title="${esc(fullNm)}" style="padding:8px 10px">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
            <div style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a));overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
              <span style="font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px);color:#0284c7;margin-right:4px">${esc(rk.id)}</span>${esc(shortNm)}
            </div>
            ${wtDisp ? `<b style="font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px);color:var(--green);flex-shrink:0">${esc(wtDisp)}</b>` : ""}
          </div>
          ${badgeHtml}
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-top:5px">
            <span style="font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">${esc(rk.concreteGrade || state.concreteGrade || "M35")} · Cov ${rk.cover || state.cover}mm</span>
            <div style="display:inline-flex;gap:4px;align-items:center">
              ${isChosen ? `<span style="display:inline-block;padding:2px 6px;border-radius:4px;font-size:var(--dl-fs-micro,11px);font-weight:800;background:var(--green,#059669);color:var(--green-ink,#ffffff)">✓ Active</span>` : ""}
              ${kind !== "primary" ? `
                <button type="button" class="dl-rs-btn dl-rs-btn-star ${isDef ? "is-def" : ""}" style="height:var(--dl-ctl-h-sm,28px);padding:0 8px;font-size:var(--dl-fs-label,12px)" data-rs-star-def="${esc(rk.id)}" data-rs-star-comp="${esc(state.activeBridgeComp)}" title="${isDef ? "Currently pinned as Default Template" : "Pin as Default Template"}">
                  ${isDef ? "★ DEFAULT" : "Set Default"}
                </button>` : ""}
              ${rk.custom ? `<button type="button" class="dl-rs-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 7px;font-size:var(--dl-fs-label,12px);color:var(--red,#dc2626)" data-rs-del-tpl="${esc(rk.id)}" title="Delete custom template">✕</button>` : ""}
            </div>
          </div>
        </div>`;
    };

    let templatesHtml = "";
    if (activeDefaultItem) {
      templatesHtml += renderTplCardHtml(activeDefaultItem, "primary");
    }
    legacyPinnedItems.forEach(leg => {
      templatesHtml += renderTplCardHtml(leg, "legacy");
    });
    templatesHtml += `
      <div style="display:flex;flex-direction:column;gap:5px;margin:6px 0">
        <button type="button" class="dl-rs-btn dl-rs-btn-pri" id="rs-btn-save-custom-tpl" style="width:100%;justify-content:center;font-weight:700" title="Save current edited bar arrangement as a reusable Custom Template (never overwrites built-in defaults)">💾 Save as Custom Template</button>
        ${isUsingCustomOrEdited ? `<button type="button" class="dl-rs-btn" id="rs-btn-reset-active-def" style="width:100%;justify-content:center;border-color:var(--amber,#d97706);color:var(--amber,#92400e);background:var(--amberSoft,#fffbeb);font-weight:700" title="Clear edits / custom selection and restore the canonical shape-synced Active Default">↺ Reset to Active Default</button>` : ""}
      </div>
      <div style="display:flex;align-items:center;gap:6px;margin:8px 0 4px;font-size:var(--dl-fs-micro,11px);font-weight:800;text-transform:uppercase;letter-spacing:0.04em;color:var(--muted,var(--ink2,#64748b))">
        <span style="flex:1;height:1px;background:var(--border,var(--line,#e2e8f0))"></span>
        <span>Saved Custom Templates (${customSavedItems.length})</span>
        <span style="flex:1;height:1px;background:var(--border,var(--line,#e2e8f0))"></span>
      </div>`;
    if (customSavedItems.length) {
      templatesHtml += customSavedItems.map(ct => renderTplCardHtml(ct, "custom")).join("");
    } else {
      templatesHtml += `<div style="padding:8px 10px;border:1px dashed var(--border,var(--line,#cbd5e1));border-radius:8px;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#64748b));text-align:center">No custom templates saved yet. Edit bars or use Mouse Bar Editor, then click <b>💾 Save as Custom Template</b>.</div>`;
    }

    // 3. Build / Edit (`Bar Line + Array Path + Gap`) Tab
    const slidersHtml = comp.params.map(pm => {
      const val = state.params[pm.key];
      return `<div style="margin-bottom:7px">
        <div style="display:flex;justify-content:space-between;font-size:var(--dl-fs-label,12px)"><span>${esc(pm.label)}</span><b data-rs-pval="${pm.key}">${val}${pm.key === "nGirders" ? "" : " mm"}</b></div>
        <input type="range" data-rs-slider="${pm.key}" min="${pm.min}" max="${pm.max}" step="${pm.step}" value="${val}" style="width:100%"/>
      </div>`;
    }).join("");

    const SHAPE_OPTS = ["00 (Straight)", "11 (L-Hook)", "21 (U-Bar)", "31 (Crosstie)", "41 (45° Crank)", "51 (135° Tie)", "77 (Helical)"];
    const compRoles = COMPONENT_ROLES[state.activeComp] || COMPONENT_ROLES.tbeam_3g;
    const compiledList = eng.compiledSpray || [];

    const layerCardsHtml = state.layers.map((l, idx) => {
      return `
      <div class="dl-rs-lcard" style="padding:8px 9px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;margin-bottom:6px">
          <div style="display:flex;align-items:center;gap:6px;min-width:0">
            <span style="width:10px;height:10px;border-radius:50%;background:${esc(l.color)};display:inline-block;flex-shrink:0"></span>
            <b style="font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px)">${esc(l.mark)}</b>
            <span style="font-size:var(--dl-fs-label,12px);font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(l.desc)}">${esc(l.desc)}</span>
          </div>
          <div style="display:flex;gap:4px;flex-shrink:0">
            <button type="button" class="dl-rs-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 7px;font-size:var(--dl-fs-label,12px)" data-rs-vis="${idx}" title="Show/Hide bar">${l.visible ? "👁" : "🚫"}</button>
            <button type="button" class="dl-rs-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 7px;font-size:var(--dl-fs-label,12px);color:var(--red,#dc2626)" data-rs-del-layer="${idx}" title="Remove bar">✕</button>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1.35fr;gap:6px;font-size:var(--dl-fs-label,12px)">
          <div>
            <span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">Dia</span>
            <select data-rs-lidx="${idx}" data-rs-lf="dia" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)">
              ${[10, 12, 16, 20, 25, 28, 32, 36].map(d => `<option value="${d}" ${l.dia === d ? "selected" : ""}>T${d}</option>`).join("")}
            </select>
          </div>
          <div>
            <span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">${l.mode === "spacing" ? "Spacing mm" : "Count"}</span>
            <input type="number" data-rs-lidx="${idx}" data-rs-lf="qty" value="${l.qty}" min="2" max="400" step="${l.mode === "spacing" ? 10 : 1}" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)"/>
          </div>
          <div>
            <span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">Shape</span>
            <select data-rs-lshape="${idx}" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)">
              ${SHAPE_OPTS.map(sh => `<option value="${esc(sh)}" ${String(l.shape || "").slice(0, 2) === sh.slice(0, 2) ? "selected" : ""}>${esc(sh)}</option>`).join("")}
            </select>
          </div>
        </div>
        ${(l.role === "tie" || l.role === "diamond_tie") ? `
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;font-size:var(--dl-fs-label,12px);margin-top:6px">
          <div><span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">End mm</span><input type="number" data-rs-lidx="${idx}" data-rs-lf="endPitchMm" value="${l.endPitchMm || l.qty}" min="60" max="300" step="10" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)"/></div>
          <div><span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">Mid mm</span><input type="number" data-rs-lidx="${idx}" data-rs-lf="midPitchMm" value="${l.midPitchMm || Math.min(300, Math.round((l.qty || 150) * 1.4))}" min="75" max="350" step="10" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)"/></div>
          <div><span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">Legs</span><select data-rs-lidx="${idx}" data-rs-lf="legs" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)">${[2, 4, 6].map(lg => `<option value="${lg}" ${(l.legs || 2) === lg ? "selected" : ""}>${lg}-Leg</option>`).join("")}</select></div>
        </div>` : ""}
        <details style="margin-top:6px">
          <summary style="cursor:pointer;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">More options…</summary>
          <div style="display:grid;grid-template-columns:1.5fr 1fr;gap:6px;margin-top:5px;font-size:var(--dl-fs-label,12px)">
            <select data-rs-lrole="${idx}" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)">
              ${compRoles.map(rDef => `<option value="${esc(rDef.role)}" ${l.role === rDef.role ? "selected" : ""}>${esc(rDef.label)}</option>`).join("")}
            </select>
            <select data-rs-lidx="${idx}" data-rs-lf="altDia" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)">
              ${[0, 12, 16, 20, 25].map(d => `<option value="${d}" ${l.altDia === d ? "selected" : ""}>${d === 0 ? "Alt: None" : "Alt T" + d}</option>`).join("")}
            </select>
          </div>
        </details>
      </div>`;
    }).join("");

    // Custom Mouse-Added Bars (`state.customSprayGroups`) — clean human-readable cards + 1-click Edit on Canvas!
    const customSprayCardsHtml = (state.customSprayGroups || []).map((sg, sIdx) => {
      const gp = sg.gap || {};
      const ap = sg.array_path || {};
      const gMode = gp.mode || "gap";
      const gVal = gMode === "count" ? (gp.count || 6) : (gMode === "zoned_gap" ? (gp.end_gap_mm || 100) : (gp.gap_mm || 150));
      const isDots = ap.kind === "points" || (sg._mouseMeta && sg._mouseMeta.draftMode === "point");
      const kindBadge = ap.kind === "points"
        ? `⚫ ${(ap.points || []).length * (sg.mirror_x ? 2 : 1)} Dots${sg.mirror_x ? " (Mirrored L/R)" : ""}`
        : `${isDots ? "⚫ Dot Array" : "✏️ Custom Bar"}${sg.mirror_x ? " · Mirrored L/R" : ""}`;
      return `
      <div class="dl-rs-lcard" style="border-color:#0284c7;background:var(--card,var(--panel,#ffffff));padding:8px 9px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;margin-bottom:5px">
          <div style="display:flex;align-items:center;gap:6px;min-width:0">
            <span style="width:10px;height:10px;border-radius:50%;background:${esc(sg.color || "#06b6d4")};display:inline-block;flex-shrink:0"></span>
            <b style="font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px)">${esc(sg.mark || `CS${sIdx + 1}`)}</b>
            <span style="font-size:var(--dl-fs-label,12px);font-weight:700;color:#0284c7;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(sg.desc || "Custom Bar")}</span>
          </div>
          <div style="display:flex;gap:4px;flex-shrink:0">
            <button type="button" class="dl-rs-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 7px;font-size:var(--dl-fs-label,12px)" data-rs-sg-edit="${sIdx}" title="Edit visually on Full-Screen Canvas">✏️</button>
            <button type="button" class="dl-rs-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 7px;font-size:var(--dl-fs-label,12px)" data-rs-sg-vis="${sIdx}" title="Show/Hide">${sg.visible !== false ? "👁" : "🚫"}</button>
            <button type="button" class="dl-rs-btn" style="height:var(--dl-ctl-h-sm,28px);padding:0 7px;font-size:var(--dl-fs-label,12px);color:var(--red,#dc2626)" data-rs-sg-del="${sIdx}" title="Remove">✕</button>
          </div>
        </div>
        <div style="font-size:var(--dl-fs-label,12px);color:#0369a1;margin-bottom:5px">${esc(kindBadge)}</div>
        <div style="display:grid;grid-template-columns:1fr 1.2fr 1fr;gap:6px;font-size:var(--dl-fs-label,12px)">
          <div>
            <span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">Dia</span>
            <select data-rs-sg-idx="${sIdx}" data-rs-sg-f="dia_mm" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)">
              ${[8, 10, 12, 16, 20, 25, 28, 32, 36].map(d => `<option value="${d}" ${Number(sg.dia_mm) === d ? "selected" : ""}>T${d}</option>`).join("")}
            </select>
          </div>
          ${ap.kind === "points" ? `
            <div style="grid-column:span 2;display:flex;align-items:flex-end">
              <button type="button" class="dl-rs-btn" style="width:100%;height:var(--dl-ctl-h-sm,28px);padding:0 8px;font-size:var(--dl-fs-label,12px);border-color:#0284c7;color:#0369a1" data-rs-sg-edit="${sIdx}">⛶ Edit Dots</button>
            </div>
          ` : `
            <div>
              <span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">Spacing Mode</span>
              <select data-rs-sg-idx="${sIdx}" data-rs-sg-f="gap_mode" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)">
                <option value="gap" ${gMode === "gap" ? "selected" : ""}>Uniform c/c</option>
                <option value="zoned_gap" ${gMode === "zoned_gap" ? "selected" : ""}>End / Mid</option>
                <option value="count" ${gMode === "count" ? "selected" : ""}>Fixed Count</option>
              </select>
            </div>
            <div>
              <span style="color:var(--muted,var(--ink2,#475569));display:block;margin-bottom:2px">${gMode === "count" ? "Count" : "Spacing mm"}</span>
              <input type="number" data-rs-sg-idx="${sIdx}" data-rs-sg-f="gap_val" value="${gVal}" min="1" max="450" step="${gMode === "count" ? 1 : 10}" style="width:100%;height:var(--dl-ctl-h-sm,28px);font-size:var(--dl-fs-label,12px)"/>
            </div>
          `}
        </div>
      </div>`;
    }).join("");

    // Smart default example coordinates in mm for the Custom `Bar Line + Array Path + Gap` Creator!
    const defDomOpt = state.activeComp === "tbeam_3g" ? "girder_web" : (state.activeComp === "pile_cap" ? "pile_shaft" : "full");
    const defBarPtsStr = state.activeComp === "tbeam_3g"
      ? "0,-8900,380; 0,-8900,95; 0,8900,95; 0,8900,380"
      : (state.activeComp === "pier_circ"
        ? "420,0,60; 600,0,60; 600,0,6440; 420,0,6440"
        : (state.activeComp === "pier_rect"
          ? "0,420,300; 580,0,300; 0,-420,300; -580,0,300; 0,420,300"
          : "-4100,0,260; -4100,0,80; 4100,0,80; 4100,0,260"));
    const defPathKind = state.activeComp === "pier_circ" || state.activeComp === "pile_cap" ? "ring" : "linear";
    const defPathStart = state.activeComp === "tbeam_3g" ? "-125,0,95" : (state.activeComp === "pier_rect" ? "0,0,80" : "0,-4100,80");
    const defPathEnd = state.activeComp === "tbeam_3g" ? "125,0,95" : (state.activeComp === "pier_rect" ? "0,0,5900" : "0,4100,80");

    // 4. Legend Pills under 3D Screen (highlighting Prestressed HTS vs Untensioned HYSD!)
    const legendHtml = eng.bbsRows.map(rRow => {
      const isPt = rRow.steelClass === "PRESTRESSED_HTS" || rRow.role === "pt_tendon";
      return `
      <button type="button" class="dl-rs-leg-pill" ${isPt ? 'style="border-color:#d946ef;background:#fdf4ff;color:#86198f"' : ""} ${rRow.layerIdx >= 0 ? `data-rs-vis="${rRow.layerIdx}"` : (rRow.sprayIdx != null ? `data-rs-sg-vis="${rRow.sprayIdx}"` : "")} title="Click to toggle visibility in 3D">
        <span style="width:9px;height:9px;border-radius:50%;background:${esc(rRow.color)};display:inline-block"></span>
        <b>${isPt ? "⚡ " : ""}${esc(rRow.mark)}</b> ${esc(rRow.diaLabel)} · ${esc(rRow.spacingLabel)} (${rRow.wt.toFixed(0)} kg)
      </button>`;
    }).join("");

    const _zoneBadgeHtml = (zTag) => {
      if (!zTag) return "";
      const st = zTag.includes("PRESTRESSED")
        ? "background:#fdf4ff;color:#a21caf;border:1px solid #e879f9"
        : (zTag.includes("CAST-IN-SITU") || zTag.includes("DECK SLAB")
          ? "background:#f5f3ff;color:#6d28d9;border:1px solid #c4b5fd"
          : (zTag.includes("CRASH BARRIER")
            ? "background:#ecfdf5;color:#047857;border:1px solid #6ee7b7"
            : "background:#eff6ff;color:#1d4ed8;border:1px solid #93c5fd"));
      return ` <span style="display:inline-block;padding:1px 6px;border-radius:4px;font-size:var(--dl-fs-micro,11px);font-weight:800;margin-left:4px;${st}">${zTag.includes("PRESTRESSED") ? "⚡ " : ""}${esc(zTag)}</span>`;
    };

    // 5. BBS Table Rows (with Prestressed HTS vs Precast Girder vs Cast-in-Situ Deck zone tags!)
    const bbsRowsHtml = eng.bbsRows.map(rRow => `
      <tr ${rRow.steelClass === "PRESTRESSED_HTS" ? 'style="background:rgba(217,70,239,0.08)"' : ""}>
        <td><b>${esc(rRow.mark)}</b></td>
        <td>${esc(rRow.desc)}${_zoneBadgeHtml(rRow.zoneTag)}</td>
        <td>${shapeMiniSvg(rRow.shape)}<div style="font-size:var(--dl-fs-micro,11px);color:var(--muted,var(--ink2,#475569))">${esc(rRow.shape)}</div></td>
        <td><b style="${rRow.steelClass === "PRESTRESSED_HTS" ? "color:#a21caf" : ""}">${esc(rRow.diaLabel)}</b></td>
        <td class="num">${rRow.count}</td>
        <td class="num">${esc(rRow.spacingLabel)}</td>
        <td class="num">${rRow.cutM.toFixed(3)}</td>
        <td class="num">${rRow.uwt.toFixed(3)}</td>
        <td class="num"><b>${rRow.wt.toFixed(1)}</b></td>
      </tr>`).join("");

    const steelSplitTxt = eng.ptStrandKg > 0.1
      ? `HYSD: ${eng.hysdSteelKg.toFixed(1)} kg + ⚡ PT HTS: ${eng.ptStrandKg.toFixed(1)} kg = <b>${eng.totalSteelKg.toFixed(1)} kg</b>`
      : `${eng.totalSteelKg.toFixed(1)} kg`;

    const totalBridgeSteelStr = rep ? `${rep.totalChosenMt.toFixed(1)} MT` : `${eng.totalSteelKg.toFixed(0)} kg`;
    const axisLenMm = _componentAxisLengthMm(state.activeComp, state.params);
    const curCutRatio = clamp(Number(state.cutDepthRatio != null ? state.cutDepthRatio : 0.50), 0.02, 0.98);
    const cutPosMm = Math.round(curCutRatio * axisLenMm);
    const cutPct = Math.round(curCutRatio * 100);
    const show3dControls = state.activeView === "3d";
    if (!["3d", "paired_2d", "bbs", "decision", "ast"].includes(state.activeView)) state.activeView = "3d";
    state.leftSubTab = "templates";
    state.showAllShapes = false;

    return `<div class="dl-rs-wrap" id="dl-rebar-studio-root">
      <div class="dl-rs-top">
        <div class="dl-rs-title">
          <button type="button" class="dl-rs-btn dl-rs-btn-back" id="rs-btn-back-bridge">&larr; Design</button>
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(comp.short || comp.name)}</span>
          ${(compRep && compRep.chosenTpl)
            ? `<span class="m-badge" style="background:var(--amberSoft,#fef3c7);color:var(--amber,#92400e);border:1px solid var(--amber,#f59e0b);white-space:nowrap" title="${esc(compRep.chosenTpl.name || compRep.chosenTpl.id)}">${compRep.mode === "default" ? "★ Default" : (compRep.mode === "auto_optimized" ? "✓ Tuned" : (compRep.mode === "auto" ? "⚡ Auto" : "✓ Active"))} · ${esc(compRep.chosenTpl.id)}</span>`
            : ""}
          <span class="m-badge ok" id="rs-hdr-steel-badge" style="white-space:nowrap">${esc(totalBridgeSteelStr)}</span>
        </div>
        <div class="dl-rs-btns">
          <input type="file" id="rs-inp-lsp-file" accept=".lsp,.txt,.zip" style="display:none"/>
          <button type="button" class="dl-rs-btn dl-rs-btn-pri" id="rs-btn-manage-bundle" title="Add or manage Paired Component Template Bundle (1× 3D + 2–3 Live-Synced 2D Sheets)">➕ Bundle (3D+2D)</button>
          <button type="button" class="dl-rs-btn" id="rs-btn-imp-lsp" style="border-color:#7c3aed;color:#7c3aed;font-weight:700" title="Import 3D .LSP or Complete 3D .ZIP Pack">📥 Import 3D</button>
          <button type="button" class="dl-rs-btn" id="rs-btn-exp-complete-3d-zip" style="border-color:#0369a1;color:#0369a1;font-weight:700" title="Export Complete All-Components 3D Templates (.ZIP)">📦 Export 3D</button>
          <button type="button" class="dl-rs-btn" id="rs-btn-exp-dxf" style="border-color:var(--amber,#b45309);color:var(--amber,#92400e);font-weight:700" title="Export 3D-Synced 2D Multi-View AutoCAD .DXF">📐 2D .DXF</button>
          <button type="button" class="dl-rs-btn" id="rs-btn-jump-checks" style="border-color:var(--green,#0f766e);color:var(--green,#0f766e);font-weight:700" title="Open Dedicated Preliminary / Post-MIDAS Concrete & Steel Check Panel">🔍 Checks ↗</button>
        </div>
      </div>

      <div class="dl-rs-grid">
        <!-- ZONE 1: CLEAN LEFT RAIL — BRIDGE COMPONENTS & ACTIVE TEMPLATES -->
        <aside class="dl-rs-left">
          <div class="dl-rs-sec-hdr">
            <span>Components</span>
          </div>
          <div class="dl-rs-comp-list">${compCardsHtml}</div>

          <div class="dl-rs-sec-hdr" style="margin-top:8px">
            <span>Active Template${customSavedItems.length ? ` (+${customSavedItems.length} Custom)` : ""}</span>
          </div>

          <div class="dl-rs-scroll" id="rs-scroll-templates">
            ${templatesHtml}
          </div>
        </aside>

        <!-- ZONE 2: CLEAN FOCUSED VIEWPORT — 3D TEMPLATE | PAIRED 2D SHEETS (2-3) | MOUSE EDITOR | LIVE BBS -->
        <section class="dl-rs-center">
          <div class="dl-rs-vbar">
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="dl-rs-btn ${state.activeView === "3d" ? "dl-rs-btn-pri" : ""}" data-rs-view="3d" id="rs-btn-tab-3d">🧊 3D Template</button>
              <button type="button" class="dl-rs-btn ${state.activeView === "paired_2d" ? "dl-rs-btn-pri" : ""}" data-rs-view="paired_2d" id="rs-btn-tab-paired2d" style="${state.activeView === "paired_2d" ? "" : "border-color:#0369a1;color:#0369a1;font-weight:700"}">📐 Paired 2D Views (Live Sync)</button>
              <button type="button" class="dl-rs-btn" data-rs-view="mouse" id="rs-btn-tab-mouse" title="Open Full-Screen Visual Mouse Bar Editor">✏️ Mouse Bar Editor</button>
              <button type="button" class="dl-rs-btn ${state.activeView === "bbs" ? "dl-rs-btn-pri" : ""}" data-rs-view="bbs" id="rs-btn-tab-bbs">📋 Live 3D BBS (${eng.bbsRows.length})</button>
              <button type="button" class="dl-rs-btn ${state.activeView === "ast" ? "dl-rs-btn-pri" : ""}" data-rs-view="ast" id="rs-btn-tab-ast" title="Segment-by-Segment Steel Check (Bot & Top Mat Ast)">📊 Segment Ast</button>
            </div>
            <div style="${show3dControls ? "display:flex;align-items:center;gap:6px;font-size:12px;flex-wrap:wrap" : "display:none"}">
              <span>Concrete</span>
              <input type="range" id="rs-inp-opac" min="0" max="88" value="${Math.round(state.concreteOpacity * 100)}" style="width:68px" title="Concrete X-Ray Opacity"/>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px" data-rs-cam="iso">Iso</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px" data-rs-cam="front">Front</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px" data-rs-cam="side">Side</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px" data-rs-cam="top">Plan</button>
            </div>
          </div>

          <div id="rs-view-3d" style="${state.activeView === "3d" ? "" : "display:none"}">
            <div class="dl-rs-3dhost" id="rs-three-host"></div>
            <div class="dl-rs-legend" id="rs-live-legend">
              <span style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--muted,var(--ink2,#475569))">3D Bars (${steelSplitTxt} · ${eng.ratioKgM3.toFixed(1)} kg/m³ · <b style="color:${eng.ircOk ? "var(--green,#059669)" : "var(--amber,#d97706)"}">${eng.ircOk ? "IRC:112 PASS" : "CHECK"}</b>):</span>
              ${legendHtml}
            </div>
          </div>

          <div id="rs-view-paired-2d" style="${state.activeView === "paired_2d" ? "padding:10px" : "display:none"}">
            <div id="rs-paired-2d-host"></div>
          </div>

          <div id="rs-view-decision" style="${state.activeView === "decision" ? "" : "display:none"}">
            ${(() => {
              if (state.activeView !== "decision") return "";
              if (state.decisionBoardLoading) {
                return `<div class="dl-rs-decision-wrap" style="text-align:center;padding:32px 16px">
                  <div style="font-size:var(--dl-fs-subhead,14px);font-weight:800;color:var(--text,var(--ink,#0f172a))">⏳ Checking all active bridge bars (IRC:112)...</div>
                </div>`;
              }
              const db = state.decisionBoardResult;
              if (!db || !db.ok || !Array.isArray(db.rows)) {
                return `<div class="dl-rs-decision-wrap" style="text-align:center;padding:24px 16px">
                  <div style="font-size:var(--dl-fs-subhead,14px);font-weight:800;margin-bottom:10px;color:var(--text,var(--ink,#0f172a))">📊 Steel Decision Board <span title="Checks every bar across active bridge components for LESS steel (deficit) or MORE steel (excess) with 1-click Apply." style="cursor:help;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">(?)</span></div>
                  <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
                    <button type="button" class="dl-rs-btn dl-rs-btn-pri" id="rs-btn-run-decision-board">▶ Run Steel Check</button>
                    <button type="button" class="dl-rs-btn" id="rs-btn-custom-bar" style="border-color:#7c3aed;color:#7c3aed;font-weight:700" title="Manual dia / spacing change with live IRC re-check and auto-saved default">✎ Manual Bar Change</button>
                  </div>
                </div>`;
              }
              const s = db.summary || {};
              const allRows = db.rows || [];
              const filtRows = allRows.filter(r => {
                if (state.decisionFilterStatus !== "ALL" && r.status !== state.decisionFilterStatus) return false;
                if (state.decisionFilterComp !== "ALL" && r.component !== state.decisionFilterComp) return false;
                return true;
              });
              const compOpts = (db.components || []).map(c =>
                `<option value="${esc(c.component)}" ${state.decisionFilterComp === c.component ? "selected" : ""}>${esc(c.component_name)} (${c.bars_checked} bars)</option>`
              ).join("");
              const rowsHtml = filtRows.length ? filtRows.map((r, rIdx) => {
                const stBadge = r.status === "LESS"
                  ? `<span class="dl-rs-status-less">🔴 LESS STEEL</span>`
                  : (r.status === "MORE"
                    ? `<span class="dl-rs-status-more">🟡 MORE STEEL</span>`
                    : (r.status === "LOCKED"
                      ? `<span class="dl-rs-status-lock">⚡ PT LOCKED</span>`
                      : `<span class="dl-rs-status-opt">🟢 OPTIMAL</span>`));
                const rowBg = r.status === "LESS" ? "background:rgba(220,38,38,0.08)" : (r.status === "MORE" ? "background:rgba(217,119,6,0.08)" : "");
                const isBusy = state.decisionApplyingId === r.row_id;
                const actBtn = r.proposed_action
                  ? `<button type="button" class="dl-rs-btn ${r.status === "LESS" ? "dl-rs-btn-pri" : ""}" data-rs-apply-bar="${esc(r.row_id)}" ${isBusy ? "disabled" : ""} style="${r.status === "LESS" ? "background:var(--red,#dc2626);border-color:var(--red,#dc2626);color:#ffffff" : "border-color:var(--green,#0f766e);color:var(--green,#0f766e);background:var(--greenSoft,#ecfdf5);font-weight:700"};height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px);white-space:nowrap">${isBusy ? "⏳..." : esc(r.button_label)}</button>`
                  : `<span style="font-size:var(--dl-fs-label,12px);color:var(--green,#15803d);font-weight:700">${esc(r.button_label)}</span>`;
                return `<tr style="${rowBg}">
                  <td style="min-width:130px">
                    <div style="font-weight:800;color:var(--text,var(--ink,#0f172a))">${esc(r.component_name)}</div>
                    <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">${esc(r.part_desc)}</div>
                  </td>
                  <td style="white-space:nowrap">
                    <button type="button" class="dl-rs-color-pill" data-rs-jump-comp="${esc(r.component)}" data-rs-jump-bcomp="${esc(r.bridge_component)}" title="Click to view this bar in 3D">
                      <span class="dl-rs-color-dot" style="background:${esc(r.color_hex)}"></span>
                      <span>${esc(r.color_name)}</span>
                      <code style="background:var(--bg,var(--paper,#f1f5f9));padding:1px 5px;border-radius:4px;color:var(--text,var(--ink,#0f172a))">${esc(r.mark)}</code>
                    </button>
                  </td>
                  <td style="white-space:nowrap">
                    <div style="font-weight:700;font-family:var(--mono,monospace)">${esc(r.current_provision)}</div>
                    <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">Prov ${r.ast_prov} / Req ${r.ast_req} ${esc(r.unit)}</div>
                  </td>
                  <td style="white-space:nowrap">
                    ${stBadge}
                    <div style="font-size:var(--dl-fs-label,12px);font-family:var(--mono,monospace);margin-top:2px;color:${r.dc > 1 ? "var(--red,#dc2626)" : (r.status === "MORE" ? "var(--amber,#b45309)" : "var(--green,#15803d)")}">D/C: ${Math.round(Number(r.dc || 0) * 100)}% (${r.excess_pct >= 0 ? "+" : ""}${r.excess_pct}%)</div>
                  </td>
                  <td style="font-size:var(--dl-fs-body,13px);line-height:1.38;color:var(--text,var(--ink,#0f172a));max-width:390px">${esc(r.decision_statement)}</td>
                  <td style="text-align:right;white-space:nowrap">${actBtn}</td>
                </tr>`;
              }).join("") : `<tr><td colspan="6" style="text-align:center;padding:18px;color:var(--muted,var(--ink2,#475569))">No bars match the selected filter.</td></tr>`;

              return `<div class="dl-rs-decision-wrap">
                <div class="dl-rs-decision-kpis">
                  <div class="dl-rs-decision-kpi">
                    <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));font-weight:700">ACTIVE BARS</div>
                    <div style="font-size:17px;font-weight:900;color:var(--text,var(--ink,#0f172a))">${s.total_bars_checked || 0} <span style="font-size:var(--dl-fs-label,12px);font-weight:600;color:var(--muted,var(--ink2,#475569))">(${s.active_components || 0} comps)</span></div>
                  </div>
                  <div class="dl-rs-decision-kpi" style="border-color:var(--red,#fca5a5);background:var(--redSoft,#fef2f2)">
                    <div style="font-size:var(--dl-fs-label,12px);color:var(--red,#991b1b);font-weight:800">🔴 LESS STEEL</div>
                    <div style="font-size:17px;font-weight:900;color:var(--red,#dc2626)">${s.less_steel_count || 0} <span style="font-size:var(--dl-fs-label,12px);font-weight:600">upgrade</span></div>
                  </div>
                  <div class="dl-rs-decision-kpi" style="border-color:var(--amber,#fcd34d);background:var(--amberSoft,#fffbeb)">
                    <div style="font-size:var(--dl-fs-label,12px);color:var(--amber,#92400e);font-weight:800">🟡 MORE STEEL</div>
                    <div style="font-size:17px;font-weight:900;color:var(--amber,#b45309)">${s.more_steel_count || 0} <span style="font-size:var(--dl-fs-label,12px);font-weight:600">save ${(s.potential_savings_kg || 0).toFixed(0)} kg</span></div>
                  </div>
                  <div class="dl-rs-decision-kpi" style="border-color:var(--green,#86efac);background:var(--greenSoft,#f0fdf4)">
                    <div style="font-size:var(--dl-fs-label,12px);color:var(--green,#166534);font-weight:800">🟢 OPTIMAL</div>
                    <div style="font-size:17px;font-weight:900;color:var(--green,#15803d)">${s.optimal_count || 0} <span style="font-size:var(--dl-fs-label,12px);font-weight:600">bars</span></div>
                  </div>
                </div>

                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;padding:8px 10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:8px;background:var(--bg,var(--paper,#f8fafc))">
                  <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center">
                    <button type="button" class="dl-rs-btn ${state.decisionFilterStatus === "ALL" ? "dl-rs-btn-pri" : ""}" data-rs-dec-filter="ALL" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">All (${allRows.length})</button>
                    <button type="button" class="dl-rs-btn ${state.decisionFilterStatus === "LESS" ? "dl-rs-btn-pri" : ""}" data-rs-dec-filter="LESS" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px);border-color:var(--red,#fca5a5);color:var(--red,#991b1b)">🔴 Less (${s.less_steel_count || 0})</button>
                    <button type="button" class="dl-rs-btn ${state.decisionFilterStatus === "MORE" ? "dl-rs-btn-pri" : ""}" data-rs-dec-filter="MORE" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px);border-color:var(--amber,#fcd34d);color:var(--amber,#92400e)">🟡 More (${s.more_steel_count || 0})</button>
                    <button type="button" class="dl-rs-btn ${state.decisionFilterStatus === "OPTIMAL" ? "dl-rs-btn-pri" : ""}" data-rs-dec-filter="OPTIMAL" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px);border-color:var(--green,#86efac);color:var(--green,#166534)">🟢 Optimal (${s.optimal_count || 0})</button>
                    <select id="rs-dec-comp-filter" style="height:var(--dl-ctl-h-sm,28px);min-height:0;padding:0 8px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:6px;font-size:var(--dl-fs-label,12px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))">
                      <option value="ALL">All Components</option>
                      ${compOpts}
                    </select>
                  </div>
                  <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                    ${(s.less_steel_count || 0) > 0 ? `<button type="button" class="dl-rs-btn" id="rs-btn-fix-all-less" style="background:var(--red,#dc2626);border-color:var(--red,#dc2626);color:#ffffff;font-weight:700;height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">🔴 Fix Less (${s.less_steel_count})</button>` : ""}
                    ${(s.more_steel_count || 0) > 0 ? `<button type="button" class="dl-rs-btn" id="rs-btn-reduce-all-more" style="background:var(--green,#0f766e);border-color:var(--green,#0f766e);color:var(--green-ink,#ffffff);font-weight:700;height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">💰 Trim More (${s.more_steel_count})</button>` : ""}
                    <button type="button" class="dl-rs-btn" id="rs-btn-revert-all-dec" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">↺ Revert</button>
                    <button type="button" class="dl-rs-btn" id="rs-btn-run-decision-board" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">↻ Re-Check</button>
                  </div>
                </div>

                <div style="overflow-x:auto;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:8px;background:var(--card,var(--panel,#ffffff))">
                  <table class="dl-rs-decision-tbl">
                    <thead>
                      <tr>
                        <th>Component &amp; Bar</th>
                        <th>3D Colour &amp; Mark</th>
                        <th>Current Bar</th>
                        <th>Status / D/C</th>
                        <th>Decision</th>
                        <th style="text-align:right">Action</th>
                      </tr>
                    </thead>
                    <tbody>${rowsHtml}</tbody>
                  </table>
                </div>
              </div>`;
            })()}
          </div>

          <div id="rs-view-bbs" style="${state.activeView === "bbs" ? "padding:14px;overflow-x:auto" : "display:none"}">
            <table class="tbl">
              <thead>
                <tr><th>Mark</th><th>Description</th><th>IS:2502 Shape</th><th>Dia</th><th class="num">Nos</th><th class="num">Gap / Spacing</th><th class="num">Cut L (m)</th><th class="num">Wt/m</th><th class="num">Total (kg)</th></tr>
              </thead>
              <tbody>
                ${bbsRowsHtml}
                ${eng.ptStrandKg > 0.1 ? `
                  <tr style="background:var(--bg,var(--paper,#f8fafc))"><td colspan="8" style="text-align:right"><b>SUBTOTAL — UNTENSIONED HYSD (Fe500D) STEEL (kg)</b></td><td class="num"><b>${eng.hysdSteelKg.toFixed(2)}</b></td></tr>
                  <tr style="background:rgba(217,70,239,0.08)"><td colspan="8" style="text-align:right;color:#a21caf"><b>SUBTOTAL — ⚡ PRESTRESSED HTS LRPC STRANDS (IS:14268) (kg)</b></td><td class="num" style="color:#a21caf"><b>${eng.ptStrandKg.toFixed(2)}</b></td></tr>
                ` : ""}
                <tr><td colspan="8" style="text-align:right"><b>TOTAL COMPONENT STEEL WEIGHT (HYSD + PT) (kg)</b></td><td class="num"><b>${eng.totalSteelKg.toFixed(2)}</b></td></tr>
              </tbody>
            </table>
          </div>

          <div id="rs-view-ast" style="${state.activeView === "ast" ? "padding:14px;overflow-x:auto" : "display:none"}">
            ${(() => {
              const sa = state.segmentAstResult;
              const aor = (state.autoOptResult && state.autoOptResult.ok && state.autoOptResult.component === state.activeComp) ? state.autoOptResult : null;
              const bProp = (state.bridgeOptProposals && state.bridgeOptProposals.ok && Array.isArray(state.bridgeOptProposals.components)) ? state.bridgeOptProposals : null;
              const activeAutoOverlay = (window.DL_REBAR && typeof window.DL_REBAR.getAutoOptimizedForComp === "function")
                ? window.DL_REBAR.getAutoOptimizedForComp(state.activeBridgeComp, state.activeComp)
                : null;

              const activeOverlayBannerHtml = activeAutoOverlay ? (() => {
                const baseId = activeAutoOverlay.base_template_id || "Standard";
                const optKg = activeAutoOverlay.totalSteelKg || 0;
                const chgs = activeAutoOverlay.tunedChanges || [];
                return `<div style="margin-bottom:10px;padding:9px 12px;border:1px solid var(--green,#86efac);background:var(--greenSoft,#f0fdf4);border-radius:8px;font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#14532d))">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                    <div><b>✓ Tuned Option Active</b> · Base <code>${esc(baseId)}</code> (${optKg} kg) <span title="54 standard built-in templates remain untouched." style="cursor:help;opacity:.75">(?)</span></div>
                    <button type="button" class="dl-rs-btn" id="rs-btn-reset-auto-opt" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">↺ Revert Standard</button>
                  </div>
                  ${chgs.length ? `<div style="margin-top:4px;font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px);color:var(--green,#166534)">${chgs.map(c => esc(c)).join(" · ")}</div>` : ""}
                </div>`;
              })() : "";

              const optionsPickerHtml = (aor && Array.isArray(aor.options) && aor.options.length) ? `
                <div style="margin-bottom:12px;padding:10px 12px;border:1px solid var(--border,var(--line,#93c5fd));background:var(--bg,var(--paper,#eff6ff));border-radius:8px;font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#1e3a8a))">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px">
                    <div>
                      <b>⚡ Auto-Opt Options</b> · Base <code>${esc(aor.baseline.template_id)}</code> (${aor.baseline.total_steel_kg} kg · D/C ${Math.round(Number(aor.baseline.worst_dc || 0) * 100)}%)
                      <span title="Proposal-only: standard templates stay untouched until you click Apply." style="cursor:help;opacity:.75">(?)</span>
                    </div>
                    <span class="m-badge ${aor.standard_already_optimal ? "ok" : ""}" style="font-size:var(--dl-fs-micro,11px)">${aor.standard_already_optimal ? "✓ Standard Optimal" : "🛡 Proposal-Only"}</span>
                  </div>
                  <table class="tbl" style="background:var(--card,var(--panel,#ffffff))">
                    <thead>
                      <tr><th>#</th><th>Option</th><th>Lever</th><th>Changes</th><th class="num">Steel (kg)</th><th class="num">vs Std</th><th class="num">D/C</th><th>Action</th></tr>
                    </thead>
                    <tbody>
                      ${aor.options.map((opt, idx) => `<tr>
                        <td class="mono">${opt.rank || (idx + 1)}</td>
                        <td><b>${esc(opt.base_template_name || opt.name)}</b><div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))"><code>${esc(opt.base_template_id)}</code></div></td>
                        <td><span style="padding:2px 6px;border-radius:4px;font-size:var(--dl-fs-micro,11px);font-weight:700;background:${opt.is_tuned ? "var(--amberSoft,#fef3c7)" : "var(--greenSoft,#dcfce7)"};color:${opt.is_tuned ? "var(--amber,#92400e)" : "var(--green,#166534)"}">${esc(opt.change_scope || "Template")}</span></td>
                        <td style="font-size:var(--dl-fs-label,12px)">${(opt.tuned_changes && opt.tuned_changes.length) ? esc(opt.tuned_changes.join(" · ")) : "Standard Template"}</td>
                        <td class="num mono"><b>${Number(opt.total_steel_kg || 0).toFixed(1)}</b></td>
                        <td class="num mono" style="color:${Number(opt.steel_saved_pct || 0) > 0 ? "var(--green,#15803d)" : "var(--muted,var(--ink2,#475569))"};font-weight:700">${Number(opt.steel_saved_pct || 0) > 0 ? `-${Number(opt.steel_saved_pct).toFixed(1)}%` : "0%"}</td>
                        <td class="num mono"><b style="color:${opt.all_pass ? "var(--green,#15803d)" : "var(--red,#dc2626)"}">${Math.round(Number(opt.worst_dc || 0) * 100)}%</b></td>
                        <td><button type="button" class="dl-rs-btn dl-rs-btn-pri" data-rs-apply-opt="${idx}" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">✓ Apply</button></td>
                      </tr>`).join("")}
                    </tbody>
                  </table>
                </div>` : "";

              const bridgeProposalsHtml = bProp ? `
                <div style="margin-bottom:12px;padding:10px 12px;border:1px solid var(--green,#86efac);background:var(--greenSoft,#f0fdf4);border-radius:8px;font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#14532d))">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px">
                    <div><b>⚡ Bridge Proposals (${bProp.components_optimized})</b> · Save <b>${bProp.total_saved_kg} kg (${bProp.total_saved_pct}%)</b> <span title="Proposal-only across all bridge components." style="cursor:help;opacity:.75">(?)</span></div>
                    <button type="button" class="dl-rs-btn" id="rs-btn-dismiss-bprop" style="height:var(--dl-ctl-h-sm,28px);padding:0 8px;font-size:var(--dl-fs-label,12px)">✕ Hide</button>
                  </div>
                  <table class="tbl" style="background:var(--card,var(--panel,#ffffff))">
                    <thead><tr><th>Component</th><th>Base</th><th>Lever</th><th>Changes</th><th class="num">Std → Opt (kg)</th><th class="num">D/C</th><th>Action</th></tr></thead>
                    <tbody>
                      ${bProp.components.map((c, idx) => `<tr>
                        <td><b>${esc(c.component)}</b></td>
                        <td class="mono">${esc(c.base_template_id)}</td>
                        <td><span style="padding:2px 6px;border-radius:4px;font-size:var(--dl-fs-micro,11px);font-weight:700;background:var(--bg,var(--paper,#dbeafe));color:var(--text,var(--ink,#1e40af))">${esc(c.change_scope || "Template")}</span></td>
                        <td style="font-size:var(--dl-fs-label,12px)">${(c.tuned_changes && c.tuned_changes.length) ? esc(c.tuned_changes.join(" · ")) : "Std Optimal"}</td>
                        <td class="num mono">${Number(c.baseline_kg || 0).toFixed(0)} → <b>${Number(c.optimized_kg || 0).toFixed(0)}</b></td>
                        <td class="num mono">${Math.round(Number(c.worst_dc || 0) * 100)}%</td>
                        <td>${c.standard_already_optimal ? `<span style="color:var(--green,#15803d);font-weight:700;font-size:var(--dl-fs-label,12px)">✓ Optimal</span>` : `<button type="button" class="dl-rs-btn dl-rs-btn-pri" data-rs-apply-bopt="${idx}" style="height:var(--dl-ctl-h-sm,28px);padding:0 8px;font-size:var(--dl-fs-label,12px)">✓ Apply</button>`}</td>
                      </tr>`).join("")}
                    </tbody>
                  </table>
                </div>` : "";

              const optBannerHtml = activeOverlayBannerHtml + optionsPickerHtml + bridgeProposalsHtml;

              if (state.segmentAstLoading || state.autoOptLoading) {
                return `${optBannerHtml}<div style="padding:20px;text-align:center;color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-body,13px)">⏳ ${state.autoOptLoading ? "Evaluating rebar options..." : "Slicing 3D Rebar Array (IRC:112)..."}</div>`;
              }
              if (!sa || !sa.ok || sa.component !== state.activeComp) {
                return `${optBannerHtml}<div style="padding:18px;text-align:center;border:1px dashed var(--border,var(--line,#e2e8f0));border-radius:9px">
                  <div style="font-size:var(--dl-fs-subhead,14px);font-weight:700;margin-bottom:10px;color:var(--text,var(--ink,#0f172a))">Segment Ast_req vs Ast_prov Check <span title="Slices live 3D rebar at every station along span/height to check IRC:112-2020 steel adequacy." style="cursor:help;font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">(?)</span></div>
                  <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
                    <button type="button" class="dl-rs-btn dl-rs-btn-pri" id="rs-btn-run-seg-ast">▶ Check Stations</button>
                    <button type="button" class="dl-rs-btn" id="rs-btn-ast-auto-opt" style="border-color:var(--green,#15803d);color:var(--green,#15803d);font-weight:700">⚡ Economical Options</button>
                  </div>
                </div>`;
              }
              return `<div>
                ${optBannerHtml}
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
                  <div>
                    <b style="font-size:var(--dl-fs-subhead,14px)">Segment Steel Check — ${esc(COMPONENTS[state.activeComp].short)}</b>
                    <span style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));margin-left:8px">${esc(sa.source)} · ${esc(sa.unit)}</span>
                  </div>
                  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                    <span style="padding:3px 9px;border-radius:6px;font-size:var(--dl-fs-label,12px);font-weight:800;background:${sa.all_pass ? "var(--greenSoft,#dcfce7)" : "var(--redSoft,#fee2e2)"};color:${sa.all_pass ? "var(--green,#166534)" : "var(--red,#991b1b)"}">${sa.all_pass ? `✓ ${sa.total_segments_checked} PASS` : `⚠ ${sa.failed_segments} DEFICIT`} (${Math.round(Number(sa.worst_dc || 0) * 100)}%)</span>
                    <button type="button" class="dl-rs-btn" id="rs-btn-ast-auto-opt" style="border-color:var(--green,#15803d);color:var(--green,#15803d);font-weight:700">⚡ Smart Check</button>
                    <button type="button" class="dl-rs-btn" id="rs-btn-auto-all">⚡ Bridge Options</button>
                    <button type="button" class="dl-rs-btn" id="rs-btn-run-seg-ast">↻ Re-Check</button>
                  </div>
                </div>
                <table class="tbl">
                  <thead>
                    <tr><th>Station</th><th class="num">Mu+ (kNm)</th><th class="num">Vu (kN)</th><th class="num">Ast_req Bot</th><th class="num">Ast_prov Bot</th><th class="num">Ast_req Top</th><th class="num">Ast_prov Top</th><th class="num">Asv/s req</th><th class="num">Asv/s prov</th><th class="num">D/C</th><th>Status / Note</th></tr>
                  </thead>
                  <tbody>
                    ${(sa.stations || []).map(st => `<tr style="${st.status !== "PASS" ? "background:rgba(220,38,38,0.08)" : ""}">
                      <td class="mono">${esc(st.station_label)}</td>
                      <td class="num mono">${Number(st.Mu_pos_kNm || 0).toFixed(0)}</td>
                      <td class="num mono">${Number(st.Vu_kN || 0).toFixed(0)}</td>
                      <td class="num mono">${Number(st.ast_req_bot || 0).toFixed(0)}</td>
                      <td class="num mono"><b>${Number(st.ast_prov_bot || 0).toFixed(0)}</b></td>
                      <td class="num mono">${Number(st.ast_req_top || 0).toFixed(0)}</td>
                      <td class="num mono"><b>${Number(st.ast_prov_top || 0).toFixed(0)}</b></td>
                      <td class="num mono">${Number(st.asv_req_mm2_m || 0).toFixed(0)}</td>
                      <td class="num mono">${Number(st.asv_prov_mm2_m || 0).toFixed(0)}</td>
                      <td class="num mono">${Math.round(Number(st.dc || 0) * 100)}%</td>
                      <td><b style="color:${st.status === "PASS" ? "#15803d" : "#dc2626"}">${esc(st.status)}</b>${st.status !== "PASS" ? ` · <small>${esc(st.note || "")}</small>` : ""}</td>
                    </tr>`).join("")}
                  </tbody>
                </table>
              </div>`;
            })()}
          </div>
        </section>
      </div>
    </div>`;
  }

  function rerenderTabbody() {
    const tb = document.getElementById("tabbody");
    if (!tb) return;
    const scL = document.getElementById("rs-scroll-layers");
    const scT = document.getElementById("rs-scroll-templates");
    const savedScrollL = scL ? scL.scrollTop : 0;
    const savedScrollT = scT ? scT.scrollTop : 0;
    tb.innerHTML = renderTabHTML();
    bindTabEvents(tb);
    const newScL = document.getElementById("rs-scroll-layers");
    const newScT = document.getElementById("rs-scroll-templates");
    if (newScL && savedScrollL > 0) newScL.scrollTop = savedScrollL;
    if (newScT && savedScrollT > 0) newScT.scrollTop = savedScrollT;
  }

  let _liveSync3dTimer = null;
  function syncLiveStudioEditsToBridgeCfg(immediate = false) {
    const { P: pObj } = getBridgeCtx();
    const ck = state.activeBridgeComp;
    if (!pObj || !ck) return;
    if (!pObj.rebarTplCfg || typeof pObj.rebarTplCfg !== "object") pObj.rebarTplCfg = {};
    const prev = pObj.rebarTplCfg[ck] || {};
    pObj.rebarTplCfg[ck] = {
      mode: prev.mode === "default" ? "default" : "manual",
      templateId: state.activeTemplateId || prev.templateId || "",
      customSizing: false,
      liveStudioState: {
        activeComp: state.activeComp,
        cover: Number(state.cover) || 50,
        activePattern: state.activePattern || "uniform_straight",
        cutRatio: Number(state.cutRatio != null ? state.cutRatio : 0.20),
        stirrupZone: state.stirrupZone || "zoned_3",
        layers: JSON.parse(JSON.stringify(state.layers || [])),
        customSprayGroups: JSON.parse(JSON.stringify(state.customSprayGroups || [])),
      },
    };
    if (_liveSync3dTimer) { clearTimeout(_liveSync3dTimer); _liveSync3dTimer = null; }
    if (immediate) {
      syncBridgeStateQuietly(true);
    } else {
      _liveSync3dTimer = setTimeout(() => {
        _liveSync3dTimer = null;
        syncBridgeStateQuietly(true);
      }, 100);
    }
  }

  function updateLiveMetricsAnd3DInPlace(syncToBridge3D = true) {
    // < 5 ms Zero-Scroll-Jump, Zero-Focus-Loss live update!
    scheduleRebuild3DCage();
    if (syncToBridge3D) syncLiveStudioEditsToBridgeCfg();
    const eng = computeEngineeringModel();
    const legEl = document.getElementById("rs-live-legend");
    if (legEl) {
      const pills = eng.bbsRows.map(rRow => {
        const isPt = rRow.steelClass === "PRESTRESSED_HTS" || rRow.role === "pt_tendon";
        return `
        <button type="button" class="dl-rs-leg-pill" ${isPt ? 'style="border-color:#d946ef;background:#fdf4ff;color:#86198f"' : ""} ${rRow.layerIdx >= 0 ? `data-rs-vis="${rRow.layerIdx}"` : (rRow.sprayIdx != null ? `data-rs-sg-vis="${rRow.sprayIdx}"` : "")} title="Click to toggle visibility in 3D">
          <span style="width:9px;height:9px;border-radius:50%;background:${esc(rRow.color)};display:inline-block"></span>
          <b>${isPt ? "⚡ " : ""}${esc(rRow.mark)}</b> ${esc(rRow.diaLabel)} · ${esc(rRow.spacingLabel)} (${rRow.wt.toFixed(0)} kg)
        </button>`;
      }).join("");
      const splitL = eng.ptStrandKg > 0.1
        ? `HYSD: ${eng.hysdSteelKg.toFixed(1)} kg + ⚡ PT HTS: ${eng.ptStrandKg.toFixed(1)} kg = <b>${eng.totalSteelKg.toFixed(1)} kg</b>`
        : `${eng.totalSteelKg.toFixed(1)} kg`;
      legEl.innerHTML = `<span style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--muted,var(--ink2,#475569))">3D Bars (${splitL} · ${eng.ratioKgM3.toFixed(1)} kg/m³ · <b style="color:${eng.ircOk ? "var(--green,#059669)" : "var(--amber,#d97706)"}">${eng.ircOk ? "IRC:112 PASS" : "CHECK"}</b>):</span>${pills}`;
      legEl.querySelectorAll("[data-rs-vis]").forEach(b => {
        b.onclick = () => {
          const idx = Number(b.dataset.rsVis);
          if (state.layers[idx]) { state.layers[idx].visible = !state.layers[idx].visible; syncLiveStudioEditsToBridgeCfg(); rerenderTabbody(); }
        };
      });
      legEl.querySelectorAll("[data-rs-sg-vis]").forEach(b => {
        b.onclick = () => {
          const idx = Number(b.dataset.rsSgVis);
          if (state.customSprayGroups[idx]) { state.customSprayGroups[idx].visible = state.customSprayGroups[idx].visible === false; syncLiveStudioEditsToBridgeCfg(); rerenderTabbody(); }
        };
      });
    }
    const svgHost = document.getElementById("rs-svg-host");
    if (svgHost && state.activeView === "2d") svgHost.innerHTML = render2DGfcSvg(eng);
    const splitSvgHost = document.getElementById("rs-split-svg-host");
    if (splitSvgHost && state.activeView === "split") {
      splitSvgHost.innerHTML = render2DGfcSvg(eng, state.splitRightMode === "all" ? "all" : "secA");
    }
    const lspSvgHost = document.getElementById("rs-lsp-svg-host");
    if (lspSvgHost && state.activeView === "lsp_sd") {
      lspSvgHost.innerHTML = render2DGfcSvg(eng, "lsp_sd");
    }
    if (state.activeView === "paired_2d" && window.DL_TEMPLATE_BUNDLE_MGR) {
      const p2dHost = document.getElementById("rs-paired-2d-host");
      if (p2dHost) {
        clearTimeout(state._p2dDebounceTimer);
        state._p2dDebounceTimer = setTimeout(() => {
          const { res: rLive } = getBridgeCtx();
          const cMeta = COMPONENTS[state.activeComp] || { name: state.activeComp };
          window.DL_TEMPLATE_BUNDLE_MGR.renderPaired2DSheetsView(p2dHost, {
            component: state.activeComp,
            componentName: cMeta.name || state.activeComp,
            params: Object.assign({}, state.params || {}),
            layers: Array.isArray(state.layers) ? state.layers : [],
            cover: state.cover != null ? state.cover : 40,
            activeTemplateId: state.activeTemplateId || "",
            res: rLive || {},
          });
        }, 420);
      }
    }
    const cutLbl = document.getElementById("rs-cutdepth-lbl");
    if (cutLbl) {
      const axLen = _componentAxisLengthMm(state.activeComp, state.params);
      const rCut = clamp(Number(state.cutDepthRatio != null ? state.cutDepthRatio : 0.50), 0.02, 0.98);
      cutLbl.textContent = `${Math.round(rCut * axLen).toLocaleString()} mm (${Math.round(rCut * 100)}% of ${axLen.toLocaleString()} mm)`;
    }
    if (state.activeView === "mouse") {
      const ds = ensureMouseDesignerState();
      if (ds) ds.coverOverrideMm = Number(state.cover) || ds.coverOverrideMm;
      const mHost = document.getElementById("rs-view-mouse");
      if (mHost && window.DL_REBAR_MOUSE_DESIGNER) {
        mHost.innerHTML = renderMouseDesignerHtml();
        const tb = document.getElementById("tabbody");
        if (tb) bindTabEvents(tb);
      }
    }
    const bbsBtn = document.getElementById("rs-btn-tab-bbs");
    if (bbsBtn) bbsBtn.textContent = `📋 BBS (${eng.bbsRows.length})`;
  }

  function bindTabEvents(tb) {
    if (!tb) return;
    if (typeof document !== "undefined" && document.body) {
      const isFs = state.activeView === "mouse";
      document.body.style.overflow = isFs ? "hidden" : "";
      document.documentElement.style.overflow = isFs ? "hidden" : "";
      document.body.classList.toggle("dl-cad-fs-open", isFs);
    }
    if (window._dlMouseDesignerEscHandler) {
      window.removeEventListener("keydown", window._dlMouseDesignerEscHandler);
      window._dlMouseDesignerEscHandler = null;
    }
    if (window._dlMouseDesignerKeyHandler) {
      window.removeEventListener("keydown", window._dlMouseDesignerKeyHandler);
      window._dlMouseDesignerKeyHandler = null;
    }
    if (window._dlMouse3dResizeObs) {
      try { window._dlMouse3dResizeObs.disconnect(); } catch (_) {}
      window._dlMouse3dResizeObs = null;
    }
    if (window._dlMouseFsChangeHandler) {
      document.removeEventListener("fullscreenchange", window._dlMouseFsChangeHandler);
      window._dlMouseFsChangeHandler = null;
    }
    if (state.activeView === "3d" || state.activeView === "split") {
      const host3d = tb.querySelector("#rs-three-host");
      if (host3d) {
        ensureThreeMounted(host3d);
        rebuild3DCage();
        requestAnimationFrame(() => {
          resizeThree();
          if (threeCtx) threeCtx.needsRender = true;
        });
        setTimeout(() => {
          resizeThree();
          if (threeCtx) threeCtx.needsRender = true;
        }, 65);
      }
    } else if (state.activeView === "2d") {
      const svgHost = tb.querySelector("#rs-svg-host");
      if (svgHost && !svgHost.querySelector("svg")) {
        svgHost.innerHTML = render2DGfcSvg(computeEngineeringModel());
      }
    } else if (state.activeView === "lsp_sd") {
      const lspHost = tb.querySelector("#rs-lsp-svg-host");
      if (lspHost && !lspHost.querySelector("svg")) {
        lspHost.innerHTML = render2DGfcSvg(computeEngineeringModel(), "lsp_sd");
      }
    } else if (state.activeView === "mouse") {
      const mHost = tb.querySelector("#rs-view-mouse");
      const MD = window.DL_REBAR_MOUSE_DESIGNER;
      const ds = ensureMouseDesignerState();
      if (mHost && MD && ds) {
        const closeFs = (nextView = "3d") => {
          state.activeView = nextView;
          if (document.body) {
            document.body.style.overflow = "";
            document.documentElement.style.overflow = "";
            document.body.classList.remove("dl-cad-fs-open");
          }
          if (window._dlMouseDesignerEscHandler) {
            window.removeEventListener("keydown", window._dlMouseDesignerEscHandler);
            window._dlMouseDesignerEscHandler = null;
          }
          if (window._dlMouseDesignerKeyHandler) {
            window.removeEventListener("keydown", window._dlMouseDesignerKeyHandler);
            window._dlMouseDesignerKeyHandler = null;
          }
          if (window._dlMouse3dResizeObs) {
            try { window._dlMouse3dResizeObs.disconnect(); } catch (_) {}
            window._dlMouse3dResizeObs = null;
          }
          if (window._dlMouseFsChangeHandler) {
            document.removeEventListener("fullscreenchange", window._dlMouseFsChangeHandler);
            window._dlMouseFsChangeHandler = null;
          }
          rerenderTabbody();
        };
        const doUndoFs = () => {
          if (!state.historyStack.length) {
            ds.toastText = "Nothing to undo";
            ds.toastAt = Date.now();
            return bindMD();
          }
          const prevRaw = state.historyStack.pop();
          const prev = typeof prevRaw === "string" ? JSON.parse(prevRaw) : prevRaw;
          Object.assign(state, prev);
          state.activeView = "mouse";
          ds.toastText = "Reverted last bar change";
          ds.toastAt = Date.now();
          syncLiveStudioEditsToBridgeCfg(true);
          rerenderTabbody();
          notify("Reverted last bar change");
        };
        const bindMD = () => {
          MD.bindDesignerEvents(mHost, ds, state, {
            getCompiledSprayGroups: () => getActiveCompiledSprayGroups(),
            pushHistory: () => pushHistory(),
            notify: msg => notify(msg),
            onCloseFullScreen: () => closeFs("3d"),
            onSwitchView: vw => closeFs(vw || "3d"),
            onUndo: () => doUndoFs(),
            onSwitchComponent: nextCompId => {
              const cSpec = COMPONENTS[nextCompId];
              if (!cSpec) return;
              const prevLayout = ds.viewLayout;
              const prev3d = ds.show3dPreview;
              const prevSplitDir = ds.splitDir;
              const prevTheme = ds.cadTheme;
              loadBridgeComponentAndTemplate(cSpec.bridgeKey || state.activeBridgeComp, nextCompId);
              const nextDs = ensureMouseDesignerState();
              if (nextDs) {
                nextDs.viewLayout = prevLayout || "split";
                nextDs.show3dPreview = Boolean(prev3d);
                nextDs.splitDir = prevSplitDir || "lr";
                nextDs.cadTheme = prevTheme || "light";
                nextDs._userSetLayout = true;
              }
              state.activeView = "mouse";
              rerenderTabbody();
            },
            onSaveTemplate: (customName, makeDefault) => {
              saveCurrentManualArrangementAsTemplate(customName, makeDefault);
            },
            onToggle3DPaths: () => {
              state.showSprayPaths = !state.showSprayPaths;
            },
            onMount3DPreview: (hostEl, draftSg, opacity) => {
              ensureThreeMounted(hostEl);
              rebuild3DCage({ extraDraftGroup: draftSg, showDraftPath: true, opacityOverride: opacity });
              if (threeCtx && hostEl && hostEl.clientHeight > hostEl.clientWidth * 1.15 && threeCtx.idealRadius) {
                threeCtx.radius = Math.max(threeCtx.radius, threeCtx.idealRadius * 1.38);
                updateThreeCamera();
              }
              if (window._dlMouse3dResizeObs) {
                try { window._dlMouse3dResizeObs.disconnect(); } catch (_) {}
                window._dlMouse3dResizeObs = null;
              }
              if (typeof ResizeObserver !== "undefined" && hostEl) {
                const ro = new ResizeObserver(() => {
                  requestAnimationFrame(() => {
                    resizeThree();
                    if (threeCtx && threeCtx.renderer) threeCtx.renderer.render(threeCtx.scene, threeCtx.camera);
                  });
                });
                ro.observe(hostEl);
                window._dlMouse3dResizeObs = ro;
              }
              requestAnimationFrame(() => {
                resizeThree();
                if (threeCtx && threeCtx.renderer) threeCtx.renderer.render(threeCtx.scene, threeCtx.camera);
              });
              setTimeout(resizeThree, 75);
            },
            onUpdate3DPreview: (draftSg, opacity) => {
              if (threeCtx) {
                rebuild3DCage({ extraDraftGroup: draftSg, showDraftPath: true, opacityOverride: opacity });
              }
            },
            onSet3DOpacity: opacity => {
              const eff = clamp(Number(opacity || 0), 0, 0.95);
              if (threeCtx && threeCtx.concMat) {
                threeCtx.concMat.opacity = eff;
                threeCtx.concMat.visible = eff > 0.01;
                threeCtx.concMat.depthWrite = eff > 0.85;
                threeCtx.concMat.needsUpdate = true;
                threeCtx.needsRender = true;
                if (threeCtx.renderer) threeCtx.renderer.render(threeCtx.scene, threeCtx.camera);
              }
            },
            onSet3DCam: preset => {
              if (!threeCtx) return;
              if (preset === "iso") { threeCtx.theta = 0.72; threeCtx.phi = 1.08; }
              else if (preset === "front") { threeCtx.theta = 0; threeCtx.phi = PI / 2; }
              else if (preset === "side") { threeCtx.theta = PI / 2; threeCtx.phi = PI / 2; }
              else if (preset === "back") { threeCtx.theta = PI; threeCtx.phi = PI / 2; }
              else if (preset === "top") { threeCtx.theta = 0; threeCtx.phi = 0.14; }
              updateThreeCamera();
            },
            rerenderDesigner: () => {
              mHost.innerHTML = renderMouseDesignerHtml();
              bindMD();
            },
            onTemplateChanged: msg => {
              syncLiveStudioEditsToBridgeCfg(true);
              rerenderTabbody();
              if (msg) notify(msg);
            },
          });
        };
        bindMD();
        window._dlMouseFsChangeHandler = () => {
          setTimeout(() => {
            resizeThree();
            if (state.activeView === "mouse" && mHost) {
              mHost.innerHTML = renderMouseDesignerHtml();
              bindMD();
            }
          }, 90);
        };
        document.addEventListener("fullscreenchange", window._dlMouseFsChangeHandler);
        window._dlMouseDesignerEscHandler = evt => {
          if (evt.key === "Escape" && state.activeView === "mouse") {
            if (ds.draftPtsUV && ds.draftPtsUV.length > 0) {
              ds.draftPtsUV = [];
              ds.customPathUV = [];
              ds.toastText = "Cleared draft — press Esc again to exit";
              ds.toastAt = Date.now();
              mHost.innerHTML = renderMouseDesignerHtml();
              bindMD();
            } else {
              closeFs("3d");
            }
          }
        };
        window.addEventListener("keydown", window._dlMouseDesignerEscHandler);
      }
    }

    const topMouseBtn = tb.querySelector("#rs-btn-top-mouse-designer");
    if (topMouseBtn) topMouseBtn.onclick = () => openFullScreenMouseDesigner();
    const openMouseBtn = tb.querySelector("#rs-btn-open-mouse-designer");
    if (openMouseBtn) openMouseBtn.onclick = () => openFullScreenMouseDesigner();

    // Live Multi-Depth / Station Cut Slider & Quick Zone Presets (< 5 ms zero-scroll-jump!)
    const applyCutDepthRatio = (nextR) => {
      state.cutDepthRatio = clamp(Number(nextR), 0.02, 0.98);
      const inpEl = tb.querySelector("#rs-inp-cutdepth");
      if (inpEl) inpEl.value = String(Math.round(state.cutDepthRatio * 100));
      const lblEl = tb.querySelector("#rs-cutdepth-lbl");
      if (lblEl) {
        const axLen = _componentAxisLengthMm(state.activeComp, state.params);
        lblEl.textContent = `${Math.round(state.cutDepthRatio * axLen).toLocaleString()} mm (${Math.round(state.cutDepthRatio * 100)}% of ${axLen.toLocaleString()} mm)`;
      }
      scheduleRebuild3DCage();
      const engNow = computeEngineeringModel();
      const splitHost = tb.querySelector("#rs-split-svg-host");
      if (splitHost && state.activeView === "split") {
        splitHost.innerHTML = render2DGfcSvg(engNow, state.splitRightMode === "all" ? "all" : "secA");
      }
      const svgHost = tb.querySelector("#rs-svg-host");
      if (svgHost && state.activeView === "2d") {
        svgHost.innerHTML = render2DGfcSvg(engNow);
      }
    };
    const cutDepthInp = tb.querySelector("#rs-inp-cutdepth");
    if (cutDepthInp) {
      cutDepthInp.oninput = () => applyCutDepthRatio(Number(cutDepthInp.value || 50) / 100);
    }
    tb.querySelectorAll("[data-rs-cutpreset]").forEach(btn => {
      btn.onclick = () => applyCutDepthRatio(Number(btn.getAttribute("data-rs-cutpreset") || 0.50));
    });
    tb.querySelectorAll("[data-rs-split-2d]").forEach(btn => {
      btn.onclick = () => {
        state.splitRightMode = btn.getAttribute("data-rs-split-2d") || "secA";
        rerenderTabbody();
      };
    });
    const splitThemeBtn = tb.querySelector("#rs-split-theme-btn");
    if (splitThemeBtn) {
      splitThemeBtn.onclick = () => {
        state._userSet2dTheme = true;
        state.view2dTheme = (state.view2dTheme || "dark") === "dark" ? "light" : "dark";
        rerenderTabbody();
      };
    }
    const lspThemeBtn = tb.querySelector("#rs-lsp-toggle-theme");
    if (lspThemeBtn) {
      lspThemeBtn.onclick = () => {
        const curTh = _effectivePsciSdTheme();
        state._userSet2dTheme = true;
        state.view2dTheme = curTh === "dark" ? "light" : "dark";
        state._psciSdSvgKey = "";
        rerenderTabbody();
      };
    }
    const lspSaveSvgBtn = tb.querySelector("#rs-lsp-save-svg");
    if (lspSaveSvgBtn) {
      lspSaveSvgBtn.onclick = () => {
        const svgStr = state._psciSdSvgCache || render2DGfcSvg(computeEngineeringModel(), "lsp_sd");
        const blob = new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `REINFORCEMENT_DETAILS_${String(state.activeComp || "COMPONENT").toUpperCase()}.svg`;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 300);
        notify(`Saved ${a.download}!`);
      };
    }

    // Live 2D Multi-View GFC Toolbar handlers (< 5 ms instant refresh!)
    tb.querySelectorAll("[data-rs-2dview]").forEach(btn => {
      btn.onclick = () => {
        state.view2dFilter = btn.getAttribute("data-rs-2dview") || "all";
        rerenderTabbody();
      };
    });
    const cadSettings2dBtn = tb.querySelector("#rs-2d-cad-settings");
    if (cadSettings2dBtn) {
      cadSettings2dBtn.onclick = () => {
        if (window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.openModal === "function") {
          window.DL_CAD_SETTINGS.openModal({
            onApply: () => {
              const svgHost = tb.querySelector("#rs-svg-host");
              if (svgHost) svgHost.innerHTML = render2DGfcSvg(computeEngineeringModel());
              const mapHost = tb.querySelector("#rs-d2d-map-host");
              if (mapHost) mapHost.innerHTML = renderTemplateDrafting2DMapHtml();
            },
          });
        }
      };
    }
    const tglSingle2d = tb.querySelector("#rs-2d-toggle-single");
    if (tglSingle2d) {
      tglSingle2d.onclick = () => {
        state.view2dSingleBar = state.view2dSingleBar === false;
        tglSingle2d.textContent = state.view2dSingleBar ? "🧭 Single Bar + Array Path ✓" : "▦ Full Bar Array";
        const svgHost = tb.querySelector("#rs-svg-host");
        if (svgHost) svgHost.innerHTML = render2DGfcSvg(computeEngineeringModel());
      };
    }
    const tglTheme2d = tb.querySelector("#rs-2d-toggle-theme");
    if (tglTheme2d) {
      tglTheme2d.onclick = () => {
        const curTh = (state.activeComp === "psci_girder" && state.psciLsp2dMode !== false) ? _effectivePsciSdTheme() : (state.view2dTheme || "light");
        state._userSet2dTheme = true;
        state.view2dTheme = curTh === "dark" ? "light" : "dark";
        tglTheme2d.textContent = state.view2dTheme === "dark" ? "🌙 Dark CAD" : "📄 White Print";
        const svgHost = tb.querySelector("#rs-svg-host");
        if (svgHost) svgHost.innerHTML = render2DGfcSvg(computeEngineeringModel());
      };
    }
    const saveSvg2d = tb.querySelector("#rs-2d-save-svg");
    if (saveSvg2d) {
      saveSvg2d.onclick = () => {
        const svgStr = render2DGfcSvg(computeEngineeringModel());
        const blob = new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${state.activeComp}_2d_multiview_gfc.svg`;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 300);
        notify(`Saved ${state.activeComp}_2d_multiview_gfc.svg (1:1 synced with live 3D)!`);
      };
    }

    const aiLog = tb.querySelector("#rs-ai-log");
    if (aiLog) {
      bindAiLogInlineButtons(aiLog);
      aiLog.scrollTop = aiLog.scrollHeight;
    }

    const backBtn = tb.querySelector("#rs-btn-back-bridge");
    if (backBtn) {
      backBtn.onclick = () => {
        syncBridgeStateQuietly(true);
        if (window.DL_BRIDGE && typeof window.DL_BRIDGE.switchTab === "function") {
          window.DL_BRIDGE.switchTab("checks");
        }
      };
    }

    const viewMain3dBtn = tb.querySelector("#rs-btn-view-main-3d");
    if (viewMain3dBtn) {
      viewMain3dBtn.onclick = () => jumpToMain3DRebarView();
    }

    const startNewBtn = tb.querySelector("#rs-btn-start-new-tpl");
    if (startNewBtn) {
      startNewBtn.onclick = () => {
        state.leftSubTab = "layers";
        state.showSprayPaths = true;
        if (!state.manualSaveName) {
          state.manualSaveName = `${COMPONENTS[state.activeComp].short} Custom Spray Cage`;
        }
        rerenderTabbody();
      };
    }

    const togglePathsBtn = tb.querySelector("#rs-btn-toggle-spray-paths");
    if (togglePathsBtn) {
      togglePathsBtn.onclick = () => {
        state.showSprayPaths = !state.showSprayPaths;
        rerenderTabbody();
      };
    }

    tb.querySelectorAll("[data-rs-preset]").forEach(btn => {
      btn.onclick = () => applyQuickPresetRecipe(btn.dataset.rsPreset);
    });

    function getMidasStationForcesForComp(studioComp) {
      try {
        const st = window.DL_BRIDGE && typeof window.DL_BRIDGE.getState === "function" ? window.DL_BRIDGE.getState() : null;
        const run = st && st.activeRun;
        const aud = run && run.final_summary && run.final_summary.segment_ast_audit;
        if (!aud || !Array.isArray(aud.components)) return null;
        const found = aud.components.find(c => c && c.studio_comp === studioComp && Array.isArray(c.stations) && c.stations.length);
        if (!found) return null;
        return found.stations.map(s => ({
          ratio: Number(s.ratio || 0),
          mu_pos: Number(s.Mu_pos_kNm || 0),
          mu_neg: Number(s.Mu_neg_kNm || 0),
          vu: Number(s.Vu_kN || 0),
          pu: Number(s.Pu_kN || 0),
        }));
      } catch (_) {
        return null;
      }
    }

    async function applyProposedRebarOption(opt, targetBridgeComp, targetStudioComp, sourceLbl) {
      if (!opt) return;
      try {
        const bComp = targetBridgeComp || state.activeBridgeComp;
        const sComp = targetStudioComp || state.activeComp;
        const r = await fetch("/api/rebar-studio/apply-option", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            component: sComp,
            bridge_component: bComp,
            params: sComp === state.activeComp ? state.params : undefined,
            cover_mm: opt.cover != null ? opt.cover : state.cover,
            base_template_id: opt.base_template_id,
            base_template_name: opt.base_template_name,
            name: opt.name,
            code_ref: opt.code_ref,
            change_scope: opt.change_scope,
            pattern: opt.pattern,
            cutRatio: opt.cutRatio,
            stirrupZone: opt.stirrupZone,
            concreteGrade: opt.concreteGrade,
            steelGrade: opt.steelGrade,
            layers: opt.layers,
            worst_dc: opt.worst_dc,
            all_pass: opt.all_pass,
            tuned_changes: opt.tuned_changes,
            source: sourceLbl || "user_selected_option",
            overwrite_manual_default: false,
          }),
        });
        const data = await r.json();
        if (!r.ok || !data.ok) throw new Error(data.detail || "Apply option failed");
        if (sComp === state.activeComp) {
          pushHistory();
          state.activeTemplateId = `AUTO_OPT_${sComp.toUpperCase()}`;
          state.activeTemplateName = opt.name || opt.base_template_name;
          state.activeTemplateCodeRef = `${opt.code_ref || "IRC:112-2020"} · Base ${opt.base_template_id}`;
          state.activePattern = opt.pattern || state.activePattern;
          state.cutRatio = Number(opt.cutRatio != null ? opt.cutRatio : state.cutRatio);
          state.stirrupZone = opt.stirrupZone || state.stirrupZone;
          if (Array.isArray(opt.layers) && opt.layers.length) {
            state.layers = opt.layers.map((ly, i) => normalizeLayerBlock(ly, i, state.activeComp));
          }
          state.customSprayGroups = [];
        }
        if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
          await window.DL_REBAR.loadServerTemplates();
        }
        syncBridgeStateQuietly(true);
        rerenderTabbody();
        notify(`✓ Applied Option (${opt.change_scope || "Template"}): ${opt.base_template_id} (${opt.total_steel_kg} kg). 54 Standard Templates remain 100% untouched!`);
      } catch (err) {
        notify("Apply Option failed: " + err.message);
      }
    }

    async function runStudioAutoOptimizeComponent() {
      if (state.autoOptLoading) return;
      state.autoOptLoading = true;
      state.activeView = "ast";
      rerenderTabbody();
      try {
        const { P: pObj } = getBridgeCtx();
        const fckNum = Number(String(state.concreteGrade || "M35").replace(/[^\d.]/g, "")) || 35;
        const fyNum = String(state.steelGrade || "Fe500D").includes("550") ? 550 : 500;
        const midasForces = getMidasStationForcesForComp(state.activeComp);
        const r = await fetch("/api/rebar-studio/auto-optimize", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            component: state.activeComp,
            bridge_component: state.activeBridgeComp,
            params: state.params,
            cover_mm: state.cover,
            fck_mpa: fckNum,
            fy_mpa: fyNum,
            continuous: Boolean(pObj && pObj.cont),
            seismic_zone: Number((pObj && pObj.zone) || 3),
            station_forces: midasForces,
            save_auto_optimized: false,
            overwrite_manual_default: false,
          }),
        });
        const data = await r.json();
        if (!r.ok || !data.ok) throw new Error(data.detail || "Option check failed");
        state.autoOptResult = data;
        const win = data.winner;
        if (!state.segmentAstResult || state.segmentAstResult.component !== data.component) {
          state.segmentAstResult = {
            ok: true,
            source: data.source,
            component: data.component,
            unit: (win.stations && win.stations[0] && win.stations[0].unit) || "mm²",
            total_segments_checked: win.total_segments_checked,
            failed_segments: win.failed_segments,
            worst_dc: data.baseline ? data.baseline.worst_dc : win.worst_dc,
            all_pass: data.baseline ? data.baseline.all_pass : win.all_pass,
            stations: win.stations,
          };
        }
        notify(`✓ Found ${(data.options || []).length} clean Template / Bar Dia / Spacing options (Proposal-Only — nothing auto-changed!). Review & click ✓ Apply Option if desired.`);
      } catch (err) {
        notify("Option Check failed: " + err.message);
      } finally {
        state.autoOptLoading = false;
        rerenderTabbody();
      }
    }

    const optCompBtn = tb.querySelector("#rs-btn-auto-opt-comp");
    if (optCompBtn) optCompBtn.onclick = () => runStudioAutoOptimizeComponent();
    const astOptBtn = tb.querySelector("#rs-btn-ast-auto-opt");
    if (astOptBtn) astOptBtn.onclick = () => runStudioAutoOptimizeComponent();

    tb.querySelectorAll("[data-rs-apply-opt]").forEach(btn => {
      btn.onclick = () => {
        const idx = Number(btn.dataset.rsApplyOpt);
        const aor = state.autoOptResult;
        if (aor && Array.isArray(aor.options) && aor.options[idx]) {
          applyProposedRebarOption(aor.options[idx], state.activeBridgeComp, state.activeComp, aor.source);
        }
      };
    });
    tb.querySelectorAll("[data-rs-apply-bopt]").forEach(btn => {
      btn.onclick = () => {
        const idx = Number(btn.dataset.rsApplyBopt);
        const bp = state.bridgeOptProposals;
        const rec = bp && Array.isArray(bp.components) ? bp.components[idx] : null;
        if (rec && rec.recommended_option) {
          applyProposedRebarOption(rec.recommended_option, rec.bridge_component, rec.component, rec.source);
        }
      };
    });
    const dismissBProp = tb.querySelector("#rs-btn-dismiss-bprop");
    if (dismissBProp) dismissBProp.onclick = () => { state.bridgeOptProposals = null; rerenderTabbody(); };

    const resetAutoOptBtn = tb.querySelector("#rs-btn-reset-auto-opt");
    if (resetAutoOptBtn) {
      resetAutoOptBtn.onclick = async () => {
        if (window.DL_REBAR && typeof window.DL_REBAR.clearAutoOptimized === "function") {
          await window.DL_REBAR.clearAutoOptimized(state.activeBridgeComp);
        }
        state.autoOptResult = null;
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(state.activeBridgeComp, state.activeComp);
        rerenderTabbody();
        notify("Reverted cleanly to untouched standard built-in template.");
      };
    }

    const autoAllBtn = tb.querySelector("#rs-btn-auto-all");
    if (autoAllBtn) {
      autoAllBtn.onclick = async () => {
        autoAllBtn.disabled = true;
        const oldTxt = autoAllBtn.textContent;
        autoAllBtn.textContent = "⏳ Checking Full Bridge...";
        try {
          const { P: pObj } = getBridgeCtx();
          const stBridge = window.DL_BRIDGE && typeof window.DL_BRIDGE.getState === "function" ? window.DL_BRIDGE.getState() : null;
          const r = await fetch("/api/rebar-studio/auto-optimize-bridge", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              P: pObj || {},
              active_run: (stBridge && stBridge.activeRun) || {},
              save_auto_optimized: false,
              overwrite_manual_default: false,
            }),
          });
          const data = await r.json();
          if (!r.ok || !data.ok) throw new Error(data.detail || "Full bridge option check failed");
          state.bridgeOptProposals = data;
          state.activeView = "ast";
          rerenderTabbody();
          notify(`✓ Checked ${data.components_optimized} bridge components (Proposal-Only — nothing auto-changed!). Review options and click ✓ Apply on any component.`);
        } catch (err) {
          notify("Full-Bridge Options Check failed: " + err.message);
        } finally {
          autoAllBtn.disabled = false;
          autoAllBtn.textContent = oldTxt;
        }
      };
    }

    const allShapesBtn = tb.querySelector("#rs-btn-all-shapes");
    if (allShapesBtn) {
      allShapesBtn.onclick = () => {
        state.showAllShapes = !state.showAllShapes;
        rerenderTabbody();
      };
    }

    tb.querySelectorAll("[data-rs-bcomp]").forEach(b => {
      b.onclick = () => {
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(b.dataset.rsBcomp);
        rerenderTabbody();
      };
    });

    tb.querySelectorAll("[data-rs-scomp]").forEach(b => {
      b.onclick = () => {
        const cid = b.dataset.rsScomp;
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(COMPONENTS[cid].bridgeKey, cid);
        rerenderTabbody();
      };
    });

    tb.querySelectorAll("[data-rs-ltab]").forEach(b => {
      b.onclick = () => { state.leftSubTab = b.dataset.rsLtab; rerenderTabbody(); };
    });

    async function runStudioSegmentAstCheck() {
      state.segmentAstLoading = true;
      rerenderTabbody();
      try {
        const fckNum = Number(String(state.concreteGrade || "M35").replace(/[^\d.]/g, "")) || 35;
        const fyNum = String(state.steelGrade || "Fe500D").includes("550") ? 550 : 500;
        const midasForces = getMidasStationForcesForComp(state.activeComp);
        const r = await fetch("/api/rebar-studio/segment-ast-check", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            component: state.activeComp,
            bridge_component: state.activeBridgeComp,
            params: state.params,
            cover_mm: state.cover,
            fck_mpa: fckNum,
            fy_mpa: fyNum,
            station_forces: midasForces,
            spray_groups: getActiveCompiledSprayGroups(),
          }),
        });
        state.segmentAstResult = await r.json();
      } catch (err) {
        notify("Segment Ast check failed: " + err.message);
      } finally {
        state.segmentAstLoading = false;
        rerenderTabbody();
      }
    }

    async function runBarDecisionBoard() {
      state.decisionBoardLoading = true;
      rerenderTabbody();
      try {
        const { P: pRaw, res: rLive } = getBridgeCtx();
        const pObj = Object.assign({}, pRaw || {});
        const S0 = rLive && rLive.S ? rLive.S : null;
        if (S0) {
          if (Number(S0.Dsup || S0.D) > 0) pObj._liveS_D = Number(S0.Dsup || S0.D);
          if (Number(S0.Dg) > 0) pObj._liveS_Dg = Number(S0.Dg);
          if (Number(S0.ds) > 0) pObj._liveS_ds = Number(S0.ds);
          if (Number(S0.bw) > 0) pObj._liveS_bw = Number(S0.bw);
          if (Number(S0.nG) > 0) pObj._liveS_nG = Number(S0.nG);
        }
        const activeRun = (window.DL_MIDAS_STATE && window.DL_MIDAS_STATE.activeRun) ? window.DL_MIDAS_STATE.activeRun : null;
        const studioOverrides = {};
        if (state.activeComp && Array.isArray(state.layers) && state.layers.length) {
          studioOverrides[state.activeComp] = {
            layers: state.layers,
            params: state.params,
            cover: state.cover,
          };
        }
        const r = await fetch("/api/rebar-studio/bar-decision-board", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            P: pObj,
            active_run: activeRun || {},
            studio_overrides: studioOverrides,
            check_extra_fos: (window.DL_CHECK_EXTRA_FOS && typeof window.DL_CHECK_EXTRA_FOS.getMap === "function") ? window.DL_CHECK_EXTRA_FOS.getMap() : {},
          }),
        });
        const data = await r.json();
        if (!r.ok || !data.ok) throw new Error(data.detail || "Decision board check failed");
        state.decisionBoardResult = data;
      } catch (err) {
        notify("Bar Steel Decision Board failed: " + err.message);
      } finally {
        state.decisionBoardLoading = false;
        rerenderTabbody();
      }
    }

    async function openCustomBarChange() {
      const rows = ((state.decisionBoardResult && state.decisionBoardResult.rows) || []).filter(r => r.status !== "LOCKED");
      if (!rows.length) { notify("Run the Decision Board first.", true); return; }
      const mkList = rows.slice(0, 40).map(r => r.component + " | " + r.mark + " | " + r.current_provision).join("\n");
      const pick = window.prompt("Pick the bar to change (enter bar mark, e.g. s1 / B1 / SL2).\n\n" + mkList, rows[0].mark);
      if (!pick) return;
      const row = rows.find(r => r.mark.toLowerCase() === String(pick).trim().toLowerCase()) || rows.find(r => String(pick).trim() && r.component.toLowerCase().includes(String(pick).trim().toLowerCase()));
      if (!row) { notify("Bar mark not found in the decision board.", true); return; }
      const modeIn = (window.prompt("Manual bar change for " + row.mark + " (" + row.current_provision + ")\n\nD = dia only, S = spacing / Nos only, B = BOTH", "B") || "").trim().toUpperCase();
      if (modeIn !== "D" && modeIn !== "S" && modeIn !== "B") return;
      const diaIn = window.prompt("New dia (mm) for " + row.mark + " — blank keeps " + row.current_dia_mm, String(row.current_dia_mm));
      const spIn = window.prompt("New spacing / Nos for " + row.mark + " — blank keeps " + row.current_qty_or_spacing, String(row.current_qty_or_spacing));
      const manual = { mode: modeIn === "D" ? "dia" : (modeIn === "S" ? "count" : "both") };
      if (modeIn !== "S" && diaIn) manual.new_dia = Number(diaIn);
      if (modeIn !== "D" && spIn) manual.new_qty = Number(spIn);
      try {
        notify("⏳ Re-checking " + row.mark + " against IRC / IS codes...");
        const pObj = (typeof P !== "undefined" && P) ? P : {};
        const activeRun = (window.DL_MIDAS && typeof window.DL_MIDAS.getActiveRun === "function") ? window.DL_MIDAS.getActiveRun() : null;
        const pvRes = await fetch("/api/rebar-studio/preview-bar-change", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ P: pObj, active_run: activeRun || {}, change: { component: row.component, bridge_component: row.bridge_component, layer_id: row.layer_id, mark: row.mark }, manual, check_extra_fos: (window.DL_CHECK_EXTRA_FOS && typeof window.DL_CHECK_EXTRA_FOS.getMap === "function") ? window.DL_CHECK_EXTRA_FOS.getMap() : {} }) });
        const pv = await pvRes.json();
        if (!pv.ok) throw new Error(pv.detail || "preview failed");
        const wl = (pv.warnings || []).map(w => (w.severity === "error" ? "⛔ " : "⚠ ") + w.code + ": " + w.message + " [" + (w.clause || "") + "]").join("\n");
        const msg = "MARK " + pv.mark + " (" + pv.mode_requested.toUpperCase() + " change)\nBEFORE: " + pv.before.provision_text + "  Ast_prov=" + Math.round(pv.before.ast_prov) + "\nAFTER : " + pv.after.provision_text + "  Ast_prov=" + Math.round(pv.after.ast_prov) + "\nRE-CHECK: Ast_req=" + Math.round(pv.recheck.ast_req) + "  D/C=" + pv.recheck.dc + "  STATUS=" + pv.recheck.status + "\nCOLOUR: " + pv.colour.role_name + " / status " + pv.colour.status_label + "\nSTEEL DELTA: " + pv.delta_kg + " kg\n" + (wl ? "\nCODE / IRC CHECKS:\n" + wl : "\nNo code violations.") + "\n\n" + (pv.can_apply ? "Apply this change? (a NEW 3D template will be created and set as default)" : "BLOCKED by Indian code / IRC limits - cannot apply.");
        if (!window.confirm(msg)) return;
        if (!pv.can_apply) { notify("⛔ Blocked by IRC/code limits — adjust dia or spacing.", true); return; }
        const apRes = await fetch("/api/rebar-studio/apply-bar-decision", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decisions: [pv.decision] }) });
        const ap = await apRes.json();
        if (!ap.ok) throw new Error(ap.detail || "apply failed");
        const newTpl = (ap.new_default_templates || [])[0];
        if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") { try { await window.DL_REBAR.loadServerTemplates(); } catch (_) {} }
        syncBridgeStateQuietly(true);
        notify("✓ " + row.mark + " → " + pv.after.provision_text + (newTpl ? " — NEW 3D template saved & set as DEFAULT: " + newTpl.name : ""));
        await runBarDecisionBoard();
      } catch (err) { notify("Custom bar change failed: " + err.message, true); }
    }

    async function applyDecisionRows(rowList) {
      const valid = (rowList || []).filter(r => r && r.proposed_action);
      if (!valid.length) return;
      state.decisionApplyingId = valid.length === 1 ? valid[0].row_id : "__BATCH__";
      rerenderTabbody();
      try {
        const studioOverrides = {};
        if (state.activeComp && Array.isArray(state.layers) && state.layers.length) {
          studioOverrides[state.activeComp] = {
            layers: state.layers,
            params: state.params,
            cover: state.cover,
          };
        }
        const r = await fetch("/api/rebar-studio/apply-bar-decision", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ decisions: valid, studio_overrides: studioOverrides }),
        });
        const data = await r.json();
        if (!r.ok || !data.ok) throw new Error(data.detail || "Apply bar change failed");

        // Sync updated active component layers live into Studio & Main 3D Bridge!
        const hitCur = (data.applied_components || []).find(c => c.component === state.activeComp);
        if (hitCur && hitCur.template && hitCur.template.studioState && Array.isArray(hitCur.template.studioState.layers)) {
          pushHistory();
          state.layers = hitCur.template.studioState.layers.map((ly, i) => normalizeLayerBlock(ly, i, state.activeComp));
          state.activeTemplateId = hitCur.template.id || `BAR_DEC_${state.activeComp.toUpperCase()}`;
          state.activeTemplateName = hitCur.template.name || state.activeTemplateName;
          state.customSprayGroups = [];
        }
        if (window.DL_REBAR && typeof window.DL_REBAR.setAutoOptimizedMap === "function" && data.auto_optimized) {
          window.DL_REBAR.setAutoOptimizedMap(data.auto_optimized);
        } else if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
          await window.DL_REBAR.loadServerTemplates();
        }
        syncBridgeStateQuietly(true);
        notify(`✓ Automatically updated ${data.applied_count} bar(s): ${(data.applied_changes || []).slice(0, 3).join(" · ")}`);
        state.decisionApplyingId = "";
        await runBarDecisionBoard();
      } catch (err) {
        state.decisionApplyingId = "";
        rerenderTabbody();
        notify("Apply bar decision failed: " + err.message);
      }
    }

    async function handleImport3dZipOrLsp(file) {
      if (!file) return;
      const nm = String(file.name || "").toLowerCase();
      if (!nm.endsWith(".zip")) {
        return handleImportLspFile(file);
      }
      try {
        notify(`⏳ Importing Complete 3D Bridge Template Pack "${file.name}"...`);
        const arrBuf = await file.arrayBuffer();
        const bytes = new Uint8Array(arrBuf);
        let bin = "";
        for (let i = 0; i < bytes.length; i += 0x8000) {
          bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
        }
        const b64 = btoa(bin);
        const r = await fetch("/api/rebar-studio/import-complete-3d-lsp-zip", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filename: file.name, zip_base64: b64, set_as_default: true }),
        });
        const data = await r.json();
        if (!r.ok || !data.ok) throw new Error(data.detail || "ZIP import failed");
        if (window.DL_REBAR && typeof window.DL_REBAR.loadServerTemplates === "function") {
          await window.DL_REBAR.loadServerTemplates();
        }
        loadBridgeComponentAndTemplate(state.activeBridgeComp, state.activeComp);
        syncBridgeStateQuietly(true);
        rerenderTabbody();
        notify(`✓ Imported Complete 3D Template Pack (${data.imported_count} bridge components loaded & synced to 3D!)`);
      } catch (err) {
        notify("Complete 3D ZIP Import failed: " + err.message);
      }
    }

    async function exportComplete3dTemplatePackZip() {
      try {
        notify("⏳ Exporting Complete All-Components 3D Template Pack (.ZIP)...");
        const { P: pObj } = getBridgeCtx();
        const studioOverrides = {};
        if (state.activeComp && Array.isArray(state.layers) && state.layers.length) {
          studioOverrides[state.activeComp] = { layers: state.layers, params: state.params, cover: state.cover };
        }
        const r = await fetch("/api/rebar-studio/export-complete-3d-lsp-zip", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ P: pObj || {}, studio_overrides: studioOverrides }),
        });
        if (!r.ok) {
          const j = await r.json().catch(() => ({}));
          throw new Error(j.detail || "Export failed");
        }
        const blob = await r.blob();
        const cd = r.headers.get("Content-Disposition") || "";
        const m = cd.match(/filename="?([^"]+)"?/i);
        const fname = m ? m[1] : "Complete_3D_Bridge_Templates.zip";
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = fname;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 4000);
        notify(`✓ Exported Complete 3D Template Pack: ${fname}`);
      } catch (err) {
        notify("Complete 3D ZIP Export failed: " + err.message);
      }
    }

    function _currentBundleCtx() {
      const cMeta = COMPONENTS[state.activeComp] || { name: state.activeComp };
      const { P: pLive, res: rLive } = getBridgeCtx();
      let geo3d = null;
      try {
        if (window.DL_3D && typeof window.DL_3D.extractCanonicalGeometry === "function") {
          const gRaw = window.DL_3D.extractCanonicalGeometry();
          if (gRaw && typeof gRaw === "object") {
            geo3d = Object.assign({}, gRaw, {
              hydraulics_site: Object.assign({}, gRaw.hydraulics_site, { bed_fn: undefined, scour_fn: undefined }),
              raw_S: undefined,
              raw_sk: undefined,
            });
          }
        }
      } catch (_) {}
      const shapeCfg = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
        ? window.DLComponentShapes.get() : null;
      return {
        component: state.activeComp,
        componentName: cMeta.name || state.activeComp,
        params: Object.assign({}, state.params || {}),
        layers: Array.isArray(state.layers) ? state.layers : [],
        cover: state.cover != null ? state.cover : (state.activeComp === "psci_girder" ? 40 : 50),
        activeTemplateId: state.activeTemplateId || "",
        res: rLive || {},
        geometry_3d: geo3d,
        component_shapes: shapeCfg,
        rebar_cfgs: (pLive && pLive.rebarTplCfg) || {},
      };
    }

    if (state.activeView === "paired_2d" && window.DL_TEMPLATE_BUNDLE_MGR) {
      const p2dHost = tb.querySelector("#rs-paired-2d-host");
      if (p2dHost) window.DL_TEMPLATE_BUNDLE_MGR.renderPaired2DSheetsView(p2dHost, _currentBundleCtx());
    }

    const manageBundleBtn = tb.querySelector("#rs-btn-manage-bundle");
    if (manageBundleBtn && window.DL_TEMPLATE_BUNDLE_MGR) {
      manageBundleBtn.onclick = () => {
        window.DL_TEMPLATE_BUNDLE_MGR.openBundleModal(_currentBundleCtx(), () => {
          state.activeView = "paired_2d";
          rerenderTabbody();
        });
      };
    }

    const jumpChecksBtn = tb.querySelector("#rs-btn-jump-checks");
    if (jumpChecksBtn) {
      jumpChecksBtn.onclick = () => {
        if (window.DL_BRIDGE && typeof window.DL_BRIDGE.switchTab === "function") {
          window.DL_BRIDGE.switchTab("checks");
        } else if (typeof switchTab === "function") {
          switchTab("checks");
        }
        setTimeout(() => {
          const el = document.getElementById("dl-dual-check-prelim");
          if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 120);
      };
    }

    tb.querySelectorAll("[data-rs-view]").forEach(b => {
      b.onclick = () => {
        if (b.dataset.rsView === "mouse") {
          openFullScreenMouseDesigner();
          return;
        }
        state.activeView = b.dataset.rsView;
        if (state.activeView === "ast") {
          runStudioSegmentAstCheck();
        } else if (state.activeView === "decision") {
          runBarDecisionBoard();
        } else {
          rerenderTabbody();
        }
      };
    });

    const openDecTopBtn = tb.querySelector("#rs-btn-open-decision-top");
    if (openDecTopBtn) {
      openDecTopBtn.onclick = () => {
        state.activeView = "decision";
        runBarDecisionBoard();
      };
    }
    const runDecBtn = tb.querySelector("#rs-btn-run-decision-board");
    if (runDecBtn) runDecBtn.onclick = () => runBarDecisionBoard();

    tb.querySelectorAll("[data-rs-dec-filter]").forEach(b => {
      b.onclick = () => { state.decisionFilterStatus = b.dataset.rsDecFilter; rerenderTabbody(); };
    });
    const decCompSel = tb.querySelector("#rs-dec-comp-filter");
    if (decCompSel) {
      decCompSel.onchange = () => { state.decisionFilterComp = decCompSel.value; rerenderTabbody(); };
    }
    const customBarBtn = tb.querySelector("#rs-btn-custom-bar");
    if (customBarBtn) customBarBtn.onclick = () => openCustomBarChange();

    tb.querySelectorAll("[data-rs-apply-bar]").forEach(btn => {
      btn.onclick = () => {
        const rid = btn.dataset.rsApplyBar;
        const row = ((state.decisionBoardResult && state.decisionBoardResult.rows) || []).find(x => x.row_id === rid);
        if (row) applyDecisionRows([row]);
      };
    });
    tb.querySelectorAll("[data-rs-jump-comp]").forEach(btn => {
      btn.onclick = () => {
        const sc = btn.dataset.rsJumpComp;
        const bk = btn.dataset.rsJumpBcomp;
        state.activeView = "3d";
        loadBridgeComponentAndTemplate(bk, sc);
        rerenderTabbody();
      };
    });
    const fixLessBtn = tb.querySelector("#rs-btn-fix-all-less");
    if (fixLessBtn) {
      fixLessBtn.onclick = () => {
        const lessRows = ((state.decisionBoardResult && state.decisionBoardResult.rows) || []).filter(r => r.status === "LESS" && r.proposed_action);
        applyDecisionRows(lessRows);
      };
    }
    const redMoreBtn = tb.querySelector("#rs-btn-reduce-all-more");
    if (redMoreBtn) {
      redMoreBtn.onclick = () => {
        const moreRows = ((state.decisionBoardResult && state.decisionBoardResult.rows) || []).filter(r => r.status === "MORE" && r.proposed_action);
        applyDecisionRows(moreRows);
      };
    }
    const revAllDecBtn = tb.querySelector("#rs-btn-revert-all-dec");
    if (revAllDecBtn) {
      revAllDecBtn.onclick = async () => {
        if (window.DL_REBAR && typeof window.DL_REBAR.clearAutoOptimized === "function") {
          await window.DL_REBAR.clearAutoOptimized("all");
        } else {
          await fetch("/api/rebar-studio/auto-optimized/all", { method: "DELETE" });
        }
        loadBridgeComponentAndTemplate(state.activeBridgeComp, state.activeComp);
        syncBridgeStateQuietly(true);
        notify("↺ Reverted all bar decisions to Pure Standard Built-in Templates.");
        await runBarDecisionBoard();
      };
    }

    const runAstBtn = tb.querySelector("#rs-btn-run-seg-ast");
    if (runAstBtn) runAstBtn.onclick = () => runStudioSegmentAstCheck();

    if (
      state.activeView === "ast" &&
      !state.segmentAstLoading &&
      (!state.segmentAstResult || !state.segmentAstResult.ok || state.segmentAstResult.component !== state.activeComp)
    ) {
      runStudioSegmentAstCheck();
    }

    const cut1to1Btn = tb.querySelector("#rs-btn-cut-1to1-dxf");
    if (cut1to1Btn) {
      cut1to1Btn.onclick = async () => {
        cut1to1Btn.disabled = true;
        cut1to1Btn.textContent = "⏳ Slicing 1:1 DXF...";
        try {
          const r = await fetch("/api/stage3/slice-dxf", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              assembly: "single_component",
              component: state.activeComp,
              params: state.params,
              cover_mm: state.cover,
              spray_groups: getActiveCompiledSprayGroups(),
              view_type: "multi_view_bundle",
              sheet_mode: "modular_1to1",
              station_ratio: 0.50,
              include_bbs: true,
              include_ast_stamp: true,
            }),
          });
          const data = await r.json();
          if (data && data.dxf_url) {
            const a = document.createElement("a");
            a.href = data.dxf_url;
            a.download = data.dxf_filename || `${state.activeComp}_1to1_bundle.dxf`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            notify(`Exported 1:1 mm AutoCAD Bundle (.dxf) with ${data.audit ? data.audit.cut_bar_dots_count : 0} cut bar dots & 0 errors!`);
          }
        } catch (err) {
          notify("1:1 AutoCAD export failed: " + err.message);
        } finally {
          cut1to1Btn.disabled = false;
          cut1to1Btn.textContent = "✂ 1:1 Section DXF";
        }
      };
    }

    tb.querySelectorAll("[data-rs-set-auto]").forEach(card => {
      card.onclick = () => {
        const ck = card.dataset.rsSetAuto;
        const { P: pObj } = getBridgeCtx();
        if (pObj) {
          if (!pObj.rebarTplCfg) pObj.rebarTplCfg = {};
          pObj.rebarTplCfg[ck] = { mode: "force_auto", templateId: "", customSizing: false };
          syncBridgeStateQuietly(true);
        }
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(ck, state.showAllShapes ? state.activeComp : undefined);
        rerenderTabbody();
      };
    });

    tb.querySelectorAll("[data-rs-pick-tpl]").forEach(card => {
      card.onclick = e => {
        if (e.target && (e.target.closest("[data-rs-del-tpl]") || e.target.closest("[data-rs-star-def]") || e.target.closest("[data-rs-edit-tpl]"))) return;
        const tplId = card.dataset.rsPickTpl;
        const ck = card.dataset.rsPickComp || state.activeBridgeComp;
        const { P: pObj } = getBridgeCtx();
        if (pObj) {
          if (!pObj.rebarTplCfg) pObj.rebarTplCfg = {};
          pObj.rebarTplCfg[ck] = { mode: "manual", templateId: tplId, customSizing: false };
          syncBridgeStateQuietly(true);
        }
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(ck, state.activeComp);
        if (!["split", "3d", "2d", "lsp_sd", "bbs", "mouse"].includes(state.activeView)) state.activeView = "split";
        rerenderTabbody();
      };
    });

    tb.querySelectorAll("[data-rs-edit-tpl]").forEach(btn => {
      btn.onclick = e => {
        e.stopPropagation();
        const tplId = btn.dataset.rsEditTpl;
        const ck = btn.dataset.rsEditComp || state.activeBridgeComp;
        const { P: pObj } = getBridgeCtx();
        if (pObj) {
          if (!pObj.rebarTplCfg) pObj.rebarTplCfg = {};
          pObj.rebarTplCfg[ck] = { mode: "manual", templateId: tplId, customSizing: false };
          syncBridgeStateQuietly(true);
        }
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(ck, state.activeComp);
        state.manualSaveName = state.activeTemplateName || "";
        state.leftSubTab = "layers";
        if (!["3d", "bbs", "ast"].includes(state.activeView)) state.activeView = "3d";
        rerenderTabbody();
      };
    });

    tb.querySelectorAll("[data-rs-star-def]").forEach(btn => {
      btn.onclick = e => {
        e.stopPropagation();
        const tid = btn.dataset.rsStarDef;
        const ck = btn.dataset.rsStarComp || state.activeBridgeComp;
        if (!window.DL_REBAR || typeof window.DL_REBAR.setDefaultTemplate !== "function") return;
        const curDef = window.DL_REBAR.getDefaultTemplateForComp ? window.DL_REBAR.getDefaultTemplateForComp(ck) : "";
        const nextId = curDef === tid ? "" : tid;
        window.DL_REBAR.setDefaultTemplate(ck, nextId, true);
        syncBridgeStateQuietly(true);
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(ck, state.activeComp);
        if (!["3d", "bbs", "ast"].includes(state.activeView)) state.activeView = "3d";
        rerenderTabbody();
        notify(nextId ? "★ Set as Default Template! Synced to Main 3D Bridge View & 3D Handover Pack." : "Cleared ★ Default Template (reverted to Auto Economical).");
      };
    });

    const saveCustomTplBtn = tb.querySelector("#rs-btn-save-custom-tpl");
    if (saveCustomTplBtn) {
      saveCustomTplBtn.onclick = () => {
        const compDefNow = COMPONENTS[state.activeComp] || { short: state.activeComp };
        const suggested = state.manualSaveName || `${compDefNow.short} Custom (${state.activeTemplateId || "Edited"})`;
        const entered = typeof window.prompt === "function"
          ? window.prompt("Save current rebar arrangement as a Custom Template (built-in Active Default stays untouched):", suggested)
          : suggested;
        if (entered === null) return;
        const cleanNm = String(entered || "").trim() || suggested;
        state.manualSaveName = cleanNm;
        saveCurrentManualArrangementAsTemplate(cleanNm, false);
      };
    }

    const resetActiveDefBtn = tb.querySelector("#rs-btn-reset-active-def");
    if (resetActiveDefBtn) {
      resetActiveDefBtn.onclick = async () => {
        const ck = state.activeBridgeComp;
        const { P: pObj } = getBridgeCtx();
        if (pObj && pObj.rebarTplCfg && ck) {
          delete pObj.rebarTplCfg[ck];
        }
        if (window.DL_REBAR && typeof window.DL_REBAR.setDefaultTemplate === "function") {
          window.DL_REBAR.setDefaultTemplate(ck, "", false);
        }
        if (window.DL_REBAR && typeof window.DL_REBAR.clearAutoOptimized === "function") {
          try { await window.DL_REBAR.clearAutoOptimized(ck); } catch (_) {}
        }
        state.activeTemplateId = "";
        state.segmentAstResult = null;
        loadBridgeComponentAndTemplate(ck, state.activeComp);
        syncBridgeStateQuietly(true);
        rerenderTabbody();
        notify("↺ Restored canonical Shape-Synced Active Default template.");
      };
    }

    tb.querySelectorAll("[data-rs-del-tpl]").forEach(btn => {
      btn.onclick = e => {
        e.stopPropagation();
        if (window.DL_REBAR && typeof window.DL_REBAR.deleteCustomTemplate === "function") {
          window.DL_REBAR.deleteCustomTemplate(btn.dataset.rsDelTpl);
          syncBridgeStateQuietly(true);
          loadBridgeComponentAndTemplate(state.activeBridgeComp);
          rerenderTabbody();
          notify("Custom template removed.");
        }
      };
    });

    // Zero Scroll-Jump Live Input Handlers (< 5 ms!)
    const cSel = tb.querySelector("#rs-inp-conc");
    if (cSel) cSel.onchange = () => { state.concreteGrade = cSel.value; updateLiveMetricsAnd3DInPlace(); };
    const sSel = tb.querySelector("#rs-inp-steel");
    if (sSel) sSel.onchange = () => { state.steelGrade = sSel.value; updateLiveMetricsAnd3DInPlace(); };
    const covInp = tb.querySelector("#rs-inp-cov");
    if (covInp) covInp.oninput = () => { state.cover = clamp(Number(covInp.value) || 45, 30, 100); updateLiveMetricsAnd3DInPlace(); };

    tb.querySelectorAll("[data-rs-slider]").forEach(sl => {
      sl.oninput = () => {
        const k = sl.dataset.rsSlider;
        state.params[k] = Number(sl.value);
        const lbl = tb.querySelector(`[data-rs-pval="${k}"]`);
        if (lbl) lbl.textContent = sl.value + (k === "nGirders" ? "" : " mm");
        updateLiveMetricsAnd3DInPlace(false);
      };
    });

    tb.querySelectorAll("[data-rs-lrole]").forEach(el => {
      el.onchange = () => {
        const idx = Number(el.dataset.rsLrole);
        const roles = COMPONENT_ROLES[state.activeComp] || COMPONENT_ROLES.tbeam_3g;
        const rDef = roles.find(r => r.role === el.value) || roles[0];
        if (state.layers[idx] && rDef) {
          state.layers[idx].role = rDef.role;
          state.layers[idx].desc = rDef.label;
          state.layers[idx].mode = rDef.mode;
          state.layers[idx].shape = rDef.shape;
          state.layers[idx].qty = rDef.mode === "spacing" ? 150 : 6;
          syncLiveStudioEditsToBridgeCfg();
          rerenderTabbody();
        }
      };
    });

    tb.querySelectorAll("[data-rs-lidx]").forEach(el => {
      const applyVal = () => {
        const idx = Number(el.dataset.rsLidx);
        const f = el.dataset.rsLf;
        if (!state.layers[idx]) return;
        state.layers[idx][f] = Number(el.value);
        if (f === "qty" && state.layers[idx].mode === "spacing") {
          state.layers[idx].endPitchMm = Number(el.value);
        }
        updateLiveMetricsAnd3DInPlace();
      };
      el.oninput = applyVal;
      el.onchange = applyVal;
    });

    tb.querySelectorAll("[data-rs-lshape]").forEach(el => {
      el.onchange = () => {
        const idx = Number(el.dataset.rsLshape);
        if (state.layers[idx]) {
          state.layers[idx].shape = el.value;
          updateLiveMetricsAnd3DInPlace();
        }
      };
    });

    tb.querySelectorAll("[data-rs-del-layer]").forEach(btn => {
      btn.onclick = () => {
        const idx = Number(btn.dataset.rsDelLayer);
        if (idx >= 0 && idx < state.layers.length) {
          pushHistory();
          state.layers.splice(idx, 1);
          syncLiveStudioEditsToBridgeCfg(true);
          rerenderTabbody();
        }
      };
    });

    const addLayerBtn = tb.querySelector("#rs-btn-add-layer");
    if (addLayerBtn) {
      addLayerBtn.onclick = () => {
        pushHistory();
        const roles = COMPONENT_ROLES[state.activeComp] || COMPONENT_ROLES.tbeam_3g;
        const n = state.layers.length + 1;
        const rDef = roles[n % roles.length] || roles[0];
        state.layers.push(normalizeLayerBlock({
          mark: `B${n}`,
          role: rDef.role,
          desc: rDef.label,
          dia: 20,
          altDia: 0,
          qty: rDef.mode === "spacing" ? 150 : 4,
          mode: rDef.mode,
          shape: rDef.shape,
          color: rDef.color,
          visible: true,
        }, n - 1, state.activeComp));
        syncLiveStudioEditsToBridgeCfg();
        rerenderTabbody();
      };
    }

    // Custom `Bar Line + Array Path + Gap` Handlers
    const addCsgBtn = tb.querySelector("#rs-btn-add-csg");
    if (addCsgBtn && window.DL_REBAR_SPRAY) {
      addCsgBtn.onclick = () => {
        const parseVec3 = s => String(s || "").split(",").map(v => Number(v.trim()) || 0).slice(0, 3);
        const rawPtsStr = (tb.querySelector("#rs-csg-pts") || {}).value || "";
        const ptsMm = rawPtsStr
          .split(";")
          .map(seg => seg.trim())
          .filter(Boolean)
          .map(parseVec3)
          .filter(p => p.length === 3);
        const pKind = (tb.querySelector("#rs-csg-pkind") || {}).value || "linear";
        if (ptsMm.length < 2 && pKind !== "helix") {
          return notify("Enter at least 2 points `x,y,z; x,y,z` for the Single Bar Line!");
        }
        pushHistory();
        const domVal = (tb.querySelector("#rs-csg-dom") || {}).value || "full";
        const gapMm = clamp(Number((tb.querySelector("#rs-csg-gap") || {}).value || 140), 55, 450);
        const newSg = window.DL_REBAR_SPRAY.normalizeRawSprayGroup({
          mark: (tb.querySelector("#rs-csg-mark") || {}).value || `CU${(state.customSprayGroups || []).length + 1}`,
          desc: (tb.querySelector("#rs-csg-desc") || {}).value || "Custom Bar + Path + Gap",
          dia_mm: Number((tb.querySelector("#rs-csg-dia") || {}).value || 20),
          color: "#06b6d4",
          bar_line: { coord_mode: "mm", sub_domain: domVal, points: ptsMm },
          array_path: {
            coord_mode: "mm",
            kind: pKind,
            sub_domain: domVal,
            start: parseVec3((tb.querySelector("#rs-csg-start") || {}).value),
            end: parseVec3((tb.querySelector("#rs-csg-end") || {}).value),
            rotate_with_path: pKind === "ring" || pKind === "perimeter_rect",
          },
          gap: { mode: "gap", gap_mm: gapMm },
        }, (state.customSprayGroups || []).length, state.activeComp, state.params, state.cover);
        state.customSprayGroups.push(newSg);
        state.showSprayPaths = true;
        syncLiveStudioEditsToBridgeCfg();
        rerenderTabbody();
        notify(`Recorded & sprayed "${newSg.mark}" (${pKind.toUpperCase()} path @ ${gapMm} mm c/c)!`);
      };
    }

    tb.querySelectorAll("[data-rs-sg-vis]").forEach(btn => {
      btn.onclick = () => {
        const i = Number(btn.dataset.rsSgVis);
        if (state.customSprayGroups[i]) {
          state.customSprayGroups[i].visible = state.customSprayGroups[i].visible === false;
          syncLiveStudioEditsToBridgeCfg();
          rerenderTabbody();
        }
      };
    });

    tb.querySelectorAll("[data-rs-sg-edit]").forEach(btn => {
      btn.onclick = () => {
        const i = Number(btn.getAttribute("data-rs-sg-edit"));
        const sg = (state.customSprayGroups || [])[i];
        if (!sg) return;
        const ds = ensureMouseDesignerState();
        if (ds) {
          ds.selectedTarget = { source: "custom", idx: i, mark: sg.mark };
          ds.draftMark = sg.mark || "U1";
          ds.draftDesc = sg.desc || "";
          ds.draftDia = sg.dia_mm || 16;
          ds.draftColor = sg.color || "#ec4899";
          ds.mirrorX = Boolean(sg.mirror_x);
          if (sg._mouseMeta) {
            ds.plane = sg._mouseMeta.plane || "secA";
            ds.draftMode = sg._mouseMeta.draftMode || "shape";
            ds.dotMode = sg._mouseMeta.dotMode || "click";
            ds.draftPtsUV = (sg._mouseMeta.draftPtsUV || []).map(q => [q[0], q[1]]);
            ds.arrayAxis = sg._mouseMeta.arrayAxis || "perp";
            ds.shapePathMode = sg._mouseMeta.shapePathMode || "auto";
            ds.pathCircleUV = sg._mouseMeta.pathCircleUV ? { ...sg._mouseMeta.pathCircleUV } : null;
            ds.pathRectUV = Array.isArray(sg._mouseMeta.pathRectUV) ? sg._mouseMeta.pathRectUV.map(q => [q[0], q[1]]) : null;
            ds.pathArcUV = Array.isArray(sg._mouseMeta.pathArcUV) ? sg._mouseMeta.pathArcUV.map(q => [q[0], q[1]]) : [];
            ds.pathPolyUV = Array.isArray(sg._mouseMeta.pathPolyUV) ? sg._mouseMeta.pathPolyUV.map(q => [q[0], q[1]]) : [];
            ds.pathClosed = Boolean(sg._mouseMeta.pathClosed);
            ds.rotateAlongPath = Boolean(sg._mouseMeta.rotateAlongPath);
            ds.startOffsetMm = sg._mouseMeta.startOffsetMm != null ? sg._mouseMeta.startOffsetMm : ds.coverOverrideMm;
            ds.endOffsetMm = sg._mouseMeta.endOffsetMm != null ? sg._mouseMeta.endOffsetMm : ds.coverOverrideMm;
            ds.tool = ds.draftMode === "point" ? "point" : "select";
          }
        }
        state.activeView = "mouse";
        rerenderTabbody();
      };
    });

    tb.querySelectorAll("[data-rs-sg-del]").forEach(btn => {
      btn.onclick = () => {
        const i = Number(btn.dataset.rsSgDel);
        if (state.customSprayGroups[i]) {
          pushHistory();
          state.customSprayGroups.splice(i, 1);
          syncLiveStudioEditsToBridgeCfg();
          rerenderTabbody();
        }
      };
    });

    tb.querySelectorAll("[data-rs-sg-idx]").forEach(el => {
      const applySg = () => {
        const i = Number(el.dataset.rsSgIdx);
        const f = el.dataset.rsSgF;
        const sg = state.customSprayGroups[i];
        if (!sg) return;
        if (!sg.gap) sg.gap = { mode: "gap", gap_mm: 150, count: 6 };
        if (f === "dia_mm") sg.dia_mm = Number(el.value);
        else if (f === "gap_mode") {
          sg.gap.mode = el.value;
          syncLiveStudioEditsToBridgeCfg();
          rerenderTabbody();
          return;
        } else if (f === "gap_val") {
          const v = Number(el.value) || 100;
          if (sg.gap.mode === "count") sg.gap.count = clamp(Math.round(v), 1, 96);
          else if (sg.gap.mode === "zoned_gap") { sg.gap.end_gap_mm = clamp(v, 55, 350); sg.gap.mid_gap_mm = Math.min(350, Math.round((v * 1.45) / 10) * 10); }
          else sg.gap.gap_mm = clamp(v, 55, 450);
        }
        updateLiveMetricsAnd3DInPlace();
      };
      el.oninput = applySg;
      el.onchange = applySg;
    });

    const manNameInp = tb.querySelector("#rs-manual-tpl-name");
    if (manNameInp) manNameInp.oninput = () => { state.manualSaveName = manNameInp.value; };
    const manDefChk = tb.querySelector("#rs-manual-set-def");
    if (manDefChk) manDefChk.onchange = () => { state.manualSetDefault = manDefChk.checked; };
    const saveManBtn = tb.querySelector("#rs-btn-save-manual-tpl");
    if (saveManBtn) {
      saveManBtn.onclick = () => {
        const nm = (tb.querySelector("#rs-manual-tpl-name") || {}).value || state.manualSaveName;
        const mkDef = tb.querySelector("#rs-manual-set-def") ? tb.querySelector("#rs-manual-set-def").checked : state.manualSetDefault;
        saveCurrentManualArrangementAsTemplate(nm, mkDef);
      };
    }

    tb.querySelectorAll("[data-rs-vis]").forEach(b => {
      b.onclick = () => {
        const idx = Number(b.dataset.rsVis);
        if (state.layers[idx]) {
          state.layers[idx].visible = !state.layers[idx].visible;
          syncLiveStudioEditsToBridgeCfg(true);
          rerenderTabbody();
        }
      };
    });

    const opac = tb.querySelector("#rs-inp-opac");
    if (opac) {
      opac.oninput = () => {
        state.concreteOpacity = Number(opac.value) / 100;
        scheduleRebuild3DCage();
      };
    }

    tb.querySelectorAll("[data-rs-cam]").forEach(b => {
      b.onclick = () => {
        if (!threeCtx) return;
        const m = b.dataset.rsCam;
        if (m === "iso") { threeCtx.theta = 0.72; threeCtx.phi = 1.08; }
        else if (m === "front") { threeCtx.theta = 0; threeCtx.phi = PI / 2; }
        else if (m === "side") { threeCtx.theta = PI / 2; threeCtx.phi = PI / 2; }
        else if (m === "top") { threeCtx.theta = 0; threeCtx.phi = 0.14; }
        updateThreeCamera();
      };
    });

    const lspInp = tb.querySelector("#rs-inp-lsp-file");
    if (lspInp) {
      lspInp.onchange = () => {
        const f = lspInp.files && lspInp.files[0];
        lspInp.value = "";
        if (f) handleImport3dZipOrLsp(f);
      };
    }
    const triggerImpLsp = () => { if (lspInp) lspInp.click(); };
    const impLspBtn = tb.querySelector("#rs-btn-imp-lsp");
    if (impLspBtn) impLspBtn.onclick = triggerImpLsp;
    const leftImpLspBtn = tb.querySelector("#rs-btn-left-imp-lsp");
    if (leftImpLspBtn) leftImpLspBtn.onclick = triggerImpLsp;

    const expComplete3dBtn = tb.querySelector("#rs-btn-exp-complete-3d-zip");
    if (expComplete3dBtn) expComplete3dBtn.onclick = () => exportComplete3dTemplatePackZip();

    const compExportStem = `3D_TEMPLATE_${String(state.activeComp || "COMPONENT").toUpperCase()}`;
    const triggerExpLsp = () => downloadServerFile("/api/rebar-studio/export-lsp", `${compExportStem}.lsp`);
    const expLspBtn = tb.querySelector("#rs-btn-exp-lsp");
    if (expLspBtn) expLspBtn.onclick = triggerExpLsp;
    const leftExpLspBtn = tb.querySelector("#rs-btn-left-exp-lsp");
    if (leftExpLspBtn) leftExpLspBtn.onclick = triggerExpLsp;

    const expSdDxf = tb.querySelector("#rs-btn-exp-sd-dxf");
    if (expSdDxf) expSdDxf.onclick = () => downloadServerFile("/api/rebar-studio/export-sd-dxf", `${compExportStem}_21LAYER.dxf`);
    const expSdPdf = tb.querySelector("#rs-btn-exp-sd-pdf");
    if (expSdPdf) expSdPdf.onclick = () => downloadServerFile("/api/rebar-studio/export-sd-pdf", `${compExportStem}.pdf`, { ...currentPayload(), theme: _effectivePsciSdTheme() });

    const expDxf = tb.querySelector("#rs-btn-exp-dxf");
    if (expDxf) expDxf.onclick = () => downloadServerFile("/api/rebar-studio/export-dxf", `${state.activeComp}_2d_gfc_rebar_and_bbs.dxf`);
    const exp3d = tb.querySelector("#rs-btn-exp-3d-dxf");
    if (exp3d) exp3d.onclick = () => downloadServerFile("/api/rebar-studio/export-3d-dxf", `${state.activeComp}_3d_wireframe_rebar.dxf`);
    const expZip = tb.querySelector("#rs-btn-exp-all-zip");
    if (expZip) expZip.onclick = () => downloadServerFile("/api/rebar-studio/export-all-zip", "Smart_Bridge_All_13_Components_GFC_DXF_and_BBS.zip", { overrides: { [state.activeComp]: currentPayload() } });

    const supAiBtn = tb.querySelector("#rs-btn-super-instr");
    if (supAiBtn) {
      supAiBtn.onclick = () => {
        if (window.DL_SUPER_INSTRUCTION && typeof window.DL_SUPER_INSTRUCTION.openModal === "function") {
          window.DL_SUPER_INSTRUCTION.openModal("template_ai");
        }
      };
    }

    const clrAiBtn = tb.querySelector("#rs-btn-ai-clear");
    if (clrAiBtn) {
      clrAiBtn.onclick = () => {
        if (window.DL_VOICE && window.DL_VOICE.getSnapshot().speakingScope === "template_ai") {
          window.DL_VOICE.stopSpeaking();
        }
        state.aiLog = state.aiLog.slice(0, 1);
        state.aiHistory = [];
        updateAiLogDomOnly();
      };
    }

    const undoBtn = tb.querySelector("#rs-btn-undo");
    if (undoBtn) {
      undoBtn.onclick = () => {
        if (!state.historyStack.length) return notify("Nothing to undo");
        const prevRaw = state.historyStack.pop();
        const prev = typeof prevRaw === "string" ? JSON.parse(prevRaw) : prevRaw;
        Object.assign(state, prev);
        rerenderTabbody();
        notify("Reverted last template change");
      };
    }

    tb.querySelectorAll("[data-rs-chip]").forEach(b => {
      b.onclick = () => sendRebarAiPrompt(b.dataset.rsChip);
    });

    const aiForm = tb.querySelector("#rs-ai-form");
    const aiInp = tb.querySelector("#rs-ai-inp");
    const aiThinkSel = tb.querySelector("#rs-ai-think-sel");
    if (aiThinkSel) {
      aiThinkSel.onchange = () => {
        const v = aiThinkSel.value;
        if (["fast", "standard", "high", "max"].includes(v)) {
          state.thinkingLevel = v;
          try { localStorage.setItem("dl.tpl_ai.thinking_level", v); } catch (_) {}
        }
      };
    }
    if (aiForm) {
      aiForm.onsubmit = e => {
        e.preventDefault();
        if (window.DL_VOICE && window.DL_VOICE.isListening("template_ai")) {
          window.DL_VOICE.stopListening(true);
        }
        if (aiInp && aiInp.value.trim()) sendRebarAiPrompt(aiInp.value);
      };
    }
    if (aiInp) {
      aiInp.onkeydown = e => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          if (window.DL_VOICE && window.DL_VOICE.isListening("template_ai")) {
            window.DL_VOICE.stopListening(true);
          }
          if (aiInp.value.trim()) sendRebarAiPrompt(aiInp.value);
        }
      };
    }

    // Bind Template AI inline buttons (including per-message 🔊 Listen) & composer Speak/Listen controls (v5.10 — K-65)
    bindAiLogInlineButtons(tb.querySelector("#rs-ai-log"));
    const rsMicBtn = tb.querySelector("#rs-ai-mic-btn");
    const rsLangBtn = tb.querySelector("#rs-ai-vlang-btn");
    const rsAutoBtn = tb.querySelector("#rs-ai-auto-listen-btn");
    if (rsMicBtn) {
      rsMicBtn.onclick = () => {
        if (!window.DL_VOICE) return;
        window.DL_VOICE.toggleListening({
          scope: "template_ai",
          getInputEl: () => document.getElementById("rs-ai-inp"),
          onSubmit: spoken => {
            const el = document.getElementById("rs-ai-inp");
            if (el) el.value = "";
            sendRebarAiPrompt(spoken);
          },
        });
      };
    }
    if (rsLangBtn) {
      rsLangBtn.onclick = () => window.DL_VOICE && window.DL_VOICE.toggleLang();
    }
    if (rsAutoBtn) {
      rsAutoBtn.onclick = () => window.DL_VOICE && window.DL_VOICE.toggleAutoListen("template_ai");
    }
    if (window.DL_VOICE && !state._voiceSubscribed) {
      state._voiceSubscribed = true;
      window.DL_VOICE.onStateChange(syncTemplateAiVoiceUi);
    }
    syncTemplateAiVoiceUi();
  }

  function openStudioForBridgeComponent(bridgeCompKey) {
    state.activeView = "split";
    loadBridgeComponentAndTemplate(bridgeCompKey || "deck_slab");
    if (window.DL_BRIDGE && typeof window.DL_BRIDGE.switchTab === "function") {
      window.DL_BRIDGE.switchTab("rebar_tpl");
    }
  }

  // Listen for bridge parameter changes when user edits bridge on Stage-1 tabs, so next open refreshes dimensions
  window.addEventListener("dl:context-changed", () => {
    if (typeof document !== "undefined" && !document.body.classList.contains("dl-fullwidth-studio")) {
      state.initializedFromBridge = false;
    }
  });

  function openSteelDecisionBoard() {
    state.activeView = "decision";
    state.decisionBoardResult = null;
    if (window.DL_BRIDGE && typeof window.DL_BRIDGE.switchTab === "function") {
      window.DL_BRIDGE.switchTab("rebar_tpl");
    }
    setTimeout(() => {
      const btn = document.getElementById("rs-btn-run-decision-board");
      if (btn) btn.click();
    }, 80);
  }

  function getLiveStudioOverrideMap() {
    if (!state.activeComp || !Array.isArray(state.layers) || !state.layers.length) return {};
    const out = {};
    out[state.activeComp] = {
      params: Object.assign({}, state.params || {}),
      cover: state.cover != null ? state.cover : 50,
      layers: state.layers,
    };
    return out;
  }

  function notifyCascadeChange(kind, detail) {
    state.initializedFromBridge = false;
    state.decisionBoardResult = null;
    if (typeof document !== "undefined" && document.getElementById("dl-rebar-studio-root")) {
      try {
        loadBridgeComponentAndTemplate(state.activeBridgeComp || "rcc_girder", state.activeComp);
        rerenderTabbody();
      } catch (_) {}
    } else if (window.DL_TEMPLATE_BUNDLE_MGR && typeof window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible === "function") {
      try { window.DL_TEMPLATE_BUNDLE_MGR.refreshVisible(); } catch (_) {}
    }
  }

  window.DL_REBAR_STUDIO = {
    COMPONENTS,
    getState: () => state,
    getLiveStudioOverrideMap,
    notifyCascadeChange,
    isSuppressingExternalRerender: () => Boolean(state._suppressExternalRerender),
    syncFromActiveBridge: loadBridgeComponentAndTemplate,
    openStudioForBridgeComponent,
    openSteelDecisionBoard,
    jumpToMain3DRebarView,
    saveCurrentManualArrangementAsTemplate,
    computeEngineeringModel,
    rebuild3DCage,
    auditLiveThreeSceneBounds,
    capture3DTemplateMontage: capture3DTemplateMontageAsync,
    sendRebarAiPrompt,
    renderTabHTML,
    bindTabEvents,
  };
})();
