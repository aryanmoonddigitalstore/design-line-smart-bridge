/**
 * Design Line Smart Bridge — 3D-Synced 2D Multi-View GFC Engine (v6.11 — K-78)
 * -----------------------------------------------------------------------------
 * 100% driven by live `window.DL_REBAR_SPRAY.evaluateSprayGroups3D(...)` — ZERO
 * hardcoded dummy bars! Every edit to the 3D template (bar dia, count, spacing,
 * multi-row stacking, curtailment/crank, stirrup zoning, visibility, deletion,
 * or custom `Bar Line + Array Path + Gap`) updates ALL 2D views immediately:
 *   1. PLAN VIEW (X-Y) — Concrete outline, dimensions, cut lines A-A / B-B,
 *      IS:2502 / SP:34 Single Representative Bar + Dimensioned Array Path.
 *   2. ELEVATION VIEW — True longitudinal profile, overall & 3-zone dimensions,
 *      Single Representative Bar + Array Path + cut lines A-A / B-B.
 *   3. SECTION A-A (Mid-Span / Mid-Height) — Analytic plane intersection
 *      (Pi_A ∩ 3D polylines): scaled rebar dots for crossing bars + exact
 *      bent polylines with 90°/135° hooks for in-plane bars + callouts + dims.
 *   4. SECTION B-B (End / Support / Hinge / Tip) — Automatically detected &
 *      shown whenever bar arrangement, spacing zone, or section shape changes!
 */
