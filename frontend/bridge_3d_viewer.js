/* Design Line Smart Bridge v6.0 — 1:1 Engineering-Accurate Parametric 3D Bridge & IS:2502 Line-Rebar Engine (Three.js WebGL)
 * - Non-destructive 2D | 3D toggle mounted directly on the Main App hero sketch card (Rule K-19).
 * - Authentic 1:1 3D Geometry across ALL 12 Bridge Types & ALL Bridge Sizes (6m Culvert to 1500m Suspension,
 *   1-4 Lanes, 0-2 Footpaths, 0-45 deg Channel-Aligned Skew, Open/Raft/Pile/Well Foundations):
 *     1. slab   : Cambered RCC Solid Slab + Edge Kerbs/Barriers + Bearings
 *     2. tbeam  : 5-Zone Lofted RCC Bulb-T Girders + Haunches + Skewed/Staggered End & Int Cross-Girders
 *     3. psci   : Precast Post-Tensioned PSC I-Girders (End-Block -> Flare -> Bulb-I) + Parabolic PT Tendons + Cast-in-Situ Deck & Diaphragms
 *     4. box    : Hollow Single/Multi-Cell Trapezoidal PSC Box Girder + Internal Pier/End Diaphragms with Access Openings
 *     5. boxb   : Monolithic Multi-Cell RCC Rigid-Frame Box Culvert + 45 deg Corner Haunches + Flared Wingwalls + Apron + Earth Cushion
 *     6. splate : Welded E350 Steel I-Girders + Concrete Haunches + Bearing/Intermediate Web Stiffeners + Cross-Frame K-Bracing
 *     7. sbox   : Open-Top Trapezoidal Steel Composite Tub Girders + Internal K-Bracing + Composite RCC Deck
 *     8. truss  : True 3D Through / Deck Steel Truss (Warren / Warren-V / Pratt / Howe / K) + Portal & Wind X-Bracing + Floorbeams + Stringers
 *     9. arch   : Bowstring Steel Tied Arch (Twin Parabolic Box Ribs + Overhead K-Struts + Tie Girders + Vertical Hangers + Floorbeams)
 *    10. cs     : 3-Span (Ls+Lm+Ls) Cable-Stayed Bridge + Twin 3D H-Frame Concrete Pylons + Dual-Plane Fan/Harp/Semi-Fan Stays + Tower Foundations
 *    11. extra  : 3-Span (Ls+Lm+Ls) Extradosed Haunched Parabolic Box Girder (Dpy -> Dd) + Twin Extradosed Pylons & Stays
 *    12. susp   : 3-Span (Ls+Lm+Ls) Suspension Bridge + Tall Portal Towers + Gravity Cable Anchorages + Parabolic Main Cables & Hangers
 * - Indian Standard (IS:2502 / SP:34 / IRC:112-2020) 3D Rebar Arrangement rendered strictly as CRISP VECTOR LINES (0 Solid Cylinders!)
 *   with true mandrel bend arcs, 90 deg L-bends (12d), 135 deg seismic stirrup inward hooks (max(10d, 75mm)), 45 deg cranked bars,
 *   helical spirals + starter dowels, 2-way U-bar footing/pile-cap mats, 45 deg box haunch bars, and parabolic PT tendons,
 *   plus structured `rebar_detail` Bar-Mark data ready for 2D GAD & Reinforcement drawings across all possible bridge solutions.
 */
(function () {
  "use strict";

  const PI = Math.PI;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const r3 = v => Math.round(Number(v || 0) * 1000) / 1000;

  const state3d = {
    mode: "2d", // "2d" | "3d" — user toggles freely; 2D stays 100% preserved
    expanded: false,
    xray: false,
    showRebar: false,
    rebarFilters: { super: true, deck: true, pier: true, found: true, abut: true },
    compVis: {
      deck: true, barrier: true, girder: true, bearing: true,
      pier: true, abut: true, wing: true, approach: true, found: true,
    },
    showSite: true,
    showEarth: true,
    showWater: true,
    showScour: true,
    showEdges: true,
    showLabels: true,
    clipAxis: "none", // "none" | "long" | "trans"
    clipPct: 0,       // -100 .. +100
    renderer: null,
    scene: null,
    camera: null,
    gridHelper: null,
    rootGroup: null,
    bridgeGroup: null,
    siteGroup: null,
    rebarGroup: null,
    edgeGroup: null,
    clipPlane: null,
    animId: null,
    needsRender: true,
    lastSig: "",
    canonicalGeo: null,
    bounds: { minX: -20, maxX: 20, minY: -8, maxY: 8, minZ: -8, maxZ: 8, spanL: 36, deckW: 8.5 },
    camSpherical: { theta: -0.68, phi: 1.16, radius: 52, targetX: 0, targetY: -1.5, targetZ: 0 },
    pointer: { down: false, button: 0, x: 0, y: 0 },
    labelsData: [],
  };

  // =========================================================================
  // 1. INDIAN STANDARD (IS:2502 / SP:34 / IRC:112-2020) VECTOR REBAR PRIMITIVES
  //    Produces exact 3D centerline polylines with rounded mandrel arcs, 90° L-hooks,
  //    135° seismic stirrup hooks, 45° cranks & helical spirals (ZERO solid cylinders!)
  // =========================================================================
  function is2502MandrelRadiusM(diaMm) {
    // IS:2502 Table II (High-Yield Deformed Bars Fe500D): internal mandrel radius = 2.5d (<=20mm) or 4.0d (>20mm)
    const mult = diaMm <= 20 ? 2.5 : 4.0;
    return ((mult + 0.5) * diaMm) / 1000;
  }

  function is2502Hook90TailM(diaMm) {
    // IS:2502 90° standard bend straight extension = max(12d, 150 mm)
    return Math.max(0.12, (12 * diaMm) / 1000);
  }

  function is2502Hook135TailM(diaMm) {
    // IS:13920 / IRC:112 Cl. 16.5.2 seismic 135° hook straight tail = max(10d, 75 mm)
    return Math.max(0.075, (10 * diaMm) / 1000);
  }

  function polylineLengthM(pts) {
    let L = 0;
    for (let i = 1; i < pts.length; i++) {
      const dx = pts[i][0] - pts[i - 1][0];
      const dy = pts[i][1] - pts[i - 1][1];
      const dz = pts[i][2] - pts[i - 1][2];
      L += Math.hypot(dx, dy, dz);
    }
    return L;
  }

  // Fillet sharp 3D polyline corners with true IS:2502 circular mandrel arcs (3 arc subdivisions per bend)
  function filletPolyline3D(corners, radiusM) {
    if (!corners || corners.length <= 2 || radiusM <= 0.002) return corners;
    const out = [corners[0].slice()];
    for (let i = 1; i < corners.length - 1; i++) {
      const pPrev = corners[i - 1];
      const pCur = corners[i];
      const pNext = corners[i + 1];
      const v1 = [pPrev[0] - pCur[0], pPrev[1] - pCur[1], pPrev[2] - pCur[2]];
      const v2 = [pNext[0] - pCur[0], pNext[1] - pCur[1], pNext[2] - pCur[2]];
      const L1 = Math.hypot(v1[0], v1[1], v1[2]);
      const L2 = Math.hypot(v2[0], v2[1], v2[2]);
      if (L1 < 1e-4 || L2 < 1e-4) continue;
      const u1 = [v1[0] / L1, v1[1] / L1, v1[2] / L1];
      const u2 = [v2[0] / L2, v2[1] / L2, v2[2] / L2];
      const dot = clamp(u1[0] * u2[0] + u1[1] * u2[1] + u1[2] * u2[2], -0.999, 0.999);
      const halfAng = Math.acos(dot) / 2;
      if (halfAng > PI * 0.48 || halfAng < 0.05) {
        out.push(pCur.slice());
        continue;
      }
      const tanHalf = Math.tan(halfAng);
      const trim = Math.min(radiusM / Math.max(0.08, tanHalf), L1 * 0.42, L2 * 0.42);
      const effR = trim * tanHalf;
      const tStart = [pCur[0] + u1[0] * trim, pCur[1] + u1[1] * trim, pCur[2] + u1[2] * trim];
      const tEnd = [pCur[0] + u2[0] * trim, pCur[1] + u2[1] * trim, pCur[2] + u2[2] * trim];
      const bis = [u1[0] + u2[0], u1[1] + u2[1], u1[2] + u2[2]];
      const bisL = Math.hypot(bis[0], bis[1], bis[2]);
      if (bisL < 1e-5) {
        out.push(pCur.slice());
        continue;
      }
      const distC = effR / Math.max(0.08, Math.sin(halfAng));
      const cPt = [pCur[0] + (bis[0] / bisL) * distC, pCur[1] + (bis[1] / bisL) * distC, pCur[2] + (bis[2] / bisL) * distC];
      const rA = [tStart[0] - cPt[0], tStart[1] - cPt[1], tStart[2] - cPt[2]];
      const rB = [tEnd[0] - cPt[0], tEnd[1] - cPt[1], tEnd[2] - cPt[2]];
      const sweep = PI - 2 * halfAng;
      const nArc = 3;
      out.push(tStart);
      for (let s = 1; s < nArc; s++) {
        const f = s / nArc;
        const wA = Math.sin((1 - f) * sweep) / Math.max(1e-5, Math.sin(sweep));
        const wB = Math.sin(f * sweep) / Math.max(1e-5, Math.sin(sweep));
        out.push([
          cPt[0] + wA * rA[0] + wB * rB[0],
          cPt[1] + wA * rA[1] + wB * rB[1],
          cPt[2] + wA * rA[2] + wB * rB[2],
        ]);
      }
      out.push(tEnd);
    }
    out.push(corners[corners.length - 1].slice());
    return out;
  }

  // Exact IS:2502 Shape E / IS:13920 / IRC:112 Cl. 16.5.2 Planar Closed Rectangular Stirrup
  // Wraps BOTH ends by a true 135° circular mandrel arc around the top-right corner bar into the confined core
  // with zero acute fold-back kinks and zero boundary overshoot outside [a0, a1] x [b0, b1]!
  function makePlanarClosedStirrup135(a0, a1, b0, b1, diaMm, mapABW) {
    const loA = Math.min(a0, a1), hiA = Math.max(a0, a1);
    const loB = Math.min(b0, b1), hiB = Math.max(b0, b1);
    const W = Math.max(0.04, hiA - loA);
    const H = Math.max(0.04, hiB - loB);
    const R = Math.min(is2502MandrelRadiusM(diaMm), W * 0.26, H * 0.26);
    const hkMax = Math.max(0.025, Math.min((W - 1.85 * R) * 0.92, (H - 1.85 * R) * 0.92));
    const hk = Math.min(is2502Hook135TailM(diaMm), hkMax);
    const dW = (diaMm / 1000) * 0.65;
    const S45 = Math.SQRT1_2;

    const cTR = [hiA - R, hiB - R];
    const cTL = [loA + R, hiB - R];
    const cBL = [loA + R, loB + R];
    const cBR = [hiA - R, loB + R];

    const pts = [];
    // Hook 1: starts in confined core -> wraps 135° CCW (-45° to +90°) around top-right corner bar onto TOP leg
    const pStartArc = [cTR[0] + S45 * R, cTR[1] - S45 * R];
    pts.push(mapABW(pStartArc[0] - S45 * hk, pStartArc[1] - S45 * hk, -dW));
    for (let k = 0; k <= 4; k++) {
      const ang = -PI * 0.25 + (0.75 * PI * k) / 4;
      const wOff = -dW * (1 - k / 4);
      pts.push(mapABW(cTR[0] + R * Math.cos(ang), cTR[1] + R * Math.sin(ang), wOff));
    }
    // Top-left 90° mandrel arc (+90° to +180°)
    for (let k = 0; k <= 3; k++) {
      const ang = PI * 0.5 + (0.5 * PI * k) / 3;
      pts.push(mapABW(cTL[0] + R * Math.cos(ang), cTL[1] + R * Math.sin(ang), 0));
    }
    // Bottom-left 90° mandrel arc (+180° to +270°)
    for (let k = 0; k <= 3; k++) {
      const ang = PI + (0.5 * PI * k) / 3;
      pts.push(mapABW(cBL[0] + R * Math.cos(ang), cBL[1] + R * Math.sin(ang), 0));
    }
    // Bottom-right 90° mandrel arc (+270° to +360°)
    for (let k = 0; k <= 3; k++) {
      const ang = PI * 1.5 + (0.5 * PI * k) / 3;
      pts.push(mapABW(cBR[0] + R * Math.cos(ang), cBR[1] + R * Math.sin(ang), dW * 0.25 * (k / 3)));
    }
    // Hook 2: rises along RIGHT leg -> wraps 135° CCW (0° to +135°) around top-right corner bar -> plunges 45° into core!
    for (let k = 0; k <= 4; k++) {
      const ang = (0.75 * PI * k) / 4;
      const wOff = dW * (0.25 + 0.75 * (k / 4));
      pts.push(mapABW(cTR[0] + R * Math.cos(ang), cTR[1] + R * Math.sin(ang), wOff));
    }
    const pEndArc = [cTR[0] - S45 * R, cTR[1] + S45 * R];
    pts.push(mapABW(pEndArc[0] - S45 * hk, pEndArc[1] - S45 * hk, +dW));
    return pts;
  }

  // General Convex Polygon Closed 135° Seismic Stirrup (for splayed T-bulbs & inclined PSC box webs!)
  // ringCCW = [[a, b], ...] ordered CCW with ringCCW[0] at top-right corner; wraps 135° around ringCCW[0] into core!
  function makeClosedPolygonStirrup135(ringCCW, diaMm, mapABW) {
    if (!ringCCW || ringCCW.length < 3) return [];
    const m = ringCCW.length;
    const R = is2502MandrelRadiusM(diaMm);
    const p0 = ringCCW[0];
    const pPrev = ringCCW[m - 1];
    const pNext = ringCCW[1];
    const vInEdge = [p0[0] - pPrev[0], p0[1] - pPrev[1]];
    const vOutEdge = [pNext[0] - p0[0], pNext[1] - p0[1]];
    const lenIn = Math.max(1e-4, Math.hypot(vInEdge[0], vInEdge[1]));
    const lenOut = Math.max(1e-4, Math.hypot(vOutEdge[0], vOutEdge[1]));
    const eIn = [vInEdge[0] / lenIn, vInEdge[1] / lenIn];
    const eOut = [vOutEdge[0] / lenOut, vOutEdge[1] / lenOut];
    // Unit inward bisector at p0 pointing into the polygon interior
    const bx = -eIn[0] + eOut[0], by = -eIn[1] + eOut[1];
    const bLen = Math.max(1e-4, Math.hypot(bx, by));
    const bIn = [bx / bLen, by / bLen];
    const sOff = Math.min(R * 1.45, lenIn * 0.28, lenOut * 0.28);
    const hk = Math.min(is2502Hook135TailM(diaMm), Math.min(lenIn, lenOut) * 0.36);
    const dW = (diaMm / 1000) * 0.65;

    const pEntry = [p0[0] - eIn[0] * sOff, p0[1] - eIn[1] * sOff];
    const pExit = [p0[0] + eOut[0] * sOff, p0[1] + eOut[1] * sOff];
    const raw3D = [
      mapABW(pEntry[0] + bIn[0] * hk, pEntry[1] + bIn[1] * hk, -dW),
      mapABW(pEntry[0], pEntry[1], -dW * 0.5),
      mapABW(p0[0], p0[1], -dW * 0.2),
    ];
    for (let k = 1; k < m; k++) {
      raw3D.push(mapABW(ringCCW[k][0], ringCCW[k][1], 0));
    }
    raw3D.push(
      mapABW(p0[0], p0[1], +dW * 0.4),
      mapABW(pExit[0], pExit[1], +dW * 0.8),
      mapABW(pExit[0] + bIn[0] * hk, pExit[1] + bIn[1] * hk, +dW)
    );
    return filletPolyline3D(raw3D, Math.min(R, sOff * 0.75));
  }

  // IS:2502 Shape E — Closed Rectangular Stirrup in Y-Z plane at station xCh with TWO 135° inward seismic hooks!
  function makeIS2502StirrupYZ(xCh, y0, y1, z0, z1, diaMm) {
    return makePlanarClosedStirrup135(y0, y1, z0, z1, diaMm, (y, z, wOff) => [xCh + wOff, y, z]);
  }

  // IS:2502 / IRC:112 Cl. 16.2.3 Helical Spiral with flat anchor turns & exact tangent 135° inward seismic hooks!
  function makeIS2502SpiralPoints(centerFn, radiusM, zBot, zTop, pitchM, diaMm) {
    const H = Math.max(0.2, zTop - zBot);
    const nTurns = clamp(H / Math.max(0.08, pitchM), 4, 28);
    const segsPerTurn = 14;
    const totalSteps = Math.round(nTurns * segsPerTurn);
    const Rm = Math.min(is2502MandrelRadiusM(diaMm), radiusM * 0.22);
    const hk = Math.min(is2502Hook135TailM(diaMm), radiusM * 0.46);
    const S45 = Math.SQRT1_2;
    const pts = [];

    // Bottom 135° inward seismic hook wrapping smoothly onto 0.5 flat anchor turn (zero V-kink!)
    const cBot = centerFn(zBot);
    const cmBot = [cBot[0] + radiusM - Rm, cBot[1]];
    const pBotStart = [cmBot[0] - S45 * Rm, cmBot[1] - S45 * Rm];
    pts.push([pBotStart[0] - S45 * hk, pBotStart[1] + S45 * hk, zBot]);
    for (let m = 0; m <= 3; m++) {
      const aM = -0.75 * PI + (0.75 * PI * m) / 3;
      pts.push([cmBot[0] + Rm * Math.cos(aM), cmBot[1] + Rm * Math.sin(aM), zBot]);
    }
    for (let k = 1; k <= 6; k++) {
      const a = (PI * k) / 6;
      pts.push([cBot[0] + radiusM * Math.cos(a), cBot[1] + radiusM * Math.sin(a), zBot]);
    }
    for (let s = 0; s <= totalSteps; s++) {
      const u = s / totalSteps;
      const z = zBot + u * H;
      const ang = PI + 2 * PI * nTurns * u;
      const c = centerFn(z);
      pts.push([c[0] + radiusM * Math.cos(ang), c[1] + radiusM * Math.sin(ang), z]);
    }
    const endAng = PI + 2 * PI * nTurns;
    const cTop = centerFn(zTop);
    for (let k = 1; k <= 6; k++) {
      const a = endAng + (PI * k) / 6;
      pts.push([cTop[0] + radiusM * Math.cos(a), cTop[1] + radiusM * Math.sin(a), zTop]);
    }
    const finA = endAng + PI;
    const cmTop = [cTop[0] + (radiusM - Rm) * Math.cos(finA), cTop[1] + (radiusM - Rm) * Math.sin(finA)];
    for (let m = 1; m <= 3; m++) {
      const aM = finA + (0.75 * PI * m) / 3;
      pts.push([cmTop[0] + Rm * Math.cos(aM), cmTop[1] + Rm * Math.sin(aM), zTop]);
    }
    const endHookAng = finA + 0.75 * PI;
    const tEnd = [-Math.sin(endHookAng), Math.cos(endHookAng)];
    const pTopArc = [cmTop[0] + Rm * Math.cos(endHookAng), cmTop[1] + Rm * Math.sin(endHookAng)];
    pts.push([pTopArc[0] + hk * tEnd[0], pTopArc[1] + hk * tEnd[1], zTop]);
    return pts;
  }

  // =========================================================================
  // 2. CANONICAL 1:1 ENGINEERING 3D GEOMETRY EXTRACTOR (ALL 12 TYPES & SIZES)
  // =========================================================================
  function extractCanonicalGeometry(r) {
    if (!r || !r.P) return null;
    const P = r.P;
    const S = r.S || {};
    const sk = r.sk || {};
    const pier = r.pier || null;
    const ab = r.ab || {};
    const scCtx = r.siteCtx || null;

    const btype = String(P.type || S.type || "tbeam").toLowerCase();
    const isLongSpan = ["cs", "extra", "susp", "arch"].includes(btype);

    // Exact span layout for ALL 12 bridge types (including Ls + Lm + Ls for cs/extra/susp and single Lm for arch!)
    let nS = Math.max(1, Number(r.nS || P.spans || 1));
    let spanX;
    if (btype === "arch") {
      const LmArch = Math.max(20, Number(sk.Lm || P.main || P.total || 120));
      nS = 1;
      spanX = [0, LmArch];
    } else if (btype === "cs" || btype === "extra" || btype === "susp") {
      const LmLong = Math.max(40, Number(sk.Lm || P.main || 300));
      const LsLong = Math.max(15, Number(sk.Ls || Number(P.sideR || 0.42) * LmLong));
      nS = 3;
      spanX = [0, r3(LsLong), r3(LsLong + LmLong), r3(2 * LsLong + LmLong)];
    } else if (Array.isArray(r.spanX) && r.spanX.length === nS + 1) {
      spanX = r.spanX.map(Number);
    } else {
      const Lt0 = Math.max(3, Number(P.total || 36));
      spanX = Array.from({ length: nS + 1 }, (_, i) => r3((Lt0 * i) / nS));
    }

    const x0Geo = scCtx && Number.isFinite(scCtx.x0) ? Number(scCtx.x0) : 0;
    const totalLen = Math.max(2, spanX[spanX.length - 1] - spanX[0]);
    const xMid = x0Geo + spanX[0] + totalLen / 2;

    const cont = Boolean(r.cont || btype === "cs" || btype === "extra" || btype === "susp");
    const skewDeg = clamp(Number(P.skewDeg || 0), -45, 45);
    const skewRad = (skewDeg * PI) / 180;
    const cosSkew = Math.cos(skewRad);
    const secSkew = 1 / Math.max(0.5, cosSkew);
    const tanSkew = Math.tan(skewRad);
    const curveR = Number(P.curveRadius || 0) > 25 ? Number(P.curveRadius) : 0;

    // Transverse deck parameters (1:1 meters across 1-4+ lanes & 0-2 footpaths)
    const lanes = Math.max(1, Number(P.lanes || 2));
    const wcByLanes = { 1: 4.25, 2: 7.5, 3: 11.0, 4: 14.5 };
    const Wc = Number(P.wcOv || P.Wc || wcByLanes[lanes] || 7.5);
    const footCount = Math.max(0, Math.min(2, Math.round(Number(P.foot || 0))));
    const footW = Number(P.footWOv || 1.5);
    const cbW = 0.50;
    const cbH = 0.95;
    const W = Number(P.W || (Wc + 2 * cbW + footCount * footW));
    const ds = clamp(Number(P.midasDsOv || S.ds || (btype === "splate" || btype === "sbox" ? 0.25 : 0.22)), 0.18, 0.70);
    const wcThk = clamp(Number(P.midasWcMm || 65) / 1000, 0.04, 0.12);

    // Superstructure overall depth below FRL
    let D_sup;
    if (btype === "boxb") {
      const tsBox = Number(sk.ts || 0.45), tbBox = Number(sk.tb || 0.45), hcBox = Number(sk.Hc || P.boxH || 3.0), covBox = Number(sk.cover != null ? sk.cover : (P.cover || 0));
      D_sup = covBox + tsBox + hcBox + tbBox;
    } else if (btype === "arch") {
      D_sup = 1.35;
    } else if (btype === "cs" || btype === "extra" || btype === "susp") {
      D_sup = Math.max(1.8, Number(sk.Dd || S.Dsup || S.D || 2.8));
    } else if (btype === "truss") {
      const isThrough = (P.tdeck || "through") !== "deck";
      const tH = Math.max(4.5, Number(S.trussH || S.D || (totalLen / nS) * 0.12));
      D_sup = isThrough ? r3(wcThk + ds + 0.58) : (tH + 0.90);
    } else {
      // Stage-1 D is the CONCRETE depth (self-weight = D x 25 kN/m3, wearing coat carried separately), while the
      // 3D model measures every girder / slab depth down from FRL. Add the wearing coat so the drawn concrete
      // depth equals the designed D (previously the concrete was drawn 65 mm thinner than designed).
      D_sup = Math.max(ds + 0.25, Number(S.Dsup || S.D || P.Dman || 1.65)) + wcThk;
    }
    // Depth types whose D_sup above is measured from FRL including the wearing coat but whose design D is concrete only.
    const supDepthHasWc = !(btype === "boxb" || btype === "arch" || btype === "truss" || btype === "cs" || btype === "extra" || btype === "susp");

    // Multi-girder / Steel / Box / Truss / Long-Span specifics
    const nG = Math.max(
      btype === "box" || btype === "slab" || btype === "boxb" ? 1 : (btype === "sbox" ? 1 : 2),
      Math.round(Number((["tbeam", "psci", "splate", "sbox"].includes(btype) && P.midasNgOv >= 1 ? P.midasNgOv : 0) || S.nG || (
        btype === "sbox" ? Math.max(1, Math.round((W - 2) / 6.5))
          : btype === "truss" || btype === "arch" ? 2
          : btype === "psci" ? Math.max(3, Math.round((W - 1.6) / 2.5) + 1)
          : btype === "splate" ? Math.max(3, Math.ceil((W - 2) / 3.6) + 1)
          : Math.max(3, Math.round((W - 1.9) / 2.6) + 1)
      )))
    );
    const sp = nG > 1
      ? Number((S.nG === nG && S.sp) ? S.sp : (btype === "sbox" ? W / nG : (W - (btype === "tbeam" || btype === "psci" ? 1.9 : 2.0)) / (nG - 1)))
      : 0;
    const ovh = nG > 1 ? Math.max(0.30, (W - (nG - 1) * sp) / 2) : W / 2;
    const girderY = nG > 1
      ? Array.from({ length: nG }, (_, g) => r3(-((nG - 1) * sp) / 2 + g * sp))
      : [0];
    const bw = clamp(Number(S.bw || (totalLen / nS <= 16 ? 0.35 : 0.40)), 0.28, 0.65);
    const bulbW = r3(Math.max(bw + 0.18, Math.round(((bw * 1.48) * 20)) / 20));
    const bulbH = r3(clamp((D_sup - ds) * 0.19, 0.22, 0.32));
    const bulbSplayH = r3(clamp((bulbW - bw) * 0.75, 0.10, 0.18));
    const haunchW = 0.25;
    const haunchH = 0.12;

    // Type-specific structural details from Stage-1 `S` and `sk` (plus Manual Steel Overrides when steelSecAuto === false)
    const stSec = S.sec || {};
    const manSt = P.steelSecAuto === false;
    const steelSpec = {
      hw_m: r3(Number(stSec.hw || Math.max(0.8, D_sup - ds - 0.12))),
      tw_m: r3(manSt && P.stWebThkMm > 0 ? P.stWebThkMm / 1000 : Number(stSec.tw || 0.018)),
      bft_m: r3(manSt && P.stTopFlgWMm > 0 ? P.stTopFlgWMm / 1000 : Number(stSec.bft || (btype === "sbox" ? 0.48 : 0.42))),
      tft_m: r3(manSt && P.stTopFlgThkMm > 0 ? P.stTopFlgThkMm / 1000 : Number(stSec.tft || 0.024)),
      bfb_m: r3(manSt && P.stBotFlgWMm > 0 ? P.stBotFlgWMm / 1000 : Number(stSec.bfb || (btype === "sbox" ? Math.min(3.6, W * 0.42) : 0.52))),
      tfb_m: r3(manSt && P.stBotFlgThkMm > 0 ? P.stBotFlgThkMm / 1000 : Number(stSec.tfb || 0.028)),
      haunch_m: 0.06,
      brace_sp_m: r3(manSt && P.stBraceSpM > 0 ? P.stBraceSpM : Number(stSec.ls || 5.0)),
    };

    const pscBoxCells = Math.max(1, Math.round(Number(S.cells || (W > 12.5 ? 2 : 1))));
    const pscBoxSpec = {
      cells: pscBoxCells,
      webs: pscBoxCells + 1,
      top_slab_m: r3(Math.max(0.24, ds)),
      bot_slab_m: r3(clamp(D_sup * 0.11, 0.22, 0.36)),
      web_thk_m: r3(clamp(Number(S.tw || 0.38), 0.30, 0.55)),
      w_top_box_m: r3(Math.max(W * 0.62, W - 2.6)),
      w_bot_box_m: r3(Number(S.Wb || Math.max(W * 0.44, W - 4.2))),
    };

    const trussThrough = (P.tdeck || "through") !== "deck";
    const trussSub = String(S.st || P.tsub || "warren").toLowerCase();
    const trussH = r3(Math.max(5.0, Number(S.trussH || (trussThrough ? Math.max(6.8, (totalLen / nS) * 0.14) : Math.max(5.0, D_sup - 0.9)))));
    const trussBt = r3(Number(S.bt || (trussThrough ? Wc + 1.4 : Math.max(4.0, Wc - 1.0))));
    const trussNdRaw = manSt && P.stTrussPanels >= 4 ? Number(P.stTrussPanels) : Number(S.nd || Math.max(6, (totalLen / nS) / 6));
    const trussNd = Math.max(4, 2 * Math.round(trussNdRaw / 2));
    const chBBase = manSt && P.stChordBMm >= 250 ? P.stChordBMm / 1000 : Number((S.des && S.des.out && S.des.out[0] && S.des.out[0].b) || 0.48);
    const trussSpec = {
      through: trussThrough,
      subtype: trussSub,
      height_m: trussH,
      plane_spacing_m: trussBt,
      panels: trussNd,
      chord_b_m: r3(clamp(chBBase, 0.32, 1.35)),
      diag_b_m: r3(clamp(chBBase * 0.72, 0.24, 0.95)),
    };

    const LmMain = btype === "arch"
      ? totalLen
      : (isLongSpan ? (spanX[2] - spanX[1]) : totalLen / nS);
    const LsSide = (btype === "cs" || btype === "extra" || btype === "susp") ? (spanX[1] - spanX[0]) : 0;
    const hpTower = Number(sk.hp || sk.Ht || (btype === "extra" ? Math.max(9, 0.10 * LmMain) : btype === "cs" ? 0.22 * LmMain : LmMain / Math.max(8, Number(P.sag || 10)) + 3.0));
    const archRibRaw = manSt && P.stChordBMm >= 400 ? P.stChordBMm / 1000 : Number((sk.arch && sk.arch.best && sk.arch.best.b) || 1.15);
    const archHangRaw = manSt && P.stArchHangSpM >= 3 ? Number(P.stArchHangSpM) : Number((sk.arch && sk.arch.hs) || (sk.susp && sk.susp.hsp) || 10.0);
    const longSpec = {
      Lm_m: r3(LmMain),
      Ls_m: r3(LsSide),
      hp_above_deck_m: r3(hpTower),
      Dd_m: r3(D_sup),
      Dpy_m: r3(btype === "extra" ? Math.max(D_sup + 1.0, Number(sk.Dpy || LmMain / 30)) : D_sup),
      stay_arrangement: String(P.csArr || "semi"),
      cs_composite: Boolean(btype === "cs" && P.csDeck === "comp"),
      stays: Array.isArray(sk.stays) ? sk.stays : [],
      sag_m: r3(Number(sk.f || (btype === "arch" ? LmMain / Math.max(4, Number(P.rise || 6)) : LmMain / Math.max(8, Number(P.sag || 10))))),
      arch_bt_m: r3(Number(sk.bt || (Wc + 1.4))),
      arch_rib_b_m: r3(clamp(archRibRaw, 0.70, 2.80)),
      hanger_sp_m: r3(clamp(archHangRaw, 3.0, 25.0)),
      anchorage_vol_m3: r3(Number((sk.susp && sk.susp.Vanch) || 1800)),
      pylon_bl_m: r3(clamp(Number((r.tower && r.tower.bl) || Math.max(3.2, hpTower / 15)), 2.5, 14.0)),
      pylon_bt_m: r3(clamp(Number((r.tower && r.tower.bt) || Math.max(2.4, hpTower / 20)), 2.0, 10.5)),
      pylon_dist_m: r3(Number(sk.dist || (btype === "susp" ? W + 1.5 : W - 0.4))),
    };

    const boxCulvertSpec = btype === "boxb" ? {
      n_cells: Math.max(1, Math.round(Number(sk.n || nS || P.spans || 2))),
      ts_m: r3(clamp(Number(sk.ts || 0.45), 0.25, 1.20)),
      tb_m: r3(clamp(Number(sk.tb || sk.ts || 0.45), 0.28, 1.30)),
      tw_m: r3(clamp(Number(sk.tw || sk.ts || 0.40), 0.25, 1.10)),
      Hc_m: r3(clamp(Number(sk.Hc || P.boxH || 3.0), 1.2, 8.0)),
      cover_m: r3(Math.max(0, Number(sk.cover != null ? sk.cover : (P.cover || 0)))),
      proj_m: r3(Math.max(0.15, Number(sk.proj || 0.30))),
      haunch_m: r3(clamp(Math.min(Number(sk.ts || 0.45), Number(sk.tw || 0.40)) * 0.75, 0.20, 0.45)),
    } : null;

    // Support Levels & Hydraulics
    const rawSls = scCtx && Array.isArray(scCtx.supportLevels) && scCtx.supportLevels.length === nS + 1
      ? scCtx.supportLevels
      : spanX.map((sx, i) => {
          const ch = x0Geo + sx;
          const baseFrl = Number(P.H || (isLongSpan ? 16.0 : 8.0));
          const grd = P.incline ? Number(P.grade || 0) / 100 : 0;
          const frl = baseFrl + (sx - totalLen / 2) * grd;
          const gl = P.river ? (i === 0 || i === nS ? 1.4 : 0.0) : 0.0;
          return { name: i === 0 ? "A1" : i === nS ? "A2" : "P" + i, chainage_m: ch, frl_m: frl, gl_m: gl, founding_rl_m: null };
        });

    const maxFrl = Math.max(...rawSls.map(s => s.frl_m));
    const pts = scCtx && Array.isArray(scCtx.pts) && scCtx.pts.length >= 2 ? scCtx.pts : null;
    // HYD-07: Simple-mode terrain datum aligned directly to Stage-1 deepestBed / simpleDatum (no -1.2m floating gap or +3.4m buried banks!)
    const simpleDatum = (!pts && scCtx && Number.isFinite(Number(scCtx.simpleDatum))) ? Number(scCtx.simpleDatum) : 0;
    const simpleBedBase = (!pts && scCtx && scCtx.deepestBed != null && Number.isFinite(Number(scCtx.deepestBed)))
      ? Number(scCtx.deepestBed)
      : simpleDatum;
    const slA1 = rawSls[0];
    const slA2 = rawSls[rawSls.length - 1];
    const simpleBankDefault = P.river ? Math.max(simpleBedBase, Math.min(maxFrl - 1.25, simpleBedBase + 1.4)) : simpleBedBase;
    const simpleBankL = P.river
      ? ((slA1 && Number.isFinite(Number(slA1.gl_m)) && Number(slA1.gl_m) > simpleBedBase + 0.05) ? Number(slA1.gl_m) : simpleBankDefault)
      : (slA1 && Number.isFinite(Number(slA1.gl_m)) ? Number(slA1.gl_m) : simpleBedBase);
    const simpleBankR = P.river
      ? ((slA2 && Number.isFinite(Number(slA2.gl_m)) && Number(slA2.gl_m) > simpleBedBase + 0.05) ? Number(slA2.gl_m) : simpleBankDefault)
      : (slA2 && Number.isFinite(Number(slA2.gl_m)) ? Number(slA2.gl_m) : simpleBedBase);
    const bedAtCh = ch => {
      if (pts) {
        const sorted = pts.slice().sort((a, b) => a.ch - b.ch);
        if (ch <= sorted[0].ch) return sorted[0].gl;
        if (ch >= sorted[sorted.length - 1].ch) return sorted[sorted.length - 1].gl;
        for (let i = 0; i < sorted.length - 1; i++) {
          if (ch >= sorted[i].ch && ch <= sorted[i + 1].ch) {
            const u = (ch - sorted[i].ch) / Math.max(1e-6, sorted[i + 1].ch - sorted[i].ch);
            return sorted[i].gl + u * (sorted[i + 1].gl - sorted[i].gl);
          }
        }
      }
      if (!P.river) return simpleBedBase;
      const t = (ch - (x0Geo + spanX[0])) / Math.max(1, totalLen);
      const bedLow = simpleBedBase;
      if (t <= 0.04) return simpleBankL;
      if (t >= 0.96) return simpleBankR;
      if (t <= 0.22) return simpleBankL - ((t - 0.04) / 0.18) * (simpleBankL - bedLow);
      if (t >= 0.78) return simpleBankR - ((0.96 - t) / 0.18) * (simpleBankR - bedLow);
      return bedLow;
    };

    const x0Bridge = x0Geo + spanX[0];
    const xEndBridge = x0Bridge + totalLen;
    const sitePad = Math.max(12.0, Math.min(80.0, totalLen * 0.12));
    const minSiteCh = pts ? Math.min(pts[0].ch, x0Bridge - sitePad) : (x0Bridge - sitePad);
    const maxSiteCh = pts ? Math.max(pts[pts.length - 1].ch, xEndBridge + sitePad) : (xEndBridge + sitePad);
    const deepestBed = pts ? Math.min(...pts.map(p => p.gl)) : simpleBedBase;
    const effScour = scCtx && scCtx.effScour != null ? Number(scCtx.effScour) : (P.river ? Number(P.scour || 3.0) : 0.0);
    const pierScourRL = scCtx && scCtx.pierScourRL != null ? Number(scCtx.pierScourRL) : (deepestBed - effScour);
    const abutScourRL = scCtx && scCtx.abutScourRL != null
      ? Number(scCtx.abutScourRL)
      : Math.max(pierScourRL, pierScourRL + 0.365 * effScour);
    const scourRL = nS > 1 ? pierScourRL : abutScourRL;

    // Exact IRC:78 Connected 3D Slope Scour Envelope (1.27 d_sm Abut -> 2H:1V -> 2.00 d_sm Pier)
    const spRaw = scCtx && scCtx.scourProfile ? scCtx.scourProfile : null;
    const dzSc = Math.max(0, abutScourRL - pierScourRL);
    const runSc = Math.max(2.5, 2.0 * dzSc);
    const chBankL = spRaw ? Number(spRaw.chBankL) : (x0Bridge + 1.8);
    const chBankR = spRaw ? Number(spRaw.chBankR) : (xEndBridge - 1.8);
    const midBridgeCh = (chBankL + chBankR) / 2;
    const chToeL = spRaw ? Number(spRaw.chToeL) : Math.min(midBridgeCh - 1.2, chBankL + runSc);
    const chToeR = spRaw ? Number(spRaw.chToeR) : Math.max(midBridgeCh + 1.2, chBankR - runSc);

    const scourAtCh = ch => {
      const glHere = bedAtCh(ch);
      if (!P.river || effScour <= 0.02) return glHere;
      if (nS <= 1 || btype === "boxb") return Math.min(glHere, abutScourRL);
      let rawSc = pierScourRL;
      if (ch <= chBankL || ch >= chBankR) rawSc = abutScourRL;
      else if (ch < chToeL) {
        const u = (ch - chBankL) / Math.max(1e-6, chToeL - chBankL);
        rawSc = abutScourRL + u * (pierScourRL - abutScourRL);
      } else if (ch > chToeR) {
        const u = (ch - chToeR) / Math.max(1e-6, chBankR - chToeR);
        rawSc = pierScourRL + u * (abutScourRL - pierScourRL);
      }
      return Math.min(glHere, rawSc);
    };

    const hflRL = P.river
      ? (scCtx && scCtx.hfl != null ? Number(scCtx.hfl) : r3(Math.min(maxFrl - (btype === "boxb" ? 0.9 : D_sup + 0.9), deepestBed + Math.max(2.2, (maxFrl - deepestBed) * 0.48))))
      : null;
    const lwlRL = P.river
      ? (scCtx && scCtx.lwl != null ? Number(scCtx.lwl) : r3(deepestBed + 0.65))
      : null;

    // Bearing & Pedestal stack + exact IRC:83 Part II/III/IV dimensions driven live by Input Bearing Type (`P.brgType`)!
    const rawBrgInp = String(P.brgType || (r.brg && r.brg.selType) || "auto").toLowerCase();
    const maxSpanGeoL = spanX.length > 1 ? Math.max(...spanX.slice(1).map((xv, i) => xv - spanX[i])) : 0;
    const effBrgType = (rawBrgInp === "elastomeric" || rawBrgInp === "pot_ptfe" || rawBrgInp === "spherical")
      ? rawBrgInp
      : ((maxSpanGeoL >= 22.0 || ["psci", "box", "splate", "sbox", "truss", "arch", "cs", "extra", "susp"].includes(btype)) ? "pot_ptfe" : "elastomeric");
    const brgType = effBrgType;
    const brgH = effBrgType === "elastomeric" ? 0.08 : (effBrgType === "spherical" ? (isLongSpan ? 0.24 : 0.19) : (isLongSpan ? 0.18 : 0.14));
    const pedH = effBrgType === "elastomeric" ? 0.27 : (effBrgType === "spherical" ? (isLongSpan ? 0.31 : 0.235) : (isLongSpan ? 0.28 : 0.21));
    const brgStackH = r3(brgH + pedH);
    const brgW = effBrgType === "elastomeric" ? 0.50 : (effBrgType === "spherical" ? 0.68 : 0.60);
    const brgL = effBrgType === "elastomeric" ? 0.34 : (effBrgType === "spherical" ? 0.68 : 0.60);
    const pedW = effBrgType === "elastomeric" ? 0.68 : (effBrgType === "spherical" ? 0.95 : 0.90);
    const pedL = pedW;
    const ejGap = cont ? 0.0 : 0.05;
    const pierTwinBrgOffset = cont ? 0.0 : 0.45;
    const abutGirderEndOverhang = btype === "boxb" ? 0.0 : 0.42;

    let bearingYPositions;
    if (btype === "slab") {
      bearingYPositions = [-r3(W * 0.34), 0, +r3(W * 0.34)];
    } else if (btype === "box" || btype === "extra") {
      const yBox = r3(Math.max(0.85, pscBoxSpec.w_bot_box_m * 0.34));
      bearingYPositions = [-yBox, +yBox];
    } else if (btype === "cs") {
      const yCs = longSpec.cs_composite ? r3(W / 2 - 0.45) : r3(W * 0.24);
      bearingYPositions = [-yCs, +yCs];
    } else if (btype === "susp") {
      bearingYPositions = [-r3(W * 0.24), +r3(W * 0.24)];
    } else if (btype === "truss") {
      bearingYPositions = [-r3(trussSpec.plane_spacing_m / 2), +r3(trussSpec.plane_spacing_m / 2)];
    } else if (btype === "arch") {
      bearingYPositions = [-r3(longSpec.arch_bt_m / 2), +r3(longSpec.arch_bt_m / 2)];
    } else if (btype === "sbox") {
      const wBotTub = Math.min(steelSpec.bfb_m, (nG > 1 ? sp - 1.1 : W - 2.4));
      bearingYPositions = [];
      girderY.forEach(yg => {
        if (wBotTub >= 1.80) {
          const dy = Math.min(0.75, wBotTub * 0.32);
          bearingYPositions.push(r3(yg - dy), r3(yg + dy));
        } else {
          bearingYPositions.push(r3(yg));
        }
      });
    } else {
      bearingYPositions = girderY.slice();
    }
    const maxBrgHalfY = bearingYPositions.reduce((mx, yv) => Math.max(mx, Math.abs(yv)), 1.5);

    // Component Shape Settings (read BEFORE spanSpecs/normFound/pierSpecs so K-249 & K-250 apply uniformly!)
    const shpCfg = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
      ? window.DLComponentShapes.get()
      : {
          footing_profile: "sloped",
          footing_abut_symmetry: "asymmetric",
          footing_edge_ratio: 0.50,
          abut_cap_profile: "curved",
          abut_cap_front_proj_mm: 350,
          abut_seismic_stoppers: true,
          abut_approach_corbel: true,
          return_wall_bottom: "sloped",
          return_wall_section: "tapered",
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
          end_diaph_jack_pads: true,
          box_culvert_haunches: true,
        };

    const _resolvePileCode3D = (dpVal, ovhMmVal) => {
      if (window.DLComponentShapes && typeof window.DLComponentShapes.resolvePileCodeGeom === "function") {
        return window.DLComponentShapes.resolvePileCodeGeom(dpVal, P.soil || "medium", ovhMmVal, shpCfg.pile_spacing_factor || 3.0);
      }
      const d = Math.max(0.4, Number(dpVal) || 1.2);
      const sMinM = String(P.soil || "medium").toLowerCase() === "rock" ? +(2.5 * d).toFixed(3) : +(3.0 * d).toFixed(3);
      const sCodeM = +Math.max(sMinM, (Number(shpCfg.pile_spacing_factor) || 3.0) * d).toFixed(3);
      const ovhMinM = +Math.max(0.15, ((Number(ovhMmVal) > 0 ? Number(ovhMmVal) : 150) / 1000)).toFixed(3);
      const edgeCodeM = +(Math.ceil((0.5 * d + ovhMinM) * 20 - 1e-6) / 20).toFixed(3);
      const tcMinM = +Math.max(1.5, 1.5 * d).toFixed(2);
      return { sMinM, sCodeM, ovhMinM, edgeCodeM, tcMinM };
    };

    const _resolvePierSeat3D = (zSofL, zSofR, bHL, bHR, pMin, seatModeOv) => {
      const effMode = seatModeOv || shpCfg.pier_cap_seat_mode;
      if (window.DLComponentShapes && typeof window.DLComponentShapes.resolvePierSeatGeom === "function") {
        return window.DLComponentShapes.resolvePierSeatGeom(zSofL, zSofR, bHL, bHR, pMin, effMode, shpCfg.pier_cap_step_threshold_mm);
      }
      const sofL = Number.isFinite(Number(zSofL)) ? Number(zSofL) : Number(zSofR);
      const sofR = Number.isFinite(Number(zSofR)) ? Number(zSofR) : sofL;
      const zPedL = +(sofL - bHL).toFixed(3), zPedR = +(sofR - bHR).toFixed(3);
      const dSeat = +Math.abs(zPedR - zPedL).toFixed(3);
      const isTr = dSeat > 0.015;
      const side = !isTr ? "none" : (zPedL > zPedR ? "left" : "right");
      const m = String(effMode || "auto").toLowerCase();
      const thM = clamp(Number(shpCfg.pier_cap_step_threshold_mm || 400), 150, 800) / 1000;
      const isSt = isTr && (m === "stepped_cap" || (m !== "tall_pedestal" && dSeat > thM + 1e-6));
      const zLow = +(Math.min(zPedL, zPedR) - pMin).toFixed(3);
      const stepM = isSt ? dSeat : 0;
      const zHi = +(zLow + stepM).toFixed(3);
      const zCL = isSt ? (side === "left" ? zHi : zLow) : zLow;
      const zCR = isSt ? (side === "right" ? zHi : zLow) : zLow;
      return {
        z_ped_top_left_m: zPedL, z_ped_top_right_m: zPedR, delta_seat_m: dSeat,
        is_transition: isTr, is_stepped_cap: isSt, step_side: side, cap_step_m: stepM,
        z_cap_top_left_m: zCL, z_cap_top_right_m: zCR, z_cap_top_low_m: zLow, z_cap_top_high_m: zHi,
        ped_h_left_m: +Math.max(0.05, zPedL - zCL).toFixed(3),
        ped_h_right_m: +Math.max(0.05, zPedR - zCR).toFixed(3),
        seat_mode_eff: !isTr ? "level" : (isSt ? "stepped_cap" : "tall_pedestal"),
      };
    };

    const pedBrgH3D = (Number.isFinite(Number(P.midasPedBrgH)) && Number(P.midasPedBrgH) > 0.15)
      ? Number(P.midasPedBrgH)
      : Math.max(0.55, brgStackH);

    // K-249: Per-Span Geometry (`spanSpecs[i]` reads res.spanDetails[i] / r.spans[i] so mixed spans render with OWN nG, sp, girderY, bearingY, bw, D, ds!)
    const spanSpecs = [];
    const spanDetArr = Array.isArray(r.spanDetails) && r.spanDetails.length === nS ? r.spanDetails : null;
    const spanArr = Array.isArray(r.spans) && r.spans.length === nS ? r.spans : null;
    const _calcSpanBrgY = (stpI, gYsI, spI, nGI) => {
      if (stpI === "slab") return [-r3(W * 0.34), 0, +r3(W * 0.34)];
      if (stpI === "box" || stpI === "extra") {
        const yB = r3(Math.max(0.85, pscBoxSpec.w_bot_box_m * 0.34));
        return [-yB, +yB];
      }
      if (stpI === "cs") {
        const yC = longSpec.cs_composite ? r3(W / 2 - 0.45) : r3(W * 0.24);
        return [-yC, +yC];
      }
      if (stpI === "susp") return [-r3(W * 0.24), +r3(W * 0.24)];
      if (stpI === "truss") return [-r3(trussSpec.plane_spacing_m / 2), +r3(trussSpec.plane_spacing_m / 2)];
      if (stpI === "arch") return [-r3(longSpec.arch_bt_m / 2), +r3(longSpec.arch_bt_m / 2)];
      if (stpI === "sbox") {
        const wBotTub = Math.min(steelSpec.bfb_m, (nGI > 1 ? spI - 1.1 : W - 2.4));
        const outY = [];
        gYsI.forEach(yg => {
          if (wBotTub >= 1.80) {
            const dy = Math.min(0.75, wBotTub * 0.32);
            outY.push(r3(yg - dy), r3(yg + dy));
          } else {
            outY.push(r3(yg));
          }
        });
        return outY;
      }
      return gYsI.slice();
    };
    for (let i = 0; i < nS; i++) {
      const ch1 = x0Geo + spanX[i];
      const ch2 = x0Geo + spanX[i + 1];
      const L_c2c = ch2 - ch1;
      const spDet = (spanDetArr && spanDetArr[i]) || null;
      const spBasic = (spanArr && spanArr[i]) || null;
      const stp = (spDet && spDet.type) || (spBasic && spBasic.type) || btype;
      const dsI = stp === "slab"
        ? ds
        : clamp(Number((spDet && spDet.ds) || ds), 0.18, 0.40);
      let Di;
      if (stp === "boxb" || stp === "arch" || isLongSpan) {
        Di = D_sup;
      } else if (stp === "truss") {
        const isThruI = (spDet && spDet.through != null) ? Boolean(spDet.through) : trussThrough;
        const tHI = Math.max(4.5, Number((spDet && (spDet.trussH || spDet.D)) || (spBasic && spBasic.D) || (L_c2c * 0.12)));
        Di = isThruI ? r3(wcThk + dsI + 0.58) : r3(tHI + 0.90);
      } else {
        const rawDI = Number((spDet && (spDet.Dsup || spDet.D)) || (spBasic && spBasic.D) || 0);
        Di = rawDI > 0
          ? Math.max(dsI + 0.25 + wcThk, rawDI + wcThk)
          : (stp === "slab" && Number(S.D) > 0 ? Number(S.D) + wcThk : D_sup);
      }
      const nGI = Math.max(
        (stp === "box" || stp === "slab" || stp === "boxb" || stp === "sbox") ? 1 : 2,
        Math.round(Number(
          (["tbeam", "psci", "splate", "sbox"].includes(stp) && spDet && spDet.nG >= 1 ? spDet.nG : 0) ||
          (["tbeam", "psci", "splate", "sbox"].includes(stp) && P.midasNgOv >= 1 ? P.midasNgOv : 0) ||
          (stp === btype && S.nG >= 1 ? S.nG : 0) || (
            stp === "sbox" ? Math.max(1, Math.round((W - 2) / 6.5))
              : stp === "truss" || stp === "arch" ? 2
              : stp === "psci" ? Math.max(3, Math.round((W - 1.6) / 2.5) + 1)
              : stp === "splate" ? Math.max(3, Math.ceil((W - 2) / 3.6) + 1)
              : Math.max(3, Math.round((W - 1.9) / 2.6) + 1)
          )
        ))
      );
      const spI = nGI > 1
        ? Number((spDet && spDet.nG === nGI && spDet.sp > 0) ? spDet.sp : ((stp === btype && S.nG === nGI && S.sp > 0) ? S.sp : (stp === "sbox" ? W / nGI : (W - (stp === "tbeam" || stp === "psci" ? 1.9 : 2.0)) / (nGI - 1))))
        : 0;
      const gYsI = nGI > 1
        ? Array.from({ length: nGI }, (_, g) => r3(-((nGI - 1) * spI) / 2 + g * spI))
        : [0];
      const bwI = clamp(Number((spDet && spDet.bw > 0 ? spDet.bw : 0) || (stp === btype && S.bw > 0 ? S.bw : 0) || (stp === "psci" ? 0.30 : (L_c2c <= 16 ? 0.35 : 0.40))), 0.24, 0.65);
      const bulbWI = r3(Math.max(bwI + 0.18, Math.round(((bwI * 1.48) * 20)) / 20));
      const bulbHI = r3(clamp((Di - dsI) * 0.19, 0.22, 0.32));
      const bulbSplayHI = r3(clamp((bulbWI - bwI) * 0.75, 0.10, 0.18));
      const brgYI = _calcSpanBrgY(stp, gYsI, spI, nGI);
      const brgTypeI = (rawBrgInp === "elastomeric" || rawBrgInp === "pot_ptfe" || rawBrgInp === "spherical")
        ? rawBrgInp
        : ((L_c2c >= 22.0 || ["psci", "box", "splate", "sbox", "truss", "arch", "cs", "extra", "susp"].includes(stp)) ? "pot_ptfe" : "elastomeric");
      const brgHI = brgTypeI === "elastomeric" ? 0.08 : (brgTypeI === "spherical" ? (isLongSpan ? 0.24 : 0.19) : (isLongSpan ? 0.18 : 0.14));

      const xBrgStart = i === 0 ? ch1 : (ch1 + pierTwinBrgOffset);
      const xBrgEnd = i === nS - 1 ? ch2 : (ch2 - pierTwinBrgOffset);
      const xGirderStart = i === 0 ? (ch1 - abutGirderEndOverhang) : (cont ? ch1 : ch1 + ejGap / 2);
      const xGirderEnd = i === nS - 1 ? (ch2 + abutGirderEndOverhang) : (cont ? ch2 : ch2 - ejGap / 2);

      const nIntDiaph = Number(P.midasDiaph) > 0
        ? Math.round(Number(P.midasDiaph))
        : (L_c2c >= 30 ? 4 : L_c2c >= 22 ? 3 : L_c2c >= 15 ? 2 : L_c2c >= 10 ? 1 : 0);

      spanSpecs.push({
        index: i + 1,
        type: stp,
        ch_start_m: r3(ch1),
        ch_end_m: r3(ch2),
        L_c2c_m: r3(L_c2c),
        x_brg_start_m: r3(xBrgStart),
        x_brg_end_m: r3(xBrgEnd),
        L_eff_brg_m: r3(xBrgEnd - xBrgStart),
        x_girder_start_m: r3(xGirderStart),
        x_girder_end_m: r3(xGirderEnd),
        L_girder_m: r3(xGirderEnd - xGirderStart),
        frl_start_m: r3(rawSls[i].frl_m),
        frl_end_m: r3(rawSls[i + 1].frl_m),
        D_total_m: r3(Di),
        ds_m: r3(stp === "slab" ? Di : dsI),
        nG: nGI,
        sp: r3(spI),
        girder_y_m: gYsI,
        bearing_y_m: brgYI,
        bw_m: r3(bwI),
        bulb_w_m: bulbWI,
        bulb_h_m: bulbHI,
        bulb_splay_h_m: bulbSplayHI,
        brg_type: brgTypeI,
        brg_h_m: r3(brgHI),
        n_int_diaph: nIntDiaph,
      });
    }

    function normFound(fRaw, glLocal, isAbut, slRef, minWidthLong, minLenTrans, supOv) {
      const ov = (supOv && typeof supOv === "object") ? supOv : {};
      const _ovNum = (ovKey, pKey) => {
        if (ov[ovKey] != null && ov[ovKey] !== "" && Number.isFinite(Number(ov[ovKey]))) return Number(ov[ovKey]);
        if (P && P[pKey] != null && P[pKey] !== "" && Number.isFinite(Number(P[pKey]))) return Number(P[pKey]);
        return NaN;
      };
      const f = fRaw || { kind: "pile", Dp: 1.2, nx: 3, ny: 2, n: 6, Lx: 8.7, Ly: 5.1, tc: 1.8, Ltot: isAbut ? 12.0 : 15.0 };
      const kind = f.kind || "pile";
      const slFoundRL = (slRef && slRef.founding_rl_m != null && Number.isFinite(Number(slRef.founding_rl_m))) ? Number(slRef.founding_rl_m) : null;
      // HYD-15: Honor resolved cap_top_rl_m for BOTH piers AND abutments (afCapRlL, afCapRlR, afCapRl, afCapBelow)!
      const slCapTopRL = (slRef && slRef.cap_top_rl_m != null && Number.isFinite(Number(slRef.cap_top_rl_m))) ? Number(slRef.cap_top_rl_m) : null;
      const slManPierH = Boolean(!isAbut && slRef && slRef.is_manual_pier_h);
      if (kind === "pile") {
        const Dp = clamp(Number(f.Dp || 1.2), 0.8, 2.5);
        const nUnits = (!isAbut && Number(f.nUnits) > 1) ? Math.min(3, Math.round(Number(f.nUnits))) : 1;
        const manNl = isAbut ? _ovNum("afNl", "afNl") : _ovNum("pfNl", "pfNl");
        const manNt = isAbut ? _ovNum("afNt", "afNt") : _ovNum("pfNt", "pfNt");
        const manPitch = isAbut ? _ovNum("afPitch", "afPitch") : _ovNum("pfPitch", "pfPitch");
        const manOvh = isAbut ? _ovNum("afOvh", "afOvh") : _ovNum("pfOvh", "pfOvh");
        const manN = isAbut ? _ovNum("afN", "afN") : _ovNum("pfN", "pfN");
        const ovhMmUse = (Number.isFinite(manOvh) && manOvh > 0) ? manOvh : Number(shpCfg.pile_edge_overhang_mm || 150);
        const pg = _resolvePileCode3D(Dp, ovhMmUse);
        const sPitch = (Number.isFinite(manPitch) && manPitch > 0) ? manPitch : pg.sCodeM;
        const edgeP = pg.edgeCodeM;
        const hasManGridOrient = (Number.isFinite(manNl) && manNl > 0) || (Number.isFinite(manNt) && manNt > 0);
        const isManualGrid = Boolean(f.sized || hasManGridOrient || (Number.isFinite(manN) && manN > 0));
        // Stage-1 designAbut/designPier convention: f.nx & f.Lx are ALWAYS transverse (bridge width Y),
        // while f.ny & f.Ly are ALWAYS longitudinal (along bridge span X / arch thrust axis)!
        // Honor explicit/manual pier & abutment grid orientation without silently rotating 90 deg (K-236 / F-08)!
        const minRowN = isManualGrid ? 1 : 2;
        const preserveOrient = isAbut || isManualGrid;
        let nyLong = Math.max(minRowN, Math.round(Number(
          (Number.isFinite(manNl) && manNl > 0)
            ? manNl
            : (preserveOrient ? (f.ny || 2) : (f.nx && f.ny ? Math.min(f.nx, f.ny) : 2))
        )));
        const nxRaw = Math.max(minRowN, Math.round(Number(
          (Number.isFinite(manNt) && manNt > 0)
            ? manNt
            : (preserveOrient ? (f.nx || 3) : (f.nx && f.ny ? Math.max(f.nx, f.ny) : 3))
        )));
        let nxBase = nUnits > 1 ? nxRaw * nUnits : nxRaw;
        // K-250: Enforce 3.0D default spacing even on multi-unit piers (no 2.5D/2.6D compression!)
        if (!isManualGrid && nUnits > 1 && nxBase > 4) {
          const totWanted = Math.min(16, nyLong * nxBase);
          nxBase = Math.min(4, Math.max(3, Math.ceil(W / Math.max(2.4, sPitch))));
          nyLong = Math.max(2, Math.min(4, Math.ceil(totWanted / nxBase)));
        }
        let nxTrans = (!isManualGrid && isAbut && Math.abs(skewDeg) > 8) ? Math.max(nxBase, Math.ceil(nxBase * secSkew)) : nxBase;
        if (!isAbut && !isManualGrid && (minLenTrans || 0) > 0) {
          const nxNeed = Math.max(2, Math.ceil(Math.max(0, (minLenTrans || 0) - 2 * edgeP) / sPitch) + 1);
          if (nxTrans < nxNeed) nxTrans = Math.min(8, nxNeed);
        }
        const rawWLong = preserveOrient ? Number(f.Ly || 0) : Number(f.Ly && f.Lx ? Math.min(f.Lx, f.Ly) : 0);
        const rawLTrans = preserveOrient ? Number(f.Lx || 0) : Number(f.Lx && f.Ly ? Math.max(f.Lx, f.Ly) : 0);
        const capWLong = r3(Math.max(isManualGrid ? 0 : (minWidthLong || 0), rawWLong, (nyLong > 1 ? (nyLong - 1) * sPitch : 0) + 2 * edgeP));
        const minSkewTrans = isManualGrid
          ? 0
          : (isAbut ? Math.max(minLenTrans || 0, (W + 0.8) * secSkew) : Math.max(minLenTrans || 0));
        const capLTrans = r3(Math.max(rawLTrans, (nxTrans > 1 ? (nxTrans - 1) * sPitch : 0) + 2 * edgeP, minSkewTrans));
        const capH = r3(clamp(Number(f.tc || pg.tcMinM), 0.6, 4.0));
        const capTopRL = slCapTopRL != null ? r3(slCapTopRL) : r3(glLocal);
        const capBotRL = r3(capTopRL - capH);
        const manLenIn = isAbut ? _ovNum("afLen", "afLen") : _ovNum("pfLen", "pfLen");
        const fallbackPileLen = Math.max(2.0, (Number.isFinite(manLenIn) && manLenIn > 0) ? manLenIn : Number(f.Ltot ? Math.max(2.0, f.Ltot - 0.5) : (f.Le || 14.0)));
        // HYD-14: Prioritize Stage-1 resolved slFoundRL (pfRl / pierDepths / afRlL / afRlR) verbatim; only fall back to pfLen/afLen when slFoundRL == null!
        const pileLen = slFoundRL != null
          ? r3(Math.max(2.0, capBotRL - slFoundRL))
          : r3(fallbackPileLen);
        const toeRL = r3(capBotRL - pileLen);
        const gp3 = f.groupPhys || null;
        const pitchLongM = nyLong > 1
          ? r3((gp3 && gp3.ny === nyLong && gp3.sy > 0) ? gp3.sy : Math.min(sPitch, Math.max(Dp, (capWLong - 2 * edgeP) / (nyLong - 1))))
          : 0;
        const pitchTransM = nxTrans > 1
          ? r3((gp3 && gp3.nx === nxTrans && gp3.sx > 0) ? gp3.sx : Math.min(sPitch, Math.max(Dp, (capLTrans - 2 * edgeP) / (nxTrans - 1))))
          : 0;
        return {
          kind: "pile", Dp: r3(Dp), n_long: nyLong, n_trans: nxTrans, n_total: nyLong * nxTrans,
          sized: isManualGrid,
          pitch_long_m: pitchLongM,
          pitch_trans_m: pitchTransM,
          edge_m: edgeP,
          ovh_min_m: pg.ovhMinM,
          embed_m: 0.075,
          cap_w_long_m: capWLong, cap_l_trans_m: capLTrans, cap_h_m: capH,
          cap_top_rl_m: capTopRL, cap_bot_rl_m: capBotRL, pile_len_m: pileLen, toe_rl_m: toeRL,
        };
      }
      if (kind === "well") {
        const D = clamp(Number(f.D || 5.5), 4.0, 12.0);
        const di = clamp(Number(f.di || D - 1.4), 2.2, D - 1.0);
        const nW = Math.max(1, Math.round(Number(f.nW || ((W * secSkew) > 11 ? 2 : 1))));
        const capH = clamp(Number(f.capT || 1.6), 1.2, 2.8);
        const capTopRL = slCapTopRL != null ? r3(slCapTopRL) : r3(glLocal + 0.15);
        const df = Math.max(4.0, Number(f.Df || 14.0));
        const toeRL = slFoundRL != null ? r3(slFoundRL) : r3(glLocal - df);
        const wellLen = r3(Math.max(3.0, (capTopRL - capH) - toeRL));
        return {
          kind: "well", D_outer_m: r3(D), D_inner_m: r3(di), n_wells: nW,
          cap_w_long_m: r3(Math.max(minWidthLong || 0, D + 0.8)),
          cap_l_trans_m: r3(Math.max(minLenTrans || 0, nW > 1 ? (nW - 1) * (D + 1.0) + D + 0.8 : Math.max(D + 0.8, W * 0.68 * secSkew))),
          cap_h_m: r3(capH), cap_top_rl_m: capTopRL, cap_bot_rl_m: r3(capTopRL - capH),
          well_len_m: wellLen, toe_rl_m: r3(capTopRL - capH - wellLen),
        };
      }
      const manOpenB = isAbut ? _ovNum("afB", "afB") : _ovNum("pfB", "pfB");
      const manOpenL = isAbut ? _ovNum("afL", "afL") : _ovNum("pfL", "pfL");
      const isManOpenB = Boolean(Number.isFinite(manOpenB) && manOpenB > 0);
      const isManOpenL = Boolean(Number.isFinite(manOpenL) && manOpenL > 0);
      const B = isManOpenB ? r3(Math.max(1.5, Number(f.B || manOpenB || 4.8))) : r3(Math.max(minWidthLong || 3.0, Number(f.B || 4.8)));
      const LtF = isManOpenL ? r3(Math.max(2.0, Number(f.Lt || manOpenL || W))) : r3(Math.max(minLenTrans || ((W - 0.4) * secSkew), Number(f.Lt || W * secSkew)));
      const tf = r3(clamp(Number(f.tf || 1.2), 0.8, 3.5));
      const df = Math.max(tf + 0.5, Number(f.Df || 2.2));
      const botRL = ((slManPierH || isAbut) && slCapTopRL != null) ? r3(slCapTopRL - tf) : (slFoundRL != null ? r3(slFoundRL) : r3(glLocal - df));
      const topRL = r3(botRL + tf);
      return {
        kind, cap_w_long_m: B, cap_l_trans_m: LtF, cap_h_m: tf,
        cap_top_rl_m: topRL, cap_bot_rl_m: botRL, toe_rl_m: botRL,
      };
    }

    // Piers / Pylons / Towers (P1 .. P_{nS-1})
    const pierSpecs = [];
    if (btype !== "boxb") {
      for (let i = 1; i < nS; i++) {
        const sl = rawSls[i];
        const isTowerPier = btype === "cs" || btype === "extra" || btype === "susp";
        if (isTowerPier) {
          const bl = longSpec.pylon_bl_m;
          const bt = longSpec.pylon_bt_m;
          const dist = longSpec.pylon_dist_m;
          const DHere = btype === "extra" ? longSpec.Dpy_m : spanSpecs[i].D_total_m;
          const zSoffit = sl.frl_m - DHere;
          const zLowerStrutTop = r3(zSoffit - brgStackH);
          const capH = r3(clamp(bl * 0.48, 1.8, 3.6));
          const zLowerStrutBot = r3(zLowerStrutTop - capH);
          const fnd = normFound(r.towerFound, sl.gl_m, false, sl, bl + 3.2, (dist + bt + 3.2) * secSkew);
          if (fnd.cap_top_rl_m > zLowerStrutBot - 1.5) {
            const newTop = r3(zLowerStrutBot - 2.0);
            fnd.cap_top_rl_m = newTop;
            fnd.cap_bot_rl_m = r3(newTop - fnd.cap_h_m);
            if (fnd.toe_rl_m > fnd.cap_bot_rl_m - 0.5) fnd.toe_rl_m = r3(fnd.cap_bot_rl_m - 12.0);
            if (fnd.kind === "pile") fnd.pile_len_m = r3(Math.max(3.0, fnd.cap_bot_rl_m - fnd.toe_rl_m));
            else if (fnd.kind === "well") fnd.well_len_m = r3(Math.max(3.0, fnd.cap_bot_rl_m - fnd.toe_rl_m));
          }
          pierSpecs.push({
            name: sl.name || `P${i}`,
            chainage_m: r3(sl.chainage_m),
            frl_m: r3(sl.frl_m),
            gl_m: r3(sl.gl_m),
            pier_type: "pylon",
            n_cols: 2,
            col_dia_m: bl,
            pylon_bl_m: bl,
            pylon_bt_m: bt,
            pylon_dist_m: dist,
            pylon_top_rl_m: r3(sl.frl_m + longSpec.hp_above_deck_m),
            col_y_m: [-r3(dist / 2), +r3(dist / 2)],
            wall_len_trans_m: r3(dist + bt),
            wall_len_skew_m: r3((dist + bt) * secSkew),
            cap_w_long_m: r3(bl + 0.8),
            cap_l_trans_m: r3(dist + bt),
            cap_l_skew_m: r3((dist + bt) * secSkew),
            cap_h_m: capH,
            z_soffit_m: r3(zSoffit),
            z_cap_top_m: zLowerStrutTop,
            z_cap_bot_m: zLowerStrutBot,
            shaft_h_m: r3(sl.frl_m + longSpec.hp_above_deck_m - fnd.cap_top_rl_m),
            founding_rl_m: fnd.toe_rl_m,
            eff_df_m: r3(sl.gl_m - fnd.toe_rl_m),
            scour_rl_m: sl.scour_rl_m != null ? r3(sl.scour_rl_m) : null,
            is_manual_depth: Boolean(sl.is_manual_depth),
            foundation: fnd,
          });
        } else {
          const pName = sl.name || `P${i}`;
          const pOv = (P && P.pierOverrides && P.pierOverrides[pName]) || {};
          const pObj = (Array.isArray(r.piers) && r.piers[i - 1]) || pier || {};
          const ptype = String(pOv.pier || pObj.ptype || P.pier || "multi").toLowerCase();
          const dRaw = Number((pOv.pierD != null && Number(pOv.pierD) > 0 ? pOv.pierD : 0) || (pObj.best && pObj.best.d) || 1.2);
          const dCol = clamp(dRaw, 0.7, 3.2);
          const nCols = ptype === "multi"
            ? ((Number.isFinite(Number(pOv.pierCols)) && Number(pOv.pierCols) >= 1 && Number(pOv.pierCols) <= 6)
                ? Math.round(Number(pOv.pierCols))
                : ((Number.isFinite(Number(pObj.nCol)) && Number(pObj.nCol) >= 1)
                    ? Math.round(Number(pObj.nCol))
                    : ((Number.isFinite(Number(P && P.pierCols)) && Number(P.pierCols) >= 1 && Number(P.pierCols) <= 6)
                        ? Math.round(Number(P.pierCols))
                        : ((Number.isFinite(Number(r.pier && r.pier.nCol)) && Number(r.pier.nCol) >= 1)
                            ? Math.round(Number(r.pier.nCol))
                            : Math.max(2, Math.ceil((W - 1) / 5.5))))))
            : 1;
          const spLeft = spanSpecs[i - 1], spRight = spanSpecs[i];
          const frlLeftBrg = spLeft.frl_start_m + ((spLeft.x_brg_end_m - spLeft.ch_start_m) / Math.max(1e-6, spLeft.L_c2c_m)) * (spLeft.frl_end_m - spLeft.frl_start_m);
          const frlRightBrg = spRight.frl_start_m + ((spRight.x_brg_start_m - spRight.ch_start_m) / Math.max(1e-6, spRight.L_c2c_m)) * (spRight.frl_end_m - spRight.frl_start_m);
          const zSoffitLeft = r3(frlLeftBrg - spLeft.D_total_m);
          const zSoffitRight = r3(frlRightBrg - spRight.D_total_m);
          const zSoffit = Math.min(zSoffitLeft, zSoffitRight);
          const brgHL = spLeft.brg_h_m || brgH;
          const brgHR = spRight.brg_h_m || brgH;
          const pedHMinUse = Math.max(0.15, +(pedBrgH3D - Math.max(brgHL, brgHR)).toFixed(3));
          const seatModeHere = pOv.seatMode || (pObj.seatGeom && pObj.seatGeom.seat_mode_ov) || null;
          const seatG = _resolvePierSeat3D(zSoffitLeft, zSoffitRight, brgHL, brgHR, pedHMinUse, seatModeHere);
          const zCapTop = seatG.z_cap_top_low_m;
          const capH = r3(ptype === "hammer" ? 1.85 : ptype === "wall" ? 0.85 : clamp(Number(pObj.capD || 1.35), 1.1, 1.8));
          const zCapBot = r3(zCapTop - capH);
          const stepMinW = seatG.is_stepped_cap ? (pierTwinBrgOffset * 2 + pedL + 0.55) : 0;
          const capWLong = r3(Math.round(Math.max(dCol + (ptype === "wall" ? 1.00 : 0.85), pierTwinBrgOffset * 2 + pedL + 0.50, stepMinW, 2.00) * 20) / 20);
          const yBrgL = (Array.isArray(spLeft.bearing_y_m) && spLeft.bearing_y_m.length) ? spLeft.bearing_y_m : bearingYPositions;
          const yBrgR = (Array.isArray(spRight.bearing_y_m) && spRight.bearing_y_m.length) ? spRight.bearing_y_m : bearingYPositions;
          const maxBrgHalfYHere = Math.max(
            yBrgL.reduce((mx, yv) => Math.max(mx, Math.abs(yv)), 1.5),
            yBrgR.reduce((mx, yv) => Math.max(mx, Math.abs(yv)), 1.5)
          );
          const outerBrgSpan = 2 * maxBrgHalfYHere;
          const endMargin = (W - outerBrgSpan) >= 2.40 ? 1.00 : Math.max(0.75, 0.5 * pedW + 0.475);
          const minTransForBrgs = outerBrgSpan + Math.max(1.10, pedW + 0.40);
          const maxCapL = Math.max(minTransForBrgs, W - 0.40);
          const maxNGHere = Math.max(spLeft.nG || nG, spRight.nG || nG);
          const anyGirderSpan = !["slab", "box", "boxb"].includes(spLeft.type) || !["slab", "box", "boxb"].includes(spRight.type);
          const idealCapL = (maxNGHere > 1 && anyGirderSpan)
            ? (outerBrgSpan + 2 * endMargin)
            : Math.min(W - 0.40, Math.max(Wc + 0.80, minTransForBrgs));
          const capLTrans = r3(Math.round(Math.min(maxCapL, Math.max(minTransForBrgs, idealCapL)) * 20) / 20);
          const capLSkew = r3(Math.round((capLTrans * secSkew + 2 * pierTwinBrgOffset * Math.abs(Math.tan(skewRad))) * 20) / 20);

          const colSpacing = nCols > 1 ? r3((capLTrans - dCol - 1.10) / (nCols - 1)) : 0;
          const colY = Array.from({ length: nCols }, (_, c) => r3(-((nCols - 1) * colSpacing) / 2 + c * colSpacing));
          let wallLenTrans, wallLenSkew;
          if (ptype === "wall") {
            // Wall Pier total tip-to-tip length sits flush under Pier Cap (13/14 ASTRA: 600+9350+600 = 10550 under 10550 cap!)
            wallLenTrans = capLTrans;
            wallLenSkew = capLSkew;
          } else if (ptype === "hammer") {
            const baseStrH = capLTrans >= 9.6 ? 5.0 : Math.max(2.4, Math.round(capLTrans * 0.42 * 20) / 20);
            wallLenTrans = r3(Math.round(Math.min(0.64 * capLTrans, Math.max(2.4 * dCol, baseStrH + dCol)) * 20) / 20);
            wallLenSkew = r3(wallLenTrans * secSkew);
          } else {
            wallLenTrans = nCols > 1 ? r3((nCols - 1) * colSpacing + dCol) : r3(dCol);
            wallLenSkew = nCols > 1 ? r3((nCols - 1) * colSpacing * secSkew + dCol) : r3(dCol);
          }

          const minFndTrans = (ptype === "wall" || ptype === "multi")
            ? (wallLenSkew + 0.60)
            : (ptype === "hammer" ? (wallLenSkew + 1.50) : (dCol + 1.50));
          const fnd = normFound(pObj.fnd, sl.gl_m, false, sl, Math.max(capWLong + 0.4, dCol + 1.2), minFndTrans, pOv);
          if (fnd.cap_top_rl_m > zCapBot - 1.2) {
            const newTop = r3(zCapBot - 1.5);
            fnd.cap_top_rl_m = newTop;
            fnd.cap_bot_rl_m = r3(newTop - fnd.cap_h_m);
            if (fnd.kind === "pile") fnd.toe_rl_m = r3(fnd.cap_bot_rl_m - Math.max(3.0, fnd.pile_len_m || 12.0));
            else if (fnd.kind === "well") fnd.toe_rl_m = r3(fnd.cap_bot_rl_m - Math.max(3.0, fnd.well_len_m || 12.0));
            else if (fnd.toe_rl_m > fnd.cap_bot_rl_m - 0.2) fnd.toe_rl_m = fnd.cap_bot_rl_m;
          }

          pierSpecs.push({
            name: sl.name || `P${i}`,
            chainage_m: r3(sl.chainage_m),
            frl_m: r3(sl.frl_m),
            gl_m: r3(sl.gl_m),
            pier_type: ptype,
            n_cols: nCols,
            col_dia_m: r3(dCol),
            col_y_m: colY,
            wall_len_trans_m: wallLenTrans,
            wall_len_skew_m: wallLenSkew,
            cap_w_long_m: capWLong,
            cap_l_trans_m: capLTrans,
            cap_l_skew_m: capLSkew,
            cap_h_m: capH,
            cap_h_low_m: capH,
            cap_h_high_m: r3(capH + seatG.cap_step_m),
            z_soffit_m: r3(zSoffit),
            z_soffit_left_m: zSoffitLeft,
            z_soffit_right_m: zSoffitRight,
            z_cap_top_m: zCapTop,
            z_cap_top_left_m: seatG.z_cap_top_left_m,
            z_cap_top_right_m: seatG.z_cap_top_right_m,
            z_cap_bot_m: zCapBot,
            cap_step_m: seatG.cap_step_m,
            step_side: seatG.step_side,
            is_stepped_cap: seatG.is_stepped_cap,
            is_transition_pier: seatG.is_transition,
            ped_h_left_m: seatG.ped_h_left_m,
            ped_h_right_m: seatG.ped_h_right_m,
            seat_mode_eff: seatG.seat_mode_eff,
            bearing_y_left_m: yBrgL,
            bearing_y_right_m: yBrgR,
            brg_h_left_m: brgHL,
            brg_h_right_m: brgHR,
            pier_twin_offset_m: pierTwinBrgOffset,
            shaft_h_m: r3(zCapBot - fnd.cap_top_rl_m),
            cap_top_rl_m: fnd.cap_top_rl_m,
            cap_below_gl_m: r3(sl.gl_m - fnd.cap_top_rl_m),
            founding_rl_m: fnd.toe_rl_m,
            eff_df_m: r3(sl.gl_m - fnd.toe_rl_m),
            scour_rl_m: sl.scour_rl_m != null ? r3(sl.scour_rl_m) : null,
            is_manual_depth: Boolean(sl.is_manual_depth),
            is_manual_pier_h: Boolean(sl.is_manual_pier_h),
            pier_h_source: sl.pier_h_source || null,
            foundation: fnd,
          });
        }
      }
    }

    // Abutments (A1 & A2) — K-251 per-abutment independent type, stem thickness & foundation sync!
    const abutSpecs = btype === "boxb" ? [] : [0, nS].map(idx => {
      const isLeft = idx === 0;
      const abName = isLeft ? "A1" : "A2";
      const abOv = (P && P.abutOverrides && P.abutOverrides[abName]) || {};
      const abObj = (isLeft ? r.abL : r.abR) || ab;
      const abutTypeHere = String(abOv.abutType || (abObj && abObj.abutType) || P.abutType || "wall").toLowerCase();
      const sgn = isLeft ? -1 : +1;
      const sl = rawSls[idx];
      const spRef = spanSpecs[isLeft ? 0 : nS - 1];
      const zSoffit = sl.frl_m - spRef.D_total_m;
      const zCapTop = r3(zSoffit - pedBrgH3D);
      const abBrgY = (Array.isArray(spRef.bearing_y_m) && spRef.bearing_y_m.length) ? spRef.bearing_y_m : bearingYPositions;
      const abMaxBrgHalfY = abBrgY.reduce((mx, yv) => Math.max(mx, Math.abs(yv)), 1.5);
      const stemThk = r3(clamp(Number((abOv.abT != null && Number(abOv.abT) > 0 ? abOv.abT : 0) || (abObj && abObj.ts) || ab.ts || 0.95), 0.50, 2.50));
      const capH = shpCfg.abut_cap_profile === "flat" ? 0.68 : 0.88;
      const zCapBot = r3(zCapTop - capH);
      const dirtWallThk = 0.35;
      const dirtWallH = r3(sl.frl_m - zCapTop);
      const capBackProj = r3(Math.max(stemThk / 2 + 0.57, abutGirderEndOverhang + 0.06 + dirtWallThk));
      const fndSrc = (abObj && abObj.f) || ab.f;
      const seatWidthTrans = r3(Math.max(W, 2 * abMaxBrgHalfY + pedW + 0.70));
      const fnd = normFound(fndSrc, sl.gl_m, true, sl, stemThk + 2.6, (seatWidthTrans + 0.8) * secSkew, abOv);
      if (fnd.cap_top_rl_m > zCapBot - 1.2) {
        const newTop = r3(zCapBot - 1.6);
        fnd.cap_top_rl_m = newTop;
        fnd.cap_bot_rl_m = r3(newTop - fnd.cap_h_m);
        if (fnd.kind === "pile") fnd.toe_rl_m = r3(fnd.cap_bot_rl_m - Math.max(3.0, fnd.pile_len_m || 12.0));
        else if (fnd.kind === "well") fnd.toe_rl_m = r3(fnd.cap_bot_rl_m - Math.max(3.0, fnd.well_len_m || 12.0));
        else if (fnd.toe_rl_m > fnd.cap_bot_rl_m - 0.2) fnd.toe_rl_m = fnd.cap_bot_rl_m;
      }
      const isOpenFnd = String(fnd.kind || "").toLowerCase() !== "pile" && String(fnd.kind || "").toLowerCase() !== "well";
      const isBoxUReturn = (shpCfg.wing_wall_type || "return_parallel") === "return_parallel" && shpCfg.return_wall_bottom === "full_depth";
      if (isOpenFnd && isBoxUReturn && shpCfg.auto_size_rules !== false) {
        // Box/U-Type Solid Return Wall (GAD-1 / SUB01): expand open footing heel so solid return wall sits 100% on raft heel!
        const minBoxW = r3(Math.max(fnd.cap_w_long_m, stemThk + clamp((sl.frl_m - fnd.cap_top_rl_m) * 0.75, 4.2, 7.5)));
        fnd.cap_w_long_m = minBoxW;
      }
      // Standard IRC:78 asymmetric toe/heel shift into backfill (~25-28% Toe / Stem / ~62-68% Heel)
      const eccFrac = isBoxUReturn ? 0.28 : 0.22;
      fnd.u_offset_m = (isOpenFnd && shpCfg.footing_abut_symmetry !== "symmetric")
        ? r3(sgn * Math.min(fnd.cap_w_long_m * eccFrac, Math.max(0.45, (fnd.cap_w_long_m - stemThk) * eccFrac)))
        : 0.0;
      fnd.edge_ratio = clamp(Number(shpCfg.footing_edge_ratio || 0.50), 0.35, 0.80);

      // Compute exact IRC:78 rule-based auto dimensions for Abutment Cap, Return Wall & Wing Wall!
      const autoDims = (window.DLComponentShapes && typeof window.DLComponentShapes.computeAutoAbutmentDims === "function")
        ? window.DLComponentShapes.computeAutoAbutmentDims({
            frl_m: sl.frl_m,
            gl_m: sl.gl_m,
            fnd_top_rl_m: fnd.cap_top_rl_m,
            stem_thk_m: stemThk,
            fnd_w_long_m: fnd.cap_w_long_m,
            fnd_u_offset_m: fnd.u_offset_m,
            sgn_back: sgn,
          }, shpCfg)
        : { front_ovh_m: 0.20, cap_front_proj_m: stemThk / 2 + 0.20, rw_len_m: 3.80, rw_t_top_m: 0.45, rw_t_bot_m: 0.72, approach_slab_len_m: 3.50 };

      const capFrontProj = r3(autoDims.cap_front_proj_m);
      const rwLen = r3(autoDims.rw_len_m);
      const rwThk = r3(autoDims.rw_t_top_m);
      const rwThkBot = r3(autoDims.rw_t_bot_m);
      const apprLen = P.approachSlab !== false ? r3(autoDims.approach_slab_len_m) : 0.0;
      const apprThk = 0.30;

      return {
        name: isLeft ? "A1" : "A2",
        is_left: isLeft,
        backfill_sgn: sgn,
        bearing_y_m: abBrgY,
        brg_h_m: spRef.brg_h_m || brgH,
        abutment_type: abutTypeHere,
        chainage_m: r3(sl.chainage_m),
        frl_m: r3(sl.frl_m),
        gl_m: r3(sl.gl_m),
        z_soffit_m: r3(zSoffit),
        z_cap_top_m: zCapTop,
        z_cap_bot_m: zCapBot,
        seat_width_trans_m: seatWidthTrans,
        stem_thk_m: stemThk,
        stem_h_m: r3(zCapBot - fnd.cap_top_rl_m),
        cap_h_m: capH,
        cap_front_proj_m: capFrontProj,
        cap_back_proj_m: capBackProj,
        dirt_wall_thk_m: dirtWallThk,
        dirt_wall_h_m: dirtWallH,
        return_wall_len_m: rwLen,
        return_wall_thk_m: rwThk,
        return_wall_thk_bot_m: rwThkBot,
        approach_slab_len_m: apprLen,
        approach_slab_thk_m: apprThk,
        foundation: fnd,
      };
    });

    const bf = S.barFit || {};
    const girderBarCount = Math.max(4, Math.round(Number(bf.nb || bf.n || 8)));
    const girderBarDiaMm = Number(bf.dia || 32);

    const hr = (r && r.hydraulics_resolved && typeof r.hydraulics_resolved === "object") ? r.hydraulics_resolved : null;
    const _numOr = (...vals) => {
      for (const v of vals) {
        if (v != null && v !== "" && Number.isFinite(Number(v))) return Number(v);
      }
      return null;
    };
    const isRiverOut = hr && hr.is_river != null ? Boolean(hr.is_river) : Boolean(P.river);
    const hflOut = isRiverOut ? _numOr(hr && hr.hfl_rl_m, hr && hr.hfl_m, hflRL) : null;
    const lwlOut = isRiverOut ? _numOr(hr && hr.lwl_rl_m, lwlRL) : null;
    const affluxOut = isRiverOut ? r3(_numOr(hr && hr.afflux_m, scCtx && scCtx.afflux) ?? 0) : 0;
    const designHflOut = isRiverOut
      ? (_numOr(hr && hr.design_hfl_rl_m) != null ? r3(_numOr(hr && hr.design_hfl_rl_m)) : (hflOut != null ? r3(hflOut + affluxOut) : null))
      : null;
    const vMeanOut = isRiverOut ? _numOr(hr && hr.v_mean_mps, scCtx && scCtx.vEff, P.floodV) : null;
    const vMaxOut = isRiverOut ? _numOr(hr && hr.v_max_mps, scCtx && scCtx.vMax, vMeanOut != null ? r3(vMeanOut * Math.SQRT2) : null) : null;
    const floodVOut = isRiverOut ? _numOr(hr && hr.flood_v_mps, vMeanOut, P.floodV) : null;
    const qEffOut = isRiverOut ? _numOr(hr && hr.q_eff_m3s, scCtx && scCtx.qEff, P.dischargeQ) : null;
    const qDesignOut = isRiverOut ? _numOr(hr && hr.q_design_m3s, scCtx && scCtx.qDesign) : null;
    const siltFOut = _numOr(hr && hr.silt_f, P.siltF, 1.0);
    const effScourOut = isRiverOut ? r3(_numOr(hr && hr.eff_scour_below_bed_m, hr && hr.eff_scour_m, effScour) ?? 0) : 0;
    const pierScourOut = isRiverOut ? r3(_numOr(hr && hr.pier_scour_rl_m, pierScourRL) ?? pierScourRL) : null;
    const abutScourOut = isRiverOut ? r3(_numOr(hr && hr.abut_scour_rl_m, abutScourRL) ?? abutScourRL) : null;
    const scourRlOut = isRiverOut ? r3(_numOr(hr && hr.scour_rl_m, nS > 1 ? pierScourOut : abutScourOut, scourRL) ?? scourRL) : null;
    const deepestBedOut = r3(_numOr(hr && hr.deepest_bed_rl_m, deepestBed) ?? deepestBed);
    const simpleDatumOut = r3(_numOr(hr && hr.simple_datum_m, scCtx && scCtx.simpleDatum, simpleDatum) ?? 0);
    const availVcOut = _numOr(hr && hr.avail_vc_m, scCtx && scCtx.availVC);
    const reqVcOut = _numOr(hr && hr.req_vc_m, scCtx && scCtx.reqVC);
    const hydSupportsOut = Array.isArray(hr && hr.supports)
      ? hr.supports
      : (scCtx && Array.isArray(scCtx.supportLevels) ? scCtx.supportLevels : rawSls);

    const geoOut = {
      schema: "DesignLine.Bridge3DGeometry.v2",
      units: "meters (1.000 = 1000 mm)",
      bridge_type: btype,
      component_shapes: Object.assign({}, shpCfg),
      continuous: cont,
      skew_deg: skewDeg,
      cos_skew: r3(cosSkew),
      sec_skew: r3(secSkew),
      tan_skew: r3(tanSkew),
      curve_radius_m: curveR,
      x0_chainage_m: r3(x0Geo + spanX[0]),
      x_mid_m: r3(xMid),
      total_length_m: r3(totalLen),
      num_spans: nS,
      deck: {
        overall_width_m: r3(W),
        skew_support_width_m: r3(W * secSkew),
        carriageway_width_m: r3(Wc),
        lanes,
        footpath_count: footCount,
        footpath_width_m: r3(footW),
        crash_barrier_w_m: cbW,
        crash_barrier_h_m: cbH,
        slab_thk_m: r3(ds),
        wearing_coat_m: r3(wcThk),
        // Exported as the designed concrete depth D (consumers draw sections from deck top / add the wearing coat).
        D_super_m: r3(supDepthHasWc ? D_sup - wcThk : D_sup),
      },
      tbeam_girder: {
        num_girders: nG,
        girder_spacing_m: r3(sp),
        cantilever_overhang_m: r3(ovh),
        girder_y_m: girderY,
        web_bw_m: r3(bw),
        bulb_w_m: bulbW,
        bulb_h_m: bulbH,
        bulb_splay_h_m: bulbSplayH,
        haunch_w_m: haunchW,
        haunch_h_m: haunchH,
        end_xg_bw_m: 0.30,
        int_xg_bw_m: 0.25,
        main_rebar_count: girderBarCount,
        main_rebar_dia_mm: girderBarDiaMm,
      },
      steel_spec: steelSpec,
      psc_box_spec: pscBoxSpec,
      truss_spec: trussSpec,
      longspan_spec: longSpec,
      box_culvert_spec: boxCulvertSpec,
      bearings: {
        type: brgType,
        brg_w_m: brgW, brg_l_m: brgL, brg_h_m: brgH,
        ped_w_m: pedW, ped_l_m: pedL, ped_h_m: pedH,
        pier_twin_offset_m: pierTwinBrgOffset,
        ej_gap_m: ejGap,
        y_positions_m: bearingYPositions,
      },
      hydraulics_site: {
        is_river: isRiverOut,
        crossing_mode: String((hr && hr.crossing_mode) || P.crossingMode || (pts ? "survey" : "simple")),
        simple_datum_m: simpleDatumOut,
        min_ch_m: r3(minSiteCh),
        max_ch_m: r3(maxSiteCh),
        hfl_rl_m: hflOut != null ? r3(hflOut) : null,
        hfl_m: hflOut != null ? r3(hflOut) : null,
        lwl_rl_m: lwlOut != null ? r3(lwlOut) : null,
        afflux_m: affluxOut,
        design_hfl_rl_m: designHflOut,
        deepest_bed_rl_m: deepestBedOut,
        v_mean_mps: vMeanOut != null ? r3(vMeanOut) : null,
        v_max_mps: vMaxOut != null ? r3(vMaxOut) : null,
        flood_v_mps: floodVOut != null ? r3(floodVOut) : null,
        q_eff_m3s: qEffOut != null ? r3(qEffOut) : null,
        q_design_m3s: qDesignOut != null ? r3(qDesignOut) : null,
        silt_f: siltFOut != null ? r3(siltFOut) : 1.0,
        eff_scour_m: effScourOut,
        eff_scour_below_bed_m: effScourOut,
        scour_rl_m: scourRlOut,
        pier_scour_rl_m: pierScourOut,
        abut_scour_rl_m: abutScourOut,
        scour_mode: String((hr && hr.scour_mode) || (scCtx && scCtx.scourModeEff) || (spRaw && spRaw.mode) || "manual"),
        avail_vc_m: availVcOut != null ? r3(availVcOut) : null,
        req_vc_m: reqVcOut != null ? r3(reqVcOut) : null,
        supports: hydSupportsOut,
        scour_breaks_m: [r3(chBankL), r3(chToeL), r3(chToeR), r3(chBankR)],
        survey_chs: pts ? pts.map(p => Number(p.ch)) : [],
        bed_fn: bedAtCh,
        scour_fn: scourAtCh,
      },
      materials: {
        fck_girder_mpa: Number(P.fckG || 35),
        fck_deck_mpa: Number(P.fckD || 35),
        fck_sub_mpa: Number(P.fckS || 35),
        rebar_grade: String(P.rebarGrade || "Fe500D"),
        steel_grade: String(P.steelGrade || "E350"),
        seismic_zone: Number(P.zone || 4),
      },
      spans: spanSpecs,
      piers: pierSpecs,
      abutments: abutSpecs,
      raw_S: S,
      raw_sk: sk,
      rebar_templates: (typeof window !== "undefined" && window.DL_REBAR && typeof window.DL_REBAR.resolveForBridge === "function")
        ? window.DL_REBAR.resolveForBridge(r, P)
        : null,
    };

    // Always populate structured IS:2502 / IRC:112 Rebar Detail metadata for 2D GAD, BBS & 3D Line Rebar!
    geoOut.rebar_detail = buildIS2502RebarModel(geoOut, false);
    return geoOut;
  }

  // =========================================================================
  // 3. DETERMINISTIC IS:2502 / SP:34 / IRC:112-2020 REBAR & BBS GENERATOR
  //    Generates exact Bar-Mark schedule + 3D vector polylines for ALL 12 bridge types!
  //    - includeFullPolylines=false -> fast BBS metadata + representative GAD projection polylines
  //    - includeFullPolylines=true  -> complete 3D cage polylines across every member for WebGL rendering
  // =========================================================================
  // Single source of truth for abutment-seat features (pedestals + seismic stoppers) in channel (u, v) coords,
  // shared by concrete rendering AND template-rebar mapping so cages always sit inside the drawn concrete.
  function computeAbutSeatFeatures(abSpec, yBrgs, secSkew, wcThk, brg, capProfile) {
    const sgn = abSpec.backfill_sgn;
    const sec = secSkew || 1;
    const uFront = -sgn * abSpec.cap_front_proj_m;
    const uBack = +sgn * abSpec.cap_back_proj_m;
    const uDwFront = uBack - sgn * abSpec.dirt_wall_thk_m;
    const hVAb = ((abSpec.seat_width_trans_m || 8.5) / 2) * sec;
    const zCapTop = abSpec.z_cap_top_m;
    const capH = abSpec.cap_h_m;
    const flatCap = String(capProfile || "curved") === "flat";
    const noseH = flatCap ? capH : Math.min(capH * 0.50, Math.max(0.32, capH * 0.44));
    const ys = (yBrgs || []).slice().sort((a, b) => a - b);
    const pedW = (brg && brg.ped_w_m) || 0.9, pedL = (brg && brg.ped_l_m) || pedW, pedH = (brg && brg.ped_h_m) || 0.21;
    const maxBrgV = ys.length ? Math.max(...ys.map(y => Math.abs(y))) * sec : 0;
    const peds = ys.map(y => ({ u0: -0.5 * pedL, u1: 0.5 * pedL, v0: y * sec - 0.5 * pedW, v1: y * sec + 0.5 * pedW, h: pedH }));
    const stoppers = [];
    const stopTransH = clamp(abSpec.z_soffit_m - zCapTop + 0.16, 0.55, 0.65);
    const stopLongH = clamp((abSpec.frl_m - wcThk - zCapTop) * 0.42, 0.85, 1.20);
    const uTsHalf = clamp(Math.abs(uFront - uDwFront) * 0.36, 0.24, 0.40);
    // Transverse stopper: 700 mm wide (SUB01) but never closer than 150 mm to the outer pedestal (no clash!)
    const vTsIn = Math.max(hVAb - 0.70, maxBrgV + 0.5 * pedW + 0.15);
    if (hVAb - vTsIn >= 0.25) {
      [-1, +1].forEach(sv => stoppers.push({
        kind: "trans", side: sv, u0: -uTsHalf, u1: uTsHalf,
        v0: sv < 0 ? -hVAb : vTsIn, v1: sv < 0 ? -vTsIn : hVAb,
        vFace: sv * vTsIn, h: stopTransH, anch: 0.42,
      }));
    }
    // Longitudinal stopper: flush on Dirt-Wall front face, stops 20 mm short of the girder end (0.42 m behind CL bearing)
    const lsLen = Math.min(0.52, Math.abs(uDwFront) - 0.42 - 0.02);
    if (lsLen >= 0.25) {
      const uLsB = uDwFront - sgn * lsLen;
      for (let si = 0; si < ys.length - 1; si++) {
        const bay = Math.abs(ys[si + 1] - ys[si]) * sec;
        if (bay < 1.25) continue;
        const vMid = 0.5 * (ys[si] + ys[si + 1]) * sec;
        const hv = Math.min(0.375, bay * 0.26);
        stoppers.push({
          kind: "long", u0: Math.min(uDwFront, uLsB), u1: Math.max(uDwFront, uLsB),
          v0: vMid - hv, v1: vMid + hv, uFace: uLsB, h: stopLongH,
          anch: flatCap ? 0.54 : Math.max(0.20, Math.min(0.54, noseH - 0.06)),
        });
      }
    }
    return { peds, stoppers, noseH, flatCap };
  }

  // K-214 / K-234: Single-Source 124/124 Native PSC Bridge 3D Rebar Cage Cache (Debounced + Abortable!)
  const _nativePscCagesCache = { key: "", data: null, pendingKey: "", version: 0, timer: null, abortCtrl: null };

  function _getOrFetchNativePscBridgeCages(geo) {
    if (!geo || geo.bridge_type !== "psci" || typeof fetch !== "function") return null;
    const P_live = (typeof P !== "undefined" && P) ? P : ((typeof window !== "undefined" && window.P) ? window.P : {});
    const res_live = (typeof res !== "undefined" && res) ? res : ((typeof window !== "undefined" && window.res) ? window.res : {});
    const shapeCfg = Object.assign(
      {},
      geo.component_shapes || {},
      (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
        ? window.DLComponentShapes.get() : {}
    );
    const rbMap = (geo.rebar_templates && geo.rebar_templates.byComponent) || {};
    const _tplRev = entry => {
      const t = entry && entry.chosenTpl;
      if (!t) return "";
      return `${t.id || ""}:${t.updatedAt || t.createdAt || ""}:${(t.sprayGroups || []).length}`;
    };
    const activeTids = {
      psci_girder: (rbMap.rcc_girder && rbMap.rcc_girder.chosenTpl && rbMap.rcc_girder.chosenTpl.id) || "",
      cross_girder: (rbMap.cross_girder && rbMap.cross_girder.chosenTpl && rbMap.cross_girder.chosenTpl.id) || "CG-01",
      cross_girder_int: "CG-03",
      solid_slab: (rbMap.deck_slab && rbMap.deck_slab.chosenTpl && rbMap.deck_slab.chosenTpl.id) || "SL-06",
      abutment: (rbMap.abutment && rbMap.abutment.chosenTpl && rbMap.abutment.chosenTpl.id) || "AB-01",
    };
    const activeRev = [
      _tplRev(rbMap.rcc_girder),
      _tplRev(rbMap.cross_girder),
      _tplRev(rbMap.deck_slab),
      _tplRev(rbMap.abutment),
    ].join("|");
    const _pf0k = (geo.piers && geo.piers[0] && geo.piers[0].foundation) || {};
    const _af0k = (geo.abutments && geo.abutments[0] && geo.abutments[0].foundation) || {};
    const key = [
      _nativePscCagesCache.version,
      geo.bridge_type || P_live.type || "",
      geo.total_length_m,
      geo.spans ? geo.spans.length : 1,
      geo.deck ? geo.deck.overall_width_m : 8.4,
      geo.deck ? geo.deck.slab_thk_m : 0.23,
      P_live.Dman || P_live.dOv || "",
      P_live.nGirders || "",
      P_live.foundPier || P_live.found || "",
      P_live.foundAbut || P_live.found || "",
      P_live.pier || P_live.pierType || "",
      P_live.abutType || P_live.abut || "",
      P_live.pfN || "", P_live.pfLen || "", P_live.pfD || "", P_live.pfB || "", P_live.pfL || "", P_live.pfT || "", P_live.pfPitch || "", P_live.pfOvh || "",
      P_live.afN || "", P_live.afLen || "", P_live.afD || "", P_live.afB || "", P_live.afL || "", P_live.afT || "", P_live.afPitch || "", P_live.afOvh || "",
      P_live.fm || "",
      `${_pf0k.kind || ""}:${_pf0k.Dp || ""}:${_pf0k.n_long || ""}x${_pf0k.n_trans || ""}:${_pf0k.cap_w_long_m || ""}x${_pf0k.cap_l_trans_m || ""}x${_pf0k.cap_h_m || ""}:${_pf0k.pile_len_m || _pf0k.well_len_m || ""}`,
      `${_af0k.kind || ""}:${_af0k.Dp || ""}:${_af0k.n_long || ""}x${_af0k.n_trans || ""}:${_af0k.cap_w_long_m || ""}x${_af0k.cap_l_trans_m || ""}x${_af0k.cap_h_m || ""}:${_af0k.pile_len_m || _af0k.well_len_m || ""}`,
      JSON.stringify(shapeCfg),
      JSON.stringify(activeTids),
      activeRev,
    ].join("::");
    if (_nativePscCagesCache.key === key && _nativePscCagesCache.data) {
      return _nativePscCagesCache.data;
    }
    if (_nativePscCagesCache.pendingKey === key) return _nativePscCagesCache.data;
    if (_nativePscCagesCache.timer) {
      clearTimeout(_nativePscCagesCache.timer);
      _nativePscCagesCache.timer = null;
    }
    if (_nativePscCagesCache.abortCtrl) {
      try { _nativePscCagesCache.abortCtrl.abort(); } catch (_) {}
      _nativePscCagesCache.abortCtrl = null;
    }
    _nativePscCagesCache.pendingKey = key;
    const cleanGeoForCage = Object.assign({}, geo, {
      hydraulics_site: Object.assign({}, geo.hydraulics_site, { bed_fn: undefined, scour_fn: undefined }),
      raw_S: undefined,
      raw_sk: undefined,
    });
    _nativePscCagesCache.timer = setTimeout(() => {
      _nativePscCagesCache.timer = null;
      if (_nativePscCagesCache.pendingKey !== key) return;
      const ctrl = typeof AbortController === "function" ? new AbortController() : null;
      _nativePscCagesCache.abortCtrl = ctrl;
      fetch("/api/components/psc_complete_bridge/rebar-3d-cages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: ctrl ? ctrl.signal : undefined,
        body: JSON.stringify({
          P: P_live,
          res: res_live,
          geometry_3d: cleanGeoForCage,
          shape_cfg: shapeCfg,
          active_template_ids: activeTids,
        }),
      })
        .then(r => (r.ok ? r.json() : null))
        .then(data => {
          if (_nativePscCagesCache.pendingKey !== key) return;
          _nativePscCagesCache.pendingKey = "";
          _nativePscCagesCache.abortCtrl = null;
          if (data && data.ok && data.components) {
            _nativePscCagesCache.key = key;
            _nativePscCagesCache.data = data;
            if (state3d.mode === "3d") refreshFromLiveStage1(false);
          }
        })
        .catch(() => {
          if (_nativePscCagesCache.pendingKey === key) {
            _nativePscCagesCache.pendingKey = "";
            _nativePscCagesCache.abortCtrl = null;
          }
        });
    }, 60);
    return _nativePscCagesCache.data;
  }

  function buildIS2502RebarModel(geo, includeFullPolylines) {
    const W = geo.deck.overall_width_m;
    const ds = geo.deck.slab_thk_m;
    const wcThk = geo.deck.wearing_coat_m;
    const tb = geo.tbeam_girder;
    const nxSched = window.__DL_CIVILNX_REBAR || null;
    const rbMap = (geo.rebar_templates && geo.rebar_templates.byComponent) || {};
    const skewRad = ((geo.skew_deg || 0) * PI) / 180;
    const cosSkew = Math.cos(skewRad);
    const sinSkew = Math.sin(skewRad);

    function getTplStudioSpec(compKey) {
      const entry = rbMap[compKey];
      const tpl = entry && entry.chosenTpl;
      if (!tpl) return null;
      const st = tpl.studioState && typeof tpl.studioState === "object" ? tpl.studioState : null;
      const hasLayersField = Boolean(st && Array.isArray(st.layers));
      const layers = hasLayersField ? st.layers.filter(l => l && l.visible !== false) : [];
      const custom3d = Array.isArray(tpl.customGroups3D) ? tpl.customGroups3D : [];
      // Only fall back to legacy `tpl.sprayGroups` when `studioState.layers` is genuinely absent (NEVER resurrect default bars when user hid/deleted all layers!)
      const rawCustomSpray = Array.isArray(tpl.customSprayGroups) && tpl.customSprayGroups.length
        ? tpl.customSprayGroups.filter(sg => sg && sg.visible !== false)
        : (st && Array.isArray(st.customSprayGroups) && st.customSprayGroups.length
          ? st.customSprayGroups.filter(sg => sg && sg.visible !== false)
          : (!hasLayersField && Array.isArray(tpl.sprayGroups) ? tpl.sprayGroups.filter(sg => sg && sg.visible !== false) : []));
      return { tpl, st, hasLayersField, layers, custom3d, customSpray: rawCustomSpray };
    }

    const barGroups = [];
    const linesByRole = { main: [], stirrup: [], sub: [], dist: [], tendon: [] };
    let markSeq = 1;

    function bucketForRebarComp(compName) {
      const s = String(compName || "").toLowerCase();
      if (s.includes("deck") || s.includes("barrier") || s.includes("slab") && !s.includes("box")) return "deck";
      if (s.includes("pier") || s.includes("cap") && !s.includes("pile") && !s.includes("abut") && !s.includes("well")) return "pier";
      if (s.includes("found") || s.includes("pile") || s.includes("foot") || s.includes("well") || s.includes("caisson") || s.includes("raft")) return "found";
      if (s.includes("abut") || s.includes("dirt") || s.includes("return") || s.includes("wing")) return "abut";
      return "super";
    }

    function registerBarGroup(meta, polylinesList) {
      const bm = `BM-${String(markSeq++).padStart(2, "0")}`;
      const dia = Number(meta.dia_mm || 16);
      const samplePoly = polylinesList && polylinesList.length ? polylinesList[0].pts : [];
      const cutLen = meta.cut_length_m || (samplePoly.length >= 2 ? r3(polylineLengthM(samplePoly)) : 1.0);
      const unitWt = (dia * dia) / 162.2;
      const totalBars = Math.max(1, Math.round(Number(meta.total_bars || (polylinesList ? polylinesList.length : 1))));
      const bucket = meta.bucket || bucketForRebarComp(meta.component);
      barGroups.push({
        bar_mark: bm,
        source_mark: meta.source_mark || "",
        component: meta.component,
        bucket,
        description: meta.description,
        is2502_shape: meta.is2502_shape,
        role: meta.role,
        dia_mm: dia,
        spacing_mm: meta.spacing_mm || null,
        total_bars: totalBars,
        cover_mm: meta.cover_mm || 50,
        mandrel_radius_mm: Math.round(is2502MandrelRadiusM(dia) * 1000),
        hook_angle_deg: meta.hook_angle_deg || 90,
        hook_length_mm: Math.round((meta.hook_angle_deg === 135 ? is2502Hook135TailM(dia) : is2502Hook90TailM(dia)) * 1000),
        cut_length_m: cutLen,
        total_weight_kg: Math.round(totalBars * cutLen * unitWt * 10) / 10,
        segment_dims_mm: meta.segment_dims_mm || {},
        gad_sample_polylines_m: (polylinesList || []).slice(0, 3).map(p => ({
          apply_skew: p.applySkew !== false,
          pts: p.pts.map(pt => [r3(pt[0]), r3(pt[1]), r3(pt[2])]),
        })),
      });
      if (includeFullPolylines && polylinesList) {
        const arr = linesByRole[meta.role] || linesByRole.main;
        for (let i = 0; i < polylinesList.length; i++) {
          const pl = polylinesList[i];
          if (pl && typeof pl === "object") pl._bucket = bucket;
          arr.push(pl);
        }
      }
    }

    function pushChanLine(list, x0, ptsUVZ) {
      list.push({
        applySkew: false,
        pts: ptsUVZ.map(([uN, vF, zR]) => [
          x0 + uN * cosSkew + vF * sinSkew,
          -uN * sinSkew + vF * cosSkew,
          zR,
        ]),
      });
    }

    // -----------------------------------------------------------------------
    // UNIFIED 1:1 SELECTED-TEMPLATE SPRAY SYNC (v6.10 — K-77)
    // Evaluates ALL visible layers + custom spray groups of the active/selected
    // template for EVERY bridge component directly against true 1:1 bridge
    // geometry via `window.DL_REBAR_SPRAY` so switching or editing ANY template
    // updates the Main 3D Bridge Model reinforcement 1:1 with zero mismatch!
    // -----------------------------------------------------------------------
    const syncedBySpray = new Set();
    const syncedTemplates = {};
    let slabCrashBarrierFromSpray = false;
    let ptTendonsFromSpray = false;

    if (typeof window !== "undefined" && window.DL_REBAR_SPRAY) {
      const S_SPRAY = window.DL_REBAR_SPRAY;
      const maxVisMain = includeFullPolylines ? 160 : 4;
      const maxVisFnd = includeFullPolylines ? 120 : 4;

      const roleForSprayGroup = (ck, ge) => {
        const rl = String(ge.role || "").toLowerCase();
        const sd = String(((ge.spray_spec || {}).bar_line || {}).sub_domain || "").toLowerCase();
        if (rl === "pt_tendon") return "tendon";
        if (rl === "tie" || rl === "diamond_tie" || rl === "bulb_link" || rl === "end_burst" || rl === "link" || rl === "helix" || rl === "stirrup") return "stirrup";
        if (rl === "deck_tr" || rl === "deck_long" || rl === "dist" || rl === "skin" || rl === "haunch" || rl === "cb_long" || sd === "deck_slab" || sd === "crash_barrier") return "dist";
        if (ck === "pier_cap" || ck === "pier_stem" || ck === "foundation" || ck === "abut_foundation" || ck === "abutment") return "sub";
        return "main";
      };

      const bucketForSprayGroup = (ck, ge) => {
        const sd = String(((ge.spray_spec || {}).bar_line || {}).sub_domain || "").toLowerCase();
        if (sd === "deck_slab" || sd === "crash_barrier" || ck === "deck_slab") return "deck";
        if (ck === "pier_cap" || ck === "pier_stem") return "pier";
        if (ck === "foundation" || ck === "abut_foundation") return "found";
        if (ck === "abutment") return "abut";
        return "super";
      };

      const _getBuiltinCatalog = () => {
        if (typeof window !== "undefined") {
          if (window.DL_REBAR && Array.isArray(window.DL_REBAR.BUILTIN_TEMPLATES) && window.DL_REBAR.BUILTIN_TEMPLATES.length) {
            return window.DL_REBAR.BUILTIN_TEMPLATES;
          }
          if (Array.isArray(window.DL_REBAR_BUILTIN_CATALOG) && window.DL_REBAR_BUILTIN_CATALOG.length) {
            return window.DL_REBAR_BUILTIN_CATALOG;
          }
        }
        return [];
      };

      const resolveDefaultSpecForStudioComp = (evalComp, preferId) => {
        const cat = _getBuiltinCatalog();
        if (!cat.length) return null;
        const matchComp = t => t && (t.studioComp === evalComp || (t.studioState && t.studioState.activeComp === evalComp));
        const tpl = (preferId ? cat.find(t => matchComp(t) && t.id === preferId) : null)
          || cat.find(t => matchComp(t) && t.isDefault)
          || cat.find(t => matchComp(t));
        if (!tpl) return null;
        const st = tpl.studioState && typeof tpl.studioState === "object" ? tpl.studioState : null;
        const hasLayersField = Boolean(st && Array.isArray(st.layers));
        const layers = hasLayersField ? st.layers.filter(l => l && l.visible !== false) : [];
        const rawCustomSpray = Array.isArray(tpl.customSprayGroups) && tpl.customSprayGroups.length
          ? tpl.customSprayGroups.filter(sg => sg && sg.visible !== false)
          : (st && Array.isArray(st.customSprayGroups) && st.customSprayGroups.length
            ? st.customSprayGroups.filter(sg => sg && sg.visible !== false)
            : (!hasLayersField && Array.isArray(tpl.sprayGroups) ? tpl.sprayGroups.filter(sg => sg && sg.visible !== false) : []));
        return { tpl, st, hasLayersField, layers, custom3d: [], customSpray: rawCustomSpray };
      };

      const buildCompiledSpray = (ck, evalComp, dimsMm, filterFn, preferDefaultId) => {
        let spec = getTplStudioSpec(ck);
        if (!spec && ck === "abut_foundation") {
          spec = getTplStudioSpec("foundation");
        }
        if (spec) {
          const specComp = String((spec.tpl && spec.tpl.studioComp) || (spec.st && spec.st.activeComp) || "").trim();
          if (specComp && evalComp && specComp !== evalComp) {
            // F-04 guard: NEVER feed mismatched template layers (e.g. PL-01 into open_footing) — fall back to built-in default for evalComp!
            spec = resolveDefaultSpecForStudioComp(evalComp, preferDefaultId);
          }
        } else if (evalComp === "pile_cap" || evalComp === "open_footing" || evalComp === "well_caisson") {
          spec = resolveDefaultSpecForStudioComp(evalComp, preferDefaultId);
        }
        if (!spec) return null;
        const st = spec.st || {};
        const tpl = spec.tpl || {};
        const covMm = Number(st.cover || tpl.cover || 50);
        const pat = st.activePattern || tpl.pattern || "uniform_straight";
        const cutR = Number(st.cutRatio != null ? st.cutRatio : (tpl.cutRatio != null ? tpl.cutRatio : 0.20));
        const sZone = st.stirrupZone || tpl.stirrupZone || "zoned_3";
        const baseParams = Object.assign({}, tpl.defaultParams || {}, st.params || {}, dimsMm || {});
        const compiled = (spec.layers && spec.layers.length)
          ? S_SPRAY.compileLayersToSprayGroups(evalComp, baseParams, covMm, spec.layers, pat, cutR, sZone)
          : [];
        const extra = Array.isArray(spec.customSpray) ? spec.customSpray : [];
        let list = [...compiled, ...extra];
        if (typeof filterFn === "function") list = list.filter(filterFn);
        // If user explicitly hid/deleted all bars of a layer-managed template (`hasLayersField` or `_hasLiveStudioEdits`),
        // return an intentionally empty pack (`sprayList: []`) instead of `null` so legacy hardcoded bars NEVER resurrect!
        if (!list.length && !spec.hasLayersField && !tpl._hasLiveStudioEdits) return null;
        return { spec, covMm, params: baseParams, sprayList: list, isEmpty: list.length === 0 };
      };

      const registerSprayedComponent = (ck, tpl, covMm, mappedByGroup, evalComp, allowEmptySync = false) => {
        let addedAny = false;
        (mappedByGroup || []).forEach(item => {
          if (!item || !item.meta || (!item.polys.length && includeFullPolylines)) return;
          const ge = item.meta;
          const spSpec = (ge.spray_spec && ge.spray_spec.gap) ? ge.spray_spec.gap : {};
          const sd = String(((ge.spray_spec || {}).bar_line || {}).sub_domain || "").toLowerCase();
          const isPtTendonGrp = String(ge.role || "").toLowerCase() === "pt_tendon";
          if (evalComp === "solid_slab" && sd === "crash_barrier") slabCrashBarrierFromSpray = true;
          if (isPtTendonGrp) ptTendonsFromSpray = true;
          registerBarGroup(
            {
              source_mark: ge.mark || "",
              component: isPtTendonGrp ? "pt_tendon" : ck,
              bucket: bucketForSprayGroup(ck, ge),
              description: `[${tpl.id || evalComp}: ${tpl.name || evalComp}] ${ge.desc || ge.mark}${ge.pt_spec_label ? " (" + ge.pt_spec_label + ")" : ""}`,
              is2502_shape: ge.shape || (isPtTendonGrp ? "PT (Parabolic)" : "21 (U-Bar)"),
              role: roleForSprayGroup(ck, ge),
              dia_mm: isPtTendonGrp ? Number(ge.duct_dia_mm || 75) : Number(ge.dia_mm || 20),
              spacing_mm: spSpec.mode === "count" ? null : Number(spSpec.gap_mm || spSpec.end_gap_mm || 150),
              total_bars: Math.max(1, item.totalCount),
              cut_length_m: ge.cut_length_m,
              cover_mm: covMm,
              hook_angle_deg: String(ge.shape || "").includes("51") || String(ge.shape || "").includes("77") ? 135 : 90,
            },
            item.polys
          );
          addedAny = true;
        });
        if (addedAny || allowEmptySync) {
          syncedBySpray.add(ck);
          if (ck === "deck_slab" && !addedAny && allowEmptySync) {
            // User intentionally cleared ALL bars in Deck Slab template -> also suppress legacy crash barrier bars on slab!
            slabCrashBarrierFromSpray = true;
          }
          syncedTemplates[ck] = {
            id: tpl.id || evalComp,
            name: tpl.name || evalComp,
            studioComp: evalComp,
            empty: !addedAny,
          };
        }
      };

      const btNow = geo.bridge_type;
      const isGirderRccBridge = btNow === "tbeam" || btNow === "psci" || btNow === "box" || btNow === "extra" || (btNow === "cs" && !(geo.longspan_spec && geo.longspan_spec.composite_deck));
      const deckEntry = rbMap.deck_slab;
      const explicitDeckOverride = Boolean(
        deckEntry &&
        (
          deckEntry.mode === "manual" ||
          deckEntry.mode === "default" ||
          deckEntry.mode === "auto_optimized" ||
          (deckEntry.chosenTpl && (deckEntry.chosenTpl.custom || deckEntry.chosenTpl._hasLiveStudioEdits))
        )
      );

      // K-214 / K-249: Native 100% 2D<->3D PSC I-Girder Bridge Rebar Cages only for uniform PSC-I bridges (mixed-type spans route per-span!)
      const isUniformPsci = btNow === "psci" && Array.isArray(geo.spans) && geo.spans.every(sp => sp.type === "psci");
      const nativePscPack = isUniformPsci ? _getOrFetchNativePscBridgeCages(geo) : null;
      const nativeComps = (nativePscPack && nativePscPack.components) || null;
      let nativeAbutFootingDone = false;

      const _nativeRoleFor = (compId, sg) => {
        const mk = String(sg.mark || "");
        const ly = String(sg.layer || "").toUpperCase();
        if (mk === "PT1" || ly.includes("PT_CABLE")) return "tendon";
        if (ly.includes("STIRRUP") || ly.includes("MESH") || ly.includes("PT_ANCHOR") || mk === "c5" || mk === "f7" || mk === "s4" || mk === "r11") return "stirrup";
        if (compId === "solid_slab" || ly.includes("REBAR_CB")) return "dist";
        if (compId === "abutment") return "sub";
        return "main";
      };

      if (nativeComps) {
        // K-214.1: PSC Longitudinal Girder (29/29 marks + PT1 across EVERY girder in EVERY span!)
        const lgPack = nativeComps.psci_girder;
        if (lgPack && lgPack.native_3d_cage && Array.isArray(lgPack.studio_groups) && lgPack.studio_groups.length) {
          const gYs = (tb && Array.isArray(tb.girder_y_m) && tb.girder_y_m.length) ? tb.girder_y_m : [-3.0, 0.0, 3.0];
          const cD = lgPack.concrete_dims_mm || {};
          const L_nat = Math.max(2000, Number(cD.L || 44500));
          const D_nat = Math.max(600, Number(cD.D || 2800));
          lgPack.studio_groups.forEach(sg => {
            const polysOut = [];
            const isPt = sg.mark === "PT1";
            geo.spans.forEach((spn, spIdx) => {
              if (!includeFullPolylines && spIdx > 0) return;
              const xMidS = 0.5 * (spn.x_girder_start_m + spn.x_girder_end_m);
              const LgMm = Math.max(2000, Math.round((spn.L_girder_m - 0.04) * 1000));
              const DgMm = Math.max(600, Math.round((spn.D_total_m - wcThk - ds) * 1000));
              const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
              const zBotS = frlMid - spn.D_total_m;
              const ySc = LgMm / L_nat;
              const zSc = DgMm / D_nat;
              gYs.forEach(gy => {
                (sg.polylines_3d_mm || []).forEach(poly => {
                  if (Array.isArray(poly) && poly.length >= 2) {
                    polysOut.push({
                      applySkew: true,
                      pts: poly.map(([xm, ym, zm]) => [xMidS + (ym * ySc) / 1000, Number(gy) + xm / 1000, zBotS + (zm * zSc) / 1000]),
                    });
                  }
                });
              });
            });
            if (isPt) ptTendonsFromSpray = true;
            registerBarGroup({
              source_mark: sg.mark,
              component: isPt ? "pt_tendon" : "rcc_girder",
              bucket: "super",
              description: `[Native 2D↔3D PSC L-Girder] Mark ${sg.mark}`,
              is2502_shape: isPt ? "PT (Parabolic)" : "2D-Synced 3D",
              role: _nativeRoleFor("psci_girder", sg),
              dia_mm: isPt ? 75 : Number(sg.dia_mm || 16),
              total_bars: Math.max(1, polysOut.length),
              cover_mm: 40,
            }, polysOut);
          });
          syncedBySpray.add("rcc_girder");
          syncedTemplates.rcc_girder = { id: "PI-01", name: `Native 2D↔3D PSC L-Girder (${lgPack.mark_count}/29 + PT1)`, studioComp: "psci_girder" };
        }

        // K-221: RCC Bulb-T Longitudinal Girder (22/22 marks across EVERY girder in EVERY span, 1:1 with Bulb-T Concrete!)
        const tbPack = nativeComps.tbeam_3g;
        if (btNow === "tbeam" && tbPack && tbPack.native_3d_cage && Array.isArray(tbPack.studio_groups) && tbPack.studio_groups.length) {
          const gYs = (tb && Array.isArray(tb.girder_y_m) && tb.girder_y_m.length) ? tb.girder_y_m : [-3.0, 0.0, 3.0];
          const cD = tbPack.concrete_dims_mm || {};
          const L_nat = Math.max(2000, Number(cD.L_girder || 19024));
          const D_nat = Math.max(600, Number(cD.D_girder || 1590));
          const bBulbNat = Math.max(350, Number(cD.bw_bulb || 625));
          const bBulbLiveMm = Math.max(350, Math.round(((tb && tb.bulb_w_m) || 0.625) * 1000));
          const xScTb = Math.min(1.0, bBulbLiveMm / bBulbNat);
          tbPack.studio_groups.forEach(sg => {
            const polysOut = [];
            geo.spans.forEach((spn, spIdx) => {
              if (!includeFullPolylines && spIdx > 0) return;
              const xMidS = 0.5 * (spn.x_girder_start_m + spn.x_girder_end_m);
              const LgMm = Math.max(2000, Math.round((spn.L_girder_m - 0.04) * 1000));
              const DgMm = Math.max(600, Math.round((spn.D_total_m - wcThk - ds) * 1000));
              const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
              const zBotS = frlMid - spn.D_total_m;
              const ySc = LgMm / L_nat;
              const zSc = DgMm / D_nat;
              gYs.forEach(gy => {
                (sg.polylines_3d_mm || []).forEach(poly => {
                  if (Array.isArray(poly) && poly.length >= 2) {
                    polysOut.push({
                      applySkew: true,
                      pts: poly.map(([xm, ym, zm]) => [xMidS + (ym * ySc) / 1000, Number(gy) + (xm * xScTb) / 1000, zBotS + (zm * zSc) / 1000]),
                    });
                  }
                });
              });
            });
            registerBarGroup({
              source_mark: sg.mark,
              component: "rcc_girder",
              bucket: "super",
              description: `[Native 2D↔3D RCC Bulb-T Girder] Mark ${sg.mark}`,
              is2502_shape: "2D-Synced 3D",
              role: _nativeRoleFor("tbeam_3g", sg),
              dia_mm: Number(sg.dia_mm || 16),
              total_bars: Math.max(1, polysOut.length),
              cover_mm: 40,
            }, polysOut);
          });
          syncedBySpray.add("rcc_girder");
          syncedTemplates.rcc_girder = { id: "TB-01", name: `Native 2D↔3D RCC Bulb-T (${tbPack.mark_count}/22 Marks)`, studioComp: "tbeam_3g" };
        }

        // K-214.2: PSC Deck Slab & Crash Barriers (14/14 marks + CB1/CB2 across EVERY span!)
        const dsPack = nativeComps.solid_slab;
        if (dsPack && dsPack.native_3d_cage && Array.isArray(dsPack.studio_groups) && dsPack.studio_groups.length) {
          const cD = dsPack.concrete_dims_mm || {};
          const W_nat = Math.max(2000, Number(cD.deck_w || W * 1000));
          const L_nat = Math.max(2000, Number(cD.L_slab || 44960));
          dsPack.studio_groups.forEach(sg => {
            const polysOut = [];
            geo.spans.forEach((spn, spIdx) => {
              if (!includeFullPolylines && spIdx > 0) return;
              const xMidS = 0.5 * (spn.x_girder_start_m + spn.x_girder_end_m);
              const LgMm = Math.max(2000, Math.round((spn.L_girder_m - 0.04) * 1000));
              const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
              const zBaseD = frlMid - wcThk - ds;
              const xSc = (W * 1000) / W_nat;
              const ySc = LgMm / L_nat;
              (sg.polylines_3d_mm || []).forEach(poly => {
                if (Array.isArray(poly) && poly.length >= 2) {
                  polysOut.push({
                    applySkew: true,
                    pts: poly.map(([xm, ym, zm]) => [xMidS + (ym * ySc) / 1000, (xm * xSc) / 1000, zBaseD + zm / 1000]),
                  });
                }
              });
            });
            registerBarGroup({
              source_mark: sg.mark,
              component: (sg.mark === "CB1" || sg.mark === "CB2") ? "crash_barrier" : "deck_slab",
              bucket: "deck",
              description: `[Native 2D↔3D Deck Slab] ${sg.name || sg.mark}`,
              is2502_shape: "2D-Synced 3D",
              role: _nativeRoleFor("solid_slab", sg),
              dia_mm: Number(sg.dia_mm || 12),
              total_bars: Math.max(1, polysOut.length),
              cover_mm: 40,
            }, polysOut);
          });
          slabCrashBarrierFromSpray = true;
          syncedBySpray.add("deck_slab");
          syncedTemplates.deck_slab = { id: "SL-06", name: `Native 2D↔3D Deck Slab (${dsPack.mark_count}/14 + CB)`, studioComp: "solid_slab" };
        }

        // K-214.3: PSC End & Intermediate Cross Girders (13/13 End + 13/13 Int = 26/26 marks!)
        const xgEndPack = nativeComps.cross_girder_end;
        const xgIntPack = nativeComps.cross_girder_int;
        if (xgEndPack && xgEndPack.native_3d_cage && Array.isArray(xgEndPack.studio_groups) && xgEndPack.studio_groups.length) {
          const allXgEntries = [
            { pack: xgEndPack, isEndTarget: true },
            ...(xgIntPack && xgIntPack.native_3d_cage && Array.isArray(xgIntPack.studio_groups) ? [{ pack: xgIntPack, isEndTarget: false }] : []),
          ];
          allXgEntries.forEach(({ pack, isEndTarget }) => {
            const cD = pack.concrete_dims_mm || {};
            const H_nat = Math.max(400, Number(isEndTarget ? cD.H_end : cD.H_int) || 2650);
            const W_nat = Math.max(2000, Number(cD.deck_w || W * 1000));
            pack.studio_groups.forEach(sg => {
              const polysOut = [];
              geo.spans.forEach((spn, spIdx) => {
                if (!includeFullPolylines && spIdx > 0) return;
                const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
                const hXg = Math.max(0.50, spn.D_total_m - wcThk - 0.25);
                const zBotX = frlMid - wcThk - hXg;
                const xSc = (W * 1000) / W_nat;
                const zSc = (hXg * 1000) / H_nat;
                const xLocs = isEndTarget
                  ? [spn.x_brg_start_m, spn.x_brg_end_m]
                  : Array.from({ length: spn.n_int_diaph || 3 }, (_, di) => spn.x_brg_start_m + (spn.L_eff_brg_m * (di + 1)) / ((spn.n_int_diaph || 3) + 1));
                xLocs.forEach(xd => {
                  (sg.polylines_3d_mm || []).forEach(poly => {
                    if (Array.isArray(poly) && poly.length >= 2) {
                      polysOut.push({
                        applySkew: true,
                        pts: poly.map(([xm, ym, zm]) => [xd + ym / 1000, (xm * xSc) / 1000, zBotX + (zm * zSc) / 1000]),
                      });
                    }
                  });
                });
              });
              registerBarGroup({
                source_mark: sg.mark,
                component: "cross_girder",
                bucket: "super",
                description: `[Native 2D↔3D ${isEndTarget ? "End" : "Int"} Cross-Girder] Mark ${sg.mark}`,
                is2502_shape: "2D-Synced 3D",
                role: _nativeRoleFor("cross_girder", sg),
                dia_mm: Number(sg.dia_mm || 16),
                total_bars: Math.max(1, polysOut.length),
                cover_mm: 40,
              }, polysOut);
            });
          });
          syncedBySpray.add("cross_girder");
          syncedTemplates.cross_girder = { id: "CG-01+CG-03", name: "Native 2D↔3D Cross Girders (26/26 Marks)", studioComp: "cross_girder" };
        }

        // K-214.4 + K-221 + F-05: Wall Abutment (AB-01 Open Raft OR AB-02 Shared Pile Abutment — rigid channel skew + full pile depth guard!)
        const abPack = nativeComps.abutment;
        const wallAbtsNative = (geo.abutments || []).filter(ab => ab && ab.abutment_type !== "spill");
        if (wallAbtsNative.length && abPack && abPack.native_3d_cage && Array.isArray(abPack.studio_groups) && abPack.studio_groups.length) {
          const isPileAbEng = String(abPack.abutment_engine || "") === "AB-02+PF-01";
          const abFnd0 = wallAbtsNative[0] && wallAbtsNative[0].foundation;
          const abFndKind0 = String((abFnd0 && abFnd0.kind) || "open").toLowerCase();
          const ftgMatchesLive = (isPileAbEng && abFndKind0 === "pile") || (!isPileAbEng && (abFndKind0 === "open" || abFndKind0 === "raft"));
          const cDAb = abPack.concrete_dims_mm || {};
          const dPcapNatM = (Number(cDAb.D_pcap) || 1800) / 1000;
          // F-05: Check if native footing cage actually matches live pile depth, grid & dims;
          // if truncated (e.g. L_pile_vis = 4.5m on a 14m pile) or mismatched, let full-depth spray reinforce the foundation!
          let nativeFtgValid = ftgMatchesLive;
          if (nativeFtgValid && abFnd0) {
            if (isPileAbEng) {
              const livePileLenMm = Math.round(Number(abFnd0.pile_len_m || 12.0) * 1000);
              const natPileVisMm = Number(cDAb.L_pile_vis || 0);
              const natLxMm = Number(cDAb.L_pcap_LL || 0);
              const natDcMm = Number(cDAb.D_pcap || 0);
              const natNpx = Number(cDAb.N_px || 0);
              const natNpy = Number(cDAb.N_py || 0);
              if (
                natPileVisMm < livePileLenMm - 500 ||
                (natLxMm > 0 && Math.abs(natLxMm - abFnd0.cap_w_long_m * 1000) > 350) ||
                (natDcMm > 0 && Math.abs(natDcMm - abFnd0.cap_h_m * 1000) > 150) ||
                (natNpx > 0 && natNpx !== Math.round(abFnd0.n_long || 0)) ||
                (natNpy > 0 && natNpy !== Math.round(abFnd0.n_trans || 0))
              ) {
                nativeFtgValid = false;
              }
            } else {
              const natLFtgMm = Number(cDAb.L_ftg || 0);
              const natDMaxMm = Number(cDAb.ftg_d_max || 0);
              if (
                (natLFtgMm > 0 && Math.abs(natLFtgMm - abFnd0.cap_w_long_m * 1000) > 350) ||
                (natDMaxMm > 0 && Math.abs(natDMaxMm - abFnd0.cap_h_m * 1000) > 150)
              ) {
                nativeFtgValid = false;
              }
            }
          }
          const natOpenCenterShiftM = (!isPileAbEng && Number.isFinite(Number(cDAb.L_heel)) && Number.isFinite(Number(cDAb.L_toe)))
            ? ((Number(cDAb.L_heel) - Number(cDAb.L_toe)) / 2000)
            : 0;
          abPack.studio_groups.forEach(sg => {
            const isFtgMark = isPileAbEng ? /^P\d/i.test(String(sg.mark || "")) : /^f\d/i.test(String(sg.mark || ""));
            if (isFtgMark && !nativeFtgValid) return;
            const polysOut = [];
            wallAbtsNative.forEach((abSpec, aIdx) => {
              if (!includeFullPolylines && aIdx > 0) return;
              const xa = abSpec.chainage_m;
              const sgn = abSpec.backfill_sgn;
              const capTopRl = abSpec.foundation ? abSpec.foundation.cap_top_rl_m : 0;
              const capThkM = abSpec.foundation ? Number(abSpec.foundation.cap_h_m || abSpec.foundation.cap_thk_m || abSpec.foundation.thk_m || dPcapNatM) : dPcapNatM;
              const zBaseA = isPileAbEng ? (capTopRl - capThkM) : capTopRl;
              const liveUOff = (abSpec.foundation && Number(abSpec.foundation.u_offset_m)) || 0;
              const uFtgDelta = isFtgMark ? (liveUOff - (isPileAbEng ? 0 : sgn * natOpenCenterShiftM)) : 0;
              (sg.polylines_3d_mm || []).forEach(poly => {
                if (Array.isArray(poly) && poly.length >= 2) {
                  // Rigid channel rotation (pushChanLine == mapChannelPt 1:1 -> zero 2.07m skew escape at 30 deg!)
                  pushChanLine(
                    polysOut,
                    xa,
                    poly.map(([xm, ym, zm]) => [uFtgDelta - sgn * (xm / 1000), (ym / 1000) * geo.sec_skew, zBaseA + zm / 1000])
                  );
                }
              });
            });
            registerBarGroup({
              source_mark: sg.mark,
              component: isFtgMark ? "foundation" : "abutment",
              bucket: isFtgMark ? "found" : "abut",
              description: `[Native 2D↔3D Abutment] ${sg.name || sg.mark}`,
              is2502_shape: "2D-Synced 3D",
              role: _nativeRoleFor("abutment", sg),
              dia_mm: Number(sg.dia_mm || 16),
              total_bars: Math.max(1, polysOut.length),
              cover_mm: isFtgMark ? 75 : 50,
            }, polysOut);
          });
          if (nativeFtgValid) nativeAbutFootingDone = true;
          syncedBySpray.add("abutment");
          syncedTemplates.abutment = {
            id: isPileAbEng ? "AB-02+PF-01" : "AB-01+OF-01",
            name: `Native 2D↔3D ${isPileAbEng ? "Pile " : ""}Abutment (${abPack.mark_count} Marks)`,
            studioComp: "abutment",
          };
        }
      }

      // 1. BOX CULVERT (`boxb`)
      if (btNow === "boxb" && geo.box_culvert_spec) {
        const bc = geo.box_culvert_spec;
        const xMidB = geo.x0_chainage_m + 0.5 * geo.total_length_m;
        const zTopB = geo.spans[0].frl_start_m - bc.cover_m - (bc.cover_m < 0.05 ? wcThk : 0);
        const hTotB = bc.ts_m + bc.Hc_m + bc.tb_m;
        const zBotB = zTopB - hTotB;
        const cellWMm = Math.round(((geo.total_length_m - (bc.n_cells + 1) * bc.tw_m) / Math.max(1, bc.n_cells)) * 1000);
        const dimsB = {
          nCells: Math.max(1, Math.round(bc.n_cells || 2)),
          cellW: Math.max(1500, cellWMm),
          cellH: Math.round(bc.Hc_m * 1000),
          wallT: Math.round(bc.tw_m * 1000),
          barrel: Math.round(W * 1000),
        };
        const pack = buildCompiledSpray("box_culvert", "box_2cell", dimsB);
        if (pack) {
          const evB = S_SPRAY.evaluateSprayGroups3D("box_2cell", pack.params, pack.covMm, pack.sprayList, maxVisMain);
          const mapped = (evB.groups_eval || []).map(ge => ({
            meta: ge,
            totalCount: ge.sprayed_count,
            polys: (ge.polylines_3d_mm || []).map(poly => ({
              applySkew: true,
              pts: poly.map(([xm, ym, zm]) => [xMidB + xm / 1000, ym / 1000, zBotB + zm / 1000]),
            })),
          }));
          registerSprayedComponent("box_culvert", pack.spec.tpl, pack.covMm, mapped, "box_2cell", true);
        }
      } else {
        // 2. SUPERSTRUCTURE RCC / PSC GIRDER (K-249: Per-Span Type Routing — handles mixed psci + tbeam / splate + slab!)
        const _isRccGirderType = t => (t === "tbeam" || t === "psci" || t === "box" || t === "extra" || (t === "cs" && !(geo.longspan_spec && geo.longspan_spec.composite_deck)));
        const hasAnyRccGirderSpan = (geo.spans || []).some(spn => _isRccGirderType(spn.type));
        if (hasAnyRccGirderSpan && rbMap.rcc_girder && !syncedBySpray.has("rcc_girder")) {
          const pbSpec = geo.psc_box_spec || {};
          const filterGirder = (sg => {
            const sd = String(((sg.bar_line || {}).sub_domain) || "").toLowerCase();
            if (rbMap.deck_slab && sd === "crash_barrier") return false;
            if (explicitDeckOverride && (sd === "deck_slab" || sd === "box_top_slab")) return false;
            return true;
          });
          const gMap = new Map();
          let tplMeta = null;
          let covMeta = 50;
          let lastEvalComp = "tbeam_3g";
          const rccSpans = (geo.spans || []).filter(spn => _isRccGirderType(spn.type));
          rccSpans.forEach((spn, spIdx) => {
            if (!includeFullPolylines && spIdx > 0 && spn.type === rccSpans[0].type) return;
            const spType = spn.type || btNow;
            const isPsciS = spType === "psci";
            const isPscBoxS = spType === "box" || spType === "extra" || spType === "cs";
            const evalComp = isPscBoxS ? "psc_box_1cell" : (isPsciS ? "psci_girder" : "tbeam_3g");
            lastEvalComp = evalComp;
            const spGys = (Array.isArray(spn.girder_y_m) && spn.girder_y_m.length >= 2)
              ? spn.girder_y_m
              : ((tb && Array.isArray(tb.girder_y_m) && tb.girder_y_m.length >= 2) ? tb.girder_y_m : null);
            const nGUse = Math.max(2, spn.nG || (spGys && spGys.length) || 3);
            const gYmm = spGys ? spGys.map(v => Math.round(Number(v) * 1000)) : null;
            const bwMm = Math.round((spn.bw_m || (tb && tb.web_bw_m) || (isPsciS ? 0.30 : 0.40)) * 1000);
            const bulbWMm = Math.round((spn.bulb_w_m || (tb && tb.bulb_w_m) || Math.max(0.58, (spn.bw_m || 0.30) * 1.6)) * 1000);
            const dsUse = spn.ds_m || ds;
            const xMidS = 0.5 * (spn.x_girder_start_m + spn.x_girder_end_m);
            const LgMm = Math.max(2000, Math.round((spn.L_girder_m - 0.12) * 1000));
            const DMm = Math.max(250, Math.round((spn.D_total_m - wcThk) * 1000));
            const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
            const zBotS = frlMid - spn.D_total_m;
            const dimsG = isPscBoxS
              ? {
                  deckW: Math.round(W * 1000),
                  boxD: DMm,
                  botW: Math.round((pbSpec.w_bot_box_m || Math.max(W * 0.48, 4.4)) * 1000),
                  webT: Math.round((pbSpec.web_thk_m || 0.40) * 1000),
                  topT: Math.round((pbSpec.top_slab_m || dsUse) * 1000),
                  botT: Math.round((pbSpec.bot_slab_m || 0.26) * 1000),
                  span: LgMm,
                }
              : (isPsciS
                  ? {
                      deckW: Math.round(W * 1000),
                      girderD: DMm,
                      webB: bwMm,
                      bulbW: bulbWMm,
                      topFlangeW: Math.max(bulbWMm, bwMm + 340),
                      slabT: Math.round(dsUse * 1000),
                      span: LgMm,
                      endBlockL: Math.min(2300, Math.max(1200, Math.round(0.08 * LgMm))),
                      taperL: Math.min(2000, Math.max(1000, Math.round(0.07 * LgMm))),
                      nGirders: nGUse,
                      girderYmm: gYmm,
                    }
                  : { deckW: Math.round(W * 1000), girderD: DMm, webB: bwMm, slabT: Math.round(dsUse * 1000), span: LgMm, nGirders: nGUse, girderYmm: gYmm });
            const pack = buildCompiledSpray("rcc_girder", evalComp, dimsG, filterGirder);
            if (!pack) return;
            tplMeta = pack.spec.tpl;
            covMeta = pack.covMm;
            const evG = S_SPRAY.evaluateSprayGroups3D(evalComp, pack.params, pack.covMm, pack.sprayList, maxVisMain);
            const multS = includeFullPolylines ? 1 : rccSpans.filter(s2 => s2.type === spType).length;
            (evG.groups_eval || []).forEach((ge, gi) => {
              const gk = `${evalComp}:${gi}`;
              if (!gMap.has(gk)) gMap.set(gk, { meta: ge, totalCount: 0, polys: [] });
              const ent = gMap.get(gk);
              ent.meta = ge;
              ent.totalCount += ge.sprayed_count * multS;
              (ge.polylines_3d_mm || []).forEach(poly => {
                ent.polys.push({
                  applySkew: true,
                  pts: poly.map(([xm, ym, zm]) => [xMidS + ym / 1000, xm / 1000, zBotS + zm / 1000]),
                });
              });
            });
          });
          if (tplMeta) {
            registerSprayedComponent("rcc_girder", tplMeta, covMeta, Array.from(gMap.values()), lastEvalComp, true);
          }
        }

        // 3. DECK SLAB / SOLID SLAB & CRASH BARRIER (Per-Span Type Routing — solid slab vs girder deck!)
        const hasAnySolidSlab = (geo.spans || []).some(spn => spn.type === "slab");
        const hasAnyNonGirderSpan = (geo.spans || []).some(spn => !_isRccGirderType(spn.type));
        const needSeparateDeckSpray = btNow !== "susp" && (
          !isGirderRccBridge ||
          hasAnySolidSlab ||
          hasAnyNonGirderSpan ||
          btNow === "psci" ||
          explicitDeckOverride
        );
        if (btNow !== "susp" && rbMap.deck_slab && !syncedBySpray.has("deck_slab")) {
          const cbWMm = Math.round((geo.deck.crash_barrier_w_m || 0.50) * 1000);
          const camberDropM = 0.025 * ((geo.deck.carriageway_width_m || Math.max(4.0, W - 1.0)) / 2);
          const cbHMm = Math.round((geo.deck.crash_barrier_h_m || 0.95) * 1000);
          const camberDropMm = Math.round(camberDropM * 1000);
          const dMap = new Map();
          let tplMeta = null;
          let covMeta = 45;
          geo.spans.forEach((spn, spIdx) => {
            const spType = spn.type || btNow;
            const isSolidSpan = spType === "slab";
            if (!includeFullPolylines && spIdx > 0 && spType === geo.spans[0].type) return;
            const needFullThisSpan = isSolidSpan || !_isRccGirderType(spType) || spType === "psci" || explicitDeckOverride;
            const filterDeckSpan = needFullThisSpan
              ? null
              : (sg => String(((sg.bar_line || {}).sub_domain) || "").toLowerCase() === "crash_barrier");
            const xMidS = 0.5 * (spn.x_girder_start_m + spn.x_girder_end_m);
            const LgMm = Math.max(2000, Math.round((spn.L_girder_m - 0.12) * 1000));
            const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
            const dsUse = spn.ds_m || ds;
            const slDMm = isSolidSpan ? Math.max(250, Math.round((spn.D_total_m - wcThk) * 1000)) : Math.max(180, Math.round(dsUse * 1000));
            const zBaseD = isSolidSpan ? (frlMid - spn.D_total_m) : (frlMid - wcThk - dsUse);
            const pack = buildCompiledSpray("deck_slab", "solid_slab", { slW: Math.round(W * 1000), slD: slDMm, slL: LgMm, cbW: cbWMm, cbH: cbHMm, camberDropMm }, filterDeckSpan);
            if (!pack) return;
            tplMeta = pack.spec.tpl;
            covMeta = pack.covMm;
            const evD = S_SPRAY.evaluateSprayGroups3D("solid_slab", pack.params, pack.covMm, pack.sprayList, maxVisMain);
            const multD = includeFullPolylines ? 1 : geo.spans.filter(s2 => (s2.type || btNow) === spType).length;
            (evD.groups_eval || []).forEach((ge, gi) => {
              const dk = `${isSolidSpan ? "slab" : "deck"}:${gi}`;
              if (!dMap.has(dk)) dMap.set(dk, { meta: ge, totalCount: 0, polys: [] });
              const ent = dMap.get(dk);
              ent.meta = ge;
              ent.totalCount += ge.sprayed_count * multD;
              (ge.polylines_3d_mm || []).forEach(poly => {
                ent.polys.push({
                  applySkew: true,
                  pts: poly.map(([xm, ym, zm]) => [xMidS + ym / 1000, xm / 1000, zBaseD + zm / 1000]),
                });
              });
            });
          });
          if (tplMeta) {
            // Crash barrier is ALWAYS owned 1:1 by the `deck_slab` template (never fall back to legacy hardcoded `crashBarrierBars`!)
            slabCrashBarrierFromSpray = true;
            const mappedDeck = Array.from(dMap.values());
            if (needSeparateDeckSpray) {
              registerSprayedComponent("deck_slab", tplMeta, covMeta, mappedDeck, "solid_slab", true);
            } else if (mappedDeck.length) {
              registerSprayedComponent("crash_barrier", tplMeta, covMeta, mappedDeck, "solid_slab", true);
            }
          }
        }

        // 4. CROSS-GIRDERS / DIAPHRAGMS (Per-Span for `tbeam` & `psci` spans!)
        const xgSpans = (geo.spans || []).filter(spn => spn.type === "tbeam" || spn.type === "psci");
        if (xgSpans.length && rbMap.cross_girder && !syncedBySpray.has("cross_girder")) {
          const mappedByGroup = [];
          let tplMeta = null;
          let covMeta = 45;
          xgSpans.forEach((spn, spIdx) => {
            if (!includeFullPolylines && spIdx > 0) return;
            const gYsX = (Array.isArray(spn.girder_y_m) && spn.girder_y_m.length >= 2)
              ? spn.girder_y_m
              : ((tb && Array.isArray(tb.girder_y_m) && tb.girder_y_m.length >= 2) ? tb.girder_y_m : null);
            if (!gYsX) return;
            const yMinG = Math.min(...gYsX);
            const yMaxG = Math.max(...gYsX);
            const yMidG = 0.5 * (yMinG + yMaxG);
            const cgLMm = Math.max(1800, Math.round((yMaxG - yMinG) * 1000));
            const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
            const dsUse = spn.ds_m || ds;
            const xgList = [
              { x: spn.x_brg_start_m, isEnd: true },
              { x: spn.x_brg_end_m, isEnd: true },
            ];
            if (includeFullPolylines) {
              for (let d = 1; d <= (spn.n_int_diaph || 0); d++) {
                xgList.push({ x: spn.x_brg_start_m + (spn.L_eff_brg_m * d) / ((spn.n_int_diaph || 0) + 1), isEnd: false });
              }
            }
            xgList.forEach(({ x: xd, isEnd }) => {
              const bwXg = isEnd ? (spn.type === "psci" ? 0.32 : (tb.end_xg_bw_m || 0.35)) : (spn.type === "psci" ? 0.25 : (tb.int_xg_bw_m || 0.28));
              const hXg = Math.max(0.50, spn.D_total_m - wcThk - dsUse - 0.14);
              const zBotX = frlMid - wcThk - dsUse - hXg;
              const pack = buildCompiledSpray("cross_girder", "cross_girder", { cgL: cgLMm, cgW: Math.round(bwXg * 1000), cgD: Math.round(hXg * 1000) });
              if (!pack) return;
              tplMeta = pack.spec.tpl;
              covMeta = pack.covMm;
              const evX = S_SPRAY.evaluateSprayGroups3D("cross_girder", pack.params, pack.covMm, pack.sprayList, includeFullPolylines ? 80 : 4);
              (evX.groups_eval || []).forEach((ge, gi) => {
                if (!mappedByGroup[gi]) mappedByGroup[gi] = { meta: ge, totalCount: 0, polys: [] };
                mappedByGroup[gi].meta = ge;
                mappedByGroup[gi].totalCount += ge.sprayed_count;
                (ge.polylines_3d_mm || []).forEach(poly => {
                  mappedByGroup[gi].polys.push({
                    applySkew: true,
                    pts: poly.map(([xm, ym, zm]) => [xd + ym / 1000, yMidG + xm / 1000, zBotX + zm / 1000]),
                  });
                });
              });
            });
          });
          if (tplMeta) {
            registerSprayedComponent("cross_girder", tplMeta, covMeta, mappedByGroup, "cross_girder", true);
          }
        }

        // 5. PIER CAPS (all non-pylon piers — K-249 stepped seat & K-258 cap profile params passed per pier!)
        const shpPier = Object.assign(
          { pier_cap_profile: "curved", pier_wall_cutwater: "semicircular" },
          geo.component_shapes || {},
          (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {}
        );
        const stdPiers = (geo.piers || []).filter(pr => pr && pr.pier_type !== "pylon");
        if (stdPiers.length && rbMap.pier_cap) {
          const mappedByGroup = [];
          let tplMeta = null;
          let covMeta = 50;
          stdPiers.forEach((pr, pIdx) => {
            if (!includeFullPolylines && pIdx > 0 && !pr.is_stepped_cap) return;
            const xp = pr.chainage_m;
            const lCapMm = Math.round(Math.max(2.0, pr.cap_l_skew_m || pr.cap_l_trans_m * geo.sec_skew) * 1000);
            const wCapMm = Math.round(Math.max(1.0, pr.cap_w_long_m) * 1000);
            const hCapMm = Math.round(Math.max(0.6, pr.cap_h_m) * 1000);
            const pack = buildCompiledSpray("pier_cap", "pier_cap", {
              capL: lCapMm,
              capW: wCapMm,
              capD: hCapMm,
              capStepH: Math.round((pr.cap_step_m || 0) * 1000),
              stepSide: pr.step_side || "none",
              pedHL: Math.round((pr.ped_h_left_m || 0) * 1000),
              pedHR: Math.round((pr.ped_h_right_m || 0) * 1000),
              pierTwinOff: Math.round((pr.pier_twin_offset_m || (geo.bearings && geo.bearings.pier_twin_offset_m) || 0.45) * 1000),
              pier_cap_profile: shpPier.pier_cap_profile || "curved",
              pier_type: pr.pier_type || "circ",
            });
            if (!pack) return;
            tplMeta = pack.spec.tpl;
            covMeta = pack.covMm;
            const evCap = S_SPRAY.evaluateSprayGroups3D("pier_cap", pack.params, pack.covMm, pack.sprayList, maxVisMain);
            const multP = includeFullPolylines ? 1 : (stdPiers.some(p2 => p2.is_stepped_cap) ? 1 : stdPiers.length);
            (evCap.groups_eval || []).forEach((ge, gi) => {
              if (!mappedByGroup[gi]) mappedByGroup[gi] = { meta: ge, totalCount: 0, polys: [] };
              mappedByGroup[gi].meta = ge;
              mappedByGroup[gi].totalCount += ge.sprayed_count * multP;
              (ge.polylines_3d_mm || []).forEach(poly => {
                const tmp = [];
                pushChanLine(tmp, xp, poly.map(([xm, ym, zm]) => [ym / 1000, xm / 1000, pr.z_cap_bot_m + zm / 1000]));
                mappedByGroup[gi].polys.push(tmp[0]);
              });
            });
          });
          if (tplMeta) {
            registerSprayedComponent("pier_cap", tplMeta, covMeta, mappedByGroup, "pier_cap", true);
          }
        }

        // F-10 helper: Ensure vertical stem main bars anchor cleanly across the cold joint into the foundation cap
        // (works seamlessly both when `rebar_spray_engine` consumes `starterEmbedMm` and as a graceful fallback before/without it!)
        const _applyStarterEmbedMm = (poly, ge, embedMm, maxDropMm, covMm) => {
          if (!Array.isArray(poly) || poly.length < 2 || !(embedMm > 0)) return poly;
          const rl = String(ge.role || "").toLowerCase();
          const sd = String(((ge.spray_spec || {}).bar_line || {}).sub_domain || (ge.spray_spec || {}).sub_domain || "").toLowerCase();
          if ((rl !== "main" && rl !== "curtailed") || (sd && sd !== "full")) return poly;
          let minZ = Infinity;
          let maxZ = -Infinity;
          for (let i = 0; i < poly.length; i++) {
            const zv = Number(poly[i][2]);
            if (zv < minZ) minZ = zv;
            if (zv > maxZ) maxZ = zv;
          }
          if (maxZ - minZ < 400) return poly; // skip horizontal bars
          const dropClamped = Math.max(150, Math.min(embedMm, maxDropMm));
          if (minZ < -10) {
            // Engine already extended downward -> clamp so it never punches below cap soffit
            return poly.map(([px, py, pz]) => [px, py, Math.max(-maxDropMm, pz)]);
          }
          if (minZ <= covMm + 45) {
            // Engine started at +cov -> shift base vertices down into foundation cap to bridge the cold joint!
            return poly.map(([px, py, pz]) => [px, py, pz <= covMm + 45 ? -dropClamped : pz]);
          }
          return poly;
        };

        // 6. PIER STEMS / COLUMNS (all non-pylon piers -> `pier_rect` or `pier_circ`)
        if (stdPiers.length && rbMap.pier_stem) {
          const mappedByGroup = [];
          let tplMeta = null;
          let covMeta = 50;
          let evalCompUsed = "pier_circ";
          stdPiers.forEach((pr, pIdx) => {
            if (!includeFullPolylines && pIdx > 0) return;
            const xp = pr.chainage_m;
            const zBase = pr.foundation.cap_top_rl_m;
            const fndCapH = Math.max(0.4, Number((pr.foundation && pr.foundation.cap_h_m) || 1.2));
            const starterEmbedMm = Math.round(Math.max(250, Math.min(fndCapH - 0.15, 0.90) * 1000));
            const maxDropMm = Math.max(200, Math.round((fndCapH - 0.10) * 1000));
            const hShMm = Math.round(Math.max(1.2, (pr.z_cap_bot_m || (zBase + pr.shaft_h_m)) - zBase) * 1000);
            const capHPr = Math.max(0.6, Number(pr.cap_h_m || 1.2));
            const capEmbedMm = Math.round(Math.max(250, Math.min(capHPr - 0.15, 0.90) * 1000));
            const isRectPier = pr.pier_type === "wall" || pr.pier_type === "hammer";
            if (isRectPier) {
              evalCompUsed = "pier_rect";
              const wUMm = Math.round(Math.max(0.6, pr.col_dia_m) * 1000);
              const wVMm = Math.round(Math.max(1.4, pr.wall_len_skew_m || pr.wall_len_trans_m * geo.sec_skew) * 1000);
              const pack = buildCompiledSpray("pier_stem", "pier_rect", {
                bx: wVMm,
                by: wUMm,
                hz: hShMm,
                starterEmbedMm,
                capEmbedMm,
                pier_wall_cutwater: shpPier.pier_wall_cutwater || "semicircular",
                pier_type: pr.pier_type || "wall",
              });
              if (!pack) return;
              tplMeta = pack.spec.tpl;
              covMeta = pack.covMm;
              const evP = S_SPRAY.evaluateSprayGroups3D("pier_rect", pack.params, pack.covMm, pack.sprayList, maxVisMain);
              (evP.groups_eval || []).forEach((ge, gi) => {
                if (!mappedByGroup[gi]) mappedByGroup[gi] = { meta: ge, totalCount: 0, polys: [] };
                mappedByGroup[gi].meta = ge;
                mappedByGroup[gi].totalCount += includeFullPolylines ? ge.sprayed_count : (ge.sprayed_count * stdPiers.length);
                (ge.polylines_3d_mm || []).forEach(poly => {
                  const embPoly = _applyStarterEmbedMm(poly, ge, starterEmbedMm, maxDropMm, covMeta);
                  const tmp = [];
                  pushChanLine(tmp, xp, embPoly.map(([xm, ym, zm]) => [ym / 1000, xm / 1000, zBase + zm / 1000]));
                  mappedByGroup[gi].polys.push(tmp[0]);
                });
              });
            } else {
              evalCompUsed = "pier_circ";
              const dColMm = Math.round(Math.max(0.8, pr.col_dia_m) * 1000);
              const pack = buildCompiledSpray("pier_stem", "pier_circ", {
                dia: dColMm,
                hz: hShMm,
                starterEmbedMm,
                capEmbedMm,
                pier_type: pr.pier_type || "circ",
              });
              if (!pack) return;
              tplMeta = pack.spec.tpl;
              covMeta = pack.covMm;
              const evC = S_SPRAY.evaluateSprayGroups3D("pier_circ", pack.params, pack.covMm, pack.sprayList, maxVisMain);
              const colYs = Array.isArray(pr.col_y_m) && pr.col_y_m.length ? pr.col_y_m : [0];
              colYs.forEach((yc, cIdx) => {
                if (!includeFullPolylines && cIdx > 0) return;
                const vCol = yc * geo.sec_skew;
                (evC.groups_eval || []).forEach((ge, gi) => {
                  if (!mappedByGroup[gi]) mappedByGroup[gi] = { meta: ge, totalCount: 0, polys: [] };
                  mappedByGroup[gi].meta = ge;
                  mappedByGroup[gi].totalCount += includeFullPolylines ? ge.sprayed_count : (ge.sprayed_count * stdPiers.length * colYs.length);
                  (ge.polylines_3d_mm || []).forEach(poly => {
                    const embPoly = _applyStarterEmbedMm(poly, ge, starterEmbedMm, maxDropMm, covMeta);
                    const tmp = [];
                    pushChanLine(tmp, xp, embPoly.map(([xm, ym, zm]) => [xm / 1000, vCol + ym / 1000, zBase + zm / 1000]));
                    mappedByGroup[gi].polys.push(tmp[0]);
                  });
                });
              });
            }
          });
          if (tplMeta) {
            registerSprayedComponent("pier_stem", tplMeta, covMeta, mappedByGroup, evalCompUsed, true);
          }
        }

        // 7. FOUNDATIONS (`pile_cap`, `open_footing`, `well_caisson`) — F-01, F-02, F-03, F-04, F-06
        if (rbMap.foundation || rbMap.abut_foundation) {
          const shpF = Object.assign(
            { footing_profile: "sloped", footing_edge_ratio: 0.50, pier_wall_cutwater: "semicircular" },
            geo.component_shapes || {},
            (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {}
          );
          const cwStyleF = shpF.pier_wall_cutwater || "semicircular";
          const _computePierStemHalfV = (pr) => {
            const secS = geo.sec_skew || 1;
            const rC = (pr.col_dia_m || 1.2) / 2;
            if (pr.pier_type === "pylon") {
              const ys = Array.isArray(pr.col_y_m) && pr.col_y_m.length ? pr.col_y_m : [0];
              return Math.max(...ys.map(y => Math.abs(Number(y) || 0))) * secS + ((pr.pylon_bt_m || pr.col_dia_m || 1.2) / 2);
            }
            if (pr.pier_type === "wall") {
              const wSkewLen = pr.wall_len_skew_m || pr.wall_len_trans_m * secS;
              const noseL = cwStyleF === "pointed" ? (rC * 1.45) : (cwStyleF === "square" ? 0 : rC);
              const hwWall = Math.max(0.5, wSkewLen / 2 - noseL);
              return hwWall + noseL;
            }
            if (pr.pier_type === "hammer") {
              const wHamSkew = pr.wall_len_skew_m || (2.70 + (pr.col_dia_m || 1.2)) * secS;
              const noseH = cwStyleF === "pointed" ? (rC * 1.45) : (cwStyleF === "square" ? 0 : rC);
              const hwHam = Math.max(0.6, wHamSkew / 2 - noseH);
              return hwHam + noseH;
            }
            if (Array.isArray(pr.col_y_m) && pr.col_y_m.length > 1) {
              return Math.max(...pr.col_y_m.map(y => Math.abs(Number(y) || 0))) * secS + rC;
            }
            return rC;
          };

          const pierFndList = (geo.piers || [])
            .filter(pr => pr && pr.foundation)
            .map(pr => ({
              x: pr.chainage_m,
              f: pr.foundation,
              isAbut: false,
              backfillSgn: 1,
              stemHalfU: (pr.pylon_bl_m || pr.col_dia_m || 1.2) / 2,
              stemHalfV: _computePierStemHalfV(pr),
            }));
          const abutFndList = nativeAbutFootingDone
            ? []
            : (geo.abutments || [])
                .filter(ab => ab && ab.foundation)
                .map(ab => ({
                  x: ab.chainage_m,
                  f: ab.foundation,
                  isAbut: true,
                  backfillSgn: Number(ab.backfill_sgn || 1),
                  stemHalfU: (ab.stem_thk_m || 1.0) / 2,
                  stemHalfV: ((ab.seat_width_trans_m || geo.deck.overall_width_m) / 2) * geo.sec_skew,
                }));

          const evalFnds = [];
          if (includeFullPolylines) {
            pierFndList.forEach(item => evalFnds.push(Object.assign({}, item, { countMult: 1 })));
            abutFndList.forEach(item => evalFnds.push(Object.assign({}, item, { countMult: 1 })));
          } else {
            if (pierFndList.length) evalFnds.push(Object.assign({}, pierFndList[0], { countMult: pierFndList.length }));
            if (abutFndList.length) evalFnds.push(Object.assign({}, abutFndList[0], { countMult: abutFndList.length }));
          }

          // F-04: Separate Pier vs Abutment slots & composite group keys `${evalComp}:${isAbut?"abut":"pier"}:${gi}`
          // so mixed Pier & Abutment foundations NEVER overwrite each other's BBS marks, counts, or cut lengths!
          const slotBuckets = {
            foundation: { map: new Map(), tplMeta: null, covMeta: 75, evalComp: "pile_cap" },
            abut_foundation: { map: new Map(), tplMeta: null, covMeta: 75, evalComp: "open_footing" },
          };

          evalFnds.forEach(({ x, f, isAbut, backfillSgn, stemHalfU, stemHalfV, countMult }) => {
            const fKind = String(f.kind || "pile").toLowerCase();
            const isWell = fKind.includes("well");
            const isOpen = fKind.includes("open") || fKind.includes("raft");
            const wFMm = Math.round(Math.max(1.5, f.cap_w_long_m) * 1000);
            const lFMm = Math.round(Math.max(2.0, f.cap_l_trans_m) * 1000);
            const hFMm = Math.round(Math.max(0.6, f.cap_h_m) * 1000);
            const uOffM = isOpen ? Number(f.u_offset_m || 0) : 0;
            const fProf = shpF.footing_profile || "sloped";
            const edgeRatioF = clamp(Number(shpF.footing_edge_ratio || f.edge_ratio || 0.50), 0.35, 0.80);
            const edgeDMm = Math.round(Math.max(350, hFMm * edgeRatioF));
            const stemTMm = Math.round(Math.max(500, stemHalfU * 2 * 1000));
            const isSlopedAbut = Boolean(isOpen && isAbut && fProf === "sloped");
            const fndSgn = isAbut ? (backfillSgn || 1) : 1;
            const slotCk = (isAbut && pierFndList.length > 0) ? "abut_foundation" : "foundation";
            const bkt = slotBuckets[slotCk];

            let evalCompHere = "pile_cap";
            let evF = null;
            let zBaseF = f.cap_bot_rl_m;
            let covHere = 75;
            let wellOffsetsV = [0];
            let wellOutDiaM = 0;

            if (isWell) {
              evalCompHere = "well_caisson";
              // F-01: Read actual f.D_outer_m, f.well_len_m, f.D_inner_m -> steinT, and loop ALL f.n_wells!
              const dOutM = Math.max(3.5, Number(f.D_outer_m || f.Dw || 6.0));
              wellOutDiaM = dOutM;
              const wdMm = Math.round(dOutM * 1000);
              const wellLenM = Math.max(
                3.0,
                Number(f.well_len_m || ((f.cap_bot_rl_m != null && f.toe_rl_m != null) ? (f.cap_bot_rl_m - f.toe_rl_m) : 0) || f.well_h_m || f.Df || 12.0)
              );
              const whMm = Math.round(wellLenM * 1000);
              const dInM = Number(f.D_inner_m);
              const steinTMm = (Number.isFinite(dInM) && dInM > 0.5 && dInM < dOutM - 0.5)
                ? Math.round(Math.max(350, ((dOutM - dInM) / 2) * 1000))
                : Math.round(Math.max(350, wdMm * 0.16));
              const nW = Math.max(1, Math.round(Number(f.n_wells || 1)));
              const stepVW = nW > 1 ? (dOutM + 1.0) : 0;
              wellOffsetsV = Array.from({ length: nW }, (_, w) => (w - (nW - 1) / 2) * stepVW);
              const pack = buildCompiledSpray(slotCk, "well_caisson", { wellDia: wdMm, steinT: steinTMm, wellH: whMm, capD: hFMm }, null, "WL-01");
              if (!pack) return;
              bkt.tplMeta = pack.spec.tpl;
              covHere = pack.covMm;
              bkt.covMeta = covHere;
              bkt.evalComp = evalCompHere;
              evF = S_SPRAY.evaluateSprayGroups3D("well_caisson", pack.params, pack.covMm, pack.sprayList, maxVisFnd);
              zBaseF = (f.cap_bot_rl_m || 0) - whMm / 1000;
            } else if (isOpen) {
              evalCompHere = "open_footing";
              // F-03: Explicitly override OF-01 sloped-raft defaults on Pier open footings; pass exact sloped params on Abutment!
              const toeLMm = isAbut
                ? Math.round(Math.max(200, 0.5 * wFMm - Math.abs(uOffM) * 1000 - 0.5 * stemTMm))
                : Math.round(Math.max(200, (wFMm - stemTMm) / 2));
              const openDims = {
                ftX: wFMm,
                ftY: lFMm,
                ftD: hFMm,
                isSlopedRaft: isSlopedAbut,
                footing_profile: fProf,
                edgeD: fProf === "flat" ? hFMm : edgeDMm,
                toeL: toeLMm,
                stemT: stemTMm,
                pedW: stemTMm,
                hasPedestal: false,
              };
              const openFilter = !isAbut
                ? (sg => {
                    const rl = String((sg && sg.role) || "").toLowerCase();
                    const sd = String((((sg && sg.bar_line) || {}).sub_domain) || "").toLowerCase();
                    // Suppress phantom pedestal hoops on pier open footings where no concrete pedestal exists
                    if (rl === "ped_tie" || sd === "footing_ped") return false;
                    return true;
                  })
                : null;
              const pack = buildCompiledSpray(slotCk, "open_footing", openDims, openFilter, isAbut ? "OF-01" : "OF-02");
              if (!pack) return;
              bkt.tplMeta = pack.spec.tpl;
              covHere = pack.covMm;
              bkt.covMeta = covHere;
              bkt.evalComp = evalCompHere;
              evF = S_SPRAY.evaluateSprayGroups3D("open_footing", pack.params, pack.covMm, pack.sprayList, maxVisFnd);
            } else {
              evalCompHere = "pile_cap";
              const fDpM = Number(f.Dp || 1.2);
              const defPitchM = +(3.0 * fDpM).toFixed(3);
              const pLenMm = Math.round(Math.max(3.0, f.pile_len_m || 10.0) * 1000);
              const nL = Math.max(1, Math.round(f.n_long || 2));
              const nT = Math.max(1, Math.round(f.n_trans || 2));
              const pL = Number(f.pitch_long_m || defPitchM) * 1000;
              const pT = Number(f.pitch_trans_m || defPitchM) * 1000;
              const wFPileMm = f.cap_w_long_m ? wFMm : Math.round(((nL > 1 ? (nL - 1) * (pL / 1000) : 0) + fDpM + 0.30) * 1000);
              const lFPileMm = f.cap_l_trans_m ? lFMm : Math.round(((nT > 1 ? (nT - 1) * (pT / 1000) : 0) + fDpM + 0.30) * 1000);
              const pileCentersMm = [];
              for (let ix = 0; ix < nL; ix++) {
                const ux = (ix - (nL - 1) / 2) * pL;
                for (let iy = 0; iy < nT; iy++) {
                  const vy = (iy - (nT - 1) / 2) * pT;
                  pileCentersMm.push([Math.round(ux), Math.round(vy)]);
                }
              }
              const pack = buildCompiledSpray(slotCk, "pile_cap", {
                pcX: wFPileMm,
                pcY: lFPileMm,
                pcD: hFMm,
                pileDia: Math.round(fDpM * 1000),
                pileLen: pLenMm,
                nPiles: nL * nT,
                pileCentersMm,
              }, null, "PL-01");
              if (!pack) return;
              bkt.tplMeta = pack.spec.tpl;
              covHere = pack.covMm;
              bkt.covMeta = covHere;
              bkt.evalComp = evalCompHere;
              evF = S_SPRAY.evaluateSprayGroups3D("pile_cap", pack.params, pack.covMm, pack.sprayList, maxVisFnd);
            }
            if (!evF) return;

            // Analytical sloped/stepped open-footing top envelope for 0.0mm rebar protrusion!
            const hwF = f.cap_w_long_m / 2;
            const hlF = f.cap_l_trans_m / 2;
            const u0F = uOffM - hwF, u1F = uOffM + hwF;
            const fHM = Math.max(0.4, f.cap_h_m);
            const hEdgeM = Math.max(0.35, fHM * edgeRatioF);
            const collarM = clamp(Number(shpF.footing_collar_mm || 220) / 1000, 0.15, 0.35);
            const tu0F = clamp(-stemHalfU - collarM, u0F + 0.12, u1F - 0.24);
            const tu1F = clamp(+stemHalfU + collarM, tu0F + 0.24, u1F - 0.12);
            const tvHalfF = isAbut
              ? (hlF - Math.min(0.35, Math.max(0.0, (hlF - stemHalfV) * 0.85)))
              : clamp(stemHalfV + collarM, 0.55, hlF - 0.15);
            const covM = Math.max(0.06, (covHere || 75) / 1000);
            const maxZAt = (uVal, vVal) => {
              if (!isOpen || fProf === "flat") return zBaseF + fHM - covM;
              if (fProf === "stepped") {
                const inTop = (uVal >= -stemHalfU - 0.55 && uVal <= stemHalfU + 0.55 && Math.abs(vVal) <= (isAbut ? hlF - 0.20 : Math.min(hlF - 0.20, Math.max(0.70, stemHalfV + 0.45))));
                return zBaseF + (inTop ? fHM : hEdgeM) - covM;
              }
              // Sloped frustum linear height interpolation along u & v (1:1 with buildFoundation3D!)
              let fracU = 0;
              if (uVal < tu0F) fracU = clamp((tu0F - uVal) / Math.max(0.05, tu0F - u0F), 0, 1);
              else if (uVal > tu1F) fracU = clamp((uVal - tu1F) / Math.max(0.05, u1F - tu1F), 0, 1);
              const fracV = Math.abs(vVal) > tvHalfF ? clamp((Math.abs(vVal) - tvHalfF) / Math.max(0.05, hlF - tvHalfF), 0, 1) : 0;
              const fDrop = Math.max(fracU, fracV);
              return zBaseF + (fHM - fDrop * (fHM - hEdgeM)) - covM;
            };

            const wellLoop = isWell ? wellOffsetsV : [0];
            (evF.groups_eval || []).forEach((ge, gi) => {
              const grpKey = `${evalCompHere}:${isAbut ? "abut" : "pier"}:${gi}`;
              if (!bkt.map.has(grpKey)) bkt.map.set(grpKey, { meta: ge, totalCount: 0, polys: [] });
              const entry = bkt.map.get(grpKey);
              entry.meta = ge;
              entry.totalCount += ge.sprayed_count * countMult * wellLoop.length;

              // F-02: Inspect ALL metadata fields (desc, role, mark, name, sub_domain, spray_spec.bar_line.sub_domain)
              // Note: use word boundary for `ped` so "Sloped" / "Stepped" footing descriptions NEVER false-match as starter/pedestal!
              const geRole = String(ge.role || "").toLowerCase();
              const geSd = String(((ge.spray_spec || {}).bar_line || {}).sub_domain || (ge.spray_spec || {}).sub_domain || ge.sub_domain || "").toLowerCase();
              const isStarterGroup =
                geRole === "starter" ||
                geRole === "ped_tie" ||
                geSd === "starter_zone" ||
                geSd === "footing_ped" ||
                /\b(?:starter|dowel|ped|pedestal|stem_starter)\b|starter|dowel|pedestal|ped_tie|footing_ped|stem_starter/i.test(
                  `${ge.desc || ""} ${ge.role || ""} ${ge.mark || ""} ${ge.name || ""} ${ge.sub_domain || ""} ${geSd}`
                );
              // OF-01 f7 vertical two-way shear links span the entire raft (grid_x_offsets [-0.4..+0.4]), NOT a stem starter
              const isSlabShearLink = isSlopedAbut && geRole === "ped_tie" && /shear|mat-tie/i.test(String(ge.desc || ""));
              const isTrueStarter = isStarterGroup && !isSlabShearLink;

              wellLoop.forEach((vWellOff, wIdx) => {
                if (!includeFullPolylines && wIdx > 0) return;
                (ge.polylines_3d_mm || []).forEach(poly => {
                  const tmp = [];
                  let ptsM = poly.map(([xm, ym, zm]) => {
                    // F-02 + F-03: Flip abutment open-footing xm by backfill_sgn (A1 = -1, A2 = +1);
                    // keep stem starters aligned at u=0 with ZERO double-offset!
                    const uM = isOpen
                      ? ((isTrueStarter && !isSlopedAbut) ? (fndSgn * (xm / 1000)) : (uOffM + fndSgn * (xm / 1000)))
                      : (uOffM + xm / 1000);
                    const vM = vWellOff + ym / 1000;
                    const zM = zBaseF + zm / 1000;
                    return [uM, vM, zM];
                  });
                  if (isOpen && !isTrueStarter && fProf !== "flat" && ptsM.length >= 2) {
                    // Subdivide long horizontal top bars at BOTH u-shoulders (tu0F, tu1F) AND v-shoulders (-tvHalfF, +tvHalfF)
                    const densified = [];
                    const zEdgeBar = zBaseF + hEdgeM - covM;
                    for (let pi = 0; pi < ptsM.length; pi++) {
                      const pA = ptsM[pi];
                      densified.push([pA[0], pA[1], Math.min(pA[2], maxZAt(pA[0], pA[1]))]);
                      if (pi + 1 < ptsM.length) {
                        const pB = ptsM[pi + 1];
                        const du = pB[0] - pA[0];
                        const dv = pB[1] - pA[1];
                        if (Math.max(pA[2], pB[2]) > zEdgeBar - 0.02) {
                          const tCuts = [];
                          if (Math.abs(du) > 0.20) {
                            [tu0F, tu1F].forEach(uc => {
                              const tc = (uc - pA[0]) / du;
                              if (tc > 0.02 && tc < 0.98) tCuts.push(tc);
                            });
                          }
                          if (Math.abs(dv) > 0.20) {
                            [-tvHalfF, +tvHalfF].forEach(vc => {
                              const tc = (vc - pA[1]) / dv;
                              if (tc > 0.02 && tc < 0.98) tCuts.push(tc);
                            });
                          }
                          tCuts.sort((a, b) => a - b);
                          tCuts.forEach(tc => {
                            const ux = pA[0] + tc * du;
                            const vx = pA[1] + tc * dv;
                            const zx = pA[2] + tc * (pB[2] - pA[2]);
                            densified.push([ux, vx, Math.min(zx, maxZAt(ux, vx))]);
                          });
                        }
                      }
                    }
                    ptsM = densified;
                  }
                  pushChanLine(tmp, x, ptsM);
                  entry.polys.push(tmp[0]);
                });
              });
            });

            // F-01: Twin/Multi-Well Rectangular Tie-Beam Cap Reinforcement (longitudinal top/bot U-bars + closed stirrups)
            if (isWell && wellLoop.length >= 2) {
              const effCapWM = Math.max(f.cap_w_long_m, wellOutDiaM + 0.40);
              const hwTie = Math.max(0.40, effCapWM / 2 - covM);
              const hlTie = Math.max(1.00, f.cap_l_trans_m / 2 - covM);
              const zBotTie = f.cap_bot_rl_m + covM + 0.030;
              const zTopTie = f.cap_top_rl_m - covM - 0.030;
              const uLegTie = Math.min(Math.max(0.18, f.cap_h_m - 2 * covM - 0.12), 0.45);
              const nTieLongTrue = Math.max(6, Math.round((2 * hwTie) / 0.15) + 1) * 2;
              const nTieLongVis = includeFullPolylines ? Math.min(18, Math.max(6, Math.round((2 * hwTie) / 0.35) + 1)) : 2;
              const cutTieLongM = r3(2 * hlTie + 2 * uLegTie);
              const keyMain = `${evalCompHere}:${isAbut ? "abut" : "pier"}:tie_main`;
              if (!bkt.map.has(keyMain)) {
                bkt.map.set(keyMain, {
                  meta: {
                    mark: "WT1",
                    role: "main",
                    desc: "Twin-Well Tie-Beam Cap Top & Bottom Longitudinal Main U-Bars (T28 @ 150 c/c)",
                    shape: "21 (U-Bar)",
                    dia_mm: 28,
                    cut_length_m: cutTieLongM,
                    spray_spec: { bar_line: { sub_domain: "well_cap" }, gap: { mode: "gap", gap_mm: 150 } },
                  },
                  totalCount: 0,
                  polys: [],
                });
              }
              const eMain = bkt.map.get(keyMain);
              eMain.totalCount += nTieLongTrue * countMult;
              const rTie28 = is2502MandrelRadiusM(28);
              for (let iu = 0; iu < nTieLongVis; iu++) {
                const uPos = -hwTie + (2 * hwTie * iu) / Math.max(1, nTieLongVis - 1);
                pushChanLine(eMain.polys, x, filletPolyline3D([
                  [uPos, -hlTie, zBotTie + uLegTie], [uPos, -hlTie, zBotTie], [uPos, +hlTie, zBotTie], [uPos, +hlTie, zBotTie + uLegTie],
                ], rTie28));
                pushChanLine(eMain.polys, x, filletPolyline3D([
                  [uPos, -hlTie, zTopTie - uLegTie], [uPos, -hlTie, zTopTie], [uPos, +hlTie, zTopTie], [uPos, +hlTie, zTopTie - uLegTie],
                ], rTie28));
              }

              const nTieStirTrue = Math.max(8, Math.round((2 * hlTie) / 0.175) + 1);
              const nTieStirVis = includeFullPolylines ? Math.min(26, Math.max(8, Math.round((2 * hlTie) / 0.55) + 1)) : 2;
              const cutTieStirM = r3(2 * (2 * hwTie + Math.max(0.2, zTopTie - zBotTie)) + 0.32);
              const keyStir = `${evalCompHere}:${isAbut ? "abut" : "pier"}:tie_stir`;
              if (!bkt.map.has(keyStir)) {
                bkt.map.set(keyStir, {
                  meta: {
                    mark: "WT2",
                    role: "tie",
                    desc: "Twin-Well Tie-Beam Cap Closed Shear Stirrups (T16 @ 175 c/c, 135° Hooks)",
                    shape: "51 (135° Tie)",
                    dia_mm: 16,
                    cut_length_m: cutTieStirM,
                    spray_spec: { bar_line: { sub_domain: "well_cap" }, gap: { mode: "gap", gap_mm: 175 } },
                  },
                  totalCount: 0,
                  polys: [],
                });
              }
              const eStir = bkt.map.get(keyStir);
              eStir.totalCount += nTieStirTrue * countMult;
              for (let iv = 0; iv < nTieStirVis; iv++) {
                const vPos = (-hlTie + 0.15) + ((2 * hlTie - 0.30) * iv) / Math.max(1, nTieStirVis - 1);
                pushChanLine(
                  eStir.polys,
                  x,
                  makePlanarClosedStirrup135(-hwTie, +hwTie, zBotTie, zTopTie, 16, (uP, zP, wOff) => [uP, vPos + wOff, zP])
                );
              }
            }
          });

          if (slotBuckets.foundation.tplMeta) {
            registerSprayedComponent("foundation", slotBuckets.foundation.tplMeta, slotBuckets.foundation.covMeta, Array.from(slotBuckets.foundation.map.values()), slotBuckets.foundation.evalComp, true);
          }
          if (slotBuckets.abut_foundation.tplMeta) {
            registerSprayedComponent("abut_foundation", slotBuckets.abut_foundation.tplMeta, slotBuckets.abut_foundation.covMeta, Array.from(slotBuckets.abut_foundation.map.values()), slotBuckets.abut_foundation.evalComp, true);
          }
          if (nativeAbutFootingDone && !pierFndList.length) {
            syncedBySpray.add("foundation");
          }
        }

        // 8. ABUTMENTS (Wall / Counterfort -> `abutment`)
        const wallAbts = (geo.abutments || []).filter(ab => ab && ab.abutment_type !== "spill");
        if (wallAbts.length && rbMap.abutment && !syncedBySpray.has("abutment")) {
          const mappedByGroup = [];
          let tplMeta = null;
          let covMeta = 75;
          wallAbts.forEach((abSpec, aIdx) => {
            if (!includeFullPolylines && aIdx > 0) return;
            const xa = abSpec.chainage_m;
            const sgn = abSpec.backfill_sgn;
            const zBaseA = abSpec.foundation.cap_top_rl_m;
            const abFndCapH = Math.max(0.4, Number((abSpec.foundation && abSpec.foundation.cap_h_m) || 1.2));
            const abStarterEmbedMm = Math.round(Math.max(250, Math.min(abFndCapH - 0.15, 0.90) * 1000));
            const abMaxDropMm = Math.max(200, Math.round((abFndCapH - 0.10) * 1000));
            const hAbMm = Math.round(Math.max(1.8, abSpec.z_cap_bot_m - zBaseA) * 1000);
            const tAbMm = Math.round(Math.max(0.5, abSpec.stem_thk_m * geo.sec_skew) * 1000);
            const capHMm = Math.round(Math.max(0.5, abSpec.cap_h_m || 0.9) * 1000);
            const frlA = aIdx === 0 ? (geo.spans[0].frl_start_m) : (geo.spans[geo.spans.length - 1].frl_end_m);
            const dwHMm = Math.round(Math.max(0.6, frlA - abSpec.z_cap_top_m) * 1000);
            // Pass the TRUE drawn abutment geometry so template bars fit the concrete 1:1 (not the template's SUB01 sample sizes)
            const shpA = geo.component_shapes || {};
            const secA = geo.sec_skew || 1;
            const capProfA = String(shpA.abut_cap_profile || "curved");
            const featA = computeAbutSeatFeatures(abSpec, (geo.bearings && geo.bearings.y_positions_m) || [], secA, geo.deck.wearing_coat_m || 0.065, geo.bearings || {}, capProfA);
            const halfStem = abSpec.stem_thk_m / 2;
            const corbBMm = Math.round(Math.max(0.1, abSpec.cap_back_proj_m - halfStem) * secA * 1000);
            const toSprayBox = (bx) => ({
              cx: Math.round(-sgn * 0.5 * (bx.u0 + bx.u1) * secA * 1000),
              cy: Math.round(0.5 * (bx.v0 + bx.v1) / secA * 1000),
              wx: Math.round(Math.abs(bx.u1 - bx.u0) * secA * 1000),
              ly: Math.round(Math.abs(bx.v1 - bx.v0) / secA * 1000),
              h: Math.round(bx.h * 1000),
              anch: Math.round((bx.anch || 0.5) * 1000),
            });
            const wwTypeA = String(shpA.wing_wall_type || "return_parallel");
            const pack = buildCompiledSpray("abutment", "abutment", {
              abL: Math.round((abSpec.seat_width_trans_m || W) * 1000),
              abH: hAbMm,
              abT: tAbMm,
              capH: capHMm,
              dirtWallH: dwHMm,
              frontProj: Math.round(Math.max(0.05, abSpec.cap_front_proj_m - halfStem) * secA * 1000),
              corbB: corbBMm,
              dirtWallT: Math.round(abSpec.dirt_wall_thk_m * secA * 1000),
              returnWallL: corbBMm + Math.round((abSpec.return_wall_len_m || 3.5) * secA * 1000),
              rwTopT: Math.round((abSpec.return_wall_thk_m || 0.45) * 1000),
              rwBotT: Math.round((abSpec.return_wall_thk_bot_m || abSpec.return_wall_thk_m || 0.45) * 1000),
              capProfile: capProfA,
              capNoseHMm: Math.round(featA.noseH * 1000),
              pedBoxesMm: featA.peds.map(toSprayBox),
              stopperBoxesMm: shpA.abut_seismic_stoppers === false ? [] : featA.stoppers.map(toSprayBox),
              starterEmbedMm: abStarterEmbedMm,
            }, sg => {
              const sd = String(((sg && sg.bar_line) || {}).sub_domain || "").toLowerCase();
              if (sd === "return_wall" && (wwTypeA !== "return_parallel" || shpA.wing_wall_type === "none")) return false;
              return true;
            });
            if (!pack) return;
            tplMeta = pack.spec.tpl;
            covMeta = pack.covMm;
            const evA = S_SPRAY.evaluateSprayGroups3D("abutment", pack.params, pack.covMm, pack.sprayList, maxVisMain);
            (evA.groups_eval || []).forEach((ge, gi) => {
              if (!mappedByGroup[gi]) mappedByGroup[gi] = { meta: ge, totalCount: 0, polys: [] };
              mappedByGroup[gi].meta = ge;
              mappedByGroup[gi].totalCount += includeFullPolylines ? ge.sprayed_count : (ge.sprayed_count * wallAbts.length);
              (ge.polylines_3d_mm || []).forEach(poly => {
                const embPoly = _applyStarterEmbedMm(poly, ge, abStarterEmbedMm, abMaxDropMm, covMeta);
                mappedByGroup[gi].polys.push({
                  applySkew: true,
                  pts: embPoly.map(([xm, ym, zm]) => [xa - sgn * (xm / 1000), ym / 1000, zBaseA + zm / 1000]),
                });
              });
            });
          });
          if (tplMeta) {
            registerSprayedComponent("abutment", tplMeta, covMeta, mappedByGroup, "abutment", true);
          }
        }
      }
    }

    // -----------------------------------------------------------------------
    // CASE A: MULTI-CELL RCC BOX BRIDGE / CULVERT (`boxb`) — SP:34 Fig. 12.6 Rigid Frame Cage
    // -----------------------------------------------------------------------
    if (geo.bridge_type === "boxb" && geo.box_culvert_spec) {
      const bc = geo.box_culvert_spec;
      const rbBox = rbMap.box_culvert && rbMap.box_culvert.chosen;
      const xB0 = geo.x0_chainage_m, xB1 = xB0 + geo.total_length_m;
      const zTopSlab = geo.spans[0].frl_start_m - bc.cover_m - (bc.cover_m < 0.05 ? wcThk : 0);
      const zBotSlab = zTopSlab - bc.ts_m - bc.Hc_m - bc.tb_m;
      const cov = 0.050;
      const diaMain = rbBox ? rbBox.diaMm : 20;
      const spBoxMm = rbBox && rbBox.spacingMm ? rbBox.spacingMm : 150;
      const boxCurt = rbBox && rbBox.pattern === "alternate_curtailed" ? clamp(rbBox.cutRatio || 0.22, 0.12, 0.35) : 0;
      const diaWall = Math.max(12, diaMain - 4), diaHn = 16, diaDist = 12;
      const R20 = is2502MandrelRadiusM(diaMain), R16 = is2502MandrelRadiusM(diaWall);
      const cellSpan = (geo.total_length_m - bc.tw_m) / bc.n_cells;
      const clearCellW = Math.max(0.8, cellSpan - bc.tw_m);
      const wallLap = Math.min(0.45, bc.Hc_m * 0.32);
      const slabHookIn = Math.max(0.06, Math.min(is2502Hook90TailM(diaMain), bc.ts_m - 2 * cov - 0.025));
      const raftHookIn = Math.max(0.06, Math.min(is2502Hook90TailM(diaMain), bc.tb_m - 2 * cov - 0.025));
      const legWallAnc = Math.min(0.38, clearCellW * 0.30);
      const hnLeg = Math.min(0.32, bc.Hc_m * 0.22, clearCellW * 0.24);
      const nSlices = includeFullPolylines ? Math.max(8, Math.min(30, Math.round((W * 1000) / Math.max(380, spBoxMm * 3.4)))) : 2;

      const topBars = [], botBars = [], wallBars = [], haunchBars = [], distBars = [];
      for (let s = 0; s <= nSlices; s++) {
        const yS = -W / 2 + 0.08 + ((W - 0.16) * s) / Math.max(1, nSlices);
        const isCurtSlice = boxCurt > 0 && s % 2 === 1;

        // 1. Top Slab Outer Face U-Bar (IS:2502 Shape C — turns 90° down into outer face of end walls)
        topBars.push({
          applySkew: true,
          pts: filletPolyline3D([
            [xB0 + cov, yS, zTopSlab - bc.ts_m - wallLap],
            [xB0 + cov, yS, zTopSlab - cov],
            [xB1 - cov, yS, zTopSlab - cov],
            [xB1 - cov, yS, zTopSlab - bc.ts_m - wallLap],
          ], R20),
        });

        // 2. Top Slab Inner (Soffit Sagging) Bars:
        //    - Full-length slices: Shape-C U-bar anchored inside top slab thickness at end walls
        //    - Curtailed slices (BC-T2): Straight Shape-A bars per cell (IRC:112 Cl. 15.2.1 — zero mid-span 90° vertical hooks!)
        if (isCurtSlice) {
          const dxCellCurt = clearCellW * boxCurt * 0.55;
          for (let c = 0; c < bc.n_cells; c++) {
            const xCellL = xB0 + bc.tw_m + c * cellSpan;
            const xCellR = xCellL + clearCellW;
            topBars.push({
              applySkew: true,
              pts: [
                [xCellL + dxCellCurt, yS, zTopSlab - bc.ts_m + cov],
                [xCellR - dxCellCurt, yS, zTopSlab - bc.ts_m + cov],
              ],
            });
          }
        } else {
          topBars.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xB0 + cov + 0.025, yS, zTopSlab - bc.ts_m + cov + slabHookIn],
              [xB0 + cov + 0.025, yS, zTopSlab - bc.ts_m + cov],
              [xB1 - cov - 0.025, yS, zTopSlab - bc.ts_m + cov],
              [xB1 - cov - 0.025, yS, zTopSlab - bc.ts_m + cov + slabHookIn],
            ], R20),
          });
        }

        // 3. Bottom Raft Outer (Bottom) & Inner (Top) Bars including Cantilever Toe Projections (`bc.proj_m`)!
        const xRaftL = xB0 - bc.proj_m + cov;
        const xRaftR = xB1 + bc.proj_m - cov;
        botBars.push({
          applySkew: true,
          pts: filletPolyline3D([
            [xRaftL, yS, zBotSlab + cov + raftHookIn],
            [xRaftL, yS, zBotSlab + cov],
            [xRaftR, yS, zBotSlab + cov],
            [xRaftR, yS, zBotSlab + cov + raftHookIn],
          ], R20),
        });
        if (isCurtSlice) {
          const dxCellCurt = clearCellW * boxCurt * 0.55;
          for (let c = 0; c < bc.n_cells; c++) {
            const xCellL = xB0 + bc.tw_m + c * cellSpan;
            const xCellR = xCellL + clearCellW;
            botBars.push({
              applySkew: true,
              pts: [
                [xCellL + dxCellCurt, yS, zBotSlab + bc.tb_m - cov],
                [xCellR - dxCellCurt, yS, zBotSlab + bc.tb_m - cov],
              ],
            });
          }
        } else {
          botBars.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xRaftL + 0.02, yS, zBotSlab + bc.tb_m - cov - raftHookIn],
              [xRaftL + 0.02, yS, zBotSlab + bc.tb_m - cov],
              [xRaftR - 0.02, yS, zBotSlab + bc.tb_m - cov],
              [xRaftR - 0.02, yS, zBotSlab + bc.tb_m - cov - raftHookIn],
            ], R20),
          });
        }

        // 4. Vertical Wall Bars (Both Faces) — STRICTLY bent INWARD at End Walls (w=0 & w=n_cells) so 0.0 mm ever pokes into earth!
        for (let w = 0; w <= bc.n_cells; w++) {
          const xw = xB0 + bc.tw_m / 2 + cellSpan * w;
          [-bc.tw_m / 2 + cov, +bc.tw_m / 2 - cov].forEach((dxF, fi) => {
            const dirH = w === 0 ? +1 : (w === bc.n_cells ? -1 : (fi === 0 ? -1 : +1));
            const xBar = xw + dxF;
            const xTip = clamp(xBar + dirH * legWallAnc, xB0 + cov + 0.02, xB1 - cov - 0.02);
            const zAncBot = zBotSlab + cov + 0.022 + (fi * 0.014);
            const zAncTop = zTopSlab - cov - 0.022 - (fi * 0.014);
            wallBars.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xTip, yS, zAncBot],
                [xBar, yS, zAncBot],
                [xBar, yS, zAncTop],
                [xTip, yS, zAncTop],
              ], R16),
            });
          });
        }

        // 5. 45° Diagonal Corner Haunch Bars (IS:2502 Shape H) at all 4 corners of every cell
        const hn = bc.haunch_m;
        for (let c = 0; c < bc.n_cells; c++) {
          const xLeftInner = xB0 + bc.tw_m + c * cellSpan;
          const xRightInner = xLeftInner + clearCellW;
          const zCeil = zTopSlab - bc.ts_m;
          const zFloor = zBotSlab + bc.tb_m;
          haunchBars.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xLeftInner - cov, yS, zCeil - hn - hnLeg],
              [xLeftInner - cov, yS, zCeil - hn],
              [xLeftInner + hn, yS, zCeil + cov],
              [xLeftInner + hn + hnLeg, yS, zCeil + cov],
            ], R16),
          });
          haunchBars.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xRightInner - hn - hnLeg, yS, zCeil + cov],
              [xRightInner - hn, yS, zCeil + cov],
              [xRightInner + cov, yS, zCeil - hn],
              [xRightInner + cov, yS, zCeil - hn - hnLeg],
            ], R16),
          });
          haunchBars.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xLeftInner - cov, yS, zFloor + hn + hnLeg],
              [xLeftInner - cov, yS, zFloor + hn],
              [xLeftInner + hn, yS, zFloor - cov],
              [xLeftInner + hn + hnLeg, yS, zFloor - cov],
            ], R16),
          });
          haunchBars.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xRightInner - hn - hnLeg, yS, zFloor - cov],
              [xRightInner - hn, yS, zFloor - cov],
              [xRightInner + cov, yS, zFloor + hn],
              [xRightInner + cov, yS, zFloor + hn + hnLeg],
            ], R16),
          });
        }
      }

      // 6. Longitudinal Barrel Distribution Bars (IS:2502 Shape A straight bars) on BOTH faces of Top Slab, Bottom Raft & All Vertical Walls!
      const yDist0 = -W / 2 + cov, yDist1 = +W / 2 - cov;
      const nDistX = includeFullPolylines ? 14 : 2;
      for (let k = 0; k <= nDistX; k++) {
        const xdTop = xB0 + cov + 0.04 + ((geo.total_length_m - 2 * cov - 0.08) * k) / Math.max(1, nDistX);
        const xdBot = (xB0 - bc.proj_m + cov + 0.04) + ((geo.total_length_m + 2 * bc.proj_m - 2 * cov - 0.08) * k) / Math.max(1, nDistX);
        [zTopSlab - cov - 0.018, zTopSlab - bc.ts_m + cov + 0.018].forEach(zd => {
          distBars.push({ applySkew: true, pts: [[xdTop, yDist0, zd], [xdTop, yDist1, zd]] });
        });
        [zBotSlab + cov + 0.018, zBotSlab + bc.tb_m - cov - 0.018].forEach(zd => {
          distBars.push({ applySkew: true, pts: [[xdBot, yDist0, zd], [xdBot, yDist1, zd]] });
        });
      }
      const nDistWallZ = includeFullPolylines ? Math.max(4, Math.min(10, Math.round(bc.Hc_m / 0.35))) : 2;
      for (let w = 0; w <= bc.n_cells; w++) {
        const xw = xB0 + bc.tw_m / 2 + cellSpan * w;
        [-bc.tw_m / 2 + cov + 0.016, +bc.tw_m / 2 - cov - 0.016].forEach(dxW => {
          for (let kz = 0; kz <= nDistWallZ; kz++) {
            const zw = (zBotSlab + bc.tb_m + 0.12) + ((bc.Hc_m - 0.24) * kz) / Math.max(1, nDistWallZ);
            distBars.push({ applySkew: true, pts: [[xw + dxW, yDist0, zw], [xw + dxW, yDist1, zw]] });
          }
        });
      }

      // 7. Box Culvert Headwall / Crash Barrier Edge Parapet Cages (Both Road Edges!)
      const boxCbLoops = [], boxCbLong = [];
      const frlBoxCb = geo.spans[0].frl_start_m;
      const cbWB = geo.deck.crash_barrier_w_m || 0.50;
      const cbHB = geo.deck.crash_barrier_h_m || 0.95;
      const zCbBotB = Math.max(zTopSlab - bc.ts_m + cov + 0.04, zTopSlab - 0.14);
      const zCbTopB = frlBoxCb + cbHB - 0.05;
      const nCbBox = includeFullPolylines ? Math.max(8, Math.min(24, Math.round((geo.total_length_m * 1000) / 450))) : 2;
      [-1, +1].forEach(side => {
        const yOut = side * (W / 2 - 0.05), yIn = side * (W / 2 - cbWB + 0.05);
        for (let k = 0; k < nCbBox; k++) {
          const xb = xB0 + 0.10 + ((geo.total_length_m - 0.20) * k) / Math.max(1, nCbBox - 1);
          boxCbLoops.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xb, yIn, zCbBotB], [xb, yIn, zCbTopB], [xb, yOut, zCbTopB], [xb, yOut, zCbBotB],
            ], R16),
          });
        }
        [0.25, 0.62, 0.96].forEach(fz => {
          const zl = zTopSlab + fz * Math.max(0.25, zCbTopB - zTopSlab);
          boxCbLong.push({ applySkew: true, pts: [[xB0 + 0.08, yOut, zl], [xB1 - 0.08, yOut, zl]] });
          boxCbLong.push({ applySkew: true, pts: [[xB0 + 0.08, yIn, zl], [xB1 - 0.08, yIn, zl]] });
        });
      });

      const nRealSlices = Math.round((W * 1000) / spBoxMm) * 2;
      if (!syncedBySpray.has("box_culvert")) {
        registerBarGroup({ component: "box_culvert", description: "Top Slab Outer U-Bars & Inner Sagging Bars (SP:34 / IRC:112)", is2502_shape: boxCurt > 0 ? "Shape-C + Shape-A (Curtailed)" : "Shape-C (U-Bar 90°)", role: "main", dia_mm: diaMain, spacing_mm: spBoxMm, total_bars: nRealSlices, cover_mm: 50, hook_angle_deg: 90, segment_dims_mm: { A: Math.round(wallLap * 1000), B: Math.round((geo.total_length_m - 0.1) * 1000), C: Math.round(wallLap * 1000) } }, topBars);
        registerBarGroup({ component: "box_culvert", description: "Bottom Raft & Toe-Projection U-Bars + Cell Top Bars", is2502_shape: boxCurt > 0 ? "Shape-C + Shape-A (Curtailed)" : "Shape-C (U-Bar 90°)", role: "sub", dia_mm: diaMain, spacing_mm: spBoxMm, total_bars: nRealSlices, cover_mm: 50, hook_angle_deg: 90, segment_dims_mm: { A: Math.round(raftHookIn * 1000), B: Math.round((geo.total_length_m + 2 * bc.proj_m - 0.1) * 1000), C: Math.round(raftHookIn * 1000) } }, botBars);
        registerBarGroup({ component: "box_culvert", description: "End & Interior Wall Vertical Face Bars (Inward 90° Slab Anchorage)", is2502_shape: "Shape-C (Inward Double 90° L-Leg)", role: "sub", dia_mm: diaWall, spacing_mm: spBoxMm, total_bars: Math.round((W * 1000) / spBoxMm) * 2 * (bc.n_cells + 1), cover_mm: 50, hook_angle_deg: 90, segment_dims_mm: { A: Math.round(legWallAnc * 1000), B: Math.round((bc.Hc_m + bc.ts_m + bc.tb_m - 0.14) * 1000), C: Math.round(legWallAnc * 1000) } }, wallBars);
        registerBarGroup({ component: "box_culvert", description: "45° Diagonal Cell Corner Haunch Bars (SP:34 Fig. 12.6)", is2502_shape: "Shape-H (45° Haunch Bar)", role: "dist", dia_mm: diaHn, spacing_mm: spBoxMm, total_bars: Math.round((W * 1000) / spBoxMm) * 4 * bc.n_cells, cover_mm: 50, hook_angle_deg: 45, segment_dims_mm: { A: Math.round(hnLeg * 1000), B: Math.round(bc.haunch_m * 1414), C: Math.round(hnLeg * 1000) } }, haunchBars);
        registerBarGroup({ component: "box_culvert", description: "Straight Barrel Distribution Bars on Slabs & Walls (IS:2502 Shape A)", is2502_shape: "Shape-A (Straight Bar)", role: "dist", dia_mm: diaDist, spacing_mm: 200, total_bars: Math.round((geo.total_length_m * 1000) / 200) * 4 + (bc.n_cells + 1) * 2 * nDistWallZ, cover_mm: 50, hook_angle_deg: 0, segment_dims_mm: { A: Math.round((W - 2 * cov) * 1000) } }, distBars);
      }
      registerBarGroup({ component: "crash_barrier", description: "Headwall / M40 Crash Barrier Profiled U-Loops & Longitudinal Bars (IRC:5)", is2502_shape: "Shape-C (Barrier U-Loop)", role: "dist", dia_mm: 12, spacing_mm: 150, total_bars: Math.round((geo.total_length_m * 1000) / 150) * 2 + 12, cover_mm: 40, hook_angle_deg: 90, segment_dims_mm: { H: Math.round((zCbTopB - zCbBotB) * 1000) } }, boxCbLoops.concat(boxCbLong));
    } else {
      // ---------------------------------------------------------------------
      // CASE B: SUPERSTRUCTURE REBAR ACROSS ALL OTHER 11 BRIDGE TYPES
      // ---------------------------------------------------------------------
      const deckTopBars = [], deckBotBars = [], deckLongDist = [], crashBarrierBars = [];
      const girderMainBars = [], girderCrankBars = [], girderStirrups = [], girderSkinBars = [], ptTendons = [];
      const xgMainBars = [], xgStirrups = [];

      const nxDeck = nxSched && nxSched.deck_slab;
      const rbDeck = rbMap.deck_slab && rbMap.deck_slab.chosen;
      const rbGirder = rbMap.rcc_girder && rbMap.rcc_girder.chosen;
      const diaDeckMain = rbDeck ? Number(rbDeck.diaMm || 16) : (nxDeck ? Number(nxDeck.trans_dia_mm || 16) : (geo.bridge_type === "slab" ? 25 : 16));
      const spDeckMm = rbDeck && rbDeck.spacingMm ? Number(rbDeck.spacingMm) : (nxDeck ? Number(nxDeck.trans_spacing_mm || 150) : (geo.bridge_type === "slab" ? 140 : 150));
      const deckPattern = rbDeck ? rbDeck.pattern : "uniform_straight";
      const deckCutRatio = rbDeck ? clamp(Number(rbDeck.cutRatio || 0.22), 0.12, 0.36) : 0.22;
      const diaDeckDist = 12;

      geo.spans.forEach((spn, spIdx) => {
        const xS = spn.x_girder_start_m, xE = spn.x_girder_end_m, Lg = spn.L_girder_m;
        const stp = spn.type;
        const D = spn.D_total_m;
        const dSlab = stp === "slab" ? D : ds;
        const frlAt = xCh => {
          const u = (xCh - spn.ch_start_m) / Math.max(1e-6, spn.L_c2c_m);
          return spn.frl_start_m + u * (spn.frl_end_m - spn.frl_start_m);
        };

        // Exact concrete deck surfaces (identical to slabGeom in the scene builder) so EVERY top/bottom bar keeps true cover:
        const shpRb = Object.assign(
          { deck_overhang_profile: "tapered_camber", deck_camber_type: "two_way", deck_camber_pct: 2.5 },
          geo.component_shapes || {},
          (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {}
        );
        const halfWd = W / 2;
        const WcD = geo.deck.carriageway_width_m;
        const outerGY = tb.num_girders > 1 ? Math.abs(tb.girder_y_m[tb.num_girders - 1]) : halfWd * 0.58;
        const gYMinRb = (tb.girder_y_m && tb.girder_y_m.length) ? Math.min(...tb.girder_y_m) : -outerGY;
        const gYMaxRb = (tb.girder_y_m && tb.girder_y_m.length) ? Math.max(...tb.girder_y_m) : +outerGY;
        const camberTypeRb = shpRb.deck_camber_type || "two_way";
        const useCamberRb = shpRb.deck_overhang_profile !== "flat_uniform";
        const cambSlopeRb = useCamberRb ? clamp(Number(shpRb.deck_camber_pct || 2.5), 1.5, 4.0) / 100.0 : 0.0;
        const edgeThkD = (stp === "slab" || !useCamberRb) ? D : Math.max(0.18, dSlab * 0.82);
        const deckCrossfallRb = y => {
          if (camberTypeRb === "one_way_left") return cambSlopeRb * (y - gYMinRb);
          if (camberTypeRb === "one_way_right") return cambSlopeRb * (gYMaxRb - y);
          return -cambSlopeRb * (WcD / 2) * Math.min(1, Math.abs(y) / Math.max(0.5, halfWd));
        };
        const girderLiftRb = yg => {
          if (camberTypeRb === "one_way_left") return Math.max(0, cambSlopeRb * (yg - gYMinRb));
          if (camberTypeRb === "one_way_right") return Math.max(0, cambSlopeRb * (gYMaxRb - yg));
          return 0.0;
        };
        const deckTopAt = (xCh, y) => frlAt(xCh) - wcThk + deckCrossfallRb(y);
        const deckSoffitAt = (xCh, y) => {
          if (stp === "slab") return frlAt(xCh) - D + (camberTypeRb === "two_way" ? 0 : deckCrossfallRb(y));
          if (camberTypeRb !== "two_way") {
            const zTopY = deckTopAt(xCh, y);
            const ay = Math.abs(y);
            const tLoc = ay <= outerGY ? dSlab : (dSlab + (edgeThkD - dSlab) * Math.min(1, (ay - outerGY) / Math.max(1e-6, halfWd - outerGY)));
            return zTopY - tLoc;
          }
          const zCrownBot = frlAt(xCh) - wcThk - dSlab;
          const ay = Math.abs(y);
          if (ay <= outerGY) return zCrownBot;
          const zEdgeBot = frlAt(xCh) - wcThk - cambSlopeRb * (WcD / 2) - edgeThkD;
          return zCrownBot + (zEdgeBot - zCrownBot) * Math.min(1, (ay - outerGY) / Math.max(1e-6, halfWd - outerGY));
        };
        const covClr = 0.040; // IRC:112 Table 14.2 clear cover (moderate exposure)
        const covTopT = covClr + diaDeckMain / 2000;                       // top transverse bar centreline
        const covTopL = covClr + diaDeckMain / 1000 + diaDeckDist / 2000;   // top longitudinal bar just under it

        // 1. RCC Deck Slab Transverse Bars (Synced 1:1 with DL_REBAR Template: Uniform / 45° Cranked / Alternate Curtailed!)
        const nDeckVis = (stp === "susp") ? 0 : (includeFullPolylines ? Math.max(14, Math.min(40, Math.round((Lg * 1000) / Math.max(580, spDeckMm * 5.2)))) : (spIdx === 0 ? 2 : 0));
        const rDeck = is2502MandrelRadiusM(diaDeckMain);
        const legDeck = Math.max(0.08, edgeThkD - 2 * covClr - 0.02);
        const yEd = halfWd - 0.055;
        // Exact transverse deck-supporting web/girder/stringer Y-lines strictly inside [-yEd + 0.18, +yEd - 0.18]
        let rawDeckSupYs = (tb.girder_y_m && tb.girder_y_m.length >= 2) ? tb.girder_y_m.slice() : [-halfWd * 0.55, +halfWd * 0.55];
        if (stp === "truss") {
          rawDeckSupYs = [-WcD * 0.32, 0, +WcD * 0.32];
        } else if ((stp === "box" || stp === "extra") && geo.psc_box_spec) {
          const nW = Math.max(1, geo.psc_box_spec.cells || 1);
          const wt = Math.min(geo.psc_box_spec.w_top_box_m - geo.psc_box_spec.web_thk_m, 2 * (yEd - 0.22));
          rawDeckSupYs = Array.from({ length: nW + 1 }, (_, wi) => -wt / 2 + (wt * wi) / nW);
        }
        const deckSupYs = rawDeckSupYs
          .map(yv => clamp(yv, -yEd + 0.20, +yEd - 0.20))
          .sort((a, b) => a - b)
          .filter((yv, idx, arr) => idx === 0 || yv - arr[idx - 1] >= 0.75);

        for (let k = 0; k < nDeckVis; k++) {
          const xd = xS + 0.18 + ((Lg - 0.36) * k) / Math.max(1, nDeckVis - 1);
          const zT = y => deckTopAt(xd, y) - covTopT;
          const zB = y => deckSoffitAt(xd, y) + covClr + diaDeckMain / 2000;
          const legLoc = Math.max(0.06, Math.min(0.45, legDeck, zT(yEd) - zB(yEd) - 0.03));
          const yOg = Math.min(outerGY, yEd - 0.05);

          if (stp !== "slab" && deckPattern === "cranked_45" && k % 2 === 1 && deckSupYs.length >= 2) {
            // PWD Alternate 45° Cranked Transverse Bar (IS:2502 Shape D): strictly monotonic in Y across all bridge types!
            const crPts = [[xd, -yEd, zT(-yEd) - legLoc], [xd, -yEd, zT(-yEd)]];
            for (let gi = 0; gi < deckSupYs.length; gi++) {
              const yg0 = deckSupYs[gi];
              if (yg0 > crPts[crPts.length - 1][1] + 0.08) crPts.push([xd, yg0, zT(yg0)]);
              if (gi < deckSupYs.length - 1) {
                const yg1 = deckSupYs[gi + 1];
                const bayW = yg1 - yg0;
                const hDrop = Math.max(0.09, zT(0.5 * (yg0 + yg1)) - zB(0.5 * (yg0 + yg1)));
                const effCut = Math.min(deckCutRatio, 0.30);
                const dCr = Math.min(hDrop, bayW * 0.18);
                const y1 = yg0 + bayW * effCut;
                const y2 = Math.min(yg0 + bayW * 0.44, y1 + dCr);
                const y4 = yg1 - bayW * effCut;
                const y3 = Math.max(yg1 - bayW * 0.44, y4 - dCr);
                if (y3 > y2 + 0.08) {
                  crPts.push([xd, y1, zT(y1)], [xd, y2, zB(y2)], [xd, y3, zB(y3)], [xd, y4, zT(y4)]);
                }
              }
            }
            if (+yEd > crPts[crPts.length - 1][1] + 0.08) crPts.push([xd, +yEd, zT(+yEd)]);
            else crPts[crPts.length - 1] = [xd, +yEd, zT(+yEd)];
            crPts.push([xd, +yEd, zT(+yEd) - legLoc]);
            deckTopBars.push({ applySkew: true, pts: filletPolyline3D(crPts, rDeck) });
          } else if (stp !== "slab" && deckPattern === "alternate_curtailed" && k % 2 === 1 && deckSupYs.length >= 2) {
            // Alternate Curtailed Bottom Mid-Bay Bar (IS:2502 Shape A straight internal cut-off — zero mid-slab 90° vertical hooks!)
            // + Concentrated Over-Girder Top Hogging Strips (90° turndown ONLY if reaching outer free deck edge ±yEd!)
            const yCurt = Math.max(0.4, yOg * (1 - deckCutRatio * 0.45));
            deckBotBars.push({
              applySkew: true,
              pts: [
                [xd, -yCurt, zB(-yCurt)],
                [xd, 0, zB(0)],
                [xd, +yCurt, zB(+yCurt)],
              ],
            });
            const supSpan = deckSupYs.length > 1 ? (deckSupYs[1] - deckSupYs[0]) : 2.2;
            deckSupYs.forEach(ygH => {
              const hHalf = Math.min(0.85, supSpan * (deckCutRatio + 0.14));
              const yL = Math.max(-yEd, ygH - hHalf), yR = Math.min(+yEd, ygH + hHalf);
              const hogPts = [];
              if (yL <= -yEd + 0.015) hogPts.push([xd, yL, zT(yL) - legLoc]);
              hogPts.push([xd, yL, zT(yL)], [xd, ygH, zT(ygH)], [xd, yR, zT(yR)]);
              if (yR >= +yEd - 0.015) hogPts.push([xd, yR, zT(yR) - legLoc]);
              deckTopBars.push({
                applySkew: true,
                pts: hogPts.length > 3 ? filletPolyline3D(hogPts, rDeck) : hogPts,
              });
            });
          } else {
            // Standard Full-Width Top & Bottom U-Bars (follows 2.5% cross-fall cleanly)
            deckTopBars.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xd, -yEd, zT(-yEd) - legLoc],
                [xd, -yEd, zT(-yEd)],
                [xd, 0, zT(0)],
                [xd, +yEd, zT(+yEd)],
                [xd, +yEd, zT(+yEd) - legLoc],
              ], rDeck),
            });
            deckBotBars.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xd, -yEd, zB(-yEd) + legLoc],
                [xd, -yEd, zB(-yEd)],
                [xd, -yOg, zB(-yOg)],
                [xd, +yOg, zB(+yOg)],
                [xd, +yEd, zB(+yEd)],
                [xd, +yEd, zB(+yEd) + legLoc],
              ], rDeck),
            });
          }
        }

        // Longitudinal deck bars: BOTTOM layer (distribution, or solid-slab main bars synced with rcc_girder template) AND TOP layer!
        const slabPat = stp === "slab" && rbGirder ? rbGirder.pattern : (stp === "slab" ? "cranked_45" : "uniform_straight");
        const slabCut = stp === "slab" && rbGirder ? clamp(Number(rbGirder.cutRatio || 0.16), 0.10, 0.32) : 0.15;
        const nLongDeck = (stp === "susp") ? 0 : (includeFullPolylines ? (stp === "slab" ? 16 : 9) : (spIdx === 0 ? 2 : 0));
        for (let j = 0; j < nLongDeck; j++) {
          const yd = -W / 2 + 0.18 + ((W - 0.36) * j) / Math.max(1, nLongDeck - 1);
          const botOff = stp === "slab" ? (covClr + 0.0125) : (covClr + diaDeckMain / 1000 + diaDeckDist / 2000);
          const zBotL = x => deckSoffitAt(x, yd) + botOff;
          const zTopL = x => deckTopAt(x, yd) - covTopL;
          const zS0 = zBotL(xS), zE0 = zBotL(xE);
          const hkS = Math.min(0.32, edgeThkD - 0.10);
          if (stp === "slab" && slabPat === "cranked_45" && j % 2 === 1) {
            const xCr = Math.min(2.6, Lg * slabCut, 0.23 * Lg);
            const dRise = Math.max(0.18, zTopL(xS) - zS0);
            const hRun = Math.min(dRise, Math.max(0.20, 0.41 * Lg - xCr));
            girderCrankBars.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xS + 0.06, yd, zTopL(xS) - hkS * 0.7],
                [xS + 0.06, yd, zTopL(xS)],
                [xS + xCr, yd, zTopL(xS + xCr)],
                [xS + xCr + hRun, yd, zBotL(xS + xCr + hRun)],
                [xE - xCr - hRun, yd, zBotL(xE - xCr - hRun)],
                [xE - xCr, yd, zTopL(xE - xCr)],
                [xE - 0.06, yd, zTopL(xE)],
                [xE - 0.06, yd, zTopL(xE) - hkS * 0.7],
              ], rDeck),
            });
          } else if (stp === "slab" && slabPat === "alternate_curtailed" && j % 2 === 1) {
            // Straight internal Ld termination per IRC:112 Cl. 15.2.1 (IS:2502 Shape A — zero mid-span 90° vertical hook!)
            const xC1 = xS + Lg * slabCut, xC2 = xE - Lg * slabCut;
            girderMainBars.push({
              applySkew: true,
              pts: [
                [xC1, yd, zBotL(xC1)],
                [xC2, yd, zBotL(xC2)],
              ],
            });
          } else {
            const targetArr = stp === "slab" ? girderMainBars : deckLongDist;
            const hkS0 = Math.max(0.04, Math.min(hkS, zTopL(xS) - 0.03 - zS0));
            const hkE0 = Math.max(0.04, Math.min(hkS, zTopL(xE) - 0.03 - zE0));
            targetArr.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xS + 0.06, yd, zS0 + hkS0],
                [xS + 0.06, yd, zS0],
                [xE - 0.06, yd, zE0],
                [xE - 0.06, yd, zE0 + hkE0],
              ], is2502MandrelRadiusM(stp === "slab" ? (rbGirder ? rbGirder.diaMm : 25) : diaDeckDist)),
            });
          }
          // Top longitudinal layer (just under the top transverse bars) with 90° downturned end hooks
          const hkT = Math.min(0.22, edgeThkD - 0.12);
          deckLongDist.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xS + 0.07, yd, zTopL(xS) - hkT],
              [xS + 0.07, yd, zTopL(xS)],
              [xE - 0.07, yd, zTopL(xE)],
              [xE - 0.07, yd, zTopL(xE) - hkT],
            ], is2502MandrelRadiusM(diaDeckDist)),
          });
        }

        // 1B. M40 New Jersey Crash Barrier Profiled Loops + 5 Longitudinal Bars on BOTH Edges (IRC:5 / MoRTH Type-A)
        if (stp !== "susp") {
          const cbWLoc = geo.deck.crash_barrier_w_m || 0.50;
          const cbHLoc = geo.deck.crash_barrier_h_m || 0.95;
          const nCbVis = includeFullPolylines ? Math.max(12, Math.min(34, Math.round(Lg / 0.95))) : (spIdx === 0 ? 2 : 0);
          const rCb = is2502MandrelRadiusM(12);
          [-1, +1].forEach(side => {
            const s = -side; // points INWARD from outer edge toward carriageway
            const yOuter = side * halfWd;
            const yInner = side * (halfWd - cbWLoc);
            const yOutB = yOuter + s * 0.048;
            const yTopIn = yOuter + s * 0.132;
            const yKneeIn = yOuter + s * 0.210;
            const yToeIn = yInner - s * 0.055;
            for (let k = 0; k < nCbVis; k++) {
              const xcb = xS + 0.16 + ((Lg - 0.32) * k) / Math.max(1, nCbVis - 1);
              const zBaseCb = frlAt(xcb) - wcThk - 0.025 * (WcD / 2);
              const zTopCb = zBaseCb + cbHLoc - 0.048;
              const zAncCb = Math.max(deckSoffitAt(xcb, yOutB) + 0.050, zBaseCb - 0.12);
              crashBarrierBars.push({
                applySkew: true,
                pts: filletPolyline3D([
                  [xcb, yToeIn + s * 0.14, zAncCb],
                  [xcb, yToeIn, zAncCb],
                  [xcb, yToeIn, zBaseCb + 0.050],
                  [xcb, yKneeIn, zBaseCb + 0.31],
                  [xcb, yTopIn, zTopCb],
                  [xcb, yOutB, zTopCb],
                  [xcb, yOutB, zAncCb],
                  [xcb, yOutB + s * 0.14, zAncCb],
                ], rCb),
              });
            }
            const longOffsets = [
              [yOutB + s * 0.014, cbHLoc - 0.064],
              [yTopIn - s * 0.014, cbHLoc - 0.064],
              [yOutB + s * 0.014, 0.52],
              [yKneeIn - s * 0.014, 0.31],
              [yOutB + s * 0.014, 0.12],
            ];
            const zBaseS = frlAt(xS) - wcThk - 0.025 * (WcD / 2);
            const zBaseE = frlAt(xE) - wcThk - 0.025 * (WcD / 2);
            longOffsets.forEach(([yl, dz]) => {
              crashBarrierBars.push({
                applySkew: true,
                pts: [[xS + 0.08, yl, zBaseS + dz], [xE - 0.08, yl, zBaseE + dz]],
              });
            });
          });
        }

        // 2. Girder / Box Web Longitudinal Main Bars, BMD-Curtailed / 45° Cranked Bars & Zoned 135° Stirrups
        if (stp === "tbeam" || stp === "psci") {
          const nxG = nxSched && nxSched.main_girder;
          const gStudio = stp === "tbeam" ? getTplStudioSpec("rcc_girder") : null;
          const gMainLayers = gStudio ? gStudio.layers.filter(l => l.role === "main") : [];
          const gCurtLayers = gStudio ? gStudio.layers.filter(l => l.role === "curtailed") : [];
          const gTieLayer = gStudio ? gStudio.layers.find(l => l.role === "tie") : null;
          const gPat = stp === "tbeam" && rbGirder ? rbGirder.pattern : (stp === "tbeam" ? "cranked_45" : "uniform_straight");
          const gShare = stp === "tbeam" && rbGirder ? Number(rbGirder.curtailShare || 0) : (stp === "tbeam" ? 0.4 : 0);
          const gCut = stp === "tbeam" && rbGirder ? clamp(Number(rbGirder.cutRatio || 0.16), 0.10, 0.34) : 0.14;
          const diaG = (gMainLayers[0] && Number(gMainLayers[0].dia))
            || ((stp === "tbeam" && rbGirder && rbGirder.diaMm)
              ? Number(rbGirder.diaMm)
              : (nxG ? Number(nxG.main_dia_mm || tb.main_rebar_dia_mm) : (stp === "psci" ? 20 : tb.main_rebar_dia_mm)));
          const rG = is2502MandrelRadiusM(diaG);
          const hkG = Math.min(Math.max(0.38, is2502Hook90TailM(diaG)), D - 0.18);
          const studioThrSum = gMainLayers.reduce((s, l) => s + (l.mode === "count" ? Number(l.qty || 4) : 4), 0);
          const studioCurtSum = gCurtLayers.reduce((s, l) => s + (l.mode === "count" ? Number(l.qty || 3) : 3), 0);
          const nTot = stp === "psci"
            ? 6
            : ((studioThrSum + studioCurtSum) > 0
              ? clamp(studioThrSum + studioCurtSum, 4, 24)
              : Math.min(18, Math.max(6, (rbGirder && rbGirder.count) || (nxG ? Number(nxG.main_count || tb.main_rebar_count) : tb.main_rebar_count))));
          const nThr = (stp === "psci" || gPat === "uniform_straight")
            ? nTot
            : (studioThrSum > 0 ? clamp(studioThrSum, 2, 16) : Math.max(4, Math.ceil(nTot * (1 - gShare))));
          const nCurt = studioCurtSum > 0 ? clamp(studioCurtSum, 0, 12) : Math.max(0, nTot - nThr);
          const bBulb = stp === "psci" ? 0.70 : tb.bulb_w_m;
          const wWeb = stp === "psci" ? 0.24 : tb.web_bw_m;
          const Leb = stp === "psci" ? Math.min(1.50, Math.max(0.95, Lg * 0.068)) : Math.min(1.20, Math.max(0.75, Lg * 0.072));
          const gList = includeFullPolylines ? tb.girder_y_m : [tb.girder_y_m[0]];

          gList.forEach(yg => {
            const gLift = girderLiftRb(yg);
            for (let b = 0; b < nThr; b++) {
              const dy = nThr > 1 ? (-bBulb * 0.36 + (bBulb * 0.72 * b) / (nThr - 1)) : 0;
              const zBs = frlAt(xS) - D + gLift + 0.070;
              const zBe = frlAt(xE) - D + gLift + 0.070;
              girderMainBars.push({
                applySkew: true,
                pts: filletPolyline3D([
                  [xS + 0.06, yg + dy, zBs + hkG],
                  [xS + 0.06, yg + dy, zBs],
                  [xE - 0.06, yg + dy, zBe],
                  [xE - 0.06, yg + dy, zBe + hkG],
                ], rG),
              });
            }
            // Top hanger bars (2-Ø16 with 90° downward end hooks)
            [-wWeb * 0.32, +wWeb * 0.32].forEach(dyH => {
              const zHang = x => stp === "psci"
                ? (frlAt(x) - wcThk - ds + gLift - covClr - 0.008)
                : (deckTopAt(x, yg + dyH) - covClr - diaDeckMain / 1000 - 0.008);
              const zTs = zHang(xS + 0.07);
              const zTe = zHang(xE - 0.07);
              girderSkinBars.push({
                applySkew: true,
                pts: filletPolyline3D([
                  [xS + 0.07, yg + dyH, zTs - 0.32],
                  [xS + 0.07, yg + dyH, zTs],
                  [xE - 0.07, yg + dyH, zTe],
                  [xE - 0.07, yg + dyH, zTe - 0.32],
                ], is2502MandrelRadiusM(16)),
              });
            });
            // Side-face skin reinforcement (IRC:112 Cl. 16.5.3)
            const hWebClear = D - ds - 0.30;
            if (hWebClear > 0.75) {
              [0.38, 0.68].forEach(frac => {
                [-wWeb / 2 + 0.048, +wWeb / 2 - 0.048].forEach(dySk => {
                  girderSkinBars.push({
                    applySkew: true,
                    pts: [
                      [xS + 0.10, yg + dySk, frlAt(xS) - D + gLift + 0.22 + frac * hWebClear],
                      [xE - 0.10, yg + dySk, frlAt(xE) - D + gLift + 0.22 + frac * hWebClear],
                    ],
                  });
                });
              });
            }
            // Upper-Layer BMD Curtailed Bars (GR-T2: IS:2502 Shape A straight Ld termination!) OR 45° Cranked Bars (GR-T3: Shape D!)
            if (nCurt > 0) {
              if (gPat === "alternate_curtailed") {
                const xC1 = xS + Lg * gCut;
                const xC2 = xE - Lg * gCut;
                for (let b = 0; b < nCurt; b++) {
                  const dy = nCurt > 1 ? (-bBulb * 0.28 + (bBulb * 0.56 * b) / (nCurt - 1)) : 0;
                  const zL2s = frlAt(xC1) - D + gLift + 0.130;
                  const zL2e = frlAt(xC2) - D + gLift + 0.130;
                  girderMainBars.push({
                    applySkew: true,
                    pts: [
                      [xC1, yg + dy, zL2s],
                      [xC2, yg + dy, zL2e],
                    ],
                  });
                }
              } else {
                const xCr = Math.min(3.2, Lg * gCut, 0.23 * Lg);
                const riseH = Math.max(0.42, D - ds - 0.24);
                const runCr = Math.min(riseH, Math.max(0.35, 0.41 * Lg - xCr));
                for (let b = 0; b < nCurt; b++) {
                  const dy = nCurt > 1 ? (-bBulb * 0.26 + (bBulb * 0.52 * b) / (nCurt - 1)) : 0;
                  const zCrTop = x => deckTopAt(x, yg + dy) - covClr - diaDeckMain / 1000 - 0.016 - diaG / 2000;
                  girderCrankBars.push({
                    applySkew: true,
                    pts: filletPolyline3D([
                      [xS + 0.09, yg + dy, zCrTop(xS) - 0.35],
                      [xS + 0.09, yg + dy, zCrTop(xS)],
                      [xS + xCr, yg + dy, zCrTop(xS + xCr)],
                      [xS + xCr + runCr, yg + dy, frlAt(xS + xCr + runCr) - D + gLift + 0.145],
                      [xE - xCr - runCr, yg + dy, frlAt(xE - xCr - runCr) - D + gLift + 0.145],
                      [xE - xCr, yg + dy, zCrTop(xE - xCr)],
                      [xE - 0.09, yg + dy, zCrTop(xE)],
                      [xE - 0.09, yg + dy, zCrTop(xE) - 0.35],
                    ], rG),
                  });
                }
              }
            }
            // Closed 135° Seismic Web Stirrups + 4-Legged End-Block Stirrups & Splayed Bulb Confinement Stirrups!
            const spStMm = (gTieLayer && gTieLayer.mode === "spacing" && Number(gTieLayer.qty) >= 75)
              ? Number(gTieLayer.qty)
              : ((rbGirder && rbGirder.stirrupSupMm) || (nxG && nxG.support_stirrup_spacing_mm ? Number(nxG.support_stirrup_spacing_mm) : 150));
            const zonedSt = !rbGirder || rbGirder.stirrupZone === "zoned_3";
            const nLoops = includeFullPolylines ? Math.max(16, Math.min(46, Math.round((Lg * 1000) / Math.max(135, spStMm * 2.4)))) : 2;
            const hBulbSide = Math.max(0.08, (stp === "psci" ? 0.24 : tb.bulb_h_m) - 0.055);
            const hBulbSplay = stp === "psci" ? 0.13 : Math.max(0.08, tb.bulb_splay_h_m * 0.90);
            for (let slp = 0; slp <= nLoops; slp++) {
              const u = slp / Math.max(1, nLoops);
              const uDens = zonedSt
                ? (u < 0.5 ? 0.5 * Math.pow(u * 2, 1.42) : 1 - 0.5 * Math.pow((1 - u) * 2, 1.42))
                : u;
              const xs = xS + 0.14 + uDens * (Lg - 0.28);
              const zTopSt = deckTopAt(xs, yg) - covClr - diaDeckMain / 1000 - 0.006;
              const zBotSt = frlAt(xs) - D + gLift + 0.050;
              const hwSt = Math.max(0.06, wWeb / 2 - 0.042);
              const hwBulb = Math.max(hwSt + 0.04, bBulb / 2 - 0.045);
              girderStirrups.push({
                applySkew: true,
                pts: makeIS2502StirrupYZ(xs, yg - hwSt, yg + hwSt, zBotSt, zTopSt, 12),
              });
              const inEndBlock = (xs <= xS + Leb - 0.04) || (xs >= xE - Leb + 0.04);
              if (inEndBlock) {
                // Full-height outer closed 135° end-block stirrup -> genuine 4-legged support shear cage (SH03 Section 1-1)!
                const zTopEb = frlAt(xs) - wcThk - ds + gLift - 0.048;
                girderStirrups.push({
                  applySkew: true,
                  pts: makeIS2502StirrupYZ(xs, yg - hwBulb, yg + hwBulb, zBotSt, zTopEb, 12),
                });
              } else {
                // Splayed 6-vertex bottom bulb confinement stirrup following exact 45° bulb-to-web chamfer (SH03 Section 2-2)!
                const zNeck = Math.min(zTopSt - 0.12, zBotSt + hBulbSide + hBulbSplay);
                const zShoulder = Math.min(zNeck - 0.04, zBotSt + hBulbSide);
                girderStirrups.push({
                  applySkew: true,
                  pts: makeClosedPolygonStirrup135([
                    [yg + hwSt, zNeck],
                    [yg - hwSt, zNeck],
                    [yg - hwBulb, zShoulder],
                    [yg - hwBulb, zBotSt],
                    [yg + hwBulb, zBotSt],
                    [yg + hwBulb, zShoulder],
                  ], 10, (y, z, wOff) => [xs + wOff, y, z]),
                });
              }
            }

            // Parabolic Post-Tensioned Tendon Profiles (3 cables per PSC I-Girder!)
            if (stp === "psci") {
              [0, 1, 2].forEach(cIdx => {
                const zAncEnd = frlAt(xS) - D * (0.32 + cIdx * 0.18);
                const zSagMid = frlAt((xS + xE) / 2) - D + 0.13 + cIdx * 0.095;
                const ptsT = [];
                const nSegT = 20;
                for (let k = 0; k <= nSegT; k++) {
                  const u = k / nSegT;
                  const xt = xS + 0.04 + u * (Lg - 0.08);
                  const baseFrl = frlAt(xt) - frlAt(xS);
                  const zChord = zAncEnd + baseFrl;
                  const sagDrop = (zAncEnd - (zSagMid - (frlAt((xS + xE) / 2) - frlAt(xS)))) * 4 * u * (1 - u);
                  ptsT.push([xt, yg + (cIdx - 1) * 0.035, zChord - sagDrop]);
                }
                ptTendons.push({ applySkew: true, pts: ptsT });
              });
            }
          });

          // End & Intermediate Cross-Girder / Diaphragm Rebar (Top/Bottom 90° L-Hooked Bars + Closed 135° Seismic Stirrups!)
          if ((includeFullPolylines || spIdx === 0) && tb.girder_y_m.length >= 2) {
            const isHeavySkewXg = stp === "tbeam" && Math.abs(geo.skew_deg || 0) > 20.0;
            const xgSpecs = [
              { x: spn.x_brg_start_m, isEnd: true },
              { x: spn.x_brg_end_m, isEnd: true },
            ];
            if (includeFullPolylines) {
              for (let d = 1; d <= spn.n_int_diaph; d++) {
                xgSpecs.push({ x: spn.x_brg_start_m + (spn.L_eff_brg_m * d) / (spn.n_int_diaph + 1), isEnd: false });
              }
            }
            xgSpecs.forEach(({ x: xd, isEnd }) => {
              const bwXg = isEnd ? (stp === "psci" ? 0.32 : tb.end_xg_bw_m) : (stp === "psci" ? 0.25 : tb.int_xg_bw_m);
              const botStep = isEnd ? (stp === "psci" ? 0.18 : 0.14) : (stp === "psci" ? 0.30 : 0.28);
              const zTopX = frlAt(xd) - wcThk - ds - 0.048;
              const zBotX = frlAt(xd) - D + botStep + 0.048;
              if (zTopX <= zBotX + 0.14) return;
              const hkXg = Math.min(0.28, (zTopX - zBotX) * 0.65);

              if (!isEnd && isHeavySkewXg) {
                // Staggered orthogonal per-bay intermediate cross-girders on >20° skew (`applySkew: false`)!
                const hwXg = Math.max(0.055, bwXg / 2 - 0.042);
                for (let g = 0; g < tb.num_girders - 1; g++) {
                  const yA = tb.girder_y_m[g], yB = tb.girder_y_m[g + 1];
                  const xBay = xd + 0.5 * (yA + yB) * geo.tan_skew;
                  [-hwXg * 0.75, +hwXg * 0.75].forEach(dxB => {
                    xgMainBars.push({
                      applySkew: false,
                      pts: filletPolyline3D([[xBay + dxB, yA, zBotX + hkXg], [xBay + dxB, yA, zBotX], [xBay + dxB, yB, zBotX], [xBay + dxB, yB, zBotX + hkXg]], is2502MandrelRadiusM(20)),
                    });
                    xgMainBars.push({
                      applySkew: false,
                      pts: filletPolyline3D([[xBay + dxB, yA, zTopX - hkXg], [xBay + dxB, yA, zTopX], [xBay + dxB, yB, zTopX], [xBay + dxB, yB, zTopX - hkXg]], is2502MandrelRadiusM(16)),
                    });
                  });
                  const nBaySt = Math.max(2, Math.round((yB - yA) / 0.42));
                  for (let ks = 1; ks < nBaySt; ks++) {
                    const ys = yA + ((yB - yA) * ks) / nBaySt;
                    if (ys <= yA + wWeb / 2 + 0.03 || ys >= yB - wWeb / 2 - 0.03) continue;
                    xgStirrups.push({
                      applySkew: false,
                      pts: makePlanarClosedStirrup135(xBay - hwXg, xBay + hwXg, zBotX, zTopX, 12, (xP, zP, wOff) => [xP, ys + wOff, zP]),
                    });
                  }
                }
              } else {
                const hwXgRoad = Math.max(0.055, (bwXg * geo.sec_skew) / 2 - 0.045);
                const yMinX = tb.girder_y_m[0], yMaxX = tb.girder_y_m[tb.girder_y_m.length - 1];
                [-hwXgRoad * 0.75, +hwXgRoad * 0.75].forEach(dxB => {
                  xgMainBars.push({
                    applySkew: true,
                    pts: filletPolyline3D([[xd + dxB, yMinX, zBotX + hkXg], [xd + dxB, yMinX, zBotX], [xd + dxB, yMaxX, zBotX], [xd + dxB, yMaxX, zBotX + hkXg]], is2502MandrelRadiusM(20)),
                  });
                  xgMainBars.push({
                    applySkew: true,
                    pts: filletPolyline3D([[xd + dxB, yMinX, zTopX - hkXg], [xd + dxB, yMinX, zTopX], [xd + dxB, yMaxX, zTopX], [xd + dxB, yMaxX, zTopX - hkXg]], is2502MandrelRadiusM(16)),
                  });
                });
                for (let g = 0; g < tb.num_girders - 1; g++) {
                  const yClear0 = tb.girder_y_m[g] + wWeb / 2 + 0.05;
                  const yClear1 = tb.girder_y_m[g + 1] - wWeb / 2 - 0.05;
                  if (yClear1 <= yClear0 + 0.08) continue;
                  const nBaySt = includeFullPolylines ? Math.max(2, Math.round((yClear1 - yClear0) / 0.42)) : 1;
                  for (let ks = 0; ks <= nBaySt; ks++) {
                    const ys = nBaySt === 0 ? 0.5 * (yClear0 + yClear1) : (yClear0 + ((yClear1 - yClear0) * ks) / nBaySt);
                    xgStirrups.push({
                      applySkew: true,
                      pts: makePlanarClosedStirrup135(xd - hwXgRoad, xd + hwXgRoad, zBotX, zTopX, 12, (xP, zP, wOff) => [xP, ys + wOff, zP]),
                    });
                  }
                }
              }
            });
          }
        } else if (stp === "box" || stp === "extra" || (stp === "cs" && !geo.longspan_spec.cs_composite)) {
          // Hollow PSC / Extradosed / Concrete-Stay Box Girder Rebar:
          //   1. Bottom Soffit Bottom & Top Longitudinal Bars (Shape C with 90° diaphragm hooks)
          //   2. Bottom Soffit Transverse U-Bars (Shape C inside bottom slab thickness — NEVER cutting across hollow void!)
          //   3. Individual Closed Inclined/Vertical 135° Web Stirrups in EVERY Outer & Interior Web!
          //   4. Draped Parabolic PT Tendons strictly inside inclined web centerlines!
          const pb = geo.psc_box_spec;
          const isAeroCS = stp === "cs";
          const wBotBox = isAeroCS ? (W * 0.68) : pb.w_bot_box_m;
          const wTopBox = isAeroCS ? (W * 0.92) : pb.w_top_box_m;
          const nBoxCells = isAeroCS ? 1 : Math.max(1, pb.cells || 1);
          const twBox = isAeroCS ? 0.36 : Math.max(0.28, pb.web_thk_m || 0.40);
          const tBotSlab = isAeroCS ? 0.26 : Math.max(0.22, pb.bot_slab_m || 0.28);
          const D_mid = stp === "extra" ? geo.longspan_spec.Dd_m : D;
          const depthAt = xCh => {
            if (stp !== "extra") return D;
            const dPy = geo.longspan_spec.Dpy_m;
            const u = (xCh - spn.ch_start_m) / Math.max(1e-6, spn.L_c2c_m);
            if (spn.index === 1) return D_mid + (dPy - D_mid) * Math.pow(u, 2);
            if (spn.index === 3) return D_mid + (dPy - D_mid) * Math.pow(1 - u, 2);
            return D_mid + (dPy - D_mid) * Math.pow(Math.abs(2 * u - 1), 2);
          };

          const nBotB = includeFullPolylines ? 8 : 2;
          for (let b = 0; b < nBotB; b++) {
            const yb = -wBotBox / 2 + 0.14 + ((wBotBox - 0.28) * b) / Math.max(1, nBotB - 1);
            const nSegB = stp === "extra" ? 16 : 4;
            const hkBoxB = Math.min(0.36, D_mid * 0.30);
            const ptsBot = [[xS + 0.08, yb, frlAt(xS) - depthAt(xS) + 0.055 + hkBoxB]];
            const ptsSoffTop = [[xS + 0.09, yb, frlAt(xS) - depthAt(xS) + tBotSlab - 0.045 + hkBoxB * 0.6]];
            for (let s = 0; s <= nSegB; s++) {
              const xb = xS + 0.08 + ((Lg - 0.16) * s) / nSegB;
              const zB0 = frlAt(xb) - depthAt(xb);
              ptsBot.push([xb, yb, zB0 + 0.055]);
              if (b % 2 === 0) ptsSoffTop.push([xb, yb, zB0 + tBotSlab - 0.045]);
            }
            ptsBot.push([xE - 0.08, yb, frlAt(xE) - depthAt(xE) + 0.055 + hkBoxB]);
            girderMainBars.push({ applySkew: true, pts: filletPolyline3D(ptsBot, is2502MandrelRadiusM(25)) });
            if (b % 2 === 0) {
              ptsSoffTop.push([xE - 0.09, yb, frlAt(xE) - depthAt(xE) + tBotSlab - 0.045 + hkBoxB * 0.6]);
              girderSkinBars.push({ applySkew: true, pts: filletPolyline3D(ptsSoffTop, is2502MandrelRadiusM(16)) });
            }
          }

          // Helper returning [yBotLeft, yBotRight, yTopLeft, yTopRight] of web `w` (w = 0 .. nBoxCells) at cover inset
          const covWeb = 0.045;
          const webBoundsAt = wIdx => {
            const wTopInTot = wTopBox - 2 * twBox;
            const wBotInTot = wBotBox - 2 * twBox;
            if (wIdx === 0) {
              return [-wBotBox / 2 + covWeb, -wBotInTot / 2 - covWeb, -wTopBox / 2 + covWeb, -wTopInTot / 2 - covWeb];
            }
            if (wIdx === nBoxCells) {
              return [+wBotInTot / 2 + covWeb, +wBotBox / 2 - covWeb, +wTopInTot / 2 + covWeb, +wTopBox / 2 - covWeb];
            }
            const frac = wIdx / nBoxCells;
            const yBotC = -wBotInTot / 2 + frac * wBotInTot;
            const yTopC = -wTopInTot / 2 + frac * wTopInTot;
            const hwInt = Math.max(0.06, twBox * 0.45 - covWeb);
            return [yBotC - hwInt, yBotC + hwInt, yTopC - hwInt, yTopC + hwInt];
          };

          const nBoxSt = includeFullPolylines ? Math.max(12, Math.min(30, Math.round(Lg / Math.max(1.3, Lg / 22)))) : 2;
          const R12 = is2502MandrelRadiusM(12);
          for (let slp = 0; slp <= nBoxSt; slp++) {
            const xs = xS + 0.25 + ((Lg - 0.50) * slp) / Math.max(1, nBoxSt);
            const dHere = depthAt(xs);
            const zBotOuter = frlAt(xs) - dHere;
            const zSoffBot = zBotOuter + 0.045;
            const zSoffTop = zBotOuter + tBotSlab - 0.045;
            const hkSoff = Math.max(0.06, zSoffTop - zSoffBot);
            const ySoffEd = wBotBox / 2 - 0.055;

            // Bottom soffit slab transverse bottom & top U-bars (strictly inside bottom slab thickness!)
            girderStirrups.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xs, -ySoffEd, zSoffBot + hkSoff], [xs, -ySoffEd, zSoffBot],
                [xs, +ySoffEd, zSoffBot], [xs, +ySoffEd, zSoffBot + hkSoff],
              ], R12),
            });
            girderStirrups.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xs, -ySoffEd + 0.02, zSoffTop - hkSoff], [xs, -ySoffEd + 0.02, zSoffTop],
                [xs, +ySoffEd - 0.02, zSoffTop], [xs, +ySoffEd - 0.02, zSoffTop - hkSoff],
              ], R12),
            });

            // Closed 135° parallelogram shear stirrup inside EVERY web (outer inclined webs + interior webs)!
            for (let wIdx = 0; wIdx <= nBoxCells; wIdx++) {
              const [ybL, ybR, ytL, ytR] = webBoundsAt(wIdx);
              const zTopWeb = isAeroCS
                ? (frlAt(xs) - wcThk - ds - 0.05)
                : (deckTopAt(xs, 0.5 * (ytL + ytR)) - covClr - diaDeckMain / 1000 - 0.008);
              girderStirrups.push({
                applySkew: true,
                pts: makeClosedPolygonStirrup135([
                  [ytR, zTopWeb],
                  [ytL, zTopWeb],
                  [ybL, zSoffBot],
                  [ybR, zSoffBot],
                ], 12, (y, z, wOff) => [xs + wOff, y, z]),
              });
            }
          }

          // Parabolic PT Tendons strictly inside the inclined centerline of each web!
          for (let wIdx = 0; wIdx <= nBoxCells; wIdx++) {
            const [ybL, ybR, ytL, ytR] = webBoundsAt(wIdx);
            const yBotMid = 0.5 * (ybL + ybR), yTopMid = 0.5 * (ytL + ytR);
            const ptsPT = [];
            const nSegT = 20;
            for (let k = 0; k <= nSegT; k++) {
              const u = k / nSegT;
              const xt = xS + 0.10 + u * (Lg - 0.20);
              const dHere = depthAt(xt);
              const zBotW = frlAt(xt) - dHere;
              const zTopW = frlAt(xt) - wcThk - ds;
              const ecc = geo.continuous ? Math.cos(2 * PI * u) * (dHere * 0.30) : (1 - 4 * u * (1 - u)) * (dHere * 0.30);
              const zPt = clamp(frlAt(xt) - dHere * 0.52 + ecc, zBotW + 0.14, zTopW - 0.12);
              const fracZ = clamp((zPt - zBotW) / Math.max(0.2, zTopW - zBotW), 0, 1);
              const yWebMid = yBotMid + fracZ * (yTopMid - yBotMid);
              ptsPT.push([xt, yWebMid, zPt]);
            }
            ptTendons.push({ applySkew: true, pts: ptsPT });
          }
        }
      });

      const totalDeckTrans = Math.round((geo.total_length_m * 1000) / spDeckMm) * 2;
      const deckShapeStr = deckPattern === "cranked_45"
        ? "Shape-D (45° Crank) + Shape-C"
        : deckPattern === "alternate_curtailed"
          ? "Shape-C + Shape-A (Curtailed)"
          : "Shape-C (U-Bar 90°)";
      if (!syncedBySpray.has("deck_slab") && !syncedBySpray.has("rcc_girder")) {
        registerBarGroup({ component: "deck_slab", description: "Deck Slab Top & Bottom Transverse Bars (IS:2502 / IRC:112)", is2502_shape: deckShapeStr, role: "stirrup", dia_mm: diaDeckMain, spacing_mm: spDeckMm, total_bars: totalDeckTrans, cover_mm: 40, hook_angle_deg: deckPattern === "cranked_45" ? 45 : 90, segment_dims_mm: { A: Math.round((ds - 0.08) * 1000), B: Math.round((W - 0.1) * 1000), C: Math.round((ds - 0.08) * 1000) } }, deckTopBars.concat(deckBotBars));
        if (deckLongDist.length) {
          registerBarGroup({ component: "deck_slab", description: "Deck Slab Longitudinal Distribution Bars with 90° End Hooks", is2502_shape: "Shape-C (90° End Hooks)", role: "dist", dia_mm: diaDeckDist, spacing_mm: 200, total_bars: Math.round((W * 1000) / 200) * 2 * geo.num_spans, cover_mm: 45, hook_angle_deg: 90, segment_dims_mm: { A: 140, B: Math.round((geo.spans[0].L_girder_m - 0.12) * 1000), C: 140 } }, deckLongDist);
        }
      }
      if (crashBarrierBars.length && !slabCrashBarrierFromSpray) {
        registerBarGroup({ component: "crash_barrier", description: "M40 New Jersey Crash Barrier Profiled Loops & Longitudinal Bars (IRC:5)", is2502_shape: "Shape-99 (NJ Barrier Loop)", role: "dist", dia_mm: 12, spacing_mm: 150, total_bars: Math.round((geo.total_length_m * 1000) / 150) * 2 + 10 * geo.num_spans, cover_mm: 40, hook_angle_deg: 90, segment_dims_mm: { H: Math.round((geo.deck.crash_barrier_h_m || 0.95) * 1000), W: Math.round((geo.deck.crash_barrier_w_m || 0.50) * 1000) } }, crashBarrierBars);
      }
      if (!syncedBySpray.has("rcc_girder")) {
        if (girderMainBars.length) {
          registerBarGroup({ component: "main_girder", description: "Main Flexural Longitudinal Through & Curtailed Bars (IRC:112)", is2502_shape: "Shape-C (90° End Hooks) / Shape-A", role: "main", dia_mm: tb.main_rebar_dia_mm, spacing_mm: null, total_bars: tb.num_girders * Math.max(4, Math.ceil(tb.main_rebar_count * 0.6)) * geo.num_spans, cover_mm: 50, hook_angle_deg: 90, segment_dims_mm: { A: 420, B: Math.round((geo.spans[0].L_girder_m - 0.12) * 1000), C: 420 } }, girderMainBars);
        }
        if (girderCrankBars.length) {
          registerBarGroup({ component: "main_girder", description: "45° Cranked / Bent-Up Shear & Curtailment Bars (IS:2502 Shape D)", is2502_shape: "Shape-D (45° Crank + 90° Hook)", role: "main", dia_mm: tb.main_rebar_dia_mm, spacing_mm: null, total_bars: tb.num_girders * Math.max(2, Math.floor(tb.main_rebar_count * 0.4)) * geo.num_spans, cover_mm: 50, hook_angle_deg: 45, segment_dims_mm: { A: 350, B: 2400, C: Math.round((geo.deck.D_super_m - ds - 0.25) * 1414), D: Math.round(geo.spans[0].L_girder_m * 620) } }, girderCrankBars);
        }
        if (girderStirrups.length) {
          registerBarGroup({ component: "main_girder", description: "Closed 2/4-Legged Web & Splayed Bulb Stirrups with 135° Inward Seismic Hooks", is2502_shape: "Shape-E (135° Seismic Stirrup)", role: "stirrup", dia_mm: 12, spacing_mm: 150, total_bars: Math.round((geo.spans[0].L_girder_m * 1000) / 150) * tb.num_girders * geo.num_spans, cover_mm: 40, hook_angle_deg: 135, segment_dims_mm: { A: Math.round((tb.web_bw_m - 0.08) * 1000), B: Math.round((geo.deck.D_super_m - 0.11) * 1000), Hook135: 120 } }, girderStirrups);
        }
        if (girderSkinBars.length) {
          registerBarGroup({ component: "main_girder", description: "Top Hanger & Web Side-Face Skin Reinforcement (IRC:112 Cl. 16.5.3)", is2502_shape: "Shape-C / Shape-A", role: "dist", dia_mm: 16, spacing_mm: 200, total_bars: tb.num_girders * 6 * geo.num_spans, cover_mm: 45, hook_angle_deg: 90, segment_dims_mm: { B: Math.round((geo.spans[0].L_girder_m - 0.16) * 1000) } }, girderSkinBars);
        }
      }
      if (ptTendons.length && !ptTendonsFromSpray) {
        registerBarGroup({ component: "pt_tendon", description: "Draped Parabolic Post-Tensioned Tendon Ducts (19T15 LRPC Strands)", is2502_shape: "Parabolic-PT (IRC:112)", role: "tendon", dia_mm: 90, spacing_mm: null, total_bars: ptTendons.length, cover_mm: 75, hook_angle_deg: 0, segment_dims_mm: { Span: Math.round(geo.spans[0].L_girder_m * 1000) } }, ptTendons);
      }
      if (!syncedBySpray.has("cross_girder")) {
        if (xgMainBars.length) {
          registerBarGroup({ component: "cross_girder", description: "End & Int. Cross-Girder Top/Bottom Bars (IS:2502 90° L-Hooks)", is2502_shape: "Shape-C (U-Bar 90°)", role: "main", dia_mm: 20, spacing_mm: null, total_bars: geo.num_spans * 16, cover_mm: 45, hook_angle_deg: 90, segment_dims_mm: { A: 280, B: Math.round((W - 1.4) * 1000), C: 280 } }, xgMainBars);
        }
        if (xgStirrups.length) {
          registerBarGroup({ component: "cross_girder", description: "Cross-Girder Closed 2-Legged Stirrups with 135° Inward Seismic Hooks", is2502_shape: "Shape-E (135° Seismic Stirrup)", role: "stirrup", dia_mm: 12, spacing_mm: 175, total_bars: geo.num_spans * 32, cover_mm: 45, hook_angle_deg: 135, segment_dims_mm: { A: 210, Hook135: 120 } }, xgStirrups);
        }
      }

      // ---------------------------------------------------------------------
      // CASE C: SUBSTRUCTURE & FOUNDATION REBAR (PIERS, PYLONS, ABUTMENTS, CAPS, PILES)
      // ---------------------------------------------------------------------
      const pierCapBars = [], pierCapStirrups = [], pierVertBars = [], pierSpirals = [];
      const abutVertBars = [], abutHorizBars = [];
      const fndMatBars = [], pileVertBars = [], pileSpirals = [];

      function addFoundationRebar(xCenter, fnd, fndCtx) {
        const rbFnd = rbMap.foundation && rbMap.foundation.chosen;
        const fndStudio = getTplStudioSpec("foundation");
        const fndMainL = fndStudio ? fndStudio.layers.find(l => l.role === "main") : null;
        const fndPileL = fndStudio ? fndStudio.layers.find(l => l.role === "skin") : null;
        const fndBand = rbFnd && rbFnd.pattern === "band_concentrated";
        const fndCut = rbFnd ? clamp(Number(rbFnd.cutRatio || 0.30), 0.18, 0.48) : 0;
        const diaFnd = (fndMainL && Number(fndMainL.dia)) || (rbFnd ? Number(rbFnd.diaMm || 25) : 25);
        const spFndMm = (fndMainL && fndMainL.mode === "spacing" && Number(fndMainL.qty)) || (rbFnd && rbFnd.spacingMm) || 150;
        const uOff = Number(fnd.u_offset_m || 0);
        const covM = 0.075;
        const hw = fnd.cap_w_long_m / 2 - covM;
        const hl = fnd.cap_l_trans_m / 2 - covM;
        const uMin = uOff - hw, uMax = uOff + hw;
        const zBot = fnd.cap_bot_rl_m + covM;
        const zTop = fnd.cap_top_rl_m - covM;
        const uLeg = Math.min(fnd.cap_h_m - 0.16, 0.55);
        const R25 = is2502MandrelRadiusM(diaFnd);
        const visStepF = Math.max(0.28, (spFndMm / 1000) * 3.1);
        const nU = includeFullPolylines ? Math.max(5, Math.min(24, Math.round(fnd.cap_w_long_m / visStepF))) : 2;
        const nV = includeFullPolylines ? Math.max(7, Math.min(28, Math.round(fnd.cap_l_trans_m / (visStepF * 1.1)))) : 2;

        // F-09: Sloped/stepped open-footing top envelope so legacy top mats NEVER protrude into air!
        const isOpenL = fnd.kind !== "pile" && fnd.kind !== "well";
        const shpL = Object.assign(
          { footing_profile: "sloped", footing_edge_ratio: 0.50 },
          geo.component_shapes || {},
          (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {}
        );
        const fProfL = shpL.footing_profile || "sloped";
        const fCtxL = fndCtx || {};
        const fHL = Math.max(0.4, fnd.cap_h_m);
        const hEdgeL = Math.max(0.35, fHL * clamp(Number(shpL.footing_edge_ratio || fnd.edge_ratio || 0.50), 0.35, 0.80));
        const collarL = clamp(Number(shpL.footing_collar_mm || 220) / 1000, 0.15, 0.35);
        const u0Conc = uOff - fnd.cap_w_long_m / 2, u1Conc = uOff + fnd.cap_w_long_m / 2;
        const hlConc = fnd.cap_l_trans_m / 2;
        const sHalfUL = Math.max(0.35, Number(fCtxL.stemHalfU || 0.55));
        const sHalfVL = Math.max(0.45, Number(fCtxL.stemHalfV || (hlConc * 0.55)));
        const tu0L = clamp(-sHalfUL - collarL, u0Conc + 0.12, u1Conc - 0.24);
        const tu1L = clamp(+sHalfUL + collarL, tu0L + 0.24, u1Conc - 0.12);
        const tvHalfL = fCtxL.isAbut
          ? (hlConc - Math.min(0.35, Math.max(0.0, (hlConc - sHalfVL) * 0.85)))
          : clamp(sHalfVL + collarL, 0.55, hlConc - 0.15);
        const maxZLegacy = (uVal, vVal) => {
          if (!isOpenL || fProfL === "flat") return zTop;
          if (fProfL === "stepped") {
            const inTop = (uVal >= -sHalfUL - 0.55 && uVal <= sHalfUL + 0.55 && Math.abs(vVal) <= (fCtxL.isAbut ? hlConc - 0.20 : Math.min(hlConc - 0.20, Math.max(0.70, sHalfVL + 0.45))));
            return fnd.cap_bot_rl_m + (inTop ? fHL : hEdgeL) - covM;
          }
          let fracU = 0;
          if (uVal < tu0L) fracU = clamp((tu0L - uVal) / Math.max(0.05, tu0L - u0Conc), 0, 1);
          else if (uVal > tu1L) fracU = clamp((uVal - tu1L) / Math.max(0.05, u1Conc - tu1L), 0, 1);
          const fracV = Math.abs(vVal) > tvHalfL ? clamp((Math.abs(vVal) - tvHalfL) / Math.max(0.05, hlConc - tvHalfL), 0, 1) : 0;
          return fnd.cap_bot_rl_m + (fHL - Math.max(fracU, fracV) * (fHL - hEdgeL)) - covM;
        };

        // Bottom & Top 2-Way IS:2502 U-Bar Mats (shifted by uOff + frustum-clipped on sloped/stepped open footings!)
        for (let i = 0; i < nU; i++) {
          const t0 = i / Math.max(1, nU - 1);
          const tMap = fndBand ? (0.5 + 0.5 * Math.sign(t0 - 0.5) * Math.pow(Math.abs(2 * t0 - 1), 1.32)) : t0;
          const uPos = uMin + 2 * hw * tMap;
          const zEndV = Math.max(zBot + 0.08, maxZLegacy(uPos, -hl));
          const bLeg = Math.min(uLeg, Math.max(0.10, zEndV - zBot - 0.04));
          pushChanLine(fndMatBars, xCenter, filletPolyline3D([
            [uPos, -hl, zBot + bLeg], [uPos, -hl, zBot], [uPos, +hl, zBot], [uPos, +hl, zBot + bLeg],
          ], R25));
          if (isOpenL && fProfL !== "flat") {
            const vNodes = [-hl, -tvHalfL, +tvHalfL, +hl].filter(v => v >= -hl - 1e-3 && v <= +hl + 1e-3);
            const tLeg = Math.min(uLeg, Math.max(0.08, zEndV - zBot - 0.04));
            const topPts = [[uPos, -hl, Math.max(zBot + 0.04, zEndV - tLeg)]];
            vNodes.forEach(vn => topPts.push([uPos, vn, Math.max(zBot + 0.08, maxZLegacy(uPos, vn))]));
            topPts.push([uPos, +hl, Math.max(zBot + 0.04, Math.max(zBot + 0.08, maxZLegacy(uPos, +hl)) - tLeg)]);
            pushChanLine(fndMatBars, xCenter, filletPolyline3D(topPts, R25));
          } else {
            pushChanLine(fndMatBars, xCenter, filletPolyline3D([
              [uPos, -hl, zTop - uLeg], [uPos, -hl, zTop], [uPos, +hl, zTop], [uPos, +hl, zTop - uLeg],
            ], R25));
          }
        }
        for (let j = 0; j < nV; j++) {
          const t0 = j / Math.max(1, nV - 1);
          const tMap = fndBand ? (0.5 + 0.5 * Math.sign(t0 - 0.5) * Math.pow(Math.abs(2 * t0 - 1), 1.32)) : t0;
          const vPos = -hl + 2 * hl * tMap;
          const zEndU0 = Math.max(zBot + 0.10, maxZLegacy(uMin, vPos) - 0.025);
          const zEndU1 = Math.max(zBot + 0.10, maxZLegacy(uMax, vPos) - 0.025);
          const bLeg0 = Math.min(uLeg, Math.max(0.10, zEndU0 - zBot - 0.04));
          const bLeg1 = Math.min(uLeg, Math.max(0.10, zEndU1 - zBot - 0.04));
          pushChanLine(fndMatBars, xCenter, filletPolyline3D([
            [uMin, vPos, zBot + bLeg0], [uMin, vPos, zBot + 0.025], [uMax, vPos, zBot + 0.025], [uMax, vPos, zBot + bLeg1],
          ], R25));
          if (isOpenL && fProfL !== "flat") {
            const uNodes = [uMin];
            if (tu0L > uMin + 0.08 && tu0L < uMax - 0.08) uNodes.push(tu0L);
            if (tu1L > uMin + 0.08 && tu1L < uMax - 0.08) uNodes.push(tu1L);
            uNodes.push(uMax);
            const tLeg0 = Math.min(uLeg, Math.max(0.08, zEndU0 - zBot - 0.04));
            const tLeg1 = Math.min(uLeg, Math.max(0.08, zEndU1 - zBot - 0.04));
            const topPts = [[uMin, vPos, Math.max(zBot + 0.04, zEndU0 - tLeg0)]];
            uNodes.forEach(un => topPts.push([un, vPos, Math.max(zBot + 0.08, maxZLegacy(un, vPos) - 0.025)]));
            topPts.push([uMax, vPos, Math.max(zBot + 0.04, zEndU1 - tLeg1)]);
            pushChanLine(fndMatBars, xCenter, filletPolyline3D(topPts, R25));
          } else {
            pushChanLine(fndMatBars, xCenter, filletPolyline3D([
              [uMin, vPos, zTop - uLeg], [uMin, vPos, zTop - 0.025], [uMax, vPos, zTop - 0.025], [uMax, vPos, zTop - uLeg],
            ], R25));
          }
        }

        // Bored Pile Cages: Straight Longitudinal Bars (0 toe cone kink!) + Radially INWARD 90° Cap L-Hook + Helical 135° Spiral!
        // K-250: Strict 75 mm clear cover outside 12 mm spiral (rSpiral = Dp/2 - 0.075 - 0.006, rCage = rSpiral - 0.006 - 0.012) & 75 mm cap embedment!
        if (fnd.kind === "pile") {
          const rSpiral = Math.max(0.16, fnd.Dp / 2 - 0.075 - 0.006);
          const rCage = Math.max(0.14, rSpiral - 0.006 - 0.012);
          const nBarsPerPile = includeFullPolylines
            ? clamp(Number((fndPileL && fndPileL.qty) || 10), 6, 20)
            : 4;
          const zAnchTop = Math.min(fnd.cap_bot_rl_m + 0.075 + 47 * 0.025, zTop - 0.025 - 0.05);
          const hookIn = Math.min(is2502Hook90TailM(25), rCage * 1.35);
          for (let ix = 0; ix < fnd.n_long; ix++) {
            const uN = uOff + (ix - (fnd.n_long - 1) / 2) * fnd.pitch_long_m;
            for (let iy = 0; iy < fnd.n_trans; iy++) {
              if (!includeFullPolylines && (ix > 0 || iy > 0)) continue;
              const vF = (iy - (fnd.n_trans - 1) / 2) * fnd.pitch_trans_m;
              for (let b = 0; b < nBarsPerPile; b++) {
                const ang = (2 * PI * b) / nBarsPerPile;
                const cA = Math.cos(ang), sA = Math.sin(ang);
                const isLowerCut = fndBand && (b % 2 === 1);
                const zBarToe = isLowerCut
                  ? Math.max(fnd.toe_rl_m + 0.45, fnd.cap_bot_rl_m - fnd.pile_len_m * clamp(fndCut + 0.25, 0.52, 0.85))
                  : (fnd.toe_rl_m + 0.15);
                const rHookEnd = rCage - hookIn;
                pushChanLine(pileVertBars, xCenter, filletPolyline3D([
                  [uN + rCage * cA, vF + rCage * sA, zBarToe],
                  [uN + rCage * cA, vF + rCage * sA, zAnchTop],
                  [uN + rHookEnd * cA, vF + rHookEnd * sA, zAnchTop],
                ], R25));
              }
              const spPts = makeIS2502SpiralPoints(
                () => [uN, vF],
                rSpiral,
                fnd.toe_rl_m + 0.25,
                fnd.cap_bot_rl_m + 0.075,
                Math.max(0.45, fnd.pile_len_m / 18),
                12
              );
              pushChanLine(pileSpirals, xCenter, spPts);
            }
          }
        } else if (fnd.kind === "well") {
          // IRC:78 Cl. 708 Well Foundation Steining Cage: Outer & Inner Vertical Bond Bars (Shape C) + Circular Hoop Rings!
          const rOutC = Math.max(0.8, fnd.D_outer_m / 2 - 0.075);
          const rInC = Math.max(0.5, Math.min(rOutC - 0.16, (fnd.D_inner_m || (fnd.D_outer_m - 1.4)) / 2 + 0.075));
          const stepV = fnd.n_wells > 1 ? fnd.D_outer_m + 1.0 : 0;
          const zWellToe = fnd.toe_rl_m + 0.18;
          const zWellTop = Math.min(zTop - 0.06, fnd.cap_bot_rl_m + Math.min(0.85, fnd.cap_h_m - 0.16));
          const hkSteining = Math.min(0.28, (rOutC - rInC) * 0.72);
          for (let w = 0; w < fnd.n_wells; w++) {
            if (!includeFullPolylines && w > 0) continue;
            const vW = (w - (fnd.n_wells - 1) / 2) * stepV;
            const nWb = includeFullPolylines ? 16 : 6;
            for (let b = 0; b < nWb; b++) {
              const ang = (2 * PI * b) / nWb;
              const cA = Math.cos(ang), sA = Math.sin(ang);
              // Outer face vertical bond bar hooking inward into steining/cap
              pushChanLine(pileVertBars, xCenter, filletPolyline3D([
                [uOff + (rOutC - hkSteining) * cA, vW + (rOutC - hkSteining) * sA, zWellToe],
                [uOff + rOutC * cA, vW + rOutC * sA, zWellToe],
                [uOff + rOutC * cA, vW + rOutC * sA, zWellTop],
                [uOff + (rOutC - hkSteining) * cA, vW + (rOutC - hkSteining) * sA, zWellTop],
              ], is2502MandrelRadiusM(20)));
              // Inner face vertical bond bar hooking outward into steining/cap
              if (b % 2 === 0) {
                pushChanLine(pileVertBars, xCenter, filletPolyline3D([
                  [uOff + (rInC + hkSteining) * cA, vW + (rInC + hkSteining) * sA, zWellToe + 0.04],
                  [uOff + rInC * cA, vW + rInC * sA, zWellToe + 0.04],
                  [uOff + rInC * cA, vW + rInC * sA, zWellTop - 0.04],
                  [uOff + (rInC + hkSteining) * cA, vW + (rInC + hkSteining) * sA, zWellTop - 0.04],
                ], is2502MandrelRadiusM(16)));
              }
            }
            pushChanLine(pileSpirals, xCenter, makeIS2502SpiralPoints(
              () => [uOff, vW],
              rOutC + 0.012,
              zWellToe + 0.20,
              fnd.cap_bot_rl_m - 0.12,
              Math.max(0.65, fnd.well_len_m / 16),
              12
            ));
          }
        }
      }

      geo.piers.forEach((pr, pIdx) => {
        if (!includeFullPolylines && pIdx > 0) return;
        const xp = pr.chainage_m;
        const rbCap = rbMap.pier_cap && rbMap.pier_cap.chosen;
        const rbStem = rbMap.pier_stem && rbMap.pier_stem.chosen;
        const isPylon = pr.pier_type === "pylon";
        // Match exact concrete bounds of Pier Cap vs Pylon Lower Cross-Beam (`L3090-3091` & `L3073`)!
        const hLsConcrete = isPylon
          ? (Math.abs(pr.col_y_m[0]) * geo.sec_skew + pr.pylon_bt_m * 0.35)
          : ((pr.cap_l_skew_m || pr.cap_l_trans_m * geo.sec_skew) / 2);
        const hWConcrete = isPylon
          ? (pr.pylon_bl_m * 0.46)
          : Math.max(pr.cap_w_long_m / 2, geo.bearings.pier_twin_offset_m * cosSkew + geo.bearings.ped_l_m * 0.65 + 0.25);
        const hLSkew = Math.max(0.40, hLsConcrete - 0.065);
        const hWNorm = Math.max(0.25, hWConcrete - 0.065);
        const R25 = is2502MandrelRadiusM(rbCap ? rbCap.diaMm : 25);

        // 1. Pier Cap / Pylon Cross-Beam Top & Bottom Bars + Closed 135° Stirrups
        let vSh = hLsConcrete, zEndBot = pr.z_cap_bot_m;
        if (pr.pier_type === "hammer") {
          vSh = pr.col_dia_m * 0.85;
          zEndBot = pr.z_cap_top_m - pr.cap_h_m * 0.42;
        } else if (!isPylon) {
          const vOuterCol = pr.col_y_m.length > 1
            ? Math.abs(pr.col_y_m[pr.col_y_m.length - 1]) * geo.sec_skew + pr.col_dia_m * 0.45
            : pr.col_dia_m * 0.6;
          vSh = Math.min(hLsConcrete - 0.15, vOuterCol);
          zEndBot = pr.z_cap_top_m - pr.cap_h_m * 0.55;
        }
        const capBotAt = v => {
          const av = Math.abs(v);
          if (av <= vSh || hLsConcrete - vSh < 1e-3) return pr.z_cap_bot_m;
          return pr.z_cap_bot_m + (zEndBot - pr.z_cap_bot_m) * Math.min(1, (av - vSh) / (hLsConcrete - vSh));
        };
        const endDepth = pr.z_cap_top_m - capBotAt(hLsConcrete);
        const capStudio = getTplStudioSpec("pier_cap");
        const capMainL = capStudio ? capStudio.layers.find(l => l.role === "main") : null;
        const capTieL = capStudio ? capStudio.layers.find(l => l.role === "tie") : null;
        const capCurt = !isPylon && rbCap && rbCap.pattern === "alternate_curtailed" ? clamp(Number(rbCap.cutRatio || 0.24), 0.14, 0.42) : 0;
        const nCapB = includeFullPolylines
          ? Math.max(5, Math.min(14, (capMainL && capMainL.mode === "count" ? Number(capMainL.qty) : (rbCap && rbCap.count ? Math.round(rbCap.count / 2) : 6))))
          : 2;
        for (let b = 0; b < nCapB; b++) {
          const uB = -hWNorm + (2 * hWNorm * b) / Math.max(1, nCapB - 1);
          const isTier2 = capCurt > 0 && b % 2 === 1;
          if (isTier2) {
            // Tier-2 curtailed top cantilever bar terminates STRAIGHT (IS:2502 Shape A) inside concrete (+Ld beyond bearing)
            const vTopEnd = Math.max(vSh + 0.35, hLSkew * (1 - capCurt * 0.55));
            pushChanLine(pierCapBars, xp, [
              [uB, -vTopEnd, pr.z_cap_top_m - 0.088],
              [uB, +vTopEnd, pr.z_cap_top_m - 0.088],
            ]);
          } else {
            const locDepth = pr.z_cap_top_m - capBotAt(hLSkew);
            const legC = Math.max(0.15, Math.min(0.65, locDepth - 0.15));
            pushChanLine(pierCapBars, xp, filletPolyline3D([
              [uB, -hLSkew, pr.z_cap_top_m - 0.065 - legC],
              [uB, -hLSkew, pr.z_cap_top_m - 0.065],
              [uB, +hLSkew, pr.z_cap_top_m - 0.065],
              [uB, +hLSkew, pr.z_cap_top_m - 0.065 - legC],
            ], R25));
          }
          const vBe = hLSkew * 0.94;
          const zbB = v => capBotAt(v) + 0.065;
          const legUp = Math.max(0.12, Math.min((endDepth - 0.14) * 0.7, (pr.z_cap_top_m - capBotAt(vBe)) - 0.20));
          const botPts = (vSh < vBe - 0.05)
            ? [[uB, -vBe, zbB(-vBe) + legUp], [uB, -vBe, zbB(-vBe)], [uB, -vSh, zbB(-vSh)], [uB, +vSh, zbB(+vSh)], [uB, +vBe, zbB(+vBe)], [uB, +vBe, zbB(+vBe) + legUp]]
            : [[uB, -vBe, zbB(-vBe) + legUp], [uB, -vBe, zbB(-vBe)], [uB, +vBe, zbB(+vBe)], [uB, +vBe, zbB(+vBe) + legUp]];
          pushChanLine(pierCapBars, xp, filletPolyline3D(botPts, R25));
        }
        const capStPitchM = (capTieL && capTieL.mode === "spacing" && Number(capTieL.qty) >= 75)
          ? Math.max(0.24, (Number(capTieL.qty) / 1000) * 2.6)
          : 0.55;
        const nCapSt = includeFullPolylines ? Math.max(8, Math.min(28, Math.round((2 * hLSkew) / capStPitchM))) : 2;
        for (let s = 0; s <= nCapSt; s++) {
          const vS = -hLSkew * 0.90 + ((2 * hLSkew * 0.90) * s) / Math.max(1, nCapSt);
          const zTopC = pr.z_cap_top_m - 0.055;
          const zBotC = capBotAt(vS) + 0.060;
          if (zTopC > zBotC + 0.12) {
            pushChanLine(pierCapStirrups, xp, makePlanarClosedStirrup135(
              -hWNorm, +hWNorm, zBotC, zTopC, 12,
              (uP, zP, wOff) => [uP, vS + wOff, zP]
            ));
          }
        }

        // Upper Portal Cross-Strut Rebar for Tall H-Frame Pylons (`cs`, `extra`, `susp` — matching `L3095-3104`!)
        if (isPylon) {
          const hAbove = pr.pylon_top_rl_m - pr.frl_m;
          const strutSpecs = [];
          if (hAbove > 14.0) {
            const zTopStrut = pr.pylon_top_rl_m - Math.max(2.2, hAbove * 0.08);
            const hStrut = clamp(pr.pylon_bl_m * 0.45, 1.6, 3.2);
            strutSpecs.push({ uHalf: pr.pylon_bl_m * 0.38 - 0.065, z0: zTopStrut - hStrut + 0.065, z1: zTopStrut - 0.065 });
            if (hAbove > 32.0) {
              const zMidStrut = pr.frl_m + Math.max(8.5, hAbove * 0.52);
              strutSpecs.push({ uHalf: pr.pylon_bl_m * 0.35 - 0.065, z0: zMidStrut - hStrut * 0.85 + 0.065, z1: zMidStrut - 0.065 });
            }
          }
          strutSpecs.forEach(st => {
            if (st.uHalf <= 0.12 || st.z1 <= st.z0 + 0.2) return;
            const hkStr = Math.min(0.35, (st.z1 - st.z0) * 0.65);
            [-st.uHalf, +st.uHalf].forEach(uSt => {
              pushChanLine(pierCapBars, xp, filletPolyline3D([[uSt, -hLSkew, st.z0 + hkStr], [uSt, -hLSkew, st.z0], [uSt, +hLSkew, st.z0], [uSt, +hLSkew, st.z0 + hkStr]], R25));
              pushChanLine(pierCapBars, xp, filletPolyline3D([[uSt, -hLSkew, st.z1 - hkStr], [uSt, -hLSkew, st.z1], [uSt, +hLSkew, st.z1], [uSt, +hLSkew, st.z1 - hkStr]], R25));
            });
            const nStLoops = includeFullPolylines ? 8 : 2;
            for (let ks = 1; ks < nStLoops; ks++) {
              const vSt = -hLSkew * 0.78 + ((2 * hLSkew * 0.78) * ks) / nStLoops;
              pushChanLine(pierCapStirrups, xp, makePlanarClosedStirrup135(
                -st.uHalf, +st.uHalf, st.z0, st.z1, 12,
                (uP, zP, wOff) => [uP, vSt + wOff, zP]
              ));
            }
          });
        }

        // 2. Pier Shaft / Column / Pylon Vertical Bars:
        //    - Bottom starter L-feet strictly clamped inside foundation cap cover!
        //    - Top cap anchorage 90° L-hooks strictly bent INWARD into confined core (0.0 mm protruding out of pier cap!)
        const zFootBotMat = pr.foundation.cap_bot_rl_m + 0.11;
        const maxUFoot = pr.foundation.cap_w_long_m / 2 - 0.090;
        const maxVFoot = pr.foundation.cap_l_trans_m / 2 - 0.090;
        const stemCutActive = rbStem && rbStem.pattern === "staggered_height_cutoff";
        const stemCutFrac = stemCutActive ? clamp(Number(rbStem.cutRatio || 0.32) + 0.34, 0.52, 0.86) : 1.0;

        if (isPylon) {
          const bl = pr.pylon_bl_m / 2 - 0.08, bt = pr.pylon_bt_m / 2 - 0.08;
          const zTopPyl = pr.pylon_top_rl_m - 0.15;
          const Rpyl = is2502MandrelRadiusM(rbStem ? rbStem.diaMm : 32);
          pr.col_y_m.forEach(yc => {
            const vLeg = yc * geo.sec_skew;
            [[-bl, -bt], [+bl, -bt], [+bl, +bt], [-bl, +bt], [0, -bt], [0, +bt]].forEach(([du, dv], bi) => {
              const sU = du > 0 ? 1 : (du < 0 ? -1 : 0);
              const sV = dv >= 0 ? 1 : -1;
              const uFoot = sU !== 0 ? clamp(du + sU * 0.50, -maxUFoot, +maxUFoot) : du;
              const vFoot = sU === 0 ? clamp(vLeg + dv + sV * 0.45, -maxVFoot, +maxVFoot) : (vLeg + dv);
              const uTopHook = sU !== 0 ? (du - sU * Math.min(0.35, bl * 1.4)) : du;
              const vTopHook = sU === 0 ? (vLeg + dv - sV * Math.min(0.35, bt * 1.4)) : (vLeg + dv);
              const isMidCut = stemCutActive && bi >= 4;
              const zEndP = isMidCut ? (zFootBotMat + (zTopPyl - zFootBotMat) * stemCutFrac) : zTopPyl;
              pushChanLine(pierVertBars, xp, filletPolyline3D(
                isMidCut
                  ? [[uFoot, vFoot, zFootBotMat], [du, vLeg + dv, zFootBotMat], [du, vLeg + dv, zEndP]]
                  : [[uFoot, vFoot, zFootBotMat], [du, vLeg + dv, zFootBotMat], [du, vLeg + dv, zTopPyl], [uTopHook, vTopHook, zTopPyl]],
                Rpyl
              ));
            });
            const nRings = includeFullPolylines ? 18 : 3;
            for (let kr = 0; kr <= nRings; kr++) {
              const zr = pr.foundation.cap_top_rl_m + 0.3 + ((zTopPyl - pr.foundation.cap_top_rl_m - 0.6) * kr) / nRings;
              pushChanLine(pierSpirals, xp, makePlanarClosedStirrup135(
                -bl, +bl, vLeg - bt, vLeg + bt, 16,
                (uP, vP, wOff) => [uP, vP, zr + wOff]
              ));
            }
          });
        } else if (pr.pier_type === "wall" || pr.pier_type === "hammer") {
          const hwU = Math.max(0.18, pr.col_dia_m / 2 - 0.075);
          const wSkewLen = pr.wall_len_skew_m || pr.wall_len_trans_m * geo.sec_skew;
          // Exact rectangular core length matching `L3156` (`wall`) & `L3161` (`hammer` +/- 1.35 m) + semicircular cutwaters!
          const hwRectV = pr.pier_type === "hammer" ? 1.32 : Math.max(0.75, wSkewLen / 2 - pr.col_dia_m / 2 - 0.02);
          const nWallBars = includeFullPolylines ? 10 : 3;
          const zTopFull = pr.z_cap_top_m - 0.10;
          const Rwall = is2502MandrelRadiusM(rbStem ? rbStem.diaMm : 25);
          const lTopInW = Math.min(0.32, hwU * 1.45);
          for (let k = 0; k < nWallBars; k++) {
            const vPos = -hwRectV + (2 * hwRectV * k) / Math.max(1, nWallBars - 1);
            const isMidCut = stemCutActive && (k % 2 === 1);
            const zTopBar = isMidCut ? (zFootBotMat + (zTopFull - zFootBotMat) * stemCutFrac) : zTopFull;
            [-1, +1].forEach(sgnU => {
              const uFoot = clamp(sgnU * (hwU + 0.44), -maxUFoot, +maxUFoot);
              pushChanLine(pierVertBars, xp, filletPolyline3D(
                isMidCut
                  ? [[uFoot, vPos, zFootBotMat], [sgnU * hwU, vPos, zFootBotMat], [sgnU * hwU, vPos, zTopBar]]
                  : [[uFoot, vPos, zFootBotMat], [sgnU * hwU, vPos, zFootBotMat], [sgnU * hwU, vPos, zTopFull], [sgnU * (hwU - lTopInW), vPos, zTopFull]],
                Rwall
              ));
            });
          }
          // Semicircular cutwater nose vertical bars inside rounded pier ends (`L3158-3163`)!
          if (includeFullPolylines) {
            const vNoseC = pr.pier_type === "hammer" ? 1.35 : Math.max(0.8, wSkewLen / 2 - pr.col_dia_m / 2);
            [-1, +1].forEach(sEnd => {
              [-0.32 * PI, 0, +0.32 * PI].forEach(aOff => {
                const ang = (sEnd > 0 ? PI * 0.5 : -PI * 0.5) + aOff;
                const uB0 = hwU * Math.cos(ang), vB0 = sEnd * vNoseC + hwU * Math.sin(ang);
                const uFt = clamp((hwU + 0.36) * Math.cos(ang), -maxUFoot, +maxUFoot);
                const vFt = clamp(sEnd * vNoseC + (hwU + 0.36) * Math.sin(ang), -maxVFoot, +maxVFoot);
                const uTp = (hwU - lTopInW) * Math.cos(ang), vTp = sEnd * vNoseC + (hwU - lTopInW) * Math.sin(ang);
                pushChanLine(pierVertBars, xp, filletPolyline3D([
                  [uFt, vFt, zFootBotMat], [uB0, vB0, zFootBotMat], [uB0, vB0, zTopFull], [uTp, vTp, zTopFull],
                ], Rwall));
              });
            });
          }
          const nTies = includeFullPolylines ? Math.max(8, Math.min(18, Math.round(pr.shaft_h_m / 0.35))) : 2;
          const vNoseTie = pr.pier_type === "hammer" ? 1.35 : Math.max(0.8, wSkewLen / 2 - pr.col_dia_m / 2);
          for (let kt = 0; kt <= nTies; kt++) {
            const zt = pr.foundation.cap_top_rl_m + 0.2 + ((pr.z_cap_bot_m - pr.foundation.cap_top_rl_m - 0.35) * kt) / Math.max(1, nTies);
            // Closed 135° seismic rectangular tie around central wall core
            pushChanLine(pierSpirals, xp, makePlanarClosedStirrup135(
              -hwU, +hwU, -hwRectV, +hwRectV, 12,
              (uP, vP, wOff) => [uP, vP, zt + wOff]
            ));
            // Semicircular cutwater nose U-hoops tangentially anchored into wall core!
            if (includeFullPolylines && kt % 2 === 0) {
              [-1, +1].forEach(sEnd => {
                const symPts = [[+hwU, sEnd * (vNoseTie - 0.22), zt]];
                for (let ks = 0; ks <= 8; ks++) {
                  const a = sEnd * ((PI * ks) / 8);
                  symPts.push([hwU * Math.cos(a), sEnd * vNoseTie + hwU * Math.sin(a), zt]);
                }
                symPts.push([-hwU, sEnd * (vNoseTie - 0.22), zt]);
                pushChanLine(pierSpirals, xp, symPts);
              });
            }
          }
        } else {
          // Circular Multi-Column / Single-Column Pier
          const nxP = nxSched && nxSched.pier_shaft;
          const nColBars = includeFullPolylines
            ? Math.min(20, Math.max(10, Number((rbStem && rbStem.count) || (nxP && nxP.main_count) || 12)))
            : 4;
          const diaCol = Number((rbStem && rbStem.diaMm) || (nxP && nxP.main_dia_mm) || 25);
          const rC = Math.max(0.25, pr.col_dia_m / 2 - 0.070);
          const zTopFull = pr.z_cap_top_m - 0.10;
          const lFootRaw = Math.max(0.38, is2502Hook90TailM(diaCol));
          const lTopInC = Math.min(0.32, rC * 1.35);
          pr.col_y_m.forEach((yc, cIdx) => {
            if (!includeFullPolylines && cIdx > 0) return;
            const vCol = yc * geo.sec_skew;
            for (let b = 0; b < nColBars; b++) {
              const ang = (2 * PI * b) / nColBars;
              const cA = Math.cos(ang), sA = Math.sin(ang);
              const uFoot = clamp((rC + lFootRaw) * cA, -maxUFoot, +maxUFoot);
              const vFoot = clamp(vCol + (rC + lFootRaw) * sA, -maxVFoot, +maxVFoot);
              const rTopEnd = rC - lTopInC;
              const isMidCut = stemCutActive && (b % 2 === 1);
              const zEndCol = isMidCut ? (zFootBotMat + (zTopFull - zFootBotMat) * stemCutFrac) : zTopFull;
              pushChanLine(pierVertBars, xp, filletPolyline3D(
                isMidCut
                  ? [[uFoot, vFoot, zFootBotMat], [rC * cA, vCol + rC * sA, zFootBotMat], [rC * cA, vCol + rC * sA, zEndCol]]
                  : [[uFoot, vFoot, zFootBotMat], [rC * cA, vCol + rC * sA, zFootBotMat], [rC * cA, vCol + rC * sA, zTopFull], [rTopEnd * cA, vCol + rTopEnd * sA, zTopFull]],
                is2502MandrelRadiusM(diaCol)
              ));
            }
            const spPts = makeIS2502SpiralPoints(
              () => [0, vCol],
              Math.min(rC + 0.014, pr.col_dia_m / 2 - 0.048),
              pr.foundation.cap_top_rl_m + 0.12,
              pr.z_cap_bot_m - 0.08,
              Math.max(0.22, pr.shaft_h_m / 18),
              16
            );
            pushChanLine(pierSpirals, xp, spPts);
          });
        }

        const legacyPierHalfV = pr.pier_type === "wall" || pr.pier_type === "hammer"
          ? ((pr.wall_len_skew_m || pr.wall_len_trans_m * geo.sec_skew) / 2)
          : (Array.isArray(pr.col_y_m) && pr.col_y_m.length > 1
            ? Math.max(...pr.col_y_m.map(y => Math.abs(Number(y) || 0))) * geo.sec_skew + (pr.col_dia_m || 1.2) / 2
            : (pr.col_dia_m || 1.2) / 2);
        addFoundationRebar(xp, pr.foundation, { isAbut: false, stemHalfU: (pr.pylon_bl_m || pr.col_dia_m || 1.2) / 2, stemHalfV: legacyPierHalfV });
      });

      // 3. Abutments (Wall / Counterfort / Spill-Through) + Dirt-Wall U-Bars + Approach Corbel Bracket + U-Return-Wall Cages!
      const rbAb = rbMap.abutment && rbMap.abutment.chosen;
      const abCutActive = rbAb && rbAb.pattern === "staggered_height_cutoff";
      const abCutFrac = abCutActive ? clamp(1 - Number(rbAb.cutRatio || 0.36) + 0.16, 0.50, 0.85) : 1.0;
      const diaAb = rbAb ? Number(rbAb.diaMm || 25) : 25;
      const spAbMm = rbAb && rbAb.spacingMm ? Number(rbAb.spacingMm) : 150;
      geo.abutments.forEach((abSpec, aIdx) => {
        if (!includeFullPolylines && aIdx > 0) return;
        const xa = abSpec.chainage_m;
        const sgn = abSpec.backfill_sgn; // -1 for A1, +1 for A2
        const hWAb = (abSpec.seat_width_trans_m || W) / 2;
        const hWDeck = W / 2;
        const abUOff = Number(abSpec.foundation.u_offset_m || 0);
        const maxEarthRoadFoot = Math.max(0.15, (abSpec.foundation.cap_w_long_m / 2) + sgn * abUOff - 0.090) * geo.sec_skew;
        const maxFrontRoadFoot = Math.max(0.15, (abSpec.foundation.cap_w_long_m / 2) - sgn * abUOff - 0.090) * geo.sec_skew;
        const hW = Math.min(hWAb - 0.08, (abSpec.foundation.cap_l_trans_m / 2 - 0.090) * cosSkew);
        const stemHalfRoad = (abSpec.stem_thk_m / 2 - 0.065) * geo.sec_skew;
        const zBotMat = abSpec.foundation.cap_bot_rl_m + 0.12;
        const zFndTop = abSpec.foundation.cap_top_rl_m;
        const R25 = is2502MandrelRadiusM(diaAb);
        const zAbTopFull = abSpec.z_cap_top_m - 0.08;
        // Exact tapered back-corbel soffit (`L3193` zCapMid) so Dirt-Wall legs NEVER poke below concrete!
        const zCapMid = abSpec.z_cap_bot_m + abSpec.cap_h_m * 0.48;

        if (abSpec.abutment_type === "spill") {
          // Spill-Through Abutment (`L3223-3228`): Discrete Column Vertical Cages + 135° Ties + Seat Capping Beam Cage!
          const nSpCols = Math.max(2, Math.round((2 * hWAb * geo.sec_skew) / 3.4));
          const uCol = Math.max(0.16, abSpec.stem_thk_m / 2 - 0.065);
          const vColHalf = 0.42 - 0.060;
          const uMinSpill = abUOff - (abSpec.foundation.cap_w_long_m / 2 - 0.090);
          const uMaxSpill = abUOff + (abSpec.foundation.cap_w_long_m / 2 - 0.090);
          const maxVSpill = abSpec.foundation.cap_l_trans_m / 2 - 0.090;
          for (let c = 0; c < nSpCols; c++) {
            const yc = -hWAb + 0.9 + ((2 * hWAb - 1.8) * c) / Math.max(1, nSpCols - 1);
            const vCenter = yc * geo.sec_skew;
            [[-uCol, -vColHalf], [+uCol, -vColHalf], [+uCol, +vColHalf], [-uCol, +vColHalf], [0, -vColHalf], [0, +vColHalf]].forEach(([du, dv]) => {
              const sU = du > 0 ? 1 : (du < 0 ? -1 : 0);
              const sV = dv >= 0 ? 1 : -1;
              const uFt = sU !== 0 ? clamp(du + sU * 0.42, uMinSpill, uMaxSpill) : du;
              const vFt = sU === 0 ? clamp(vCenter + dv + sV * 0.36, -maxVSpill, +maxVSpill) : (vCenter + dv);
              const uTp = sU !== 0 ? (du - sU * Math.min(0.24, uCol * 1.4)) : du;
              const vTp = sU === 0 ? (vCenter + dv - sV * Math.min(0.24, vColHalf * 1.4)) : (vCenter + dv);
              pushChanLine(abutVertBars, xa, filletPolyline3D([
                [uFt, vFt, zBotMat], [du, vCenter + dv, zBotMat], [du, vCenter + dv, zAbTopFull], [uTp, vTp, zAbTopFull],
              ], R25));
            });
            const nSpTies = includeFullPolylines ? Math.max(5, Math.round((abSpec.z_cap_bot_m - zFndTop) / 0.38)) : 2;
            for (let kt = 0; kt <= nSpTies; kt++) {
              const zt = zFndTop + 0.18 + ((abSpec.z_cap_bot_m - zFndTop - 0.32) * kt) / Math.max(1, nSpTies);
              pushChanLine(abutHorizBars, xa, makePlanarClosedStirrup135(
                -uCol, +uCol, vCenter - vColHalf, vCenter + vColHalf, 12,
                (uP, vP, wOff) => [uP, vP, zt + wOff]
              ));
            }
          }
          // Seat Capping Beam Top & Bottom Longitudinal Bars + Closed 135° Stirrups!
          [-stemHalfRoad * 0.85, 0, +stemHalfRoad * 0.85].forEach(dxC => {
            abutHorizBars.push({ applySkew: true, pts: filletPolyline3D([[xa + dxC, -hW, abSpec.z_cap_bot_m + 0.36], [xa + dxC, -hW, abSpec.z_cap_bot_m + 0.065], [xa + dxC, +hW, abSpec.z_cap_bot_m + 0.065], [xa + dxC, +hW, abSpec.z_cap_bot_m + 0.36]], R25) });
            abutHorizBars.push({ applySkew: true, pts: filletPolyline3D([[xa + dxC, -hW, zAbTopFull - 0.32], [xa + dxC, -hW, zAbTopFull], [xa + dxC, +hW, zAbTopFull], [xa + dxC, +hW, zAbTopFull - 0.32]], R25) });
          });
          const nCapStAb = includeFullPolylines ? 12 : 2;
          for (let ks = 0; ks <= nCapStAb; ks++) {
            const ys = -hW * 0.92 + ((2 * hW * 0.92) * ks) / Math.max(1, nCapStAb);
            abutHorizBars.push({
              applySkew: true,
              pts: makePlanarClosedStirrup135(xa - stemHalfRoad, xa + stemHalfRoad, abSpec.z_cap_bot_m + 0.06, zAbTopFull, 12, (xP, zP, wOff) => [xP, ys + wOff, zP]),
            });
          }
        } else {
          // Cantilever Wall & Counterfort Abutment Stem Vertical & Horizontal Cages!
          const nStemV = includeFullPolylines ? Math.max(8, Math.min(22, Math.round((W * 1000) / Math.max(420, spAbMm * 3.8)))) : 2;
          const xEarthFoot = xa + sgn * Math.min(stemHalfRoad + 0.65 * geo.sec_skew, maxEarthRoadFoot);
          const xFrontFoot = xa - sgn * Math.min(stemHalfRoad + 0.50 * geo.sec_skew, maxFrontRoadFoot);
          const xEarthTopHook = xa + sgn * stemHalfRoad - sgn * Math.min(0.32 * geo.sec_skew, stemHalfRoad * 1.5);
          const xFrontTopHook = xa - sgn * stemHalfRoad + sgn * Math.min(0.28 * geo.sec_skew, stemHalfRoad * 1.5);

          for (let k = 0; k < nStemV; k++) {
            const yk = -hW + (2 * hW * k) / Math.max(1, nStemV - 1);
            const isEarthCut = abCutActive && (k % 2 === 1);
            const zEarthTop = isEarthCut ? (zBotMat + (zAbTopFull - zBotMat) * abCutFrac) : zAbTopFull;
            // Earth-face main tension vertical bar (AB-T2 cuts off 50% straight above mid-height; full bars hook INWARD into cap!)
            abutVertBars.push({
              applySkew: true,
              pts: filletPolyline3D(
                isEarthCut
                  ? [[xEarthFoot, yk, zBotMat], [xa + sgn * stemHalfRoad, yk, zBotMat], [xa + sgn * stemHalfRoad, yk, zEarthTop]]
                  : [[xEarthFoot, yk, zBotMat], [xa + sgn * stemHalfRoad, yk, zBotMat], [xa + sgn * stemHalfRoad, yk, zAbTopFull], [xEarthTopHook, yk, zAbTopFull]],
                R25
              ),
            });
            // Front-face vertical bar (90° into toe mat + inward 90° top hook into cap)
            abutVertBars.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xFrontFoot, yk, zBotMat],
                [xa - sgn * stemHalfRoad, yk, zBotMat],
                [xa - sgn * stemHalfRoad, yk, abSpec.z_cap_top_m - 0.12],
                [xFrontTopHook, yk, abSpec.z_cap_top_m - 0.12],
              ], is2502MandrelRadiusM(20)),
            });
          }

          // Horizontal Stem Binder U-Bars on both faces
          const nStemH = includeFullPolylines ? Math.max(5, Math.min(12, Math.round(abSpec.stem_h_m / 0.45))) : 2;
          const stemHookIn = Math.min(0.22 * geo.sec_skew, stemHalfRoad * 1.4);
          for (let h = 0; h <= nStemH; h++) {
            const zh = zFndTop + 0.22 + ((abSpec.z_cap_top_m - zFndTop - 0.36) * h) / Math.max(1, nStemH);
            [-1, +1].forEach(fSgn => {
              const xf = xa + fSgn * stemHalfRoad;
              abutHorizBars.push({
                applySkew: true,
                pts: filletPolyline3D([
                  [xf - fSgn * stemHookIn, -hW, zh], [xf, -hW, zh],
                  [xf, +hW, zh], [xf - fSgn * stemHookIn, +hW, zh],
                ], is2502MandrelRadiusM(12)),
              });
            });
          }

          // Counterfort Inclined Tension Bars & Horizontal Stirrup Ties (`L3231-3245`)!
          if (abSpec.abutment_type === "counterfort") {
            const xStemBackConc = xa + sgn * (abSpec.stem_thk_m / 2) * geo.sec_skew;
            const xHeelConc = xa + sgn * (abSpec.foundation.cap_w_long_m / 2 - 0.25) * geo.sec_skew;
            if (Math.abs(xHeelConc - xStemBackConc) > 0.45) {
              const nCf = Math.max(3, Math.round(W / 2.8));
              for (let c = 0; c < nCf; c++) {
                if (!includeFullPolylines && c > 0) continue;
                const yc = -hWDeck + 0.6 + ((W - 1.2) * c) / Math.max(1, nCf - 1);
                [-0.12, +0.12].forEach(dyCf => {
                  abutVertBars.push({
                    applySkew: true,
                    pts: filletPolyline3D([
                      [xHeelConc - sgn * 0.45, yc + dyCf, zBotMat + 0.04],
                      [xHeelConc - sgn * 0.08, yc + dyCf, zFndTop + 0.28],
                      [xStemBackConc - sgn * 0.06, yc + dyCf, abSpec.z_cap_bot_m - 0.08],
                      [xa, yc + dyCf, abSpec.z_cap_bot_m - 0.08],
                    ], R25),
                  });
                });
              }
            }
          }
        }

        // Dirt-Wall Symmetric Anchored Inverted U-Bars (`Shape C` above `zCapMid`!) + Approach Corbel Bracket Loops!
        const xDwBackConc = xa + sgn * abSpec.cap_back_proj_m * geo.sec_skew;
        const xDwFrontConc = xDwBackConc - sgn * abSpec.dirt_wall_thk_m * geo.sec_skew;
        const xDwB = xDwBackConc - sgn * 0.055 * geo.sec_skew;
        const xDwF = xDwFrontConc + sgn * 0.055 * geo.sec_skew;
        const zDwAnc = zCapMid + 0.075;
        const nDwV = includeFullPolylines ? Math.max(5, Math.min(12, Math.round(W / 0.85))) : 2;
        for (let kd = 0; kd < nDwV; kd++) {
          const yd = -hW + (2 * hW * kd) / Math.max(1, nDwV - 1);
          // Symmetric Dirt-Wall U-Bar: BOTH legs anchor forward (-sgn) into the thick seat cap above zCapMid (zero bottom protrusion!)
          abutVertBars.push({
            applySkew: true,
            pts: filletPolyline3D([
              [xDwF - sgn * 0.28 * geo.sec_skew, yd, zDwAnc + 0.02],
              [xDwF, yd, zDwAnc + 0.02],
              [xDwF, yd, abSpec.frl_m - 0.055],
              [xDwB, yd, abSpec.frl_m - 0.055],
              [xDwB, yd, zDwAnc],
              [xDwB - sgn * 0.32 * geo.sec_skew, yd, zDwAnc],
            ], is2502MandrelRadiusM(16)),
          });
          // Approach-Slab Corbel Bracket Closed Loop Bar (`L3209-3215`, `SH05 View 2`!)
          if (Math.abs(yd) <= hWDeck - 0.08) {
            const xBrkTip = xDwBackConc + sgn * (0.32 - 0.05) * geo.sec_skew;
            const zBrkTop = abSpec.frl_m - abSpec.approach_slab_thk_m - 0.045;
            abutVertBars.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xDwF + sgn * 0.02, yd, zBrkTop],
                [xBrkTip, yd, zBrkTop],
                [xBrkTip, yd, abSpec.frl_m - 0.42 + 0.055],
                [xDwBackConc - sgn * 0.04, yd, abSpec.frl_m - 0.72 + 0.065],
                [xDwF + sgn * 0.02, yd, abSpec.frl_m - 0.72 + 0.065],
              ], is2502MandrelRadiusM(16)),
            });
          }
        }
        // Horizontal longitudinal bars on both faces of Dirt-Wall
        [0.28, 0.62, 0.88].forEach(fDw => {
          const zDwH = abSpec.z_cap_top_m + fDw * Math.max(0.4, abSpec.frl_m - abSpec.z_cap_top_m - 0.08);
          [xDwF + sgn * 0.015, xDwB - sgn * 0.015].forEach(xFace => {
            abutHorizBars.push({ applySkew: true, pts: [[xFace, -hW, zDwH], [xFace, +hW, zDwH]] });
          });
        });

        // Cantilever U-Return-Wall Double-Face Vertical Hairpins + Interlocking 90° Corner Horizontal L-Bars (`L3248-3260`, `SH05 View 5`)!
        const rwThk = abSpec.return_wall_thk_m;
        const rwCov = 0.050;
        const zRwTopBar = abSpec.frl_m + geo.deck.crash_barrier_h_m * 0.85 - 0.065;
        const zRwBotInner = Math.max(zFndTop, abSpec.gl_m - 1.1);
        const zRwBotOuter = Math.max(zRwBotInner, abSpec.gl_m - 0.7);
        [-1, +1].forEach(side => {
          const yOutBar = side * (hWDeck - rwCov);
          const yInBar = side * (hWDeck - rwThk + rwCov);
          const nRw = includeFullPolylines ? Math.max(5, Math.min(10, Math.round(abSpec.return_wall_len_m / 0.65))) : 2;
          for (let r = 1; r <= nRw; r++) {
            const fracR = ((abSpec.return_wall_len_m - 0.16) * r) / (nRw * Math.max(0.5, abSpec.return_wall_len_m));
            const xRw = xDwBackConc + sgn * abSpec.return_wall_len_m * fracR;
            const zRwBotHere = zRwBotInner + fracR * (zRwBotOuter - zRwBotInner) + 0.075;
            // Double-face vertical U-hairpin strictly inside Return-Wall concrete thickness [yInBar .. yOutBar]!
            abutHorizBars.push({
              applySkew: true,
              pts: filletPolyline3D([
                [xRw - sgn * 0.22, yOutBar, zRwBotHere],
                [xRw, yOutBar, zRwBotHere],
                [xRw, yOutBar, zRwTopBar],
                [xRw, yInBar, zRwTopBar],
                [xRw, yInBar, zRwBotHere + 0.02],
                [xRw - sgn * 0.22, yInBar, zRwBotHere + 0.02],
              ], is2502MandrelRadiusM(16)),
            });
          }
          // Horizontal Interlocking 90° Corner L-Bars tying both faces of Return Wall into Dirt-Wall (above zCapMid) or Abutment Stem (below zCapMid)!
          const nRwH = includeFullPolylines ? 5 : 2;
          const xRwTip = xDwBackConc + sgn * (abSpec.return_wall_len_m - 0.08);
          for (let kh = 0; kh < nRwH; kh++) {
            const zRh = (zRwBotOuter + 0.18) + ((zRwTopBar - zRwBotOuter - 0.26) * kh) / Math.max(1, nRwH - 1);
            if (abSpec.abutment_type === "spill" && zRh < zCapMid + 0.06) continue;
            const inUpperCapOrDw = zRh >= zCapMid + 0.06;
            [yOutBar, yInBar].forEach((yFace, fi) => {
              const yHookEnd = side * Math.max(0.2, Math.abs(yFace) - 0.65);
              const xBend = inUpperCapOrDw
                ? (fi === 0 ? (xDwBackConc - sgn * 0.065 * geo.sec_skew) : (xDwFrontConc + sgn * 0.065 * geo.sec_skew))
                : (fi === 0 ? (xa + sgn * stemHalfRoad) : (xa + sgn * Math.max(0, stemHalfRoad - 0.16 * geo.sec_skew)));
              abutHorizBars.push({
                applySkew: true,
                pts: filletPolyline3D([
                  [xRwTip, yFace, zRh],
                  [xBend, yFace, zRh],
                  [xBend, yHookEnd, zRh],
                ], is2502MandrelRadiusM(12)),
              });
            });
          }
        });

        addFoundationRebar(xa, abSpec.foundation, { isAbut: true, stemHalfU: (abSpec.stem_thk_m || 1.0) / 2, stemHalfV: hWAb * geo.sec_skew });
      });

      if (!syncedBySpray.has("pier_cap")) {
        if (pierCapBars.length) {
          registerBarGroup({ component: "pier_cap", description: "Pier Cap / Cross-Beam Top & Tapered Bottom Bars (IS:2502 90° U-Bars)", is2502_shape: "Shape-C / Shape-A", role: "main", dia_mm: 25, spacing_mm: 150, total_bars: geo.piers.length * 16, cover_mm: 50, hook_angle_deg: 90, segment_dims_mm: { B: Math.round(W * 1000) } }, pierCapBars);
        }
        if (pierCapStirrups.length) {
          registerBarGroup({ component: "pier_cap", description: "Pier Cap / Cross-Beam Closed Shear Stirrups (135° Inward Seismic Hooks)", is2502_shape: "Shape-E (135° Seismic Stirrup)", role: "stirrup", dia_mm: 12, spacing_mm: 150, total_bars: geo.piers.length * 28, cover_mm: 50, hook_angle_deg: 135, segment_dims_mm: { Hook135: 120 } }, pierCapStirrups);
        }
      }
      if (!syncedBySpray.has("pier_stem")) {
        if (pierVertBars.length) {
          registerBarGroup({ component: "pier_column", description: "Pier / Pylon Vertical Main Bars (90° Starter L-Bends & Inward Cap Hooks)", is2502_shape: "Shape-C (Inward Top Hook + Footing Starter)", role: "sub", dia_mm: 25, spacing_mm: null, total_bars: geo.piers.length * 24, cover_mm: 75, hook_angle_deg: 90, segment_dims_mm: { A: 420, B: Math.round(((geo.piers[0] && geo.piers[0].shaft_h_m) || 6) * 1000 + 1800), C: 320 } }, pierVertBars);
        }
        if (pierSpirals.length) {
          registerBarGroup({ component: "pier_column", description: "Pier Helical Confinement Spiral / Closed Seismic Ties (135° Core Hooks)", is2502_shape: "Helix-135° / Shape-E", role: "stirrup", dia_mm: 16, spacing_mm: 150, total_bars: geo.piers.length * 2, cover_mm: 60, hook_angle_deg: 135, segment_dims_mm: { Pitch: 150, Hook135: 160 } }, pierSpirals);
        }
      }
      if (!syncedBySpray.has("abutment")) {
        if (abutVertBars.length) {
          registerBarGroup({ component: "abutment_stem", description: "Abutment Stem Inward-Hooked L-Bars, Dirt-Wall U-Bars & Return-Wall Cages", is2502_shape: "Shape-B / Shape-C (Inward 90° Hooks)", role: "sub", dia_mm: 25, spacing_mm: 150, total_bars: Math.round((W * 1000) / 150) * 6, cover_mm: 75, hook_angle_deg: 90, segment_dims_mm: { A: 650, B: Math.round(((geo.abutments[0] && geo.abutments[0].stem_h_m) || 6) * 1000 + 1600), C: 280 } }, abutVertBars.concat(abutHorizBars));
        }
      }
      if (!syncedBySpray.has("foundation")) {
        if (fndMatBars.length) {
          registerBarGroup({ component: "pile_cap_footing", description: "2-Way Top & Bottom Pile-Cap / Footing U-Bar Mats (90° Edge Legs)", is2502_shape: "Shape-C (U-Bar 90°)", role: "sub", dia_mm: 25, spacing_mm: 150, total_bars: (geo.piers.length + geo.abutments.length) * 48, cover_mm: 75, hook_angle_deg: 90, segment_dims_mm: { A: 500, B: Math.round(W * 1000), C: 500 } }, fndMatBars);
        }
        if (pileVertBars.length) {
          registerBarGroup({ component: "pile_well", description: "Bored Pile / Well Straight Longitudinal Bars (Inward 90° Cap Anchorage)", is2502_shape: "Shape-B (Inward 90° Cap Hook)", role: "sub", dia_mm: 25, spacing_mm: null, total_bars: (geo.piers.length + geo.abutments.length) * 6 * 10, cover_mm: 75, hook_angle_deg: 90, segment_dims_mm: { A: 300 } }, pileVertBars);
        }
        if (pileSpirals.length) {
          registerBarGroup({ component: "pile_well", description: "Bored Pile / Well Helical Confinement Spirals (135° Inward End Hooks)", is2502_shape: "Helix-135° (IS:2502)", role: "stirrup", dia_mm: 12, spacing_mm: 150, total_bars: (geo.piers.length + geo.abutments.length) * 6, cover_mm: 63, hook_angle_deg: 135, segment_dims_mm: { Hook135: 120 } }, pileSpirals);
        }
      }
    }

    // -----------------------------------------------------------------------
    // 1:1 STUDIO-TO-MAIN-3D BRIDGE CUSTOM TEMPLATE INSTANCING (`customGroups3D`)
    // Maps any AI-created / Default custom 3D bar groups (`polylines_norm_3d`)
    // onto EVERY span, pier, pier cap, abutment, and foundation of the bridge!
    // -----------------------------------------------------------------------
    if (includeFullPolylines) {
      const compKeysToProject = ["deck_slab", "rcc_girder", "box_culvert", "pier_cap", "pier_stem", "foundation", "abutment"];
      compKeysToProject.forEach(ck => {
        if (syncedBySpray.has(ck)) return;
        const spec = getTplStudioSpec(ck);
        if (!spec || !spec.custom3d || !spec.custom3d.length) return;
        // Never double-project legacy customGroups3D when modern constant-gap sprayGroups exist!
        if (spec.customSpray && spec.customSpray.length) return;
        const stComp = String(spec.tpl.studioComp || (spec.st && spec.st.activeComp) || "");

        spec.custom3d.forEach(cg => {
          const normPolys = Array.isArray(cg.polylines_norm_3d) && cg.polylines_norm_3d.length
            ? cg.polylines_norm_3d
            : [];
          if (!normPolys.length) return;
          // Guard against legacy pre-v5.7 localStorage slice(0,18) half-span/half-width truncated arrays
          if (normPolys.length >= 12) {
            let minUx = 9, maxUx = -9, minUy = 9, maxUy = -9;
            for (const np of normPolys) {
              for (const pt of np) {
                if (pt[0] < minUx) minUx = pt[0];
                if (pt[0] > maxUx) maxUx = pt[0];
                if (pt[1] < minUy) minUy = pt[1];
                if (pt[1] > maxUy) maxUy = pt[1];
              }
            }
            if ((minUy < -0.35 && maxUy < 0.15) || (minUx < -0.35 && maxUx < 0.15)) return;
          }
          const mappedList = [];

          if ((ck === "rcc_girder" || ck === "deck_slab") && geo.bridge_type !== "boxb") {
            const isDeckOnlyOnGirder = ck === "deck_slab" && geo.bridge_type !== "slab";
            geo.spans.forEach(spn => {
              const xMidS = 0.5 * (spn.x_girder_start_m + spn.x_girder_end_m);
              const LgS = Math.max(2.0, spn.L_girder_m - 0.16);
              const DS = spn.D_total_m;
              const frlMid = 0.5 * (spn.frl_start_m + spn.frl_end_m);
              const zBotZone = isDeckOnlyOnGirder ? (frlMid - wcThk - ds) : (frlMid - DS);
              const dZone = isDeckOnlyOnGirder ? Math.max(0.16, ds) : Math.max(0.20, DS - wcThk);
              normPolys.forEach(np => {
                mappedList.push({
                  applySkew: true,
                  pts: np.map(([ux, uy, uz]) => {
                    const xCh = xMidS + clamp(uy, -0.49, 0.49) * LgS;
                    const yTr = clamp(ux, -0.48, 0.48) * W;
                    const zRl = zBotZone + clamp(uz, 0.06, 0.94) * dZone;
                    return [xCh, yTr, zRl];
                  }),
                });
              });
            });
          } else if (ck === "box_culvert" && geo.bridge_type === "boxb" && geo.box_culvert_spec) {
            const bc = geo.box_culvert_spec;
            const xMidB = geo.x0_chainage_m + 0.5 * geo.total_length_m;
            const zTopB = geo.spans[0].frl_start_m - bc.cover_m - (bc.cover_m < 0.05 ? wcThk : 0);
            const hTotB = bc.ts_m + bc.Hc_m + bc.tb_m;
            const zBotB = zTopB - hTotB;
            normPolys.forEach(np => {
              mappedList.push({
                applySkew: true,
                pts: np.map(([ux, uy, uz]) => [
                  xMidB + clamp(ux, -0.48, 0.48) * geo.total_length_m,
                  clamp(uy, -0.48, 0.48) * W,
                  zBotB + clamp(uz, 0.03, 0.97) * hTotB,
                ]),
              });
            });
          } else if (ck === "pier_stem" && geo.piers.length) {
            geo.piers.forEach(pr => {
              const xp = pr.chainage_m;
              const zBase = pr.foundation.cap_top_rl_m;
              const hSh = Math.max(1.2, (pr.z_cap_bot_m || (zBase + pr.shaft_h_m)) - zBase);
              if (pr.pier_type === "wall" || pr.pier_type === "hammer") {
                const wU = Math.max(0.6, pr.col_dia_m - 0.10);
                const wV = Math.max(1.4, (pr.wall_len_skew_m || pr.wall_len_trans_m * geo.sec_skew) - 0.16);
                normPolys.forEach(np => {
                  pushChanLine(
                    mappedList,
                    xp,
                    np.map(([ux, uy, uz]) => [
                      clamp(uy, -0.46, 0.46) * wU,
                      clamp(ux, -0.46, 0.46) * wV,
                      zBase + clamp(uz, 0.02, 0.98) * hSh,
                    ])
                  );
                });
              } else {
                const dCol = Math.max(0.7, pr.col_dia_m - 0.08);
                pr.col_y_m.forEach(yc => {
                  const vCol = yc * geo.sec_skew;
                  normPolys.forEach(np => {
                    pushChanLine(
                      mappedList,
                      xp,
                      np.map(([ux, uy, uz]) => [
                        clamp(ux, -0.45, 0.45) * dCol,
                        vCol + clamp(uy, -0.45, 0.45) * dCol,
                        zBase + clamp(uz, 0.02, 0.98) * hSh,
                      ])
                    );
                  });
                });
              }
            });
          } else if (ck === "pier_cap" && geo.piers.length && stComp === "pier_cap") {
            geo.piers.forEach(pr => {
              const xp = pr.chainage_m;
              const lCap = Math.max(2.0, (pr.cap_l_skew_m || pr.cap_l_trans_m * geo.sec_skew) - 0.14);
              const wCap = Math.max(1.0, pr.cap_w_long_m - 0.14);
              const hCap = Math.max(0.6, pr.cap_h_m);
              normPolys.forEach(np => {
                pushChanLine(
                  mappedList,
                  xp,
                  np.map(([ux, uy, uz]) => [
                    clamp(uy, -0.46, 0.46) * wCap,
                    clamp(ux, -0.46, 0.46) * lCap,
                    pr.z_cap_bot_m + clamp(uz, 0.06, 0.94) * hCap,
                  ])
                );
              });
            });
          } else if (ck === "foundation") {
            const allFnds = [
              ...geo.piers.map(pr => ({ x: pr.chainage_m, f: pr.foundation })),
              ...geo.abutments.map(ab => ({ x: ab.chainage_m, f: ab.foundation })),
            ];
            allFnds.forEach(({ x, f }) => {
              if (!f) return;
              const wF = Math.max(1.4, f.cap_w_long_m - 0.15);
              const lF = Math.max(2.0, f.cap_l_trans_m - 0.15);
              const hF = Math.max(0.6, f.cap_h_m);
              normPolys.forEach(np => {
                pushChanLine(
                  mappedList,
                  x,
                  np.map(([ux, uy, uz]) => [
                    clamp(ux, -0.47, 0.47) * wF,
                    clamp(uy, -0.47, 0.47) * lF,
                    uz < 0
                      ? Math.max(f.toe_rl_m + 0.15, f.cap_bot_rl_m + uz * hF)
                      : (f.cap_bot_rl_m + clamp(uz, 0.05, 0.95) * hF),
                  ])
                );
              });
            });
          } else if (ck === "abutment" && geo.abutments.length) {
            geo.abutments.forEach(abSpec => {
              const xa = abSpec.chainage_m;
              const sgn = abSpec.backfill_sgn;
              const zBaseA = abSpec.foundation.cap_top_rl_m;
              const hAb = Math.max(1.5, abSpec.z_cap_top_m - zBaseA);
              const tAb = Math.max(0.5, abSpec.stem_thk_m * geo.sec_skew);
              normPolys.forEach(np => {
                mappedList.push({
                  applySkew: true,
                  pts: np.map(([ux, uy, uz]) => [
                    xa - sgn * clamp(ux, -0.45, 0.45) * tAb,
                    clamp(uy, -0.48, 0.48) * W,
                    zBaseA + clamp(uz, 0.03, 0.96) * hAb,
                  ]),
                });
              });
            });
          }

          if (mappedList.length) {
            registerBarGroup(
              {
                component: ck,
                description: `[${spec.tpl.name}] ${cg.desc || cg.mark || "Custom Template Rebar"}`,
                is2502_shape: cg.shape || "51 (Custom 3D)",
                role: cg.role === "main" ? "main" : "stirrup",
                dia_mm: Number(cg.dia_mm || 16),
                spacing_mm: Number(cg.spacing_mm || 150),
                total_bars: Math.max(1, Number(cg.count || mappedList.length)),
                cover_mm: Number((spec.st && spec.st.cover) || 50),
                hook_angle_deg: 135,
              },
              mappedList
            );
          }
        });
      });
    }

    const totalWeightKg = Math.round(barGroups.reduce((s, g) => s + (g.total_weight_kg || 0), 0));
    // K-258: Publish live evaluated 3D BBS weights per bridge component onto window.DL_LIVE_3D_BBS_KG (pure, non-throwing)
    try {
      if (typeof window !== "undefined") {
        const compKg = {};
        for (let bi = 0; bi < barGroups.length; bi++) {
          const bg = barGroups[bi];
          if (!bg) continue;
          const ck = String(bg.component || bg.bucket || "other");
          compKg[ck] = Math.round(((compKg[ck] || 0) + Number(bg.total_weight_kg || 0)) * 10) / 10;
        }
        const pLiveBbs = (typeof P !== "undefined" && P) ? P : (window.P || {});
        const liveBbsSig = [
          String(geo.bridge_type || pLiveBbs.type || ""),
          Number(geo.total_length_m || pLiveBbs.total || pLiveBbs.L || 0),
          Number(geo.num_spans || pLiveBbs.spans || pLiveBbs.nSp || 1),
          Number((geo.deck && geo.deck.overall_width_m) || pLiveBbs.W || 0),
          String(pLiveBbs.spanMode || ""),
        ].join("|");
        window.DL_LIVE_3D_BBS_KG = {
          sig: liveBbsSig,
          updatedAt: Date.now(),
          components: compKg,
          total_kg: totalWeightKg,
        };
        if (typeof window.dispatchEvent === "function" && typeof CustomEvent === "function") {
          window.dispatchEvent(new CustomEvent("dl-live-3d-bbs-updated", { detail: window.DL_LIVE_3D_BBS_KG }));
        }
      }
    } catch (_) {}
    return {
      standard: "IS:2502-1963 / SP:34 / IRC:112-2020",
      render_mode: "3D_VECTOR_POLYLINES_ZERO_SOLIDS",
      rebar_grade: geo.materials.rebar_grade,
      gad_projection_ready: true,
      supported_projections: ["Elevation_XZ", "CrossSection_YZ", "Plan_XY", "BBS_IS2502_ShapeSchedule"],
      total_bar_marks: barGroups.length,
      estimated_bbs_weight_kg: totalWeightKg,
      synced_templates: syncedTemplates,
      bar_groups: barGroups,
      _lines_by_role: includeFullPolylines ? linesByRole : undefined,
    };
  }

  // =========================================================================
  // 4. THREE.JS 1:1 SOLID PARAMETRIC MESH & VECTOR LINE-REBAR SCENE BUILDER
  // =========================================================================
  function buildThreeSceneFromGeo(geo) {
    const THREE = window.THREE;
    if (!THREE || !state3d.scene) return;

    const disposeTree = grp => {
      if (!grp) return;
      grp.traverse(obj => {
        if (obj.geometry) obj.geometry.dispose();
      });
      while (grp.children.length) grp.remove(grp.children[0]);
    };
    disposeTree(state3d.bridgeGroup);
    disposeTree(state3d.siteGroup);
    disposeTree(state3d.rebarGroup);
    disposeTree(state3d.edgeGroup);
    state3d.labelsData = [];

    const xMid = geo.x_mid_m;
    const zRef = geo.spans[0].frl_start_m - 2.0;
    const skewRadScene = ((geo.skew_deg || 0) * PI) / 180;
    const cosSkew = Math.cos(skewRadScene);
    const sinSkew = Math.sin(skewRadScene);
    const secSkew = 1 / Math.max(0.5, cosSkew);
    const tanSkew = geo.tan_skew;
    const curveR = geo.curve_radius_m;

    // Auto-scale camera near/far planes & reference grid for ALL bridge sizes (6m box culvert to 1500m suspension!)
    if (state3d.camera) {
      state3d.camera.near = geo.total_length_m > 320 ? 1.2 : 0.22;
      state3d.camera.far = Math.max(3500, geo.total_length_m * 8.5);
      state3d.camera.updateProjectionMatrix();
    }

    function mapPt(xCh, yTrans, zRl, applySkew) {
      const dxSkew = applySkew ? yTrans * tanSkew : 0;
      const uLong = (xCh + dxSkew) - xMid;
      const yUp = zRl - zRef;
      if (curveR > 25) {
        const ang = uLong / curveR;
        const rad = curveR - yTrans;
        return new THREE.Vector3(rad * Math.sin(ang), yUp, curveR - rad * Math.cos(ang));
      }
      return new THREE.Vector3(uLong, yUp, -yTrans);
    }

    function mapChannelPt(x0, uNorm, vFlow, zRl) {
      const xEng = x0 + uNorm * cosSkew + vFlow * sinSkew;
      const yEng = -uNorm * sinSkew + vFlow * cosSkew;
      return mapPt(xEng, yEng, zRl, false);
    }

    const clipArr = state3d.clipAxis !== "none" && state3d.clipPlane ? [state3d.clipPlane] : [];
    const concOpacity = state3d.showRebar ? 0.19 : (state3d.xray ? 0.88 : 1.0);
    const deckOpacity = state3d.showRebar ? 0.15 : (state3d.xray ? 0.28 : 1.0);

    const mats = {
      deckConc: new THREE.MeshStandardMaterial({
        color: 0xdbe2ea, roughness: 0.68, metalness: 0.06,
        transparent: deckOpacity < 0.99, opacity: deckOpacity, depthWrite: deckOpacity > 0.5,
        clippingPlanes: clipArr, side: THREE.DoubleSide,
      }),
      wearCoat: new THREE.MeshStandardMaterial({
        color: 0x262d38, roughness: 0.85, metalness: 0.04,
        transparent: deckOpacity < 0.99, opacity: deckOpacity, depthWrite: deckOpacity > 0.5,
        clippingPlanes: clipArr,
      }),
      laneMark: new THREE.MeshBasicMaterial({
        color: 0xf8fafc, transparent: deckOpacity < 0.99, opacity: deckOpacity, clippingPlanes: clipArr,
      }),
      barrierConc: new THREE.MeshStandardMaterial({
        color: 0xe2e8f0, roughness: 0.62, metalness: 0.05,
        transparent: deckOpacity < 0.99, opacity: Math.min(1, deckOpacity + 0.10), depthWrite: deckOpacity > 0.5,
        clippingPlanes: clipArr,
      }),
      girderConc: new THREE.MeshStandardMaterial({
        color: 0xc8d3df, roughness: 0.62, metalness: 0.08,
        transparent: concOpacity < 0.99, opacity: concOpacity, depthWrite: concOpacity > 0.5,
        clippingPlanes: clipArr, side: THREE.DoubleSide,
      }),
      xgConc: new THREE.MeshStandardMaterial({
        color: 0xbac7d6, roughness: 0.66, metalness: 0.07,
        transparent: concOpacity < 0.99, opacity: concOpacity, depthWrite: concOpacity > 0.5,
        clippingPlanes: clipArr, side: THREE.DoubleSide,
      }),
      steelBlue: new THREE.MeshStandardMaterial({
        color: 0x24588a, roughness: 0.36, metalness: 0.58,
        transparent: concOpacity < 0.99, opacity: Math.max(0.28, concOpacity), depthWrite: concOpacity > 0.5,
        clippingPlanes: clipArr, side: THREE.DoubleSide,
      }),
      steelBrace: new THREE.MeshStandardMaterial({
        color: 0x336699, roughness: 0.42, metalness: 0.52,
        transparent: concOpacity < 0.99, opacity: Math.max(0.32, concOpacity), depthWrite: concOpacity > 0.5,
        clippingPlanes: clipArr, side: THREE.DoubleSide,
      }),
      cableGold: new THREE.MeshStandardMaterial({
        color: 0xd97706, roughness: 0.28, metalness: 0.68, clippingPlanes: clipArr,
      }),
      cableLine: new THREE.LineBasicMaterial({
        color: 0xb45309, clippingPlanes: clipArr,
      }),
      subConc: new THREE.MeshStandardMaterial({
        color: 0xcbd5e1, roughness: 0.70, metalness: 0.05,
        transparent: concOpacity < 0.99, opacity: concOpacity, depthWrite: concOpacity > 0.5,
        clippingPlanes: clipArr, side: THREE.DoubleSide,
      }),
      fndConc: new THREE.MeshStandardMaterial({
        color: 0xb6c2cf, roughness: 0.76, metalness: 0.04,
        transparent: concOpacity < 0.99, opacity: concOpacity, depthWrite: concOpacity > 0.5,
        clippingPlanes: clipArr,
      }),
      pccMat: new THREE.MeshStandardMaterial({
        color: 0x94a3b8, roughness: 0.88, metalness: 0.02,
        transparent: concOpacity < 0.99, opacity: Math.max(0.30, concOpacity), depthWrite: concOpacity > 0.5,
        clippingPlanes: clipArr,
      }),
      pedestal: new THREE.MeshStandardMaterial({
        color: 0xe5ebf2, roughness: 0.55, metalness: 0.05, clippingPlanes: clipArr,
      }),
      neoprene: new THREE.MeshStandardMaterial({
        color: 0x18181b, roughness: 0.45, metalness: 0.32, clippingPlanes: clipArr,
      }),
      jackPad: new THREE.MeshStandardMaterial({
        color: 0xd97706, roughness: 0.45, metalness: 0.25, clippingPlanes: clipArr,
      }),
      edgeLine: new THREE.LineBasicMaterial({
        color: 0x1e293b, transparent: true, opacity: state3d.showRebar ? 0.14 : 0.30, clippingPlanes: clipArr,
      }),
      // CRISP VECTOR LINE-REBAR MATERIALS (0 SOLID TUBES!)
      lineRebarMain: new THREE.LineBasicMaterial({ color: 0xdc2626, clippingPlanes: clipArr }),
      lineRebarStir: new THREE.LineBasicMaterial({ color: 0x0284c7, clippingPlanes: clipArr }),
      lineRebarSub: new THREE.LineBasicMaterial({ color: 0x15803d, clippingPlanes: clipArr }),
      lineRebarDist: new THREE.LineBasicMaterial({ color: 0x7c3aed, clippingPlanes: clipArr }),
      lineRebarTendon: new THREE.LineBasicMaterial({ color: 0xd946ef, clippingPlanes: clipArr }),
    };

    let activeCompTag = "girder";
    function addSolid(geom, mat, group, addEdge) {
      const targetGrp = group || state3d.bridgeGroup;
      const m = new THREE.Mesh(geom, mat);
      m.castShadow = false;
      m.receiveShadow = false;
      if (targetGrp === state3d.bridgeGroup) {
        m.userData.compKey = activeCompTag;
        m.visible = state3d.compVis[activeCompTag] !== false;
      }
      targetGrp.add(m);
      if (addEdge !== false && state3d.showEdges) {
        const eg = new THREE.EdgesGeometry(geom, 24);
        const el = new THREE.LineSegments(eg, mats.edgeLine);
        if (targetGrp === state3d.bridgeGroup) {
          el.userData.compKey = activeCompTag;
          el.visible = m.visible;
        }
        state3d.edgeGroup.add(el);
      }
      return m;
    }

    function buildLoftedSolid(xStations, ringFn, applySkew, holesFn) {
      const nSt = xStations.length;
      const outerRings3 = xStations.map((xCh, si) => ringFn(xCh, si).map(([yT, zR]) => mapPt(xCh, yT, zR, applySkew)));
      const holeRings3PerSt = holesFn
        ? xStations.map((xCh, si) => (holesFn(xCh, si) || []).map(hr => hr.map(([yT, zR]) => mapPt(xCh, yT, zR, applySkew))))
        : xStations.map(() => []);

      const nOuter = outerRings3[0].length;
      const holeLens = holeRings3PerSt[0].map(hr => hr.length);
      const stride = nOuter + holeLens.reduce((a, b) => a + b, 0);
      const pos = [], idx = [];

      for (let si = 0; si < nSt; si++) {
        for (let pi = 0; pi < nOuter; pi++) {
          const v = outerRings3[si][pi];
          pos.push(v.x, v.y, v.z);
        }
        holeRings3PerSt[si].forEach(hr => {
          for (let hi = 0; hi < hr.length; hi++) {
            pos.push(hr[hi].x, hr[hi].y, hr[hi].z);
          }
        });
      }

      const connectRing = (ringOffset, ringLen, flipSide) => {
        for (let si = 0; si < nSt - 1; si++) {
          const a0 = si * stride + ringOffset;
          const b0 = (si + 1) * stride + ringOffset;
          for (let pi = 0; pi < ringLen; pi++) {
            const pn = (pi + 1) % ringLen;
            if (!flipSide) {
              idx.push(a0 + pi, b0 + pi, b0 + pn, a0 + pi, b0 + pn, a0 + pn);
            } else {
              idx.push(a0 + pi, b0 + pn, b0 + pi, a0 + pi, a0 + pn, b0 + pn);
            }
          }
        }
      };

      connectRing(0, nOuter, false);
      let hOff = nOuter;
      holeLens.forEach(hLen => {
        connectRing(hOff, hLen, true);
        hOff += hLen;
      });

      [0, nSt - 1].forEach((si, endFlag) => {
        const ring2 = ringFn(xStations[si], si);
        const contour = ring2.map(([yT, zR]) => new THREE.Vector2(yT, zR));
        const holes2 = holesFn ? (holesFn(xStations[si], si) || []).map(hr => hr.map(([yT, zR]) => new THREE.Vector2(yT, zR))) : [];
        const tris = THREE.ShapeUtils.triangulateShape(contour, holes2);
        const base = si * stride;
        tris.forEach(t => {
          if (endFlag === 0) idx.push(base + t[0], base + t[2], base + t[1]);
          else idx.push(base + t[0], base + t[1], base + t[2]);
        });
      });

      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      return g;
    }

    function addSkewBox(x0, x1, y0, y1, z0, z1, mat, applySkew, group) {
      const g = buildLoftedSolid([x0, x1], () => [
        [y0, z0], [y1, z0], [y1, z1], [y0, z1],
      ], applySkew !== false);
      return addSolid(g, mat, group);
    }

    // Arbitrary 3D rectangular structural member from engineering pA [x,y,z] to pB [x,y,z] with cross-section width bY & height bZ!
    function addMemberBeam3D(pA, pB, bW, bH, mat, applySkew, addEdge) {
      const vA = mapPt(pA[0], pA[1], pA[2], applySkew !== false);
      const vB = mapPt(pB[0], pB[1], pB[2], applySkew !== false);
      const dir = new THREE.Vector3().subVectors(vB, vA);
      const len = dir.length();
      if (len < 0.02) return null;
      const geom = new THREE.BoxGeometry(bW, len, bH);
      const mid = new THREE.Vector3().addVectors(vA, vB).multiplyScalar(0.5);
      const quat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize());
      geom.applyQuaternion(quat);
      geom.translate(mid.x, mid.y, mid.z);
      return addSolid(geom, mat, state3d.bridgeGroup, addEdge);
    }

    // Crisp structural stay/hanger cable (thin cylinder + sharp centerline so stays stay visible even at 1200m camera distance!)
    function addCable3D(pA, pB, radiusM, applySkew) {
      const vA = mapPt(pA[0], pA[1], pA[2], applySkew !== false);
      const vB = mapPt(pB[0], pB[1], pB[2], applySkew !== false);
      const dir = new THREE.Vector3().subVectors(vB, vA);
      const len = dir.length();
      if (len < 0.05) return;
      const cg = new THREE.CylinderGeometry(radiusM, radiusM, len, 8);
      const mid = new THREE.Vector3().addVectors(vA, vB).multiplyScalar(0.5);
      const quat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
      cg.applyQuaternion(quat);
      cg.translate(mid.x, mid.y, mid.z);
      const mesh = new THREE.Mesh(cg, mats.cableGold);
      state3d.bridgeGroup.add(mesh);
      const lg = new THREE.BufferGeometry().setFromPoints([vA, vB]);
      state3d.bridgeGroup.add(new THREE.Line(lg, mats.cableLine));
    }

    const W = geo.deck.overall_width_m;
    const Wc = geo.deck.carriageway_width_m;
    const ds = geo.deck.slab_thk_m;
    const wcThk = geo.deck.wearing_coat_m;
    const cbW = geo.deck.crash_barrier_w_m;
    const cbH = geo.deck.crash_barrier_h_m;
    const tb = geo.tbeam_girder;
    const shp = Object.assign(
      {
        footing_profile: "sloped",
        footing_abut_symmetry: "asymmetric",
        footing_edge_ratio: 0.50,
        abut_cap_profile: "curved",
        abut_cap_front_proj_mm: 350,
        abut_seismic_stoppers: true,
        abut_approach_corbel: true,
        return_wall_bottom: "sloped",
        return_wall_section: "tapered",
        pier_cap_profile: "curved",
        pier_wall_cutwater: "semicircular",
        pier_col_collar: true,
        bearing_style: "auto",
        pedestal_chamfer: true,
        psc_girder_profile: "3zone",
        deck_overhang_profile: "tapered_camber",
        deck_camber_type: "two_way",
        deck_camber_pct: 2.5,
        end_diaph_jack_pads: true,
        box_culvert_haunches: true,
      },
      geo.component_shapes || {},
      (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") ? window.DLComponentShapes.get() : {}
    );
    const maxSpanL = geo.spans.reduce((mx, s) => Math.max(mx, s.L_c2c_m || 0), 0);
    const deckCamberType = shp.deck_camber_type || "two_way";
    const useCamberGlobal = shp.deck_overhang_profile !== "flat_uniform";
    const deckCamberSlope = useCamberGlobal ? clamp(Number(shp.deck_camber_pct || 2.5), 1.5, 4.0) / 100.0 : 0.0;
    const gYMinAll = (tb.girder_y_m && tb.girder_y_m.length) ? Math.min(...tb.girder_y_m) : -(W * 0.35);
    const gYMaxAll = (tb.girder_y_m && tb.girder_y_m.length) ? Math.max(...tb.girder_y_m) : +(W * 0.35);
    const deckCrossfallOff = y => {
      if (deckCamberType === "one_way_left") return deckCamberSlope * (y - gYMinAll);
      if (deckCamberType === "one_way_right") return deckCamberSlope * (gYMaxAll - y);
      return -deckCamberSlope * (Wc / 2) * Math.min(1, Math.abs(y) / Math.max(0.5, W / 2));
    };
    const girderOneWayLift = yg => {
      if (deckCamberType === "one_way_left") return Math.max(0, deckCamberSlope * (yg - gYMinAll));
      if (deckCamberType === "one_way_right") return Math.max(0, deckCamberSlope * (gYMaxAll - yg));
      return 0.0;
    };

    // -----------------------------------------------------------------------
    // A. SUPERSTRUCTURE PER SPAN — ALL 12 BRIDGE TYPES & ALL BRIDGE SIZES!
    // -----------------------------------------------------------------------
    geo.spans.forEach(spn => {
      const xS = spn.x_girder_start_m;
      const xE = spn.x_girder_end_m;
      const Lg = spn.L_girder_m;
      const stp = spn.type;
      const D = spn.D_total_m;
      const spnGys = (Array.isArray(spn.girder_y_m) && spn.girder_y_m.length) ? spn.girder_y_m : tb.girder_y_m;
      const spnNg = spn.nG || spnGys.length || tb.num_girders;
      const spnSp = spn.sp || tb.girder_spacing_m;
      const spnBw = spn.bw_m || tb.web_bw_m;
      const spnDs = stp === "slab" ? D : (spn.ds_m || ds);
      const spnBulbW = spn.bulb_w_m || tb.bulb_w_m;
      const spnBulbH = spn.bulb_h_m || tb.bulb_h_m;
      const spnBulbSplayH = spn.bulb_splay_h_m || tb.bulb_splay_h_m;
      const frlAt = xCh => {
        const u = (xCh - spn.ch_start_m) / Math.max(1e-6, spn.L_c2c_m);
        return spn.frl_start_m + u * (spn.frl_end_m - spn.frl_start_m);
      };

      const nDeckSt = (curveR > 25 || stp === "extra") ? 22 : 8;
      const deckSts = Array.from({ length: nDeckSt + 1 }, (_, k) => xS + (Lg * k) / nDeckSt);

      // Deck Slab + Wearing Coat + Lane Markings + Crash Barriers + Footpaths (for all non-culvert types; boxb builds its own road & cushion!)
      if (stp !== "boxb") {
        activeCompTag = "deck";
        const halfW = W / 2;
        const outerGirderY = spnNg > 1 && spnGys.length ? Math.abs(spnGys[spnGys.length - 1]) : halfW * 0.58;
        const dSlab = stp === "slab" ? D : spnDs;
        const useCamberTaper = useCamberGlobal;
        const cambSlope = deckCamberSlope;
        const edgeThk = (stp === "slab" || !useCamberTaper) ? dSlab : Math.max(0.18, dSlab * 0.78);
        const isOneWay = deckCamberType === "one_way_left" || deckCamberType === "one_way_right";

        const slabGeom = buildLoftedSolid(deckSts, xCh => {
          const zRef = frlAt(xCh) - wcThk;
          if (isOneWay) {
            const zTopL = zRef + deckCrossfallOff(-halfW);
            const zTopR = zRef + deckCrossfallOff(+halfW);
            const zTopGL = zRef + deckCrossfallOff(-outerGirderY);
            const zTopGR = zRef + deckCrossfallOff(+outerGirderY);
            const zBotL = stp === "slab" ? (zTopL - (D - wcThk)) : (zTopL - edgeThk);
            const zBotR = stp === "slab" ? (zTopR - (D - wcThk)) : (zTopR - edgeThk);
            const zBotGL = stp === "slab" ? (zTopGL - (D - wcThk)) : (zTopGL - dSlab);
            const zBotGR = stp === "slab" ? (zTopGR - (D - wcThk)) : (zTopGR - dSlab);
            if (useCamberTaper && stp !== "slab") {
              const drip = 0.035;
              return [
                [-halfW, zBotL - drip], [-halfW + 0.09, zBotL - drip], [-halfW + 0.13, zBotL],
                [-outerGirderY, zBotGL], [+outerGirderY, zBotGR],
                [+halfW - 0.13, zBotR], [+halfW - 0.09, zBotR - drip], [+halfW, zBotR - drip],
                [+halfW, zTopR], [-halfW, zTopL],
              ];
            }
            return [[-halfW, zBotL], [-outerGirderY, zBotGL], [+outerGirderY, zBotGR], [+halfW, zBotR], [+halfW, zTopR], [-halfW, zTopL]];
          }
          const zCrown = zRef;
          const zEdgeTop = zCrown - cambSlope * (Wc / 2);
          const zBotInner = stp === "slab" ? (frlAt(xCh) - D) : (zCrown - dSlab);
          const zBotEdge = stp === "slab" ? (frlAt(xCh) - D) : (zEdgeTop - edgeThk);
          if (useCamberTaper && stp !== "slab") {
            const drip = 0.045;
            return [
              [-halfW, zBotEdge - drip],
              [-halfW + 0.09, zBotEdge - drip],
              [-halfW + 0.13, zBotEdge],
              [-outerGirderY, zBotInner],
              [0, zBotInner],
              [+outerGirderY, zBotInner],
              [+halfW - 0.13, zBotEdge],
              [+halfW - 0.09, zBotEdge - drip],
              [+halfW, zBotEdge - drip],
              [+halfW, zEdgeTop],
              [0, zCrown],
              [-halfW, zEdgeTop],
            ];
          }
          return [
            [-halfW, zBotEdge],
            [-outerGirderY, zBotInner],
            [0, zBotInner],
            [+outerGirderY, zBotInner],
            [+halfW, zBotEdge],
            [+halfW, zEdgeTop],
            [0, zCrown],
            [-halfW, zEdgeTop],
          ];
        }, true);
        addSolid(slabGeom, stp === "susp" ? mats.steelBlue : mats.deckConc);

        const halfWc = Wc / 2;
        const wcGeom = buildLoftedSolid(deckSts, xCh => {
          if (isOneWay) {
            const zL = frlAt(xCh) + deckCrossfallOff(-halfWc);
            const zR = frlAt(xCh) + deckCrossfallOff(+halfWc);
            return [[-halfWc, zL - wcThk], [+halfWc, zR - wcThk], [+halfWc, zR], [-halfWc, zL]];
          }
          const zCrown = frlAt(xCh);
          const zEdge = zCrown - cambSlope * halfWc;
          return [
            [-halfWc, zEdge - wcThk], [0, zCrown - wcThk], [+halfWc, zEdge - wcThk],
            [+halfWc, zEdge], [0, zCrown], [-halfWc, zEdge],
          ];
        }, true);
        addSolid(wcGeom, mats.wearCoat, null, false);

        // Strip-seal steel expansion joint rails at span deck ends
        if (useCamberTaper) {
          [xS, xE].forEach(xEj => {
            const zEj = frlAt(xEj) + deckCrossfallOff(0);
            addSkewBox(xEj - 0.04, xEj + 0.04, -halfWc, +halfWc, zEj - wcThk - 0.02, zEj + 0.008, mats.neoprene, true);
          });
        }

        const dashStep = Math.max(4.5, Lg / 45);
        const nDash = Math.max(2, Math.min(60, Math.floor(Lg / dashStep)));
        for (let d = 0; d < nDash; d++) {
          const xd0 = xS + 0.8 + d * (Lg / nDash);
          const xd1 = Math.min(xE - 0.6, xd0 + dashStep * 0.48);
          if (xd1 > xd0 + 0.35) {
            const zM = frlAt((xd0 + xd1) / 2) + deckCrossfallOff(0) + 0.008;
            addSkewBox(xd0, xd1, -0.08, +0.08, zM, zM + 0.012, mats.laneMark, true);
          }
        }

        activeCompTag = "barrier";
        [-1, +1].forEach(side => {
          const yOuter = side * halfW;
          const yInner = side * (halfW - cbW);
          const cbGeom = buildLoftedSolid(deckSts, xCh => {
            const zBaseOut = frlAt(xCh) - wcThk + deckCrossfallOff(yOuter);
            const zBaseIn = frlAt(xCh) - wcThk + deckCrossfallOff(yInner);
            const zBase = Math.min(zBaseOut, zBaseIn);
            const s = -side;
            const pts = [
              [yOuter, zBaseOut],
              [yInner, zBaseIn],
              [yInner, zBaseIn + 0.075],
              [yOuter + s * (0.52 * cbW), zBase + 0.33],
              [yOuter + s * (0.38 * cbW), zBase + cbH],
              [yOuter, zBase + cbH],
            ];
            return side > 0 ? pts.slice().reverse() : pts;
          }, true);
          addSolid(cbGeom, mats.barrierConc);

          if (geo.deck.footpath_count > 0 && (side < 0 || geo.deck.footpath_count === 2)) {
            const fw = geo.deck.footpath_width_m;
            const yf0 = Math.min(side * (halfW - cbW), side * (halfW - cbW - fw));
            const yf1 = Math.max(side * (halfW - cbW), side * (halfW - cbW - fw));
            const fpGeom = buildLoftedSolid(deckSts, xCh => {
              const z0 = frlAt(xCh) - wcThk + deckCrossfallOff(yf0);
              const z1 = frlAt(xCh) - wcThk + deckCrossfallOff(yf1);
              return [
                [yf0, z0], [yf1, z1],
                [yf1, z1 + wcThk + 0.16], [yf0, z0 + wcThk + 0.16],
              ];
            }, true);
            addSolid(fpGeom, mats.barrierConc);
          }
        });
      }

      // ---- 1. `tbeam` : 5-Zone Lofted Precast RCC Bulb-T Girder (Bottom Bulb + Top Flange + End Blocks) + Cross-Girders ----
      activeCompTag = "girder";
      if (stp === "tbeam") {
        const Leb = Math.min(1.80, Math.max(0.95, Lg * 0.093));
        const Lfl = Math.min(1.00, Math.max(0.65, Lg * 0.052));
        const rawSts = [xS, xS + Leb, xS + Leb + Lfl, (xS + xE) / 2, xE - Leb - Lfl, xE - Leb, xE];
        const bw = spnBw, bBulb = spnBulbW, hBulb = spnBulbH, hSplay = spnBulbSplayH;
        const bTop = Math.max(bBulb + 0.14, 0.78), tTop = 0.15, hTopHn = Math.max(0.10, tb.haunch_h_m || 0.10);

        spnGys.forEach(yg => {
          const gLift = girderOneWayLift(yg);
          const gGeom = buildLoftedSolid(rawSts, (xCh, si) => {
            const zSlabBot = frlAt(xCh) - wcThk - spnDs + gLift;
            const zBot = frlAt(xCh) - D + gLift;
            const wWeb = (si <= 1 || si >= 5) ? bBulb : bw;
            const wTop = bTop / 2, wBot = bBulb / 2, wMid = wWeb / 2;
            const zTopL = (deckCamberType === "one_way_left" || deckCamberType === "one_way_right")
              ? (frlAt(xCh) - wcThk - spnDs + deckCrossfallOff(yg - wTop)) : zSlabBot;
            const zTopR = (deckCamberType === "one_way_left" || deckCamberType === "one_way_right")
              ? (frlAt(xCh) - wcThk - spnDs + deckCrossfallOff(yg + wTop)) : zSlabBot;
            return [
              [yg - wBot, zBot], [yg + wBot, zBot], [yg + wBot, zBot + hBulb],
              [yg + wMid, zBot + hBulb + hSplay], [yg + wMid, zSlabBot - tTop - hTopHn],
              [yg + wTop, zTopR - tTop], [yg + wTop, zTopR],
              [yg - wTop, zTopL], [yg - wTop, zTopL - tTop],
              [yg - wMid, zSlabBot - tTop - hTopHn], [yg - wMid, zBot + hBulb + hSplay], [yg - wBot, zBot + hBulb],
            ];
          }, true);
          addSolid(gGeom, mats.girderConc);
        });

        const isHeavySkew = Math.abs(geo.skew_deg || 0) > 20.0;
        const endXgHalfRoad = (tb.end_xg_bw_m * secSkew) / 2;
        [spn.x_brg_start_m, spn.x_brg_end_m].forEach(xBrg => {
          for (let g = 0; g < spnGys.length - 1; g++) {
            const yA = spnGys[g] + bw / 2 - 0.02, yB = spnGys[g + 1] - bw / 2 + 0.02;
            const gLiftBay = 0.5 * (girderOneWayLift(spnGys[g]) + girderOneWayLift(spnGys[g + 1]));
            const zTopXg = frlAt(xBrg) - wcThk - spnDs + gLiftBay;
            const zBotXg = frlAt(xBrg) - D + 0.14 + Math.min(girderOneWayLift(spnGys[g]), girderOneWayLift(spnGys[g + 1]));
            if (yB > yA + 0.05 && zTopXg > zBotXg + 0.15) {
              addSkewBox(xBrg - endXgHalfRoad, xBrg + endXgHalfRoad, yA, yB, zBotXg, zTopXg, mats.xgConc, true);
            }
          }
        });
        for (let d = 1; d <= spn.n_int_diaph; d++) {
          const xi = spn.x_brg_start_m + (spn.L_eff_brg_m * d) / (spn.n_int_diaph + 1);
          for (let g = 0; g < spnGys.length - 1; g++) {
            const yA = spnGys[g] + bw / 2 - 0.02, yB = spnGys[g + 1] - bw / 2 + 0.02;
            const gLiftBay = 0.5 * (girderOneWayLift(spnGys[g]) + girderOneWayLift(spnGys[g + 1]));
            const zTopXg = frlAt(xi) - wcThk - spnDs + gLiftBay;
            const zBotXg = frlAt(xi) - D + 0.28 + Math.min(girderOneWayLift(spnGys[g]), girderOneWayLift(spnGys[g + 1]));
            if (yB > yA + 0.05 && zTopXg > zBotXg + 0.15) {
              if (isHeavySkew) {
                const xBay = xi + 0.5 * (yA + yB) * tanSkew;
                addSkewBox(xBay - tb.int_xg_bw_m / 2, xBay + tb.int_xg_bw_m / 2, yA, yB, zBotXg, zTopXg, mats.xgConc, false);
              } else {
                const intHalfRoad = (tb.int_xg_bw_m * secSkew) / 2;
                addSkewBox(xi - intHalfRoad, xi + intHalfRoad, yA, yB, zBotXg, zTopXg, mats.xgConc, true);
              }
            }
          }
        }
      }

      // ---- 2. `psci` : Precast Post-Tensioned PSC I-Girders (End-Blocks + Flare + Cast-in-Situ Diaphragms) ----
      else if (stp === "psci") {
        const use3Zone = shp.psc_girder_profile !== "uniform";
        const Leb = Math.min(2.30, Math.max(1.20, Lg * 0.055));
        const Lfl = Math.min(2.00, Math.max(1.00, Lg * 0.048));
        const pscSts = use3Zone
          ? [xS, xS + Leb, xS + Leb + Lfl, (xS + xE) / 2, xE - Leb - Lfl, xE - Leb, xE]
          : [xS, (xS + xE) / 2, xE];
        const tWebMid = clamp(Number(spnBw || 0.30), 0.24, 0.45);
        const bBot = clamp(Number(spnBulbW || 0.90), Math.max(0.68, tWebMid + 0.34), 1.05);
        const bTop = clamp(Math.max(bBot + 0.10, 0.90), 0.78, 1.15);
        const tTop = 0.16, tBot = 0.25;

        spnGys.forEach(yg => {
          const gLift = girderOneWayLift(yg);
          const igGeom = buildLoftedSolid(pscSts, (xCh, si) => {
            const zTopI = frlAt(xCh) - wcThk - spnDs + gLift;
            const zBotI = frlAt(xCh) - D + gLift;
            const isEb = use3Zone && (si <= 1 || si >= 5);
            const tW = isEb ? bBot : tWebMid;
            const botSplay = isEb ? 0 : Math.min(0.24, (bBot - tWebMid) * 0.42);
            const topSplay = isEb ? 0 : Math.min(0.16, (bTop - tWebMid) * 0.28);
            return [
              [yg - bBot / 2, zBotI], [yg + bBot / 2, zBotI],
              [yg + bBot / 2, zBotI + tBot],
              [yg + tW / 2, zBotI + tBot + botSplay],
              [yg + tW / 2, zTopI - tTop - topSplay],
              [yg + bTop / 2, zTopI - tTop], [yg + bTop / 2, zTopI],
              [yg - bTop / 2, zTopI], [yg - bTop / 2, zTopI - tTop],
              [yg - tW / 2, zTopI - tTop - topSplay],
              [yg - tW / 2, zBotI + tBot + botSplay],
              [yg - bBot / 2, zBotI + tBot],
            ];
          }, true);
          addSolid(igGeom, mats.girderConc);
        });

        // End & Intermediate Cast-in-Situ Diaphragms between PSC I-girders + Integral End Jacking Pedestals
        const diaphXs = [spn.x_brg_start_m, spn.x_brg_end_m];
        for (let d = 1; d <= spn.n_int_diaph; d++) diaphXs.push(spn.x_brg_start_m + (spn.L_eff_brg_m * d) / (spn.n_int_diaph + 1));
        diaphXs.forEach((xd, idxD) => {
          const isEndD = idxD < 2;
          const thk = isEndD ? 0.35 : 0.25;
          const zT = frlAt(xd) - wcThk - spnDs, zB = frlAt(xd) - D + (isEndD ? 0.20 : 0.32);
          for (let g = 0; g < spnGys.length - 1; g++) {
            const yA = spnGys[g] + tWebMid * 0.52, yB = spnGys[g + 1] - tWebMid * 0.52;
            if (yB > yA + 0.08 && zT > zB + 0.15) {
              addSkewBox(xd - (thk * secSkew) / 2, xd + (thk * secSkew) / 2, yA, yB, zB, zT, mats.xgConc, true);
              if (isEndD && shp.end_diaph_jack_pads !== false && (yB - yA) > 1.1) {
                [yA + 0.36, yB - 0.36].forEach(yj => {
                  addSkewBox(xd - (thk * secSkew) / 2, xd + (thk * secSkew) / 2, yj - 0.20, yj + 0.20, zB - 0.12, zB, mats.xgConc, true);
                });
              }
            }
          }
        });
      }

      // ---- 3. `splate` : Welded E350 Steel I-Girders + Concrete Haunches + Web Stiffeners + K-Bracing ----
      else if (stp === "splate") {
        const ss = geo.steel_spec;
        const bTop = ss.bft_m, tTop = ss.tft_m, bBot = ss.bfb_m, tBot = ss.tfb_m, tWeb = ss.tw_m, hn = ss.haunch_m;

        spnGys.forEach(yg => {
          const gLift = girderOneWayLift(yg);
          // Concrete haunch strip above top steel flange (lofted along frlAt so sloped grades stay 100% flush!)
          const hnGeom = buildLoftedSolid(deckSts, xCh => [
            [yg - bTop * 0.62, frlAt(xCh) - wcThk - spnDs + gLift - hn],
            [yg + bTop * 0.62, frlAt(xCh) - wcThk - spnDs + gLift - hn],
            [yg + bTop * 0.62, frlAt(xCh) - wcThk - spnDs + gLift],
            [yg - bTop * 0.62, frlAt(xCh) - wcThk - spnDs + gLift],
          ], true);
          addSolid(hnGeom, mats.deckConc);

          // Welded Steel I-Girder
          const stGeom = buildLoftedSolid(deckSts, xCh => {
            const zTopI = frlAt(xCh) - wcThk - spnDs + gLift - hn;
            const zBotI = frlAt(xCh) - D + gLift;
            return [
              [yg - bBot / 2, zBotI], [yg + bBot / 2, zBotI], [yg + bBot / 2, zBotI + tBot],
              [yg + tWeb / 2, zBotI + tBot], [yg + tWeb / 2, zTopI - tTop],
              [yg + bTop / 2, zTopI - tTop], [yg + bTop / 2, zTopI],
              [yg - bTop / 2, zTopI], [yg - bTop / 2, zTopI - tTop],
              [yg - tWeb / 2, zTopI - tTop], [yg - tWeb / 2, zBotI + tBot], [yg - bBot / 2, zBotI + tBot],
            ];
          }, true);
          addSolid(stGeom, mats.steelBlue);

          // Vertical Web Stiffeners (Bearing double-stiffeners + intermediate transverse stiffeners @ ~2.2m)
          const nStiff = Math.max(5, Math.min(26, Math.round(Lg / 2.2)));
          for (let s = 0; s <= nStiff; s++) {
            const xs = spn.x_brg_start_m + (spn.L_eff_brg_m * s) / nStiff;
            const isBrg = (s === 0 || s === nStiff);
            const tStf = isBrg ? 0.028 : 0.016;
            const wOut = isBrg ? bBot * 0.48 : bTop * 0.44;
            const zTopS = frlAt(xs) - wcThk - spnDs - hn - tTop;
            const zBotS = frlAt(xs) - D + tBot;
            addSkewBox(xs - tStf / 2, xs + tStf / 2, yg - wOut, yg + wOut, zBotS, zTopS, mats.steelBrace, true, null);
          }
        });

        // Cross-Frame K-Bracing between Steel Plate Girders (Top Strut + Bottom Strut + Twin K-Diagonals!)
        const nFrames = Math.max(2, Math.round(spn.L_eff_brg_m / Math.max(3.5, ss.brace_sp_m)) + 1);
        for (let f = 0; f < nFrames; f++) {
          const xf = spn.x_brg_start_m + (spn.L_eff_brg_m * f) / Math.max(1, nFrames - 1);
          const zTopF = frlAt(xf) - wcThk - spnDs - hn - 0.14;
          const zBotF = frlAt(xf) - D + 0.14;
          for (let g = 0; g < spnGys.length - 1; g++) {
            const yA = spnGys[g], yB = spnGys[g + 1], yMid = 0.5 * (yA + yB);
            addMemberBeam3D([xf, yA, zTopF], [xf, yB, zTopF], 0.09, 0.09, mats.steelBrace, true, false);
            addMemberBeam3D([xf, yA, zBotF], [xf, yB, zBotF], 0.09, 0.09, mats.steelBrace, true, false);
            addMemberBeam3D([xf, yA, zTopF], [xf, yMid, zBotF], 0.08, 0.08, mats.steelBrace, true, false);
            addMemberBeam3D([xf, yB, zTopF], [xf, yMid, zBotF], 0.08, 0.08, mats.steelBrace, true, false);
          }
        }
      }

      // ---- 4. `sbox` : Open-Top Trapezoidal Steel Composite Tub Girders + Internal K-Bracing ----
      else if (stp === "sbox") {
        const ss = geo.steel_spec;
        spnGys.forEach(yg => {
          const wBot = Math.min(ss.bfb_m, (spnNg > 1 ? spnSp - 1.1 : W - 2.4));
          const wTop = wBot + 0.65;
          const tPl = Math.max(0.028, ss.tfb_m);
          const bFl = ss.bft_m;
          // Open-top U-tub cross-section (single non-self-intersecting polygon!)
          const tubGeom = buildLoftedSolid(deckSts, xCh => {
            const zTopT = frlAt(xCh) - wcThk - spnDs;
            const zBotT = frlAt(xCh) - D;
            return [
              [yg - wBot / 2, zBotT],
              [yg + wBot / 2, zBotT],
              [yg + wTop / 2, zTopT - tPl],
              [yg + wTop / 2 + bFl * 0.45, zTopT - tPl],
              [yg + wTop / 2 + bFl * 0.45, zTopT],
              [yg + wTop / 2 - bFl * 0.55, zTopT],
              [yg + wTop / 2 - bFl * 0.55, zTopT - tPl],
              [yg + wTop / 2 - tPl * 1.4, zTopT - tPl],
              [yg + wBot / 2 - tPl * 1.2, zBotT + tPl * 1.3],
              [yg - wBot / 2 + tPl * 1.2, zBotT + tPl * 1.3],
              [yg - wTop / 2 + tPl * 1.4, zTopT - tPl],
              [yg - wTop / 2 + bFl * 0.55, zTopT - tPl],
              [yg - wTop / 2 + bFl * 0.55, zTopT],
              [yg - wTop / 2 - bFl * 0.45, zTopT],
              [yg - wTop / 2 - bFl * 0.45, zTopT - tPl],
              [yg - wTop / 2, zTopT - tPl],
            ];
          }, true);
          addSolid(tubGeom, mats.steelBlue);

          // Support steel plate diaphragms with inspection opening
          [spn.x_brg_start_m, spn.x_brg_end_m].forEach(xd => {
            addSkewBox(xd - 0.04, xd + 0.04, yg - wBot * 0.48, yg + wBot * 0.48, frlAt(xd) - D + 0.04, frlAt(xd) - wcThk - ds - 0.04, mats.steelBrace, true);
          });
        });
      }

      // ---- 5. `box` & `extra` : Hollow Single/Multi-Cell Trapezoidal PSC Box Girder (+ Parabolic Haunch for `extra`!) ----
      else if (stp === "box" || stp === "extra") {
        const pb = geo.psc_box_spec;
        const ls = geo.longspan_spec;
        const depthAt = xCh => {
          if (stp !== "extra") return D;
          const u = clamp((xCh - spn.ch_start_m) / Math.max(1e-6, spn.L_c2c_m), 0, 1);
          if (spn.index === 1) return ls.Dd_m + (ls.Dpy_m - ls.Dd_m) * Math.pow(u, 2);
          if (spn.index === 3) return ls.Dd_m + (ls.Dpy_m - ls.Dd_m) * Math.pow(1 - u, 2);
          return ls.Dd_m + (ls.Dpy_m - ls.Dd_m) * Math.pow(Math.abs(2 * u - 1), 2);
        };

        const boxGeom = buildLoftedSolid(
          deckSts,
          xCh => {
            const zTopB = frlAt(xCh) - wcThk - ds;
            const zBotB = frlAt(xCh) - depthAt(xCh);
            return [
              [-pb.w_bot_box_m / 2, zBotB],
              [+pb.w_bot_box_m / 2, zBotB],
              [+pb.w_top_box_m / 2, zTopB],
              [-pb.w_top_box_m / 2, zTopB],
            ];
          },
          true,
          xCh => {
            const dHere = depthAt(xCh);
            const zTopIn = frlAt(xCh) - wcThk - pb.top_slab_m - 0.08;
            const zBotIn = frlAt(xCh) - dHere + pb.bot_slab_m;
            if (zTopIn <= zBotIn + 0.25) return [];
            const holes = [];
            const nC = pb.cells;
            const wTopInTot = pb.w_top_box_m - 2 * pb.web_thk_m;
            const wBotInTot = pb.w_bot_box_m - 2 * pb.web_thk_m;
            for (let c = 0; c < nC; c++) {
              const f0 = c / nC, f1 = (c + 1) / nC;
              const gapL = c > 0 ? pb.web_thk_m * 0.45 : 0;
              const gapR = c < nC - 1 ? pb.web_thk_m * 0.45 : 0;
              const yt0 = -wTopInTot / 2 + f0 * wTopInTot + gapL;
              const yt1 = -wTopInTot / 2 + f1 * wTopInTot - gapR;
              const yb0 = -wBotInTot / 2 + f0 * wBotInTot + gapL;
              const yb1 = -wBotInTot / 2 + f1 * wBotInTot - gapR;
              holes.push([[yb0, zBotIn], [yb1, zBotIn], [yt1, zTopIn], [yt0, zTopIn]]);
            }
            return holes;
          }
        );
        addSolid(boxGeom, mats.girderConc);

        // Support Thick Internal Pier/Abutment Diaphragms with Central Inspection Manhole!
        [spn.x_brg_start_m, spn.x_brg_end_m].forEach(xd => {
          const dHere = depthAt(xd);
          const zTopD = frlAt(xd) - wcThk - pb.top_slab_m;
          const zBotD = frlAt(xd) - dHere + pb.bot_slab_m;
          if (zTopD > zBotD + 0.4) {
            const dGeom = buildLoftedSolid(
              [xd - 0.35 * secSkew, xd + 0.35 * secSkew],
              () => [
                [-pb.w_bot_box_m / 2 + 0.25, zBotD],
                [+pb.w_bot_box_m / 2 - 0.25, zBotD],
                [+pb.w_top_box_m / 2 - 0.25, zTopD],
                [-pb.w_top_box_m / 2 + 0.25, zTopD],
              ],
              true,
              () => {
                const mhW = Math.min(0.85, pb.w_bot_box_m * 0.22);
                const mhH = Math.min(1.10, (zTopD - zBotD) * 0.52);
                const zMid = 0.5 * (zTopD + zBotD);
                return [[[-mhW / 2, zMid - mhH / 2], [+mhW / 2, zMid - mhH / 2], [+mhW / 2, zMid + mhH / 2], [-mhW / 2, zMid + mhH / 2]]];
              }
            );
            addSolid(dGeom, mats.xgConc);
          }
        });
      }

      // ---- 6. `boxb` : Multi-Cell Monolithic RCC Box Culvert + 45° Corner Haunches + Wingwalls + Earth Cushion ----
      else if (stp === "boxb" && spn.index === 1 && geo.box_culvert_spec) {
        const bc = geo.box_culvert_spec;
        const xB0 = geo.x0_chainage_m, xB1 = xB0 + geo.total_length_m;
        const frlBox = spn.frl_start_m;
        const zTopSlabTop = frlBox - bc.cover_m - (bc.cover_m < 0.05 ? wcThk : 0);
        const zTopSlabBot = zTopSlabTop - bc.ts_m;
        const zBotSlabTop = zTopSlabBot - bc.Hc_m;
        const zBotSlabBot = zBotSlabTop - bc.tb_m;
        const halfW = W / 2;

        // 150mm PCC Leveling Base under Entire Barrel + Toe Projections
        addSkewBox(xB0 - bc.proj_m - 0.15, xB1 + bc.proj_m + 0.15, -halfW - 0.15, +halfW + 0.15, zBotSlabBot - 0.15, zBotSlabBot, mats.pccMat, true);
        // Bottom Raft Slab (with cantilever toe projections `proj_m`)
        addSkewBox(xB0 - bc.proj_m, xB1 + bc.proj_m, -halfW, +halfW, zBotSlabBot, zBotSlabTop, mats.fndConc, true);
        // Top Deck Slab
        addSkewBox(xB0, xB1, -halfW, +halfW, zTopSlabBot, zTopSlabTop, mats.deckConc, true);

        // Outer & Interior Vertical Cell Walls + 45° Triangular Corner Haunches at All 4 Corners of Every Cell!
        const cellPitch = (geo.total_length_m - bc.tw_m) / bc.n_cells;
        for (let w = 0; w <= bc.n_cells; w++) {
          const xw = xB0 + bc.tw_m / 2 + cellPitch * w;
          addSkewBox(xw - bc.tw_m / 2, xw + bc.tw_m / 2, -halfW, +halfW, zBotSlabTop, zTopSlabBot, mats.subConc, true);
        }
        const hn = shp.box_culvert_haunches !== false ? bc.haunch_m : 0.0;
        if (hn > 0.02) {
          for (let c = 0; c < bc.n_cells; c++) {
            const xL = xB0 + bc.tw_m + c * cellPitch;
            const xR = xL + (cellPitch - bc.tw_m);
            const yPair = [-halfW, +halfW];
            // Build 4 triangular haunch prisms along barrel Y!
            [
              [[xL, zTopSlabBot], [xL + hn, zTopSlabBot], [xL, zTopSlabBot - hn]],
              [[xR - hn, zTopSlabBot], [xR, zTopSlabBot], [xR, zTopSlabBot - hn]],
              [[xL, zBotSlabTop], [xL, zBotSlabTop + hn], [xL + hn, zBotSlabTop]],
              [[xR - hn, zBotSlabTop], [xR, zBotSlabTop + hn], [xR, zBotSlabTop]],
            ].forEach(triXZ => {
              const gHn = buildLoftedSolid([triXZ[0][0], triXZ[1][0]], (xVal) => {
                const isA = Math.abs(xVal - triXZ[0][0]) < 1e-4;
                const zLo = isA ? Math.min(triXZ[0][1], triXZ[2][1]) : Math.min(triXZ[1][1], triXZ[2][1]);
                const zHi = isA ? Math.max(triXZ[0][1], triXZ[2][1]) : Math.max(triXZ[1][1], triXZ[2][1]);
                return [[yPair[0], zLo], [yPair[1], zLo], [yPair[1], Math.max(zLo + 0.005, zHi)], [yPair[0], Math.max(zLo + 0.005, zHi)]];
              }, true);
              addSolid(gHn, mats.subConc);
            });
          }
        }

        // Earth Cushion Fill above Top Slab (when cover > 0.05m) + Highway Wearing Coat + Edge Headwall Kerbs/Barriers!
        if (bc.cover_m >= 0.05) {
          const fillMat = new THREE.MeshStandardMaterial({ color: 0xb08d66, roughness: 0.88, transparent: true, opacity: state3d.showRebar ? 0.12 : 0.65, depthWrite: false, clippingPlanes: clipArr });
          addSkewBox(xB0, xB1, -halfW, +halfW, zTopSlabTop, frlBox - wcThk, fillMat, true);
        }
        addSkewBox(xB0, xB1, -Wc / 2, +Wc / 2, frlBox - wcThk, frlBox, mats.wearCoat, true);
        [-1, +1].forEach(side => {
          const yOut = side * halfW, yIn = side * (halfW - cbW);
          // Headwall / Earth-retaining edge parapet + crash barrier from zTopSlabTop up to FRL + cbH!
          addSkewBox(xB0, xB1, Math.min(yIn, yOut), Math.max(yIn, yOut), zTopSlabTop, frlBox + cbH, mats.barrierConc, true);
        });

        // Upstream & Downstream Cut-Off Toe Walls (1.2m deep) + Floor Aprons + 4 Monolithic Flared 30° Sloped RCC Wingwalls + Strip Footings!
        const wingL = Math.max(2.8, (bc.Hc_m + bc.ts_m) * 1.25);
        const splayRad = 30 * PI / 180;
        const wwThkBox = 0.36;
        const zWingRootTop = zTopSlabTop;
        const zWingTipTop = Math.max(zBotSlabTop + 0.75, zTopSlabTop - wingL * 0.48);
        [-halfW, +halfW].forEach(yFace => {
          const sY = yFace < 0 ? -1 : +1;
          // U/S & D/S cut-off curtain wall + concrete floor apron slab between wing walls
          addSkewBox(xB0 - bc.proj_m, xB1 + bc.proj_m, yFace - 0.18, yFace + 0.18, zBotSlabBot - 1.20, zBotSlabBot, mats.fndConc, true);
          const yApA = yFace, yApB = yFace + sY * (wingL * Math.cos(splayRad));
          addSkewBox(xB0, xB1, Math.min(yApA, yApB), Math.max(yApA, yApB), zBotSlabBot, zBotSlabTop, mats.fndConc, true);
          addSkewBox(xB0 - 0.15, xB1 + 0.15, Math.min(yApA, yApB), Math.max(yApA, yApB), zBotSlabBot - 0.15, zBotSlabBot, mats.pccMat, true);

          [xB0, xB1].forEach((xCorner, idxC) => {
            const sX = idxC === 0 ? -1 : +1;
            // Unit direction along 30° flared wing wall (extending outward along river ±Y and flaring ±X into banks!)
            const dxW = sX * Math.sin(splayRad);
            const dyW = sY * Math.cos(splayRad);
            // Unit outward normal toward earth bank
            const nxW = sX * Math.cos(splayRad);
            const nyW = -sY * Math.sin(splayRad);
            // Anchor 150mm monolithically inside box culvert outer corner (0.0mm gap!)
            const xR = xCorner - sX * 0.15;
            const yR = yFace - sY * 0.15;
            const xT = xCorner + dxW * wingL;
            const yT = yFace + dyW * wingL;

            const addBoxWingPrism = (xa0, ya0, xb0, yb0, zLo, zaHi, zbHi, thk, matW) => {
              const pts8 = [
                mapPt(xa0, ya0, zLo, true),
                mapPt(xb0, yb0, zLo, true),
                mapPt(xb0 + nxW * thk, yb0 + nyW * thk, zLo, true),
                mapPt(xa0 + nxW * thk, ya0 + nyW * thk, zLo, true),
                mapPt(xa0, ya0, zaHi, true),
                mapPt(xb0, yb0, zbHi, true),
                mapPt(xb0 + nxW * thk, yb0 + nyW * thk, zbHi, true),
                mapPt(xa0 + nxW * thk, ya0 + nyW * thk, zaHi, true),
              ];
              const posW = [];
              pts8.forEach(p => posW.push(p.x, p.y, p.z));
              const idxW = [
                0, 3, 2, 0, 2, 1,  4, 5, 6, 4, 6, 7,
                0, 1, 5, 0, 5, 4,  1, 2, 6, 1, 6, 5,
                2, 3, 7, 2, 7, 6,  3, 0, 4, 3, 4, 7,
              ];
              const gW = new THREE.BufferGeometry();
              gW.setAttribute("position", new THREE.Float32BufferAttribute(posW, 3));
              gW.setIndex(idxW);
              const gWFlat = gW.toNonIndexed();
              gWFlat.computeVertexNormals();
              addSolid(gWFlat, matW);
            };
            // Sloped-crest flared wing wall stem + grounded strip footing flush with culvert bottom raft!
            addBoxWingPrism(xR, yR, xT, yT, zBotSlabTop, zWingRootTop, zWingTipTop, wwThkBox, mats.subConc);
            addBoxWingPrism(xR - nxW * 0.35, yR - nyW * 0.35, xT - nxW * 0.35 + dxW * 0.20, yT - nyW * 0.35 + dyW * 0.20, zBotSlabBot, zBotSlabTop, zBotSlabTop, wwThkBox + 0.70, mats.fndConc);
          });
        });
      }

      // ---- 7. `truss` : True 3D Steel Truss (Through or Deck; Warren / Pratt / Howe / K) + Floorbeams & Bracing ----
      else if (stp === "truss") {
        const ts = geo.truss_spec;
        const bt = ts.plane_spacing_m;
        const hT = ts.height_m;
        const nd = ts.panels;
        const aP = spn.L_eff_brg_m / nd;
        const x0T = spn.x_brg_start_m;
        const bCh = ts.chord_b_m, bDg = ts.diag_b_m;

        const zBotAt = xCh => frlAt(xCh) - D + bCh / 2;
        const zTopAt = xCh => ts.through ? (zBotAt(xCh) + hT) : (frlAt(xCh) - wcThk - ds - 0.35);

        [-bt / 2, +bt / 2].forEach(yPl => {
          // Bottom Chords (including end bearing-shoe overhang [xS..x0T] & [x0T+nd*aP..xE] so chords sit squarely over bearings!)
          if (x0T > xS + 0.04) {
            addMemberBeam3D([xS, yPl, zBotAt(xS)], [x0T, yPl, zBotAt(x0T)], bCh, bCh, mats.steelBlue, true);
          }
          for (let i = 0; i < nd; i++) {
            const xa = x0T + i * aP, xb = x0T + (i + 1) * aP;
            addMemberBeam3D([xa, yPl, zBotAt(xa)], [xb, yPl, zBotAt(xb)], bCh, bCh, mats.steelBlue, true);
          }
          if (xE > x0T + nd * aP + 0.04) {
            const xEndT = x0T + nd * aP;
            addMemberBeam3D([xEndT, yPl, zBotAt(xEndT)], [xE, yPl, zBotAt(xE)], bCh, bCh, mats.steelBlue, true);
          }
          // Top Chords (1 .. nd-1 for through-truss inclined portals; 0 .. nd for deck-truss)
          const iStartTop = ts.through ? 1 : 0, iEndTop = ts.through ? nd - 1 : nd;
          for (let i = iStartTop; i < iEndTop; i++) {
            const xa = x0T + i * aP, xb = x0T + (i + 1) * aP;
            addMemberBeam3D([xa, yPl, zTopAt(xa)], [xb, yPl, zTopAt(xb)], bCh, bCh, mats.steelBlue, true);
          }
          // End Inclined Portal Posts (Through) or End Verticals (Deck)
          if (ts.through) {
            addMemberBeam3D([x0T, yPl, zBotAt(x0T)], [x0T + aP, yPl, zTopAt(x0T + aP)], bCh, bCh, mats.steelBlue, true);
            addMemberBeam3D([x0T + nd * aP, yPl, zBotAt(x0T + nd * aP)], [x0T + (nd - 1) * aP, yPl, zTopAt(x0T + (nd - 1) * aP)], bCh, bCh, mats.steelBlue, true);
          } else {
            addMemberBeam3D([x0T, yPl, zBotAt(x0T)], [x0T, yPl, zTopAt(x0T)], bCh, bCh, mats.steelBlue, true);
            addMemberBeam3D([x0T + nd * aP, yPl, zBotAt(x0T + nd * aP)], [x0T + nd * aP, yPl, zTopAt(x0T + nd * aP)], bCh, bCh, mats.steelBlue, true);
          }
          // Interior Verticals & Exact Subtype Diagonals (Warren / Warren-V / Pratt / Howe / K)
          for (let i = 1; i < nd; i++) {
            const xi = x0T + i * aP;
            if (ts.subtype !== "warren") {
              addMemberBeam3D([xi, yPl, zBotAt(xi)], [xi, yPl, zTopAt(xi)], bDg * 0.85, bDg * 0.85, mats.steelBrace, true);
            }
          }
          const iDiagLo = ts.through ? 1 : 0, iDiagHi = ts.through ? nd - 1 : nd;
          for (let i = iDiagLo; i < iDiagHi; i++) {
            const xa = x0T + i * aP, xb = x0T + (i + 1) * aP;
            const leftHalf = i < nd / 2;
            if (ts.subtype === "k") {
              const zMidA = 0.5 * (zBotAt(xa) + zTopAt(xa)), zMidB = 0.5 * (zBotAt(xb) + zTopAt(xb));
              if (leftHalf) {
                addMemberBeam3D([xa, yPl, zMidA], [xb, yPl, zTopAt(xb)], bDg, bDg, mats.steelBrace, true);
                addMemberBeam3D([xa, yPl, zMidA], [xb, yPl, zBotAt(xb)], bDg, bDg, mats.steelBrace, true);
              } else {
                addMemberBeam3D([xb, yPl, zMidB], [xa, yPl, zTopAt(xa)], bDg, bDg, mats.steelBrace, true);
                addMemberBeam3D([xb, yPl, zMidB], [xa, yPl, zBotAt(xa)], bDg, bDg, mats.steelBrace, true);
              }
            } else if (ts.subtype === "pratt") {
              if (leftHalf) addMemberBeam3D([xa, yPl, zTopAt(xa)], [xb, yPl, zBotAt(xb)], bDg, bDg, mats.steelBrace, true);
              else addMemberBeam3D([xb, yPl, zTopAt(xb)], [xa, yPl, zBotAt(xa)], bDg, bDg, mats.steelBrace, true);
            } else if (ts.subtype === "howe") {
              if (leftHalf) addMemberBeam3D([xa, yPl, zBotAt(xa)], [xb, yPl, zTopAt(xb)], bDg, bDg, mats.steelBrace, true);
              else addMemberBeam3D([xb, yPl, zBotAt(xb)], [xa, yPl, zTopAt(xa)], bDg, bDg, mats.steelBrace, true);
            } else {
              // Warren / Warren with verticals: alternating zig-zag!
              if (i % 2 === 1) addMemberBeam3D([xa, yPl, zTopAt(xa)], [xb, yPl, zBotAt(xb)], bDg, bDg, mats.steelBrace, true);
              else addMemberBeam3D([xa, yPl, zBotAt(xa)], [xb, yPl, zTopAt(xb)], bDg, bDg, mats.steelBrace, true);
            }
          }
        });

        // Transverse Cross Floor-Beams at Every Panel Node + Top Lateral Wind X-Bracing + Longitudinal Stringers!
        for (let i = 0; i <= nd; i++) {
          const xi = x0T + i * aP;
          const zFb = ts.through ? (frlAt(xi) - D + 0.29) : (frlAt(xi) - wcThk - ds - 0.30);
          addMemberBeam3D([xi, -bt / 2, zFb], [xi, +bt / 2, zFb], 0.34, 0.58, mats.steelBlue, true);
          if (i >= 1 && i <= nd - 1) {
            const zTopStr = zTopAt(xi);
            addMemberBeam3D([xi, -bt / 2, zTopStr], [xi, +bt / 2, zTopStr], bDg * 0.78, bDg * 0.78, mats.steelBrace, true);
            if (i < nd - 1) {
              const xNext = x0T + (i + 1) * aP, zNext = zTopAt(xNext);
              addMemberBeam3D([xi, -bt / 2, zTopStr], [xNext, +bt / 2, zNext], bDg * 0.55, bDg * 0.55, mats.steelBrace, true, false);
              addMemberBeam3D([xi, +bt / 2, zTopStr], [xNext, -bt / 2, zNext], bDg * 0.55, bDg * 0.55, mats.steelBrace, true, false);
            }
          }
        }
        [-Wc * 0.32, 0, +Wc * 0.32].forEach(yStr => {
          addMemberBeam3D([x0T, yStr, frlAt(x0T) - wcThk - ds - 0.16], [x0T + nd * aP, yStr, frlAt(x0T + nd * aP) - wcThk - ds - 0.16], 0.20, 0.32, mats.steelBrace, true, false);
        });
      }

      // ---- 8. `arch` : Steel Tied Arch Bridge (Twin Parabolic Box Ribs + Tie Girders + Overhead K-Bracing + Hangers) ----
      else if (stp === "arch") {
        const ls = geo.longspan_spec;
        const btA = ls.arch_bt_m;
        const fRise = ls.sag_m;
        const bRib = ls.arch_rib_b_m;
        const xA0 = spn.x_brg_start_m, xA1 = spn.x_brg_end_m, LA = spn.L_eff_brg_m;
        const nSegA = 28;
        const hTie = 1.10;
        const archZAt = xCh => {
          const u = clamp((xCh - xA0) / Math.max(1e-6, LA), 0, 1);
          return (frlAt(xCh) - D + hTie * 0.65) + 4 * fRise * u * (1 - u);
        };

        [-btA / 2, +btA / 2].forEach(yRib => {
          // Steel Box Tie-Girder along Deck Edge (bottom face at frlAt(x) - D = zSoffit -> 0.0mm air gap on bearings!)
          addMemberBeam3D([xS, yRib, frlAt(xS) - D + hTie / 2], [xE, yRib, frlAt(xE) - D + hTie / 2], bRib * 0.76, hTie, mats.steelBlue, true);
          // Smooth Parabolic Box Arch Rib
          for (let s = 0; s < nSegA; s++) {
            const xa = xA0 + (LA * s) / nSegA, xb = xA0 + (LA * (s + 1)) / nSegA;
            addMemberBeam3D([xa, yRib, archZAt(xa)], [xb, yRib, archZAt(xb)], bRib, bRib, mats.steelBlue, true);
          }
        });

        // Vertical High-Tensile Hanger Pairs + Transverse Steel Floorbeams + Overhead K-Arch Wind Bracing (where clear height > 5.5m)
        const nHang = Math.max(6, Math.round(LA / Math.max(6.0, ls.hanger_sp_m)));
        for (let h = 1; h < nHang; h++) {
          const xh = xA0 + (LA * h) / nHang;
          const zTie = frlAt(xh) - 0.55;
          const zRib = archZAt(xh);
          // Transverse steel floorbeam under deck
          addMemberBeam3D([xh, -btA / 2, zTie - 0.25], [xh, +btA / 2, zTie - 0.25], 0.36, 0.62, mats.steelBrace, true);
          // Twin vertical hangers
          [-btA / 2, +btA / 2].forEach(yRib => {
            if (zRib > zTie + 0.8) addCable3D([xh, yRib, zTie + 0.15], [xh, yRib, zRib - bRib * 0.35], 0.045, true);
          });
          // Overhead transverse arch bracing strut (leaving 5.5m vehicular clearance near portals!)
          if (zRib - frlAt(xh) > 5.8) {
            addMemberBeam3D([xh, -btA / 2, zRib], [xh, +btA / 2, zRib], bRib * 0.55, bRib * 0.55, mats.steelBrace, true);
            const xNext = xA0 + (LA * (h + 1)) / nHang;
            if (h < nHang - 1 && archZAt(xNext) - frlAt(xNext) > 5.8) {
              const zMidN = archZAt(xNext);
              addMemberBeam3D([xh, -btA / 2, zRib], [xNext, 0, zMidN], bRib * 0.38, bRib * 0.38, mats.steelBrace, true, false);
              addMemberBeam3D([xh, +btA / 2, zRib], [xNext, 0, zMidN], bRib * 0.38, bRib * 0.38, mats.steelBrace, true, false);
            }
          }
        }
      }

      // ---- 9. `cs` & `susp` : Streamlined Aerodynamic Twin-Edge / Orthotropic Steel Box Deck Spine ----
      else if (stp === "cs" || stp === "susp") {
        const isCompCS = stp === "cs" && geo.longspan_spec.cs_composite;
        if (isCompCS) {
          // Steel Twin-Edge Girders + Cross Floorbeams at 5m spacing (lofted along frlAt -> exact bearing soffit!)
          [-W / 2 + 0.45, +W / 2 - 0.45].forEach(yEdge => {
            const egGeom = buildLoftedSolid(deckSts, xCh => [
              [yEdge - 0.35, frlAt(xCh) - D], [yEdge + 0.35, frlAt(xCh) - D],
              [yEdge + 0.35, frlAt(xCh) - wcThk - ds], [yEdge - 0.35, frlAt(xCh) - wcThk - ds],
            ], true);
            addSolid(egGeom, mats.steelBlue);
          });
          const nCb = Math.max(4, Math.min(45, Math.round(Lg / 5.0)));
          for (let c = 0; c <= nCb; c++) {
            const xc = xS + (Lg * c) / nCb;
            addMemberBeam3D([xc, -W / 2 + 0.5, frlAt(xc) - D * 0.55], [xc, +W / 2 - 0.5, frlAt(xc) - D * 0.55], 0.30, D * 0.68, mats.steelBrace, true, false);
          }
        } else {
          // Streamlined Aerodynamic Hexagonal Closed Box Spine (PSC for `cs`, Orthotropic Steel for `susp`)!
          const aeroGeom = buildLoftedSolid(deckSts, xCh => {
            const zTopA = frlAt(xCh) - wcThk - ds;
            const zBotA = frlAt(xCh) - D;
            const zNose = 0.55 * zTopA + 0.45 * zBotA;
            return [
              [-W * 0.34, zBotA],
              [+W * 0.34, zBotA],
              [+W * 0.50, zNose],
              [+W * 0.46, zTopA],
              [-W * 0.46, zTopA],
              [-W * 0.50, zNose],
            ];
          }, true);
          addSolid(aeroGeom, stp === "susp" ? mats.steelBlue : mats.girderConc);
        }
      }

      // Span Callout Tag
      state3d.labelsData.push({
        pt: mapPt((spn.ch_start_m + spn.ch_end_m) / 2, 0, frlAt((spn.ch_start_m + spn.ch_end_m) / 2) + Math.max(1.6, geo.total_length_m * 0.012), false),
        text: `Span ${spn.index}: ${spn.L_c2c_m.toFixed(1)} m`,
        kind: "span",
      });
    });

    // -----------------------------------------------------------------------
    // A2. LONG-SPAN STAY CABLES (`cs`, `extra`) & SUSPENSION CABLES + ANCHORAGES (`susp`)
    // -----------------------------------------------------------------------
    if ((geo.bridge_type === "cs" || geo.bridge_type === "extra") && geo.piers.length >= 2) {
      const ls = geo.longspan_spec;
      const cabRad = Math.max(0.055, geo.total_length_m * 0.00018);
      const yAnchorPlanes = [-ls.pylon_dist_m / 2, +ls.pylon_dist_m / 2];
      const yDeckEdges = [-W / 2 + 0.32, +W / 2 - 0.32];

      // Build deterministic stay pairs around P1 (sgnMain = +1, sgnBack = -1) & P2 (sgnMain = -1, sgnBack = +1)
      geo.piers.slice(0, 2).forEach((pyl, pIdx) => {
        const xp = pyl.chainage_m;
        const sgnMain = pIdx === 0 ? +1 : -1;
        const hp = ls.hp_above_deck_m;
        let staysList = ls.stays && ls.stays.length ? ls.stays : null;
        if (!staysList) {
          staysList = [];
          const sd = geo.bridge_type === "extra" ? Math.max(5, ls.Lm_m / 24) : 10;
          const x0St = geo.bridge_type === "extra" ? 10 : 12;
          const nM = Math.max(3, Math.floor((ls.Lm_m / 2 - 4 - x0St) / sd) + 1);
          for (let i = 0; i < nM; i++) {
            const xDist = x0St + i * sd;
            const hRel = ls.stay_arrangement === "fan" ? (hp - 1.2)
              : ls.stay_arrangement === "harp" ? Math.max(3.0, (xDist / (ls.Lm_m / 2 - 4)) * (hp - 1.2))
              : (0.58 * (hp - 1.2) + 0.42 * (hp - 1.2) * (nM > 1 ? i / (nM - 1) : 1));
            staysList.push({ side: "main", x: xDist, h: hRel });
            if (xDist <= ls.Ls_m - 2.5) staysList.push({ side: "back", x: xDist, h: hRel });
          }
        }
        staysList.forEach(st => {
          const dirX = st.side === "main" ? sgnMain : -sgnMain;
          const xDeck = xp + dirX * st.x;
          if (xDeck < geo.x0_chainage_m + 1.0 || xDeck > geo.x0_chainage_m + geo.total_length_m - 1.0) return;
          const zDeck = pyl.frl_m - 0.25;
          const zTowerAnchor = pyl.frl_m + st.h;
          for (let pl = 0; pl < 2; pl++) {
            addCable3D([xp, yAnchorPlanes[pl], zTowerAnchor], [xDeck, yDeckEdges[pl], zDeck], cabRad, true);
          }
        });
      });
    } else if (geo.bridge_type === "susp" && geo.piers.length >= 2) {
      const ls = geo.longspan_spec;
      const p1 = geo.piers[0], p2 = geo.piers[1];
      const ab1 = geo.abutments[0], ab2 = geo.abutments[1];
      const yCabPlanes = [-ls.pylon_dist_m / 2, +ls.pylon_dist_m / 2];
      const zSaddle1 = p1.pylon_top_rl_m - 0.8, zSaddle2 = p2.pylon_top_rl_m - 0.8;
      const fSag = ls.sag_m;
      const mainCabRad = Math.max(0.18, ls.Lm_m * 0.00045);
      const hangRad = Math.max(0.045, ls.Lm_m * 0.00012);

      // Massive Gravity Concrete Cable Anchorage Blocks behind A1 & A2!
      const anchSide = Math.max(9.0, Math.cbrt(ls.anchorage_vol_m3));
      const xAnc1 = ab1.chainage_m - anchSide * 0.95;
      const xAnc2 = ab2.chainage_m + anchSide * 0.95;
      [
        { xc: xAnc1, abRef: ab1, sgn: -1 },
        { xc: xAnc2, abRef: ab2, sgn: +1 },
      ].forEach(anc => {
        const zAncTop = anc.abRef.frl_m + 1.4;
        const zAncBot = Math.min(anc.abRef.gl_m - 3.5, anc.abRef.foundation.cap_bot_rl_m);
        addSkewBox(
          anc.xc - anchSide * 0.55, anc.xc + anchSide * 0.55,
          -ls.pylon_dist_m * 0.62, +ls.pylon_dist_m * 0.62,
          zAncBot, zAncTop, mats.fndConc, true
        );
        state3d.labelsData.push({
          pt: mapPt(anc.xc, 0, zAncTop + 2.2, true),
          text: `Gravity Anchorage (${Math.round(ls.anchorage_vol_m3)} m³)`,
          kind: "abut",
        });
      });

      // Dual Main Parabolic Suspension Cables (Main Span + Side Back-Stays) + Vertical Suspender Pairs every ~12m!
      const zCabMain = xCh => {
        const u = clamp((xCh - p1.chainage_m) / Math.max(1e-6, p2.chainage_m - p1.chainage_m), 0, 1);
        const zChord = zSaddle1 + u * (zSaddle2 - zSaddle1);
        return zChord - 4 * fSag * u * (1 - u);
      };
      const zCabSide1 = xCh => {
        const u = clamp((xCh - xAnc1) / Math.max(1e-6, p1.chainage_m - xAnc1), 0, 1);
        return (ab1.frl_m + 0.6) + u * (zSaddle1 - (ab1.frl_m + 0.6)) - 0.14 * fSag * 4 * u * (1 - u);
      };
      const zCabSide2 = xCh => {
        const u = clamp((xCh - p2.chainage_m) / Math.max(1e-6, xAnc2 - p2.chainage_m), 0, 1);
        return zSaddle2 + u * ((ab2.frl_m + 0.6) - zSaddle2) - 0.14 * fSag * 4 * u * (1 - u);
      };

      yCabPlanes.forEach(yCab => {
        const nSegM = 36, nSegS = 16;
        for (let s = 0; s < nSegS; s++) {
          const xa = xAnc1 + ((p1.chainage_m - xAnc1) * s) / nSegS;
          const xb = xAnc1 + ((p1.chainage_m - xAnc1) * (s + 1)) / nSegS;
          addCable3D([xa, yCab, zCabSide1(xa)], [xb, yCab, zCabSide1(xb)], mainCabRad, true);
        }
        for (let s = 0; s < nSegM; s++) {
          const xa = p1.chainage_m + ((p2.chainage_m - p1.chainage_m) * s) / nSegM;
          const xb = p1.chainage_m + ((p2.chainage_m - p1.chainage_m) * (s + 1)) / nSegM;
          addCable3D([xa, yCab, zCabMain(xa)], [xb, yCab, zCabMain(xb)], mainCabRad, true);
        }
        for (let s = 0; s < nSegS; s++) {
          const xa = p2.chainage_m + ((xAnc2 - p2.chainage_m) * s) / nSegS;
          const xb = p2.chainage_m + ((xAnc2 - p2.chainage_m) * (s + 1)) / nSegS;
          addCable3D([xa, yCab, zCabSide2(xa)], [xb, yCab, zCabSide2(xb)], mainCabRad, true);
        }
      });

      // Vertical Suspender Hangers across Main Span & Side Spans
      const hStep = Math.max(10.0, ls.hanger_sp_m);
      for (let xh = ab1.chainage_m + hStep; xh <= ab2.chainage_m - hStep * 0.5; xh += hStep) {
        if (Math.abs(xh - p1.chainage_m) < hStep * 0.45 || Math.abs(xh - p2.chainage_m) < hStep * 0.45) continue;
        const zCab = xh < p1.chainage_m ? zCabSide1(xh) : xh <= p2.chainage_m ? zCabMain(xh) : zCabSide2(xh);
        const zDeckAttach = p1.frl_m - 0.15;
        if (zCab > zDeckAttach + 1.2) {
          [-W / 2 + 0.35, +W / 2 - 0.35].forEach((yDk, idxPl) => {
            addCable3D([xh, yDk, zDeckAttach], [xh, yCabPlanes[idxPl], zCab], hangRad, true);
          });
        }
      }
    }

    // -----------------------------------------------------------------------
    // B. CHANNEL-ALIGNED SUBSTRUCTURE & FOUNDATION HELPERS
    // -----------------------------------------------------------------------
    function buildChannelLoftedSolid(x0, uStations, ringFn) {
      const nSt = uStations.length;
      const rings3 = uStations.map((uN, si) => ringFn(uN, si).map(([vF, zR]) => mapChannelPt(x0, uN, vF, zR)));
      const nP = rings3[0].length;
      const pos = [], idx = [];
      for (let si = 0; si < nSt; si++) {
        for (let pi = 0; pi < nP; pi++) {
          const v = rings3[si][pi];
          pos.push(v.x, v.y, v.z);
        }
      }
      for (let si = 0; si < nSt - 1; si++) {
        const a0 = si * nP, b0 = (si + 1) * nP;
        for (let pi = 0; pi < nP; pi++) {
          const pn = (pi + 1) % nP;
          idx.push(a0 + pi, b0 + pi, b0 + pn, a0 + pi, b0 + pn, a0 + pn);
        }
      }
      [0, nSt - 1].forEach((si, endFlag) => {
        const ring2 = ringFn(uStations[si], si);
        const contour = ring2.map(([vF, zR]) => new THREE.Vector2(vF, zR));
        const tris = THREE.ShapeUtils.triangulateShape(contour, []);
        const base = si * nP;
        tris.forEach(t => {
          if (endFlag === 0) idx.push(base + t[0], base + t[2], base + t[1]);
          else idx.push(base + t[0], base + t[1], base + t[2]);
        });
      });
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      return g;
    }

    function addChannelBox(x0, u0, u1, v0, v1, z0, z1, mat, group) {
      // Explicit outward-wound flat-shaded box in channel coordinates (eliminates inverted/hollow Well Cap & smooth stem shading!)
      const uLo = Math.min(u0, u1), uHi = Math.max(u0, u1);
      const vLo = Math.min(v0, v1), vHi = Math.max(v0, v1);
      const zLo = Math.min(z0, z1), zHi = Math.max(z0, z1);
      if (uHi - uLo < 1e-4 || vHi - vLo < 1e-4 || zHi - zLo < 1e-4) return null;
      const pts8 = [
        mapChannelPt(x0, uLo, vLo, zLo), // 0
        mapChannelPt(x0, uHi, vLo, zLo), // 1
        mapChannelPt(x0, uHi, vHi, zLo), // 2
        mapChannelPt(x0, uLo, vHi, zLo), // 3
        mapChannelPt(x0, uLo, vLo, zHi), // 4
        mapChannelPt(x0, uHi, vLo, zHi), // 5
        mapChannelPt(x0, uHi, vHi, zHi), // 6
        mapChannelPt(x0, uLo, vHi, zHi), // 7
      ];
      // Verify outward orientation in Three.js space (mapChannelPt maps v -> -Z so cross((p1-p0),(p3-p0)).y > 0!)
      const e1 = pts8[1].clone().sub(pts8[0]);
      const e2 = pts8[3].clone().sub(pts8[0]);
      const e3 = pts8[4].clone().sub(pts8[0]);
      const flip = e1.clone().cross(e2).dot(e3) < 0;
      const pos = [];
      pts8.forEach(p => pos.push(p.x, p.y, p.z));
      const rawFaces = [
        [0, 3, 2, 1], // bottom (-Y)
        [4, 5, 6, 7], // top (+Y)
        [0, 1, 5, 4], // vLo (+Z)
        [1, 2, 6, 5], // uHi (+X)
        [2, 3, 7, 6], // vHi (-Z)
        [3, 0, 4, 7], // uLo (-X)
      ];
      const idx = [];
      rawFaces.forEach(([a, b, c, d]) => {
        if (!flip) idx.push(a, b, c, a, c, d);
        else idx.push(a, c, b, a, d, c);
      });
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      const gFlat = g.toNonIndexed();
      gFlat.computeVertexNormals();
      return addSolid(gFlat, mat, group);
    }

    function addChannelVertCylinder(x0, uNorm, vFlow, radius, zBot, zTop, segs, mat, group) {
      const h = Math.max(0.05, zTop - zBot);
      const cg = new THREE.CylinderGeometry(radius, radius, h, segs || 24);
      const pMid = mapChannelPt(x0, uNorm, vFlow, (zBot + zTop) / 2);
      cg.translate(pMid.x, pMid.y, pMid.z);
      return addSolid(cg, mat, group);
    }

    function addChannelVertFrustumCyl(x0, uNorm, vFlow, rBot, rTop, zBot, zTop, segs, mat, group) {
      const h = Math.max(0.03, zTop - zBot);
      const cg = new THREE.CylinderGeometry(Math.max(0.02, rTop), Math.max(0.02, rBot), h, segs || 24);
      const pMid = mapChannelPt(x0, uNorm, vFlow, (zBot + zTop) / 2);
      cg.translate(pMid.x, pMid.y, pMid.z);
      return addSolid(cg, mat, group);
    }

    // Watertight sloped-top 3D frustum in channel coords: vertical skirt [zBot..zShoulder] + tapered upper frustum [zShoulder..zTop]
    function addChannelFrustum(x0, u0, u1, v0, v1, tu0, tu1, tv0, tv1, zBot, zShoulder, zTop, mat, group) {
      const hasSkirt = zShoulder > zBot + 0.015;
      const hasSlope = zTop > zShoulder + 0.015;
      const rings = [];
      rings.push([
        mapChannelPt(x0, u0, v0, zBot), mapChannelPt(x0, u1, v0, zBot),
        mapChannelPt(x0, u1, v1, zBot), mapChannelPt(x0, u0, v1, zBot),
      ]);
      if (hasSkirt) {
        rings.push([
          mapChannelPt(x0, u0, v0, zShoulder), mapChannelPt(x0, u1, v0, zShoulder),
          mapChannelPt(x0, u1, v1, zShoulder), mapChannelPt(x0, u0, v1, zShoulder),
        ]);
      }
      if (hasSlope) {
        rings.push([
          mapChannelPt(x0, tu0, tv0, zTop), mapChannelPt(x0, tu1, tv0, zTop),
          mapChannelPt(x0, tu1, tv1, zTop), mapChannelPt(x0, tu0, tv1, zTop),
        ]);
      }
      const pos = [], idx = [];
      rings.forEach(rk => rk.forEach(p => pos.push(p.x, p.y, p.z)));
      for (let r = 0; r < rings.length - 1; r++) {
        const a0 = r * 4, b0 = (r + 1) * 4;
        for (let k = 0; k < 4; k++) {
          const kn = (k + 1) % 4;
          idx.push(a0 + k, a0 + kn, b0 + kn, a0 + k, b0 + kn, b0 + k);
        }
      }
      // Bottom & Top caps
      idx.push(0, 3, 2, 0, 2, 1);
      const top0 = (rings.length - 1) * 4;
      idx.push(top0, top0 + 1, top0 + 2, top0, top0 + 2, top0 + 3);
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      const gFlat = g.toNonIndexed();
      gFlat.computeVertexNormals();
      return addSolid(gFlat, mat, group);
    }

    // Extrude any 2D (u, z) longitudinal profile along transverse channel width [v0..v1] with crisp flat side normals!
    function addChannelProfileAlongV(x0, v0, v1, uzRing, mat, group) {
      const nP = uzRing.length;
      if (nP < 3) return null;
      const vLo = Math.min(v0, v1), vHi = Math.max(v0, v1);
      const pos = [], idx = [];
      [vLo, vHi].forEach(vf => {
        uzRing.forEach(([uN, zR]) => {
          const p = mapChannelPt(x0, uN, vf, zR);
          pos.push(p.x, p.y, p.z);
        });
      });
      for (let k = 0; k < nP; k++) {
        const kn = (k + 1) % nP;
        idx.push(k, nP + k, nP + kn, k, nP + kn, kn);
      }
      const contour = uzRing.map(([uN, zR]) => new THREE.Vector2(uN, zR));
      const tris = THREE.ShapeUtils.triangulateShape(contour, []);
      tris.forEach(t => {
        idx.push(t[0], t[2], t[1]);
        idx.push(nP + t[0], nP + t[1], nP + t[2]);
      });
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      const gFlat = g.toNonIndexed();
      gFlat.computeVertexNormals();
      return addSolid(gFlat, mat, group);
    }

    // Extrude any 2D (u, v) horizontal plan polygon vertically [zBot..zTop] (used for pointed 60 deg cutwater piers)
    function addChannelPlanPrism(x0, uvRing, zBot, zTop, mat, group) {
      const nP = uvRing.length;
      if (nP < 3) return null;
      const pos = [], idx = [];
      [zBot, zTop].forEach(zr => {
        uvRing.forEach(([uN, vF]) => {
          const p = mapChannelPt(x0, uN, vF, zr);
          pos.push(p.x, p.y, p.z);
        });
      });
      for (let k = 0; k < nP; k++) {
        const kn = (k + 1) % nP;
        idx.push(k, kn, nP + kn, k, nP + kn, nP + k);
      }
      const contour = uvRing.map(([uN, vF]) => new THREE.Vector2(uN, vF));
      const tris = THREE.ShapeUtils.triangulateShape(contour, []);
      tris.forEach(t => {
        idx.push(t[0], t[2], t[1]);
        idx.push(nP + t[0], nP + t[1], nP + t[2]);
      });
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      const gFlat = g.toNonIndexed();
      gFlat.computeVertexNormals();
      return addSolid(gFlat, mat, group);
    }

    function getBearingYList() {
      if (geo.bearings && Array.isArray(geo.bearings.y_positions_m) && geo.bearings.y_positions_m.length) {
        return geo.bearings.y_positions_m;
      }
      return tb.girder_y_m;
    }

    function buildBearingRow(xSupCenter, dxEcc, zCapTop, zSoffit, yPositions, brgHOverride) {
      const prevTag = activeCompTag;
      activeCompTag = "bearing";
      const brg = geo.bearings;
      const brgHUse = (Number.isFinite(Number(brgHOverride)) && Number(brgHOverride) > 0.03) ? Number(brgHOverride) : brg.brg_h_m;
      const soleThk = Math.min(0.032, brgHUse * 0.20);
      const pedTop = zSoffit - brgHUse;
      const uBrg = dxEcc * cosSkew;
      const bStyle = shp.bearing_style || "auto";
      const inpBrg = String((geo.bearings && geo.bearings.type) || "auto").toLowerCase();
      const resolvedBrg = (bStyle !== "auto")
        ? bStyle
        : ((inpBrg === "elastomeric" || inpBrg === "pot_ptfe" || inpBrg === "spherical")
            ? inpBrg
            : ((maxSpanL >= 22.0 || ["psci", "box", "splate", "sbox", "truss", "arch", "cs", "extra", "susp"].includes(geo.bridge_type)) ? "pot_ptfe" : "elastomeric"));
      const usePedChamfer = shp.pedestal_chamfer !== false;
      const bronzeMat = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.62, roughness: 0.28 });

      yPositions.forEach(yg => {
        // Exact orthogonal inverse of mapChannelPt so (xSupCenter, uBrg, vBrg) === (xSupCenter + dxEcc + yg*tanSkew, yg)!
        const vBrg = dxEcc * sinSkew + yg * secSkew;
        const zSoffitYg = zSoffit + girderOneWayLift(yg);
        const pedTopYg = zSoffitYg - brgHUse;
        if (pedTopYg > zCapTop + 0.015) {
          const ch = usePedChamfer ? Math.min(0.045, (pedTopYg - zCapTop) * 0.25) : 0;
          if (ch > 0.01) {
            addChannelFrustum(
              xSupCenter,
              uBrg - brg.ped_l_m / 2, uBrg + brg.ped_l_m / 2,
              vBrg - brg.ped_w_m / 2, vBrg + brg.ped_w_m / 2,
              uBrg - brg.ped_l_m / 2 + ch, uBrg + brg.ped_l_m / 2 - ch,
              vBrg - brg.ped_w_m / 2 + ch, vBrg + brg.ped_w_m / 2 - ch,
              zCapTop, pedTopYg - ch, pedTopYg, mats.pedestal, state3d.bridgeGroup
            );
          } else {
            addChannelBox(
              xSupCenter,
              uBrg - brg.ped_l_m / 2, uBrg + brg.ped_l_m / 2,
              vBrg - brg.ped_w_m / 2, vBrg + brg.ped_w_m / 2,
              zCapTop, pedTopYg, mats.pedestal, state3d.bridgeGroup
            );
          }
        }
        if (resolvedBrg === "spherical") {
          // IRC:83 Part IV Spherical Bearing: Heavy square steel plates + Wide Bronze/PTFE Spherical Calotte Dome!
          const sphPlate = Math.min(0.038, brgHUse * 0.20);
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m * 0.56, uBrg + brg.brg_l_m * 0.56, vBrg - brg.brg_w_m * 0.56, vBrg + brg.brg_w_m * 0.56, pedTopYg, pedTopYg + sphPlate, mats.steelBlue, state3d.bridgeGroup);
          const rSph = Math.min(brg.brg_l_m, brg.brg_w_m) * 0.44;
          const zMidS = pedTopYg + sphPlate + (zSoffitYg - sphPlate - (pedTopYg + sphPlate)) * 0.52;
          addChannelVertCylinder(xSupCenter, uBrg, vBrg, rSph, pedTopYg + sphPlate, zMidS, 24, bronzeMat, state3d.bridgeGroup);
          addChannelVertCylinder(xSupCenter, uBrg, vBrg, rSph * 0.78, zMidS, zSoffitYg - sphPlate, 24, mats.steelBrace, state3d.bridgeGroup);
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m * 0.56, uBrg + brg.brg_l_m * 0.56, vBrg - brg.brg_w_m * 0.56, vBrg + brg.brg_w_m * 0.56, zSoffitYg - sphPlate, zSoffitYg, mats.steelBlue, state3d.bridgeGroup);
        } else if (resolvedBrg === "pot_ptfe") {
          // IRC:83 Part III POT-PTFE Bearing: Bottom/Top steel plates + Cylindrical Steel Pot Drum + PTFE Piston
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m * 0.56, uBrg + brg.brg_l_m * 0.56, vBrg - brg.brg_w_m * 0.56, vBrg + brg.brg_w_m * 0.56, pedTopYg, pedTopYg + soleThk, mats.steelBlue, state3d.bridgeGroup);
          const rPot = Math.min(brg.brg_l_m, brg.brg_w_m) * 0.44;
          const zMidB = pedTopYg + soleThk + (zSoffitYg - soleThk - (pedTopYg + soleThk)) * 0.62;
          addChannelVertCylinder(xSupCenter, uBrg, vBrg, rPot, pedTopYg + soleThk, zMidB, 22, mats.steelBrace, state3d.bridgeGroup);
          addChannelVertCylinder(xSupCenter, uBrg, vBrg, rPot * 0.84, zMidB, zSoffitYg - soleThk, 22, mats.neoprene, state3d.bridgeGroup);
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m * 0.56, uBrg + brg.brg_l_m * 0.56, vBrg - brg.brg_w_m * 0.56, vBrg + brg.brg_w_m * 0.56, zSoffitYg - soleThk, zSoffitYg, mats.steelBlue, state3d.bridgeGroup);
        } else {
          // IRC:83 Part II Laminated Elastomeric Pad: Thin grout bedding + Rectangular ribbed black neoprene pad!
          const bedT = Math.min(0.015, brgHUse * 0.18);
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m * 0.52, uBrg + brg.brg_l_m * 0.52, vBrg - brg.brg_w_m * 0.52, vBrg + brg.brg_w_m * 0.52, pedTopYg, pedTopYg + bedT, mats.steelBlue, state3d.bridgeGroup);
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m / 2, uBrg + brg.brg_l_m / 2, vBrg - brg.brg_w_m / 2, vBrg + brg.brg_w_m / 2, pedTopYg + bedT, zSoffitYg - bedT, mats.neoprene, state3d.bridgeGroup);
          // Steel lamination shim band at mid-height for clear visual recognition
          const zShim = 0.5 * (pedTopYg + zSoffitYg);
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m * 0.51, uBrg + brg.brg_l_m * 0.51, vBrg - brg.brg_w_m * 0.51, vBrg + brg.brg_w_m * 0.51, zShim - 0.006, zShim + 0.006, mats.steelBlue, state3d.bridgeGroup);
          addChannelBox(xSupCenter, uBrg - brg.brg_l_m * 0.52, uBrg + brg.brg_l_m * 0.52, vBrg - brg.brg_w_m * 0.52, vBrg + brg.brg_w_m * 0.52, zSoffitYg - bedT, zSoffitYg, mats.steelBlue, state3d.bridgeGroup);
        }
      });
      // Flat 450x450 Jacking Pad Locations centered cleanly between adjacent bearings (SUB01 CL OF JACK @ Y = +-1500!)
      const ySorted = yPositions.slice().sort((a, b) => a - b);
      for (let ji = 0; ji < ySorted.length - 1; ji++) {
        const ygMid = 0.5 * (ySorted[ji] + ySorted[ji + 1]);
        const vJackMid = dxEcc * sinSkew + ygMid * secSkew;
        addChannelBox(xSupCenter, uBrg - 0.225, uBrg + 0.225, vJackMid - 0.225, vJackMid + 0.225, zCapTop, zCapTop + 0.015, mats.jackPad, state3d.bridgeGroup);
      }
      activeCompTag = prevTag;
    }

    function addChannelHollowAnnulus(x0, uNorm, vFlow, rOutBot, rOutTop, rInBot, rInTop, zBot, zTop, segs, mat, group) {
      const n = Math.max(12, segs || 26);
      const pos = [], idx = [];
      const pushRing = (rad, zVal) => {
        for (let k = 0; k < n; k++) {
          const ang = (2 * PI * k) / n;
          const p = mapChannelPt(x0, uNorm + rad * Math.cos(ang), vFlow + rad * Math.sin(ang), zVal);
          pos.push(p.x, p.y, p.z);
        }
      };
      pushRing(rOutBot, zBot); // 0
      pushRing(rOutTop, zTop); // 1
      pushRing(rInTop, zTop);  // 2
      pushRing(rInBot, zBot);  // 3
      for (let b = 0; b < 4; b++) {
        const a0 = b * n;
        const b0 = ((b + 1) % 4) * n;
        for (let k = 0; k < n; k++) {
          const kn = (k + 1) % n;
          idx.push(a0 + k, a0 + kn, b0 + kn, a0 + k, b0 + kn, b0 + k);
        }
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      return addSolid(g, mat, group);
    }

    function buildFoundation3D(xCenter, fnd, labelTag, fndCtx) {
      const prevTag = activeCompTag;
      activeCompTag = "found";
      const ctx = fndCtx || {};
      // F-07: Rectangular well cap width MUST always be >= D_outer_m + 0.40 (never narrower than the well!)
      const effCapWLong = fnd.kind === "well"
        ? Math.max(fnd.cap_w_long_m, (fnd.D_outer_m || 0) + 0.40)
        : fnd.cap_w_long_m;
      const hw = effCapWLong / 2;
      const hl = fnd.cap_l_trans_m / 2;
      const uOff = Number(fnd.u_offset_m || 0);
      const u0 = uOff - hw, u1 = uOff + hw;
      const v0 = -hl, v1 = +hl;
      const zBot = fnd.cap_bot_rl_m;
      const zTop = fnd.cap_top_rl_m;
      const fH = Math.max(0.4, zTop - zBot);
      const isOpen = fnd.kind !== "pile" && fnd.kind !== "well";
      const fProf = shp.footing_profile || "sloped";
      const edgeRatio = clamp(Number(shp.footing_edge_ratio || fnd.edge_ratio || 0.50), 0.35, 0.80);

      // 150mm PCC M15 Leveling Course projecting 150mm beyond footing perimeter
      addChannelBox(xCenter, u0 - 0.15, u1 + 0.15, v0 - 0.15, v1 + 0.15, zBot - 0.15, zBot, mats.pccMat, state3d.bridgeGroup);

      if (isOpen && fProf === "sloped") {
        // Standard IRC:78 Sloped-Top Frustum Footing with flat shuttering bench collar around stem/pier!
        const zShoulder = zBot + Math.max(0.35, fH * edgeRatio);
        const collar = clamp(Number(shp.footing_collar_mm || 220) / 1000, 0.15, 0.35);
        const stemHalfU = Math.max(0.35, Number(ctx.stemHalfU || 0.50));
        const tu0 = clamp(-stemHalfU - collar, u0 + 0.12, u1 - 0.24);
        const tu1 = clamp(+stemHalfU + collar, tu0 + 0.24, u1 - 0.12);
        let tv0 = v0, tv1 = v1;
        if (ctx.isAbut) {
          // Abutment raft/open footing: full stem width + gentle end taper (~0.25m) so toe & heel slope crisply!
          const endIn = Math.min(0.35, Math.max(0.0, (hl - Number(ctx.stemHalfV || (hl - 0.25))) * 0.85));
          tv0 = v0 + endIn;
          tv1 = v1 - endIn;
        } else {
          // Pier open footing: 4-way hipped frustum plateau around pier wall/columns + collar!
          const pHalfV = clamp(Number(ctx.stemHalfV || (hl * 0.55)) + collar, 0.55, hl - 0.15);
          tv0 = -pHalfV;
          tv1 = +pHalfV;
        }
        addChannelFrustum(xCenter, u0, u1, v0, v1, tu0, tu1, tv0, tv1, zBot, zShoulder, zTop, mats.fndConc, state3d.bridgeGroup);
      } else if (isOpen && fProf === "stepped") {
        // Two-tier stepped open footing
        const zStep = zBot + Math.max(0.35, fH * edgeRatio);
        addChannelBox(xCenter, u0, u1, v0, v1, zBot, zStep, mats.fndConc, state3d.bridgeGroup);
        const stemHalfU = Math.max(0.35, Number(ctx.stemHalfU || 0.50));
        const su0 = clamp(-stemHalfU - 0.55, u0 + 0.15, u1 - 0.30);
        const su1 = clamp(+stemHalfU + 0.55, su0 + 0.30, u1 - 0.15);
        const pHalfV = ctx.isAbut ? (hl - 0.20) : clamp(Number(ctx.stemHalfV || (hl * 0.60)) + 0.45, 0.70, hl - 0.20);
        addChannelBox(xCenter, su0, su1, -pHalfV, +pHalfV, zStep, zTop, mats.fndConc, state3d.bridgeGroup);
      } else if (fnd.kind === "pile" && fProf !== "flat") {
        // Pile Cap: uniform structural depth with crisp 75mm top edge chamfer
        const ch = 0.075;
        addChannelFrustum(xCenter, u0, u1, v0, v1, u0 + ch, u1 - ch, v0 + ch, v1 - ch, zBot, zTop - ch, zTop, mats.fndConc, state3d.bridgeGroup);
      } else {
        addChannelBox(xCenter, u0, u1, v0, v1, zBot, zTop, mats.fndConc, state3d.bridgeGroup);
      }

      if (fnd.kind === "pile") {
        // K-250: Standardize concrete pile embedment into pile cap to 75 mm (0.075 m, IS:2911 Cl. 6.12.7) matching bottom mat clearance!
        const rP = fnd.Dp / 2;
        for (let ix = 0; ix < fnd.n_long; ix++) {
          const uN = uOff + (ix - (fnd.n_long - 1) / 2) * fnd.pitch_long_m;
          for (let iy = 0; iy < fnd.n_trans; iy++) {
            const vF = (iy - (fnd.n_trans - 1) / 2) * fnd.pitch_trans_m;
            addChannelVertCylinder(xCenter, uN, vF, rP, fnd.toe_rl_m, fnd.cap_bot_rl_m + 0.075, 20, mats.fndConc);
          }
        }
      } else if (fnd.kind === "well") {
        const rOut = fnd.D_outer_m / 2;
        const rIn = clamp((fnd.D_inner_m || (fnd.D_outer_m - 1.4)) / 2, 0.45, rOut - 0.35);
        const rShoeIn = Math.max(rIn + 0.08, rOut - 0.14);
        const stepV = fnd.n_wells > 1 ? fnd.D_outer_m + 1.0 : 0;
        const curbH = Math.min(2.0, Math.max(0.9, (fnd.cap_bot_rl_m - fnd.toe_rl_m) * 0.16));
        for (let w = 0; w < fnd.n_wells; w++) {
          const vW = (w - (fnd.n_wells - 1) / 2) * stepV;
          // F-07: Hollow steining with vertical outer wall (rOut) & hollow dredge bore (rIn)
          addChannelHollowAnnulus(xCenter, uOff, vW, rOut, rOut, rIn, rIn, fnd.toe_rl_m + curbH, fnd.cap_bot_rl_m, 26, mats.fndConc);
          // IRC:78 well curb: VERTICAL outer face (rOut at toe AND top -> zero WL1 protrusion!) with inner beveled cutting-edge recess
          addChannelHollowAnnulus(xCenter, uOff, vW, rOut, rOut, rShoeIn, rIn, fnd.toe_rl_m, fnd.toe_rl_m + curbH, 26, mats.steelBrace);
        }
      }
      if (labelTag) {
        state3d.labelsData.push({
          pt: mapChannelPt(xCenter, uOff, hl + 0.8, fnd.toe_rl_m + 0.6),
          text: `${labelTag} Toe RL ${fnd.toe_rl_m.toFixed(2)}m`,
          kind: "fnd",
        });
      }
      activeCompTag = prevTag;
    }

    // -----------------------------------------------------------------------
    // C. INTERMEDIATE PIERS & FULL-HEIGHT 3D H-FRAME PYLONS / TOWERS
    // -----------------------------------------------------------------------
    if (geo.bridge_type !== "boxb") {
      const yBrgs = getBearingYList();

      geo.piers.forEach(pr => {
        activeCompTag = "pier";
        const xp = pr.chainage_m;
        const hLSkew = (pr.cap_l_skew_m || pr.cap_l_trans_m * secSkew) / 2;
        const hWNorm = Math.max(pr.cap_w_long_m / 2, geo.bearings.pier_twin_offset_m * cosSkew + geo.bearings.ped_l_m * 0.65 + 0.25);

        if (pr.pier_type === "pylon") {
          // Full-Height 3D H-Frame / Portal Concrete Tower (`cs`, `extra`, `susp`)!
          const bl = pr.pylon_bl_m, bt = pr.pylon_bt_m;
          const zFndTop = pr.foundation.cap_top_rl_m;
          const zTopPyl = pr.pylon_top_rl_m;

          // Twin Hollow/Tapered Pylon Legs rising from Pile Cap to Tower Top!
          pr.col_y_m.forEach(yc => {
            const vLeg = yc * secSkew;
            addChannelBox(xp, -bl / 2, +bl / 2, vLeg - bt / 2, vLeg + bt / 2, zFndTop, zTopPyl, mats.subConc);
            // Saddle / Cap Finial at Tower Peak
            addChannelBox(xp, -bl * 0.56, +bl * 0.56, vLeg - bt * 0.56, vLeg + bt * 0.56, zTopPyl - 1.2, zTopPyl + 0.8, mats.pedestal);
          });

          // Lower Deck-Supporting Cross-Beam + Bearings
          const vInner = Math.abs(pr.col_y_m[0]) * secSkew + bt * 0.35;
          addChannelBox(xp, -bl * 0.46, +bl * 0.46, -vInner, +vInner, pr.z_cap_bot_m, pr.z_cap_top_m, mats.subConc);
          buildBearingRow(xp, 0.0, pr.z_cap_top_m, pr.z_soffit_m, yBrgs);

          // Upper & Intermediate Portal Cross-Struts (above vehicular clearance!)
          const hAbove = zTopPyl - pr.frl_m;
          if (hAbove > 14.0) {
            const zTopStrut = zTopPyl - Math.max(2.2, hAbove * 0.08);
            const hStrut = clamp(bl * 0.45, 1.6, 3.2);
            addChannelBox(xp, -bl * 0.38, +bl * 0.38, -vInner, +vInner, zTopStrut - hStrut, zTopStrut, mats.subConc);
            if (hAbove > 32.0) {
              const zMidStrut = pr.frl_m + Math.max(8.5, hAbove * 0.52);
              addChannelBox(xp, -bl * 0.35, +bl * 0.35, -vInner, +vInner, zMidStrut - hStrut * 0.85, zMidStrut, mats.subConc);
            }
          }

          buildFoundation3D(xp, pr.foundation, pr.name);
          state3d.labelsData.push({
            pt: mapChannelPt(xp, 0, 0, zTopPyl + 2.5),
            text: `${pr.name} Tower (Top RL ${zTopPyl.toFixed(1)}m · ${bl.toFixed(1)}×${bt.toFixed(1)}m)`,
            kind: "pier",
          });
          return;
        }

        // Standard Highway / River Pier Cap + Columns/Wall + Twin/Single Bearings (K-249 Stepped-Seat Transition Pier Solids!)
        const pcProf = shp.pier_cap_profile || "curved";
        const cwStyle = shp.pier_wall_cutwater || "semicircular";
        const zColBot = pr.foundation.cap_top_rl_m;
        const rShaft = pr.col_dia_m / 2;
        const isSteppedCap3D = Boolean(pr.is_stepped_cap && (pr.cap_step_m || 0) > 0.01 && !geo.continuous);
        const zCapTopLow = pr.z_cap_top_m;
        const zCapTopL = pr.z_cap_top_left_m != null ? pr.z_cap_top_left_m : zCapTopLow;
        const zCapTopR = pr.z_cap_top_right_m != null ? pr.z_cap_top_right_m : zCapTopLow;

        if (pr.pier_type === "wall") {
          // WALL PIER: Full-width shaft runs transversely (-vWallTip..+vWallTip) and is narrower longitudinally (±rShaft < ±hWNorm).
          // Pier Cap sits 100% FLUSH on the entire wall + cutwater top (0mm air gap & flush transverse tips per 13/14 ASTRA!) and flares/curves LONGITUDINALLY (±rShaft -> ±hWNorm)!
          const wSkewLen = pr.wall_len_skew_m || pr.wall_len_trans_m * secSkew;
          const rW = rShaft;
          const noseExt = cwStyle === "pointed" ? (rW * 1.45) : (cwStyle === "square" ? 0 : rW);
          const hwWall = Math.max(0.5, wSkewLen / 2 - noseExt);
          const vWallTip = hwWall + noseExt;
          const vCapHalf = Math.max(hLSkew, vWallTip);
          const capH = Math.max(0.45, zCapTopLow - pr.z_cap_bot_m);
          const capNoseH = Math.min(capH * 0.52, Math.max(0.32, capH * 0.44));
          const zNoseBotL = Math.max(pr.z_cap_bot_m + 0.12, zCapTopLow - capNoseH);
          const zNoseBotR = Math.max(pr.z_cap_bot_m + 0.12, zCapTopLow - capNoseH);
          const uCore = Math.min(hWNorm - 0.08, rW);
          const topEdgePts = isSteppedCap3D
            ? [[-hWNorm, zCapTopL], [0, zCapTopL], [0, zCapTopR], [+hWNorm, zCapTopR]]
            : [[-hWNorm, zCapTopLow], [+hWNorm, zCapTopLow]];

          let wallCapRingUZ;
          if (pcProf === "flat" || hWNorm <= uCore + 0.08) {
            wallCapRingUZ = [
              [-hWNorm, pr.z_cap_bot_m], [+hWNorm, pr.z_cap_bot_m],
              ...topEdgePts.slice().reverse(),
            ];
          } else if (pcProf === "curved") {
            // Smooth 8-segment Concave OT Fillet Curve separating overhanging longitudinal bearing seat from Wall Pier shaft!
            const nArc = 8;
            const pts = [];
            for (let k = 0; k <= nArc; k++) {
              const t = k / nArc; // 0 = (-uCore, z_cap_bot_m) -> 1 = (-hWNorm, zNoseBotL)
              const uVal = -uCore + (-hWNorm + uCore) * (1 - Math.sqrt(Math.max(0, 1 - t * t)));
              const zVal = pr.z_cap_bot_m + (zNoseBotL - pr.z_cap_bot_m) * t;
              pts.push([uVal, zVal]);
            }
            topEdgePts.forEach(p => pts.push(p));
            pts.push([+hWNorm, zNoseBotR]);
            for (let k = 1; k <= nArc; k++) {
              const t = 1 - k / nArc;
              const uVal = +uCore + (hWNorm - uCore) * (1 - Math.sqrt(Math.max(0, 1 - t * t)));
              const zVal = pr.z_cap_bot_m + (zNoseBotR - pr.z_cap_bot_m) * t;
              pts.push([uVal, zVal]);
            }
            wallCapRingUZ = pts;
          } else {
            // Linear 45-deg corbel haunch front & rear
            wallCapRingUZ = [
              [-uCore, pr.z_cap_bot_m],
              [-hWNorm, zNoseBotL],
              ...topEdgePts,
              [+hWNorm, zNoseBotR],
              [+uCore, pr.z_cap_bot_m],
            ];
          }
          // Ensure consistent CCW orientation in (u, z)
          let wArea = 0;
          for (let k = 0; k < wallCapRingUZ.length; k++) {
            const [ua, za] = wallCapRingUZ[k];
            const [ub, zb] = wallCapRingUZ[(k + 1) % wallCapRingUZ.length];
            wArea += ua * zb - ub * za;
          }
          if (wArea < 0) wallCapRingUZ = wallCapRingUZ.slice().reverse();
          addChannelProfileAlongV(xp, -vCapHalf, +vCapHalf, wallCapRingUZ, mats.subConc, state3d.bridgeGroup);

          // Outer Transverse Seismic Stoppers with 15mm dark elastomer buffer pad (raised cleanly on higher bench if stepped!)
          [-vCapHalf + 0.24, +vCapHalf - 0.24].forEach(vs => {
            const vPad = vs > 0 ? (vs - 0.215) : (vs + 0.20);
            if (isSteppedCap3D) {
              addChannelBox(xp, -hWNorm * 0.78, 0, vs - 0.20, vs + 0.20, zCapTopL, zCapTopL + 0.50, mats.subConc);
              addChannelBox(xp, -hWNorm * 0.72, -0.04, vPad, vPad + 0.015, zCapTopL + 0.05, zCapTopL + 0.45, mats.neoprene);
              addChannelBox(xp, 0, +hWNorm * 0.78, vs - 0.20, vs + 0.20, zCapTopR, zCapTopR + 0.50, mats.subConc);
              addChannelBox(xp, +0.04, +hWNorm * 0.72, vPad, vPad + 0.015, zCapTopR + 0.05, zCapTopR + 0.45, mats.neoprene);
            } else {
              addChannelBox(xp, -hWNorm * 0.72, +hWNorm * 0.72, vs - 0.20, vs + 0.20, zCapTopLow, zCapTopLow + 0.50, mats.subConc);
              addChannelBox(xp, -hWNorm * 0.65, +hWNorm * 0.65, vPad, vPad + 0.015, zCapTopLow + 0.05, zCapTopLow + 0.45, mats.neoprene);
            }
          });
        } else {
          // MULTI-COLUMN / HAMMERHEAD / SINGLE-COLUMN PIER: Transverse cantilever soffit starts cleanly OUTSIDE the outer shaft/column face!
          const vOuterCol = pr.pier_type === "hammer"
            ? (0.5 * (pr.wall_len_skew_m || (2.70 + pr.col_dia_m) * secSkew))
            : (pr.col_y_m.length > 1
              ? Math.abs(pr.col_y_m[pr.col_y_m.length - 1]) * secSkew + rShaft
              : rShaft);
          const vShoulder = Math.min(hLSkew - 0.15, vOuterCol + 0.06);
          const tipDrop = pr.pier_type === "hammer" ? pr.cap_h_m * 0.42 : pr.cap_h_m * 0.48;
          const zTipBot = zCapTopLow - tipDrop;

          const buildPierCapRingAtTop = zTopFace => {
            if (pcProf === "flat" || hLSkew <= vShoulder + 0.14) {
              return [
                [-hLSkew, pr.z_cap_bot_m], [+hLSkew, pr.z_cap_bot_m],
                [+hLSkew, zTopFace], [-hLSkew, zTopFace],
              ];
            }
            if (pcProf === "curved") {
              // Smooth 8-segment graceful concave arch soffit sweeping from outer column/shaft face out to vertical wing tip nose!
              const nArc = 8;
              const pts = [];
              for (let k = 0; k <= nArc; k++) {
                const t = k / nArc; // 0 = outer tip (-hLSkew, zTipBot) -> 1 = shaft shoulder (-vShoulder, z_cap_bot_m)
                const vVal = -hLSkew + t * (hLSkew - vShoulder);
                const zVal = zTipBot - (zTipBot - pr.z_cap_bot_m) * (1 - Math.cos(t * PI * 0.5));
                pts.push([vVal, zVal]);
              }
              for (let k = 0; k <= nArc; k++) {
                const t = 1 - k / nArc; // 1 = right shaft shoulder -> 0 = right outer tip (+hLSkew, zTipBot)
                const vVal = +hLSkew - t * (hLSkew - vShoulder);
                const zVal = zTipBot - (zTipBot - pr.z_cap_bot_m) * (1 - Math.cos(t * PI * 0.5));
                pts.push([vVal, zVal]);
              }
              pts.push([+hLSkew, zTopFace], [-hLSkew, zTopFace]);
              return pts;
            }
            // Linear chamfered taper
            return [
              [-hLSkew, zTipBot],
              [-vShoulder, pr.z_cap_bot_m],
              [+vShoulder, pr.z_cap_bot_m],
              [+hLSkew, zTipBot],
              [+hLSkew, zTopFace],
              [-hLSkew, zTopFace],
            ];
          };

          if (isSteppedCap3D) {
            // Monolithic stepped pier cap: Left half [-hWNorm, 0] at zCapTopL + Right half [0, +hWNorm] at zCapTopR sharing identical bottom soffit!
            const capGeomL = buildChannelLoftedSolid(xp, [-hWNorm, 0], () => buildPierCapRingAtTop(zCapTopL)).toNonIndexed();
            capGeomL.computeVertexNormals();
            addSolid(capGeomL, mats.subConc);
            const capGeomR = buildChannelLoftedSolid(xp, [0, +hWNorm], () => buildPierCapRingAtTop(zCapTopR)).toNonIndexed();
            capGeomR.computeVertexNormals();
            addSolid(capGeomR, mats.subConc);
          } else {
            const capGeom = buildChannelLoftedSolid(xp, [-hWNorm, +hWNorm], () => buildPierCapRingAtTop(zCapTopLow));
            const capGeomFlat = capGeom.toNonIndexed();
            capGeomFlat.computeVertexNormals();
            addSolid(capGeomFlat, mats.subConc);
          }

          // Outer Transverse Seismic Stoppers with 15mm dark elastomer buffer pad (raised cleanly on higher bench if stepped!)
          [-hLSkew + 0.24, +hLSkew - 0.24].forEach(vs => {
            const vPad = vs > 0 ? (vs - 0.215) : (vs + 0.20);
            if (isSteppedCap3D) {
              addChannelBox(xp, -hWNorm * 0.78, 0, vs - 0.20, vs + 0.20, zCapTopL, zCapTopL + 0.50, mats.subConc);
              addChannelBox(xp, -hWNorm * 0.72, -0.04, vPad, vPad + 0.015, zCapTopL + 0.05, zCapTopL + 0.45, mats.neoprene);
              addChannelBox(xp, 0, +hWNorm * 0.78, vs - 0.20, vs + 0.20, zCapTopR, zCapTopR + 0.50, mats.subConc);
              addChannelBox(xp, +0.04, +hWNorm * 0.72, vPad, vPad + 0.015, zCapTopR + 0.05, zCapTopR + 0.45, mats.neoprene);
            } else {
              addChannelBox(xp, -hWNorm * 0.72, +hWNorm * 0.72, vs - 0.20, vs + 0.20, zCapTopLow, zCapTopLow + 0.50, mats.subConc);
              addChannelBox(xp, -hWNorm * 0.65, +hWNorm * 0.65, vPad, vPad + 0.015, zCapTopLow + 0.05, zCapTopLow + 0.45, mats.neoprene);
            }
          });
        }

        const yBrgLeft = (Array.isArray(pr.bearing_y_left_m) && pr.bearing_y_left_m.length) ? pr.bearing_y_left_m : yBrgs;
        const yBrgRight = (Array.isArray(pr.bearing_y_right_m) && pr.bearing_y_right_m.length) ? pr.bearing_y_right_m : yBrgs;
        if (geo.continuous) {
          buildBearingRow(xp, 0.0, zCapTopLow, pr.z_soffit_m, yBrgLeft, pr.brg_h_left_m);
        } else {
          buildBearingRow(xp, -geo.bearings.pier_twin_offset_m, zCapTopL, pr.z_soffit_left_m != null ? pr.z_soffit_left_m : pr.z_soffit_m, yBrgLeft, pr.brg_h_left_m);
          buildBearingRow(xp, +geo.bearings.pier_twin_offset_m, zCapTopR, pr.z_soffit_right_m != null ? pr.z_soffit_right_m : pr.z_soffit_m, yBrgRight, pr.brg_h_right_m);
        }

        let pierFootHalfU = pr.col_dia_m / 2;
        let pierFootHalfV = pr.col_dia_m / 2;
        if (pr.pier_type === "wall") {
          const wSkewLen = pr.wall_len_skew_m || pr.wall_len_trans_m * secSkew;
          const rW = pr.col_dia_m / 2;
          const noseL = cwStyle === "pointed" ? (rW * 1.45) : (cwStyle === "square" ? 0 : rW);
          const hwWall = Math.max(0.5, wSkewLen / 2 - noseL);
          pierFootHalfV = hwWall + noseL;
          if (cwStyle === "pointed") {
            addChannelPlanPrism(xp, [
              [-rW, -hwWall], [0, -hwWall - noseL], [+rW, -hwWall],
              [+rW, +hwWall], [0, +hwWall + noseL], [-rW, +hwWall],
            ], zColBot, pr.z_cap_bot_m, mats.subConc);
          } else if (cwStyle === "square") {
            addChannelBox(xp, -rW, +rW, -wSkewLen / 2, +wSkewLen / 2, zColBot, pr.z_cap_bot_m, mats.subConc);
          } else {
            addChannelBox(xp, -rW, +rW, -hwWall, +hwWall, zColBot, pr.z_cap_bot_m, mats.subConc);
            addChannelVertCylinder(xp, 0, -hwWall, rW, zColBot, pr.z_cap_bot_m, 20, mats.subConc);
            addChannelVertCylinder(xp, 0, +hwWall, rW, zColBot, pr.z_cap_bot_m, 20, mats.subConc);
          }
        } else if (pr.pier_type === "hammer") {
          const rH = pr.col_dia_m / 2;
          const wHamSkew = pr.wall_len_skew_m || (2.70 + pr.col_dia_m) * secSkew;
          const noseH = cwStyle === "pointed" ? (rH * 1.45) : (cwStyle === "square" ? 0 : rH);
          const hwHam = Math.max(0.6, wHamSkew / 2 - noseH);
          pierFootHalfV = hwHam + noseH;
          if (cwStyle === "pointed") {
            addChannelPlanPrism(xp, [
              [-rH, -hwHam], [0, -hwHam - noseH], [+rH, -hwHam],
              [+rH, +hwHam], [0, +hwHam + noseH], [-rH, +hwHam],
            ], zColBot, pr.z_cap_bot_m, mats.subConc);
          } else if (cwStyle === "square") {
            addChannelBox(xp, -rH, +rH, -wHamSkew / 2, +wHamSkew / 2, zColBot, pr.z_cap_bot_m, mats.subConc);
          } else {
            addChannelBox(xp, -rH, +rH, -hwHam, +hwHam, zColBot, pr.z_cap_bot_m, mats.subConc);
            addChannelVertCylinder(xp, 0, -hwHam, rH, zColBot, pr.z_cap_bot_m, 18, mats.subConc);
            addChannelVertCylinder(xp, 0, +hwHam, rH, zColBot, pr.z_cap_bot_m, 18, mats.subConc);
          }
        } else {
          const rC = pr.col_dia_m / 2;
          const useCollar = shp.pier_col_collar !== false;
          pierFootHalfV = pr.col_y_m.length > 1
            ? Math.abs(pr.col_y_m[pr.col_y_m.length - 1]) * secSkew + rC
            : rC;
          pr.col_y_m.forEach(yc => {
            const vc = yc * secSkew;
            addChannelVertCylinder(xp, 0, vc, rC, zColBot, pr.z_cap_bot_m + 0.02, 26, mats.subConc);
            if (useCollar && pr.z_cap_bot_m - zColBot > 1.2) {
              // Chamfered starter base plinth collar + flared capital neck entering pier cap
              addChannelVertFrustumCyl(xp, 0, vc, rC + 0.14, rC, zColBot, zColBot + 0.22, 26, mats.subConc);
              addChannelVertFrustumCyl(xp, 0, vc, rC, rC + 0.16, pr.z_cap_bot_m - 0.24, pr.z_cap_bot_m + 0.02, 26, mats.subConc);
            }
          });
        }

        buildFoundation3D(xp, pr.foundation, pr.name, {
          isAbut: false,
          stemHalfU: pierFootHalfU,
          stemHalfV: pierFootHalfV,
        });
        state3d.labelsData.push({
          pt: mapChannelPt(xp, 0, -hLSkew - 0.7, pr.z_cap_top_m),
          text: `${pr.name} (${pr.pier_type.toUpperCase()} Ø${(pr.col_dia_m * 1000).toFixed(0)})`,
          kind: "pier",
        });
      });

      // ---------------------------------------------------------------------
      // D. ABUTMENTS + CURVED/HAUNCHED CAP + DIRT WALL + CORBEL + STOPPERS + RETURN WALLS + APPROACH SLAB
      // ---------------------------------------------------------------------
      geo.abutments.forEach(abSpec => {
        activeCompTag = "abut";
        const xa = abSpec.chainage_m;
        const sgn = abSpec.backfill_sgn; // -1 for A1 (backfill toward -u), +1 for A2 (backfill toward +u)
        const hWDeck = W / 2;
        const hWAb = (abSpec.seat_width_trans_m || W) / 2;
        const hVAb = hWAb * secSkew;
        const stemHalfU = abSpec.stem_thk_m / 2;
        const stemHalfRoad = stemHalfU * secSkew;
        const zFndTop = abSpec.foundation.cap_top_rl_m;
        const zCapTop = abSpec.z_cap_top_m;
        const zCapBot = abSpec.z_cap_bot_m;
        const capH = Math.max(0.45, zCapTop - zCapBot);

        // Channel-aligned longitudinal coordinates (u > 0 toward span for A1 or backfill for A2 -> use sgn!)
        const uFront = -sgn * abSpec.cap_front_proj_m;
        const uBack = +sgn * abSpec.cap_back_proj_m;
        const uStemF = -sgn * stemHalfU;
        const uStemB = +sgn * stemHalfU;
        const abCapProf = shp.abut_cap_profile || "curved";
        const wwTypePre = shp.wing_wall_type || "return_parallel";
        // Flush outer side face when parallel return wall is attached (eliminates notched ear cutting into return wall!)
        const capTransOvh = (abCapProf === "flat" || wwTypePre === "return_parallel") ? 0.0 : 0.16;
        const capNoseH = Math.min(capH * 0.50, Math.max(0.32, capH * 0.44));
        const zNoseBot = zCapTop - capNoseH;

        // Build Distinct Separated Abutment Cap Profile in (u, z) plane!
        let capRingUZ;
        if (abCapProf === "curved") {
          // Smooth 8-segment Concave OT Fillet Curve separating the overhanging cap head from the stem!
          const nArc = 8;
          const pts = [];
          // Front concave fillet from stem front face (uStemF, zCapBot) sweeping outward to (uFront, zNoseBot)
          for (let k = 0; k <= nArc; k++) {
            const t = k / nArc; // 0 = stem face (uStemF, zCapBot) -> 1 = cap nose underside (uFront, zNoseBot)
            const uVal = uStemF + (uFront - uStemF) * (1 - Math.sqrt(Math.max(0, 1 - t * t)));
            const zVal = zCapBot + (zNoseBot - zCapBot) * t;
            pts.push([uVal, zVal]);
          }
          // Vertical front cap nose fascia -> top bearing seat -> vertical rear face
          pts.push([uFront, zCapTop]);
          pts.push([uBack, zCapTop]);
          pts.push([uBack, zNoseBot]);
          // Rear concave haunch curve from (uBack, zNoseBot) sweeping smoothly into rear stem face (uStemB, zCapBot)
          for (let k = 1; k <= nArc; k++) {
            const t = 1 - k / nArc;
            const uVal = uStemB + (uBack - uStemB) * (1 - Math.sqrt(Math.max(0, 1 - t * t)));
            const zVal = zCapBot + (zNoseBot - zCapBot) * t;
            pts.push([uVal, zVal]);
          }
          capRingUZ = pts;
        } else if (abCapProf === "chamfered") {
          // Classic SUB01 45-deg Linear Corbel Haunch front & rear
          capRingUZ = [
            [uStemF, zCapBot],
            [uFront, zNoseBot],
            [uFront, zCapTop],
            [uBack, zCapTop],
            [uBack, zNoseBot],
            [uStemB, zCapBot],
          ];
        } else {
          // Flat rectangular cap
          capRingUZ = [
            [uFront, zCapBot],
            [uFront, zCapTop],
            [uBack, zCapTop],
            [uBack, zCapBot],
          ];
        }
        // Ensure consistent CCW orientation regardless of sgn (-1 or +1)
        let area2 = 0;
        for (let k = 0; k < capRingUZ.length; k++) {
          const [ua, za] = capRingUZ[k];
          const [ub, zb] = capRingUZ[(k + 1) % capRingUZ.length];
          area2 += ua * zb - ub * za;
        }
        if (area2 < 0) capRingUZ = capRingUZ.slice().reverse();

        addChannelProfileAlongV(xa, -hVAb - capTransOvh, +hVAb + capTransOvh, capRingUZ, mats.subConc, state3d.bridgeGroup);

        // Bearings & Chamfered Pedestals on Abutment Cap (K-249: per-end-span bearing_y_m & brg_h_m!)
        const abBrgsY = (Array.isArray(abSpec.bearing_y_m) && abSpec.bearing_y_m.length) ? abSpec.bearing_y_m : yBrgs;
        buildBearingRow(xa, 0.0, zCapTop, abSpec.z_soffit_m, abBrgsY, abSpec.brg_h_m);

        // Abutment Seismic Stoppers (SUB01 type: outer Transverse + inter-girder Longitudinal flush with Dirt Wall + 14 mm elastomer pads)
        // Geometry comes from computeAbutSeatFeatures() — the SAME boxes used for the stopper rebar cages (zero clash with pedestals/girders).
        if (shp.abut_seismic_stoppers !== false) {
          activeCompTag = "bearing";
          const featC = computeAbutSeatFeatures(abSpec, abBrgsY, secSkew, wcThk, geo.bearings, shp.abut_cap_profile || "curved");
          const elPadMat3d = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.65, metalness: 0.1 });
          featC.stoppers.forEach(st => {
            addChannelBox(xa, st.u0, st.u1, st.v0, st.v1, zCapTop, zCapTop + st.h, mats.subConc);
            if (st.kind === "trans") {
              const vE0 = Math.min(st.vFace, st.vFace - st.side * 0.015);
              const vE1 = Math.max(st.vFace, st.vFace - st.side * 0.015);
              const uh = 0.45 * (st.u1 - st.u0);
              addChannelBox(xa, -uh, uh, vE0, vE1, zCapTop + st.h - 0.165, zCapTop + st.h - 0.025, elPadMat3d);
            } else {
              const uE0 = Math.min(st.uFace, st.uFace - sgn * 0.015);
              const uE1 = Math.max(st.uFace, st.uFace - sgn * 0.015);
              const vm = 0.5 * (st.v0 + st.v1), vh = 0.45 * (st.v1 - st.v0);
              addChannelBox(xa, uE0, uE1, vm - vh, vm + vh, zCapTop + st.h - 0.165, zCapTop + st.h - 0.025, elPadMat3d);
            }
          });
        }

        // Integral Dirt Wall (top flush under road wearing coat) + 300x300 45-deg Approach Corbel + Approach Slab
        activeCompTag = "abut";
        const uDwBack = uBack;
        const uDwFront = uBack - sgn * abSpec.dirt_wall_thk_m;
        const zDwTop = abSpec.frl_m - wcThk;
        addChannelBox(xa, Math.min(uDwFront, uDwBack), Math.max(uDwFront, uDwBack), -hVAb, +hVAb, zCapTop, zDwTop, mats.subConc);

        if (shp.abut_approach_corbel !== false && abSpec.approach_slab_len_m > 0.2) {
          const zApBot = abSpec.frl_m - abSpec.approach_slab_thk_m;
          const uBrkOut = uDwBack + sgn * 0.32;
          let brkRing = [
            [uDwBack, zApBot - 0.62],
            [uBrkOut, zApBot - 0.30],
            [uBrkOut, zApBot],
            [uDwBack, zApBot],
          ];
          let bArea = 0;
          for (let k = 0; k < brkRing.length; k++) {
            const [ua, za] = brkRing[k];
            const [ub, zb] = brkRing[(k + 1) % brkRing.length];
            bArea += ua * zb - ub * za;
          }
          if (bArea < 0) brkRing = brkRing.slice().reverse();
          addChannelProfileAlongV(xa, -hWDeck * secSkew, +hWDeck * secSkew, brkRing, mats.subConc, state3d.bridgeGroup);
        }

        if (abSpec.approach_slab_len_m > 0.4) {
          activeCompTag = "approach";
          const uApEnd = uDwBack + sgn * abSpec.approach_slab_len_m;
          const vApHalf = (hWDeck - (shp.wing_wall_type === "return_parallel" ? abSpec.return_wall_thk_m * 0.95 : 0)) * secSkew;
          addChannelBox(xa, Math.min(uDwBack, uApEnd), Math.max(uDwBack, uApEnd), -vApHalf, +vApHalf, abSpec.frl_m - abSpec.approach_slab_thk_m, abSpec.frl_m, mats.deckConc);
          addChannelBox(xa, Math.min(uDwBack, uApEnd), Math.max(uDwBack, uApEnd), -vApHalf, +vApHalf, abSpec.frl_m - abSpec.approach_slab_thk_m - 0.15, abSpec.frl_m - abSpec.approach_slab_thk_m, mats.pccMat);
          activeCompTag = "abut";
        }

        if (abSpec.abutment_type === "spill") {
          const nSpCols = Math.max(2, Math.round((2 * hVAb) / 3.4));
          for (let c = 0; c < nSpCols; c++) {
            const vc = -hVAb + 0.9 + ((2 * hVAb - 1.8) * c) / Math.max(1, nSpCols - 1);
            addChannelBox(xa, -stemHalfU, +stemHalfU, vc - 0.42, vc + 0.42, zFndTop, zCapBot, mats.subConc);
          }
        } else {
          addChannelBox(xa, -stemHalfU, +stemHalfU, -hVAb, +hVAb, zFndTop, zCapBot, mats.subConc);
          if (abSpec.abutment_type === "counterfort") {
            const uFndHeel = Number(abSpec.foundation.u_offset_m || 0) + sgn * (abSpec.foundation.cap_w_long_m / 2 - 0.25);
            const nCf = Math.max(3, Math.round(W / 2.8));
            for (let c = 0; c < nCf; c++) {
              const vc = -hVAb + 0.6 + ((2 * hVAb - 1.2) * c) / Math.max(1, nCf - 1);
              if (Math.abs(uFndHeel - uStemB) > 0.35) {
                let cfRing = [
                  [uStemB, zFndTop], [uFndHeel, zFndTop],
                  [uFndHeel, zFndTop + 0.35], [uStemB, zCapBot],
                ];
                let cA = 0;
                for (let k = 0; k < cfRing.length; k++) {
                  const [ua, za] = cfRing[k];
                  const [ub, zb] = cfRing[(k + 1) % cfRing.length];
                  cA += ua * zb - ub * za;
                }
                if (cA < 0) cfRing = cfRing.slice().reverse();
                addChannelProfileAlongV(xa, vc - 0.20, vc + 0.20, cfRing, mats.subConc, state3d.bridgeGroup);
              }
            }
          }
        }

        // Abutment Wing Walls & Return Walls — Rule-Sized, 0.0mm Monolithic Attachment, Exact 1:S_H Slope & Outward Normals!
        activeCompTag = "wing";
        const wwType = shp.wing_wall_type || "return_parallel";
        const rwBotStyle = shp.return_wall_bottom || "sloped";
        const wTopProf = shp.wing_top_profile || "sloped";
        const wBaseProf = shp.wing_base_profile || "stepped";
        const wFndSec = shp.wing_footing_section || "t_shaped";
        const wSlopeRatio = clamp(Number(shp.wing_slope_ratio || 1.5), 1.25, 2.50);
        const rwTapered = shp.return_wall_section !== "uniform";
        const rwThkTop = abSpec.return_wall_thk_m || 0.45;
        const rwThkBot = rwTapered ? (abSpec.return_wall_thk_bot_m || Math.max(rwThkTop + 0.22, 0.72)) : rwThkTop;
        const useCambDeck = shp.deck_overhang_profile !== "flat_uniform";
        // Top of Return / Wing Wall matches Bridge Deck Crash Barrier Top EXACTLY (flush continuity!)
        const zRwTop = abSpec.frl_m - wcThk - (useCambDeck ? 0.025 * (Wc / 2) : 0) + cbH;
        const fndUOff = Number(abSpec.foundation.u_offset_m || 0);
        const uFndHeelEdge = fndUOff + sgn * (abSpec.foundation.cap_w_long_m / 2);
        const fndH = Math.max(0.4, abSpec.foundation.cap_top_rl_m - abSpec.foundation.cap_bot_rl_m);
        const zFndShoulder = abSpec.foundation.cap_bot_rl_m + Math.max(0.35, fndH * clamp(Number(shp.footing_edge_ratio || 0.50), 0.35, 0.80));
        const rwLenAuto = Math.max(2.2, abSpec.return_wall_len_m || 3.8);

        if (wwType === "splayed_30" || wwType === "splayed_45" || wwType === "straight_90" || wwType === "l_shaped") {
          const is90 = wwType === "straight_90";
          const isLShaped = wwType === "l_shaped";
          const angRad = (wwType === "splayed_30" ? 30 : wwType === "splayed_45" ? 45 : 90) * PI / 180;
          const wLen = clamp(rwLenAuto, 2.5, 12.0);
          // Start flush at rear outer corner of Dirt Wall (uDwBack) + monolithic stub bridging cleanly to Stem!
          const uRoot = uDwBack;
          const zFndBotAb = Number(abSpec.foundation.cap_bot_rl_m);
          const isOpenFnd = abSpec.foundation.kind !== "pile" && abSpec.foundation.kind !== "well";
          const footH = isOpenFnd ? clamp(fndH * 0.65, 0.55, 0.85) : 0.60;

          // K-151: IRC:78 BOTTOM STEPPED FOUNDATION!
          // Root footing on Open Footings starts 100% FLUSH at Abutment Founding RL (zFndBotAb) — ZERO floating air gap!
          // Steps UP cleanly at the BOTTOM (<= 1V:2H IRC:78 dispersion rule) toward bank level as wall moves into bank soil!
          const zRootFndBot = (isOpenFnd && wBaseProf !== "bank_level")
            ? zFndBotAb
            : (abSpec.gl_m - 1.55);
          const zTargetBankBot = Math.max(zRootFndBot, abSpec.gl_m - 1.25);
          const dZRise = wBaseProf === "stepped" ? Math.max(0, zTargetBankBot - zRootFndBot) : 0;
          const nFndSteps = dZRise > 0.35 ? clamp(Math.ceil(dZRise / 0.80) + 1, 2, 4) : 1;
          const maxRisePerStep = nFndSteps > 1 ? Math.min(dZRise / (nFndSteps - 1), 0.50 * (wLen / nFndSteps)) : 0;

          // Footing section: Inverted-T (outer toe + inner heel) vs L-Shaped Base (inward heel ONLY, 0 outer toe!)
          const footToeOut = wFndSec === "l_shaped" ? 0.0 : 0.50;
          const footHeelIn = wFndSec === "l_shaped" ? 1.05 : 0.60;
          const fW = rwThkBot + footToeOut + footHeelIn;

          const zWallBase0 = zRootFndBot + footH;
          const hRootW = Math.max(1.2, zRwTop - zWallBase0);

          const thkBotAtLoc = (zTopLoc, zBaseLoc) => {
            if (!rwTapered) return rwThkTop;
            const hLoc = Math.max(0.8, zTopLoc - zBaseLoc);
            return rwThkTop + (rwThkBot - rwThkTop) * clamp(hLoc / hRootW, 0.30, 1.0);
          };

          [-1, +1].forEach(side => {
            const vRoot = side * hWDeck * secSkew;

            // Helper: flat-shaded 8-vertex trapezoidal solid with GUARANTEED OUTWARD FACE WINDING on all 4 corners!
            const addWingSeg = (ua, va, zaTop, ub, vb, zbTop, thkBotA, thkBotB, thkTopSeg, zBotSeg, nuS, nvS, matSeg, compTagSeg) => {
              if (Math.hypot(ub - ua, vb - va) < 0.03 || Math.max(zaTop, zbTop) <= zBotSeg + 0.02) return;
              const prevT = activeCompTag;
              if (compTagSeg) activeCompTag = compTagSeg;
              const pts8 = [
                mapChannelPt(xa, ua, va, zBotSeg),
                mapChannelPt(xa, ub, vb, zBotSeg),
                mapChannelPt(xa, ub + nuS * thkBotB, vb + nvS * thkBotB, zBotSeg),
                mapChannelPt(xa, ua + nuS * thkBotA, va + nvS * thkBotA, zBotSeg),
                mapChannelPt(xa, ua, va, zaTop),
                mapChannelPt(xa, ub, vb, zbTop),
                mapChannelPt(xa, ub + nuS * thkTopSeg, vb + nvS * thkTopSeg, zbTop),
                mapChannelPt(xa, ua + nuS * thkTopSeg, va + nvS * thkTopSeg, zaTop),
              ];
              const posS = [];
              pts8.forEach(p => posS.push(p.x, p.y, p.z));
              const det2 = (ub - ua) * nvS - (vb - va) * nuS;
              const baseIdx = [
                0, 3, 2, 0, 2, 1,  4, 5, 6, 4, 6, 7,
                0, 1, 5, 0, 5, 4,  1, 2, 6, 1, 6, 5,
                2, 3, 7, 2, 7, 6,  3, 0, 4, 3, 4, 7,
              ];
              const idxS = [];
              if (det2 >= 0) {
                for (let k = 0; k < baseIdx.length; k++) idxS.push(baseIdx[k]);
              } else {
                for (let k = 0; k < baseIdx.length; k += 3) idxS.push(baseIdx[k], baseIdx[k + 2], baseIdx[k + 1]);
              }
              const gS = new THREE.BufferGeometry();
              gS.setAttribute("position", new THREE.Float32BufferAttribute(posS, 3));
              gS.setIndex(idxS);
              const gSFlat = gS.toNonIndexed();
              gSFlat.computeVertexNormals();
              addSolid(gSFlat, matSeg);
              activeCompTag = prevT;
            };

            // 0. Monolithic bridge stub closing gap between Stem & Dirt Wall outer corner — seated FLUSH at zWallBase0 (0mm float!)
            const vOutS = vRoot;
            const vInS = side * (hWDeck - rwThkTop) * secSkew;
            const vInSB = side * (hWDeck - rwThkBot) * secSkew;
            const uStubA = Math.min(uStemB - sgn * 0.25, uDwBack);
            const uStubB = Math.max(uStemB - sgn * 0.25, uDwBack);
            if (uStubB - uStubA > 0.05) {
              const gStub = buildChannelLoftedSolid(xa, [uStubA, uStubB], () => [
                [Math.min(vInSB, vOutS), zWallBase0], [Math.max(vInSB, vOutS), zWallBase0],
                [Math.max(vInS, vOutS), zRwTop], [Math.min(vInS, vOutS), zRwTop],
              ]);
              const gStubFlat = gStub.toNonIndexed();
              gStubFlat.computeVertexNormals();
              addSolid(gStubFlat, mats.subConc);
            }

            // Build piecewise-linear Wing Wall Path (Single straight arm for Splayed/90°, or 2-Arm L-Shaped Return+Wing!)
            const arms = [];
            if (isLShaped) {
              const lArm1 = clamp(Math.max(3.50, abSpec.approach_slab_len_m || 3.5), 2.5, Math.max(2.8, wLen * 0.55));
              const lArm2 = Math.max(2.0, wLen - lArm1);
              const uCorner = uRoot + sgn * lArm1;
              // Arm 1: Parallel Return along Approach Slab (Level top at zRwTop, inward normal toward road centerline)
              arms.push({
                s0: 0, s1: lArm1, u0: uRoot, v0: vRoot, du: sgn, dv: 0, nu: 0, nv: -side, levelOnly: true,
              });
              // Arm 2: 90° Outward L-Wing arm flaring perpendicular into embankment (Smooth 1:S_H sloped coping!)
              arms.push({
                s0: lArm1, s1: lArm1 + lArm2, u0: uCorner, v0: vRoot, du: 0, dv: side, nu: -sgn, nv: 0, levelOnly: false,
              });
            } else {
              const du = is90 ? 0.0 : (sgn * Math.cos(angRad));
              const dv = side * Math.sin(angRad);
              const nu = is90 ? (-sgn) : (sgn * Math.sin(angRad));
              const nv = is90 ? 0.0 : (-side * Math.cos(angRad));
              arms.push({ s0: 0, s1: wLen, u0: uRoot, v0: vRoot, du, dv, nu, nv, levelOnly: false });
            }

            const totalPathLen = arms[arms.length - 1].s1;
            const topFlatLen = isLShaped ? arms[0].s1 : Math.min(0.85, totalPathLen * 0.18);
            const zTipFndBotFinal = zRootFndBot + (nFndSteps - 1) * maxRisePerStep;
            const zTipMin = Math.max(abSpec.gl_m + 0.55, zTipFndBotFinal + footH + 0.95);
            const zTipSloped = Math.max(zTipMin, zRwTop - Math.max(0, totalPathLen - topFlatLen) / wSlopeRatio);

            const zTopAtS = s => {
              if (wTopProf === "level" || s <= topFlatLen) return zRwTop;
              const uFrac = clamp((s - topFlatLen) / Math.max(0.25, totalPathLen - topFlatLen), 0, 1);
              if (wTopProf === "stepped") {
                // Gentle 4-step masonry coping following 1:S_H envelope (NEVER a 3.5m vertical cliff at root!)
                const nTopSteps = 4;
                const kSt = Math.min(nTopSteps - 1, Math.floor(uFrac * nTopSteps));
                return zRwTop - ((kSt + 0.5) / nTopSteps) * (zRwTop - zTipSloped);
              }
              return zRwTop - uFrac * (zRwTop - zTipSloped);
            };

            const fndBotAtStepIdx = idx => zRootFndBot + clamp(idx, 0, nFndSteps - 1) * maxRisePerStep;

            // Render each arm cleanly subdivided at foundation steps + top-slope breakpoints!
            arms.forEach((arm, armIdx) => {
              const armLen = arm.s1 - arm.s0;
              const bpSet = new Set([arm.s0, arm.s1]);
              if (topFlatLen > arm.s0 + 0.08 && topFlatLen < arm.s1 - 0.08) bpSet.add(topFlatLen);
              for (let ti = 1; ti < nFndSteps; ti++) {
                const sStep = (ti / nFndSteps) * totalPathLen;
                if (sStep > arm.s0 + 0.08 && sStep < arm.s1 - 0.08) bpSet.add(sStep);
              }
              if (wTopProf === "stepped" && !arm.levelOnly) {
                for (let ks = 1; ks < 4; ks++) {
                  const sT = topFlatLen + (ks / 4) * Math.max(0.2, totalPathLen - topFlatLen);
                  if (sT > arm.s0 + 0.08 && sT < arm.s1 - 0.08) bpSet.add(sT);
                }
              }
              const bps = Array.from(bpSet).sort((a, b) => a - b);
              let prevFndBot = null;

              for (let bi = 0; bi < bps.length - 1; bi++) {
                const sA = bps[bi], sB = bps[bi + 1];
                const sMid = 0.5 * (sA + sB);
                const locA = sA - arm.s0, locB = sB - arm.s0;
                const ua = arm.u0 + arm.du * locA, va = arm.v0 + arm.dv * locA;
                const ub = arm.u0 + arm.du * locB, vb = arm.v0 + arm.dv * locB;

                const stepIdx = Math.min(nFndSteps - 1, Math.floor((sMid / Math.max(0.1, totalPathLen)) * nFndSteps));
                const zFndBotSeg = fndBotAtStepIdx(stepIdx);
                const zBaseSeg = zFndBotSeg + footH;

                const zaTop = arm.levelOnly ? zRwTop : (wTopProf === "stepped" ? zTopAtS(sMid) : zTopAtS(sA));
                const zbTop = arm.levelOnly ? zRwTop : (wTopProf === "stepped" ? zTopAtS(sMid) : zTopAtS(sB));
                const tbA = thkBotAtLoc(zaTop, zBaseSeg);
                const tbB = thkBotAtLoc(zbTop, zBaseSeg);

                // 1. Wing Wall Stem Segment (seated directly on its stepped foundation tier!)
                addWingSeg(ua, va, zaTop, ub, vb, zbTop, tbA, tbB, rwThkTop, zBaseSeg, arm.nu, arm.nv, mats.subConc, "wing");

                // 2. Stepped Strip Footing Tier + Solid Vertical Step Riser Key (watertight 0mm daylight crack!)
                const isLastGlobal = (armIdx === arms.length - 1) && (bi === bps.length - 2);
                const extStart = (bi === 0 && armIdx > 0) ? -footHeelIn * 0.55 : (prevFndBot != null && zFndBotSeg > prevFndBot + 0.05 ? -0.35 : 0.0);
                const extEnd = isLastGlobal ? 0.35 : 0.0;
                const uF0 = ua + arm.du * extStart - arm.nu * footToeOut;
                const vF0 = va + arm.dv * extStart - arm.nv * footToeOut;
                const uF1 = ub + arm.du * extEnd - arm.nu * footToeOut;
                const vF1 = vb + arm.dv * extEnd - arm.nv * footToeOut;
                addWingSeg(uF0, vF0, zBaseSeg, uF1, vF1, zBaseSeg, fW, fW, fW, zFndBotSeg, arm.nu, arm.nv, mats.fndConc, "found");

                // Watertight vertical concrete step riser joining lower foundation step cleanly to upper step!
                if (prevFndBot != null && zFndBotSeg > prevFndBot + 0.05) {
                  const uR0 = ua - arm.du * 0.35 - arm.nu * footToeOut;
                  const vR0 = va - arm.dv * 0.35 - arm.nv * footToeOut;
                  const uR1 = ua + arm.du * 0.15 - arm.nu * footToeOut;
                  const vR1 = va + arm.dv * 0.15 - arm.nv * footToeOut;
                  addWingSeg(uR0, vR0, zFndBotSeg + 0.05, uR1, vR1, zFndBotSeg + 0.05, fW, fW, fW, prevFndBot, arm.nu, arm.nv, mats.fndConc, "found");
                }

                // 3. 150mm PCC Leveling Pad directly under each stepped footing tier
                addWingSeg(
                  uF0 - arm.nu * 0.15 - arm.du * 0.10, vF0 - arm.nv * 0.15 - arm.dv * 0.10, zFndBotSeg,
                  uF1 - arm.nu * 0.15 + arm.du * 0.10, vF1 - arm.nv * 0.15 + arm.dv * 0.10, zFndBotSeg,
                  fW + 0.30, fW + 0.30, fW + 0.30, zFndBotSeg - 0.15, arm.nu, arm.nv, mats.pccMat, "found"
                );
                prevFndBot = zFndBotSeg;
              }
            });
          });
        } else if (wwType !== "none") {
          [-1, +1].forEach(side => {
            const vOut = side * hWDeck * secSkew;
            const vInTop = side * (hWDeck - rwThkTop) * secSkew;
            const vInBot = side * (hWDeck - rwThkBot) * secSkew;
            const vLoTop = Math.min(vInTop, vOut), vHiTop = Math.max(vInTop, vOut);
            const vLoBot = Math.min(vInBot, vOut), vHiBot = Math.max(vInBot, vOut);

            if (rwBotStyle === "full_depth") {
              // GAD-1 / SUB01 Box-U Solid Return Wall: monolithic from stem face to max(footing heel edge, approach length)
              const uStartFD = uStemF;
              const uByLen = uDwBack + sgn * rwLenAuto;
              const isOpenFD = abSpec.foundation.kind !== "pile" && abSpec.foundation.kind !== "well";
              const uEndFD = (isOpenFD && Math.abs(uFndHeelEdge - uStemB) > 1.2)
                ? (sgn < 0 ? Math.min(uFndHeelEdge, uByLen) : Math.max(uFndHeelEdge, uByLen))
                : uByLen;
              const zBaseFD = isOpenFD ? Math.min(zFndTop, zFndShoulder + 0.05) : Math.min(zFndTop, abSpec.gl_m - 0.85);
              const uPair = [uStartFD, uEndFD].sort((a, b) => a - b);
              const gRw = buildChannelLoftedSolid(xa, uPair, () => [
                [vLoBot, zBaseFD], [vHiBot, zBaseFD], [vHiTop, zRwTop], [vLoTop, zRwTop],
              ]);
              const gRwFlat = gRw.toNonIndexed();
              gRwFlat.computeVertexNormals();
              addSolid(gRwFlat, mats.subConc);
            } else if (rwBotStyle === "stepped") {
              // Monolithic 2-Tier Stepped Cantilever Return Wall (0mm gap from stem/cap, IRC length!)
              const uAnchor = uStemB - sgn * 0.25;
              const uEndC = uDwBack + sgn * rwLenAuto;
              const uMidC = uDwBack + sgn * (rwLenAuto * 0.50);
              const zTier1 = Math.max(zFndTop + 0.25, zCapBot - Math.min(0.75, abSpec.stem_h_m * 0.28));
              const zTier2 = Math.max(zTier1 + 0.45, Math.min(zRwTop - 1.15, zTier1 + (rwLenAuto * 0.5) / wSlopeRatio));
              [
                [uAnchor, uMidC, zTier1],
                [uMidC, uEndC, zTier2],
              ].forEach(([ua, ub, zB]) => {
                const uPair = [ua, ub].sort((a, b) => a - b);
                const gRw = buildChannelLoftedSolid(xa, uPair, () => [
                  [vLoBot, zB], [vHiBot, zB], [vHiTop, zRwTop], [vLoTop, zRwTop],
                ]);
                const gRwFlat = gRw.toNonIndexed();
                gRwFlat.computeVertexNormals();
                addSolid(gRwFlat, mats.subConc);
              });
            } else {
              // Monolithic Sloped 1:S_H Cantilever Return Wall (0mm gap from stem + cap + dirt wall, local thickness taper!)
              const uAnchor = uStemB - sgn * 0.25;
              const uEndC = uDwBack + sgn * rwLenAuto;
              const zBotRoot = Math.max(zFndTop + 0.20, Math.min(zRwTop - 1.65, zCapBot - Math.min(0.75, abSpec.stem_h_m * 0.28)));
              const zBotTip = Math.max(zBotRoot + 0.35, Math.min(zRwTop - 1.00, zBotRoot + rwLenAuto / wSlopeRatio));
              const hMaxC = Math.max(1.0, zRwTop - zBotRoot);
              const uSts = [uAnchor, uDwBack, uEndC].sort((a, b) => a - b);
              const zBotAtU = uVal => (Math.abs(uVal - uEndC) < 1e-4 ? zBotTip : zBotRoot);
              const gRw = buildChannelLoftedSolid(xa, uSts, uVal => {
                const zB = zBotAtU(uVal);
                const hLoc = Math.max(0.6, zRwTop - zB);
                const tBLoc = rwTapered ? (rwThkTop + (rwThkBot - rwThkTop) * clamp(hLoc / hMaxC, 0.30, 1.0)) : rwThkTop;
                const vInBLoc = side * (hWDeck - tBLoc) * secSkew;
                return [[Math.min(vInBLoc, vOut), zB], [Math.max(vInBLoc, vOut), zB], [vHiTop, zRwTop], [vLoTop, zRwTop]];
              });
              const gRwFlat = gRw.toNonIndexed();
              gRwFlat.computeVertexNormals();
              addSolid(gRwFlat, mats.subConc);
            }
          });

          // Quarter-Cone Stone Pitching + Curved RCC Toe Wall + Cobblestone Boulder Apron is built
          // cleanly inside Section F (Site/Terrain) with exact hs.bed_fn() terrain hugging & 1:2 grass tangent join!
        }

        buildFoundation3D(xa, abSpec.foundation, abSpec.name, {
          isAbut: true,
          stemHalfU: stemHalfU,
          stemHalfV: hVAb,
        });
        state3d.labelsData.push({
          pt: mapPt(xa, 0, abSpec.frl_m + Math.max(1.55, geo.total_length_m * 0.01), false),
          text: `${abSpec.name} (${abSpec.abutment_type.toUpperCase()})`,
          kind: "abut",
        });
      });
    }

    // -----------------------------------------------------------------------
    // E. INDIAN STANDARD (IS:2502 / IRC:112) 3D REBAR BATCHED VECTOR LINES!
    //    ZERO TubeGeometry / ZERO Solid Cylinders — Pure Crisp Vector Polylines!
    // -----------------------------------------------------------------------
    if (state3d.showRebar) {
      const fullRebar = buildIS2502RebarModel(geo, true);
      geo.rebar_detail = Object.assign({}, fullRebar, { _lines_by_role: undefined });
      const roleMats = {
        main: mats.lineRebarMain,
        stirrup: mats.lineRebarStir,
        sub: mats.lineRebarSub,
        dist: mats.lineRebarDist,
        tendon: mats.lineRebarTendon,
      };
      const linesMap = fullRebar._lines_by_role || {};
      const buckets = ["super", "deck", "pier", "found", "abut"];
      Object.keys(roleMats).forEach(roleKey => {
        const list = linesMap[roleKey];
        if (!list || !list.length) return;
        const byBucket = { super: [], deck: [], pier: [], found: [], abut: [] };
        for (let li = 0; li < list.length; li++) {
          const item = list[li];
          const pts = item && item.pts;
          if (!pts || pts.length < 2) continue;
          const bk = (item._bucket && byBucket[item._bucket]) ? item._bucket : "super";
          const segCoords = byBucket[bk];
          let prevV = mapPt(pts[0][0], pts[0][1], pts[0][2], item.applySkew !== false);
          for (let k = 1; k < pts.length; k++) {
            const curV = mapPt(pts[k][0], pts[k][1], pts[k][2], item.applySkew !== false);
            segCoords.push(prevV.x, prevV.y, prevV.z, curV.x, curV.y, curV.z);
            prevV = curV;
          }
        }
        buckets.forEach(bk => {
          const segCoords = byBucket[bk];
          if (segCoords.length >= 6) {
            const lg = new THREE.BufferGeometry();
            lg.setAttribute("position", new THREE.Float32BufferAttribute(segCoords, 3));
            const ls = new THREE.LineSegments(lg, roleMats[roleKey]);
            ls.userData.rebarBucket = bk;
            ls.userData.rebarRole = roleKey;
            ls.visible = state3d.rebarFilters[bk] !== false;
            state3d.rebarGroup.add(ls);
          }
        });
      });
    }

    // -----------------------------------------------------------------------
    // F. PHYSICALLY ACCURATE EARTH, EMBANKMENT, CHANNEL WATER & IRC:78 SCOUR
    // -----------------------------------------------------------------------
    const hs = geo.hydraulics_site;
    const xMinSite = hs.min_ch_m != null ? hs.min_ch_m : (geo.x0_chainage_m - 12.0);
    const xMaxSite = hs.max_ch_m != null ? hs.max_ch_m : (geo.x0_chainage_m + geo.total_length_m + 12.0);
    const maxEmbH = (geo.abutments && geo.abutments.length)
      ? Math.max(...geo.abutments.map(a => Math.max(2.0, a.frl_m - a.gl_m)))
      : 4.5;
    const yHalfSite = clamp(
      Math.max(W * 1.65, 14.5, W / 2 + 2.0 * maxEmbH + 2.6, geo.bridge_type === "susp" || geo.bridge_type === "cs" ? geo.longspan_spec.pylon_dist_m * 1.15 : 0),
      14.5,
      28.0
    );
    let activeSiteKey = "earth";

    function tagSiteObj(obj, sKey) {
      if (!obj) return obj;
      const k = sKey || activeSiteKey;
      obj.userData.siteKey = k;
      if (k === "earth") obj.visible = Boolean(state3d.showEarth);
      else if (k === "water") obj.visible = Boolean(state3d.showWater);
      else if (k === "scour") obj.visible = Boolean(state3d.showScour);
      return obj;
    }

    function addSitePolyline(ptsEng, colorHex, opacityVal, sKey) {
      if (ptsEng.length < 2) return null;
      const arr = [];
      ptsEng.forEach(([x, y, z]) => {
        const v = mapPt(x, y, z, true);
        arr.push(v.x, v.y, v.z);
      });
      const lg = new THREE.BufferGeometry();
      lg.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
      const lm = new THREE.LineBasicMaterial({
        color: colorHex, transparent: opacityVal < 0.99, opacity: opacityVal, clippingPlanes: clipArr,
      });
      const line = new THREE.Line(lg, lm);
      state3d.siteGroup.add(tagSiteObj(line, sKey));
      return line;
    }

    function buildSurfaceSheet(xSts, yCols, zFn, mat, colorFn, sKey) {
      const nX = xSts.length, nY = yCols.length;
      const pos = [], idx = [], cols = colorFn ? [] : null;
      for (let ix = 0; ix < nX; ix++) {
        for (let iy = 0; iy < nY; iy++) {
          const zVal = zFn(xSts[ix], yCols[iy]);
          const v = mapPt(xSts[ix], yCols[iy], zVal, true);
          pos.push(v.x, v.y, v.z);
          if (cols) {
            const c = colorFn(xSts[ix], yCols[iy], zVal);
            cols.push(c[0], c[1], c[2]);
          }
        }
      }
      for (let ix = 0; ix < nX - 1; ix++) {
        for (let iy = 0; iy < nY - 1; iy++) {
          const a = ix * nY + iy, b = (ix + 1) * nY + iy;
          idx.push(a, b, b + 1, a, b + 1, a + 1);
        }
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      if (cols) g.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      const mesh = new THREE.Mesh(g, mat);
      state3d.siteGroup.add(tagSiteObj(mesh, sKey));
      return mesh;
    }

    function addSiteMesh(geom, mat, sKey) {
      const gFlat = geom.index ? geom.toNonIndexed() : geom;
      gFlat.computeVertexNormals();
      const mesh = new THREE.Mesh(gFlat, mat);
      state3d.siteGroup.add(tagSiteObj(mesh, sKey));
      return mesh;
    }

    const allToes = [
      ...geo.piers.map(p => p.foundation.toe_rl_m),
      ...geo.abutments.map(a => a.foundation.toe_rl_m),
      hs.pier_scour_rl_m ?? hs.deepest_bed_rl_m,
    ];
    const zDeepBase = Math.min(...allToes) - 2.0;

    if (state3d.gridHelper) {
      const gScale = Math.max(1.0, (xMaxSite - xMinSite) / 140);
      state3d.gridHelper.scale.set(gScale, 1, gScale);
      state3d.gridHelper.position.y = (zDeepBase - zRef) - 0.5;
    }

    // ALWAYS build siteGroup unconditionally so toggling Earth/Water/Scour back ON always shows them instantaneously!
    {
      const stSet = new Set([xMinSite, xMaxSite, geo.x0_chainage_m, geo.x0_chainage_m + geo.total_length_m]);
      (hs.survey_chs || []).forEach(c => { if (c >= xMinSite && c <= xMaxSite) stSet.add(c); });
      (hs.scour_breaks_m || []).forEach(c => { if (c >= xMinSite && c <= xMaxSite) stSet.add(c); });
      const nFine = 76;
      for (let k = 0; k <= nFine; k++) stSet.add(xMinSite + ((xMaxSite - xMinSite) * k) / nFine);
      const tSts = Array.from(stSet).sort((a, b) => a - b).filter((v, i, arr) => i === 0 || v - arr[i - 1] > 0.04);

      const scFn = hs.scour_fn || (x => hs.bed_fn(x));
      const hflRef = (hs.is_river && hs.hfl_rl_m != null) ? hs.hfl_rl_m : (hs.deepest_bed_rl_m - 10.0);
      const isXrayEarth = Boolean(state3d.xray);
      const earthOp = isXrayEarth ? 0.24 : 0.96;

      // 1. NATURAL GROUND & RIVERBED TERRAIN (Vertex-Colored Grass Banks -> Silt Banks -> Sandy Riverbed!)
      activeSiteKey = "earth";
      const yColsTerr = [-yHalfSite, -yHalfSite * 0.68, -W * 0.62, -W * 0.28, 0, +W * 0.28, +W * 0.62, +yHalfSite * 0.68, +yHalfSite];
      const matTerrainTop = new THREE.MeshStandardMaterial({
        vertexColors: true, roughness: 0.90, metalness: 0.01,
        transparent: isXrayEarth, opacity: earthOp, depthWrite: !isXrayEarth,
        side: THREE.DoubleSide, clippingPlanes: clipArr,
      });
      const lerpRGB = (a, b, t) => {
        const u = clamp(t, 0, 1);
        return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];
      };
      const cGrass = [0.47, 0.61, 0.34]; // Natural sunlit bank grass (#789c57)
      const cBank = [0.71, 0.60, 0.44];  // Sandy earth bank near waterline (#b59970)
      const cBed = [0.58, 0.48, 0.36];   // Submerged sandy-silt riverbed (#947a5c)
      const cDeep = [0.44, 0.36, 0.27];  // Deepest river channel silt (#705c45)
      buildSurfaceSheet(tSts, yColsTerr, xCh => hs.bed_fn(xCh), matTerrainTop, (xCh, yV, zVal) => {
        if (!hs.is_river || hs.hfl_rl_m == null) {
          const hNorm = clamp((zVal - hs.deepest_bed_rl_m) / 4.0, 0, 1);
          return lerpRGB(cBank, cGrass, hNorm);
        }
        const dAbove = zVal - hflRef;
        if (dAbove >= 0.45) return cGrass;
        if (dAbove >= -0.15) return lerpRGB(cBank, cGrass, (dAbove + 0.15) / 0.60);
        const depth = Math.max(0, -dAbove);
        return lerpRGB(cBed, cDeep, clamp(depth / Math.max(1.5, hflRef - hs.deepest_bed_rl_m), 0, 1));
      }, "earth");

      // Layered Geological Cut-Away Skirts (front/back ±yHalfSite + left/right end caps — clean BIM soil block!)
      const matAlluvSide = new THREE.MeshStandardMaterial({
        color: 0xc2a378, roughness: 0.94, metalness: 0.01,
        transparent: true, opacity: isXrayEarth ? 0.16 : 0.72, depthWrite: !isXrayEarth,
        side: THREE.DoubleSide, clippingPlanes: clipArr,
      });
      const matFirmSide = new THREE.MeshStandardMaterial({
        color: 0x7d8791, roughness: 0.96, metalness: 0.02,
        transparent: true, opacity: isXrayEarth ? 0.14 : 0.78, depthWrite: !isXrayEarth,
        side: THREE.DoubleSide, clippingPlanes: clipArr,
      });
      // Build crisp side skirts along ±yHalfSite only (leaves foundations unobstructed inside when X-Ray or cut!)
      const buildSideRibbon = (yEdge, zTopFn, zBotFn, matRibbon) => {
        const posR = [], idxR = [];
        for (let i = 0; i < tSts.length; i++) {
          const x = tSts[i];
          const zT = zTopFn(x), zB = Math.min(zT - 0.04, zBotFn(x));
          const pT = mapPt(x, yEdge, zT, true);
          const pB = mapPt(x, yEdge, zB, true);
          posR.push(pT.x, pT.y, pT.z, pB.x, pB.y, pB.z);
          if (i < tSts.length - 1) {
            const a = i * 2, b = (i + 1) * 2;
            idxR.push(a, b, b + 1, a, b + 1, a + 1);
          }
        }
        const gR = new THREE.BufferGeometry();
        gR.setAttribute("position", new THREE.Float32BufferAttribute(posR, 3));
        gR.setIndex(idxR);
        addSiteMesh(gR, matRibbon, "earth");
      };
      [-yHalfSite, +yHalfSite].forEach(yEdge => {
        buildSideRibbon(yEdge, x => hs.bed_fn(x), x => Math.min(hs.bed_fn(x) - 0.05, scFn(x)), matAlluvSide);
        buildSideRibbon(yEdge, x => Math.min(hs.bed_fn(x) - 0.05, scFn(x)), () => zDeepBase, matFirmSide);
        addSitePolyline(tSts.map(x => [x, yEdge, hs.bed_fn(x) + 0.025]), 0x4b3621, 0.90, "earth");
        addSitePolyline(tSts.map(x => [x, yEdge, zDeepBase]), 0x475569, 0.55, "earth");
      });
      // Close left & right geological cross-section end walls (xMinSite & xMaxSite) so earth forms a complete solid BIM terrain block!
      [tSts[0], tSts[tSts.length - 1]].forEach(xEndCap => {
        const zTopE = hs.bed_fn(xEndCap);
        const zMidE = Math.min(zTopE - 0.05, scFn(xEndCap));
        const buildEndCapQuad = (zHi, zLo, matC) => {
          if (zHi - zLo < 0.04) return;
          const p0 = mapPt(xEndCap, -yHalfSite, zLo, true);
          const p1 = mapPt(xEndCap, +yHalfSite, zLo, true);
          const p2 = mapPt(xEndCap, +yHalfSite, zHi, true);
          const p3 = mapPt(xEndCap, -yHalfSite, zHi, true);
          const gE = new THREE.BufferGeometry();
          gE.setAttribute("position", new THREE.Float32BufferAttribute([
            p0.x, p0.y, p0.z, p1.x, p1.y, p1.z, p2.x, p2.y, p2.z, p3.x, p3.y, p3.z,
          ], 3));
          gE.setIndex([0, 1, 2, 0, 2, 3]);
          addSiteMesh(gE, matC, "earth");
        };
        buildEndCapQuad(zTopE, zMidE, matAlluvSide);
        buildEndCapQuad(zMidE, zDeepBase, matFirmSide);
      });
      // Subtle transverse ground contour lines
      for (let k = 0; k < tSts.length; k += 8) {
        const xk = tSts[k], zk = hs.bed_fn(xk) + 0.02;
        addSitePolyline([[xk, -yHalfSite, zk], [xk, +yHalfSite, zk]], 0x5c4630, 0.16, "earth");
      }

      // 2. APPROACH EMBANKMENT FILL & BITUMINOUS APPROACH ROAD (ZERO concrete bleed-through!)
      const matEmbGrass = new THREE.MeshStandardMaterial({
        color: 0x7b9c57, roughness: 0.88, metalness: 0.01,
        transparent: isXrayEarth, opacity: isXrayEarth ? 0.25 : 0.98, depthWrite: !isXrayEarth,
        side: THREE.DoubleSide, clippingPlanes: clipArr,
      });
      const matEmbCore = new THREE.MeshStandardMaterial({
        color: 0xb0906a, roughness: 0.92, metalness: 0.01,
        transparent: isXrayEarth, opacity: isXrayEarth ? 0.22 : 0.96, depthWrite: !isXrayEarth,
        side: THREE.DoubleSide, clippingPlanes: clipArr,
      });
      const matShoulder = new THREE.MeshStandardMaterial({
        color: 0x94a3b8, roughness: 0.86, metalness: 0.03,
        side: THREE.DoubleSide, clippingPlanes: clipArr,
      });
      const matApprRoad = new THREE.MeshStandardMaterial({
        color: 0x334155, roughness: 0.82, metalness: 0.04,
        side: THREE.DoubleSide, clippingPlanes: clipArr,
      });
      const matRoadMark = new THREE.MeshBasicMaterial({ color: 0xf8fafc, side: THREE.DoubleSide, clippingPlanes: clipArr });

      const buildApproachRoadTop = (xR0, xR1, zFrlRoad) => {
        if (xR1 - xR0 <= 0.35) return;
        const ySh = Math.min(W / 2 - 0.05, Wc / 2 + 1.10);
        // Paved shoulders + dark bituminous carriageway
        const gSh = buildLoftedSolid([xR0, xR1], () => [
          [-ySh, zFrlRoad - 0.14], [+ySh, zFrlRoad - 0.14], [+ySh, zFrlRoad - 0.02], [-ySh, zFrlRoad - 0.02],
        ], true);
        addSiteMesh(gSh, matShoulder, "earth");
        const gRd = buildLoftedSolid([xR0, xR1], () => [
          [-Wc / 2, zFrlRoad - 0.03], [+Wc / 2, zFrlRoad - 0.03], [+Wc / 2, zFrlRoad + 0.01], [-Wc / 2, zFrlRoad + 0.01],
        ], true);
        addSiteMesh(gRd, matApprRoad, "earth");
        // Crisp white edge lines & dashed centerline on approach road
        [-Wc / 2 + 0.18, +Wc / 2 - 0.18].forEach(yLn => {
          addSitePolyline([[xR0 + 0.1, yLn, zFrlRoad + 0.025], [xR1 - 0.1, yLn, zFrlRoad + 0.025]], 0xf8fafc, 0.88, "earth");
        });
        for (let xd = xR0 + 0.6; xd < xR1 - 0.6; xd += 3.2) {
          const xd2 = Math.min(xR1 - 0.3, xd + 1.6);
          addSitePolyline([[xd, 0, zFrlRoad + 0.025], [xd2, 0, zFrlRoad + 0.025]], 0xfef08a, 0.90, "earth");
        }
      };

      if (geo.bridge_type === "boxb") {
        const frlB = geo.spans[0].frl_start_m;
        [[xMinSite, geo.x0_chainage_m], [geo.x0_chainage_m + geo.total_length_m, xMaxSite]].forEach(([xEa, xEb]) => {
          if (xEb - xEa > 0.5) {
            const embSts = Array.from({ length: 11 }, (_, i) => xEa + ((xEb - xEa) * i) / 10);
            const embGeom = buildLoftedSolid(embSts, xCh => {
              const zGl = hs.bed_fn(xCh);
              const zCrest = Math.max(zGl + 0.05, frlB - 0.06);
              const yToe = Math.min(yHalfSite * 0.98, W / 2 + 1.5 * Math.max(0.05, zCrest - zGl));
              return [[-yToe, zGl], [+yToe, zGl], [+W / 2, zCrest], [-W / 2, zCrest]];
            }, true);
            addSiteMesh(embGeom, matEmbGrass, "earth");
            buildApproachRoadTop(xEa, xEb, frlB);
          }
        });
      } else if (geo.abutments && geo.abutments.length === 2) {
        const wwTypeSite = shp.wing_wall_type || "return_parallel";
        const rwBotSite = shp.return_wall_bottom || "sloped";
        geo.abutments.forEach(abSpec => {
          const sgn = abSpec.backfill_sgn;
          const xDwBack = abSpec.chainage_m + sgn * abSpec.cap_back_proj_m * secSkew;
          const xOuter = sgn < 0 ? xMinSite : xMaxSite;
          const xEmbA = Math.min(xDwBack, xOuter), xEmbB = Math.max(xDwBack, xOuter);
          if (xEmbB - xEmbA > 0.6) {
            const rwThkSite = abSpec.return_wall_thk_m || 0.45;
            const rwLenSite = Math.max(2.2, abSpec.return_wall_len_m || 3.5);
            const fndUOffS = Number(abSpec.foundation.u_offset_m || 0);
            const uHeelS = fndUOffS + sgn * (abSpec.foundation.cap_w_long_m / 2);
            const wallSpanSite = (wwTypeSite === "return_parallel" && rwBotSite === "full_depth" && Math.abs(uHeelS - sgn * abSpec.stem_thk_m / 2) > 1.2)
              ? Math.abs(uHeelS - sgn * abSpec.cap_back_proj_m)
              : rwLenSite;
            const xRetEnd = xDwBack + sgn * wallSpanSite * secSkew;
            const xFlareEnd = xRetEnd + sgn * 1.4;

            // Build sorted stations including exact return-wall termination & flare transition so ZERO earth clips outside walls!
            const rawEmbSts = [xEmbA, xEmbB];
            [xRetEnd, xFlareEnd].forEach(xc => {
              if (xc > xEmbA + 0.15 && xc < xEmbB - 0.15) rawEmbSts.push(xc);
            });
            for (let i = 1; i < 16; i++) rawEmbSts.push(xEmbA + ((xEmbB - xEmbA) * i) / 16);
            const embSts = rawEmbSts.sort((a, b) => a - b).filter((v, i, arr) => i === 0 || v - arr[i - 1] > 0.08);

            const isParallelRet = wwTypeSite === "return_parallel";
            const isLShapedRet = wwTypeSite === "l_shaped";
            const isSplayedRet = wwTypeSite === "splayed_30" || wwTypeSite === "splayed_45" || wwTypeSite === "straight_90";
            const splAng = wwTypeSite === "splayed_30" ? (30 * PI / 180) : (wwTypeSite === "splayed_45" ? (45 * PI / 180) : (90 * PI / 180));
            const useQuarterCone = isParallelRet && Boolean(shp.wing_stone_pitching);
            // Match Consultant Half Top Plan: 1:2.0 transverse embankment slope when Quarter-Cone Stone Pitching is ON!
            const sSlopeSite = useQuarterCone ? 2.0 : clamp(Number(shp.wing_slope_ratio || 1.5), 1.25, 2.50);
            const lArm1Site = isLShapedRet ? clamp(Math.max(3.50, abSpec.approach_slab_len_m || 3.5), 2.5, Math.max(2.8, rwLenSite * 0.55)) : wallSpanSite;
            const wallLongSite = isSplayedRet ? (rwLenSite * Math.cos(splAng)) : lArm1Site;
            const xWingEndSite = xDwBack + sgn * wallLongSite * secSkew;
            if (isSplayedRet && xWingEndSite > xEmbA + 0.15 && xWingEndSite < xEmbB - 0.15) {
              embSts.push(xWingEndSite);
              embSts.sort((a, b) => a - b);
            }

            const embGeom = buildLoftedSolid(embSts, xCh => {
              const zGl = hs.bed_fn(xCh);
              const zCrest = Math.max(zGl + 0.05, abSpec.frl_m - 0.08);
              const fillH = Math.max(0.05, zCrest - zGl);
              const distBehind = Math.max(0, (xCh - xDwBack) * sgn);
              const fullToe = Math.min(yHalfSite * 0.94, W / 2 + sSlopeSite * fillH);
              const innerRetY = Math.max(Wc / 2 + 0.15, W / 2 - rwThkSite - 0.06);
              let yTopHalf = W / 2;
              let yBotHalf = fullToe;

              if (isParallelRet || isLShapedRet) {
                const effSpan = isLShapedRet ? lArm1Site : wallSpanSite;
                if (useQuarterCone || rwBotSite === "full_depth" || isLShapedRet) {
                  // Strictly contained inside Parallel Return / L-Arm1 up to effSpan; at xRetEnd meets 1:2 Quarter-Cone / 1:S_H slope FLUSH!
                  if (distBehind <= effSpan - 0.04) {
                    yTopHalf = innerRetY;
                    yBotHalf = innerRetY;
                  } else if (!useQuarterCone && distBehind < effSpan + 1.2) {
                    const blend = clamp((distBehind - effSpan) / 1.2, 0, 1);
                    yTopHalf = innerRetY + (W / 2 - innerRetY) * blend;
                    yBotHalf = innerRetY + (fullToe - innerRetY) * blend;
                  }
                } else {
                  // Open Cantilever Return Wall (pitching OFF): natural 1:S_H grass toe spills cleanly underneath!
                  const blendT = clamp(distBehind / Math.max(1.5, wallSpanSite * 0.85), 0, 1);
                  yTopHalf = innerRetY + (W / 2 - innerRetY) * blendT;
                  yBotHalf = Math.min(fullToe, Math.max(innerRetY + 0.6, innerRetY + (fullToe - innerRetY) * Math.max(0.45, blendT)));
                }
              } else if (isSplayedRet && wallLongSite > 0.3 && distBehind <= wallLongSite + 0.15) {
                // Keep approach embankment tucked neatly INSIDE the splayed wing wall's inner battered face so concrete outer face stays 100% crisp!
                const wallOuterY = W / 2 + distBehind * Math.tan(Math.min(splAng, 1.15));
                const maxWingInY = Math.max(innerRetY, wallOuterY - Math.max(rwThkSite, 0.78) - 0.18);
                yBotHalf = Math.min(fullToe, maxWingInY);
                yTopHalf = Math.min(innerRetY, yBotHalf);
              }
              return [[-yBotHalf, zGl], [+yBotHalf, zGl], [+yTopHalf, zCrest], [-yTopHalf, zCrest]];
            }, true);
            addSiteMesh(embGeom, matEmbGrass, "earth");

            // K-152: AUTHENTIC QUARTER-CONE STONE PITCHING (1:1.5 Long / 1:2.0 Trans) + CURVED RCC TOE WALL + COBBLESTONE BOULDER APRON!
            if (useQuarterCone) {
              if (!window._dlPitchingMats) {
                const mkStoneTex = (isApron) => {
                  const c = document.createElement("canvas");
                  c.width = 256; c.height = 256;
                  const g = c.getContext("2d");
                  g.fillStyle = isApron ? "#57534e" : "#78716c";
                  g.fillRect(0, 0, 256, 256);
                  const cols = isApron ? 9 : 8, rows = isApron ? 9 : 12;
                  const cw = 256 / cols, ch = 256 / rows;
                  const palette = isApron
                    ? ["#a8a29e", "#94a3b8", "#b4a99a", "#78716c", "#cbd5e1", "#8c8275"]
                    : ["#b8afa2", "#a39887", "#c4bbb0", "#8f8578", "#ada395", "#9b9388"];
                  let seed = isApron ? 137 : 42;
                  const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
                  for (let r = 0; r < rows; r++) {
                    const offX = (r % 2) * (cw * 0.48);
                    for (let k = -1; k <= cols; k++) {
                      const cx = k * cw + offX + cw * 0.5 + (rnd() - 0.5) * cw * 0.22;
                      const cy = r * ch + ch * 0.5 + (rnd() - 0.5) * ch * 0.18;
                      const rx = cw * (isApron ? 0.40 : 0.44) * (0.85 + rnd() * 0.22);
                      const ry = ch * (isApron ? 0.39 : 0.42) * (0.85 + rnd() * 0.22);
                      g.fillStyle = palette[Math.floor(rnd() * palette.length)];
                      g.beginPath();
                      if (isApron) {
                        g.ellipse(cx, cy, rx, ry, (rnd() - 0.5) * 0.8, 0, Math.PI * 2);
                      } else {
                        g.roundRect ? g.roundRect(cx - rx, cy - ry, rx * 2, ry * 2, 4) : g.rect(cx - rx, cy - ry, rx * 2, ry * 2);
                      }
                      g.fill();
                      g.strokeStyle = isApron ? "#3f3b37" : "#4f4a44";
                      g.lineWidth = isApron ? 2.4 : 1.8;
                      g.stroke();
                    }
                  }
                  const tex = new THREE.CanvasTexture(c);
                  tex.wrapS = THREE.RepeatWrapping;
                  tex.wrapT = THREE.RepeatWrapping;
                  tex.repeat.set(isApron ? 6 : 4, isApron ? 1.5 : 3);
                  return tex;
                };
                window._dlPitchingMats = { stoneTex: mkStoneTex(false), apronTex: mkStoneTex(true) };
              }
              const matStonePitch = new THREE.MeshStandardMaterial({
                map: window._dlPitchingMats.stoneTex, color: 0xe7e0d5, roughness: 0.92, metalness: 0.02,
                transparent: isXrayEarth, opacity: isXrayEarth ? 0.30 : 0.98, side: THREE.DoubleSide, clippingPlanes: clipArr,
              });
              const matToeWall = new THREE.MeshStandardMaterial({
                color: 0x94a3b8, roughness: 0.80, metalness: 0.05,
                transparent: isXrayEarth, opacity: isXrayEarth ? 0.35 : 0.98, side: THREE.DoubleSide, clippingPlanes: clipArr,
              });
              const matBoulderApron = new THREE.MeshStandardMaterial({
                map: window._dlPitchingMats.apronTex, color: 0xd6cfc7, roughness: 0.96, metalness: 0.02,
                transparent: isXrayEarth, opacity: isXrayEarth ? 0.32 : 0.99, side: THREE.DoubleSide, clippingPlanes: clipArr,
              });

              const xStemFront = abSpec.chainage_m - sgn * (abSpec.stem_thk_m / 2) * secSkew;
              const zTopCone = abSpec.frl_m - 0.10;
              const zGlPivot = hs.bed_fn(xRetEnd);
              const hCone = Math.max(1.2, zTopCone - zGlPivot);
              // Exact Consultant Half Top Plan geometry: 1:1.5 longitudinal reaching A1 front + 1:2.0 transverse meeting 1:2 grass slope!
              const distToA1Front = Math.max(2.2, Math.abs(xRetEnd - xStemFront) + 0.30);
              const rLong = clamp(Math.min(1.5 * hCone, distToA1Front), 2.2, distToA1Front);
              const rTrans = clamp(2.0 * hCone, 2.5, Math.max(2.8, yHalfSite * 0.94 - W / 2));
              const apronW = 1.25;
              const toeW = 0.42;
              const nSegQ = 24;

              [-1, +1].forEach(side => {
                const yPivot = side * (W / 2);
                const xArc = (rL, rT, th) => xRetEnd - sgn * rL * Math.sin(th);
                const yArc = (rL, rT, th) => yPivot + side * rT * Math.cos(th);

                // A. 24-Segment Hand-Packed Stone Pitching Quarter-Cone Shell (UV-mapped stone courses + terrain-hugging rim!)
                const posQ = [], uvQ = [], idxQ = [];
                const nRings = 6;
                for (let ri = 0; ri <= nRings; ri++) {
                  const fr = ri / nRings;
                  for (let k = 0; k <= nSegQ; k++) {
                    const th = (k / nSegQ) * (PI / 2);
                    const px = xArc(rLong * fr, rTrans * fr, th);
                    const py = yArc(rLong * fr, rTrans * fr, th);
                    const zRimBed = hs.bed_fn(px);
                    const pz = zTopCone * (1 - fr) + (zRimBed + 0.08) * fr;
                    const vPt = mapPt(px, py, pz, true);
                    posQ.push(vPt.x, vPt.y, vPt.z);
                    uvQ.push((k / nSegQ) * 2.0, fr * 1.6);
                  }
                }
                const stride = nSegQ + 1;
                for (let ri = 0; ri < nRings; ri++) {
                  for (let k = 0; k < nSegQ; k++) {
                    const a = ri * stride + k, b = a + 1, c = (ri + 1) * stride + k, d = c + 1;
                    idxQ.push(a, c, d, a, d, b);
                  }
                }
                const gPitch = new THREE.BufferGeometry();
                gPitch.setAttribute("position", new THREE.Float32BufferAttribute(posQ, 3));
                gPitch.setAttribute("uv", new THREE.Float32BufferAttribute(uvQ, 2));
                gPitch.setIndex(idxQ);
                gPitch.computeVertexNormals();
                const mPitch = new THREE.Mesh(gPitch, matStonePitch);
                state3d.siteGroup.add(tagSiteObj(mPitch, "earth"));

                // Subtle radial stone-pitching slope guide ribs (visible in plan & isometric!)
                for (let kr = 1; kr < 8; kr++) {
                  const th = (kr / 8) * (PI / 2);
                  const px1 = xArc(rLong, rTrans, th), py1 = yArc(rLong, rTrans, th);
                  addSitePolyline([[xRetEnd, yPivot, zTopCone + 0.03], [px1, py1, hs.bed_fn(px1) + 0.11]], 0x57534e, 0.42, "earth");
                }

                // Helper: Curved extruded ring along the quarter-ellipse (used for Curved RCC Toe Wall + Cobblestone Apron!)
                const buildCurvedBand = (rLIn, rTIn, rLOut, rTOut, zTopOff, zBotOff, matBand, uvRepU) => {
                  const posB = [], uvB = [], idxB = [];
                  for (let k = 0; k <= nSegQ; k++) {
                    const th = (k / nSegQ) * (PI / 2);
                    const xi = xArc(rLIn, rTIn, th), yi = yArc(rLIn, rTIn, th);
                    const xo = xArc(rLOut, rTOut, th), yo = yArc(rLOut, rTOut, th);
                    const zB = 0.5 * (hs.bed_fn(xi) + hs.bed_fn(xo));
                    const p0 = mapPt(xi, yi, zB + zBotOff, true);
                    const p1 = mapPt(xo, yo, zB + zBotOff, true);
                    const p2 = mapPt(xo, yo, zB + zTopOff, true);
                    const p3 = mapPt(xi, yi, zB + zTopOff, true);
                    posB.push(p0.x, p0.y, p0.z, p1.x, p1.y, p1.z, p2.x, p2.y, p2.z, p3.x, p3.y, p3.z);
                    const uT = (k / nSegQ) * uvRepU;
                    uvB.push(uT, 0, uT, 1, uT, 1, uT, 0);
                    if (k < nSegQ) {
                      const a = k * 4, b = (k + 1) * 4;
                      idxB.push(
                        a + 3, a + 2, b + 2, a + 3, b + 2, b + 3, // Top visible surface
                        a + 1, b + 1, b + 2, a + 1, b + 2, a + 2, // Outer face
                        a + 0, a + 3, b + 3, a + 0, b + 3, b + 0, // Inner face
                        a + 0, b + 0, b + 1, a + 0, b + 1, a + 1  // Bottom face
                      );
                    }
                  }
                  const gB = new THREE.BufferGeometry();
                  gB.setAttribute("position", new THREE.Float32BufferAttribute(posB, 3));
                  gB.setAttribute("uv", new THREE.Float32BufferAttribute(uvB, 2));
                  gB.setIndex(idxB);
                  gB.computeVertexNormals();
                  const mB = new THREE.Mesh(gB, matBand);
                  state3d.siteGroup.add(tagSiteObj(mB, "earth"));
                };

                // B. Curved RCC Toe Wall (0.42m wide, buried 0.75m below bed + 0.16m neat concrete curb above bed!)
                buildCurvedBand(
                  Math.max(0.5, rLong - toeW * 0.5), Math.max(0.5, rTrans - toeW * 0.5),
                  rLong + toeW * 0.5, rTrans + toeW * 0.5,
                  0.16, -0.75, matToeWall, 2.0
                );

                // C. Curved Cobblestone / Launching Boulder Apron Band (1.25m wide outer cobblestone ring — MoRTH Cl. 2504!)
                const rLApIn = rLong + toeW * 0.45, rTApIn = rTrans + toeW * 0.45;
                const rLApOut = rLApIn + apronW, rTApOut = rTApIn + apronW;
                buildCurvedBand(rLApIn, rTApIn, rLApOut, rTApOut, 0.14, -0.35, matBoulderApron, 4.5);

                // Crisp dark border polylines outlining Toe Wall & outer Boulder Apron edge for instant blueprint readability!
                const toeLinePts = [], apLinePts = [];
                for (let k = 0; k <= nSegQ; k++) {
                  const th = (k / nSegQ) * (PI / 2);
                  const xt = xArc(rLong, rTrans, th), yt = yArc(rLong, rTrans, th);
                  const xaO = xArc(rLApOut, rTApOut, th), yaO = yArc(rLApOut, rTApOut, th);
                  toeLinePts.push([xt, yt, hs.bed_fn(xt) + 0.19]);
                  apLinePts.push([xaO, yaO, hs.bed_fn(xaO) + 0.17]);
                }
                addSitePolyline(toeLinePts, 0x334155, 0.82, "earth");
                addSitePolyline(apLinePts, 0x44403c, 0.78, "earth");

                // 3D Cobblestone / River Boulder relief pebbles scattered along the curved Launching Apron band!
                const cobGeo = new THREE.DodecahedronGeometry(0.24, 0);
                cobGeo.scale(1.25, 0.65, 1.05);
                const matCob = new THREE.MeshStandardMaterial({
                  color: 0x9c958c, roughness: 0.94, metalness: 0.02,
                  transparent: isXrayEarth, opacity: isXrayEarth ? 0.30 : 0.98, clippingPlanes: clipArr,
                });
                const nCobbles = 28;
                const cobInst = new THREE.InstancedMesh(cobGeo, matCob, nCobbles);
                const dummyC = new THREE.Object3D();
                for (let ci = 0; ci < nCobbles; ci++) {
                  const thC = ((ci + 0.5) / nCobbles) * (PI / 2);
                  const lane = (ci % 2 === 0) ? 0.32 : 0.72;
                  const rLC = rLApIn + apronW * lane;
                  const rTC = rTApIn + apronW * lane;
                  const xc = xArc(rLC, rTC, thC), yc = yArc(rLC, rTC, thC);
                  const pc = mapPt(xc, yc, hs.bed_fn(xc) + 0.14, true);
                  dummyC.position.copy(pc);
                  dummyC.rotation.set(0, thC + (ci * 0.7), 0);
                  const sc = 0.85 + ((ci * 37) % 10) * 0.04;
                  dummyC.scale.set(sc, sc * 0.78, sc * 1.1);
                  dummyC.updateMatrix();
                  cobInst.setMatrixAt(ci, dummyC.matrix);
                }
                cobInst.instanceMatrix.needsUpdate = true;
                state3d.siteGroup.add(tagSiteObj(cobInst, "earth"));
              });
            }

            // Bituminous approach road starting cleanly right after the Approach Slab!
            const xAsphStart = xDwBack + sgn * abSpec.approach_slab_len_m;
            const xR0 = Math.min(xAsphStart, xOuter), xR1 = Math.max(xAsphStart, xOuter);
            if (xR1 - xR0 > 0.4 && (sgn < 0 ? xOuter < xAsphStart : xOuter > xAsphStart)) {
              buildApproachRoadTop(xR0, xR1, abSpec.frl_m);
            }

            // Spill-through slope only for spill-through abutments
            if (abSpec.abutment_type === "spill") {
              const hSpill = Math.max(1.5, abSpec.frl_m - abSpec.gl_m);
              const xSpillToe = xDwBack - sgn * Math.min(geo.total_length_m * 0.24, 1.5 * hSpill);
              const spPair = [xDwBack, xSpillToe].sort((a, b) => a - b);
              const spGeom = buildLoftedSolid(spPair, xCh => {
                const zGl = hs.bed_fn(xCh);
                const isTop = Math.abs(xCh - xDwBack) < 1e-3;
                const zTopSp = isTop ? Math.max(zGl + 0.1, abSpec.z_cap_bot_m) : (zGl + 0.04);
                const yW = isTop ? (W / 2 + 0.4) : Math.min(yHalfSite * 0.95, W / 2 + 1.5 * hSpill);
                return [[-yW, zGl], [+yW, zGl], [+W / 2, zTopSp], [-W / 2, zTopSp]];
              }, true);
              addSiteMesh(spGeom, matEmbCore, "earth");
            }
          }
        });
      }

      // 3. REALISTIC RIVER WATER BODY (Depth-Shaded Reflective Surface + Streamlines + Exact Inner-Abutment Trim!)
      activeSiteKey = "water";
      if (hs.is_river && hs.hfl_rl_m != null && hs.hfl_rl_m > hs.deepest_bed_rl_m + 0.08) {
        const hfl = hs.hfl_rl_m;
        let xChanMin = xMinSite, xChanMax = xMaxSite;
        if (geo.bridge_type !== "boxb" && geo.abutments && geo.abutments.length === 2 && geo.abutments[0].abutment_type !== "spill") {
          // Trim water strictly to INNER river-side faces of A1 (+stem_thk/2) & A2 (-stem_thk/2) — never behind stems!
          const a1River = geo.abutments[0].chainage_m - geo.abutments[0].backfill_sgn * (geo.abutments[0].stem_thk_m / 2);
          const a2River = geo.abutments[1].chainage_m - geo.abutments[1].backfill_sgn * (geo.abutments[1].stem_thk_m / 2);
          xChanMin = Math.min(a1River, a2River);
          xChanMax = Math.max(a1River, a2River);
        } else if (geo.bridge_type === "boxb") {
          xChanMin = geo.x0_chainage_m;
          xChanMax = geo.x0_chainage_m + geo.total_length_m;
        }

        const candSts = tSts.filter(x => x >= xChanMin - 1e-4 && x <= xChanMax + 1e-4);
        if (!candSts.length || candSts[0] > xChanMin + 0.02) candSts.unshift(xChanMin);
        if (candSts[candSts.length - 1] < xChanMax - 0.02) candSts.push(xChanMax);

        const wetRuns = [];
        let curRun = [];
        for (let i = 0; i < candSts.length; i++) {
          const xCur = candSts[i], zCur = hs.bed_fn(xCur);
          if (i > 0) {
            const xPrev = candSts[i - 1], zPrev = hs.bed_fn(xPrev);
            if ((zPrev >= hfl && zCur < hfl) || (zPrev < hfl && zCur >= hfl)) {
              const uCross = (hfl - zPrev) / (zCur - zPrev);
              const xShore = xPrev + uCross * (xCur - xPrev);
              if (zPrev >= hfl) curRun = [xShore];
              else {
                curRun.push(xShore);
                if (curRun.length >= 2) wetRuns.push(curRun);
                curRun = [];
              }
            }
          }
          if (zCur < hfl) curRun.push(xCur);
        }
        if (curRun.length >= 2) wetRuns.push(curRun);

        const matWaterVol = new THREE.MeshStandardMaterial({
          color: 0x0284c7, roughness: 0.14, metalness: 0.12,
          transparent: true, opacity: 0.28, depthWrite: false, side: THREE.DoubleSide, clippingPlanes: clipArr,
        });
        const matWaterTop = new THREE.MeshStandardMaterial({
          vertexColors: true, roughness: 0.08, metalness: 0.18,
          transparent: true, opacity: 0.46, depthWrite: false, side: THREE.DoubleSide, clippingPlanes: clipArr,
        });
        const maxWaterDepth = Math.max(1.2, hfl - hs.deepest_bed_rl_m);
        const cShallow = [0.22, 0.76, 0.98]; // Crystal-clear shallow sky-blue (#38c2fa)
        const cDeepWat = [0.02, 0.48, 0.78]; // Transparent river blue (#057ac7)
        const yColsWat = Array.from({ length: 11 }, (_, i) => -yHalfSite + (2 * yHalfSite * i) / 10);

        wetRuns.forEach(wSts => {
          if (wSts[wSts.length - 1] - wSts[0] < 0.5) return;
          // Water volume cut-away side walls along ±yHalfSite
          [-yHalfSite, +yHalfSite].forEach(yE => {
            const posW = [], idxW = [];
            for (let i = 0; i < wSts.length; i++) {
              const x = wSts[i];
              const zB = Math.min(hfl - 0.01, hs.bed_fn(x));
              const pT = mapPt(x, yE, hfl, true);
              const pB = mapPt(x, yE, zB, true);
              posW.push(pT.x, pT.y, pT.z, pB.x, pB.y, pB.z);
              if (i < wSts.length - 1) {
                const a = i * 2, b = (i + 1) * 2;
                idxW.push(a, b, b + 1, a, b + 1, a + 1);
              }
            }
            const gW = new THREE.BufferGeometry();
            gW.setAttribute("position", new THREE.Float32BufferAttribute(posW, 3));
            gW.setIndex(idxW);
            addSiteMesh(gW, matWaterVol, "water");
          });

          // Crystal-clear transparent blue water surface (submerged piers, footings & riverbed clearly visible!)
          buildSurfaceSheet(wSts, yColsWat, (xCh, yV) => {
            const ripple = 0.014 * Math.sin(xCh * 0.45 + yV * 0.30);
            return hfl + 0.01 + ripple;
          }, matWaterTop, (xCh) => {
            const dWat = Math.max(0, hfl - hs.bed_fn(xCh));
            const tD = clamp(dWat / maxWaterDepth, 0, 1);
            return lerpRGB(cShallow, cDeepWat, Math.pow(tD, 0.70));
          }, "water");

          // Crisp HFL waterline along both cut edges + subtle natural shoreline edge where water meets banks
          [-yHalfSite, +yHalfSite].forEach(yE => {
            addSitePolyline([[wSts[0], yE, hfl + 0.025], [wSts[wSts.length - 1], yE, hfl + 0.025]], 0x0284c7, 0.90, "water");
          });
          [wSts[0], wSts[wSts.length - 1]].forEach(xSh => {
            addSitePolyline([[xSh, -yHalfSite, hfl + 0.025], [xSh, +yHalfSite, hfl + 0.025]], 0xbae6fd, 0.55, "water");
          });
        });

        // Subtle LWL (Low Water Level) reference waterline if defined below HFL
        if (hs.lwl_rl_m != null && hs.lwl_rl_m > hs.deepest_bed_rl_m + 0.08 && hs.lwl_rl_m < hfl - 0.30) {
          const lwl = hs.lwl_rl_m;
          [-yHalfSite, +yHalfSite].forEach(yE => {
            addSitePolyline([[xChanMin, yE, lwl], [xChanMax, yE, lwl]], 0x38bdf8, 0.55, "water");
          });
        }

        if (state3d.showWater) {
          state3d.labelsData.push({
            pt: mapPt(geo.x_mid_m, yHalfSite * 0.72, hfl + 0.25, true),
            text: `HFL ${hfl.toFixed(2)} m`,
            kind: "water",
          });
        }
      }

      // 4. CONNECTED 3D IRC:78 SCOUR ENVELOPE
      activeSiteKey = "scour";
      if (hs.is_river && hs.eff_scour_m > 0.05) {
        const xSc0 = geo.x0_chainage_m - 1.2;
        const xSc1 = geo.x0_chainage_m + geo.total_length_m + 1.2;
        const scSts = tSts.filter(x => x >= xSc0 && x <= xSc1);
        if (scSts.length >= 2) {
          const matScourSurf = new THREE.MeshBasicMaterial({
            color: 0xdc2626, transparent: true, opacity: 0.18, depthWrite: false, side: THREE.DoubleSide, clippingPlanes: clipArr,
          });
          buildSurfaceSheet(scSts, [-yHalfSite * 0.96, -W * 0.6, 0, +W * 0.6, +yHalfSite * 0.96], xCh => scFn(xCh), matScourSurf, null, "scour");
          [-yHalfSite * 0.96, +yHalfSite * 0.96].forEach(yE => {
            addSitePolyline(scSts.map(x => [x, yE, scFn(x) + 0.02]), 0xdc2626, 0.95, "scour");
          });
          (hs.scour_breaks_m || []).forEach(xb => {
            if (xb >= xSc0 && xb <= xSc1) {
              const zb = scFn(xb) + 0.02;
              addSitePolyline([[xb, -yHalfSite * 0.96, zb], [xb, +yHalfSite * 0.96, zb]], 0xdc2626, 0.55, "scour");
            }
          });
          if (state3d.showScour && geo.num_spans > 1 && geo.bridge_type !== "boxb") {
            state3d.labelsData.push({
              pt: mapPt(geo.x_mid_m, -yHalfSite * 0.72, hs.pier_scour_rl_m + 0.25, true),
              text: `Pier Scour RL ${hs.pier_scour_rl_m.toFixed(2)}m (2.0 d_sm)`,
              kind: "scour",
            });
          }
        }
      }
      activeSiteKey = "earth";
    }

    const box = new THREE.Box3();
    box.expandByObject(state3d.bridgeGroup);
    if (!box.isEmpty()) {
      state3d.bounds = {
        minX: box.min.x, maxX: box.max.x,
        minY: box.min.y, maxY: box.max.y,
        minZ: box.min.z, maxZ: box.max.z,
        spanL: Math.max(8, geo.total_length_m),
        deckW: W,
      };
    }
    updateClipPlane();
    state3d.needsRender = true;
  }

  // =========================================================================
  // 5. CAMERA PRESETS, SMOOTH ORBIT/PAN/ZOOM & CLIPPING PLANE
  // =========================================================================
  function syncCameraFromSpherical() {
    if (!state3d.camera) return;
    const s = state3d.camSpherical;
    const sinPhi = Math.sin(s.phi);
    const x = s.targetX + s.radius * sinPhi * Math.sin(s.theta);
    const y = s.targetY + s.radius * Math.cos(s.phi);
    const z = s.targetZ + s.radius * sinPhi * Math.cos(s.theta);
    state3d.camera.position.set(x, y, z);
    state3d.camera.lookAt(s.targetX, s.targetY, s.targetZ);
    state3d.needsRender = true;
  }

  function applyCameraPreset(preset) {
    const b = state3d.bounds;
    const cx = (b.minX + b.maxX) / 2;
    const cy = (b.minY + b.maxY) / 2 + 0.8;
    const cz = (b.minZ + b.maxZ) / 2;
    const spanExt = Math.max(18, b.maxX - b.minX, (b.maxY - b.minY) * 1.75);
    const s = state3d.camSpherical;

    if (preset === "iso") {
      s.targetX = cx; s.targetY = cy; s.targetZ = cz;
      s.theta = -0.60; s.phi = 1.15; s.radius = spanExt * 0.90;
    } else if (preset === "front") {
      s.targetX = cx; s.targetY = cy; s.targetZ = cz;
      s.theta = 0.0; s.phi = PI / 2 - 0.03; s.radius = spanExt * 0.94;
    } else if (preset === "plan") {
      s.targetX = cx; s.targetY = b.maxY - 1.0; s.targetZ = cz;
      s.theta = 0.0; s.phi = 0.06; s.radius = spanExt * 0.92;
    } else if (preset === "xsect") {
      s.targetX = 0; s.targetY = (b.minY + b.maxY) * 0.52; s.targetZ = 0;
      s.theta = PI / 2; s.phi = 1.44; s.radius = Math.max(13, b.deckW * 1.75);
      state3d.clipAxis = "long";
      state3d.clipPct = 0;
      syncToolbarUI();
      if (state3d.canonicalGeo) buildThreeSceneFromGeo(state3d.canonicalGeo);
    } else if (preset === "pier") {
      const geo = state3d.canonicalGeo;
      const p0 = geo && geo.piers && geo.piers[0];
      const px = p0 ? (p0.chainage_m - geo.x_mid_m) : 0;
      s.targetX = px; s.targetY = cy - 1.0; s.targetZ = 0;
      s.theta = -0.72; s.phi = 1.22; s.radius = Math.max(15, b.deckW * 2.1, (b.maxY - b.minY) * 0.95);
    } else if (preset === "abut") {
      s.targetX = b.minX + Math.min(6.0, (b.maxX - b.minX) * 0.12); s.targetY = cy * 0.6; s.targetZ = 0;
      s.theta = 0.78; s.phi = 1.20; s.radius = Math.max(15, b.deckW * 1.9);
    } else if (preset === "soffit") {
      s.targetX = cx; s.targetY = 0; s.targetZ = cz;
      s.theta = -0.55; s.phi = 1.80; s.radius = Math.max(16, b.deckW * 2.2);
    }
    syncCameraFromSpherical();
  }

  function updateClipPlane() {
    const THREE = window.THREE;
    if (!THREE || !state3d.clipPlane || !state3d.renderer) return;
    if (state3d.clipAxis === "none") {
      state3d.renderer.localClippingEnabled = false;
      return;
    }
    state3d.renderer.localClippingEnabled = true;
    const b = state3d.bounds;
    const u = (state3d.clipPct + 100) / 200;
    if (state3d.clipAxis === "long") {
      const xCut = b.minX + u * (b.maxX - b.minX);
      state3d.clipPlane.set(new THREE.Vector3(-1, 0, 0), xCut);
    } else {
      const zCut = b.minZ + u * (b.maxZ - b.minZ);
      state3d.clipPlane.set(new THREE.Vector3(0, 0, -1), zCut);
    }
    state3d.needsRender = true;
  }

  // =========================================================================
  // 6. FLOATING 2D CALLOUT OVERLAY PROJECTION + TELEMETRY STRIP
  // =========================================================================
  function updateHtmlOverlay() {
    const layer = document.getElementById("dl-3d-labels");
    const vp = document.getElementById("dl-3d-canvas-wrap");
    if (!layer || !vp || !state3d.camera) return;
    if (!state3d.showLabels || !state3d.labelsData.length) {
      layer.innerHTML = "";
      return;
    }
    const w = vp.clientWidth || 900;
    const h = vp.clientHeight || 430;
    const html = [];
    for (const item of state3d.labelsData) {
      const v = item.pt.clone().project(state3d.camera);
      if (v.z < -1 || v.z > 1) continue;
      const px = ((v.x + 1) * 0.5) * w;
      const py = ((-v.y + 1) * 0.5) * h;
      if (px < 24 || px > w - 24 || py < 16 || py > h - 18) continue;
      html.push(`<span class="dl-3d-tag dl-3d-tag-${item.kind}" style="left:${px.toFixed(1)}px;top:${py.toFixed(1)}px">${item.text}</span>`);
    }
    layer.innerHTML = html.join("");
  }

  function updateHudSummary(geo) {
    const el = document.getElementById("dl-3d-hud");
    if (!el || !geo) return;
    const tb = geo.tbeam_girder;
    const p0 = geo.piers[0];
    const ab0 = geo.abutments[0];
    const bt = geo.bridge_type;

    let supTxt = `Depth D=${geo.deck.D_super_m.toFixed(2)}m`;
    if (bt === "tbeam") supTxt = `Bulb-T: ${tb.num_girders} Nos @ ${tb.girder_spacing_m.toFixed(2)}m · D=${geo.deck.D_super_m.toFixed(2)}m`;
    else if (bt === "psci") supTxt = `PSC I-Girders: ${tb.num_girders} Nos @ ${tb.girder_spacing_m.toFixed(2)}m · D=${geo.deck.D_super_m.toFixed(2)}m + Draped PT`;
    else if (bt === "splate") supTxt = `Steel I-Girders (E350): ${tb.num_girders} Nos + Stiffeners & K-Bracing · D=${geo.deck.D_super_m.toFixed(2)}m`;
    else if (bt === "sbox") supTxt = `Steel Tub Girders: ${tb.num_girders} Nos · D=${geo.deck.D_super_m.toFixed(2)}m`;
    else if (bt === "box") supTxt = `Hollow PSC Box (${geo.psc_box_spec.cells}-Cell) · D=${geo.deck.D_super_m.toFixed(2)}m`;
    else if (bt === "boxb" && geo.box_culvert_spec) supTxt = `${geo.box_culvert_spec.n_cells}-Cell Monolithic RCC Box + 45° Haunches · Hc=${geo.box_culvert_spec.Hc_m.toFixed(2)}m`;
    else if (bt === "truss") supTxt = `${geo.truss_spec.subtype.toUpperCase()} ${geo.truss_spec.through ? "Through" : "Deck"} Truss · H=${geo.truss_spec.height_m.toFixed(1)}m (${geo.truss_spec.panels} panels)`;
    else if (bt === "arch") supTxt = `Tied Steel Box Arch · Rise=${geo.longspan_spec.sag_m.toFixed(1)}m · Hangers @ ${geo.longspan_spec.hanger_sp_m}m`;
    else if (bt === "cs") supTxt = `Cable-Stayed (${geo.longspan_spec.Ls_m}+${geo.longspan_spec.Lm_m}+${geo.longspan_spec.Ls_m}m) · Pylon +${geo.longspan_spec.hp_above_deck_m.toFixed(1)}m`;
    else if (bt === "extra") supTxt = `Extradosed Haunched Box (Dpy=${geo.longspan_spec.Dpy_m.toFixed(2)}m → Dd=${geo.longspan_spec.Dd_m.toFixed(2)}m)`;
    else if (bt === "susp") supTxt = `Suspension (${geo.longspan_spec.Ls_m}+${geo.longspan_spec.Lm_m}+${geo.longspan_spec.Ls_m}m) · Sag=${geo.longspan_spec.sag_m.toFixed(1)}m + Anchorages`;

    const pTxt = bt === "boxb"
      ? `Closed Rigid Frame + Flared Wingwalls`
      : p0
        ? (p0.pier_type === "pylon"
            ? `Towers: ${geo.piers.length}× 3D H-Frame (${p0.pylon_bl_m.toFixed(1)}×${p0.pylon_bt_m.toFixed(1)}m · ${p0.foundation.kind.toUpperCase()})`
            : `Piers: ${geo.piers.length}× (${p0.pier_type.toUpperCase()} ${p0.n_cols}×Ø${(p0.col_dia_m * 1000).toFixed(0)}mm · ${p0.foundation.kind.toUpperCase()})`)
        : `Single-Span (No River Pier)`;
    const abTxt = ab0 ? `Abut: ${ab0.abutment_type.toUpperCase()} (ts=${(ab0.stem_thk_m * 1000).toFixed(0)}mm · ${ab0.foundation.kind.toUpperCase()})` : "";
    const syncedTplList = geo.rebar_detail && geo.rebar_detail.synced_templates
      ? Array.from(new Set(Object.values(geo.rebar_detail.synced_templates).map(t => t.id).filter(Boolean)))
      : [];
    const rbTxt = state3d.showRebar && geo.rebar_detail
      ? `<b style="color:#b91c1c">IS:2502 Rebar ON (${geo.rebar_detail.total_bar_marks} Bar Marks${syncedTplList.length ? ` · Synced 1:1: ${syncedTplList.join(", ")}` : ""})</b>`
      : "";

    const shpApi = window.DLComponentShapes;
    const shpWarns = (shpApi && typeof shpApi.validateCombinations === "function")
      ? shpApi.validateCombinations(geo).filter(w => w.level === "warning" || w.level === "error")
      : [];
    const shpQty = (shpApi && typeof shpApi.computeShapeQuantities === "function")
      ? shpApi.computeShapeQuantities(geo)
      : null;
    const shpQtyTxt = shpQty
      ? `<span style="color:#0f766e;font-weight:700">Shapes: Wing ${shpQty.wing_return_walls_m3.toFixed(1)}m³ · ΔConc ${shpQty.delta_vs_flat_m3 >= 0 ? "+" : ""}${shpQty.delta_vs_flat_m3.toFixed(1)}m³ (${shpQty.delta_vs_flat_pct >= 0 ? "+" : ""}${shpQty.delta_vs_flat_pct}%)</span>`
      : "";
    const shpWarnTxt = shpWarns.length
      ? `<button type="button" id="dl-3d-hud-warn" style="border:1px solid #f59e0b;background:#fffbeb;color:#92400e;font-size:11px;font-weight:700;padding:1px 7px;border-radius:10px;cursor:pointer" title="${shpWarns.map(w => w.title).join(" | ")}">⚠ ${shpWarns.length} Shape Check</button>`
      : "";

    el.innerHTML = [
      `<b>1:1 True Scale (${geo.bridge_type.toUpperCase()})</b>`,
      `<span>Spans: ${geo.num_spans} (${geo.total_length_m.toFixed(1)} m total${geo.skew_deg ? ` · Skew ${geo.skew_deg}°` : ""})</span>`,
      `<span>Deck: W=${geo.deck.overall_width_m.toFixed(2)}m (CW ${geo.deck.carriageway_width_m.toFixed(2)}m)</span>`,
      `<span>${supTxt}</span>`,
      `<span>${pTxt}</span>`,
      abTxt ? `<span>${abTxt}</span>` : "",
      shpQtyTxt,
      shpWarnTxt,
      rbTxt,
    ].filter(Boolean).join(" · ");

    const wBtn = document.getElementById("dl-3d-hud-warn");
    if (wBtn && shpApi && typeof shpApi.openModal === "function") {
      wBtn.onclick = () => shpApi.openModal({ tab: "wings" });
    }

    // Also keep Stage-1 Material Calculation synced live right beneath the Concrete/Steel summary strip (#strip)!
    const stripEl = document.getElementById("strip");
    if (stripEl && shpQty) {
      let matBar = document.getElementById("dl-shape-mat-strip");
      if (!matBar) {
        matBar = document.createElement("div");
        matBar.id = "dl-shape-mat-strip";
        matBar.style.cssText = "margin:6px 0 8px;padding:7px 12px;border-radius:8px;background:#f8fafc;border:1px solid #cbd5e1;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;font-size:11.8px;color:#0f172a";
        stripEl.insertAdjacentElement("afterend", matBar);
      }
      const presetLbl = shpApi && typeof shpApi.getPresetLabel === "function" ? shpApi.getPresetLabel() : "Standard";
      matBar.innerHTML = `
        <span><b>📐 3D Shape Quantities (${presetLbl}):</b> Footings+Caps <b>${(shpQty.pier_footings_m3 + shpQty.pier_caps_m3 + shpQty.abut_footings_m3 + shpQty.abut_caps_m3).toFixed(1)} m³</b> · Wing/Return Walls <b>${shpQty.wing_return_walls_m3.toFixed(1)} m³</b>${shpQty.wing_strip_footings_m3 > 0 ? ` (+${shpQty.wing_strip_footings_m3.toFixed(1)} m³ strip fnd · ${shpQty.wing_pcc_m3.toFixed(1)} m³ PCC)` : ""} · Wing Rebar <b>${shpQty.wing_rebar_mt.toFixed(2)} MT</b> · Shape Δ vs Flat Box: <b style="color:${shpQty.delta_vs_flat_m3 <= 0 ? "#0f766e" : "#b45309"}">${shpQty.delta_vs_flat_m3 >= 0 ? "+" : ""}${shpQty.delta_vs_flat_m3.toFixed(1)} m³ (${shpQty.delta_vs_flat_pct >= 0 ? "+" : ""}${shpQty.delta_vs_flat_pct}%)</b></span>
        ${shpWarns.length ? `<button type="button" id="dl-mat-warn-btn" style="border:1px solid #f59e0b;background:#fffbeb;color:#92400e;font-size:11px;font-weight:700;padding:2px 8px;border-radius:6px;cursor:pointer">⚠ ${shpWarns[0].title}</button>` : `<span style="color:#0f766e;font-weight:700">✓ Shapes Valid</span>`}
      `;
      const mwBtn = document.getElementById("dl-mat-warn-btn");
      if (mwBtn && shpApi && typeof shpApi.openModal === "function") {
        mwBtn.onclick = () => shpApi.openModal({ tab: "wings" });
      }
    }
  }

  // =========================================================================
  // 7. DOM MOUNT, INTERACTIVE CONTROLS & AUTO-REFRESH HOOK
  // =========================================================================
  function getTargetHeight() {
    return state3d.expanded ? 670 : 460;
  }

  function initWebGLIfNeeded() {
    const THREE = window.THREE;
    const wrap = document.getElementById("dl-3d-canvas-wrap");
    if (!THREE || !wrap || state3d.renderer) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf4f7fb);

    const w = Math.max(400, Math.min(2400, wrap.clientWidth || 980));
    const h = getTargetHeight();
    wrap.style.height = h + "px";
    const camera = new THREE.PerspectiveCamera(40, w / h, 0.25, 5000);

    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    renderer.domElement.style.display = "block";
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = h + "px";
    wrap.insertBefore(renderer.domElement, wrap.firstChild);

    const hemi = new THREE.HemisphereLight(0xffffff, 0xcbd5e1, 0.92);
    scene.add(hemi);
    const sun1 = new THREE.DirectionalLight(0xffffff, 0.85);
    sun1.position.set(65, 110, 75);
    scene.add(sun1);
    const sun2 = new THREE.DirectionalLight(0xe2e8f0, 0.42);
    sun2.position.set(-70, 45, -65);
    scene.add(sun2);

    const grid = new THREE.GridHelper(160, 32, 0x94a3b8, 0xdbe3ec);
    grid.position.y = -8.0;
    grid.material.transparent = true;
    grid.material.opacity = 0.32;
    scene.add(grid);

    state3d.scene = scene;
    state3d.camera = camera;
    state3d.renderer = renderer;
    state3d.gridHelper = grid;
    state3d.lastW = w;
    state3d.lastH = h;
    state3d.clipPlane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
    state3d.bridgeGroup = new THREE.Group();
    state3d.siteGroup = new THREE.Group();
    state3d.rebarGroup = new THREE.Group();
    state3d.edgeGroup = new THREE.Group();
    scene.add(state3d.siteGroup);
    scene.add(state3d.bridgeGroup);
    scene.add(state3d.rebarGroup);
    scene.add(state3d.edgeGroup);

    const dom = renderer.domElement;
    dom.addEventListener("contextmenu", e => e.preventDefault());
    dom.addEventListener("pointerdown", e => {
      state3d.pointer = { down: true, button: e.button, shift: e.shiftKey, x: e.clientX, y: e.clientY };
      dom.setPointerCapture(e.pointerId);
    });
    dom.addEventListener("pointermove", e => {
      if (!state3d.pointer.down) return;
      const dx = e.clientX - state3d.pointer.x;
      const dy = e.clientY - state3d.pointer.y;
      state3d.pointer.x = e.clientX;
      state3d.pointer.y = e.clientY;
      const s = state3d.camSpherical;
      if (state3d.pointer.button === 0 && !e.shiftKey) {
        s.theta -= dx * 0.0065;
        s.phi = clamp(s.phi - dy * 0.0065, 0.05, PI - 0.08);
      } else {
        const panScale = s.radius * 0.0014;
        const rightX = Math.cos(s.theta), rightZ = -Math.sin(s.theta);
        s.targetX -= dx * rightX * panScale;
        s.targetZ -= dx * rightZ * panScale;
        s.targetY += dy * panScale;
      }
      syncCameraFromSpherical();
    });
    const endPtr = () => { state3d.pointer.down = false; };
    dom.addEventListener("pointerup", endPtr);
    dom.addEventListener("pointercancel", endPtr);
    dom.addEventListener("wheel", e => {
      e.preventDefault();
      const s = state3d.camSpherical;
      const maxZoom = Math.max(850, (state3d.bounds.spanL || 50) * 3.4);
      s.radius = clamp(s.radius * (e.deltaY > 0 ? 1.10 : 0.90), 2.5, maxZoom);
      syncCameraFromSpherical();
    }, { passive: false });

    window.addEventListener("resize", () => requestAnimationFrame(resizeViewport));

    const loop = () => {
      state3d.animId = requestAnimationFrame(loop);
      if (state3d.mode !== "3d" || !state3d.needsRender) return;
      state3d.needsRender = false;
      renderer.render(scene, camera);
      updateHtmlOverlay();
    };
    loop();
  }

  function resizeViewport() {
    const wrap = document.getElementById("dl-3d-canvas-wrap");
    if (!wrap || !state3d.renderer || !state3d.camera) return;
    const w = Math.max(360, Math.min(2400, wrap.clientWidth || 980));
    const h = getTargetHeight();
    wrap.style.height = h + "px";
    if (Math.abs(w - (state3d.lastW || 0)) < 2 && h === (state3d.lastH || 0)) {
      state3d.needsRender = true;
      return;
    }
    state3d.lastW = w;
    state3d.lastH = h;
    state3d.camera.aspect = w / h;
    state3d.camera.updateProjectionMatrix();
    state3d.renderer.setSize(w, h, false);
    state3d.renderer.domElement.style.height = h + "px";
    state3d.needsRender = true;
  }

  function refreshFromLiveStage1(forceCameraFit) {
    if (typeof res === "undefined" || !res || !res.P) return;
    const prevType = state3d.canonicalGeo ? state3d.canonicalGeo.bridge_type : "";
    const prevSpan = state3d.bounds.spanL;
    const geo = extractCanonicalGeometry(res);
    if (!geo) return;
    state3d.canonicalGeo = geo;

    if (state3d.mode !== "3d") return;
    initWebGLIfNeeded();
    buildThreeSceneFromGeo(geo);
    updateHudSummary(geo);
    if (forceCameraFit || geo.bridge_type !== prevType || Math.abs(geo.total_length_m - prevSpan) > Math.max(6.0, prevSpan * 0.20)) {
      applyCameraPreset("iso");
    } else {
      syncCameraFromSpherical();
    }
    if (state3d.renderer && state3d.scene && state3d.camera) {
      state3d.renderer.render(state3d.scene, state3d.camera);
      updateHtmlOverlay();
    }
  }

  function setViewMode(mode) {
    const is3d = mode === "3d";
    state3d.mode = is3d ? "3d" : "2d";
    const skBox = document.querySelector(".sketchbox");
    const v3Box = document.getElementById("dl-3d-panel");
    if (skBox) skBox.style.setProperty("display", is3d ? "none" : "block", "important");
    if (v3Box) v3Box.style.setProperty("display", is3d ? "block" : "none", "important");
    syncToolbarUI();
    if (is3d) {
      const firstOpen = !state3d.renderer;
      refreshFromLiveStage1(firstOpen);
      requestAnimationFrame(resizeViewport);
    }
  }

  function exportCivilNx3DJson() {
    const rNow = typeof res !== "undefined" ? res : null;
    const geo = rNow ? extractCanonicalGeometry(rNow) : state3d.canonicalGeo;
    if (!geo) return null;
    const clean = Object.assign({}, geo, {
      hydraulics_site: Object.assign({}, geo.hydraulics_site, { bed_fn: undefined, scour_fn: undefined }),
      raw_S: undefined,
      raw_sk: undefined,
    });
    const blob = new Blob([JSON.stringify(clean, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `Bridge_3D_Geometry_GAD_Rebar_${geo.bridge_type.toUpperCase()}_${geo.total_length_m}m.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1200);
    if (typeof toast === "function") toast("Exported 1:1 3D Bridge + IS:2502 Rebar & GAD JSON.");
    return clean;
  }

  function applyRebarVisibilityFilters() {
    if (!state3d.rebarGroup) return;
    state3d.rebarGroup.children.forEach(ch => {
      const bk = ch && ch.userData && ch.userData.rebarBucket;
      if (bk) ch.visible = state3d.rebarFilters[bk] !== false;
    });
    state3d.needsRender = true;
    if (state3d.renderer && state3d.scene && state3d.camera) {
      state3d.renderer.render(state3d.scene, state3d.camera);
    }
  }

  async function exportPure3DBridgeDxf() {
    const btn = document.getElementById("dl-3d-export-dxf");
    const origText = btn ? btn.textContent : "";
    try {
      if (btn) { btn.disabled = true; btn.textContent = "⏳ Building 3D DXF..."; }
      const rNow = typeof res !== "undefined" ? res : null;
      const geo = rNow ? extractCanonicalGeometry(rNow) : state3d.canonicalGeo;
      if (!geo) throw new Error("Bridge 3D model is not ready yet.");
      const cleanGeo = Object.assign({}, geo, {
        hydraulics_site: Object.assign({}, geo.hydraulics_site, { bed_fn: undefined, scour_fn: undefined }),
        raw_S: undefined,
        raw_sk: undefined,
      });
      const stage1P = (rNow && rNow.P) ? rNow.P : (typeof P !== "undefined" ? P : {});
      const compShapes = (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
        ? window.DLComponentShapes.get() : null;
      const body = {
        bridge_name: stage1P.proj || `Bridge_${String(geo.bridge_type || "tbeam").toUpperCase()}_${geo.total_length_m}m`,
        P: stage1P,
        res: rNow ? { P: stage1P, S: rNow.S || {}, pier: rNow.pier || {}, ab: rNow.ab || {}, abL: rNow.abL || {}, abR: rNow.abR || {}, siteCtx: rNow.siteCtx || {}, brg: rNow.brg || {} } : {},
        stage1_result: rNow ? { P: stage1P, S: rNow.S || {}, pier: rNow.pier || {}, ab: rNow.ab || {}, abL: rNow.abL || {}, abR: rNow.abR || {}, siteCtx: rNow.siteCtx || {}, brg: rNow.brg || {} } : {},
        geometry_3d: cleanGeo,
        component_shapes: compShapes,
        rebar_tpl_cfg: (stage1P && stage1P.rebarTplCfg) || {},
        rebar_filters: Object.assign({}, state3d.rebarFilters),
      };
      const resp = await fetch("/api/stage3/export-3d-bridge-dxf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.detail || data.error || "3D DXF export failed");
      if (data.dxf_url) {
        const a = document.createElement("a");
        a.href = data.dxf_url;
        a.download = data.dxf_filename || "DesignLine_Pure_3D_Bridge.dxf";
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      if (typeof toast === "function") {
        toast(`Pure 3D Bridge DXF ready (${data.dxf_filename}, ${(data.entity_counts && data.entity_counts.rebar_polylines) || 0} 3D bars, 0 audit errors). Open in AutoCAD → 3DORBIT / SECTIONPLANE / VIEWBASE!`);
      }
      return data;
    } catch (err) {
      console.error("[DL_3D exportPure3DBridgeDxf]", err);
      if (typeof toast === "function") toast("3D DXF Export Error: " + (err && err.message ? err.message : String(err)));
      return null;
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = origText || "🧊 3D DXF (AutoCAD)"; }
    }
  }

  function applyComponentVisibility() {
    [state3d.bridgeGroup, state3d.edgeGroup].forEach(grp => {
      if (!grp) return;
      grp.children.forEach(ch => {
        const k = ch && ch.userData && ch.userData.compKey;
        if (k) ch.visible = state3d.compVis[k] !== false;
      });
    });
    if (state3d.siteGroup) {
      state3d.siteGroup.children.forEach(ch => {
        const sk = ch && ch.userData && ch.userData.siteKey;
        if (sk === "earth") ch.visible = Boolean(state3d.showEarth);
        else if (sk === "water") ch.visible = Boolean(state3d.showWater);
        else if (sk === "scour") ch.visible = Boolean(state3d.showScour);
      });
    }
    state3d.needsRender = true;
    if (state3d.renderer && state3d.scene && state3d.camera) {
      state3d.renderer.render(state3d.scene, state3d.camera);
    }
    updateCompMenuCount();
  }

  function updateCompMenuCount() {
    const btn = document.getElementById("dl-3d-comp-btn");
    if (!btn) return;
    const keys = Object.keys(state3d.compVis);
    const nOn = keys.filter(k => state3d.compVis[k] !== false).length;
    btn.textContent = nOn === keys.length ? "👁 Components ▾" : `👁 Components (${nOn}/${keys.length}) ▾`;
  }

  function syncToolbarUI() {
    const b2 = document.getElementById("dl-vm-2d");
    const b3 = document.getElementById("dl-vm-3d");
    const ctrls = document.getElementById("dl-3d-ctrls");
    const rfBar = document.getElementById("dl-3d-rebar-filters");
    if (b2) b2.classList.toggle("is-active", state3d.mode === "2d");
    if (b3) b3.classList.toggle("is-active", state3d.mode === "3d");
    if (ctrls) ctrls.style.display = state3d.mode === "3d" ? "flex" : "none";
    if (rfBar) rfBar.style.display = (state3d.mode === "3d" && state3d.showRebar) ? "flex" : "none";

    const setAct = (id, on) => { const el = document.getElementById(id); if (el) el.classList.toggle("is-on", Boolean(on)); };
    setAct("dl-3d-xray", state3d.xray);
    setAct("dl-3d-exp", state3d.expanded);

    Object.keys(state3d.compVis).forEach(k => {
      const cb = document.getElementById(`dl-3d-cv-${k}`);
      if (cb) cb.checked = state3d.compVis[k] !== false;
    });
    const cbReb = document.getElementById("dl-3d-cv-rebar");
    if (cbReb) cbReb.checked = Boolean(state3d.showRebar);
    const cbEarth = document.getElementById("dl-3d-cv-earth");
    if (cbEarth) cbEarth.checked = Boolean(state3d.showEarth);
    const cbWater = document.getElementById("dl-3d-cv-water");
    if (cbWater) cbWater.checked = Boolean(state3d.showWater);
    const cbScour = document.getElementById("dl-3d-cv-scour");
    if (cbScour) cbScour.checked = Boolean(state3d.showScour);
    const cbLbl = document.getElementById("dl-3d-cv-labels");
    if (cbLbl) cbLbl.checked = Boolean(state3d.showLabels);
    updateCompMenuCount();

    ["super", "deck", "pier", "found", "abut"].forEach(bk => {
      const cb = document.getElementById(`dl-3d-rf-${bk}`);
      if (cb) cb.checked = state3d.rebarFilters[bk] !== false;
    });

    const selClip = document.getElementById("dl-3d-clip-axis");
    const rngClip = document.getElementById("dl-3d-clip-val");
    if (selClip) selClip.value = state3d.clipAxis;
    if (rngClip) {
      rngClip.style.display = state3d.clipAxis === "none" ? "none" : "inline-block";
      rngClip.disabled = state3d.clipAxis === "none";
      rngClip.value = String(state3d.clipPct);
    }
  }

  function installHeroToggleAndPanel() {
    const skBox = document.querySelector(".sketchbox");
    if (!skBox || document.getElementById("dl-view-mode-bar")) return;
    if (!document.getElementById("dl-3d-inline-style")) {
      const stEl = document.createElement("style");
      stEl.id = "dl-3d-inline-style";
      stEl.textContent = `
        .dl-view-mode-bar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 10px;margin-bottom:8px;padding:6px 8px;background:var(--paper,#f8fafc);border:1px solid var(--line2,#cbd5e1);border-radius:9px}
        .dl-vm-seg{display:inline-flex;background:var(--panel,#fff);border:1px solid var(--line,#94a3b8);border-radius:7px;padding:2px;gap:2px}
        .dl-vm-btn{border:0;background:transparent;color:var(--ink2,#475569);font-size:12px;font-weight:700;padding:5px 11px;border-radius:5px;cursor:pointer}
        .dl-vm-btn.is-active{background:var(--green,#0f766e);color:#fff}
        .dl-3d-ctrls{display:flex;flex-wrap:wrap;align-items:center;gap:6px;position:relative}
        .dl-3d-cbtn{height:28px;display:inline-flex;align-items:center;gap:4px;white-space:nowrap;border:1px solid var(--line,#94a3b8);background:var(--panel,#fff);color:var(--ink,#0f172a);font-size:11.5px;font-weight:700;padding:0 10px;border-radius:6px;cursor:pointer;line-height:1}
        .dl-3d-cbtn:hover{border-color:#2563eb;color:#1d4ed8}
        .dl-3d-cbtn.is-on{background:var(--greenSoft,#ccfbf1);border-color:var(--green,#0f766e);color:var(--green,#0f766e)}
        .dl-3d-comp-wrap{position:relative;display:inline-block}
        .dl-3d-comp-menu{display:none;position:absolute;top:calc(100% + 5px);right:0;min-width:230px;background:#fff;border:1px solid #cbd5e1;border-radius:9px;box-shadow:0 10px 26px rgba(15,23,42,.16);padding:8px 10px;z-index:220;flex-direction:column;gap:4px}
        .dl-3d-comp-menu.is-open{display:flex}
        .dl-3d-comp-hdr{display:flex;justify-content:space-between;align-items:center;padding-bottom:6px;margin-bottom:4px;border-bottom:1px solid #e2e8f0;font-size:11px;font-weight:800;color:#475569}
        .dl-3d-comp-hdr button{border:0;background:none;color:#1d4ed8;font-size:11px;font-weight:700;cursor:pointer;padding:0 3px}
        .dl-3d-comp-item{display:flex;align-items:center;gap:7px;padding:3px 4px;border-radius:5px;font-size:11.5px;font-weight:600;color:#0f172a;cursor:pointer;user-select:none}
        .dl-3d-comp-item:hover{background:#f1f5f9}
        .dl-3d-comp-item input{accent-color:#0f766e;margin:0;cursor:pointer;width:14px;height:14px}
        .dl-3d-comp-div{height:1px;background:#e2e8f0;margin:4px 0}
        .dl-3d-rf-bar{display:none;flex-wrap:wrap;align-items:center;gap:6px 10px;padding:5px 10px;background:#eef6ff;border-bottom:1px solid #bfdbfe;font-size:11.5px;font-weight:700;color:#1e3a8a}
        .dl-3d-rf-pill{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:14px;background:#fff;border:1px solid #93c5fd;cursor:pointer;color:#0f172a;user-select:none}
        .dl-3d-rf-pill input{margin:0;cursor:pointer}
        .dl-3d-sel{-webkit-appearance:none !important;appearance:none !important;width:auto !important;max-width:none !important;height:28px !important;min-height:28px !important;line-height:26px !important;white-space:nowrap !important;display:inline-block !important;border:1px solid var(--line,#94a3b8);background-color:var(--panel,#fff) !important;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath fill='%23334155' d='M0 0l5 6 5-6z'/%3E%3C/svg%3E") !important;background-size:8px 5px !important;background-position:right 8px center !important;background-repeat:no-repeat !important;color:var(--ink,#0f172a);font-size:11.5px;font-weight:700;padding:0 24px 0 9px !important;margin:0 !important;border-radius:6px;cursor:pointer}
        .dl-3d-rng{width:82px !important;max-width:90px;display:none;margin:0 2px;cursor:pointer}
        .dl-3d-panel{border:1px solid var(--line,#94a3b8);border-radius:10px;overflow:hidden;background:#f4f7fb;margin-bottom:8px}
        .dl-3d-canvas-wrap{position:relative;width:100%;height:480px;max-height:700px;user-select:none;overflow:hidden}
        .dl-3d-canvas-wrap.is-tall{height:680px}
        .dl-3d-labels{position:absolute;inset:0;pointer-events:none;overflow:hidden}
        .dl-3d-tag{position:absolute;transform:translate(-50%,-50%);padding:2px 6px;border-radius:4px;font-size:10.5px;font-weight:800;white-space:nowrap;background:rgba(255,255,255,.92);color:#0f172a;border:1px solid #94a3b8;box-shadow:0 1px 3px rgba(15,23,42,.12)}
        .dl-3d-tag-span{border-color:#1d4ed8;color:#1e3a8a}
        .dl-3d-tag-pier{border-color:#0f766e;color:#115e59}
        .dl-3d-tag-water{background:rgba(224,242,254,.92);border-color:#0284c7;color:#0369a1}
        .dl-3d-tag-scour{background:rgba(254,226,226,.92);border-color:#dc2626;color:#b91c1c}
        .dl-3d-hud{padding:6px 12px;font-size:11.8px;line-height:1.45;background:var(--panel,#fff);color:var(--ink,#0f172a);border-top:1px solid var(--line2,#cbd5e1)}
      `;
      document.head.appendChild(stEl);
    }
    const parentSheet = skBox.parentNode;

    const bar = document.createElement("div");
    bar.id = "dl-view-mode-bar";
    bar.className = "dl-view-mode-bar";
    bar.innerHTML = `
      <div class="dl-vm-seg" role="group" aria-label="Switch between 2D GAD and 3D Parametric Model">
        <button type="button" class="dl-vm-btn is-active" id="dl-vm-2d">2D View</button>
        <button type="button" class="dl-vm-btn" id="dl-vm-3d">3D Model</button>
      </div>
      <div class="dl-3d-ctrls" id="dl-3d-ctrls" style="display:none">
        <select id="dl-3d-view-sel" class="dl-3d-sel" title="Camera View Preset">
          <option value="iso">View: 3D Iso</option>
          <option value="front">View: Elevation</option>
          <option value="plan">View: Plan</option>
          <option value="xsect">View: Cross-Section</option>
          <option value="pier">View: Pier</option>
          <option value="abut">View: Abutment</option>
          <option value="soffit">View: Underside</option>
        </select>
        <div class="dl-3d-comp-wrap">
          <button type="button" class="dl-3d-cbtn" id="dl-3d-comp-btn" title="Show or hide individual 3D bridge components">👁 Components ▾</button>
          <div class="dl-3d-comp-menu" id="dl-3d-comp-menu">
            <div class="dl-3d-comp-hdr">
              <span>3D Components</span>
              <span><button type="button" id="dl-3d-cv-all">All</button>·<button type="button" id="dl-3d-cv-none">None</button></span>
            </div>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-deck" data-cv="deck" checked> Deck Slab &amp; Wearing Coat</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-barrier" data-cv="barrier" checked> Crash Barriers &amp; Footpaths</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-girder" data-cv="girder" checked> Girders &amp; Diaphragms</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-bearing" data-cv="bearing" checked> Bearings, Pedestals &amp; Stoppers</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-pier" data-cv="pier" checked> Pier Cap &amp; Shaft</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-abut" data-cv="abut" checked> Abutment Cap, Stem &amp; Dirt Wall</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-wing" data-cv="wing" checked> Wing / Return Walls</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-approach" data-cv="approach" checked> Approach Slab</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-found" data-cv="found" checked> Foundations &amp; PCC</label>
            <div class="dl-3d-comp-div"></div>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-earth" checked> Earth &amp; Embankment</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-water" checked> River Water (HFL)</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-scour" checked> Scour Envelope</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-rebar"> 3D Rebar Lines</label>
            <label class="dl-3d-comp-item"><input type="checkbox" id="dl-3d-cv-labels" checked> 3D Callout Labels</label>
          </div>
        </div>
        <button type="button" class="dl-3d-cbtn" id="dl-3d-xray" title="Translucent concrete">X-Ray</button>
        <select id="dl-3d-clip-axis" class="dl-3d-sel" title="Section Cut Plane">
          <option value="none">Cut: Off</option>
          <option value="long">Cut: Long.</option>
          <option value="trans">Cut: Trans.</option>
        </select>
        <input type="range" id="dl-3d-clip-val" min="-95" max="95" value="0" class="dl-3d-rng" disabled title="Slide section plane">
        <button type="button" class="dl-3d-cbtn" id="dl-3d-shapes-btn" title="Open 3D Component Shape Settings">📐 Shapes</button>
        <button type="button" class="dl-3d-cbtn" id="dl-3d-exp" title="Toggle taller 3D view">Tall</button>
      </div>
    `;

    const panel = document.createElement("div");
    panel.id = "dl-3d-panel";
    panel.className = "dl-3d-panel";
    panel.style.display = "none";
    panel.innerHTML = `
      <div class="dl-3d-rf-bar" id="dl-3d-rebar-filters">
        <span>Rebar:</span>
        <label class="dl-3d-rf-pill"><input type="checkbox" id="dl-3d-rf-super" checked> Girders</label>
        <label class="dl-3d-rf-pill"><input type="checkbox" id="dl-3d-rf-deck" checked> Deck</label>
        <label class="dl-3d-rf-pill"><input type="checkbox" id="dl-3d-rf-pier" checked> Pier</label>
        <label class="dl-3d-rf-pill"><input type="checkbox" id="dl-3d-rf-found" checked> Foundation</label>
        <label class="dl-3d-rf-pill"><input type="checkbox" id="dl-3d-rf-abut" checked> Abutment</label>
      </div>
      <div class="dl-3d-canvas-wrap" id="dl-3d-canvas-wrap">
        <div class="dl-3d-labels" id="dl-3d-labels"></div>
      </div>
      <div class="dl-3d-hud" id="dl-3d-hud"></div>
    `;

    parentSheet.insertBefore(bar, skBox);
    parentSheet.insertBefore(panel, skBox.nextSibling);

    document.getElementById("dl-vm-2d").onclick = () => setViewMode("2d");
    document.getElementById("dl-vm-3d").onclick = () => setViewMode("3d");

    const viewSel = document.getElementById("dl-3d-view-sel");
    if (viewSel) viewSel.onchange = () => applyCameraPreset(viewSel.value);

    // Components Dropdown Checkbox Menu
    const compBtn = document.getElementById("dl-3d-comp-btn");
    const compMenu = document.getElementById("dl-3d-comp-menu");
    if (compBtn && compMenu) {
      compBtn.onclick = e => {
        e.stopPropagation();
        compMenu.classList.toggle("is-open");
      };
      compMenu.onclick = e => e.stopPropagation();
      document.addEventListener("click", () => compMenu.classList.remove("is-open"));
    }
    const cvAll = document.getElementById("dl-3d-cv-all");
    if (cvAll) {
      cvAll.onclick = () => {
        Object.keys(state3d.compVis).forEach(k => { state3d.compVis[k] = true; });
        syncToolbarUI();
        applyComponentVisibility();
      };
    }
    const cvNone = document.getElementById("dl-3d-cv-none");
    if (cvNone) {
      cvNone.onclick = () => {
        Object.keys(state3d.compVis).forEach(k => { state3d.compVis[k] = false; });
        syncToolbarUI();
        applyComponentVisibility();
      };
    }
    bar.querySelectorAll("[data-cv]").forEach(cb => {
      cb.onchange = () => {
        const k = cb.getAttribute("data-cv");
        state3d.compVis[k] = Boolean(cb.checked);
        applyComponentVisibility();
      };
    });
    const cbReb = document.getElementById("dl-3d-cv-rebar");
    if (cbReb) {
      cbReb.onchange = () => {
        state3d.showRebar = Boolean(cbReb.checked);
        syncToolbarUI();
        if (state3d.canonicalGeo) {
          buildThreeSceneFromGeo(state3d.canonicalGeo);
          updateHudSummary(state3d.canonicalGeo);
        }
      };
    }
    const cbEarth = document.getElementById("dl-3d-cv-earth");
    if (cbEarth) {
      cbEarth.onchange = () => {
        state3d.showEarth = Boolean(cbEarth.checked);
        state3d.showSite = state3d.showEarth || state3d.showWater || state3d.showScour;
        syncToolbarUI();
        applyComponentVisibility();
      };
    }
    const cbWater = document.getElementById("dl-3d-cv-water");
    if (cbWater) {
      cbWater.onchange = () => {
        state3d.showWater = Boolean(cbWater.checked);
        state3d.showSite = state3d.showEarth || state3d.showWater || state3d.showScour;
        syncToolbarUI();
        applyComponentVisibility();
      };
    }
    const cbScour = document.getElementById("dl-3d-cv-scour");
    if (cbScour) {
      cbScour.onchange = () => {
        state3d.showScour = Boolean(cbScour.checked);
        state3d.showSite = state3d.showEarth || state3d.showWater || state3d.showScour;
        syncToolbarUI();
        applyComponentVisibility();
      };
    }
    const cbLbl = document.getElementById("dl-3d-cv-labels");
    if (cbLbl) {
      cbLbl.onchange = () => {
        state3d.showLabels = Boolean(cbLbl.checked);
        syncToolbarUI();
        updateHtmlOverlay();
      };
    }

    document.getElementById("dl-3d-xray").onclick = () => {
      state3d.xray = !state3d.xray;
      syncToolbarUI();
      if (state3d.canonicalGeo) buildThreeSceneFromGeo(state3d.canonicalGeo);
    };
    ["super", "deck", "pier", "found", "abut"].forEach(bk => {
      const cb = document.getElementById(`dl-3d-rf-${bk}`);
      if (cb) {
        cb.onchange = () => {
          state3d.rebarFilters[bk] = Boolean(cb.checked);
          applyRebarVisibilityFilters();
        };
      }
    });
    document.getElementById("dl-3d-exp").onclick = () => {
      state3d.expanded = !state3d.expanded;
      const cw = document.getElementById("dl-3d-canvas-wrap");
      if (cw) cw.classList.toggle("is-tall", state3d.expanded);
      syncToolbarUI();
      setTimeout(resizeViewport, 30);
    };
    const shpBtn = document.getElementById("dl-3d-shapes-btn");
    if (shpBtn) {
      shpBtn.onclick = () => {
        if (window.DLComponentShapes && typeof window.DLComponentShapes.openModal === "function") {
          window.DLComponentShapes.openModal();
        }
      };
    }
    document.getElementById("dl-3d-clip-axis").onchange = e => {
      state3d.clipAxis = e.target.value;
      syncToolbarUI();
      if (state3d.canonicalGeo) buildThreeSceneFromGeo(state3d.canonicalGeo);
    };
    document.getElementById("dl-3d-clip-val").oninput = e => {
      state3d.clipPct = Number(e.target.value || 0);
      updateClipPlane();
    };

    ["sketch", "sketchLong", "sketchBox"].forEach(fnName => {
      if (typeof window[fnName] === "function" && !window[fnName].__dl3dHooked) {
        const orig = window[fnName];
        const wrapped = function (rArg) {
          const out = orig.apply(this, arguments);
          try {
            if (rArg && rArg.P) {
              const prevT = state3d.canonicalGeo ? state3d.canonicalGeo.bridge_type : "";
              const prevL = state3d.canonicalGeo ? state3d.canonicalGeo.total_length_m : 0;
              state3d.canonicalGeo = extractCanonicalGeometry(rArg);
              if (state3d.mode === "3d") {
                initWebGLIfNeeded();
                buildThreeSceneFromGeo(state3d.canonicalGeo);
                updateHudSummary(state3d.canonicalGeo);
                if (state3d.canonicalGeo.bridge_type !== prevT || Math.abs(state3d.canonicalGeo.total_length_m - prevL) > Math.max(6.0, prevL * 0.20)) {
                  applyCameraPreset("iso");
                }
              }
            }
          } catch (err) {
            console.error("[DL_3D live sync]", err);
          }
          return out;
        };
        wrapped.__dl3dHooked = true;
        window[fnName] = wrapped;
      }
    });

    window.addEventListener("dl:context-changed", ev => {
      if (ev && ev.detail && (ev.detail.source === "stage1-calc" || ev.detail.source === "component-shapes")) return;
      _nativePscCagesCache.version++;
      if (state3d.mode === "3d") refreshFromLiveStage1(false);
    });
    window.addEventListener("dl-component-shapes-changed", () => {
      _nativePscCagesCache.version++;
      if (state3d.mode === "3d") refreshFromLiveStage1(false);
    });
  }

  window.DL_3D = {
    getState: () => state3d,
    setViewMode,
    applyCameraPreset,
    extractCanonicalGeometry: rOpt => (rOpt ? extractCanonicalGeometry(rOpt) : (typeof res !== "undefined" && res ? extractCanonicalGeometry(res) : state3d.canonicalGeo)),
    buildIS2502RebarModel,
    exportCivilNxJson: exportCivilNx3DJson,
    exportPure3DBridgeDxf,
    setRebarFilters: f => {
      if (f && typeof f === "object") Object.assign(state3d.rebarFilters, f);
      syncToolbarUI();
      applyRebarVisibilityFilters();
    },
    refresh: () => { _nativePscCagesCache.version++; refreshFromLiveStage1(false); },
    capturePngDataUrl: () => (state3d.renderer ? state3d.renderer.domElement.toDataURL("image/png") : null),
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", installHeroToggleAndPanel);
  } else {
    installHeroToggleAndPanel();
  }
})();
