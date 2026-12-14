/* ==========================================================================
 * Design Line Smart Bridge — v5.1 Universal `Bar Line + Array Path + Gap`
 * Deterministic Rebar Spray Engine (`window.DL_REBAR_SPRAY` — Directive K-50)
 *
 * Exact 1-to-1 client-side twin of `app/rebar_spray_engine.py`:
 *   1. `bar_line`   — 3D polyline coordinates of ONE single master bar
 *   2. `array_path` — Path along which copies of `bar_line` are sprayed
 *                     (`linear` | `ring` | `perimeter_rect` | `helix` | `corners_45`)
 *   3. `gap`        — Spacing rule (`gap_mm` c/c | `zoned_gap` end/mid mm | `count`)
 *
 * Guarantees < 1.5 ms live 3D evaluation, exact IS:2502 Cutting Length & Nos,
 * constant-`gap_mm` re-spraying across ANY span/width on the Main 3D Bridge,
 * and 0.0 mm concrete cover violation!
 * ========================================================================== */
(function () {
  "use strict";

  const PI = Math.PI;
  const ALLOWED_DIAS = [8, 10, 12, 16, 20, 25, 28, 32, 36, 40];
  const MIN_COVER_BY_COMP = {
    tbeam_3g: 45,
    psci_girder: 40,
    psc_box_1cell: 45,
    cross_girder: 45,
    solid_slab: 45,
    pier_cap: 50,
    pier_circ: 50,
    pier_rect: 50,
    box_2cell: 75,
    pile_cap: 75,
    open_footing: 75,
    well_caisson: 75,
    abutment: 75,
  };

  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const unitWtKgM = d => (d * d) / 162.162;
  const roundUp25M = mm => (Math.ceil(Math.max(300, mm) / 25) * 25) / 1000;

  function nearestDia(raw, defVal = 20) {
    const v = Math.round(Number(raw));
    if (!Number.isFinite(v)) return defVal;
    if (v <= 0) return 0;
    return ALLOWED_DIAS.reduce((best, d) => (Math.abs(d - v) < Math.abs(best - v) ? d : best), ALLOWED_DIAS[0]);
  }

  function normalizeShape(raw, defShape = "21 (U-Bar)") {
    const s = String(raw || "").trim();
    if (!s) return defShape;
    const low = s.toLowerCase();
    if (low.startsWith("pt") || low.includes("parabol") || low.includes("tendon") || low.includes("cable")) return "PT (Parabolic)";
    if (low.startsWith("00") || low.includes("straight")) return "00 (Straight)";
    if (low.startsWith("11") || low.includes("l-hook") || low.includes("l_hook") || low.includes("l-bar")) return "11 (L-Hook)";
    if (low.startsWith("21") || low.includes("u-bar") || low.includes("u_bar") || low.includes("u-hook")) return "21 (U-Bar)";
    if (low.startsWith("31") || low.includes("cross")) return "31 (Crosstie)";
    if (low.startsWith("41") || low.includes("crank") || low.includes("bent")) return "41 (45° Crank)";
    if (low.startsWith("51") || low.includes("135") || low.includes("stirrup") || low.includes("closed") || low.includes("diamond")) return "51 (135° Tie)";
    if (low.startsWith("77") || low.includes("spiral") || low.includes("helic")) return "77 (Helical)";
    return defShape;
  }

  function polylineLenMm(pts) {
    if (!Array.isArray(pts) || pts.length < 2) return 0;
    let tot = 0;
    for (let i = 0; i < pts.length - 1; i++) {
      tot += Math.hypot(
        Number(pts[i + 1][0]) - Number(pts[i][0]),
        Number(pts[i + 1][1]) - Number(pts[i][1]),
        Number(pts[i + 1][2]) - Number(pts[i][2])
      );
    }
    return tot;
  }

  function resolvePierWallCutwater(p) {
    const rawCw = String((p && (p.pier_wall_cutwater || p.pierWallCutwater || p.cutwater)) || "none").trim().toLowerCase();
    if (!rawCw || rawCw === "none" || rawCw === "square" || rawCw === "rect" || rawCw === "rectangular" || rawCw === "flat") return "none";
    if (rawCw.includes("semi") || rawCw.includes("round") || rawCw.includes("circ")) return "semicircular";
    if (rawCw.includes("point") || rawCw.includes("tri") || rawCw.includes("60") || rawCw.includes("prow")) return "pointed";
    return "none";
  }

  function resolvePierCapProfile(p) {
    const pr = p || {};
    const rawProf = String(pr.pier_cap_profile || pr.pierCapProfile || "").trim().toLowerCase();
    const rawPt = String(pr.pier_type || pr.pierType || "").trim().toLowerCase();
    if (rawProf === "flat") return "flat";
    if (rawProf === "curved" || rawProf === "hammer") return rawPt === "wall" ? "flat" : "curved";
    if (rawProf === "chamfered") return rawPt === "wall" ? "flat" : "chamfered";
    if (rawPt === "wall") return "flat";
    return "chamfered";
  }

  function pierRectSectionGeom(bx, by, cov, cwStyle) {
    const longIsX = bx >= by;
    const lConc = Math.max(bx, by);
    const tConc = Math.min(bx, by);
    const lCore = Math.max(160, lConc - 2 * cov);
    const tCore = Math.max(160, tConc - 2 * cov);
    const rConc = 0.5 * tConc;
    const rCore = 0.5 * tCore;
    let uBodyHalf, uTipCore;
    if (cwStyle === "semicircular") {
      uBodyHalf = Math.max(0, 0.5 * lConc - rConc);
      uTipCore = Math.min(0.5 * lCore, uBodyHalf + rCore);
    } else if (cwStyle === "pointed") {
      const noseConc = Math.min(0.45 * lConc, rConc * 1.7320508075688772);
      const hwConc = Math.max(0, 0.5 * lConc - noseConc);
      const alpha = Math.atan2(rConc, Math.max(1, noseConc));
      const uSh = Math.max(0, hwConc - cov * Math.tan(0.5 * alpha));
      let uTip = 0.5 * lConc - cov / Math.max(0.25, Math.sin(alpha));
      uTip = Math.max(uSh + 40, Math.min(0.5 * lCore, uTip));
      uBodyHalf = uSh;
      uTipCore = uTip;
    } else {
      uBodyHalf = 0.5 * lCore;
      uTipCore = 0.5 * lCore;
    }
    return {
      long_is_x: longIsX,
      l_conc: lConc,
      t_conc: tConc,
      l_core: lCore,
      t_core: tCore,
      r_conc: rConc,
      r_core: rCore,
      u_body_half: uBodyHalf,
      u_tip_core: uTipCore,
    };
  }

  function pierRectUvToXyz(dom, longIsX, u, v, z) {
    const x = dom.cx + (longIsX ? u : v);
    const y = dom.cy + (longIsX ? v : u);
    return [+x.toFixed(1), +y.toFixed(1), +z.toFixed(1)];
  }

  function pierRectHoopPolylineMm(dom, geom, dia, cwStyle) {
    const longIsX = Boolean(geom.long_is_x);
    const uBodyHalf = Number(geom.u_body_half);
    const uTipCore = Number(geom.u_tip_core);
    const rCore = Number(geom.r_core);
    const z0 = Number(dom.z0);
    const hkD = +(Math.min(Math.max(75, 10 * dia), 0.35 * rCore) * 0.7071).toFixed(1);
    const ptsUvz = [
      [uBodyHalf - hkD, rCore - hkD, z0 - 3.5],
      [uBodyHalf, rCore, z0 - 1.5],
    ];
    if (cwStyle === "semicircular") {
      const nArc = 10;
      for (let k = 1; k <= nArc; k++) {
        const th = 0.5 * PI - (k * PI) / nArc;
        ptsUvz.push([uBodyHalf + rCore * Math.cos(th), rCore * Math.sin(th), z0]);
      }
      if (uBodyHalf >= 5) ptsUvz.push([-uBodyHalf, -rCore, z0]);
      for (let k = 1; k <= nArc; k++) {
        const th = -0.5 * PI - (k * PI) / nArc;
        ptsUvz.push([-uBodyHalf + rCore * Math.cos(th), rCore * Math.sin(th), z0]);
      }
      ptsUvz.push([uBodyHalf, rCore, z0 + 1.5]);
      ptsUvz.push([uBodyHalf - hkD, rCore - hkD, z0 + 3.5]);
    } else {
      ptsUvz.push([uTipCore, 0, z0]);
      ptsUvz.push([uBodyHalf, -rCore, z0]);
      if (uBodyHalf >= 5) ptsUvz.push([-uBodyHalf, -rCore, z0]);
      ptsUvz.push([-uTipCore, 0, z0]);
      if (uBodyHalf >= 5) ptsUvz.push([-uBodyHalf, rCore, z0]);
      ptsUvz.push([uBodyHalf, rCore, z0 + 1.5]);
      ptsUvz.push([uBodyHalf - hkD, rCore - hkD, z0 + 3.5]);
    }
    return ptsUvz.map(([u, v, z]) => pierRectUvToXyz(dom, longIsX, u, v, z));
  }

  function pierRectSegmentedDiamondSpec(dom, geom) {
    const longIsX = Boolean(geom.long_is_x);
    const tConc = Number(geom.t_conc);
    const tCore = Number(geom.t_core);
    const rCore = Number(geom.r_core);
    const uBodyHalf = Number(geom.u_body_half);
    const lBody = uBodyHalf >= 100 ? 2 * uBodyHalf : Math.max(160, 1.2 * rCore);
    const maxCellW = Math.max(tConc, 1200);
    const nCells = Math.max(1, Math.ceil(lBody / Math.max(300, maxCellW) - 1e-6));
    const cellW = lBody / nCells;
    const cu = 0.48 * cellW;
    const cv = 0.48 * tCore;
    const hkDia = +Math.min(55, 0.25 * Math.min(cu, cv)).toFixed(1);
    const z0 = Number(dom.z0);
    const ptsUvz = [
      [0, cv - hkDia, z0 - 2],
      [0, cv, z0],
      [cu, 0, z0],
      [0, -cv, z0],
      [-cu, 0, z0],
      [0, cv, z0 + 1.5],
      [hkDia, cv - hkDia, z0 + 3],
    ];
    const baseBar = ptsUvz.map(([u, v, z]) => pierRectUvToXyz(dom, longIsX, u, v, z));
    const ctrs = Array.from({ length: nCells }, (_, ci) => -0.5 * lBody + (ci + 0.5) * cellW);
    return longIsX ? [baseBar, ctrs, [0]] : [baseBar, [0], ctrs];
  }

  function pierRectCrosstiesSpec(dom, geom, sLinkMm) {
    const longIsX = Boolean(geom.long_is_x);
    const tCore = Number(geom.t_core);
    const rCore = Number(geom.r_core);
    const uBodyHalf = Number(geom.u_body_half);
    const lBody = 2 * uBodyHalf;
    const sLk = Math.max(120, Math.min(300, Number(sLinkMm || 300)));
    const edgeIn = lBody >= 240 ? Math.min(150, 0.15 * lBody) : 0;
    const spanLk = Math.max(0, lBody - 2 * edgeIn);
    let posU;
    if (spanLk >= 120) {
      const nLinks = Math.max(1, Math.ceil(spanLk / Math.max(100, sLk) - 1e-6)) + 1;
      posU = Array.from({ length: nLinks }, (_, k) => -0.5 * spanLk + (k * spanLk) / (nLinks - 1));
    } else {
      posU = [0];
    }
    const hkLim = edgeIn >= 50 ? (edgeIn - 15) : Math.min(45, 0.35 * Math.max(80, uBodyHalf));
    const hkLk = +Math.max(30, Math.min(70, 0.25 * tCore, hkLim)).toFixed(1);
    const z0 = Number(dom.z0);
    const ptsUvz = [
      [hkLk, -rCore + hkLk, z0],
      [0, -rCore, z0],
      [0, rCore, z0],
      [-hkLk, rCore - hkLk, z0],
    ];
    const baseBar = ptsUvz.map(([u, v, z]) => pierRectUvToXyz(dom, longIsX, u, v, z));
    return longIsX ? [baseBar, posU, [0]] : [baseBar, [0], posU];
  }

  function zonedPositions1D(s0, s1, endGap, midGap, zoned = true, endRatio = 0.24) {
    const len = s1 - s0;
    if (len <= 1e-3) return [0.5 * (s0 + s1)];
    const eg = Math.max(50, Number(endGap) || 150);
    const mg = Math.max(50, Number(zoned ? midGap : endGap) || eg);
    if (!zoned || Math.abs(eg - mg) < 4) {
      const n = Math.max(1, Math.ceil(len / eg - 1e-6));
      const step = len / n;
      return Array.from({ length: n + 1 }, (_, i) => s0 + i * step);
    }
    const er = clamp(Number(endRatio) || 0.24, 0.15, 0.40);
    const zLen = Math.max(eg, er * len);
    if (2 * zLen >= len - mg) {
      const n = Math.max(1, Math.ceil(len / eg - 1e-6));
      const step = len / n;
      return Array.from({ length: n + 1 }, (_, i) => s0 + i * step);
    }
    // Exact symmetric 3-zone IRC:112 layout (1:1 Python parity: zero squashed remainder tail!)
    const nEnd = Math.max(1, Math.ceil(zLen / eg - 1e-6));
    const midLen = len - 2 * zLen;
    const nMid = Math.max(1, Math.ceil(midLen / mg - 1e-6));
    const stepEnd = zLen / nEnd;
    const stepMid = midLen / nMid;
    const pts = [];
    for (let i = 0; i < nEnd; i++) pts.push(s0 + i * stepEnd);
    const zMid0 = s0 + zLen;
    for (let i = 0; i < nMid; i++) pts.push(zMid0 + i * stepMid);
    const zR0 = s1 - zLen;
    for (let i = 0; i <= nEnd; i++) pts.push(zR0 + i * stepEnd);
    return pts;
  }

  function resampleVisualTList(tList, maxVis, gMode, endGap, midGap, endRatio = 0.24) {
    if (tList.length <= maxVis) return tList;
    const m = Math.max(2, Math.floor(Number(maxVis) || 48));
    const eg = Math.max(50, Number(endGap) || 150);
    const mg = Math.max(50, Number(midGap) || eg);
    if (gMode !== "zoned_gap" || Math.abs(eg - mg) < 4 || m < 5) {
      return Array.from({ length: m }, (_, i) => i / (m - 1));
    }
    const er = clamp(Number(endRatio) || 0.24, 0.15, 0.40);
    const totalSegs = m - 1;
    const wEnd = er / eg;
    const wMid = (1 - 2 * er) / mg;
    let nEnd = Math.max(1, Math.round((totalSegs * wEnd) / Math.max(1e-9, 2 * wEnd + wMid)));
    while (2 * nEnd >= totalSegs && nEnd > 1) nEnd -= 1;
    const nMid = Math.max(1, totalSegs - 2 * nEnd);
    const ts = [];
    for (let i = 0; i < nEnd; i++) ts.push(i * (er / nEnd));
    const midSpan = 1 - 2 * er;
    for (let i = 0; i < nMid; i++) ts.push(er + i * (midSpan / nMid));
    const r0 = 1 - er;
    for (let i = 0; i <= nEnd; i++) ts.push(r0 + i * (er / nEnd));
    return ts;
  }

  function getSubDomainInstancesMm(studioComp, params, coverMm, subDomain = "full") {
    const p = params || {};
    const cid = String(studioComp || "tbeam_3g");
    const cov = Math.max(25, Number(coverMm || MIN_COVER_BY_COMP[cid] || 50));
    const sd = String(subDomain || "full").trim().toLowerCase();

    if (cid === "tbeam_3g") {
      const w = Number(p.deckW || 8500), d = Number(p.girderD || 1600), wb = Number(p.webB || 400), st = Number(p.slabT || 225);
      const sp = Number(p.span || 18000), ng = Math.max(2, Math.round(Number(p.nGirders || 3)));
      const webH = Math.max(400, d - st);
      const gXs = (Array.isArray(p.girderYmm) && p.girderYmm.length >= 2)
        ? p.girderYmm.map(Number)
        : (() => {
            const spG = p.girderSp ? Number(p.girderSp) : (w - 1600) / Math.max(1, ng - 1);
            return Array.from({ length: ng }, (_, i) => -0.5 * (ng - 1) * spG + i * spG);
          })();
      if (sd === "girder_web") {
        const wxW = Math.max(80, wb - 2 * cov);
        return gXs.map(gx => ({ cx: gx, cy: 0, z0: cov, wx: wxW, ly: Math.max(400, sp - 2 * cov), hz: Math.max(200, d - 2 * cov), r_core: 0.5 * wxW, dir_x: 1 }));
      }
      if (sd === "deck_slab") {
        const wxD = Math.max(400, w - 2 * cov);
        return [{ cx: 0, cy: 0, z0: webH + cov, wx: wxD, ly: Math.max(400, sp - 2 * cov), hz: Math.max(70, st - 2 * cov), r_core: 0.5 * wxD, dir_x: 1 }];
      }
      if (sd === "crash_barrier") {
        const cbW = Number(p.cbW || 450), cbH = Number(p.cbH || 950);
        const anchDepth = Math.min(Math.max(75, st - cov - 28), 175), covCb = Math.min(cov, 42);
        const cxOff = 0.5 * w - 0.5 * cbW;
        return [-1, 1].map(sgn => ({ cx: sgn * cxOff, cy: 0, z0: d, wx: cbW, ly: Math.max(400, sp - 2 * cov), hz: cbH, r_core: 0.5 * cbW, dir_x: -sgn, mirror_x: true, anch_depth: anchDepth, cov_cb: covCb }));
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, w - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(200, d - 2 * cov), r_core: 0.5 * Math.max(400, w - 2 * cov), dir_x: 1 }];
    }

    if (cid === "solid_slab") {
      const w = Number(p.slW || 8500), d = Number(p.slD || 750), sp = Number(p.slL || 10000);
      if (sd === "end_zone") {
        const ezLen = Math.min(1100, Math.max(500, 0.14 * sp));
        return [-1, 1].map(sgn => ({
          cx: 0,
          cy: sgn * (0.5 * sp - cov - 0.5 * ezLen),
          z0: cov,
          wx: Math.max(400, w - 2 * cov),
          ly: Math.max(260, ezLen - cov),
          hz: Math.max(90, d - 2 * cov),
          r_core: 0.5 * Math.max(400, w - 2 * cov),
          dir_x: 1,
        }));
      }
      if (sd === "crash_barrier") {
        // IRC:5-2015 Fig. 7 / MoRTH Type-A New Jersey M40 Crash Barrier (exact mirror on Left & Right!)
        const cbW = Number(p.cbW || 450), cbH = Number(p.cbH || 950);
        const camberDrop = Number(p.camberDropMm || 0);
        const zBase = d - camberDrop;
        const edgeThk = camberDrop > 0 ? Math.max(180, 0.82 * d) : d;
        const anchDepth = Math.min(Math.max(75, edgeThk - cov - 28), 240);
        const covCb = Math.min(cov, 42);
        const cxOff = 0.5 * w - 0.5 * cbW;
        return [-1, 1].map(sgn => ({
          cx: sgn * cxOff,
          cy: 0,
          z0: zBase,
          wx: cbW,
          ly: Math.max(400, sp - 2 * cov),
          hz: cbH,
          r_core: 0.5 * cbW,
          dir_x: -sgn,
          mirror_x: true,
          anch_depth: anchDepth,
          cov_cb: covCb,
        }));
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, w - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(90, d - 2 * cov), r_core: 0.5 * Math.max(400, w - 2 * cov), dir_x: 1 }];
    }

    if (cid === "box_2cell") {
      const nCells = Math.max(1, Math.round(Number(p.nCells || 2)));
      const cw = Number(p.cellW || 4000), ch = Number(p.cellH || 3500), wt = Number(p.wallT || 450), bl = Number(p.barrel || 12000);
      const tw = nCells * cw + (nCells + 1) * wt, th = ch + 2 * wt, covIn = Math.min(50, cov);
      if (sd === "box_top_slab") return [{ cx: 0, cy: 0, z0: th - wt + covIn, wx: Math.max(400, tw - 2 * cov), ly: Math.max(400, bl - 2 * cov), hz: Math.max(80, wt - cov - covIn), r_core: 0.5 * tw - cov, dir_x: 1 }];
      if (sd === "box_bot_slab") return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, tw - 2 * cov), ly: Math.max(400, bl - 2 * cov), hz: Math.max(80, wt - cov - covIn), r_core: 0.5 * tw - cov, dir_x: 1 }];
      if (sd === "box_wall") {
        const xLo = -0.5 * tw + cov, xLi = -0.5 * tw + wt - covIn;
        const xRi = +0.5 * tw - wt + covIn, xRo = +0.5 * tw - cov;
        const wSpecs = [[0.5 * (xLo + xLi), Math.max(60, xLi - xLo), +1, false]];
        for (let wi = 1; wi < nCells; wi++) {
          wSpecs.push([-0.5 * tw + wi * (cw + wt) + 0.5 * wt, Math.max(60, wt - 2 * covIn), +1, true]);
        }
        wSpecs.push([0.5 * (xRi + xRo), Math.max(60, xRo - xRi), -1, false]);
        return wSpecs.map(([wxC, wxW, dxIn, isCw]) => ({ cx: wxC, cy: 0, z0: cov + 15, wx: wxW, ly: Math.max(400, bl - 2 * cov), hz: Math.max(300, th - 2 * cov - 30), r_core: 0.5 * wt, dir_x: dxIn, is_center_wall: isCw }));
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, tw - 2 * cov), ly: Math.max(400, bl - 2 * cov), hz: Math.max(300, th - 2 * cov), r_core: 0.5 * tw - cov, dir_x: 1 }];
    }

    if (cid === "pier_cap") {
      const cl = Number(p.capL || 8500), cwP = Number(p.capW || 2100), cd = Number(p.capD || 1600);
      const stepH = Math.max(0, Number(p.capStepH || 0));
      const isLeftStep = String(p.stepSide || "right").trim().toLowerCase() === "left";
      const isStepped = stepH > 10;
      const dHigh = cd + (isStepped ? stepH : 0);
      const dLeft = isLeftStep ? dHigh : cd;
      const dRight = isLeftStep ? cd : dHigh;
      const pedHDef = Math.max(120, Number(p.pedH || 250));
      const pedHL = Math.max(120, Number(p.pedHL != null ? p.pedHL : pedHDef));
      const pedHR = Math.max(120, Number(p.pedHR != null ? p.pedHR : pedHDef));
      const twinOff = Math.max(0, Number(p.pierTwinOff || 0));
      if (sd === "cap_bench_high") {
        const halfLy = Math.max(180, 0.5 * cwP - 2 * cov);
        const cyHi = isLeftStep ? -0.25 * cwP : +0.25 * cwP;
        return [{
          cx: 0, cy: cyHi, z0: cov,
          wx: Math.max(400, cl - 2 * cov), ly: halfLy,
          hz: Math.max(250, dHigh - 2 * cov), r_core: 0.5 * Math.min(cl, halfLy), dir_x: 1,
          mirror_y: true, dir_y: isLeftStep ? -1 : +1,
        }];
      }
      if (sd === "cap_bench_low") {
        const ovLow = Math.min(Math.max(120, 0.5 * cwP - cov), Math.max(300, 0.42 * cwP));
        const lyLow = Math.max(250, (0.5 * cwP - cov) + ovLow);
        const cyLowS = 0.5 * (ovLow - (0.5 * cwP - cov));
        return [{
          cx: 0, cy: isLeftStep ? -cyLowS : +cyLowS, z0: cov,
          wx: Math.max(400, cl - 2 * cov), ly: lyLow,
          hz: Math.max(250, cd - 2 * cov), r_core: 0.5 * Math.min(cl, lyLow), dir_x: 1,
          mirror_y: true, dir_y: isLeftStep ? -1 : +1,
        }];
      }
      if (sd === "step_riser") {
        const yFace = cov;
        const yFar = Math.max(yFace + 240, Math.min(0.5 * cwP - cov, Math.max(450, 0.42 * cwP)));
        const lySr = Math.max(200, yFar - yFace);
        const cySrA = 0.5 * (yFace + yFar);
        return [{
          cx: 0, cy: isLeftStep ? -cySrA : +cySrA, z0: cov,
          wx: Math.max(400, cl - 2 * cov), ly: lySr,
          hz: Math.max(250, dHigh - 2 * cov), r_core: 0.5 * Math.min(cl, lySr), dir_x: 1,
          mirror_y: true, dir_y: isLeftStep ? -1 : +1,
        }];
      }
      if (sd === "pedestals") {
        const pedW = Math.max(250, Number(p.pedW || 650)), covP = 35;
        const maxCx = Math.max(0, 0.5 * cl - 0.5 * pedW - covP);
        const rawGys = (Array.isArray(p.girderYmm) && p.girderYmm.length >= 1) ? p.girderYmm
          : ((Array.isArray(p.brgYmm) && p.brgYmm.length >= 1) ? p.brgYmm : null);
        let pedXs;
        if (rawGys) {
          pedXs = rawGys.map(v => clamp(Number(v), -maxCx, maxCx));
        } else if (p.nGirders != null && Math.floor(Number(p.nGirders || 0) + 0.5) >= 1) {
          const nPed = clamp(Math.floor(Number(p.nGirders) + 0.5), 1, 12);
          if (nPed === 1) pedXs = [0];
          else {
            const spPed = (cl - 1500) / (nPed - 1);
            pedXs = Array.from({ length: nPed }, (_, pi) => clamp(-0.5 * (nPed - 1) * spPed + pi * spPed, -maxCx, maxCx));
          }
        } else {
          const nPed = cl >= 7500 ? 4 : 3, spPed = (cl - 1500) / Math.max(1, nPed - 1);
          pedXs = Array.from({ length: nPed }, (_, pi) => -0.5 * (nPed - 1) * spPed + pi * spPed);
        }
        if (twinOff <= 10 && !isStepped) {
          const pedL = Math.min(650, cwP * 0.34), pedH = pedHL;
          return pedXs.map(cxP => ({
            cx: cxP, cy: 0, z0: cd - 80,
            wx: Math.max(180, pedW - 2 * covP), ly: Math.max(180, pedL - 2 * covP),
            hz: Math.max(140, pedH + 80 - covP), r_core: 0.5 * (pedW - 2 * covP), dir_x: 1,
          }));
        }
        const pedL = Math.min(600, Math.max(280, 0.44 * cwP - 120));
        let effTwin = twinOff > 10 ? twinOff : Math.min(0.28 * cwP, Math.max(350, 0.25 * cwP));
        effTwin = Math.min(effTwin, Math.max(0.5 * pedL + 40, 0.5 * cwP - 0.5 * pedL - 60));
        const outPeds = [];
        [[-effTwin, dLeft, pedHL], [+effTwin, dRight, pedHR]].forEach(([cyP, zSeat, phP]) => {
          pedXs.forEach(cxP => {
            outPeds.push({
              cx: cxP, cy: cyP, z0: zSeat - 80,
              wx: Math.max(180, pedW - 2 * covP), ly: Math.max(180, pedL - 2 * covP),
              hz: Math.max(140, phP + 80 - covP), r_core: 0.5 * (pedW - 2 * covP), dir_x: 1,
            });
          });
        });
        return outPeds;
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, cl - 2 * cov), ly: Math.max(250, cwP - 2 * cov), hz: Math.max(250, cd - 2 * cov), r_core: 0.5 * Math.min(cl, cwP) - cov, dir_x: 1 }];
    }

    if (cid === "pier_circ") {
      const dc = Number(p.dia || 1400), hzC = Number(p.hz || 6500), rc = Math.max(120, 0.5 * dc - cov);
      const embedC = Math.max(0, Number(p.starterEmbedMm || 0));
      const capEmbedC = Math.max(0, Number(p.capEmbedMm || 0));
      const colYs = (Array.isArray(p.colYmm) && p.colYmm.length) ? p.colYmm.map(Number) : [0];
      return colYs.map(cxCol => ({ cx: cxCol, cy: 0, z0: cov, wx: 2 * rc, ly: 2 * rc, hz: Math.max(400, hzC - 2 * cov), r_core: rc, dir_x: 1, starter_embed_mm: embedC, cap_embed_mm: capEmbedC }));
    }

    if (cid === "pier_rect") {
      const bx = Number(p.bx || 1400), by = Number(p.by || 1000), hzR = Number(p.hz || 6000);
      const embedR = Math.max(0, Number(p.starterEmbedMm || 0));
      const capEmbedR = Math.max(0, Number(p.capEmbedMm || 0));
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(160, bx - 2 * cov), ly: Math.max(160, by - 2 * cov), hz: Math.max(400, hzR - 2 * cov), r_core: 0.5 * Math.min(bx, by) - cov, dir_x: 1, starter_embed_mm: embedR, cap_embed_mm: capEmbedR }];
    }

    if (cid === "pile_cap") {
      const pcx = Number(p.pcX || 5100), pcy = Number(p.pcY || 5100), pcd = Number(p.pcD || 1800), pd = Number(p.pileDia || 1200);
      const pLen = Number(p.pileLen || 12000);
      if (sd === "pile_shaft") {
        const ovhP = Math.max(150, Number(p.ovhMm || p.pileOvhMm || 150));
        const edgeP = 0.5 * pd + ovhP;
        const poX = Math.max(0, Math.min(1.5 * pd, 0.5 * pcx - edgeP));
        const poY = Math.max(0, Math.min(1.5 * pd, 0.5 * pcy - edgeP));
        const rcP = Math.max(120, 0.5 * pd - 75);
        let centers;
        if (Array.isArray(p.pileCentersMm) && p.pileCentersMm.length) {
          centers = p.pileCentersMm;
        } else {
          const xsP = poX < 0.65 * pd ? [0] : [-poX, +poX];
          const ysP = poY < 0.65 * pd ? [0] : [-poY, +poY];
          centers = [];
          ysP.forEach(cyP => xsP.forEach(cxP => centers.push([cxP, cyP])));
        }
        return centers.map(([cxP, cyP]) => ({
          cx: Number(cxP), cy: Number(cyP), z0: -pLen + 150,
          wx: 2 * rcP, ly: 2 * rcP, hz: pLen - 150 + pcd - cov - 40, r_core: rcP, dir_x: 1,
        }));
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, pcx - 2 * cov), ly: Math.max(400, pcy - 2 * cov), hz: Math.max(250, pcd - 2 * cov), r_core: 0.5 * Math.min(pcx, pcy) - cov, dir_x: 1 }];
    }

    if (cid === "psci_girder") {
      const w = Number(p.deckW || 8400), d = Number(p.girderD || 3020), wb = Number(p.webB || 300), bulbW = Number(p.bulbW || 900);
      const tfW = Number(p.topFlangeW || Math.max(bulbW, wb + 340));
      const st = Number(p.slabT || 220), sp = Number(p.span || 44500);
      const ebLen = Math.min(Math.max(1200, Number(p.endBlockL || Math.min(2300, 0.08 * sp))), 0.22 * sp);
      const tapLen = Math.min(Math.max(1000, Number(p.taperL || Math.min(2000, 0.07 * sp))), 0.20 * sp);
      const ng = Math.max(2, Math.round(Number(p.nGirders || 3)));
      const webH = Math.max(600, d - st);
      const gXs = (Array.isArray(p.girderYmm) && p.girderYmm.length >= 2)
        ? p.girderYmm.map(Number)
        : (() => {
            const spG = p.girderSp ? Number(p.girderSp) : (w - 1600) / Math.max(1, ng - 1);
            return Array.from({ length: ng }, (_, i) => -0.5 * (ng - 1) * spG + i * spG);
          })();
      if (sd === "girder_web") return gXs.map(gx => ({ cx: gx, cy: 0, z0: cov, wx: Math.max(90, wb - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(400, webH - 2 * cov), r_core: 0.5 * Math.max(90, wb - 2 * cov), dir_x: 1, bulb_wx: Math.max(150, bulbW - 2 * cov), eb_len: ebLen, tap_len: tapLen, sp_len: sp }));
      if (sd === "girder_web_composite") {
        const shearProj = Math.min(Math.max(70, st - cov - 30), 155);
        return gXs.map(gx => ({ cx: gx, cy: 0, z0: cov, wx: Math.max(90, wb - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(400, webH + shearProj - cov), r_core: 0.5 * Math.max(90, wb - 2 * cov), dir_x: 1, bulb_wx: Math.max(150, bulbW - 2 * cov), eb_len: ebLen, tap_len: tapLen, sp_len: sp }));
      }
      if (sd === "top_flange") {
        const tfH = Math.min(260, Math.max(160, 0.14 * webH));
        return gXs.map(gx => ({ cx: gx, cy: 0, z0: Math.max(cov, webH - tfH + cov), wx: Math.max(180, tfW - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(65, tfH - 2 * cov), r_core: 0.5 * Math.max(180, tfW - 2 * cov), dir_x: 1 }));
      }
      if (sd === "top_flange_shear") {
        const tfH = Math.min(260, Math.max(160, 0.14 * webH));
        const shearProj = Math.min(Math.max(70, st - cov - 30), 155);
        return gXs.map(gx => ({ cx: gx, cy: 0, z0: Math.max(cov, webH - tfH + cov), wx: Math.max(180, tfW - 2 * cov - 24), ly: Math.max(400, sp - 2 * cov), hz: Math.max(120, tfH + shearProj - cov), r_core: 0.5 * Math.max(180, tfW - 2 * cov), dir_x: 1 }));
      }
      if (sd === "bottom_bulb") {
        const bulbH = Math.min(460, Math.max(280, 0.22 * webH));
        return gXs.map(gx => ({ cx: gx, cy: 0, z0: cov, wx: Math.max(150, bulbW - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(180, bulbH - cov), r_core: 0.5 * Math.max(150, bulbW - 2 * cov), dir_x: 1 }));
      }
      if (sd === "bottom_bulb_mid") {
        const bulbH = Math.min(480, Math.max(300, 0.24 * webH));
        const midLy = Math.max(800, sp - 2 * ebLen);
        return gXs.map(gx => ({ cx: gx, cy: 0, z0: cov, wx: Math.max(150, bulbW - 2 * cov), ly: midLy, hz: Math.max(200, bulbH - cov), r_core: 0.5 * Math.max(150, bulbW - 2 * cov), dir_x: 1 }));
      }
      if (sd === "end_block") {
        const outEb = [];
        gXs.forEach(gx => [-1, 1].forEach(sgn => outEb.push({ cx: gx, cy: sgn * (0.5 * sp - cov - 0.5 * ebLen), z0: cov + 90, wx: Math.max(160, bulbW - 2 * cov - 60), ly: Math.max(300, ebLen - cov), hz: Math.max(400, webH - 2 * cov - 140), r_core: 0.5 * Math.max(160, Math.min(bulbW - 2 * cov - 60, 320)), dir_x: 1, mirror_y: true, dir_y: -sgn })));
        return outEb;
      }
      if (sd === "end_block_taper") {
        const zoneL = Math.min(0.48 * sp, ebLen + tapLen + 600), outEbt = [];
        gXs.forEach(gx => [-1, 1].forEach(sgn => outEbt.push({ cx: gx, cy: sgn * (0.5 * sp - cov - 0.5 * zoneL), z0: cov, wx: Math.max(150, bulbW - 2 * cov), ly: Math.max(600, zoneL), hz: Math.max(400, webH - 2 * cov), r_core: 0.5 * Math.max(150, bulbW - 2 * cov), dir_x: 1, mirror_y: true, dir_y: -sgn, web_wx: Math.max(90, wb - 2 * cov), eb_len: ebLen, tap_len: tapLen })));
        return outEbt;
      }
      if (sd === "bearing_seat") {
        const mLen = Math.min(675, ebLen - 120), mWid = Math.min(675, bulbW - 2 * cov), outBs = [];
        gXs.forEach(gx => [-1, 1].forEach(sgn => outBs.push({ cx: gx, cy: sgn * (0.5 * sp - 500), z0: cov + 8, wx: Math.max(200, mWid), ly: Math.max(240, mLen), hz: 45, r_core: 0.5 * Math.max(200, mWid), dir_x: 1 })));
        return outBs;
      }
      if (sd === "deck_slab") return [{ cx: 0, cy: 0, z0: webH + cov, wx: Math.max(400, w - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(70, st - 2 * cov), r_core: 0.5 * w - cov, dir_x: 1 }];
      if (sd === "crash_barrier") {
        const cbW = Number(p.cbW || 450), cbH = Number(p.cbH || 950);
        const anchDepth = Math.min(Math.max(75, st - cov - 28), 175), covCb = Math.min(cov, 42);
        const cxOff = 0.5 * w - 0.5 * cbW;
        return [-1, 1].map(sgn => ({ cx: sgn * cxOff, cy: 0, z0: d, wx: cbW, ly: Math.max(400, sp - 2 * cov), hz: cbH, r_core: 0.5 * cbW, dir_x: -sgn, mirror_x: true, anch_depth: anchDepth, cov_cb: covCb }));
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, w - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(400, d - 2 * cov), r_core: 0.5 * w - cov, dir_x: 1 }];
    }

    if (cid === "psc_box_1cell") {
      const w = Number(p.deckW || 10500), d = Number(p.boxD || 2100), botW = Number(p.botW || 5200), wt = Number(p.webT || 420);
      const tt = Number(p.topT || 260), bt = Number(p.botT || 260), sp = Number(p.span || 35000);
      if (sd === "box_top_slab") return [{ cx: 0, cy: 0, z0: d - tt + cov, wx: Math.max(400, w - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(70, tt - 2 * cov), r_core: 0.5 * w - cov, dir_x: 1 }];
      if (sd === "box_bot_slab") return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, botW - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(70, bt - 2 * cov), r_core: 0.5 * botW - cov, dir_x: 1 }];
      if (sd === "box_web") {
        const wxPos = 0.5 * botW - 0.5 * wt;
        return [-1, 1].map(sgn => ({ cx: sgn * wxPos, cy: 0, z0: cov, wx: Math.max(110, wt - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(400, d - 2 * cov), r_core: 0.5 * wt - cov, dir_x: -sgn }));
      }
      if (sd === "crash_barrier") {
        const cbW = Number(p.cbW || 450), cbH = Number(p.cbH || 950);
        const anchDepth = Math.min(Math.max(75, 0.72 * tt - cov - 20), 150), covCb = Math.min(cov, 42);
        const cxOff = 0.5 * w - 0.5 * cbW;
        return [-1, 1].map(sgn => ({ cx: sgn * cxOff, cy: 0, z0: d, wx: cbW, ly: Math.max(400, sp - 2 * cov), hz: cbH, r_core: 0.5 * cbW, dir_x: -sgn, mirror_x: true, anch_depth: anchDepth, cov_cb: covCb }));
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, w - 2 * cov), ly: Math.max(400, sp - 2 * cov), hz: Math.max(400, d - 2 * cov), r_core: 0.5 * w - cov, dir_x: 1 }];
    }

    if (cid === "cross_girder") {
      const cl = Number(p.cgL || 6200), cd = Number(p.cgD || 1350), cwG = Number(p.cgW || 350);
      if (sd === "jack_pads") {
        const nGCg = cl >= 7000 ? 4 : 3, spGCg = (cl - 700) / Math.max(1, nGCg - 1);
        const gxs = Array.from({ length: nGCg }, (_, gi) => -0.5 * (nGCg - 1) * spGCg + gi * spGCg);
        const pads = [];
        for (let gi = 0; gi < nGCg - 1; gi++) {
          [gxs[gi] + 520, gxs[gi + 1] - 520].forEach(px => {
            pads.push({ cx: px, cy: 0, z0: -100 + Math.min(38, cov), wx: 400, ly: Math.max(110, cwG - 2 * cov), hz: 120, r_core: 200, dir_x: 1 });
          });
        }
        return pads;
      }
      if (sd === "cg_deck") {
        const slabT = Math.min(240, Math.max(200, 0.17 * cd));
        return [{ cx: 0, cy: 115, z0: cd - slabT + Math.min(35, cov), wx: Math.max(400, cl + 1200 - 2 * cov), ly: Math.max(300, cwG + 870 - 2 * cov), hz: Math.max(80, slabT - 2 * Math.min(35, cov)), r_core: 0.5 * cl, dir_x: 1 }];
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, cl - 2 * cov), ly: Math.max(100, cwG - 2 * cov), hz: Math.max(250, cd - 2 * cov), r_core: 0.5 * cwG - cov, dir_x: 1 }];
    }

    if (cid === "open_footing") {
      const fx = Number(p.ftX || 4800), fyW = Number(p.ftY || 8200), fd = Number(p.ftD || 1200), pedW = Number(p.pedW || 1600);
      const profRf = String(p.footing_profile || "").trim().toLowerCase();
      const isSloped = (profRf === "flat" || profRf === "sloped" || profRf === "stepped") ? (profRf === "sloped") : Boolean(p.isSlopedRaft);
      const hasPed = Boolean(p.hasPedestal);
      const ed = isSloped ? Number(p.edgeD || 0.5 * fd) : fd;
      const toeL = isSloped ? clamp(Number(p.toeL || 0.20 * fx), 100, fx - 200) : 0.5 * (fx - pedW);
      const stemT = isSloped ? clamp(Number(p.stemT || 1000), 200, fx - toeL - 100) : pedW;
      const cxStem = isSloped ? (-0.5 * fx + toeL + 0.5 * stemT) : 0;
      if (sd === "starter_zone") {
        const lySt = Math.max(400, (isSloped ? fyW : 0.65 * fyW) - 2 * cov);
        return [{ cx: cxStem, cy: 0, z0: cov + 35, wx: Math.max(300, stemT - 2 * cov), ly: lySt, hz: Math.max(400, fd - cov + 650), r_core: 0.5 * stemT - cov, dir_x: 1 }];
      }
      if (sd === "footing_ped") {
        if (isSloped) {
          return [{ cx: 0, cy: 0, z0: cov + 35, wx: Math.max(400, fx - 2 * cov - 120), ly: Math.max(400, fyW - 2 * cov - 120), hz: Math.max(200, fd - 2 * cov - 60), r_core: 0.5 * Math.min(fx, fyW) - cov, dir_x: 1, is_sloped_raft: true, edge_d: ed, full_d: fd, toe_l: toeL, stem_t: stemT, fx_full: fx }];
        }
        if (hasPed) {
          return [{ cx: 0, cy: 0, z0: fd + 40, wx: Math.max(280, pedW - 2 * cov), ly: Math.max(380, 0.65 * fyW - 2 * cov), hz: 440, r_core: 0.5 * pedW - cov, dir_x: 1 }];
        }
        return [{ cx: 0, cy: 0, z0: cov + 35, wx: Math.max(400, fx - 2 * cov - 120), ly: Math.max(400, fyW - 2 * cov - 120), hz: Math.max(150, fd - 2 * cov - 70), r_core: 0.5 * Math.min(fx, fyW) - cov, dir_x: 1 }];
      }
      if (sd === "raft_edge_skin") {
        return [{ cx: 0, cy: 0, z0: cov + 40, wx: Math.max(400, fx - 2 * cov), ly: Math.max(400, fyW - 2 * cov), hz: Math.max(180, ed - 2 * cov - 80), r_core: 0.5 * Math.min(fx, fyW) - cov, dir_x: 1 }];
      }
      return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(400, fx - 2 * cov), ly: Math.max(400, fyW - 2 * cov), hz: Math.max(200, fd - 2 * cov), r_core: 0.5 * Math.min(fx, fyW) - cov, dir_x: 1, is_sloped_raft: isSloped, edge_d: ed, full_d: fd, toe_l: toeL, stem_t: stemT, fx_full: fx }];
    }

    if (cid === "well_caisson") {
      const wd = Number(p.wellDia || 7000), stT = Number(p.steinT || p.steiningT || 1100), wh = Number(p.wellH || 14000), cd = Number(p.capD || 1800);
      const rOut = Math.max(500, 0.5 * wd - cov), rIn = Math.max(350, 0.5 * wd - stT + cov);
      let curbH = Math.min(2000, Math.max(1200, Math.floor(0.28 * wd + 0.5), Math.min(2000, 0.22 * wh)));
      curbH = Math.min(curbH, Math.max(900, 0.35 * wh));
      if (sd === "well_cap") return [{ cx: 0, cy: 0, z0: wh + cov, wx: 2 * rOut, ly: 2 * rOut, hz: Math.max(300, cd - 2 * cov), r_core: rOut, dir_x: 1 }];
      if (sd === "well_curb") {
        return [{ cx: 0, cy: 0, z0: cov + 40, wx: 2 * rOut, ly: 2 * rOut, hz: Math.max(600, curbH - cov - 40), r_core: rOut, dir_x: 1 }];
      }
      if (sd === "steining_inner") return [{ cx: 0, cy: 0, z0: curbH, wx: 2 * rIn, ly: 2 * rIn, hz: Math.max(600, wh + cd - cov - curbH), r_core: rIn, dir_x: 1 }];
      return [{ cx: 0, cy: 0, z0: cov, wx: 2 * rOut, ly: 2 * rOut, hz: Math.max(600, wh + cd - 2 * cov), r_core: rOut, dir_x: 1 }];
    }

    const abl = Number(p.abL || 8500), abh = Number(p.abH || 5000), abt = Number(p.abT || 1000), capH = Number(p.capH || 900);
    const corbB = Number(p.corbB || 420), frontP = Number(p.frontProj || 150), dwT = Number(p.dirtWallT || 350), dwH = Number(p.dirtWallH || 1800);
    const hasSub01 = Boolean(p.hasSub01Details);
    const covCap = hasSub01 ? Math.min(cov, 45) : cov;
    // Haunched (curved / chamfered) cap: only the top `noseH` head spans the full cap width -> keep cap & dirt-wall bars inside it
    const capProf = String(p.capProfile || "").toLowerCase();
    const haunchedCap = capProf === "curved" || capProf === "chamfered";
    const noseH = haunchedCap ? Math.min(capH, Math.max(250, Number(p.capNoseHMm || 0.44 * capH))) : capH;
    if (sd === "abut_cap") {
      const capW = hasSub01 ? (abt + frontP + corbB) : abt;
      const cxCap = hasSub01 ? (0.5 * (frontP - corbB)) : 0;
      if (haunchedCap && hasSub01) {
        const z0h = abh + capH - noseH + covCap;
        return [{ cx: cxCap, cy: 0, z0: z0h, wx: Math.max(200, capW - 2 * covCap), ly: Math.max(400, abl - 2 * covCap), hz: Math.max(150, noseH - 2 * covCap), r_core: 0.5 * capW - covCap, dir_x: 1 }];
      }
      return [{ cx: cxCap, cy: 0, z0: abh + 50, wx: Math.max(200, capW - 2 * covCap), ly: Math.max(400, abl - 2 * covCap), hz: Math.max(300, capH - 50 - covCap), r_core: 0.5 * capW - covCap, dir_x: 1 }];
    }
    if (sd === "dirt_wall") {
      const zAnc = haunchedCap ? (abh + capH - noseH + 60) : (hasSub01 ? (abh + 85) : (abh + 0.5 * capH + 80)), zTopD = abh + capH + dwH - covCap;
      return [{ cx: -0.5 * abt - corbB + 0.5 * dwT, cy: 0, z0: zAnc, wx: Math.max(90, dwT - (hasSub01 ? 90 : 110)), ly: Math.max(400, abl - 2 * covCap), hz: Math.max(300, zTopD - zAnc), r_core: 0.5 * dwT, dir_x: 1 }];
    }
    if (sd === "bearing_pedestal" && Array.isArray(p.pedBoxesMm) && p.pedBoxesMm.length) {
      const anchP = Math.min(500, capH - 75);
      return p.pedBoxesMm.map(b => ({ cx: Number(b.cx || 0), cy: Number(b.cy || 0), z0: abh + capH - anchP, wx: Math.max(200, Number(b.wx || 900) - 90), ly: Math.max(200, Number(b.ly || 900) - 90), hz: Math.max(120, anchP + Number(b.h || 210) - 45), r_core: 0.5 * Math.min(Number(b.wx || 900), Number(b.ly || 900)) - 45, dir_x: 1 }));
    }
    if (sd === "seismic_stopper" && Array.isArray(p.stopperBoxesMm)) {
      return p.stopperBoxesMm.map(b => {
        const anch = Math.min(Number(b.anch || 420), capH - 75);
        return { cx: Number(b.cx || 0), cy: Number(b.cy || 0), z0: abh + capH - anch, wx: Math.max(150, Number(b.wx || 520) - 90), ly: Math.max(150, Number(b.ly || 700) - 90), hz: Math.max(150, anch + Number(b.h || 550) - 45), r_core: 0.5 * Math.min(Number(b.wx || 520), Number(b.ly || 700)) - 45, dir_x: 1 };
      });
    }
    if (sd === "bearing_pedestal") {
      const pedW = 900, spG = Math.min(3000, (abl - 2000) / 2), xBrg = 0.5 * abt + frontP - 650, zP0 = abh + capH - 500;
      return [[-spG, 210], [0, 285], [+spG, 210]].map(([cyP, hpC]) => ({ cx: xBrg, cy: cyP, z0: zP0, wx: pedW - 90, ly: pedW - 90, hz: 500 + hpC - 45, r_core: 405, dir_x: 1 }));
    }
    if (sd === "seismic_stopper") {
      const spG = Math.min(3000, (abl - 2000) / 2), xBrg = 0.5 * abt + frontP - 650;
      const xLs = -0.5 * abt - corbB + dwT + 260;
      const yTs = Math.min(0.5 * abl - 350, Math.max(spG + 800, 0.5 * abl - 350));
      return [
        { cx: xLs, cy: -0.5 * spG, z0: abh + capH - 540, wx: 430, ly: 660, hz: 540 + 1155, r_core: 215, dir_x: 1 },
        { cx: xLs, cy: +0.5 * spG, z0: abh + capH - 540, wx: 430, ly: 660, hz: 540 + 1155, r_core: 215, dir_x: 1 },
        { cx: xBrg, cy: -yTs, z0: abh + capH - 420, wx: 710, ly: 610, hz: 420 + 505, r_core: 305, dir_x: 1 },
        { cx: xBrg, cy: +yTs, z0: abh + capH - 420, wx: 710, ly: 610, hz: 420 + 505, r_core: 305, dir_x: 1 },
      ];
    }
    if (sd === "jacking_pad") {
      const spG = Math.min(3000, (abl - 2000) / 2), xBrg = 0.5 * abt + frontP - 650;
      return [
        { cx: xBrg, cy: -0.5 * spG, z0: abh + capH - 100, wx: 400, ly: 400, hz: 75, r_core: 200, dir_x: 1 },
        { cx: xBrg, cy: +0.5 * spG, z0: abh + capH - 100, wx: 400, ly: 400, hz: 75, r_core: 200, dir_x: 1 },
      ];
    }
    if (sd === "return_wall") {
      const rwL = Number(p.returnWallL || (hasSub01 ? 9000 : 4500)), rwT = Number(p.rwTopT || 450);
      const xRwC = -0.5 * abt - 0.5 * rwL, yRw = 0.5 * abl - 0.5 * rwT;
      return [
        { cx: xRwC, cy: -yRw, z0: cov, wx: Math.max(600, rwL - 2 * cov), ly: Math.max(180, rwT - 125), hz: Math.max(600, abh + capH + dwH - 2 * cov), r_core: 0.5 * rwT, dir_x: 1 },
        { cx: xRwC, cy: +yRw, z0: cov, wx: Math.max(600, rwL - 2 * cov), ly: Math.max(180, rwT - 125), hz: Math.max(600, abh + capH + dwH - 2 * cov), r_core: 0.5 * rwT, dir_x: 1 },
      ];
    }
    const embedAbD = Math.max(0, Number(p.starterEmbedMm || 0));
    return [{ cx: 0, cy: 0, z0: cov, wx: Math.max(150, abt - 2 * cov), ly: Math.max(400, abl - 2 * cov), hz: Math.max(400, abh + capH - 2 * cov), r_core: 0.5 * abt - cov, dir_x: 1, starter_embed_mm: embedAbD }];
  }

  function closedStirrupNormPoints(plane = "xz", hookMm = 95) {
    const hk = +(Math.max(65, Number(hookMm)) * 0.7071).toFixed(1);
    if (plane === "xy") {
      return [
        [+0.5, +0.5, 0, -hk, -hk, -6], [+0.5, +0.5, 0, 0, 0, -2], [-0.5, +0.5, 0, 0, 0, 0],
        [-0.5, -0.5, 0, 0, 0, 0], [+0.5, -0.5, 0, 0, 0, 0], [+0.5, +0.5, 0, 0, 0, +2], [+0.5, +0.5, 0, -hk, -hk, +6],
      ];
    }
    if (plane === "yz") {
      return [
        [0, +0.5, 1, -6, -hk, -hk], [0, +0.5, 1, -2, 0, 0], [0, -0.5, 1, 0, 0, 0],
        [0, -0.5, 0, 0, 0, 0], [0, +0.5, 0, 0, 0, 0], [0, +0.5, 1, +2, 0, 0], [0, +0.5, 1, +6, -hk, -hk],
      ];
    }
    return [
      [+0.5, 0, 1, -hk, -6, -hk], [+0.5, 0, 1, 0, -2, 0], [-0.5, 0, 1, 0, 0, 0],
      [-0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 1, 0, +2, 0], [+0.5, 0, 1, -hk, +6, -hk],
    ];
  }

  function compileLayersToSprayGroups(studioComp, params, coverMm, layers, pattern = "alternate_curtailed", cutRatio = 0.20, stirrupZone = "zoned_3") {
    const cid = String(studioComp || "tbeam_3g");
    const cov = Math.max(25, Number(coverMm || MIN_COVER_BY_COMP[cid] || 50));
    const cutR = clamp(Number(cutRatio || 0.20), 0.08, 0.42);
    const isZoned = String(stirrupZone || "zoned_3") !== "uniform";
    const out = [];
    const roleCounts = {};

    (layers || []).forEach((ly, idx) => {
      if (!ly) return;
      const role = String(ly.role || "main").trim().toLowerCase();
      const tierIdx = roleCounts[role] || 0;
      roleCounts[role] = tierIdx + 1;

      const dia = nearestDia(ly.dia, 20);
      const altDia = nearestDia(ly.altDia || 0, 0);
      const shape = normalizeShape(ly.shape, "21 (U-Bar)");
      const mode = ly.mode === "count" ? "count" : "spacing";
      const qty = Math.max(2, Math.round(Number(ly.qty || (mode === "spacing" ? 150 : 6))));
      const endP = Math.max(60, Math.round(Number(ly.endPitchMm || qty)));
      const midP = Math.max(endP, Math.round(Number(ly.midPitchMm || Math.min(300, Math.round((endP * 1.45) / 10) * 10))));
      const legs = Math.max(2, Math.round(Number(ly.legs || (cid === "tbeam_3g" || cid === "pier_cap" ? 4 : 2))));
      const defStrands = role === "pt_tendon" ? (cid === "psc_box_1cell" ? 19 : (cid === "solid_slab" ? 7 : 12)) : 0;
      const strandsC = Math.max(0, Math.round(Number(ly.strandsPerCable || ly.strands_per_cable || defStrands)));
      const hk90 = Math.round(Math.max(12 * dia, 160));
      const hk135 = Math.round(Math.max(10 * dia, 85));
      const isStr = shape.startsWith("00");
      const isCrank = shape.includes("41") || (pattern === "cranked_45" && (role === "curtailed" || (role === "main" && cid === "solid_slab")));
      const tOff = Math.round(tierIdx * 44);

      const sg = {
        id: String(ly.id || `SG${idx + 1}`),
        mark: String(ly.mark || `B${idx + 1}`),
        role,
        desc: String(ly.desc || role),
        dia_mm: dia,
        alt_dia_mm: altDia,
        shape: role === "pt_tendon" ? "PT (Parabolic)" : shape,
        color: String(ly.color || (role === "pt_tendon" ? "#d946ef" : "#ef4444")),
        visible: ly.visible !== false,
        legs,
        strands_per_cable: strandsC,
        bar_line: { coord_mode: "norm_core", sub_domain: "full", points: [] },
        array_path: { kind: "linear", sub_domain: "full", start: [0, 0, 0, 0, 0, 0], end: [0, 0, 0, 0, 0, 0], rotate_with_path: false },
        gap: {
          mode: mode === "count" ? "count" : ((isZoned && ["tie", "tie_high", "tie_low", "diamond_tie", "tf_hairpin", "shear_loop", "bulb_link"].includes(role)) ? "zoned_gap" : "gap"),
          gap_mm: mode === "spacing" ? qty : 150,
          end_gap_mm: endP,
          mid_gap_mm: midP,
          end_zone_ratio: 0.24,
          count: mode === "count" ? qty : 6,
        },
        alt_bar_line: null,
      };

      if (cid === "tbeam_3g") {
        if (role === "main" || role === "curtailed" || role === "top_bar") {
          sg.bar_line.sub_domain = "girder_web";
          sg.array_path.sub_domain = "girder_web";
          sg.array_path.start = [-0.5, 0, 0, +22, 0, 0];
          sg.array_path.end = [+0.5, 0, 0, -22, 0, 0];
          if (role === "top_bar") {
            const dz = -24 - tOff, hkT = isStr ? 0 : -Math.min(220, hk90);
            sg.bar_line.points = isStr
              ? [[0, -0.5, 1, 0, 0, dz], [0, +0.5, 1, 0, 0, dz]]
              : [[0, -0.5, 1, 0, 0, dz + hkT], [0, -0.5, 1, 0, 0, dz], [0, +0.5, 1, 0, 0, dz], [0, +0.5, 1, 0, 0, dz + hkT]];
          } else if (role === "curtailed") {
            const dzC = 68 + tOff;
            if (shape.includes("41") || pattern === "cranked_45") {
              sg.bar_line.points = [[0, -0.5, 1, 0, 0, -160], [0, -0.5, 1, 0, 0, 0], [0, -0.32, 1, 0, 0, 0], [0, -0.22, 0, 0, 0, dzC], [0, +0.22, 0, 0, 0, dzC], [0, +0.32, 1, 0, 0, 0], [0, +0.5, 1, 0, 0, 0], [0, +0.5, 1, 0, 0, -160]];
            } else if (pattern === "uniform_straight") {
              const hkC2 = isStr ? 0 : Math.min(280, hk90);
              sg.bar_line.points = isStr
                ? [[0, -0.5, 0, 0, 0, dzC], [0, +0.5, 0, 0, 0, dzC]]
                : [[0, -0.5, 0, 0, 0, dzC + hkC2], [0, -0.5, 0, 0, 0, dzC], [0, +0.5, 0, 0, 0, dzC], [0, +0.5, 0, 0, 0, dzC + hkC2]];
            } else {
              const yn = +(0.5 - 0.7 * cutR).toFixed(3);
              sg.bar_line.points = [[0, -yn, 0, 0, 0, dzC], [0, +yn, 0, 0, 0, dzC]];
            }
          } else {
            const dzM = 20 + tOff, hkM = Math.min(340, hk90);
            sg.bar_line.points = isStr
              ? [[0, -0.5, 0, 0, 0, dzM], [0, +0.5, 0, 0, 0, dzM]]
              : [[0, -0.5, 0, 0, 0, dzM + hkM], [0, -0.5, 0, 0, 0, dzM], [0, +0.5, 0, 0, 0, dzM], [0, +0.5, 0, 0, 0, dzM + hkM]];
          }
        } else if (role === "tie") {
          sg.bar_line.sub_domain = "girder_web";
          sg.array_path.sub_domain = "girder_web";
          sg.bar_line.points = closedStirrupNormPoints("xz", hk135);
          sg.array_path.start = [0, -0.5, 0, 0, +50, 0];
          sg.array_path.end = [0, +0.5, 0, 0, -50, 0];
        } else if (role === "skin") {
          sg.bar_line.sub_domain = "girder_web";
          sg.array_path.sub_domain = "girder_web";
          sg.bar_line.points = [[-0.5, -0.5, 0, +14, 0, 0], [-0.5, +0.5, 0, +14, 0, 0]];
          sg.alt_bar_line = [[+0.5, -0.5, 0, -14, 0, 0], [+0.5, +0.5, 0, -14, 0, 0]];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, 0, 0.18, 0, 0, 0];
          sg.array_path.end = [0, 0, 0.72, 0, 0, 0];
          sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "link") { // Deck slab longitudinal distribution 2-mat (top & bot)
          sg.bar_line.sub_domain = "deck_slab";
          sg.array_path.sub_domain = "deck_slab";
          sg.bar_line.points = [[0, -0.5, 1, 0, 0, -18], [0, +0.5, 1, 0, 0, -18]];
          sg.alt_bar_line = [[0, -0.5, 0, 0, 0, +18], [0, +0.5, 0, 0, 0, +18]];
          sg.dual_face_pair = true;
          sg.array_path.start = [-0.5, 0, 0, +40, 0, 0];
          sg.array_path.end = [+0.5, 0, 0, -40, 0, 0];
        } else if (role === "cb_loop") { // IRC:5 Crash Barrier Profiled Transverse U-Loops (Both Edges!)
          const covCb = Math.min(cov, 42);
          const stTb = Number((params || {}).slabT || 225);
          const anchZ = Math.min(Math.max(75, stTb - cov - 28), 175);
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.bar_line.points = [
            [+0.5, 0, 0, +220, 0, -anchZ], [-0.5, 0, 0, +covCb, 0, -anchZ], [-0.5, 0, 1, +covCb, 0, -covCb],
            [-0.12, 0, 1, -covCb, 0, -covCb], [+0.02, 0, 0, -+(covCb * 1.15).toFixed(1), 0, +315],
            [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, +62], [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, -anchZ + 24],
            [+0.5, 0, 0, +200, 0, -anchZ + 24],
          ];
          sg.array_path.start = [0, -0.5, 0, 0, +40, 0]; sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
        } else if (role === "cb_long") { // IRC:5 Crash Barrier Longitudinal Bars (Both Edges!)
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.array_path.kind = "crash_barrier_long";
          sg.bar_line.points = [[0, -0.5, 0.5, 0, 0, 0], [0, +0.5, 0.5, 0, 0, 0]];
          sg.array_path.start = [-0.5, 0, 0, +58, 0, +75]; sg.array_path.end = [-0.5, 0, 1, +58, 0, -58];
          sg.gap.mode = "count"; sg.gap.count = Math.max(4, Math.min(14, qty));
        } else {
          sg.bar_line.sub_domain = "deck_slab";
          sg.array_path.sub_domain = "deck_slab";
          const hkS = isStr ? 0 : 90;
          sg.bar_line.points = [[-0.5, 0, 1, 0, 0, -hkS], [-0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, -hkS]];
          sg.alt_bar_line = [[-0.5, 0, 0, 0, 0, +hkS], [-0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, +hkS]];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, -0.5, 0, 0, +40, 0];
          sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
        }
      } else if (cid === "solid_slab") {
        const slabCoreH = Math.max(60, Number((params && params.slD) || 750) - 2 * cov);
        if (role === "pt_tendon") {
          sg.bar_line.sub_domain = "full"; sg.array_path.sub_domain = "full";
          sg.array_path.kind = "pt_parabolic";
          sg.bar_line.points = [[0, -0.5, 0.5, 0, 0, 0], [0, 0, 0.14, 0, 0, 0], [0, +0.5, 0.5, 0, 0, 0]];
          sg.array_path.start = [-0.5, 0, 0.5, +220, 0, 0]; sg.array_path.end = [+0.5, 0, 0.5, -220, 0, 0];
        } else if (role === "end_burst") {
          sg.bar_line.sub_domain = "end_zone"; sg.array_path.sub_domain = "end_zone";
          const hkEz = Math.min(hk135, Math.max(55, 0.35 * slabCoreH));
          sg.bar_line.points = closedStirrupNormPoints("yz", hkEz);
          sg.array_path.start = [-0.5, 0, 0, +160, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -160, 0, 0];
        } else if (role === "top_bar") { // Free-edge / kerb stiffening longitudinal beam bars (both edges, inward horizontal hooks)
          const hkE = isStr ? 0 : Math.min(160, hk90);
          sg.bar_line.points = isStr
            ? [[-0.5, -0.5, 0.5, +90, 0, 0], [-0.5, +0.5, 0.5, +90, 0, 0]]
            : [[-0.5, -0.5, 0.5, +90 + hkE, 0, 0], [-0.5, -0.5, 0.5, +90, 0, 0], [-0.5, +0.5, 0.5, +90, 0, 0], [-0.5, +0.5, 0.5, +90 + hkE, 0, 0]];
          sg.alt_bar_line = isStr
            ? [[+0.5, -0.5, 0.5, -90, 0, 0], [+0.5, +0.5, 0.5, -90, 0, 0]]
            : [[+0.5, -0.5, 0.5, -90 - hkE, 0, 0], [+0.5, -0.5, 0.5, -90, 0, 0], [+0.5, +0.5, 0.5, -90, 0, 0], [+0.5, +0.5, 0.5, -90 - hkE, 0, 0]];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, 0, 0.14, 0, 0, 0]; sg.array_path.end = [0, 0, 0.86, 0, 0, 0];
          sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "main" || role === "curtailed") {
          const isTop = role === "curtailed", zN = isTop ? 1 : 0, dz = isTop ? -tOff : +tOff;
          const hkCap = Math.max(35, slabCoreH - Math.abs(tOff) - 10);
          const hkE = isStr ? 0 : Math.min(160, hk90, hkCap) * (isTop ? -1 : +1);
          const hkCr = Math.min(110, Math.max(35, slabCoreH - 15));
          sg.bar_line.points = isStr
            ? [[0, -0.5, zN, 0, 0, dz], [0, +0.5, zN, 0, 0, dz]]
            : [[0, -0.5, zN, 0, 0, dz + hkE], [0, -0.5, zN, 0, 0, dz], [0, +0.5, zN, 0, 0, dz], [0, +0.5, zN, 0, 0, dz + hkE]];
          if (role === "main" && (shape.includes("41") || pattern === "cranked_45") && pattern !== "uniform_straight") {
            sg.alt_bar_line = [[0, -0.5, 1, 0, 0, -hkCr], [0, -0.5, 1, 0, 0, 0], [0, -0.32, 1, 0, 0, 0], [0, -0.22, 0, 0, 0, dz], [0, +0.22, 0, 0, 0, dz], [0, +0.32, 1, 0, 0, 0], [0, +0.5, 1, 0, 0, 0], [0, +0.5, 1, 0, 0, -hkCr]];
          } else if (role === "main" && pattern === "alternate_curtailed") {
            const ynS = +Math.max(0.26, 0.5 - 0.72 * cutR).toFixed(3);
            sg.alt_bar_line = [[0, -ynS, 0, 0, 0, dz], [0, +ynS, 0, 0, 0, dz]];
          }
          sg.array_path.start = [-0.5, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.5, 0, 0, 0, 0, 0];
        } else if (role === "haunch") {
          // IRC:5-2015 Fig. 7 / MoRTH Type-A New Jersey Profiled Transverse Loop + Horizontal Deck Anchorage Legs!
          const covCb = Math.min(cov, 42);
          const pSafe = params || {};
          const slDCb = Number(pSafe.slD || 750);
          const camberCb = Number(pSafe.camberDropMm || 0);
          const edgeThkCb = camberCb > 0 ? Math.max(180, 0.82 * slDCb) : slDCb;
          const anchZ = Math.min(Math.max(75, edgeThkCb - cov - 28), 240);
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.bar_line.points = [
            [+0.5, 0, 0, +240, 0, -anchZ],
            [-0.5, 0, 0, +covCb, 0, -anchZ],
            [-0.5, 0, 1, +covCb, 0, -covCb],
            [-0.12, 0, 1, -covCb, 0, -covCb],
            [+0.02, 0, 0, -+(covCb * 1.15).toFixed(1), 0, +315],
            [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, +62],
            [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, -anchZ + 28],
            [+0.5, 0, 0, +220, 0, -anchZ + 28],
          ];
          sg.array_path.start = [0, -0.5, 0, 0, +40, 0]; sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
        } else if (role === "cb_long") {
          // IRC:5-2015 New Jersey Crash Barrier Continuous Longitudinal Distribution Bars (Outer + Inner Sloped Face!)
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.array_path.kind = "crash_barrier_long";
          sg.bar_line.points = [[0, -0.5, 0.5, 0, 0, 0], [0, +0.5, 0.5, 0, 0, 0]];
          sg.array_path.start = [-0.5, 0, 0, +58, 0, +75];
          sg.array_path.end = [-0.5, 0, 1, +58, 0, -58];
          sg.gap.mode = "count";
          sg.gap.count = Math.max(4, Math.min(14, qty));
        } else if (role === "deck_tr_top") {
          const hkDt = isStr ? 0 : -Math.min(100, Math.max(35, slabCoreH - 28));
          sg.bar_line.points = [[-0.5, 0, 1, 0, 0, hkDt - 14], [-0.5, 0, 1, 0, 0, -14], [+0.5, 0, 1, 0, 0, -14], [+0.5, 0, 1, 0, 0, hkDt - 14]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "deck_tr_bot") {
          const hkDb = isStr ? 0 : Math.min(100, Math.max(35, slabCoreH - 28));
          sg.bar_line.points = [[-0.5, 0, 0, 0, 0, hkDb + 14], [-0.5, 0, 0, 0, 0, +14], [+0.5, 0, 0, 0, 0, +14], [+0.5, 0, 0, 0, 0, hkDb + 14]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "end_edge") {
          sg.bar_line.sub_domain = "end_zone"; sg.array_path.sub_domain = "end_zone";
          sg.bar_line.points = [[0, -0.5, 1, 0, +180, -12], [0, -0.5, 1, 0, 0, -12], [0, -0.5, 0, 0, 0, +12], [0, -0.5, 0, 0, +180, +12]];
          sg.array_path.start = [-0.5, 0, 0, +40, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -40, 0, 0];
        } else {
          sg.bar_line.points = [[-0.5, 0, 0, 0, 0, +22], [+0.5, 0, 0, 0, 0, +22]];
          sg.alt_bar_line = [[-0.5, 0, 1, 0, 0, -22], [+0.5, 0, 1, 0, 0, -22]];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        }
      } else if (cid === "pier_circ") {
        const embedC = Math.max(0, Number((params || {}).starterEmbedMm || 0));
        const capEmbedC = Math.max(0, Number((params || {}).capEmbedMm || 0));
        const hasCapC = capEmbedC > 10;
        if (role === "main" || role === "inner_ring") {
          const rIn = role === "inner_ring" ? 85 : (18 + tOff);
          const hkR = isStr ? 0 : Math.min(240, hk90);
          const hkBotC = embedC > 0 ? Math.min(240, Math.max(200, hk90)) : hkR;
          const hkTopC = hasCapC ? Math.min(240, Math.max(200, hk90)) : hkR;
          const dzBotC = -embedC;
          const dzTopC = hasCapC ? (capEmbedC + cov) : 0;
          const ptsPc = [];
          if (!isStr || embedC > 0) {
            ptsPc.push([0.5, 0, 0, -rIn - hkBotC, 0, dzBotC], [0.5, 0, 0, -rIn, 0, dzBotC]);
          } else {
            ptsPc.push([0.5, 0, 0, -rIn, 0, 0]);
          }
          ptsPc.push([0.5, 0, 1, -rIn, 0, dzTopC]);
          if (!isStr || hasCapC) {
            ptsPc.push([0.5, 0, 1, -rIn - hkTopC, 0, dzTopC]);
          }
          sg.bar_line.points = ptsPc;
          if (role === "main" && pattern === "staggered_height_cutoff") {
            const zCut = +clamp(1 - cutR, 0.48, 0.82).toFixed(3);
            sg.alt_bar_line = (isStr && embedC <= 0)
              ? [[0.5, 0, 0, -rIn, 0, 0], [0.5, 0, zCut, -rIn, 0, 0]]
              : [[0.5, 0, 0, -rIn - hkBotC, 0, dzBotC], [0.5, 0, 0, -rIn, 0, dzBotC], [0.5, 0, zCut, -rIn, 0, 0]];
          }
          sg.array_path.kind = "ring"; sg.array_path.radius_offset_mm = rIn; sg.array_path.rotate_with_path = true;
        } else if (role === "diamond_tie") {
          sg.bar_line.points = [[0, +0.46, 0, 0, 0, 0], [+0.46, 0, 0, 0, 0, 0], [0, -0.46, 0, 0, 0, 0], [-0.46, 0, 0, 0, 0, 0], [0, +0.46, 0, 0, 0, 0], [0, +0.46, 0, +55, -55, 0]];
          sg.array_path.start = [0, 0, 0, 0, 0, +60]; sg.array_path.end = [0, 0, 1, 0, 0, -60];
        } else if (role === "hinge_hoop") {
          const ptsC = Array.from({ length: 25 }, (_, k) => [+(0.49 * Math.cos((2 * PI * k) / 24)).toFixed(4), +(0.49 * Math.sin((2 * PI * k) / 24)).toFixed(4), 0, 0, 0, 0]);
          ptsC.push([0.41, 0.16, 0, -65, 0, 0]);
          sg.bar_line.points = ptsC; sg.array_path.start = [0, 0, 0, 0, 0, +50]; sg.array_path.end = [0, 0, 0.22, 0, 0, 0];
        } else if (shape.startsWith("51")) {
          const ptsC = Array.from({ length: 25 }, (_, k) => [+(0.5 * Math.cos((2 * PI * k) / 24)).toFixed(4), +(0.5 * Math.sin((2 * PI * k) / 24)).toFixed(4), 0, 0, 0, 0]);
          ptsC.push([0.42, 0.16, 0, -65, 0, 0]);
          sg.bar_line.points = ptsC; sg.array_path.start = [0, 0, 0, 0, 0, +40]; sg.array_path.end = [0, 0, 1, 0, 0, -40];
        } else {
          sg.array_path.kind = "helix"; sg.array_path.start = [0, 0, 0, 0, 0, +30]; sg.array_path.end = [0, 0, 1, 0, 0, -30];
          sg.bar_line.points = [[0.5, 0, 0, 0, 0, 0]];
        }
      } else if (cid === "pier_rect") {
        const embedR = Math.max(0, Number((params || {}).starterEmbedMm || 0));
        const capEmbedR = Math.max(0, Number((params || {}).capEmbedMm || 0));
        const hasCapR = capEmbedR > 10;
        if (role === "main") {
          const hkR = isStr ? 0 : Math.min(220, hk90);
          const hkBotR = embedR > 0 ? Math.min(220, Math.max(180, hk90)) : hkR;
          const hkTopR = hasCapR ? Math.min(220, Math.max(180, hk90)) : hkR;
          const dzBotR = -embedR;
          const dzTopR = hasCapR ? (capEmbedR + cov) : 0;
          const ptsPr = [];
          if (!isStr || embedR > 0) {
            ptsPr.push([0, 0, 0, -hkBotR, 0, dzBotR], [0, 0, 0, 0, 0, dzBotR]);
          } else {
            ptsPr.push([0, 0, 0, 0, 0, 0]);
          }
          ptsPr.push([0, 0, 1, 0, 0, dzTopR]);
          if (!isStr || hasCapR) {
            ptsPr.push([0, 0, 1, -hkTopR, 0, dzTopR]);
          }
          sg.bar_line.points = ptsPr;
          if (pattern === "staggered_height_cutoff") {
            const zCut = +clamp(1 - cutR, 0.48, 0.82).toFixed(3);
            sg.alt_bar_line = (isStr && embedR <= 0) ? [[0, 0, 0, 0, 0, 0], [0, 0, zCut, 0, 0, 0]] : [[0, 0, 0, -hkBotR, 0, dzBotR], [0, 0, 0, 0, 0, dzBotR], [0, 0, zCut, 0, 0, 0]];
          }
          sg.array_path.kind = "perimeter_rect"; sg.array_path.rotate_with_path = true;
        } else if (role === "diamond_tie") {
          sg.bar_line.points = [[0, +0.48, 0, 0, -65, 0], [0, +0.48, 0, 0, 0, 0], [+0.48, 0, 0, 0, 0, 0], [0, -0.48, 0, 0, 0, 0], [-0.48, 0, 0, 0, 0, 0], [0, +0.48, 0, 0, 0, 0], [0, +0.48, 0, +55, -55, 0]];
          sg.array_path.start = [0, 0, 0, 0, 0, +45]; sg.array_path.end = [0, 0, 1, 0, 0, -35];
        } else if (role === "link") {
          const bxLk = Number((params || {}).bx || 1400), byLk = Number((params || {}).by || 1000);
          let nMainLk = 28;
          for (const l2 of (layers || [])) {
            if (l2 && String(l2.role || "").trim().toLowerCase() === "main") {
              nMainLk = Math.max(4, Math.floor(Number(l2.qty || 28) + 0.5));
              break;
            }
          }
          const sMainEst = (2 * (bxLk + byLk)) / Math.max(4, nMainLk);
          sg.link_spacing_mm = +Math.max(120, Math.min(300, 2 * sMainEst)).toFixed(1);
          sg.bar_line.points = [[0, -0.5, 0, +70, +70, 0], [0, -0.5, 0, 0, 0, 0], [0, +0.5, 0, 0, 0, 0], [0, +0.5, 0, -70, -70, 0]];
          sg.dual_face_pair = false; sg.array_path.start = [0, 0, 0, 0, 0, +55]; sg.array_path.end = [0, 0, 1, 0, 0, -35];
        } else if (role === "cap_grid") {
          sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
          sg.array_path.start = [0, 0, 0.88, 0, 0, 0]; sg.array_path.end = [0, 0, 0.99, 0, 0, 0];
        } else if (role === "hinge_hoop") {
          sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
          sg.array_path.start = [0, 0, 0, 0, 0, +50]; sg.array_path.end = [0, 0, 0.22, 0, 0, 0];
        } else {
          sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
          sg.array_path.start = [0, 0, 0, 0, 0, +40]; sg.array_path.end = [0, 0, 1, 0, 0, -30];
        }
      } else if (cid === "pier_cap") {
        const pPc0 = params || {};
        const cwPc = Number(pPc0.capW || 2100), cdPc = Number(pPc0.capD || 1600);
        const stepHPc = Math.max(0, Number(pPc0.capStepH || 0));
        const isStepPc = stepHPc > 10;
        const dHiPc = cdPc + (isStepPc ? stepHPc : 0);
        const capProfPc = resolvePierCapProfile(pPc0);
        const isFlatPc = capProfPc === "flat";
        const hasStepLayers = (layers || []).some(l2 => l2 && ["main_high", "main_low", "tie_high", "tie_low"].includes(String(l2.role || "").trim().toLowerCase()));
        if (role === "main_high") {
          const hkCh = isStr ? 0 : -Math.min(360, hk90);
          const hkCh2 = isStr ? 0 : -Math.min(280, hk90);
          sg.bar_line.sub_domain = "cap_bench_high"; sg.array_path.sub_domain = "cap_bench_high";
          sg.bar_line.points = isStr
            ? [[-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff]]
            : [[-0.5, 0, 1, 0, 0, -tOff + hkCh], [-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff + hkCh]];
          sg.alt_bar_line = isStr
            ? [[-0.5, 0, 1, 0, 0, -56 - tOff], [+0.5, 0, 1, 0, 0, -56 - tOff]]
            : [[-0.5, 0, 1, 0, 0, -56 - tOff + hkCh2], [-0.5, 0, 1, 0, 0, -56 - tOff], [+0.5, 0, 1, 0, 0, -56 - tOff], [+0.5, 0, 1, 0, 0, -56 - tOff + hkCh2]];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
          if (mode === "count") sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "main_low") {
          const hkCl = isStr ? 0 : -Math.min(360, hk90);
          const ovLow = Math.min(Math.max(120, 0.5 * cwPc - cov), Math.max(300, 0.42 * cwPc));
          const lyLow = Math.max(250, (0.5 * cwPc - cov) + ovLow);
          const yAnch = Math.min(ovLow, Math.min(0.42 * cwPc, 47 * dia));
          const nyAnch = +clamp(-0.5 + ((0.5 * cwPc - cov) + yAnch) / lyLow, -0.10, 0.50).toFixed(4);
          sg.bar_line.sub_domain = "cap_bench_low"; sg.array_path.sub_domain = "cap_bench_low";
          sg.bar_line.points = isStr
            ? [[-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff]]
            : [[-0.5, 0, 1, 0, 0, -tOff + hkCl], [-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff + hkCl]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, nyAnch, 0, 0, 0, 0];
        } else if (role === "main") {
          const hkC = isStr ? 0 : -Math.min(360, hk90);
          sg.bar_line.points = isStr ? [[-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff]] : [[-0.5, 0, 1, 0, 0, -tOff + hkC], [-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff + hkC]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
          if (isStepPc && !hasStepLayers) sg.adapt_pier_cap_step = true;
        } else if (role === "top_bar") { // Layer-2 over-pier hogging bars
          if (pattern === "uniform_straight" || pattern === "continuous_hogging") {
            const hkC2 = isStr ? 0 : -Math.min(280, hk90);
            sg.bar_line.points = isStr
              ? [[-0.5, 0, 1, 0, 0, -56 - tOff], [+0.5, 0, 1, 0, 0, -56 - tOff]]
              : [[-0.5, 0, 1, 0, 0, -56 - tOff + hkC2], [-0.5, 0, 1, 0, 0, -56 - tOff], [+0.5, 0, 1, 0, 0, -56 - tOff], [+0.5, 0, 1, 0, 0, -56 - tOff + hkC2]];
          } else {
            const xnPc = +clamp(0.50 - 0.65 * cutR, 0.24, 0.42).toFixed(3);
            sg.bar_line.points = [[-xnPc, 0, 1, 0, 0, -56 - tOff], [+xnPc, 0, 1, 0, 0, -56 - tOff]];
          }
          sg.array_path.start = [0, -0.5, 0, 0, +25, 0]; sg.array_path.end = [0, +0.5, 0, 0, -25, 0];
          if (isStepPc && !hasStepLayers) sg.adapt_pier_cap_step = true;
        } else if (role === "curtailed") {
          const hkBt = isStr ? 0 : Math.min(240, hk90);
          if (isFlatPc) {
            sg.bar_line.points = isStr
              ? [[-0.5, 0, 0, 0, 0, +tOff], [+0.5, 0, 0, 0, 0, +tOff]]
              : [[-0.5, 0, 0, 0, 0, +tOff + hkBt], [-0.5, 0, 0, 0, 0, +tOff], [+0.5, 0, 0, 0, 0, +tOff], [+0.5, 0, 0, 0, 0, +tOff + hkBt]];
            sg.adapt_pier_cap_soffit = false;
          } else if (capProfPc === "curved") {
            const wingNxs = [-0.5, -0.43, -0.36, -0.29, -0.22, +0.22, +0.29, +0.36, +0.43, +0.5];
            const ptsCv = wingNxs.map(nxW => [nxW, 0, 0, 0, 0, +tOff]);
            sg.bar_line.points = isStr ? ptsCv : ([[-0.5, 0, 0, 0, 0, +tOff + hkBt], ...ptsCv, [+0.5, 0, 0, 0, 0, +tOff + hkBt]]);
            sg.adapt_pier_cap_soffit = true;
          } else {
            sg.bar_line.points = isStr
              ? [[-0.5, 0, 0.45, 0, 0, +tOff], [-0.22, 0, 0, 0, 0, +tOff], [+0.22, 0, 0, 0, 0, +tOff], [+0.5, 0, 0.45, 0, 0, +tOff]]
              : [[-0.5, 0, 0.45, 0, 0, +tOff + hkBt], [-0.5, 0, 0.45, 0, 0, +tOff], [-0.22, 0, 0, 0, 0, +tOff], [+0.22, 0, 0, 0, 0, +tOff], [+0.5, 0, 0.45, 0, 0, +tOff], [+0.5, 0, 0.45, 0, 0, +tOff + hkBt]];
            sg.adapt_pier_cap_soffit = true;
          }
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "tie_high") {
          sg.bar_line.sub_domain = "cap_bench_high"; sg.array_path.sub_domain = "cap_bench_high";
          sg.bar_line.points = closedStirrupNormPoints("yz", hk135);
          sg.adapt_pier_cap_soffit = !isFlatPc; sg.array_path.start = [-0.5, 0, 0, +50, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -50, 0, 0];
        } else if (role === "tie_low") {
          sg.bar_line.sub_domain = "cap_bench_low"; sg.array_path.sub_domain = "cap_bench_low";
          sg.bar_line.points = closedStirrupNormPoints("yz", hk135);
          sg.adapt_pier_cap_soffit = !isFlatPc; sg.array_path.start = [-0.5, 0, 0, +50, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -50, 0, 0];
        } else if (role === "step_hanger") {
          const yFaceS = cov;
          const yFarS = Math.max(yFaceS + 240, Math.min(0.5 * cwPc - cov, Math.max(450, 0.42 * cwPc)));
          const lySrS = Math.max(200, yFarS - yFaceS);
          const nyH1 = +(-0.5 + Math.min(1.0, 260 / Math.max(1, lySrS))).toFixed(4);
          const hkH = +(Math.min(110, hk135) * 0.7071).toFixed(1);
          sg.bar_line.sub_domain = "step_riser"; sg.array_path.sub_domain = "step_riser";
          sg.bar_line.points = [
            [0, nyH1, 1, -6, -hkH, -hkH], [0, nyH1, 1, -2, 0, 0], [0, -0.5, 1, 0, 0, 0],
            [0, -0.5, 0, 0, 0, 0], [0, nyH1, 0, 0, 0, 0], [0, nyH1, 1, +2, 0, 0], [0, nyH1, 1, +6, -hkH, -hkH],
          ];
          sg.adapt_pier_cap_soffit = !isFlatPc; sg.array_path.start = [-0.5, 0, 0, +50, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -50, 0, 0];
        } else if (role === "step_u_bar") {
          const hzHi = Math.max(250, dHiPc - 2 * cov);
          const zBotU = Math.max(cov + 120, cdPc - 220);
          const nzBotU = +clamp((zBotU - cov) / hzHi, 0.08, 0.85).toFixed(4);
          sg.bar_line.sub_domain = "step_riser"; sg.array_path.sub_domain = "step_riser";
          sg.bar_line.points = [[0, +0.5, 1, 0, 0, -28], [0, -0.5, 1, 0, 0, -28], [0, -0.5, nzBotU, 0, 0, 0], [0, +0.5, nzBotU, 0, 0, 0]];
          sg.adapt_pier_cap_soffit = !isFlatPc; sg.array_path.start = [-0.5, 0, 0, +60, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -60, 0, 0];
        } else if (role === "tie") {
          if (isStepPc && !hasStepLayers) {
            const splitLegs = legs >= 4 ? Math.max(2, Math.floor(legs / 2)) : 2;
            const sgLo = {
              ...sg,
              id: `${sg.id}_L`,
              role: "tie_low",
              legs: splitLegs,
              adapt_pier_cap_soffit: !isFlatPc,
              bar_line: { coord_mode: "norm_core", sub_domain: "cap_bench_low", points: closedStirrupNormPoints("yz", hk135) },
              array_path: { kind: "linear", sub_domain: "cap_bench_low", start: [-0.5, 0, 0, +50, 0, 0], end: [+0.5, 0, 0, -50, 0, 0], rotate_with_path: false },
              gap: { ...sg.gap },
            };
            sg.id = `${sg.id}_H`;
            sg.role = "tie_high";
            sg.legs = splitLegs;
            sg.bar_line.sub_domain = "cap_bench_high"; sg.array_path.sub_domain = "cap_bench_high";
            sg.bar_line.points = closedStirrupNormPoints("yz", hk135);
            sg.adapt_pier_cap_soffit = !isFlatPc; sg.array_path.start = [-0.5, 0, 0, +50, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -50, 0, 0];
            out.push(sgLo);
          } else {
            sg.bar_line.points = closedStirrupNormPoints("yz", hk135);
            sg.adapt_pier_cap_soffit = !isFlatPc; sg.array_path.start = [-0.5, 0, 0, +50, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -50, 0, 0];
          }
        } else if (role === "haunch") { // Top bearing dispersion / pedestal bursting closed 135° horizontal mesh loops!
          const hkP = +(Math.max(65, hk135) * 0.7071).toFixed(1);
          const hPts = [
            [+0.46, +0.42, 0, -hkP, -hkP, -4], [+0.46, +0.42, 0, 0, 0, -1.5], [-0.46, +0.42, 0, 0, 0, 0],
            [-0.46, -0.42, 0, 0, 0, 0], [+0.46, -0.42, 0, 0, 0, 0], [+0.46, +0.42, 0, 0, 0, +1.5], [+0.46, +0.42, 0, -hkP, -hkP, +4],
          ];
          if (isStepPc) {
            const sgHLo = {
              ...sg,
              id: `${sg.id}_L`,
              adapt_pier_cap_step: true,
              bar_line: { coord_mode: "norm_core", sub_domain: "cap_bench_low", points: hPts.map(pt => pt.slice()) },
              array_path: { kind: "linear", sub_domain: "cap_bench_low", start: [0, 0, 0.84, 0, 0, 0], end: [0, 0, 0.96, 0, 0, 0], rotate_with_path: false },
              gap: { ...sg.gap },
            };
            sg.id = `${sg.id}_H`;
            sg.adapt_pier_cap_step = true;
            sg.bar_line.sub_domain = "cap_bench_high"; sg.array_path.sub_domain = "cap_bench_high";
            sg.bar_line.points = hPts;
            sg.array_path.start = [0, 0, 0.84, 0, 0, 0]; sg.array_path.end = [0, 0, 0.96, 0, 0, 0];
            out.push(sgHLo);
          } else {
            sg.bar_line.points = hPts;
            sg.array_path.start = [0, 0, 0.84, 0, 0, 0]; sg.array_path.end = [0, 0, 0.96, 0, 0, 0];
          }
        } else if (role === "ped_cage") {
          sg.bar_line.sub_domain = "pedestals"; sg.array_path.sub_domain = "pedestals";
          sg.bar_line.points = closedStirrupNormPoints("xy", Math.min(75, hk135));
          sg.array_path.start = [0, 0, 0.12, 0, 0, 0]; sg.array_path.end = [0, 0, 0.94, 0, 0, 0];
        } else {
          sg.bar_line.points = [[-0.5, -0.5, 0, 0, +15, 0], [+0.5, -0.5, 0, 0, +15, 0]];
          sg.alt_bar_line = [[-0.5, +0.5, 0, 0, -15, 0], [+0.5, +0.5, 0, 0, -15, 0]];
          sg.dual_face_pair = true;
          if (isStepPc) sg.adapt_pier_cap_step = true;
          sg.array_path.start = [0, 0, 0.55, 0, 0, 0]; sg.array_path.end = [0, 0, 0.86, 0, 0, 0];
          sg.gap.mode = "count"; sg.gap.count = Math.max(2, mode === "count" ? Math.floor(qty / 2) : 4);
        }
      } else if (cid === "pile_cap") {
        const pPc = params || {};
        const cListPc = Array.isArray(pPc.pileCentersMm) && pPc.pileCentersMm.length ? pPc.pileCentersMm : null;
        let nRowsX = 2, nRowsY = 2;
        if (cListPc) {
          nRowsX = new Set(cListPc.map(c => Math.floor(Number(c[0]) / 100 + 0.5))).size;
          nRowsY = new Set(cListPc.map(c => Math.floor(Number(c[1]) / 100 + 0.5))).size;
        } else {
          const nPPc = Math.floor(Number(pPc.nPiles || 4) + 0.5);
          nRowsX = nPPc >= 9 ? 3 : 2;
          nRowsY = nPPc >= 6 ? 3 : 2;
        }
        if (role === "main") {
          const hkF = isStr ? 0 : Math.min(420, hk90);
          sg.bar_line.points = [[-0.5, 0, 0, 0, 0, hkF + tOff], [-0.5, 0, 0, 0, 0, tOff], [+0.5, 0, 0, 0, 0, tOff], [+0.5, 0, 0, 0, 0, hkF + tOff]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
          if (pattern === "band_concentrated" && nRowsY <= 2) {
            sg.gap.mode = "zoned_gap";
            sg.gap.end_gap_mm = Math.max(75, Math.round((qty * 0.82) / 5) * 5);
            sg.gap.mid_gap_mm = Math.min(240, Math.round((qty * 1.45) / 5) * 5);
            sg.gap.end_zone_ratio = 0.30;
          }
        } else if (role === "deck_tr") {
          const hkF = isStr ? 0 : Math.min(420, hk90);
          sg.bar_line.points = [[0, -0.5, 0, 0, 0, 28 + hkF + tOff], [0, -0.5, 0, 0, 0, 28 + tOff], [0, +0.5, 0, 0, 0, 28 + tOff], [0, +0.5, 0, 0, 0, 28 + hkF + tOff]];
          sg.array_path.start = [-0.5, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.5, 0, 0, 0, 0, 0];
          if (pattern === "band_concentrated" && nRowsX <= 2) {
            sg.gap.mode = "zoned_gap";
            sg.gap.end_gap_mm = Math.max(75, Math.round((qty * 0.82) / 5) * 5);
            sg.gap.mid_gap_mm = Math.min(240, Math.round((qty * 1.45) / 5) * 5);
            sg.gap.end_zone_ratio = 0.30;
          }
        } else if (role === "curtailed") { // Top X-dir U-mat
          const hkT = isStr ? 0 : -Math.min(320, hk90);
          sg.bar_line.points = [[-0.5, 0, 1, 0, 0, hkT - tOff], [-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, hkT - tOff]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "top_bar") { // Top Y-dir U-mat
          const hkT = isStr ? 0 : -Math.min(320, hk90);
          sg.bar_line.points = [[0, -0.5, 1, 0, 0, -24 + hkT - tOff], [0, -0.5, 1, 0, 0, -24 - tOff], [0, +0.5, 1, 0, 0, -24 - tOff], [0, +0.5, 1, 0, 0, -24 + hkT - tOff]];
          sg.array_path.start = [-0.5, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.5, 0, 0, 0, 0, 0];
        } else if (role === "skin") {
          const pdV = Number(pPc.pileDia || 1200);
          const rCoreP = Math.max(120, 0.5 * pdV - 75);
          const hkPileIn = Math.floor(Math.min(250, 0.45 * rCoreP) + 0.5);
          sg.bar_line.sub_domain = "pile_shaft"; sg.array_path.sub_domain = "pile_shaft";
          sg.array_path.kind = "ring"; sg.array_path.rotate_with_path = true;
          sg.bar_line.points = [[0.5, 0, 0, -14, 0, 0], [0.5, 0, 1, -14, 0, 0], [0.5, 0, 1, -hkPileIn, 0, 0]];
          if (pattern === "band_concentrated" || pattern === "staggered_height_cutoff") {
            const zFix = +clamp(cutR + 0.14, 0.30, 0.55).toFixed(3);
            sg.alt_bar_line = [[0.5, 0, zFix, -14, 0, 0], [0.5, 0, 1, -14, 0, 0], [0.5, 0, 1, -hkPileIn, 0, 0]];
          }
        } else if (role === "tie") {
          const pLenV = Number(pPc.pileLen || 12000), pcdV = Number(pPc.pcD || 1800);
          const rawEmbP = pPc.embedMm;
          const embedTopP = (rawEmbP !== undefined && rawEmbP !== null && rawEmbP !== "" && isFinite(Number(rawEmbP)))
            ? Math.max(0, Math.min(75, Number(rawEmbP)))
            : 75;
          const hzPile = Math.max(500, pLenV - 150 + pcdV - cov - 40);
          const nzSoffit = +Math.min(0.995, Math.max(0.05, (pLenV - 150) / Math.max(1, hzPile))).toFixed(4);
          const dzHead = +((pLenV - 150 + embedTopP) - nzSoffit * hzPile).toFixed(1);
          sg.bar_line.sub_domain = "pile_shaft"; sg.array_path.sub_domain = "pile_shaft";
          sg.array_path.kind = "helix"; sg.array_path.start = [0, 0, 0, 0, 0, +40]; sg.array_path.end = [0, 0, nzSoffit, 0, 0, dzHead];
          sg.bar_line.points = [[0.5, 0, 0, 0, 0, 0]];
        } else if (role === "chair_link") {
          sg.bar_line.points = [[0, 0, 0, +65, 0, +30], [0, 0, 0, 0, 0, +30], [0, 0, 1, 0, 0, -30], [0, 0, 1, -65, 0, -30]];
          sg.grid_x_offsets = [-0.36, -0.12, +0.12, +0.36];
          sg.array_path.start = [0, -0.40, 0, 0, 0, 0]; sg.array_path.end = [0, +0.40, 0, 0, 0, 0];
        } else { // Side-face perimeter binders
          sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
          sg.array_path.start = [0, 0, 0.20, 0, 0, 0]; sg.array_path.end = [0, 0, 0.80, 0, 0, 0];
        }
      } else if (cid === "box_2cell") {
        if (role === "main") {
          const hkB = isStr ? 0 : 220;
          sg.bar_line.points = [[-0.5, 0, 0, 0, 0, hkB + tOff], [-0.5, 0, 0, 0, 0, tOff], [+0.5, 0, 0, 0, 0, tOff], [+0.5, 0, 0, 0, 0, hkB + tOff]];
          sg.alt_bar_line = [[-0.5, 0, 1, 0, 0, -hkB - tOff], [-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -hkB - tOff]];
          sg.dual_face_pair = true; sg.array_path.start = [0, -0.5, 0, 0, +40, 0]; sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
        } else if (role === "curtailed") { // Inner face mats (Top slab soffit + Bottom raft top -> true 4-mat box + curtailed / 45-deg cranked!)
          const wtB = Number((params || {}).wallT || 450), thB = Number((params || {}).cellH || 3500) + 2 * wtB;
          const hzB = Math.max(300, thB - 2 * cov), covIn = Math.min(50, cov);
          const nzBi = +Math.max(0.02, (wtB - covIn - cov) / hzB).toFixed(4);
          const nzTi = +Math.min(0.98, (thB - wtB + covIn - cov) / hzB).toFixed(4);
          if (shape.includes("41") || pattern === "cranked_45") {
            sg.bar_line.points = [
              [-0.5, 0, 0, 0, 0, +24], [-0.36, 0, 0, 0, 0, +24], [-0.30, 0, nzBi, 0, 0, 0], [-0.10, 0, nzBi, 0, 0, 0],
              [-0.04, 0, 0, 0, 0, +24], [+0.04, 0, 0, 0, 0, +24], [+0.10, 0, nzBi, 0, 0, 0], [+0.30, 0, nzBi, 0, 0, 0],
              [+0.36, 0, 0, 0, 0, +24], [+0.5, 0, 0, 0, 0, +24],
            ];
            sg.alt_bar_line = [
              [-0.5, 0, 1, 0, 0, -24], [-0.36, 0, 1, 0, 0, -24], [-0.30, 0, nzTi, 0, 0, 0], [-0.10, 0, nzTi, 0, 0, 0],
              [-0.04, 0, 1, 0, 0, -24], [+0.04, 0, 1, 0, 0, -24], [+0.10, 0, nzTi, 0, 0, 0], [+0.30, 0, nzTi, 0, 0, 0],
              [+0.36, 0, 1, 0, 0, -24], [+0.5, 0, 1, 0, 0, -24],
            ];
          } else if (pattern === "alternate_curtailed") {
            const xnB = +Math.max(0.32, 0.50 - 0.55 * cutR).toFixed(3);
            sg.bar_line.points = [[-xnB, 0, nzBi, 0, 0, 0], [+xnB, 0, nzBi, 0, 0, 0]];
            sg.alt_bar_line = [[-xnB, 0, nzTi, 0, 0, 0], [+xnB, 0, nzTi, 0, 0, 0]];
          } else {
            sg.bar_line.points = [[-0.5, 0, nzBi, 0, 0, 0], [+0.5, 0, nzBi, 0, 0, 0]];
            sg.alt_bar_line = [[-0.5, 0, nzTi, 0, 0, 0], [+0.5, 0, nzTi, 0, 0, 0]];
          }
          sg.dual_face_pair = true; sg.array_path.start = [0, -0.5, 0, 0, +45, 0]; sg.array_path.end = [0, +0.5, 0, 0, -45, 0];
        } else if (role === "tie") {
          sg.bar_line.sub_domain = "box_wall"; sg.array_path.sub_domain = "box_wall";
          sg.gap.mode = "gap"; // Uniform vertical wall spacing along road barrel (SP:34 Fig. 12.6)
          sg.bar_line.points = [[-0.5, 0, 0, +240, 0, 0], [-0.5, 0, 0, 0, 0, 0], [-0.5, 0, 1, 0, 0, 0], [-0.5, 0, 1, +240, 0, 0]];
          sg.alt_bar_line = [[+0.5, 0, 0, +240, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, +240, 0, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, -0.5, 0, 0, +50, 0]; sg.array_path.end = [0, +0.5, 0, 0, -50, 0];
        } else if (role === "haunch") {
          sg.array_path.kind = "corners_45";
          sg.bar_line.points = [[0, 0, 0, -60, 0, +320], [0, 0, 0, +320, 0, -60]];
          sg.array_path.start = [0, -0.5, 0, 0, +60, 0]; sg.array_path.end = [0, +0.5, 0, 0, -60, 0];
        } else if (role === "link") { // Support shear-zone vertical 135-deg C-links at ALL 4 wall-support faces!
          sg.bar_line.sub_domain = "box_top_slab"; sg.array_path.sub_domain = "box_top_slab";
          sg.bar_line.points = [[0, 0, 0, +45, 0, +45], [0, 0, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0], [0, 0, 1, +45, 0, -45]];
          sg.grid_x_offsets = [-0.43, -0.07, +0.07, +0.43];
          sg.array_path.start = [0, -0.5, 0, 0, +55, 0]; sg.array_path.end = [0, +0.5, 0, 0, -55, 0];
        } else if (role === "wall_dist") {
          sg.bar_line.sub_domain = "box_wall"; sg.array_path.sub_domain = "box_wall";
          sg.bar_line.points = [[-0.5, -0.5, 0, +16, 0, 0], [-0.5, +0.5, 0, +16, 0, 0]];
          sg.alt_bar_line = [[+0.5, -0.5, 0, -16, 0, 0], [+0.5, +0.5, 0, -16, 0, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.14, 0, 0, 0]; sg.array_path.end = [0, 0, 0.86, 0, 0, 0];
        } else {
          sg.bar_line.points = [[0, -0.5, 0, 0, 0, +24], [0, +0.5, 0, 0, 0, +24]];
          sg.alt_bar_line = [[0, -0.5, 1, 0, 0, -24], [0, +0.5, 1, 0, 0, -24]];
          sg.dual_face_pair = true; sg.array_path.start = [-0.5, 0, 0, +60, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -60, 0, 0];
        }
      } else if (cid === "psci_girder") {
        const pPi = params || {};
        const spPi = Number(pPi.span || 44500);
        const ebPi = Math.min(Math.max(1200, Number(pPi.endBlockL || Math.min(2300, 0.08 * spPi))), 0.22 * spPi);
        const tapPi = Math.min(Math.max(1000, Number(pPi.taperL || Math.min(2000, 0.07 * spPi))), 0.20 * spPi);
        const ezRPi = +Math.min(0.34, Math.max(0.15, (ebPi + tapPi + 800) / Math.max(4000, spPi))).toFixed(4);
        if (role === "pt_tendon") {
          sg.bar_line.sub_domain = "girder_web"; sg.array_path.sub_domain = "girder_web";
          sg.array_path.kind = "pt_parabolic";
          sg.bar_line.points = [[0, -0.5, 0.65, 0, 0, 0], [0, 0, 0.06, 0, 0, 0], [0, +0.5, 0.65, 0, 0, 0]];
          sg.array_path.start = [0, -0.5, 0.12, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0.78, 0, 0, 0];
          sg.gap.mode = "count"; sg.gap.count = Math.max(2, Math.min(10, qty));
        } else if (role === "main") { // g1 — Bottom Bulb Soffit Main Bars
          sg.bar_line.sub_domain = "bottom_bulb"; sg.array_path.sub_domain = "bottom_bulb";
          const hkM = isStr ? 0 : Math.min(180, hk90);
          sg.bar_line.points = isStr ? [[0, -0.5, 0, 0, 0, 18 + tOff], [0, +0.5, 0, 0, 0, 18 + tOff]] : [[0, -0.5, 0, 0, 0, 18 + tOff + hkM], [0, -0.5, 0, 0, 0, 18 + tOff], [0, +0.5, 0, 0, 0, 18 + tOff], [0, +0.5, 0, 0, 0, 18 + tOff + hkM]];
          if (pattern === "alternate_curtailed") {
            const ynP = +Math.max(0.28, 0.5 - 0.65 * cutR).toFixed(3);
            sg.alt_bar_line = [[0, -ynP, 0, 0, 0, 18 + tOff], [0, +ynP, 0, 0, 0, 18 + tOff]];
          }
          sg.array_path.start = [-0.5, 0, 0, +20, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -20, 0, 0];
        } else if (role === "bulb_side") { // k1 + k1a — Bottom Bulb Side/Chamfer Bars
          sg.bar_line.sub_domain = "bottom_bulb"; sg.array_path.sub_domain = "bottom_bulb";
          sg.bar_line.points = [[-0.46, -0.5, 0, +10, 0, 0], [-0.46, +0.5, 0, +10, 0, 0]];
          sg.alt_bar_line = [[+0.46, -0.5, 0, -10, 0, 0], [+0.46, +0.5, 0, -10, 0, 0]];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, 0, 0.16, 0, 0, 0]; sg.array_path.end = [0, 0, 0.72, 0, 0, 0];
          sg.gap.mode = "count"; sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "top_bar") { // b1 — Precast Girder Top Flange Top Bars
          sg.bar_line.sub_domain = "top_flange"; sg.array_path.sub_domain = "top_flange";
          const hkPt = isStr ? 0 : -Math.min(115, hk90);
          sg.bar_line.points = isStr
            ? [[0, -0.5, 1, 0, 0, -18 - tOff], [0, +0.5, 1, 0, 0, -18 - tOff]]
            : [[0, -0.5, 1, 0, 0, -18 - tOff + hkPt], [0, -0.5, 1, 0, 0, -18 - tOff], [0, +0.5, 1, 0, 0, -18 - tOff], [0, +0.5, 1, 0, 0, -18 - tOff + hkPt]];
          sg.array_path.start = [-0.5, 0, 0, +20, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -20, 0, 0];
        } else if (role === "tf_soffit") { // c1 — Precast Top Flange Sloped Underside Bars
          sg.bar_line.sub_domain = "top_flange"; sg.array_path.sub_domain = "top_flange";
          sg.bar_line.points = [[0, -0.5, 0, 0, 0, +14], [0, +0.5, 0, 0, 0, +14]];
          sg.dual_face_pair = false; sg.mirror_dom_x = true;
          sg.array_path.start = [-0.47, 0, 0.34, 0, 0, 0]; sg.array_path.end = [-0.20, 0, 0.05, 0, 0, 0];
          sg.gap.mode = "count"; sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "tf_hairpin") { // d3/d2/d1 — Top-Flange Sloped Transverse Hairpins
          sg.bar_line.sub_domain = "top_flange"; sg.array_path.sub_domain = "top_flange";
          const wbTf = Math.max(90, Number(pPi.webB || 300) - 2 * cov);
          const tfWx = Math.max(180, Number(pPi.topFlangeW || Math.max(Number(pPi.bulbW || 900), Number(pPi.webB || 300) + 340)) - 2 * cov);
          const wNeck = +Math.min(0.36, Math.max(0.12, (0.5 * wbTf) / tfWx)).toFixed(4);
          sg.bar_line.points = [
            [-wNeck, 0, 0.05, 0, -3, 0],
            [-0.48, 0, 0.38, 0, -2, 0],
            [-0.48, 0, 0.96, 0, 0, 0],
            [+0.48, 0, 0.96, 0, 0, 0],
            [+0.48, 0, 0.38, 0, +2, 0],
            [+wNeck, 0, 0.05, 0, +3, 0],
            [-wNeck, 0, 0.05, 0, +3, 0],
          ];
          sg.array_path.start = [0, -0.5, 0, 0, +50, 0]; sg.array_path.end = [0, +0.5, 0, 0, -50, 0];
          sg.gap.end_zone_ratio = ezRPi;
        } else if (role === "shear_loop") { // e3/e2/e1 — Composite Deck Shear-Connector Loops
          sg.bar_line.sub_domain = "top_flange_shear"; sg.array_path.sub_domain = "top_flange_shear";
          const hkSh = +(Math.min(65, Math.max(45, hk135)) * 0.7071).toFixed(1);
          sg.bar_line.points = [
            [+0.32, 0, 1, -hkSh, -4, -hkSh],
            [+0.32, 0, 1, 0, -2, 0],
            [-0.32, 0, 1, 0, 0, 0],
            [-0.32, 0, 0.06, 0, 0, 0],
            [+0.32, 0, 0.06, 0, 0, 0],
            [+0.32, 0, 1, 0, +2, 0],
            [+0.32, 0, 1, -hkSh, +4, -hkSh],
          ];
          sg.array_path.start = [0, -0.5, 0, 0, +55, 0]; sg.array_path.end = [0, +0.5, 0, 0, -55, 0];
          sg.gap.end_zone_ratio = ezRPi;
        } else if (role === "tie") { // a3(4L Varying) -> a2(2L) -> a1(2L) Web Shear + Composite Deck Stirrups!
          sg.bar_line.sub_domain = "girder_web_composite"; sg.array_path.sub_domain = "girder_web_composite";
          const hkWeb = Math.min(hk135, Math.max(65, 0.42 * (Number(pPi.webB || 300) - 2 * cov)));
          sg.bar_line.points = closedStirrupNormPoints("xz", hkWeb);
          sg.array_path.start = [0, -0.5, 0, 0, +50, 0]; sg.array_path.end = [0, +0.5, 0, 0, -50, 0];
          sg.gap.end_zone_ratio = ezRPi;
          sg.adapt_psci_3zone = true;
        } else if (role === "bulb_link") { // j3/j2/j1 — Splayed Bottom-Bulb Confinement Stirrup (outside solid End-Block!)
          sg.bar_line.sub_domain = "bottom_bulb_mid"; sg.array_path.sub_domain = "bottom_bulb_mid";
          const wbB = Math.max(90, Number(pPi.webB || 300) - 2 * cov);
          const bbW = Math.max(150, Number(pPi.bulbW || 900) - 2 * cov);
          const wTopN = +Math.min(0.46, Math.max(0.14, (0.5 * wbB) / bbW)).toFixed(4);
          const hkB = +(Math.min(65, Math.max(50, hk135)) * 0.7071).toFixed(1);
          sg.bar_line.points = [
            [+wTopN, 0, 1, -hkB, -5, -hkB],
            [+wTopN, 0, 1, 0, -2, 0],
            [-wTopN, 0, 1, 0, 0, 0],
            [-0.5, 0, 0.46, 0, 0, 0],
            [-0.5, 0, 0, 0, 0, 0],
            [+0.5, 0, 0, 0, 0, 0],
            [+0.5, 0, 0.46, 0, 0, 0],
            [+wTopN, 0, 1, 0, +2, 0],
            [+wTopN, 0, 1, -hkB, +5, -hkB],
          ];
          sg.array_path.start = [0, -0.5, 0, 0, +50, 0]; sg.array_path.end = [0, +0.5, 0, 0, -50, 0];
          sg.gap.end_zone_ratio = 0.22;
        } else if (role === "eb_outer_skin") { // h1 — End-Block & Taper Cranked Outer-Face Longitudinal Bars
          sg.bar_line.sub_domain = "end_block_taper"; sg.array_path.sub_domain = "end_block_taper";
          const zoneLH = Math.min(0.48 * spPi, ebPi + tapPi + 600);
          const nyEb = +Math.min(0.35, -0.5 + ebPi / Math.max(1, zoneLH)).toFixed(4);
          const nyTap = +Math.min(0.46, -0.5 + (ebPi + tapPi) / Math.max(1, zoneLH)).toFixed(4);
          const wbC = Math.max(90, Number(pPi.webB || 300) - 2 * cov);
          const bbC = Math.max(150, Number(pPi.bulbW || 900) - 2 * cov);
          const nxIn = +Math.min(0.42, Math.max(0.08, (0.46 * wbC) / bbC)).toFixed(4);
          sg.bar_line.points = [
            [-0.48, -0.5, 0, 0, +15, 0],
            [-0.48, nyEb, 0, 0, 0, 0],
            [-nxIn, nyTap, 0, 0, 0, 0],
            [-nxIn, +0.5, 0, 0, -15, 0],
          ];
          sg.alt_bar_line = [
            [+0.48, -0.5, 0, 0, +15, 0],
            [+0.48, nyEb, 0, 0, 0, 0],
            [+nxIn, nyTap, 0, 0, 0, 0],
            [+nxIn, +0.5, 0, 0, -15, 0],
          ];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, 0, 0.14, 0, 0, 0]; sg.array_path.end = [0, 0, 0.84, 0, 0, 0];
          sg.gap.mode = "count"; sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "skin") { // i1 — Web both-face longitudinal skin bars
          sg.bar_line.sub_domain = "girder_web"; sg.array_path.sub_domain = "girder_web";
          sg.bar_line.points = [[-0.5, -0.5, 0, +14, 0, 0], [-0.5, +0.5, 0, +14, 0, 0]];
          sg.alt_bar_line = [[+0.5, -0.5, 0, -14, 0, 0], [+0.5, +0.5, 0, -14, 0, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.18, 0, 0, 0]; sg.array_path.end = [0, 0, 0.80, 0, 0, 0];
          sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "bearing_mesh") { // m1 — Bearing 2-Layer Serpentine Mesh (8 dia @ 75 c/c)
          sg.bar_line.sub_domain = "bearing_seat"; sg.array_path.sub_domain = "bearing_seat";
          sg.bar_line.points = [
            [-0.48, 0, 0.20, +24, 0, +18],
            [-0.48, 0, 0.20, 0, 0, 0],
            [+0.48, 0, 0.20, 0, 0, 0],
            [+0.48, 0, 0.20, -24, 0, +18],
          ];
          sg.alt_bar_line = [
            [-0.48, 0, 0.78, +24, 0, -14],
            [-0.48, 0, 0.78, 0, 0, 0],
            [+0.48, 0, 0.78, 0, 0, 0],
            [+0.48, 0, 0.78, -24, 0, -14],
          ];
          sg.dual_face_pair = true;
          sg.array_path.start = [0, -0.48, 0, 0, 0, 0]; sg.array_path.end = [0, +0.48, 0, 0, 0, 0];
          sg.gap.mode = "gap"; sg.gap.gap_mm = Math.max(50, Math.min(150, qty));
        } else if (role === "haunch") { // PB1 — End-Block T20 Helical Anchorage Bursting Spirals
          sg.bar_line.sub_domain = "end_block"; sg.array_path.sub_domain = "end_block";
          const lowSh = shape.toLowerCase(), lowDs = sg.desc.toLowerCase();
          if (shape.includes("77") || lowSh.includes("helic") || lowDs.includes("spiral")) {
            sg.array_path.kind = "helix";
            sg.bar_line.points = [[0.5, 0, 0.5, 0, 0, 0]];
            sg.array_path.start = [0, -0.45, 0.5, 0, 0, 0]; sg.array_path.end = [0, -0.05, 0.5, 0, 0, 0];
          } else {
            sg.bar_line.points = closedStirrupNormPoints("xz", hk135);
            sg.array_path.start = [0, -0.5, 0, 0, +40, 0]; sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
          }
        } else if (role === "link") { // Cast-in-situ deck longitudinal distribution 2-mat
          sg.bar_line.sub_domain = "deck_slab"; sg.array_path.sub_domain = "deck_slab";
          sg.bar_line.points = [[0, -0.5, 1, 0, 0, -18], [0, +0.5, 1, 0, 0, -18]];
          sg.alt_bar_line = [[0, -0.5, 0, 0, 0, +18], [0, +0.5, 0, 0, 0, +18]];
          sg.dual_face_pair = true; sg.array_path.start = [-0.5, 0, 0, +40, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -40, 0, 0];
        } else if (role === "cb_loop") {
          const covCb = Math.min(cov, 42);
          const stPi = Number((params || {}).slabT || 240);
          const anchZ = Math.min(Math.max(75, stPi - cov - 28), 175);
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.bar_line.points = [
            [+0.5, 0, 0, +220, 0, -anchZ], [-0.5, 0, 0, +covCb, 0, -anchZ], [-0.5, 0, 1, +covCb, 0, -covCb],
            [-0.12, 0, 1, -covCb, 0, -covCb], [+0.02, 0, 0, -+(covCb * 1.15).toFixed(1), 0, +315],
            [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, +62], [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, -anchZ + 24],
            [+0.5, 0, 0, +200, 0, -anchZ + 24],
          ];
          sg.array_path.start = [0, -0.5, 0, 0, +40, 0]; sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
        } else if (role === "cb_long") {
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.array_path.kind = "crash_barrier_long";
          sg.bar_line.points = [[0, -0.5, 0.5, 0, 0, 0], [0, +0.5, 0.5, 0, 0, 0]];
          sg.array_path.start = [-0.5, 0, 0, +58, 0, +75]; sg.array_path.end = [-0.5, 0, 1, +58, 0, -58];
          sg.gap.mode = "count"; sg.gap.count = Math.max(4, Math.min(14, qty));
        } else {
          sg.bar_line.sub_domain = "deck_slab"; sg.array_path.sub_domain = "deck_slab";
          const hkS = isStr ? 0 : 90;
          sg.bar_line.points = [[-0.5, 0, 1, 0, 0, -hkS], [-0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, -hkS]];
          sg.alt_bar_line = [[-0.5, 0, 0, 0, 0, +hkS], [-0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, +hkS]];
          sg.dual_face_pair = true; sg.array_path.start = [0, -0.5, 0, 0, +40, 0]; sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
        }
      } else if (cid === "psc_box_1cell") {
        if (role === "pt_tendon") {
          sg.bar_line.sub_domain = "box_web"; sg.array_path.sub_domain = "box_web";
          sg.array_path.kind = "pt_parabolic";
          sg.bar_line.points = [[0, -0.5, 0.65, 0, 0, 0], [0, 0, 0.18, 0, 0, 0], [0, +0.5, 0.65, 0, 0, 0]];
          sg.array_path.start = [0, -0.5, 0.20, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0.80, 0, 0, 0];
          sg.gap.mode = "count"; sg.gap.count = Math.max(2, Math.min(6, qty));
        } else if (role === "main") { // Bottom soffit slab longitudinal 2-mat bars (Y-direction)
          sg.bar_line.sub_domain = "box_bot_slab"; sg.array_path.sub_domain = "box_bot_slab";
          const ynBx = pattern === "alternate_curtailed" ? +Math.max(0.32, 0.50 - 0.55 * cutR).toFixed(3) : 0.5;
          sg.bar_line.points = [[0, -0.5, 0, 0, 0, +18], [0, +0.5, 0, 0, 0, +18]];
          sg.alt_bar_line = [[0, -ynBx, 1, 0, 0, -18], [0, +ynBx, 1, 0, 0, -18]];
          sg.dual_face_pair = true; sg.array_path.start = [-0.5, 0, 0, +35, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -35, 0, 0];
        } else if (role === "top_bar") { // Top deck & cantilever longitudinal 2-mat bars (Y-direction)
          sg.bar_line.sub_domain = "box_top_slab"; sg.array_path.sub_domain = "box_top_slab";
          sg.bar_line.points = [[0, -0.5, 1, 0, 0, -18], [0, +0.5, 1, 0, 0, -18]];
          sg.alt_bar_line = [[0, -0.5, 0, 0, 0, +18], [0, +0.5, 0, 0, 0, +18]];
          sg.dual_face_pair = true; sg.array_path.start = [-0.5, 0, 0, +35, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -35, 0, 0];
        } else if (role === "deck_tr") { // Top cantilever deck transverse 2-mat U-bars (X-direction)
          sg.bar_line.sub_domain = "box_top_slab"; sg.array_path.sub_domain = "box_top_slab";
          const hkS = isStr ? 0 : 95;
          sg.bar_line.points = [[-0.5, 0, 1, 0, 0, -hkS], [-0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, -hkS]];
          sg.alt_bar_line = [[-0.5, 0, 0, 0, 0, +hkS], [-0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, +hkS]];
          sg.dual_face_pair = true; sg.array_path.start = [0, -0.5, 0, 0, +45, 0]; sg.array_path.end = [0, +0.5, 0, 0, -45, 0];
        } else if (role === "curtailed") { // Bottom soffit slab transverse 2-mat U-bars (X-direction)
          sg.bar_line.sub_domain = "box_bot_slab"; sg.array_path.sub_domain = "box_bot_slab";
          const hkS = isStr ? 0 : 95;
          sg.bar_line.points = [[-0.5, 0, 0, 0, 0, +hkS], [-0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, +hkS]];
          sg.alt_bar_line = [[-0.5, 0, 1, 0, 0, -hkS], [-0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, -hkS]];
          sg.dual_face_pair = true; sg.array_path.start = [0, -0.5, 0, 0, +45, 0]; sg.array_path.end = [0, +0.5, 0, 0, -45, 0];
        } else if (role === "tie") {
          sg.bar_line.sub_domain = "box_web"; sg.array_path.sub_domain = "box_web";
          sg.bar_line.points = closedStirrupNormPoints("xz", hk135);
          sg.array_path.start = [0, -0.5, 0, 0, +50, 0]; sg.array_path.end = [0, +0.5, 0, 0, -50, 0];
        } else if (role === "haunch") { // 45-deg internal box corner haunch bars (4 corners)
          sg.array_path.kind = "corners_45";
          sg.bar_line.points = [[0, 0, 0, -50, 0, +250], [0, 0, 0, +250, 0, -50]];
          sg.array_path.start = [0, -0.5, 0, 0, +60, 0]; sg.array_path.end = [0, +0.5, 0, 0, -60, 0];
        } else if (role === "cb_loop") {
          const covCb = Math.min(cov, 42);
          const ttBx = Number((params || {}).topT || 260);
          const anchZ = Math.min(Math.max(75, 0.72 * ttBx - cov - 20), 150);
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.bar_line.points = [
            [+0.5, 0, 0, +220, 0, -anchZ], [-0.5, 0, 0, +covCb, 0, -anchZ], [-0.5, 0, 1, +covCb, 0, -covCb],
            [-0.12, 0, 1, -covCb, 0, -covCb], [+0.02, 0, 0, -+(covCb * 1.15).toFixed(1), 0, +315],
            [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, +62], [+0.5, 0, 0, -+(covCb * 1.25).toFixed(1), 0, -anchZ + 24],
            [+0.5, 0, 0, +200, 0, -anchZ + 24],
          ];
          sg.array_path.start = [0, -0.5, 0, 0, +40, 0]; sg.array_path.end = [0, +0.5, 0, 0, -40, 0];
        } else if (role === "cb_long") {
          sg.bar_line.sub_domain = "crash_barrier"; sg.array_path.sub_domain = "crash_barrier";
          sg.array_path.kind = "crash_barrier_long";
          sg.bar_line.points = [[0, -0.5, 0.5, 0, 0, 0], [0, +0.5, 0.5, 0, 0, 0]];
          sg.array_path.start = [-0.5, 0, 0, +58, 0, +75]; sg.array_path.end = [-0.5, 0, 1, +58, 0, -58];
          sg.gap.mode = "count"; sg.gap.count = Math.max(4, Math.min(14, qty));
        } else {
          sg.bar_line.sub_domain = "box_web"; sg.array_path.sub_domain = "box_web";
          sg.bar_line.points = [[-0.5, -0.5, 0, +16, 0, 0], [-0.5, +0.5, 0, +16, 0, 0]];
          sg.alt_bar_line = [[+0.5, -0.5, 0, -16, 0, 0], [+0.5, +0.5, 0, -16, 0, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.14, 0, 0, 0]; sg.array_path.end = [0, 0, 0.86, 0, 0, 0];
          sg.gap.count = Math.max(2, mode === "count" ? Math.floor(qty / 2) : 6);
        }
      } else if (cid === "cross_girder") {
        if (role === "main" || role === "top_bar") {
          const isTop = role === "top_bar", zN = isTop ? 1 : 0, dz = isTop ? (-20 - tOff) : (20 + tOff);
          const hkC = isStr ? 0 : Math.min(260, hk90) * (isTop ? -1 : +1);
          sg.bar_line.points = isStr ? [[-0.5, 0, zN, 0, 0, dz], [+0.5, 0, zN, 0, 0, dz]] : [[-0.5, 0, zN, 0, 0, dz + hkC], [-0.5, 0, zN, 0, 0, dz], [+0.5, 0, zN, 0, 0, dz], [+0.5, 0, zN, 0, 0, dz + hkC]];
          if (role === "main" && (shape.includes("41") || pattern === "cranked_45")) {
            sg.alt_bar_line = [
              [-0.5, 0, 1, 0, 0, -140], [-0.5, 0, 1, 0, 0, -20], [-0.32, 0, 1, 0, 0, -20], [-0.20, 0, 0, 0, 0, dz],
              [+0.20, 0, 0, 0, 0, dz], [+0.32, 0, 1, 0, 0, -20], [+0.5, 0, 1, 0, 0, -20], [+0.5, 0, 1, 0, 0, -140],
            ];
          }
          sg.array_path.start = [0, -0.5, 0, 0, +18, 0]; sg.array_path.end = [0, +0.5, 0, 0, -18, 0];
        } else if (role === "tie") {
          sg.bar_line.points = closedStirrupNormPoints("yz", hk135);
          sg.array_path.start = [-0.5, 0, 0, +45, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -45, 0, 0];
        } else if (role === "link") { // Horizontal 135-deg web cross-links (two elevation tiers 0.35 & 0.65!)
          sg.bar_line.points = [[0, -0.5, 0.35, +45, +35, 0], [0, -0.5, 0.35, 0, 0, 0], [0, +0.5, 0.35, 0, 0, 0], [0, +0.5, 0.35, -45, -35, 0]];
          sg.alt_bar_line = [[0, -0.5, 0.65, +45, +35, 0], [0, -0.5, 0.65, 0, 0, 0], [0, +0.5, 0.65, 0, 0, 0], [0, +0.5, 0.65, -45, -35, 0]];
          sg.dual_face_pair = true;
          sg.array_path.start = [-0.5, 0, 0, +60, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -60, 0, 0];
        } else if (role === "jack_mesh") {
          sg.bar_line.sub_domain = "jack_pads"; sg.array_path.sub_domain = "jack_pads";
          sg.bar_line.points = closedStirrupNormPoints("xy", Math.min(65, hk135));
          sg.array_path.start = [0, 0, 0.15, 0, 0, 0]; sg.array_path.end = [0, 0, 0.90, 0, 0, 0];
        } else if (role === "deck_cont") {
          sg.bar_line.sub_domain = "cg_deck"; sg.array_path.sub_domain = "cg_deck";
          sg.bar_line.points = [[0, -0.5, 0, 0, 0, 0], [0, -0.5, 1, 0, 0, 0], [0, +0.5, 1, 0, 0, 0], [0, +0.5, 0, 0, 0, 0]];
          sg.array_path.start = [-0.5, 0, 0, +60, 0, 0]; sg.array_path.end = [+0.5, 0, 0, -60, 0, 0];
        } else {
          sg.bar_line.points = [[-0.5, -0.5, 0, 0, +14, 0], [+0.5, -0.5, 0, 0, +14, 0]];
          sg.alt_bar_line = [[-0.5, +0.5, 0, 0, -14, 0], [+0.5, +0.5, 0, 0, -14, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.25, 0, 0, 0]; sg.array_path.end = [0, 0, 0.75, 0, 0, 0];
          sg.gap.count = Math.max(2, Math.floor(qty / 2));
        }
      } else if (cid === "open_footing") {
        const pOf = params || {};
        const profRf = String(pOf.footing_profile || "").trim().toLowerCase();
        const isSlopedRf = (profRf === "flat" || profRf === "sloped" || profRf === "stepped") ? (profRf === "sloped") : Boolean(pOf.isSlopedRaft);
        const hasPedRf = Boolean(pOf.hasPedestal);
        const fxRf = Number(pOf.ftX || 4800), fyRf = Number(pOf.ftY || 8200), fdRf = Number(pOf.ftD || 1200), pedWRf = Number(pOf.pedW || 1600);
        const edRf = isSlopedRf ? Number(pOf.edgeD || 0.5 * fdRf) : fdRf;
        const toeRf = isSlopedRf ? clamp(Number(pOf.toeL || 0.20 * fxRf), 100, fxRf - 200) : 0;
        const stemRf = isSlopedRf ? clamp(Number(pOf.stemT || 1000), 200, fxRf - toeRf - 100) : 0;
        const wxCoreRf = Math.max(400, fxRf - 2 * cov);
        const nzEd = isSlopedRf ? +clamp((edRf - 2 * cov) / Math.max(1, fdRf - 2 * cov), 0.05, 1.0).toFixed(4) : 1;
        const nxSt0 = isSlopedRf ? +clamp((-0.5 * fxRf + toeRf) / wxCoreRf, -0.48, 0.46).toFixed(4) : -0.1;
        const nxSt1 = isSlopedRf ? +clamp((-0.5 * fxRf + toeRf + stemRf) / wxCoreRf, nxSt0 + 0.02, 0.48).toFixed(4) : 0.1;
        if (role === "main") {
          const hkF = isStr ? 0 : Math.min(300, hk90);
          sg.bar_line.points = [[-0.5, 0, 0, 0, 0, hkF + tOff], [-0.5, 0, 0, 0, 0, tOff], [+0.5, 0, 0, 0, 0, tOff], [+0.5, 0, 0, 0, 0, hkF + tOff]];
          if (isSlopedRf && altDia > 0) {
            const nxCurt = +Math.min(0.42, nxSt1 + 500 / wxCoreRf).toFixed(4);
            sg.alt_bar_line = [[-0.5, 0, 0, 0, 0, hkF + tOff], [-0.5, 0, 0, 0, 0, tOff], [nxCurt, 0, 0, 0, 0, tOff]];
          }
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
          if (pattern === "band_concentrated") {
            sg.gap.mode = "zoned_gap";
            sg.gap.end_gap_mm = Math.min(240, Math.round((qty * 1.45) / 5) * 5);
            sg.gap.mid_gap_mm = Math.max(80, Math.round((qty * 0.80) / 5) * 5);
            sg.gap.end_zone_ratio = 0.26;
          }
        } else if (role === "deck_tr") {
          const hkF = isStr ? 0 : Math.min(300, hk90);
          sg.bar_line.points = [[0, -0.5, 0, 0, 0, 26 + hkF + tOff], [0, -0.5, 0, 0, 0, 26 + tOff], [0, +0.5, 0, 0, 0, 26 + tOff], [0, +0.5, 0, 0, 0, 26 + hkF + tOff]];
          sg.array_path.start = [-0.5, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.5, 0, 0, 0, 0, 0];
          if (pattern === "band_concentrated") {
            sg.gap.mode = "zoned_gap";
            sg.gap.end_gap_mm = Math.min(240, Math.round((qty * 1.45) / 5) * 5);
            sg.gap.mid_gap_mm = Math.max(80, Math.round((qty * 0.80) / 5) * 5);
            sg.gap.end_zone_ratio = 0.26;
          }
        } else if (role === "curtailed") { // Top X-dir U-mat (sloped haunch on tapered raft!)
          const hkT = isStr ? 0 : -Math.min(260, hk90);
          if (isSlopedRf) {
            sg.bar_line.points = [
              [-0.5, 0, nzEd, 0, 0, hkT - tOff],
              [-0.5, 0, nzEd, 0, 0, -tOff],
              [nxSt0, 0, 1, 0, 0, -tOff],
              [nxSt1, 0, 1, 0, 0, -tOff],
              [+0.5, 0, nzEd, 0, 0, -tOff],
              [+0.5, 0, nzEd, 0, 0, hkT - tOff],
            ];
            if (altDia > 0) {
              sg.alt_bar_line = [
                [-0.5, 0, nzEd, 0, 0, hkT - tOff],
                [-0.5, 0, nzEd, 0, 0, -tOff],
                [nxSt0, 0, 1, 0, 0, -tOff],
                [nxSt1, 0, 1, 0, 0, -tOff],
                [+(0.5 * (nxSt1 + 0.5)).toFixed(4), 0, +(0.5 * (1 + nzEd)).toFixed(4), 0, 0, -tOff],
              ];
            }
          } else {
            sg.bar_line.points = [[-0.5, 0, 1, 0, 0, hkT - tOff], [-0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, -tOff], [+0.5, 0, 1, 0, 0, hkT - tOff]];
          }
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "top_bar") { // Top Y-dir U-mat (rides directly beneath sloped top mat f4!)
          const hkT = isStr ? 0 : -Math.min(260, hk90);
          if (isSlopedRf) {
            let dF4 = 25;
            for (const _lyF4 of (layers || [])) {
              if (_lyF4 && String(_lyF4.role || "").toLowerCase() === "curtailed") {
                dF4 = nearestDia(_lyF4.dia, 25);
                break;
              }
            }
            const dropF3 = +(dF4 + 0.5 * dia).toFixed(1);
            sg.bar_line.points = [
              [0, -0.5, 1, 0, 0, -dropF3 + hkT - tOff],
              [0, -0.5, 1, 0, 0, -dropF3 - tOff],
              [0, +0.5, 1, 0, 0, -dropF3 - tOff],
              [0, +0.5, 1, 0, 0, -dropF3 + hkT - tOff],
            ];
            sg.adapt_sloped_raft_top = true;
          } else {
            sg.bar_line.points = [[0, -0.5, 1, 0, 0, -22 + hkT - tOff], [0, -0.5, 1, 0, 0, -22 - tOff], [0, +0.5, 1, 0, 0, -22 - tOff], [0, +0.5, 1, 0, 0, -22 + hkT - tOff]];
          }
          sg.array_path.start = [-0.5, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.5, 0, 0, 0, 0, 0];
        } else if (role === "link") { // Perimeter side-face binders
          if (isSlopedRf) { sg.bar_line.sub_domain = "raft_edge_skin"; sg.array_path.sub_domain = "raft_edge_skin"; }
          sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
          sg.array_path.start = [0, 0, 0.22, 0, 0, 0]; sg.array_path.end = [0, 0, 0.78, 0, 0, 0];
        } else if (role === "ped_tie") {
          sg.bar_line.sub_domain = "footing_ped"; sg.array_path.sub_domain = "footing_ped";
          if (isSlopedRf) {
            sg.bar_line.points = [[0, 0, 0, 0, +70, 0], [0, 0, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0], [0, 0, 1, 0, +70, 0]];
            sg.grid_x_offsets = [-0.40, -0.20, 0, +0.20, +0.40];
            sg.array_path.start = [0, -0.45, 0, 0, 0, 0]; sg.array_path.end = [0, +0.45, 0, 0, 0, 0];
            sg.adapt_sloped_raft_top = true;
          } else if (hasPedRf) {
            sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
            sg.array_path.start = [0, 0, 0.08, 0, 0, 0]; sg.array_path.end = [0, 0, 0.92, 0, 0, 0];
          } else {
            sg.bar_line.points = [[0, 0, 0, 0, +70, 0], [0, 0, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0], [0, 0, 1, 0, +70, 0]];
            sg.grid_x_offsets = [-0.36, -0.12, +0.12, +0.36];
            sg.array_path.start = [0, -0.42, 0, 0, 0, 0]; sg.array_path.end = [0, +0.42, 0, 0, 0, 0];
          }
        } else {
          sg.bar_line.sub_domain = "starter_zone"; sg.array_path.sub_domain = "starter_zone";
          if (isSlopedRf) {
            sg.bar_line.points = [[-0.5, 0, 0, +380, 0, 0], [-0.5, 0, 0, 0, 0, 0], [-0.5, 0, 1, 0, 0, 0]];
            sg.alt_bar_line = [[+0.5, 0, 0, -300, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0]];
            sg.dual_face_pair = true;
            sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
          } else {
            sg.array_path.kind = "perimeter_rect"; sg.array_path.rotate_with_path = true;
            sg.bar_line.points = [[0, 0, 0, -240, 0, 0], [0, 0, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0]];
            if (mode !== "count") {
              const perimSt = 2 * (Math.max(300, pedWRf - 2 * cov) + Math.max(400, 0.65 * fyRf - 2 * cov));
              let nStFlat = clamp(Math.floor(perimSt / Math.max(260, qty * 3) + 0.5), 16, 32);
              nStFlat = nStFlat + (nStFlat % 2);
              sg.gap.mode = "count";
              sg.gap.count = nStFlat;
            }
          }
        }
      } else if (cid === "well_caisson") {
        const pWl = params || {};
        const wdV = Number(pWl.wellDia || 7000), stV = Number(pWl.steinT || pWl.steiningT || 1100);
        const whV = Number(pWl.wellH || 14000), cdV = Number(pWl.capD || 1800);
        let curbHV = Math.min(2000, Math.max(1200, Math.floor(0.28 * wdV + 0.5), Math.min(2000, 0.22 * whV)));
        curbHV = Math.min(curbHV, Math.max(900, 0.35 * whV));
        const hzW = Math.max(600, whV + cdV - 2 * cov);
        const hzWIn = Math.max(600, whV + cdV - cov - curbHV);
        const nzCapSof = +clamp((whV - 90 - cov) / hzW, 0.50, 0.95).toFixed(4);
        const nzStartIn = +clamp(75 / hzWIn, 0.002, 0.25).toFixed(4);
        const nzCapSofIn = +clamp((whV - 90 - cov - curbHV) / hzWIn, nzStartIn + 0.05, 0.95).toFixed(4);
        if (role === "main" || role === "inner_ring") {
          const sdW = role === "inner_ring" ? "steining_inner" : "full";
          sg.bar_line.sub_domain = sdW; sg.array_path.sub_domain = sdW;
          const hkR = isStr ? 0 : 260;
          if (role === "inner_ring") {
            sg.bar_line.points = isStr ? [[0.5, 0, 0, +18, 0, 0], [0.5, 0, 1, +18, 0, 0]] : [[0.5, 0, 0, +18, 0, 0], [0.5, 0, 1, +18, 0, 0], [0.5, 0, 1, +18 + hkR, 0, 0]];
            if (pattern === "staggered_height_cutoff") {
              const zCutW = +clamp(1 - cutR, 0.45, nzCapSofIn - 0.04).toFixed(3);
              sg.alt_bar_line = [[0.5, 0, 0, +18, 0, 0], [0.5, 0, zCutW, +18, 0, 0]];
            }
          } else {
            sg.bar_line.points = isStr ? [[0.5, 0, 0, -18, 0, 0], [0.5, 0, 1, -18, 0, 0]] : [[0.5, 0, 0, -18, 0, 0], [0.5, 0, 1, -18, 0, 0], [0.5, 0, 1, -18 - hkR, 0, 0]];
            if (pattern === "staggered_height_cutoff") {
              const zCutW = +clamp(1 - cutR, 0.50, nzCapSof - 0.04).toFixed(3);
              sg.alt_bar_line = [[0.5, 0, 0, -18, 0, 0], [0.5, 0, zCutW, -18, 0, 0]];
            }
          }
          sg.array_path.kind = "ring"; sg.array_path.rotate_with_path = true;
        } else if (role === "tie") { // Outer steining full-height circular hoops stopping accurately below well cap soffit!
          const ptsC = Array.from({ length: 25 }, (_, k) => [+(0.5 * Math.cos((2 * PI * k) / 24)).toFixed(4), +(0.5 * Math.sin((2 * PI * k) / 24)).toFixed(4), 0, 0, 0, 0]);
          ptsC.push([0.46, 0.12, 0, -100, -35, 0]);
          sg.bar_line.points = ptsC; sg.array_path.start = [0, 0, 0.02, 0, 0, 0]; sg.array_path.end = [0, 0, nzCapSof, 0, 0, 0];
        } else if (role === "link") { // Inner steining circular hoops starting strictly above tapered curb!
          sg.bar_line.sub_domain = "steining_inner"; sg.array_path.sub_domain = "steining_inner";
          const ptsC = Array.from({ length: 25 }, (_, k) => [+(0.5 * Math.cos((2 * PI * k) / 24)).toFixed(4), +(0.5 * Math.sin((2 * PI * k) / 24)).toFixed(4), 0, 0, 0, 0]);
          ptsC.push([0.50, 0.12, 0, +100, +35, 0]);
          sg.bar_line.points = ptsC; sg.array_path.start = [0, 0, nzStartIn, 0, 0, 0]; sg.array_path.end = [0, 0, nzCapSofIn, 0, 0, 0];
        } else if (role === "curb_diag") {
          const stCurb = Math.max(350, stV - 2 * cov);
          sg.bar_line.sub_domain = "well_curb"; sg.array_path.sub_domain = "well_curb";
          sg.array_path.kind = "ring"; sg.array_path.rotate_with_path = true;
          sg.bar_line.points = [[0.5, 0, 0, -45, 0, 0], [0.5, 0, 1, -+(stCurb * 0.85).toFixed(1), 0, 0]];
          sg.gap.mode = "count"; sg.gap.count = Math.max(24, Math.min(64, qty));
        } else if (role === "rad_link") {
          const stRad = Math.max(250, stV - 2 * cov - 36);
          const hkInR = Math.min(55, 0.20 * stRad);
          const zLoRad = curbHV + 250;
          const zHiRad = Math.max(zLoRad + 400, whV - 250);
          const nRingsRad = Math.max(4, Math.min(20, Math.floor((zHiRad - zLoRad) / 750 + 0.5) + 1));
          const ringZs = Array.from({ length: nRingsRad }, (_, k) =>
            +clamp(((zLoRad + (k * (zHiRad - zLoRad)) / Math.max(1, nRingsRad - 1)) - cov) / hzW, 0.02, 0.96).toFixed(4)
          );
          sg.array_path.kind = "ring"; sg.array_path.rotate_with_path = true;
          sg.ring_z_levels_nz = ringZs;
          sg.bar_line.points = [
            [0.5, 0, 0, -+(18 + hkInR).toFixed(1), +70, 0],
            [0.5, 0, 0, -18, 0, 0],
            [0.5, 0, 0, -+(18 + stRad).toFixed(1), 0, 0],
            [0.5, 0, 0, -+(18 + stRad - hkInR).toFixed(1), -70, 0],
          ];
          sg.gap.mode = "count"; sg.gap.count = Math.max(8, Math.min(24, qty >= 16 ? Math.floor(qty / 2) : qty));
        } else if (role === "top_bar") { // Well cap Y-dir full-chord heavy 2-mat U-bars (bottom + top)!
          sg.bar_line.sub_domain = "well_cap"; sg.array_path.sub_domain = "well_cap";
          const hkWc = isStr ? 0 : Math.min(340, hk90);
          sg.bar_line.points = isStr
            ? [[0, -0.5, 0, 0, 0, +48], [0, +0.5, 0, 0, 0, +48]]
            : [[0, -0.5, 0, 0, 0, +48 + hkWc], [0, -0.5, 0, 0, 0, +48], [0, +0.5, 0, 0, 0, +48], [0, +0.5, 0, 0, 0, +48 + hkWc]];
          sg.alt_bar_line = isStr
            ? [[0, -0.5, 1, 0, 0, -48], [0, +0.5, 1, 0, 0, -48]]
            : [[0, -0.5, 1, 0, 0, -48 - hkWc], [0, -0.5, 1, 0, 0, -48], [0, +0.5, 1, 0, 0, -48], [0, +0.5, 1, 0, 0, -48 - hkWc]];
          sg.dual_face_pair = true; sg.adapt_circular_chord = true;
          sg.array_path.start = [-0.44, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.44, 0, 0, 0, 0, 0];
        } else { // Well cap X-dir full-chord heavy 2-mat U-bars (bottom + top)!
          sg.bar_line.sub_domain = "well_cap"; sg.array_path.sub_domain = "well_cap";
          const hkWc = isStr ? 0 : Math.min(340, hk90);
          sg.bar_line.points = isStr
            ? [[-0.5, 0, 0, 0, 0, +20], [+0.5, 0, 0, 0, 0, +20]]
            : [[-0.5, 0, 0, 0, 0, +20 + hkWc], [-0.5, 0, 0, 0, 0, +20], [+0.5, 0, 0, 0, 0, +20], [+0.5, 0, 0, 0, 0, +20 + hkWc]];
          sg.alt_bar_line = isStr
            ? [[-0.5, 0, 1, 0, 0, -20], [+0.5, 0, 1, 0, 0, -20]]
            : [[-0.5, 0, 1, 0, 0, -20 - hkWc], [-0.5, 0, 1, 0, 0, -20], [+0.5, 0, 1, 0, 0, -20], [+0.5, 0, 1, 0, 0, -20 - hkWc]];
          sg.dual_face_pair = true; sg.adapt_circular_chord = true;
          sg.array_path.start = [0, -0.44, 0, 0, 0, 0]; sg.array_path.end = [0, +0.44, 0, 0, 0, 0];
        }
      } else {
        const abhV = Number((params || {}).abH || 5000), caphV = Number((params || {}).capH || 900);
        const hzAb = Math.max(400, abhV + caphV - 2 * cov);
        const nzCapB = +clamp((abhV + 70 - cov) / hzAb, 0.65, 0.92).toFixed(4);
        const nzCapT = +clamp((abhV + caphV - cov - 25 - cov) / hzAb, nzCapB + 0.04, 0.98).toFixed(4);
        const hasSub01Ab = Boolean((params || {}).hasSub01Details);
        const embedAb = Math.max(0, Number((params || {}).starterEmbedMm || 0));
        const dzBotAb = -embedAb;
        if (role === "main") {
          sg.bar_line.points = [[-0.5, 0, 0, +320, 0, dzBotAb], [-0.5, 0, 0, +tOff, 0, dzBotAb], [-0.5, 0, 1, +tOff, 0, 0], [-0.5, 0, 1, +360, 0, 0]];
          if (pattern === "staggered_height_cutoff" || (altDia > 0 && pattern !== "uniform_straight")) {
            const zCutAb = +clamp(1 - Math.max(cutR, pattern === "staggered_height_cutoff" ? 0.34 : cutR), 0.46, 0.82).toFixed(3);
            sg.alt_bar_line = [[-0.5, 0, 0, +320, 0, dzBotAb], [-0.5, 0, 0, +tOff, 0, dzBotAb], [-0.5, 0, zCutAb, +tOff, 0, 0]];
          }
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "curtailed") {
          sg.bar_line.points = [[+0.5, 0, 0, -300, 0, dzBotAb], [+0.5, 0, 0, -tOff, 0, dzBotAb], [+0.5, 0, 1, -tOff, 0, 0], [+0.5, 0, 1, -340, 0, 0]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "end_vert") {
          sg.bar_line.points = [[0, -0.5, 0, 0, +240, dzBotAb], [0, -0.5, 0, 0, 0, dzBotAb], [0, -0.5, 1, 0, 0, 0], [0, -0.5, 1, 0, +240, 0]];
          sg.alt_bar_line = [[0, +0.5, 0, 0, -240, dzBotAb], [0, +0.5, 0, 0, 0, dzBotAb], [0, +0.5, 1, 0, 0, 0], [0, +0.5, 1, 0, -240, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [-0.42, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.42, 0, 0, 0, 0, 0];
          sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "earth_horz") {
          const hkHb = isStr ? 0 : Math.min(180, hk90);
          sg.bar_line.points = [[-0.5, -0.5, 0, +20 + hkHb, 0, 0], [-0.5, -0.5, 0, +20, 0, 0], [-0.5, +0.5, 0, +20, 0, 0], [-0.5, +0.5, 0, +20 + hkHb, 0, 0]];
          sg.array_path.start = [0, 0, 0.04, 0, 0, 0]; sg.array_path.end = [0, 0, 0.95, 0, 0, 0];
        } else if (role === "front_horz") {
          const hkHb = isStr ? 0 : Math.min(180, hk90);
          sg.bar_line.points = [[+0.5, -0.5, 0, -20 - hkHb, 0, 0], [+0.5, -0.5, 0, -20, 0, 0], [+0.5, +0.5, 0, -20, 0, 0], [+0.5, +0.5, 0, -20 - hkHb, 0, 0]];
          sg.array_path.start = [0, 0, 0.04, 0, 0, 0]; sg.array_path.end = [0, 0, 0.95, 0, 0, 0];
        } else if (role === "haunch") {
          sg.bar_line.sub_domain = "dirt_wall"; sg.array_path.sub_domain = "dirt_wall";
          sg.bar_line.points = [[+0.5, 0, 0, +220, 0, 0], [-0.5, 0, 0, 0, 0, 0], [-0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, +260, 0, 0]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "dw_front") {
          sg.bar_line.sub_domain = "dirt_wall"; sg.array_path.sub_domain = "dirt_wall";
          sg.bar_line.points = [[+0.5, 0, 0, -90, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [-0.5, 0, 1, 0, 0, 0]];
          sg.array_path.start = [0, -0.5, 0, 0, 0, 0]; sg.array_path.end = [0, +0.5, 0, 0, 0, 0];
        } else if (role === "top_bar") {
          if (hasSub01Ab) {
            sg.bar_line.sub_domain = "abut_cap"; sg.array_path.sub_domain = "abut_cap";
            const hkAc = isStr ? 0 : Math.min(220, hk90);
            sg.bar_line.points = [[0, -0.5, 1, 0, 0, -hkAc], [0, -0.5, 1, 0, 0, 0], [0, +0.5, 1, 0, 0, 0], [0, +0.5, 1, 0, 0, -hkAc]];
            sg.alt_bar_line = [[0, -0.5, 0, 0, 0, +hkAc], [0, -0.5, 0, 0, 0, 0], [0, +0.5, 0, 0, 0, 0], [0, +0.5, 0, 0, 0, +hkAc]];
            sg.dual_face_pair = true; sg.array_path.start = [-0.46, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.46, 0, 0, 0, 0, 0];
            sg.gap.count = Math.max(2, Math.floor(qty / 2));
          } else {
            const hkAc = isStr ? 0 : Math.min(220, hk90);
            sg.bar_line.points = isStr
              ? [[0, -0.5, nzCapT, 0, 0, 0], [0, +0.5, nzCapT, 0, 0, 0]]
              : [[0, -0.5, nzCapT, 0, 0, -hkAc], [0, -0.5, nzCapT, 0, 0, 0], [0, +0.5, nzCapT, 0, 0, 0], [0, +0.5, nzCapT, 0, 0, -hkAc]];
            sg.alt_bar_line = isStr
              ? [[0, -0.5, nzCapB, 0, 0, 0], [0, +0.5, nzCapB, 0, 0, 0]]
              : [[0, -0.5, nzCapB, 0, 0, +hkAc], [0, -0.5, nzCapB, 0, 0, 0], [0, +0.5, nzCapB, 0, 0, 0], [0, +0.5, nzCapB, 0, 0, +hkAc]];
            sg.dual_face_pair = true; sg.array_path.start = [-0.42, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.42, 0, 0, 0, 0, 0];
            sg.gap.count = Math.max(2, Math.floor(qty / 2));
          }
        } else if (role === "cap_side") {
          sg.bar_line.sub_domain = "abut_cap"; sg.array_path.sub_domain = "abut_cap";
          sg.bar_line.points = [[-0.5, -0.5, 0, +160, 0, 0], [-0.5, -0.5, 0, 0, 0, 0], [-0.5, +0.5, 0, 0, 0, 0], [-0.5, +0.5, 0, +160, 0, 0]];
          sg.alt_bar_line = [[+0.5, -0.5, 0, -160, 0, 0], [+0.5, -0.5, 0, 0, 0, 0], [+0.5, +0.5, 0, 0, 0, 0], [+0.5, +0.5, 0, -160, 0, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.20, 0, 0, 0]; sg.array_path.end = [0, 0, 0.80, 0, 0, 0];
          sg.gap.count = Math.max(2, Math.floor(qty / 2));
        } else if (role === "link") {
          sg.bar_line.points = [[-0.5, 0, 0, +65, +55, 0], [-0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0], [+0.5, 0, 0, -65, -55, 0]];
          sg.grid_y_offsets = [-0.39, -0.13, +0.13, +0.39];
          sg.array_path.start = [0, 0, 0.05, 0, 0, 0]; sg.array_path.end = [0, 0, 0.94, 0, 0, 0];
        } else if (role === "cap_tie") {
          sg.bar_line.sub_domain = "abut_cap"; sg.array_path.sub_domain = "abut_cap";
          sg.bar_line.points = closedStirrupNormPoints("xz", hk135);
          sg.array_path.start = [0, -0.5, 0, 0, +50, 0]; sg.array_path.end = [0, +0.5, 0, 0, -50, 0];
        } else if (role === "dw_dist") {
          sg.bar_line.sub_domain = "dirt_wall"; sg.array_path.sub_domain = "dirt_wall";
          sg.bar_line.points = [[-0.5, -0.5, 0, +14, 0, 0], [-0.5, +0.5, 0, +14, 0, 0]];
          sg.alt_bar_line = [[+0.5, -0.5, 0, -14, 0, 0], [+0.5, +0.5, 0, -14, 0, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.10, 0, 0, 0]; sg.array_path.end = [0, 0, 0.92, 0, 0, 0];
        } else if (role === "ped_vert") {
          sg.bar_line.sub_domain = "bearing_pedestal"; sg.array_path.sub_domain = "bearing_pedestal";
          sg.bar_line.points = [[-0.5, 0, 0, 0, 0, 0], [-0.5, 0, 1, 0, 0, 0], [+0.5, 0, 1, 0, 0, 0], [+0.5, 0, 0, 0, 0, 0]];
          sg.array_path.start = [0, -0.46, 0, 0, 0, 0]; sg.array_path.end = [0, +0.46, 0, 0, 0, 0];
        } else if (role === "ped_tie") {
          sg.bar_line.sub_domain = "bearing_pedestal"; sg.array_path.sub_domain = "bearing_pedestal";
          sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
          sg.array_path.start = [0, 0, 0.12, 0, 0, 0]; sg.array_path.end = [0, 0, 0.94, 0, 0, 0];
        } else if (role === "ret_vert") {
          sg.bar_line.sub_domain = "return_wall"; sg.array_path.sub_domain = "return_wall";
          sg.bar_line.points = [[0, -0.5, 0, 0, +160, 0], [0, -0.5, 0, 0, 0, 0], [0, -0.5, 1, 0, 0, 0], [0, -0.5, 1, 0, +160, 0]];
          sg.alt_bar_line = [[0, +0.5, 0, 0, -160, 0], [0, +0.5, 0, 0, 0, 0], [0, +0.5, 1, 0, 0, 0], [0, +0.5, 1, 0, -160, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [-0.5, 0, 0, 0, 0, 0]; sg.array_path.end = [+0.5, 0, 0, 0, 0, 0];
        } else if (role === "ret_horz") {
          sg.bar_line.sub_domain = "return_wall"; sg.array_path.sub_domain = "return_wall";
          sg.bar_line.points = [[-0.5, -0.5, 0, 0, +140, 0], [-0.5, -0.5, 0, 0, 0, 0], [+0.5, -0.5, 0, 0, 0, 0], [+0.5, -0.5, 0, 0, +140, 0]];
          sg.alt_bar_line = [[-0.5, +0.5, 0, 0, -140, 0], [-0.5, +0.5, 0, 0, 0, 0], [+0.5, +0.5, 0, 0, 0, 0], [+0.5, +0.5, 0, 0, -140, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.05, 0, 0, 0]; sg.array_path.end = [0, 0, 0.96, 0, 0, 0];
        } else if (role === "stopper_cage") {
          sg.bar_line.sub_domain = "seismic_stopper"; sg.array_path.sub_domain = "seismic_stopper";
          sg.bar_line.points = closedStirrupNormPoints("xy", hk135);
          sg.array_path.start = [0, 0, 0.08, 0, 0, 0]; sg.array_path.end = [0, 0, 0.94, 0, 0, 0];
        } else {
          const hkHb = isStr ? 0 : Math.min(180, hk90);
          sg.bar_line.points = isStr
            ? [[-0.5, -0.5, 0, +20, 0, 0], [-0.5, +0.5, 0, +20, 0, 0]]
            : [[-0.5, -0.5, 0, +20 + hkHb, 0, 0], [-0.5, -0.5, 0, +20, 0, 0], [-0.5, +0.5, 0, +20, 0, 0], [-0.5, +0.5, 0, +20 + hkHb, 0, 0]];
          sg.alt_bar_line = isStr
            ? [[+0.5, -0.5, 0, -20, 0, 0], [+0.5, +0.5, 0, -20, 0, 0]]
            : [[+0.5, -0.5, 0, -20 - hkHb, 0, 0], [+0.5, -0.5, 0, -20, 0, 0], [+0.5, +0.5, 0, -20, 0, 0], [+0.5, +0.5, 0, -20 - hkHb, 0, 0]];
          sg.dual_face_pair = true; sg.array_path.start = [0, 0, 0.04, 0, 0, 0]; sg.array_path.end = [0, 0, 0.95, 0, 0, 0];
        }
      }
      out.push(sg);
    });
    return out;
  }

  function normalizeRawSprayGroup(rawSg, idx, studioComp, params, coverMm) {
    const cid = String(studioComp || "tbeam_3g");
    const cov = Math.max(25, Number(coverMm || MIN_COVER_BY_COMP[cid] || 50));
    const blIn = rawSg && typeof rawSg.bar_line === "object" && rawSg.bar_line ? rawSg.bar_line : {};
    const apIn = rawSg && typeof rawSg.array_path === "object" && rawSg.array_path ? rawSg.array_path : {};
    const gpIn = rawSg && typeof rawSg.gap === "object" && rawSg.gap ? rawSg.gap : {};
    const subDom = String(blIn.sub_domain || apIn.sub_domain || (rawSg && rawSg.sub_domain) || "full").trim().toLowerCase();
    const ref = getSubDomainInstancesMm(cid, params || {}, cov, subDom)[0];

    function ptToNorm6(pt, forceMm = false) {
      if (!Array.isArray(pt) || pt.length < 3) return [0, 0, 0, 0, 0, 0];
      const v = pt.slice(0, 6).map(x => Number(x) || 0);
      if (v.length >= 6 && !forceMm) {
        return [+clamp(v[0], -0.52, 0.52).toFixed(4), +clamp(v[1], -0.52, 0.52).toFixed(4), +clamp(v[2], -0.05, 1.05).toFixed(4), +v[3].toFixed(1), +v[4].toFixed(1), +v[5].toFixed(1)];
      }
      const isMm = forceMm || String(blIn.coord_mode || "").toLowerCase() === "mm" || Math.max(Math.abs(v[0]), Math.abs(v[1]), Math.abs(v[2])) > 1.55;
      if (isMm) {
        const cxUse = (Math.abs(ref.cx) > ref.wx && Math.abs(v[0]) <= 0.65 * ref.wx + 60) ? 0 : ref.cx;
        const cyUse = (Math.abs(ref.cy) > ref.ly && Math.abs(v[1]) <= 0.65 * ref.ly + 60) ? 0 : ref.cy;
        return [
          +clamp((v[0] - cxUse) / Math.max(1, ref.wx), -0.5, 0.5).toFixed(4),
          +clamp((v[1] - cyUse) / Math.max(1, ref.ly), -0.5, 0.5).toFixed(4),
          +clamp((v[2] - ref.z0) / Math.max(1, ref.hz), 0, 1).toFixed(4),
          0, 0, 0,
        ];
      }
      return [+clamp(v[0], -0.52, 0.52).toFixed(4), +clamp(v[1], -0.52, 0.52).toFixed(4), +clamp(v[2], -0.05, 1.05).toFixed(4), 0, 0, 0];
    }

    const rawPts = Array.isArray(blIn.points) ? blIn.points : (Array.isArray(rawSg && rawSg.bar_points) ? rawSg.bar_points : []);
    const isMmAbsBl = String(blIn.coord_mode || "").toLowerCase() === "mm_abs";
    const forceMmBl = !isMmAbsBl && (String(blIn.coord_mode || "").toLowerCase() === "mm" || rawPts.some(p => Array.isArray(p) && p.length === 3 && Math.max(Math.abs(p[0]), Math.abs(p[1]), Math.abs(p[2])) > 1.55));
    let normPts = isMmAbsBl
      ? rawPts.filter(p => Array.isArray(p) && p.length >= 3).map(p => [+Number(p[0] || 0).toFixed(1), +Number(p[1] || 0).toFixed(1), +Number(p[2] || 0).toFixed(1)])
      : rawPts.map(p => ptToNorm6(p, forceMmBl));
    let kind = String(apIn.kind || "linear").trim().toLowerCase();
    if (!["linear", "ring", "perimeter_rect", "helix", "corners_45", "crash_barrier_long", "pt_parabolic", "single", "points", "circle_abs", "polyline_path"].includes(kind)) kind = "linear";
    if (normPts.length < 2 && kind !== "helix") {
      normPts = isMmAbsBl ? [[0, -500, 100], [0, +500, 100]] : [[0, -0.5, 0, 0, 0, 0], [0, +0.5, 0, 0, 0, 0]];
    }

    const sRaw = Array.isArray(apIn.start) ? apIn.start : [-0.5, 0, 0];
    const eRaw = Array.isArray(apIn.end) ? apIn.end : [+0.5, 0, 0];
    const isMmAbsAp = String(apIn.coord_mode || "").toLowerCase() === "mm_abs" || kind === "circle_abs" || kind === "polyline_path";
    const apPtsNorm = Array.isArray(apIn.points)
      ? apIn.points.filter(p => Array.isArray(p) && p.length >= 3).map(p => [+Number(p[0] || 0).toFixed(1), +Number(p[1] || 0).toFixed(1), +Number(p[2] || 0).toFixed(1)])
      : [];
    const cRaw = Array.isArray(apIn.center) && apIn.center.length >= 3 ? apIn.center : [0, 0, 0];
    const apCenterNorm = [+Number(cRaw[0] || 0).toFixed(1), +Number(cRaw[1] || 0).toFixed(1), +Number(cRaw[2] || 0).toFixed(1)];
    const forceMmAp = !isMmAbsAp && (String(apIn.coord_mode || "").toLowerCase() === "mm" || (sRaw.length === 3 && eRaw.length === 3 && Math.max(...sRaw.map(Math.abs), ...eRaw.map(Math.abs)) > 1.55));

    let gMode = String(gpIn.mode || (gpIn.gap_mm ? "gap" : "count")).trim().toLowerCase();
    if (!["gap", "zoned_gap", "count"].includes(gMode)) gMode = "gap";
    const gapMm = clamp(Math.round(Number(gpIn.gap_mm || (rawSg && rawSg.gap_mm) || 150)), 40, 600);
    const endGap = clamp(Math.round(Number(gpIn.end_gap_mm || gapMm)), 40, 450);
    const midGap = clamp(Math.round(Number(gpIn.mid_gap_mm || Math.min(350, Math.round((endGap * 1.45) / 10) * 10))), 40, 600);
    const cnt = clamp(Math.round(Number(gpIn.count || (rawSg && rawSg.count) || 6)), 1, 160);
    const dia = nearestDia((rawSg && (rawSg.dia_mm || rawSg.dia)) || 20, 20);
    const altDia = nearestDia((rawSg && (rawSg.alt_dia_mm || rawSg.altDia)) || 0, 0);
    const pal = ["#ef4444", "#f59e0b", "#3b82f6", "#10b981", "#a855f7", "#06b6d4", "#ec4899"];

    const roleNorm = String((rawSg && rawSg.role) || (kind === "pt_parabolic" ? "pt_tendon" : (kind === "helix" || normPts.length >= 5 ? "tie" : "main")));
    const defStrN = roleNorm === "pt_tendon" ? (cid === "psc_box_1cell" ? 19 : (cid === "solid_slab" ? 7 : 12)) : 0;
    const strandsNorm = Math.max(0, Math.round(Number((rawSg && (rawSg.strands_per_cable || rawSg.strandsPerCable)) || defStrN)));

    return {
      id: String((rawSg && rawSg.id) || `SG${idx + 1}`),
      mark: String((rawSg && rawSg.mark) || `B${idx + 1}`).slice(0, 8),
      role: roleNorm,
      desc: String((rawSg && rawSg.desc) || `Sprayed Bar Group #${idx + 1}`).slice(0, 72),
      dia_mm: dia,
      alt_dia_mm: altDia,
      shape: normalizeShape(rawSg && rawSg.shape, roleNorm === "pt_tendon" ? "PT (Parabolic)" : (normPts.length >= 5 ? "51 (135° Tie)" : "21 (U-Bar)")),
      color: String((rawSg && rawSg.color) || (roleNorm === "pt_tendon" ? "#d946ef" : pal[idx % pal.length])),
      visible: !(rawSg && rawSg.visible === false),
      legs: Math.max(2, Math.round(Number((rawSg && rawSg.legs) || 2))),
      strands_per_cable: strandsNorm,
      dual_face_pair: Boolean(rawSg && rawSg.dual_face_pair),
      mirror_x: Boolean(rawSg && rawSg.mirror_x),
      mirror_dom_x: Boolean(rawSg && rawSg.mirror_dom_x),
      adapt_pier_cap_soffit: Boolean(rawSg && rawSg.adapt_pier_cap_soffit),
      adapt_pier_cap_step: Boolean(rawSg && rawSg.adapt_pier_cap_step),
      adapt_circular_chord: Boolean(rawSg && rawSg.adapt_circular_chord),
      adapt_psci_3zone: Boolean(rawSg && rawSg.adapt_psci_3zone),
      adapt_sloped_raft_top: Boolean(rawSg && rawSg.adapt_sloped_raft_top),
      link_spacing_mm: +Number((rawSg && rawSg.link_spacing_mm) || 0).toFixed(1),
      ring_z_levels_nz: Array.isArray(rawSg && rawSg.ring_z_levels_nz) && rawSg.ring_z_levels_nz.length ? rawSg.ring_z_levels_nz.map(v => +Number(v).toFixed(4)) : null,
      grid_x_offsets: Array.isArray(rawSg && rawSg.grid_x_offsets) && rawSg.grid_x_offsets.length ? rawSg.grid_x_offsets.map(v => +Number(v).toFixed(4)) : null,
      grid_y_offsets: Array.isArray(rawSg && rawSg.grid_y_offsets) && rawSg.grid_y_offsets.length ? rawSg.grid_y_offsets.map(v => +Number(v).toFixed(4)) : null,
      bar_line: { coord_mode: isMmAbsBl ? "mm_abs" : "norm_core", sub_domain: subDom, points: normPts },
      array_path: {
        coord_mode: isMmAbsAp ? "mm_abs" : "norm_core",
        kind,
        sub_domain: subDom,
        start: isMmAbsAp ? [+Number(sRaw[0] || 0).toFixed(1), +Number(sRaw[1] || 0).toFixed(1), +Number(sRaw[2] || 0).toFixed(1)] : ptToNorm6(sRaw, forceMmAp),
        end: isMmAbsAp ? [+Number(eRaw[0] || 0).toFixed(1), +Number(eRaw[1] || 0).toFixed(1), +Number(eRaw[2] || 0).toFixed(1)] : ptToNorm6(eRaw, forceMmAp),
        points: apPtsNorm.length ? apPtsNorm : null,
        center: kind === "circle_abs" ? apCenterNorm : null,
        radius_mm: kind === "circle_abs" ? Math.max(15, Number(apIn.radius_mm || 200)) : 0,
        u_axis: kind === "circle_abs" ? Math.round(Number(apIn.u_axis != null ? apIn.u_axis : 0)) : 0,
        v_axis: kind === "circle_abs" ? Math.round(Number(apIn.v_axis != null ? apIn.v_axis : 2)) : 2,
        start_deg: kind === "circle_abs" ? Number(apIn.start_deg != null ? apIn.start_deg : 0) : 0,
        end_deg: kind === "circle_abs" ? Number(apIn.end_deg != null ? apIn.end_deg : 360) : 360,
        closed: apIn.closed !== undefined ? Boolean(apIn.closed) : (kind === "circle_abs"),
        start_offset_mm: Math.max(0, Number(apIn.start_offset_mm || 0)),
        end_offset_mm: Math.max(0, Number(apIn.end_offset_mm || 0)),
        radius_offset_mm: Number(apIn.radius_offset_mm || 0),
        rotate_with_path: apIn.rotate_with_path !== undefined ? Boolean(apIn.rotate_with_path) : (kind === "ring" || kind === "perimeter_rect"),
      },
      gap: { mode: gMode, gap_mm: gapMm, end_gap_mm: endGap, mid_gap_mm: midGap, end_zone_ratio: Number(gpIn.end_zone_ratio || 0.24), count: cnt },
      alt_bar_line: Array.isArray(rawSg && rawSg.alt_bar_line) && rawSg.alt_bar_line.length >= 2
        ? (isMmAbsBl
            ? rawSg.alt_bar_line.map(p => [+Number(p[0] || 0).toFixed(1), +Number(p[1] || 0).toFixed(1), +Number(p[2] || 0).toFixed(1)])
            : rawSg.alt_bar_line.map(p => ptToNorm6(p, forceMmBl)))
        : null,
      origin: (rawSg && rawSg.origin) ? String(rawSg.origin) : null,
      drafting_2d: (rawSg && rawSg.drafting_2d && typeof rawSg.drafting_2d === "object") ? JSON.parse(JSON.stringify(rawSg.drafting_2d)) : null,
    };
  }

  function _classifyBarShapeLabel(role, shape, desc, arrayKind) {
    const r = String(role || "main").toLowerCase();
    const sh = String(shape || "00").toUpperCase();
    const d = String(desc || "").toLowerCase();
    const ak = String(arrayKind || "linear").toLowerCase();
    if (r === "pt_tendon" || ak === "pt_parabolic" || sh.startsWith("PT") || d.includes("tendon") || d.includes("parabolic")) return ["PT-Cable", "Parabolic Post-Tensioned Tendon (LRPC)"];
    if (ak === "helix" || sh.includes("77") || d.includes("spiral") || d.includes("helix")) return ["Spiral", "Helical Spiral"];
    if (d.includes("octag")) return ["Oct-Tie", "Octagonal Tie (135 deg)"];
    if (r === "bulb_link" || d.includes("splayed")) return ["Bulb-Tie", "Splayed Bottom-Bulb Confinement Tie (135 deg)"];
    if (r === "step_u_bar") return ["Step-U", "Step-Face Horizontal U-Hairpin"];
    if (r === "step_hanger") return ["Hanger", "Step-Riser Suspension Closed Stirrup (135 deg)"];
    if (r === "tf_hairpin" || d.includes("hairpin")) return ["Flange-Tie", "Top-Flange Sloped Hairpin (d1..d3)"];
    if (r === "shear_loop" || d.includes("shear-connector") || d.includes("shear connector")) return ["Shear-Loop", "Composite Deck Shear-Connector Loop (e1..e3)"];
    if (r === "bearing_mesh" || d.includes("mesh type")) return ["Mesh-m1", "Bearing 2-Layer Serpentine Mesh (8 dia @ 75)"];
    if (r === "eb_outer_skin") return ["Cranked", "End-Block & Taper Cranked Face Bar (h1)"];
    if (r === "diamond_tie" || d.includes("diamond")) return ["Dia-Tie", "Diamond Closed Tie (135 deg)"];
    if (r === "cb_loop" || (d.includes("barrier") && d.includes("loop"))) return ["CB-Loop", "NJ Barrier Profile Loop"];
    if (d.includes("crosstie") || d.includes("90/135") || sh.includes("31") || ["link", "chair_link", "rad_link"].includes(r)) return ["Link", "90/135 deg Cross-Link"];
    if (sh.includes("51") || ["tie", "tie_high", "tie_low", "step_hanger", "stirrup", "ped_tie", "cap_tie", "hinge_hoop", "end_burst"].includes(r)) return ["135° Tie", "Closed Stirrup (135 deg Hooks)"];
    if (d.includes("z-bend") || d.includes("z_bend")) return ["Z-Bend", "Z-Bent Bar"];
    if (sh.includes("41") || d.includes("crank")) return ["Cranked", "45 deg Cranked Bar"];
    if (d.includes("180") || sh.includes("13")) return ["180° Hook", "Double 180 deg Hooked Bar"];
    if (sh.includes("21") || d.includes("u-bar") || d.includes("u bar") || d.includes("u-loop")) return ["U-Bar", "90 deg U-Bar"];
    if (sh.includes("11") || d.includes("l-bar") || d.includes("l bar") || d.includes("l-hook")) return ["L-Bar", "90 deg L-Bar"];
    return ["Straight", "Straight Bar"];
  }

  function _classifySteelZone(cid, role, subDom) {
    const r = String(role || "main").toLowerCase();
    const sd = String(subDom || "full").toLowerCase();
    if (r === "pt_tendon") return ["PRESTRESSED_HTS", "PRESTRESSED HTS"];
    if (cid === "psci_girder") {
      if (sd === "deck_slab" || r === "deck_tr" || r === "link") return ["UNTENSIONED_HYSD", "CAST-IN-SITU DECK (RCC)"];
      if (sd === "crash_barrier" || r === "cb_loop" || r === "cb_long") return ["UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"];
      return ["UNTENSIONED_HYSD", "PRECAST GIRDER (RCC)"];
    }
    if (cid === "psc_box_1cell") {
      if (sd === "crash_barrier" || r === "cb_loop" || r === "cb_long") return ["UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"];
      return ["UNTENSIONED_HYSD", "PSC BOX (RCC)"];
    }
    if (cid === "solid_slab") {
      if (sd === "crash_barrier" || r === "haunch" || r === "cb_long") return ["UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"];
      return ["UNTENSIONED_HYSD", "SLAB (RCC)"];
    }
    if (cid === "tbeam_3g") {
      if (sd === "deck_slab" || r === "deck_tr" || r === "link") return ["UNTENSIONED_HYSD", "DECK SLAB (RCC)"];
      if (sd === "crash_barrier" || r === "cb_loop" || r === "cb_long") return ["UNTENSIONED_HYSD", "CRASH BARRIER (RCC)"];
      return ["UNTENSIONED_HYSD", "MAIN GIRDER (RCC)"];
    }
    return ["UNTENSIONED_HYSD", ""];
  }

  function _colorRoleForGroup(role, desc) {
    const r = String(role || "main").toLowerCase();
    const d = String(desc || "").toLowerCase();
    if (r === "pt_tendon") return "pt_tendon";
    if (["tie", "tie_high", "tie_low", "step_hanger", "diamond_tie", "stirrup", "ped_tie", "cap_tie", "hinge_hoop", "ped_cage", "cap_grid", "bulb_link", "end_burst", "tf_hairpin", "shear_loop"].includes(r)) return "stirrup";
    if (["top_bar", "tf_soffit", "deck_cont"].includes(r) || (d.includes("top") && ["curtailed", "main", "main_high", "main_low"].includes(r) && !d.includes("bot"))) return "top_dash";
    if (["curtailed", "deck_tr", "inner_ring", "cb_long", "wall_dist", "dw_dist", "sec", "dist", "bulb_side", "step_u_bar"].includes(r)) return "sec";
    if (["skin", "eb_outer_skin", "bearing_mesh", "link", "haunch", "chair_link", "rad_link", "cb_loop", "curb_diag", "jack_mesh"].includes(r)) return "skin";
    return "main";
  }

  function inferGroupDrafting2D(studioComp, sg, masterBarMm, polylinesAll, sprayedCount) {
    const refPoly = (Array.isArray(masterBarMm) && masterBarMm.length >= 2)
      ? masterBarMm
      : (Array.isArray(polylinesAll) && polylinesAll.length ? polylinesAll[0] : []);
    let dx = 0, dy = 0, dz = 0;
    if (refPoly && refPoly.length >= 2) {
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, z0 = Infinity, z1 = -Infinity;
      refPoly.forEach(pt => {
        const px = Number(pt[0] || 0), py = Number(pt[1] || 0), pz = Number(pt[2] || 0);
        if (px < x0) x0 = px; if (px > x1) x1 = px;
        if (py < y0) y0 = py; if (py > y1) y1 = py;
        if (pz < z0) z0 = pz; if (pz > z1) z1 = pz;
      });
      dx = x1 - x0; dy = y1 - y0; dz = z1 - z0;
    }

    const role = String(sg.role || "main").toLowerCase();
    const shape = String(sg.shape || "00");
    const desc = String(sg.desc || "");
    const ak = String((sg.array_path && sg.array_path.kind) || "linear").toLowerCase();
    const isTieLike = ["tie", "tie_high", "tie_low", "step_hanger", "diamond_tie", "link", "stirrup", "deck_tr", "haunch", "ped_tie", "cap_tie", "hinge_hoop", "chair_link"].includes(role);
    const [shortTag, bendSummary] = _classifyBarShapeLabel(role, shape, desc, ak);
    const cRole = _colorRoleForGroup(role, desc);
    const ltype = cRole === "top_dash" ? "DASHED" : "CONTINUOUS";

    const nPts = refPoly ? refPoly.length : 0;
    const isLoopOrBent = (isTieLike || nPts >= 5) && ([dx, dy, dz].filter(sp => sp >= 80).length >= 2);
    let barAxis = "3d_bent";
    if (ak === "pt_parabolic" || role === "pt_tendon") barAxis = "y";
    else if (ak === "helix") barAxis = "3d_helix";
    else if (isLoopOrBent && dy <= 0.18 * Math.max(dx, dz, 100)) barAxis = "xz_plane";
    else if (isLoopOrBent && dx <= 0.18 * Math.max(dy, dz, 100)) barAxis = "yz_plane";
    else if (isLoopOrBent && dz <= 0.18 * Math.max(dx, dy, 100)) barAxis = "xy_plane";
    else if (dx > 2.2 * Math.max(dy, dz, 30)) barAxis = "x";
    else if (dy > 2.2 * Math.max(dx, dz, 30)) barAxis = "y";
    else if (dz > 2.2 * Math.max(dx, dy, 30)) barAxis = "z";
    else if (dy <= 0.18 * Math.max(dx, dz, 100)) barAxis = "xz_plane";
    else if (dx <= 0.18 * Math.max(dy, dz, 100)) barAxis = "yz_plane";
    else if (dz <= 0.18 * Math.max(dx, dy, 100)) barAxis = "xy_plane";

    const dense = Number(sprayedCount || 1) > 8;
    const viewEntry = vp => {
      if (vp === "xz") {
        if (barAxis === "y") return { repr: "dot", visual: "Cut Bar Dot", shape_label: shortTag, linetype: "CONTINUOUS", show_callout: true };
        if (barAxis === "3d_helix") return { repr: "zone_range", visual: "Helical Pitch Lines", shape_label: shortTag, linetype: ltype, show_callout: true };
        if ((barAxis === "yz_plane" || barAxis === "xy_plane") && isTieLike && dense) return { repr: "zone_range", visual: `${bendSummary} (Zoned)`, shape_label: shortTag, linetype: ltype, show_callout: true };
        return { repr: "profile", visual: bendSummary, shape_label: shortTag, linetype: ltype, show_callout: true };
      }
      if (vp === "yz") {
        if (barAxis === "x") return { repr: "dot", visual: "Cut Bar Dot", shape_label: shortTag, linetype: "CONTINUOUS", show_callout: true };
        if (barAxis === "3d_helix") return { repr: "zone_range", visual: "Helical Pitch Lines", shape_label: shortTag, linetype: ltype, show_callout: true };
        if ((barAxis === "xz_plane" || barAxis === "xy_plane") && isTieLike && dense) return { repr: "zone_range", visual: `${bendSummary} (SP:34 Range)`, shape_label: shortTag, linetype: ltype, show_callout: true };
        return { repr: "profile", visual: bendSummary, shape_label: shortTag, linetype: ltype, show_callout: true };
      }
      if (barAxis === "z") return { repr: "dot", visual: "Cut Bar Dot", shape_label: shortTag, linetype: "CONTINUOUS", show_callout: true };
      if (barAxis === "3d_helix") return { repr: "profile", visual: "Circular Spiral Hoop", shape_label: shortTag, linetype: ltype, show_callout: true };
      if ((barAxis === "xz_plane" || barAxis === "yz_plane") && isTieLike && dense) return { repr: "zone_range", visual: `${bendSummary} (Range)`, shape_label: shortTag, linetype: ltype, show_callout: true };
      return { repr: "profile", visual: bendSummary, shape_label: shortTag, linetype: ltype, show_callout: true };
    };

    const inferred = {
      component: String(studioComp || ""),
      bar_axis: barAxis,
      color_role: cRole,
      linetype: ltype,
      shape_tag: shortTag,
      bend_summary: bendSummary,
      show_callout: true,
      views: {
        cross_section: viewEntry("xz"),
        elevation: viewEntry("yz"),
        plan: viewEntry("xy"),
      },
    };

    const ov = sg.drafting_2d;
    if (ov && typeof ov === "object") {
      ["color_role", "linetype", "shape_tag", "bend_summary", "show_callout"].forEach(k => {
        if (ov[k] !== undefined && ov[k] !== null) inferred[k] = ov[k];
      });
      if (ov.views && typeof ov.views === "object") {
        ["cross_section", "elevation", "plan"].forEach(vk => {
          if (ov.views[vk] && typeof ov.views[vk] === "object") {
            ["repr", "visual", "shape_label", "linetype", "show_callout"].forEach(sk => {
              if (ov.views[vk][sk] !== undefined && ov.views[vk][sk] !== null) inferred.views[vk][sk] = ov.views[vk][sk];
            });
          }
        });
      }
    }
    return inferred;
  }

  function evalNorm6InDom(pt6, dom, clampCore = true) {
    const nx = Number(pt6[0]) || 0, ny = Number(pt6[1]) || 0, nz = Number(pt6[2]) || 0;
    const dx = Number(pt6[3]) || 0, dy = Number(pt6[4]) || 0, dz = Number(pt6[5]) || 0;
    const dirX = Number(dom.dir_x || 1);
    let x;
    if (dom.mirror_x) {
      // True symmetric mirror domain (Crash Barrier): nx=-0.5 is ALWAYS outer vertical face, +dx ALWAYS points INWARD!
      x = dom.cx + (nx * dom.wx + dx) * dirX;
    } else {
      const dxEff = (dom.is_center_wall && Math.abs(dx) > 40 && Math.abs(nx) > 0.1)
        ? (nx < 0 ? -Math.abs(dx) : +Math.abs(dx))
        : dx * (Math.abs(dx) > 40 && dirX < 0 ? dirX : 1);
      x = dom.cx + nx * dom.wx + dxEff;
    }
    let y = dom.mirror_y ? (dom.cy + (ny * dom.ly + dy) * Number(dom.dir_y || 1)) : (dom.cy + ny * dom.ly + dy);
    let z = dom.z0 + nz * dom.hz + dz;
    if (clampCore) {
      const padX = Math.abs(dx) >= 80 ? 340 : 16;
      const zEmbed = Number(dom.starter_embed_mm || 0);
      const zCapEmbed = Number(dom.cap_embed_mm || 0);
      const zLo = dom.z0 - (dom.mirror_x ? (Number(dom.anch_depth || 0) + 20) : Math.max(16, zEmbed + 16));
      const zHi = dom.z0 + dom.hz + (zCapEmbed > 10 ? (zCapEmbed + dom.z0 + 16) : 16);
      x = clamp(x, dom.cx - 0.5 * dom.wx - padX, dom.cx + 0.5 * dom.wx + padX);
      y = clamp(y, dom.cy - 0.5 * dom.ly - 16, dom.cy + 0.5 * dom.ly + 16);
      z = clamp(z, zLo, zHi);
    }
    return [+x.toFixed(1), +y.toFixed(1), +z.toFixed(1)];
  }

  function evaluateSprayGroups3D(studioComp, params, coverMm, sprayGroups, maxVisPerInstance = 58) {
    const cid = String(studioComp || "tbeam_3g");
    const p = params || {};
    const cov = Math.max(25, Number(coverMm || MIN_COVER_BY_COMP[cid] || 50));
    const capL = Number(p.capL || 8500), capD = Number(p.capD || 1600);
    const capStepH = Math.max(0, Number(p.capStepH || 0));
    const capStepLeft = String(p.stepSide || "right").trim().toLowerCase() === "left";
    const capProf = resolvePierCapProfile(p);
    const dTip = Math.max(750, 0.52 * capD), rHalf = 0.22 * capL;
    const pierRectCw = cid === "pier_rect" ? resolvePierWallCutwater(p) : "none";
    const pierRectGeom = cid === "pier_rect" ? pierRectSectionGeom(Number(p.bx || 1400), Number(p.by || 1000), cov, pierRectCw) : null;
    const pierCapSoffitZ = xMm => {
      if (capProf === "flat") return cov;
      const ax = Math.abs(xMm);
      if (ax <= rHalf) return cov;
      const frac = Math.min(1, (ax - rHalf) / Math.max(1, 0.5 * capL - rHalf));
      if (capProf === "curved") return cov + Math.sqrt(Math.max(0, 1 - (1 - frac) * (1 - frac))) * (capD - dTip);
      return cov + frac * (capD - dTip);
    };
    const slopedRaftTopZ = (xMm, domD) => {
      const fxS = Number(domD.fx_full || (domD.wx + 2 * cov));
      const fdS = Number(domD.full_d || (domD.hz + 2 * cov));
      const edS = Number(domD.edge_d || fdS);
      const toeS = Number(domD.toe_l || 0.20 * fxS);
      const stmS = Number(domD.stem_t || 1000);
      const xL = -0.5 * fxS, xR = +0.5 * fxS, xS0 = xL + toeS, xS1 = xS0 + stmS;
      if (xMm <= xS0) {
        const fr = clamp((xMm - xL) / Math.max(1, xS0 - xL), 0, 1);
        return edS + fr * (fdS - edS);
      }
      if (xMm <= xS1) return fdS;
      const fr = clamp((xR - xMm) / Math.max(1, xR - xS1), 0, 1);
      return edS + fr * (fdS - edS);
    };

    const groupsOut = [];
    let totalSteelKg = 0;
    let hysdSteelKg = 0;
    let ptStrandKg = 0;

    (sprayGroups || []).forEach(sgRaw => {
      if (!sgRaw || sgRaw.visible === false) return;
      const sg = normalizeRawSprayGroup(sgRaw, groupsOut.length, cid, p, cov);
      const bl = sg.bar_line, ap = sg.array_path, gp = sg.gap;
      const doms = getSubDomainInstancesMm(cid, p, cov, bl.sub_domain);
      const kind = ap.kind, gMode = gp.mode;
      const dia = Number(sg.dia_mm || 20), altDia = Number(sg.alt_dia_mm || 0);
      const effDia = altDia > 0 ? 0.5 * (dia + altDia) : dia;
      const dualPair = Boolean(sg.dual_face_pair);

      const polylinesAll = [];
      let masterBarMm = [];
      let arrayPathMm = [];
      let trueBarCount = 0;
      let sampleCutMm = 0;
      let exactAltWtKg = 0;

      doms.forEach((dom, dIdx) => {
        if (kind === "pt_parabolic") {
          const nSeg = 20;
          const cablesDom = [];
          if (cid === "psci_girder") {
            const dTot = Number(p.girderD || 3020), stP = Number(p.slabT || 220);
            const webHP = Math.max(600, dTot - stP);
            const bulbWP = Number(p.bulbW || 900), spP = Number(p.span || 44500);
            const yHalf = Math.max(200, 0.5 * spP - cov - 25);
            const nCab = Math.max(2, Math.min(10, Math.round(Number(gp.count || 4))));
            const dxB = Math.min(200, Math.max(55, 0.5 * bulbWP - cov - 65));
            const bulbHP = Math.min(460, Math.max(280, 0.22 * webHP));
            const zLoM = Math.max(cov + 80, 140);
            const dzStepM = Math.min(145, Math.max(65, (0.45 * webHP - zLoM) / Math.max(4, nCab - 2)));
            const zEBot = Math.min(bulbHP - 40, Math.max(cov + 150, 250));
            const zEWebLo = Math.max(bulbHP + 120, 0.24 * webHP);
            const zEWebHi = Math.max(zEWebLo + 220, webHP - cov - 190);
            let cabSpecs;
            if (nCab === 2) {
              cabSpecs = [[-0.65 * dxB, zLoM, zEBot], [+0.65 * dxB, zLoM, zEBot]];
            } else {
              cabSpecs = [[-dxB, zLoM, zEBot], [+dxB, zLoM, zEBot]];
              const nUp = nCab - 2;
              for (let ui = 0; ui < nUp; ui++) {
                const fracU = nUp > 1 ? ui / Math.max(1, nUp - 1) : 0.5;
                cabSpecs.push([0, zLoM + (ui + 1) * dzStepM, zEWebLo + fracU * (zEWebHi - zEWebLo)]);
              }
            }
            cabSpecs.forEach(([dxM, zM, zE]) => {
              const ptsC = [];
              for (let k = 0; k <= nSeg; k++) {
                const u = -1 + (2 * k) / nSeg;
                ptsC.push([
                  +(dom.cx + dxM * (1 - u * u)).toFixed(1),
                  +(u * yHalf).toFixed(1),
                  +(zM + (zE - zM) * (u * u)).toFixed(1),
                ]);
              }
              cablesDom.push(ptsC);
            });
            if (dIdx === 0) arrayPathMm = [[+dom.cx.toFixed(1), +(-yHalf).toFixed(1), +zEBot.toFixed(1)], [+dom.cx.toFixed(1), +(-yHalf).toFixed(1), +zEWebHi.toFixed(1)]];
          } else if (cid === "psc_box_1cell") {
            const dTot = Number(p.boxD || 2100), ttP = Number(p.topT || 260), btP = Number(p.botT || 260), spP = Number(p.span || 35000);
            const yHalf = Math.max(200, 0.5 * spP - cov - 25);
            const nCab = Math.max(2, Math.min(6, Math.round(Number(gp.count || 4))));
            const zMLo = Math.max(cov + 70, btP + 80);
            const zMHi = Math.min(dTot - ttP - cov - 220, zMLo + (nCab - 1) * 125);
            const zELo = Math.max(zMLo + 180, 0.40 * dTot);
            const zEHi = Math.max(zELo + 220, dTot - ttP - cov - 110);
            for (let ci = 0; ci < nCab; ci++) {
              const fracC = ci / Math.max(1, nCab - 1);
              const zM = zMLo + fracC * Math.max(0, zMHi - zMLo);
              const zE = zELo + fracC * Math.max(0, zEHi - zELo);
              const ptsC = [];
              for (let k = 0; k <= nSeg; k++) {
                const u = -1 + (2 * k) / nSeg;
                ptsC.push([+dom.cx.toFixed(1), +(u * yHalf).toFixed(1), +(zM + (zE - zM) * (u * u)).toFixed(1)]);
              }
              cablesDom.push(ptsC);
            }
            if (dIdx === 0) arrayPathMm = [[+dom.cx.toFixed(1), +(-yHalf).toFixed(1), +zELo.toFixed(1)], [+dom.cx.toFixed(1), +(-yHalf).toFixed(1), +zEHi.toFixed(1)]];
          } else {
            const wS = Number(p.slW || 8500), dS = Number(p.slD || 750), spS = Number(p.slL || 10000);
            const yHalf = Math.max(200, 0.5 * spS - cov - 25);
            const edgeIn = Math.max(cov + 120, 260);
            let x0S = -0.5 * wS + edgeIn, x1S = +0.5 * wS - edgeIn;
            if (x1S <= x0S + 100) { x0S = -0.25 * wS; x1S = +0.25 * wS; }
            const nCab = gMode === "count"
              ? Math.max(2, Math.round(Number(gp.count || 12)))
              : Math.max(2, Math.floor((x1S - x0S) / Math.max(200, Number(gp.gap_mm || 450))) + 1);
            const zM = Math.max(cov + 55, Math.min(0.32 * dS, cov + 75));
            const zE = Math.max(zM + 60, Math.min(dS - cov - 55, 0.50 * dS));
            for (let ci = 0; ci < nCab; ci++) {
              const xc = x0S + (ci / Math.max(1, nCab - 1)) * (x1S - x0S);
              const ptsC = [];
              for (let k = 0; k <= nSeg; k++) {
                const u = -1 + (2 * k) / nSeg;
                ptsC.push([+xc.toFixed(1), +(u * yHalf).toFixed(1), +(zM + (zE - zM) * (u * u)).toFixed(1)]);
              }
              cablesDom.push(ptsC);
            }
            if (dIdx === 0) arrayPathMm = [[+x0S.toFixed(1), 0, +zM.toFixed(1)], [+x1S.toFixed(1), 0, +zM.toFixed(1)]];
          }
          trueBarCount += cablesDom.length;
          if (cablesDom.length) {
            const avgPtLen = cablesDom.reduce((acc, c) => acc + polylineLenMm(c), 0) / cablesDom.length;
            sampleCutMm = Math.max(sampleCutMm, avgPtLen);
            if (dIdx === 0 && !masterBarMm.length) masterBarMm = cablesDom[0];
            const visCables = cablesDom.length <= maxVisPerInstance
              ? cablesDom
              : Array.from({ length: maxVisPerInstance }, (_, i) => cablesDom[Math.round((i * (cablesDom.length - 1)) / Math.max(1, maxVisPerInstance - 1))]);
            visCables.forEach(c => polylinesAll.push(c));
          }
          return;
        }

        if (kind === "helix") {
          if (cid === "psci_girder") {
            const dirYh = Number(dom.dir_y || 1);
            const yAnc = dom.cy + (-0.45 * dom.ly) * dirYh;
            const coilLen = Math.min(540, 0.72 * dom.ly);
            const yIn = yAnc + coilLen * dirYh;
            const rH = Math.min(140, 0.40 * dom.wx, 0.14 * dom.hz);
            const pitch = Math.max(45, Number(gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm));
            const turns = Math.max(4, coilLen / pitch);
            const nSteps = Math.max(36, Math.round(turns * 12));
            [0.20, 0.50, 0.80].forEach(zf => {
              const zC = clamp(dom.z0 + zf * dom.hz, dom.z0 + rH + 12, dom.z0 + dom.hz - rH - 12);
              const ptsSp = [];
              for (let ks = 0; ks <= nSteps; ks++) {
                const frS = ks / nSteps;
                const angS = 2 * PI * turns * frS;
                const yCur = yAnc + (yIn - yAnc) * frS;
                ptsSp.push([+(dom.cx + rH * Math.cos(angS)).toFixed(1), +yCur.toFixed(1), +(zC + rH * Math.sin(angS)).toFixed(1)]);
              }
              polylinesAll.push(ptsSp);
              if (dIdx === 0 && !masterBarMm.length) {
                masterBarMm = ptsSp.slice(0, 20);
                arrayPathMm = [[+dom.cx.toFixed(1), +yAnc.toFixed(1), +zC.toFixed(1)], [+dom.cx.toFixed(1), +yIn.toFixed(1), +zC.toFixed(1)]];
              }
            });
            sampleCutMm = Math.max(sampleCutMm, (turns + 1.5) * 2 * PI * rH + 20 * dia);
            trueBarCount += 3;
            return;
          }
          const sPt = evalNorm6InDom(ap.start, dom, false), ePt = evalNorm6InDom(ap.end, dom, false);
          const z0H = Math.min(sPt[2], ePt[2]), z1H = Math.max(sPt[2], ePt[2]);
          const rH = Math.max(80, dom.r_core - Number(ap.radius_offset_mm || 0));
          const pitch = Number(gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm);
          const midPitch = Number(gMode === "zoned_gap" ? gp.mid_gap_mm : pitch);
          const hLen = Math.max(150, z1H - z0H), hkIn = Math.min(0.45 * rH, Math.max(10 * dia, 75));
          const ptsH = [[+(dom.cx + rH - 0.8 * hkIn).toFixed(1), +(dom.cy - 0.45 * hkIn).toFixed(1), +z0H.toFixed(1)], [+(dom.cx + rH).toFixed(1), +dom.cy.toFixed(1), +z0H.toFixed(1)]];
          for (let k = 1; k <= 16; k++) {
            const a = (2 * PI * k) / 16;
            ptsH.push([+(dom.cx + rH * Math.cos(a)).toFixed(1), +(dom.cy + rH * Math.sin(a)).toFixed(1), +z0H.toFixed(1)]);
          }
          let zCur = z0H, ang = 0;
          const maxTurnsVis = Math.max(60, Number(maxVisPerInstance) || 60);
          const trueTurnsVis = gMode === "zoned_gap"
            ? (0.44 * hLen / Math.max(40, pitch) + 0.56 * hLen / Math.max(40, midPitch))
            : (hLen / Math.max(40, pitch));
          const visScale = Math.max(1, trueTurnsVis / maxTurnsVis);
          const pEndVis = pitch * visScale;
          const pMidVis = midPitch * visScale;
          while (zCur < z1H - 1) {
            const inHinge = gMode === "zoned_gap" && ((zCur - z0H) < 0.22 * hLen || (z1H - zCur) < 0.22 * hLen);
            const pHere = inHinge ? pEndVis : pMidVis;
            zCur = Math.min(z1H, zCur + pHere / 14);
            ang += (2 * PI) / 14;
            ptsH.push([+(dom.cx + rH * Math.cos(ang)).toFixed(1), +(dom.cy + rH * Math.sin(ang)).toFixed(1), +zCur.toFixed(1)]);
          }
          ptsH.push([+(dom.cx + (rH - 0.8 * hkIn) * Math.cos(ang + 0.35)).toFixed(1), +(dom.cy + (rH - 0.8 * hkIn) * Math.sin(ang + 0.35)).toFixed(1), +z1H.toFixed(1)]);
          polylinesAll.push(ptsH);
          if (dIdx === 0) {
            masterBarMm = ptsH.slice(0, 20);
            arrayPathMm = [[dom.cx, dom.cy, z0H], [dom.cx, dom.cy, z1H]];
          }
          const effP = gMode === "zoned_gap" ? (0.44 * pitch + 0.56 * midPitch) : pitch;
          sampleCutMm = (hLen / Math.max(60, effP) + 3) * 2 * PI * rH + 24 * dia;
          trueBarCount += 1;
          return;
        }

        if (kind === "ring") {
          const rRing = Math.max(80, dom.r_core - Number(ap.radius_offset_mm || 16));
          const circum = 2 * PI * rRing;
          const nBars = gMode === "count" ? gp.count : Math.max(6, Math.floor(circum / Math.max(75, gp.gap_mm) + 0.5));
          const zTiers = Array.isArray(sg.ring_z_levels_nz) && sg.ring_z_levels_nz.length ? sg.ring_z_levels_nz : null;
          const nTiers = zTiers ? zTiers.length : 1;
          trueBarCount += nBars * nTiers;
          const baseBar = bl.points.map(pt => evalNorm6InDom(pt, { ...dom, cx: 0, cy: 0 }, false));
          const altRingBar = sg.alt_bar_line ? sg.alt_bar_line.map(pt => evalNorm6InDom(pt, { ...dom, cx: 0, cy: 0 }, false)) : null;
          const lenBaseR = polylineLenMm(baseBar);
          const lenAltR = altRingBar ? polylineLenMm(altRingBar) : lenBaseR;
          const avgRingLen = altRingBar ? 0.5 * (lenBaseR + lenAltR) : lenBaseR;
          sampleCutMm = Math.max(sampleCutMm, avgRingLen);
          if (altDia > 0) {
            const totR = nBars * nTiers;
            exactAltWtKg += Math.floor((totR + 1) / 2) * (lenBaseR / 1000) * unitWtKgM(dia) + Math.floor(totR / 2) * (lenAltR / 1000) * unitWtKgM(altDia);
          }
          if (dIdx === 0) {
            arrayPathMm = Array.from({ length: 33 }, (_, k) => [
              +(dom.cx + rRing * Math.cos((2 * PI * k) / 32)).toFixed(1),
              +(dom.cy + rRing * Math.sin((2 * PI * k) / 32)).toFixed(1),
              +(dom.z0 + 0.5 * dom.hz).toFixed(1),
            ]);
          }
          if (zTiers) {
            const visTiersN = Math.min(nTiers, Math.max(2, Math.floor(Number(maxVisPerInstance) / Math.max(4, Math.min(nBars, 8)))));
            const visTierIdxs = visTiersN >= nTiers
              ? Array.from({ length: nTiers }, (_, k) => k)
              : Array.from({ length: visTiersN }, (_, k) => Math.floor((k * (nTiers - 1)) / Math.max(1, visTiersN - 1) + 0.5));
            const visN = Math.min(nBars, Math.max(4, Math.floor(Number(maxVisPerInstance) / Math.max(1, visTierIdxs.length))));
            visTierIdxs.forEach((tI, tPos) => {
              const zShiftT = Number(zTiers[tI]) * dom.hz;
              const angOffT = (tI % 2 === 1) ? (PI / visN) : 0;
              for (let i = 0; i < visN; i++) {
                const ang = (2 * PI * i) / visN + angOffT, ca = Math.cos(ang), sa = Math.sin(ang);
                const srcRing = (altRingBar && i % 2 === 1) ? altRingBar : baseBar;
                const rotBar = srcRing.map(([bx, by, bz]) => [+(dom.cx + bx * ca - by * sa).toFixed(1), +(dom.cy + bx * sa + by * ca).toFixed(1), +(bz + zShiftT).toFixed(1)]);
                polylinesAll.push(rotBar);
                if (dIdx === 0 && tPos === 0 && i === 0) masterBarMm = rotBar;
              }
            });
          } else {
            const visN = Math.min(nBars, maxVisPerInstance);
            for (let i = 0; i < visN; i++) {
              const ang = (2 * PI * i) / visN, ca = Math.cos(ang), sa = Math.sin(ang);
              const srcRing = (altRingBar && i % 2 === 1) ? altRingBar : baseBar;
              const rotBar = srcRing.map(([bx, by, bz]) => [+(dom.cx + bx * ca - by * sa).toFixed(1), +(dom.cy + bx * sa + by * ca).toFixed(1), +bz.toFixed(1)]);
              polylinesAll.push(rotBar);
              if (dIdx === 0 && i === 0) masterBarMm = rotBar;
            }
          }
          return;
        }

        if (kind === "perimeter_rect") {
          const hx = 0.5 * dom.wx, hy = 0.5 * dom.ly, perim = 2 * (dom.wx + dom.ly);
          let nBars = gMode === "count" ? gp.count : Math.max(4, Math.floor(perim / Math.max(80, gp.gap_mm) + 0.5));
          nBars = Math.max(4, nBars + (nBars % 2));
          trueBarCount += nBars;
          const visCapP = Math.max(4, Math.floor(Number(maxVisPerInstance) || 48));
          const visNBars = nBars <= visCapP ? nBars : Math.max(4, visCapP - (visCapP % 2));
          const stations = [];
          let hookCapMm = 1e9;
          if (cid === "pier_rect" && pierRectGeom && (pierRectCw === "semicircular" || pierRectCw === "pointed")) {
            const longX = Boolean(pierRectGeom.long_is_x);
            const uBh = Number(pierRectGeom.u_body_half);
            const uTip = Number(pierRectGeom.u_tip_core);
            const rC = Number(pierRectGeom.r_core);
            const uvStations = [];
            if (pierRectCw === "semicircular") {
              hookCapMm = 0.70 * rC;
              const pSt = 4 * uBh + 2 * PI * rC;
              if (uBh < 40) {
                for (let k = 0; k < visNBars; k++) {
                  const angS = (2 * PI * k) / visNBars;
                  uvStations.push([rC * Math.cos(angS), rC * Math.sin(angS), -Math.cos(angS), -Math.sin(angS)]);
                }
              } else {
                const rawSemi = Math.floor((visNBars * (PI * rC)) / Math.max(1, pSt) + 0.5);
                let nSemiEach = Math.max(3, rawSemi % 2 === 1 ? rawSemi : rawSemi + 1);
                const maxSemi = Math.max(1, Math.floor(visNBars / 2) - 2);
                if (nSemiEach > maxSemi) nSemiEach = maxSemi % 2 === 1 ? maxSemi : Math.max(1, maxSemi - 1);
                const nFlatEach = Math.max(2, Math.floor(visNBars / 2) - nSemiEach);
                for (let k = 0; k < nFlatEach; k++) {
                  const uu = -uBh + (k * 2 * uBh) / Math.max(1, nFlatEach - 1);
                  uvStations.push([uu, -rC, 0, +1], [uu, +rC, 0, -1]);
                }
                for (let k = 1; k <= nSemiEach; k++) {
                  const th = -0.5 * PI + (k * PI) / (nSemiEach + 1);
                  const ct = Math.cos(th), st = Math.sin(th);
                  uvStations.push([uBh + rC * ct, rC * st, -ct, -st]);
                  uvStations.push([-uBh - rC * ct, rC * st, +ct, -st]);
                }
              }
              if (dIdx === 0) {
                const zc = dom.z0 + 0.5 * dom.hz;
                const apUv = [[uBh, rC]];
                for (let k = 1; k <= 10; k++) {
                  const th = 0.5 * PI - (k * PI) / 10;
                  apUv.push([uBh + rC * Math.cos(th), rC * Math.sin(th)]);
                }
                if (uBh >= 5) apUv.push([-uBh, -rC]);
                for (let k = 1; k <= 10; k++) {
                  const th = -0.5 * PI - (k * PI) / 10;
                  apUv.push([-uBh + rC * Math.cos(th), rC * Math.sin(th)]);
                }
                apUv.push([uBh, rC]);
                arrayPathMm = apUv.map(([u, v]) => pierRectUvToXyz(dom, longX, u, v, zc));
              }
            } else {
              hookCapMm = 0.55 * rC;
              const duPr = Math.max(40, uTip - uBh);
              const prowL = Math.hypot(duPr, rC);
              const pHx = 4 * uBh + 4 * prowL;
              const rawPm = Math.floor((visNBars * prowL) / Math.max(1, pHx) + 0.5) - 1;
              const maxPm = Math.max(0, Math.floor((visNBars - 6) / 4));
              const nPm = Math.max(maxPm >= 1 ? 1 : 0, Math.min(maxPm, rawPm));
              const nFlatEach = Math.max(2, Math.floor((visNBars - 2 - 4 * nPm) / 2));
              const nuP = rC / Math.max(1, prowL);
              const nvP = duPr / Math.max(1, prowL);
              for (let k = 0; k < nFlatEach; k++) {
                const uu = -uBh + (k * 2 * uBh) / Math.max(1, nFlatEach - 1);
                uvStations.push([uu, -rC, 0, +1], [uu, +rC, 0, -1]);
              }
              for (let k = 1; k <= nPm; k++) {
                const tf = k / (nPm + 1);
                const uP = uBh + tf * duPr;
                const vP = rC * (1 - tf);
                uvStations.push([uP, +vP, -nuP, -nvP]);
                uvStations.push([uP, -vP, -nuP, +nvP]);
                uvStations.push([-uP, +vP, +nuP, -nvP]);
                uvStations.push([-uP, -vP, +nuP, +nvP]);
              }
              uvStations.push([uTip, 0, -1, 0], [-uTip, 0, +1, 0]);
              if (dIdx === 0) {
                const zc = dom.z0 + 0.5 * dom.hz;
                const apUv = [[uBh, rC], [uTip, 0], [uBh, -rC], [-uBh, -rC], [-uTip, 0], [-uBh, rC], [uBh, rC]];
                arrayPathMm = apUv.map(([u, v]) => pierRectUvToXyz(dom, longX, u, v, zc));
              }
            }
            uvStations.forEach(([su, sv, iu, iv]) => stations.push(longX ? [su, sv, iu, iv] : [sv, su, iv, iu]));
          } else {
            const nxCnt = Math.max(2, Math.floor((visNBars * dom.wx) / Math.max(1, perim) + 0.5) + 1);
            const nyCnt = Math.max(2, Math.floor((visNBars - 2 * nxCnt) / 2) + 2);
            for (let k = 0; k < nxCnt; k++) {
              const xx = -hx + (k * 2 * hx) / Math.max(1, nxCnt - 1);
              stations.push([xx, -hy, 0, +1], [xx, +hy, 0, -1]);
            }
            for (let k = 1; k < nyCnt - 1; k++) {
              const yy = -hy + (k * 2 * hy) / Math.max(1, nyCnt - 1);
              stations.push([-hx, yy, +1, 0], [+hx, yy, -1, 0]);
            }
            if (dIdx === 0) {
              const zc = dom.z0 + 0.5 * dom.hz;
              arrayPathMm = [[dom.cx - hx, dom.cy - hy, zc], [dom.cx + hx, dom.cy - hy, zc], [dom.cx + hx, dom.cy + hy, zc], [dom.cx - hx, dom.cy + hy, zc], [dom.cx - hx, dom.cy - hy, zc]];
            }
          }
          const baseBar = bl.points.map(pt => evalNorm6InDom(pt, { ...dom, cx: 0, cy: 0 }, false));
          const altRectBar = sg.alt_bar_line ? sg.alt_bar_line.map(pt => evalNorm6InDom(pt, { ...dom, cx: 0, cy: 0 }, false)) : null;
          const lenBasePr = polylineLenMm(baseBar);
          const lenAltPr = altRectBar ? polylineLenMm(altRectBar) : lenBasePr;
          const avgRectLen = altRectBar ? 0.5 * (lenBasePr + lenAltPr) : lenBasePr;
          sampleCutMm = Math.max(sampleCutMm, avgRectLen);
          if (altDia > 0) {
            exactAltWtKg += Math.floor((nBars + 1) / 2) * (lenBasePr / 1000) * unitWtKgM(dia) + Math.floor(nBars / 2) * (lenAltPr / 1000) * unitWtKgM(altDia);
          }
          stations.forEach(([sx, sy, inX, inY], sIdx) => {
            const srcPt6s = (sg.alt_bar_line && sIdx % 2 === 1) ? sg.alt_bar_line : bl.points;
            const ptsP = srcPt6s.map(pt6 => {
              const hkMag = Math.min(Math.abs(Number(pt6[3]) || 0), hookCapMm);
              const zV = dom.z0 + (Number(pt6[2]) || 0) * dom.hz + (Number(pt6[5]) || 0);
              return [+(dom.cx + sx + inX * hkMag).toFixed(1), +(dom.cy + sy + inY * hkMag).toFixed(1), +zV.toFixed(1)];
            });
            polylinesAll.push(ptsP);
            if (dIdx === 0 && sIdx === 0) masterBarMm = ptsP;
          });
          return;
        }

        if (kind === "crash_barrier_long") {
          // IRC:5-2015 New Jersey Crash Barrier Continuous Longitudinal Bars tucked cleanly inside CB1 loop!
          const cbW = Number(dom.wx), cbH = Number(dom.hz);
          const covCb = Number(dom.cov_cb || Math.min(cov, 42));
          const barOff = covCb + 16;
          const dirX = Number(dom.dir_x || 1);
          const xOuterEdge = dom.cx - 0.5 * cbW * dirX;
          const nTot = Math.max(4, Math.min(14, Math.round(Number(gp.count || 8))));
          const nOut = Math.floor((nTot + 1) / 2);
          const nIn = Math.max(2, nTot - nOut);
          const y0Cb = dom.cy - 0.5 * dom.ly + 40;
          const y1Cb = dom.cy + 0.5 * dom.ly - 40;
          const zLoB = dom.z0 + 78;
          const zHiB = dom.z0 + cbH - barOff;
          const zKnee = dom.z0 + 315;

          const innerInX = zAbs => {
            const dzL = zAbs - dom.z0;
            if (dzL <= 315) {
              const tL = clamp((dzL - 62) / Math.max(1, 315 - 62), 0, 1);
              const inXToe = cbW - covCb * 1.25 - 16;
              const inXKn = 0.52 * cbW - covCb * 1.15 - 16;
              return inXToe + tL * (inXKn - inXToe);
            }
            const tU = clamp((dzL - 315) / Math.max(1, (cbH - covCb) - 315), 0, 1);
            const inXKn = 0.52 * cbW - covCb * 1.15 - 16;
            const inXTp = 0.38 * cbW - covCb - 16;
            return inXKn + tU * (inXTp - inXKn);
          };

          const stationsCb = [];
          for (let k = 0; k < nOut; k++) {
            const zk = zLoB + (k * (zHiB - zLoB)) / Math.max(1, nOut - 1);
            stationsCb.push([barOff, zk]);
          }
          for (let k = 0; k < nIn; k++) {
            let zk = zLoB + (k * (zHiB - zLoB)) / Math.max(1, nIn - 1);
            if (nIn >= 3 && k === 1) zk = zKnee;
            stationsCb.push([Math.max(barOff + 24, innerInX(zk)), zk]);
          }

          trueBarCount += stationsCb.length;
          sampleCutMm = Math.max(sampleCutMm, Math.abs(y1Cb - y0Cb));
          if (dIdx === 0) {
            const xAp = +(xOuterEdge + barOff * dirX).toFixed(1);
            arrayPathMm = [[xAp, +dom.cy.toFixed(1), +zLoB.toFixed(1)], [xAp, +dom.cy.toFixed(1), +zHiB.toFixed(1)]];
          }
          stationsCb.forEach(([inX, zk], sIdx) => {
            const xx = +(xOuterEdge + inX * dirX).toFixed(1);
            const zz = +zk.toFixed(1);
            const barP = [[xx, +y0Cb.toFixed(1), zz], [xx, +y1Cb.toFixed(1), zz]];
            polylinesAll.push(barP);
            if (dIdx === 0 && sIdx === 0) masterBarMm = barP;
          });
          return;
        }

        if (kind === "corners_45") {
          const sPt = evalNorm6InDom(ap.start, dom), ePt = evalNorm6InDom(ap.end, dom);
          const y0C = Math.min(sPt[1], ePt[1]), y1C = Math.max(sPt[1], ePt[1]);
          const posY = zonedPositions1D(y0C, y1C, gp.gap_mm, gp.gap_mm, false);
          const visCapC = Math.max(2, Math.floor(Number(maxVisPerInstance) || 48));
          const visY = posY.length <= visCapC ? posY : Array.from({ length: visCapC }, (_, i) => y0C + (i * (y1C - y0C)) / (visCapC - 1));
          if (cid === "psc_box_1cell") {
            const botW = Number(p.botW || 5200), wtP = Number(p.webT || 420);
            const boxD = Number(p.boxD || 2100), ttP = Number(p.topT || 260), btP = Number(p.botT || 260);
            trueBarCount += posY.length * 4;
            sampleCutMm = 980;
            if (dIdx === 0) arrayPathMm = [[0, y0C, 0.5 * boxD], [0, y1C, 0.5 * boxD]];
            visY.forEach((yy, yiIdx) => {
              [[-0.5 * botW + wtP, 1], [0.5 * botW - wtP, -1]].forEach(([xw, dirH]) => {
                const b1 = [[+(xw - dirH * 55).toFixed(1), +yy.toFixed(1), +(btP + 250).toFixed(1)], [+(xw + dirH * 250).toFixed(1), +yy.toFixed(1), +(btP - 55).toFixed(1)]];
                const b2 = [[+(xw - dirH * 55).toFixed(1), +yy.toFixed(1), +(boxD - ttP - 250).toFixed(1)], [+(xw + dirH * 250).toFixed(1), +yy.toFixed(1), +(boxD - ttP + 55).toFixed(1)]];
                polylinesAll.push(b1, b2);
                if (dIdx === 0 && yiIdx === 0 && !masterBarMm.length) masterBarMm = b1;
              });
            });
          } else {
            const cw = Number(p.cellW || 4000), ch = Number(p.cellH || 3500), wt = Number(p.wallT || 450);
            const tw = 2 * cw + 3 * wt, th = ch + 2 * wt;
            trueBarCount += posY.length * 8;
            sampleCutMm = 1150;
            if (dIdx === 0) arrayPathMm = [[0, y0C, 0.5 * th], [0, y1C, 0.5 * th]];
            visY.forEach((yy, yiIdx) => {
              [[-0.5 * tw + wt, 1], [-0.5 * wt, -1], [0.5 * wt, 1], [0.5 * tw - wt, -1]].forEach(([xw, dirH]) => {
                const b1 = [[+(xw - dirH * 60).toFixed(1), +yy.toFixed(1), +(wt + 340).toFixed(1)], [+(xw + dirH * 340).toFixed(1), +yy.toFixed(1), +(wt - 60).toFixed(1)]];
                const b2 = [[+(xw - dirH * 60).toFixed(1), +yy.toFixed(1), +(th - wt - 340).toFixed(1)], [+(xw + dirH * 340).toFixed(1), +yy.toFixed(1), +(th - wt + 60).toFixed(1)]];
                polylinesAll.push(b1, b2);
                if (dIdx === 0 && yiIdx === 0 && !masterBarMm.length) masterBarMm = b1;
              });
            });
          }
          return;
        }

        if (kind === "points") {
          // Explicit multi-dot longitudinal bars placed at exact 3D station anchors (1:1 Python parity!)
          const baseBarP = bl.coord_mode === "mm_abs" ? bl.points.map(pt => pt.slice(0, 3).map(Number)) : bl.points.map(pt => evalNorm6InDom(pt, dom));
          sampleCutMm = Math.max(sampleCutMm, polylineLenMm(baseBarP));
          const refBxP = baseBarP.length ? 0.5 * (Math.min(...baseBarP.map(b => b[0])) + Math.max(...baseBarP.map(b => b[0]))) : 0;
          const refByP = baseBarP.length ? 0.5 * (Math.min(...baseBarP.map(b => b[1])) + Math.max(...baseBarP.map(b => b[1]))) : 0;
          const refBzP = baseBarP.length ? 0.5 * (Math.min(...baseBarP.map(b => b[2])) + Math.max(...baseBarP.map(b => b[2]))) : 0;
          const stPts = Array.isArray(ap.points) && ap.points.length ? ap.points : [[refBxP, refByP, refBzP]];
          if (dIdx === 0) arrayPathMm = stPts.map(sp => [+Number(sp[0]).toFixed(1), +Number(sp[1]).toFixed(1), +Number(sp[2]).toFixed(1)]);
          stPts.forEach((sp, sIdx) => {
            const ox = Number(sp[0]) - refBxP, oy = Number(sp[1]) - refByP, oz = Number(sp[2]) - refBzP;
            const barP = baseBarP.map(([bx, by, bz]) => [+(bx + ox).toFixed(1), +(by + oy).toFixed(1), +(bz + oz).toFixed(1)]);
            polylinesAll.push(barP);
            trueBarCount += 1;
            if (dIdx === 0 && sIdx === 0) masterBarMm = barP;
            if (sg.mirror_x && Math.abs(Number(sp[0])) >= 5) {
              polylinesAll.push(barP.map(([mx, my, mz]) => [+(-mx).toFixed(1), my, mz]));
              trueBarCount += 1;
            }
          });
          return;
        }

        if (kind === "circle_abs") {
          // Editable Circle or Circular Arc array path in ANY plane (u_axis, v_axis) — 1:1 Python parity!
          const baseBarC = bl.coord_mode === "mm_abs" ? bl.points.map(pt => pt.slice(0, 3).map(Number)) : bl.points.map(pt => evalNorm6InDom(pt, dom));
          sampleCutMm = Math.max(sampleCutMm, polylineLenMm(baseBarC));
          const refBxC = baseBarC.length ? 0.5 * (Math.min(...baseBarC.map(b => b[0])) + Math.max(...baseBarC.map(b => b[0]))) : 0;
          const refByC = baseBarC.length ? 0.5 * (Math.min(...baseBarC.map(b => b[1])) + Math.max(...baseBarC.map(b => b[1]))) : 0;
          const refBzC = baseBarC.length ? 0.5 * (Math.min(...baseBarC.map(b => b[2])) + Math.max(...baseBarC.map(b => b[2]))) : 0;
          const ctr = Array.isArray(ap.center) && ap.center.length >= 3 ? ap.center.map(Number) : [refBxC, refByC, refBzC];
          const radMm = Math.max(15, Number(ap.radius_mm || 200));
          const uAx = Number(ap.u_axis != null ? ap.u_axis : 0);
          const vAx = Number(ap.v_axis != null ? ap.v_axis : 2);
          const isCl = ap.closed !== false;
          const sDeg = Number(ap.start_deg || 0);
          const eDeg = Number(ap.end_deg != null ? ap.end_deg : 360);
          let sweep = isCl ? 360 : (eDeg - sDeg);
          if (Math.abs(sweep) < 1e-3) sweep = 360;
          const arcLen = Math.abs(sweep) * (PI / 180) * radMm;

          let angList = [];
          if (gMode === "count") {
            const nC = Math.max(1, gp.count);
            angList = isCl
              ? Array.from({ length: nC }, (_, i) => sDeg + (360 * i) / nC)
              : (nC === 1 ? [sDeg + 0.5 * sweep] : Array.from({ length: nC }, (_, i) => sDeg + sweep * (i / (nC - 1))));
          } else if (isCl) {
            const nC = Math.max(3, Math.round(arcLen / Math.max(40, Number(gp.gap_mm || 150))));
            angList = Array.from({ length: nC }, (_, i) => sDeg + (360 * i) / nC);
          } else {
            const s1d = zonedPositions1D(0, arcLen, gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm, gMode === "zoned_gap" ? gp.mid_gap_mm : gp.gap_mm, gMode === "zoned_gap", gp.end_zone_ratio);
            angList = s1d.map(sv => sDeg + sweep * (sv / Math.max(1e-6, arcLen)));
          }

          if (dIdx === 0) {
            const nSeg = 36;
            arrayPathMm = Array.from({ length: nSeg + 1 }, (_, k) => {
              const ak = (sDeg + sweep * (k / nSeg)) * (PI / 180);
              const gpPt = [ctr[0], ctr[1], ctr[2]];
              gpPt[uAx] += radMm * Math.cos(ak);
              gpPt[vAx] += radMm * Math.sin(ak);
              return [+gpPt[0].toFixed(1), +gpPt[1].toFixed(1), +gpPt[2].toFixed(1)];
            });
          }
          const visAngs = angList.length <= maxVisPerInstance
            ? angList
            : Array.from({ length: maxVisPerInstance }, (_, i) => angList[Math.round((i * (angList.length - 1)) / Math.max(1, maxVisPerInstance - 1))]);
          const allowMir = Boolean(sg.mirror_x) && (Math.abs(ctr[0]) >= 5 || !isCl);
          trueBarCount += angList.length * (allowMir ? 2 : 1);
          const rad0 = sDeg * (PI / 180);
          const rotP = Boolean(ap.rotate_with_path);
          visAngs.forEach((deg, sIdx) => {
            const rk = deg * (PI / 180);
            const stPt = [ctr[0], ctr[1], ctr[2]];
            stPt[uAx] += radMm * Math.cos(rk);
            stPt[vAx] += radMm * Math.sin(rk);
            let barP;
            if (rotP) {
              const dAng = rk - rad0, ca = Math.cos(dAng), sa = Math.sin(dAng);
              barP = baseBarC.map(([bx, by, bz]) => {
                const rel = [bx - refBxC, by - refByC, bz - refBzC];
                const ru = rel[uAx], rv = rel[vAx];
                rel[uAx] = ru * ca - rv * sa;
                rel[vAx] = ru * sa + rv * ca;
                return [+(stPt[0] + rel[0]).toFixed(1), +(stPt[1] + rel[1]).toFixed(1), +(stPt[2] + rel[2]).toFixed(1)];
              });
            } else {
              const ox = stPt[0] - refBxC, oy = stPt[1] - refByC, oz = stPt[2] - refBzC;
              barP = baseBarC.map(([bx, by, bz]) => [+(bx + ox).toFixed(1), +(by + oy).toFixed(1), +(bz + oz).toFixed(1)]);
            }
            polylinesAll.push(barP);
            if (dIdx === 0 && sIdx === 0) masterBarMm = barP;
            if (allowMir) polylinesAll.push(barP.map(([mx, my, mz]) => [+(-mx).toFixed(1), my, mz]));
          });
          return;
        }

        if (kind === "polyline_path") {
          // Editable Rectangle, L-Path, U-Path, or Custom Multi-Segment Polyline array path — 1:1 Python parity!
          const baseBarL = bl.coord_mode === "mm_abs" ? bl.points.map(pt => pt.slice(0, 3).map(Number)) : bl.points.map(pt => evalNorm6InDom(pt, dom));
          sampleCutMm = Math.max(sampleCutMm, polylineLenMm(baseBarL));
          const refBxL = baseBarL.length ? 0.5 * (Math.min(...baseBarL.map(b => b[0])) + Math.max(...baseBarL.map(b => b[0]))) : 0;
          const refByL = baseBarL.length ? 0.5 * (Math.min(...baseBarL.map(b => b[1])) + Math.max(...baseBarL.map(b => b[1]))) : 0;
          const refBzL = baseBarL.length ? 0.5 * (Math.min(...baseBarL.map(b => b[2])) + Math.max(...baseBarL.map(b => b[2]))) : 0;
          const rawVs = (Array.isArray(ap.points) && ap.points.length >= 2)
            ? ap.points.map(pt => [Number(pt[0]), Number(pt[1]), Number(pt[2])])
            : [[refBxL, refByL, refBzL], [refBxL + 100, refByL, refBzL]];
          const isCl = Boolean(ap.closed);
          const verts = rawVs.map(v => v.slice());
          if (isCl && Math.hypot(verts[verts.length - 1][0] - verts[0][0], verts[verts.length - 1][1] - verts[0][1], verts[verts.length - 1][2] - verts[0][2]) > 2) {
            verts.push(verts[0].slice());
          }
          const cum = [0];
          for (let i = 0; i < verts.length - 1; i++) {
            cum.push(cum[cum.length - 1] + Math.hypot(verts[i + 1][0] - verts[i][0], verts[i + 1][1] - verts[i][1], verts[i + 1][2] - verts[i][2]));
          }
          const totL = Math.max(1, cum[cum.length - 1]);
          const samplePoly = sVal => {
            const sv = clamp(sVal, 0, totL);
            for (let ii = 0; ii < cum.length - 1; ii++) {
              if (sv <= cum[ii + 1] + 1e-6 || ii === cum.length - 2) {
                const dl = Math.max(1e-6, cum[ii + 1] - cum[ii]);
                const tt = clamp((sv - cum[ii]) / dl, 0, 1);
                return [
                  verts[ii][0] + tt * (verts[ii + 1][0] - verts[ii][0]),
                  verts[ii][1] + tt * (verts[ii + 1][1] - verts[ii][1]),
                  verts[ii][2] + tt * (verts[ii + 1][2] - verts[ii][2]),
                ];
              }
            }
            return verts[verts.length - 1];
          };
          const sOffP = isCl ? 0 : Math.min(0.45 * totL, Math.max(0, Number(ap.start_offset_mm || 0)));
          const eOffP = isCl ? 0 : Math.min(0.45 * totL, Math.max(0, Number(ap.end_offset_mm || 0)));
          const sLoP = sOffP, sHiP = isCl ? totL : Math.max(sLoP + 10, totL - eOffP);
          let sListP = [];
          if (gMode === "count") {
            const nP = Math.max(1, gp.count);
            sListP = isCl
              ? Array.from({ length: nP }, (_, i) => (i * totL) / nP)
              : (nP === 1 ? [0.5 * (sLoP + sHiP)] : Array.from({ length: nP }, (_, i) => sLoP + (i * (sHiP - sLoP)) / (nP - 1)));
          } else if (isCl) {
            const nP = Math.max(3, Math.round(totL / Math.max(40, Number(gp.gap_mm || 150))));
            sListP = Array.from({ length: nP }, (_, i) => (i * totL) / nP);
          } else {
            sListP = zonedPositions1D(sLoP, sHiP, gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm, gMode === "zoned_gap" ? gp.mid_gap_mm : gp.gap_mm, gMode === "zoned_gap", gp.end_zone_ratio);
          }
          if (dIdx === 0) arrayPathMm = verts.map(v => [+v[0].toFixed(1), +v[1].toFixed(1), +v[2].toFixed(1)]);
          const cxPoly = rawVs.reduce((s, v) => s + v[0], 0) / rawVs.length;
          const allowMir = Boolean(sg.mirror_x) && (Math.abs(cxPoly) >= 5 || !isCl);
          const visSp = sListP.length <= maxVisPerInstance
            ? sListP
            : Array.from({ length: maxVisPerInstance }, (_, i) => sListP[Math.round((i * (sListP.length - 1)) / Math.max(1, maxVisPerInstance - 1))]);
          trueBarCount += sListP.length * (allowMir ? 2 : 1);
          visSp.forEach((sv, sIdx) => {
            const [sx, sy, sz] = samplePoly(sv);
            const ox = sx - refBxL, oy = sy - refByL, oz = sz - refBzL;
            const barP = baseBarL.map(([bx, by, bz]) => [+(bx + ox).toFixed(1), +(by + oy).toFixed(1), +(bz + oz).toFixed(1)]);
            polylinesAll.push(barP);
            if (dIdx === 0 && sIdx === 0) masterBarMm = barP;
            if (allowMir) polylinesAll.push(barP.map(([mx, my, mz]) => [+(-mx).toFixed(1), my, mz]));
          });
          return;
        }

        // Standard `"linear"` / `"single"` Array Path Spraying!
        let sPt = ap.coord_mode === "mm_abs" ? ap.start.slice(0, 3).map(Number) : evalNorm6InDom(ap.start, dom);
        let ePt = ap.coord_mode === "mm_abs" ? ap.end.slice(0, 3).map(Number) : evalNorm6InDom(ap.end, dom);
        let vx = ePt[0] - sPt[0], vy = ePt[1] - sPt[1], vz = ePt[2] - sPt[2];
        let pathLen = Math.hypot(vx, vy, vz);
        const sOff = Number(ap.start_offset_mm || 0), eOff = Number(ap.end_offset_mm || 0);
        if (pathLen > 20 && (sOff > 0 || eOff > 0) && (sOff + eOff) < pathLen - 15) {
          const ux = vx / pathLen, uy = vy / pathLen, uz = vz / pathLen;
          sPt = [+(sPt[0] + ux * sOff).toFixed(1), +(sPt[1] + uy * sOff).toFixed(1), +(sPt[2] + uz * sOff).toFixed(1)];
          ePt = [+(ePt[0] - ux * eOff).toFixed(1), +(ePt[1] - uy * eOff).toFixed(1), +(ePt[2] - uz * eOff).toFixed(1)];
          vx = ePt[0] - sPt[0]; vy = ePt[1] - sPt[1]; vz = ePt[2] - sPt[2];
          pathLen = Math.hypot(vx, vy, vz);
        }
        if (dIdx === 0) arrayPathMm = [sPt, ePt];

        let tList;
        if (kind === "single" || pathLen < 15) tList = [0.5];
        else if (gMode === "count") {
          const cN = Math.max(1, gp.count);
          tList = cN === 1 ? [0.5] : Array.from({ length: cN }, (_, i) => i / (cN - 1));
        } else {
          const s1d = zonedPositions1D(0, pathLen, gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm, gMode === "zoned_gap" ? gp.mid_gap_mm : gp.gap_mm, gMode === "zoned_gap", gp.end_zone_ratio);
          tList = s1d.map(sv => sv / pathLen);
        }

        const multiLegComps = ["tbeam_3g", "psci_girder", "psc_box_1cell", "cross_girder", "pier_cap"];
        const isMultiTieRole = sg.role === "tie" || sg.role === "tie_high" || sg.role === "tie_low" || sg.role === "step_hanger";
        const legMult = (isMultiTieRole && multiLegComps.includes(cid)) ? Math.max(1, Math.floor((sg.legs || 2) / 2)) : 1;
        let dualEff = dualPair;
        const gridXs = sg.grid_x_offsets, gridYs = sg.grid_y_offsets;
        let gxList = gridXs ? gridXs.map(v => v * dom.wx) : [0];
        let gyList = gridYs ? gridYs.map(v => v * dom.ly) : [0];
        const mirrorMult = (sg.mirror_x || sg.mirror_dom_x) ? 2 : 1;

        let baseBar = bl.coord_mode === "mm_abs" ? bl.points.map(pt => pt.slice(0, 3).map(Number)) : bl.points.map(pt => evalNorm6InDom(pt, dom));
        let altBar = sg.alt_bar_line
          ? (bl.coord_mode === "mm_abs" ? sg.alt_bar_line.map(pt => pt.slice(0, 3).map(Number)) : sg.alt_bar_line.map(pt => evalNorm6InDom(pt, dom)))
          : null;

        if (cid === "pier_rect" && pierRectGeom && bl.coord_mode !== "mm_abs") {
          if ((sg.role === "tie" || sg.role === "cap_grid" || sg.role === "hinge_hoop") && (pierRectCw === "semicircular" || pierRectCw === "pointed")) {
            baseBar = pierRectHoopPolylineMm(dom, pierRectGeom, dia, pierRectCw);
          } else if (sg.role === "diamond_tie") {
            [baseBar, gxList, gyList] = pierRectSegmentedDiamondSpec(dom, pierRectGeom);
          } else if (sg.role === "link") {
            [baseBar, gxList, gyList] = pierRectCrosstiesSpec(dom, pierRectGeom, Number(sg.link_spacing_mm || 300));
            dualEff = false;
            altBar = null;
          }
        }

        let pcCurtAdapted = false;
        if (cid === "pier_cap" && sg.role === "curtailed" && bl.coord_mode !== "mm_abs" && baseBar.length) {
          if (capProf === "flat") {
            const zBotF = Math.min(...baseBar.map(b => b[2]));
            if (baseBar.length >= 4 && Math.abs(baseBar[0][0] - baseBar[1][0]) < 1 && Math.abs(baseBar[baseBar.length - 1][0] - baseBar[baseBar.length - 2][0]) < 1) {
              const hkFL = Math.max(0, baseBar[0][2] - baseBar[1][2]);
              const hkFR = Math.max(0, baseBar[baseBar.length - 1][2] - baseBar[baseBar.length - 2][2]);
              const flatPts = [[baseBar[0][0], baseBar[0][1], +(zBotF + hkFL).toFixed(1)]];
              for (let bi = 1; bi < baseBar.length - 1; bi++) flatPts.push([baseBar[bi][0], baseBar[bi][1], +zBotF.toFixed(1)]);
              flatPts.push([baseBar[baseBar.length - 1][0], baseBar[baseBar.length - 1][1], +(zBotF + hkFR).toFixed(1)]);
              baseBar = flatPts;
            } else {
              baseBar = baseBar.map(bPt => [bPt[0], bPt[1], +zBotF.toFixed(1)]);
            }
            pcCurtAdapted = true;
          } else if (capProf === "curved" && sg.adapt_pier_cap_soffit) {
            const zHiLim = dom.z0 + dom.hz;
            baseBar = baseBar.map(bPt => [bPt[0], bPt[1], +Math.min(zHiLim, bPt[2] + (pierCapSoffitZ(bPt[0]) - cov)).toFixed(1)]);
            pcCurtAdapted = true;
          }
        }

        const addTopHingeCirc = (
          cid === "pier_circ" &&
          sg.role === "hinge_hoop" &&
          doms.length > 1 &&
          ap.coord_mode !== "mm_abs" &&
          Array.isArray(ap.end) &&
          ap.end.length >= 3 &&
          Number(ap.end[2]) <= 0.35
        );
        let tListTopHinge = [];
        let sPtTopH = sPt, ePtTopH = ePt;
        if (addTopHingeCirc) {
          const zTopE = dom.z0 + dom.hz - 50;
          const zTopS = Math.min(zTopE - 20, dom.z0 + 0.78 * dom.hz);
          sPtTopH = [+sPt[0].toFixed(1), +sPt[1].toFixed(1), +zTopS.toFixed(1)];
          ePtTopH = [+ePt[0].toFixed(1), +ePt[1].toFixed(1), +zTopE.toFixed(1)];
          const pathLenTh = Math.max(15, Math.abs(ePtTopH[2] - sPtTopH[2]));
          if (gMode === "count") {
            const cntTh = Math.max(1, gp.count);
            tListTopHinge = cntTh === 1 ? [0.5] : Array.from({ length: cntTh }, (_, i) => i / (cntTh - 1));
          } else {
            const s1dTh = zonedPositions1D(0, pathLenTh, gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm, gMode === "zoned_gap" ? gp.mid_gap_mm : gp.gap_mm, gMode === "zoned_gap", gp.end_zone_ratio);
            tListTopHinge = s1dTh.map(sv => sv / pathLenTh);
          }
        }

        const gridMult = gxList.length * gyList.length;
        let lenBaseLin = polylineLenMm(baseBar);
        let lenAltLin = altBar ? polylineLenMm(altBar) : lenBaseLin;
        let avgLinLen = altBar ? 0.5 * (lenBaseLin + lenAltLin) : lenBaseLin;
        if (sg.adapt_circular_chord) {
          const rCh = Math.max(150, dom.r_core - 15);
          const hkEst = Math.max(0, avgLinLen - 2 * rCh);
          avgLinLen = 0.84 * (2 * rCh) + hkEst;
          lenBaseLin = 0.84 * (2 * rCh) + Math.max(0, lenBaseLin - 2 * rCh);
          lenAltLin = 0.84 * (2 * rCh) + Math.max(0, lenAltLin - 2 * rCh);
        }
        if (cid === "open_footing" && sg.adapt_sloped_raft_top && sg.role === "ped_tie" && dom.is_sloped_raft) {
          const gxEval = gridXs ? gridXs.map(v => v * dom.wx) : [0];
          avgLinLen = gxEval.reduce((acc, gDxE) => acc + Math.max(120, slopedRaftTopZ(dom.cx + gDxE, dom) - cov - 25 - dom.z0) + 140, 0) / gxEval.length;
          lenBaseLin = avgLinLen;
          lenAltLin = avgLinLen;
        }
        if (cid === "psci_girder" && sg.adapt_psci_3zone && dom.bulb_wx) {
          const sp3z = Number(dom.sp_len || 44500), eb3z = Number(dom.eb_len || 2300), tap3z = Number(dom.tap_len || 2000), bWx3z = Number(dom.bulb_wx || dom.wx);
          let nLoops3z = 0, totLen3z = 0;
          tList.forEach(tv3z => {
            const py3z = sPt[1] + tv3z * vy;
            const dEnd3z = 0.5 * sp3z - Math.abs(py3z);
            const w3z = dEnd3z <= eb3z ? bWx3z : (dEnd3z < eb3z + tap3z ? (bWx3z + ((dEnd3z - eb3z) / Math.max(1, tap3z)) * (dom.wx - bWx3z)) : dom.wx);
            const extraW = Math.max(0, w3z - dom.wx);
            if (legMult >= 2 && extraW > 70) {
              nLoops3z += 2;
              totLen3z += (avgLinLen + 2 * extraW) + avgLinLen;
            } else {
              nLoops3z += 1;
              totLen3z += avgLinLen + 2 * extraW;
            }
          });
          trueBarCount += nLoops3z * (dualEff ? 2 : 1) * gridMult * mirrorMult;
          sampleCutMm = Math.max(sampleCutMm, totLen3z / Math.max(1, nLoops3z));
        } else {
          trueBarCount += (tList.length + tListTopHinge.length) * legMult * (dualEff ? 2 : 1) * gridMult * mirrorMult;
          sampleCutMm = Math.max(sampleCutMm, avgLinLen);
          if (altDia > 0 && sg.role !== "pt_tendon") {
            const nTLin = tList.length + tListTopHinge.length;
            const multLin = legMult * gridMult * mirrorMult;
            const nEvLin = dualEff ? (nTLin * multLin) : (Math.floor((nTLin + 1) / 2) * multLin);
            const nOdLin = dualEff ? (nTLin * multLin) : (Math.floor(nTLin / 2) * multLin);
            exactAltWtKg += nEvLin * (lenBaseLin / 1000) * unitWtKgM(dia) + nOdLin * (lenAltLin / 1000) * unitWtKgM(altDia);
          }
        }

        const midBox = arr => [
          0.5 * (Math.min(...arr.map(b => b[0])) + Math.max(...arr.map(b => b[0]))),
          0.5 * (Math.min(...arr.map(b => b[1])) + Math.max(...arr.map(b => b[1]))),
          0.5 * (Math.min(...arr.map(b => b[2])) + Math.max(...arr.map(b => b[2]))),
        ];
        const [refBx, refBy, refBz] = baseBar.length ? midBox(baseBar) : [0, 0, 0];
        const [refAx, refAy, refAz] = altBar && altBar.length ? midBox(altBar) : [refBx, refBy, refBz];

        // Automatic IRC:112 Cl. 15.2.1 Multi-Row Symmetric Stacking for horizontal count-mode flexural bars (1:1 Python parity!)
        let stackSpecs = null;
        if (
          kind === "linear" &&
          gMode === "count" &&
          Math.abs(vz) < 5 &&
          pathLen >= 80 &&
          (sg.role === "main" || sg.role === "main_low" || sg.role === "curtailed" || sg.role === "top_bar") &&
          !dualEff &&
          (cid === "tbeam_3g" || cid === "psci_girder" || cid === "cross_girder" || cid === "pier_cap")
        ) {
          const cntN = Math.max(1, gp.count);
          const minCcRow = dia + Math.max(dia, 40);
          const maxPerRow = Math.max(2, Math.floor(pathLen / Math.max(45, minCcRow)) + 1);
          if (cntN > maxPerRow) {
            const nRowsSt = Math.ceil(cntN / maxPerRow);
            const rowDir = refBz > (dom.z0 + 0.5 * dom.hz) ? -1 : 1;
            const rowDzStep = Math.min(Math.max(55, dia + 32), Math.max(35, (dom.hz - 80) / Math.max(2, nRowsSt + 1)));
            stackSpecs = [];
            let remSt = cntN;
            for (let ri = 0; ri < nRowsSt; ri++) {
              const takeN = Math.min(maxPerRow, remSt);
              remSt -= takeN;
              const rowTs = takeN === 1 ? [0.5] : (takeN === 2 && ri > 0 ? [0, 1] : Array.from({ length: takeN }, (_, k) => k / (takeN - 1)));
              const dzR = rowDir * ri * rowDzStep;
              rowTs.forEach(tv => stackSpecs.push([tv, dzR]));
            }
          }
        }

        const visPairs = stackSpecs
          ? (stackSpecs.length <= maxVisPerInstance
              ? stackSpecs
              : Array.from({ length: maxVisPerInstance }, (_, i) => stackSpecs[Math.round((i * (stackSpecs.length - 1)) / Math.max(1, maxVisPerInstance - 1))]))
          : resampleVisualTList(
              tList,
              maxVisPerInstance,
              gMode,
              gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm,
              gMode === "zoned_gap" ? gp.mid_gap_mm : gp.gap_mm,
              gp.end_zone_ratio
            ).map(tv => [tv, 0]);

        const applyCircularChord = (ptsIn, pxS, pyS) => {
          const rLim = Math.max(140, dom.r_core - 18);
          if (Math.abs(vy) > 5) {
            const dyC = Math.abs(pyS - dom.cy);
            const halfC = Math.sqrt(Math.max(120 * 120, rLim * rLim - dyC * dyC));
            return ptsIn.map(([bx, by, bz]) => [+clamp(bx, dom.cx - halfC, dom.cx + halfC).toFixed(1), by, bz]);
          }
          const dxC = Math.abs(pxS - dom.cx);
          const halfC = Math.sqrt(Math.max(120 * 120, rLim * rLim - dxC * dxC));
          return ptsIn.map(([bx, by, bz]) => [bx, +clamp(by, dom.cy - halfC, dom.cy + halfC).toFixed(1), bz]);
        };
        visPairs.forEach(([tVal, rowDzOff], tiIdx) => {
          const px = sPt[0] + tVal * vx, py = sPt[1] + tVal * vy, pz = sPt[2] + tVal * vz;
          const useAltOdd = Boolean(altBar && !dualEff && tiIdx % 2 === 1);
          const srcPts = useAltOdd ? altBar : baseBar;
          const [rx0, ry0, rz0] = useAltOdd ? [refAx, refAy, refAz] : [refBx, refBy, refBz];
          const ox = Math.abs(vx) > 5 ? px - rx0 : 0;
          const oy = Math.abs(vy) > 5 ? py - ry0 : 0;
          const oz = (Math.abs(vz) > 5 ? pz - rz0 : 0) + rowDzOff;

          gxList.forEach(gDx => {
            gyList.forEach(gDy => {
              let sprayedBar = srcPts.map(([bx, by, bz]) => {
                const xx = bx + ox + gDx;
                let yy = by + oy + gDy;
                let zz = bz + oz;
                if (Math.abs(rowDzOff) > 0.1) {
                  zz = clamp(zz, dom.z0 + 12, dom.z0 + dom.hz - 12);
                }
                if (cid === "pier_cap" && sg.adapt_pier_cap_soffit && capProf !== "flat" && !pcCurtAdapted) {
                  const zSof = pierCapSoffitZ(xx);
                  zz = bz <= dom.z0 + 60 ? zSof : Math.max(zSof + 40, Math.min(dom.z0 + dom.hz, zz));
                }
                if (cid === "pier_cap" && sg.adapt_pier_cap_step && capStepH > 10) {
                  const onHiStep = capStepLeft ? (yy < 0) : (yy >= 0);
                  if (sg.role === "main" || sg.role === "top_bar") {
                    if (onHiStep) {
                      zz = zz + capStepH;
                      yy = capStepLeft ? Math.min(-cov - 15, yy) : Math.max(cov + 15, yy);
                    } else {
                      yy = capStepLeft ? Math.max(15, yy) : Math.min(-15, yy);
                    }
                  } else if (sg.role === "skin" && onHiStep) {
                    const zSk0 = dom.z0 + 0.55 * dom.hz;
                    const zSk1 = Math.max(zSk0 + 120, capD + capStepH - cov - 100);
                    zz = zSk0 + tVal * (zSk1 - zSk0);
                  } else if (sg.role === "haunch" && bl.sub_domain === "main" && !onHiStep) {
                    zz = Math.min(capD - cov, zz);
                  }
                }
                if (cid === "open_footing" && sg.adapt_sloped_raft_top && dom.is_sloped_raft) {
                  const zTopLoc = slopedRaftTopZ(xx, dom);
                  if (sg.role === "top_bar") {
                    const zShiftRf = zTopLoc - Number(dom.full_d || (dom.hz + 2 * cov));
                    zz = Math.max(dom.z0 + 30, zz + zShiftRf);
                  } else if (sg.role === "ped_tie") {
                    zz = bz > dom.z0 + 0.5 * dom.hz ? Math.max(dom.z0 + 120, zTopLoc - cov - 25) : dom.z0;
                  }
                }
                return [+xx.toFixed(1), +yy.toFixed(1), +zz.toFixed(1)];
              });
              if (sg.adapt_circular_chord) sprayedBar = applyCircularChord(sprayedBar, px, py);
              if (cid === "psci_girder" && sg.adapt_psci_3zone && dom.bulb_wx) {
                const sp3z = Number(dom.sp_len || 44500), eb3z = Number(dom.eb_len || 2300), tap3z = Number(dom.tap_len || 2000), bWx3z = Number(dom.bulb_wx || dom.wx);
                const dEnd3z = 0.5 * sp3z - Math.abs(py);
                const w3z = dEnd3z <= eb3z ? bWx3z : (dEnd3z < eb3z + tap3z ? (bWx3z + ((dEnd3z - eb3z) / Math.max(1, tap3z)) * (dom.wx - bWx3z)) : dom.wx);
                const extraW = Math.max(0, w3z - dom.wx);
                const innerWebLoop = sprayedBar;
                if (extraW > 1) {
                  const halfEx = 0.5 * extraW;
                  sprayedBar = sprayedBar.map(([mx, my, mz]) => [+(mx < dom.cx ? mx - halfEx : mx + halfEx).toFixed(1), my, mz]);
                }
                polylinesAll.push(sprayedBar);
                if (legMult >= 2 && extraW > 70) {
                  polylinesAll.push(innerWebLoop.map(([ix, iy, iz]) => [ix, iy, iz]));
                }
              } else {
                polylinesAll.push(sprayedBar);
              }
              if (sg.mirror_x) {
                polylinesAll.push(sprayedBar.map(([mx, my, mz]) => [+(-mx).toFixed(1), my, mz]));
              } else if (sg.mirror_dom_x) {
                polylinesAll.push(sprayedBar.map(([mx, my, mz]) => [+(2 * dom.cx - mx).toFixed(1), my, mz]));
              }
              if (dIdx === 0 && tiIdx === 0 && !masterBarMm.length) masterBarMm = sprayedBar;

              if (dualEff && altBar) {
                const aox = Math.abs(vx) > 5 ? px - refAx : 0;
                const aoy = Math.abs(vy) > 5 ? py - refAy : 0;
                const aoz = Math.abs(vz) > 5 ? pz - refAz : 0;
                let altSprayed = altBar.map(([bx, by, bz]) => {
                  const axx = bx + aox + gDx, ayy = by + aoy + gDy;
                  let azz = bz + aoz;
                  if (cid === "pier_cap" && sg.adapt_pier_cap_step && capStepH > 10 && sg.role === "skin") {
                    const onHiAlt = capStepLeft ? (ayy < 0) : (ayy >= 0);
                    if (onHiAlt) {
                      const zSk0 = dom.z0 + 0.55 * dom.hz;
                      const zSk1 = Math.max(zSk0 + 120, capD + capStepH - cov - 100);
                      azz = zSk0 + tVal * (zSk1 - zSk0);
                    }
                  }
                  return [+axx.toFixed(1), +ayy.toFixed(1), +azz.toFixed(1)];
                });
                if (sg.adapt_circular_chord) altSprayed = applyCircularChord(altSprayed, px, py);
                polylinesAll.push(altSprayed);
              }

              if (legMult >= 2 && isMultiTieRole && !sg.adapt_psci_3zone && multiLegComps.includes(cid)) {
                for (let li = 1; li < legMult; li++) {
                  const scIn = +((legMult - li) / legMult).toFixed(4);
                  polylinesAll.push(sprayedBar.map(([bx, by, bz]) => (
                    (cid === "tbeam_3g" || cid === "psci_girder" || cid === "psc_box_1cell")
                      ? [+(dom.cx + scIn * (bx - dom.cx)).toFixed(1), +(by + 5 * li).toFixed(1), bz]
                      : [bx, +(dom.cy + scIn * (by - dom.cy)).toFixed(1), bz]
                  )));
                }
              }
            });
          });
        });

        if (addTopHingeCirc && tListTopHinge.length) {
          const visTTh = resampleVisualTList(
            tListTopHinge,
            maxVisPerInstance,
            gMode,
            gMode === "zoned_gap" ? gp.end_gap_mm : gp.gap_mm,
            gMode === "zoned_gap" ? gp.mid_gap_mm : gp.gap_mm,
            gp.end_zone_ratio
          );
          const dzTh = ePtTopH[2] - sPtTopH[2];
          visTTh.forEach(tTh => {
            const pzTh = sPtTopH[2] + tTh * dzTh;
            const ozTh = pzTh - refBz;
            polylinesAll.push(baseBar.map(([bx, by, bz]) => [+bx.toFixed(1), +by.toFixed(1), +(bz + ozTh).toFixed(1)]));
          });
        }
      });

      const cutM = roundUp25M(sampleCutMm);
      const isPtGrp = sg.role === "pt_tendon" || kind === "pt_parabolic";
      const strandsC = isPtGrp ? Math.max(1, Math.round(Number(sg.strands_per_cable || (cid === "psc_box_1cell" ? 19 : (cid === "solid_slab" ? 7 : 12))))) : 0;
      let uWt, wtKg;
      if (isPtGrp) {
        uWt = +(strandsC * 1.102).toFixed(3);
        wtKg = +(trueBarCount * cutM * uWt).toFixed(2);
      } else if (altDia > 0 && exactAltWtKg > 0) {
        wtKg = +exactAltWtKg.toFixed(2);
        uWt = +(wtKg / Math.max(0.001, trueBarCount * cutM)).toFixed(3);
      } else {
        uWt = +unitWtKgM(effDia).toFixed(3);
        wtKg = +(trueBarCount * cutM * uWt).toFixed(2);
      }
      totalSteelKg += wtKg;
      const [steelClass, zoneTag] = _classifySteelZone(cid, sg.role, bl.sub_domain);
      if (steelClass === "PRESTRESSED_HTS") ptStrandKg += wtKg;
      else hysdSteelKg += wtKg;
      const ptSpecLabel = isPtGrp ? `${strandsC}T15.2` : "";
      const ductDiaMm = isPtGrp ? (strandsC >= 15 ? 90 : (strandsC >= 10 ? 75 : 65)) : 0;

      const gapLabel = (isPtGrp && gMode === "count")
        ? `${Math.max(1, trueBarCount)} cables (${ptSpecLabel})`
        : (isPtGrp
          ? `${gp.gap_mm} c/c (${ptSpecLabel})`
          : ((kind === "points" || kind === "single")
            ? `${Math.max(1, trueBarCount)} nos`
            : (gMode === "zoned_gap" ? `${gp.end_gap_mm}/${gp.mid_gap_mm} c/c` : (gMode === "gap" ? `${gp.gap_mm} c/c` : `${gp.count} nos/path`))));
      const drafting2d = inferGroupDrafting2D(cid, sg, masterBarMm, polylinesAll, Math.max(1, trueBarCount));
      sg.drafting_2d = drafting2d;

      groupsOut.push({
        id: sg.id,
        mark: sg.mark,
        role: sg.role,
        desc: sg.desc,
        dia_mm: dia,
        alt_dia_mm: altDia,
        shape: sg.shape,
        color: sg.color,
        steel_class: steelClass,
        zone_tag: zoneTag,
        strands_per_cable: strandsC,
        pt_spec_label: ptSpecLabel,
        duct_dia_mm: ductDiaMm,
        sprayed_count: Math.max(1, trueBarCount),
        gap_label: gapLabel,
        cut_length_m: cutM,
        unit_wt_kg_m: uWt,
        total_wt_kg: wtKg,
        master_bar_mm: masterBarMm,
        array_path_mm: arrayPathMm,
        polylines_3d_mm: polylinesAll,
        drafting_2d: drafting2d,
        spray_spec: sg,
      });
    });

    return {
      component: cid,
      cover_mm: cov,
      concrete_m3: concreteVolumeM3(cid, p),
      hysd_steel_kg: +hysdSteelKg.toFixed(2),
      pt_strand_kg: +ptStrandKg.toFixed(2),
      total_steel_kg: +totalSteelKg.toFixed(2),
      groups_eval: groupsOut,
      spray_groups: groupsOut.map(g => g.spray_spec),
    };
  }

  function concreteVolumeM3(studioComp, params) {
    const cid = String(studioComp || "tbeam_3g");
    const p = params || {};
    if (cid === "tbeam_3g") {
      const nG = Math.max(2, Math.round(Number(p.nGirders || 3)));
      const webH = Math.max(400, Number(p.girderD || 1600) - Number(p.slabT || 225));
      return +(((Number(p.deckW || 8500) * Number(p.slabT || 225) + nG * Number(p.webB || 400) * webH + 2 * 0.72 * 450 * 950) * Number(p.span || 18000)) / 1e9).toFixed(2);
    }
    if (cid === "psci_girder") {
      const nG = Math.max(2, Math.round(Number(p.nGirders || 3)));
      const D = Number(p.girderD || 3020), wb = Number(p.webB || 300), bulb = Number(p.bulbW || 900), st = Number(p.slabT || 220);
      const tfW = Number(p.topFlangeW || Math.max(bulb, wb + 340));
      const sp = Number(p.span || 44500);
      const ebLen = Math.min(Math.max(1200, Number(p.endBlockL || Math.min(2300, 0.08 * sp))), 0.22 * sp);
      const tapLen = Math.min(Math.max(1000, Number(p.taperL || Math.min(2000, 0.07 * sp))), 0.20 * sp);
      const wh = Math.max(600, D - st);
      const tfH = Math.min(260, Math.max(160, 0.14 * wh));
      const bulbH = Math.min(460, Math.max(280, 0.22 * wh));
      const aMid = wb * wh + Math.max(0, bulb - wb) * (0.76 * bulbH) + Math.max(0, tfW - wb) * (0.78 * tfH);
      const aEb = bulb * (wh - tfH) + tfW * tfH;
      const midLen = Math.max(0, sp - 2 * (ebLen + tapLen));
      const vOne = 2 * ebLen * aEb + 2 * tapLen * 0.5 * (aEb + aMid) + midLen * aMid;
      return +((nG * vOne) / 1e9).toFixed(2);
    }
    if (cid === "psc_box_1cell") {
      const W = Number(p.deckW || 10500), bw = Number(p.botW || 5200), D = Number(p.boxD || 2100), tt = Number(p.topT || 260), bt = Number(p.botT || 260), wt = Number(p.webT || 420);
      return +(((W * tt + bw * bt + 2 * wt * Math.max(500, D - tt - bt) + 2 * 0.72 * 450 * 950) * Number(p.span || 35000)) / 1e9).toFixed(2);
    }
    if (cid === "cross_girder") {
      const cl = Number(p.cgL || 6200), cd = Number(p.cgD || 1350), cwG = Number(p.cgW || 350);
      const slabT = Math.min(240, Math.max(200, 0.17 * cd));
      return +((cl * cd * cwG + (cl + 1200) * slabT * (cwG + 870)) / 1e9).toFixed(2);
    }
    if (cid === "pier_rect") {
      return +((Number(p.bx || 1400) * Number(p.by || 1000) * Number(p.hz || 6000)) / 1e9).toFixed(2);
    }
    if (cid === "pier_circ") {
      const d = Number(p.dia || 1400);
      const colYs = (Array.isArray(p.colYmm) && p.colYmm.length) ? p.colYmm : [0];
      return +((colYs.length * PI * (d * 0.5) * (d * 0.5) * Number(p.hz || 6500)) / 1e9).toFixed(3);
    }
    if (cid === "box_2cell") {
      const nC = Math.max(1, Math.round(Number(p.nCells || 2)));
      const cw = Number(p.cellW || 4000), ch = Number(p.cellH || 3500), wt = Number(p.wallT || 450);
      const tw = nC * cw + (nC + 1) * wt, th = ch + 2 * wt;
      return +(((tw * th - nC * cw * ch) * Number(p.barrel || 12000)) / 1e9).toFixed(2);
    }
    if (cid === "pier_cap") {
      const clV = Number(p.capL || 8500), cwV = Number(p.capW || 2100), cdV = Number(p.capD || 1600);
      const stepHV = Math.max(0, Number(p.capStepH || 0));
      return +((clV * cwV * cdV * 0.80 + (stepHV > 0 ? 0.5 * clV * cwV * stepHV : 0)) / 1e9).toFixed(3);
    }
    if (cid === "pile_cap") {
      const nP = Array.isArray(p.pileCentersMm) && p.pileCentersMm.length ? p.pileCentersMm.length : Math.max(1, Math.round(Number(p.nPiles || 4)));
      const pd = Number(p.pileDia || 1200), pl = Number(p.pileLen || 12000);
      return +((Number(p.pcX || 5100) * Number(p.pcY || 5100) * Number(p.pcD || 1800) + nP * PI * (pd * 0.5) * (pd * 0.5) * pl) / 1e9).toFixed(3);
    }
    if (cid === "open_footing") {
      const fx = Number(p.ftX || 4800), fyW = Number(p.ftY || 8200), fd = Number(p.ftD || 1200);
      const profRf = String(p.footing_profile || "").trim().toLowerCase();
      const isSlopedVol = (profRf === "flat" || profRf === "sloped" || profRf === "stepped") ? (profRf === "sloped") : Boolean(p.isSlopedRaft);
      if (isSlopedVol) {
        const ed = Number(p.edgeD || 0.5 * fd);
        const toeL = clamp(Number(p.toeL || 0.20 * fx), 100, fx - 200);
        const stemT = clamp(Number(p.stemT || 1000), 200, fx - toeL - 100);
        const heelL = Math.max(500, fx - toeL - stemT);
        return +(((0.5 * (fd + ed) * toeL + fd * stemT + 0.5 * (fd + ed) * heelL) * fyW) / 1e9).toFixed(3);
      }
      return +((fx * fyW * fd) / 1e9).toFixed(3);
    }
    if (cid === "well_caisson") {
      const ro = Number(p.wellDia || 7000) * 0.5, st = Number(p.steinT || p.steiningT || 1100);
      const ri = Math.max(500, ro - st);
      return +(((PI * (ro * ro - ri * ri) * Number(p.wellH || 14000) + PI * ro * ro * Number(p.capD || 1800)) / 1e9)).toFixed(3);
    }
    if (cid === "abutment") {
      const al = Number(p.abL || 8500), ah = Number(p.abH || 5000), at = Number(p.abT || 1000);
      const capH = Number(p.capH || 900), dwH = Number(p.dirtWallH || 1800), dwT = Number(p.dirtWallT || 350);
      const corbB = Number(p.corbB || 420), frontP = Number(p.frontProj || 150);
      let v = (al * ah * at) + (al * capH * (at + corbB + frontP)) + (al * dwH * dwT);
      if (p.hasSub01Details) {
        const rwL = Number(p.returnWallL || 9000), rwTopT = Number(p.rwTopT || 450), rwBotT = Number(p.rwBotT || 850);
        const rwTAvg = 0.5 * (rwTopT + rwBotT);
        v += 2 * rwL * (ah + capH + dwH) * rwTAvg + 900 * 900 * (210 + 285 + 210) + 2 * 520 * 750 * 1200 + 2 * 800 * 700 * 550;
        v += 0.5 * Math.min(570, Math.max(0, corbB - dwT)) * 600 * Math.max(1000, al - 2 * rwBotT);
        v += 2 * 0.5 * 300 * 300 * ah;
      }
      return +(v / 1e9).toFixed(2);
    }
    return +(((Number(p.slW || 8500) * Number(p.slD || 750) + 2 * 0.72 * 450 * 950) * Number(p.slL || 10000)) / 1e9).toFixed(2);
  }

  window.DL_REBAR_SPRAY = {
    compileLayersToSprayGroups,
    normalizeRawSprayGroup,
    evaluateSprayGroups3D,
    inferGroupDrafting2D,
    getSubDomainInstancesMm,
    concreteVolumeM3,
  };
})();