(function () {
  "use strict";

  const PI = Math.PI;

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function fmtMm(v) {
    return `${Math.round(Number(v) || 0)}`;
  }

  function rectPoly(x0, y0, x1, y1) {
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  }

  function circlePoly(cx, cy, r, segs = 48) {
    const pts = [];
    for (let i = 0; i < segs; i++) {
      const a = (2 * PI * i) / segs;
      pts.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]);
    }
    return pts;
  }

  function clipPolyVMin(pts, vMin) {
    if (!Array.isArray(pts) || pts.length < 2) return [];
    const runs = [];
    let cur = [];
    for (let k = 0; k < pts.length - 1; k++) {
      const u0 = Number(pts[k][0]), v0 = Number(pts[k][1]);
      const u1 = Number(pts[k + 1][0]), v1 = Number(pts[k + 1][1]);
      const in0 = v0 >= vMin - 1e-6;
      const in1 = v1 >= vMin - 1e-6;
      if (in0 && in1) {
        if (!cur.length) cur.push([u0, v0]);
        cur.push([u1, v1]);
      } else if (in0 && !in1) {
        const denom = v1 - v0;
        const t = Math.abs(denom) > 1e-9 ? clamp((vMin - v0) / denom, 0, 1) : 0;
        const hit = [u0 + t * (u1 - u0), vMin];
        if (!cur.length) cur.push([u0, v0]);
        if (Math.hypot(hit[0] - cur[cur.length - 1][0], hit[1] - cur[cur.length - 1][1]) > 0.2) cur.push(hit);
        if (cur.length >= 2) runs.push(cur);
        cur = [];
      } else if (!in0 && in1) {
        const denom = v1 - v0;
        const t = Math.abs(denom) > 1e-9 ? clamp((vMin - v0) / denom, 0, 1) : 1;
        const hit = [u0 + t * (u1 - u0), vMin];
        cur = [hit];
        if (Math.hypot(u1 - hit[0], v1 - hit[1]) > 0.2) cur.push([u1, v1]);
      } else {
        if (cur.length >= 2) runs.push(cur);
        cur = [];
      }
    }
    if (cur.length >= 2) runs.push(cur);
    return runs;
  }

  function extractInPlaneRun(poly, nAx, uAx, vAx, tolN = 15) {
    if (!Array.isArray(poly) || poly.length < 2) return null;
    let bestLen = 0, bestPts = [], bestNVals = [];
    let curPts = [], curNVals = [], curLen = 0;
    for (let k = 0; k < poly.length - 1; k++) {
      const p0 = poly[k], p1 = poly[k + 1];
      const n0 = Number(p0[nAx]), n1 = Number(p1[nAx]);
      if (Math.abs(n1 - n0) <= tolN) {
        const u0 = Number(p0[uAx]), v0 = Number(p0[vAx]);
        const u1 = Number(p1[uAx]), v1 = Number(p1[vAx]);
        if (!curPts.length) { curPts = [[u0, v0]]; curNVals = [n0]; }
        curPts.push([u1, v1]);
        curNVals.push(n1);
        curLen += Math.hypot(u1 - u0, v1 - v0);
      } else {
        if (curLen > bestLen && curPts.length >= 2) {
          bestLen = curLen; bestPts = curPts; bestNVals = curNVals;
        }
        curPts = []; curNVals = []; curLen = 0;
      }
    }
    if (curLen > bestLen && curPts.length >= 2) {
      bestLen = curLen; bestPts = curPts; bestNVals = curNVals;
    }
    if (bestLen < 250 || bestPts.length < 2) return null;
    const minN = Math.min(...bestNVals), maxN = Math.max(...bestNVals);
    return { runLen: bestLen, runN: 0.5 * (minN + maxN), runPts: bestPts };
  }

  // =========================================================================
  // 1. EXACT 1:1 MM CONCRETE GEOMETRY & VIEW SPECS FOR ALL 13 COMPONENTS
  //    Coordinates match `rebar_spray_engine.js::getSubDomainInstancesMm` 1:1!
  // =========================================================================
  function getComponentViewSpecs(cid, params) {
    const p = params || {};

    if (cid === "tbeam_3g") {
      const W = Number(p.deckW || 8500), D = Number(p.girderD || 1600), wb = Number(p.webB || 400);
      const st = Number(p.slabT || 225), L = Number(p.span || 18000);
      const nG = Math.max(2, Math.round(Number(p.nGirders || 3)));
      const webH = Math.max(400, D - st);
      const gXs = (Array.isArray(p.girderYmm) && p.girderYmm.length >= 2)
        ? p.girderYmm.map(Number)
        : (() => {
            const spG = p.girderSp ? Number(p.girderSp) : (W - 1600) / Math.max(1, nG - 1);
            return Array.from({ length: nG }, (_, i) => -0.5 * (nG - 1) * spG + i * spG);
          })();
      const hw = 0.5 * W, hl = 0.5 * L;
      const hh = Math.min(150, Math.max(80, Math.round(0.40 * wb)));
      const cbW = 450, cbH = 950, topCbW = Math.round(0.38 * cbW), kneeCbW = Math.round(0.52 * cbW);
      const secPoly = [
        [-hw, D + cbH], [-hw + topCbW, D + cbH], [-hw + kneeCbW, D + 330], [-hw + cbW, D + 75], [-hw + cbW, D],
        [hw - cbW, D], [hw - cbW, D + 75], [hw - kneeCbW, D + 330], [hw - topCbW, D + cbH], [hw, D + cbH],
        [hw, webH],
      ];
      for (let i = gXs.length - 1; i >= 0; i--) {
        const gx = gXs[i];
        secPoly.push(
          [gx + 0.5 * wb + hh, webH], [gx + 0.5 * wb, webH - hh], [gx + 0.5 * wb, 0],
          [gx - 0.5 * wb, 0], [gx - 0.5 * wb, webH - hh], [gx - 0.5 * wb - hh, webH]
        );
      }
      secPoly.push([-hw, webH]);
      const gSp = gXs.length >= 2 ? Math.round(Math.abs(gXs[1] - gXs[0])) : 0;
      const secDimsH = [{ a: -hw, b: hw, v: D + cbH, side: "top", tier: 1, lbl: `W = ${fmtMm(W)}` }];
      if (gSp > 0) secDimsH.push({ a: gXs[0], b: gXs[1], v: 0, side: "bot", tier: 1, lbl: `c/c ${fmtMm(gSp)}` });
      secDimsH.push({ a: gXs[0] - 0.5 * wb, b: gXs[0] + 0.5 * wb, v: 0, side: "bot", tier: 2, lbl: `bw=${fmtMm(wb)}` });
      const secDimsV = [
        { a: webH, b: D, u: -hw, side: "left", tier: 1, lbl: `ds=${fmtMm(st)}` },
        { a: 0, b: webH, u: -hw, side: "left", tier: 1, lbl: `${fmtMm(webH)}` },
        { a: 0, b: D, u: -hw, side: "left", tier: 2, lbl: `D = ${fmtMm(D)}` },
      ];
      return {
        title: "RCC T-BEAM SUPERSTRUCTURE + DECK SLAB",
        plan: {
          title: "PLAN VIEW (DECK TOP & GIRDER WEBS)",
          uAxis: 1, vAxis: 0, // u = Y (span), v = X (width)
          outlines: [rectPoly(-hl, -hw, hl, hw)],
          dashed: gXs.map(gx => rectPoly(-hl, gx - 0.5 * wb, hl, gx + 0.5 * wb)),
          dimsH: [{ a: -hl, b: hl, v: hw, side: "top", tier: 1, lbl: `SPAN L = ${fmtMm(L)}` }],
          dimsV: [{ a: -hw, b: hw, u: -hl, side: "left", tier: 1, lbl: `DECK W = ${fmtMm(W)}` }],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * L, lbl: "B" },
        },
        elevation: {
          title: "LONGITUDINAL ELEVATION (ALONG SPAN)",
          uAxis: 1, vAxis: 2, // u = Y (span), v = Z (depth)
          outlines: [rectPoly(-hl, 0, hl, D)],
          dashed: [[[-hl, webH], [hl, webH]]],
          dimsH: [{ a: -hl, b: hl, v: D, side: "top", tier: 1, lbl: `SPAN L = ${fmtMm(L)}` }],
          dimsV: [
            { a: 0, b: D, u: -hl, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
            { a: webH, b: D, u: hl, side: "right", tier: 1, lbl: `${fmtMm(st)}` },
          ],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * L, lbl: "B" },
          zonedAxisLen: L,
          zonedU0: -hl,
        },
        secA: {
          title: "SECTION A-A (AT MID-SPAN)",
          normalAxis: 1, coordMm: 0, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: [secPoly], voids: [], dimsH: secDimsH, dimsV: secDimsV,
        },
        secB: {
          title: "SECTION B-B (AT SUPPORT / END ZONE)",
          normalAxis: 1, coordMm: -0.42 * L, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: [secPoly], voids: [], dimsH: secDimsH, dimsV: secDimsV,
        },
      };
    }

    if (cid === "psci_girder") {
      const W = Number(p.deckW || 8400), D = Number(p.girderD || 2720), wb = Number(p.webB || 300);
      const bulb = Number(p.bulbW || 900), st = Number(p.slabT || 220), L = Number(p.span || 44500);
      const nG = Math.max(2, Math.round(Number(p.nGirders || 4)));
      const webH = Math.max(600, D - st), hw = 0.5 * W, hl = 0.5 * L;
      const ebLen = Math.min(Math.max(1200, Number(p.endBlockL || Math.min(2300, 0.08 * L))), 0.22 * L);
      const tapLen = Math.min(Math.max(1000, Number(p.taperL || Math.min(2000, 0.07 * L))), 0.20 * L);
      const gXs = (Array.isArray(p.girderYmm) && p.girderYmm.length >= 2)
        ? p.girderYmm.map(Number)
        : (() => {
            const spG = p.girderSp ? Number(p.girderSp) : (W - 1800) / Math.max(1, nG - 1);
            return Array.from({ length: nG }, (_, i) => -0.5 * (nG - 1) * spG + i * spG);
          })();
      const topFw = Number(p.topFlangeW || Math.max(bulb, wb + 340));
      const zBot = Math.min(260, Math.round(0.12 * webH)), zBotH = Math.min(460, zBot + 190);
      const zTopF = webH - Math.min(150, Math.round(0.07 * webH)), zTopH = zTopF - Math.min(120, Math.round(0.05 * webH));
      const buildOutlinesForWebW = curWb => gXs.map(gx => {
        if (curWb >= bulb - 8) {
          return [
            [gx - 0.5 * topFw, webH], [gx + 0.5 * topFw, webH],
            [gx + 0.5 * topFw, zTopF], [gx + 0.5 * bulb, zTopH],
            [gx + 0.5 * bulb, 0], [gx - 0.5 * bulb, 0],
            [gx - 0.5 * bulb, zTopH], [gx - 0.5 * topFw, zTopF],
          ];
        }
        return [
          [gx - 0.5 * topFw, webH], [gx + 0.5 * topFw, webH],
          [gx + 0.5 * topFw, zTopF], [gx + 0.5 * curWb, zTopH],
          [gx + 0.5 * curWb, zBotH], [gx + 0.5 * bulb, zBot],
          [gx + 0.5 * bulb, 0], [gx - 0.5 * bulb, 0],
          [gx - 0.5 * bulb, zBot], [gx - 0.5 * curWb, zBotH],
          [gx - 0.5 * curWb, zTopH], [gx - 0.5 * topFw, zTopF],
        ];
      });
      const midOutlines = buildOutlinesForWebW(wb);
      const endOutlines = buildOutlinesForWebW(bulb);
      const gSp = gXs.length >= 2 ? Math.round(Math.abs(gXs[1] - gXs[0])) : 0;
      const dHMid = [{ a: gXs[0] - 0.5 * topFw, b: gXs[gXs.length - 1] + 0.5 * topFw, v: webH + 160, side: "top", tier: 1, lbl: `${nG} Girders · tf=${fmtMm(topFw)}` }];
      if (gSp > 0) dHMid.push({ a: gXs[0], b: gXs[1], v: 0, side: "bot", tier: 1, lbl: `c/c ${fmtMm(gSp)}` });
      dHMid.push({ a: gXs[0] - 0.5 * bulb, b: gXs[0] + 0.5 * bulb, v: 0, side: "bot", tier: 2, lbl: `bulb=${fmtMm(bulb)} / web=${fmtMm(wb)}` });
      const dV = [
        { a: 0, b: webH, u: gXs[0] - 0.5 * topFw, side: "left", tier: 1, lbl: `H_precast = ${fmtMm(webH)}` },
      ];
      return {
        title: "PRECAST 3-ZONE PSC L-GIRDER / I-BEAM (+ INTERFACE LOOPS)",
        _axisSpanMm: L,
        _psciZoneOutlinesAtCoord: yCoord => {
          const distEnd = Math.max(0, hl - Math.abs(yCoord));
          if (distEnd <= ebLen) return { outlines: endOutlines, zoneLbl: `END-BLOCK (${fmtMm(bulb)}mm SOLID)` };
          if (distEnd <= ebLen + tapLen) {
            const fT = (distEnd - ebLen) / Math.max(1, tapLen);
            const wCur = Math.round(bulb + (wb - bulb) * fT);
            return { outlines: buildOutlinesForWebW(wCur), zoneLbl: `WEB TAPER (bw=${wCur}mm)` };
          }
          return { outlines: midOutlines, zoneLbl: `MID-SPAN BULB-I (bw=${fmtMm(wb)}mm)` };
        },
        plan: {
          title: "PLAN VIEW (3-ZONE PRECAST L-GIRDERS: END-BLOCK · TAPER · MID)",
          uAxis: 1, vAxis: 0,
          outlines: gXs.map(gx => rectPoly(-hl, gx - 0.5 * topFw, hl, gx + 0.5 * topFw)),
          dashed: [
            ...gXs.map(gx => rectPoly(-hl + ebLen + tapLen, gx - 0.5 * wb, hl - ebLen - tapLen, gx + 0.5 * wb)),
            ...gXs.map(gx => rectPoly(-hl, gx - 0.5 * bulb, -hl + ebLen, gx + 0.5 * bulb)),
            ...gXs.map(gx => rectPoly(hl - ebLen, gx - 0.5 * bulb, hl, gx + 0.5 * bulb)),
          ],
          dimsH: [
            { a: -hl, b: hl, v: hw, side: "top", tier: 1, lbl: `GIRDER L = ${fmtMm(L)}` },
            { a: -hl, b: -hl + ebLen, v: -hw, side: "bot", tier: 1, lbl: `EB=${fmtMm(ebLen)}` },
            { a: -hl + ebLen, b: -hl + ebLen + tapLen, v: -hw, side: "bot", tier: 1, lbl: `TAP=${fmtMm(tapLen)}` },
          ],
          dimsV: [{ a: gXs[0] - 0.5 * topFw, b: gXs[gXs.length - 1] + 0.5 * topFw, u: -hl, side: "left", tier: 1, lbl: `W_g = ${fmtMm(gXs[gXs.length - 1] - gXs[0] + topFw)}` }],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -hl + 0.5 * ebLen, lbl: "B" },
        },
        elevation: {
          title: "LONGITUDINAL ELEVATION (3-ZONE END-BLOCK · TAPER · MID-SPAN)",
          uAxis: 1, vAxis: 2,
          outlines: [rectPoly(-hl, 0, hl, webH)],
          dashed: [
            [[-hl, webH + st], [hl, webH + st]],
            [[-hl + ebLen, 0], [-hl + ebLen, webH]],
            [[-hl + ebLen + tapLen, zBotH], [-hl + ebLen + tapLen, zTopH]],
            [[hl - ebLen, 0], [hl - ebLen, webH]],
            [[hl - ebLen - tapLen, zBotH], [hl - ebLen - tapLen, zTopH]],
            [[-hl + ebLen, zBot], [hl - ebLen, zBot]],
          ],
          dimsH: [
            { a: -hl, b: hl, v: webH + st, side: "top", tier: 1, lbl: `GIRDER L = ${fmtMm(L)}` },
            { a: -hl, b: -hl + ebLen, v: 0, side: "bot", tier: 1, lbl: `EB=${fmtMm(ebLen)}` },
            { a: -hl + ebLen, b: -hl + ebLen + tapLen, v: 0, side: "bot", tier: 1, lbl: `TAP=${fmtMm(tapLen)}` },
          ],
          dimsV: [
            { a: 0, b: webH, u: -hl, side: "left", tier: 1, lbl: `H=${fmtMm(webH)}` },
          ],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -hl + 0.5 * ebLen, lbl: "B" },
          zonedAxisLen: L,
          zonedU0: -hl,
        },
        secA: {
          title: "SECTION A-A (MID-SPAN BULB-I SECTION)",
          normalAxis: 1, coordMm: 0, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: midOutlines, voids: [], dimsH: dHMid, dimsV: dV,
        },
        secB: {
          title: "SECTION B-B (SOLID END-BLOCK & BURSTING ZONE)",
          normalAxis: 1, coordMm: -hl + 0.5 * ebLen, bandMm: 240, uAxis: 0, vAxis: 2,
          outlines: endOutlines, voids: [], dimsH: dHMid, dimsV: dV,
          forceChangeReason: `Solid End-Block width ${fmtMm(bulb)} mm (vs web ${fmtMm(wb)} mm) + Anchorage Bursting Zone`,
        },
      };
    }

    if (cid === "psc_box_1cell") {
      const W = Number(p.deckW || 10500), D = Number(p.boxD || 2100), botW = Number(p.botW || 5200);
      const wt = Number(p.webT || 420), tt = Number(p.topT || 260), bt = Number(p.botT || 260), L = Number(p.span || 35000);
      const hw = 0.5 * W, hbw = 0.5 * botW, hl = 0.5 * L;
      const hTopBox = hbw + 0.16 * (hw - hbw);
      const htT = 280, htB = 200;
      const cbW = 450, cbH = 950, topCbW = Math.round(0.38 * cbW), kneeCbW = Math.round(0.52 * cbW);
      const outer = [
        [-hw, D + cbH], [-hw + topCbW, D + cbH], [-hw + kneeCbW, D + 330], [-hw + cbW, D + 75], [-hw + cbW, D],
        [hw - cbW, D], [hw - cbW, D + 75], [hw - kneeCbW, D + 330], [hw - topCbW, D + cbH], [hw, D + cbH],
        [hw, D - 0.72 * tt], [hTopBox, D - tt], [hbw, 0], [-hbw, 0], [-hTopBox, D - tt], [-hw, D - 0.72 * tt],
      ];
      const inner = [
        [-hbw + wt + htB, bt], [hbw - wt - htB, bt], [hbw - wt, bt + htB],
        [hTopBox - wt, D - tt - htT], [hTopBox - wt - htT, D - tt],
        [-hTopBox + wt + htT, D - tt], [-hTopBox + wt, D - tt - htT], [-hbw + wt, bt + htB],
      ];
      const dH = [
        { a: -hw, b: hw, v: D + cbH, side: "top", tier: 1, lbl: `DECK W = ${fmtMm(W)}` },
        { a: -hbw, b: hbw, v: 0, side: "bot", tier: 1, lbl: `BOT W = ${fmtMm(botW)}` },
        { a: -hbw, b: -hbw + wt, v: 0, side: "bot", tier: 2, lbl: `tw=${fmtMm(wt)}` },
      ];
      const dV = [
        { a: 0, b: D, u: -hw, side: "left", tier: 1, lbl: `D = ${fmtMm(D)}` },
        { a: D - tt, b: D, u: hw, side: "right", tier: 1, lbl: `tt=${fmtMm(tt)}` },
        { a: 0, b: bt, u: hw, side: "right", tier: 1, lbl: `bt=${fmtMm(bt)}` },
      ];
      return {
        title: "SINGLE-CELL PSC BOX GIRDER",
        plan: {
          title: "PLAN VIEW (TOP DECK & TWIN BOX WEBS)",
          uAxis: 1, vAxis: 0,
          outlines: [rectPoly(-hl, -hw, hl, hw)],
          dashed: [
            rectPoly(-hl, -hbw, hl, -hbw + wt),
            rectPoly(-hl, hbw - wt, hl, hbw),
          ],
          dimsH: [{ a: -hl, b: hl, v: hw, side: "top", tier: 1, lbl: `SPAN L = ${fmtMm(L)}` }],
          dimsV: [
            { a: -hw, b: hw, u: -hl, side: "left", tier: 1, lbl: `W = ${fmtMm(W)}` },
            { a: -hbw, b: hbw, u: hl, side: "right", tier: 1, lbl: `BOT=${fmtMm(botW)}` },
          ],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * L, lbl: "B" },
        },
        elevation: {
          title: "LONGITUDINAL ELEVATION (BOX GIRDER)",
          uAxis: 1, vAxis: 2,
          outlines: [rectPoly(-hl, 0, hl, D)],
          dashed: [[[-hl, D - tt], [hl, D - tt]], [[-hl, bt], [hl, bt]]],
          dimsH: [{ a: -hl, b: hl, v: D, side: "top", tier: 1, lbl: `SPAN L = ${fmtMm(L)}` }],
          dimsV: [{ a: 0, b: D, u: -hl, side: "left", tier: 1, lbl: `D = ${fmtMm(D)}` }],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * L, lbl: "B" },
          zonedAxisLen: L,
          zonedU0: -hl,
        },
        secA: {
          title: "SECTION A-A (AT MID-SPAN)",
          normalAxis: 1, coordMm: 0, bandMm: 260, uAxis: 0, vAxis: 2,
          outlines: [outer], voids: [inner], dimsH: dH, dimsV: dV,
        },
        secB: {
          title: "SECTION B-B (AT SUPPORT / HIGH-SHEAR ZONE)",
          normalAxis: 1, coordMm: -0.42 * L, bandMm: 260, uAxis: 0, vAxis: 2,
          outlines: [outer], voids: [inner], dimsH: dH, dimsV: dV,
        },
      };
    }

    if (cid === "solid_slab") {
      const W = Number(p.slW || 8500), D = Number(p.slD || 750), L = Number(p.slL || p.span || 10000);
      const cbW = Number(p.cbW || 450), cbH = Number(p.cbH || 950);
      const topW = Math.round(0.38 * cbW), kneeW = Math.round(0.52 * cbW);
      const hw = 0.5 * W, hl = 0.5 * L;
      const secPoly = [
        [-hw, 0], [hw, 0], [hw, D + cbH], [hw - topW, D + cbH], [hw - kneeW, D + 330], [hw - cbW, D + 75], [hw - cbW, D],
        [-hw + cbW, D], [-hw + cbW, D + 75], [-hw + kneeW, D + 330], [-hw + topW, D + cbH], [-hw, D + cbH],
      ];
      // Zoomed Right Crash Barrier + Slab Edge Concrete Contour for DETAIL 'X' (IRC:5 Fig. 7)
      const cbCutU = hw - cbW - 380;
      const cbCutV = Math.max(0, D - 320);
      const detailCbPoly = [
        [cbCutU, cbCutV], [hw, cbCutV], [hw, D + cbH], [hw - topW, D + cbH],
        [hw - kneeW, D + 330], [hw - cbW, D + 75], [hw - cbW, D], [cbCutU, D],
      ];
      const dH = [
        { a: -hw, b: hw, v: D + cbH, side: "top", tier: 1, lbl: `OVERALL W = ${fmtMm(W)}` },
        { a: -hw + cbW, b: hw - cbW, v: D + cbH, side: "top", tier: 2, lbl: `CARRIAGEWAY = ${fmtMm(W - 2 * cbW)}` },
        { a: -hw, b: -hw + cbW, v: 0, side: "bot", tier: 1, lbl: `CB=${fmtMm(cbW)}` },
        { a: hw - topW, b: hw, v: D + cbH, side: "top", tier: 2, lbl: `TOP=${fmtMm(topW)}` },
      ];
      const dV = [
        { a: 0, b: D, u: -hw, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
        { a: D, b: D + cbH, u: -hw, side: "left", tier: 1, lbl: `CB=${fmtMm(cbH)}` },
        { a: 0, b: D + cbH, u: -hw, side: "left", tier: 2, lbl: `H=${fmtMm(D + cbH)}` },
      ];
      return {
        title: "DECK SLAB + M40 NEW JERSEY CRASH BARRIER (IRC:5)",
        plan: {
          title: "PLAN VIEW (DECK SLAB & CRASH BARRIERS)",
          uAxis: 1, vAxis: 0,
          outlines: [rectPoly(-hl, -hw, hl, hw)],
          dashed: [rectPoly(-hl, -hw, hl, -hw + cbW), rectPoly(-hl, hw - cbW, hl, hw)],
          centerlines: [[[-hl - 180, 0], [hl + 180, 0]]],
          dimsH: [{ a: -hl, b: hl, v: hw, side: "top", tier: 1, lbl: `SPAN L = ${fmtMm(L)}` }],
          dimsV: [{ a: -hw, b: hw, u: -hl, side: "left", tier: 1, lbl: `W = ${fmtMm(W)}` }],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * L, lbl: "B" },
        },
        elevation: {
          title: "LONGITUDINAL ELEVATION (SLAB & CRASH BARRIER)",
          uAxis: 1, vAxis: 2,
          outlines: [rectPoly(-hl, 0, hl, D + cbH)],
          dashed: [[[-hl, D], [hl, D]], [[-hl, D + 330], [hl, D + 330]]],
          dimsH: [{ a: -hl, b: hl, v: D + cbH, side: "top", tier: 1, lbl: `SPAN L = ${fmtMm(L)}` }],
          dimsV: [
            { a: 0, b: D, u: -hl, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
            { a: D, b: D + cbH, u: -hl, side: "left", tier: 1, lbl: `CB=${fmtMm(cbH)}` },
            { a: 0, b: D + cbH, u: -hl, side: "left", tier: 2, lbl: `H=${fmtMm(D + cbH)}` },
          ],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * L, lbl: "B" },
        },
        secA: {
          title: "SECTION A-A (AT MID-SPAN)",
          normalAxis: 1, coordMm: 0, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: [secPoly], voids: [], centerlines: [[[0, -120], [0, D + cbH + 120]]],
          dimsH: dH, dimsV: dV,
        },
        secB: {
          title: "SECTION B-B (AT SUPPORT / CRANKED ZONE)",
          normalAxis: 1, coordMm: -0.42 * L, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: [secPoly], voids: [], centerlines: [[[0, -120], [0, D + cbH + 120]]],
          dimsH: dH, dimsV: dV,
        },
        detailCB: {
          title: "DETAIL 'X' — M40 NEW JERSEY CRASH BARRIER (IRC:5 FIG. 7)",
          normalAxis: 1, coordMm: 0, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: [detailCbPoly], voids: [],
          clipBox: { minU: cbCutU - 20, maxU: hw + 20, minV: cbCutV - 20, maxV: D + cbH + 20 },
          dimsH: [
            { a: hw - topW, b: hw, v: D + cbH, side: "top", tier: 1, lbl: `TOP=${fmtMm(topW)}` },
            { a: hw - kneeW, b: hw, v: D + cbH, side: "top", tier: 2, lbl: `KNEE=${fmtMm(kneeW)}` },
            { a: hw - cbW, b: hw, v: cbCutV, side: "bot", tier: 1, lbl: `BASE=${fmtMm(cbW)}` },
          ],
          dimsV: [
            { a: cbCutV, b: D, u: cbCutU, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
            { a: D, b: D + 75, u: hw - cbW, side: "left", tier: 1, lbl: "75" },
            { a: D, b: D + 330, u: hw - cbW, side: "left", tier: 2, lbl: "330" },
            { a: D, b: D + cbH, u: cbCutU, side: "left", tier: 2, lbl: `CB H=${fmtMm(cbH)}` },
          ],
        },
      };
    }

    if (cid === "box_2cell") {
      const nC = Math.max(1, Math.round(Number(p.nCells || 2)));
      const cw = Number(p.cellW || 4000), ch = Number(p.cellH || 3500), wt = Number(p.wallT || 450), bl = Number(p.barrel || 12000);
      const tw = nC * cw + (nC + 1) * wt, th = ch + 2 * wt, htw = 0.5 * tw, hbl = 0.5 * bl, hn = 300;
      const voids = [];
      for (let c = 0; c < nC; c++) {
        const x0 = -htw + wt + c * (cw + wt), x1 = x0 + cw;
        voids.push([
          [x0 + hn, wt], [x1 - hn, wt], [x1, wt + hn], [x1, wt + ch - hn],
          [x1 - hn, wt + ch], [x0 + hn, wt + ch], [x0, wt + ch - hn], [x0, wt + hn],
        ]);
      }
      const dH = [
        { a: -htw, b: htw, v: th, side: "top", tier: 1, lbl: `TOTAL W = ${fmtMm(tw)}` },
        { a: -htw + wt, b: -htw + wt + cw, v: 0, side: "bot", tier: 1, lbl: `CELL=${fmtMm(cw)}` },
        { a: -htw, b: -htw + wt, v: 0, side: "bot", tier: 2, lbl: `t=${fmtMm(wt)}` },
      ];
      const dV = [
        { a: 0, b: th, u: -htw, side: "left", tier: 1, lbl: `H = ${fmtMm(th)}` },
        { a: wt, b: wt + ch, u: htw, side: "right", tier: 1, lbl: `Hc=${fmtMm(ch)}` },
        { a: 0, b: wt, u: htw, side: "right", tier: 1, lbl: `${fmtMm(wt)}` },
      ];
      const wallDashed = [];
      for (let w = 0; w <= nC; w++) {
        const xw = -htw + w * (cw + wt);
        wallDashed.push(rectPoly(xw, -hbl, xw + wt, hbl));
      }
      return {
        title: `${nC}-CELL RCC BOX CULVERT / BRIDGE`,
        plan: {
          title: "PLAN VIEW (BARREL & CELL WALLS)",
          uAxis: 0, vAxis: 1,
          outlines: [rectPoly(-htw, -hbl, htw, hbl)],
          dashed: wallDashed,
          dimsH: [{ a: -htw, b: htw, v: hbl, side: "top", tier: 1, lbl: `TOTAL SPAN = ${fmtMm(tw)}` }],
          dimsV: [{ a: -hbl, b: hbl, u: -htw, side: "left", tier: 1, lbl: `BARREL = ${fmtMm(bl)}` }],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.40 * tw, lbl: "B" },
        },
        elevation: {
          title: "LONGITUDINAL BARREL ELEVATION",
          uAxis: 1, vAxis: 2,
          outlines: [rectPoly(-hbl, 0, hbl, th)],
          dashed: [[[-hbl, wt], [hbl, wt]], [[-hbl, th - wt], [hbl, th - wt]]],
          dimsH: [{ a: -hbl, b: hbl, v: th, side: "top", tier: 1, lbl: `BARREL = ${fmtMm(bl)}` }],
          dimsV: [{ a: 0, b: th, u: -hbl, side: "left", tier: 1, lbl: `H = ${fmtMm(th)}` }],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * bl, lbl: "B" },
        },
        secA: {
          title: "SECTION A-A (CROSS-SECTION AT MID-BARREL)",
          normalAxis: 1, coordMm: 0, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: [rectPoly(-htw, 0, htw, th)], voids, dimsH: dH, dimsV: dV,
        },
        secB: {
          title: "SECTION B-B (BARREL END / HEADWALL ZONE)",
          normalAxis: 1, coordMm: -0.42 * bl, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: [rectPoly(-htw, 0, htw, th)], voids, dimsH: dH, dimsV: dV,
        },
      };
    }

    if (cid === "cross_girder") {
      // Authentic End Diaphragm / Cross-Girder per 005 Cross Girder.dxf & 02 PSC GAD2 (Deck Flange + Exp Joint Recess + 100T Jacking Pads + Girder Soffit Clearance!)
      const L = Number(p.cgL || 6200), W = Number(p.cgW || 350), D = Number(p.cgD || 1350);
      const hl = 0.5 * L, hw = 0.5 * W;
      const slabT = Math.min(240, Math.max(200, Math.round(0.17 * D)));
      const ovh = 600, hlTot = hl + ovh;
      const cbW = 450, cbH = 950, topCbW = Math.round(0.38 * cbW), kneeCbW = Math.round(0.52 * cbW);
      const extSpanY = 550, extOutY = 320, ejW = 120, ejH = 100, jackH = 100;
      const nG = L >= 7000 ? 4 : 3;
      const spG = (L - 700) / Math.max(1, nG - 1);
      const gxs = Array.from({ length: nG }, (_, i) => -0.5 * (nG - 1) * spG + i * spG);
      // Elevation outline: Deck + Crash Barriers + Core Diaphragm + 100T Jacking Pad Steps below Z=0
      const deckCbElev = [
        [-hlTot, D - slabT], [-hl, D - slabT], [-hl, 0], [hl, 0], [hl, D - slabT], [hlTot, D - slabT],
        [hlTot, D + cbH], [hlTot - topCbW, D + cbH], [hlTot - kneeCbW, D + 330], [hlTot - cbW, D + 75], [hlTot - cbW, D],
        [-hlTot + cbW, D], [-hlTot + cbW, D + 75], [-hlTot + kneeCbW, D + 330], [-hlTot + topCbW, D + cbH], [-hlTot, D + cbH],
      ];
      const jackPads = [];
      for (let gi = 0; gi < nG - 1; gi++) {
        jackPads.push(rectPoly(gxs[gi] + 280, -jackH, gxs[gi] + 760, 0));
        jackPads.push(rectPoly(gxs[gi + 1] - 760, -jackH, gxs[gi + 1] - 280, 0));
      }
      const girderDashElev = gxs.map(gx => rectPoly(gx - 210, -250, gx + 210, D - slabT));
      const girderDashPlan = gxs.map(gx => rectPoly(gx - 210, -hw - extOutY, gx + 210, hw + extSpanY));
      // Section A-A (Mid-bay T-Diaphragm with Deck Slab + Expansion Joint Recess) & Section B-B (at 100T Jacking Pad)
      const secPolyA = [
        [-hw, 0], [hw, 0], [hw, D - slabT - 80], [hw + extSpanY, D - slabT], [hw + extSpanY, D],
        [-hw - extOutY + ejW, D], [-hw - extOutY + ejW, D - ejH], [-hw - extOutY, D - ejH], [-hw - extOutY, D - slabT], [-hw, D - slabT],
      ];
      const secPolyB = [
        [-hw, -jackH], [hw, -jackH], [hw, D - slabT - 80], [hw + extSpanY, D - slabT], [hw + extSpanY, D],
        [-hw - extOutY + ejW, D], [-hw - extOutY + ejW, D - ejH], [-hw - extOutY, D - ejH], [-hw - extOutY, D - slabT], [-hw, D - slabT],
      ];
      const dHS = [
        { a: -hw, b: hw, v: 0, side: "bot", tier: 1, lbl: `bw=${fmtMm(W)}` },
        { a: -hw - extOutY, b: hw + extSpanY, v: D, side: "top", tier: 1, lbl: `FLG=${fmtMm(W + extSpanY + extOutY)}` },
      ];
      const dVS = [
        { a: 0, b: D, u: -hw - extOutY, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
        { a: D - slabT, b: D, u: hw + extSpanY, side: "right", tier: 1, lbl: `ts=${fmtMm(slabT)}` },
      ];
      return {
        title: "RCC END DIAPHRAGM / CROSS-GIRDER (005 DXF — WITH 100T JACK PADS & EXP. RECESS)",
        plan: {
          title: "PLAN VIEW (END DIAPHRAGM, DECK & MAIN GIRDERS)",
          uAxis: 0, vAxis: 1,
          outlines: [rectPoly(-hlTot, -hw - extOutY, hlTot, hw + extSpanY)],
          dashed: [rectPoly(-hl, -hw, hl, hw), ...girderDashPlan],
          dimsH: [
            { a: -hlTot, b: hlTot, v: hw + extSpanY, side: "top", tier: 1, lbl: `DECK W = ${fmtMm(2 * hlTot)}` },
            { a: -hl, b: hl, v: -hw - extOutY, side: "bot", tier: 1, lbl: `DIAPH L = ${fmtMm(L)}` },
          ],
          dimsV: [{ a: -hw, b: hw, u: -hlTot, side: "left", tier: 1, lbl: `bw=${fmtMm(W)}` }],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: Math.round(gxs[0] + 520), lbl: "B" },
        },
        elevation: {
          title: "ELEVATION VIEW (END DIAPHRAGM, 100T JACK PADS & GIRDER CLEARANCE)",
          uAxis: 0, vAxis: 2,
          outlines: [deckCbElev, ...jackPads],
          dashed: [[[-hlTot, D - slabT], [hlTot, D - slabT]], ...girderDashElev],
          dimsH: [
            { a: -hlTot, b: hlTot, v: D + cbH, side: "top", tier: 1, lbl: `DECK W = ${fmtMm(2 * hlTot)}` },
            { a: -hl, b: hl, v: -250, side: "bot", tier: 1, lbl: `DIAPH L = ${fmtMm(L)}` },
          ],
          dimsV: [
            { a: 0, b: D, u: -hlTot, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
            { a: -250, b: 0, u: hlTot, side: "right", tier: 1, lbl: "CLR=250" },
          ],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: Math.round(gxs[0] + 520), lbl: "B" },
          zonedAxisLen: L,
          zonedU0: -hl,
        },
        secA: {
          title: "SECTION A-A (MID-BAY — DIAPHRAGM, DECK & EXP. JOINT RECESS)",
          normalAxis: 0, coordMm: 0, bandMm: 180, uAxis: 1, vAxis: 2,
          outlines: [secPolyA], voids: [], dimsH: dHS, dimsV: dVS,
        },
        secB: {
          title: "SECTION B-B (AT 100T HYDRAULIC JACKING SEAT)",
          normalAxis: 0, coordMm: Math.round(gxs[0] + 520), bandMm: 180, uAxis: 1, vAxis: 2,
          outlines: [secPolyB], voids: [], dimsH: dHS,
          dimsV: [...dVS, { a: -jackH, b: 0, u: hw + extSpanY, side: "right", tier: 1, lbl: `JACK=${jackH}` }],
          forceChangeReason: "100T Bearing-Replacement Hydraulic Jacking Seat (+100 mm step) inboard of Main Girder",
        },
      };
    }

    if (cid === "pier_cap") {
      const L = Number(p.capL || 8500), W = Number(p.capW || 2100), D = Number(p.capD || 1600);
      const stepH = Math.max(0, Number(p.capStepH || 0));
      const isStep = stepH > 10;
      const isLeftStep = String(p.stepSide || "right").trim().toLowerCase() === "left";
      const DHigh = D + (isStep ? stepH : 0);
      const DLeft = isLeftStep ? DHigh : D;
      const DRight = isLeftStep ? D : DHigh;
      const pedHL = Math.max(120, Number(p.pedHL || 250));
      const pedHR = Math.max(120, Number(p.pedHR || 250));
      const twinOff = Math.max(0, Number(p.pierTwinOff || 0));
      const useTwin = isStep || twinOff > 50;
      const rawProf2 = String(p.pier_cap_profile || p.pierCapProfile || "").trim().toLowerCase();
      const rawPt2 = String(p.pier_type || p.pierType || "").trim().toLowerCase();
      const capProf2 = rawProf2 === "flat"
        ? "flat"
        : ((rawProf2 === "curved" || rawProf2 === "hammer")
          ? (rawPt2 === "wall" ? "flat" : "curved")
          : (rawProf2 === "chamfered"
            ? (rawPt2 === "wall" ? "flat" : "chamfered")
            : (rawPt2 === "wall" ? "flat" : "chamfered")));
      const hl = 0.5 * L, hw = 0.5 * W, dTip = Math.max(750, Math.round(0.52 * D)), rHalf = 0.22 * L;
      const dTipDisp = capProf2 === "flat" ? D : dTip;
      const soffitZAt = xMm => {
        if (capProf2 === "flat") return 0;
        const ax = Math.abs(xMm);
        if (ax <= rHalf) return 0;
        const frac = clamp((ax - rHalf) / Math.max(1, hl - rHalf), 0, 1);
        if (capProf2 === "curved") return Math.round(Math.sqrt(Math.max(0, 1 - (1 - frac) * (1 - frac))) * (D - dTip));
        return Math.round(frac * (D - dTip));
      };
      const buildCapElevPoly = topZ => {
        const pts = [[-hl, topZ], [hl, topZ]];
        if (capProf2 === "flat") {
          pts.push([hl, 0], [-hl, 0]);
        } else if (capProf2 === "curved") {
          const nSeg = 10;
          for (let k = 0; k <= nSeg; k++) {
            const xR = rHalf + (1 - k / nSeg) * (hl - rHalf);
            pts.push([Math.round(xR), soffitZAt(xR)]);
          }
          pts.push([-rHalf, 0]);
          for (let k = 1; k <= nSeg; k++) {
            const xL = -(rHalf + (k / nSeg) * (hl - rHalf));
            pts.push([Math.round(xL), soffitZAt(xL)]);
          }
        } else {
          pts.push([hl, D - dTip], [rHalf, 0], [-rHalf, 0], [-hl, D - dTip]);
        }
        return pts;
      };
      const xTipSec = -0.38 * L;
      const zSofTip = soffitZAt(xTipSec);
      const dAtTip = D - zSofTip;
      const nPed = L >= 7500 ? 4 : 3, pedW = 650;
      const spPed = (L - 1500) / Math.max(1, nPed - 1);
      const pedXs = Array.from({ length: nPed }, (_, i) => -0.5 * (nPed - 1) * spPed + i * spPed);
      const profTitleTag = capProf2 === "flat" ? "FLAT RECTANGULAR" : (capProf2 === "curved" ? "CURVED HAMMERHEAD" : "TAPERED HAMMERHEAD");
      if (!useTwin) {
        const pedH = pedHL, pedL = Math.min(650, Math.round(W * 0.34));
        const elevPoly = buildCapElevPoly(D);
        const pedElevPolys = pedXs.map(px => rectPoly(px - 0.5 * pedW, D, px + 0.5 * pedW, D + pedH));
        const pedPlanPolys = pedXs.map(px => rectPoly(px - 0.5 * pedW, -0.5 * pedL, px + 0.5 * pedW, 0.5 * pedL));
        return {
          title: `${profTitleTag} PIER CAP + BEARING PEDESTALS`,
          plan: {
            title: "PLAN VIEW (PIER CAP TOP & BEARING PEDESTALS)",
            uAxis: 0, vAxis: 1,
            outlines: [rectPoly(-hl, -hw, hl, hw)],
            dashed: [rectPoly(-rHalf, -0.4 * W, rHalf, 0.4 * W), ...pedPlanPolys],
            dimsH: [
              { a: -hl, b: hl, v: hw, side: "top", tier: 1, lbl: `CAP L = ${fmtMm(L)}` },
              { a: -rHalf, b: rHalf, v: -hw, side: "bot", tier: 1, lbl: `ROOT=${fmtMm(2 * rHalf)}` },
            ],
            dimsV: [{ a: -hw, b: hw, u: -hl, side: "left", tier: 1, lbl: `W = ${fmtMm(W)}` }],
            cutA: { u: 0, lbl: "A" },
            cutB: { u: xTipSec, lbl: "B" },
          },
          elevation: {
            title: `ELEVATION VIEW (${profTitleTag} & PEDESTALS)`,
            uAxis: 0, vAxis: 2,
            outlines: [elevPoly, ...pedElevPolys],
            dashed: [],
            dimsH: [{ a: -hl, b: hl, v: D + pedH, side: "top", tier: 1, lbl: `CAP L = ${fmtMm(L)}` }],
            dimsV: [
              { a: 0, b: D, u: -hl, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
              { a: D - dTipDisp, b: D, u: hl, side: "right", tier: 1, lbl: `TIP=${fmtMm(dTipDisp)}` },
              { a: D, b: D + pedH, u: hl, side: "right", tier: 1, lbl: `PED=${pedH}` },
            ],
            cutA: { u: 0, lbl: "A" },
            cutB: { u: xTipSec, lbl: "B" },
            zonedAxisLen: L,
            zonedU0: -hl,
          },
          secA: {
            title: "SECTION A-A (AT PIER SUPPORT ROOT)",
            normalAxis: 0, coordMm: 0, bandMm: 220, uAxis: 1, vAxis: 2,
            outlines: [rectPoly(-hw, 0, hw, D), rectPoly(-0.5 * pedL, D, 0.5 * pedL, D + pedH)], voids: [],
            dimsH: [{ a: -hw, b: hw, v: D + pedH, side: "top", tier: 1, lbl: `W = ${fmtMm(W)}` }],
            dimsV: [{ a: 0, b: D, u: -hw, side: "left", tier: 1, lbl: `D = ${fmtMm(D)}` }],
          },
          secB: {
            title: capProf2 === "flat" ? "SECTION B-B (AT CANTILEVER END)" : "SECTION B-B (AT CANTILEVER TAPER)",
            normalAxis: 0, coordMm: xTipSec, bandMm: 220, uAxis: 1, vAxis: 2,
            outlines: [rectPoly(-hw, zSofTip, hw, D)], voids: [],
            dimsH: [{ a: -hw, b: hw, v: D, side: "top", tier: 1, lbl: `W = ${fmtMm(W)}` }],
            dimsV: [{ a: zSofTip, b: D, u: -hw, side: "left", tier: 1, lbl: `d = ${fmtMm(dAtTip)}` }],
            forceChangeReason: capProf2 === "flat"
              ? `Flat soffit pier cap constant depth ${fmtMm(D)} mm`
              : `${profTitleTag} depth reduces from ${fmtMm(D)} mm (root) to ${fmtMm(dAtTip)} mm`,
          },
        };
      }
      const pedL = Math.min(600, Math.max(280, Math.round(0.44 * W - 120)));
      let effTwin = twinOff > 50 ? twinOff : Math.min(0.28 * W, Math.max(350, 0.25 * W));
      effTwin = Math.min(effTwin, Math.max(0.5 * pedL + 40, 0.5 * W - 0.5 * pedL - 60));
      const maxTopZ = Math.max(DLeft + pedHL, DRight + pedHR);
      const elevPoly = buildCapElevPoly(DHigh);
      const pedElevL = pedXs.map(px => rectPoly(px - 0.5 * pedW, DLeft, px + 0.5 * pedW, DLeft + pedHL));
      const pedElevR = pedXs.map(px => rectPoly(px - 0.5 * pedW, DRight, px + 0.5 * pedW, DRight + pedHR));
      const pedPlanL = pedXs.map(px => rectPoly(px - 0.5 * pedW, -effTwin - 0.5 * pedL, px + 0.5 * pedW, -effTwin + 0.5 * pedL));
      const pedPlanR = pedXs.map(px => rectPoly(px - 0.5 * pedW, effTwin - 0.5 * pedL, px + 0.5 * pedW, effTwin + 0.5 * pedL));
      const secACap = isStep ? [[-hw, 0], [hw, 0], [hw, DRight], [0, DRight], [0, DLeft], [-hw, DLeft]] : rectPoly(-hw, 0, hw, D);
      const secBCap = isStep ? [[-hw, zSofTip], [hw, zSofTip], [hw, DRight], [0, DRight], [0, DLeft], [-hw, DLeft]] : rectPoly(-hw, zSofTip, hw, D);
      return {
        title: isStep ? "STEPPED-SEAT TRANSITION PIER CAP + TWIN BEARING PEDESTALS" : "TWIN-SEAT HAMMERHEAD PIER CAP + BEARING PEDESTALS",
        plan: {
          title: isStep ? "PLAN VIEW (STEPPED BENCH LINE & TWIN PEDESTAL ROWS)" : "PLAN VIEW (PIER CAP TOP & TWIN PEDESTAL ROWS)",
          uAxis: 0, vAxis: 1,
          outlines: [rectPoly(-hl, -hw, hl, hw)],
          dashed: [rectPoly(-rHalf, -0.4 * W, rHalf, 0.4 * W), ...(isStep ? [[[-hl, 0], [hl, 0]]] : []), ...pedPlanL, ...pedPlanR],
          dimsH: [
            { a: -hl, b: hl, v: hw, side: "top", tier: 1, lbl: `CAP L = ${fmtMm(L)}` },
            { a: -rHalf, b: rHalf, v: -hw, side: "bot", tier: 1, lbl: `ROOT=${fmtMm(2 * rHalf)}` },
          ],
          dimsV: [
            { a: -hw, b: hw, u: -hl, side: "left", tier: 1, lbl: `W = ${fmtMm(W)}` },
            { a: -effTwin, b: effTwin, u: hl, side: "right", tier: 1, lbl: `BRG C/C=${fmtMm(2 * effTwin)}` },
          ],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: xTipSec, lbl: "B" },
        },
        elevation: {
          title: isStep ? "ELEVATION VIEW (STEPPED TRANSITION CAP & DUAL PEDESTALS)" : "ELEVATION VIEW (HAMMERHEAD & TWIN PEDESTALS)",
          uAxis: 0, vAxis: 2,
          outlines: [elevPoly, ...pedElevL, ...pedElevR],
          dashed: isStep ? [[[-hl, D], [hl, D]]] : [],
          dimsH: [{ a: -hl, b: hl, v: maxTopZ, side: "top", tier: 1, lbl: `CAP L = ${fmtMm(L)}` }],
          dimsV: isStep
            ? [
                { a: 0, b: DHigh, u: -hl, side: "left", tier: 1, lbl: `D_HI=${fmtMm(DHigh)}` },
                { a: 0, b: D, u: -hl, side: "left", tier: 2, lbl: `D_LO=${fmtMm(D)}` },
                { a: D, b: DHigh, u: hl, side: "right", tier: 1, lbl: `STEP=${fmtMm(stepH)}` },
                { a: D - dTipDisp, b: D, u: hl, side: "right", tier: 2, lbl: `TIP=${fmtMm(dTipDisp)}` },
              ]
            : [
                { a: 0, b: D, u: -hl, side: "left", tier: 1, lbl: `D=${fmtMm(D)}` },
                { a: D - dTipDisp, b: D, u: hl, side: "right", tier: 1, lbl: `TIP=${fmtMm(dTipDisp)}` },
                { a: D, b: D + Math.max(pedHL, pedHR), u: hl, side: "right", tier: 1, lbl: `PED=${Math.round(Math.max(pedHL, pedHR))}` },
              ],
          cutA: { u: 0, lbl: "A" },
          cutB: { u: xTipSec, lbl: "B" },
          zonedAxisLen: L,
          zonedU0: -hl,
        },
        secA: {
          title: isStep ? "SECTION A-A (STEPPED BENCH ROOT & TWIN PEDESTALS)" : "SECTION A-A (PIER SUPPORT ROOT & TWIN PEDESTALS)",
          normalAxis: 0, coordMm: 0, bandMm: 220, uAxis: 1, vAxis: 2,
          outlines: [
            secACap,
            rectPoly(-effTwin - 0.5 * pedL, DLeft, -effTwin + 0.5 * pedL, DLeft + pedHL),
            rectPoly(effTwin - 0.5 * pedL, DRight, effTwin + 0.5 * pedL, DRight + pedHR),
          ],
          voids: [],
          dimsH: [
            { a: -hw, b: hw, v: maxTopZ, side: "top", tier: 1, lbl: `W = ${fmtMm(W)}` },
            { a: -effTwin, b: effTwin, v: 0, side: "bot", tier: 1, lbl: `BRG C/C=${fmtMm(2 * effTwin)}` },
          ],
          dimsV: isStep
            ? [
                { a: 0, b: DLeft, u: -hw, side: "left", tier: 1, lbl: `D_L=${fmtMm(DLeft)}` },
                { a: 0, b: DRight, u: hw, side: "right", tier: 1, lbl: `D_R=${fmtMm(DRight)}` },
                { a: D, b: DHigh, u: hw, side: "right", tier: 2, lbl: `STEP=${fmtMm(stepH)}` },
              ]
            : [{ a: 0, b: D, u: -hw, side: "left", tier: 1, lbl: `D = ${fmtMm(D)}` }],
        },
        secB: {
          title: isStep ? "SECTION B-B (STEPPED CANTILEVER TAPER)" : "SECTION B-B (AT CANTILEVER TAPER)",
          normalAxis: 0, coordMm: xTipSec, bandMm: 220, uAxis: 1, vAxis: 2,
          outlines: [secBCap], voids: [],
          dimsH: [{ a: -hw, b: hw, v: DHigh, side: "top", tier: 1, lbl: `W = ${fmtMm(W)}` }],
          dimsV: isStep
            ? [
                { a: zSofTip, b: DLeft, u: -hw, side: "left", tier: 1, lbl: `d_L=${fmtMm(DLeft - zSofTip)}` },
                { a: zSofTip, b: DRight, u: hw, side: "right", tier: 1, lbl: `d_R=${fmtMm(DRight - zSofTip)}` },
              ]
            : [{ a: zSofTip, b: D, u: -hw, side: "left", tier: 1, lbl: `d = ${fmtMm(dAtTip)}` }],
          forceChangeReason: isStep
            ? `Stepped transition cap: low bench ${fmtMm(D)} mm / raised bench ${fmtMm(DHigh)} mm (step ${fmtMm(stepH)} mm)`
            : `Tapered cantilever depth reduces from ${fmtMm(D)} mm (root) to ${fmtMm(dAtTip)} mm`,
        },
      };
    }

    if (cid === "pier_rect") {
      const bx = Number(p.bx || 1400), by = Number(p.by || 1000), hz = Number(p.hz || 6000);
      const hx = 0.5 * bx, hy = 0.5 * by;
      const rawCw2 = String(p.pier_wall_cutwater || p.pierWallCutwater || p.cutwater || "none").trim().toLowerCase();
      const cwStyle2 = (rawCw2.includes("semi") || rawCw2.includes("round") || rawCw2.includes("circ") || rawCw2.includes("cutwater"))
        ? "semicircular"
        : ((rawCw2.includes("point") || rawCw2.includes("tri") || rawCw2.includes("60") || rawCw2.includes("prow")) ? "pointed" : "none");
      const longIsX = bx >= by;
      const lConc = Math.max(bx, by), tConc = Math.min(bx, by), rConc = 0.5 * tConc;
      const toXY = (u, v) => (longIsX ? [Math.round(u * 10) / 10, Math.round(v * 10) / 10] : [Math.round(v * 10) / 10, Math.round(u * 10) / 10]);
      let secPoly = rectPoly(-hx, -hy, hx, hy);
      let shoulderHalfX = 0;
      if (cwStyle2 === "semicircular") {
        const uBodyHalf = Math.max(0, 0.5 * lConc - rConc);
        shoulderHalfX = longIsX ? uBodyHalf : 0;
        const pts = [];
        const nArc = 12;
        for (let k = 0; k <= nArc; k++) {
          const th = -0.5 * PI + (k * PI) / nArc;
          pts.push(toXY(uBodyHalf + rConc * Math.cos(th), rConc * Math.sin(th)));
        }
        for (let k = 0; k <= nArc; k++) {
          const th = 0.5 * PI + (k * PI) / nArc;
          pts.push(toXY(-uBodyHalf + rConc * Math.cos(th), rConc * Math.sin(th)));
        }
        secPoly = pts;
      } else if (cwStyle2 === "pointed") {
        const noseConc = Math.min(0.45 * lConc, rConc * 1.7320508075688772);
        const hwConc = Math.max(0, 0.5 * lConc - noseConc);
        shoulderHalfX = longIsX ? hwConc : 0;
        secPoly = [
          toXY(hwConc, -rConc),
          toXY(0.5 * lConc, 0),
          toXY(hwConc, rConc),
          toXY(-hwConc, rConc),
          toXY(-0.5 * lConc, 0),
          toXY(-hwConc, -rConc),
        ];
      }
      const elevDashPr = [[[-hx, 0.22 * hz], [hx, 0.22 * hz]], [[-hx, 0.78 * hz], [hx, 0.78 * hz]]];
      if (shoulderHalfX > 20 && shoulderHalfX < hx - 20) {
        elevDashPr.push([[-shoulderHalfX, 0], [-shoulderHalfX, hz]], [[shoulderHalfX, 0], [shoulderHalfX, hz]]);
      }
      const pierRectTitle = cwStyle2 === "semicircular"
        ? "CUTWATER WALL PIER SHAFT (SEMICIRCULAR)"
        : (cwStyle2 === "pointed" ? "CUTWATER WALL PIER SHAFT (POINTED 60°)" : "RECTANGULAR / WALL PIER SHAFT");
      const dHS = [{ a: -hx, b: hx, v: hy, side: "top", tier: 1, lbl: `bx = ${fmtMm(bx)}` }];
      const dVS = [{ a: -hy, b: hy, u: -hx, side: "left", tier: 1, lbl: `by = ${fmtMm(by)}` }];
      return {
        title: pierRectTitle,
        plan: {
          title: "PLAN VIEW (PIER FOOTPRINT)",
          uAxis: 0, vAxis: 1,
          outlines: [secPoly], dashed: [],
          dimsH: dHS, dimsV: dVS,
        },
        elevation: {
          title: "FRONT ELEVATION (HEIGHT & HINGE ZONES)",
          uAxis: 0, vAxis: 2,
          outlines: [rectPoly(-hx, 0, hx, hz)],
          dashed: elevDashPr,
          dimsH: [{ a: -hx, b: hx, v: hz, side: "top", tier: 1, lbl: `bx = ${fmtMm(bx)}` }],
          dimsV: [
            { a: 0, b: hz, u: -hx, side: "left", tier: 1, lbl: `H = ${fmtMm(hz)}` },
            { a: 0, b: 0.22 * hz, u: hx, side: "right", tier: 1, lbl: `HINGE=${fmtMm(0.22 * hz)}` },
          ],
          cutA: { v: 0.50 * hz, horiz: true, lbl: "A" },
          cutB: { v: 0.10 * hz, horiz: true, lbl: "B" },
        },
        secA: {
          title: "SECTION A-A (MID-HEIGHT CROSS-SECTION)",
          normalAxis: 2, coordMm: 0.50 * hz, bandMm: 220, uAxis: 0, vAxis: 1,
          outlines: [secPoly], voids: [], dimsH: dHS, dimsV: dVS,
        },
        secB: {
          title: "SECTION B-B (BASE PLASTIC-HINGE ZONE)",
          normalAxis: 2, coordMm: 0.10 * hz, bandMm: 220, uAxis: 0, vAxis: 1,
          outlines: [secPoly], voids: [], dimsH: dHS, dimsV: dVS,
        },
      };
    }

    if (cid === "pier_circ") {
      const dia = Number(p.dia || 1400), hz = Number(p.hz || 6500), r = 0.5 * dia;
      const circ = circlePoly(0, 0, r);
      const dHS = [{ a: -r, b: r, v: r, side: "top", tier: 1, lbl: `Ø ${fmtMm(dia)}` }];
      const dVS = [{ a: -r, b: r, u: -r, side: "left", tier: 1, lbl: `Ø ${fmtMm(dia)}` }];
      return {
        title: "CIRCULAR RCC PIER COLUMN",
        plan: {
          title: "PLAN VIEW (CIRCULAR COLUMN)",
          uAxis: 0, vAxis: 1,
          outlines: [circ], dashed: [],
          dimsH: dHS, dimsV: dVS,
        },
        elevation: {
          title: "ELEVATION VIEW (COLUMN & SPIRAL CONFINEMENT)",
          uAxis: 0, vAxis: 2,
          outlines: [rectPoly(-r, 0, r, hz)],
          dashed: [[[-r, 0.22 * hz], [r, 0.22 * hz]], [[-r, 0.78 * hz], [r, 0.78 * hz]]],
          dimsH: [{ a: -r, b: r, v: hz, side: "top", tier: 1, lbl: `Ø ${fmtMm(dia)}` }],
          dimsV: [
            { a: 0, b: hz, u: -r, side: "left", tier: 1, lbl: `H = ${fmtMm(hz)}` },
            { a: 0, b: 0.22 * hz, u: r, side: "right", tier: 1, lbl: `HINGE=${fmtMm(0.22 * hz)}` },
          ],
          cutA: { v: 0.50 * hz, horiz: true, lbl: "A" },
          cutB: { v: 0.10 * hz, horiz: true, lbl: "B" },
        },
        secA: {
          title: "SECTION A-A (MID-HEIGHT COLUMN SECTION)",
          normalAxis: 2, coordMm: 0.50 * hz, bandMm: 220, uAxis: 0, vAxis: 1,
          outlines: [circ], voids: [], dimsH: dHS, dimsV: dVS,
        },
        secB: {
          title: "SECTION B-B (BASE PLASTIC-HINGE SECTION)",
          normalAxis: 2, coordMm: 0.10 * hz, bandMm: 220, uAxis: 0, vAxis: 1,
          outlines: [circ], voids: [], dimsH: dHS, dimsV: dVS,
        },
      };
    }

    if (cid === "pile_cap") {
      // K-258: 5100×5100 default, exact edge = 0.5*pd + 150 (3.0*pd = 3600 mm c/c for 1200 mm pile), full nLong×nTrans / pileCentersMm!
      const pcX = Number(p.pcX || 5100), pcY = Number(p.pcY || 5100), pcD = Number(p.pcD || 1800);
      const pDia = Number(p.pileDia || 1200);
      const realPileLen = Number(p.pileLen || 3200);
      const visPileLen = Math.min(realPileLen, 3200);
      const isPileTrunc = realPileLen > visPileLen + 1;
      const hx = 0.5 * pcX, hy = 0.5 * pcY, pr = 0.5 * pDia;
      const ovhMm = Math.max(150, Number(p.ovhMm || p.pileOvhMm || 150));
      const edgeP = 0.5 * pDia + ovhMm;
      const defCenters = [];
      if (Number(p.nLong) >= 1 || Number(p.nTrans) >= 1) {
        const nL = Math.max(1, Math.round(Number(p.nLong || 2)));
        const nT = Math.max(1, Math.round(Number(p.nTrans || 2)));
        const pLMm = nL > 1 ? Math.min(Number(p.pitchLongMm || (3.0 * pDia)), Math.max(pDia, (pcX - 2 * edgeP) / (nL - 1))) : 0;
        const pTMm = nT > 1 ? Math.min(Number(p.pitchTransMm || (3.0 * pDia)), Math.max(pDia, (pcY - 2 * edgeP) / (nT - 1))) : 0;
        for (let ix = 0; ix < nL; ix++) {
          const cx = nL > 1 ? Math.round((ix - (nL - 1) / 2) * pLMm) : 0;
          for (let iy = 0; iy < nT; iy++) {
            const cy = nT > 1 ? Math.round((iy - (nT - 1) / 2) * pTMm) : 0;
            defCenters.push([cx, cy]);
          }
        }
      } else {
        let poX = Math.max(0, Math.min(1.5 * pDia, hx - edgeP));
        let poY = Math.max(0, Math.min(1.5 * pDia, hy - edgeP));
        if (poX < 0.65 * pDia) poX = 0;
        if (poY < 0.65 * pDia) poY = 0;
        const xsDef = poX <= 1e-6 ? [0] : [-poX, poX];
        const ysDef = poY <= 1e-6 ? [0] : [-poY, poY];
        for (const cy of ysDef) for (const cx of xsDef) defCenters.push([cx, cy]);
      }
      const centers = Array.isArray(p.pileCentersMm) && p.pileCentersMm.length
        ? p.pileCentersMm.map(c => [Number(c[0]), Number(c[1])])
        : defCenters;
      const uniqX = Array.from(new Set(centers.map(c => Math.round(c[0] * 10) / 10))).sort((a, b) => a - b);
      const uniqY = Array.from(new Set(centers.map(c => Math.round(c[1] * 10) / 10))).sort((a, b) => a - b);
      const zEmbed = Math.min(75, 0.25 * pcD);
      const elevOut = [rectPoly(-hx, 0, hx, pcD), ...uniqX.map(cx => rectPoly(cx - pr, -visPileLen, cx + pr, 0))];
      const elevDash = uniqX.map(cx => rectPoly(cx - pr, 0, cx + pr, zEmbed));
      const breakLinesH = isPileTrunc ? uniqX.map(cx => ({ u0: cx - pr, u1: cx + pr, v: -visPileLen })) : [];
      const pileCutY = centers[0] ? centers[0][1] : 0;
      const secBZ = -0.45 * visPileLen;
      const pileLenLbl = `PILE LENGTH = ${fmtMm(realPileLen)} mm`;
      const topPile = centers.reduce((best, c) => (c[1] > best[1] || (c[1] === best[1] && Math.abs(c[0]) < Math.abs(best[0])) ? c : best), centers[0] || [0, 0]);
      const leftPile = centers.reduce((best, c) => (c[0] < best[0] || (c[0] === best[0] && Math.abs(c[1]) < Math.abs(best[1])) ? c : best), centers[0] || [0, 0]);
      const minCx = Math.min(...centers.map(c => c[0])), maxCx = Math.max(...centers.map(c => c[0]));
      const minCy = Math.min(...centers.map(c => c[1])), maxCy = Math.max(...centers.map(c => c[1]));
      const dimsHSecB = [
        { a: topPile[0] - pr, b: topPile[0] + pr, v: maxCy + pr, side: "top", tier: 1, lbl: `PILE Ø ${fmtMm(pDia)} (COV 75)` },
        ...(uniqX.length >= 2 ? [{ a: uniqX[0], b: uniqX[1], v: minCy - pr, side: "bot", tier: 1, lbl: `PITCH X=${fmtMm(uniqX[1] - uniqX[0])}` }] : []),
      ];
      const dimsVSecB = [
        { a: leftPile[1] - pr, b: leftPile[1] + pr, u: minCx - pr, side: "left", tier: 1, lbl: `Ø ${fmtMm(pDia)}` },
        ...(uniqY.length >= 2 ? [{ a: uniqY[0], b: uniqY[1], u: maxCx + pr, side: "right", tier: 1, lbl: `PITCH Y=${fmtMm(uniqY[1] - uniqY[0])}` }] : []),
      ];
      return {
        title: "RCC PILE CAP + BORED PILE CAGES",
        plan: {
          title: "PLAN VIEW (PILE CAP & PILE LAYOUT)",
          uAxis: 0, vAxis: 1,
          outlines: [rectPoly(-hx, -hy, hx, hy)],
          dashed: centers.map(([cx, cy]) => circlePoly(cx, cy, pr, 28)),
          dimsH: [
            { a: -hx, b: hx, v: hy, side: "top", tier: 1, lbl: `pcX = ${fmtMm(pcX)}` },
            ...(uniqX.length >= 2 ? [{ a: uniqX[0], b: uniqX[1], v: -hy, side: "bot", tier: 1, lbl: `PITCH=${fmtMm(uniqX[1] - uniqX[0])}` }] : []),
          ],
          dimsV: [{ a: -hy, b: hy, u: -hx, side: "left", tier: 1, lbl: `pcY = ${fmtMm(pcY)}` }],
          cutA: { v: pileCutY, horiz: true, lbl: "A" },
        },
        elevation: {
          title: "ELEVATION VIEW (PILE CAP & PILE ANCHORAGE)",
          uAxis: 0, vAxis: 2,
          outlines: elevOut, dashed: elevDash,
          breakLinesH,
          clipVMin: isPileTrunc ? -visPileLen : null,
          dimsH: [{ a: -hx, b: hx, v: pcD, side: "top", tier: 1, lbl: `pcX = ${fmtMm(pcX)}` }],
          dimsV: [
            { a: 0, b: pcD, u: -hx, side: "left", tier: 1, lbl: `D=${fmtMm(pcD)}` },
            { a: -visPileLen, b: 0, u: -hx, side: "left", tier: 1, lbl: pileLenLbl },
          ],
          cutB: { v: secBZ, horiz: true, lbl: "B" },
        },
        secA: {
          title: `SECTION A-A (PILE CAP SECTION @ Y=${fmtMm(pileCutY)})`,
          normalAxis: 1, coordMm: pileCutY, bandMm: 280, uAxis: 0, vAxis: 2,
          outlines: elevOut, voids: [], dashed: elevDash,
          breakLinesH,
          clipVMin: isPileTrunc ? -visPileLen : null,
          dimsH: [{ a: -hx, b: hx, v: pcD, side: "top", tier: 1, lbl: `pcX = ${fmtMm(pcX)}` }],
          dimsV: [
            { a: 0, b: pcD, u: -hx, side: "left", tier: 1, lbl: `pcD = ${fmtMm(pcD)}` },
            { a: -visPileLen, b: 0, u: -hx, side: "left", tier: 1, lbl: pileLenLbl },
          ],
        },
        secB: {
          title: `SECTION B-B (BORED PILE SHAFT CROSS-SECTION @ Z=${fmtMm(secBZ)})`,
          normalAxis: 2, coordMm: secBZ, bandMm: 260, uAxis: 0, vAxis: 1,
          outlines: centers.map(([cx, cy]) => circlePoly(cx, cy, pr, 28)), voids: [],
          dimsH: dimsHSecB,
          dimsV: dimsVSecB,
          forceChangeReason: `Pile Cap 2-way mat (depth ${fmtMm(pcD)} mm) vs Circular Pile Shaft cages (Ø ${fmtMm(pDia)} mm, L=${fmtMm(realPileLen)} mm)`,
        },
      };
    }

    if (cid === "open_footing") {
      const fx = Number(p.ftX || 4800), fy = Number(p.ftY || 8200), fd = Number(p.ftD || 1200), pedW = Number(p.pedW || 1600);
      const profRaw = String(p.footing_profile || "").trim().toLowerCase();
      const prof = ["flat", "sloped", "stepped"].includes(profRaw) ? profRaw : (p.isSlopedRaft ? "sloped" : "flat");
      const isSloped = prof === "sloped", isStepped = prof === "stepped";
      const hasPed = Boolean(p.hasPedestal);
      const hx = 0.5 * fx, hy = 0.5 * fy;
      const edgeD = (isSloped || isStepped) ? clamp(Number(p.edgeD != null ? p.edgeD : 0.5 * fd), 250, fd) : fd;
      const toeL = (isSloped || isStepped) ? clamp(Number(p.toeL != null ? p.toeL : 0.20 * fx), 100, Math.max(100, fx - 200)) : 0.5 * Math.max(0, fx - pedW);
      const stemT = (isSloped || isStepped) ? clamp(Number(p.stemT != null ? p.stemT : 1000), 200, Math.max(200, fx - toeL - 100)) : pedW;
      const xSt0 = -hx + toeL, xSt1 = xSt0 + stemT;
      const hp = 0.5 * pedW, pedY = 0.325 * fy, pedH = hasPed ? 550 : 0, pccT = 150;

      let ftgSecPoly;
      if (isSloped && edgeD < fd - 5) {
        ftgSecPoly = [[-hx, 0], [hx, 0], [hx, edgeD], [xSt1, fd], [xSt0, fd], [-hx, edgeD]];
      } else if (isStepped && edgeD < fd - 5) {
        const xS0 = -hx + 0.5 * toeL;
        const xS1 = xSt1 + 0.5 * Math.max(100, fx - toeL - stemT);
        ftgSecPoly = [[-hx, 0], [hx, 0], [hx, edgeD], [xS1, edgeD], [xS1, fd], [xS0, fd], [xS0, edgeD], [-hx, edgeD]];
      } else {
        ftgSecPoly = rectPoly(-hx, 0, hx, fd);
      }

      const pccSec = rectPoly(-hx - pccT, -pccT, hx + pccT, 0);
      const pccElev = rectPoly(-hy - pccT, -pccT, hy + pccT, 0);
      const secCenter = hasPed ? [ftgSecPoly, pccSec, rectPoly(-hp, fd, hp, fd + pedH)] : [ftgSecPoly, pccSec];
      const secEdge = [ftgSecPoly, pccSec];
      const elevOut = hasPed ? [rectPoly(-hy, 0, hy, fd), pccElev, rectPoly(-pedY, fd, pedY, fd + pedH)] : [rectPoly(-hy, 0, hy, fd), pccElev];
      const elevDash = ((isSloped || isStepped) && edgeD < fd - 5) ? [[[-hy, edgeD], [hy, edgeD]]] : [];
      const planDash = hasPed
        ? [rectPoly(-hp, -pedY, hp, pedY)]
        : [rectPoly(xSt0, isSloped ? -hy : -pedY, xSt1, isSloped ? hy : pedY)];
      const profTag = isSloped ? "SLOPED RAFT" : (isStepped ? "STEPPED" : "FLAT");

      const dimsHPlan = [{ a: -hx, b: hx, v: hy, side: "top", tier: 1, lbl: `ftX = ${fmtMm(fx)}` }];
      if (hasPed) {
        dimsHPlan.push({ a: -hp, b: hp, v: -hy, side: "bot", tier: 1, lbl: `PED=${fmtMm(pedW)}` });
      } else if (isSloped || isStepped) {
        dimsHPlan.push({ a: -hx, b: xSt0, v: -hy, side: "bot", tier: 1, lbl: `TOE=${fmtMm(toeL)}` });
        dimsHPlan.push({ a: xSt0, b: xSt1, v: -hy, side: "bot", tier: 1, lbl: `STEM=${fmtMm(stemT)}` });
      }

      const dimsVElev = [{ a: 0, b: fd, u: -hy, side: "left", tier: 1, lbl: `D=${fmtMm(fd)}` }];
      if (hasPed) dimsVElev.push({ a: fd, b: fd + pedH, u: hy, side: "right", tier: 1, lbl: `PED=${fmtMm(pedH)}` });
      else if ((isSloped || isStepped) && edgeD < fd - 5) dimsVElev.push({ a: 0, b: edgeD, u: hy, side: "right", tier: 1, lbl: `EDGE=${fmtMm(edgeD)}` });
      dimsVElev.push({ a: -pccT, b: 0, u: -hy - pccT, side: "left", tier: 2, lbl: "PCC=150" });

      const dimsHSecA = [{ a: -hx, b: hx, v: fd + pedH, side: "top", tier: 1, lbl: `ftX = ${fmtMm(fx)}` }];
      if (hasPed) dimsHSecA.push({ a: -hp, b: hp, v: fd + pedH, side: "top", tier: 2, lbl: `PED=${fmtMm(pedW)}` });
      else if (isSloped || isStepped) dimsHSecA.push({ a: xSt0, b: xSt1, v: fd, side: "top", tier: 2, lbl: `STEM=${fmtMm(stemT)}` });

      const dimsVSec = [{ a: 0, b: fd, u: -hx, side: "left", tier: 1, lbl: `D=${fmtMm(fd)}` }];
      if ((isSloped || isStepped) && edgeD < fd - 5) dimsVSec.push({ a: 0, b: edgeD, u: hx, side: "right", tier: 1, lbl: `EDGE=${fmtMm(edgeD)}` });

      return {
        title: `OPEN SPREAD FOOTING (${profTag})${hasPed ? " + PEDESTAL" : ""}`,
        plan: {
          title: "PLAN VIEW (FOOTING MAT & STEM ZONE)",
          uAxis: 0, vAxis: 1,
          outlines: [rectPoly(-hx, -hy, hx, hy)],
          dashed: planDash,
          dimsH: dimsHPlan,
          dimsV: [{ a: -hy, b: hy, u: -hx, side: "left", tier: 1, lbl: `ftY = ${fmtMm(fy)}` }],
          cutA: { v: 0, horiz: true, lbl: "A" },
          cutB: { v: -0.42 * fy, horiz: true, lbl: "B" },
        },
        elevation: {
          title: "LONGITUDINAL ELEVATION (ALONG FOOTING LENGTH)",
          uAxis: 1, vAxis: 2,
          outlines: elevOut,
          dashed: elevDash,
          dimsH: [{ a: -hy, b: hy, v: fd + pedH, side: "top", tier: 1, lbl: `ftY = ${fmtMm(fy)}` }],
          dimsV: dimsVElev,
          cutA: { u: 0, lbl: "A" },
          cutB: { u: -0.42 * fy, lbl: "B" },
        },
        secA: {
          title: `SECTION A-A (${profTag} PROFILE & STARTERS)`,
          normalAxis: 1, coordMm: 0, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: secCenter, voids: [],
          dimsH: dimsHSecA,
          dimsV: dimsVSec,
        },
        secB: {
          title: "SECTION B-B (OUTER FOOTING EDGE — PURE MAT)",
          normalAxis: 1, coordMm: -0.42 * fy, bandMm: 220, uAxis: 0, vAxis: 2,
          outlines: secEdge, voids: [],
          dimsH: [{ a: -hx, b: hx, v: fd, side: "top", tier: 1, lbl: `ftX = ${fmtMm(fx)}` }],
          dimsV: dimsVSec,
          forceChangeReason: `Center section carries stem starter dowels${hasPed ? " + pedestal" : ""}; outer edge carries bottom/top mats only`,
        },
      };
    }

    if (cid === "well_caisson") {
      const wd = Number(p.wellDia || 7000), stT = Number(p.steinT || p.steiningT || 1100);
      const wh = Number(p.wellH || 14000), cd = Number(p.capD || 1800);
      const nWells = Math.max(1, Math.round(Number(p.nWells || p.n_wells || 1)));
      const wellSp = Number(p.wellSp || p.wellSpacing || (wd + 1200));
      const wellXs = Array.from({ length: nWells }, (_, i) => (-0.5 * (nWells - 1) + i) * wellSp);
      const rO = 0.5 * wd, rI = Math.max(500, rO - stT);
      const capDia = Math.max(wd + 400, Number(p.capDia || (wd + 400)));
      const rCap = 0.5 * capDia;
      let curbH = Math.min(2000, Math.max(1200, Math.round(0.28 * wd), Math.min(2000, Math.round(0.22 * wh))));
      curbH = Math.min(curbH, Math.max(900, 0.35 * wh));
      const rCut = Math.max(rI + 200, rO - 180);
      const botPlugH = Math.min(wh * 0.25, Math.max(curbH + 400, 1800));
      const topPlugH = Math.min(400, Math.max(300, 0.03 * wh));
      const secBZ = wh + 0.15 * cd;

      const capPlanPoly = nWells === 1
        ? circlePoly(0, 0, rCap)
        : rectPoly(wellXs[0] - rCap, -rCap, wellXs[wellXs.length - 1] + rCap, rCap);
      const cOuts = wellXs.map(wx => circlePoly(wx, 0, rO));
      const cIns = wellXs.map(wx => circlePoly(wx, 0, rI));
      const elevCapX0 = wellXs[0] - rCap, elevCapX1 = wellXs[wellXs.length - 1] + rCap;
      const elevOutlines = [
        ...wellXs.map(wx => rectPoly(wx - rO, 0, wx + rO, wh)),
        rectPoly(elevCapX0, wh, elevCapX1, wh + cd),
      ];
      const elevDashed = [];
      for (const wx of wellXs) {
        elevDashed.push(
          [[wx - rCut, 0], [wx - rI, curbH], [wx - rI, wh]],
          [[wx + rCut, 0], [wx + rI, curbH], [wx + rI, wh]],
          [[wx - rO, curbH], [wx + rO, curbH]],
          [[wx - rI, botPlugH], [wx + rI, botPlugH]],
          [[wx - rI, wh - topPlugH], [wx + rI, wh - topPlugH]],
        );
      }
      const dimsHPlan = [
        { a: elevCapX0, b: elevCapX1, v: rCap, side: "top", tier: 1, lbl: `CAP ${nWells >= 2 ? "L" : "Ø"} ${fmtMm(elevCapX1 - elevCapX0)}` },
        { a: wellXs[0] + rI, b: wellXs[0] + rO, v: -rCap, side: "bot", tier: 1, lbl: `t=${fmtMm(stT)}` },
      ];
      if (nWells >= 2) dimsHPlan.push({ a: wellXs[0], b: wellXs[1], v: -rCap, side: "bot", tier: 2, lbl: `WELL c/c ${fmtMm(wellSp)}` });
      return {
        title: `${nWells >= 2 ? `TWIN (${nWells}×) ` : ""}CIRCULAR WELL CAISSON (STEINING, 37° CURB, PLUGS & CAP)`,
        plan: {
          title: "PLAN VIEW (OVERHANGING WELL CAP & HOLLOW STEINING)",
          uAxis: 0, vAxis: 1,
          outlines: [capPlanPoly], dashed: [...cOuts, ...cIns],
          dimsH: dimsHPlan,
          dimsV: [{ a: -rCap, b: rCap, u: elevCapX0, side: "left", tier: 1, lbl: `CAP Ø ${fmtMm(capDia)}` }],
        },
        elevation: {
          title: "VERTICAL ELEVATION (STEINING, 37° WELL CURB, PLUGS & OVERHANG CAP)",
          uAxis: 0, vAxis: 2,
          outlines: elevOutlines,
          dashed: elevDashed,
          dimsH: [
            { a: elevCapX0, b: elevCapX1, v: wh + cd, side: "top", tier: 1, lbl: `CAP ${fmtMm(elevCapX1 - elevCapX0)}` },
            { a: wellXs[0] - rO, b: wellXs[0] + rO, v: 0, side: "bot", tier: 1, lbl: `WELL Ø ${fmtMm(wd)}` },
          ],
          dimsV: [
            { a: 0, b: curbH, u: elevCapX1, side: "right", tier: 1, lbl: `CURB=${fmtMm(curbH)}` },
            { a: 0, b: botPlugH, u: elevCapX1, side: "right", tier: 2, lbl: `B.PLUG=${fmtMm(botPlugH)}` },
            { a: 0, b: wh, u: elevCapX0, side: "left", tier: 1, lbl: `H=${fmtMm(wh)}` },
            { a: wh, b: wh + cd, u: elevCapX0, side: "left", tier: 1, lbl: `CAP=${fmtMm(cd)}` },
          ],
          cutA: { v: 0.50 * wh, horiz: true, lbl: "A" },
          cutB: { v: secBZ, horiz: true, lbl: "B" },
        },
        secA: {
          title: "SECTION A-A (HOLLOW STEINING SECTION)",
          normalAxis: 2, coordMm: 0.50 * wh, bandMm: 350, uAxis: 0, vAxis: 1,
          outlines: cOuts, voids: cIns,
          dimsH: [
            { a: wellXs[0] - rO, b: wellXs[0] + rO, v: rO, side: "top", tier: 1, lbl: `Ø ${fmtMm(wd)}` },
            { a: wellXs[0] + rI, b: wellXs[0] + rO, v: -rO, side: "bot", tier: 1, lbl: `t=${fmtMm(stT)}` },
          ],
          dimsV: [{ a: -rO, b: rO, u: wellXs[0] - rO, side: "left", tier: 1, lbl: `Ø ${fmtMm(wd)}` }],
        },
        secB: {
          title: "SECTION B-B (SOLID WELL CAP MAT)",
          normalAxis: 2, coordMm: secBZ, bandMm: Math.max(350, 0.35 * cd), uAxis: 0, vAxis: 1,
          outlines: [capPlanPoly], voids: [], dashed: [...cOuts, ...cIns],
          dimsH: [{ a: elevCapX0, b: elevCapX1, v: rCap, side: "top", tier: 1, lbl: `CAP ${fmtMm(elevCapX1 - elevCapX0)}` }],
          dimsV: [{ a: -rCap, b: rCap, u: elevCapX0, side: "left", tier: 1, lbl: `CAP Ø ${fmtMm(capDia)}` }],
          forceChangeReason: `Hollow steining ring (t=${fmtMm(stT)} mm) transitions to solid Well Cap 2-way mat (D=${fmtMm(cd)} mm, overhang ${fmtMm(0.5 * (capDia - wd))} mm)`,
        },
      };
    }

    // Default / `abutment`
    const L = Number(p.abL || 8500), H = Number(p.abH || 5000), T = Number(p.abT || 1000);
    const capH = Number(p.capH || 900), dwH = Number(p.dirtWallH || 1800), dwT = Number(p.dirtWallT || 350), corbB = Number(p.corbB || 420);
    const hl = 0.5 * L, ht = 0.5 * T, zCapTop = H + capH, zTot = zCapTop + dwH, yCapMid = H + 0.5 * capH;
    const secProf = [
      [-ht, 0], [ht, 0], [ht, H], [ht + 150, yCapMid], [ht + 150, zCapTop],
      [-ht - corbB + dwT, zCapTop], [-ht - corbB + dwT, zTot], [-ht - corbB, zTot],
      [-ht - corbB, zTot - 300], [-ht - corbB - 320, zTot - 300], [-ht - corbB - 320, zTot - 520],
      [-ht - corbB, zTot - 780], [-ht - corbB, yCapMid], [-ht, H],
    ];
    return {
      title: "ABUTMENT STEM + CAP + DIRT WALL + CORBEL",
      plan: {
        title: "PLAN VIEW (ABUTMENT STEM & DIRT WALL)",
        uAxis: 1, vAxis: 0,
        outlines: [rectPoly(-hl, -ht - corbB, hl, ht + 150)],
        dashed: [rectPoly(-hl, -ht, hl, ht), rectPoly(-hl, -ht - corbB, hl, -ht - corbB + dwT)],
        dimsH: [{ a: -hl, b: hl, v: ht + 150, side: "top", tier: 1, lbl: `ABUT L = ${fmtMm(L)}` }],
        dimsV: [{ a: -ht, b: ht, u: -hl, side: "left", tier: 1, lbl: `t=${fmtMm(T)}` }],
        cutA: { u: 0, lbl: "A" },
        cutB: { u: -0.35 * L, lbl: "B" },
      },
      elevation: {
        title: "FRONT ELEVATION (STEM, CAP & DIRT WALL)",
        uAxis: 1, vAxis: 2,
        outlines: [rectPoly(-hl, 0, hl, zTot)],
        dashed: [[[-hl, H], [hl, H]], [[-hl, zCapTop], [hl, zCapTop]]],
        dimsH: [{ a: -hl, b: hl, v: zTot, side: "top", tier: 1, lbl: `ABUT L = ${fmtMm(L)}` }],
        dimsV: [
          { a: 0, b: H, u: -hl, side: "left", tier: 1, lbl: `STEM=${fmtMm(H)}` },
          { a: H, b: zCapTop, u: -hl, side: "left", tier: 1, lbl: `CAP=${fmtMm(capH)}` },
          { a: zCapTop, b: zTot, u: -hl, side: "left", tier: 1, lbl: `DW=${fmtMm(dwH)}` },
        ],
        cutA: { u: 0, lbl: "A" },
        cutB: { v: 0.20 * H, horiz: true, lbl: "B" },
      },
      secA: {
        title: "SECTION A-A (TYPICAL ABUTMENT CROSS-SECTION)",
        normalAxis: 1, coordMm: 0, bandMm: 220, uAxis: 0, vAxis: 2,
        outlines: [secProf], voids: [],
        dimsH: [
          { a: -ht, b: ht, v: 0, side: "bot", tier: 1, lbl: `t = ${fmtMm(T)}` },
          { a: -ht - corbB, b: ht + 150, v: zTot, side: "top", tier: 1, lbl: `CAP W=${fmtMm(T + corbB + 150)}` },
        ],
        dimsV: [
          { a: 0, b: H, u: ht + 150, side: "right", tier: 1, lbl: `H=${fmtMm(H)}` },
          { a: H, b: zCapTop, u: ht + 150, side: "right", tier: 1, lbl: `${fmtMm(capH)}` },
          { a: zCapTop, b: zTot, u: ht + 150, side: "right", tier: 1, lbl: `DW=${fmtMm(dwH)}` },
        ],
      },
      secB: {
        title: "SECTION B-B (HORIZONTAL PLAN SECTION THROUGH STEM)",
        normalAxis: 2, coordMm: 0.20 * H, bandMm: 240, uAxis: 1, vAxis: 0,
        outlines: [rectPoly(-hl, -ht, hl, ht)], voids: [],
        dimsH: [{ a: -hl, b: hl, v: ht, side: "top", tier: 1, lbl: `ABUT L = ${fmtMm(L)}` }],
        dimsV: [{ a: -ht, b: ht, u: -hl, side: "left", tier: 1, lbl: `t = ${fmtMm(T)}` }],
        forceChangeReason: `Vertical elevation profile vs horizontal stem bar layout (both faces + distribution)`,
      },
    };
  }

  // =========================================================================
  // 2. ANALYTIC 3D -> 2D PLANE INTERSECTION ENGINE (`Pi ∩ 3D Polylines`)
  //    Upgraded K-95: Helical spiral hoop extraction, wide-spacing/maxVis
  //    closest-station fallback, rotated 3D polyline support, and optional
  //    off-plane 3D visibility (`includeOffPlane`) so ZERO 3D bars vanish in 2D!
  // =========================================================================
  function sliceGroupsAtPlane(groupsEval, secSpec, opts = {}) {
    const nAx = secSpec.normalAxis != null ? secSpec.normalAxis : secSpec.nAxis;
    const uAx = secSpec.uAxis;
    const vAx = secSpec.vAxis;
    const cMm = Number(secSpec.coordMm || 0);
    const band = Number(secSpec.bandMm || 220);
    const clipVMin = secSpec.clipVMin != null ? Number(secSpec.clipVMin) : null;
    const includeOffPlane = Boolean(opts && opts.includeOffPlane);

    const dots = [];
    const lines = [];
    const offPlaneDots = [];
    const offPlaneLines = [];
    const byMark = {};

    (groupsEval || []).forEach(ge => {
      const polys = ge.polylines_3d_mm || [];
      if (!polys.length) return;
      const mark = ge.mark || "B";
      const col = ge.color || "#dc2626";
      const dia = Number(ge.dia_mm || 16);
      const role = String(ge.role || "main");
      const spSpec = ge.spray_spec || {};
      const apKind = String((spSpec.array_path && spSpec.array_path.kind) || "").toLowerCase();
      const d2dAxis = String((ge.drafting_2d && ge.drafting_2d.bar_axis) || "").toLowerCase();
      const isHelix = apKind === "helix" || d2dAxis === "3d_helix" || String(ge.shape || "").toLowerCase().includes("spiral") || String(ge.shape || "").toLowerCase().includes("77");
      const hasCustomRot = Boolean(spSpec._mouseMeta && Math.abs(Number(spSpec._mouseMeta.rotZDeg || 0)) > 0.5);

      const markDots = [];
      let bestInPlaneDist = Infinity;
      const inPlaneCandidates = [];
      const fallbackAllInPlane = [];
      const fallbackOffDots = [];
      const fallbackOffLines = [];

      for (let pi = 0; pi < polys.length; pi++) {
        const poly = polys[pi];
        if (!poly || poly.length < 2) continue;
        let minN = Infinity, maxN = -Infinity;
        let minU = Infinity, maxU = -Infinity;
        let minV = Infinity, maxV = -Infinity;
        for (let k = 0; k < poly.length; k++) {
          const nv = Number(poly[k][nAx]);
          const uv = Number(poly[k][uAx]);
          const vv = Number(poly[k][vAx]);
          if (nv < minN) minN = nv; if (nv > maxN) maxN = nv;
          if (uv < minU) minU = uv; if (uv > maxU) maxU = uv;
          if (vv < minV) minV = vv; if (vv > maxV) maxV = vv;
        }
        const spanN = maxN - minN;
        const spanUV = Math.hypot(maxU - minU, maxV - minV);

        // 1. Helical / Spiral Confinement Tie sliced perpendicular to helix axis -> project ONE clean circular hoop loop at `cMm`!
        const nProgress = Math.abs(Number(poly[poly.length - 1][nAx]) - Number(poly[0][nAx]));
        if (isHelix && spanUV > 80 && poly.length >= 12 && spanN > 45 && nProgress >= 0.45 * spanN) {
          const nearPts = [];
          let closestIdx = 0, closestD = Infinity;
          for (let k = 0; k < poly.length; k++) {
            const d = Math.abs(Number(poly[k][nAx]) - cMm);
            if (d < closestD) { closestD = d; closestIdx = k; }
          }
          const win = Math.min(poly.length, 28);
          const i0 = Math.max(0, closestIdx - Math.floor(win / 2));
          const i1 = Math.min(poly.length - 1, i0 + win);
          for (let k = i0; k <= i1; k++) {
            nearPts.push([Number(poly[k][uAx]), Number(poly[k][vAx])]);
          }
          if (nearPts.length >= 6) {
            // Close the ring cleanly so circular spiral tie renders unmistakably as a hoop
            const cu = nearPts.reduce((s, q) => s + q[0], 0) / nearPts.length;
            const cv = nearPts.reduce((s, q) => s + q[1], 0) / nearPts.length;
            const avgR = nearPts.reduce((s, q) => s + Math.hypot(q[0] - cu, q[1] - cv), 0) / nearPts.length;
            if (avgR >= 35) {
              const ringPts = [];
              for (let k = 0; k <= 36; k++) {
                const a = (2 * PI * k) / 36;
                ringPts.push([cu + avgR * Math.cos(a), cv + avgR * Math.sin(a)]);
              }
              const cand = { dist: closestD, midN: Number(poly[closestIdx][nAx]), pts: ringPts };
              fallbackAllInPlane.push(cand);
              if (closestD <= Math.max(band, 350)) {
                inPlaneCandidates.push(cand);
                if (closestD < bestInPlaneDist) bestInPlaneDist = closestD;
              }
            }
          }
          continue;
        }

        // 2. Z-rotated custom 3D polyline -> project full 2D shape cleanly (NEVER lose it to 1 dot!)
        if (hasCustomRot && spanUV > 20) {
          const midN = 0.5 * (minN + maxN);
          const dist = Math.abs(midN - cMm);
          const pts2 = poly.map(pt => [Number(pt[uAx]), Number(pt[vAx])]);
          const cand = { dist, midN, pts: pts2 };
          fallbackAllInPlane.push(cand);
          if (dist <= Math.max(band, 0.5 * spanN + 80)) {
            inPlaneCandidates.push(cand);
            if (dist < bestInPlaneDist) bestInPlaneDist = dist;
          }
          continue;
        }

        if (spanN > 45) {
          // 3. In-plane mat / U-bar / L-bar whose main run lies parallel to the cut plane (ignoring short perpendicular return hooks!)
          const inplRun = extractInPlaneRun(poly, nAx, uAx, vAx, 15);
          if (inplRun && inplRun.runLen >= Math.max(250, 2.0 * spanN)) {
            const distR = Math.abs(inplRun.runN - cMm);
            const cand = { dist: distR, midN: inplRun.runN, pts: inplRun.runPts };
            fallbackAllInPlane.push(cand);
            if (distR <= band) {
              inPlaneCandidates.push(cand);
              if (distR < bestInPlaneDist) bestInPlaneDist = distR;
            }
            continue;
          }
          // Crossing bar: find exact linear intersection segments across `axis = cMm`
          let hitThisPoly = false;
          if (minN <= cMm + 1 && maxN >= cMm - 1) {
            for (let k = 0; k < poly.length - 1; k++) {
              const p0 = poly[k], p1 = poly[k + 1];
              const a0 = Number(p0[nAx]), a1 = Number(p1[nAx]);
              if ((a0 <= cMm && a1 >= cMm) || (a1 <= cMm && a0 >= cMm)) {
                const denom = a1 - a0;
                const t = Math.abs(denom) > 1e-6 ? clamp((cMm - a0) / denom, 0, 1) : 0.5;
                const u = Number(p0[uAx]) + t * (Number(p1[uAx]) - Number(p0[uAx]));
                const v = Number(p0[vAx]) + t * (Number(p1[vAx]) - Number(p0[vAx]));
                if (clipVMin != null && v < clipVMin - 1) continue;
                if (!markDots.some(d => Math.hypot(d.u - u, d.v - v) < 6)) {
                  markDots.push({ u, v, dia, color: col, mark, role });
                }
                hitThisPoly = true;
              }
            }
          }
          // If this longitudinal bar is curtailed / ends before `cMm`, track its projected dot for optional `Show All 3D Bars`!
          if (!hitThisPoly && includeOffPlane) {
            const pMid = poly[Math.floor(poly.length / 2)] || poly[0];
            const pu = Number(pMid[uAx]), pv = Number(pMid[vAx]);
            if (spanUV < 45) {
              if (!fallbackOffDots.some(d => Math.hypot(d.u - pu, d.v - pv) < 6)) {
                fallbackOffDots.push({ u: pu, v: pv, dia, color: col, mark, role, offPlane: true });
              }
            } else {
              fallbackOffLines.push({ pts: poly.map(pt => [Number(pt[uAx]), Number(pt[vAx])]), dia, color: col, mark, role, offPlane: true });
            }
          }
        } else {
          // In-plane bar (stirrup, transverse U-bar, link, crash barrier loop)
          const midN = 0.5 * (minN + maxN);
          const dist = Math.abs(midN - cMm);
          const cand = { dist, midN, pts: poly.map(pt => [Number(pt[uAx]), Number(pt[vAx])]) };
          fallbackAllInPlane.push(cand);
          if (dist <= band) {
            inPlaneCandidates.push(cand);
            if (dist < bestInPlaneDist) bestInPlaneDist = dist;
          }
        }
      }

      // Smart wide-spacing / maxVis sampling fallback: if a continuous array of stirrups had `dist` just above `band`
      // (e.g., 35m 4-girder span sampled to 220 bars -> 450mm between samples), keep the single closest station!
      if (!inPlaneCandidates.length && !markDots.length && fallbackAllInPlane.length) {
        const minAllD = Math.min(...fallbackAllInPlane.map(c => c.dist));
        const wideLimit = Math.max(band * 2.6, 680);
        if (minAllD <= wideLimit) {
          bestInPlaneDist = minAllD;
          fallbackAllInPlane.forEach(c => {
            if (Math.abs(c.dist - minAllD) <= 24) inPlaneCandidates.push(c);
          });
        } else if (includeOffPlane) {
          // Off-plane 3D bar (e.g. end-block bursting bar, support top bar, hinge hoop, single bar placed at custom depth!)
          fallbackAllInPlane.forEach(c => {
            if (Math.abs(c.dist - minAllD) <= 24) {
              fallbackOffLines.push({ pts: c.pts, dia, color: col, mark, role, offPlane: true });
            }
          });
        }
      }

      // Keep only the single closest station (all parallel sub-domains at that station, e.g. 3 girders at y=bestMidN!)
      const keptLines = [];
      if (inPlaneCandidates.length) {
        for (const cand of inPlaneCandidates) {
          if (Math.abs(cand.dist - bestInPlaneDist) <= 24) {
            if (clipVMin != null) {
              for (const subPts of clipPolyVMin(cand.pts, clipVMin)) {
                keptLines.push({ pts: subPts, dia, color: col, mark, role });
              }
            } else {
              keptLines.push({ pts: cand.pts, dia, color: col, mark, role });
            }
          }
        }
      }

      if (includeOffPlane && !markDots.length && !keptLines.length) {
        if (fallbackOffDots.length) offPlaneDots.push(...fallbackOffDots);
        if (fallbackOffLines.length) {
          const seenSig = new Set();
          fallbackOffLines.forEach(ln => {
            const p0 = ln.pts[0], pN = ln.pts[ln.pts.length - 1];
            const sig = `${Math.round(p0[0] / 12)},${Math.round(p0[1] / 12)},${Math.round(pN[0] / 12)},${Math.round(pN[1] / 12)}`;
            if (!seenSig.has(sig)) { seenSig.add(sig); offPlaneLines.push(ln); }
          });
        }
      }

      if (markDots.length || keptLines.length) {
        // Optional detail crop box (e.g. Zoomed Crash Barrier Detail 'X')
        const cb = secSpec.clipBox || null;
        const fDots = cb
          ? markDots.filter(d => d.u >= cb.minU && d.u <= cb.maxU && d.v >= cb.minV && d.v <= cb.maxV)
          : markDots;
        const clipPolyToU = (ptsIn, uLo, uHi) => {
          const out = [];
          for (let k = 0; k < ptsIn.length - 1; k++) {
            let [x0, y0] = ptsIn[k], [x1, y1] = ptsIn[k + 1];
            if ((x0 < uLo && x1 < uLo) || (x0 > uHi && x1 > uHi)) continue;
            if (x0 < uLo && x1 >= uLo) { const t = (uLo - x0) / Math.max(1e-6, x1 - x0); y0 += t * (y1 - y0); x0 = uLo; }
            else if (x1 < uLo && x0 >= uLo) { const t = (uLo - x0) / Math.min(-1e-6, x1 - x0); y1 = y0 + t * (y1 - y0); x1 = uLo; }
            if (x0 > uHi && x1 <= uHi) { const t = (uHi - x0) / Math.min(-1e-6, x1 - x0); y0 += t * (y1 - y0); x0 = uHi; }
            else if (x1 > uHi && x0 <= uHi) { const t = (uHi - x0) / Math.max(1e-6, x1 - x0); y1 = y0 + t * (y1 - y0); x1 = uHi; }
            if (!out.length || Math.hypot(out[out.length - 1][0] - x0, out[out.length - 1][1] - y0) > 0.5) out.push([x0, y0]);
            out.push([x1, y1]);
          }
          return out;
        };
        const fLines = cb
          ? keptLines
              .filter(ln => ln.pts.some(pt => pt[0] >= cb.minU && pt[0] <= cb.maxU && pt[1] >= cb.minV && pt[1] <= cb.maxV))
              .map(ln => ({ ...ln, pts: clipPolyToU(ln.pts, cb.minU + 20, cb.maxU) }))
              .filter(ln => ln.pts.length >= 2)
          : keptLines;
        if (!fDots.length && !fLines.length) return;
        dots.push(...fDots);
        lines.push(...fLines);
        const allPts = [
          ...fDots.map(d => [d.u, d.v]),
          ...fLines.flatMap(l => l.pts),
        ];
        const avgU = allPts.reduce((s, x) => s + x[0], 0) / allPts.length;
        const avgV = allPts.reduce((s, x) => s + x[1], 0) / allPts.length;
        // Pick RIGHT-MOST bar point as callout anchor so leader lines NEVER cross spaghetti-style over the entire concrete section!
        const anchorPool = fDots.length ? fDots.map(d => [d.u, d.v]) : allPts;
        let bestAnchor = anchorPool[0] || [avgU, avgV];
        for (let ai = 1; ai < anchorPool.length; ai++) {
          if (anchorPool[ai][0] > bestAnchor[0]) bestAnchor = anchorPool[ai];
        }
        byMark[mark] = {
          mark,
          desc: ge.desc || mark,
          dia_mm: dia,
          alt_dia_mm: Number(ge.alt_dia_mm || 0),
          pt_spec_label: String(ge.pt_spec_label || ""),
          color: col,
          role,
          gap_label: ge.gap_label || "",
          sprayed_count: Number(ge.sprayed_count || 0),
          dotCount: fDots.length,
          lineCount: fLines.length,
          avgU,
          avgV,
          anchor: bestAnchor,
          gapSpec: (ge.spray_spec && ge.spray_spec.gap) || {},
        };
      }
    });

    return { dots, lines, offPlaneDots, offPlaneLines, byMark };
  }

  /** Project ALL visible 3D bar groups onto ANY 2D Template Maker plane (Section, Elevation, Plan) with ZERO invisible zero-length polylines! */
  function projectAllGroupsFor2DCanvas(groupsEval, planeSpec, opts = {}) {
    const isSec = Boolean(opts.isSectionLike);
    if (isSec) {
      return sliceGroupsAtPlane(groupsEval, planeSpec, { includeOffPlane: opts.showAll3DBars !== false });
    }
    const uAx = planeSpec.uAxis;
    const vAx = planeSpec.vAxis;
    const clipVMin = planeSpec.clipVMin != null ? Number(planeSpec.clipVMin) : null;
    const dots = [];
    const lines = [];
    (groupsEval || []).forEach(ge => {
      const polys = ge.polylines_3d_mm || [];
      if (!polys.length) return;
      const mark = ge.mark || "B";
      const col = ge.color || "#2563eb";
      const dia = Number(ge.dia_mm || 12);
      const role = String(ge.role || "main");
      const uniqueLines = [];
      const seenLine = new Set();
      const seenDot = new Set();
      const maxPerGroup = 48;
      const step = polys.length > maxPerGroup ? Math.ceil(polys.length / maxPerGroup) : 1;
      const pushPoly2 = (pts2Raw) => {
        let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
        pts2Raw.forEach(([u, v]) => {
          if (u < minU) minU = u; if (u > maxU) maxU = u;
          if (v < minV) minV = v; if (v > maxV) maxV = v;
        });
        if (maxU - minU < 14 && maxV - minV < 14) {
          const cu = 0.5 * (minU + maxU), cv = 0.5 * (minV + maxV);
          if (clipVMin != null && cv < clipVMin - 1) return;
          const dk = `${Math.round(cu / 6)},${Math.round(cv / 6)}`;
          if (!seenDot.has(dk)) {
            seenDot.add(dk);
            dots.push({ u: cu, v: cv, dia, color: col, mark, role });
          }
        } else {
          const runs = clipVMin != null ? clipPolyVMin(pts2Raw, clipVMin) : [pts2Raw];
          for (const pts2 of runs) {
            if (pts2.length < 2) continue;
            const p0 = pts2[0], pN = pts2[pts2.length - 1];
            const lk = `${Math.round(p0[0] / 12)},${Math.round(p0[1] / 12)},${Math.round(pN[0] / 12)},${Math.round(pN[1] / 12)}`;
            if (!seenLine.has(lk)) {
              seenLine.add(lk);
              uniqueLines.push({ pts: pts2, dia, color: col, mark, role });
            }
          }
        }
      };
      for (let i = 0; i < polys.length; i += step) {
        const poly = polys[i];
        if (!poly || poly.length < 2) continue;
        pushPoly2(poly.map(pt => [Number(pt[uAx]), Number(pt[vAx])]));
      }
      // Always include final bar in array so endpoints are never clipped by step sampling
      if (polys.length > 1 && (polys.length - 1) % step !== 0) {
        const lastP = polys[polys.length - 1];
        if (lastP && lastP.length >= 2) {
          pushPoly2(lastP.map(pt => [Number(pt[uAx]), Number(pt[vAx])]));
        }
      }
      lines.push(...uniqueLines);
    });
    return { dots, lines, offPlaneDots: [], offPlaneLines: [], byMark: {} };
  }

  // =========================================================================
  // 3. AUTOMATIC CHANGE-OF-ARRANGEMENT DETECTOR (Section A-A vs Section B-B)
  // =========================================================================
  function detectArrangementChanges(secAData, secBData, groupsEval, viewSpecs) {
    const reasons = [];
    if (viewSpecs.secB && viewSpecs.secB.forceChangeReason) {
      reasons.push(viewSpecs.secB.forceChangeReason);
    }
    const marksA = Object.keys(secAData.byMark || {});
    const marksB = Object.keys(secBData.byMark || {});
    const onlyInA = marksA.filter(m => !secBData.byMark[m]);
    const onlyInB = marksB.filter(m => !secAData.byMark[m]);
    if (onlyInA.length) reasons.push(`Curtailed / absent at B-B: ${onlyInA.join(", ")}`);
    if (onlyInB.length) reasons.push(`Added at B-B zone: ${onlyInB.join(", ")}`);

    for (const m of marksA) {
      const a = secAData.byMark[m], b = secBData.byMark[m];
      if (!b) continue;
      if (a.dotCount !== b.dotCount && Math.abs(a.dotCount - b.dotCount) >= 1) {
        reasons.push(`${m} bar count changes (${a.dotCount} at A-A → ${b.dotCount} at B-B)`);
      } else if (a.dotCount >= 2 && b.dotCount >= 2 && !["tie", "diamond_tie", "link"].includes(a.role) && Math.abs(a.avgV - b.avgV) > 30) {
        reasons.push(`${m} shifts vertically by ${Math.round(Math.abs(a.avgV - b.avgV))} mm (crank/taper)`);
      }
    }

    (groupsEval || []).forEach(ge => {
      const gp = (ge.spray_spec && ge.spray_spec.gap) || {};
      if (gp.mode === "zoned_gap" && gp.end_gap_mm && gp.mid_gap_mm && Math.abs(gp.end_gap_mm - gp.mid_gap_mm) >= 10) {
        reasons.push(`${ge.mark} zoned spacing: @ ${gp.end_gap_mm} c/c (end/hinge) vs @ ${gp.mid_gap_mm} c/c (mid)`);
      }
    });

    return {
      hasChange: reasons.length > 0,
      reasons: reasons.slice(0, 4),
    };
  }

  // =========================================================================
  // 4. REPRESENTATIVE SINGLE BAR + ARRAY PATH PROJECTOR (PLAN & ELEVATION)
  // =========================================================================
  function buildPlanOrElevBars(groupsEval, viewSpec, singleBarMode = true) {
    const uAx = viewSpec.uAxis;
    const vAx = viewSpec.vAxis;
    const clipVMin = viewSpec.clipVMin != null ? Number(viewSpec.clipVMin) : null;
    const clipList = (barsIn) => {
      if (clipVMin == null) return barsIn;
      const outC = [];
      for (const pl of barsIn) {
        for (const sub of clipPolyVMin(pl, clipVMin)) outC.push(sub);
      }
      return outC;
    };
    const items = [];

    (groupsEval || []).forEach((ge, gIdx) => {
      const polys = ge.polylines_3d_mm || [];
      if (!polys.length) return;
      const col = ge.color || "#dc2626";
      const mark = ge.mark || `B${gIdx + 1}`;
      const dia = Number(ge.dia_mm || 16);
      const altDia = Number(ge.alt_dia_mm || 0);
      const diaTxt = ge.pt_spec_label ? String(ge.pt_spec_label) : (altDia > 0 ? `T${dia}+T${altDia}` : `T${dia}`);
      const label = `${mark}: ${diaTxt} ${ge.gap_label || ""} (${ge.sprayed_count || polys.length} nos)`.trim();
      const ap3 = ge.array_path_mm || [];

      if (!singleBarMode) {
        // Full Array mode: draw evenly sampled projected polylines (capped cleanly for SVG speed)
        const maxDraw = 48;
        const step = polys.length > maxDraw ? Math.ceil(polys.length / maxDraw) : 1;
        const drawnRaw = [];
        for (let i = 0; i < polys.length; i += step) {
          drawnRaw.push(polys[i].map(pt => [Number(pt[uAx]), Number(pt[vAx])]));
        }
        const drawn = clipList(drawnRaw);
        if (drawn.length) items.push({ mark, label, color: col, dia, role: String(ge.role || "main"), repBars: drawn, arrayPath: null, fullArray: true });
        return;
      }

      // GFC SINGLE-BAR + ARRAY-PATH MODE (IS:2502 / SP:34 Consultant Standard!)
      // Pick the representative bar closest to the 3D midpoint of `array_path_mm` so it ALWAYS sits cleanly on domain 0's array path!
      let midIdx = Math.min(polys.length - 1, Math.floor(polys.length * 0.35));
      if (ap3.length === 2) {
        const am0 = 0.5 * (Number(ap3[0][0]) + Number(ap3[1][0]));
        const am1 = 0.5 * (Number(ap3[0][1]) + Number(ap3[1][1]));
        const am2 = 0.5 * (Number(ap3[0][2]) + Number(ap3[1][2]));
        let bestD = Infinity;
        for (let pi = 0; pi < polys.length; pi++) {
          const pl = polys[pi];
          if (!pl || !pl.length) continue;
          const mp = pl[Math.floor(pl.length / 2)];
          const d3 = Math.hypot(Number(mp[0]) - am0, Number(mp[1]) - am1, Number(mp[2]) - am2);
          if (d3 < bestD) { bestD = d3; midIdx = pi; }
        }
      }
      const rep1Raw = (polys[midIdx] || ge.master_bar_mm || []).map(pt => [Number(pt[uAx]), Number(pt[vAx])]);
      const repBarsRaw = [rep1Raw];

      // If alternate bar (curtailed / cranked / dual face) has a visibly distinct profile in this view, show 1 dashed partner bar too!
      if (polys.length >= 2) {
        const altIdx = midIdx + 1 < polys.length ? midIdx + 1 : Math.max(0, midIdx - 1);
        const altCand = polys[altIdx].map(pt => [Number(pt[uAx]), Number(pt[vAx])]);
        const len1 = rep1Raw.length >= 2 ? Math.hypot(rep1Raw[rep1Raw.length - 1][0] - rep1Raw[0][0], rep1Raw[rep1Raw.length - 1][1] - rep1Raw[0][1]) : 0;
        const len2 = altCand.length >= 2 ? Math.hypot(altCand[altCand.length - 1][0] - altCand[0][0], altCand[altCand.length - 1][1] - altCand[0][1]) : 0;
        if (Math.abs(len1 - len2) > 150) {
          repBarsRaw.push(altCand);
        }
      }
      const repBars = clipList(repBarsRaw);
      if (!repBars.length) return;
      const rep1 = repBars[0];

      let arrayPath = null;
      if (ap3.length === 2) {
        const a0 = [Number(ap3[0][uAx]), Number(ap3[0][vAx])];
        const a1 = [Number(ap3[1][uAx]), Number(ap3[1][vAx])];
        const realApLen = Math.hypot(a1[0] - a0[0], a1[1] - a0[1]);
        const clippedAp = clipVMin != null ? clipPolyVMin([a0, a1], clipVMin) : [[a0, a1]];
        if (clippedAp.length && clippedAp[0].length >= 2) {
          const ca0 = clippedAp[0][0], ca1 = clippedAp[0][clippedAp[0].length - 1];
          const apLenVis = Math.hypot(ca1[0] - ca0[0], ca1[1] - ca0[1]);
          if (apLenVis > 60 && rep1.length) {
            const rMid = rep1[Math.floor(rep1.length / 2)] || rep1[0];
            const dx = ca1[0] - ca0[0], dy = ca1[1] - ca0[1];
            const tProj = clamp(((rMid[0] - ca0[0]) * dx + (rMid[1] - ca0[1]) * dy) / Math.max(1e-6, dx * dx + dy * dy), 0.12, 0.88);
            arrayPath = {
              p0: ca0,
              p1: ca1,
              tickPt: [ca0[0] + tProj * dx, ca0[1] + tProj * dy],
              lenMm: Math.round(realApLen),
              isZoned: Boolean(ge.spray_spec && ge.spray_spec.gap && ge.spray_spec.gap.mode === "zoned_gap"),
              gapSpec: (ge.spray_spec && ge.spray_spec.gap) || {},
            };
          }
        }
      } else if (ap3.length > 2) {
        // Ring / Perimeter array path (circular pier / rectangular pier / well)
        let apPts = ap3.map(pt => [Number(pt[uAx]), Number(pt[vAx])]);
        if (clipVMin != null) {
          const cAp = clipPolyVMin(apPts, clipVMin);
          apPts = cAp.length ? cAp[0] : [];
        }
        if (apPts.length > 2) {
          const xs = apPts.map(q => q[0]), ys = apPts.map(q => q[1]);
          if (Math.max(...xs) - Math.min(...xs) > 60 || Math.max(...ys) - Math.min(...ys) > 60) {
            arrayPath = { closedPts: apPts, lenMm: 0, isRing: true };
          }
        }
      }

      items.push({ mark, label, color: col, dia, role: String(ge.role || "main"), repBars, arrayPath, fullArray: false });
    });

    return items;
  }

  // =========================================================================
  // 5. FULL MULTI-VIEW MODEL BUILDER (REUSABLE BY UI, TESTS & EXPORTERS)
  // =========================================================================
  function buildMultiViewModel(cid, params, coverMm, sprayGroups, opts = {}) {
    const S = opts.sprayEngine
      || (typeof window !== "undefined" ? window.DL_REBAR_SPRAY : null)
      || (typeof globalThis !== "undefined" ? globalThis.DL_REBAR_SPRAY : null);
    const viewSpecs = getComponentViewSpecs(cid, params);
    const ev = S
      ? S.evaluateSprayGroups3D(cid, params, coverMm, sprayGroups || [], 260)
      : { component: cid, cover_mm: coverMm, concrete_m3: 0, total_steel_kg: 0, groups_eval: [] };
    const groupsEval = (ev.groups_eval || []).slice();
    // Also merge any legacy `customGroups3D` polylines from Template AI so 2D is 100% synced even for raw 3D AI cages!
    (opts.extraGroups3D || []).forEach((cg, idx) => {
      if (!cg || cg.visible === false) return;
      const polys = cg.polylines_3d_mm || cg.polylines || [];
      if (!polys.length) return;
      groupsEval.push({
        mark: cg.mark || `AI${idx + 1}`,
        role: cg.role || "main",
        desc: cg.description || cg.desc || "AI Custom 3D Bar",
        dia_mm: Number(cg.dia_mm || cg.dia || 20),
        alt_dia_mm: Number(cg.alt_dia_mm || 0),
        shape: cg.shape_code || cg.shape || "00",
        color: cg.color || "#06b6d4",
        sprayed_count: Number(cg.count || polys.length),
        gap_label: cg.spacing_mm ? `@ ${cg.spacing_mm} c/c` : `${polys.length} nos`,
        cut_length_m: Number(cg.cut_length_m || 0),
        total_wt_kg: Number(cg.total_wt_kg || 0),
        polylines_3d_mm: polys,
        master_bar_mm: polys[0] || [],
        array_path_mm: [],
        spray_spec: { gap: {} },
      });
    });
    const singleBarMode = opts.singleBarMode !== false;

    // Multi-Depth / Station Interactive Slicing (`opts.cutRatio` in [0.02..0.98], K-125!)
    if (opts.cutRatio != null && Number.isFinite(Number(opts.cutRatio))) {
      const rCut = clamp(Number(opts.cutRatio), 0.02, 0.98);
      const pUse = params || {};
      const nAx = viewSpecs.secA.normalAxis;
      let spanLenMm = 10000;
      let minAx = -5000;
      if (nAx === 2) {
        if (cid === "pier_circ" || cid === "pier_rect") spanLenMm = Number(pUse.hz || 6500);
        else if (cid === "well_caisson") spanLenMm = Number(pUse.wellH || 14000) + Number(pUse.capD || 1800);
        else spanLenMm = Number(pUse.abH || 6000);
        minAx = 0;
      } else if (nAx === 0) {
        spanLenMm = Number(pUse.capL || pUse.cgL || pUse.deckW || pUse.abL || 8500);
        minAx = -0.5 * spanLenMm;
      } else {
        spanLenMm = Number(pUse.span || pUse.slL || pUse.barrel || pUse.abL || pUse.pcY || pUse.ftY || 18000);
        minAx = -0.5 * spanLenMm;
      }
      const cCoord = minAx + rCut * spanLenMm;
      const distMm = Math.round(rCut * spanLenMm);
      viewSpecs.secA.coordMm = cCoord;
      if (typeof viewSpecs._psciZoneOutlinesAtCoord === "function") {
        const zInfo = viewSpecs._psciZoneOutlinesAtCoord(cCoord);
        viewSpecs.secA.outlines = zInfo.outlines;
        viewSpecs.secA.title = `SECTION A-A AT ${distMm.toLocaleString("en-IN")} mm (${(rCut * 100).toFixed(0)}% L · ${zInfo.zoneLbl})`;
      } else {
        const axTag = nAx === 2 ? "HEIGHT Z" : "STATION";
        viewSpecs.secA.title = `SECTION A-A AT ${axTag} = ${distMm.toLocaleString("en-IN")} mm (${(rCut * 100).toFixed(0)}%)`;
      }
      if (viewSpecs.plan && viewSpecs.plan.cutA && viewSpecs.plan.uAxis === nAx) {
        viewSpecs.plan.cutA = { u: cCoord, lbl: "A" };
      }
      if (viewSpecs.elevation && viewSpecs.elevation.cutA && viewSpecs.elevation.uAxis === nAx) {
        viewSpecs.elevation.cutA = { u: cCoord, lbl: "A" };
      }
    }

    const planBars = buildPlanOrElevBars(groupsEval, viewSpecs.plan, singleBarMode);
    const elevBars = buildPlanOrElevBars(groupsEval, viewSpecs.elevation, singleBarMode);
    const secAData = sliceGroupsAtPlane(groupsEval, viewSpecs.secA);
    const secBData = sliceGroupsAtPlane(groupsEval, viewSpecs.secB);
    const detailCBData = viewSpecs.detailCB ? sliceGroupsAtPlane(groupsEval, viewSpecs.detailCB) : null;
    const changeInfo = detectArrangementChanges(secAData, secBData, groupsEval, viewSpecs);

    return {
      component: cid,
      cover_mm: coverMm,
      concrete_m3: ev.concrete_m3,
      total_steel_kg: ev.total_steel_kg,
      hysd_steel_kg: Number(ev.hysd_steel_kg != null ? ev.hysd_steel_kg : ev.total_steel_kg || 0),
      pt_strand_kg: Number(ev.pt_strand_kg || 0),
      groups_eval: groupsEval,
      viewSpecs,
      planBars,
      elevBars,
      secAData,
      secBData,
      detailCBData,
      changeInfo,
      singleBarMode,
    };
  }

  function _getLiveCadSettings(meta) {
    const base = (typeof window !== "undefined" && window.DL_CAD_SETTINGS && typeof window.DL_CAD_SETTINGS.get === "function")
      ? window.DL_CAD_SETTINGS.get()
      : {
          plot_theme: "color_white",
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
          bar_dot_mode: "constant",
          bar_dot_dia_mm: 22,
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
          dim_units: "mm",
          dim_precision: 0,
          use_template_drafting_2d: true,
          show_concrete_hatch: false,
          show_centerlines: true,
        };
    return Object.assign({}, base, (meta && meta.cadSettings && typeof meta.cadSettings === "object") ? meta.cadSettings : {});
  }

  function _svgRoleColor(role, fallbackColor, cadCfg, isDark) {
    if (cadCfg && cadCfg.plot_theme === "monochrome_ctb") return isDark ? "#e2e8f0" : "#111827";
    const r = String(role || "main").toLowerCase();
    if (r === "pt_tendon") return "#d946ef";
    if (["tie", "tie_high", "tie_low", "step_hanger", "diamond_tie", "bulb_link", "end_burst", "stirrup", "ped_tie", "cap_tie", "hinge_hoop", "ped_cage", "cap_grid"].includes(r)) {
      return (cadCfg && cadCfg.bar_color_stirrup) || fallbackColor || "#1D4ED8";
    }
    if (["top_bar", "deck_cont", "main_high", "main_low"].includes(r)) {
      return (cadCfg && cadCfg.bar_color_top_dash) || fallbackColor || "#0E7490";
    }
    if (["curtailed", "deck_tr", "inner_ring", "cb_long", "wall_dist", "dw_dist", "sec", "dist", "step_u_bar"].includes(r)) {
      return (cadCfg && cadCfg.bar_color_sec) || fallbackColor || "#0F8A43";
    }
    if (["skin", "link", "haunch", "chair_link", "rad_link", "cb_loop", "curb_diag", "jack_mesh"].includes(r)) {
      return (cadCfg && cadCfg.bar_color_skin) || fallbackColor || "#9333EA";
    }
    return (cadCfg && cadCfg.bar_color_main) || fallbackColor || "#C81E1E";
  }

  function _svgCalloutTipMarkup(ax, ay, fromX, fromY, color, cadCfg) {
    const tip = String((cadCfg && cadCfg.callout_leader_tip) || "narrow_arrow").toLowerCase();
    if (tip === "none") return "";
    const dx = fromX - ax, dy = fromY - ay;
    const dist = Math.hypot(dx, dy);
    const ux = dist < 1e-4 ? 1 : dx / dist;
    const uy = dist < 1e-4 ? 0 : dy / dist;
    const px = -uy, py = ux;
    const lenSc = Number((cadCfg && cadCfg.callout_arrow_length_scale) || 1.0);
    const aspect = Number((cadCfg && cadCfg.callout_arrow_aspect) || 0.20);
    const arrLen = Math.max(5.0, 9.5 * lenSc);
    const halfW = Math.max(1.2, arrLen * aspect);
    if (tip === "micro_dot") {
      return `<circle cx="${ax.toFixed(1)}" cy="${ay.toFixed(1)}" r="${Math.max(1.3, 1.8 * lenSc).toFixed(1)}" fill="${esc(color)}"/>`;
    }
    if (tip === "arch_tick") {
      const tl = arrLen * 0.45, c = 0.7071;
      const rx = ux * c - uy * c, ry = ux * c + uy * c;
      return `<line x1="${(ax - rx * tl).toFixed(1)}" y1="${(ay - ry * tl).toFixed(1)}" x2="${(ax + rx * tl).toFixed(1)}" y2="${(ay + ry * tl).toFixed(1)}" stroke="${esc(color)}" stroke-width="1.4"/>`;
    }
    const b1x = ax + ux * arrLen + px * halfW, b1y = ay + uy * arrLen + py * halfW;
    const b2x = ax + ux * arrLen - px * halfW, b2y = ay + uy * arrLen - py * halfW;
    if (tip === "open_arrow") {
      return `<polyline points="${b1x.toFixed(1)},${b1y.toFixed(1)} ${ax.toFixed(1)},${ay.toFixed(1)} ${b2x.toFixed(1)},${b2y.toFixed(1)}" fill="none" stroke="${esc(color)}" stroke-width="1.2" stroke-linejoin="miter"/>`;
    }
    return `<polygon points="${ax.toFixed(1)},${ay.toFixed(1)} ${b1x.toFixed(1)},${b1y.toFixed(1)} ${b2x.toFixed(1)},${b2y.toFixed(1)}" fill="${esc(color)}"/>`;
  }

  // =========================================================================
  // 6. EXECUTIVE CONSULTANT GFC CAD SVG RENDERER (UNHATCHED REINFORCEMENT STD)
  // =========================================================================
  function renderPanelSvg(panelSpec, box, theme, drawContentFn, isSection = false, cadCfg = null) {
    const cfg = cadCfg || _getLiveCadSettings();
    const { x, y, w, h } = box;
    const padL = 86, padR = 186, padT = 62, padB = 72;
    const innerW = Math.max(80, w - padL - padR);
    const innerH = Math.max(80, h - padT - padB);

    const allPts = [
      ...(panelSpec.outlines || []).flat(),
      ...(panelSpec.dashed || []).flat(),
    ];
    let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
    allPts.forEach(([u, v]) => {
      if (u < minU) minU = u;
      if (u > maxU) maxU = u;
      if (v < minV) minV = v;
      if (v > maxV) maxV = v;
    });
    if (!isFinite(minU)) { minU = -1000; maxU = 1000; minV = 0; maxV = 1000; }
    const spanU = Math.max(100, maxU - minU);
    const spanV = Math.max(100, maxV - minV);
    const sc = Math.min(innerW / spanU, innerH / spanV);
    const cxMm = 0.5 * (minU + maxU), cyMm = 0.5 * (minV + maxV);
    const cxPx = x + padL + 0.5 * innerW, cyPx = y + padT + 0.5 * innerH;

    const tx = u => cxPx + (u - cxMm) * sc;
    const ty = v => cyPx - (v - cyMm) * sc;
    const polyStr = pts => pts.map(([u, v]) => `${tx(u).toFixed(1)},${ty(v).toFixed(1)}`).join(" ");
    const rawScale = 3.05 / Math.max(0.002, sc);
    const stdScales = [5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500];
    const scaleDen = stdScales.reduce((best, s) => Math.abs(s - rawScale) < Math.abs(best - rawScale) ? s : best, 100);

    let svg = `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${theme.panelBg}" stroke="${theme.border}" stroke-width="1.0"/>`;
    svg += `<line x1="${x + 10}" y1="${y + 23}" x2="${x + w - 10}" y2="${y + 23}" stroke="${theme.titleRule}" stroke-width="1.1"/>`;
    svg += `<line x1="${x + 10}" y1="${y + 25.5}" x2="${x + w - 10}" y2="${y + 25.5}" stroke="${theme.titleRule}" stroke-width="0.45"/>`;
    svg += `<text x="${x + 12}" y="${y + 17.5}" fill="${theme.titleTxt}" font-size="11" font-weight="800" letter-spacing="0.4" font-family="system-ui,Segoe UI,sans-serif">${esc(panelSpec.title)}</text>`;
    svg += `<text x="${x + w - 12}" y="${y + 17.5}" fill="${theme.muted}" font-size="9.3" font-weight="700" font-family="monospace" text-anchor="end">SCALE 1:${scaleDen} · DIMS ${String(cfg.dim_units || "mm")}</text>`;

    // Concrete outlines (Hatching optional via Settings Panel — OFF by default per SP:34!)
    const concSw = Math.max(1.0, (Number(cfg.concrete_lineweight_mm || 0.30) / 0.30) * (isSection ? 1.85 : 1.45));
    const useHatchFill = Boolean(isSection && cfg.show_concrete_hatch);
    (panelSpec.outlines || []).forEach(pl => {
      svg += `<polygon points="${polyStr(pl)}" fill="${useHatchFill ? "url(#rs2ConcHatch)" : theme.concFill}" stroke="${theme.concStroke}" stroke-width="${concSw.toFixed(2)}" stroke-linejoin="miter"/>`;
    });
    (panelSpec.voids || []).forEach(pl => {
      svg += `<polygon points="${polyStr(pl)}" fill="${theme.panelBg}" stroke="${theme.concStroke}" stroke-width="1.4"/>`;
    });
    (panelSpec.dashed || []).forEach(pl => {
      if (pl.length === 2) {
        svg += `<line x1="${tx(pl[0][0]).toFixed(1)}" y1="${ty(pl[0][1]).toFixed(1)}" x2="${tx(pl[1][0]).toFixed(1)}" y2="${ty(pl[1][1]).toFixed(1)}" stroke="${theme.dashStroke}" stroke-width="0.9" stroke-dasharray="5,3"/>`;
      } else {
        svg += `<polygon points="${polyStr(pl)}" fill="none" stroke="${theme.dashStroke}" stroke-width="0.9" stroke-dasharray="5,3"/>`;
      }
    });
    (panelSpec.breakLinesH || []).forEach(bl => {
      const x0b = tx(bl.u0), x1b = tx(bl.u1), yb = ty(bl.v);
      const xmb = 0.5 * (x0b + x1b);
      const dxb = Math.max(4, Math.min(11, Math.abs(x1b - x0b) * 0.18));
      const ampb = 5.0;
      const zz = [
        [x0b - 6, yb], [xmb - dxb, yb], [xmb - 0.35 * dxb, yb - ampb],
        [xmb + 0.35 * dxb, yb + ampb], [xmb + dxb, yb], [x1b + 6, yb],
      ].map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(" ");
      svg += `<polyline points="${zz}" fill="none" stroke="${theme.concStroke}" stroke-width="1.35"/>`;
    });
    if (cfg.show_centerlines !== false) {
      (panelSpec.centerlines || []).forEach(cl => {
        if (cl.length >= 2) {
          svg += `<line x1="${tx(cl[0][0]).toFixed(1)}" y1="${ty(cl[0][1]).toFixed(1)}" x2="${tx(cl[1][0]).toFixed(1)}" y2="${ty(cl[1][1]).toFixed(1)}" stroke="${theme.clStroke}" stroke-width="0.75" stroke-dasharray="10,3,2,3"/>`;
        }
      });
    }

    const dTxtSc = Number(cfg.dim_text_scale || 1.0);
    const dArrStyle = String(cfg.dim_arrow_style || "narrow_arrow").toLowerCase();
    const dimMarker = dArrStyle === "arch_tick" ? "" : (dArrStyle === "small_dot" ? ' marker-start="url(#rs2Dot)" marker-end="url(#rs2Dot)"' : ' marker-start="url(#rs2Arr)" marker-end="url(#rs2Arr)"');
    const dimFontH = (8.8 * dTxtSc).toFixed(1);
    const fmtDimLbl = (rawLbl, aVal, bVal) => {
      if (String(cfg.dim_units || "mm") === "m" && /^\d+(?:\.\d+)?$/.test(String(rawLbl || "").trim())) {
        const prec = Math.max(2, Number(cfg.dim_precision || 0));
        return `${(Math.abs(Number(bVal) - Number(aVal)) / 1000).toFixed(prec)} m`;
      }
      return String(rawLbl);
    };

    const drawDimH = d => {
      const x1 = tx(d.a), x2 = tx(d.b);
      if (Math.abs(x2 - x1) < 8) return "";
      const dir = d.side === "bot" ? 1 : -1;
      const off = 16 + ((d.tier || 1) - 1) * 18;
      const yRef = ty(d.v);
      const yDim = clamp(yRef + dir * off, y + 34, y + h - 12);
      const xm = 0.5 * (x1 + x2);
      const lblS = fmtDimLbl(d.lbl, d.a, d.b);
      const txtW = Math.max(30, lblS.length * 5.6 * dTxtSc + 8);
      const ticks = dArrStyle === "arch_tick"
        ? `<line x1="${(x1 - 3.2).toFixed(1)}" y1="${(yDim + 3.2).toFixed(1)}" x2="${(x1 + 3.2).toFixed(1)}" y2="${(yDim - 3.2).toFixed(1)}" stroke="${theme.dim}" stroke-width="1.35"/><line x1="${(x2 - 3.2).toFixed(1)}" y1="${(yDim + 3.2).toFixed(1)}" x2="${(x2 + 3.2).toFixed(1)}" y2="${(yDim - 3.2).toFixed(1)}" stroke="${theme.dim}" stroke-width="1.35"/>`
        : "";
      return `
        <line x1="${x1.toFixed(1)}" y1="${(yRef + dir * 3.5).toFixed(1)}" x2="${x1.toFixed(1)}" y2="${(yDim + dir * 4.5).toFixed(1)}" stroke="${theme.dim}" stroke-width="0.72"/>
        <line x1="${x2.toFixed(1)}" y1="${(yRef + dir * 3.5).toFixed(1)}" x2="${x2.toFixed(1)}" y2="${(yDim + dir * 4.5).toFixed(1)}" stroke="${theme.dim}" stroke-width="0.72"/>
        <line x1="${(x1 - 2).toFixed(1)}" y1="${yDim.toFixed(1)}" x2="${(x2 + 2).toFixed(1)}" y2="${yDim.toFixed(1)}" stroke="${theme.dim}" stroke-width="0.9"${dimMarker}/>
        ${ticks}
        <rect x="${(xm - txtW / 2).toFixed(1)}" y="${(yDim - 7.0 * dTxtSc).toFixed(1)}" width="${txtW.toFixed(1)}" height="${(12.5 * dTxtSc).toFixed(1)}" fill="${theme.panelBg}" fill-opacity="0.94"/>
        <text x="${xm.toFixed(1)}" y="${(yDim + 2.8 * dTxtSc).toFixed(1)}" fill="${theme.dimTxt}" font-size="${dimFontH}" font-weight="700" font-family="monospace" text-anchor="middle">${esc(lblS)}</text>`;
    };

    const drawDimV = d => {
      const y1 = ty(d.a), y2 = ty(d.b);
      const segPx = Math.abs(y2 - y1);
      if (segPx < 6) return "";
      const dir = d.side === "right" ? 1 : -1;
      const off = 18 + ((d.tier || 1) - 1) * 22;
      const xRef = tx(d.u);
      const xDim = clamp(xRef + dir * off, x + 22, x + w - padR - 6);
      const ym = 0.5 * (y1 + y2);
      const lblStr = fmtDimLbl(d.lbl, d.a, d.b);
      const isShort = segPx < Math.max(36, lblStr.length * 5.2 * dTxtSc);
      const ticks = dArrStyle === "arch_tick"
        ? `<line x1="${(xDim - 3.0).toFixed(1)}" y1="${(y1 + 3.0).toFixed(1)}" x2="${(xDim + 3.0).toFixed(1)}" y2="${(y1 - 3.0).toFixed(1)}" stroke="${theme.dim}" stroke-width="1.3"/><line x1="${(xDim - 3.0).toFixed(1)}" y1="${(y2 + 3.0).toFixed(1)}" x2="${(xDim + 3.0).toFixed(1)}" y2="${(y2 - 3.0).toFixed(1)}" stroke="${theme.dim}" stroke-width="1.3"/>`
        : "";
      const txtEl = isShort
        ? (() => {
            const txH = xDim + (dir < 0 ? -5.5 : 5.5);
            const anc = dir < 0 ? "end" : "start";
            const bw = lblStr.length * 5.2 * dTxtSc + 5;
            const bx = dir < 0 ? txH - bw + 2 : txH - 2;
            return `<rect x="${bx.toFixed(1)}" y="${(ym - 5.8 * dTxtSc).toFixed(1)}" width="${bw.toFixed(1)}" height="${(11.5 * dTxtSc).toFixed(1)}" fill="${theme.panelBg}" fill-opacity="0.93"/><text x="${txH.toFixed(1)}" y="${(ym + 3.0 * dTxtSc).toFixed(1)}" fill="${theme.dimTxt}" font-size="${(8.3 * dTxtSc).toFixed(1)}" font-weight="700" font-family="monospace" text-anchor="${anc}">${esc(lblStr)}</text>`;
          })()
        : (() => {
            const txtX = xDim + (dir < 0 ? -5.0 : 10.5);
            return `<text x="${txtX.toFixed(1)}" y="${ym.toFixed(1)}" fill="${theme.dimTxt}" font-size="${dimFontH}" font-weight="700" font-family="monospace" text-anchor="middle" transform="rotate(-90 ${txtX.toFixed(1)} ${ym.toFixed(1)})">${esc(lblStr)}</text>`;
          })();
      return `
        <line x1="${(xRef + dir * 3.5).toFixed(1)}" y1="${y1.toFixed(1)}" x2="${(xDim + dir * 4.5).toFixed(1)}" y2="${y1.toFixed(1)}" stroke="${theme.dim}" stroke-width="0.72"/>
        <line x1="${(xRef + dir * 3.5).toFixed(1)}" y1="${y2.toFixed(1)}" x2="${(xDim + dir * 4.5).toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${theme.dim}" stroke-width="0.72"/>
        <line x1="${xDim.toFixed(1)}" y1="${(y1 + 2.0).toFixed(1)}" x2="${xDim.toFixed(1)}" y2="${(y2 - 2.0).toFixed(1)}" stroke="${theme.dim}" stroke-width="0.9"${dimMarker}/>
        ${ticks}
        ${txtEl}`;
    };

    // Custom bar + array-path + section content callback
    svg += drawContentFn({ tx, ty, sc, minU, maxU, minV, maxV, x, y, w, h, padL, padR, padT, padB, drawDimH, drawDimV });

    // Render panel concrete dimensions
    (panelSpec.dimsH || []).forEach(d => { svg += drawDimH(d); });
    (panelSpec.dimsV || []).forEach(d => { svg += drawDimV(d); });

    // Section Cut-Line Markers (`A-A` & `B-B`) placed cleanly OUTSIDE tier-1 dimension lines (zero text collision!)
    const hasBotDims = (panelSpec.dimsH || []).some(d => d.side === "bot") || Boolean(panelSpec.zonedAxisLen);
    const drawCutMarker = (cut, show) => {
      if (!cut || !show) return "";
      const colC = cut.lbl === "A" ? "#0369a1" : "#c2410c";
      if (cut.horiz) {
        const yc = ty(cut.v);
        const xL = Math.max(x + 26, tx(minU) - 34);
        const xR = Math.min(x + w - padR - 14, tx(maxU) + 32);
        return `
          <line x1="${xL.toFixed(1)}" y1="${yc.toFixed(1)}" x2="${xR.toFixed(1)}" y2="${yc.toFixed(1)}" stroke="${colC}" stroke-width="1.3" stroke-dasharray="10,3,2,3"/>
          <circle cx="${(xL - 9).toFixed(1)}" cy="${yc.toFixed(1)}" r="8" fill="${theme.panelBg}" stroke="${colC}" stroke-width="1.6"/><text x="${(xL - 9).toFixed(1)}" y="${(yc + 3.2).toFixed(1)}" fill="${colC}" font-size="9" font-weight="800" text-anchor="middle">${cut.lbl}</text>
          <circle cx="${(xR + 9).toFixed(1)}" cy="${yc.toFixed(1)}" r="8" fill="${theme.panelBg}" stroke="${colC}" stroke-width="1.6"/><text x="${(xR + 9).toFixed(1)}" y="${(yc + 3.2).toFixed(1)}" fill="${colC}" font-size="9" font-weight="800" text-anchor="middle">${cut.lbl}</text>`;
      }
      const xc = tx(cut.u);
      const yT = Math.max(y + 40, ty(maxV) - 34);
      const yB = Math.min(y + h - 14, ty(minV) + (hasBotDims ? 48 : 30));
      return `
        <line x1="${xc.toFixed(1)}" y1="${yT.toFixed(1)}" x2="${xc.toFixed(1)}" y2="${yB.toFixed(1)}" stroke="${colC}" stroke-width="1.3" stroke-dasharray="10,3,2,3"/>
        <circle cx="${xc.toFixed(1)}" cy="${(yT - 8).toFixed(1)}" r="8" fill="${theme.panelBg}" stroke="${colC}" stroke-width="1.6"/><text x="${xc.toFixed(1)}" y="${(yT - 4.8).toFixed(1)}" fill="${colC}" font-size="9" font-weight="800" text-anchor="middle">${cut.lbl}</text>
        <circle cx="${xc.toFixed(1)}" cy="${(yB + 8).toFixed(1)}" r="8" fill="${theme.panelBg}" stroke="${colC}" stroke-width="1.6"/><text x="${xc.toFixed(1)}" y="${(yB + 11.2).toFixed(1)}" fill="${colC}" font-size="9" font-weight="800" text-anchor="middle">${cut.lbl}</text>`;
    };
    if (panelSpec.cutA) svg += drawCutMarker(panelSpec.cutA, true);
    if (panelSpec.cutB && panelSpec._showCutB) svg += drawCutMarker(panelSpec.cutB, true);

    return svg;
  }

  function renderPlanOrElevContent(bars, ctx, theme, viewSpec, cadCfg = null) {
    const cfg = cadCfg || _getLiveCadSettings();
    const isDark = theme.bg === "#0b1220";
    const baseSw = Number(cfg.bar_svg_stroke_px || 1.35);
    let out = "";
    // 1. Constant Crisp Bar Lineweight (Color Distinguishes Roles Only — K-94!)
    bars.forEach(item => {
      const col = _svgRoleColor(item.role, item.color, cfg, isDark);
      item.repBars.forEach((pts, rIdx) => {
        if (!pts || pts.length < 2) return;
        const pStr = pts.map(([u, v]) => `${ctx.tx(u).toFixed(1)},${ctx.ty(v).toFixed(1)}`).join(" ");
        const sw = (item.fullArray ? baseSw * 0.85 : (rIdx === 0 ? baseSw : baseSw * 0.88)).toFixed(2);
        const dash = rIdx > 0 ? ' stroke-dasharray="5,3"' : "";
        out += `<polyline points="${pStr}" fill="none" stroke="${esc(col)}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"${dash}/>`;
      });
    });

    // 2. Clean Staggered Array-Path Distribution Lines (IS:2502 / SP:34 Single-Bar Convention!)
    let hBand = 0, vBand = 0, noteIdx = 0;
    const placedHorizYs = [];
    const rightX = ctx.x + ctx.w - ctx.padR + 18;
    bars.forEach(item => {
      const col = _svgRoleColor(item.role, item.color, cfg, isDark);
      const ap = item.arrayPath;
      if (ap && ap.p0 && ap.p1) {
        let x0 = ctx.tx(ap.p0[0]), y0 = ctx.ty(ap.p0[1]);
        let x1 = ctx.tx(ap.p1[0]), y1 = ctx.ty(ap.p1[1]);
        let xt = ctx.tx(ap.tickPt[0]), yt = ctx.ty(ap.tickPt[1]);
        const isHoriz = Math.abs(x1 - x0) >= Math.abs(y1 - y0);
        if (isHoriz) {
          const shift = ((hBand % 4) - 1.5) * 14;
          y0 += shift; y1 += shift; yt += shift;
          hBand++;
        } else {
          const shift = ((vBand % 3) - 1) * 16;
          x0 += shift; x1 += shift; xt += shift;
          vBand++;
        }
        const dxP = x1 - x0, dyP = y1 - y0;
        const lenP = Math.max(1, Math.hypot(dxP, dyP));
        const nx = (-dyP / lenP) * 5.5, ny = (dxP / lenP) * 5.5;
        out += `
          <line x1="${(x0 - nx).toFixed(1)}" y1="${(y0 - ny).toFixed(1)}" x2="${(x0 + nx).toFixed(1)}" y2="${(y0 + ny).toFixed(1)}" stroke="${esc(col)}" stroke-width="1.05"/>
          <line x1="${(x1 - nx).toFixed(1)}" y1="${(y1 - ny).toFixed(1)}" x2="${(x1 + nx).toFixed(1)}" y2="${(y1 + ny).toFixed(1)}" stroke="${esc(col)}" stroke-width="1.05"/>
          <line x1="${x0.toFixed(1)}" y1="${y0.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${y1.toFixed(1)}" stroke="${esc(col)}" stroke-width="0.95" stroke-dasharray="4,2" marker-start="url(#rs2ArrC)" marker-end="url(#rs2ArrC)"/>
          <circle cx="${xt.toFixed(1)}" cy="${yt.toFixed(1)}" r="2.4" fill="${esc(col)}" stroke="${theme.panelBg}" stroke-width="0.8"/>`;
        const spanTag = ap.lenMm > 0 ? ` · L=${fmtMm(ap.lenMm)}` : "";
        const lblFull = `${item.label}${spanTag}`;
        if (isHoriz && Math.abs(x1 - x0) > 85 && placedHorizYs.length < 2 && placedHorizYs.every(py => Math.abs(py - y0) >= 15)) {
          placedHorizYs.push(y0);
          const xm = 0.5 * (x0 + x1);
          const lblShort = lblFull.length > 34 ? lblFull.slice(0, 33) + "…" : lblFull;
          const tw = Math.min(Math.abs(x1 - x0) - 8, lblShort.length * 5.0 + 8);
          out += `<rect x="${(xm - tw / 2).toFixed(1)}" y="${(y0 - 11.5).toFixed(1)}" width="${tw.toFixed(1)}" height="11" rx="2" fill="${theme.panelBg}" fill-opacity="0.93"/>`;
          out += `<text x="${xm.toFixed(1)}" y="${(y0 - 3).toFixed(1)}" fill="${esc(item.color)}" font-size="8.3" font-weight="700" font-family="monospace" text-anchor="middle">${esc(lblShort)}</text>`;
        } else if (!isHoriz && Math.abs(y1 - y0) > 65 && vBand <= 2) {
          const ym = 0.5 * (y0 + y1);
          const lblV = `${item.mark} (${fmtMm(ap.lenMm)})`;
          const tw = lblV.length * 5.0 + 8;
          out += `<rect x="${(x0 + 4).toFixed(1)}" y="${(ym - 6).toFixed(1)}" width="${tw.toFixed(1)}" height="11" rx="2" fill="${theme.panelBg}" fill-opacity="0.93"/>`;
          out += `<text x="${(x0 + 8).toFixed(1)}" y="${(ym + 2.5).toFixed(1)}" fill="${esc(item.color)}" font-size="8.1" font-weight="700" font-family="monospace">${esc(lblV)}</text>`;
        }
      }
      // Clean right-side Circled Bar-Mark Callout with Sleek Narrow Arrowhead pointing directly to the bar (K-99!)
      const bubScaleP = Number(cfg.callout_bubble_scale || 0.88);
      const txtScaleP = Number(cfg.callout_text_scale || 0.95);
      const bubShapeP = String(cfg.callout_bubble_shape || "circle").toLowerCase();
      const coColP = cfg.plot_theme === "monochrome_ctb" ? (isDark ? "#e2e8f0" : "#111827") : (cfg.callout_color || (isDark ? "#e2e8f0" : "#1E293B"));
      const bubRP = 7.8 * bubScaleP;
      const ly = ctx.y + 40 + noteIdx * 20;
      if (ly < ctx.y + ctx.h - 14) {
        // Pick right-most point on the primary representative bar as leader arrow anchor
        let anchorPx = null;
        if (item.repBars && item.repBars.length && item.repBars[0] && item.repBars[0].length) {
          const pts0 = item.repBars[0];
          const rPt = pts0.reduce((best, pt) => (pt[0] > best[0] ? pt : best), pts0[0]);
          anchorPx = [ctx.tx(rPt[0]), ctx.ty(rPt[1])];
        }
        const shelfXP = rightX + 8;
        if (anchorPx) {
          const [axP, ayP] = anchorPx;
          const elbXP = Math.max(axP + 10, shelfXP - 16);
          out += `<polyline points="${axP.toFixed(1)},${ayP.toFixed(1)} ${elbXP.toFixed(1)},${ly.toFixed(1)} ${shelfXP.toFixed(1)},${ly.toFixed(1)}" fill="none" stroke="${esc(coColP)}" stroke-width="0.85" stroke-opacity="0.88"/>`;
          out += _svgCalloutTipMarkup(axP, ayP, elbXP, ly, coColP, cfg);
        }
        const compactL = item.label.replace(/^[^:]+:\s*/, "").replace(/\s*nos\)/g, ")").replace(/\/path/g, "");
        const shortL = compactL.length > 22 ? compactL.slice(0, 21) + "…" : compactL;
        if (bubShapeP === "none") {
          out += `<text x="${(shelfXP + 4).toFixed(1)}" y="${(ly + 3.0 * txtScaleP).toFixed(1)}" fill="${theme.ink}" font-size="${(8.0 * txtScaleP).toFixed(1)}" font-weight="700" font-family="monospace">[${esc(item.mark)}] ${esc(shortL)}</text>`;
        } else {
          const cxBP = shelfXP + bubRP + 1;
          out += `<circle cx="${cxBP.toFixed(1)}" cy="${ly.toFixed(1)}" r="${bubRP.toFixed(1)}" fill="${theme.panelBg}" stroke="${esc(item.role === "pt_tendon" ? "#d946ef" : coColP)}" stroke-width="1.2"/>`;
          out += `<text x="${cxBP.toFixed(1)}" y="${(ly + 2.8 * txtScaleP).toFixed(1)}" fill="${item.role === "pt_tendon" ? "#a21caf" : theme.ink}" font-size="${(7.4 * txtScaleP).toFixed(1)}" font-weight="800" font-family="monospace" text-anchor="middle">${esc(item.mark)}</text>`;
          out += `<text x="${(cxBP + bubRP + 5).toFixed(1)}" y="${(ly + 2.8 * txtScaleP).toFixed(1)}" fill="${theme.ink}" font-size="${(7.9 * txtScaleP).toFixed(1)}" font-weight="600" font-family="monospace">${esc(shortL)}</text>`;
        }
        noteIdx++;
      }
    });

    // 3. Draw 3-Zone Stirrup Dimension Chain on Elevation if any group is `zoned_gap`!
    if (viewSpec && viewSpec.zonedAxisLen > 0) {
      const zonedGrp = bars.find(b => b.arrayPath && b.arrayPath.isZoned && b.arrayPath.gapSpec);
      if (zonedGrp) {
        const gp = zonedGrp.arrayPath.gapSpec;
        const er = clamp(Number(gp.end_zone_ratio || 0.24), 0.15, 0.40);
        const Lz = viewSpec.zonedAxisLen;
        const u0 = viewSpec.zonedU0;
        const zL = er * Lz;
        const mL = Lz - 2 * zL;
        const hasBotD = (viewSpec.dimsH || []).some(d => d.side === "bot");
        const zTier = hasBotD ? 2 : 1;
        out += ctx.drawDimH({ a: u0, b: u0 + zL, v: ctx.minV, side: "bot", tier: zTier, lbl: `END ${fmtMm(zL)} (@${gp.end_gap_mm})` });
        out += ctx.drawDimH({ a: u0 + zL, b: u0 + zL + mL, v: ctx.minV, side: "bot", tier: zTier, lbl: `MID ${fmtMm(mL)} (@${gp.mid_gap_mm})` });
        out += ctx.drawDimH({ a: u0 + zL + mL, b: u0 + Lz, v: ctx.minV, side: "bot", tier: zTier, lbl: `END ${fmtMm(zL)} (@${gp.end_gap_mm})` });
      }
    }

    if (!bars.length) {
      out += `<text x="${(ctx.x + ctx.w * 0.45).toFixed(1)}" y="${(ctx.y + ctx.h * 0.55).toFixed(1)}" fill="${theme.muted}" font-size="11" font-family="monospace" text-anchor="middle">NO REINFORCEMENT BARS (0 LAYERS VISIBLE)</text>`;
    }
    return out;
  }

  function renderSectionContent(secData, ctx, theme, cadCfg = null) {
    const cfg = cadCfg || _getLiveCadSettings();
    const isDark = theme.bg === "#0b1220";
    const baseSw = Number(cfg.bar_svg_stroke_px || 1.35);
    const dotMode = String(cfg.bar_dot_mode || "constant").toLowerCase();
    const dotScale = Number(cfg.bar_dot_scale || 1.0);
    const dotPaper = Number(cfg.bar_dot_paper_mm || 0.62);
    const dotFill = String(cfg.bar_dot_fill || "solid").toLowerCase();
    const dotColMode = String(cfg.bar_dot_color_mode || "by_role").toLowerCase();
    const bubScale = Number(cfg.callout_bubble_scale || 0.88);
    const txtScale = Number(cfg.callout_text_scale || 0.95);
    const bubShape = String(cfg.callout_bubble_shape || "circle").toLowerCase();
    const calloutCol = cfg.plot_theme === "monochrome_ctb" ? (isDark ? "#e2e8f0" : "#111827") : (cfg.callout_color || (isDark ? "#e2e8f0" : "#1E293B"));

    let out = "";
    // 1. In-plane bent bars — Constant crisp stroke width (K-94!)
    (secData.lines || []).forEach(ln => {
      if (!ln.pts || ln.pts.length < 2) return;
      const col = _svgRoleColor(ln.role, ln.color, cfg, isDark);
      const pStr = ln.pts.map(([u, v]) => `${ctx.tx(u).toFixed(1)},${ctx.ty(v).toFixed(1)}`).join(" ");
      out += `<polyline points="${pStr}" fill="none" stroke="${esc(col)}" stroke-width="${baseSw.toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`;
    });

    // 2. Crossing cut-bar dots (Concentric Magenta Duct Circles for PT Tendons; Constant/Proportional Dots for HYSD!)
    (secData.dots || []).forEach(d => {
      if (String(d.role || "").toLowerCase() === "pt_tendon") {
        const rPt = clamp(3.4 * dotScale, 2.8, 6.2);
        const cxP = ctx.tx(d.u).toFixed(1), cyP = ctx.ty(d.v).toFixed(1);
        out += `<circle cx="${cxP}" cy="${cyP}" r="${rPt.toFixed(1)}" fill="${theme.panelBg}" stroke="#d946ef" stroke-width="1.4"/>`;
        out += `<circle cx="${cxP}" cy="${cyP}" r="${(rPt * 0.48).toFixed(1)}" fill="#d946ef"/>`;
        return;
      }
      const rPx = dotMode === "proportional"
        ? clamp(0.5 * d.dia * ctx.sc * dotScale, 1.8, 5.8)
        : clamp(dotPaper * 4.4 * dotScale, 1.7, 5.8);
      const dCol = dotColMode === "by_role"
        ? _svgRoleColor(d.role, d.color, cfg, isDark)
        : (cfg.plot_theme === "monochrome_ctb" ? (isDark ? "#e2e8f0" : "#111827") : (cfg.bar_color_dot || "#C81E1E"));
      const fillAttr = dotFill === "hollow" ? theme.panelBg : esc(dCol);
      const strokeAttr = dotFill === "hollow" ? esc(dCol) : theme.panelBg;
      const swDot = dotFill === "hollow" ? "1.2" : "0.5";
      out += `<circle cx="${ctx.tx(d.u).toFixed(1)}" cy="${ctx.ty(d.v).toFixed(1)}" r="${rPx.toFixed(1)}" fill="${fillAttr}" stroke="${strokeAttr}" stroke-width="${swDot}"/>`;
    });

    // 3. Sorted non-overlapping right-side bar-mark callout leaders with SLEEK NARROW ARROWHEADS (K-94!)
    const marks = Object.values(secData.byMark || {}).sort((a, b) => b.avgV - a.avgV);
    const shelfX = ctx.x + ctx.w - ctx.padR + 28;
    const maxSlots = Math.max(1, Math.floor((ctx.h - 52) / 22));
    const bubR = 8.4 * bubScale;
    marks.slice(0, maxSlots).forEach((m, idx) => {
      const ax = ctx.tx(m.anchor[0]), ay = ctx.ty(m.anchor[1]);
      const sy = ctx.y + 42 + idx * 22;
      const elbX = Math.max(ax + 12, shelfX - 18);
      const diaTxt = m.pt_spec_label ? String(m.pt_spec_label) : (m.alt_dia_mm > 0 ? `T${m.dia_mm}+T${m.alt_dia_mm}` : `T${m.dia_mm}`);
      const info = m.dotCount > 0 ? `${diaTxt} (${m.dotCount} cut)` : `${diaTxt} ${m.gap_label}`;
      out += `<polyline points="${ax.toFixed(1)},${ay.toFixed(1)} ${elbX.toFixed(1)},${sy.toFixed(1)} ${shelfX.toFixed(1)},${sy.toFixed(1)}" fill="none" stroke="${esc(calloutCol)}" stroke-width="0.9" stroke-opacity="0.92"/>`;
      out += _svgCalloutTipMarkup(ax, ay, elbX, sy, calloutCol, cfg);
      if (bubShape === "hexagon") {
        const cxB = shelfX + bubR + 1;
        const hPts = Array.from({ length: 6 }, (_, k) => `${(cxB + bubR * 1.08 * Math.cos((k * Math.PI) / 3)).toFixed(1)},${(sy + bubR * 1.08 * Math.sin((k * Math.PI) / 3)).toFixed(1)}`).join(" ");
        out += `<polygon points="${hPts}" fill="${theme.panelBg}" stroke="${esc(calloutCol)}" stroke-width="1.2"/>`;
        out += `<text x="${cxB.toFixed(1)}" y="${(sy + 3.0 * txtScale).toFixed(1)}" fill="${theme.ink}" font-size="${(7.8 * txtScale).toFixed(1)}" font-weight="800" font-family="monospace" text-anchor="middle">${esc(m.mark)}</text>`;
        out += `<text x="${(cxB + bubR + 5).toFixed(1)}" y="${(sy + 3.0 * txtScale).toFixed(1)}" fill="${theme.ink}" font-size="${(8.2 * txtScale).toFixed(1)}" font-weight="600" font-family="monospace">${esc(info.slice(0, 18))}</text>`;
      } else if (bubShape === "none") {
        out += `<text x="${(shelfX + 4).toFixed(1)}" y="${(sy + 3.0 * txtScale).toFixed(1)}" fill="${theme.ink}" font-size="${(8.2 * txtScale).toFixed(1)}" font-weight="700" font-family="monospace">[${esc(m.mark)}] ${esc(info.slice(0, 16))}</text>`;
      } else {
        const cxB = shelfX + bubR + 1;
        out += `<circle cx="${cxB.toFixed(1)}" cy="${sy.toFixed(1)}" r="${bubR.toFixed(1)}" fill="${theme.panelBg}" stroke="${esc(calloutCol)}" stroke-width="1.2"/>`;
        out += `<text x="${cxB.toFixed(1)}" y="${(sy + 3.0 * txtScale).toFixed(1)}" fill="${theme.ink}" font-size="${(7.8 * txtScale).toFixed(1)}" font-weight="800" font-family="monospace" text-anchor="middle">${esc(m.mark)}</text>`;
        out += `<text x="${(cxB + bubR + 5).toFixed(1)}" y="${(sy + 3.0 * txtScale).toFixed(1)}" fill="${theme.ink}" font-size="${(8.2 * txtScale).toFixed(1)}" font-weight="600" font-family="monospace">${esc(info.slice(0, 18))}</text>`;
      }
    });

    if (!marks.length) {
      out += `<text x="${(ctx.x + ctx.w * 0.45).toFixed(1)}" y="${(ctx.y + ctx.h * 0.55).toFixed(1)}" fill="${theme.muted}" font-size="11" font-family="monospace" text-anchor="middle">0 BARS AT THIS SECTION</text>`;
    }
    return out;
  }

  function renderMultiViewSvg(model, meta = {}) {
    const cadCfg = _getLiveCadSettings(meta);
    const viewFilter = meta.viewFilter || "all";
    const isDark = meta.theme === "dark";
    const isMono = cadCfg.plot_theme === "monochrome_ctb";
    const dimColCustom = isMono ? (isDark ? "#cbd5e1" : "#111827") : (cadCfg.dim_color || (isDark ? "#facc15" : "#0369a1"));
    const dimTxtCustom = isMono ? (isDark ? "#f8fafc" : "#0f172a") : (cadCfg.dim_text_color || (isDark ? "#fde047" : "#0c4a6e"));
    const theme = isDark
      ? {
          bg: "#0b1220", panelBg: "#0f172a", concFill: "#0f172a", border: "#475569", outerFrame: "#94a3b8",
          titleRule: "#38bdf8", titleTxt: "#f8fafc", clStroke: "#f43f5e",
          concStroke: "#e2e8f0", dashStroke: "#64748b", dim: dimColCustom, dimTxt: dimTxtCustom,
          ink: "#e2e8f0", muted: "#94a3b8", tblHdr: "#1e293b",
        }
      : {
          bg: "#ffffff", panelBg: "#ffffff", concFill: "#ffffff", border: "#94a3b8", outerFrame: "#0f172a",
          titleRule: "#0f2b46", titleTxt: "#0f2b46", clStroke: isMono ? "#334155" : "#dc2626",
          concStroke: "#0f172a", dashStroke: "#64748b", dim: dimColCustom, dimTxt: dimTxtCustom,
          ink: "#0f172a", muted: "#475569", tblHdr: "#f1f5f9",
        };

    const vs = model.viewSpecs;
    const showSecB = model.changeInfo.hasChange || viewFilter === "secB";
    vs.plan._showCutB = showSecB;
    vs.elevation._showCutB = showSecB;

    const W_SVG = 1280;
    const allGrpRows = model.groups_eval || [];
    const bbsRowStep = allGrpRows.length > 10 ? 12.6 : (allGrpRows.length > 8 ? 14.0 : 16.5);
    const dynamicFootH = Math.max(218, Math.ceil(64 + allGrpRows.length * bbsRowStep));
    const H_SVG = viewFilter === "all" ? (808 + dynamicFootH + 24) : 650;
    let body = "";

    // Formal GFC Double-Line Engineering Drawing Sheet Border + Zone Grid References (1..4 / A..C)
    body += `<rect x="6" y="6" width="${W_SVG - 12}" height="${H_SVG - 12}" fill="${theme.bg}" stroke="${theme.outerFrame}" stroke-width="0.9"/>`;
    body += `<rect x="16" y="16" width="${W_SVG - 32}" height="${H_SVG - 32}" fill="none" stroke="${theme.outerFrame}" stroke-width="1.8"/>`;
    for (let zi = 0; zi < 4; zi++) {
      const zx = 16 + ((zi + 0.5) * (W_SVG - 32)) / 4;
      body += `<text x="${zx.toFixed(1)}" y="14" fill="${theme.muted}" font-size="7.8" font-weight="700" font-family="monospace" text-anchor="middle">${zi + 1}</text>`;
      body += `<text x="${zx.toFixed(1)}" y="${H_SVG - 8}" fill="${theme.muted}" font-size="7.8" font-weight="700" font-family="monospace" text-anchor="middle">${zi + 1}</text>`;
      if (zi > 0) {
        const txz = 16 + (zi * (W_SVG - 32)) / 4;
        body += `<line x1="${txz.toFixed(1)}" y1="6" x2="${txz.toFixed(1)}" y2="16" stroke="${theme.outerFrame}" stroke-width="0.7"/>`;
        body += `<line x1="${txz.toFixed(1)}" y1="${H_SVG - 16}" x2="${txz.toFixed(1)}" y2="${H_SVG - 6}" stroke="${theme.outerFrame}" stroke-width="0.7"/>`;
      }
    }
    const rowZones = viewFilter === "all" ? ["A", "B", "C"] : ["A", "B"];
    rowZones.forEach((zl, ri) => {
      const zy = 16 + ((ri + 0.5) * (H_SVG - 32)) / rowZones.length;
      body += `<text x="11" y="${(zy + 3).toFixed(1)}" fill="${theme.muted}" font-size="7.8" font-weight="700" font-family="monospace" text-anchor="middle">${zl}</text>`;
      body += `<text x="${W_SVG - 11}" y="${(zy + 3).toFixed(1)}" fill="${theme.muted}" font-size="7.8" font-weight="700" font-family="monospace" text-anchor="middle">${zl}</text>`;
    });

    if (viewFilter === "all") {
      // 2×2 Multi-View Engineering Sheet: Top = PLAN + ELEVATION; Middle = SECTION A-A + AUTO SECTION B-B; Bottom = BBS Table + Formal Engineering Title Block!
      const innerX = 24, innerW = W_SVG - 48, gap = 10;
      const pw = (innerW - gap) / 2;
      const ph = 382;
      const yRow1 = 24;
      const yRow2 = yRow1 + ph + gap;

      body += renderPanelSvg(vs.plan, { x: innerX, y: yRow1, w: pw, h: ph }, theme, ctx =>
        renderPlanOrElevContent(model.planBars, ctx, theme, vs.plan, cadCfg), false, cadCfg
      );
      body += renderPanelSvg(vs.elevation, { x: innerX + pw + gap, y: yRow1, w: pw, h: ph }, theme, ctx =>
        renderPlanOrElevContent(model.elevBars, ctx, theme, vs.elevation, cadCfg), false, cadCfg
      );
      body += renderPanelSvg(vs.secA, { x: innerX, y: yRow2, w: showSecB ? pw : innerW, h: ph }, theme, ctx =>
        renderSectionContent(model.secAData, ctx, theme, cadCfg), true, cadCfg
      );
      if (showSecB) {
        body += renderPanelSvg(vs.secB, { x: innerX + pw + gap, y: yRow2, w: pw, h: ph }, theme, ctx =>
          renderSectionContent(model.secBData, ctx, theme, cadCfg), true, cadCfg
        );
      }

      // Bottom Engineering Strip: Left = Compact IS:2502 Bar Schedule + General Notes | Right = Formal GFC Title Block
      const yFoot = yRow2 + ph + gap;
      const footH = H_SVG - 24 - yFoot;
      const tbW = 460;
      const bbsW = innerW - tbW - gap;

      // 1. Compact IS:2502 Bar Bending Schedule Table (Live 3D-Synced!)
      body += `<rect x="${innerX}" y="${yFoot}" width="${bbsW}" height="${footH}" fill="${theme.panelBg}" stroke="${theme.outerFrame}" stroke-width="1.1"/>`;
      body += `<rect x="${innerX}" y="${yFoot}" width="${bbsW}" height="20" fill="${theme.tblHdr}" stroke="${theme.border}" stroke-width="0.8"/>`;
      body += `<text x="${innerX + 8}" y="${yFoot + 13.5}" fill="${theme.titleTxt}" font-size="9.5" font-weight="800" font-family="monospace">BAR BENDING SCHEDULE (IS:2502 — LIVE 3D SYNCED)</text>`;
      const chgReason = String(model.changeInfo.reasons[0] || "").replace(/\s+\+\s+[^+]*$/, "");
      body += `<text x="${innerX + bbsW - 8}" y="${yFoot + 13.5}" fill="${model.changeInfo.hasChange ? "#c2410c" : "#059669"}" font-size="8.5" font-weight="700" font-family="monospace" text-anchor="end">${esc(model.changeInfo.hasChange ? "SEC B-B: " + chgReason.slice(0, 56) : "UNIFORM ARRANGEMENT")}</text>`;

      const cols = [
        { k: "MK", x: 8 }, { k: "DESCRIPTION", x: 52 }, { k: "DIA", x: 356 },
        { k: "NOS", x: 422 }, { k: "GAP / SPACING", x: 472 }, { k: "CUT(m)", x: 616 }, { k: "WT(kg)", x: 696 },
      ];
      const yTh = yFoot + 33;
      body += `<line x1="${innerX}" y1="${yTh + 4}" x2="${innerX + bbsW}" y2="${yTh + 4}" stroke="${theme.border}" stroke-width="0.8"/>`;
      cols.forEach(c => {
        body += `<text x="${innerX + c.x}" y="${yTh}" fill="${theme.muted}" font-size="8.2" font-weight="800" font-family="monospace">${c.k}</text>`;
      });

      const grpRows = allGrpRows;
      const rowStep = bbsRowStep;
      const rowFs = grpRows.length > 8 ? 7.6 : 8.4;
      grpRows.forEach((g, idx) => {
        const ry = yTh + 14.5 + idx * rowStep;
        const dTxt = g.pt_spec_label ? String(g.pt_spec_label) : (Number(g.alt_dia_mm || 0) > 0 ? `T${g.dia_mm}+T${g.alt_dia_mm}` : `T${g.dia_mm}`);
        body += `<text x="${innerX + 8}" y="${ry.toFixed(1)}" fill="${esc(g.color || theme.ink)}" font-size="${(rowFs + 0.2).toFixed(1)}" font-weight="800" font-family="monospace">${esc(g.mark)}</text>`;
        body += `<text x="${innerX + 52}" y="${ry.toFixed(1)}" fill="${theme.ink}" font-size="${rowFs.toFixed(1)}" font-family="monospace">${esc(String(g.desc || "").slice(0, 44))}</text>`;
        body += `<text x="${innerX + 356}" y="${ry.toFixed(1)}" fill="${theme.ink}" font-size="${rowFs.toFixed(1)}" font-weight="700" font-family="monospace">${esc(dTxt)}</text>`;
        body += `<text x="${innerX + 422}" y="${ry.toFixed(1)}" fill="${theme.ink}" font-size="${rowFs.toFixed(1)}" font-family="monospace">${Number(g.sprayed_count || 0)}</text>`;
        body += `<text x="${innerX + 472}" y="${ry.toFixed(1)}" fill="${theme.ink}" font-size="${rowFs.toFixed(1)}" font-family="monospace">${esc(String(g.gap_label || "").slice(0, 20))}</text>`;
        body += `<text x="${innerX + 616}" y="${ry.toFixed(1)}" fill="${theme.ink}" font-size="${rowFs.toFixed(1)}" font-family="monospace">${Number(g.cut_length_m || 0).toFixed(2)}</text>`;
        body += `<text x="${innerX + 696}" y="${ry.toFixed(1)}" fill="${theme.ink}" font-size="${rowFs.toFixed(1)}" font-weight="700" font-family="monospace">${Number(g.total_wt_kg || 0).toFixed(1)}</text>`;
        body += `<line x1="${innerX}" y1="${(ry + 3.2).toFixed(1)}" x2="${innerX + bbsW}" y2="${(ry + 3.2).toFixed(1)}" stroke="${theme.border}" stroke-width="0.35" stroke-opacity="0.55"/>`;
      });
      body += `<line x1="${innerX}" y1="${yFoot + footH - 20}" x2="${innerX + bbsW}" y2="${yFoot + footH - 20}" stroke="${theme.outerFrame}" stroke-width="0.9"/>`;
      const hasPtSvg = Number(model.pt_strand_kg || 0) > 0.05;
      const totStrSvg = hasPtSvg
        ? `HYSD: ${Number(model.hysd_steel_kg || 0).toFixed(1)} | PT HTS: ${Number(model.pt_strand_kg || 0).toFixed(1)} | TOT: ${Number(model.total_steel_kg || 0).toFixed(1)} kg`
        : `TOTAL: ${Number(model.total_steel_kg || 0).toFixed(1)} kg`;
      body += `<text x="${innerX + 8}" y="${yFoot + footH - 7}" fill="${theme.muted}" font-size="7.8" font-family="monospace">${hasPtSvg ? "NOTES: PT CABLES IS:14268 LRPC (15.2mm, 1860 MPa) · HYSD Fe500D · SP:34" : "NOTES: NO CONCRETE HATCHING (SP:34) · 135° SEISMIC HOOKS >= MAX(10d, 75mm) · CUT LENGTHS ROUNDED UP TO 25mm"}</text>`;
      body += `<text x="${innerX + bbsW - 8}" y="${yFoot + footH - 7}" fill="${theme.titleTxt}" font-size="8.4" font-weight="800" font-family="monospace" text-anchor="end">${esc(totStrSvg)}</text>`;

      // 2. Formal Engineering GFC Title Block (Right Bottom)
      const tbX = innerX + bbsW + gap;
      body += `<rect x="${tbX}" y="${yFoot}" width="${tbW}" height="${footH}" fill="${theme.panelBg}" stroke="${theme.outerFrame}" stroke-width="1.3"/>`;
      body += `<rect x="${tbX}" y="${yFoot}" width="${tbW}" height="28" fill="${theme.tblHdr}" stroke="${theme.outerFrame}" stroke-width="0.9"/>`;
      body += `<text x="${tbX + tbW / 2}" y="${yFoot + 17.5}" fill="${theme.titleTxt}" font-size="11.5" font-weight="800" letter-spacing="0.6" font-family="system-ui,Segoe UI,sans-serif" text-anchor="middle">DESIGN LINE SMART BRIDGE — GFC REINFORCEMENT DRAWING</text>`;

      body += `<text x="${tbX + 10}" y="${yFoot + 46}" fill="${theme.ink}" font-size="10.8" font-weight="800" font-family="system-ui,Segoe UI,sans-serif">${esc(vs.title.slice(0, 56))}</text>`;
      body += `<text x="${tbX + 10}" y="${yFoot + 62}" fill="${theme.muted}" font-size="8.8" font-family="monospace">TEMPLATE: ${esc((meta.templateName || model.component).slice(0, 48))}</text>`;
      body += `<line x1="${tbX}" y1="${yFoot + 70}" x2="${tbX + tbW}" y2="${yFoot + 70}" stroke="${theme.border}" stroke-width="0.9"/>`;

      // Structured Engineering Metadata Grid inside Title Block
      const cMid = tbX + tbW * 0.52;
      body += `<line x1="${cMid}" y1="${yFoot + 70}" x2="${cMid}" y2="${yFoot + footH - 36}" stroke="${theme.border}" stroke-width="0.8"/>`;
      body += `<text x="${tbX + 10}" y="${yFoot + 86}" fill="${theme.muted}" font-size="8.2" font-family="monospace">CONCRETE / STEEL:</text>`;
      body += `<text x="${tbX + 10}" y="${yFoot + 100}" fill="${theme.ink}" font-size="9.5" font-weight="800" font-family="monospace">${esc(meta.concreteGrade || "M40")} / ${esc(meta.steelGrade || "Fe500D")} (IS:1786)</text>`;
      body += `<text x="${tbX + 10}" y="${yFoot + 118}" fill="${theme.muted}" font-size="8.2" font-family="monospace">CLEAR COVER / CONCRETE VOL:</text>`;
      body += `<text x="${tbX + 10}" y="${yFoot + 132}" fill="${theme.ink}" font-size="9.5" font-weight="800" font-family="monospace">${fmtMm(model.cover_mm)} mm · ${Number(model.concrete_m3 || 0).toFixed(2)} m³</text>`;

      body += `<text x="${cMid + 10}" y="${yFoot + 86}" fill="${theme.muted}" font-size="8.2" font-family="monospace">DETAILING MODE / CODE:</text>`;
      body += `<text x="${cMid + 10}" y="${yFoot + 100}" fill="${theme.ink}" font-size="9.0" font-weight="800" font-family="monospace">${model.singleBarMode ? "SINGLE BAR + ARRAY PATH" : "FULL BAR ARRAY"}</text>`;
      body += `<text x="${cMid + 10}" y="${yFoot + 118}" fill="${theme.muted}" font-size="8.2" font-family="monospace">STEEL WEIGHT / BAR GROUPS:</text>`;
      body += `<text x="${cMid + 10}" y="${yFoot + 132}" fill="${theme.dimTxt}" font-size="9.5" font-weight="800" font-family="monospace">${Number(model.total_steel_kg || 0).toFixed(1)} kg · GROUPS: ${(model.groups_eval || []).length}</text>`;

      body += `<line x1="${tbX}" y1="${yFoot + footH - 36}" x2="${tbX + tbW}" y2="${yFoot + footH - 36}" stroke="${theme.outerFrame}" stroke-width="1.0"/>`;
      body += `<text x="${tbX + 10}" y="${yFoot + footH - 20}" fill="${theme.titleTxt}" font-size="9.4" font-weight="800" font-family="system-ui,Segoe UI,sans-serif">DESIGN LINE CONSULTANCY SERVICES PVT LTD</text>`;
      body += `<text x="${tbX + 10}" y="${yFoot + footH - 7}" fill="${theme.muted}" font-size="8.2" font-family="monospace">IRC:112-2020 · IRC:5 · IS:2502 · SP:34 · ALL DIMS IN mm</text>`;
      body += `<text x="${tbX + tbW - 10}" y="${yFoot + footH - 20}" fill="${theme.ink}" font-size="8.8" font-weight="800" font-family="monospace" text-anchor="end">DWG: DL-GFC-${esc(String(model.component || "BR").toUpperCase().slice(0, 8))}-01</text>`;
      body += `<text x="${tbX + tbW - 10}" y="${yFoot + footH - 7}" fill="${theme.muted}" font-size="8.2" font-family="monospace" text-anchor="end">REV: R0 · GOOD FOR CONSTRUCTION</text>`;
    } else {
      // Single Zoomed Full-Width View (`plan` | `elevation` | `secA` | `secB` | `detailCB`)
      const boxFull = { x: 24, y: 24, w: W_SVG - 48, h: H_SVG - 48 };
      if (viewFilter === "plan") {
        body += renderPanelSvg(vs.plan, boxFull, theme, ctx => renderPlanOrElevContent(model.planBars, ctx, theme, vs.plan, cadCfg), false, cadCfg);
      } else if (viewFilter === "elevation") {
        body += renderPanelSvg(vs.elevation, boxFull, theme, ctx => renderPlanOrElevContent(model.elevBars, ctx, theme, vs.elevation, cadCfg), false, cadCfg);
      } else if (viewFilter === "secB") {
        body += renderPanelSvg(vs.secB, boxFull, theme, ctx => renderSectionContent(model.secBData, ctx, theme, cadCfg), true, cadCfg);
      } else if (viewFilter === "detailCB" && vs.detailCB && model.detailCBData) {
        body += renderPanelSvg(vs.detailCB, boxFull, theme, ctx => renderSectionContent(model.detailCBData, ctx, theme, cadCfg), true, cadCfg);
      } else {
        body += renderPanelSvg(vs.secA, boxFull, theme, ctx => renderSectionContent(model.secAData, ctx, theme, cadCfg), true, cadCfg);
      }
    }

    const dArrSz = (5.2 * Number(cadCfg.dim_arrow_scale || 0.85)).toFixed(1);
    const dArrH = (String(cadCfg.dim_arrow_style || "narrow_arrow") === "narrow_arrow" ? 3.2 : 4.8) * Number(cadCfg.dim_arrow_scale || 0.85);
    const hatchDef = cadCfg.show_concrete_hatch
      ? `<pattern id="rs2ConcHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="${theme.border}" stroke-width="0.6" stroke-opacity="0.45"/></pattern>`
      : "";
    return `<svg viewBox="0 0 ${W_SVG} ${H_SVG}" style="width:100%;height:auto;display:block;background:${theme.bg};border-radius:6px" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <marker id="rs2Arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="${dArrSz}" markerHeight="${dArrH.toFixed(1)}" orient="auto-start-reverse">
          <path d="M 0 2.6 L 10 5 L 0 7.4 z" fill="${theme.dim}"/>
        </marker>
        <marker id="rs2Dot" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="${dArrSz}" markerHeight="${dArrSz}" orient="auto">
          <circle cx="5" cy="5" r="2.6" fill="${theme.dim}"/>
        </marker>
        <marker id="rs2ArrC" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="3.4" orient="auto-start-reverse">
          <path d="M 0 2.5 L 10 5 L 0 7.5 z" fill="${theme.muted}"/>
        </marker>
        ${hatchDef}
      </defs>
      ${body}
    </svg>`;
  }

  const api = {
    getComponentViewSpecs,
    sliceGroupsAtPlane,
    projectAllGroupsFor2DCanvas,
    detectArrangementChanges,
    buildMultiViewModel,
    renderMultiViewSvg,
  };
  if (typeof window !== "undefined") {
    window.DL_REBAR_2D_GFC = api;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})();
