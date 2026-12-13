/* Design Line Smart Bridge v4.0 — Professional CAD / DPR-Grade Vector Diagrams
 * Overrides sketch, sketchLong, sketchBox, pmPlot, foundSVG cleanly with responsive Light/Dark SVGs.
 */
(function () {
  "use strict";

  const PI = Math.PI;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const f0d = v => Math.round(v).toLocaleString("en-IN");
  const f1d = v => Number(v).toFixed(1);
  const f2d = v => Number(v).toFixed(2);
  const escS = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function setHeroViewBox(vb) {
    const el = document.getElementById("sketch");
    if (el) el.setAttribute("viewBox", vb);
  }

  function svgDefs() {
    return `<defs>
      <pattern id="dlEarthHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <line x1="0" y1="0" x2="0" y2="8" stroke="var(--sketch)" stroke-opacity=".24" stroke-width="1.1"/>
      </pattern>
      <pattern id="dlBackfillHatch" width="7" height="7" patternUnits="userSpaceOnUse">
        <circle cx="2" cy="2" r="0.7" fill="var(--sketch)" fill-opacity=".28"/>
        <circle cx="5.5" cy="5.5" r="0.6" fill="var(--sketch)" fill-opacity=".22"/>
      </pattern>
      <pattern id="dlRockHatch" width="9" height="9" patternUnits="userSpaceOnUse">
        <path d="M0 9 L9 0 M-2 2 L2 -2 M7 11 L11 7" stroke="var(--sketch)" stroke-opacity=".28" stroke-width="1"/>
        <path d="M0 0 L9 9" stroke="var(--sketch)" stroke-opacity=".18" stroke-width="0.9"/>
      </pattern>
      <linearGradient id="dlWaterGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#0284c7" stop-opacity="0.34"/>
        <stop offset="100%" stop-color="#0369a1" stop-opacity="0.16"/>
      </linearGradient>
      <linearGradient id="dlConcGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="var(--concrete)" stop-opacity="0.96"/>
        <stop offset="100%" stop-color="var(--concrete)" stop-opacity="0.72"/>
      </linearGradient>
      <linearGradient id="dlSteelGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="var(--steel)" stop-opacity="0.96"/>
        <stop offset="100%" stop-color="var(--steelDark)" stop-opacity="0.80"/>
      </linearGradient>
      <marker id="dlArrEnd" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0,1 L9,5 L0,9 z" fill="var(--ink2)"/>
      </marker>
      <marker id="dlArrStart" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M9,1 L1,5 L9,9 z" fill="var(--ink2)"/>
      </marker>
    </defs>`;
  }

  function dimH(x1, x2, y, label, col) {
    const c = col || "var(--ink2)";
    if (Math.abs(x2 - x1) < 12) return "";
    return `<g stroke="${c}" stroke-width="1" fill="${c}">
      <line x1="${x1.toFixed(1)}" y1="${(y - 4.5).toFixed(1)}" x2="${x1.toFixed(1)}" y2="${(y + 4.5).toFixed(1)}"/>
      <line x1="${x2.toFixed(1)}" y1="${(y - 4.5).toFixed(1)}" x2="${x2.toFixed(1)}" y2="${(y + 4.5).toFixed(1)}"/>
      <line x1="${x1.toFixed(1)}" y1="${y.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y.toFixed(1)}" marker-start="url(#dlArrStart)" marker-end="url(#dlArrEnd)"/>
      <text x="${((x1 + x2) / 2).toFixed(1)}" y="${(y - 3.5).toFixed(1)}" font-size="9.2" font-weight="700" text-anchor="middle" stroke="var(--panel)" stroke-width="2.5" paint-order="stroke">${escS(label)}</text>
    </g>`;
  }

  function dimV(x, y1, y2, label, side, col) {
    const c = col || "var(--ink2)";
    const align = side === "r" ? "start" : "end";
    const dx = side === "r" ? 4.5 : -4.5;
    if (Math.abs(y2 - y1) < 5) return "";
    return `<g stroke="${c}" stroke-width="1" fill="${c}">
      <line x1="${(x - 4).toFixed(1)}" y1="${y1.toFixed(1)}" x2="${(x + 4).toFixed(1)}" y2="${y1.toFixed(1)}"/>
      <line x1="${(x - 4).toFixed(1)}" y1="${y2.toFixed(1)}" x2="${(x + 4).toFixed(1)}" y2="${y2.toFixed(1)}"/>
      <line x1="${x.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x.toFixed(1)}" y2="${y2.toFixed(1)}" marker-start="url(#dlArrStart)" marker-end="url(#dlArrEnd)"/>
      <text x="${(x + dx).toFixed(1)}" y="${((y1 + y2) / 2 + 3).toFixed(1)}" font-size="8.8" font-weight="700" text-anchor="${align}" stroke="var(--panel)" stroke-width="2.8" paint-order="stroke">${escS(label)}</text>
    </g>`;
  }

  // External vertical bracket dim for thin slabs (<16px) so arrowheads NEVER collide!
  function dimExtV(xEdge, y1, y2, label, side, col) {
    const c = col || "var(--ink2)";
    const dir = side === "r" ? 1 : -1;
    const xLine = xEdge + dir * 7;
    if (Math.abs(y2 - y1) >= 16) return dimV(xLine, y1, y2, label, side, c);
    const align = side === "r" ? "start" : "end";
    return `<g stroke="${c}" stroke-width="0.9" fill="${c}">
      <line x1="${xEdge.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${(xLine + dir * 4).toFixed(1)}" y2="${y1.toFixed(1)}"/>
      <line x1="${xEdge.toFixed(1)}" y1="${y2.toFixed(1)}" x2="${(xLine + dir * 4).toFixed(1)}" y2="${y2.toFixed(1)}"/>
      <line x1="${xLine.toFixed(1)}" y1="${(y1 - 8).toFixed(1)}" x2="${xLine.toFixed(1)}" y2="${y1.toFixed(1)}" marker-end="url(#dlArrEnd)"/>
      <line x1="${xLine.toFixed(1)}" y1="${(y2 + 8).toFixed(1)}" x2="${xLine.toFixed(1)}" y2="${y2.toFixed(1)}" marker-end="url(#dlArrEnd)"/>
      <text x="${(xLine + dir * 4).toFixed(1)}" y="${((y1 + y2) / 2 + 3).toFixed(1)}" font-size="8.2" font-weight="700" text-anchor="${align}" stroke="var(--panel)" stroke-width="2.5" paint-order="stroke">${escS(label)}</text>
    </g>`;
  }

  function waterTriangle(x, y, label) {
    return `<g>
      <polygon points="${(x - 5).toFixed(1)},${(y - 7).toFixed(1)} ${(x + 5).toFixed(1)},${(y - 7).toFixed(1)} ${x.toFixed(1)},${y.toFixed(1)}" fill="#0284c7"/>
      <line x1="${(x - 6).toFixed(1)}" y1="${(y + 2).toFixed(1)}" x2="${(x + 6).toFixed(1)}" y2="${(y + 2).toFixed(1)}" stroke="#0284c7" stroke-width="1.2"/>
      <text x="${(x + 8).toFixed(1)}" y="${(y - 3).toFixed(1)}" font-size="8.8" font-weight="800" fill="#0369a1" stroke="var(--panel)" stroke-width="2.6" paint-order="stroke">${escS(label)}</text>
    </g>`;
  }

  // Shared CAD helpers for footing profile (flat / sloped / stepped), PCC between piles, zig-zag break lines & well curb bevel
  function getFootingShapeCfg() {
    const shp = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {};
    const profile = String(shp.footing_profile || "sloped").toLowerCase();
    const edgeRatio = clamp(Number(shp.footing_edge_ratio != null ? shp.footing_edge_ratio : 0.50), 0.25, 0.90);
    return { profile, edgeRatio };
  }

  function drawFootingProfileSVG(leftX, rightX, topY, h, stemL, stemR, styleAttrs) {
    const { profile, edgeRatio } = getFootingShapeCfg();
    const w = Math.max(4, rightX - leftX);
    const botY = topY + h;
    if (profile === "flat" || h < 5 || (stemR - stemL) >= w - 4) {
      return `<rect x="${leftX.toFixed(1)}" y="${topY.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" ${styleAttrs}/>`;
    }
    const he = clamp(h * edgeRatio, 2.5, h - 1.5);
    const yEdgeTop = botY - he;
    const xSL = clamp(stemL - 1.5, leftX + 2, rightX - 4);
    const xSR = clamp(stemR + 1.5, xSL + 2, rightX - 2);
    if (profile === "stepped") {
      const stepL = clamp(xSL - Math.max(2.5, (xSL - leftX) * 0.35), leftX + 2, xSL);
      const stepR = clamp(xSR + Math.max(2.5, (rightX - xSR) * 0.35), xSR, rightX - 2);
      return `<polygon points="${leftX.toFixed(1)},${botY.toFixed(1)} ${rightX.toFixed(1)},${botY.toFixed(1)} ${rightX.toFixed(1)},${yEdgeTop.toFixed(1)} ${stepR.toFixed(1)},${yEdgeTop.toFixed(1)} ${stepR.toFixed(1)},${topY.toFixed(1)} ${stepL.toFixed(1)},${topY.toFixed(1)} ${stepL.toFixed(1)},${yEdgeTop.toFixed(1)} ${leftX.toFixed(1)},${yEdgeTop.toFixed(1)}" ${styleAttrs}/>`;
    }
    return `<polygon points="${leftX.toFixed(1)},${botY.toFixed(1)} ${rightX.toFixed(1)},${botY.toFixed(1)} ${rightX.toFixed(1)},${yEdgeTop.toFixed(1)} ${xSR.toFixed(1)},${topY.toFixed(1)} ${xSL.toFixed(1)},${topY.toFixed(1)} ${leftX.toFixed(1)},${yEdgeTop.toFixed(1)}" ${styleAttrs}/>`;
  }

  function drawPccBetweenPiles(leftX, rightX, yTop, hPcc, pileSpans) {
    // Draw PCC blinding strictly OUTSIDE and BETWEEN pile shafts (never cutting across pile concrete!)
    const sorted = (pileSpans || []).slice().sort((a, b) => a[0] - b[0]);
    let segs = "", curX = leftX;
    for (const [pL, pR] of sorted) {
      if (pL > curX + 0.6) {
        segs += `<rect x="${curX.toFixed(1)}" y="${yTop.toFixed(1)}" width="${(pL - curX).toFixed(1)}" height="${hPcc.toFixed(1)}" fill="var(--line)" stroke="var(--sketch)" stroke-width="0.5"/>`;
      }
      curX = Math.max(curX, pR);
    }
    if (rightX > curX + 0.6) {
      segs += `<rect x="${curX.toFixed(1)}" y="${yTop.toFixed(1)}" width="${(rightX - curX).toFixed(1)}" height="${hPcc.toFixed(1)}" fill="var(--line)" stroke="var(--sketch)" stroke-width="0.5"/>`;
    }
    return segs;
  }

  function drawBreakZigZag(x1, x2, y) {
    const w = x2 - x1;
    if (w < 4) return "";
    const xm = (x1 + x2) / 2, dx = Math.min(3.5, w * 0.14);
    const pts = `${(x1 - 2).toFixed(1)},${y.toFixed(1)} ${(xm - dx).toFixed(1)},${y.toFixed(1)} ${(xm - dx * 0.35).toFixed(1)},${(y - 3.2).toFixed(1)} ${(xm + dx * 0.35).toFixed(1)},${(y + 3.2).toFixed(1)} ${(xm + dx).toFixed(1)},${y.toFixed(1)} ${(x2 + 2).toFixed(1)},${y.toFixed(1)}`;
    return `<polyline points="${pts}" fill="none" stroke="var(--panel)" stroke-width="3.2" stroke-linejoin="round"/><polyline points="${pts}" fill="none" stroke="var(--sketch)" stroke-width="1.15" stroke-linejoin="round"/>`;
  }

  function drawWellShaftSVG(xCenter, yTop, wOuter, wInner, len, truncated) {
    let out = "";
    const xL = xCenter - wOuter / 2, xR = xCenter + wOuter / 2;
    const xIL = xCenter - wInner / 2, xIR = xCenter + wInner / 2;
    const yBot = yTop + len;
    const curbH = truncated ? 0 : clamp(len * 0.16, 4.5, 11);
    const plugH = truncated ? 0 : clamp(len * 0.13, 3.5, 9);
    // Outer steining shell
    out += `<rect x="${xL.toFixed(1)}" y="${yTop.toFixed(1)}" width="${wOuter.toFixed(1)}" height="${len.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.15"/>`;
    // Inner sand-filled dredge hole with 37-degree beveled well curb at bottom
    const yCurbTop = yBot - curbH;
    const yPlugTop = yBot - plugH;
    if (!truncated && len > 12) {
      // Dredge sand fill above bottom plug
      out += `<rect x="${xIL.toFixed(1)}" y="${yTop.toFixed(1)}" width="${wInner.toFixed(1)}" height="${Math.max(2, yPlugTop - yTop).toFixed(1)}" fill="var(--earth)" fill-opacity=".82" stroke="var(--sketch)" stroke-width="0.8" stroke-dasharray="3 2"/>`;
      // Bottom tremie concrete plug (curved/dished top inside inner dredge hole)
      out += `<polygon points="${xIL.toFixed(1)},${yPlugTop.toFixed(1)} ${xCenter.toFixed(1)},${(yPlugTop - 1.5).toFixed(1)} ${xIR.toFixed(1)},${yPlugTop.toFixed(1)} ${xR.toFixed(1)},${yBot.toFixed(1)} ${xL.toFixed(1)},${yBot.toFixed(1)}" fill="var(--concrete)" fill-opacity=".92" stroke="var(--sketch)" stroke-width="0.85"/>`;
      // 37-degree beveled cutting-edge well curb (tapered inward from outer base to inner steining wall)
      out += `<polygon points="${xL.toFixed(1)},${yCurbTop.toFixed(1)} ${xIL.toFixed(1)},${yCurbTop.toFixed(1)} ${xL.toFixed(1)},${yBot.toFixed(1)}" fill="var(--sketch)" fill-opacity=".28" stroke="var(--sketch)" stroke-width="0.9"/>`;
      out += `<polygon points="${xR.toFixed(1)},${yCurbTop.toFixed(1)} ${xIR.toFixed(1)},${yCurbTop.toFixed(1)} ${xR.toFixed(1)},${yBot.toFixed(1)}" fill="var(--sketch)" fill-opacity=".28" stroke="var(--sketch)" stroke-width="0.9"/>`;
    } else {
      out += `<rect x="${xIL.toFixed(1)}" y="${yTop.toFixed(1)}" width="${wInner.toFixed(1)}" height="${Math.max(2, len - 2).toFixed(1)}" fill="var(--earth)" fill-opacity=".82" stroke="var(--sketch)" stroke-width="0.8" stroke-dasharray="3 2"/>`;
      if (truncated) out += drawBreakZigZag(xL, xR, yBot);
    }
    return out;
  }

  const NICE_BRG = { auto: "Auto", elastomeric: "Elastomeric", pot_ptfe: "POT-PTFE", spherical: "Spherical" };
  const NICE_ABUT = { wall: "Cantilever Wall", spill: "Spill-through", counterfort: "Counterfort" };
  const NICE_SPAN_TAG = { slab: "Slab", tbeam: "T-Beam", psci: "PSC-I", box: "PSC Box", splate: "St. Plate", sbox: "St. Box", truss: "Truss" };
  function niceFoundName(key, fObj) {
    const map = { open: "Open footing", raft: "Raft", pile10: "Piles Ø1.0m", pile12: "Piles Ø1.2m", pile15: "Piles Ø1.5m", pile20: "Piles Ø2.0m", well: "Well" };
    if (key && key !== "auto" && map[key]) return map[key];
    if (fObj) {
      const k2 = fObj.kind === "pile" ? ("pile" + Math.round((fObj.Dp || 1.2) * 10)) : fObj.kind;
      const lbl = map[k2] || fObj.kind || "Auto";
      return key === "auto" ? `${lbl} (auto)` : lbl;
    }
    return map[key] || key || "Auto";
  }

  // ---------- Typical Deck Cross-Section Panel (All 12 Bridge Types) ----------
  function drawCrossSectionPanel(r, px0, py0, pw, ph) {
    const { P, S, sk } = r;
    const isVary = !r.long && P.typeMode === "vary" && S && S.type;
    const t = isVary ? S.type : P.type;
    const W = P.W || 8.5, Wc = P.Wc || 7.5;
    const footN = P.foot || 0, footW = footN > 0 ? (P.footWOv || 1.5) : 0;
    const isLongSpan = ["cs", "extra", "susp", "arch"].includes(t);
    const isCompCS = t === "cs" && (P.csDeck === "comp" || (sk && sk.comp));
    const isBoxCulv = t === "boxb" && sk;
    const isThruTruss = t === "truss" && S && S.through;
    const isOverhead = isThruTruss || t === "arch" || t === "cs" || t === "extra" || t === "susp";
    const dsOv2d = (P.midasDsOv != null && Number(P.midasDsOv) > 0.12) ? clamp(Number(P.midasDsOv), 0.18, 0.50) : null;
    const archDd = t === "arch" && sk ? ((dsOv2d || sk.ds || 0.22) + Math.max(1.1, Wc * 0.12)) : null;

    const D = isBoxCulv
      ? (sk.ts + sk.Hc + sk.tb)
      : t === "arch"
        ? archDd
        : isLongSpan
          ? ((sk && sk.Dd) || 2.2)
          : ((S && (S.Dsup || S.D)) || P.Dman || 1.6);
    const ds = isBoxCulv
      ? sk.ts
      : t === "slab"
        ? D
        : dsOv2d != null
          ? dsOv2d
          : t === "box"
            ? ((S && S.ds) || 0.30)
            : isLongSpan
              ? ((sk && sk.ds) || 0.25)
              : ((S && S.ds) || (t === "splate" || t === "sbox" ? 0.25 : 0.22));
    const wcThk = (P.midasWcMm || 65) / 1000;
    const isSteel = STEEL_TYPES.includes(t) || t === "truss" || t === "susp" || t === "arch" || isCompCS;

    // Read live Component Shapes so Stage-1 2D Cross-Section matches 3D Viewer 1:1 (camber, pier type, cutwater, cap profile!)
    const shpLive = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {};
    const camType = String(shpLive.deck_camber_type || "two_way").toLowerCase();
    const camPct = Math.max(0, Math.min(6, Number(shpLive.deck_camber_pct != null ? shpLive.deck_camber_pct : 2.5)));
    const hasPierSil = !isBoxCulv && (r.nS || 1) >= 2 && Boolean(r.pier);

    const infoY = py0 + ph - 72;
    const yDeck = isOverhead ? (py0 + 116) : (py0 + 90);
    const pierBandH = hasPierSil ? 58 : 0;
    const maxStructH = Math.max(34, infoY - 34 - pierBandH - yDeck);
    const sc = Math.min(22, (pw - 128) / Math.max(4.5, W), maxStructH / Math.max(1.1, D + (isBoxCulv ? (sk.hf || 0.3) : 0.1)));
    const cx = px0 + pw / 2;
    const Xcs = m => cx + m * sc;
    const xL = Xcs(-W / 2), xR = Xcs(W / 2);
    const deckH = Math.max(4.5, ds * sc), totH = Math.max(14, D * sc);

    let o = `<rect x="${px0}" y="${py0}" width="${pw}" height="${ph}" rx="6" fill="var(--paper)" fill-opacity=".46" stroke="var(--line)"/>`;
    o += `<text x="${px0 + 10}" y="${py0 + 16}" font-size="10" font-weight="800" fill="var(--ink)">${isVary ? "GOVERNING SPAN CROSS-SECTION" : "TYPICAL DECK CROSS-SECTION"}</text>`;
    o += `<text x="${px0 + 10}" y="${py0 + 28}" font-size="8.2" fill="var(--ink2)">${escS((TYPES[t]?.label || t).toUpperCase())}${isCompCS ? " (COMP. STEEL)" : ""} · W=${f2d(W)}m · CW=${f2d(Wc)}m</text>`;

    // Skew Mini Plan Badge inside top-right if skew > 0
    if ((P.skewDeg || 0) > 0) {
      const skX = px0 + pw - 82, skY = py0 + 5;
      const rad = (Math.min(45, P.skewDeg) * PI) / 180, sh = Math.tan(rad) * 10;
      o += `<rect x="${skX}" y="${skY}" width="76" height="28" rx="4" fill="var(--panel)" stroke="var(--amber)" stroke-width="1"/>`;
      o += `<polygon points="${skX + 9},${skY + 22} ${skX + 9 + sh},${skY + 9} ${skX + 66},${skY + 9} ${skX + 66 - sh},${skY + 22}" fill="var(--steel)" fill-opacity=".45" stroke="var(--amber)" stroke-width="1.1"/>`;
      o += `<text x="${skX + 38}" y="${skY + 18.5}" font-size="7.6" font-weight="700" text-anchor="middle" fill="var(--amber)">Skew ${f0d(P.skewDeg)}°</text>`;
    }

    // Exact Width Composition: Outer Footpath -> Crash Barrier (0.50 m) -> Carriageway (Wc) -> Crash Barrier (0.50 m) -> Outer Footpath
    const cbW = 0.50;
    const cwL_m = -W / 2 + (footN >= 1 ? footW : 0) + cbW;
    const cwR_m = cwL_m + Wc;
    const xCWL = Xcs(cwL_m), xCWR = Xcs(cwR_m);
    const cbPx = Math.max(4.5, cbW * sc), cbH = clamp(1.05 * sc, 9, isOverhead ? 17 : 22);
    const wcPx = clamp(wcThk * sc, 2, 4.5);
    const crownPx = clamp(0.025 * (Wc / 2) * sc, 1, 3.2);
    const yDeckBase = isBoxCulv ? (yDeck + Math.min(18, (sk.hf || 0) * sc)) : yDeck;

    // Footpaths + Pedestrian Railings
    if (footN >= 1 && footW > 0) {
      const fpL1 = xL, fpL2 = xCWL - cbPx, fh = clamp(0.22 * sc, 3, 6);
      o += `<rect x="${fpL1.toFixed(1)}" y="${(yDeck - fh).toFixed(1)}" width="${Math.max(3, fpL2 - fpL1).toFixed(1)}" height="${fh.toFixed(1)}" fill="var(--earth)" stroke="var(--sketch)" stroke-width="0.9"/>`;
      o += `<line x1="${(fpL1 + 1.5).toFixed(1)}" y1="${(yDeck - fh).toFixed(1)}" x2="${(fpL1 + 1.5).toFixed(1)}" y2="${(yDeck - fh - 10).toFixed(1)}" stroke="var(--sketch)" stroke-width="1.2"/>`;
      o += `<line x1="${(fpL1 + 1.5).toFixed(1)}" y1="${(yDeck - fh - 5).toFixed(1)}" x2="${(fpL1 + 5.5).toFixed(1)}" y2="${(yDeck - fh - 5).toFixed(1)}" stroke="var(--sketch)" stroke-width="0.9"/>`;
    }
    if (footN >= 2 && footW > 0) {
      const fpR1 = xCWR + cbPx, fpR2 = xR, fh = clamp(0.22 * sc, 3, 6);
      o += `<rect x="${fpR1.toFixed(1)}" y="${(yDeck - fh).toFixed(1)}" width="${Math.max(3, fpR2 - fpR1).toFixed(1)}" height="${fh.toFixed(1)}" fill="var(--earth)" stroke="var(--sketch)" stroke-width="0.9"/>`;
      o += `<line x1="${(fpR2 - 1.5).toFixed(1)}" y1="${(yDeck - fh).toFixed(1)}" x2="${(fpR2 - 1.5).toFixed(1)}" y2="${(yDeck - fh - 10).toFixed(1)}" stroke="var(--sketch)" stroke-width="1.2"/>`;
      o += `<line x1="${(fpR2 - 5.5).toFixed(1)}" y1="${(yDeck - fh - 5).toFixed(1)}" x2="${(fpR2 - 1.5).toFixed(1)}" y2="${(yDeck - fh - 5).toFixed(1)}" stroke="var(--sketch)" stroke-width="0.9"/>`;
    }

    // IRC Jersey Crash Barriers (Left & Right)
    const drawCB = (xInner, dir) => {
      const xOuter = xInner + dir * cbPx;
      const p1 = `${xOuter.toFixed(1)},${yDeck}`, p2 = `${xOuter.toFixed(1)},${(yDeck - cbH).toFixed(1)}`;
      const p3 = `${(xOuter - dir * cbPx * 0.45).toFixed(1)},${(yDeck - cbH).toFixed(1)}`;
      const p4 = `${(xInner + dir * cbPx * 0.22).toFixed(1)},${(yDeck - cbH * 0.28).toFixed(1)}`;
      const p5 = `${xInner.toFixed(1)},${yDeck}`;
      o += `<polygon points="${p1} ${p2} ${p3} ${p4} ${p5}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
    };
    const showBarriers = !isBoxCulv || (sk.hf || 0) < 0.5;
    if (showBarriers) {
      drawCB(xCWL, -1);
      drawCB(xCWR, 1);
    }

    // 2-Way Crown OR 1-Way Twin-Bridge Sloped Asphalt Wearing Coat (1:1 synced with 3D Viewer & Standard GAD!)
    const xRoadMid = (xCWL + xCWR) / 2;
    const camDropPx = clamp((camPct / 100) * (Wc / 2) * sc * 1.4, 1.2, 4.2);
    if (showBarriers) {
      if (camType === "one_way_left") {
        // HIGH on Right (+W/2), slopes continuously DOWN toward Left (-W/2)
        o += `<polygon points="${xCWL.toFixed(1)},${yDeck} ${xCWR.toFixed(1)},${(yDeck - camDropPx).toFixed(1)} ${xCWR.toFixed(1)},${(yDeck - wcPx - camDropPx).toFixed(1)} ${xCWL.toFixed(1)},${(yDeck - wcPx).toFixed(1)}" fill="#475569" stroke="var(--sketch)" stroke-width="0.7"/>`;
      } else if (camType === "one_way_right") {
        // HIGH on Left (-W/2), slopes continuously DOWN toward Right (+W/2)
        o += `<polygon points="${xCWL.toFixed(1)},${(yDeck - camDropPx).toFixed(1)} ${xCWR.toFixed(1)},${yDeck} ${xCWR.toFixed(1)},${(yDeck - wcPx).toFixed(1)} ${xCWL.toFixed(1)},${(yDeck - wcPx - camDropPx).toFixed(1)}" fill="#475569" stroke="var(--sketch)" stroke-width="0.7"/>`;
      } else {
        o += `<polygon points="${xCWL.toFixed(1)},${yDeck} ${xRoadMid.toFixed(1)},${(yDeck - crownPx).toFixed(1)} ${xCWR.toFixed(1)},${yDeck} ${xCWR.toFixed(1)},${(yDeck - wcPx).toFixed(1)} ${xRoadMid.toFixed(1)},${(yDeck - wcPx - crownPx).toFixed(1)} ${xCWL.toFixed(1)},${(yDeck - wcPx).toFixed(1)}" fill="#475569" stroke="var(--sketch)" stroke-width="0.7"/>`;
      }
    } else {
      o += `<line x1="${xL.toFixed(1)}" y1="${yDeck}" x2="${xR.toFixed(1)}" y2="${yDeck}" stroke="var(--sketch)" stroke-width="1.8"/>`;
    }
    if (isBoxCulv && sk.hf > 0.05) {
      o += `<rect x="${xL.toFixed(1)}" y="${yDeck}" width="${(W * sc).toFixed(1)}" height="${(yDeckBase - yDeck).toFixed(1)}" fill="var(--earth)" fill-opacity=".8" stroke="var(--sketch)" stroke-width="0.8"/>`;
      o += `<rect x="${xL.toFixed(1)}" y="${yDeck}" width="${(W * sc).toFixed(1)}" height="${(yDeckBase - yDeck).toFixed(1)}" fill="url(#dlEarthHatch)"/>`;
    }

    // Main Structural Members per Bridge Type
    const yBot = isBoxCulv ? (yDeckBase + Math.max(18, (sk.ts + sk.Hc + sk.tb) * sc)) : (yDeck + totH);
    const gFill = isSteel ? `fill="url(#dlSteelGrad)"` : `fill="url(#dlConcGrad)"`;
    let specL1 = "", specL2 = "", bottomAnnot = "";

    if (isBoxCulv) {
      const boxH = yBot - yDeckBase, tsPx = Math.max(3, sk.ts * sc), tbPx = Math.max(3, sk.tb * sc);
      o += `<rect x="${xL.toFixed(1)}" y="${yDeckBase.toFixed(1)}" width="${(W * sc).toFixed(1)}" height="${boxH.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"/>`;
      const inPad = Math.max(8, 0.35 * sc);
      const ix1 = xL + inPad, ix2 = xR - inPad, iy1 = yDeckBase + tsPx, iy2 = yBot - tbPx;
      const spl = clamp(0.15 * sc, 2.5, 5);
      // Box opening with 45-degree internal corner splay haunches!
      if (iy2 > iy1 + 6) {
        o += `<polygon points="${(ix1 + spl).toFixed(1)},${iy1.toFixed(1)} ${(ix2 - spl).toFixed(1)},${iy1.toFixed(1)} ${ix2.toFixed(1)},${(iy1 + spl).toFixed(1)} ${ix2.toFixed(1)},${(iy2 - spl).toFixed(1)} ${(ix2 - spl).toFixed(1)},${iy2.toFixed(1)} ${(ix1 + spl).toFixed(1)},${iy2.toFixed(1)} ${ix1.toFixed(1)},${(iy2 - spl).toFixed(1)} ${ix1.toFixed(1)},${(iy1 + spl).toFixed(1)}" fill="var(--panel)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        if (sk.river) {
          const wh = Math.max(4, (iy2 - iy1) * 0.45);
          o += `<rect x="${(ix1 + 1).toFixed(1)}" y="${(iy2 - wh).toFixed(1)}" width="${Math.max(6, ix2 - ix1 - 2).toFixed(1)}" height="${(wh - 1).toFixed(1)}" fill="url(#dlWaterGrad)"/>`;
        }
      }
      bottomAnnot = `Box ${sk.n}×(${f2d(sk.Bc)}×${f2d(sk.Hc)}m) · Fill ${f2d(sk.hf)}m`;
      specL1 = `${sk.n} Cell RCC Box · Clear ${f2d(sk.Bc)} × ${f2d(sk.Hc)} m · Fill ${f2d(sk.hf)} m`;
      specL2 = `Top ${f0d(sk.ts * 1000)} · Wall ${f0d(sk.tw * 1000)} · Bot ${f0d(sk.tb * 1000)} mm · WC ${f0d(wcThk * 1000)} mm`;
    } else if (t === "slab") {
      o += `<rect x="${xL.toFixed(1)}" y="${yDeck}" width="${(W * sc).toFixed(1)}" height="${totH.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.3"/>`;
      o += `<line x1="${(xL + 4).toFixed(1)}" y1="${(yDeck + 3.5).toFixed(1)}" x2="${(xR - 4).toFixed(1)}" y2="${(yDeck + 3.5).toFixed(1)}" stroke="var(--amber)" stroke-width="1" stroke-dasharray="4 2"/>`;
      o += `<line x1="${(xL + 4).toFixed(1)}" y1="${(yBot - 3.5).toFixed(1)}" x2="${(xR - 4).toFixed(1)}" y2="${(yBot - 3.5).toFixed(1)}" stroke="var(--red)" stroke-width="1.2" stroke-dasharray="4 2"/>`;
      bottomAnnot = `Solid Slab ${f2d(W)} × ${f2d(D)} m`;
      specL1 = `Solid RCC Slab · Overall ${f2d(W)} m × Depth ${f2d(D)} m`;
      specL2 = `Main Steel: ${S && S.bars ? S.bars : "Fe500D"} · WC ${f0d(wcThk * 1000)} mm · Camber 2.5%`;
    } else if (t === "box" || ((t === "cs" || t === "extra") && !isCompCS)) {
      // Multi-cell trapezoidal PSC Box Girder (or Cable-Stayed / Extradosed Concrete Box Deck)
      const cells = (S && S.cells) || (sk && sk.cells) || Math.max(1, Math.round((W - 4.4) / 7));
      const webs = (S && S.webs) || (sk && sk.webs) || (cells + 1);
      const tw_m = (S && S.tw) || (t === "extra" ? 0.55 : 0.40);
      const tTop_m = ds, tb_m = D > 3 ? 0.30 : 0.25;
      const Wb_m = (S && S.Wb) || Math.max(3, W - 2 * Math.min(2.4, 0.3 * W));
      const cant_m = (W - Wb_m) / 2;
      const bX1 = Xcs(-Wb_m / 2), bX2 = Xcs(Wb_m / 2);
      const wX1 = Xcs(-Wb_m / 2 - Math.min(cant_m * 0.45, 0.9)), wX2 = Xcs(Wb_m / 2 + Math.min(cant_m * 0.45, 0.9));
      const tTopPx = Math.max(4, tTop_m * sc), tbPx = Math.max(4, tb_m * sc);
      o += `<polygon points="${xL.toFixed(1)},${yDeck} ${xR.toFixed(1)},${yDeck} ${xR.toFixed(1)},${(yDeck + Math.max(3, tTopPx * 0.7)).toFixed(1)} ${wX2.toFixed(1)},${(yDeck + tTopPx).toFixed(1)} ${bX2.toFixed(1)},${yBot.toFixed(1)} ${bX1.toFixed(1)},${yBot.toFixed(1)} ${wX1.toFixed(1)},${(yDeck + tTopPx).toFixed(1)} ${xL.toFixed(1)},${(yDeck + Math.max(3, tTopPx * 0.7)).toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"/>`;
      const twPx = Math.max(2.5, tw_m * sc);
      const innerTop = yDeck + tTopPx, innerBot = yBot - tbPx;
      const cellSpanPx = Math.max(8, (bX2 - bX1 - (cells + 1) * twPx) / cells);
      const slopeTopOff = (wX2 - bX2) * 0.65;
      for (let c = 0; c < cells; c++) {
        const cx1 = bX1 + twPx + c * (cellSpanPx + twPx);
        const cx2 = cx1 + cellSpanPx;
        const t1 = c === 0 ? cx1 - slopeTopOff * 0.45 : cx1;
        const t2 = c === cells - 1 ? cx2 + slopeTopOff * 0.45 : cx2;
        if (innerBot > innerTop + 3) {
          o += `<polygon points="${t1.toFixed(1)},${innerTop.toFixed(1)} ${t2.toFixed(1)},${innerTop.toFixed(1)} ${cx2.toFixed(1)},${innerBot.toFixed(1)} ${cx1.toFixed(1)},${innerBot.toFixed(1)}" fill="var(--panel)" stroke="var(--sketch)" stroke-width="1"/>`;
        }
      }
      // Cable-stayed / Extradosed outer cable anchor planes rising above edge blisters (clear above dim labels!)
      if (t === "cs" || t === "extra") {
        const yCabTop = py0 + 42;
        o += `<line x1="${(xL + 4).toFixed(1)}" y1="${yDeck}" x2="${(xL + 4).toFixed(1)}" y2="${yCabTop}" stroke="var(--steelDark)" stroke-width="1.8" stroke-dasharray="4 2"/>`;
        o += `<line x1="${(xR - 4).toFixed(1)}" y1="${yDeck}" x2="${(xR - 4).toFixed(1)}" y2="${yCabTop}" stroke="var(--steelDark)" stroke-width="1.8" stroke-dasharray="4 2"/>`;
        o += `<text x="${(xL + 8).toFixed(1)}" y="${yCabTop + 8}" font-size="7.2" font-weight="700" fill="var(--steelDark)">Stay Plane</text>`;
      }
      bottomAnnot = `Soffit Wb=${f2d(Wb_m)}m · Cant=${f2d(cant_m)}m`;
      const boxLbl = t === "cs" ? "Cable-Stayed PSC Box" : t === "extra" ? "Extradosed Box" : "PSC Box";
      specL1 = `${cells} Cell ${boxLbl} · Webs ${webs}×${f0d(tw_m * 1000)}mm · Soffit ${f2d(Wb_m)}m`;
      specL2 = `Deck ${f0d(tTop_m * 1000)}mm · Bot ${f0d(tb_m * 1000)}mm · Cant ${f2d(cant_m)}m · WC ${f0d(wcThk * 1000)}mm`;
    } else if (isCompCS) {
      // Composite Steel Cable-Stayed Deck: RCC deck slab + twin steel edge plate girders + steel cross-beams + stay planes!
      const egOff = Math.max(0.55, W * 0.08);
      const xg1 = Xcs(-W / 2 + egOff), xg2 = Xcs(W / 2 - egOff);
      const flW = Math.max(9, 0.65 * sc), wbW = Math.max(3, 0.16 * sc), flH = Math.max(2.5, totH * 0.12);
      const yG = yDeck + deckH, ghC = Math.max(10, yBot - yG);
      o += `<rect x="${xL.toFixed(1)}" y="${yDeck}" width="${(W * sc).toFixed(1)}" height="${deckH.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"/>`;
      // Steel cross-girder connecting the two edge girders
      const xbH = Math.max(5, ghC * 0.58);
      o += `<rect x="${xg1.toFixed(1)}" y="${(yG + 1.5).toFixed(1)}" width="${Math.max(8, xg2 - xg1).toFixed(1)}" height="${xbH.toFixed(1)}" fill="url(#dlSteelGrad)" fill-opacity=".62" stroke="var(--sketch)" stroke-width="0.9"/>`;
      [xg1, xg2].forEach(gx => {
        o += `<rect x="${(gx - flW / 2).toFixed(1)}" y="${yG.toFixed(1)}" width="${flW.toFixed(1)}" height="${flH.toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="0.9"/>`;
        o += `<rect x="${(gx - wbW / 2).toFixed(1)}" y="${(yG + flH).toFixed(1)}" width="${wbW.toFixed(1)}" height="${Math.max(4, ghC - 2 * flH).toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="0.9"/>`;
        o += `<rect x="${(gx - flW / 2).toFixed(1)}" y="${(yBot - flH).toFixed(1)}" width="${flW.toFixed(1)}" height="${flH.toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="0.9"/>`;
      });
      const yCabTop = py0 + 42;
      o += `<line x1="${xg1.toFixed(1)}" y1="${yDeck}" x2="${xg1.toFixed(1)}" y2="${yCabTop}" stroke="var(--steelDark)" stroke-width="1.8" stroke-dasharray="4 2"/>`;
      o += `<line x1="${xg2.toFixed(1)}" y1="${yDeck}" x2="${xg2.toFixed(1)}" y2="${yCabTop}" stroke="var(--steelDark)" stroke-width="1.8" stroke-dasharray="4 2"/>`;
      o += `<text x="${(xg1 + 5).toFixed(1)}" y="${yCabTop + 8}" font-size="7.2" font-weight="700" fill="var(--steelDark)">Stay Plane</text>`;
      bottomAnnot = `Steel Edge Girders c/c ${f2d(W - 2 * egOff)}m · RCC Slab`;
      specL1 = `Composite Cable-Stayed · 2 Steel Edge Girders + Cross-Beams`;
      specL2 = `Deck Slab ${f0d(ds * 1000)}mm · Depth ${f2d(D)}m · Shear Studs · WC ${f0d(wcThk * 1000)}mm`;
    } else if (t === "susp") {
      // Streamlined Closed Aerodynamic Steel Orthotropic Box Deck (Suspension / Composite Cable-Stayed)
      const fW = Math.min(W * sc * 0.20, 22), midY = yDeck + totH * 0.42;
      const wX1 = xL + fW, wX2 = xR - fW;
      o += `<polygon points="${xL.toFixed(1)},${yDeck} ${xR.toFixed(1)},${yDeck} ${xR.toFixed(1)},${(yDeck + 3).toFixed(1)} ${wX2.toFixed(1)},${yBot.toFixed(1)} ${wX1.toFixed(1)},${yBot.toFixed(1)} ${xL.toFixed(1)},${(yDeck + 3).toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1.2"/>`;
      // Internal orthotropic box diaphragm & U-ribs silhouette
      o += `<line x1="${(xL + 8).toFixed(1)}" y1="${(yDeck + 5).toFixed(1)}" x2="${(xR - 8).toFixed(1)}" y2="${(yDeck + 5).toFixed(1)}" stroke="var(--panel)" stroke-opacity=".6" stroke-width="1" stroke-dasharray="4 3"/>`;
      o += `<line x1="${(wX1 + 6).toFixed(1)}" y1="${midY.toFixed(1)}" x2="${(wX2 - 6).toFixed(1)}" y2="${midY.toFixed(1)}" stroke="var(--sketch)" stroke-opacity=".45" stroke-width="1"/>`;
      const yCabTop = py0 + 42;
      o += `<line x1="${(xL + 4).toFixed(1)}" y1="${yDeck}" x2="${(xL + 4).toFixed(1)}" y2="${yCabTop}" stroke="var(--steelDark)" stroke-width="2"/>`;
      o += `<line x1="${(xR - 4).toFixed(1)}" y1="${yDeck}" x2="${(xR - 4).toFixed(1)}" y2="${yCabTop}" stroke="var(--steelDark)" stroke-width="2"/>`;
      o += `<circle cx="${(xL + 4).toFixed(1)}" cy="${yCabTop}" r="3.2" fill="var(--steelDark)"/>`;
      o += `<circle cx="${(xR - 4).toFixed(1)}" cy="${yCabTop}" r="3.2" fill="var(--steelDark)"/>`;
      bottomAnnot = `Aero Box Width ${f2d(W)}m · Cables @ ${f2d(W - 0.8)}m`;
      specL1 = `${t === "susp" ? "Suspension" : "Composite Stay"} · Aerodynamic Steel Box · ${f2d(W)}m`;
      specL2 = `Depth ${f2d(D)}m · Orthotropic Plate + Wind Fairing · WC ${f0d(wcThk * 1000)}mm`;
    } else if (t === "truss" || t === "arch") {
      // Steel Truss (Through or Deck) OR Steel Tied Arch Cross-Section with clear overhead portal clearance
      o += `<rect x="${xL.toFixed(1)}" y="${yDeck}" width="${(W * sc).toFixed(1)}" height="${deckH.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"/>`;
      const bt_m = (S && S.bt) || (sk && sk.bt) || Math.max(4.5, W - 1.4);
      const xt1 = Xcs(-bt_m / 2), xt2 = Xcs(bt_m / 2);
      if (isThruTruss || t === "arch") {
        const yPortal = py0 + 42;
        const xgH = Math.max(7, (t === "arch" ? D : 1.1) * sc);
        const yBotB = yDeck + deckH + xgH;
        // Bottom cross-girder under concrete deck
        o += `<rect x="${xt1.toFixed(1)}" y="${(yDeck + deckH).toFixed(1)}" width="${(xt2 - xt1).toFixed(1)}" height="${xgH.toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        // Twin outer vertical hangers / truss chords rising cleanly to overhead portal at yPortal
        o += `<rect x="${(xt1 - 3).toFixed(1)}" y="${yPortal}" width="6" height="${(yBotB - yPortal).toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        o += `<rect x="${(xt2 - 3).toFixed(1)}" y="${yPortal}" width="6" height="${(yBotB - yPortal).toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        // Portal / arch crown strut strictly at yPortal (well above dimH!)
        o += `<rect x="${(xt1 - 3).toFixed(1)}" y="${yPortal}" width="${(xt2 - xt1 + 6).toFixed(1)}" height="5.5" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
        bottomAnnot = `${t === "arch" ? "Arch Rib" : "Truss"} Planes c/c = ${f2d(bt_m)} m`;
        if (t === "arch" && sk) {
          const ribB = sk.best ? f0d(sk.best.b * 1000) : "1400", ribT = sk.best ? f0d(sk.best.t * 1000) : "30";
          specL1 = `Tied Arch · Box Ribs ${ribB}×${ribT}mm · Planes c/c ${f2d(bt_m)}m`;
          specL2 = `Deck ${f0d(ds * 1000)}mm · Cross-Girder D=${f2d(D)}m · Rise ${f1d(sk.f)}m · WC ${f0d(wcThk * 1000)}mm`;
        } else {
          specL1 = `Through Steel Truss · Planes c/c ${f2d(bt_m)} m · Depth ${f2d(S ? (S.trussH || S.D) : D)} m`;
          specL2 = `Deck ${f0d(ds * 1000)} mm · WC ${f0d(wcThk * 1000)} mm · Floor Cross-Girders + Portal`;
        }
      } else {
        // Deck Truss: truss chords sit BELOW deck slab
        o += `<rect x="${(xt1 - 3).toFixed(1)}" y="${(yDeck + deckH).toFixed(1)}" width="6" height="${Math.max(8, totH - deckH).toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        o += `<rect x="${(xt2 - 3).toFixed(1)}" y="${(yDeck + deckH).toFixed(1)}" width="6" height="${Math.max(8, totH - deckH).toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        o += `<line x1="${xt1.toFixed(1)}" y1="${(yBot - 2).toFixed(1)}" x2="${xt2.toFixed(1)}" y2="${(yBot - 2).toFixed(1)}" stroke="var(--steelDark)" stroke-width="2.5"/>`;
        o += `<line x1="${xt1.toFixed(1)}" y1="${(yDeck + deckH).toFixed(1)}" x2="${xt2.toFixed(1)}" y2="${(yBot - 2).toFixed(1)}" stroke="var(--steelDark)" stroke-width="1" stroke-dasharray="3 2"/>`;
        o += `<line x1="${xt2.toFixed(1)}" y1="${(yDeck + deckH).toFixed(1)}" x2="${xt1.toFixed(1)}" y2="${(yBot - 2).toFixed(1)}" stroke="var(--steelDark)" stroke-width="1" stroke-dasharray="3 2"/>`;
        bottomAnnot = `Deck Truss Planes c/c = ${f2d(bt_m)} m`;
        specL1 = `Deck Steel Truss · Planes c/c ${f2d(bt_m)} m · Truss Depth ${f2d(D)} m`;
        specL2 = `Deck ${f0d(ds * 1000)} mm · WC ${f0d(wcThk * 1000)} mm · Cross-Girders + Sway Bracing`;
      }
    } else {
      // Exact Multi-Girder Geometry (tbeam, psci, splate, sbox)
      const nG = Math.max(1, (P.midasNgOv >= 1 ? Math.round(+P.midasNgOv) : 0) || (S && S.nG) || (t === "psci" ? 4 : t === "sbox" ? 2 : 3));
      const sp_m = nG > 1
        ? ((S && S.nG === nG && S.sp) ? S.sp : (t === "sbox" ? W / nG : (W - (t === "tbeam" || t === "psci" ? 1.9 : 2.0)) / (nG - 1)))
        : 0;
      const ovh_m = (W - (nG - 1) * sp_m) / 2;
      const gm = idx => -W / 2 + ovh_m + idx * sp_m;
      const sec = S && S.sec;
      const hnPx = t === "splate" || t === "sbox" ? Math.max(1.5, 0.06 * sc) : 0;
      const gh = Math.max(8, totH - deckH - hnPx);

      o += `<rect x="${xL.toFixed(1)}" y="${yDeck}" width="${(W * sc).toFixed(1)}" height="${deckH.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"/>`;

      const gxArr = [];
      for (let g = 0; g < nG; g++) {
        const gx = Xcs(gm(g));
        gxArr.push(gx);
        if (t === "tbeam") {
          const bw_m = (S && S.bw) || 0.35;
          const bwPx = Math.max(4, bw_m * sc);
          o += `<polygon points="${(gx - bwPx / 2 - 3).toFixed(1)},${(yDeck + deckH).toFixed(1)} ${(gx + bwPx / 2 + 3).toFixed(1)},${(yDeck + deckH).toFixed(1)} ${(gx + bwPx / 2).toFixed(1)},${(yDeck + deckH + 3.5).toFixed(1)} ${(gx + bwPx / 2).toFixed(1)},${yBot.toFixed(1)} ${(gx - bwPx / 2).toFixed(1)},${yBot.toFixed(1)} ${(gx - bwPx / 2).toFixed(1)},${(yDeck + deckH + 3.5).toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
          o += `<circle cx="${(gx - bwPx * 0.22).toFixed(1)}" cy="${(yBot - 2.5).toFixed(1)}" r="1.2" fill="var(--red)"/>`;
          o += `<circle cx="${(gx + bwPx * 0.22).toFixed(1)}" cy="${(yBot - 2.5).toFixed(1)}" r="1.2" fill="var(--red)"/>`;
        } else if (t === "psci") {
          const bftPx = Math.max(7.5, 0.80 * sc), bwPx = Math.max(3.2, 0.30 * sc), bfbPx = Math.max(6.5, 0.70 * sc);
          const fhTop = Math.max(2.5, gh * 0.14), hnc = Math.max(2, gh * 0.08), fhBot = Math.max(3, gh * 0.18);
          const yG = yDeck + deckH;
          o += `<polygon points="${(gx - bftPx / 2).toFixed(1)},${yG.toFixed(1)} ${(gx + bftPx / 2).toFixed(1)},${yG.toFixed(1)} ${(gx + bftPx / 2).toFixed(1)},${(yG + fhTop).toFixed(1)} ${(gx + bwPx / 2).toFixed(1)},${(yG + fhTop + hnc).toFixed(1)} ${(gx + bwPx / 2).toFixed(1)},${(yBot - fhBot - hnc).toFixed(1)} ${(gx + bfbPx / 2).toFixed(1)},${(yBot - fhBot).toFixed(1)} ${(gx + bfbPx / 2).toFixed(1)},${yBot.toFixed(1)} ${(gx - bfbPx / 2).toFixed(1)},${yBot.toFixed(1)} ${(gx - bfbPx / 2).toFixed(1)},${(yBot - fhBot).toFixed(1)} ${(gx - bwPx / 2).toFixed(1)},${(yBot - fhBot - hnc).toFixed(1)} ${(gx - bwPx / 2).toFixed(1)},${(yG + fhTop + hnc).toFixed(1)} ${(gx - bftPx / 2).toFixed(1)},${(yG + fhTop).toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
          o += `<circle cx="${gx.toFixed(1)}" cy="${(yBot - fhBot * 0.5).toFixed(1)}" r="1.3" fill="var(--amber)"/>`;
        } else if (t === "sbox") {
          const bfbPx = Math.max(14, ((sec && sec.bfb) || 2.8) * sc);
          const bftPx = Math.max(4, ((sec && sec.bft) || 0.5) * sc);
          const tftPx = Math.max(2, ((sec && sec.tft) || 0.024) * sc * 1.4);
          const tfbPx = Math.max(2, ((sec && sec.tfb) || 0.025) * sc * 1.4);
          const twPx = Math.max(2, ((sec && sec.tw) || 0.016) * sc * 3.5);
          const yG = yDeck + deckH + hnPx;
          o += `<rect x="${(gx - bfbPx / 2 - bftPx * 0.5).toFixed(1)}" y="${(yDeck + deckH).toFixed(1)}" width="${bftPx.toFixed(1)}" height="${hnPx.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.6"/>`;
          o += `<rect x="${(gx + bfbPx / 2 - bftPx * 0.5).toFixed(1)}" y="${(yDeck + deckH).toFixed(1)}" width="${bftPx.toFixed(1)}" height="${hnPx.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.6"/>`;
          o += `<rect x="${(gx - bfbPx / 2 - bftPx * 0.5).toFixed(1)}" y="${yG.toFixed(1)}" width="${bftPx.toFixed(1)}" height="${tftPx.toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.8"/>`;
          o += `<rect x="${(gx + bfbPx / 2 - bftPx * 0.5).toFixed(1)}" y="${yG.toFixed(1)}" width="${bftPx.toFixed(1)}" height="${tftPx.toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.8"/>`;
          o += `<rect x="${(gx - bfbPx / 2).toFixed(1)}" y="${(yG + tftPx).toFixed(1)}" width="${twPx.toFixed(1)}" height="${Math.max(3, gh - tftPx - tfbPx).toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.8"/>`;
          o += `<rect x="${(gx + bfbPx / 2 - twPx).toFixed(1)}" y="${(yG + tftPx).toFixed(1)}" width="${twPx.toFixed(1)}" height="${Math.max(3, gh - tftPx - tfbPx).toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.8"/>`;
          o += `<rect x="${(gx - bfbPx / 2).toFixed(1)}" y="${(yBot - tfbPx).toFixed(1)}" width="${bfbPx.toFixed(1)}" height="${tfbPx.toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.9"/>`;
          o += `<line x1="${(gx - bfbPx / 2 + twPx).toFixed(1)}" y1="${(yG + tftPx).toFixed(1)}" x2="${gx.toFixed(1)}" y2="${(yBot - tfbPx).toFixed(1)}" stroke="var(--steelDark)" stroke-width="0.9"/>`;
          o += `<line x1="${(gx + bfbPx / 2 - twPx).toFixed(1)}" y1="${(yG + tftPx).toFixed(1)}" x2="${gx.toFixed(1)}" y2="${(yBot - tfbPx).toFixed(1)}" stroke="var(--steelDark)" stroke-width="0.9"/>`;
        } else {
          const bftPx = Math.max(5.5, ((sec && sec.bft) || 0.40) * sc);
          const bfbPx = Math.max(7.5, ((sec && sec.bfb) || 0.60) * sc);
          const tftPx = Math.max(2.2, ((sec && sec.tft) || 0.024) * sc * 1.6);
          const tfbPx = Math.max(2.5, ((sec && sec.tfb) || 0.032) * sc * 1.6);
          const twPx = Math.max(2.2, ((sec && sec.tw) || 0.014) * sc * 3.5);
          const yG = yDeck + deckH + hnPx;
          o += `<rect x="${(gx - bftPx / 2).toFixed(1)}" y="${(yDeck + deckH).toFixed(1)}" width="${bftPx.toFixed(1)}" height="${hnPx.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.6"/>`;
          o += `<rect x="${(gx - bftPx / 2).toFixed(1)}" y="${yG.toFixed(1)}" width="${bftPx.toFixed(1)}" height="${tftPx.toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.9"/>`;
          o += `<rect x="${(gx - twPx / 2).toFixed(1)}" y="${(yG + tftPx).toFixed(1)}" width="${twPx.toFixed(1)}" height="${Math.max(3, gh - tftPx - tfbPx).toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.9"/>`;
          o += `<rect x="${(gx - bfbPx / 2).toFixed(1)}" y="${(yBot - tfbPx).toFixed(1)}" width="${bfbPx.toFixed(1)}" height="${tfbPx.toFixed(1)}" ${gFill} stroke="var(--sketch)" stroke-width="0.9"/>`;
        }
        o += `<text x="${gx.toFixed(1)}" y="${(yBot + 10).toFixed(1)}" font-size="7.8" font-weight="700" text-anchor="middle" fill="var(--ink)">G${g + 1}</text>`;
      }

      for (let g = 0; g < gxArr.length - 1; g++) {
        const x1 = gxArr[g], x2 = gxArr[g + 1], xm = (x1 + x2) / 2;
        if (isSteel) {
          const yTopB = yDeck + deckH + hnPx + 4, yBotB = yBot - 4;
          o += `<line x1="${x1.toFixed(1)}" y1="${yTopB.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${yTopB.toFixed(1)}" stroke="var(--steelDark)" stroke-width="0.9" stroke-opacity=".85"/>`;
          o += `<line x1="${x1.toFixed(1)}" y1="${yBotB.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${yBotB.toFixed(1)}" stroke="var(--steelDark)" stroke-width="0.9" stroke-opacity=".85"/>`;
          o += `<line x1="${x1.toFixed(1)}" y1="${yBotB.toFixed(1)}" x2="${xm.toFixed(1)}" y2="${yTopB.toFixed(1)}" stroke="var(--steelDark)" stroke-width="0.9" stroke-opacity=".75"/>`;
          o += `<line x1="${x2.toFixed(1)}" y1="${yBotB.toFixed(1)}" x2="${xm.toFixed(1)}" y2="${yTopB.toFixed(1)}" stroke="var(--steelDark)" stroke-width="0.9" stroke-opacity=".75"/>`;
        } else {
          o += `<rect x="${(x1 + 3).toFixed(1)}" y="${(yDeck + deckH + 2).toFixed(1)}" width="${Math.max(2, x2 - x1 - 6).toFixed(1)}" height="${Math.max(4, gh * 0.72).toFixed(1)}" fill="none" stroke="var(--sketch)" stroke-opacity=".35" stroke-dasharray="3 2"/>`;
        }
      }

      if (gxArr.length >= 2) {
        o += dimH(gxArr[0], gxArr[gxArr.length - 1], yBot + 24, `${nG - 1}×${f2d(sp_m)}m c/c · Ovh ${f2d(ovh_m)}m`);
        bottomAnnot = "";
      } else {
        bottomAnnot = `Centered · Ovh ${f2d(ovh_m)}m`;
      }

      const camLbl = camType === "one_way_left" ? `1-Way L ${f1d(camPct)}%` : camType === "one_way_right" ? `1-Way R ${f1d(camPct)}%` : `Camber ${f1d(camPct)}%`;
      if (t === "tbeam") {
        specL1 = `${nG} RCC T-Beams @ ${f2d(sp_m)} m c/c · Ovh ${f2d(ovh_m)} m`;
        specL2 = `Web ${f0d(((S && S.bw) || 0.35) * 1000)} mm · Slab ${f0d(ds * 1000)} mm · WC ${f0d(wcThk * 1000)} mm · ${camLbl}`;
      } else if (t === "psci") {
        const cab = S && S.nStr ? Math.ceil(S.nStr / 19) : 0;
        specL1 = `${nG} PSC I-Girders @ ${f2d(sp_m)} m c/c · Ovh ${f2d(ovh_m)} m`;
        specL2 = `Web 300mm · Slab ${f0d(ds * 1000)}mm · ${S && S.nStr ? `${S.nStr} Strands (${cab}c)` : "Post-Tensioned"} · ${camLbl}`;
      } else if (sec) {
        specL1 = `${nG} ${t === "sbox" ? "Steel Boxes" : "Steel Plate Girders"} @ ${f2d(sp_m)} m c/c · Ovh ${f2d(ovh_m)} m`;
        specL2 = `Web ${f0d(sec.hw * 1000)}×${f0d(sec.tw * 1000)} · TF ${f0d(sec.bft * 1000)}×${f0d(sec.tft * 1000)} · Ds ${f0d(ds * 1000)} · ${camLbl}`;
      }
    }

    // 3D-Synced Transverse Substructure / Pier + Foundation Silhouette right below girders on multi-span bridges (K-231 + #11!)
    if (hasPierSil) {
      const pRef = (r.piers && r.piers[0]) || r.pier || {};
      const pFnd = pRef.fnd || (r.pier && r.pier.fnd) || r.towerFound || null;
      const ptRaw = String(pRef.ptype || P.pier || "multi").toLowerCase();
      const cwStyle = String(shpLive.pier_wall_cutwater || "semicircular").toLowerCase();
      const capProf = String(shpLive.pier_cap_profile || "curved").toLowerCase();
      const hasCollar = shpLive.pier_col_collar !== false;
      const yCapTopS = yBot + 26;
      const capHs = 7;
      const fndAvailH = pFnd ? 22 : 0;
      const stemHs = Math.max(9, Math.min(15, infoY - 12 - fndAvailH - (yCapTopS + capHs)));
      const nGsil = Math.max(1, (P.midasNgOv >= 1 ? Math.round(+P.midasNgOv) : 0) || (S && S.nG) || (t === "psci" ? 4 : t === "sbox" ? 2 : 3));
      const spSil = nGsil > 1 ? ((S && S.nG === nGsil && S.sp) ? S.sp : (t === "sbox" ? W / nGsil : (W - (t === "tbeam" || t === "psci" ? 1.9 : 2.0)) / (nGsil - 1))) : 0;
      const outerSpanM = (t === "slab" || t === "box" || t === "boxculv" || t === "portal")
        ? Math.max(3.8, W - 1.6)
        : ((nGsil > 1 && spSil > 0.8) ? (nGsil - 1) * spSil : Math.max(3.8, W - 1.6));
      const capLm = Number(pRef.best?.Lcap) || Math.min(W - 0.4, outerSpanM + ((W - outerSpanM) >= 2.4 ? 2.0 : 1.6));
      const capWfull = Math.max(42, capLm * sc);
      const xCapL = cx - capWfull / 2, xCapR = cx + capWfull / 2;
      const yCapBotS = yCapTopS + capHs;
      const yStemBotS = yCapBotS + stemHs;
      const drawCapSil = (stemWpx) => {
        if (capProf === "flat" || ptRaw === "wall" || stemWpx >= capWfull - 6) {
          o += `<rect x="${xCapL.toFixed(1)}" y="${yCapTopS.toFixed(1)}" width="${capWfull.toFixed(1)}" height="${capHs}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
        } else {
          const ySh = yCapTopS + capHs * 0.45;
          o += `<polygon points="${xCapL.toFixed(1)},${yCapTopS.toFixed(1)} ${xCapR.toFixed(1)},${yCapTopS.toFixed(1)} ${xCapR.toFixed(1)},${ySh.toFixed(1)} ${(cx + stemWpx / 2).toFixed(1)},${yCapBotS.toFixed(1)} ${(cx - stemWpx / 2).toFixed(1)},${yCapBotS.toFixed(1)} ${xCapL.toFixed(1)},${ySh.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
        }
      };
      let pSilLbl = "", stemSpanL = cx - 10, stemSpanR = cx + 10;
      if (ptRaw === "wall") {
        const dWallM = Number(pRef.best?.d) || 1.2;
        const wallLm = Number(pRef.Lw) || capLm;
        const wWallPx = Math.max(38, Math.min(capWfull, wallLm * sc));
        stemSpanL = cx - wWallPx / 2; stemSpanR = cx + wWallPx / 2;
        drawCapSil(wWallPx);
        o += `<rect x="${stemSpanL.toFixed(1)}" y="${yCapBotS.toFixed(1)}" width="${wWallPx.toFixed(1)}" height="${stemHs.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        if (cwStyle !== "square") {
          const noseM = cwStyle === "pointed" ? (0.5 * dWallM * 1.45) : (0.5 * dWallM);
          const cwPx = clamp(noseM * sc, 3.5, wWallPx * 0.26);
          o += `<line x1="${(stemSpanL + cwPx).toFixed(1)}" y1="${yCapBotS.toFixed(1)}" x2="${(stemSpanL + cwPx).toFixed(1)}" y2="${yStemBotS.toFixed(1)}" stroke="var(--sketch)" stroke-width="0.85" stroke-dasharray="2.5 1.5"/>`;
          o += `<line x1="${(stemSpanR - cwPx).toFixed(1)}" y1="${yCapBotS.toFixed(1)}" x2="${(stemSpanR - cwPx).toFixed(1)}" y2="${yStemBotS.toFixed(1)}" stroke="var(--sketch)" stroke-width="0.85" stroke-dasharray="2.5 1.5"/>`;
        }
        pSilLbl = `WALL PIER (${f2d(wallLm)}×${f2d(dWallM)}m · ${cwStyle === "pointed" ? "60° Pointed" : cwStyle === "square" ? "Square" : "Semicirc."} CW)`;
      } else if (ptRaw === "hammer") {
        const dHamM = Number(pRef.best?.d) || 1.25;
        const hamLm = Number(pRef.Lw) || Math.min(0.64 * capLm, (capLm >= 9.6 ? 5.0 : 0.42 * capLm) + dHamM);
        const wHamPx = clamp(hamLm * sc, 20, capWfull * 0.64);
        stemSpanL = cx - wHamPx / 2; stemSpanR = cx + wHamPx / 2;
        drawCapSil(wHamPx);
        o += `<rect x="${stemSpanL.toFixed(1)}" y="${yCapBotS.toFixed(1)}" width="${wHamPx.toFixed(1)}" height="${stemHs.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        pSilLbl = `HAMMERHEAD PIER (${f2d(hamLm)}×${f2d(dHamM)}m · ${capProf} cap)`;
      } else if (ptRaw === "single" || ptRaw === "circ") {
        const dCol = clamp((pRef.best?.d || 1.4) * sc, 9, 18);
        stemSpanL = cx - dCol / 2; stemSpanR = cx + dCol / 2;
        drawCapSil(dCol);
        o += `<rect x="${stemSpanL.toFixed(1)}" y="${yCapBotS.toFixed(1)}" width="${dCol.toFixed(1)}" height="${stemHs.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
        if (hasCollar) {
          o += `<rect x="${(cx - dCol * 0.62).toFixed(1)}" y="${yCapBotS.toFixed(1)}" width="${(dCol * 1.24).toFixed(1)}" height="2.2" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.8"/>`;
          o += `<rect x="${(cx - dCol * 0.62).toFixed(1)}" y="${(yStemBotS - 2.2).toFixed(1)}" width="${(dCol * 1.24).toFixed(1)}" height="2.2" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.8"/>`;
        }
        pSilLbl = `SINGLE CIRCULAR PIER (Ø${f2d(pRef.best?.d || 1.4)}m)`;
      } else {
        const ncS = Math.max(2, Math.min(5, Number(pRef.nCol || P.pierCols || 2)));
        const dCol = clamp((pRef.best?.d || 1.2) * sc, 7.5, 14);
        const spanC = Math.max(dCol * 2, capWfull - 2.2 * dCol);
        stemSpanL = cx - spanC / 2 - dCol / 2; stemSpanR = cx + spanC / 2 + dCol / 2;
        drawCapSil(spanC + dCol);
        for (let ic = 0; ic < ncS; ic++) {
          const xcc = cx - spanC / 2 + (ic * spanC) / Math.max(1, ncS - 1);
          o += `<rect x="${(xcc - dCol / 2).toFixed(1)}" y="${yCapBotS.toFixed(1)}" width="${dCol.toFixed(1)}" height="${stemHs.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.05"/>`;
          if (hasCollar) {
            o += `<rect x="${(xcc - dCol * 0.62).toFixed(1)}" y="${yCapBotS.toFixed(1)}" width="${(dCol * 1.24).toFixed(1)}" height="2.0" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.75"/>`;
            o += `<rect x="${(xcc - dCol * 0.62).toFixed(1)}" y="${(yStemBotS - 2.0).toFixed(1)}" width="${(dCol * 1.24).toFixed(1)}" height="2.0" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.75"/>`;
          }
        }
        pSilLbl = `MULTI-COL PIER (${ncS}×Ø${f2d(pRef.best?.d || 1.2)}m)`;
      }

      // [#11] Foundation Footing / Pile Cap + Piles / Well Caisson directly beneath pier shaft!
      let yFndBotS = yStemBotS;
      if (pFnd) {
        const concSil = `fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.95"`;
        const maxFndW = pw - 36;
        // Ground horizon line right at foundation top
        o += `<line x1="${(px0 + 18).toFixed(1)}" y1="${yStemBotS.toFixed(1)}" x2="${(px0 + pw - 18).toFixed(1)}" y2="${yStemBotS.toFixed(1)}" stroke="var(--sketch)" stroke-opacity=".45" stroke-width="0.9" stroke-dasharray="4 2"/>`;
        if (pFnd.kind === "pile") {
          const pcLm = Math.max(pFnd.Lx || 6, pFnd.Ly || 6);
          const pcWpx = clamp(Math.max(stemSpanR - stemSpanL + 10, pcLm * sc), 40, maxFndW);
          const pcHpx = clamp((pFnd.tc || 1.5) * sc * 0.55, 5.5, 8.5);
          const xPL = cx - pcWpx / 2, xPR = cx + pcWpx / 2;
          const nTr = clamp(Math.max(pFnd.nx || 2, pFnd.ny || 2), 2, 6);
          const pWcs = clamp((pFnd.Dp || 1.2) * sc * 0.48, 3.2, Math.min(7.5, (pcWpx - 8) / (nTr * 1.35)));
          const pHcs = Math.max(6, Math.min(11, infoY - 12 - (yStemBotS + pcHpx)));
          o += `<rect x="${xPL.toFixed(1)}" y="${yStemBotS.toFixed(1)}" width="${pcWpx.toFixed(1)}" height="${pcHpx.toFixed(1)}" ${concSil}/>`;
          const pSpans = [];
          for (let ip = 0; ip < nTr; ip++) {
            const xp = nTr === 1 ? (cx - pWcs / 2) : (xPL + 3.5 + ((pcWpx - 7 - pWcs) * ip) / (nTr - 1));
            pSpans.push([xp, xp + pWcs]);
            o += `<rect x="${xp.toFixed(1)}" y="${(yStemBotS + pcHpx).toFixed(1)}" width="${pWcs.toFixed(1)}" height="${pHcs.toFixed(1)}" fill="var(--concrete)" stroke="var(--sketch)" stroke-width="0.8"/>`;
          }
          o += drawPccBetweenPiles(xPL - 1.5, xPR + 1.5, yStemBotS + pcHpx, 1.8, pSpans);
          o += drawBreakZigZag(xPL + 2, xPR - 2, yStemBotS + pcHpx + pHcs);
          yFndBotS = yStemBotS + pcHpx + pHcs;
          pSilLbl += ` · Piles ${pFnd.n}×Ø${f1d(pFnd.Dp || 1.2)}m`;
        } else if (pFnd.kind === "well") {
          const nWcs = Math.max(1, Math.round(pFnd.nW || 1));
          const capLmW = Math.max(pFnd.capL || 6, pFnd.Lt || 6);
          const wcWpx = clamp(Math.max(stemSpanR - stemSpanL + 8, capLmW * sc), 40, maxFndW);
          const wcHpx = 5.5;
          const xWL = cx - wcWpx / 2;
          const wLenCs = Math.max(7, Math.min(12, infoY - 12 - (yStemBotS + wcHpx)));
          o += `<rect x="${xWL.toFixed(1)}" y="${yStemBotS.toFixed(1)}" width="${wcWpx.toFixed(1)}" height="${wcHpx.toFixed(1)}" ${concSil}/>`;
          const dWpx = clamp((pFnd.D || 5) * sc * 0.72, 12, (wcWpx - (nWcs - 1) * 4 - 4) / nWcs);
          const diWpx = clamp(dWpx * ((pFnd.di || 3.5) / Math.max(1, pFnd.D || 5)), 5, dWpx - 4);
          for (let iw = 0; iw < nWcs; iw++) {
            const xwc = nWcs === 1 ? cx : (cx + (iw - (nWcs - 1) / 2) * Math.min(dWpx + 4, (wcWpx - dWpx - 4) / Math.max(1, nWcs - 1)));
            o += drawWellShaftSVG(xwc, yStemBotS + wcHpx, dWpx, diWpx, wLenCs, true);
          }
          yFndBotS = yStemBotS + wcHpx + wLenCs;
          pSilLbl += ` · ${nWcs}×Well Ø${f1d(pFnd.D || 5)}m`;
        } else {
          const ftLm = Math.max(pFnd.Lt || 6, pFnd.B || 4);
          const ftWpx = clamp(Math.max(stemSpanR - stemSpanL + 12, ftLm * sc), 44, maxFndW);
          const ftHpx = clamp((pFnd.tf || 1.2) * sc * 0.65, 6, 11);
          const xFL = cx - ftWpx / 2, xFR = cx + ftWpx / 2;
          o += drawFootingProfileSVG(xFL, xFR, yStemBotS, ftHpx, stemSpanL, stemSpanR, concSil);
          o += `<rect x="${(xFL - 2).toFixed(1)}" y="${(yStemBotS + ftHpx).toFixed(1)}" width="${(ftWpx + 4).toFixed(1)}" height="2.2" fill="var(--line)" stroke="var(--sketch)" stroke-width="0.5"/>`;
          yFndBotS = yStemBotS + ftHpx + 2.5;
          pSilLbl += ` · ${pFnd.kind === "raft" ? "Raft" : "Open"} ${f1d(pFnd.B || 4)}×${f1d(pFnd.Lt || 6)}m`;
        }
      }
      o += `<text x="${cx.toFixed(1)}" y="${Math.min(infoY - 3, yFndBotS + 8.5).toFixed(1)}" font-size="7.1" font-weight="800" text-anchor="middle" fill="var(--ink2)">${escS(pSilLbl)}</text>`;
    }

    // Centerline (CL) & Crisp Non-Overlapping Dimensions (CL cleanly above Overall W!)
    const yDimCW = yDeck - cbH - 10;
    const yDimW = yDeck - cbH - 23;
    o += `<line x1="${cx.toFixed(1)}" y1="${(yDimW - 12).toFixed(1)}" x2="${cx.toFixed(1)}" y2="${(yBot + 4).toFixed(1)}" stroke="var(--amber)" stroke-opacity=".65" stroke-width="0.9" stroke-dasharray="6 2 1.5 2"/>`;
    o += `<text x="${cx.toFixed(1)}" y="${(yDimW - 14.5).toFixed(1)}" font-size="7.5" font-weight="800" text-anchor="middle" fill="var(--amber)" stroke="var(--panel)" stroke-width="2" paint-order="stroke">CL</text>`;

    o += dimH(xL, xR, yDimW, `Overall W = ${f2d(W)} m`);
    o += dimH(xCWL, xCWR, yDimCW, `CW = ${f2d(Wc)} m`);
    // Left slab thickness (external bracket clear of outer truss/arch hangers; omitted for solid RCC slab which uses D) & Right total Depth D
    const bt_eff = (S && S.bt) || (sk && sk.bt) || W;
    const xTsEdge = (isThruTruss || t === "arch") ? Math.min(xL, Xcs(-bt_eff / 2) - 4) : xL;
    if (t !== "slab") {
      o += dimExtV(xTsEdge, isBoxCulv ? yDeckBase : yDeck, (isBoxCulv ? yDeckBase : yDeck) + deckH, `ts=${f0d(ds * 1000)}`, "l");
    }
    const yDtop = isBoxCulv ? yDeckBase : yDeck;
    const yDbot = t === "arch" ? (yDeck + deckH + Math.max(7, D * sc)) : yBot;
    o += dimV(xR + 7, yDtop, yDbot, `D=${f2d(D)}m`, "r");
    if (bottomAnnot) {
      o += `<text x="${cx.toFixed(1)}" y="${(yBot + 22).toFixed(1)}" font-size="8.2" font-weight="700" text-anchor="middle" fill="var(--ink2)">${escS(bottomAnnot)}</text>`;
    }

    // 4-Line Complete Engineering Specification Box
    const llShort = P.llClass === "heavy" ? "Class A+70R+SV" : P.llClass === "rural" ? "Rural Class A" : "Class A+70R";
    const brgRaw = (r.brg && r.brg.selType) || P.brgType || "elastomeric";
    const brgShort = NICE_BRG[brgRaw] || brgRaw;
    const abutShort = NICE_ABUT[P.abutType || "wall"] || (P.abutType || "Wall");
    const expShort = String(P.exposure || "moderate").replace("_", " ");
    const gradeLine = isSteel
      ? `Grades: Deck M${P.fckD} / Sub M${P.fckS} · ${escS(P.rebarGrade || "Fe500D")} / ${escS(P.steelGrade || "E350")} · Exp: ${escS(expShort)}`
      : `Grades: M${P.fckG} / M${P.fckD} / M${P.fckS} · ${escS(P.rebarGrade || "Fe500D")} · Exp: ${escS(expShort)}`;
    const bottomLine = isBoxCulv
      ? `LL: ${escS(llShort)} · Zone ${["", "", "II", "III", "IV", "V"][P.zone]} · Closed Rigid Box · Base Raft`
      : `LL: ${escS(llShort)} · Zone ${["", "", "II", "III", "IV", "V"][P.zone]} · Abut: ${escS(abutShort)} · Brg: ${escS(brgShort)}`;
    o += `<rect x="${px0 + 8}" y="${infoY}" width="${pw - 16}" height="64" rx="4" fill="var(--panel)" stroke="var(--line2)"/>`;
    o += `<text x="${px0 + 15}" y="${infoY + 14}" font-size="8.1" font-weight="700" fill="var(--ink)">${escS(specL1)}</text>`;
    o += `<text x="${px0 + 15}" y="${infoY + 27}" font-size="7.8" fill="var(--ink2)">${escS(specL2)}</text>`;
    o += `<text x="${px0 + 15}" y="${infoY + 41}" font-size="7.9" font-weight="700" fill="var(--ink)">${gradeLine}</text>`;
    o += `<text x="${px0 + 15}" y="${infoY + 54}" font-size="7.8" fill="var(--ink2)">${bottomLine}</text>`;
    return o;
  }

  // ---------- Short/Medium-Span & Truss Elevation (True Bearing Seating, Embankment Fill, Flush Foundations) ----------
  function proSketch(r) {
    setHeroViewBox("0 0 1120 410");
    const { P, S, pier, ab } = r;
    const scCtx = r.siteCtx;
    const Lt = P.total, nS = r.nS;
    const wcT = (Number.isFinite(Number(P.midasWcMm)) ? Number(P.midasWcMm) : 65) / 1000;
    const pedBrgH = Number.isFinite(Number(P.midasPedBrgH)) ? Number(P.midasPedBrgH) : 0.55;
    const D = Math.max(0.7, ((S && (S.Dsup || S.D)) || 1.6));
    const spanX = r.spanX || Array.from({ length: nS + 1 }, (_, i) => (Lt * i) / nS);
    const spanInfo = (Array.isArray(r.spanDetails) && r.spanDetails.length === nS)
      ? r.spanDetails
      : (Array.isArray(r.spans) && r.spans.length === nS ? r.spans : Array.from({ length: nS }, () => ({ type: P.type, D })));
    const spanDrawDepth = spIdx => {
      const spI = spanInfo[clamp(spIdx, 0, nS - 1)] || {};
      const stpI = spI.type || P.type;
      if (stpI === "truss") {
        const isThruI = spI.through != null
          ? Boolean(spI.through)
          : ((S && S.type === "truss" && S.through != null) ? Boolean(S.through) : (P.tdeck !== "deck"));
        const dsI = Number(spI.ds || (S && S.ds) || 0.22);
        const tHI = Number(spI.trussH || spI.D || (S && (S.trussH || S.D)) || 5.0);
        return Math.max(0.7, isThruI ? (dsI + 0.35) : (dsI + tHI));
      }
      return Math.max(0.7, Number(spI.Dsup || spI.D || D));
    };
    const extraTop = spanInfo.reduce((mx, spI, idx) => {
      const stpI = (spI && spI.type) || P.type;
      if (stpI !== "truss") return mx;
      const isThruI = spI && spI.through != null
        ? Boolean(spI.through)
        : ((S && S.type === "truss" && S.through != null) ? Boolean(S.through) : (P.tdeck !== "deck"));
      if (!isThruI) return mx;
      const spanLenI = spanX[idx + 1] - spanX[idx];
      const hTI = Number((spI && (spI.trussH || spI.D)) || (S && S.type === "truss" && (S.trussH || S.D)) || Math.max(4.5, spanLenI * 0.12));
      return Math.max(mx, hTI);
    }, 0);
    const pts = scCtx && scCtx.pts;
    const x0Geo = scCtx ? scCtx.x0 : 0;

    // Ensure sufficient approach margin behind A1 and A2 for embankments, 3.5m approach slab & retaining walls
    const minCh = pts ? Math.min(pts[0].ch, x0Geo - 11) : x0Geo - 11;
    const maxCh = pts ? Math.max(pts[pts.length - 1].ch, x0Geo + Lt + 11) : x0Geo + Lt + 11;
    const spanCh = Math.max(12, maxCh - minCh);

    const bedBase = (scCtx && scCtx.deepestBed != null)
      ? Number(scCtx.deepestBed)
      : ((scCtx && scCtx.simpleDatum != null) ? Number(scCtx.simpleDatum) : 0);
    const simpleBankOff = P.river ? 1.4 : 0.0;
    const allGL = pts ? pts.map(p => p.gl) : [bedBase, bedBase + simpleBankOff];
    const maxGL = Math.max(...allGL);
    const sls = scCtx ? scCtx.supportLevels : spanX.map((xm, i) => ({ name: i === 0 ? "A1" : i === nS ? "A2" : "P" + i, chainage_m: x0Geo + xm, frl_m: P.H, gl_m: bedBase }));
    const allFRL = sls.map(sl => sl.frl_m);
    const maxFRL = Math.max(...allFRL);
    const effScourDraw = (scCtx && scCtx.effScour != null) ? scCtx.effScour : (+P.scour || 0);
    const pierScourZ = (scCtx && scCtx.pierScourRL != null) ? scCtx.pierScourRL : ((pts ? Math.min(...allGL) : bedBase) - effScourDraw);
    const minFoundRL = Math.min(...sls.map(sl => (sl.founding_rl_m != null ? sl.founding_rl_m : sl.gl_m - 3)));
    const minCapTopRL = Math.min(...sls.map(sl => (sl.cap_top_rl_m != null ? sl.cap_top_rl_m - 3.5 : 1e9)));
    const clampFoundZ = Math.min(Math.max(pierScourZ - 6.5, minFoundRL), minCapTopRL);
    const zMinGround = Math.min(
      Math.min(...allGL) - (P.river ? Math.max(effScourDraw + 4.2, 6.2) : 5.8),
      clampFoundZ - 1.8,
      P.river && effScourDraw > 0 ? pierScourZ - 3.2 : 1e9
    );
    const zMaxDeck = pts
      ? Math.max(maxFRL + extraTop + 2.2, maxGL + extraTop + 5.8, (scCtx && scCtx.hfl != null ? scCtx.hfl + extraTop + 7.5 : -1e9))
      : Math.max(maxFRL + extraTop + 2.2, maxGL + extraTop + 5.8);

    const axL = 52, axR = 734, axT = 46, axB = 342;
    const px = ch => axL + ((ch - minCh) / spanCh) * (axR - axL);
    const py = z => axB - ((z - zMinGround) / Math.max(1e-3, zMaxDeck - zMinGround)) * (axB - axT);
    const scX = (axR - axL) / spanCh, scY = (axB - axT) / Math.max(1e-3, zMaxDeck - zMinGround);

    let s = svgDefs();
    const hdrTypeTxt = P.typeMode === "vary" ? "VARIED SPANS" : (TYPES[P.type]?.label || P.type).toUpperCase();
    s += `<rect x="2" y="2" width="1116" height="406" rx="8" fill="none" stroke="var(--line)" stroke-width="1.2"/>`;
    s += `<text x="16" y="22" font-size="10.4" font-weight="800" fill="var(--ink)">GENERAL ARRANGEMENT ELEVATION &amp; SITE CROSS-SECTION (${escS(hdrTypeTxt)})</text>`;
    const skewHdrTxt = P.skewDeg ? ` · Skew ${f0d(P.skewDeg)}° (W_sk=${f2d((P.W || 8.5) / Math.cos((P.skewDeg * Math.PI) / 180))}m)` : "";
    s += `<text x="${axR}" y="22" font-size="9.0" text-anchor="end" fill="var(--ink2)">Total ${f1d(Lt)} m (${nS} span${nS > 1 ? "s" : ""})${escS(skewHdrTxt)}</text>`;

    // Elevation Y-Axis Gridlines + Unit Label
    s += `<rect x="${axL}" y="${axT}" width="${axR - axL}" height="${axB - axT}" fill="none" stroke="var(--line2)"/>`;
    s += `<text x="${axL - 5}" y="${axT - 8}" font-size="8" font-weight="700" text-anchor="end" fill="var(--ink2)">RL (m)</text>`;
    const zSpan = zMaxDeck - zMinGround, stepZ = zSpan > 28 ? 5 : zSpan > 12 ? 2 : 1;
    const zTick0 = Math.ceil(zMinGround / stepZ) * stepZ;
    for (let z = zTick0; z <= zMaxDeck - 0.4; z += stepZ) {
      const y = py(z);
      s += `<line x1="${axL}" y1="${y.toFixed(1)}" x2="${axR}" y2="${y.toFixed(1)}" stroke="var(--line2)" stroke-dasharray="2 3"/>`;
      s += `<text x="${axL - 5}" y="${(y + 3).toFixed(1)}" font-size="8.5" text-anchor="end" fill="var(--ink2)">${f0d(z)}</text>`;
    }

    // Bed elevation interpolator
    const bedFn = ch => {
      if (pts) {
        const valid = pts.slice().sort((a, b) => a.ch - b.ch);
        if (ch <= valid[0].ch) return valid[0].gl;
        if (ch >= valid[valid.length - 1].ch) return valid[valid.length - 1].gl;
        for (let i = 0; i < valid.length - 1; i++) {
          if (ch >= valid[i].ch && ch <= valid[i + 1].ch) {
            const u = (ch - valid[i].ch) / Math.max(1e-6, valid[i + 1].ch - valid[i].ch);
            return valid[i].gl + u * (valid[i + 1].gl - valid[i].gl);
          }
        }
      }
      if (!P.river) return bedBase;
      const t = (ch - x0Geo) / Math.max(1, Lt);
      if (t <= 0.08 || t >= 0.92) return bedBase + simpleBankOff;
      if (t <= 0.28) return bedBase + simpleBankOff * (1 - (t - 0.08) / 0.2);
      if (t >= 0.72) return bedBase + simpleBankOff * (1 - (0.92 - t) / 0.2);
      return bedBase;
    };

    // 1. River Water Polygon (drawn first so natural banks clip left/right)
    if (P.river && scCtx && scCtx.hfl != null) {
      const yHfl = py(scCtx.hfl), yLow = py((scCtx && scCtx.deepestBed != null) ? scCtx.deepestBed : bedBase);
      if (yLow > yHfl) {
        s += `<rect x="${axL}" y="${yHfl.toFixed(1)}" width="${axR - axL}" height="${(yLow - yHfl).toFixed(1)}" fill="url(#dlWaterGrad)"/>`;
        s += `<line x1="${axL}" y1="${yHfl.toFixed(1)}" x2="${axR}" y2="${yHfl.toFixed(1)}" stroke="#0284c7" stroke-width="1.3" stroke-dasharray="6 3"/>`;
        if (scCtx.lwl != null && Number(scCtx.lwl) <= Number(scCtx.hfl)) {
          const yLwl = py(scCtx.lwl);
          s += `<line x1="${axL}" y1="${yLwl.toFixed(1)}" x2="${axR}" y2="${yLwl.toFixed(1)}" stroke="#0284c7" stroke-opacity=".5" stroke-width="1" stroke-dasharray="2 4"/>`;
        }
      }
    }

    // 2. Natural Ground + Borehole Strata Layers
    const sampleCh = [];
    if (pts) {
      sampleCh.push(minCh);
      pts.forEach(pt => { if (pt.ch > minCh && pt.ch < maxCh) sampleCh.push(pt.ch); });
      sampleCh.push(maxCh);
    } else {
      for (let i = 0; i <= 32; i++) sampleCh.push(minCh + (spanCh * i) / 32);
    }
    const gPathTop = sampleCh.map(c => `${px(c).toFixed(1)},${py(bedFn(c)).toFixed(1)}`).join(" ");
    const gPoly = `${axL},${axB} ${gPathTop} ${axR},${axB}`;
    s += `<clipPath id="dlClipGround"><polygon points="${gPoly}"/></clipPath>`;
    s += `<polygon points="${gPoly}" fill="var(--earth)"/>`;
    s += `<polygon points="${gPoly}" fill="url(#dlEarthHatch)"/>`;

    if (P.groundMode === "borehole" && Array.isArray(P.boreholeLayers) && P.boreholeLayers.length) {
      const cols = ["#fef3c7", "#fde68a", "#d6d3d1", "#94a3b8", "#64748b"];
      const refTop = (scCtx && scCtx.deepestBed != null) ? scCtx.deepestBed : bedBase;
      P.boreholeLayers.forEach((ly, idx) => {
        const y1 = py(refTop - (+ly.from_m || 0)), y2 = py(refTop - (+ly.to_m || 0));
        if (y2 <= axB && y1 >= axT) {
          const isRk = /rock/i.test(ly.type || "") || ly.rqd != null;
          s += `<rect x="${axL}" y="${Math.max(axT, y1).toFixed(1)}" width="${axR - axL}" height="${Math.max(2, y2 - y1).toFixed(1)}" fill="${cols[idx % cols.length]}" fill-opacity="0.34" clip-path="url(#dlClipGround)"/>`;
          if (isRk) s += `<rect x="${axL}" y="${Math.max(axT, y1).toFixed(1)}" width="${axR - axL}" height="${Math.max(2, y2 - y1).toFixed(1)}" fill="url(#dlRockHatch)" clip-path="url(#dlClipGround)"/>`;
        }
      });
    }

    // Key Superstructure Geometry Constants
    const seatPx = clamp(0.45 * scX, 4.5, 8.5);
    const ejGapPx = nS > 1 && !r.cont ? 2.2 : 0;
    const dwW = clamp(0.40 * scX, 3.5, 6.0), abGap = 2.0;

    // Helper: draw foundation anchored cleanly to local GL and return exact topY
    const concS = `fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"`;
    const drawFound = (cxCh, f, glLocal, opts) => {
      if (!f) {
        const yDef = Math.min(axB - 14, py(glLocal - 1.2));
        return { svg: "", topY: yDef, leftX: px(cxCh) - 10, rightX: px(cxCh) + 10, w: 20 };
      }
      const o2 = opts || {};
      const minW = (o2.stemW || 10) + 12;
      const baseCx = o2.stemCenterPx != null ? o2.stemCenterPx : px(cxCh);
      let svg = "", topY = py(glLocal - 1.0), leftX = baseCx - 12, rightX = baseCx + 12, w = 24;

      const minTopY = o2.minTopY != null ? o2.minTopY : null;
      // [#8] Honor custom capTopRl for BOTH Piers and Abutments!
      const hasCapTopOv = o2.capTopRl != null && Number.isFinite(Number(o2.capTopRl));
      if (f.kind === "well") {
        w = Math.max(minW, clamp((f.D || 5) * scX, 14, 42));
        const cH = clamp((f.capT || 1.5) * scY, 5, 14);
        const shift = o2.isAbut ? (o2.isLeft ? -w * 0.14 : w * 0.14) : 0;
        const fx = baseCx + shift;
        topY = hasCapTopOv
          ? Math.min(axB - cH - 18, Math.max(minTopY != null ? minTopY : axT + 14, axT + 14, py(Number(o2.capTopRl))))
          : Math.min(axB - cH - 18, Math.max(minTopY != null ? minTopY : axT + 14, axT + 14, py(glLocal)));
        const rawTipW = o2.foundingRl != null ? py(o2.foundingRl) : (topY + cH + (f.Df || 10) * scY);
        const truncW = rawTipW > axB - 3.5;
        const yTipW = Math.min(axB - 3, rawTipW);
        const len = Math.max(12, Math.min(axB - topY - cH - 3.5, yTipW - (topY + cH)));
        leftX = fx - w * 0.56; rightX = fx + w * 0.56;
        svg += `<rect x="${leftX.toFixed(1)}" y="${topY.toFixed(1)}" width="${(w * 1.12).toFixed(1)}" height="${cH.toFixed(1)}" ${concS}/>`;
        const wIn = clamp(w * ((f.di || Math.max(2, (f.D || 5) - 1.4)) / Math.max(1, f.D || 5)), 4, w - 4);
        svg += drawWellShaftSVG(fx, topY + cH, w, wIn, len, truncW);
        if ((f.nW || 1) >= 2) {
          svg += `<text x="${fx.toFixed(1)}" y="${(topY + cH + len * 0.5).toFixed(1)}" font-size="6.4" font-weight="800" text-anchor="middle" fill="var(--ink)" stroke="var(--panel)" stroke-width="2" paint-order="stroke">${f.nW}W</text>`;
        }
        if (truncW) {
          const dfLbl = f.Df != null ? f.Df : (o2.foundingRl != null ? Math.max(1, glLocal - o2.foundingRl) : 14);
          svg += `<text x="${fx.toFixed(1)}" y="${(topY + cH + len - 4.5).toFixed(1)}" font-size="6.5" font-weight="800" text-anchor="middle" fill="var(--ink)" stroke="var(--panel)" stroke-width="2.2" paint-order="stroke">Df=${f1d(dfLbl)}m</text>`;
        }
      } else if (f.kind === "open" || f.kind === "raft") {
        const tf = f.tf || 1.2;
        w = Math.max(minW, clamp((f.B || 4) * scX, 18, 48));
        const h = clamp(tf * scY, 7, 15);
        const shift = o2.isAbut ? (o2.isLeft ? -w * 0.16 : w * 0.16) : 0;
        const fx = baseCx + shift;
        const zTop = hasCapTopOv ? Number(o2.capTopRl) : (o2.foundingRl != null ? (o2.foundingRl + tf) : (glLocal - Math.max(0.5, Math.min((f.Df || 2.0) - tf, 2.0))));
        topY = Math.min(axB - h - 5, Math.max(minTopY != null ? minTopY : 0, hasCapTopOv ? 0 : (py(glLocal) + 2), py(zTop)));
        leftX = fx - w / 2; rightX = fx + w / 2;
        // [#4] Honor footing_profile (flat / sloped / stepped) & footing_edge_ratio!
        const sW = (o2.stemW || 10) + 2;
        svg += drawFootingProfileSVG(leftX, rightX, topY, h, baseCx - sW / 2, baseCx + sW / 2, concS);
        svg += `<rect x="${(leftX - 2).toFixed(1)}" y="${(topY + h).toFixed(1)}" width="${(w + 4).toFixed(1)}" height="2.8" fill="var(--line)" stroke="var(--sketch)" stroke-width="0.6"/>`;
      } else {
        const tc = f.tc || 1.4;
        const np = clamp(Math.round(Number(o2.isAbut ? (f.ny || 2) : Math.min(f.nx || 2, f.ny || 2))), 1, 6);
        const capWLongM = Number(o2.isAbut ? (f.Ly || 4.8) : Math.min(f.Lx || 5.1, f.Ly || 5.1)) || (np > 1 ? ((np - 1) * 3 * (f.Dp || 1.2) + 1.5) : Math.max(2.2, (f.Dp || 1.2) * 2));
        w = Math.max(minW, clamp(capWLongM * scX, 18, 68));
        const cH = clamp(tc * scY, 6, 15);
        const shift = o2.isAbut ? (o2.isLeft ? -w * 0.15 : w * 0.15) : 0;
        const fx = baseCx + shift;
        topY = hasCapTopOv
          ? Math.min(axB - cH - 18, Math.max(minTopY != null ? minTopY : 0, py(Number(o2.capTopRl))))
          : Math.min(axB - cH - 22, Math.max(minTopY != null ? minTopY : 0, py(glLocal) + 1, py(glLocal - 0.35)));
        leftX = fx - w / 2; rightX = fx + w / 2;
        svg += `<rect x="${leftX.toFixed(1)}" y="${topY.toFixed(1)}" width="${w.toFixed(1)}" height="${cH.toFixed(1)}" ${concS}/>`;
        const dpM = Number(f.Dp || 1.2);
        const pwP = clamp(Math.max(dpM * scX, 2.4 + dpM * 2.2), 3.2, Math.min(9.5, (w - 4) / Math.max(1, np * 1.15)));
        const shaftLenM = f.Ltot != null ? Math.max(2, f.Ltot - 0.5) : ((f.Ls || 0) + (f.Le || 12));
        const rawTipP = o2.foundingRl != null ? py(o2.foundingRl) : (topY + cH + shaftLenM * scY);
        const truncP = rawTipP > axB - 3.5;
        const yTip = Math.min(axB - 3, rawTipP);
        const len = Math.max(16, Math.min(axB - topY - cH - 3.5, yTip - (topY + cH)));
        const pileSpans = [];
        for (let i = 0; i < np; i++) {
          const pxx = np === 1
            ? (fx - pwP / 2)
            : (leftX + 2.5 + ((w - 5 - pwP) * i) / (np - 1));
          pileSpans.push([pxx, pxx + pwP]);
          svg += `<rect x="${pxx.toFixed(1)}" y="${(topY + cH).toFixed(1)}" width="${pwP.toFixed(1)}" height="${len.toFixed(1)}" fill="var(--concrete)" fill-opacity=".82" stroke="var(--sketch)" stroke-width="0.9"/>`;
        }
        // [#8] PCC ONLY between/outside pile shafts (never cutting across piles!) + zig-zag break & depth label when truncated!
        svg += drawPccBetweenPiles(leftX - 1.5, rightX + 1.5, topY + cH, 2.2, pileSpans);
        if (truncP) {
          svg += drawBreakZigZag(leftX + 1, rightX - 1, topY + cH + len);
          svg += `<text x="${fx.toFixed(1)}" y="${(topY + cH + len - 4.5).toFixed(1)}" font-size="6.4" font-weight="800" text-anchor="middle" fill="var(--ink)" stroke="var(--panel)" stroke-width="2.2" paint-order="stroke">L=${f1d(shaftLenM)}m</text>`;
        }
      }
      return { svg, topY, leftX, rightX, w };
    };

    // Precompute Abutment Data & Draw Embankment Backfill BEHIND A1 & A2 BEFORE ground border line!
    const abMeta = [0, nS].map(idx => {
      const sl = sls[idx], isLeft = idx === 0, xm = sl.chainage_m, cx = px(xm);
      const yTop = py(sl.frl_m);
      const Di = spanDrawDepth(isLeft ? 0 : nS - 1);
      const dPxLoc = Math.max(5, Di * scY);
      const yBotDeck = yTop + dPxLoc;
      const abW = clamp((ab?.ts || 1.1) * scX, 8, 17);
      const brgW = clamp(0.65 * scX, 5.5, 10), brgPx = Math.max(3, Math.min(5, 0.35 * scY));
      const abCapH = clamp(0.60 * scY, 4, 7.5);
      const girderEndX = isLeft ? cx - seatPx : cx + seatPx;
      // Back face of Dirt Wall aligns FLUSH with Back face of Abutment Stem!
      const dwX = isLeft ? girderEndX - abGap - dwW : girderEndX + abGap;
      const dwBackX = isLeft ? dwX : dwX + dwW;
      const stemX = isLeft ? dwBackX : dwBackX - abW;
      const stemCx = stemX + abW / 2;
      const yCapTop = yBotDeck + brgPx;
      const yStemTop = yCapTop + abCapH;
      const abObjHere = (isLeft ? r.abL : r.abR) || ab;
      const abOvHere = (P && P.abutOverrides && P.abutOverrides[isLeft ? "A1" : "A2"]) || {};
      const abTypeHere = String(abOvHere.abutType || (abObjHere && abObjHere.abutType) || P.abutType || "wall").toLowerCase();
      const abFndHere = (abObjHere && abObjHere.f) || (ab && ab.f);
      const fRes = drawFound(xm, abFndHere, sl.gl_m, { isAbut: true, isLeft, stemCenterPx: stemCx, stemW: abW, foundingRl: sl.founding_rl_m, capTopRl: sl.cap_top_rl_m, minTopY: yStemTop + 4 });
      return { idx, sl, isLeft, xm, cx, yTop, yBotDeck, dPxLoc, abW, brgW, brgPx, abCapH, dwX, dwBackX, stemX, stemCx, yCapTop, yStemTop, fRes, abTypeHere };
    });

    // 3. Approach Embankment Backfill (non-self-intersecting clockwise contour sealed tightly to ground & Spill slope!)
    const chAtPx = pxVal => minCh + ((pxVal - axL) / Math.max(1, axR - axL)) * spanCh;
    abMeta.forEach(a => {
      const { isLeft, dwBackX, yTop, sl } = a;
      const chBack = clamp(chAtPx(dwBackX), minCh, maxCh);
      if (isLeft) {
        const chs = [minCh, ...sampleCh.filter(c => c > minCh + 1e-4 && c < chBack - 1e-4), chBack];
        if (chs.some(c => py(bedFn(c)) > yTop + 0.5)) {
          const botRev = chs.slice().reverse().map(c => `${px(c).toFixed(1)},${Math.max(yTop, py(bedFn(c))).toFixed(1)}`).join(" ");
          const polyL = `${axL},${yTop.toFixed(1)} ${dwBackX.toFixed(1)},${yTop.toFixed(1)} ${botRev}`;
          s += `<polygon points="${polyL}" fill="var(--earth)" fill-opacity=".68"/>`;
          s += `<polygon points="${polyL}" fill="url(#dlBackfillHatch)"/>`;
        }
        if (a.abTypeHere === "spill") {
          const slopeM = clamp(Math.max(2, sl.frl_m - sl.gl_m) * 1.25, 3, Math.max(4, Lt * 0.16));
          const chToe = Math.min(chBack + slopeM, x0Geo + Lt * 0.22);
          const spillChs = [chBack, ...sampleCh.filter(c => c > chBack + 1e-4 && c < chToe - 1e-4), chToe];
          const spillBot = spillChs.slice().reverse().map(c => `${px(c).toFixed(1)},${Math.max(yTop, py(bedFn(c))).toFixed(1)}`).join(" ");
          const spillP = `${dwBackX.toFixed(1)},${yTop.toFixed(1)} ${spillBot}`;
          s += `<polygon points="${spillP}" fill="var(--earth)" fill-opacity=".68"/>`;
          s += `<polygon points="${spillP}" fill="url(#dlBackfillHatch)"/>`;
        }
        s += `<rect x="${axL}" y="${(yTop - 3.5).toFixed(1)}" width="${Math.max(4, dwBackX - axL).toFixed(1)}" height="3.5" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.7"/>`;
        s += `<line x1="${axL}" y1="${yTop.toFixed(1)}" x2="${dwBackX.toFixed(1)}" y2="${yTop.toFixed(1)}" stroke="var(--sketch)" stroke-width="1.3"/>`;
      } else {
        const chs = [chBack, ...sampleCh.filter(c => c > chBack + 1e-4 && c < maxCh - 1e-4), maxCh];
        if (chs.some(c => py(bedFn(c)) > yTop + 0.5)) {
          const botRev = chs.slice().reverse().map(c => `${px(c).toFixed(1)},${Math.max(yTop, py(bedFn(c))).toFixed(1)}`).join(" ");
          const polyR = `${dwBackX.toFixed(1)},${yTop.toFixed(1)} ${axR},${yTop.toFixed(1)} ${botRev}`;
          s += `<polygon points="${polyR}" fill="var(--earth)" fill-opacity=".68"/>`;
          s += `<polygon points="${polyR}" fill="url(#dlBackfillHatch)"/>`;
        }
        if (a.abTypeHere === "spill") {
          const slopeM = clamp(Math.max(2, sl.frl_m - sl.gl_m) * 1.25, 3, Math.max(4, Lt * 0.16));
          const chToe = Math.max(chBack - slopeM, x0Geo + Lt * 0.78);
          const spillChs = [chToe, ...sampleCh.filter(c => c > chToe + 1e-4 && c < chBack - 1e-4), chBack];
          const spillBot = spillChs.slice().reverse().map(c => `${px(c).toFixed(1)},${Math.max(yTop, py(bedFn(c))).toFixed(1)}`).join(" ");
          const spillP = `${dwBackX.toFixed(1)},${yTop.toFixed(1)} ${spillBot}`;
          s += `<polygon points="${spillP}" fill="var(--earth)" fill-opacity=".68"/>`;
          s += `<polygon points="${spillP}" fill="url(#dlBackfillHatch)"/>`;
        }
        s += `<rect x="${dwBackX.toFixed(1)}" y="${(yTop - 3.5).toFixed(1)}" width="${Math.max(4, axR - dwBackX).toFixed(1)}" height="3.5" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.7"/>`;
        s += `<line x1="${dwBackX.toFixed(1)}" y1="${yTop.toFixed(1)}" x2="${axR}" y2="${yTop.toFixed(1)}" stroke="var(--sketch)" stroke-width="1.3"/>`;
      }
    });

    // Natural Ground Horizon Polyline
    s += `<polyline points="${gPathTop}" fill="none" stroke="var(--sketch)" stroke-width="1.6"/>`;

    // 4. Draw Abutments (Foundations -> Retaining/Return Wall -> Stem -> Cap -> Dirt Wall -> 3.5m Approach Slab -> Bearing!)
    abMeta.forEach(a => {
      const { sl, isLeft, cx, yTop, yBotDeck, abW, brgW, brgPx, abCapH, dwX, dwBackX, stemX, yCapTop, yStemTop, fRes } = a;
      const yJoin = fRes.topY;
      s += fRes.svg;

      // Return Wall or Approach Retaining Wall (clean ground-embedded geometry without inverted zig-zag polygon)
      const hasRW = P.rwType && P.rwType !== "none";
      const availBack = isLeft ? Math.max(0, dwBackX - (axL + 3)) : Math.max(0, (axR - 3) - dwBackX);
      if (availBack >= 8) {
        const retSpan = hasRW ? Math.min(availBack, clamp((P.rwLen || 20) * scX * 0.42, 22, 48)) : Math.min(availBack, 16);
        const rwOuterX = isLeft ? dwBackX - retSpan : dwBackX + retSpan;
        const rwXMin = Math.min(dwBackX, rwOuterX), rwXMax = Math.max(dwBackX, rwOuterX);
        const chOuter = chAtPx(rwOuterX);
        const yGroundOuter = Math.max(yTop + 6, py(bedFn(chOuter)));
        if (hasRW) {
          const rwFootH = 4.0, yWallTop = yTop + 0.5;
          const yWallBase = Math.min(yJoin, Math.max(yWallTop + 10, yGroundOuter + 5));
          s += `<rect x="${rwXMin.toFixed(1)}" y="${yWallTop.toFixed(1)}" width="${(rwXMax - rwXMin).toFixed(1)}" height="${Math.max(6, yWallBase - yWallTop).toFixed(1)}" fill="var(--concrete)" fill-opacity=".48" stroke="var(--sketch)" stroke-width="1"/>`;
          if (P.rwType === "re") {
            for (let g = 1; g <= 3; g++) {
              const yg = yWallTop + ((yWallBase - yWallTop) * g) / 4;
              s += `<line x1="${rwXMin.toFixed(1)}" y1="${yg.toFixed(1)}" x2="${rwXMax.toFixed(1)}" y2="${yg.toFixed(1)}" stroke="var(--amber)" stroke-width="0.95" stroke-dasharray="3 2"/>`;
            }
          }
          s += `<rect x="${(rwXMin - 1.5).toFixed(1)}" y="${yWallBase.toFixed(1)}" width="${(rwXMax - rwXMin + 3).toFixed(1)}" height="${rwFootH}" ${concS}/>`;
        } else if (a.abTypeHere === "spill") {
          // Spill-through abutments use compact stub cheek walls at cap level rather than full-height wing walls
          const wStub = Math.min(availBack, 9);
          const xStub = isLeft ? dwBackX - wStub : dwBackX;
          s += `<rect x="${xStub.toFixed(1)}" y="${yTop.toFixed(1)}" width="${wStub.toFixed(1)}" height="${Math.max(6, yStemTop - yTop).toFixed(1)}" fill="var(--concrete)" fill-opacity=".52" stroke="var(--sketch)" stroke-width="0.9"/>`;
        } else {
          // Clean trapezoidal Return/Wing wall anchored vertically onto shallow strip embedment (no awkward inward slant!)
          const rwInnerBotY = Math.min(yJoin, Math.max(yGroundOuter + 4, yStemTop + 8));
          const rwOuterTopY = Math.min(rwInnerBotY - 2, yTop + Math.max(4, (yGroundOuter - yTop) * 0.45));
          const rwOuterBotY = Math.min(rwInnerBotY, Math.max(rwOuterTopY + 3, yGroundOuter + 4));
          const midStepX = isLeft ? dwBackX - retSpan * 0.30 : dwBackX + retSpan * 0.30;
          s += `<polygon points="${dwBackX.toFixed(1)},${yTop.toFixed(1)} ${midStepX.toFixed(1)},${yTop.toFixed(1)} ${rwOuterX.toFixed(1)},${rwOuterTopY.toFixed(1)} ${rwOuterX.toFixed(1)},${rwOuterBotY.toFixed(1)} ${dwBackX.toFixed(1)},${rwInnerBotY.toFixed(1)}" fill="var(--concrete)" fill-opacity=".46" stroke="var(--sketch)" stroke-width="0.95"/>`;
        }
      }

      // Counterfort rib strictly inside backfill BELOW yStemTop seated flush on footing heel
      const stemH = Math.max(5, yJoin - yStemTop);
      if (a.abTypeHere === "counterfort") {
        const cfHeelX = isLeft ? Math.min(dwBackX, fRes.leftX + 3) : Math.max(dwBackX, fRes.rightX - 3);
        const cfFaceX = dwBackX;
        if (Math.abs(cfHeelX - cfFaceX) >= 3) {
          s += `<polygon points="${cfFaceX.toFixed(1)},${yStemTop.toFixed(1)} ${cfFaceX.toFixed(1)},${yJoin.toFixed(1)} ${cfHeelX.toFixed(1)},${yJoin.toFixed(1)}" fill="var(--concrete)" fill-opacity=".85" stroke="var(--sketch)" stroke-width="1"/>`;
        }
      }

      // Abutment Stem / Spill-Through Columns connecting 100% FLUSH to yJoin (fRes.topY)
      if (a.abTypeHere === "spill") {
        s += `<rect x="${(stemX + abW * 0.12).toFixed(1)}" y="${yStemTop.toFixed(1)}" width="${(abW * 0.28).toFixed(1)}" height="${stemH.toFixed(1)}" ${concS}/>`;
        s += `<rect x="${(stemX + abW * 0.60).toFixed(1)}" y="${yStemTop.toFixed(1)}" width="${(abW * 0.28).toFixed(1)}" height="${stemH.toFixed(1)}" ${concS}/>`;
      } else {
        s += `<rect x="${stemX.toFixed(1)}" y="${yStemTop.toFixed(1)}" width="${abW.toFixed(1)}" height="${stemH.toFixed(1)}" ${concS}/>`;
      }

      // Abutment Cap projecting cleanly under bearing + Dirt Wall monolithic on backfill face
      const capL = isLeft ? Math.min(dwBackX - 1, cx - brgW / 2 - 2) : Math.min(stemX - 1.5, cx - brgW / 2 - 2);
      const capR = isLeft ? Math.max(stemX + abW + 1.5, cx + brgW / 2 + 2) : Math.max(dwBackX + 1, cx + brgW / 2 + 2);
      s += `<rect x="${capL.toFixed(1)}" y="${yCapTop.toFixed(1)}" width="${Math.max(8, capR - capL).toFixed(1)}" height="${abCapH.toFixed(1)}" ${concS}/>`;
      s += `<rect x="${dwX.toFixed(1)}" y="${yTop.toFixed(1)}" width="${dwW.toFixed(1)}" height="${Math.max(4, yCapTop - yTop).toFixed(1)}" ${concS}/>`;

      // 3.5m RCC Approach Slab resting on Dirt Wall rear corbel bracket at FRL
      if (P.approachSlab !== false) {
        const apW = clamp(3.5 * scX, 11, 28), apX = isLeft ? dwBackX - apW : dwBackX;
        s += `<rect x="${apX.toFixed(1)}" y="${yTop.toFixed(1)}" width="${apW.toFixed(1)}" height="3.5" fill="var(--concrete)" stroke="var(--sketch)" stroke-width="1"/>`;
      }

      // Bearing centered AT support centerline px(xm) directly under girder end!
      s += `<rect x="${(cx - brgW / 2).toFixed(1)}" y="${yBotDeck.toFixed(1)}" width="${brgW.toFixed(1)}" height="${brgPx.toFixed(1)}" fill="var(--steelDark)" stroke="var(--sketch)" stroke-width="0.8"/>`;
      s += `<text x="${cx.toFixed(1)}" y="${axB + 13}" font-size="9" font-weight="800" text-anchor="middle" fill="var(--ink)">${escS(sl.name)}</text>`;
      if (sl.founding_rl_m != null) {
        const posTag = P.river && P.abutRiverAware !== false ? (sl.abut_outside_river ? " · Out" : " · In") : "";
        const flTxt = `FL ${f2d(sl.founding_rl_m)}${posTag}`;
        const flAnchor = isLeft ? "start" : "end";
        const flX = isLeft ? Math.max(axL + 2, cx - 26) : Math.min(axR - 2, cx + 26);
        s += `<text x="${flX.toFixed(1)}" y="${axB + 23}" font-size="7.6" font-weight="700" text-anchor="${flAnchor}" fill="${sl.abut_outside_river ? "#0f766e" : "#475569"}">${escS(flTxt)}</text>`;
      }
    });

    // 5. Intermediate Piers (Visually differentiated Multi-col / Single-col / Hammerhead / Solid Wall + K-249 Stepped-Seat Caps + flush foundations)
    const pierMeta = [];
    if (pier) {
      const shpEl = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {};
      const cwEl = String(shpEl.pier_wall_cutwater || "semicircular").toLowerCase();
      const pcEl = String(shpEl.pier_cap_profile || "curved").toLowerCase();
      const colCollarEl = shpEl.pier_col_collar !== false;
      for (let i = 1; i < nS; i++) {
        const sl = sls[i], xm = sl.chainage_m, p = (r.piers && r.piers[i - 1]) || pier, b = p.best;
        const ptype = p.ptype || P.pier || "multi";
        const dLeftDraw = spanDrawDepth(i - 1);
        const dRightDraw = spanDrawDepth(i);
        const yTopP = py(sl.frl_m);
        const yBotLeft = yTopP + Math.max(5, dLeftDraw * scY);
        const yBotRight = yTopP + Math.max(5, dRightDraw * scY);
        const yBotDeep = Math.max(yBotLeft, yBotRight);

        // Resolve K-249 per-pier seat levels (from supportLevels or fallback helper)
        const sofLM = sl.soffit_left_m != null ? Number(sl.soffit_left_m) : +(sl.frl_m - wcT - dLeftDraw).toFixed(3);
        const sofRM = sl.soffit_right_m != null ? Number(sl.soffit_right_m) : +(sl.frl_m - wcT - dRightDraw).toFixed(3);
        let zCapL = sl.z_cap_top_left_m != null ? Number(sl.z_cap_top_left_m) : +(sofLM - pedBrgH).toFixed(3);
        let zCapR = sl.z_cap_top_right_m != null ? Number(sl.z_cap_top_right_m) : +(sofRM - pedBrgH).toFixed(3);
        let isSteppedP = Boolean(sl.is_stepped_cap);
        let capStepM = sl.cap_step_m != null ? Number(sl.cap_step_m) : Math.abs(zCapL - zCapR);
        if (sl.z_cap_top_left_m == null && window.DLComponentShapes && typeof window.DLComponentShapes.resolvePierSeatGeom === "function") {
          const sg2 = window.DLComponentShapes.resolvePierSeatGeom(sofLM, sofRM, 0.14, 0.14, Math.max(0.15, pedBrgH - 0.14), shpEl.pier_cap_seat_mode, shpEl.pier_cap_step_threshold_mm);
          zCapL = sg2.z_cap_top_left_m;
          zCapR = sg2.z_cap_top_right_m;
          isSteppedP = sg2.is_stepped_cap;
          capStepM = sg2.cap_step_m;
        }
        const brgPx = clamp(0.18 * scY, 2.5, 4.2);
        const pedMinPx = clamp(Math.max(0.20, pedBrgH - 0.18) * scY, 2.4, 5.5);
        const yCapTopLow = yBotDeep + brgPx + pedMinPx;
        const stepVis = isSteppedP && !r.cont && Math.abs(yBotLeft - yBotRight) > 1.2;
        const yCapTopL = stepVis ? (yBotLeft + brgPx + pedMinPx) : yCapTopLow;
        const yCapTopR = stepVis ? (yBotRight + brgPx + pedMinPx) : yCapTopLow;
        const capH = ptype === "wall" ? clamp((p.capD || 0.85) * scY, 4.5, 9.5) : ptype === "hammer" ? clamp(1.6 * scY, 7, 15) : clamp((p.capD || 1.4) * scY, 5, 13);
        const pwBase = clamp((b?.d || 1.2) * scX, 6.5, 17);
        const pw = ptype === "wall" ? pwBase : ptype === "hammer" ? clamp(pwBase * 1.05, 7.5, 18) : pwBase;
        const cxP = px(xm);
        const yShaftTop = yCapTopLow + capH;
        const fRes = drawFound(xm, p.fnd, sl.gl_m, { isAbut: false, stemCenterPx: cxP, stemW: pw, foundingRl: sl.founding_rl_m, capTopRl: sl.cap_top_rl_m, minTopY: yShaftTop + 4 });
        s += fRes.svg;

        const capW = Math.min(fRes.w + 4, Math.max(pw + (ptype === "hammer" ? 12 : 7), clamp((b?.bc || 2.2) * scX, 14, 32)));
        const shaftH = Math.max(4, fRes.topY - yShaftTop);
        pierMeta.push({ cxP, leftX: Math.min(cxP - capW / 2, fRes.leftX), rightX: Math.max(cxP + capW / 2, fRes.rightX), shaftL: cxP - pw / 2, shaftR: cxP + pw / 2, fRes });

        // Draw Stepped or Level Pier Cap Polygon
        const xCapL = cxP - capW / 2, xCapR = cxP + capW / 2;
        if (stepVis) {
          if (pcEl !== "flat") {
            const yShL = Math.min(yShaftTop - 1.0, yCapTopL + capH * 0.45);
            const yShR = Math.min(yShaftTop - 1.0, yCapTopR + capH * 0.45);
            s += `<polygon points="${xCapL.toFixed(1)},${yCapTopL.toFixed(1)} ${cxP.toFixed(1)},${yCapTopL.toFixed(1)} ${cxP.toFixed(1)},${yCapTopR.toFixed(1)} ${xCapR.toFixed(1)},${yCapTopR.toFixed(1)} ${xCapR.toFixed(1)},${yShR.toFixed(1)} ${(cxP + pw / 2).toFixed(1)},${yShaftTop.toFixed(1)} ${(cxP - pw / 2).toFixed(1)},${yShaftTop.toFixed(1)} ${xCapL.toFixed(1)},${yShL.toFixed(1)}" ${concS}/>`;
          } else {
            s += `<polygon points="${xCapL.toFixed(1)},${yCapTopL.toFixed(1)} ${cxP.toFixed(1)},${yCapTopL.toFixed(1)} ${cxP.toFixed(1)},${yCapTopR.toFixed(1)} ${xCapR.toFixed(1)},${yCapTopR.toFixed(1)} ${xCapR.toFixed(1)},${yShaftTop.toFixed(1)} ${xCapL.toFixed(1)},${yShaftTop.toFixed(1)}" ${concS}/>`;
          }
          // Subtle step-riser vertical seam highlight
          s += `<line x1="${cxP.toFixed(1)}" y1="${Math.min(yCapTopL, yCapTopR).toFixed(1)}" x2="${cxP.toFixed(1)}" y2="${Math.max(yCapTopL, yCapTopR).toFixed(1)}" stroke="var(--amber, #b45309)" stroke-width="1.4"/>`;
        } else if (pcEl !== "flat") {
          const yShoulder = yCapTopLow + capH * 0.45;
          s += `<polygon points="${xCapL.toFixed(1)},${yCapTopLow.toFixed(1)} ${xCapR.toFixed(1)},${yCapTopLow.toFixed(1)} ${xCapR.toFixed(1)},${yShoulder.toFixed(1)} ${(cxP + pw / 2).toFixed(1)},${yShaftTop.toFixed(1)} ${(cxP - pw / 2).toFixed(1)},${yShaftTop.toFixed(1)} ${xCapL.toFixed(1)},${yShoulder.toFixed(1)}" ${concS}/>`;
        } else {
          s += `<rect x="${xCapL.toFixed(1)}" y="${yCapTopLow.toFixed(1)}" width="${capW.toFixed(1)}" height="${capH.toFixed(1)}" ${concS}/>`;
        }

        // Twin Pedestals + Bearings seated cleanly at BOTH soffit_left_m and soffit_right_m (0px air gap!)
        if (!r.cont) {
          const bwP = clamp(0.45 * scX, 4, 7.5);
          const xBrgL = cxP - ejGapPx / 2 - bwP - 0.5;
          const xBrgR = cxP + ejGapPx / 2 + 0.5;
          const pedHLpx = Math.max(1.2, yCapTopL - (yBotLeft + brgPx));
          const pedHRpx = Math.max(1.2, yCapTopR - (yBotRight + brgPx));
          s += `<rect x="${(xBrgL - 0.7).toFixed(1)}" y="${(yBotLeft + brgPx).toFixed(1)}" width="${(bwP + 1.4).toFixed(1)}" height="${pedHLpx.toFixed(1)}" ${concS}/>`;
          s += `<rect x="${(xBrgR - 0.7).toFixed(1)}" y="${(yBotRight + brgPx).toFixed(1)}" width="${(bwP + 1.4).toFixed(1)}" height="${pedHRpx.toFixed(1)}" ${concS}/>`;
          s += `<rect x="${xBrgL.toFixed(1)}" y="${yBotLeft.toFixed(1)}" width="${bwP.toFixed(1)}" height="${brgPx.toFixed(1)}" fill="var(--steelDark)" stroke="var(--sketch)" stroke-width="0.7"/>`;
          s += `<rect x="${xBrgR.toFixed(1)}" y="${yBotRight.toFixed(1)}" width="${bwP.toFixed(1)}" height="${brgPx.toFixed(1)}" fill="var(--steelDark)" stroke="var(--sketch)" stroke-width="0.7"/>`;
          if (stepVis && capStepM > 0.01) {
            const seatLbl = `L ${f2d(zCapL)} / R ${f2d(zCapR)}`;
            s += `<text x="${cxP.toFixed(1)}" y="${(yShaftTop + 9.5).toFixed(1)}" font-size="6.4" font-weight="800" text-anchor="middle" fill="#b45309" stroke="var(--panel)" stroke-width="2.2" paint-order="stroke">${escS(seatLbl)}</text>`;
          }
        } else {
          const bwP = clamp(0.65 * scX, 5.5, 10);
          const pedHCpx = Math.max(1.2, yCapTopLow - (yBotDeep + brgPx));
          s += `<rect x="${(cxP - bwP / 2 - 0.8).toFixed(1)}" y="${(yBotDeep + brgPx).toFixed(1)}" width="${(bwP + 1.6).toFixed(1)}" height="${pedHCpx.toFixed(1)}" ${concS}/>`;
          s += `<rect x="${(cxP - bwP / 2).toFixed(1)}" y="${yBotDeep.toFixed(1)}" width="${bwP.toFixed(1)}" height="${brgPx.toFixed(1)}" fill="var(--steelDark)" stroke="var(--sketch)" stroke-width="0.8"/>`;
        }
        s += `<rect x="${(cxP - pw / 2).toFixed(1)}" y="${yShaftTop.toFixed(1)}" width="${pw.toFixed(1)}" height="${shaftH.toFixed(1)}" ${concS}/>`;
        if (ptype === "wall") {
          if (cwEl === "pointed") {
            s += `<line x1="${cxP.toFixed(1)}" y1="${(yShaftTop + 1).toFixed(1)}" x2="${cxP.toFixed(1)}" y2="${(fRes.topY - 1).toFixed(1)}" stroke="var(--sketch)" stroke-opacity=".48" stroke-width="0.8" stroke-dasharray="2.5 2"/>`;
          }
        } else if (ptype === "multi") {
          s += `<line x1="${cxP.toFixed(1)}" y1="${(yShaftTop + 1).toFixed(1)}" x2="${cxP.toFixed(1)}" y2="${(fRes.topY - 1).toFixed(1)}" stroke="var(--sketch)" stroke-opacity=".42" stroke-width="0.8" stroke-dasharray="3 2"/>`;
          if (colCollarEl && shaftH > 10) {
            s += `<rect x="${(cxP - pw * 0.62).toFixed(1)}" y="${yShaftTop.toFixed(1)}" width="${(pw * 1.24).toFixed(1)}" height="2.4" ${concS}/>`;
            s += `<rect x="${(cxP - pw * 0.62).toFixed(1)}" y="${(fRes.topY - 2.4).toFixed(1)}" width="${(pw * 1.24).toFixed(1)}" height="2.4" ${concS}/>`;
          }
        } else if (ptype === "single" || ptype === "circ") {
          s += `<line x1="${(cxP - pw * 0.22).toFixed(1)}" y1="${(yShaftTop + 1).toFixed(1)}" x2="${(cxP - pw * 0.22).toFixed(1)}" y2="${(fRes.topY - 1).toFixed(1)}" stroke="var(--panel)" stroke-opacity=".48" stroke-width="1"/>`;
          if (colCollarEl && shaftH > 10) {
            s += `<rect x="${(cxP - pw * 0.62).toFixed(1)}" y="${yShaftTop.toFixed(1)}" width="${(pw * 1.24).toFixed(1)}" height="2.4" ${concS}/>`;
            s += `<rect x="${(cxP - pw * 0.62).toFixed(1)}" y="${(fRes.topY - 2.4).toFixed(1)}" width="${(pw * 1.24).toFixed(1)}" height="2.4" ${concS}/>`;
          }
        }
        const pKindBadge = ptype === "wall" ? "Wall" : ptype === "hammer" ? "Hammer" : (ptype === "single" || ptype === "circ") ? "1-Col" : `${p.nCol || P.pierCols || 2}-Col`;
        s += `<text x="${cxP.toFixed(1)}" y="${axB + 13}" font-size="8.6" font-weight="800" text-anchor="middle" fill="var(--ink)">${escS(sl.name)} (${pKindBadge})</text>`;
        if (sl.founding_rl_m != null) {
          const pTag = sl.is_manual_pier_h && sl.pier_shaft_h_m != null
            ? ` · H=${f1d(sl.pier_shaft_h_m)}m`
            : (sl.is_manual_depth ? " · Man" : "");
          const pFlTxt = `FL ${f2d(sl.founding_rl_m)}${pTag}`;
          const lblCol = sl.is_manual_pier_h ? "#0369a1" : (sl.is_manual_depth ? "#0f766e" : "#475569");
          s += `<text x="${cxP.toFixed(1)}" y="${axB + 23}" font-size="7.4" font-weight="700" text-anchor="middle" fill="${lblCol}">${escS(pFlTxt)}</text>`;
        }
      }
    }

    // 6. Superstructure Spans Seated Directly Over Support Bearings + Solid Shaded Crash Barrier Parapet!
    for (let i = 0; i < nS; i++) {
      const c1 = x0Geo + spanX[i], c2 = x0Geo + spanX[i + 1], stp = spanInfo[i].type || P.type;
      const spanLenI = spanX[i + 1] - spanX[i];
      const Di = spanDrawDepth(i);
      const cx1 = px(c1), cx2 = px(c2);
      const yC1 = py(sls[i].frl_m), yC2 = py(sls[i + 1].frl_m);
      const slope = (yC2 - yC1) / Math.max(1, cx2 - cx1);
      const gx1 = i === 0 ? cx1 - seatPx : cx1 + (r.cont ? 0 : ejGapPx / 2);
      const gx2 = i === nS - 1 ? cx2 + seatPx : cx2 - (r.cont ? 0 : ejGapPx / 2);
      const y1 = yC1 + (gx1 - cx1) * slope, y2 = yC2 + (gx2 - cx2) * slope;
      const dPx = Math.max(5, Di * scY);
      const parH = clamp(0.95 * scY, 3, 6);
      const isSt = STEEL_TYPES.includes(stp) || stp === "truss";

      // Solid shaded Crash Barrier parapet seated FLUSH on deck slab!
      s += `<polygon points="${gx1.toFixed(1)},${(y1 - parH).toFixed(1)} ${gx2.toFixed(1)},${(y2 - parH).toFixed(1)} ${gx2.toFixed(1)},${y2.toFixed(1)} ${gx1.toFixed(1)},${y1.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.9"/>`;

      if (stp === "truss") {
        const dsPx = clamp(((S && S.ds) || 0.22) * scY, 3.5, 5.5);
        const yAtX = xmLocal => yC1 + (px(c1 + xmLocal) - cx1) * slope;
        const useMembers = (S && S.type === "truss" && Array.isArray(S.members) && Math.abs((S._len || spanLenI) - spanLenI) < 0.5);
        const isThru = useMembers ? Boolean(S.through) : (P.tdeck !== "deck");
        if (isThru) {
          // Through Truss: deck floor + slab sits directly on bearings; truss follows deck slope cleanly!
          s += `<polygon points="${gx1.toFixed(1)},${y1.toFixed(1)} ${gx2.toFixed(1)},${y2.toFixed(1)} ${gx2.toFixed(1)},${(y2 + dPx).toFixed(1)} ${gx1.toFixed(1)},${(y1 + dPx).toFixed(1)}" ${concS}/>`;
          if (useMembers) {
            S.members.forEach(m => {
              const yA = yAtX(m.x1) + dPx - m.y1 * scY;
              const yB = yAtX(m.x2) + dPx - m.y2 * scY;
              s += `<line x1="${px(c1 + m.x1).toFixed(1)}" y1="${yA.toFixed(1)}" x2="${px(c1 + m.x2).toFixed(1)}" y2="${yB.toFixed(1)}" stroke="var(--steelDark)" stroke-width="${m.t === "top" || m.t === "bot" ? 2.6 : 1.5}"/>`;
            });
          } else {
            // Schematic sloped Warren through-truss when mixed inside Vary by span
            const hTrPx = clamp(Math.max(4.5, spanLenI * 0.12) * scY, 18, 48);
            const nPan = clamp(Math.round(spanLenI / 6), 4, 10);
            for (let k = 0; k < nPan; k++) {
              const xa = (spanLenI * k) / nPan, xb = (spanLenI * (k + 1)) / nPan, xm2 = (xa + xb) / 2;
              const yBa = yAtX(xa) + dPx, yBb = yAtX(xb) + dPx, yTm = yAtX(xm2) + dPx - hTrPx;
              s += `<line x1="${px(c1 + xa).toFixed(1)}" y1="${yBa.toFixed(1)}" x2="${px(c1 + xb).toFixed(1)}" y2="${yBb.toFixed(1)}" stroke="var(--steelDark)" stroke-width="2.2"/>`;
              s += `<line x1="${px(c1 + xa).toFixed(1)}" y1="${yBa.toFixed(1)}" x2="${px(c1 + xm2).toFixed(1)}" y2="${yTm.toFixed(1)}" stroke="var(--steelDark)" stroke-width="1.4"/>`;
              s += `<line x1="${px(c1 + xm2).toFixed(1)}" y1="${yTm.toFixed(1)}" x2="${px(c1 + xb).toFixed(1)}" y2="${yBb.toFixed(1)}" stroke="var(--steelDark)" stroke-width="1.4"/>`;
              if (k > 0) {
                const xmPrev = (spanLenI * (k - 0.5)) / nPan;
                s += `<line x1="${px(c1 + xmPrev).toFixed(1)}" y1="${(yAtX(xmPrev) + dPx - hTrPx).toFixed(1)}" x2="${px(c1 + xm2).toFixed(1)}" y2="${yTm.toFixed(1)}" stroke="var(--steelDark)" stroke-width="2.2"/>`;
              }
            }
          }
        } else {
          // Deck Truss: deck slab sits ON TOP of truss top chord; bottom chord rests directly ON bearings following slope!
          s += `<polygon points="${gx1.toFixed(1)},${y1.toFixed(1)} ${gx2.toFixed(1)},${y2.toFixed(1)} ${gx2.toFixed(1)},${(y2 + dsPx).toFixed(1)} ${gx1.toFixed(1)},${(y1 + dsPx).toFixed(1)}" ${concS}/>`;
          if (useMembers) {
            const hScale = (dPx - dsPx) / Math.max(1e-3, S.trussH || S.D || 1);
            S.members.forEach(m => {
              const yA = yAtX(m.x1) + dPx - m.y1 * hScale;
              const yB = yAtX(m.x2) + dPx - m.y2 * hScale;
              s += `<line x1="${px(c1 + m.x1).toFixed(1)}" y1="${yA.toFixed(1)}" x2="${px(c1 + m.x2).toFixed(1)}" y2="${yB.toFixed(1)}" stroke="var(--steelDark)" stroke-width="${m.t === "top" || m.t === "bot" ? 2.6 : 1.5}"/>`;
            });
          } else {
            const nPan = clamp(Math.round(spanLenI / 6), 4, 10);
            for (let k = 0; k < nPan; k++) {
              const xa = (spanLenI * k) / nPan, xb = (spanLenI * (k + 1)) / nPan, xm2 = (xa + xb) / 2;
              s += `<line x1="${px(c1 + xa).toFixed(1)}" y1="${(yAtX(xa) + dsPx).toFixed(1)}" x2="${px(c1 + xm2).toFixed(1)}" y2="${(yAtX(xm2) + dPx).toFixed(1)}" stroke="var(--steelDark)" stroke-width="1.4"/>`;
              s += `<line x1="${px(c1 + xm2).toFixed(1)}" y1="${(yAtX(xm2) + dPx).toFixed(1)}" x2="${px(c1 + xb).toFixed(1)}" y2="${(yAtX(xb) + dsPx).toFixed(1)}" stroke="var(--steelDark)" stroke-width="1.4"/>`;
            }
            s += `<line x1="${gx1.toFixed(1)}" y1="${(y1 + dPx).toFixed(1)}" x2="${gx2.toFixed(1)}" y2="${(y2 + dPx).toFixed(1)}" stroke="var(--steelDark)" stroke-width="2.2"/>`;
          }
        }
      } else if (isSt) {
        const dsPx = clamp(((S && S.ds) || 0.25) * scY, 2.8, 5.5);
        const tfPx = Math.max(1.5, dPx * 0.10), bfPx = Math.max(2.2, dPx * 0.14);
        // Deck slab on top
        s += `<polygon points="${gx1.toFixed(1)},${y1.toFixed(1)} ${gx2.toFixed(1)},${y2.toFixed(1)} ${gx2.toFixed(1)},${(y2 + dsPx).toFixed(1)} ${gx1.toFixed(1)},${(y1 + dsPx).toFixed(1)}" ${concS}/>`;
        // Steel web
        s += `<polygon points="${gx1.toFixed(1)},${(y1 + dsPx).toFixed(1)} ${gx2.toFixed(1)},${(y2 + dsPx).toFixed(1)} ${gx2.toFixed(1)},${(y2 + dPx).toFixed(1)} ${gx1.toFixed(1)},${(y1 + dPx).toFixed(1)}" fill="url(#dlSteelGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
        // Crisp Steel Top & Bottom Flanges
        s += `<polygon points="${gx1.toFixed(1)},${(y1 + dsPx).toFixed(1)} ${gx2.toFixed(1)},${(y2 + dsPx).toFixed(1)} ${gx2.toFixed(1)},${(y2 + dsPx + tfPx).toFixed(1)} ${gx1.toFixed(1)},${(y1 + dsPx + tfPx).toFixed(1)}" fill="var(--steelDark)" fill-opacity=".45"/>`;
        s += `<polygon points="${gx1.toFixed(1)},${(y1 + dPx - bfPx).toFixed(1)} ${gx2.toFixed(1)},${(y2 + dPx - bfPx).toFixed(1)} ${gx2.toFixed(1)},${(y2 + dPx).toFixed(1)} ${gx1.toFixed(1)},${(y1 + dPx).toFixed(1)}" fill="var(--steelDark)" fill-opacity=".65"/>`;
        // Bearing stiffeners directly aligned over support centerlines cx1 & cx2 + intermediate web stiffeners
        const drawStiff = (sx, strokeW, op) => {
          const sy = yC1 + (sx - cx1) * slope;
          s += `<line x1="${sx.toFixed(1)}" y1="${(sy + dsPx).toFixed(1)}" x2="${sx.toFixed(1)}" y2="${(sy + dPx).toFixed(1)}" stroke="var(--sketch)" stroke-opacity="${op}" stroke-width="${strokeW}"/>`;
        };
        drawStiff(cx1, 1.5, ".85");
        drawStiff(cx2, 1.5, ".85");
        const nStiff = clamp(Math.round((gx2 - gx1) / 22), 4, 18);
        for (let k = 1; k < nStiff; k++) drawStiff(gx1 + ((gx2 - gx1) * k) / nStiff, 0.85, ".45");
      } else {
        const dsPx = stp === "slab" ? 0 : clamp(((S && S.ds) || 0.22) * scY, 2.5, 5);
        s += `<polygon points="${gx1.toFixed(1)},${y1.toFixed(1)} ${gx2.toFixed(1)},${y2.toFixed(1)} ${gx2.toFixed(1)},${(y2 + dPx).toFixed(1)} ${gx1.toFixed(1)},${(y1 + dPx).toFixed(1)}" ${concS}/>`;
        if (dsPx > 0) {
          s += `<line x1="${gx1.toFixed(1)}" y1="${(y1 + dsPx).toFixed(1)}" x2="${gx2.toFixed(1)}" y2="${(y2 + dsPx).toFixed(1)}" stroke="var(--sketch)" stroke-opacity=".65" stroke-width="0.8"/>`;
        }
        if (stp === "psci") {
          s += `<line x1="${gx1.toFixed(1)}" y1="${(y1 + dPx * 0.78).toFixed(1)}" x2="${gx2.toFixed(1)}" y2="${(y2 + dPx * 0.78).toFixed(1)}" stroke="var(--sketch)" stroke-opacity=".55" stroke-width="0.8"/>`;
        }
        if (stp !== "slab") {
          [cx1, cx2].forEach(sx => {
            const sy = yC1 + (sx - cx1) * slope;
            s += `<line x1="${sx.toFixed(1)}" y1="${(sy + dsPx).toFixed(1)}" x2="${sx.toFixed(1)}" y2="${(sy + dPx).toFixed(1)}" stroke="var(--sketch)" stroke-opacity=".55" stroke-width="1"/>`;
          });
        }
      }
      // Top Span Dimension Line (shows per-span bridge type badge when Vary by span is active!)
      const spanDimLbl = P.typeMode === "vary"
        ? `${f1d(spanLenI)}m (${NICE_SPAN_TAG[stp] || stp})`
        : `${f1d(spanLenI)} m`;
      s += dimH(cx1, cx2, axT - 10, spanDimLbl);
    }

    // 7. True IRC:78 Horizontal Maximum Scour Levels (BUG 8: Crystal-clear Auto vs Manual HFL-datum d_sm & Hard Rock labels!)
    const hasPiersElev = nS > 1 && Boolean(pier);
    const scTrace = (scCtx && scCtx.scour_trace) || null;
    const isRockElev = Boolean((scCtx && scCtx.isRockBed) || (scTrace && scTrace.is_rock_bed));
    const dSmDisp = (scTrace && scTrace.d_sm != null) ? +scTrace.d_sm : (scCtx && scCtx.dSmEq != null ? +scCtx.dSmEq : (scCtx && scCtx.laceyDsm != null ? +scCtx.laceyDsm : null));
    const abMultDisp = (scTrace && scTrace.abut_mult != null) ? scTrace.abut_mult : (P.abutType === "spill" ? 2.0 : 1.27);
    const allAbDryElev = Boolean(sls.length >= 2 && sls[0].abut_outside_river && sls[sls.length - 1].abut_outside_river);
    if (P.river && isRockElev) {
      const yRockBed = clamp(py(scCtx && scCtx.deepestBed != null ? scCtx.deepestBed : bedBase), axT + 14, axB - 13);
      s += `<text x="${((axL + axR) / 2).toFixed(1)}" y="${clamp(yRockBed + 12, axT + 16, axB - 4).toFixed(1)}" font-size="7.6" font-weight="800" text-anchor="middle" fill="#0f766e" stroke="var(--earth)" stroke-width="2.4" paint-order="stroke">NON-SCOURABLE HARD ROCK BED (0.0 m SCOUR · IRC:78 Cl. 703.2.2.2)</text>`;
    } else if (P.river && effScourDraw > 0) {
      const sp = scCtx && scCtx.scourProfile;
      const zPierSc = (scCtx && scCtx.pierScourRL != null) ? scCtx.pierScourRL : pierScourZ;
      const zAbutSc = (scCtx && scCtx.abutScourRL != null) ? scCtx.abutScourRL : Math.max(zPierSc, zPierSc + 0.365 * effScourDraw);
      const yPierSc = clamp(py(zPierSc), axT + 14, axB - 13);
      const yAbutSc = clamp(py(zAbutSc), axT + 8, Math.max(axT + 8, yPierSc - 2));
      const isAutoSc = Boolean(sp && sp.mode === "auto");

      if (!hasPiersElev) {
        // Single-span bridge (0 piers): horizontal Abutment/Channel Scour line only — NO bogus PIER SCOUR dip!
        s += `<line x1="${axL}" y1="${yAbutSc.toFixed(1)}" x2="${axR}" y2="${yAbutSc.toFixed(1)}" stroke="var(--red)" stroke-width="1.5" stroke-dasharray="6 3"/>`;
        const midChPx = (abMeta[0].fRes.rightX + abMeta[1].fRes.leftX) / 2;
        const scSingleTxt = isAutoSc
          ? `ABUT / CHANNEL MSL ${f2d(zAbutSc)}m (${abMultDisp} d_sm · d_sm=${f2d(dSmDisp || 0)}m)`
          : `ABUT MSL ${f2d(zAbutSc)}m (-${f1d(effScourDraw)}m bed${dSmDisp != null ? ` · d_sm=${f2d(dSmDisp)}m` : ""})`;
        const scSingleY = clamp(yAbutSc + 11, axT + 14, axB - 3.5);
        s += `<text x="${clamp(midChPx, axL + 110, axR - 110).toFixed(1)}" y="${scSingleY.toFixed(1)}" font-size="7.8" font-weight="800" text-anchor="middle" fill="var(--red)" stroke="var(--earth)" stroke-width="2.6" paint-order="stroke">${escS(scSingleTxt)}</text>`;
      } else {
        let xBankL, xToeL, xToeR, xBankR;
        if (sp) {
          xBankL = clamp(px(sp.chBankL), axL + 6, axR - 20);
          xToeL = clamp(px(sp.chToeL), xBankL + 6, axR - 14);
          xToeR = clamp(px(sp.chToeR), xToeL + 10, axR - 8);
          xBankR = clamp(px(sp.chBankR), xToeR + 6, axR - 4);
        } else {
          xBankL = clamp(abMeta[0].fRes.rightX + 8, axL + 22, (axL + axR) * 0.34);
          xBankR = clamp(abMeta[1].fRes.leftX - 8, (axL + axR) * 0.66, axR - 22);
          const slopeDx = clamp(Math.abs(yPierSc - yAbutSc) * 1.8, 14, Math.max(18, (xBankR - xBankL) * 0.28));
          xToeL = Math.min((xBankL + xBankR) / 2 - 12, xBankL + slopeDx);
          xToeR = Math.max((xBankL + xBankR) / 2 + 12, xBankR - slopeDx);
        }

        // Faint full-width Pier Max Scour datum reference to Y-axis
        s += `<line x1="${axL}" y1="${yPierSc.toFixed(1)}" x2="${axR}" y2="${yPierSc.toFixed(1)}" stroke="var(--red)" stroke-opacity="0.30" stroke-width="0.9" stroke-dasharray="2 3"/>`;
        // Bold IRC:78 stepped-horizontal scour envelope
        const scEnvPts = `${axL},${yAbutSc.toFixed(1)} ${xBankL.toFixed(1)},${yAbutSc.toFixed(1)} ${xToeL.toFixed(1)},${yPierSc.toFixed(1)} ${xToeR.toFixed(1)},${yPierSc.toFixed(1)} ${xBankR.toFixed(1)},${yAbutSc.toFixed(1)} ${axR},${yAbutSc.toFixed(1)}`;
        s += `<polyline points="${scEnvPts}" fill="none" stroke="var(--red)" stroke-width="1.5" stroke-dasharray="6 3"/>`;

        // Collision-free PIER SCOUR RL label centered in the widest clear inter-pier bay (accounting for foundation widths!)
        const pierObs = pierMeta.map(pm => [pm.leftX - 3, pm.rightX + 3]).sort((a, b) => a[0] - b[0]);
        const bayGaps = [];
        let curL = xToeL;
        pierObs.forEach(([oL, oR]) => {
          if (oL > curL + 6 && oL <= xToeR) bayGaps.push([curL, Math.min(oL, xToeR)]);
          if (oR > curL) curL = Math.min(xToeR, oR);
        });
        if (xToeR > curL + 6) bayGaps.push([curL, xToeR]);
        const bestBay = bayGaps.length
          ? bayGaps.reduce((a, b) => ((b[1] - b[0]) > (a[1] - a[0]) ? b : a))
          : [xToeL, xToeR];
        const pierLblX = clamp((bestBay[0] + bestBay[1]) / 2, axL + 90, axR - 90);
        const pierLblY = clamp(yPierSc + 11, axT + 14, axB - 3.5);
        const pierLblTxt = isAutoSc
          ? `PIER MSL ${f2d(zPierSc)}m (2.0 d_sm · d_sm=${f2d(dSmDisp || 0)}m)`
          : `PIER MSL ${f2d(zPierSc)}m (-${f1d(effScourDraw)}m bed${dSmDisp != null ? ` · d_sm=${f2d(dSmDisp)}m` : ""})`;
        s += `<text x="${pierLblX.toFixed(1)}" y="${pierLblY.toFixed(1)}" font-size="7.6" font-weight="800" text-anchor="middle" fill="var(--red)" stroke="var(--earth)" stroke-width="2.6" paint-order="stroke">${escS(pierLblTxt)}</text>`;

        // Collision-free ABUT SCOUR RL label placed strictly in widest clear bank bay (hide/label Dry Bank if both abutments are outside river!)
        const abutLblTxt = allAbDryElev
          ? `CHANNEL BANK REF ${f2d(zAbutSc)}m (Abuts Dry Bank)`
          : (isAutoSc
              ? `ABUT MSL ${f2d(zAbutSc)}m (${abMultDisp} d_sm)`
              : `ABUT MSL ${f2d(zAbutSc)}m (${abMultDisp}×d_sm HFL)`);
        const firstPierL = pierMeta.length ? pierMeta[0].leftX - 4 : axR;
        const lastPierR = pierMeta.length ? pierMeta[pierMeta.length - 1].rightX + 4 : axL;
        const bankSlots = [
          { x1: axL + 4, x2: abMeta[0].fRes.leftX - 4, anchor: "start", xPos: axL + 5 },
          { x1: abMeta[0].fRes.rightX + 5, x2: Math.min(xBankL, firstPierL), anchor: "middle" },
          { x1: Math.max(xBankR, lastPierR), x2: abMeta[1].fRes.leftX - 5, anchor: "middle" },
          { x1: abMeta[1].fRes.rightX + 4, x2: axR - 4, anchor: "end", xPos: axR - 5 },
        ].filter(sl0 => sl0.x2 - sl0.x1 > 22);
        const bestBank = bankSlots.length
          ? bankSlots.reduce((a, b) => ((b.x2 - b.x1) > (a.x2 - a.x1) ? b : a))
          : { x1: axL + 4, x2: axL + 90, anchor: "start", xPos: axL + 5 };
        const abLblY = clamp(yAbutSc - 4.5, axT + 12, axB - 16);
        const abLblX = bestBank.xPos != null ? bestBank.xPos : clamp((bestBank.x1 + bestBank.x2) / 2, axL + 48, axR - 52);
        s += `<text x="${abLblX.toFixed(1)}" y="${abLblY.toFixed(1)}" font-size="7.1" font-weight="800" text-anchor="${bestBank.anchor}" fill="${allAbDryElev ? "var(--ink2)" : "var(--red)"}" stroke="var(--earth)" stroke-width="2.5" paint-order="stroke">${escS(abutLblTxt)}</text>`;
      }
    }
    if (P.river && scCtx && scCtx.hfl != null) {
      // Build exact clear inter-support bays between A1, P1..Pn, A2 so VC and HFL NEVER cross pier shafts!
      const bays = [];
      for (let i = 0; i < nS; i++) {
        const leftWall = i === 0 ? abMeta[0].stemX + abMeta[0].abW + 4 : (pierMeta[i - 1] ? pierMeta[i - 1].shaftR + 5 : px(x0Geo + spanX[i]) + 8);
        const rightWall = i === nS - 1 ? abMeta[1].stemX - 4 : (pierMeta[i] ? pierMeta[i].shaftL - 5 : px(x0Geo + spanX[i + 1]) - 8);
        const spA = x0Geo + spanX[i], spB = x0Geo + spanX[i + 1];
        const midChI = (spA + spB) / 2;
        const bedMid = bedFn(midChI);
        const isWetBay = bedMid < scCtx.hfl - 0.1;
        bays.push({ i, leftWall, rightWall, wPx: Math.max(0, rightWall - leftWall), spA, spB, midChI, isWetBay });
      }
      const wetBays = bays.filter(b => b.isWetBay && b.wPx > 24);
      const candBays = wetBays.length ? wetBays : bays;
      const waterMid = (scCtx.waterLeftCh != null && scCtx.waterRightCh != null)
        ? (scCtx.waterLeftCh + scCtx.waterRightCh) / 2
        : (x0Geo + Lt * 0.5);
      const vcBay = candBays.reduce((best, cur) => (Math.abs(cur.midChI - waterMid) < Math.abs(best.midChI - waterMid) ? cur : best), candBays[0]);
      // HYD-04: Measure VC from true girder soffit (including wearing coat) down to Design HFL (HFL + afflux)
      const hydRes = r.hydraulics_resolved || null;
      const wcT = (scCtx && scCtx.wcUsed != null && Number.isFinite(Number(scCtx.wcUsed)))
        ? Number(scCtx.wcUsed)
        : ((P && P.midasWcMm != null && Number.isFinite(Number(P.midasWcMm))) ? Number(P.midasWcMm) / 1000 : 0.065);
      const slVc = sls[vcBay.i];
      const soffitZ = (slVc && slVc.soffit_m != null && Number.isFinite(Number(slVc.soffit_m)))
        ? Number(slVc.soffit_m)
        : (slVc.frl_m - D - wcT);
      const affluxVal = (hydRes && hydRes.afflux_m != null && Number.isFinite(Number(hydRes.afflux_m)))
        ? Number(hydRes.afflux_m)
        : (scCtx && scCtx.afflux != null && Number.isFinite(Number(scCtx.afflux)) ? Number(scCtx.afflux) : 0);
      const designHfl = (hydRes && hydRes.design_hfl_rl_m != null && Number.isFinite(Number(hydRes.design_hfl_rl_m)))
        ? Number(hydRes.design_hfl_rl_m)
        : (Number(scCtx.hfl) + Math.max(0, affluxVal));
      const ySof = py(soffitZ), yW = py(scCtx.hfl), yDesignHfl = py(designHfl);
      const vcValM = (hydRes && hydRes.avail_vc_m != null && Number.isFinite(Number(hydRes.avail_vc_m)))
        ? Number(hydRes.avail_vc_m)
        : (scCtx.availVC != null && Number.isFinite(Number(scCtx.availVC))
            ? Number(scCtx.availVC)
            : +(soffitZ - designHfl).toFixed(2));
      const reqVcM = (hydRes && hydRes.req_vc_m != null && Number.isFinite(Number(hydRes.req_vc_m)))
        ? Number(hydRes.req_vc_m)
        : scCtx.reqVC;
      const vcOk = vcValM == null || reqVcM == null || vcValM >= reqVcM;
      const xVcPx = clamp(vcBay.leftWall + vcBay.wPx * (candBays.length >= 2 ? 0.32 : 0.36), vcBay.leftWall + 6, Math.max(vcBay.leftWall + 8, vcBay.rightWall - 46));
      if (yDesignHfl > ySof + 6) {
        s += dimV(xVcPx, ySof, yDesignHfl, `VC ${vcValM != null ? f2d(vcValM) + "m" : "OK"}`, "r", vcOk ? "var(--green)" : "var(--red)");
      } else if (vcValM != null) {
        s += `<text x="${(xVcPx + 4).toFixed(1)}" y="${(ySof + 9).toFixed(1)}" font-size="8.6" font-weight="800" text-anchor="start" fill="${vcOk ? "var(--green)" : "var(--red)"}" stroke="var(--panel)" stroke-width="2.6" paint-order="stroke">VC ${f2d(vcValM)}m</text>`;
      }
      // Place HFL triangle in a different wet bay if available (with >=76px room), or cleanly separated right/left inside vcBay!
      const otherWet = candBays.filter(b => b.i !== vcBay.i && b.wPx >= 76);
      let hflBay = otherWet.length
        ? otherWet.reduce((a, b) => (b.wPx > a.wPx ? b : a))
        : vcBay;
      let xHflPx;
      if (hflBay.i !== vcBay.i) {
        xHflPx = clamp(hflBay.leftWall + 14, hflBay.leftWall + 8, Math.max(hflBay.leftWall + 8, hflBay.rightWall - 68));
      } else {
        const rightRoom = vcBay.rightWall - (xVcPx + 58);
        xHflPx = rightRoom >= 68
          ? (xVcPx + 62)
          : clamp(vcBay.leftWall + 10, axL + 60, Math.max(axL + 60, vcBay.rightWall - 68));
      }
      const bedDeepRef = (scCtx && scCtx.deepestBed != null) ? scCtx.deepestBed : bedBase;
      if (yW < py(bedDeepRef) - 4) {
        s += waterTriangle(clamp(xHflPx, axL + 58, axR - 86), yW, `HFL ${f2d(scCtx.hfl)} m`);
      }
    }

    // Direct Road Level (FRL) datum callout on left approach road
    const frlTriX = axL + 10;
    const frlTriY = clamp(abMeta[0].yTop - 3.5, axT + 12, axB - 10);
    const frlLbl = pts ? `FRL ${f2d(sls[0].frl_m)} m` : `FRL +${f2d(sls[0].frl_m)} m`;
    s += `<g><polygon points="${(frlTriX - 4).toFixed(1)},${(frlTriY - 6).toFixed(1)} ${(frlTriX + 4).toFixed(1)},${(frlTriY - 6).toFixed(1)} ${frlTriX.toFixed(1)},${frlTriY.toFixed(1)}" fill="var(--ink)"/><text x="${(frlTriX + 7).toFixed(1)}" y="${(frlTriY - 1).toFixed(1)}" font-size="8.2" font-weight="800" text-anchor="start" fill="var(--ink)" stroke="var(--panel)" stroke-width="2.6" paint-order="stroke">${escS(frlLbl)}</text></g>`;

    // 8. Right Typical Cross-Section & Bottom Summary Legend
    const minFrl = Math.min(...allFRL), maxFrl = Math.max(...allFRL);
    const frlDisp = Math.abs(maxFrl - minFrl) > 0.01 ? `${f2d(minFrl)}–${f2d(maxFrl)}` : f2d(minFrl);
    const scLblFooter = !hasPiersElev
      ? (scCtx && scCtx.abutScourRL != null ? `<tspan fill="var(--red)" font-weight="700">Abut Scour (${scCtx.scourModeEff === "auto" ? "IRC:78 Auto" : "Manual"}):</tspan> ${f2d(scCtx.abutScourRL)} m` : `<tspan fill="var(--red)" font-weight="700">Scour:</tspan> ${f1d(effScourDraw)} m`)
      : (scCtx && scCtx.pierScourRL != null ? `<tspan fill="var(--red)" font-weight="700">Pier/Abut Scour (${scCtx.scourModeEff === "auto" ? "IRC:78 Auto" : "Manual"}):</tspan> ${f2d(scCtx.pierScourRL)} / ${f2d(scCtx.abutScourRL)} m` : `<tspan fill="var(--red)" font-weight="700">Scour:</tspan> ${f1d(effScourDraw)} m`);
    const pFoundLbl = niceFoundName(P.foundPier || P.found, pier ? pier.fnd : null);
    const aFoundLbl = niceFoundName(P.foundAbut || P.found, ab ? ab.f : null);
    s += drawCrossSectionPanel(r, 748, 34, 358, 338);
    s += `<rect x="16" y="378" width="1088" height="22" rx="4" fill="var(--paper)" stroke="var(--line2)"/>`;
    s += `<text x="26" y="393" font-size="9" fill="var(--ink2)">` +
      `<tspan fill="var(--ink)" font-weight="700">FRL:</tspan> ${frlDisp} m  |  ` +
      `${P.river && scCtx && scCtx.hfl != null ? `<tspan fill="#0369a1" font-weight="700">HFL:</tspan> ${f2d(scCtx.hfl)} m  |  ${scLblFooter}  |  ` : ""}` +
      `<tspan fill="var(--ink)" font-weight="700">Deck:</tspan> ${f2d(P.W)} m (${P.lanes}L${P.foot ? "+" + P.foot + "F" : ""})  |  ` +
      `<tspan fill="var(--ink)" font-weight="700">Found:</tspan> ${hasPiersElev ? `Pier ${escS(pFoundLbl)} / Abut ${escS(aFoundLbl)}` : `Abut ${escS(aFoundLbl)}`}` +
      `</text>`;
    return s;
  }

  // ---------- Long-Span Bridges (Cable-Stayed, Extradosed, Suspension, Steel Tied Arch) ----------
  function proSketchLong(r) {
    if (r.P.type === "boxb") return proSketchBox(r);
    setHeroViewBox("0 0 1120 410");
    const { P, sk, S } = r, t = P.type;
    const Lm = Number.isFinite(sk && sk.Lm) && sk.Lm > 0 ? sk.Lm : Math.max(40, P.main || 150);
    const Ls = Number.isFinite(sk && sk.Ls) && sk.Ls >= 0 ? sk.Ls : (t === "arch" ? 0 : Lm * 0.42);
    const Lt = Number.isFinite(sk && sk.Lt) && sk.Lt > 0 ? sk.Lt : (Lm + 2 * Ls);
    const H = (r.siteCtx && r.siteCtx.isSurvey && Number.isFinite(r.siteCtx.maxPierH)) ? r.siteCtx.maxPierH : (Number.isFinite(P.H) && P.H > 0 ? P.H : 8);
    const Dd = t === "arch"
      ? (((sk && sk.ds) || 0.22) + Math.max(1.1, (P.Wc || 7.5) * 0.12))
      : Math.max((sk && sk.Dd) || (S && S.D) || 2.0, 1.4);
    const hTopRaw = t === "susp" ? (sk && sk.Ht) : t === "arch" ? (sk && sk.f) : (sk && sk.hp);
    const hTop = Number.isFinite(hTopRaw) && hTopRaw > 0 ? hTopRaw : Math.max(12, Lm * 0.18);
    const axL = 52, axR = 734, axT = 46, axB = 342;
    const marM = Math.max(16, Lt * 0.08);
    const scX = (axR - axL) / (Lt + 2 * marM), x0 = axL + marM * scX, X = m => x0 + m * scX;
    // Balanced vertical scale: keep above-deck tower/arch clear AND below-deck river channel readable (26..64px)
    const chDepthPx = clamp(H * 3.2, 28, 62);
    const availAbove = 176;
    const scV = Math.min(availAbove / Math.max(8, hTop + Dd + 2), 4.0);
    const dPx = clamp(Dd * scV, 5.5, 13);
    const yDeck = axT + 14 + Math.max(95, hTop * scV + 20);
    const yGround = Math.min(axB - 48, yDeck + chDepthPx);
    const concS = `fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"`, ink = "var(--steelDark)";

    let s = svgDefs();
    s += `<rect x="2" y="2" width="1116" height="406" rx="8" fill="none" stroke="var(--line)" stroke-width="1.2"/>`;
    s += `<text x="16" y="22" font-size="11.2" font-weight="800" fill="var(--ink)">GENERAL ARRANGEMENT ELEVATION — LONG-SPAN ${escS(TYPES[t]?.label || t).toUpperCase()}</text>`;
    s += `<text x="${axR}" y="22" font-size="9.2" text-anchor="end" fill="var(--ink2)">Main Span ${f0d(Lm)} m · Total ${f0d(Lt)} m</text>`;
    s += `<rect x="${axL}" y="${axT}" width="${axR - axL}" height="${axB - axT}" fill="none" stroke="var(--line2)"/>`;

    // Water + Natural Ground Depression under river + Embankment Backfill behind A1 & A2
    const yBedDeep = P.river ? Math.min(axB - 32, yGround + 12) : yGround;
    const wl = P.river ? Math.max(yDeck + dPx + 8, yGround - 8) : yGround;
    if (P.river) {
      s += `<rect x="${axL}" y="${wl.toFixed(1)}" width="${axR - axL}" height="${Math.max(4, yBedDeep - wl).toFixed(1)}" fill="url(#dlWaterGrad)"/>`;
      s += `<line x1="${axL}" y1="${wl.toFixed(1)}" x2="${axR}" y2="${wl.toFixed(1)}" stroke="#0284c7" stroke-width="1.2" stroke-dasharray="5 3"/>`;
    }
    const bedPoly = P.river
      ? `${axL},${yGround} ${X(0)},${yGround} ${X(Lt * 0.18)},${yBedDeep} ${X(Lt * 0.82)},${yBedDeep} ${X(Lt)},${yGround} ${axR},${yGround}`
      : `${axL},${yGround} ${axR},${yGround}`;
    s += `<polygon points="${axL},${axB} ${bedPoly} ${axR},${axB}" fill="var(--earth)"/>`;
    s += `<polygon points="${axL},${axB} ${bedPoly} ${axR},${axB}" fill="url(#dlEarthHatch)"/>`;
    // Approach embankments behind A1 & A2 up to yDeck
    s += `<polygon points="${axL},${yDeck} ${X(0)},${yDeck} ${X(0)},${yGround} ${axL},${yGround}" fill="var(--earth)" fill-opacity=".72"/>`;
    s += `<polygon points="${axL},${yDeck} ${X(0)},${yDeck} ${X(0)},${yGround} ${axL},${yGround}" fill="url(#dlBackfillHatch)"/>`;
    s += `<polygon points="${X(Lt)},${yDeck} ${axR},${yDeck} ${axR},${yGround} ${X(Lt)},${yGround}" fill="var(--earth)" fill-opacity=".72"/>`;
    s += `<polygon points="${X(Lt)},${yDeck} ${axR},${yDeck} ${axR},${yGround} ${X(Lt)},${yGround}" fill="url(#dlBackfillHatch)"/>`;
    s += `<polyline points="${bedPoly}" fill="none" stroke="var(--sketch)" stroke-width="1.5"/>`;

    const effScL = (r.siteCtx && r.siteCtx.effScour != null) ? r.siteCtx.effScour : (+P.scour || 0);
    const yScour = Math.min(axB - 14, yBedDeep + 12);
    const yScBank = P.river && effScL > 0 ? Math.min(axB - 20, yGround + 9) : yGround;

    // [#9] End Abutments & Tower Foundations Driven by ACTUAL r.ab.f & r.towerFound / r.tower.f (open/raft/pile/well, count, dia, length)!
    const fAbLong = (r.ab && r.ab.f) || (sk.ab && sk.ab.f) || null;
    const fTwLong = r.towerFound || sk.towerFound || (r.tower && r.tower.f) || null;
    const drawLongFoundUnit = (cxF, yCapTop, fObj, stemL, stemR, isAbutL) => {
      const f = fObj || { kind: isAbutL ? "open" : "pile", B: 5, tf: 1.2, Dp: 1.2, ny: 2, nx: 3, n: 6, Ltot: 18, tc: 1.8 };
      const kindL = f.kind || (isAbutL ? "open" : "pile");
      if (kindL === "well") {
        const dW = f.D || 6, nW = Math.max(1, Math.round(f.nW || 1));
        const wPx = clamp(Math.max(dW * scX, (stemR - stemL) + 8), 14, 38);
        const capW = Math.max(wPx + 4, clamp((f.capB || (dW + 1)) * scX, 18, 44));
        const cH = clamp((f.capT || 1.8) * scV, 5.5, 11);
        const rawBot = yCapTop + cH + Math.max(6, (f.Df || 16) * scV);
        const trunc = rawBot > axB - 3.5;
        const wLen = clamp(Math.min(rawBot, axB - 3.5) - (yCapTop + cH), 10, Math.max(10, axB - yCapTop - cH - 3.5));
        const wIn = clamp(wPx * ((f.di || Math.max(2, dW - 1.5)) / Math.max(1, dW)), 4, wPx - 4);
        s += `<rect x="${(cxF - capW / 2).toFixed(1)}" y="${yCapTop.toFixed(1)}" width="${capW.toFixed(1)}" height="${cH.toFixed(1)}" ${concS}/>`;
        s += drawWellShaftSVG(cxF, yCapTop + cH, wPx, wIn, wLen, trunc);
        if (nW >= 2) {
          s += `<text x="${cxF.toFixed(1)}" y="${(yCapTop + cH + wLen * 0.5).toFixed(1)}" font-size="6.4" font-weight="800" text-anchor="middle" fill="var(--ink)" stroke="var(--panel)" stroke-width="2" paint-order="stroke">${nW}×Ø${f1d(dW)}</text>`;
        }
        if (trunc) {
          s += `<text x="${cxF.toFixed(1)}" y="${(yCapTop + cH + wLen - 4.5).toFixed(1)}" font-size="6.2" font-weight="800" text-anchor="middle" fill="var(--ink)" stroke="var(--panel)" stroke-width="2" paint-order="stroke">Df=${f1d(f.Df || 16)}m</text>`;
        }
      } else if (kindL === "open" || kindL === "raft") {
        const bM = f.B || 6, tfM = f.tf || 1.4;
        const fW = clamp(Math.max(bM * scX, (stemR - stemL) + 10), 18, 46);
        const fH = clamp(tfM * scV, 6.5, 12);
        const fxL = cxF - fW / 2, fxR = cxF + fW / 2;
        s += drawFootingProfileSVG(fxL, fxR, yCapTop, fH, stemL, stemR, concS);
        s += `<rect x="${(fxL - 1.5).toFixed(1)}" y="${(yCapTop + fH).toFixed(1)}" width="${(fW + 3).toFixed(1)}" height="2.4" fill="var(--line)" stroke="var(--sketch)" stroke-width="0.5"/>`;
      } else {
        const dpM = f.Dp || 1.2;
        const npLong = clamp(Math.round(isAbutL ? (f.ny || 2) : Math.min(f.nx || 3, f.ny || 3)), 1, 6);
        const capLongM = isAbutL ? (f.Ly || 5) : Math.min(f.Lx || 10, f.Ly || 10);
        const cW = clamp(Math.max(capLongM * scX, (stemR - stemL) + 10), 18, 48);
        const cH = clamp((f.tc || 1.8) * scV, 6, 11);
        const xCL = cxF - cW / 2, xCR = cxF + cW / 2;
        const shaftM = f.Ltot != null ? Math.max(3, f.Ltot - 0.5) : ((f.Ls || 0) + (f.Le || 16));
        const rawBot = yCapTop + cH + shaftM * scV;
        const trunc = rawBot > axB - 3.5;
        const pH = clamp(Math.min(rawBot, axB - 3.5) - (yCapTop + cH), 10, Math.max(10, axB - yCapTop - cH - 3.5));
        const pW = clamp(Math.max(dpM * scX, 2.6 + dpM * 1.1), 2.8, Math.min(6.5, (cW - 4) / Math.max(1, npLong * 1.25)));
        s += `<rect x="${xCL.toFixed(1)}" y="${yCapTop.toFixed(1)}" width="${cW.toFixed(1)}" height="${cH.toFixed(1)}" ${concS}/>`;
        const spansP = [];
        for (let i = 0; i < npLong; i++) {
          const xp = npLong === 1 ? (cxF - pW / 2) : (xCL + 2.5 + ((cW - 5 - pW) * i) / (npLong - 1));
          spansP.push([xp, xp + pW]);
          s += `<rect x="${xp.toFixed(1)}" y="${(yCapTop + cH).toFixed(1)}" width="${pW.toFixed(1)}" height="${pH.toFixed(1)}" fill="var(--concrete)" stroke="var(--sketch)" stroke-width="0.8"/>`;
        }
        s += drawPccBetweenPiles(xCL - 1.5, xCR + 1.5, yCapTop + cH, 2.0, spansP);
        if (trunc) {
          s += drawBreakZigZag(xCL + 1, xCR - 1, yCapTop + cH + pH);
          s += `<text x="${cxF.toFixed(1)}" y="${(yCapTop + cH + pH - 4.2).toFixed(1)}" font-size="6.1" font-weight="800" text-anchor="middle" fill="var(--ink)" stroke="var(--panel)" stroke-width="2" paint-order="stroke">L=${f1d(shaftM)}m</text>`;
        }
      }
    };

    const yFndTop = Math.min(axB - 24, yBedDeep + 6);
    const yAbFoot = P.river && effScL > 0 ? Math.min(axB - 20, yScBank + 4) : (yGround + 5);
    const drawEndAbut = (xPx, isL, lbl) => {
      const abW = 9, dwW = 3.5, brgH = 3.5;
      const dx = isL ? xPx - 3 - dwW : xPx + 3;
      const sx = isL ? dx : dx - abW + dwW;
      const stemCxL = sx + abW / 2;
      const fxC = isL ? stemCxL - 2.5 : stemCxL + 2.5;
      drawLongFoundUnit(fxC, yAbFoot, fAbLong, sx, sx + abW, true);
      s += `<rect x="${sx.toFixed(1)}" y="${(yDeck + dPx + brgH).toFixed(1)}" width="${abW}" height="${Math.max(4, yAbFoot - yDeck - dPx - brgH).toFixed(1)}" ${concS}/>`;
      s += `<rect x="${dx.toFixed(1)}" y="${yDeck}" width="${dwW}" height="${(dPx + brgH).toFixed(1)}" ${concS}/>`;
      s += `<rect x="${(xPx - 3.5).toFixed(1)}" y="${(yDeck + dPx).toFixed(1)}" width="7" height="${brgH}" fill="var(--steelDark)" stroke="var(--sketch)" stroke-width="0.6"/>`;
      if (P.approachSlab !== false) {
        s += `<rect x="${(isL ? dx - 16 : dx + dwW).toFixed(1)}" y="${yDeck}" width="16" height="3.2" fill="var(--concrete)" stroke="var(--sketch)" stroke-width="0.9"/>`;
      }
      s += `<text x="${xPx.toFixed(1)}" y="${axB + 14}" font-size="9" font-weight="800" text-anchor="middle" fill="var(--ink)">${lbl}</text>`;
    };
    const tw = Math.max((sk.tower ? sk.tower.bl : 4) * scX, 7);
    const drawTowerFnd = (cxT, lbl) => {
      drawLongFoundUnit(cxT, yFndTop, fTwLong, cxT - tw / 2, cxT + tw / 2, false);
      s += `<text x="${cxT.toFixed(1)}" y="${axB + 14}" font-size="9" font-weight="800" text-anchor="middle" fill="var(--ink)">${lbl}</text>`;
    };

    const xT1 = Ls, xT2 = Ls + Lm;
    const deckG1 = X(0) - 3, deckG2 = X(Lt) + 3;
    const parH = 3.5;
    const parapetEl = `<rect x="${deckG1.toFixed(1)}" y="${(yDeck - parH).toFixed(1)}" width="${(deckG2 - deckG1).toFixed(1)}" height="${parH}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.8"/>`;
    const deckEl = `<rect x="${deckG1.toFixed(1)}" y="${yDeck}" width="${(deckG2 - deckG1).toFixed(1)}" height="${dPx.toFixed(1)}" fill="${(t === "cs" && P.csDeck !== "comp") || t === "extra" ? "url(#dlConcGrad)" : "url(#dlSteelGrad)"}" stroke="var(--sketch)" stroke-width="1.2"/>`;

    if (t === "cs" || t === "extra") {
      [xT1, xT2].forEach((xT, k) => {
        drawTowerFnd(X(xT), "P" + (k + 1));
        s += `<rect x="${(X(xT) - tw / 2).toFixed(1)}" y="${(yDeck - sk.hp * scV).toFixed(1)}" width="${tw.toFixed(1)}" height="${Math.max(10, yFndTop - (yDeck - sk.hp * scV)).toFixed(1)}" ${concS}/>`;
        (sk.stays || []).forEach(g => {
          const dirMain = k === 0 ? 1 : -1, dx = g.side === "main" ? dirMain * g.x : -dirMain * g.x;
          s += `<line x1="${X(xT).toFixed(1)}" y1="${(yDeck - g.h * scV).toFixed(1)}" x2="${X(xT + dx).toFixed(1)}" y2="${yDeck}" stroke="${ink}" stroke-width="1"/>`;
        });
      });
      drawEndAbut(X(0), true, "A1"); drawEndAbut(X(Lt), false, "A2");
      s += parapetEl + deckEl;
    } else if (t === "susp") {
      const yTop = yDeck - sk.Ht * scV;
      [xT1, xT2].forEach((xT, k) => {
        drawTowerFnd(X(xT), "P" + (k + 1));
        s += `<rect x="${(X(xT) - tw / 2).toFixed(1)}" y="${yTop.toFixed(1)}" width="${tw.toFixed(1)}" height="${Math.max(10, yFndTop - yTop).toFixed(1)}" ${concS}/>`;
      });
      drawEndAbut(X(0), true, "A1"); drawEndAbut(X(Lt), false, "A2");
      s += parapetEl + deckEl;
      let d = `M ${X(0).toFixed(1)} ${yDeck} L ${X(xT1).toFixed(1)} ${yTop.toFixed(1)} `;
      for (let i = 1; i <= 50; i++) { const u = i / 50; d += `L ${X(xT1 + Lm * u).toFixed(1)} ${(yTop + 4 * sk.f * scV * u * (1 - u)).toFixed(1)} `; }
      d += `L ${X(Lt).toFixed(1)} ${yDeck}`;
      s += `<path d="${d}" fill="none" stroke="${ink}" stroke-width="2.2"/>`;
      for (let i = 1; i <= Math.min(sk.nH || 20, 40); i++) { const u = i / (Math.min(sk.nH || 20, 40) + 1); s += `<line x1="${X(xT1 + Lm * u).toFixed(1)}" y1="${(yTop + 4 * sk.f * scV * u * (1 - u)).toFixed(1)}" x2="${X(xT1 + Lm * u).toFixed(1)}" y2="${yDeck}" stroke="${ink}" stroke-width="0.7"/>`; }
    } else {
      drawEndAbut(X(0), true, "A1"); drawEndAbut(X(Lt), false, "A2");
      s += parapetEl + deckEl;
      let d = "";
      for (let i = 0; i <= 50; i++) { const u = i / 50; d += (i ? "L" : "M") + ` ${X(Lt * u).toFixed(1)} ${(yDeck - 4 * sk.f * scV * u * (1 - u)).toFixed(1)} `; }
      s += `<path d="${d}" fill="none" stroke="${ink}" stroke-width="3.2"/>`;
      for (let i = 1; i <= 18; i++) { const u = i / 19; s += `<line x1="${X(Lt * u).toFixed(1)}" y1="${(yDeck - 4 * sk.f * scV * u * (1 - u)).toFixed(1)}" x2="${X(Lt * u).toFixed(1)}" y2="${yDeck}" stroke="${ink}" stroke-width="0.8"/>`; }
    }

    const scCtxL = r.siteCtx;
    if (P.river) {
      const hflTxtL = (scCtxL && scCtxL.isSurvey && scCtxL.hfl != null) ? `HFL ${f2d(scCtxL.hfl)} m` : "HFL";
      s += waterTriangle(X(Lt * 0.50), wl, hflTxtL);
    }
    if (P.river && effScL > 0 && !(scCtxL && scCtxL.isRockBed)) {
      const isArchNoPier = t === "arch";
      const dSmL = scCtxL && (scCtxL.dSmEq ?? scCtxL.laceyDsm);
      const abMultL = P.abutType === "spill" ? 2.0 : 1.27;
      const scLongPts = isArchNoPier
        ? `${axL},${yScBank.toFixed(1)} ${axR},${yScBank.toFixed(1)}`
        : `${axL},${yScBank.toFixed(1)} ${X(0).toFixed(1)},${yScBank.toFixed(1)} ${X(Lt * 0.18).toFixed(1)},${yScour.toFixed(1)} ${X(Lt * 0.82).toFixed(1)},${yScour.toFixed(1)} ${X(Lt).toFixed(1)},${yScBank.toFixed(1)} ${axR},${yScBank.toFixed(1)}`;
      s += `<polyline points="${scLongPts}" fill="none" stroke="var(--red)" stroke-width="1.5" stroke-dasharray="6 3"/>`;
      const scLblL = isArchNoPier
        ? (scCtxL && scCtxL.abutScourRL != null ? `ABUT MSL ${f2d(scCtxL.abutScourRL)}m (${abMultL} d_sm${dSmL != null ? `, d_sm=${f2d(dSmL)}m` : ""})` : `MAX SCOUR (-${f1d(effScL)}m)`)
        : (scCtxL && scCtxL.pierScourRL != null ? `PIER MSL ${f2d(scCtxL.pierScourRL)}m ${scCtxL.scourModeEff === "auto" ? `(2.0 d_sm, d_sm=${f2d(dSmL || 0)}m)` : `(-${f1d(effScL)}m bed${dSmL != null ? `, d_sm=${f2d(dSmL)}m` : ""})`}` : `PIER MAX SCOUR (-${f1d(effScL)}m)`);
      const yScLblL = (isArchNoPier ? yScBank : yScour) + 11;
      s += `<text x="${X(Lt * 0.50).toFixed(1)}" y="${Math.min(axB - 3, yScLblL).toFixed(1)}" font-size="8.0" font-weight="800" text-anchor="middle" fill="var(--red)" stroke="var(--earth)" stroke-width="2.5" paint-order="stroke">${escS(scLblL)}</text>`;
    }

    s += dimH(X(0), X(Lt), axT - 10, t === "arch" ? `${f1d(Lm)} m` : `${f0d(Ls)} + ${f0d(Lm)} + ${f0d(Ls)} = ${f0d(Lt)} m`);
    s += drawCrossSectionPanel(r, 748, 34, 358, 338);
    const longSurvTxt = (scCtxL && scCtxL.isSurvey)
      ? ` · FRL ${f2d(scCtxL.frlDef)} m${P.river && scCtxL.hfl != null ? ` · HFL ${f2d(scCtxL.hfl)} m` : ""}${P.river && scCtxL.pierScourRL != null ? (t === "arch" ? ` · Abut Scour ${f2d(scCtxL.abutScourRL)} m` : ` · Pier/Abut Scour ${f2d(scCtxL.pierScourRL)}/${f2d(scCtxL.abutScourRL)} m`) : ""}`
      : "";
    s += `<rect x="16" y="378" width="1088" height="22" rx="4" fill="var(--paper)" stroke="var(--line2)"/>`;
    s += `<text x="26" y="393" font-size="9" fill="var(--ink2)">Main Span: ${f1d(Lm)} m · Deck Width: ${f2d(P.W)} m · Depth Dd: ${f2d(Dd)} m${longSurvTxt} · Wind: ${P.wind} m/s · Zone ${["", "", "II", "III", "IV", "V"][P.zone]}</text>`;
    return s;
  }

  // ---------- Multi-Cell RCC Box Culvert Elevation ----------
  function proSketchBox(r) {
    setHeroViewBox("0 0 1120 410");
    const { sk, P } = r, n = sk.n;
    const axL = 52, axR = 734, axT = 46, axB = 342;
    const totalW = sk.Lout + 2 * sk.proj + Math.max(8, sk.hf * 3 + 6);
    const vert = sk.hf + sk.ts + sk.Hc + sk.tb + 3.0;
    const sc = Math.min((axR - axL - 30) / totalW, (axB - axT - 34) / vert);
    const cx = (axL + axR) / 2, x0 = cx - (sk.Lout / 2) * sc, X = m => x0 + m * sc;
    const yRoad = axT + 32, yTop = yRoad + sk.hf * sc, yBot = yTop + (sk.ts + sk.Hc + sk.tb) * sc;
    const concS = `fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.3"`;

    let s = svgDefs();
    s += `<rect x="2" y="2" width="1116" height="406" rx="8" fill="none" stroke="var(--line)" stroke-width="1.2"/>`;
    s += `<text x="16" y="22" font-size="11.2" font-weight="800" fill="var(--ink)">RCC MULTI-CELL BOX CULVERT — SECTION &amp; HYDRAULIC VENTWAY (${n} CELL${n > 1 ? "S" : ""})</text>`;
    s += `<rect x="${axL}" y="${yRoad}" width="${axR - axL}" height="${axB - yRoad}" fill="var(--earth)"/><rect x="${axL}" y="${yRoad}" width="${axR - axL}" height="${axB - yRoad}" fill="url(#dlEarthHatch)"/>`;
    // Road wearing crust + parapet along top of culvert fill
    s += `<rect x="${axL}" y="${(yRoad - 3.5).toFixed(1)}" width="${axR - axL}" height="3.5" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="0.7"/>`;
    s += `<line x1="${axL}" y1="${yRoad}" x2="${axR}" y2="${yRoad}" stroke="var(--sketch)" stroke-width="2"/>`;
    // Extended heel/toe apron slab + PCC leveling course
    s += `<rect x="${X(-sk.proj)}" y="${yBot - sk.tb * sc}" width="${(sk.Lout + 2 * sk.proj) * sc}" height="${sk.tb * sc}" ${concS}/>`;
    s += `<rect x="${(X(-sk.proj) - 2).toFixed(1)}" y="${yBot.toFixed(1)}" width="${((sk.Lout + 2 * sk.proj) * sc + 4).toFixed(1)}" height="3" fill="var(--line)" stroke="var(--sketch)" stroke-width="0.6"/>`;
    s += `<rect x="${X(0)}" y="${yTop}" width="${sk.Lout * sc}" height="${(sk.ts + sk.Hc + sk.tb) * sc}" ${concS}/>`;
    const spl = clamp(0.15 * sc, 2.5, 5.5);
    for (let i = 0; i < n; i++) {
      const vx = X(sk.tw + i * (sk.Bc + sk.tw)), vy = yTop + sk.ts * sc, vw = sk.Bc * sc, vh = sk.Hc * sc;
      s += `<polygon points="${(vx + spl).toFixed(1)},${vy.toFixed(1)} ${(vx + vw - spl).toFixed(1)},${vy.toFixed(1)} ${(vx + vw).toFixed(1)},${(vy + spl).toFixed(1)} ${(vx + vw).toFixed(1)},${(vy + vh - spl).toFixed(1)} ${(vx + vw - spl).toFixed(1)},${(vy + vh).toFixed(1)} ${(vx + spl).toFixed(1)},${(vy + vh).toFixed(1)} ${vx.toFixed(1)},${(vy + vh - spl).toFixed(1)} ${vx.toFixed(1)},${(vy + spl).toFixed(1)}" fill="var(--panel)" stroke="var(--sketch)" stroke-width="1.2"/>`;
      if (sk.river) s += `<rect x="${(vx + 1).toFixed(1)}" y="${(vy + vh * 0.55).toFixed(1)}" width="${(vw - 2).toFixed(1)}" height="${(vh * 0.45 - 1).toFixed(1)}" fill="url(#dlWaterGrad)"/>`;
      s += `<text x="${(vx + vw / 2).toFixed(1)}" y="${(vy + vh / 2 + 3).toFixed(1)}" font-size="9" font-weight="700" text-anchor="middle" fill="var(--ink)">${f2d(sk.Bc)} × ${f2d(sk.Hc)} m</text>`;
    }
    s += dimH(X(0), X(sk.Lout), axT - 6, `${n} Cells · Outer ${f2d(sk.Lout)} m`);
    // Direct elevation dimension callouts for earth fill (hf) & top slab (ts) — Original HTML sketchBox parity!
    if (sk.hf >= 0.15 && (yTop - yRoad) >= 8) {
      s += dimV(Math.max(axL + 58, X(0) - 10), yRoad, yTop, `fill ${f2d(sk.hf)}m`, "l");
    }
    s += dimExtV(X(sk.Lout), yTop, yTop + sk.ts * sc, `ts=${f0d(sk.ts * 1000)}`, "r");
    if (sk.river) {
      s += `<line x1="${axL}" y1="${(yBot + 7).toFixed(1)}" x2="${axR}" y2="${(yBot + 7).toFixed(1)}" stroke="var(--red)" stroke-width="1.4" stroke-dasharray="6 3"/>`;
      s += `<text x="${cx}" y="${(yBot + 18).toFixed(1)}" font-size="8.2" font-weight="800" text-anchor="middle" fill="var(--red)" stroke="var(--earth)" stroke-width="2.4" paint-order="stroke">CUT-OFF / SCOUR PROTECTION</text>`;
    }
    s += drawCrossSectionPanel(r, 748, 34, 358, 338);
    s += `<rect x="16" y="378" width="1088" height="22" rx="4" fill="var(--paper)" stroke="var(--line2)"/>`;
    s += `<text x="26" y="393" font-size="9" fill="var(--ink2)">Fill over top slab: ${f2d(sk.hf)} m · Slabs/Walls: ${f0d(sk.ts * 1000)}/${f0d(sk.tw * 1000)}/${f0d(sk.tb * 1000)} mm · Road width ${f2d(P.W)} m</text>`;
    return s;
  }

  // ---------- Pro Pier P-M Interaction Curve ----------
  function proPmPlot(pm, what) {
    const b = { cN1: pm.cN1, cM1: pm.cM1, cN2: pm.cN2, cM2: pm.cM2 }, pts = pm.curve || [];
    const Nmax = Math.max(...pts.map(p => p.N), b.cN1 * 1.15, 100), Mmax = Math.max(...pts.map(p => p.M), b.cM1, b.cM2, 100) * 1.12;
    const W = 520, Ht = 300, l = 64, r = 18, t = 28, bt = 40;
    const px = M => l + (M / Mmax) * (W - l - r), py = N => Ht - bt - (N / Nmax) * (Ht - bt - t);
    const cvPts = pts.filter(p => p.M >= 0 && p.N >= 0).sort((a, c) => c.N - a.N);
    const polyPts = `${px(0).toFixed(1)},${py(0).toFixed(1)} ` + cvPts.map(p => `${px(p.M).toFixed(1)},${py(p.N).toFixed(1)}`).join(" ") + ` ${px(0).toFixed(1)},${py(0).toFixed(1)}`;
    const linePts = cvPts.map(p => `${px(p.M).toFixed(1)},${py(p.N).toFixed(1)}`).join(" ");

    let g = `<div class="grp">P–M Interaction Diagram (${escS(what)})</div>
      <svg viewBox="0 0 ${W} ${Ht}" style="width:100%;max-width:560px;display:block;border:1px solid var(--line2);border-radius:8px;background:var(--panel)" role="img">
      <text x="${l}" y="17" font-size="11" font-weight="800" fill="var(--ink)">Pier Column Strength Envelope (IRC:112 ULS)</text>`;
    for (let i = 0; i <= 4; i++) {
      const mVal = (Mmax * i) / 4, x = px(mVal), nVal = (Nmax * i) / 4, y = py(nVal);
      g += `<line x1="${x.toFixed(1)}" y1="${t}" x2="${x.toFixed(1)}" y2="${Ht - bt}" stroke="var(--line2)" stroke-dasharray="2 3"/>`;
      g += `<text x="${x.toFixed(1)}" y="${Ht - bt + 14}" font-size="9" text-anchor="middle" fill="var(--ink2)">${f0d(mVal)}</text>`;
      g += `<line x1="${l}" y1="${y.toFixed(1)}" x2="${W - r}" y2="${y.toFixed(1)}" stroke="var(--line2)" stroke-dasharray="2 3"/>`;
      g += `<text x="${l - 6}" y="${(y + 3).toFixed(1)}" font-size="9" text-anchor="end" fill="var(--ink2)">${f0d(nVal)}</text>`;
    }
    g += `<line x1="${l}" y1="${Ht - bt}" x2="${W - r}" y2="${Ht - bt}" stroke="var(--ink)" stroke-width="1.3"/>`;
    g += `<line x1="${l}" y1="${t}" x2="${l}" y2="${Ht - bt}" stroke="var(--ink)" stroke-width="1.3"/>`;
    g += `<polygon points="${polyPts}" fill="var(--greenSoft)" fill-opacity=".65"/>`;
    g += `<polyline points="${linePts}" fill="none" stroke="var(--green)" stroke-width="2.4"/>`;
    // Collision-free & baseline-clamped Basic / Seismic labels (stay cleanly inside envelope above x-axis!)
    const x1p = px(b.cM1), y1p = py(b.cN1), x2p = px(b.cM2), y2p = py(b.cN2);
    const xMidPlot = l + (W - l - r) * 0.52;
    const end1 = x1p > xMidPlot, end2 = x2p > xMidPlot;
    let y1Txt = clamp(y1p - 7, t + 14, Ht - bt - 10);
    let y2Txt = clamp(y2p + 4, t + 14, Ht - bt - 9);
    if (Math.abs(y2Txt - y1Txt) < 14 && Math.abs(x2p - x1p) < 145) {
      if (y1p <= y2p) {
        y1Txt = clamp(Math.min(y1p, y2p) - 10, t + 14, Ht - bt - 24);
        y2Txt = clamp(y1Txt + 15, t + 28, Ht - bt - 9);
      } else {
        y2Txt = clamp(Math.min(y1p, y2p) - 10, t + 14, Ht - bt - 24);
        y1Txt = clamp(y2Txt + 15, t + 28, Ht - bt - 9);
      }
    }
    g += `<circle cx="${x1p.toFixed(1)}" cy="${y1p.toFixed(1)}" r="5.5" fill="var(--ink)" stroke="#fff" stroke-width="1.2"/>`;
    g += `<text x="${(end1 ? x1p - 9 : x1p + 9).toFixed(1)}" y="${y1Txt.toFixed(1)}" text-anchor="${end1 ? "end" : "start"}" font-size="9.8" font-weight="700" fill="var(--ink)" stroke="var(--panel)" stroke-width="2.6" paint-order="stroke">Basic (${f0d(b.cM1)}, ${f0d(b.cN1)})</text>`;
    g += `<circle cx="${x2p.toFixed(1)}" cy="${y2p.toFixed(1)}" r="5.5" fill="var(--red)" stroke="#fff" stroke-width="1.2"/>`;
    g += `<text x="${(end2 ? x2p - 9 : x2p + 9).toFixed(1)}" y="${y2Txt.toFixed(1)}" text-anchor="${end2 ? "end" : "start"}" font-size="9.8" font-weight="700" fill="var(--red)" stroke="var(--panel)" stroke-width="2.6" paint-order="stroke">Seismic (${f0d(b.cM2)}, ${f0d(b.cN2)})</text>`;
    g += `<text x="${(l + W - r) / 2}" y="${Ht - 8}" font-size="10" font-weight="700" text-anchor="middle" fill="var(--ink2)">Design Moment MEd (kNm)</text>`;
    g += `<text x="14" y="${(t + Ht - bt) / 2}" font-size="10" font-weight="700" transform="rotate(-90 14 ${(t + Ht - bt) / 2})" text-anchor="middle" fill="var(--ink2)">Axial Load NEd (kN)</text>`;
    g += `</svg><p class="note">Longitudinal reinforcement ρ = ${f2d(pm.rho * 100)} % · Points inside shaded envelope satisfy IRC:112 bi-axial/combined P–M capacity.</p>`;
    return g;
  }

  // ---------- Pro Foundation Plan & Elevation GAD (with True Survey Scour, Honest Footing Depth & K-251 Per-Support Context) ----------
  function proFoundSVG(f, supOpts) {
    if (!f) return "";
    const opt = (supOpts && typeof supOpts === "object") ? supOpts : null;
    const rLive = (typeof res !== "undefined" && res) ? res : null;
    const scLive = rLive && rLive.siteCtx;
    const isAbutF = opt && opt.isAbut != null
      ? Boolean(opt.isAbut)
      : Boolean(
          rLive && (
            (rLive.ab && rLive.ab.f === f) ||
            (rLive.abL && rLive.abL.f === f) ||
            (rLive.abR && rLive.abR.f === f)
          )
        );
    const supOv = (opt && opt.ov && typeof opt.ov === "object") ? opt.ov : {};
    const pierObjUse = (opt && opt.pierObj) || (rLive && rLive.pier) || null;
    const pTPlan = String(supOv.pier || (pierObjUse && pierObjUse.ptype) || (typeof P !== "undefined" && P && P.pier) || "wall").toLowerCase();

    // [#1] Road CL is Horizontal -> `pw` = Longitudinal along bridge span (X = f.Ly), `ph` = Transverse across bridge width (Y = f.Lx)!
    // K-250: NEVER auto-flip user's manual pfNl/pfNt or afNl/afNt 90 deg — respect f.ny (along) and f.nx (across) faithfully!
    let pw = f.B || 4, ph = f.Lt || 6, capT = f.tf || 1.2;
    let nPileLong = 2, nPileTrans = 2;
    let pileCodeInfo = null;
    if (f.kind === "pile") {
      const dpM = Number(f.Dp || (isAbutF ? 1.0 : 1.2));
      const shpP0 = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {};
      const soilKeyF = String((rLive && rLive.soilEff && rLive.soilEff.key) || (typeof P !== "undefined" && P && P.soil) || "medium").toLowerCase();
      const ovOvhVal = isAbutF ? Number(supOv.afOvh) : Number(supOv.pfOvh);
      const ovhMmF = (Number.isFinite(ovOvhVal) && ovOvhVal > 0)
        ? ovOvhVal
        : ((typeof P !== "undefined" && P && (isAbutF ? +P.afOvh : +P.pfOvh) > 0)
            ? Number(isAbutF ? P.afOvh : P.pfOvh)
            : Number(shpP0.pile_edge_overhang_mm || 150));
      const sFacF = Number(shpP0.pile_spacing_factor || 3.0);
      const pgF = (window.DLComponentShapes && typeof window.DLComponentShapes.resolvePileCodeGeom === "function")
        ? window.DLComponentShapes.resolvePileCodeGeom(dpM, soilKeyF, ovhMmF, sFacF)
        : {
            sMinM: soilKeyF === "rock" ? +(2.5 * dpM).toFixed(3) : +(3.0 * dpM).toFixed(3),
            sCodeM: +Math.max(soilKeyF === "rock" ? 2.5 * dpM : 3.0 * dpM, sFacF * dpM).toFixed(3),
            ovhMinM: +Math.max(0.15, ovhMmF / 1000).toFixed(3),
            edgeCodeM: +(Math.ceil((0.5 * dpM + Math.max(0.15, ovhMmF / 1000)) * 20 - 1e-6) / 20).toFixed(3),
            tcMinM: +Math.max(1.5, 1.5 * dpM).toFixed(2),
          };
      const isLongTower = Boolean(rLive && rLive.long && !isAbutF);
      const manNlF = isAbutF ? Number(supOv.afNl != null ? supOv.afNl : (typeof P !== "undefined" && P ? P.afNl : 0)) : Number(supOv.pfNl != null ? supOv.pfNl : (typeof P !== "undefined" && P ? P.pfNl : 0));
      const manNtF = isAbutF ? Number(supOv.afNt != null ? supOv.afNt : (typeof P !== "undefined" && P ? P.afNt : 0)) : Number(supOv.pfNt != null ? supOv.pfNt : (typeof P !== "undefined" && P ? P.pfNt : 0));
      const hasManAxisF = (Number.isFinite(manNlF) && manNlF >= 1) || (Number.isFinite(manNtF) && manNtF >= 1);
      if (isLongTower && !hasManAxisF) {
        nPileLong = Math.max(1, Math.round(Number(f.nx) || 2));
        nPileTrans = Math.max(1, Math.round(Number(f.ny) || 3));
        pw = Number(f.Lx) || ((nPileLong > 1 ? (nPileLong - 1) * pgF.sCodeM : 0) + 2 * pgF.edgeCodeM);
        ph = Number(f.Ly) || ((nPileTrans > 1 ? (nPileTrans - 1) * pgF.sCodeM : 0) + 2 * pgF.edgeCodeM);
      } else {
        nPileLong = Math.max(1, Math.round(Number(f.ny) || 2));
        nPileTrans = Math.max(1, Math.round(Number(f.nx) || 3));
        pw = Number(f.Ly) || ((nPileLong > 1 ? (nPileLong - 1) * pgF.sCodeM : 0) + 2 * pgF.edgeCodeM);
        ph = Number(f.Lx) || ((nPileTrans > 1 ? (nPileTrans - 1) * pgF.sCodeM : 0) + 2 * pgF.edgeCodeM);
      }
      capT = f.tc || pgF.tcMinM;
      const gp = f.groupPhys || null;
      const ovPitchVal = isAbutF ? Number(supOv.afPitch) : Number(supOv.pfPitch);
      const sTargetF = (Number.isFinite(ovPitchVal) && ovPitchVal > 0)
        ? ovPitchVal
        : ((typeof P !== "undefined" && P && (isAbutF ? +P.afPitch : +P.pfPitch) > 0)
            ? Number(isAbutF ? P.afPitch : P.pfPitch)
            : pgF.sCodeM);
      const sgLong = gp && gp.ny === nPileLong
        ? gp.sy
        : (nPileLong > 1 ? Math.min(sTargetF, Math.max(0.05, (pw - 2 * pgF.edgeCodeM) / (nPileLong - 1))) : 0);
      const sgTrans = gp && gp.nx === nPileTrans
        ? gp.sx
        : (nPileTrans > 1 ? Math.min(sTargetF, Math.max(0.05, (ph - 2 * pgF.edgeCodeM) / (nPileTrans - 1))) : 0);
      const edgeLongAct = nPileLong > 1 ? (pw - (nPileLong - 1) * sgLong) / 2 : pw / 2;
      const edgeTransAct = nPileTrans > 1 ? (ph - (nPileTrans - 1) * sgTrans) / 2 : ph / 2;
      const ovhLongM = gp && Number.isFinite(gp.ovhY) ? gp.ovhY : +(edgeLongAct - 0.5 * dpM).toFixed(3);
      const ovhTransM = gp && Number.isFinite(gp.ovhX) ? gp.ovhX : +(edgeTransAct - 0.5 * dpM).toFixed(3);
      const sMinReq = gp && Number.isFinite(gp.sMinReq) ? gp.sMinReq : pgF.sMinM;
      const tcMinReq = gp && Number.isFinite(gp.tcMinReq) ? gp.tcMinReq : pgF.tcMinM;
      const spViol = (nPileLong > 1 && sgLong < sMinReq - 0.005) || (nPileTrans > 1 && sgTrans < sMinReq - 0.005);
      const ovhViol = (ovhLongM < 0.15 - 0.002) || (ovhTransM < 0.15 - 0.002);
      const tcViol = capT < tcMinReq - 0.005;
      pileCodeInfo = { dpM, pgF, sgLong, sgTrans, ovhLongM, ovhTransM, sMinReq, tcMinReq, spViol, ovhViol, tcViol };
    } else if (f.kind === "well") {
      pw = Math.max(f.capB || 5, f.D || 5);
      ph = Math.max(f.capL || 6, f.Lt || 6, (f.nW || 1) * (f.D || 5) + Math.max(0, (f.nW || 1) - 1) * 1.0 + 0.6);
      capT = f.capT || 1.5;
    }

    // Resolve TRUE active scour depth below local GL (Survey IRC:78 Auto Lacey, Simple Manual, Hard Rock = 0, or exact per-support sl!)
    const slExact = (opt && opt.sl) || null;
    const allAbSls = (scLive && Array.isArray(scLive.supportLevels) && scLive.supportLevels.length >= 2)
      ? [scLive.supportLevels[0], scLive.supportLevels[scLive.supportLevels.length - 1]]
      : [];
    const targetAbSls = slExact && isAbutF ? [slExact] : (!isAbutF ? [] : (
      (rLive && rLive.abL && rLive.abL.f === f && (!rLive.abR || rLive.abR.f !== f) && allAbSls.length >= 1)
        ? [allAbSls[0]]
        : ((rLive && rLive.abR && rLive.abR.f === f && (!rLive.abL || rLive.abL.f !== f) && allAbSls.length >= 2)
            ? [allAbSls[1]]
            : allAbSls)
    ));
    const allAbutsOutsideOrDry = Boolean(
      isAbutF && targetAbSls.length > 0 && targetAbSls.every(sl => sl && (sl.abut_outside_river === true || sl.scour_rl_m == null))
    );
    let scourVal = 0;
    if (scLive && scLive.isRockBed) {
      scourVal = 0;
    } else if (allAbutsOutsideOrDry) {
      scourVal = 0;
    } else if (slExact && !isAbutF) {
      scourVal = (slExact.scour_rl_m != null && Number.isFinite(Number(slExact.gl_m)))
        ? Math.max(0, +((Number(slExact.gl_m) || 0) - Number(slExact.scour_rl_m)).toFixed(2))
        : 0;
    } else if (scLive && scLive.isSurvey && typeof P !== "undefined" && P && P.river) {
      if (isAbutF && targetAbSls.length) {
        const wetAbSls = targetAbSls.filter(sl => sl && sl.abut_outside_river !== true && sl.scour_rl_m != null);
        if (wetAbSls.length) {
          scourVal = Math.max(0, ...wetAbSls.map(sl => +((Number(sl.gl_m) || 0) - Number(sl.scour_rl_m)).toFixed(2)));
        } else {
          scourVal = 0;
        }
      } else if (scLive.effScour > 0) {
        scourVal = +scLive.effScour;
      }
    } else if (isAbutF && targetAbSls.length) {
      const wetAbSls = targetAbSls.filter(sl => sl && sl.abut_outside_river !== true && sl.scour_rl_m != null);
      if (wetAbSls.length) {
        scourVal = Math.max(0, ...wetAbSls.map(sl => +((Number(sl.gl_m) || 0) - Number(sl.scour_rl_m)).toFixed(2)));
      } else if (f && f.scour > 0) {
        scourVal = +f.scour;
      }
    } else if (f && f.scour > 0) {
      scourVal = +f.scour;
    } else if (!isAbutF && typeof P !== "undefined" && P && P.river && P.scour > 0) {
      scourVal = +P.scour;
    }

    // [#7] Resolve TRUE cap top depth below GL from active supportLevels (or exact per-support sl)
    let capTopBelowM = f.kind === "well" ? 0.0 : (Number.isFinite(Number(f.capTopBelow)) ? Number(f.capTopBelow) : ((typeof P !== "undefined" && P && P.river) ? 0.0 : 0.5));
    const slMatch = slExact || (scLive && Array.isArray(scLive.supportLevels) && scLive.supportLevels.length
      ? (isAbutF ? scLive.supportLevels[0] : (scLive.supportLevels.length >= 3 ? scLive.supportLevels[1] : scLive.supportLevels[0]))
      : null);
    if (slMatch && slMatch.cap_top_rl_m != null && Number.isFinite(Number(slMatch.cap_top_rl_m)) && Number.isFinite(Number(slMatch.gl_m))) {
      capTopBelowM = +(Number(slMatch.gl_m) - Number(slMatch.cap_top_rl_m)).toFixed(2);
    }

    const W = 520, H = 250;
    const skDegF = (typeof P !== "undefined" && P && +P.skewDeg > 0) ? +P.skewDeg : 0;
    const skMargin = skDegF > 0 ? 0.84 : 1.0;
    const scP = Math.min(152 / Math.max(1, pw), 128 / Math.max(1, ph)) * skMargin;
    const cx = 128, cy = skDegF > 0 ? 119 : 124;
    let s = `<svg class="foundsvg" viewBox="0 0 ${W} ${H}" style="width:100%;max-width:540px;display:block;border:1px solid var(--line2);border-radius:8px;background:var(--panel)" role="img">
      ${svgDefs()}
      <text x="${cx}" y="18" font-size="10.5" font-weight="800" text-anchor="middle" fill="var(--ink)">PLAN VIEW (${f2d(pw)} × ${f2d(ph)} m${skDegF > 0 ? ` · Skew ${f0d(skDegF)}°` : ""})</text>
      <text x="385" y="18" font-size="10.5" font-weight="800" text-anchor="middle" fill="var(--ink)">ELEVATION &amp; STRATA</text>
      <line x1="255" y1="26" x2="255" y2="${H - 10}" stroke="var(--line2)"/>`;

    s += `<g${skDegF > 0 ? ` transform="rotate(${(-Math.min(35, skDegF)).toFixed(1)} ${cx} ${cy})"` : ""}>`;
    const capWpxP = pw * scP, capHpxP = ph * scP;
    s += `<rect x="${(cx - capWpxP / 2).toFixed(1)}" y="${(cy - capHpxP / 2).toFixed(1)}" width="${capWpxP.toFixed(1)}" height="${capHpxP.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.3"/>`;

    if (f.kind === "pile") {
      // K-250: Use true code-compliant pile spacing & edge overhang (>= 0.5D + 150 mm) from pileCodeInfo!
      const dpM = pileCodeInfo ? pileCodeInfo.dpM : (f.Dp || 1.2);
      const sgLong = pileCodeInfo ? pileCodeInfo.sgLong : (nPileLong > 1 ? 3 * dpM : 0);
      const sgTrans = pileCodeInfo ? pileCodeInfo.sgTrans : (nPileTrans > 1 ? 3 * dpM : 0);
      const rMaxFit = Math.min((capWpxP - 4) / (2 * Math.max(1, nPileLong)), (capHpxP - 4) / (2 * Math.max(1, nPileTrans)));
      const rP = clamp((dpM / 2) * scP, 2.5, Math.max(2.5, rMaxFit));
      const limX = Math.max(0, capWpxP / 2 - rP - 1.0);
      const limY = Math.max(0, capHpxP / 2 - rP - 1.0);
      const nActualP = Math.max(1, Math.round(f.n || (nPileLong * nPileTrans)));
      const ptsPlan = [];
      if (nActualP === 5 && nPileLong === 2 && nPileTrans === 3) {
        const hx = Math.min(limX, 0.5 * sgLong * scP), hy = Math.min(limY, sgTrans * scP);
        ptsPlan.push([cx - hx, cy - hy], [cx - hx, cy + hy], [cx, cy], [cx + hx, cy - hy], [cx + hx, cy + hy]);
      } else {
        const allPts = [];
        for (let i = 0; i < nPileLong; i++) for (let j = 0; j < nPileTrans; j++) {
          const dx = clamp((i - (nPileLong - 1) / 2) * sgLong * scP, -limX, limX);
          const dy = clamp((j - (nPileTrans - 1) / 2) * sgTrans * scP, -limY, limY);
          allPts.push([cx + dx, cy + dy, Math.hypot(dx, dy)]);
        }
        if (nActualP < allPts.length) allPts.sort((a, b) => b[2] - a[2]);
        for (let k = 0; k < Math.min(nActualP, allPts.length); k++) ptsPlan.push([allPts[k][0], allPts[k][1]]);
      }
      const pileStroke = (pileCodeInfo && (pileCodeInfo.spViol || pileCodeInfo.ovhViol)) ? "var(--red)" : "var(--sketch)";
      for (const [px0, py0] of ptsPlan) {
        s += `<circle cx="${px0.toFixed(1)}" cy="${py0.toFixed(1)}" r="${rP.toFixed(1)}" fill="var(--panel)" stroke="${pileStroke}" stroke-width="1.2"/>`;
        s += `<circle cx="${px0.toFixed(1)}" cy="${py0.toFixed(1)}" r="1.4" fill="var(--ink)"/>`;
      }
    } else if (f.kind === "well") {
      // [#5] Fit single or twin/multi wells cleanly INSIDE capL (ph) in Plan!
      const nW = Math.max(1, Math.round(f.nW || 1));
      const dWell = f.D || 5, diWell = f.di || Math.max(2, dWell - 1.4);
      const rMaxW = Math.min((dWell / 2) * scP, capWpxP * 0.45, (capHpxP - 6) / (2 * nW + 0.25));
      const stepPx = nW > 1 ? Math.min((dWell + 1.0) * scP, Math.max(2 * rMaxW + 2, (capHpxP - 2 * rMaxW - 6) / (nW - 1))) : 0;
      const rInW = rMaxW * (diWell / Math.max(0.5, dWell));
      for (let i = 0; i < nW; i++) {
        const yw = cy + (i - (nW - 1) / 2) * stepPx;
        s += `<circle cx="${cx.toFixed(1)}" cy="${yw.toFixed(1)}" r="${rMaxW.toFixed(1)}" fill="var(--panel)" stroke="var(--sketch)" stroke-width="1.4"/>`;
        s += `<circle cx="${cx.toFixed(1)}" cy="${yw.toFixed(1)}" r="${rInW.toFixed(1)}" fill="var(--earth)" stroke="var(--sketch)" stroke-dasharray="3 2"/>`;
      }
    }

    // [#6] Draw exact 3D-synced Pier or Asymmetric Toe/Heel Abutment Stem Footprint on EVERY Foundation Plan!
    const tsAbM = Number((opt && opt.abTs) || supOv.abT || (rLive && rLive.ab && rLive.ab.ts) || 1.1);
    const abT = String((opt && opt.abutType) || supOv.abutType || (typeof P !== "undefined" && P && P.abutType) || "wall").toLowerCase();
    {
      const shpF = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {};
      const swP = clamp(isAbutF ? tsAbM * scP : (pw * scP * 0.24), 7, Math.min(22, capWpxP * 0.36));
      const hPl = capHpxP;
      if (isAbutF) {
        // Asymmetric cantilever abutment: shorter toe on right (+X, bridge side ~0.25*pw) and longer heel on left (-X, backfill side)
        const toeOffPx = (0.25 * pw + tsAbM / 2) * scP;
        const xStemP = clamp(cx + capWpxP / 2 - toeOffPx, cx - capWpxP / 2 + swP / 2 + 4, cx + capWpxP / 2 - swP / 2 - 4);
        if (abT === "spill") {
          [-0.32, 0, 0.32].forEach(frac => {
            s += `<circle cx="${xStemP.toFixed(1)}" cy="${(cy + frac * hPl).toFixed(1)}" r="${(swP * 0.48).toFixed(1)}" fill="var(--concrete)" fill-opacity=".65" stroke="var(--ink)" stroke-width="1.15"/>`;
          });
        } else {
          s += `<rect x="${(xStemP - swP / 2).toFixed(1)}" y="${(cy - hPl * 0.44).toFixed(1)}" width="${swP.toFixed(1)}" height="${(hPl * 0.88).toFixed(1)}" fill="var(--concrete)" fill-opacity=".55" stroke="var(--ink)" stroke-width="1.15"/>`;
          if (abT === "counterfort" || abT === "cfort") {
            const heelAvailPx = Math.max(6, (xStemP - swP / 2) - (cx - capWpxP / 2 + 2));
            const cfW = Math.min(heelAvailPx, Math.max(8, capWpxP * 0.36));
            [-0.30, 0, 0.30].forEach(frac => {
              s += `<rect x="${(xStemP - swP / 2 - cfW).toFixed(1)}" y="${(cy + frac * hPl - 2.5).toFixed(1)}" width="${cfW.toFixed(1)}" height="5" fill="var(--concrete)" fill-opacity=".65" stroke="var(--ink)" stroke-width="0.95"/>`;
            });
          }
        }
      } else {
        const pT = pTPlan;
        const cwF = String(shpF.pier_wall_cutwater || "semicircular").toLowerCase();
        const dPierM = Number((supOv.pierD > 0 ? supOv.pierD : 0) || (pierObjUse && pierObjUse.best && pierObjUse.best.d) || 1.2);
        const swTrue = clamp(dPierM * scP, 6.5, capWpxP * 0.45);
        if (pT === "single" || pT === "circ") {
          s += `<circle cx="${cx}" cy="${cy}" r="${(swTrue * 0.5).toFixed(1)}" fill="var(--concrete)" fill-opacity=".65" stroke="var(--ink)" stroke-width="1.2"/>`;
        } else if (pT === "multi") {
          const ncF = Math.max(2, Math.min(6, Number(supOv.pierCols || (pierObjUse && pierObjUse.nCol) || (typeof P !== "undefined" && P && P.pierCols) || 2)));
          const capLmF = Number((pierObjUse && pierObjUse.best && pierObjUse.best.Lcap) || (ph - 1.2));
          const spanF = clamp((capLmF - dPierM - 1.1) * scP, swTrue * 1.8, hPl - swTrue - 4);
          for (let ic = 0; ic < ncF; ic++) {
            const ycf = cy - spanF / 2 + (ic * spanF) / Math.max(1, ncF - 1);
            s += `<circle cx="${cx}" cy="${ycf.toFixed(1)}" r="${(swTrue * 0.50).toFixed(1)}" fill="var(--concrete)" fill-opacity=".65" stroke="var(--ink)" stroke-width="1.2"/>`;
          }
        } else {
          const lwTrueM = Number((pierObjUse && pierObjUse.Lw) || (pT === "hammer" ? Math.min(ph - 1.2, 5.0 + dPierM) : Math.max(dPierM * 2.2, ph - 1.5)));
          const wallLenPx = clamp(lwTrueM * scP, swTrue * 1.6, hPl - 4);
          const rxW = cwF === "square" ? 0 : swTrue / 2;
          if (cwF === "pointed") {
            const prow = Math.min(wallLenPx * 0.42, swTrue * 0.725), hs = Math.max(3, wallLenPx / 2 - prow);
            s += `<polygon points="${cx},${(cy - hs - prow).toFixed(1)} ${(cx + swTrue / 2).toFixed(1)},${(cy - hs).toFixed(1)} ${(cx + swTrue / 2).toFixed(1)},${(cy + hs).toFixed(1)} ${cx},${(cy + hs + prow).toFixed(1)} ${(cx - swTrue / 2).toFixed(1)},${(cy + hs).toFixed(1)} ${(cx - swTrue / 2).toFixed(1)},${(cy - hs).toFixed(1)}" fill="var(--concrete)" fill-opacity=".62" stroke="var(--ink)" stroke-width="1.2"/>`;
          } else {
            s += `<rect x="${(cx - swTrue / 2).toFixed(1)}" y="${(cy - wallLenPx / 2).toFixed(1)}" width="${swTrue.toFixed(1)}" height="${wallLenPx.toFixed(1)}" rx="${rxW.toFixed(1)}" ry="${rxW.toFixed(1)}" fill="var(--concrete)" fill-opacity=".62" stroke="var(--ink)" stroke-width="1.2"/>`;
          }
        }
      }
    }
    // [#10] Keep Plan linear dimensions (pw, ph) visible EVEN WHEN skDegF > 0 (rotated cleanly alongside cap edges)!
    s += dimH(cx - capWpxP / 2, cx + capWpxP / 2, cy + capHpxP / 2 + 14, `${f2d(pw)} m`);
    s += dimV(cx - capWpxP / 2 - 9, cy - capHpxP / 2, cy + capHpxP / 2, `${f2d(ph)}m`, "l");
    s += `</g>`;
    if (f.kind === "pile" && pileCodeInfo) {
      const { dpM, sgLong, sgTrans, ovhLongM, ovhTransM, spViol, ovhViol } = pileCodeInfo;
      const sMinVis = Math.min(nPileLong > 1 ? sgLong : 99, nPileTrans > 1 ? sgTrans : 99);
      const sDisp = sMinVis < 90
        ? `s=${f2d(sMinVis)}m (${f1d(sMinVis / dpM)}D)`
        : `${nPileLong}×${nPileTrans}`;
      const ovhMinMm = Math.round(Math.min(ovhLongM, ovhTransM) * 1000);
      const warnTxt = (spViol ? " · SPACING < MIN!" : "") + (ovhViol ? " · OVH < 150mm!" : "");
      const codeCol = (spViol || ovhViol) ? "var(--red)" : "var(--ink2)";
      const yNoteP = skDegF > 0 ? H - 15 : H - 7;
      s += `<text x="${cx}" y="${yNoteP}" font-size="7.4" font-weight="700" text-anchor="middle" fill="${codeCol}">${escS(`${sDisp} · ovh=${ovhMinMm}mm${warnTxt}`)}</text>`;
    }
    if (skDegF > 0) {
      s += `<text x="${cx}" y="${H - 5}" font-size="7.2" font-weight="700" text-anchor="middle" fill="#0284c7">Aligned Parallel to Flow (${f0d(skDegF)}° Skew · Road CL →)</text>`;
    }

    // ELEVATION & STRATA PANEL
    const sx = 374, topY = 72, wallTop = 32;
    const shaftBelowM = f.kind === "pile"
      ? (f.Ltot != null ? Math.max(2, +(f.Ltot - 0.5).toFixed(2)) : ((f.Ls || 0) + (f.Le || 12)))
      : 0;
    const dfReal = f.kind === "pile"
      ? +(Math.max(0, capTopBelowM) + capT + shaftBelowM).toFixed(2)
      : f.kind === "well"
        ? (f.Df || 14)
        : (f.Df || (capT + 0.8));
    const maxVertM = Math.max(dfReal + 1.5, scourVal > 0 ? scourVal + 2.2 : 4.0);
    const svV = Math.min(24, 134 / Math.max(3, Math.min(maxVertM, 36)));
    const nWEl = f.kind === "well" ? Math.max(1, Math.round(f.nW || 1)) : 1;
    // For twin/multi wells, display transverse elevation across capL (ph) so all wells are visibly drawn side-by-side!
    const elWidthM = (f.kind === "well" && nWEl >= 2) ? ph : pw;
    const svH = Math.min(126 / Math.max(1, elWidthM), 18);
    const capHpx = clamp(capT * svV, 7, 22);
    const footWpx = clamp(elWidthM * svH, 34, 128);
    const wallW = clamp(isAbutF ? tsAbM * svH : (footWpx * 0.26), 11, Math.min(28, footWpx * 0.42));

    // [#7] Use actual capTopBelowM for pile/well cap top Y aligned to GL topY!
    let yCapTop = topY;
    if (f.kind === "well" || f.kind === "pile") {
      yCapTop = clamp(topY + capTopBelowM * svV, wallTop + 14, H - capHpx - 34);
    } else {
      const yFootBot = clamp(topY + Math.min(dfReal, 35) * svV, topY + capHpx + 6, H - 30);
      yCapTop = yFootBot - capHpx;
    }

    s += `<rect x="266" y="${topY}" width="242" height="${H - topY - 12}" fill="var(--earth)" fill-opacity=".45"/>`;
    s += `<rect x="266" y="${topY}" width="242" height="${H - topY - 12}" fill="url(#dlEarthHatch)"/>`;
    s += `<line x1="266" y1="${topY}" x2="508" y2="${topY}" stroke="var(--sketch)" stroke-width="1.6"/>`;
    s += `<text x="270" y="${topY - 4}" font-size="8" font-weight="700" fill="var(--ink2)">GL / Bed</text>`;

    // [#6] Asymmetric Toe/Heel Abutment Stem + Counterfort Rib + Spill-Through Columns in Elevation!
    const sxStem = isAbutF
      ? clamp(sx + footWpx / 2 - (0.25 * pw + tsAbM / 2) * svH, sx - footWpx / 2 + wallW / 2 + 4, sx + footWpx / 2 - wallW / 2 - 4)
      : sx;
    const stemLeftX = sxStem - wallW / 2, stemRightX = sxStem + wallW / 2;
    const stemHpx = Math.max(8, yCapTop - wallTop);
    if (isAbutF && abT === "spill") {
      // Spill-through: top cross-cap + twin open columns + sloped backfill
      const spCapH = clamp(stemHpx * 0.22, 5, 9);
      s += `<polygon points="${(sx - footWpx / 2).toFixed(1)},${wallTop + spCapH} ${stemRightX.toFixed(1)},${yCapTop.toFixed(1)} ${(sx - footWpx / 2).toFixed(1)},${yCapTop.toFixed(1)}" fill="var(--earth)" fill-opacity=".55"/>`;
      s += `<rect x="${(stemLeftX - 2).toFixed(1)}" y="${wallTop}" width="${(wallW + 4).toFixed(1)}" height="${spCapH.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.1"/>`;
      s += `<rect x="${(stemLeftX + wallW * 0.10).toFixed(1)}" y="${(wallTop + spCapH).toFixed(1)}" width="${(wallW * 0.30).toFixed(1)}" height="${Math.max(4, stemHpx - spCapH).toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
      s += `<rect x="${(stemLeftX + wallW * 0.60).toFixed(1)}" y="${(wallTop + spCapH).toFixed(1)}" width="${(wallW * 0.30).toFixed(1)}" height="${Math.max(4, stemHpx - spCapH).toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
    } else {
      if (isAbutF && (abT === "counterfort" || abT === "cfort")) {
        const heelEdgeX = sx - footWpx / 2 + 3;
        if (stemLeftX - heelEdgeX >= 5) {
          s += `<polygon points="${stemLeftX.toFixed(1)},${wallTop + 4} ${stemLeftX.toFixed(1)},${yCapTop.toFixed(1)} ${heelEdgeX.toFixed(1)},${yCapTop.toFixed(1)}" fill="var(--concrete)" fill-opacity=".82" stroke="var(--sketch)" stroke-width="1"/>`;
        }
      }
      s += `<rect x="${stemLeftX.toFixed(1)}" y="${wallTop}" width="${wallW.toFixed(1)}" height="${stemHpx.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.2"/>`;
    }
    const stemTag = isAbutF
      ? (abT === "spill" ? "Spill-Through" : (abT === "counterfort" || abT === "cfort") ? "Counterfort" : "Abutment Stem")
      : (f.kind === "well" && nWEl >= 2 ? `Pier (${nWEl}×Well)` : "Pier Shaft");
    s += `<text x="${(stemRightX + 5).toFixed(1)}" y="${wallTop + 12}" font-size="7.8" font-weight="700" fill="var(--ink)">${stemTag}</text>`;

    // Foundation Cap / Footing (honors flat / sloped / stepped profile for open & raft!)
    const footStyle = `fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1.3"`;
    if (f.kind === "open" || f.kind === "raft") {
      s += drawFootingProfileSVG(sx - footWpx / 2, sx + footWpx / 2, yCapTop, capHpx, stemLeftX, stemRightX, footStyle);
    } else {
      s += `<rect x="${(sx - footWpx / 2).toFixed(1)}" y="${yCapTop.toFixed(1)}" width="${footWpx.toFixed(1)}" height="${capHpx.toFixed(1)}" ${footStyle}/>`;
    }

    if (f.kind === "pile") {
      // K-250: True code-compliant pile pitch, PCC strictly between piles, actual shaft length L & cap tc warning if < 1.5D!
      const dpM = pileCodeInfo ? pileCodeInfo.dpM : (f.Dp || 1.2);
      const sgEl = pileCodeInfo ? pileCodeInfo.sgLong : (nPileLong > 1 ? 3 * dpM : 0);
      const wP = clamp(dpM * svH, 4.5, Math.min(11, (footWpx - 6) / Math.max(1, nPileLong * 1.25)));
      const rawLenP = shaftBelowM * svV;
      const maxLenP = H - yCapTop - capHpx - 18;
      const truncP = rawLenP > maxLenP + 1;
      const lenP = clamp(rawLenP, 24, maxLenP);
      const pSpansEl = [];
      for (let i = 0; i < nPileLong; i++) {
        const px2 = sx + (i - (nPileLong - 1) / 2) * Math.min(sgEl * svH, (footWpx - wP - 6) / Math.max(1, nPileLong - 1)) - wP / 2;
        pSpansEl.push([px2, px2 + wP]);
        s += `<rect x="${px2.toFixed(1)}" y="${(yCapTop + capHpx).toFixed(1)}" width="${wP.toFixed(1)}" height="${lenP.toFixed(1)}" fill="url(#dlConcGrad)" stroke="var(--sketch)" stroke-width="1"/>`;
      }
      s += drawPccBetweenPiles(sx - footWpx / 2 - 2, sx + footWpx / 2 + 2, yCapTop + capHpx, 2.8, pSpansEl);
      if (truncP) s += drawBreakZigZag(sx - footWpx / 2 + 2, sx + footWpx / 2 - 2, yCapTop + capHpx + lenP);
      const leValid = Number.isFinite(Number(f.Le)) && Number(f.Le) > 0;
      const lenLbl = (leValid && Math.abs(Number(f.Le) - shaftBelowM) > 0.25)
        ? `L=${f1d(shaftBelowM)}m (Le=${f1d(f.Le)})`
        : `L=${f1d(shaftBelowM)}m`;
      s += dimV(sx + footWpx / 2 + 10, yCapTop + capHpx, yCapTop + capHpx + lenP, lenLbl, "r");
      if (pileCodeInfo && pileCodeInfo.tcViol) {
        s += `<text x="${sx}" y="${H - 5}" font-size="7.4" font-weight="800" text-anchor="middle" fill="var(--red)">tc=${f2d(capT)}m &lt; 1.5D (${f2d(pileCodeInfo.tcMinReq)}m)!</text>`;
      }
    } else if (f.kind === "well") {
      // [#5] Draw single OR twin/multi wells in Elevation with 37° curb bevel + bottom plug + non-colliding Df dim!
      const dW = f.D || 5, diW = f.di || Math.max(2, dW - 1.4);
      const rawLenW = Math.max(2, (f.Df || 14) - capT) * svV;
      const maxLenW = H - yCapTop - capHpx - 18;
      const truncW = rawLenW > maxLenW + 1;
      const lenW = clamp(rawLenW, 24, maxLenW);
      let wOuterRight = sx + footWpx / 2;
      if (nWEl >= 2) {
        const wEach = clamp(dW * svH, 16, (footWpx - (nWEl - 1) * 5 - 6) / nWEl);
        const diEach = clamp(wEach * (diW / Math.max(1, dW)), 6, wEach - 5);
        const stepEl = Math.min((dW + 1.0) * svH, Math.max(wEach + 4, (footWpx - wEach - 6) / (nWEl - 1)));
        for (let iw = 0; iw < nWEl; iw++) {
          const xw = sx + (iw - (nWEl - 1) / 2) * stepEl;
          s += drawWellShaftSVG(xw, yCapTop + capHpx, wEach, diEach, lenW, truncW);
          wOuterRight = Math.max(wOuterRight, xw + wEach / 2);
        }
      } else {
        const wW = clamp(dW * svH, 18, footWpx * 0.92);
        const diPx = clamp(wW * (diW / Math.max(1, dW)), 6, wW - 6);
        s += drawWellShaftSVG(sx, yCapTop + capHpx, wW, diPx, lenW, truncW);
        wOuterRight = Math.max(wOuterRight, sx + wW / 2);
      }
      // Offset Df dimension strictly past Math.max(well outer edge, overhanging well cap right edge)!
      s += dimV(Math.max(wOuterRight, sx + footWpx / 2) + 10, topY, yCapTop + capHpx + lenW, `Df=${f1d(f.Df || 14)}m`, "r");
    } else {
      const yBotF = yCapTop + capHpx;
      s += `<rect x="${(sx - footWpx / 2 - 2).toFixed(1)}" y="${yBotF.toFixed(1)}" width="${(footWpx + 4).toFixed(1)}" height="3.5" fill="var(--line)" stroke="var(--sketch)" stroke-width="0.6"/>`;
      s += dimV(sx + footWpx / 2 + 10, topY, yBotF, `Df=${f1d(dfReal)}m`, "r");
      if (isAbutF) {
        s += `<text x="${(sx - footWpx / 2 + 4).toFixed(1)}" y="${(yCapTop - 3).toFixed(1)}" font-size="6.8" font-weight="700" fill="var(--ink2)">Heel</text>`;
        s += `<text x="${(sx + footWpx / 2 - 4).toFixed(1)}" y="${(yCapTop - 3).toFixed(1)}" font-size="6.8" font-weight="700" text-anchor="end" fill="var(--ink2)">Toe</text>`;
      }
      const warnAbove = scourVal > 0 && dfReal < scourVal;
      s += `<text x="${sx}" y="${Math.min(H - 12, yBotF + 15).toFixed(1)}" font-size="8.0" font-weight="700" text-anchor="middle" fill="${warnAbove ? "var(--red)" : "var(--ink)"}">t=${f2d(f.tf)}m · SBC ${f0d(f.sbc)} kPa${warnAbove ? " (ABOVE SCOUR!)" : ""}</text>`;
    }
    if (scourVal > 0) {
      // [#7] Scour line aligned to the exact same GL datum topY and vertical scale svV!
      const sy = clamp(topY + Math.min(scourVal, 35) * svV, topY + 10, H - 18);
      s += `<line x1="266" y1="${sy.toFixed(1)}" x2="508" y2="${sy.toFixed(1)}" stroke="var(--red)" stroke-width="1.3" stroke-dasharray="6 3"/>`;
      s += `<text x="270" y="${(sy - 3.5).toFixed(1)}" font-size="8" font-weight="700" fill="var(--red)" stroke="var(--earth)" stroke-width="2.2" paint-order="stroke">Scour -${f1d(scourVal)}m</text>`;
    }
    return s + `</svg>`;
  }

  window.sketch = proSketch;
  window.sketchLong = proSketchLong;
  window.sketchBox = proSketchBox;
  window.pmPlot = proPmPlot;
  window.foundSVG = proFoundSVG;

  function _redrawLive2DSketches() {
    try {
      const rLive = (typeof res !== "undefined" && res) ? res : null;
      if (!rLive) return;
      const sk = document.getElementById("sketch");
      if (sk && (typeof tab === "undefined" || tab !== "psc")) {
        if (rLive.long) sk.innerHTML = proSketchLong(rLive);
        else if (rLive.P && rLive.P.type === "boxb") sk.innerHTML = proSketchBox(rLive);
        else sk.innerHTML = proSketch(rLive);
      }
      if (typeof tab !== "undefined" && tab === "found" && typeof renderBody === "function") {
        renderBody();
      }
    } catch (e) { console.error("[diagrams_pro redraw]", e); }
  }
  window.addEventListener("dl-component-shapes-changed", _redrawLive2DSketches);

  if (typeof tab !== "undefined" && tab !== "psc" && typeof res !== "undefined" && res) {
    _redrawLive2DSketches();
  }
})();
