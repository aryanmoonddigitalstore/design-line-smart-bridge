/* ============================================================================
 * Design Line Smart Bridge — Full-Screen Visual Mouse Rebar Designer,
 * Multi-Dot / Dot-Row Engine, Auto-Cover & Complete Array Configurator
 * (`window.DL_REBAR_MOUSE_DESIGNER` — Directives K-80, K-81, K-82, K-83)
 * ============================================================================
 * Features:
 *   - Edge-to-edge Full-Screen CAD Workspace (`100vw x 100vh`) with Wheel Zoom,
 *     Right/Middle/Alt-Drag Pan, Escape exit & in-overlay Toast feedback.
 *   - ZERO DOM-destruction on `mousemove` (lightweight `#md-live-overlay` layer)
 *     so mouse clicks & rapid dot placement NEVER drop!
 *   - Complete Longitudinal Dot (`Point Bar`) System:
 *       1. Click Dots (1-by-1) — click as many exact dots as needed (`points`)
 *       2. Draw Dot Row (2-Click Start -> End) with live rubber-band dot preview
 *       3. Horizontal Row (Auto-Fit clipped to exact concrete cover polygon!)
 *       4. Vertical Column (Auto-Fit clipped to exact concrete cover polygon!)
 *       5. Circular Ring (for circular piers / piles / wells)
 *     PLUS live preview of EVERY arrayed & mirrored dot directly on canvas!
 *   - 1-Click Auto-Cover Quick Shapes & Quick Dots, Mirror L/R, Vertex Dragging,
 *     Built-in Bar Quick-Edit, and 1-Click Bar Removal (synced to 3D, 2D GFC,
 *     BBS, AutoCAD R2018 DXF & Main 3D Bridge!).
 * ============================================================================ */
(function () {
  "use strict";

  const PI = Math.PI;
  const DIAS = [8, 10, 12, 16, 20, 25, 28, 32, 36, 40];
  const PALETTE = ["#ef4444", "#f59e0b", "#3b82f6", "#10b981", "#a855f7", "#06b6d4", "#ec4899", "#0ea5e9"];
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const round1 = v => Math.round(Number(v || 0) * 10) / 10;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));

  // =========================================================================
  // 1. EXACT POLYGON GEOMETRY, SCANLINE CONCRETE CLIPPING & AUTO-COVER ENGINE
  // =========================================================================
  function polySignedArea(pts) {
    let a = 0;
    for (let i = 0; i < pts.length; i++) {
      const p1 = pts[i], p2 = pts[(i + 1) % pts.length];
      a += p1[0] * p2[1] - p2[0] * p1[1];
    }
    return 0.5 * a;
  }

  function pointInPolygon(u, v, poly) {
    let inside = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const xi = poly[i][0], yi = poly[i][1], xj = poly[j][0], yj = poly[j][1];
      const intersect = ((yi > v) !== (yj > v)) && (u < ((xj - xi) * (v - yi)) / ((yj - yi) || 1e-9) + xi);
      if (intersect) inside = !inside;
    }
    return inside;
  }

  function closestPointOnSegment(u, v, a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const l2 = dx * dx + dy * dy;
    if (l2 < 1e-9) return { u: a[0], v: a[1], dist: Math.hypot(u - a[0], v - a[1]), t: 0 };
    const t = clamp(((u - a[0]) * dx + (v - a[1]) * dy) / l2, 0, 1);
    const pu = a[0] + t * dx, pv = a[1] + t * dy;
    return { u: pu, v: pv, dist: Math.hypot(u - pu, v - pv), t };
  }

  function closestEdgeInfo(u, v, poly) {
    let best = { dist: Infinity, u, v, nx: 0, ny: 0, segIdx: 0 };
    const ccw = polySignedArea(poly) >= 0;
    for (let i = 0; i < poly.length; i++) {
      const a = poly[i], b = poly[(i + 1) % poly.length];
      const c = closestPointOnSegment(u, v, a, b);
      if (c.dist < best.dist) {
        const dx = b[0] - a[0], dy = b[1] - a[1];
        const len = Math.max(1e-6, Math.hypot(dx, dy));
        const nx = ccw ? (-dy / len) : (dy / len);
        const ny = ccw ? (dx / len) : (-dx / len);
        best = { dist: c.dist, u: c.u, v: c.v, nx, ny, segIdx: i, a, b };
      }
    }
    return best;
  }

  function intersectLines(p1, d1, p2, d2) {
    const det = d1[0] * d2[1] - d1[1] * d2[0];
    if (Math.abs(det) < 1e-6) return null;
    const dx = p2[0] - p1[0], dy = p2[1] - p1[1];
    const t = (dx * d2[1] - dy * d2[0]) / det;
    return [p1[0] + t * d1[0], p1[1] + t * d1[1]];
  }

  function offsetPolygon(poly, distMm, outward = false) {
    if (!poly || poly.length < 3) return [];
    const ccw = polySignedArea(poly) >= 0;
    const sign = (ccw ? 1 : -1) * (outward ? -1 : 1);
    const n = poly.length;
    const edges = [];
    for (let i = 0; i < n; i++) {
      const a = poly[i], b = poly[(i + 1) % n];
      const dx = b[0] - a[0], dy = b[1] - a[1];
      const len = Math.hypot(dx, dy);
      if (len < 1.0) continue;
      const nx = sign * (-dy / len), ny = sign * (dx / len);
      edges.push({ p: [a[0] + nx * distMm, a[1] + ny * distMm], d: [dx / len, dy / len], nx, ny, a, b });
    }
    if (edges.length < 3) return [];
    const out = [];
    const m = edges.length;
    for (let i = 0; i < m; i++) {
      const ePrev = edges[(i - 1 + m) % m];
      const eCur = edges[i];
      const inter = intersectLines(ePrev.p, ePrev.d, eCur.p, eCur.d);
      if (inter) {
        const origV = eCur.a;
        const miterDist = Math.hypot(inter[0] - origV[0], inter[1] - origV[1]);
        if (miterDist <= distMm * 3.2) {
          out.push([round1(inter[0]), round1(inter[1])]);
        } else {
          out.push([round1(origV[0] + ePrev.nx * distMm), round1(origV[1] + ePrev.ny * distMm)]);
          out.push([round1(origV[0] + eCur.nx * distMm), round1(origV[1] + eCur.ny * distMm)]);
        }
      } else {
        out.push([round1(eCur.p[0]), round1(eCur.p[1])]);
      }
    }
    return out;
  }

  function scanlineIntervalsForPoly(poly, coord, isHoriz) {
    const hits = [];
    const n = poly.length;
    for (let i = 0; i < n; i++) {
      const a = poly[i], b = poly[(i + 1) % n];
      const aKey = isHoriz ? a[1] : a[0], bKey = isHoriz ? b[1] : b[0];
      const aVal = isHoriz ? a[0] : a[1], bVal = isHoriz ? b[0] : b[1];
      if ((aKey <= coord && bKey > coord) || (bKey <= coord && aKey > coord)) {
        const t = (coord - aKey) / (bKey - aKey);
        hits.push(aVal + t * (bVal - aVal));
      }
    }
    hits.sort((x, y) => x - y);
    const segs = [];
    for (let i = 0; i + 1 < hits.length; i += 2) {
      if (hits[i + 1] - hits[i] > 2) segs.push([hits[i], hits[i + 1]]);
    }
    return segs;
  }

  function subtractIntervals(baseSegs, holeSegs) {
    let cur = baseSegs.slice();
    for (const [h0, h1] of holeSegs) {
      const next = [];
      for (const [s0, s1] of cur) {
        if (h1 <= s0 || h0 >= s1) { next.push([s0, s1]); continue; }
        if (h0 > s0 + 2) next.push([s0, h0]);
        if (h1 < s1 - 2) next.push([h1, s1]);
      }
      cur = next;
    }
    return cur;
  }

  // Computes exact concrete-clipped interval `[lo, hi]` along U (horizontal) or V (vertical) passing through `(seedU, seedV)`!
  // Guarantees Horizontal Row & Vertical Column of dots NEVER jump across empty air or internal box voids!
  function getConcreteCoverInterval(planeSpec, effCov, seedU, seedV, isHoriz) {
    const cov = Math.max(20, Number(effCov || 45));
    const coverPolys = (planeSpec.outlines || []).map(pl => offsetPolygon(pl, cov, false)).filter(p => p.length >= 3);
    const voidCoverPolys = (planeSpec.voids || []).map(pl => offsetPolygon(pl, cov, true)).filter(p => p.length >= 3);
    const keyCoord = isHoriz ? seedV : seedU;
    const seedVal = isHoriz ? seedU : seedV;
    // Probe exact line and +/- 2.5mm offsets so clicking squarely on a horizontal/vertical cover edge NEVER misses!
    const probes = [keyCoord, keyCoord + 2.5, keyCoord - 2.5, keyCoord + 6, keyCoord - 6];
    let bestSeg = null;
    let bestDist = Infinity;
    for (const pc of probes) {
      let segs = [];
      coverPolys.forEach(cp => { segs = segs.concat(scanlineIntervalsForPoly(cp, pc, isHoriz)); });
      let holes = [];
      voidCoverPolys.forEach(vp => { holes = holes.concat(scanlineIntervalsForPoly(vp, pc, isHoriz)); });
      segs = subtractIntervals(segs, holes);
      for (const [s0, s1] of segs) {
        const d = (seedVal >= s0 - 4 && seedVal <= s1 + 4)
          ? 0
          : Math.min(Math.abs(seedVal - s0), Math.abs(seedVal - s1));
        if (d < bestDist || (d === bestDist && bestSeg && (s1 - s0) > (bestSeg[1] - bestSeg[0]))) {
          bestDist = d;
          bestSeg = [round1(s0), round1(s1)];
        }
      }
      if (bestDist === 0 && bestSeg) break;
    }
    return bestSeg;
  }

  function pointInsideCoverConcrete(u, v, outlines, voids, coverMm) {
    let inOuter = false;
    let bestOuterDist = Infinity;
    for (const poly of (outlines || [])) {
      if (pointInPolygon(u, v, poly)) {
        inOuter = true;
        const ei = closestEdgeInfo(u, v, poly);
        if (ei.dist < bestOuterDist) bestOuterDist = ei.dist;
      }
    }
    if (!inOuter || bestOuterDist < coverMm - 0.8) return false;
    for (const vp of (voids || [])) {
      if (pointInPolygon(u, v, vp)) return false;
      const ev = closestEdgeInfo(u, v, vp);
      if (ev.dist < coverMm - 0.8) return false;
    }
    return true;
  }

  const GRID_PRESETS = [1, 2, 5, 10, 12.5, 25, 50, 100];

  function snapToGridValue(val, gridMm) {
    const g = Number(gridMm || 0);
    if (!isFinite(g) || g <= 0) return round1(val);
    return round1(Math.round(Number(val || 0) / g) * g);
  }

  function computeVisualGridSteps(gridMm, sc, spanU) {
    const g = Number(gridMm || 0);
    if (g > 0 && isFinite(sc) && sc > 0) {
      let minor = g;
      const mults = [2, 2.5, 2, 2, 2.5, 2, 2, 2.5, 2];
      let mi = 0;
      while (minor * sc < 10 && mi < mults.length) {
        minor = round1(minor * mults[mi++]);
      }
      const majorMult = (Math.abs(minor - 25) < 0.1 || Math.abs(minor - 2.5) < 0.1 || Math.abs(minor - 12.5) < 0.1) ? 4 : 5;
      return { minor, major: round1(minor * majorMult) };
    }
    const base = spanU > 6000 ? 500 : (spanU > 2000 ? 250 : 100);
    return { minor: base, major: base * 4 };
  }

  function extractCanvasSnapGeometry(dState, studioState, compiledSprayGroups, planeSpec) {
    const dots = [];
    const lines = [];
    const G = typeof window !== "undefined" ? window.DL_REBAR_2D_GFC : null;
    const S = typeof window !== "undefined" ? window.DL_REBAR_SPRAY : null;
    const cid = studioState.activeComp;
    const visP = cid === "pile_cap" ? { ...studioState.params, pileLen: 3200 } : studioState.params;
    const addDotUnique = dt => {
      const u = round1(dt.u), v = round1(dt.v);
      if (!isFinite(u) || !isFinite(v)) return;
      if (dots.some(x => Math.hypot(x.u - u, x.v - v) < 4.5)) return;
      dots.push({
        id: `D_${Math.round(u * 10)}_${Math.round(v * 10)}`,
        u,
        v,
        dia: Number(dt.dia || 16),
        color: dt.color || "#dc2626",
        mark: dt.mark || "B",
        role: dt.role || "main",
        offPlane: Boolean(dt.offPlane),
      });
    };

    if (G && S && compiledSprayGroups && compiledSprayGroups.length) {
      const covEff = Number(studioState.cover || 50);
      const ev = S.evaluateSprayGroups3D(cid, visP, covEff, compiledSprayGroups, 420);
      const groupsEval = ev.groups_eval || [];
      const isSectionLike = dState.plane === "secA" || dState.plane === "detailCB";
      const proj = typeof G.projectAllGroupsFor2DCanvas === "function"
        ? G.projectAllGroupsFor2DCanvas(groupsEval, planeSpec, { isSectionLike, showAll3DBars: dState.showAll3DBars !== false })
        : (isSectionLike ? G.sliceGroupsAtPlane(groupsEval, planeSpec, { includeOffPlane: dState.showAll3DBars !== false }) : { dots: [], lines: [] });
      (proj.dots || []).forEach(addDotUnique);
      (proj.offPlaneDots || []).forEach(addDotUnique);
      [...(proj.lines || []), ...(proj.offPlaneLines || [])].forEach(ln => {
        if (Array.isArray(ln.pts) && ln.pts.length >= 2) {
          lines.push({ pts: ln.pts.map(p => [round1(p[0]), round1(p[1])]), dia: Number(ln.dia || 10), color: ln.color || "#2563eb", mark: ln.mark || "S", role: ln.role || "tie", offPlane: Boolean(ln.offPlane) });
        }
      });
    }
    return { dots, lines };
  }

  function computeTangentSnap(rawU, rawV, opts = {}) {
    const mode = opts.mode === "dot" ? "dot" : "line";
    const draftDia = Math.max(6, Number(opts.draftDia || 16));
    const rDraft = 0.5 * draftDia;
    const snapTolMm = Math.max(10, Number(opts.snapTolMm || 45));
    const gridMm = Number(opts.gridMm || 0);
    const outlines = opts.outlines || [];
    const voids = opts.voids || [];
    const snapCover = opts.autoCover !== false;
    const isInsideSafe = (cu, cv) => !snapCover || !outlines.length || pointInsideCoverConcrete(cu, cv, outlines, voids, 10);

    if (mode === "dot") {
      const lines = opts.lines || [];
      let best = null;
      let bestScore = Infinity;

      // Priority 1: Exact 2-Leg Corner Tangent (dot simultaneously tangent to TWO meeting bar segments!)
      for (const ln of lines) {
        const pts = ln.pts || [];
        if (pts.length < 3) continue;
        const rLine = 0.5 * Math.max(6, Number(ln.dia || 10));
        const dTan = rDraft + rLine;
        const closed = Math.hypot(pts[0][0] - pts[pts.length - 1][0], pts[0][1] - pts[pts.length - 1][1]) < 8;
        const nPairs = closed ? pts.length - 1 : pts.length - 2;
        for (let k = 0; k < nPairs; k++) {
          const A = (closed && k === 0) ? pts[pts.length - 2] : pts[k];
          const B = (closed && k === 0) ? pts[0] : pts[k + 1];
          const C = (closed && k === 0) ? pts[1] : pts[k + 2];
          if (!A || !B || !C) continue;
          const d1x = A[0] - B[0], d1y = A[1] - B[1], l1 = Math.hypot(d1x, d1y);
          const d2x = C[0] - B[0], d2y = C[1] - B[1], l2 = Math.hypot(d2x, d2y);
          if (l1 < 12 || l2 < 12) continue;
          const e1x = d1x / l1, e1y = d1y / l1;
          const e2x = d2x / l2, e2y = d2y / l2;
          const cross = Math.abs(e1x * e2y - e1y * e2x);
          if (cross < 0.25) continue;
          const bx = e1x + e2x, by = e1y + e2y, bl = Math.hypot(bx, by);
          if (bl < 1e-4) continue;
          const ux = bx / bl, uy = by / bl;
          const sinHalf = Math.abs(e1x * uy - e1y * ux);
          if (sinHalf < 0.25) continue;
          const distCorner = dTan / sinHalf;
          const pu = B[0] + ux * distCorner, pv = B[1] + uy * distCorner;
          const err = Math.hypot(rawU - pu, rawV - pv);
          if (err < snapTolMm * 1.45 && err < bestScore && isInsideSafe(pu, pv)) {
            bestScore = err;
            best = {
              u: round1(pu),
              v: round1(pv),
              snapTag: `TAN Corner ⊥ T${draftDia}+T${Math.round(ln.dia || 10)} (${round1(dTan)}mm)`,
              snapMeta: { kind: "dot_to_corner", targetPt: B, tangentPt: [round1(pu), round1(pv)], rDot: rDraft, rLine, dTan, segA: A, segB: B, segC: C, mark: ln.mark, lineDia: ln.dia || 10 },
            };
          }
        }
      }
      if (best) return best;

      // Priority 2: Single-Segment Tangent Rail (exact perpendicular offset r_dot + r_line from bar line)
      for (const ln of lines) {
        const pts = ln.pts || [];
        if (pts.length < 2) continue;
        const rLine = 0.5 * Math.max(6, Number(ln.dia || 10));
        const dTan = rDraft + rLine;
        for (let i = 0; i < pts.length - 1; i++) {
          const A = pts[i], B = pts[i + 1];
          const dx = B[0] - A[0], dy = B[1] - A[1], len = Math.hypot(dx, dy);
          if (len < 12) continue;
          const q = closestPointOnSegment(rawU, rawV, A, B);
          const tx = dx / len, ty = dy / len;
          const cross = dx * (rawV - A[1]) - dy * (rawU - A[0]);
          const side = cross >= 0 ? 1 : -1;
          const nx = side * (-ty), ny = side * tx;
          let qu = q.u, qv = q.v;
          // Optionally align free coordinate along horizontal/vertical line to user grid while keeping EXACT tangent distance!
          if (gridMm > 0 && q.t > 0.02 && q.t < 0.98) {
            if (Math.abs(ty) < 0.02) {
              const gu = snapToGridValue(qu, gridMm);
              if (gu >= Math.min(A[0], B[0]) && gu <= Math.max(A[0], B[0])) qu = gu;
            } else if (Math.abs(tx) < 0.02) {
              const gv = snapToGridValue(qv, gridMm);
              if (gv >= Math.min(A[1], B[1]) && gv <= Math.max(A[1], B[1])) qv = gv;
            }
          }
          const pu = qu + nx * dTan, pv = qv + ny * dTan;
          const errRail = Math.hypot(rawU - pu, rawV - pv);
          const nearLine = q.dist <= dTan + snapTolMm * 1.1 && q.t >= -0.01 && q.t <= 1.01;
          const effErr = Math.min(errRail, nearLine ? Math.abs(q.dist - dTan) + 0.25 * Math.hypot(rawU - qu, rawV - qv) : Infinity);
          if ((errRail < snapTolMm * 1.5 || nearLine) && effErr < bestScore && isInsideSafe(pu, pv)) {
            bestScore = effErr;
            best = {
              u: round1(pu),
              v: round1(pv),
              snapTag: `TAN Dot⊥${ln.mark || "Line"} (T${draftDia}+T${Math.round(ln.dia || 10)} = ${round1(dTan)}mm)`,
              snapMeta: { kind: "dot_to_line", targetPt: [round1(qu), round1(qv)], tangentPt: [round1(pu), round1(pv)], rDot: rDraft, rLine, dTan, segA: A, segB: B, mark: ln.mark, lineDia: ln.dia || 10 },
            };
          }
        }
      }
      return best;
    }

    // Mode === "line": Drawing / dragging a bar line vertex tangent to existing longitudinal DOT(s)!
    const dots = opts.dots || [];
    const prevPt = opts.prevPt || null;
    let best = null;
    let bestScore = Infinity;

    for (const dt of dots) {
      const cu = dt.u, cv = dt.v;
      const rDot = 0.5 * Math.max(6, Number(dt.dia || 16));
      const R = rDot + rDraft;
      const distCursorC = Math.hypot(rawU - cu, rawV - cv);
      if (distCursorC > R + snapTolMm * 4.2 && !prevPt) continue;

      const consider = (pu, pv, score, subKind, touchPt) => {
        if (score < bestScore && isInsideSafe(pu, pv)) {
          bestScore = score;
          best = {
            u: round1(pu),
            v: round1(pv),
            snapTag: `TAN ${subKind}⊥${dt.mark || "Dot"} (T${Math.round(dt.dia || 16)}+T${draftDia} = ${round1(R)}mm)`,
            snapMeta: {
              kind: "line_to_dot",
              subKind,
              dotCenter: [cu, cv],
              dotDia: dt.dia || 16,
              lineDia: draftDia,
              R,
              touchPt: touchPt || [round1(pu), round1(pv)],
              tangentPt: [round1(pu), round1(pv)],
              prevPt: prevPt ? [prevPt[0], prevPt[1]] : null,
              mark: dt.mark || "Dot",
            },
          };
        }
      };

      // Subcase A: True geometric tangent from `prevPt` to circle `(C, R)` + tangent ray extension!
      if (prevPt) {
        const dxPC = cu - prevPt[0], dyPC = cv - prevPt[1];
        const distPC = Math.hypot(dxPC, dyPC);
        if (distPC > R + 0.5) {
          const alpha = Math.atan2(dyPC, dxPC);
          const phi = Math.asin(clamp(R / distPC, 0, 0.9999));
          const lt = Math.sqrt(Math.max(0, distPC * distPC - R * R));
          for (const sgn of [-1, 1]) {
            const ang = alpha + sgn * phi;
            const ux = Math.cos(ang), uy = Math.sin(ang);
            const tu = prevPt[0] + lt * ux, tv = prevPt[1] + lt * uy;
            const errT = Math.hypot(rawU - tu, rawV - tv);
            if (errT < snapTolMm * 1.45) {
              consider(tu, tv, errT * 0.78, "Line", [round1(tu), round1(tv)]);
            } else if (distCursorC < R + snapTolMm * 4.5) {
              // Ray extension past tangent touch point T (keeps segment strictly tangent to dot C!)
              const sRay = (rawU - prevPt[0]) * ux + (rawV - prevPt[1]) * uy;
              const perpRay = Math.abs((rawU - prevPt[0]) * (-uy) + (rawV - prevPt[1]) * ux);
              if (sRay >= lt * 0.72 && perpRay < snapTolMm * 1.05) {
                const effS = gridMm > 0 ? Math.max(lt, snapToGridValue(sRay, gridMm)) : sRay;
                const eu = prevPt[0] + effS * ux, ev = prevPt[1] + effS * uy;
                consider(eu, ev, perpRay * 0.95, "Ray", [round1(tu), round1(tv)]);
              }
            }
          }
        }
        // Ortho-aligned outer wrap corners around dot C (e.g. horizontal leg above row turning 90 deg outside end bar!)
        if (distCursorC < R + snapTolMm * 2.2) {
          for (const sy of [-1, 1]) {
            if (Math.abs(prevPt[1] - (cv + sy * R)) <= 3.0) {
              for (const sx of [-1, 1]) {
                const pu = cu + sx * R, pv = prevPt[1];
                const err = Math.hypot(rawU - pu, rawV - pv);
                if (err < snapTolMm * 1.5) consider(pu, pv, err * 0.72, "Corner", [round1(cu), round1(pv)]);
              }
            }
            if (Math.abs(prevPt[0] - (cu + sy * R)) <= 3.0) {
              for (const sx of [-1, 1]) {
                const pu = prevPt[0], pv = cv + sx * R;
                const err = Math.hypot(rawU - pu, rawV - pv);
                if (err < snapTolMm * 1.5) consider(pu, pv, err * 0.72, "Corner", [round1(pu), round1(cv)]);
              }
            }
          }
        }
      }

      // Subcase B: 4 Cardinal Tangent Points + 4 Outer Tangent Corners + Continuous Tangent Circle around dot C
      if (distCursorC <= R + snapTolMm * 1.85) {
        const cardinals = [
          [cu, cv + R, "Top"], [cu, cv - R, "Bot"],
          [cu + R, cv, "Right"], [cu - R, cv, "Left"],
        ];
        for (const [pu, pv, lbl] of cardinals) {
          const err = Math.hypot(rawU - pu, rawV - pv);
          if (err < snapTolMm * 1.25) consider(pu, pv, err * 0.85, lbl, [round1(pu), round1(pv)]);
        }
        const corners = [
          [cu + R, cv + R], [cu - R, cv + R],
          [cu + R, cv - R], [cu - R, cv - R],
        ];
        for (const [pu, pv] of corners) {
          const err = Math.hypot(rawU - pu, rawV - pv);
          if (err < snapTolMm * 1.15) consider(pu, pv, err * 0.90, "Corner", [round1(pu), round1(pv)]);
        }
        const errRing = Math.abs(distCursorC - R);
        if (errRing < snapTolMm * 0.95 && distCursorC > 1e-3) {
          const pu = cu + ((rawU - cu) / distCursorC) * R;
          const pv = cv + ((rawV - cv) / distCursorC) * R;
          consider(pu, pv, errRing + 4.0, "Arc", [round1(pu), round1(pv)]);
        }
      }
    }
    return best;
  }

  function snapAndClampPointToCover(rawU, rawV, planeSpec, effCoverMm, opts = {}) {
    const outlines = planeSpec.outlines || [];
    const voids = planeSpec.voids || [];
    const cov = Math.max(20, Number(effCoverMm || 45));
    const snapCover = opts.autoCover !== false;
    const gridMm = Number(opts.gridMm || 0);
    const snapTolMm = Number(opts.snapTolMm || 55);

    let u = Number(rawU) || 0, v = Number(rawV) || 0;
    let snapTag = "";
    let snapMeta = null;

    if (opts.ortho && opts.prevPt) {
      if (Math.abs(u - opts.prevPt[0]) >= Math.abs(v - opts.prevPt[1])) v = opts.prevPt[1];
      else u = opts.prevPt[0];
    }

    // Priority 0: Bidirectional Smart Tangent Snap (Dots <-> Lines) when Tangent Snap Mode is ON!
    if (opts.tangentSnap && opts.snapGeo) {
      const tanRes = computeTangentSnap(u, v, {
        mode: opts.tanMode === "dot" ? "dot" : "line",
        draftDia: opts.draftDia || 16,
        gridMm,
        snapTolMm,
        prevPt: opts.prevPt || null,
        ortho: Boolean(opts.ortho),
        dots: opts.snapGeo.dots || [],
        lines: opts.snapGeo.lines || [],
        outlines,
        voids,
        autoCover: snapCover,
        cov,
      });
      if (tanRes) {
        return { u: tanRes.u, v: tanRes.v, snapTag: tanRes.snapTag, snapMeta: tanRes.snapMeta };
      }
    }

    const coverPolys = outlines.map(pl => offsetPolygon(pl, cov, false)).filter(p => p.length >= 3);
    const voidCoverPolys = voids.map(pl => offsetPolygon(pl, cov, true)).filter(p => p.length >= 3);
    const allSnapPolys = [...coverPolys, ...voidCoverPolys];

    if (snapCover && allSnapPolys.length) {
      let bestCorner = null, bestCornerD = snapTolMm * 1.15;
      allSnapPolys.forEach(cp => {
        cp.forEach(([cu, cv]) => {
          const d = Math.hypot(u - cu, v - cv);
          if (d < bestCornerD && pointInsideCoverConcrete(cu, cv, outlines, voids, cov * 0.82)) {
            bestCornerD = d; bestCorner = [cu, cv];
          }
        });
      });
      if (bestCorner) {
        u = bestCorner[0]; v = bestCorner[1];
        snapTag = `Auto-Cover Corner (${Math.round(cov)}mm)`;
      } else {
        let bestEdge = null, bestEdgeD = snapTolMm;
        allSnapPolys.forEach(cp => {
          const ei = closestEdgeInfo(u, v, cp);
          if (ei.dist < bestEdgeD && pointInsideCoverConcrete(ei.u, ei.v, outlines, voids, cov * 0.82)) {
            bestEdgeD = ei.dist; bestEdge = [ei.u, ei.v];
          }
        });
        if (bestEdge) {
          u = bestEdge[0]; v = bestEdge[1];
          snapTag = `Auto-Cover Face (${Math.round(cov)}mm)`;
        }
      }
    }

    if (!snapTag && gridMm > 0) {
      u = snapToGridValue(u, gridMm);
      v = snapToGridValue(v, gridMm);
      snapTag = `Grid ${gridMm}mm`;
    }

    if (snapCover && outlines.length) {
      let insideAny = false;
      for (const pl of outlines) {
        if (pointInPolygon(u, v, pl)) { insideAny = true; break; }
      }
      if (!insideAny) {
        let bestP = null, bestD = Infinity;
        coverPolys.forEach(cp => {
          const ei = closestEdgeInfo(u, v, cp);
          if (ei.dist < bestD) { bestD = ei.dist; bestP = [ei.u, ei.v]; }
        });
        if (bestP) {
          u = bestP[0]; v = bestP[1];
          snapTag = `Auto-Clamped Inside Cover (${Math.round(cov)}mm)`;
        }
      } else {
        for (const pl of outlines) {
          if (!pointInPolygon(u, v, pl)) continue;
          const ei = closestEdgeInfo(u, v, pl);
          if (ei.dist < cov - 0.5) {
            const push = cov - ei.dist;
            const nu = u + ei.nx * push, nv = v + ei.ny * push;
            if (pointInPolygon(nu, nv, pl)) {
              u = nu; v = nv;
              snapTag = `Auto-Cover Placed (${Math.round(cov)}mm)`;
            } else if (coverPolys.length) {
              const e2 = closestEdgeInfo(u, v, coverPolys[0]);
              u = e2.u; v = e2.v;
              snapTag = `Auto-Cover Placed (${Math.round(cov)}mm)`;
            }
          }
        }
        for (let vi = 0; vi < voids.length; vi++) {
          const vp = voids[vi];
          const inVoid = pointInPolygon(u, v, vp);
          const ev = closestEdgeInfo(u, v, vp);
          if (inVoid || ev.dist < cov - 0.5) {
            const vcp = voidCoverPolys[vi];
            if (vcp && vcp.length >= 3) {
              const ev2 = closestEdgeInfo(u, v, vcp);
              u = ev2.u; v = ev2.v;
              snapTag = `Auto-Cover Void Clearance (${Math.round(cov)}mm)`;
            }
          }
        }
      }
    }

    return { u: round1(u), v: round1(v), snapTag, snapMeta };
  }

  // =========================================================================
  // 2. COMPONENT PLANE & AXIS METADATA (ALL 13 BRIDGE COMPONENTS)
  // =========================================================================
  function getComponentBounds3D(cid, params) {
    const p = params || {};
    if (cid === "solid_slab") {
      const W = Number(p.slW || 8500), D = Number(p.slD || 750), L = Number(p.slL || p.span || 10000);
      const cbH = Number(p.cbH || 950);
      return { minX: -W / 2, maxX: W / 2, minY: -L / 2, maxY: L / 2, minZ: 0, maxZ: D + cbH, slabTopZ: D };
    }
    if (cid === "tbeam_3g" || cid === "psci_girder") {
      const W = Number(p.deckW || 8500), D = Number(p.girderD || 1850), L = Number(p.span || 24000);
      return { minX: -W / 2, maxX: W / 2, minY: -L / 2, maxY: L / 2, minZ: 0, maxZ: D };
    }
    if (cid === "psc_box_1cell") {
      const W = Number(p.deckW || 10500), D = Number(p.boxD || 2100), L = Number(p.span || 35000);
      return { minX: -W / 2, maxX: W / 2, minY: -L / 2, maxY: L / 2, minZ: 0, maxZ: D };
    }
    if (cid === "box_2cell") {
      const nC = Math.max(1, Math.round(Number(p.nCells || 2)));
      const tw = nC * Number(p.cellW || 4000) + (nC + 1) * Number(p.wallT || 450);
      const th = Number(p.cellH || 3500) + 2 * Number(p.wallT || 450);
      const bl = Number(p.barrel || 12000);
      return { minX: -tw / 2, maxX: tw / 2, minY: -bl / 2, maxY: bl / 2, minZ: 0, maxZ: th };
    }
    if (cid === "cross_girder") {
      const L = Number(p.cgL || 6200), W = Number(p.cgW || 350), D = Number(p.cgD || 1350);
      return { minX: -L / 2, maxX: L / 2, minY: -W / 2, maxY: W / 2, minZ: 0, maxZ: D };
    }
    if (cid === "pier_cap") {
      const L = Number(p.capL || 8500), W = Number(p.capW || 2100), D = Number(p.capD || 1600);
      return { minX: -L / 2, maxX: L / 2, minY: -W / 2, maxY: W / 2, minZ: 0, maxZ: D };
    }
    if (cid === "pier_rect") {
      const wx = Number(p.bx || p.wx || 1400), wy = Number(p.by || p.wy || 1000), hz = Number(p.hz || 6000);
      return { minX: -wx / 2, maxX: wx / 2, minY: -wy / 2, maxY: wy / 2, minZ: 0, maxZ: hz };
    }
    if (cid === "pier_circ") {
      const r = 0.5 * Number(p.dia || 1400), hz = Number(p.hz || 6500);
      return { minX: -r, maxX: r, minY: -r, maxY: r, minZ: 0, maxZ: hz };
    }
    if (cid === "pile_cap") {
      const px = Number(p.pcX || 5400), py = Number(p.pcY || 5400), pd = Number(p.pcD || 1600);
      return { minX: -px / 2, maxX: px / 2, minY: -py / 2, maxY: py / 2, minZ: 0, maxZ: pd };
    }
    if (cid === "open_footing") {
      const fx = Number(p.ftX || 4800), fy = Number(p.ftY || 8200), fd = Number(p.ftD || 1200);
      return { minX: -fx / 2, maxX: fx / 2, minY: -fy / 2, maxY: fy / 2, minZ: 0, maxZ: fd };
    }
    if (cid === "well_caisson") {
      const r = 0.5 * Number(p.wellDia || p.wellOD || 7000), h = Number(p.wellH || 14000) + Number(p.capD || 1800);
      return { minX: -r, maxX: r, minY: -r, maxY: r, minZ: 0, maxZ: h };
    }
    const abW = Number(p.abL || p.abW || 8500), abT = Number(p.abT || 1000), abH = Number(p.abH || 5000) + Number(p.capH || 900);
    return { minX: -abT / 2, maxX: abT / 2, minY: -abW / 2, maxY: abW / 2, minZ: 0, maxZ: abH };
  }

  function getPlaneSpecForDesigner(cid, params, planeKey, sliceRatioOpt = null) {
    const G = typeof window !== "undefined" ? window.DL_REBAR_2D_GFC : null;
    const vs = G && typeof G.getComponentViewSpecs === "function" ? G.getComponentViewSpecs(cid, params) : null;
    if (!vs) {
      return { title: "SECTION", uAxis: 0, vAxis: 2, nAxis: 1, normalAxis: 1, outlines: [[[-1000, 0], [1000, 0], [1000, 1000], [-1000, 1000]]], voids: [], coordMm: 0, nMin: -5000, nMax: 5000, bounds3: { minX: -1000, maxX: 1000, minY: -5000, maxY: 5000, minZ: 0, maxZ: 1000 } };
    }
    let spec;
    if (planeKey === "detailCB" && vs.detailCB) spec = vs.detailCB;
    else if (planeKey === "elevation") spec = vs.elevation;
    else if (planeKey === "plan") spec = vs.plan;
    else spec = vs.secA;
    const uAxis = spec.uAxis != null ? spec.uAxis : 0;
    const vAxis = spec.vAxis != null ? spec.vAxis : 2;
    const nAxis = [0, 1, 2].find(ax => ax !== uAxis && ax !== vAxis) ?? 1;
    const bounds3 = getComponentBounds3D(cid, params);
    const nMin = nAxis === 0 ? bounds3.minX : (nAxis === 1 ? bounds3.minY : bounds3.minZ);
    const nMax = nAxis === 0 ? bounds3.maxX : (nAxis === 1 ? bounds3.maxY : bounds3.maxZ);
    let coordMm = spec.coordMm != null ? spec.coordMm : 0.5 * (nMin + nMax);
    if (sliceRatioOpt != null && isFinite(Number(sliceRatioOpt)) && (planeKey === "secA" || planeKey === "detailCB")) {
      const sr = clamp(Number(sliceRatioOpt), 0.02, 0.98);
      if (Math.abs(sr - 0.50) > 0.004) {
        coordMm = round1(nMin + sr * (nMax - nMin));
      }
    }
    return { ...spec, uAxis, vAxis, nAxis, normalAxis: nAxis, nMin, nMax, coordMm, bounds3 };
  }

  function uvTo3D(u, v, nVal, uAxis, vAxis, nAxis) {
    const pt = [0, 0, 0];
    pt[uAxis] = round1(u);
    pt[vAxis] = round1(v);
    pt[nAxis] = round1(nVal);
    return pt;
  }

  // =========================================================================
  // 3. ONE-CLICK AUTO-COVER QUICK SHAPES & QUICK DOTS
  // =========================================================================
  function getZonesForComponent(cid, params) {
    const p = params || {};
    if (cid === "solid_slab") {
      const W = Number(p.slW || 8500), D = Number(p.slD || 750), cbW = Number(p.cbW || 450), cbH = Number(p.cbH || 950);
      return [
        { id: "deck", label: "Deck Slab Core", box: { u0: -W / 2, u1: W / 2, v0: 0, v1: D } },
        { id: "cb_right", label: "Right Crash Barrier (IRC:5)", box: { u0: W / 2 - cbW, u1: W / 2, v0: D, v1: D + cbH }, isCB: true, dir: -1 },
        { id: "cb_left", label: "Left Crash Barrier (IRC:5)", box: { u0: -W / 2, u1: -W / 2 + cbW, v0: D, v1: D + cbH }, isCB: true, dir: 1 },
      ];
    }
    if (cid === "psci_girder" || cid === "tbeam_3g") {
      const W = Number(p.deckW || 8500), D = Number(p.girderD || 1850), st = Number(p.slabT || 240), wb = Number(p.webB || 300);
      const bulb = Number(p.bulbW || wb);
      const webH = Math.max(500, D - st);
      const nG = Math.max(2, Math.round(Number(p.nGirders || 3)));
      const spG = p.girderSp ? Number(p.girderSp) : (W - 1600) / Math.max(1, nG - 1);
      const gX = (Array.isArray(p.girderYmm) && p.girderYmm.length) ? Number(p.girderYmm[p.girderYmm.length - 1]) : 0.5 * (nG - 1) * spG;
      return [
        { id: "web", label: `Outer Girder Web (X=${Math.round(gX)})`, box: { u0: gX - wb / 2, u1: gX + wb / 2, v0: 0, v1: D } },
        { id: "bulb", label: "Girder Bottom Bulb / Soffit", box: { u0: gX - bulb / 2, u1: gX + bulb / 2, v0: 0, v1: 360 } },
        { id: "deck", label: "Top Deck Slab", box: { u0: -W / 2, u1: W / 2, v0: webH, v1: D } },
      ];
    }
    const b = getComponentBounds3D(cid, params);
    return [{ id: "full", label: "Full Concrete Section", box: { u0: b.minX, u1: b.maxX, v0: b.minZ, v1: b.maxZ } }];
  }

  function getActiveZoneBox(cid, params, planeSpec, effCoverMm, zoneId) {
    const cov = Math.max(25, Number(effCoverMm || 45));
    const zones = getZonesForComponent(cid, params);
    const z = zones.find(zz => zz.id === zoneId) || zones[0];
    let u0, u1, v0, v1;
    if (planeSpec.uAxis === 0 && planeSpec.vAxis === 2 && z && z.box) {
      u0 = z.box.u0 + cov; u1 = z.box.u1 - cov;
      v0 = z.box.v0 + cov; v1 = z.box.v1 - cov;
    } else {
      const allPts = (planeSpec.outlines || []).flat();
      u0 = Math.min(...allPts.map(q => q[0])) + cov;
      u1 = Math.max(...allPts.map(q => q[0])) - cov;
      v0 = Math.min(...allPts.map(q => q[1])) + cov;
      v1 = Math.max(...allPts.map(q => q[1])) - cov;
    }
    if (u1 < u0 + 40) { const um = 0.5 * (u0 + u1); u0 = um - 20; u1 = um + 20; }
    if (v1 < v0 + 40) { const vm = 0.5 * (v0 + v1); v0 = vm - 20; v1 = vm + 20; }
    return { u0: round1(u0), u1: round1(u1), v0: round1(v0), v1: round1(v1), z };
  }

  function buildPresetVerticesUV(presetId, cid, params, planeSpec, effCoverMm, diaMm, zoneId) {
    const cov = Math.max(25, Number(effCoverMm || 45));
    const hk90 = Math.min(240, Math.max(120, 10 * diaMm));
    const hk135 = Math.max(75, 10 * diaMm) * 0.707;
    const { u0, u1, v0, v1 } = getActiveZoneBox(cid, params, planeSpec, effCoverMm, zoneId);

    if (presetId === "cb_loop" && cid === "solid_slab") {
      const W = Number((params || {}).slW || 8500), D = Number((params || {}).slD || 750);
      const cbW = Number((params || {}).cbW || 450), cbH = Number((params || {}).cbH || 950);
      const hw = 0.5 * W, isLeft = zoneId === "cb_left";
      const s = isLeft ? 1 : -1;
      const xEdge = isLeft ? -hw : hw;
      const anchD = Math.min(Math.max(75, D - cov - 28), 220);
      const c = Math.min(cov, 42);
      const pts = [
        [xEdge + s * (cbW + 240), D - anchD],
        [xEdge + s * c, D - anchD],
        [xEdge + s * c, D + cbH - c],
        [xEdge + s * (0.38 * cbW - c), D + cbH - c],
        [xEdge + s * (0.52 * cbW - c * 1.15), D + 315],
        [xEdge + s * (cbW - c * 1.25), D + 62],
        [xEdge + s * (cbW - c * 1.25), D - anchD + 24],
        [xEdge + s * (cbW + 240), D - anchD + 24],
      ];
      return { pts: pts.map(q => [round1(q[0]), round1(q[1])]), shape: "21 (U-Bar)", role: "haunch", mirrorSuggest: true };
    }
    if (presetId === "straight_bot") return { pts: [[u0, v0], [u1, v0]], shape: "00 (Straight)", role: "main" };
    if (presetId === "straight_top") return { pts: [[u0, v1], [u1, v1]], shape: "00 (Straight)", role: "top_bar" };
    if (presetId === "l_bar") {
      const leg = Math.min(hk90, Math.max(80, v1 - v0));
      return { pts: [[u0, round1(v0 + leg)], [u0, v0], [u1, v0]], shape: "11 (90° L-Bar)", role: "main" };
    }
    if (presetId === "u_bar") {
      const leg = Math.min(hk90, Math.max(80, 0.75 * (v1 - v0)));
      return { pts: [[u0, round1(v0 + leg)], [u0, v0], [u1, v0], [u1, round1(v0 + leg)]], shape: "21 (U-Bar)", role: "main" };
    }
    if (presetId === "crank_45") {
      const span = u1 - u0, dz = Math.min(v1 - v0, 0.22 * span);
      return {
        pts: [
          [u0, round1(v0 + dz)], [round1(u0 + 0.22 * span), round1(v0 + dz)], [round1(u0 + 0.30 * span), v0],
          [round1(u1 - 0.30 * span), v0], [round1(u1 - 0.22 * span), round1(v0 + dz)], [u1, round1(v0 + dz)],
        ],
        shape: "41 (45° Crank)", role: "main",
      };
    }
    if (presetId === "circ_hoop") {
      const cu = 0.5 * (u0 + u1), cv = 0.5 * (v0 + v1);
      const r = Math.max(60, 0.5 * Math.min(u1 - u0, v1 - v0));
      const pts = [];
      for (let k = 0; k <= 24; k++) {
        const a = (2 * PI * k) / 24;
        pts.push([round1(cu + r * Math.cos(a)), round1(cv + r * Math.sin(a))]);
      }
      pts.push([round1(cu + r - hk135), round1(cv - 0.45 * hk135)]);
      return { pts, shape: "51 (135° Tie)", role: "tie" };
    }
    const hk = Math.min(hk135, 0.25 * Math.min(u1 - u0, v1 - v0));
    return {
      pts: [
        [round1(u1 - hk), round1(v1 - hk)], [u1, v1], [u0, v1],
        [u0, v0], [u1, v0], [u1, v1], [round1(u1 - hk), round1(v1 - hk - 4)],
      ],
      shape: "51 (135° Tie)", role: "tie",
    };
  }

  function buildDotPreset(presetId, cid, params, planeSpec, effCoverMm, zoneId) {
    const cov = Math.max(25, Number(effCoverMm || 45));
    const { u0, u1, v0, v1 } = getActiveZoneBox(cid, params, planeSpec, cov, zoneId);
    if (presetId === "dots_bot") {
      return { dotMode: "row_2click", pts: [[u0, v0], [u1, v0]], desc: "Bottom Longitudinal Bars (Dots)", role: "main", mirrorSuggest: false };
    }
    if (presetId === "dots_top") {
      return { dotMode: "row_2click", pts: [[u0, v1], [u1, v1]], desc: "Top Longitudinal Bars (Dots)", role: "top_bar", mirrorSuggest: false };
    }
    if (presetId === "dots_col") {
      return { dotMode: "row_2click", pts: [[u1, v0], [u1, v1]], desc: "Side-Face Longitudinal Bars (Dots)", role: "skin", mirrorSuggest: true };
    }
    if (presetId === "dots_cb" && cid === "solid_slab") {
      const W = Number((params || {}).slW || 8500), D = Number((params || {}).slD || 750);
      const cbW = Number((params || {}).cbW || 450), cbH = Number((params || {}).cbH || 950);
      const hw = 0.5 * W, c = Math.min(cov, 54);
      const pts = [
        [round1(hw - c), round1(D + 80)],
        [round1(hw - c), round1(D + 0.38 * cbH)],
        [round1(hw - c), round1(D + 0.68 * cbH)],
        [round1(hw - c), round1(D + cbH - c)],
        [round1(hw - cbW + c * 1.2), round1(D + 80)],
        [round1(hw - 0.52 * cbW + c * 1.15), round1(D + 315)],
        [round1(hw - 0.38 * cbW + c), round1(D + cbH - c)],
      ];
      return { dotMode: "click", pts, desc: "Crash Barrier Longitudinal Bars (IRC:5)", role: "cb_long", mirrorSuggest: true };
    }
    if (presetId === "dots_ring") {
      return { dotMode: "circle", pts: [[u1, round1(0.5 * (v0 + v1))]], desc: "Circular Ring Longitudinal Bars", role: "main", mirrorSuggest: false, initPath: "circle" };
    }
    if (presetId === "dots_circle") {
      return { dotMode: "circle", pts: [[round1(0.5 * (u0 + u1)), round1(0.5 * (v0 + v1))]], desc: "Circle Path Longitudinal Bars", role: "main", mirrorSuggest: false, initPath: "circle" };
    }
    if (presetId === "dots_rect") {
      return { dotMode: "rect", pts: [[u0, v0]], desc: "Perimeter Rectangle Longitudinal Bars", role: "main", mirrorSuggest: false, initPath: "rect" };
    }
    if (presetId === "dots_arc") {
      return { dotMode: "arc", pts: [[u0, v0]], desc: "Circular Arc Longitudinal Bars", role: "main", mirrorSuggest: false, initPath: "arc" };
    }
    return { dotMode: "row_2click", pts: [[u0, v0], [u1, v0]], desc: "Longitudinal Bars (Dots)", role: "main", mirrorSuggest: false };
  }

  // =========================================================================
  // 3B. EDITABLE COMMON-SHAPE ARRAY PATH SOLVERS (CIRCLE / RECT / ARC / POLY)
  // =========================================================================
  function solveCircumcircleArc(p0, p1, p2) {
    if (!p0 || !p1 || !p2) return null;
    const [x0, y0] = p0, [x1, y1] = p1, [x2, y2] = p2;
    const d = 2 * (x0 * (y1 - y2) + x1 * (y2 - y0) + x2 * (y0 - y1));
    if (Math.abs(d) < 1e-2) return null;
    const sq0 = x0 * x0 + y0 * y0, sq1 = x1 * x1 + y1 * y1, sq2 = x2 * x2 + y2 * y2;
    const cu = (sq0 * (y1 - y2) + sq1 * (y2 - y0) + sq2 * (y0 - y1)) / d;
    const cv = (sq0 * (x2 - x1) + sq1 * (x0 - x2) + sq2 * (x1 - x0)) / d;
    const r = Math.hypot(x0 - cu, y0 - cv);
    if (!isFinite(r) || r < 15 || r > 80000) return null;
    const a0 = Math.atan2(y0 - cv, x0 - cu) * (180 / PI);
    const a1 = Math.atan2(y1 - cv, x1 - cu) * (180 / PI);
    const a2 = Math.atan2(y2 - cv, x2 - cu) * (180 / PI);
    const d1 = (((a1 - a0) % 360) + 360) % 360;
    const d2 = (((a2 - a0) % 360) + 360) % 360;
    const startDeg = round1(a0);
    const endDeg = d1 < d2 ? round1(a0 + d2) : round1(a0 - (360 - d2));
    return { cu: round1(cu), cv: round1(cv), r: round1(r), startDeg, endDeg, sweep: round1(endDeg - startDeg) };
  }

  function getActiveEditablePathShape(dState) {
    if (!dState) return "none";
    if (dState.draftMode === "point") {
      const dm = dState.dotMode || "click";
      if (["circle", "rect", "arc", "polyline"].includes(dm)) return dm;
      return "none";
    }
    const ps = dState.shapePathMode || "auto";
    if (["circle", "rect", "arc", "polyline"].includes(ps)) return ps;
    if (dState.arrayAxis === "custom") return "line";
    return "none";
  }

  function initEditablePathInZone(kind, dState, cid, params, planeSpec, effCoverMm, forceReset = false) {
    const { u0, u1, v0, v1 } = getActiveZoneBox(cid, params, planeSpec, effCoverMm, dState.zoneId);
    const cu = round1(0.5 * (u0 + u1)), cv = round1(0.5 * (v0 + v1));
    const du = Math.max(80, u1 - u0), dv = Math.max(80, v1 - v0);
    if (kind === "circle") {
      if (forceReset || !dState.pathCircleUV || !isFinite(dState.pathCircleUV.r)) {
        const r = round1(clamp(0.42 * Math.min(du, dv), 45, 4500));
        dState.pathCircleUV = { cu, cv, r, rimAngDeg: 0 };
      }
      if (dState.draftMode === "point" && (!dState.draftPtsUV || dState.draftPtsUV.length === 0)) {
        const c = dState.pathCircleUV;
        dState.draftPtsUV = [[round1(c.cu + c.r), c.cv]];
      }
    } else if (kind === "rect") {
      if (forceReset || !Array.isArray(dState.pathRectUV) || dState.pathRectUV.length < 4) {
        const padU = du > 500 ? Math.min(80, 0.08 * du) : 0;
        const padV = dv > 500 ? Math.min(80, 0.08 * dv) : 0;
        dState.pathRectUV = [
          [round1(u0 + padU), round1(v0 + padV)],
          [round1(u1 - padU), round1(v0 + padV)],
          [round1(u1 - padU), round1(v1 - padV)],
          [round1(u0 + padU), round1(v1 - padV)],
        ];
      }
      if (dState.draftMode === "point" && (!dState.draftPtsUV || dState.draftPtsUV.length === 0)) {
        dState.draftPtsUV = [dState.pathRectUV[0].slice()];
      }
    } else if (kind === "arc") {
      if (forceReset || !Array.isArray(dState.pathArcUV) || dState.pathArcUV.length < 3) {
        const spanU = Math.min(du * 0.84, Math.max(du * 0.5, dv * 1.4));
        const aU0 = round1(cu - 0.5 * spanU), aU1 = round1(cu + 0.5 * spanU);
        const baseV = round1(v0 + 0.25 * dv);
        const bulgeV = round1(v0 + 0.85 * dv);
        dState.pathArcUV = [[aU0, baseV], [cu, bulgeV], [aU1, baseV]];
      }
      if (dState.draftMode === "point" && (!dState.draftPtsUV || dState.draftPtsUV.length === 0)) {
        dState.draftPtsUV = [dState.pathArcUV[0].slice()];
      }
    } else if (kind === "polyline" || kind === "l_path" || kind === "u_path") {
      if (kind === "l_path") {
        dState.pathPolyUV = [[u0, v1], [u0, v0], [u1, v0]];
        dState.pathClosed = false;
      } else if (kind === "u_path") {
        dState.pathPolyUV = [[u0, v1], [u0, v0], [u1, v0], [u1, v1]];
        dState.pathClosed = false;
      } else if (forceReset || !Array.isArray(dState.pathPolyUV) || dState.pathPolyUV.length < 2) {
        dState.pathPolyUV = [[u0, v1], [u0, v0], [u1, v0], [u1, v1]];
        dState.pathClosed = false;
      }
      if (dState.draftMode === "point" && (!dState.draftPtsUV || dState.draftPtsUV.length === 0)) {
        dState.draftPtsUV = [dState.pathPolyUV[0].slice()];
      }
    }
  }

  function closeLoopWith135Hooks(pts, diaMm) {
    if (!pts || pts.length < 3) return pts || [];
    const out = pts.map(p => [round1(p[0]), round1(p[1])]);
    const p0 = out[0], pLast = out[out.length - 1];
    if (Math.hypot(pLast[0] - p0[0], pLast[1] - p0[1]) > 8) out.push([p0[0], p0[1]]);
    const cu = out.reduce((s, q) => s + q[0], 0) / out.length;
    const cv = out.reduce((s, q) => s + q[1], 0) / out.length;
    const iu = cu - p0[0], iv = cv - p0[1];
    const il = Math.max(1e-6, Math.hypot(iu, iv));
    const hkLen = Math.max(75, 10 * Number(diaMm || 12));
    const hookPt1 = [round1(p0[0] + (iu / il) * hkLen), round1(p0[1] + (iv / il) * hkLen)];
    const hookPt2 = [round1(hookPt1[0] + 6), round1(hookPt1[1] - 6)];
    return [hookPt1, ...out, hookPt2];
  }

  // =========================================================================
  // 3C. UNIVERSAL HOOK-SHAPE & AUTOMATIC BOTH-ENDS BEND ENGINE (IRC:112 / IS:2502)
  // =========================================================================
  const HOOK_PRESETS = [
    { id: "none", label: "None (Straight Ends)" },
    { id: "90_both_in", label: "90° Both Ends — Inward (U-Bend)" },
    { id: "90_both_out", label: "90° Both Ends — Outward" },
    { id: "90_z", label: "90° Opposite Ends (Z-Bend)" },
    { id: "135_both_in", label: "135° Both Ends — Seismic Inward" },
    { id: "135_both_out", label: "135° Both Ends — Outward" },
    { id: "180_both_in", label: "180° Both Ends — Standard U-Hook" },
    { id: "180_both_out", label: "180° Both Ends — Outward" },
    { id: "45_both_in", label: "45° Both Ends — Cranked / Bent-Up" },
    { id: "90_135", label: "90° Start + 135° End (Seismic Crosstie)" },
    { id: "custom", label: "Custom (Independent Start / End)" },
  ];

  const SINGLE_HOOK_TYPES = [
    { id: "none", label: "None (0°)" },
    { id: "90_in", label: "90° Inward" },
    { id: "90_out", label: "90° Outward" },
    { id: "135_in", label: "135° Seismic In" },
    { id: "135_out", label: "135° Outward" },
    { id: "180_in", label: "180° U-Hook In" },
    { id: "180_out", label: "180° U-Hook Out" },
    { id: "45_in", label: "45° Crank In" },
    { id: "45_out", label: "45° Crank Out" },
  ];

  function presetToHookEnds(preset) {
    const m = {
      none: { startHook: "none", endHook: "none" },
      "90_both_in": { startHook: "90_in", endHook: "90_in" },
      "90_both_out": { startHook: "90_out", endHook: "90_out" },
      "90_z": { startHook: "90_in", endHook: "90_out" },
      "135_both_in": { startHook: "135_in", endHook: "135_in" },
      "135_both_out": { startHook: "135_out", endHook: "135_out" },
      "180_both_in": { startHook: "180_in", endHook: "180_in" },
      "180_both_out": { startHook: "180_out", endHook: "180_out" },
      "45_both_in": { startHook: "45_in", endHook: "45_in" },
      "90_135": { startHook: "90_in", endHook: "135_in" },
    };
    return m[preset] || null;
  }

  function inferHookPreset(startHook, endHook) {
    const s = startHook || "none", e = endHook || "none";
    if (s === "none" && e === "none") return "none";
    if (s === "90_in" && e === "90_in") return "90_both_in";
    if (s === "90_out" && e === "90_out") return "90_both_out";
    if (s === "90_in" && e === "90_out") return "90_z";
    if (s === "135_in" && e === "135_in") return "135_both_in";
    if (s === "135_out" && e === "135_out") return "135_both_out";
    if (s === "180_in" && e === "180_in") return "180_both_in";
    if (s === "180_out" && e === "180_out") return "180_both_out";
    if (s === "45_in" && e === "45_in") return "45_both_in";
    if (s === "90_in" && e === "135_in") return "90_135";
    return "custom";
  }

  function getConcreteCentroidUV(planeSpec) {
    const pts = (planeSpec && planeSpec.outlines ? planeSpec.outlines : []).flat();
    if (!pts.length) return [0, 500];
    return [
      pts.reduce((s, q) => s + q[0], 0) / pts.length,
      pts.reduce((s, q) => s + q[1], 0) / pts.length,
    ];
  }

  /** Concrete-aware local inward normal probe: guarantees hooks on outer girders / crash barriers bend INTO concrete (K-95)! */
  function resolveLocalInwardNormal(endPt, nLx, nLy, nRx, nRy, refCentroid, planeSpec) {
    const outlines = (planeSpec && planeSpec.outlines) || [];
    const voids = (planeSpec && planeSpec.voids) || [];
    if (outlines.length) {
      const scoreSide = (nx, ny) => {
        let sc = 0;
        [30, 75, 130].forEach((d, idx) => {
          const pu = endPt[0] + nx * d, pv = endPt[1] + ny * d;
          if (pointInsideCoverConcrete(pu, pv, outlines, voids, 8)) sc += (3 - idx);
        });
        return sc;
      };
      const sL = scoreSide(nLx, nLy);
      const sR = scoreSide(nRx, nRy);
      if (sL > sR) return [nLx, nLy];
      if (sR > sL) return [nRx, nRy];
    }
    const refU = refCentroid ? refCentroid[0] : endPt[0];
    const refV = refCentroid ? refCentroid[1] : (endPt[1] + 200);
    const dotL = (refU - endPt[0]) * nLx + (refV - endPt[1]) * nLy;
    if (Math.abs(dotL) >= 1e-2) return dotL >= 0 ? [nLx, nLy] : [nRx, nRy];
    return (nLy >= nRy) ? [nLx, nLy] : [nRx, nRy];
  }

  const HOOK_LEN_PRESETS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20];

  /** Resolve hook leg length in mm: honors explicit user `customD` down to `0.5d` (including `1d`, `2d`, `3d`, `4d`, `5d` — K-96!),
   *  while preserving standard IRC:112 / IS:2502 code minimum when `customD === 0` (`Auto`). */
  function resolveHookLegMm(diaMm, customD, autoMult, autoMinMm) {
    const d = Math.max(6, Number(diaMm || 16));
    const cd = Number(customD || 0);
    if (isFinite(cd) && cd > 0) {
      return round1(Math.max(0.5 * d, cd * d));
    }
    return round1(Math.max(autoMinMm, autoMult * d));
  }

  function buildSingleEndHookPts(endPt, adjPt, hookType, diaMm, refCentroid, hookLenD, flipSide, planeSpec = null) {
    if (!hookType || hookType === "none" || !endPt || !adjPt) {
      return { adjustedEnd: [round1(endPt[0]), round1(endPt[1])], tailPts: [] };
    }
    const dia = Math.max(6, Number(diaMm || 16));
    const dx = adjPt[0] - endPt[0], dy = adjPt[1] - endPt[1];
    const segLen = Math.hypot(dx, dy);
    if (segLen < 4) return { adjustedEnd: [round1(endPt[0]), round1(endPt[1])], tailPts: [] };
    const tx = dx / segLen, ty = dy / segLen; // unit vector pointing INTO bar from endPt
    const nLx = -ty, nLy = tx;
    const nRx = ty, nRy = -tx;
    let [inX, inY] = resolveLocalInwardNormal(endPt, nLx, nLy, nRx, nRy, refCentroid, planeSpec);
    if (flipSide) { inX = -inX; inY = -inY; }
    const isOut = String(hookType).endsWith("_out");
    const bx = isOut ? -inX : inX;
    const by = isOut ? -inY : inY;
    const customD = Number(hookLenD || 0);

    if (hookType.startsWith("45_")) {
      const leg = resolveHookLegMm(dia, customD, 10, 85);
      // 45 deg cranked / bent-up end turning gently away from bar axis (`-tx` outward extension + `bx` transverse)
      const cx = 0.70710678 * (-tx + bx);
      const cy = 0.70710678 * (-ty + by);
      return {
        adjustedEnd: [round1(endPt[0]), round1(endPt[1])],
        tailPts: [[round1(endPt[0] + cx * leg), round1(endPt[1] + cy * leg)]],
      };
    }
    if (hookType.startsWith("90_")) {
      const leg = resolveHookLegMm(dia, customD, 8, 75);
      return {
        adjustedEnd: [round1(endPt[0]), round1(endPt[1])],
        tailPts: [[round1(endPt[0] + bx * leg), round1(endPt[1] + by * leg)]],
      };
    }
    if (hookType.startsWith("135_")) {
      const leg = resolveHookLegMm(dia, customD, 10, 75);
      const hx = 0.70710678 * (tx + bx);
      const hy = 0.70710678 * (ty + by);
      return {
        adjustedEnd: [round1(endPt[0]), round1(endPt[1])],
        tailPts: [[round1(endPt[0] + hx * leg), round1(endPt[1] + hy * leg)]],
      };
    }
    if (hookType.startsWith("180_")) {
      const rm = (customD > 0 && customD < 3) ? Math.max(1.2 * dia, 10) : Math.max(2.2 * dia, 20);
      const tailLen = resolveHookLegMm(dia, customD, 4, 65);
      // Shift arc entry slightly inward when segment allows so 180 deg apex sits right at endPt (zero cover overflow!)
      const shift = segLen > 3.2 * rm ? rm : 0;
      const aStart = [endPt[0] + tx * shift, endPt[1] + ty * shift];
      const mcU = aStart[0] + bx * rm, mcV = aStart[1] + by * rm;
      const tailPts = [];
      for (let k = 1; k <= 5; k++) {
        const th = (PI * k) / 5;
        const pu = mcU - rm * Math.cos(th) * bx - rm * Math.sin(th) * tx;
        const pv = mcV - rm * Math.cos(th) * by - rm * Math.sin(th) * ty;
        tailPts.push([round1(pu), round1(pv)]);
      }
      const ret0 = tailPts[tailPts.length - 1];
      tailPts.push([round1(ret0[0] + tx * tailLen), round1(ret0[1] + ty * tailLen)]);
      return {
        adjustedEnd: [round1(aStart[0]), round1(aStart[1])],
        tailPts,
      };
    }
    return { adjustedEnd: [round1(endPt[0]), round1(endPt[1])], tailPts: [] };
  }

  function applyEndHooksToPolylineUV(basePts, diaMm, hookCfg, planeSpec) {
    if (!Array.isArray(basePts) || basePts.length < 2) return (basePts || []).map(p => [round1(p[0]), round1(p[1])]);
    const cfg = hookCfg || {};
    const sHook = cfg.startHook || "none";
    const eHook = cfg.endHook || "none";
    const clean = basePts.map(p => [round1(p[0]), round1(p[1])]);
    if (sHook === "none" && eHook === "none") return clean;

    const dia = Math.max(6, Number(diaMm || 16));
    const hookLenD = Number(cfg.hookLenD || 0);
    const flipSide = Boolean(cfg.hookFlip);
    const isClosed = clean.length >= 4 && Math.hypot(clean[0][0] - clean[clean.length - 1][0], clean[0][1] - clean[clean.length - 1][1]) < 10;

    if (isClosed) {
      // Closed loop closure hooks at vertex 0 pointing cleanly into interior (or outward), including circular hoops & 2-bar links!
      const uniq = clean.slice(0, clean.length - 1);
      const cu = uniq.reduce((s, q) => s + q[0], 0) / uniq.length;
      const cv = uniq.reduce((s, q) => s + q[1], 0) / uniq.length;
      const p0 = clean[0];
      const iuRaw = cu - p0[0], ivRaw = cv - p0[1], ilRaw = Math.max(1e-4, Math.hypot(iuRaw, ivRaw));
      const inU = (flipSide ? -1 : 1) * (iuRaw / ilRaw);
      const inV = (flipSide ? -1 : 1) * (ivRaw / ilRaw);
      const tanU = -inV, tanV = inU; // tangent perpendicular to radial inward
      const buildClosedLeg = (hkType, adjPt, offsetSign) => {
        if (!hkType || hkType === "none") return [];
        const sgn = hkType.endsWith("_out") ? -1 : 1;
        if (hkType.startsWith("135_")) {
          const leg = resolveHookLegMm(dia, hookLenD, 10, 75);
          // Slight angular separation (`+/- 8 deg`) so both 135 deg hooks are cleanly distinct & seismic-anchored into core!
          const angSep = offsetSign * 0.14;
          const dxH = sgn * (inU * Math.cos(angSep) - inV * Math.sin(angSep));
          const dyH = sgn * (inU * Math.sin(angSep) + inV * Math.cos(angSep));
          const off = offsetSign * Math.max(4, 0.35 * dia);
          return [[round1(p0[0] + dxH * leg + tanU * off), round1(p0[1] + dyH * leg + tanV * off)]];
        }
        const res = buildSingleEndHookPts(p0, adjPt, hkType, dia, [cu, cv], hookLenD, flipSide, null);
        return res.tailPts.map(q => [round1(q[0] + tanU * offsetSign * 3.5), round1(q[1] + tanV * offsetSign * 3.5)]);
      };
      const pre = buildClosedLeg(sHook, clean[1], -1).reverse();
      const post = buildClosedLeg(eHook, clean[clean.length - 2], +1);
      return [...pre, ...clean, ...post];
    }

    // Open polyline: concrete-aware local inward check (falls back to non-collinear polyline interior centroid)
    let refC = getConcreteCentroidUV(planeSpec);
    if (clean.length >= 3) {
      const pu = clean.reduce((s, q) => s + q[0], 0) / clean.length;
      const pv = clean.reduce((s, q) => s + q[1], 0) / clean.length;
      const a = clean[0], b = clean[clean.length - 1];
      const abL = Math.max(1, Math.hypot(b[0] - a[0], b[1] - a[1]));
      const dev = Math.abs((b[0] - a[0]) * (pv - a[1]) - (b[1] - a[1]) * (pu - a[0])) / abL;
      if (dev > 25) refC = [pu, pv];
    }

    const startRes = buildSingleEndHookPts(clean[0], clean[1], sHook, dia, refC, hookLenD, flipSide, planeSpec);
    const endRes = buildSingleEndHookPts(clean[clean.length - 1], clean[clean.length - 2], eHook, dia, refC, hookLenD, flipSide, planeSpec);
    const mid = clean.slice();
    mid[0] = startRes.adjustedEnd;
    mid[mid.length - 1] = endRes.adjustedEnd;
    return [...startRes.tailPts.slice().reverse(), ...mid, ...endRes.tailPts];
  }

  // =========================================================================
  // 3C-B. AUTOCAD POLYLINE ARC / BULGE / CIRCLE / FILLET ENGINE (K-96!)
  // =========================================================================
  /** Tessellate one AutoCAD LWPOLYLINE bulge arc segment (`bulge = tan(sweep/4)`) from pA -> pB.
   *  Positive bulge sweeps CCW (center left of A->B); negative bulge sweeps CW (center right of A->B). */
  function tessellateBulgeArcUV(pA, pB, bulge, steps = 16) {
    const a = [round1(pA[0]), round1(pA[1])];
    const b = [round1(pB[0]), round1(pB[1])];
    const bVal = Number(bulge || 0);
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const chord = Math.hypot(dx, dy);
    if (!isFinite(bVal) || Math.abs(bVal) < 1e-4 || chord < 2) return [a, b];

    const theta = 4 * Math.atan(bVal); // signed sweep in radians (+CCW, -CW)
    const halfChord = 0.5 * chord;
    const sinHalf = Math.sin(Math.abs(theta) / 2);
    if (sinHalf < 1e-5) return [a, b];
    const radius = halfChord / sinHalf;
    const dCenter = (halfChord * (1 - bVal * bVal)) / (2 * bVal);
    // Unit left-normal of A -> B = (-dy/chord, dx/chord)
    const lnx = -dy / chord, lny = dx / chord;
    const cx = 0.5 * (a[0] + b[0]) + lnx * dCenter;
    const cy = 0.5 * (a[1] + b[1]) + lny * dCenter;
    const ang0 = Math.atan2(a[1] - cy, a[0] - cx);
    const nSeg = Math.max(6, Math.min(36, Math.round(steps * Math.max(0.5, Math.abs(theta) / (0.5 * PI)))));
    const out = [a];
    for (let k = 1; k < nSeg; k++) {
      const ak = ang0 + theta * (k / nSeg);
      out.push([round1(cx + radius * Math.cos(ak)), round1(cy + radius * Math.sin(ak))]);
    }
    out.push(b);
    return out;
  }

  /** Exact midpoint [u, v] and radius of an AutoCAD bulge arc segment (for draggable Mid-Arc Handle!). */
  function computeArcMidpointUV(pA, pB, bulge) {
    const dx = pB[0] - pA[0], dy = pB[1] - pA[1];
    const chord = Math.hypot(dx, dy);
    const bVal = Number(bulge || 0);
    const midU = round1(0.5 * (pA[0] + pB[0]) + bVal * 0.5 * dy);
    const midV = round1(0.5 * (pA[1] + pB[1]) - bVal * 0.5 * dx);
    const theta = 4 * Math.atan(bVal);
    const sinHalf = Math.sin(Math.abs(theta) / 2);
    const radius = (sinHalf > 1e-5 && chord > 1) ? round1((0.5 * chord) / sinHalf) : 0;
    const arcLen = (radius > 0 && Math.abs(theta) > 1e-4) ? round1(radius * Math.abs(theta)) : round1(chord);
    return { u: midU, v: midV, radius, arcLen, sweepDeg: round1((theta * 180) / PI) };
  }

  /** Compute AutoCAD bulge from a mouse-dragged Mid-Arc Handle point (u, v). */
  function computeBulgeFromMidUV(pA, pB, dragU, dragV) {
    const dx = pB[0] - pA[0], dy = pB[1] - pA[1];
    const chord = Math.hypot(dx, dy);
    if (chord < 4) return 0;
    const cmU = 0.5 * (pA[0] + pB[0]), cmV = 0.5 * (pA[1] + pB[1]);
    // Right-normal of A -> B = (+dy/chord, -dx/chord)
    const sag = ((dragU - cmU) * dy - (dragV - cmV) * dx) / chord;
    const b = clamp(sag / (0.5 * chord), -3.2, 3.2);
    return Math.abs(b) < 0.035 ? 0 : round1(b * 1000) / 1000;
  }

  /** Compute tangent continuation bulge (AutoCAD `PLINE -> Arc`) from previous tangent `(tx, ty)` to new endpoint `pB`. */
  function computeTangentBulgeUV(prevTangent, pA, pB, fallbackSign = -1) {
    const dx = pB[0] - pA[0], dy = pB[1] - pA[1];
    const chord = Math.hypot(dx, dy);
    if (chord < 4) return 0;
    if (prevTangent && Math.hypot(prevTangent[0], prevTangent[1]) > 1e-4) {
      const tx = prevTangent[0], ty = prevTangent[1];
      const cross = tx * dy - ty * dx;
      const dot = tx * dx + ty * dy;
      const alpha = Math.atan2(cross, dot); // signed angle from tangent to chord (-pi..pi)
      if (Math.abs(alpha) > 0.04 && Math.abs(alpha) < PI - 0.08) {
        return clamp(round1(Math.tan(alpha / 2) * 1000) / 1000, -2.5, 2.5);
      }
    }
    return fallbackSign * 0.4142; // Crisp 90-degree quarter-circle default!
  }

  /** Convert explicit user Arc Radius `R` (mm) + flip sign into exact AutoCAD bulge for segment pA -> pB. */
  function radiusToBulgeUV(pA, pB, radiusMm, flipSign = -1) {
    const chord = Math.hypot(pB[0] - pA[0], pB[1] - pA[1]);
    if (chord < 4) return 0;
    const r = Number(radiusMm || 0);
    const sgn = flipSign >= 0 ? 1 : -1;
    if (!isFinite(r) || r <= 0) return sgn * 0.4142;
    if (2 * r <= chord) return sgn * 1.0; // Minimum physically possible radius = semicircle (R = chord/2)
    const sinHalf = clamp(chord / (2 * r), 0, 1);
    const theta = 2 * Math.asin(sinHalf);
    return round1(sgn * Math.tan(theta / 4) * 1000) / 1000;
  }

  /** Compute ending tangent unit vector of the last existing polyline segment (line OR arc) for AutoCAD tangent arc continuity! */
  function getLastPolylineEndTangentUV(ptsUV, segArcs) {
    if (!Array.isArray(ptsUV) || ptsUV.length < 2) return null;
    const i = ptsUV.length - 2;
    const a = ptsUV[i], b = ptsUV[i + 1];
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const len = Math.hypot(dx, dy);
    if (len < 2) return null;
    const arcObj = Array.isArray(segArcs) ? segArcs[i] : null;
    const bulge = arcObj && isFinite(Number(arcObj.bulge)) ? Number(arcObj.bulge) : 0;
    if (Math.abs(bulge) < 1e-4) return [dx / len, dy / len];
    // Chord angle rotated by +theta/2 gives the exact exit tangent of a bulge arc!
    const halfTheta = 2 * Math.atan(bulge);
    const ca = Math.cos(halfTheta), sa = Math.sin(halfTheta);
    const ux = dx / len, uy = dy / len;
    return [ux * ca - uy * sa, ux * sa + uy * ca];
  }

  /** Expand control vertices `ptsUV` + per-segment AutoCAD bulges `segArcs` into smooth polyline vertices for hooks/3D/DXF/BBS! */
  function expandPolylineWithArcsUV(ptsUV, segArcs, stepsPerArc = 16) {
    if (!Array.isArray(ptsUV) || ptsUV.length < 2) return (ptsUV || []).map(p => [round1(p[0]), round1(p[1])]);
    if (!Array.isArray(segArcs) || !segArcs.some(a => a && Math.abs(Number(a.bulge || 0)) > 1e-4)) {
      return ptsUV.map(p => [round1(p[0]), round1(p[1])]);
    }
    const out = [[round1(ptsUV[0][0]), round1(ptsUV[0][1])]];
    for (let i = 0; i < ptsUV.length - 1; i++) {
      const a = ptsUV[i], b = ptsUV[i + 1];
      const arcObj = segArcs[i];
      const bVal = arcObj && isFinite(Number(arcObj.bulge)) ? Number(arcObj.bulge) : 0;
      if (Math.abs(bVal) > 1e-4) {
        const sub = tessellateBulgeArcUV(a, b, bVal, stepsPerArc);
        for (let k = 1; k < sub.length; k++) out.push(sub[k]);
      } else {
        out.push([round1(b[0]), round1(b[1])]);
      }
    }
    return out;
  }

  /** Build a full closed AutoCAD Circle rebar shape (2 semicircular bulge segments -> 36-segment razor-smooth hoop + editable handles!). */
  function buildCirclePolylineUV(cu, cv, radiusMm) {
    const r = Math.max(25, round1(Number(radiusMm || 250)));
    const cU = round1(Number(cu || 0)), cV = round1(Number(cv || 0));
    return {
      ptsUV: [
        [round1(cU + r), cV],
        [round1(cU - r), cV],
        [round1(cU + r), cV],
      ],
      segArcs: [{ bulge: 1.0 }, { bulge: 1.0 }],
    };
  }

  /** AutoCAD `FILLET` — round sharp corners between consecutive straight polyline segments with exact circular bend radius `R` (mm)! */
  function applyFilletToPolylineUV(ptsUV, segArcs, radiusMm) {
    const rReq = Math.max(10, Number(radiusMm || 60));
    if (!Array.isArray(ptsUV) || ptsUV.length < 3) return { ptsUV: (ptsUV || []).slice(), segArcs: (segArcs || []).slice(), filletedCount: 0 };
    const n = ptsUV.length;
    const arcsIn = Array.isArray(segArcs) ? segArcs : [];
    const newPts = [[round1(ptsUV[0][0]), round1(ptsUV[0][1])]];
    const newArcs = [];
    let filletedCount = 0;

    for (let i = 1; i < n - 1; i++) {
      const pPrev = ptsUV[i - 1], pCur = ptsUV[i], pNext = ptsUV[i + 1];
      const prevBulge = arcsIn[i - 1] && Math.abs(Number(arcsIn[i - 1].bulge || 0)) > 1e-4;
      const nextBulge = arcsIn[i] && Math.abs(Number(arcsIn[i].bulge || 0)) > 1e-4;
      if (prevBulge || nextBulge) {
        newArcs.push(arcsIn[i - 1] ? { ...arcsIn[i - 1] } : null);
        newPts.push([round1(pCur[0]), round1(pCur[1])]);
        continue;
      }
      const v1x = pPrev[0] - pCur[0], v1y = pPrev[1] - pCur[1];
      const v2x = pNext[0] - pCur[0], v2y = pNext[1] - pCur[1];
      const l1 = Math.hypot(v1x, v1y), l2 = Math.hypot(v2x, v2y);
      if (l1 < 20 || l2 < 20) {
        newArcs.push(null);
        newPts.push([round1(pCur[0]), round1(pCur[1])]);
        continue;
      }
      const u1x = v1x / l1, u1y = v1y / l1;
      const u2x = v2x / l2, u2y = v2y / l2;
      const dot = clamp(u1x * u2x + u1y * u2y, -1, 1);
      const interiorAng = Math.acos(dot); // angle between rays (0..pi)
      if (interiorAng < 0.15 || interiorAng > PI - 0.10) {
        newArcs.push(null);
        newPts.push([round1(pCur[0]), round1(pCur[1])]);
        continue;
      }
      const halfAng = 0.5 * interiorAng;
      const tanHalf = Math.tan(halfAng);
      const maxTrim = 0.44 * Math.min(l1, l2);
      const trimDist = Math.min(rReq / Math.max(1e-4, tanHalf), maxTrim);
      if (trimDist < 8) {
        newArcs.push(null);
        newPts.push([round1(pCur[0]), round1(pCur[1])]);
        continue;
      }
      const t1 = [round1(pCur[0] + u1x * trimDist), round1(pCur[1] + u1y * trimDist)];
      const t2 = [round1(pCur[0] + u2x * trimDist), round1(pCur[1] + u2y * trimDist)];
      // Turn direction from incoming (-u1) to outgoing (u2): cross = (-u1) x u2
      const turnCross = (-u1x) * u2y - (-u1y) * u2x;
      const sweep = PI - interiorAng; // exterior turn angle (> 0)
      const bulge = (turnCross >= 0 ? 1 : -1) * Math.tan(sweep / 4);
      newArcs.push(null); // straight segment up to T1
      newPts.push(t1);
      newArcs.push({ bulge: round1(bulge * 1000) / 1000 }); // circular fillet arc T1 -> T2
      newPts.push(t2);
      filletedCount += 1;
    }
    newArcs.push(arcsIn[n - 2] ? { ...arcsIn[n - 2] } : null);
    newPts.push([round1(ptsUV[n - 1][0]), round1(ptsUV[n - 1][1])]);
    return { ptsUV: newPts, segArcs: newArcs, filletedCount };
  }

  /** Parse AutoCAD-style PLINE command input (`@1200<45`, `@500,0`, `250,400`, `A`/`ARC`, `L`/`LINE`, `CIR 300`, `R 250`, `F 80`, `C`, `U`) (K-95 + K-96)! */
  function parseAutoCadPlineInput(rawStr, lastPtOrArr) {
    let s = String(rawStr || "").trim().toUpperCase();
    if (!s) return null;
    if (s === "C" || s === "CLOSE") return { action: "close" };
    if (s === "U" || s === "UNDO") return { action: "undo" };
    if (s === "A" || s === "ARC") return { action: "mode_arc" };
    if (s === "L" || s === "LINE") return { action: "mode_line" };

    // Circle: CIR 300 | CIRCLE 300 | CIR 0,500,300
    const mCir3 = s.match(/^(?:CIR|CIRCLE)\s+([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)$/);
    if (mCir3) {
      return { action: "circle", cu: round1(Number(mCir3[1])), cv: round1(Number(mCir3[2])), radius: Math.max(25, Number(mCir3[3])) };
    }
    const mCir1 = s.match(/^(?:CIR|CIRCLE)\s+R?\s*([+-]?\d+(?:\.\d+)?)$/);
    if (mCir1) {
      return { action: "circle", radius: Math.max(25, Number(mCir1[1])) };
    }
    // Fillet: F 80 | FILLET 80
    const mFil = s.match(/^(?:F|FILLET)\s+R?\s*([+-]?\d+(?:\.\d+)?)$/);
    if (mFil) {
      return { action: "fillet", radius: Math.max(10, Number(mFil[1])) };
    }
    // Arc Radius: R 250 | RAD 250
    const mRad = s.match(/^(?:R|RAD|RADIUS)\s+([+-]?\d+(?:\.\d+)?)$/);
    if (mRad) {
      return { action: "set_arc_r", radius: Math.max(0, Number(mRad[1])) };
    }

    // Optional inline `A ` / `ARC ` prefix for one-shot curved segment (e.g. `A @800<45` or `A 400,300`)!
    let forceArc = false;
    const mInlineArc = s.match(/^(?:A|ARC)\s+(.+)$/);
    if (mInlineArc) {
      forceArc = true;
      s = mInlineArc[1].trim();
    }

    let base = [0, 0];
    if (Array.isArray(lastPtOrArr) && lastPtOrArr.length > 0) {
      if (Array.isArray(lastPtOrArr[0])) base = lastPtOrArr[lastPtOrArr.length - 1] || [0, 0];
      else if (typeof lastPtOrArr[0] === "number") base = lastPtOrArr;
    }
    // Relative polar: @len<deg (e.g. @1200<45 or @850<-90)
    const mPol = s.match(/^@\s*([+-]?\d+(?:\.\d+)?)\s*<\s*([+-]?\d+(?:\.\d+)?)$/);
    if (mPol) {
      const len = Number(mPol[1]);
      const rad = (Number(mPol[2]) * PI) / 180;
      const u = round1(base[0] + len * Math.cos(rad));
      const v = round1(base[1] + len * Math.sin(rad));
      return { action: "point", u, v, pt: [u, v], forceArc };
    }
    // Relative Cartesian: @du,dv
    const mRel = s.match(/^@\s*([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)$/);
    if (mRel) {
      const u = round1(base[0] + Number(mRel[1]));
      const v = round1(base[1] + Number(mRel[2]));
      return { action: "point", u, v, pt: [u, v], forceArc };
    }
    // Absolute Cartesian: u,v
    const mAbs = s.match(/^([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)$/);
    if (mAbs) {
      const u = round1(Number(mAbs[1]));
      const v = round1(Number(mAbs[2]));
      return { action: "point", u, v, pt: [u, v], forceArc };
    }
    return null;
  }

  /** Compute effective 3D placement depth (along plane normal axis) & vertical-Z rotation pivot `(px, py, pz)` (K-95)! */
  function getEffectivePlaceDepthMm(dState, planeSpec) {
    if (dState && dState.placeDepthMm != null && dState.placeDepthMm !== "" && isFinite(Number(dState.placeDepthMm))) {
      return round1(Number(dState.placeDepthMm));
    }
    return round1(Number(planeSpec.coordMm || 0));
  }

  function resolveRefPivotUV(ptsUV, dState, planeSpec) {
    const mode = (dState && dState.refPtMode) || "first";
    if (mode === "custom" && Array.isArray(dState.customRefUV) && dState.customRefUV.length >= 2) {
      return [round1(Number(dState.customRefUV[0])), round1(Number(dState.customRefUV[1]))];
    }
    if (mode === "origin") return [0, 0];
    if (Array.isArray(ptsUV) && ptsUV.length) {
      if (mode === "last") return [round1(ptsUV[ptsUV.length - 1][0]), round1(ptsUV[ptsUV.length - 1][1])];
      if (mode === "center") {
        const cu = ptsUV.reduce((s, q) => s + q[0], 0) / ptsUV.length;
        const cv = ptsUV.reduce((s, q) => s + q[1], 0) / ptsUV.length;
        return [round1(cu), round1(cv)];
      }
      return [round1(ptsUV[0][0]), round1(ptsUV[0][1])];
    }
    return [0, round1(0.5 * (planeSpec.bounds3.minZ + planeSpec.bounds3.maxZ))];
  }

  function transformBarPts3DWithDepthAndRotZ(ptsUV, planeSpec, dState) {
    const nPlace = getEffectivePlaceDepthMm(dState, planeSpec);
    const raw3D = (ptsUV || []).map(([u, v]) => uvTo3D(u, v, nPlace, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis));
    const deg = Number((dState && dState.rotZDeg) || 0);
    if (!isFinite(deg) || Math.abs(deg) < 0.05 || !raw3D.length) {
      return { pts3D: raw3D, pivotUV: resolveRefPivotUV(ptsUV, dState, planeSpec), nPlace };
    }
    const pivotUV = resolveRefPivotUV(ptsUV, dState, planeSpec);
    const pivot3D = uvTo3D(pivotUV[0], pivotUV[1], nPlace, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
    const rad = (deg * PI) / 180;
    const c = Math.cos(rad), s = Math.sin(rad);
    const [px, py] = pivot3D;
    // Pure vertical-axis (Z-axis) rotation around the chosen reference pivot `(px, py, pz)`!
    const pts3D = raw3D.map(([x, y, z]) => [
      round1(px + (x - px) * c - (y - py) * s),
      round1(py + (x - px) * s + (y - py) * c),
      round1(z),
    ]);
    return { pts3D, pivotUV, pivot3D, nPlace };
  }

  /** Cluster longitudinal dots by Girder Web / Deck / Zone so 1-click stirrup selection NEVER bridges empty air between girders (K-95)! */
  function clusterDotsBySubZone(cid, params, dots) {
    const out = [];
    const list = Array.isArray(dots) ? dots : [];
    if (!list.length) return out;
    if (cid === "tbeam_3g" || cid === "psci_girder") {
      const p = params || {};
      const W = Number(p.deckW || 8500), D = Number(p.girderD || 1600), st = Number(p.slabT || 225);
      const wb = Number(p.webB || 400), bulb = Number(p.bulbW || wb);
      const nG = Math.max(2, Math.round(Number(p.nGirders || 3)));
      const gXs = (Array.isArray(p.girderYmm) && p.girderYmm.length >= 2)
        ? p.girderYmm.map(Number).sort((a, b) => a - b)
        : (() => {
            const spG = p.girderSp ? Number(p.girderSp) : (W - 1600) / Math.max(1, nG - 1);
            return Array.from({ length: nG }, (_, i) => -0.5 * (nG - 1) * spG + i * spG);
          })();
      const halfBand = Math.max(0.55 * Math.max(wb, bulb) + 90, 260);
      const webTop = D - st + 40;
      gXs.forEach((gx, gi) => {
        const gDots = list.filter(d => Math.abs(d.u - gx) <= halfBand && d.v <= webTop);
        if (gDots.length >= 2) out.push({ id: `girder_${gi}`, label: `Girder ${gi + 1}`, gx, dots: gDots });
      });
      const deckDots = list.filter(d => d.v >= D - st - 20 && d.v <= D + 20);
      if (deckDots.length >= 2) out.push({ id: "deck_slab", label: "Deck Slab", gx: 0, dots: deckDots });
    }
    return out;
  }

  function applyEndHooksToLongitudinalBar3D(p0u, p0v, n0, n1, diaMm, hookCfg, planeSpec) {
    const base = [
      uvTo3D(p0u, p0v, n0, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis),
      uvTo3D(p0u, p0v, n1, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis),
    ];
    const cfg = hookCfg || {};
    const sHook = cfg.startHook || "none";
    const eHook = cfg.endHook || "none";
    if (sHook === "none" && eHook === "none") return base;

    const [cu, cv] = getConcreteCentroidUV(planeSpec);
    let iu = cu - p0u, iv = cv - p0v;
    const il = Math.hypot(iu, iv);
    if (il < 5) { iu = 0; iv = 1; } else { iu /= il; iv /= il; }
    if (cfg.hookFlip) { iu = -iu; iv = -iv; }
    // Work in the 2D plane `(nAxis, inwardDir)` so the exact same 90/135/180 hook math applies in 3D!
    const bar2D = [[n0, 0], [n1, 0]];
    const fakeSpec = { outlines: [[[n0, 0], [n1, 0], [n1, 500], [n0, 500]]] };
    const hooked2D = applyEndHooksToPolylineUV(bar2D, diaMm, { ...cfg, hookFlip: false }, fakeSpec);
    return hooked2D.map(([nVal, inOff]) => uvTo3D(p0u + iu * inOff, p0v + iv * inOff, nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis));
  }

  function inferBbsShapeCodeFromHooks(basePts, hookCfg, fallbackShape) {
    const cfg = hookCfg || {};
    const s = cfg.startHook || "none", e = cfg.endHook || "none";
    if (s === "none" && e === "none") return fallbackShape || "00 (Straight)";
    const isClosed = Array.isArray(basePts) && basePts.length >= 4 && Math.hypot(basePts[0][0] - basePts[basePts.length - 1][0], basePts[0][1] - basePts[basePts.length - 1][1]) < 10;
    if (isClosed) return "51 (135° Tie)";
    if ((s.startsWith("135_") || e.startsWith("135_")) && basePts && basePts.length === 2) return "31 (Crosstie)";
    if (s !== "none" && e !== "none") return "21 (U-Bar)";
    return "11 (L-Hook)";
  }

  // =========================================================================
  // 3D. SELECT-BARS AUTO-STIRRUP ENGINE (9 BRIDGE / IRC:112 STIRRUP TYPES!)
  // =========================================================================
  const AUTO_STIRRUP_KINDS = [
    { id: "closed_rect", label: "▢ Closed Rectangular Stirrup", minDots: 2, isClosed: true, defaultHook: "135_both_in" },
    { id: "closed_hull", label: "⬡ Polygonal / Hull Master Stirrup", minDots: 3, isClosed: true, defaultHook: "135_both_in" },
    { id: "diamond", label: "◇ Diamond Seismic Tie", minDots: 3, isClosed: true, defaultHook: "135_both_in" },
    { id: "octagonal", label: "🛑 Octagonal Confinement Tie", minDots: 4, isClosed: true, defaultHook: "135_both_in" },
    { id: "circular_hoop", label: "⭕ Circular Hoop / Spiral Ring", minDots: 3, isClosed: true, defaultHook: "135_both_in" },
    { id: "open_u", label: "⊔ Open U-Stirrup (Auto End Hooks)", minDots: 2, isClosed: false, defaultHook: "90_both_in" },
    { id: "inner_link", label: "▭ Inner Closed Link (2-Leg / Multi)", minDots: 2, isClosed: true, defaultHook: "135_both_in" },
    { id: "crosstie", label: "━ Single-Leg Crosstie (90°+135°)", minDots: 2, isClosed: false, defaultHook: "90_135" },
    { id: "hairpin_c", label: "⊂ Hairpin / C-Clip (180° Return)", minDots: 2, isClosed: false, defaultHook: "180_both_in" },
  ];

  function computeConvexHull2D(dots) {
    if (!dots || dots.length <= 2) return (dots || []).slice();
    const pts = dots.slice().sort((a, b) => (a.u !== b.u ? a.u - b.u : a.v - b.v));
    const cross = (o, a, b) => (a.u - o.u) * (b.v - o.v) - (a.v - o.v) * (b.u - o.u);
    const lower = [];
    for (const p of pts) {
      while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) lower.pop();
      lower.push(p);
    }
    const upper = [];
    for (let i = pts.length - 1; i >= 0; i--) {
      const p = pts[i];
      while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) upper.pop();
      upper.push(p);
    }
    lower.pop();
    upper.pop();
    return lower.concat(upper);
  }

  function rotateLoopToCorner(loopPts, cornerKey) {
    if (!loopPts || loopPts.length < 3) return loopPts || [];
    const cu = loopPts.reduce((s, q) => s + q[0], 0) / loopPts.length;
    const cv = loopPts.reduce((s, q) => s + q[1], 0) / loopPts.length;
    const scoreFn = {
      tr: q => (q[0] - cu) + (q[1] - cv),
      tl: q => -(q[0] - cu) + (q[1] - cv),
      br: q => (q[0] - cu) - (q[1] - cv),
      bl: q => -(q[0] - cu) - (q[1] - cv),
    }[cornerKey || "tr"] || (q => (q[0] - cu) + (q[1] - cv));
    let bestIdx = 0, bestVal = -Infinity;
    loopPts.forEach((q, i) => { const s = scoreFn(q); if (s > bestVal) { bestVal = s; bestIdx = i; } });
    const out = [];
    for (let k = 0; k < loopPts.length; k++) out.push(loopPts[(bestIdx + k) % loopPts.length]);
    out.push(out[0].slice());
    return out;
  }

  function offsetCCWHullOutward(hullDots, rStirrup, clearanceMm) {
    const n = hullDots.length;
    if (n < 3) return [];
    const edges = [];
    for (let i = 0; i < n; i++) {
      const a = hullDots[i], b = hullDots[(i + 1) % n];
      const dx = b.u - a.u, dy = b.v - a.v, len = Math.hypot(dx, dy);
      if (len < 2) continue;
      const off = Math.max(0.5 * Number(a.dia || 16), 0.5 * Number(b.dia || 16)) + rStirrup + clearanceMm;
      // Outward normal for CCW polygon = (+dy/len, -dx/len)
      const nx = dy / len, ny = -dx / len;
      edges.push({ p: [a.u + nx * off, a.v + ny * off], d: [dx / len, dy / len], nx, ny, a, off });
    }
    if (edges.length < 3) return [];
    const out = [];
    const m = edges.length;
    for (let i = 0; i < m; i++) {
      const ep = edges[(i - 1 + m) % m], ec = edges[i];
      const inter = intersectLines(ep.p, ep.d, ec.p, ec.d);
      const rCorner = 0.5 * Number(ec.a.dia || 16) + rStirrup + clearanceMm;
      if (inter && Math.hypot(inter[0] - ec.a.u, inter[1] - ec.a.v) <= rCorner * 2.15) {
        out.push([round1(inter[0]), round1(inter[1])]);
      } else {
        out.push([round1(ec.a.u + ep.nx * rCorner), round1(ec.a.v + ep.ny * rCorner)]);
        out.push([round1(ec.a.u + ec.nx * rCorner), round1(ec.a.v + ec.ny * rCorner)]);
      }
    }
    return out;
  }

  function buildWrapAround2Bars(dotA, dotB, rS, clr, isClosedLoop, startHook, endHook, diaMm, hookLenD, flipSide) {
    const rA = 0.5 * Number(dotA.dia || 16) + rS + clr;
    const rB = 0.5 * Number(dotB.dia || 16) + rS + clr;
    const dx = dotB.u - dotA.u, dy = dotB.v - dotA.v;
    const dist = Math.max(10, Math.hypot(dx, dy));
    const ex = dx / dist, ey = dy / dist;
    let nx = -ey, ny = ex;
    if (flipSide) { nx = -nx; ny = -ny; }

    if (isClosedLoop) {
      // Tight racetrack closed link wrapping tangentially around BOTH bars A & B, starting cleanly at outer apex of bar B!
      const pts = [];
      for (let k = 0; k <= 4; k++) {
        const a = (0.5 * PI * k) / 4; // around B top-outer: +e -> +n
        pts.push([round1(dotB.u + rB * (Math.cos(a) * ex + Math.sin(a) * nx)), round1(dotB.v + rB * (Math.cos(a) * ey + Math.sin(a) * ny))]);
      }
      for (let k = 0; k <= 4; k++) {
        const th = 0.5 * PI + (PI * k) / 4; // around A: +n -> -e -> -n
        pts.push([round1(dotA.u + rA * (Math.cos(th) * ex + Math.sin(th) * nx)), round1(dotA.v + rA * (Math.cos(th) * ey + Math.sin(th) * ny))]);
      }
      for (let k = 0; k <= 4; k++) {
        const a = -0.5 * PI + (0.5 * PI * k) / 4; // around B bottom: -n -> +e (closure apex!)
        pts.push([round1(dotB.u + rB * (Math.cos(a) * ex + Math.sin(a) * nx)), round1(dotB.v + rB * (Math.cos(a) * ey + Math.sin(a) * ny))]);
      }
      pts[pts.length - 1] = pts[0].slice();
      return pts;
    }

    // Authentic IRC:112 Crosstie wrapping tangentially around bar A (start) and bar B (end)!
    const d = Math.max(6, Number(diaMm || 10));
    const customD = Number(hookLenD || 0);
    const wrapArc = (ctr, R, outEx, outEy, sideNx, sideNy, hkType) => {
      const legPts = [];
      if (!hkType || hkType === "none") return [[round1(ctr.u + sideNx * R), round1(ctr.v + sideNy * R)]];
      const angMax = hkType.startsWith("180_") ? PI : (hkType.startsWith("135_") ? 0.75 * PI : 0.5 * PI);
      const steps = hkType.startsWith("180_") ? 5 : (hkType.startsWith("135_") ? 4 : 3);
      for (let k = 0; k <= steps; k++) {
        const th = (angMax * k) / steps;
        // Starts at +sideN (th=0), curves around +outE (th=pi/2) to -sideN (th=pi)
        const px = ctr.u + R * (Math.cos(th) * sideNx + Math.sin(th) * outEx);
        const py = ctr.v + R * (Math.cos(th) * sideNy + Math.sin(th) * outEy);
        legPts.push([round1(px), round1(py)]);
      }
      // Tangent unit direction at angle `angMax` (derivative of cos*sideN + sin*outE)
      const tx = -Math.sin(angMax) * sideNx + Math.cos(angMax) * outEx;
      const ty = -Math.sin(angMax) * sideNy + Math.cos(angMax) * outEy;
      const tailL = hkType.startsWith("180_")
        ? resolveHookLegMm(d, customD, 4, 65)
        : resolveHookLegMm(d, customD, hkType.startsWith("135_") ? 10 : 8, 75);
      const last = legPts[legPts.length - 1];
      legPts.push([round1(last[0] + tx * tailL), round1(last[1] + ty * tailL)]);
      return legPts;
    };

    const startWrap = wrapArc(dotA, rA, -ex, -ey, nx, ny, startHook || "90_in").reverse();
    const endWrap = wrapArc(dotB, rB, ex, ey, nx, ny, endHook || "135_in");
    return [...startWrap, ...endWrap];
  }

  function pairOppositeDots(selectedDots) {
    if (!selectedDots || selectedDots.length < 2) return [];
    const us = selectedDots.map(d => d.u), vs = selectedDots.map(d => d.v);
    const spanU = Math.max(...us) - Math.min(...us);
    const spanV = Math.max(...vs) - Math.min(...vs);
    const midU = 0.5 * (Math.max(...us) + Math.min(...us));
    const midV = 0.5 * (Math.max(...vs) + Math.min(...vs));
    const buildPairs = splitHoriz => {
      const mid = splitHoriz ? midU : midV;
      const sideA = selectedDots.filter(d => (splitHoriz ? d.u < mid - 1e-3 : d.v < mid - 1e-3)).sort((a, b) => (splitHoriz ? a.v - b.v : a.u - b.u));
      const sideB = selectedDots.filter(d => (splitHoriz ? d.u > mid + 1e-3 : d.v > mid + 1e-3)).sort((a, b) => (splitHoriz ? a.v - b.v : a.u - b.u));
      if (!sideA.length || !sideB.length) return [];
      const usedB = new Set();
      const pairs = [];
      for (const a of sideA) {
        let bestIdx = -1, bestDiff = Infinity;
        sideB.forEach((b, bi) => {
          if (usedB.has(bi)) return;
          const diff = splitHoriz ? Math.abs(b.v - a.v) : Math.abs(b.u - a.u);
          if (diff < bestDiff) { bestDiff = diff; bestIdx = bi; }
        });
        if (bestIdx >= 0) {
          usedB.add(bestIdx);
          pairs.push([a, sideB[bestIdx]]);
        }
      }
      return pairs;
    };
    // Pick split axis with MORE opposite pairs (tie-breaker: tie across shorter thickness, standard in bridge piers/walls!)
    const pU = buildPairs(true);
    const pV = buildPairs(false);
    if (pU.length !== pV.length) return pU.length > pV.length ? pU : pV;
    if (pU.length === 0) return [[selectedDots[0], selectedDots[selectedDots.length - 1]]];
    return spanU <= spanV ? pU : pV;
  }

  function buildAutoStirrupPtsUV(selectedDots, kind, stirrupDia, opts = {}) {
    const dots = Array.isArray(selectedDots) ? selectedDots : [];
    const kSpec = AUTO_STIRRUP_KINDS.find(k => k.id === kind) || AUTO_STIRRUP_KINDS[0];
    if (dots.length < kSpec.minDots) return null;

    const dia = Math.max(6, Number(stirrupDia || 10));
    const rS = 0.5 * dia;
    const clr = Math.max(0, Number(opts.clearanceMm || 0));
    const hookCorner = opts.hookCorner || "tr";
    const openSide = opts.openSide || "top";
    const hookCfg = {
      startHook: opts.startHook != null ? opts.startHook : (presetToHookEnds(kSpec.defaultHook)?.startHook || "135_in"),
      endHook: opts.endHook != null ? opts.endHook : (presetToHookEnds(kSpec.defaultHook)?.endHook || "135_in"),
      hookLenD: Number(opts.hookLenD || 0),
      hookFlip: Boolean(opts.hookFlip),
    };

    const radii = dots.map(d => 0.5 * Number(d.dia || 16) + rS + clr);
    const uMin = round1(Math.min(...dots.map((d, i) => d.u - radii[i])));
    const uMax = round1(Math.max(...dots.map((d, i) => d.u + radii[i])));
    const vMin = round1(Math.min(...dots.map((d, i) => d.v - radii[i])));
    const vMax = round1(Math.max(...dots.map((d, i) => d.v + radii[i])));
    const cu = dots.reduce((s, d) => s + d.u, 0) / dots.length;
    const cv = dots.reduce((s, d) => s + d.v, 0) / dots.length;

    let basePtsUV = [];
    let hookedPtsUV = null;
    let role = "tie";
    let shape = "51 (135° Tie)";
    let desc = kSpec.label.replace(/^[^\w]+/, "").trim();

    if (kind === "closed_rect" || (kind === "inner_link" && dots.length >= 3)) {
      const box = [[uMin, vMin], [uMax, vMin], [uMax, vMax], [uMin, vMax]];
      basePtsUV = rotateLoopToCorner(box, hookCorner);
      role = kind === "inner_link" ? "diamond_tie" : "tie";
    } else if (kind === "inner_link" && dots.length === 2) {
      basePtsUV = buildWrapAround2Bars(dots[0], dots[1], rS, clr, true, hookCfg.startHook, hookCfg.endHook, dia, hookCfg.hookLenD, hookCfg.hookFlip);
      role = "diamond_tie";
    } else if (kind === "closed_hull") {
      const hull = computeConvexHull2D(dots);
      if (hull.length >= 3) {
        const offPoly = offsetCCWHullOutward(hull, rS, clr);
        basePtsUV = rotateLoopToCorner(offPoly, hookCorner);
      } else {
        basePtsUV = rotateLoopToCorner([[uMin, vMin], [uMax, vMin], [uMax, vMax], [uMin, vMax]], hookCorner);
      }
      role = "tie";
    } else if (kind === "diamond") {
      let chosen = dots.slice();
      if (dots.length > 4) {
        const top = dots.reduce((b, d) => (d.v > b.v ? d : b), dots[0]);
        const bot = dots.reduce((b, d) => (d.v < b.v ? d : b), dots[0]);
        const lft = dots.reduce((b, d) => (d.u < b.u ? d : b), dots[0]);
        const rgt = dots.reduce((b, d) => (d.u > b.u ? d : b), dots[0]);
        chosen = [];
        [rgt, top, lft, bot].forEach(c => { if (!chosen.some(x => Math.hypot(x.u - c.u, x.v - c.v) < 5)) chosen.push(c); });
      }
      chosen.sort((a, b) => Math.atan2(a.v - cv, a.u - cu) - Math.atan2(b.v - cv, b.u - cu));
      const offPoly = chosen.length >= 3 ? offsetCCWHullOutward(chosen, rS, clr) : [[uMin, vMin], [uMax, vMin], [uMax, vMax], [uMin, vMax]];
      basePtsUV = rotateLoopToCorner(offPoly, hookCorner);
      role = "diamond_tie";
    } else if (kind === "octagonal") {
      const dirs = Array.from({ length: 8 }, (_, k) => [Math.cos((k * PI) / 4), Math.sin((k * PI) / 4)]);
      const planes = dirs.map(([nx, ny]) => {
        let h = -Infinity;
        dots.forEach((d, i) => { const v = d.u * nx + d.v * ny + radii[i]; if (v > h) h = v; });
        return { p: [nx * h, ny * h], d: [-ny, nx] };
      });
      const oct = [];
      for (let k = 0; k < 8; k++) {
        const inter = intersectLines(planes[k].p, planes[k].d, planes[(k + 1) % 8].p, planes[(k + 1) % 8].d);
        if (inter && (!oct.length || Math.hypot(inter[0] - oct[oct.length - 1][0], inter[1] - oct[oct.length - 1][1]) > 10)) {
          oct.push([round1(inter[0]), round1(inter[1])]);
        }
      }
      basePtsUV = rotateLoopToCorner(oct.length >= 3 ? oct : [[uMin, vMin], [uMax, vMin], [uMax, vMax], [uMin, vMax]], hookCorner);
      role = "diamond_tie";
    } else if (kind === "circular_hoop") {
      const rHoop = round1(Math.max(...dots.map((d, i) => Math.hypot(d.u - cu, d.v - cv) + radii[i])));
      const startAng = ({ tr: 0.25 * PI, tl: 0.75 * PI, bl: 1.25 * PI, br: 1.75 * PI })[hookCorner] || 0.25 * PI;
      const segs = 28;
      for (let k = 0; k <= segs; k++) {
        const a = startAng + (2 * PI * k) / segs;
        basePtsUV.push([round1(cu + rHoop * Math.cos(a)), round1(cv + rHoop * Math.sin(a))]);
      }
      role = "tie";
    } else if (kind === "open_u") {
      if (openSide === "bot") basePtsUV = [[uMin, vMin], [uMin, vMax], [uMax, vMax], [uMax, vMin]];
      else if (openSide === "left") basePtsUV = [[uMin, vMax], [uMax, vMax], [uMax, vMin], [uMin, vMin]];
      else if (openSide === "right") basePtsUV = [[uMax, vMax], [uMin, vMax], [uMin, vMin], [uMax, vMin]];
      else basePtsUV = [[uMin, vMax], [uMin, vMin], [uMax, vMin], [uMax, vMax]]; // open top
      role = "tie";
      shape = "21 (U-Bar)";
    } else if (kind === "crosstie") {
      let a = dots[0], b = dots[dots.length - 1];
      if (dots.length > 2) {
        let maxD = -1;
        for (let i = 0; i < dots.length; i++) {
          for (let j = i + 1; j < dots.length; j++) {
            const dd = Math.hypot(dots[j].u - dots[i].u, dots[j].v - dots[i].v);
            if (dd > maxD) { maxD = dd; a = dots[i]; b = dots[j]; }
          }
        }
      }
      hookedPtsUV = buildWrapAround2Bars(a, b, rS, clr, false, hookCfg.startHook, hookCfg.endHook, dia, hookCfg.hookLenD, hookCfg.hookFlip);
      basePtsUV = [[round1(a.u), round1(a.v)], [round1(b.u), round1(b.v)]];
      role = "tie";
      shape = "31 (Crosstie)";
    } else if (kind === "hairpin_c") {
      if (openSide === "right") basePtsUV = [[uMax, vMax], [uMin, vMax], [uMin, vMin], [uMax, vMin]];
      else if (openSide === "top") basePtsUV = [[uMin, vMax], [uMin, vMin], [uMax, vMin], [uMax, vMax]];
      else if (openSide === "bot") basePtsUV = [[uMin, vMin], [uMin, vMax], [uMax, vMax], [uMax, vMin]];
      else basePtsUV = [[uMin, vMax], [uMax, vMax], [uMax, vMin], [uMin, vMin]];
      role = "tie";
      shape = "21 (U-Bar)";
    }

    if (!hookedPtsUV) {
      hookedPtsUV = applyEndHooksToPolylineUV(basePtsUV, dia, hookCfg, opts.planeSpec);
      shape = inferBbsShapeCodeFromHooks(basePtsUV, hookCfg, shape);
    }

    return {
      basePtsUV,
      hookedPtsUV,
      shape,
      role,
      desc: `${desc} (${dots.length} bars)`,
      isClosed: kSpec.isClosed,
      hookCfg,
    };
  }

  // =========================================================================
  // 4. DESIGNER STATE & SPRAY GROUP BUILDER (100% PYTHON <-> JS PARITY!)
  // =========================================================================
  function createInitialState(compId, coverMm) {
    const cov = Math.max(25, Number(coverMm || 45));
    return {
      compId: compId || "solid_slab",
      plane: "secA",         // "secA" | "detailCB" | "elevation" | "plan"
      tool: "sketch",        // "select" | "sketch" | "point" | "stirrup_auto" | "array_path" | "erase"
      autoCover: true,
      tangentSnap: true,     // Smart Bidirectional Tangent Snap (Dots <-> Lines!)
      ortho: false,
      gridMm: 25,
      coverOverrideMm: cov,
      stirrupClearanceMm: 0,
      zoneId: "",

      // Active Draft Bar / Dot
      draftPtsUV: [],        // Shape base vertices OR Dot coordinates (1-by-1 or 2-point row!)
      draftSegArcs: [],      // Per-segment AutoCAD bulge objects aligned with draftPtsUV[i]->[i+1]: null | { bulge } (K-96!)
      draftMode: "shape",    // "shape" | "point"
      dotMode: "click",      // "click" | "row_2click" | "horiz_row" | "vert_col" | "circle" | "rect" | "arc" | "polyline" | "ring"
      draftMark: "U1",
      draftDesc: "Custom Mouse-Sketched Bar",
      draftDia: 16,
      draftAltDia: 0,
      draftShape: "21 (U-Bar)",
      draftRole: "main",
      draftColor: "#ec4899",
      mirrorX: false,

      // Universal Hook-Shape / Automatic End Bends (IRC:112 / IS:2502)
      hookPreset: "none",    // "none"|"90_both_in"|"90_both_out"|"90_z"|"135_both_in"|"135_both_out"|"180_both_in"|"180_both_out"|"90_135"|"custom"
      startHook: "none",     // "none"|"90_in"|"90_out"|"135_in"|"135_out"|"180_in"|"180_out"
      endHook: "none",
      hookLenD: 0,           // 0 = Auto IRC/IS code length, or explicit multiplier (e.g. 8, 10, 12)
      hookFlip: false,       // Flip inward <-> outward bend orientation

      // Select-Bars Auto-Stirrup Builder State
      selectedBarDots: [],           // [{ id, u, v, dia, mark, color, role }]
      autoStirrupKind: "closed_rect",// 9 kinds in AUTO_STIRRUP_KINDS
      autoStirrupDia: 10,
      autoStirrupHookPreset: "135_both_in",
      autoStirrupStartHook: "135_in",
      autoStirrupEndHook: "135_in",
      autoStirrupCorner: "tr",       // "tr" | "tl" | "br" | "bl"
      autoStirrupOpenSide: "top",    // "top" | "bot" | "left" | "right"
      autoStirrupClrMm: 0,           // 0 = exact mathematical tangent r_dot + r_stirrup
      repeatAllGirders: false,       // 1-click repeat stirrup in all multi-girder webs (K-95)
      marqueeBoxUV: null,            // { u0, v0, u1, v1 } while drag-selecting dots

      // AutoCAD-Style Polyline Placement Depth, Vertical-Axis (Z) Rotation & Reference Pivot (K-95)
      showAll3DBars: true,           // Always show off-plane 3D bars cleanly in 2D (ZERO 3D/2D sync gap!)
      slicePosRatio: 0.50,           // Live cut-plane slider along normal axis (0.02..0.98)
      placeDepthMm: null,            // null = active plane depth, or explicit numeric mm along normal axis
      rotZDeg: 0,                    // Rotation angle around vertical Z-axis (-180..+180 deg)
      refPtMode: "first",            // "first" | "center" | "last" | "origin" | "custom"
      customRefUV: null,             // [u_mm, v_mm] custom pivot picked on canvas or typed
      pickingRefPt: false,           // Canvas click mode to pick custom rotation/placement reference point
      plineCmdInput: "",             // AutoCAD PLINE command input (`@1200<45`, `@500,0`, `A`/`ARC`, `L`/`LINE`, `CIR 300`, `F 80`, `C`)
      plineSegLenMm: 500,            // Direct segment length (mm)
      plineSegAngDeg: 0,             // Direct segment angle (deg)
      plineSegMode: "line",          // "line" | "arc" (AutoCAD PLINE Line / Arc segment toggle — K-96!)
      plineArcRadiusMm: 0,           // 0 = Auto tangent/90° curve, or explicit circular Arc Radius R (mm)
      plineArcFlip: false,           // Flip arc sweep CW <-> CCW
      plineFilletRadMm: 80,          // Corner Fillet / Bend Radius R (mm) for AutoCAD FILLET
      plineCircleRadMm: 250,         // Circle Radius R (mm) for 1-click AutoCAD CIRCLE rebar
      dragArcHandleIdx: -1,          // Active dragged Mid-Arc Bulge Handle index (-1 when idle)

      // Complete Array Path & End-Spacing Setup (Linear + Editable Circle / Rect / Arc / Polyline!)
      arrayKind: "linear",   // "linear" | "ring" | "perimeter_rect" | "helix" | "single" | "points" | "circle_abs" | "polyline_path"
      arrayAxis: "perp",     // "perp" | "x" | "y" | "z" | "custom"
      shapePathMode: "auto", // "auto" | "circle" | "rect" | "arc" | "polyline"
      customPathUV: [],      // [[u0,v0], [u1,v1]] when arrayAxis === "custom"
      pathCircleUV: null,    // { cu, cv, r, rimAngDeg }
      pathRectUV: null,      // [[u0,v0],[u1,v0],[u1,v1],[u0,v1]] (4 editable corners!)
      pathArcUV: [],         // [[u0,v0],[um,vm],[u1,v1]] (3 editable circumcircle points!)
      pathPolyUV: [],        // [[u0,v0],[u1,v1],...] (editable multi-point polyline / L / U path!)
      pathClosed: false,     // Closed loop toggle for custom polyline
      rotateAlongPath: false,// Optional radial rotation for shapes along circle/arc
      zonePreset: "full",    // "full" | "start_end" | "mid" | "far_end" | "custom"
      startOffsetMm: cov,    // End Cover / Start Offset from face
      endOffsetMm: cov,      // Far End Cover / End Offset from face
      rowStartInsetMm: 0,    // Optional inset for 2-click / clipped dot rows
      rowEndInsetMm: 0,
      gapMode: "gap",        // "gap" | "count" | "zoned_gap" | "single"
      gapMm: 150,
      count: 6,
      endGapMm: 100,
      midGapMm: 175,
      endZoneRatio: 0.25,

      // Toggleable Live Transparent 3D View inside Full-Screen Designer (K-85 — OFF by default in createInitialState; UI launcher defaults to 2D+3D Split per K-97!)
      show3dPreview: false,
      viewLayout: "2d",      // "2d" | "split" | "3d" (K-97)
      splitDir: "lr",        // "lr" (Left/Right) | "tb" (Top/Bottom) (K-97)
      cadTheme: "light",     // "light" (White Print) | "dark" (AutoCAD Dark) (K-97)
      inspectorTab: "setup", // "setup" | "hooks" | "bars" (K-97 clean docked inspector)
      show3dPaths: false,    // Highlight Master Bar + Array Path inside 3D pane
      saveTplName: "",       // Inline template save name
      saveTplDefault: true,  // Star as Default on inline save
      _userSetLayout: false, // Tracks whether user explicitly switched 2D/Split/3D
      preview3dOpacity: 0.22,

      // Selection / Drag / Full-Screen Zoom, Pan & Toast
      selectedTarget: null,  // { source: "layer"|"custom", idx, mark }
      hoveredTarget: null,
      dragVertexIdx: -1,
      dragPathHandle: null,  // { type: "circle_center"|"circle_rim"|"rect_pt"|"arc_pt"|"poly_pt"|"line_pt", idx }
      hoverCursorUV: null,
      hoverSnapTag: "",
      hoverSnapMeta: null,   // Visual tangent snap guide info!
      zoom: 1,
      panU: 0,
      panV: 0,
      isPanning: false,
      panStartClient: null,
      panStartUV: null,
      toastText: "",
      toastAt: 0,
    };
  }

  function nextCustomMark(studioState) {
    const used = new Set([
      ...(studioState.layers || []).map(l => String(l.mark || "").toUpperCase()),
      ...(studioState.customSprayGroups || []).map(g => String(g.mark || "").toUpperCase()),
    ]);
    for (let i = 1; i < 99; i++) {
      const m = `U${i}`;
      if (!used.has(m)) return m;
    }
    return `U${Math.floor(Math.random() * 90 + 10)}`;
  }

  function computeArrayStartEnd3D(dState, planeSpec) {
    const b = planeSpec.bounds3;
    const cov = Math.max(20, Number(dState.coverOverrideMm || 45));
    let axis = dState.arrayAxis;
    if (axis === "perp") axis = planeSpec.nAxis === 0 ? "x" : (planeSpec.nAxis === 1 ? "y" : "z");

    if (axis === "custom" && dState.customPathUV.length >= 2) {
      const p0 = uvTo3D(dState.customPathUV[0][0], dState.customPathUV[0][1], planeSpec.coordMm, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
      const p1 = uvTo3D(dState.customPathUV[1][0], dState.customPathUV[1][1], planeSpec.coordMm, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
      return { start: p0, end: p1, rawLenMm: Math.hypot(p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]) };
    }

    const lo = axis === "x" ? b.minX : (axis === "y" ? b.minY : b.minZ);
    const hi = axis === "x" ? b.maxX : (axis === "y" ? b.maxY : b.maxZ);
    const span = Math.max(100, hi - lo);
    let sOff = Math.max(0, Number(dState.startOffsetMm != null ? dState.startOffsetMm : cov));
    let eOff = Math.max(0, Number(dState.endOffsetMm != null ? dState.endOffsetMm : cov));
    if (dState.zonePreset === "full") {
      sOff = Math.max(cov, sOff);
      eOff = Math.max(cov, eOff);
    } else if (dState.zonePreset === "start_end") {
      sOff = cov; eOff = Math.round(span * 0.72);
    } else if (dState.zonePreset === "mid") {
      sOff = Math.round(span * 0.20); eOff = Math.round(span * 0.20);
    } else if (dState.zonePreset === "far_end") {
      sOff = Math.round(span * 0.72); eOff = cov;
    }

    const aLo = Math.min(hi - 20, lo + sOff);
    const aHi = Math.max(aLo + 20, hi - eOff);
    const ref3 = dState.draftPtsUV.length
      ? uvTo3D(
          dState.draftPtsUV.reduce((s, q) => s + q[0], 0) / dState.draftPtsUV.length,
          dState.draftPtsUV.reduce((s, q) => s + q[1], 0) / dState.draftPtsUV.length,
          planeSpec.coordMm, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis
        )
      : [0, 0, 0.5 * (b.minZ + b.maxZ)];

    const start = ref3.slice(), end = ref3.slice();
    const axIdx = axis === "x" ? 0 : (axis === "y" ? 1 : 2);
    start[axIdx] = round1(aLo);
    end[axIdx] = round1(aHi);
    return { start, end, rawLenMm: Math.abs(aHi - aLo) };
  }

  function buildEditableShapeArrayPathSpec(pathShape, dState, planeSpec, nVal, sOffAp, eOffAp, isPointMode) {
    if (pathShape === "circle" && dState.pathCircleUV && isFinite(dState.pathCircleUV.r)) {
      const c = dState.pathCircleUV;
      const ctr3 = uvTo3D(c.cu, c.cv, nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
      return {
        coord_mode: "mm_abs",
        kind: "circle_abs",
        sub_domain: "full",
        start: ctr3,
        end: ctr3,
        center: ctr3,
        radius_mm: Math.max(20, round1(c.r)),
        u_axis: planeSpec.uAxis,
        v_axis: planeSpec.vAxis,
        start_deg: round1(c.rimAngDeg || 0),
        end_deg: round1((c.rimAngDeg || 0) + 360),
        closed: true,
        start_offset_mm: 0,
        end_offset_mm: 0,
        rotate_with_path: !isPointMode && Boolean(dState.rotateAlongPath),
      };
    }
    if (pathShape === "rect" && Array.isArray(dState.pathRectUV) && dState.pathRectUV.length >= 3) {
      const pts3 = dState.pathRectUV.map(([u, v]) => uvTo3D(u, v, nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis));
      return {
        coord_mode: "mm_abs",
        kind: "polyline_path",
        sub_domain: "full",
        start: pts3[0],
        end: pts3[pts3.length - 1],
        points: pts3,
        closed: true,
        start_offset_mm: 0,
        end_offset_mm: 0,
        rotate_with_path: false,
      };
    }
    if (pathShape === "arc" && Array.isArray(dState.pathArcUV) && dState.pathArcUV.length >= 3) {
      const arc = solveCircumcircleArc(dState.pathArcUV[0], dState.pathArcUV[1], dState.pathArcUV[2]);
      if (arc) {
        const ctr3 = uvTo3D(arc.cu, arc.cv, nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
        return {
          coord_mode: "mm_abs",
          kind: "circle_abs",
          sub_domain: "full",
          start: uvTo3D(dState.pathArcUV[0][0], dState.pathArcUV[0][1], nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis),
          end: uvTo3D(dState.pathArcUV[2][0], dState.pathArcUV[2][1], nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis),
          center: ctr3,
          radius_mm: Math.max(20, arc.r),
          u_axis: planeSpec.uAxis,
          v_axis: planeSpec.vAxis,
          start_deg: arc.startDeg,
          end_deg: arc.endDeg,
          closed: false,
          start_offset_mm: 0,
          end_offset_mm: 0,
          rotate_with_path: !isPointMode && Boolean(dState.rotateAlongPath),
        };
      }
      // Collinear fallback -> smooth polyline through the 3 points!
      const pts3 = dState.pathArcUV.map(([u, v]) => uvTo3D(u, v, nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis));
      return {
        coord_mode: "mm_abs",
        kind: "polyline_path",
        sub_domain: "full",
        start: pts3[0],
        end: pts3[pts3.length - 1],
        points: pts3,
        closed: false,
        start_offset_mm: sOffAp,
        end_offset_mm: eOffAp,
        rotate_with_path: false,
      };
    }
    if (pathShape === "polyline" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length >= 2) {
      const pts3 = dState.pathPolyUV.map(([u, v]) => uvTo3D(u, v, nVal, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis));
      return {
        coord_mode: "mm_abs",
        kind: "polyline_path",
        sub_domain: "full",
        start: pts3[0],
        end: pts3[pts3.length - 1],
        points: pts3,
        closed: Boolean(dState.pathClosed),
        start_offset_mm: dState.pathClosed ? 0 : sOffAp,
        end_offset_mm: dState.pathClosed ? 0 : eOffAp,
        rotate_with_path: false,
      };
    }
    return null;
  }

  function cloneEditablePathMeta(dState) {
    return {
      shapePathMode: dState.shapePathMode || "auto",
      pathCircleUV: dState.pathCircleUV ? { ...dState.pathCircleUV } : null,
      pathRectUV: Array.isArray(dState.pathRectUV) ? dState.pathRectUV.map(q => [q[0], q[1]]) : null,
      pathArcUV: Array.isArray(dState.pathArcUV) ? dState.pathArcUV.map(q => [q[0], q[1]]) : [],
      pathPolyUV: Array.isArray(dState.pathPolyUV) ? dState.pathPolyUV.map(q => [q[0], q[1]]) : [],
      pathClosed: Boolean(dState.pathClosed),
      rotateAlongPath: Boolean(dState.rotateAlongPath),
    };
  }

  function cloneHookMeta(dState) {
    return {
      hookPreset: dState.hookPreset || "none",
      startHook: dState.startHook || "none",
      endHook: dState.endHook || "none",
      hookLenD: Number(dState.hookLenD || 0),
      hookFlip: Boolean(dState.hookFlip),
    };
  }

  function buildSprayGroupFromAutoStirrup(dState, planeSpec, studioState, overrideDots = null, overrideMark = null) {
    const dots = overrideDots || dState.selectedBarDots || [];
    const kind = dState.autoStirrupKind || "closed_rect";
    const dia = Math.max(6, Number(dState.autoStirrupDia || 10));
    const hookCfg = {
      startHook: dState.autoStirrupStartHook || "135_in",
      endHook: dState.autoStirrupEndHook || "135_in",
      hookLenD: Number(dState.hookLenD || 0),
      hookFlip: Boolean(dState.hookFlip),
    };
    const built = buildAutoStirrupPtsUV(dots, kind, dia, {
      ...hookCfg,
      hookCorner: dState.autoStirrupCorner || "tr",
      openSide: dState.autoStirrupOpenSide || "top",
      clearanceMm: Number(dState.autoStirrupClrMm || 0),
      planeSpec,
    });
    if (!built || !built.hookedPtsUV || built.hookedPtsUV.length < 2) return null;

    const barPts3D = built.hookedPtsUV.map(([u, v]) => uvTo3D(u, v, planeSpec.coordMm, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis));
    const gMode = dState.gapMode === "single" ? "count" : (dState.gapMode || "gap");
    const apKind = dState.gapMode === "single" ? "single" : (dState.arrayKind === "helix" && kind === "circular_hoop" ? "helix" : "linear");
    const tmpState = { ...dState, draftPtsUV: built.basePtsUV, arrayAxis: apKind === "helix" ? "z" : "perp" };
    const apData = computeArrayStartEnd3D(tmpState, planeSpec);
    const blCoordMode = apKind === "helix" ? "mm" : "mm_abs";

    return {
      id: `MOUSE_${Date.now().toString(36).toUpperCase()}_${Math.floor(Math.random() * 999)}`,
      mark: String(overrideMark || dState.draftMark || nextCustomMark(studioState)).trim().slice(0, 8) || "U1",
      role: built.role || "tie",
      desc: String(built.desc || "Auto-Placed Stirrup").trim().slice(0, 72),
      dia_mm: dia,
      alt_dia_mm: 0,
      shape: built.shape || "51 (135° Tie)",
      color: dState.draftColor || "#10b981",
      visible: true,
      mirror_x: Boolean(dState.mirrorX),
      bar_line: { coord_mode: blCoordMode, sub_domain: "full", points: barPts3D },
      array_path: {
        coord_mode: blCoordMode,
        kind: apKind,
        sub_domain: "full",
        start: apData.start,
        end: apData.end,
        start_offset_mm: 0,
        end_offset_mm: 0,
        rotate_with_path: false,
      },
      gap: {
        mode: gMode,
        gap_mm: clamp(Math.round(Number(dState.gapMm || 150)), 40, 600),
        end_gap_mm: clamp(Math.round(Number(dState.endGapMm || 100)), 40, 450),
        mid_gap_mm: clamp(Math.round(Number(dState.midGapMm || 175)), 40, 600),
        end_zone_ratio: clamp(Number(dState.endZoneRatio || 0.25), 0.10, 0.42),
        count: dState.gapMode === "single" ? 1 : clamp(Math.round(Number(dState.count || 6)), 1, 160),
      },
      _mouseMeta: {
        plane: dState.plane,
        draftMode: "shape",
        draftPtsUV: built.basePtsUV.map(q => [q[0], q[1]]),
        arrayAxis: "perp",
        zonePreset: dState.zonePreset,
        startOffsetMm: dState.startOffsetMm,
        endOffsetMm: dState.endOffsetMm,
        customPathUV: [],
        autoStirrupKind: kind,
        hooks: kind === "crosstie"
          ? { hookPreset: "none", startHook: "none", endHook: "none", hookLenD: 0, hookFlip: false }
          : { hookPreset: inferHookPreset(hookCfg.startHook, hookCfg.endHook), ...hookCfg },
        ...cloneEditablePathMeta(dState),
      },
    };
  }

  function buildAllCrosstiePairGroups(dState, planeSpec, studioState) {
    const pairs = pairOppositeDots(dState.selectedBarDots || []);
    const out = [];
    const used = new Set([
      ...(studioState.layers || []).map(l => String(l.mark || "").toUpperCase()),
      ...(studioState.customSprayGroups || []).map(g => String(g.mark || "").toUpperCase()),
    ]);
    const allocMark = () => {
      for (let i = 1; i < 99; i++) {
        const m = `U${i}`;
        if (!used.has(m)) { used.add(m); return m; }
      }
      return `U${Math.floor(Math.random() * 90 + 10)}`;
    };
    pairs.forEach(pair => {
      const sg = buildSprayGroupFromAutoStirrup(dState, planeSpec, studioState, pair, allocMark());
      if (sg) out.push(sg);
    });
    return out;
  }

  function buildSprayGroupFromDraft(dState, planeSpec, studioState) {
    if (dState.tool === "stirrup_auto") {
      return buildSprayGroupFromAutoStirrup(dState, planeSpec, studioState);
    }

    const cov = Math.max(20, Number(dState.coverOverrideMm || studioState.cover || 45));
    const dia = Number(dState.draftDia || 16);
    const effCov = cov + Number(dState.stirrupClearanceMm || 0) + 0.5 * dia;
    const isPointMode = dState.draftMode === "point";
    const hookCfg = cloneHookMeta(dState);

    if (isPointMode) {
      const dm = dState.dotMode || "click";
      const isShapePathDot = ["circle", "rect", "arc", "polyline"].includes(dm);
      if (!isShapePathDot && (!dState.draftPtsUV || dState.draftPtsUV.length < 1)) return null;
      if (dm === "row_2click" && (!dState.draftPtsUV || dState.draftPtsUV.length < 2)) return null;

      const sEndCov = Math.max(cov, Number(dState.startOffsetMm != null ? dState.startOffsetMm : cov));
      const eEndCov = Math.max(cov, Number(dState.endOffsetMm != null ? dState.endOffsetMm : cov));
      const n0 = Math.min(planeSpec.nMax - 20, planeSpec.nMin + sEndCov);
      const n1 = Math.max(n0 + 40, planeSpec.nMax - eEndCov);
      const nMid = round1(0.5 * (n0 + n1));

      // Anchor point for base longitudinal bar
      let p0u = 0, p0v = 0;
      if (dState.draftPtsUV && dState.draftPtsUV.length >= 1) {
        [p0u, p0v] = dState.draftPtsUV[0];
      } else if (dm === "circle" && dState.pathCircleUV) {
        p0u = round1(dState.pathCircleUV.cu + dState.pathCircleUV.r);
        p0v = dState.pathCircleUV.cv;
      } else if (dm === "rect" && Array.isArray(dState.pathRectUV) && dState.pathRectUV.length) {
        [p0u, p0v] = dState.pathRectUV[0];
      } else if (dm === "arc" && Array.isArray(dState.pathArcUV) && dState.pathArcUV.length) {
        [p0u, p0v] = dState.pathArcUV[0];
      } else if (dm === "polyline" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length) {
        [p0u, p0v] = dState.pathPolyUV[0];
      } else {
        return null;
      }

      const barPts3D = applyEndHooksToLongitudinalBar3D(p0u, p0v, n0, n1, dia, hookCfg, planeSpec);
      const hasDotHooks = hookCfg.startHook !== "none" || hookCfg.endHook !== "none";

      let arrayPathObj = null;
      let coordMode = "mm_abs";
      let gMode = dState.gapMode === "single" ? "count" : (dState.gapMode || "gap");

      if (isShapePathDot) {
        arrayPathObj = buildEditableShapeArrayPathSpec(
          dm, dState, planeSpec, nMid,
          Math.max(0, Number(dState.rowStartInsetMm || 0)),
          Math.max(0, Number(dState.rowEndInsetMm || 0)),
          true
        );
        if (!arrayPathObj) return null;
      } else {
        let effKind = "points";
        let effStart = uvTo3D(p0u, p0v, nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
        let effEnd = effStart.slice();
        let apPoints = null;
        let sOffAp = 0, eOffAp = 0;

        if (dm === "click") {
          effKind = "points";
          apPoints = dState.draftPtsUV.map(([u, v]) => uvTo3D(u, v, nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis));
          effStart = apPoints[0];
          effEnd = apPoints[apPoints.length - 1];
          gMode = "count";
        } else if (dm === "row_2click") {
          effKind = "linear";
          const [aU, aV] = dState.draftPtsUV[0];
          const [bU, bV] = dState.draftPtsUV[1];
          effStart = uvTo3D(aU, aV, nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
          effEnd = uvTo3D(bU, bV, nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
          sOffAp = Math.max(0, Number(dState.rowStartInsetMm || 0));
          eOffAp = Math.max(0, Number(dState.rowEndInsetMm || 0));
        } else if (dm === "horiz_row" || dm === "vert_col") {
          effKind = "linear";
          const isH = dm === "horiz_row";
          const seg = getConcreteCoverInterval(planeSpec, effCov, p0u, p0v, isH);
          if (seg && seg[1] - seg[0] >= 20) {
            effStart = isH
              ? uvTo3D(seg[0], p0v, nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis)
              : uvTo3D(p0u, seg[0], nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
            effEnd = isH
              ? uvTo3D(seg[1], p0v, nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis)
              : uvTo3D(p0u, seg[1], nMid, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis);
          } else {
            effKind = "points";
            apPoints = [effStart];
          }
          sOffAp = Math.max(0, Number(dState.rowStartInsetMm || 0));
          eOffAp = Math.max(0, Number(dState.rowEndInsetMm || 0));
        } else if (dm === "ring") {
          effKind = "ring";
          coordMode = "mm";
        }
        arrayPathObj = {
          coord_mode: coordMode,
          kind: effKind,
          sub_domain: "full",
          start: effStart,
          end: effEnd,
          points: apPoints,
          start_offset_mm: sOffAp,
          end_offset_mm: eOffAp,
          rotate_with_path: effKind === "ring",
        };
      }

      return {
        id: `MOUSE_${Date.now().toString(36).toUpperCase()}`,
        mark: String(dState.draftMark || nextCustomMark(studioState)).trim().slice(0, 8) || "U1",
        role: dState.draftRole || "main",
        desc: String(dState.draftDesc || "Longitudinal Bars (Dots)").trim().slice(0, 72),
        dia_mm: dia,
        alt_dia_mm: Number(dState.draftAltDia || 0),
        shape: hasDotHooks ? inferBbsShapeCodeFromHooks([[n0, 0], [n1, 0]], hookCfg, "21 (U-Bar)") : "00 (Straight)",
        color: dState.draftColor || "#ec4899",
        visible: true,
        mirror_x: Boolean(dState.mirrorX),
        bar_line: { coord_mode: coordMode, sub_domain: "full", points: barPts3D },
        array_path: arrayPathObj,
        gap: {
          mode: gMode,
          gap_mm: clamp(Math.round(Number(dState.gapMm || 150)), 40, 600),
          end_gap_mm: clamp(Math.round(Number(dState.endGapMm || 100)), 40, 450),
          mid_gap_mm: clamp(Math.round(Number(dState.midGapMm || 175)), 40, 600),
          end_zone_ratio: clamp(Number(dState.endZoneRatio || 0.25), 0.10, 0.42),
          count: dm === "click" ? Math.max(1, dState.draftPtsUV.length) : clamp(Math.round(Number(dState.count || 6)), 1, 160),
        },
        _mouseMeta: {
          plane: dState.plane,
          draftMode: "point",
          dotMode: dm,
          draftPtsUV: (dState.draftPtsUV || []).map(q => [q[0], q[1]]),
          startOffsetMm: dState.startOffsetMm,
          endOffsetMm: dState.endOffsetMm,
          rowStartInsetMm: dState.rowStartInsetMm || 0,
          rowEndInsetMm: dState.rowEndInsetMm || 0,
          hooks: hookCfg,
          ...cloneEditablePathMeta(dState),
        },
      };
    }

    // In-plane bar shape / AutoCAD Polyline mode (Arc/Circle/Fillet Expansion + non-destructive End Hooks + Depth + Vertical Z Rotation + Ref Pivot — K-95 + K-96!)
    if (!dState.draftPtsUV || dState.draftPtsUV.length < 2) return null;
    const expandedUV = expandPolylineWithArcsUV(dState.draftPtsUV, dState.draftSegArcs, 18);
    const hookedUV = applyEndHooksToPolylineUV(expandedUV, dia, hookCfg, planeSpec);
    const xform = transformBarPts3DWithDepthAndRotZ(hookedUV, planeSpec, dState);
    const barPts3D = xform.pts3D;
    const nPlaceEff = xform.nPlace;
    const gMode = dState.gapMode === "single" ? "count" : (dState.gapMode || "gap");
    const shapePath = dState.shapePathMode || "auto";
    let arrayPathObj = null;
    let blCoordMode = "mm_abs";

    if (["circle", "rect", "arc", "polyline"].includes(shapePath) && dState.gapMode !== "single") {
      arrayPathObj = buildEditableShapeArrayPathSpec(
        shapePath, dState, planeSpec, nPlaceEff,
        Math.max(0, Number(dState.startOffsetMm || 0)),
        Math.max(0, Number(dState.endOffsetMm || 0)),
        false
      );
    }

    if (!arrayPathObj) {
      const kind = dState.gapMode === "single" ? "single" : (dState.arrayKind || "linear");
      const effSpecForAp = { ...planeSpec, coordMm: nPlaceEff };
      const apData = computeArrayStartEnd3D(dState, effSpecForAp);
      blCoordMode = (kind === "ring" || kind === "perimeter_rect" || kind === "helix") ? "mm" : "mm_abs";
      arrayPathObj = {
        coord_mode: blCoordMode,
        kind,
        sub_domain: "full",
        start: apData.start,
        end: apData.end,
        start_offset_mm: dState.arrayAxis === "custom" ? Math.max(0, Number(dState.startOffsetMm || 0)) : 0,
        end_offset_mm: dState.arrayAxis === "custom" ? Math.max(0, Number(dState.endOffsetMm || 0)) : 0,
        rotate_with_path: kind === "ring" || kind === "perimeter_rect",
      };
    }

    const effShape = inferBbsShapeCodeFromHooks(
      dState.draftPtsUV,
      hookCfg,
      dState.draftShape || (barPts3D.length >= 5 ? "51 (135° Tie)" : "21 (U-Bar)")
    );

    return {
      id: `MOUSE_${Date.now().toString(36).toUpperCase()}`,
      mark: String(dState.draftMark || nextCustomMark(studioState)).trim().slice(0, 8) || "U1",
      role: dState.draftRole || (barPts3D.length >= 5 ? "tie" : "main"),
      desc: String(dState.draftDesc || "Mouse-Sketched Bar").trim().slice(0, 72),
      dia_mm: dia,
      alt_dia_mm: Number(dState.draftAltDia || 0),
      shape: effShape,
      color: dState.draftColor || "#ec4899",
      visible: true,
      mirror_x: Boolean(dState.mirrorX),
      bar_line: {
        coord_mode: blCoordMode,
        sub_domain: "full",
        points: barPts3D,
      },
      array_path: arrayPathObj,
      gap: {
        mode: gMode,
        gap_mm: clamp(Math.round(Number(dState.gapMm || 150)), 40, 600),
        end_gap_mm: clamp(Math.round(Number(dState.endGapMm || 100)), 40, 450),
        mid_gap_mm: clamp(Math.round(Number(dState.midGapMm || 175)), 40, 600),
        end_zone_ratio: clamp(Number(dState.endZoneRatio || 0.25), 0.10, 0.42),
        count: dState.gapMode === "single" ? 1 : clamp(Math.round(Number(dState.count || 6)), 1, 160),
      },
      _mouseMeta: {
        plane: dState.plane,
        draftMode: "shape",
        draftPtsUV: dState.draftPtsUV.map(q => [q[0], q[1]]),
        draftSegArcs: Array.isArray(dState.draftSegArcs) ? dState.draftSegArcs.map(a => (a && isFinite(Number(a.bulge)) ? { bulge: Number(a.bulge) } : null)) : [],
        arrayAxis: dState.arrayAxis,
        zonePreset: dState.zonePreset,
        startOffsetMm: dState.startOffsetMm,
        endOffsetMm: dState.endOffsetMm,
        customPathUV: dState.customPathUV.map(q => [q[0], q[1]]),
        placeDepthMm: dState.placeDepthMm != null && dState.placeDepthMm !== "" ? Number(dState.placeDepthMm) : null,
        rotZDeg: Number(dState.rotZDeg || 0),
        refPtMode: dState.refPtMode || "first",
        customRefUV: Array.isArray(dState.customRefUV) ? [dState.customRefUV[0], dState.customRefUV[1]] : null,
        hooks: hookCfg,
        ...cloneEditablePathMeta(dState),
      },
    };
  }

  function estimateDraftStats(dState, planeSpec, studioState) {
    const S = typeof window !== "undefined" ? window.DL_REBAR_SPRAY : null;
    const sg = buildSprayGroupFromDraft(dState, planeSpec, studioState);
    if (!sg || !S) return null;
    try {
      const cid = studioState.activeComp;
      const visP = cid === "pile_cap" ? { ...studioState.params, pileLen: 3200 } : studioState.params;
      const ev = S.evaluateSprayGroups3D(cid, visP, Number(studioState.cover || dState.coverOverrideMm || 50), [sg], 220);
      const ge = (ev.groups_eval || [])[0];
      if (!ge) return null;
      return {
        nos: ge.sprayed_count,
        cutM: ge.cut_length_m,
        wtKg: ge.total_wt_kg,
        gapLbl: ge.gap_label,
        polylines: ge.polylines_3d_mm || [],
        arrayPathMm: ge.array_path_mm || [],
      };
    } catch (_) {
      return null;
    }
  }

  // =========================================================================
  // 5. INTERACTIVE SVG CANVAS RENDERER (ZERO-DOM-REPLACEMENT LIVE OVERLAY!)
  // =========================================================================
  function buildCanvasTransform(planeSpec, W, H, dState) {
    const padL = 64, padR = 54, padT = 42, padB = 46;
    const innerW = Math.max(120, W - padL - padR);
    const innerH = Math.max(120, H - padT - padB);
    const allPts = [...(planeSpec.outlines || []).flat(), ...(planeSpec.dashed || []).flat()];
    let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
    allPts.forEach(([u, v]) => {
      if (u < minU) minU = u; if (u > maxU) maxU = u;
      if (v < minV) minV = v; if (v > maxV) maxV = v;
    });
    if (!isFinite(minU)) { minU = -1000; maxU = 1000; minV = 0; maxV = 1000; }
    const spanU = Math.max(120, maxU - minU);
    const spanV = Math.max(120, maxV - minV);
    const baseSc = Math.min(innerW / spanU, innerH / spanV);
    const zoom = clamp(Number((dState && dState.zoom) || 1), 0.5, 8.0);
    const sc = baseSc * zoom;
    const cxMm = 0.5 * (minU + maxU) + Number((dState && dState.panU) || 0);
    const cyMm = 0.5 * (minV + maxV) + Number((dState && dState.panV) || 0);
    const cxPx = padL + 0.5 * innerW, cyPx = padT + 0.5 * innerH;
    return {
      W, H, sc, baseSc, zoom, minU, maxU, minV, maxV, cxMm, cyMm, cxPx, cyPx,
      tx: u => cxPx + (u - cxMm) * sc,
      ty: v => cyPx - (v - cyMm) * sc,
      invU: px => cxMm + (px - cxPx) / sc,
      invV: py => cyMm - (py - cyPx) / sc,
    };
  }

  function renderLiveOverlayMarkup(dState, xf, planeSpec) {
    let ov = "";

    // Marquee selection box when drag-selecting longitudinal bar dots in Auto-Stirrup mode
    if (dState.tool === "stirrup_auto" && dState.marqueeBoxUV) {
      const mb = dState.marqueeBoxUV;
      const x0 = Math.min(xf.tx(mb.u0), xf.tx(mb.u1));
      const x1 = Math.max(xf.tx(mb.u0), xf.tx(mb.u1));
      const y0 = Math.min(xf.ty(mb.v0), xf.ty(mb.v1));
      const y1 = Math.max(xf.ty(mb.v0), xf.ty(mb.v1));
      ov += `<rect x="${x0.toFixed(1)}" y="${y0.toFixed(1)}" width="${Math.max(2, x1 - x0).toFixed(1)}" height="${Math.max(2, y1 - y0).toFixed(1)}" fill="#0284c7" fill-opacity="0.14" stroke="#0284c7" stroke-width="1.6" stroke-dasharray="5,3"/>`;
    }

    if (!dState.hoverCursorUV) return ov;
    const [hu, hv] = dState.hoverCursorUV;
    const hx = xf.tx(hu), hy = xf.ty(hv);
    const dPts = dState.draftPtsUV || [];

    // Crisp Visual Tangent Snap Guide (Dots <-> Lines — only active in drawing/dot tools!)
    const sm = dState.hoverSnapMeta;
    const allowTanGuide = dState.tool === "sketch" || dState.tool === "point" || dState.tool === "array_path" || dState.dragVertexIdx >= 0;
    if (sm && dState.tangentSnap && allowTanGuide) {
      if (sm.kind === "dot_to_line" || sm.kind === "dot_to_corner") {
        if (sm.segA && sm.segB) {
          ov += `<line x1="${xf.tx(sm.segA[0]).toFixed(1)}" y1="${xf.ty(sm.segA[1]).toFixed(1)}" x2="${xf.tx(sm.segB[0]).toFixed(1)}" y2="${xf.ty(sm.segB[1]).toFixed(1)}" stroke="#06b6d4" stroke-width="3.2" stroke-opacity="0.88"/>`;
        }
        if (sm.segB && sm.segC) {
          ov += `<line x1="${xf.tx(sm.segB[0]).toFixed(1)}" y1="${xf.ty(sm.segB[1]).toFixed(1)}" x2="${xf.tx(sm.segC[0]).toFixed(1)}" y2="${xf.ty(sm.segC[1]).toFixed(1)}" stroke="#06b6d4" stroke-width="3.2" stroke-opacity="0.88"/>`;
        }
        if (sm.targetPt) {
          ov += `<line x1="${xf.tx(sm.targetPt[0]).toFixed(1)}" y1="${xf.ty(sm.targetPt[1]).toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="#0891b2" stroke-width="1.5" stroke-dasharray="3,2"/>`;
        }
        const rDotPx = Math.max(5.5, (sm.rDot || 8) * xf.sc);
        ov += `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="${rDotPx.toFixed(1)}" fill="#06b6d4" fill-opacity="0.18" stroke="#0891b2" stroke-width="1.8"/>`;
        ov += `<rect x="${(hx + 10).toFixed(1)}" y="${(hy - 22).toFixed(1)}" width="86" height="15" rx="4" fill="#0e7490"/>`;
        ov += `<text x="${(hx + 53).toFixed(1)}" y="${(hy - 11.5).toFixed(1)}" fill="#ffffff" font-size="8.6" font-weight="800" font-family="monospace" text-anchor="middle">${sm.kind === "dot_to_corner" ? "TAN CORNER" : "TAN ⊥ LINE"}</text>`;
      } else if (sm.kind === "line_to_dot" && sm.dotCenter) {
        const cx = xf.tx(sm.dotCenter[0]), cy = xf.ty(sm.dotCenter[1]);
        const rTanPx = Math.max(7.5, (sm.R || 14) * xf.sc);
        ov += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${rTanPx.toFixed(1)}" fill="#f59e0b" fill-opacity="0.14" stroke="#d97706" stroke-width="1.8" stroke-dasharray="4,2"/>`;
        const tp = sm.touchPt || [hu, hv];
        ov += `<line x1="${cx.toFixed(1)}" y1="${cy.toFixed(1)}" x2="${xf.tx(tp[0]).toFixed(1)}" y2="${xf.ty(tp[1]).toFixed(1)}" stroke="#d97706" stroke-width="1.5" stroke-dasharray="3,2"/>`;
        ov += `<circle cx="${xf.tx(tp[0]).toFixed(1)}" cy="${xf.ty(tp[1]).toFixed(1)}" r="3.6" fill="#d97706" stroke="#ffffff" stroke-width="1.2"/>`;
        ov += `<rect x="${(hx + 10).toFixed(1)}" y="${(hy - 22).toFixed(1)}" width="84" height="15" rx="4" fill="#b45309"/>`;
        ov += `<text x="${(hx + 52).toFixed(1)}" y="${(hy - 11.5).toFixed(1)}" fill="#ffffff" font-size="8.6" font-weight="800" font-family="monospace" text-anchor="middle">TAN ⊥ DOT</text>`;
      }
    }

    if (dState.tool === "sketch" && dPts.length >= 1) {
      const lp = dPts[dPts.length - 1];
      const segL = Math.round(Math.hypot(hu - lp[0], hv - lp[1]));
      const isArcSeg = dState.plineSegMode === "arc";
      let liveTrialArcs = Array.isArray(dState.draftSegArcs) ? dState.draftSegArcs.slice(0, Math.max(0, dPts.length - 1)) : [];
      let liveArcInfo = null;
      if (isArcSeg && segL >= 6) {
        const rExp = Number(dState.plineArcRadiusMm || 0);
        const flipSgn = dState.plineArcFlip ? 1 : -1;
        const bLive = (rExp > 0)
          ? radiusToBulgeUV(lp, [hu, hv], rExp, flipSgn)
          : computeTangentBulgeUV(getLastPolylineEndTangentUV(dPts, liveTrialArcs), lp, [hu, hv], flipSgn);
        const arcPts = tessellateBulgeArcUV(lp, [hu, hv], bLive, 18);
        const aStr = arcPts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
        ov += `<polyline points="${aStr}" fill="none" stroke="#7c3aed" stroke-width="2.4" stroke-dasharray="6,3"/>`;
        liveArcInfo = computeArcMidpointUV(lp, [hu, hv], bLive);
        liveTrialArcs = [...liveTrialArcs, { bulge: bLive }];
      } else {
        ov += `<line x1="${xf.tx(lp[0]).toFixed(1)}" y1="${xf.ty(lp[1]).toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="${esc(dState.draftColor)}" stroke-width="2" stroke-dasharray="5,3"/>`;
        liveTrialArcs = [...liveTrialArcs, null];
      }
      // Live preview of automatic end hooks when drawing!
      if ((dState.startHook && dState.startHook !== "none") || (dState.endHook && dState.endHook !== "none")) {
        const trialExp = expandPolylineWithArcsUV([...dPts, [hu, hv]], liveTrialArcs, 14);
        const trialHooked = applyEndHooksToPolylineUV(trialExp, dState.draftDia, cloneHookMeta(dState), planeSpec);
        if (trialHooked.length > trialExp.length) {
          const hpStr = trialHooked.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
          ov += `<polyline points="${hpStr}" fill="none" stroke="${esc(dState.draftColor)}" stroke-width="1.6" stroke-opacity="0.52" stroke-dasharray="3,2"/>`;
        }
      }
      const lblX = liveArcInfo ? xf.tx(liveArcInfo.u) : 0.5 * (xf.tx(lp[0]) + hx);
      const lblY = liveArcInfo ? xf.ty(liveArcInfo.v) : 0.5 * (xf.ty(lp[1]) + hy);
      const lblTxt = liveArcInfo ? `ARC R${Math.round(liveArcInfo.radius)} · ${Math.round(liveArcInfo.arcLen)}mm` : `${segL} mm`;
      const boxW = liveArcInfo ? Math.max(88, lblTxt.length * 6.0) : 52;
      ov += `<rect x="${(lblX - 0.5 * boxW).toFixed(1)}" y="${(lblY - 18).toFixed(1)}" width="${boxW.toFixed(0)}" height="14" rx="3" fill="${liveArcInfo ? "#5b21b6" : "#0f172a"}" fill-opacity="0.88"/>`;
      ov += `<text x="${lblX.toFixed(1)}" y="${(lblY - 8).toFixed(1)}" fill="#fef08a" font-size="9" font-weight="800" font-family="monospace" text-anchor="middle">${esc(lblTxt)}</text>`;
    }

    if (dState.tool === "point") {
      if (dState.dotMode === "row_2click" && dPts.length === 1) {
        // LIVE rubber-band preview of evenly-spaced dots from Click #1 to cursor!
        const [u0, v0] = dPts[0];
        const rowLen = Math.hypot(hu - u0, hv - v0);
        const nDots = dState.gapMode === "count"
          ? clamp(Math.round(Number(dState.count || 6)), 1, 80)
          : clamp(Math.floor(rowLen / Math.max(40, Number(dState.gapMm || 150))) + 1, 2, 80);
        ov += `<line x1="${xf.tx(u0).toFixed(1)}" y1="${xf.ty(v0).toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="#0284c7" stroke-width="1.8" stroke-dasharray="6,3"/>`;
        for (let i = 0; i < nDots; i++) {
          const t = nDots <= 1 ? 0.5 : i / (nDots - 1);
          const du = u0 + t * (hu - u0), dv = v0 + t * (hv - v0);
          ov += `<circle cx="${xf.tx(du).toFixed(1)}" cy="${xf.ty(dv).toFixed(1)}" r="4.8" fill="${esc(dState.draftColor)}" fill-opacity="0.72" stroke="#ffffff" stroke-width="1.2"/>`;
        }
        ov += `<rect x="${(0.5 * (xf.tx(u0) + hx) - 48).toFixed(1)}" y="${(0.5 * (xf.ty(v0) + hy) - 20).toFixed(1)}" width="96" height="15" rx="4" fill="#0369a1"/>`;
        ov += `<text x="${(0.5 * (xf.tx(u0) + hx)).toFixed(1)}" y="${(0.5 * (xf.ty(v0) + hy) - 9).toFixed(1)}" fill="#ffffff" font-size="9.2" font-weight="800" font-family="monospace" text-anchor="middle">${Math.round(rowLen)}mm · ${nDots} dots</text>`;
      } else {
        // Live ghost dot under cursor (+ mirrored ghost!)
        ov += `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="5.5" fill="${esc(dState.draftColor)}" fill-opacity="0.48" stroke="#0f172a" stroke-width="1.3"/>`;
        if (dState.mirrorX && planeSpec.uAxis === 0 && Math.abs(hu) >= 5) {
          ov += `<circle cx="${xf.tx(-hu).toFixed(1)}" cy="${hy.toFixed(1)}" r="5.5" fill="${esc(dState.draftColor)}" fill-opacity="0.30" stroke="#0f172a" stroke-width="1.2" stroke-dasharray="2,2"/>`;
        }
      }
    }

    if (dState.tool === "array_path") {
      if (dState.shapePathMode === "polyline" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length >= 1) {
        const lp = dState.pathPolyUV[dState.pathPolyUV.length - 1];
        ov += `<line x1="${xf.tx(lp[0]).toFixed(1)}" y1="${xf.ty(lp[1]).toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="#0284c7" stroke-width="2" stroke-dasharray="5,3"/>`;
      } else if (dState.customPathUV.length === 1) {
        const p0 = dState.customPathUV[0];
        ov += `<line x1="${xf.tx(p0[0]).toFixed(1)}" y1="${xf.ty(p0[1]).toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="#0284c7" stroke-width="2" stroke-dasharray="5,3"/>`;
      }
    }

    if (dState.tool === "point" && dState.dotMode === "polyline" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length >= 1) {
      const lp = dState.pathPolyUV[dState.pathPolyUV.length - 1];
      ov += `<line x1="${xf.tx(lp[0]).toFixed(1)}" y1="${xf.ty(lp[1]).toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="#0284c7" stroke-width="1.8" stroke-dasharray="5,3"/>`;
    }

    if (dState.tool === "sketch" || dState.tool === "point" || dState.tool === "array_path") {
      const ringCol = sm ? "#0891b2" : "#10b981";
      ov += `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="7" fill="none" stroke="${ringCol}" stroke-width="2"/>`;
      ov += `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="2.2" fill="${ringCol}"/>`;
    }
    return ov;
  }

  function renderEditablePathMarkup(dState, xf) {
    const activeShape = getActiveEditablePathShape(dState);
    if (activeShape === "none") return "";
    let out = "";
    const drawHandle = (u, v, type, idx, label, cursor = "grab", diamond = false) => {
      const x = xf.tx(u), y = xf.ty(v);
      const sz = 11;
      if (diamond) {
        out += `<rect x="${(x - sz / 2).toFixed(1)}" y="${(y - sz / 2).toFixed(1)}" width="${sz}" height="${sz}" rx="2" fill="#0284c7" stroke="#ffffff" stroke-width="2" transform="rotate(45 ${x.toFixed(1)} ${y.toFixed(1)})" style="cursor:${cursor}" data-md-phandle="${type}" data-md-pidx="${idx}"/>`;
      } else {
        out += `<rect x="${(x - sz / 2).toFixed(1)}" y="${(y - sz / 2).toFixed(1)}" width="${sz}" height="${sz}" rx="2.5" fill="#06b6d4" stroke="#0f172a" stroke-width="1.8" style="cursor:${cursor}" data-md-phandle="${type}" data-md-pidx="${idx}"/>`;
      }
      if (label) {
        out += `<rect x="${(x + 8).toFixed(1)}" y="${(y - 14).toFixed(1)}" width="${Math.max(30, label.length * 6.2 + 8).toFixed(0)}" height="14" rx="3" fill="#0369a1" fill-opacity="0.92" pointer-events="none"/>`;
        out += `<text x="${(x + 12).toFixed(1)}" y="${(y - 4).toFixed(1)}" fill="#ffffff" font-size="8.8" font-weight="800" font-family="monospace" pointer-events="none">${esc(label)}</text>`;
      }
    };

    if (activeShape === "circle" && dState.pathCircleUV && isFinite(dState.pathCircleUV.r)) {
      const c = dState.pathCircleUV;
      const cx = xf.tx(c.cu), cy = xf.ty(c.cv);
      const rPx = Math.max(8, c.r * xf.sc);
      const angRad = Number(c.rimAngDeg || 0) * (PI / 180);
      const rimU = c.cu + c.r * Math.cos(angRad), rimV = c.cv + c.r * Math.sin(angRad);
      out += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${rPx.toFixed(1)}" fill="#06b6d4" fill-opacity="0.05" stroke="#0284c7" stroke-width="2.2" stroke-dasharray="7,4" pointer-events="none"/>`;
      out += `<line x1="${cx.toFixed(1)}" y1="${cy.toFixed(1)}" x2="${xf.tx(rimU).toFixed(1)}" y2="${xf.ty(rimV).toFixed(1)}" stroke="#0284c7" stroke-width="1.5" stroke-dasharray="4,3" pointer-events="none"/>`;
      drawHandle(c.cu, c.cv, "circle_center", 0, "CTR", "move", true);
      drawHandle(rimU, rimV, "circle_rim", 1, `R=${Math.round(c.r)}mm`, "ew-resize", false);
    } else if (activeShape === "rect" && Array.isArray(dState.pathRectUV) && dState.pathRectUV.length >= 3) {
      const pts = dState.pathRectUV;
      const pStr = pts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
      let perim = 0;
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length];
        perim += Math.hypot(b[0] - a[0], b[1] - a[1]);
      }
      out += `<polygon points="${pStr}" fill="#06b6d4" fill-opacity="0.05" stroke="#0284c7" stroke-width="2.2" stroke-dasharray="7,4" pointer-events="none"/>`;
      const cx = pts.reduce((s, q) => s + q[0], 0) / pts.length;
      const cy = pts.reduce((s, q) => s + q[1], 0) / pts.length;
      const lbl = `RECT P=${Math.round(perim)}mm`;
      out += `<rect x="${(xf.tx(cx) - 48).toFixed(1)}" y="${(xf.ty(cy) - 8).toFixed(1)}" width="96" height="15" rx="4" fill="#0369a1" fill-opacity="0.88" pointer-events="none"/>`;
      out += `<text x="${xf.tx(cx).toFixed(1)}" y="${(xf.ty(cy) + 3).toFixed(1)}" fill="#ffffff" font-size="8.8" font-weight="800" font-family="monospace" text-anchor="middle" pointer-events="none">${esc(lbl)}</text>`;
      pts.forEach(([u, v], i) => drawHandle(u, v, "rect_pt", i, `C${i + 1}`, "grab", false));
    } else if (activeShape === "arc" && Array.isArray(dState.pathArcUV) && dState.pathArcUV.length >= 3) {
      const pts = dState.pathArcUV;
      const arc = solveCircumcircleArc(pts[0], pts[1], pts[2]);
      let curveStr = "";
      if (arc) {
        const segs = [];
        for (let k = 0; k <= 36; k++) {
          const ak = (arc.startDeg + arc.sweep * (k / 36)) * (PI / 180);
          segs.push(`${xf.tx(arc.cu + arc.r * Math.cos(ak)).toFixed(1)},${xf.ty(arc.cv + arc.r * Math.sin(ak)).toFixed(1)}`);
        }
        curveStr = segs.join(" ");
      } else {
        curveStr = pts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
      }
      out += `<polyline points="${curveStr}" fill="none" stroke="#0284c7" stroke-width="2.4" stroke-dasharray="7,4" pointer-events="none"/>`;
      drawHandle(pts[0][0], pts[0][1], "arc_pt", 0, "START", "grab", false);
      drawHandle(pts[1][0], pts[1][1], "arc_pt", 1, arc ? `ARC R=${Math.round(arc.r)}` : "MID", "grab", true);
      drawHandle(pts[2][0], pts[2][1], "arc_pt", 2, "END", "grab", false);
    } else if (activeShape === "polyline" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length >= 1) {
      const pts = dState.pathPolyUV;
      const pStr = pts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
      if (pts.length >= 2) {
        out += dState.pathClosed
          ? `<polygon points="${pStr}" fill="#06b6d4" fill-opacity="0.05" stroke="#0284c7" stroke-width="2.2" stroke-dasharray="7,4" pointer-events="none"/>`
          : `<polyline points="${pStr}" fill="none" stroke="#0284c7" stroke-width="2.2" stroke-dasharray="7,4" pointer-events="none"/>`;
      }
      pts.forEach(([u, v], i) => drawHandle(u, v, "poly_pt", i, `P${i + 1}`, "grab", false));
    } else if (activeShape === "line" && Array.isArray(dState.customPathUV) && dState.customPathUV.length >= 1) {
      const p0 = dState.customPathUV[0];
      if (dState.customPathUV.length >= 2) {
        const p1 = dState.customPathUV[1];
        out += `<line x1="${xf.tx(p0[0]).toFixed(1)}" y1="${xf.ty(p0[1]).toFixed(1)}" x2="${xf.tx(p1[0]).toFixed(1)}" y2="${xf.ty(p1[1]).toFixed(1)}" stroke="#0284c7" stroke-width="2.2" stroke-dasharray="7,3" marker-end="url(#mdArr)" pointer-events="none"/>`;
        drawHandle(p1[0], p1[1], "line_pt", 1, `END (${Math.round(Math.hypot(p1[0] - p0[0], p1[1] - p0[1]))}mm)`, "grab", false);
      }
      drawHandle(p0[0], p0[1], "line_pt", 0, "START", "grab", false);
    }
    return out;
  }

  function getEffectiveViewLayout(dState) {
    if (!dState || !dState.show3dPreview) return "2d";
    return dState.viewLayout === "3d" ? "3d" : "split";
  }

  function getCanvasDimensions(dState) {
    const lay = getEffectiveViewLayout(dState);
    if (lay === "split") {
      return dState.splitDir === "tb" ? { W: 1320, H: 460 } : { W: 880, H: 780 };
    }
    return { W: 1320, H: 780 };
  }

  function renderCanvasBaseMarkup(dState, studioState, compiledSprayGroups, xf, planeSpec, effCov) {
    const W = xf.W, H = xf.H;
    const cid = studioState.activeComp;
    const visP = cid === "pile_cap" ? { ...studioState.params, pileLen: 3200 } : studioState.params;
    const cov = Math.max(20, Number(dState.coverOverrideMm || studioState.cover || 45));
    const polyStr = pts => pts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
    const allowHitExisting = dState.tool === "select" || dState.tool === "erase";
    const isDarkCad = dState.cadTheme === "dark";
    const cBg = isDarkCad ? "#0b1220" : "#ffffff";
    const cGridMaj = isDarkCad ? "#1e293b" : "#e2e8f0";
    const cGridMin = isDarkCad ? "#131c2e" : "#f1f5f9";
    const cCl = isDarkCad ? "#334155" : "#cbd5e1";
    const cConcFill = isDarkCad ? "#142238" : "#f8fafc";
    const cConcStroke = isDarkCad ? "#cbd5e1" : "#0f172a";
    const cDash = isDarkCad ? "#64748b" : "#94a3b8";
    const cCov = isDarkCad ? "#34d399" : "#10b981";

    let body = "";
    body += `<rect x="0" y="0" width="${W}" height="${H}" fill="${cBg}"/>`;
    const gVis = computeVisualGridSteps(dState.gridMm, xf.sc, xf.maxU - xf.minU);
    const visMinU = xf.invU(18), visMaxU = xf.invU(W - 14);
    const visMinV = xf.invV(H - 26), visMaxV = xf.invV(26);
    const uStart = Math.floor(visMinU / gVis.minor) * gVis.minor;
    const vStart = Math.floor(visMinV / gVis.minor) * gVis.minor;
    let gCount = 0;
    for (let ug = uStart; ug <= visMaxU + gVis.minor && gCount < 260; ug = round1(ug + gVis.minor), gCount++) {
      const gx = xf.tx(ug);
      if (gx > 20 && gx < W - 15) {
        const isMaj = Math.abs(ug / gVis.major - Math.round(ug / gVis.major)) < 1e-3;
        body += `<line x1="${gx.toFixed(1)}" y1="28" x2="${gx.toFixed(1)}" y2="${H - 28}" stroke="${isMaj ? cGridMaj : cGridMin}" stroke-width="${isMaj ? "1.05" : "0.75"}"/>`;
      }
    }
    gCount = 0;
    for (let vg = vStart; vg <= visMaxV + gVis.minor && gCount < 260; vg = round1(vg + gVis.minor), gCount++) {
      const gy = xf.ty(vg);
      if (gy > 28 && gy < H - 28) {
        const isMaj = Math.abs(vg / gVis.major - Math.round(vg / gVis.major)) < 1e-3;
        body += `<line x1="20" y1="${gy.toFixed(1)}" x2="${W - 15}" y2="${gy.toFixed(1)}" stroke="${isMaj ? cGridMaj : cGridMin}" stroke-width="${isMaj ? "1.05" : "0.75"}"/>`;
      }
    }

    if (xf.minU < 0 && xf.maxU > 0) {
      const clX = xf.tx(0);
      body += `<line x1="${clX.toFixed(1)}" y1="28" x2="${clX.toFixed(1)}" y2="${H - 28}" stroke="${cCl}" stroke-width="0.9" stroke-dasharray="10,3,2,3"/>`;
      body += `<text x="${(clX + 4).toFixed(1)}" y="40" fill="${cDash}" font-size="9.5" font-family="monospace">C/L</text>`;
    }

    // 1. Concrete Outline (Pure Unhatched per K-79!)
    (planeSpec.outlines || []).forEach(pl => {
      body += `<polygon points="${polyStr(pl)}" fill="${cConcFill}" stroke="${cConcStroke}" stroke-width="2.1" stroke-linejoin="miter"/>`;
    });
    (planeSpec.voids || []).forEach(pl => {
      body += `<polygon points="${polyStr(pl)}" fill="${cBg}" stroke="${cConcStroke}" stroke-width="1.6"/>`;
    });
    (planeSpec.dashed || []).forEach(pl => {
      if (pl.length === 2) {
        body += `<line x1="${xf.tx(pl[0][0]).toFixed(1)}" y1="${xf.ty(pl[0][1]).toFixed(1)}" x2="${xf.tx(pl[1][0]).toFixed(1)}" y2="${xf.ty(pl[1][1]).toFixed(1)}" stroke="${cDash}" stroke-width="0.9" stroke-dasharray="5,3"/>`;
      } else {
        body += `<polygon points="${polyStr(pl)}" fill="none" stroke="${cDash}" stroke-width="0.9" stroke-dasharray="5,3"/>`;
      }
    });

    // 2. AUTO-COVER INNER ENVELOPE (Dashed Emerald Green Legal Rebar Zone)
    if (dState.autoCover) {
      (planeSpec.outlines || []).forEach(pl => {
        const cp = offsetPolygon(pl, effCov, false);
        if (cp.length >= 3) {
          body += `<polygon points="${polyStr(cp)}" fill="none" stroke="${cCov}" stroke-width="1.25" stroke-dasharray="6,4" stroke-opacity="0.88"/>`;
          cp.forEach(([cu, cv]) => {
            if (pointInsideCoverConcrete(cu, cv, planeSpec.outlines, planeSpec.voids, effCov * 0.78)) {
              body += `<circle cx="${xf.tx(cu).toFixed(1)}" cy="${xf.ty(cv).toFixed(1)}" r="2.6" fill="${cCov}" fill-opacity="0.55"/>`;
            }
          });
        }
      });
      (planeSpec.voids || []).forEach(pl => {
        const vp = offsetPolygon(pl, effCov, true);
        if (vp.length >= 3) body += `<polygon points="${polyStr(vp)}" fill="none" stroke="#10b981" stroke-width="1.1" stroke-dasharray="5,3" stroke-opacity="0.8"/>`;
      });
    }

    // 3. Existing Live Template Bars — 100% 3D <-> 2D Synchronized Projection (K-95!)
    const G = window.DL_REBAR_2D_GFC;
    const S = window.DL_REBAR_SPRAY;
    const isStirrupAuto = dState.tool === "stirrup_auto";
    const selDotIdSet = new Set((dState.selectedBarDots || []).map(d => d.id));
    let syncedVisibleGroups = 0;
    let offPlaneShownCount = 0;
    if (G && S) {
      const ev = S.evaluateSprayGroups3D(cid, visP, Number(studioState.cover || 50), compiledSprayGroups || [], 420);
      const groupsEval = (ev.groups_eval || []).slice();
      // Include any legacy customGroups3D so 2D canvas NEVER drops bars visible in 3D!
      if (Array.isArray(studioState.customGroups3D) && studioState.customGroups3D.length) {
        studioState.customGroups3D.forEach((cg, gi) => {
          if (!cg || cg.visible === false || !Array.isArray(cg.polylines) || !cg.polylines.length) return;
          groupsEval.push({
            mark: cg.mark || `C${gi + 1}`,
            role: cg.role || "main",
            desc: cg.desc || "Custom 3D Bar",
            dia_mm: Number(cg.dia || cg.dia_mm || 16),
            color: cg.color || "#ec4899",
            polylines_3d_mm: cg.polylines,
          });
        });
      }
      syncedVisibleGroups = groupsEval.length;
      const isSectionLike = dState.plane === "secA" || dState.plane === "detailCB";
      const layerMarks = new Set((studioState.layers || []).map(l => l.mark));
      const customMarks = new Set((studioState.customSprayGroups || []).map(g => g.mark));
      const proj = (typeof G.projectAllGroupsFor2DCanvas === "function")
        ? G.projectAllGroupsFor2DCanvas(groupsEval, planeSpec, { isSectionLike, showAll3DBars: dState.showAll3DBars !== false })
        : (isSectionLike ? { ...G.sliceGroupsAtPlane(groupsEval, planeSpec), offPlaneLines: [], offPlaneDots: [] } : { lines: [], dots: [], offPlaneLines: [], offPlaneDots: [] });

      // 3a. Off-plane 3D bars (subtle dashed/translucent layer so NO 3D bar silently vanishes in 2D!)
      (proj.offPlaneLines || []).forEach(ln => {
        offPlaneShownCount += 1;
        const isSel = dState.selectedTarget && dState.selectedTarget.mark === ln.mark;
        const isHov = allowHitExisting && dState.hoveredTarget && dState.hoveredTarget.mark === ln.mark;
        const col = (dState.tool === "erase" && isHov) ? "#dc2626" : (isSel ? "#d97706" : ln.color);
        const pStr = ln.pts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
        const srcKind = customMarks.has(ln.mark) ? "custom" : (layerMarks.has(ln.mark) ? "layer" : "custom");
        if (allowHitExisting) {
          body += `<polyline points="${pStr}" fill="none" stroke="transparent" stroke-width="11" style="cursor:${dState.tool === "erase" ? "not-allowed" : "pointer"}" data-md-hit-mark="${esc(ln.mark)}" data-md-hit-src="${srcKind}"/>`;
        }
        body += `<polyline points="${pStr}" fill="none" stroke="${esc(col)}" stroke-width="${(isSel || isHov) ? 3.0 : 1.7}" stroke-opacity="${(isSel || isHov) ? "0.95" : "0.52"}" stroke-dasharray="5,3" stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>`;
      });
      (proj.offPlaneDots || []).forEach(dt => {
        offPlaneShownCount += 1;
        const dotId = `D_${Math.round(round1(dt.u) * 10)}_${Math.round(round1(dt.v) * 10)}`;
        const isBarPicked = isStirrupAuto && selDotIdSet.has(dotId);
        const isSel = dState.selectedTarget && dState.selectedTarget.mark === dt.mark;
        const isHov = allowHitExisting && dState.hoveredTarget && dState.hoveredTarget.mark === dt.mark;
        const col = isBarPicked ? "#059669" : ((dState.tool === "erase" && isHov) ? "#dc2626" : (isSel ? "#d97706" : dt.color));
        const r = clamp(Math.max(3.1, 0.42 * dt.dia * xf.sc), 3.1, 6.0) + ((isSel || isHov || isBarPicked) ? 1.5 : 0);
        const srcKind = customMarks.has(dt.mark) ? "custom" : (layerMarks.has(dt.mark) ? "layer" : "custom");
        const cxPx = xf.tx(dt.u), cyPx = xf.ty(dt.v);
        if (isStirrupAuto) {
          body += `<circle cx="${cxPx.toFixed(1)}" cy="${cyPx.toFixed(1)}" r="${(r + 6.0).toFixed(1)}" fill="${isBarPicked ? "#10b981" : "#0284c7"}" fill-opacity="${isBarPicked ? "0.22" : "0.05"}" stroke="${isBarPicked ? "#059669" : "#94a3b8"}" stroke-width="${isBarPicked ? "2.0" : "0.9"}" stroke-dasharray="2,2" style="cursor:pointer" data-md-pickdot="${esc(dotId)}" data-md-picku="${round1(dt.u)}" data-md-pickv="${round1(dt.v)}" data-md-pickdia="${dt.dia}" data-md-pickmark="${esc(dt.mark)}" data-md-pickcol="${esc(dt.color)}"/>`;
        } else if (allowHitExisting) {
          body += `<circle cx="${cxPx.toFixed(1)}" cy="${cyPx.toFixed(1)}" r="${(r + 5).toFixed(1)}" fill="transparent" style="cursor:${dState.tool === "erase" ? "not-allowed" : "pointer"}" data-md-hit-mark="${esc(dt.mark)}" data-md-hit-src="${srcKind}"/>`;
        }
        body += `<circle cx="${cxPx.toFixed(1)}" cy="${cyPx.toFixed(1)}" r="${r.toFixed(1)}" fill="${esc(col)}" fill-opacity="0.58" stroke="#475569" stroke-width="0.9" stroke-dasharray="2,1.5" pointer-events="none"/>`;
      });

      // 3b. On-plane / primary projected bars (crisp solid!)
      (proj.lines || []).forEach(ln => {
        const isSel = dState.selectedTarget && dState.selectedTarget.mark === ln.mark;
        const isHov = allowHitExisting && dState.hoveredTarget && dState.hoveredTarget.mark === ln.mark;
        const col = (dState.tool === "erase" && isHov) ? "#dc2626" : (isSel ? "#d97706" : ln.color);
        const sw = (isSel || isHov) ? 3.4 : (isStirrupAuto ? 1.5 : (isSectionLike ? 2.1 : 1.8));
        const pStr = ln.pts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
        const srcKind = customMarks.has(ln.mark) ? "custom" : (layerMarks.has(ln.mark) ? "layer" : "custom");
        if (allowHitExisting) {
          body += `<polyline points="${pStr}" fill="none" stroke="transparent" stroke-width="12" style="cursor:${dState.tool === "erase" ? "not-allowed" : "pointer"}" data-md-hit-mark="${esc(ln.mark)}" data-md-hit-src="${srcKind}"/>`;
        }
        body += `<polyline points="${pStr}" fill="none" stroke="${esc(col)}" stroke-width="${sw}" stroke-opacity="${isStirrupAuto ? "0.45" : "0.96"}" stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>`;
      });
      (proj.dots || []).forEach(dt => {
        const dotId = `D_${Math.round(round1(dt.u) * 10)}_${Math.round(round1(dt.v) * 10)}`;
        const isBarPicked = isStirrupAuto && selDotIdSet.has(dotId);
        const isSel = dState.selectedTarget && dState.selectedTarget.mark === dt.mark;
        const isHov = allowHitExisting && dState.hoveredTarget && dState.hoveredTarget.mark === dt.mark;
        const col = isBarPicked ? "#059669" : ((dState.tool === "erase" && isHov) ? "#dc2626" : (isSel ? "#d97706" : dt.color));
        const r = clamp(Math.max(3.4, 0.45 * dt.dia * xf.sc), 3.4, 6.8) + ((isSel || isHov || isBarPicked) ? 1.8 : 0);
        const srcKind = customMarks.has(dt.mark) ? "custom" : (layerMarks.has(dt.mark) ? "layer" : "custom");
        const cxPx = xf.tx(dt.u), cyPx = xf.ty(dt.v);
        if (isStirrupAuto) {
          body += `<circle cx="${cxPx.toFixed(1)}" cy="${cyPx.toFixed(1)}" r="${(r + 6.5).toFixed(1)}" fill="${isBarPicked ? "#10b981" : "#0284c7"}" fill-opacity="${isBarPicked ? "0.24" : "0.06"}" stroke="${isBarPicked ? "#059669" : "#94a3b8"}" stroke-width="${isBarPicked ? "2.2" : "1.0"}" stroke-dasharray="${isBarPicked ? "none" : "2,2"}" style="cursor:pointer" data-md-pickdot="${esc(dotId)}" data-md-picku="${round1(dt.u)}" data-md-pickv="${round1(dt.v)}" data-md-pickdia="${dt.dia}" data-md-pickmark="${esc(dt.mark)}" data-md-pickcol="${esc(dt.color)}"/>`;
        } else if (allowHitExisting) {
          body += `<circle cx="${cxPx.toFixed(1)}" cy="${cyPx.toFixed(1)}" r="${(r + 5).toFixed(1)}" fill="transparent" style="cursor:${dState.tool === "erase" ? "not-allowed" : "pointer"}" data-md-hit-mark="${esc(dt.mark)}" data-md-hit-src="${srcKind}"/>`;
        }
        body += `<circle cx="${cxPx.toFixed(1)}" cy="${cyPx.toFixed(1)}" r="${r.toFixed(1)}" fill="${esc(col)}" stroke="#ffffff" stroke-width="0.9" pointer-events="none"/>`;
      });
    }

    // 3B. LIVE AUTO-STIRRUP PREVIEW (When `stirrup_auto` tool is active & bars are selected!)
    if (isStirrupAuto && Array.isArray(dState.selectedBarDots) && dState.selectedBarDots.length > 0) {
      dState.selectedBarDots.forEach((sd, sIdx) => {
        if (dState.selectedBarDots.length <= 20) {
          body += `<text x="${(xf.tx(sd.u) + 8).toFixed(1)}" y="${(xf.ty(sd.v) - 7).toFixed(1)}" fill="#047857" font-size="8.8" font-weight="800" font-family="monospace" pointer-events="none">#${sIdx + 1}</text>`;
        }
      });
      const builtSt = buildAutoStirrupPtsUV(dState.selectedBarDots, dState.autoStirrupKind || "closed_rect", dState.autoStirrupDia || 10, {
        startHook: dState.autoStirrupStartHook || "135_in",
        endHook: dState.autoStirrupEndHook || "135_in",
        hookLenD: Number(dState.hookLenD || 0),
        hookFlip: Boolean(dState.hookFlip),
        hookCorner: dState.autoStirrupCorner || "tr",
        openSide: dState.autoStirrupOpenSide || "top",
        clearanceMm: Number(dState.autoStirrupClrMm || 0),
        planeSpec,
      });
      if (builtSt && builtSt.hookedPtsUV && builtSt.hookedPtsUV.length >= 2) {
        const sPts = builtSt.hookedPtsUV;
        const pStr = sPts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
        body += `<polyline points="${pStr}" fill="none" stroke="${esc(dState.draftColor || "#10b981")}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>`;
        if (dState.mirrorX && planeSpec.uAxis === 0) {
          const mStr = sPts.map(([u, v]) => `${xf.tx(-u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
          body += `<polyline points="${mStr}" fill="none" stroke="${esc(dState.draftColor || "#10b981")}" stroke-width="2.3" stroke-dasharray="6,3" stroke-opacity="0.72" pointer-events="none"/>`;
        }
        // Highlight start/end hook tips in bright amber so hooks are unmistakably clear
        const h0 = sPts[0], h1 = sPts[sPts.length - 1];
        body += `<circle cx="${xf.tx(h0[0]).toFixed(1)}" cy="${xf.ty(h0[1]).toFixed(1)}" r="4.0" fill="#f59e0b" stroke="#0f172a" stroke-width="1.2" pointer-events="none"/>`;
        body += `<circle cx="${xf.tx(h1[0]).toFixed(1)}" cy="${xf.ty(h1[1]).toFixed(1)}" r="4.0" fill="#f59e0b" stroke="#0f172a" stroke-width="1.2" pointer-events="none"/>`;
      }
    }

    // 4 & 5. Active Draft Bar / LIVE ARRAYED DOTS & SHAPES PREVIEW + Draggable Cyan Path Handles!
    const dPts = dState.draftPtsUV || [];
    const activePathShape = getActiveEditablePathShape(dState);
    const isShapePathDot = dState.draftMode === "point" && ["circle", "rect", "arc", "polyline"].includes(dState.dotMode || "");
    const hasDraftToPreview = !isStirrupAuto && (dPts.length > 0 || isShapePathDot);

    if (hasDraftToPreview) {
      if (dState.draftMode === "point") {
        // Evaluate the ACTUAL spray group so EVERY arrayed & mirrored dot renders 1:1 on canvas!
        const draftStats = estimateDraftStats(dState, planeSpec, studioState);
        if (!isShapePathDot && draftStats && draftStats.arrayPathMm && draftStats.arrayPathMm.length >= 2 && dState.dotMode !== "click") {
          const ap0 = draftStats.arrayPathMm[0], ap1 = draftStats.arrayPathMm[draftStats.arrayPathMm.length - 1];
          const x0 = xf.tx(ap0[planeSpec.uAxis]), y0 = xf.ty(ap0[planeSpec.vAxis]);
          const x1 = xf.tx(ap1[planeSpec.uAxis]), y1 = xf.ty(ap1[planeSpec.vAxis]);
          body += `<line x1="${x0.toFixed(1)}" y1="${y0.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${y1.toFixed(1)}" stroke="#0284c7" stroke-width="1.8" stroke-dasharray="6,3" pointer-events="none"/>`;
        }
        const previewPolys = (draftStats && draftStats.polylines && draftStats.polylines.length)
          ? draftStats.polylines
          : dPts.map(([u, v]) => [uvTo3D(u, v, planeSpec.coordMm, planeSpec.uAxis, planeSpec.vAxis, planeSpec.nAxis)]);
        const dotR = clamp(Math.max(4.6, 0.45 * Number(dState.draftDia || 16) * xf.sc), 4.6, 7.6);
        const dotHasHooks = (dState.startHook && dState.startHook !== "none") || (dState.endHook && dState.endHook !== "none");
        previewPolys.forEach(poly => {
          // Use bar midpoint vertex so hooked longitudinal ends don't displace section dot center!
          const pMid = poly[Math.floor(poly.length / 2)] || poly[0];
          if (!pMid) return;
          const du = Number(pMid[planeSpec.uAxis]), dv = Number(pMid[planeSpec.vAxis]);
          const px = xf.tx(du), py = xf.ty(dv);
          body += `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${dotR.toFixed(1)}" fill="${esc(dState.draftColor)}" stroke="#0f172a" stroke-width="1.5" pointer-events="none"/>`;
          // Show miniature 2D hook direction tick on longitudinal dot when end-hooks are active!
          if (dotHasHooks && poly.length >= 3) {
            const pEnd = poly[poly.length - 1];
            const eu = Number(pEnd[planeSpec.uAxis]), ev = Number(pEnd[planeSpec.vAxis]);
            const dhu = eu - du, dhv = ev - dv;
            const dhl = Math.hypot(dhu, dhv);
            if (dhl > 5) {
              const ux = dhu / dhl, uy = dhv / dhl;
              const tx2 = px + ux * (dotR + 7.5), ty2 = py - uy * (dotR + 7.5);
              body += `<line x1="${px.toFixed(1)}" y1="${py.toFixed(1)}" x2="${tx2.toFixed(1)}" y2="${ty2.toFixed(1)}" stroke="#f59e0b" stroke-width="2.1" stroke-linecap="round" pointer-events="none"/>`;
              body += `<circle cx="${tx2.toFixed(1)}" cy="${ty2.toFixed(1)}" r="2.2" fill="#f59e0b" pointer-events="none"/>`;
            }
          }
        });
        // Draggable anchor handles on clicked dots / 2-click rows (hidden for Circle/Rect/Arc/Polyline since Cyan Path Handles control those!)
        if (!isShapePathDot) {
          dPts.forEach(([u, v], vi) => {
            const labelTxt = dState.dotMode === "row_2click" ? (vi === 0 ? "START" : "END") : `#${vi + 1}`;
            body += `<circle cx="${xf.tx(u).toFixed(1)}" cy="${xf.ty(v).toFixed(1)}" r="7.5" fill="none" stroke="#d97706" stroke-width="2.2" style="cursor:grab" data-md-vtx="${vi}"/>`;
            if (dPts.length <= 10) {
              body += `<text x="${(xf.tx(u) + 9).toFixed(1)}" y="${(xf.ty(v) - 6).toFixed(1)}" fill="#0f172a" font-size="9" font-weight="800" font-family="monospace" pointer-events="none">${esc(labelTxt)}</text>`;
            }
          });
        }
        // Summary pill near first preview dot
        let badgeU = 0, badgeV = 0;
        if (previewPolys.length && previewPolys[0][0]) {
          const pMid0 = previewPolys[0][Math.floor(previewPolys[0].length / 2)] || previewPolys[0][0];
          badgeU = Number(pMid0[planeSpec.uAxis]);
          badgeV = Number(pMid0[planeSpec.vAxis]);
        } else if (dPts.length) {
          [badgeU, badgeV] = dPts[0];
        }
        const totalBadge = draftStats ? `${dState.draftMark} · ${draftStats.nos}×T${dState.draftDia}` : `${dState.draftMark} (click inside concrete)`;
        body += `<rect x="${(xf.tx(badgeU) + 10).toFixed(1)}" y="${(xf.ty(badgeV) + 5).toFixed(1)}" width="${Math.max(82, totalBadge.length * 6.5).toFixed(0)}" height="16" rx="4" fill="#0f172a" fill-opacity="0.88" pointer-events="none"/>`;
        body += `<text x="${(xf.tx(badgeU) + 16).toFixed(1)}" y="${(xf.ty(badgeV) + 16).toFixed(1)}" fill="#fef08a" font-size="9.5" font-weight="800" font-family="monospace" pointer-events="none">${esc(totalBadge)}</text>`;
      } else {
        // Preview arrayed copies in 2D when an in-plane editable path (Circle / Rect / Arc / Polyline / Line) is active!
        if (activePathShape !== "none" && dPts.length >= 2) {
          const shapeStats = estimateDraftStats(dState, planeSpec, studioState);
          if (shapeStats && Array.isArray(shapeStats.polylines) && shapeStats.polylines.length > 1) {
            shapeStats.polylines.forEach((pl, pi) => {
              if (pi > 80) return;
              const qStr = pl.map(pt => `${xf.tx(Number(pt[planeSpec.uAxis])).toFixed(1)},${xf.ty(Number(pt[planeSpec.vAxis])).toFixed(1)}`).join(" ");
              body += `<polyline points="${qStr}" fill="none" stroke="${esc(dState.draftColor)}" stroke-width="1.9" stroke-opacity="0.48" stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>`;
            });
          }
        }
        // Render LIVE ARC/CIRCLE-EXPANDED HOOKED POLYLINE + Vertical Z-Axis Rotation + Reference Pivot (K-95 + K-96!)
        const expandedDrawPts = dPts.length >= 2
          ? expandPolylineWithArcsUV(dPts, dState.draftSegArcs, 18)
          : dPts;
        const hookedDrawPts = expandedDrawPts.length >= 2
          ? applyEndHooksToPolylineUV(expandedDrawPts, dState.draftDia, cloneHookMeta(dState), planeSpec)
          : expandedDrawPts;
        const rotZDeg = Number(dState.rotZDeg || 0);
        const hasRotZ = isFinite(rotZDeg) && Math.abs(rotZDeg % 360) > 1e-4;
        const xform = (dPts.length >= 2) ? transformBarPts3DWithDepthAndRotZ(hookedDrawPts, planeSpec, dState) : null;
        if (hasRotZ && xform && xform.pts3D && xform.pts3D.length >= 2) {
          // Dashed original unrotated polyline + solid live Z-rotated projection!
          const origStr = hookedDrawPts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
          body += `<polyline points="${origStr}" fill="none" stroke="${esc(dState.draftColor)}" stroke-width="1.8" stroke-dasharray="4,4" stroke-opacity="0.48" pointer-events="none"/>`;
          const rotProjStr = xform.pts3D.map(p3 => `${xf.tx(Number(p3[planeSpec.uAxis])).toFixed(1)},${xf.ty(Number(p3[planeSpec.vAxis])).toFixed(1)}`).join(" ");
          body += `<polyline points="${rotProjStr}" fill="none" stroke="${esc(dState.draftColor)}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>`;
          if (dState.mirrorX && planeSpec.uAxis === 0) {
            const mRotStr = xform.pts3D.map(p3 => `${xf.tx(-Number(p3[planeSpec.uAxis])).toFixed(1)},${xf.ty(Number(p3[planeSpec.vAxis])).toFixed(1)}`).join(" ");
            body += `<polyline points="${mRotStr}" fill="none" stroke="${esc(dState.draftColor)}" stroke-width="2.4" stroke-dasharray="6,3" stroke-opacity="0.72" pointer-events="none"/>`;
          }
        } else {
          const pStr = hookedDrawPts.map(([u, v]) => `${xf.tx(u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
          body += `<polyline points="${pStr}" fill="none" stroke="${esc(dState.draftColor)}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>`;
          if (dState.mirrorX && planeSpec.uAxis === 0) {
            const mStr = hookedDrawPts.map(([u, v]) => `${xf.tx(-u).toFixed(1)},${xf.ty(v).toFixed(1)}`).join(" ");
            body += `<polyline points="${mStr}" fill="none" stroke="${esc(dState.draftColor)}" stroke-width="2.4" stroke-dasharray="6,3" stroke-opacity="0.72" pointer-events="none"/>`;
          }
        }
        // Highlight auto-hook tips if hooks are active
        if (hookedDrawPts.length > expandedDrawPts.length) {
          const t0 = hookedDrawPts[0], t1 = hookedDrawPts[hookedDrawPts.length - 1];
          body += `<circle cx="${xf.tx(t0[0]).toFixed(1)}" cy="${xf.ty(t0[1]).toFixed(1)}" r="3.8" fill="#f59e0b" stroke="#0f172a" stroke-width="1.1" pointer-events="none"/>`;
          body += `<circle cx="${xf.tx(t1[0]).toFixed(1)}" cy="${xf.ty(t1[1]).toFixed(1)}" r="3.8" fill="#f59e0b" stroke="#0f172a" stroke-width="1.1" pointer-events="none"/>`;
        }
        const segArcs = Array.isArray(dState.draftSegArcs) ? dState.draftSegArcs : [];
        for (let i = 0; i < dPts.length - 1; i++) {
          const a = dPts[i], b = dPts[i + 1];
          const arcObj = segArcs[i];
          const bVal = arcObj && isFinite(Number(arcObj.bulge)) ? Number(arcObj.bulge) : 0;
          if (Math.abs(bVal) > 1e-4) {
            // Draggable Violet Mid-Arc Bulge Handle + Arc Radius pill (Right-click to straighten!)
            const am = computeArcMidpointUV(a, b, bVal);
            const ax = xf.tx(am.u), ay = xf.ty(am.v);
            const aLbl = `R${Math.round(am.radius)} · ${Math.round(am.arcLen)}`;
            const bw = Math.max(54, aLbl.length * 5.8);
            body += `<rect x="${(ax - 0.5 * bw).toFixed(1)}" y="${(ay - 21).toFixed(1)}" width="${bw.toFixed(0)}" height="12" rx="3" fill="#5b21b6" fill-opacity="0.90" pointer-events="none"/>`;
            body += `<text x="${ax.toFixed(1)}" y="${(ay - 12).toFixed(1)}" fill="#fef08a" font-size="8.4" font-weight="800" font-family="monospace" text-anchor="middle" pointer-events="none">${aLbl}</text>`;
            body += `<rect x="${(ax - 5.5).toFixed(1)}" y="${(ay - 5.5).toFixed(1)}" width="11" height="11" rx="2" fill="#8b5cf6" stroke="#ffffff" stroke-width="1.8" transform="rotate(45 ${ax.toFixed(1)} ${ay.toFixed(1)})" style="cursor:grab" data-md-archandle="${i}" title="Drag to bend arc · Right-click to straighten to line"/>`;
          } else {
            const segL = Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]));
            const mx = 0.5 * (xf.tx(a[0]) + xf.tx(b[0])), my = 0.5 * (xf.ty(a[1]) + xf.ty(b[1]));
            if (segL >= 45) {
              body += `<rect x="${(mx - 20).toFixed(1)}" y="${(my - 19).toFixed(1)}" width="40" height="12" rx="3" fill="#0f172a" fill-opacity="0.82" pointer-events="none"/>`;
              body += `<text x="${mx.toFixed(1)}" y="${(my - 10).toFixed(1)}" fill="#fef08a" font-size="8.6" font-weight="700" font-family="monospace" text-anchor="middle" pointer-events="none">${segL}</text>`;
            }
            if (segL >= 30) {
              // Tiny clickable/draggable mid-segment node to convert ANY straight polyline segment into a smooth circular arc!
              body += `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="4.2" fill="#ede9fe" stroke="#7c3aed" stroke-width="1.5" style="cursor:grab" data-md-archandle="${i}" title="Drag to bend this segment into an Arc curve"/>`;
            }
          }
        }
        dPts.forEach(([u, v], vi) => {
          body += `<circle cx="${xf.tx(u).toFixed(1)}" cy="${xf.ty(v).toFixed(1)}" r="5.5" fill="#ffffff" stroke="#d97706" stroke-width="2.2" style="cursor:grab" data-md-vtx="${vi}"/>`;
        });
        // Magenta Reference Pivot marker whenever RotZ != 0, custom pivot, or picking pivot!
        if (hasRotZ || dState.refPtMode === "custom" || dState.pickingRefPt) {
          const pivUV = resolveRefPivotUV(dPts, dState, planeSpec);
          const px = xf.tx(pivUV[0]), py = xf.ty(pivUV[1]);
          body += `<g pointer-events="none">
            <circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="8.5" fill="#d946ef" fill-opacity="0.16" stroke="#c026d3" stroke-width="1.8"/>
            <line x1="${(px - 11).toFixed(1)}" y1="${py.toFixed(1)}" x2="${(px + 11).toFixed(1)}" y2="${py.toFixed(1)}" stroke="#c026d3" stroke-width="1.6"/>
            <line x1="${px.toFixed(1)}" y1="${(py - 11).toFixed(1)}" x2="${px.toFixed(1)}" y2="${(py + 11).toFixed(1)}" stroke="#c026d3" stroke-width="1.6"/>
            <rect x="${(px + 10).toFixed(1)}" y="${(py - 18).toFixed(1)}" width="${hasRotZ ? 128 : 96}" height="15" rx="3.5" fill="#701a75" fill-opacity="0.92"/>
            <text x="${(px + 14).toFixed(1)}" y="${(py - 7.5).toFixed(1)}" fill="#fdf4ff" font-size="8.8" font-weight="800" font-family="monospace">⊕ PIVOT${hasRotZ ? ` · RotZ ${round1(rotZDeg)}°` : ""}</text>
          </g>`;
        }
      }
    } else if (!isStirrupAuto && (dState.refPtMode === "custom" || dState.pickingRefPt) && Array.isArray(dState.customRefUV)) {
      const [pu, pv] = dState.customRefUV;
      const px = xf.tx(pu), py = xf.ty(pv);
      body += `<g pointer-events="none">
        <circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="8.5" fill="#d946ef" fill-opacity="0.16" stroke="#c026d3" stroke-width="1.8"/>
        <line x1="${(px - 11).toFixed(1)}" y1="${py.toFixed(1)}" x2="${(px + 11).toFixed(1)}" y2="${py.toFixed(1)}" stroke="#c026d3" stroke-width="1.6"/>
        <line x1="${px.toFixed(1)}" y1="${(py - 11).toFixed(1)}" x2="${px.toFixed(1)}" y2="${(py + 11).toFixed(1)}" stroke="#c026d3" stroke-width="1.6"/>
      </g>`;
    }

    // Always render Cyan Editable Array Path + Draggable Handles ON TOP so grabbing handles is effortless!
    if (!isStirrupAuto) body += renderEditablePathMarkup(dState, xf);

    // 6. Crisp Top Header & Bottom Status Strip
    const axLblU = planeSpec.uAxis === 0 ? "X" : (planeSpec.uAxis === 1 ? "Y" : "Z");
    const axLblV = planeSpec.vAxis === 0 ? "X" : (planeSpec.vAxis === 1 ? "Y" : "Z");
    const axLblN = planeSpec.nAxis === 0 ? "X" : (planeSpec.nAxis === 1 ? "Y" : "Z");
    const compactHud = W < 1060;
    const cursorTxt = dState.pickingRefPt
      ? (compactHud ? `🎯 CLICK CANVAS FOR PIVOT (${axLblU},${axLblV})` : `🎯 CLICK CANVAS TO SET ROTATION & PLACEMENT PIVOT (${axLblU}, ${axLblV})`)
      : (dState.hoverCursorUV
          ? `${axLblU}=${round1(dState.hoverCursorUV[0])}, ${axLblV}=${round1(dState.hoverCursorUV[1])} mm${dState.hoverSnapTag ? " · 🧲 " + dState.hoverSnapTag : ""}`
          : (isStirrupAuto
              ? `Pick longitudinal dots (${(dState.selectedBarDots || []).length} selected)`
              : (compactHud
                  ? `Grid ${dState.gridMm > 0 ? dState.gridMm + "mm" : "Free"} · Cover ${Math.round(cov)}mm`
                  : `Move mouse inside concrete · Grid = ${dState.gridMm > 0 ? dState.gridMm + "mm" : "Free"} · Auto-Cover = ${Math.round(cov)} mm`)));
    const modeHint = compactHud
      ? (dState.pickingRefPt
          ? "Click canvas to set pivot"
          : (isStirrupAuto
              ? "Click/Drag dots · Enter=Add"
              : (dState.tool === "sketch"
                  ? "Click / @len<deg · Enter=Add · Wheel=Zoom"
                  : (dState.tool === "point"
                      ? "Click concrete for dots · Enter=Add"
                      : (dState.tool === "erase" ? "Click bar to delete" : "Click bar to edit · Drag handles")))))
      : (dState.pickingRefPt
          ? "CLICK anywhere on canvas to pick Reference Pivot point for Depth & Z-Rotation"
          : (isStirrupAuto
              ? "CLICK dots, Pick a Girder chip, or DRAG box -> choose Stirrup Kind -> ENTER / Auto-Place"
              : (activePathShape === "circle"
                  ? "DRAG cyan CTR diamond to move · DRAG R handle to resize circle · ENTER to add"
                  : (activePathShape === "rect"
                      ? "DRAG any cyan corner (C1-C4) to reshape rectangle / perimeter · ENTER to add"
                      : (activePathShape === "arc"
                          ? "DRAG cyan START / ARC / END handles to bend circular arc · ENTER to add"
                          : (activePathShape === "polyline"
                              ? "CLICK canvas to add path corner · DRAG cyan P1..Pn handles · Right-Click handle to delete"
                              : (dState.tool === "sketch"
                                  ? "LEFT-CLICK vertices or type @len<deg in AutoCAD Polyline bar · DOUBLE-CLICK or ENTER to add"
                                  : (dState.tool === "point"
                                      ? (dState.dotMode === "row_2click"
                                          ? "CLICK Start Point -> CLICK End Point to place a row of dots"
                                          : (dState.dotMode === "horiz_row" || dState.dotMode === "vert_col"
                                              ? "CLICK inside concrete to auto-fit full dot row/column · Drag orange ring to move"
                                              : "LEFT-CLICK inside concrete to place 1 or more dots · Arrow keys nudge · ENTER to add"))
                                      : (dState.tool === "erase"
                                          ? "LEFT-CLICK any bar on canvas (red highlight) to remove it"
                                          : (dState.tool === "array_path"
                                              ? "CLICK Path Start -> CLICK Path End on canvas (or drag cyan handles)"
                                              : "CLICK any bar to quick-edit · DRAG orange/cyan handles to reshape"))))))))));

    const gridLbl = dState.gridMm > 0 ? `GRID ${dState.gridMm}mm` : "GRID FREE";
    const tanLbl = dState.tangentSnap ? "TAN SNAP ON" : "TAN OFF";
    const syncLbl = `3D SYNC: ${syncedVisibleGroups} grp${offPlaneShownCount > 0 ? ` (+${offPlaneShownCount} off-plane)` : ""}`;
    const isPointDraft = dState.draftMode === "point";
    const depLbl = (!isStirrupAuto && !isPointDraft && dState.placeDepthMm != null && String(dState.placeDepthMm).trim() !== "")
      ? ` · ${axLblN}=${Math.round(Number(dState.placeDepthMm))}mm`
      : "";
    const rotLbl = (!isStirrupAuto && !isPointDraft && Math.abs(Number(dState.rotZDeg || 0)) > 1e-4)
      ? ` · RotZ=${round1(dState.rotZDeg)}°`
      : "";
    const isDarkHdr = dState.cadTheme === "dark";
    const hdrBg = isDarkHdr ? "#0f172a" : "#f8fafc";
    const hdrLine = isDarkHdr ? "#334155" : "#cbd5e1";
    const hdrTxt = isDarkHdr ? "#f1f5f9" : "#0f172a";
    const hdrGreen = isDarkHdr ? "#34d399" : "#059669";
    const hdrCur = dState.pickingRefPt ? (isDarkHdr ? "#f0abfc" : "#a21caf") : (isDarkHdr ? "#38bdf8" : "#0369a1");
    const hdrHint = isDarkHdr ? "#94a3b8" : "#475569";
    body += `<rect x="0" y="0" width="${W}" height="28" fill="${hdrBg}"/><line x1="0" y1="28" x2="${W}" y2="28" stroke="${hdrLine}" stroke-width="1"/>`;
    body += `<text x="14" y="18" fill="${hdrTxt}" font-size="11.5" font-weight="800" font-family="system-ui,Segoe UI,sans-serif">${esc(planeSpec.title)} · ${syncLbl}${depLbl}${rotLbl}</text>`;
    body += `<text x="${W - 14}" y="18" fill="${hdrGreen}" font-size="10.4" font-weight="700" font-family="monospace" text-anchor="end">ZOOM ${Math.round((xf.zoom || 1) * 100)}% · ${gridLbl} · ${tanLbl} · ${dState.autoCover ? `COVER ${Math.round(cov)}mm` : "FREE"}</text>`;

    body += `<rect x="0" y="${H - 28}" width="${W}" height="28" fill="${hdrBg}"/><line x1="0" y1="${H - 28}" x2="${W}" y2="${H - 28}" stroke="${hdrLine}" stroke-width="1"/>`;
    body += `<text id="md-cursor-text" x="14" y="${H - 10}" fill="${hdrCur}" font-size="11" font-weight="700" font-family="monospace">${esc(cursorTxt)}</text>`;
    body += `<text x="${W - 14}" y="${H - 10}" fill="${hdrHint}" font-size="10.2" font-family="system-ui,Segoe UI,sans-serif" text-anchor="end">${esc(modeHint)}${compactHud ? "" : " · Wheel=Zoom · Right-Drag=Pan"}</text>`;

    return body;
  }

  function renderInteractiveCanvasSvg(dState, studioState, compiledSprayGroups) {
    const { W, H } = getCanvasDimensions(dState);
    const cid = studioState.activeComp;
    const visP = cid === "pile_cap" ? { ...studioState.params, pileLen: 3200 } : studioState.params;
    const planeSpec = getPlaneSpecForDesigner(cid, visP, dState.plane, dState.slicePosRatio);
    const xf = buildCanvasTransform(planeSpec, W, H, dState);
    const cov = Math.max(20, Number(dState.coverOverrideMm || studioState.cover || 50));
    const effCov = cov + Number(dState.stirrupClearanceMm || 0) + 0.5 * Number(dState.draftDia || 16);
    const baseMarkup = renderCanvasBaseMarkup(dState, studioState, compiledSprayGroups, xf, planeSpec, effCov);
    const liveMarkup = renderLiveOverlayMarkup(dState, xf, planeSpec);
    const svgBg = dState.cadTheme === "dark" ? "#0b1220" : "#ffffff";

    return {
      xf,
      planeSpec,
      effCov,
      svg: `<svg id="rs-mouse-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="width:100%;height:100%;display:block;background:${svgBg};user-select:none;cursor:${dState.isPanning ? "grabbing" : (dState.pickingRefPt ? "crosshair" : (dState.tool === "erase" ? "not-allowed" : (dState.tool === "select" ? "default" : "crosshair")))}" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <marker id="mdArr" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#0284c7"/>
          </marker>
        </defs>
        <g id="md-base-layer">${baseMarkup}</g>
        <g id="md-live-overlay" pointer-events="none">${liveMarkup}</g>
      </svg>`,
    };
  }

  // =========================================================================
  // 6. FULL-SCREEN CAD WORKSPACE HTML + ZERO-DROP EVENT BINDING (100vw x 100vh)
  // =========================================================================
  function renderDesignerPanelHTML(dState, studioState, compiledSprayGroups) {
    const cid = studioState.activeComp;
    const visP = cid === "pile_cap" ? { ...studioState.params, pileLen: 3200 } : studioState.params;
    const { svg, planeSpec } = renderInteractiveCanvasSvg(dState, studioState, compiledSprayGroups);
    const zones = getZonesForComponent(cid, visP);
    if (!dState.zoneId || !zones.some(z => z.id === dState.zoneId)) dState.zoneId = zones[0].id;
    const stats = estimateDraftStats(dState, planeSpec, studioState);
    const isStirrupAuto = dState.tool === "stirrup_auto";
    const isPointMode = !isStirrupAuto && dState.draftMode === "point";
    const dm = dState.dotMode || "click";
    const isShapePathDot = isPointMode && ["circle", "rect", "arc", "polyline"].includes(dm);
    const isCircularComp = cid === "pier_circ" || cid === "well_caisson" || cid === "pile_cap";
    const activePathShape = getActiveEditablePathShape(dState);
    const stKindSpec = AUTO_STIRRUP_KINDS.find(k => k.id === (dState.autoStirrupKind || "closed_rect")) || AUTO_STIRRUP_KINDS[0];
    const selDots = Array.isArray(dState.selectedBarDots) ? dState.selectedBarDots : [];
    const canAdd = isStirrupAuto
      ? (selDots.length >= stKindSpec.minDots && Boolean(stats))
      : (isPointMode
          ? (isShapePathDot ? Boolean(stats) : (dm === "row_2click" ? dState.draftPtsUV.length >= 2 : dState.draftPtsUV.length >= 1))
          : dState.draftPtsUV.length >= 2);
    const isEditingCustom = dState.selectedTarget && dState.selectedTarget.source === "custom";
    const editingLayer = (!isStirrupAuto && dState.selectedTarget && dState.selectedTarget.source === "layer")
      ? (studioState.layers || [])[dState.selectedTarget.idx]
      : null;
    const zoomPct = Math.round(clamp(Number(dState.zoom || 1), 0.5, 8.0) * 100);
    const opacPct = Math.round(clamp(Number(dState.preview3dOpacity != null ? dState.preview3dOpacity : 0.22), 0, 0.90) * 100);

    const diaOpts = DIAS.map(d => `<option value="${d}" ${Number(dState.draftDia) === d ? "selected" : ""}>T${d}</option>`).join("");
    const stDiaOpts = DIAS.filter(d => d <= 25).map(d => `<option value="${d}" ${Number(dState.autoStirrupDia || 10) === d ? "selected" : ""}>T${d}</option>`).join("");
    const zoneOpts = zones.map(z => `<option value="${esc(z.id)}" ${dState.zoneId === z.id ? "selected" : ""}>${esc(z.label)}</option>`).join("");

    // Grid increment selector (presets + custom numeric mm)
    const curGrid = Number(dState.gridMm != null ? dState.gridMm : 25);
    const isPresetGrid = curGrid === 0 || GRID_PRESETS.some(g => Math.abs(g - curGrid) < 0.05);
    const gridSelOpts = [
      ...GRID_PRESETS.map(g => `<option value="${g}" ${Math.abs(g - curGrid) < 0.05 ? "selected" : ""}>${g} mm</option>`),
      `<option value="0" ${curGrid === 0 ? "selected" : ""}>Free (0)</option>`,
      ...(!isPresetGrid ? [`<option value="${curGrid}" selected>${curGrid} mm</option>`] : []),
    ].join("");

    const activeBarRows = [
      ...(studioState.layers || []).map((l, i) => ({ src: "layer", idx: i, mark: l.mark, dia: l.dia, lbl: l.mode === "spacing" ? `@ ${l.qty} c/c` : `${l.qty} nos`, color: l.color || "#2563eb", vis: l.visible !== false, desc: l.desc || "" })),
      ...(studioState.customSprayGroups || []).map((g, i) => ({
        src: "custom", idx: i, mark: g.mark, dia: g.dia_mm || 16,
        lbl: (g.array_path && g.array_path.kind === "points")
          ? `${(g.array_path.points || []).length * (g.mirror_x ? 2 : 1)} dots`
          : (g.array_path && g.array_path.kind === "circle_abs"
              ? `${g.array_path.closed !== false ? "⭕" : "⌒"} ${g.gap && g.gap.mode === "count" ? `${g.gap.count} nos` : `@ ${(g.gap && g.gap.gap_mm) || 150}`}`
              : (g.array_path && g.array_path.kind === "polyline_path"
                  ? `${g.array_path.closed ? "▢" : "📐"} ${g.gap && g.gap.mode === "count" ? `${g.gap.count} nos` : `@ ${(g.gap && g.gap.gap_mm) || 150}`}`
                  : (g.gap && g.gap.mode === "count" ? `${g.gap.count} nos` : (g.gap && g.gap.mode === "zoned_gap" ? `@ ${g.gap.end_gap_mm}/${g.gap.mid_gap_mm}` : `@ ${(g.gap && g.gap.gap_mm) || 150} c/c`)))),
        color: g.color || "#ec4899", vis: g.visible !== false, desc: g.desc || "",
      })),
    ];

    const shapePathVal = (dState.gapMode === "single" || dState.arrayKind === "single")
      ? "single"
      : (["circle", "rect", "arc", "polyline"].includes(dState.shapePathMode || "")
          ? dState.shapePathMode
          : (dState.arrayKind === "ring" ? "ring" : (dState.arrayKind === "helix" ? "helix" : (dState.arrayAxis || "perp"))));
    const isSingleShape = !isPointMode && shapePathVal === "single";
    const showDotSpacing = isPointMode && dm !== "click";
    const showToast = dState.toastText && (Date.now() - Number(dState.toastAt || 0) < 3500);

    // Compact Universal Hook-Shape Selector (1-Click Visual Bar-Ending Buttons + Preset + Independent Start/End + Side-Profile Preview!)
    const curHookPreset = dState.hookPreset || inferHookPreset(dState.startHook, dState.endHook);
    const showHookDetails = curHookPreset !== "none" || (dState.startHook && dState.startHook !== "none") || (dState.endHook && dState.endHook !== "none");
    const quickHookBtns = [
      { id: "none", lbl: "━ 0°", title: "Straight bar (no hooks)" },
      { id: "90_both_in", lbl: "┗ 90°", title: "90° L-bends at both ends" },
      { id: "135_both_in", lbl: "⤹ 135°", title: "135° seismic hooks at both ends" },
      { id: "180_both_in", lbl: "↩ 180°", title: "180° U-hooks at both ends" },
      { id: "45_both_in", lbl: "⟋ 45°", title: "45° bent-up cranks at both ends" },
    ];
    // Miniature side-profile preview SVG for longitudinal dot hooks so users see exact 3D end bends in 2D!
    const buildHookMiniSvg = (sh, eh, flip) => {
      const sign = flip ? -1 : 1;
      const drawEnd = (x, dir, hk) => {
        if (!hk || hk === "none") return "";
        const s = hk.endsWith("_out") ? -sign : sign;
        if (hk.startsWith("90")) return `<polyline points="${x},16 ${x},${16 - 10 * s}" fill="none" stroke="#d97706" stroke-width="2.2" stroke-linecap="round"/>`;
        if (hk.startsWith("135")) return `<polyline points="${x},16 ${x + dir * 7},${16 - 8 * s}" fill="none" stroke="#d97706" stroke-width="2.2" stroke-linecap="round"/>`;
        if (hk.startsWith("180")) return `<path d="M ${x},16 C ${x - dir * 6},16 ${x - dir * 6},${16 - 8 * s} ${x + dir * 7},${16 - 8 * s}" fill="none" stroke="#d97706" stroke-width="2.2" stroke-linecap="round"/>`;
        if (hk.startsWith("45")) return `<polyline points="${x},16 ${x - dir * 8},${16 - 8 * s}" fill="none" stroke="#d97706" stroke-width="2.2" stroke-linecap="round"/>`;
        return "";
      };
      return `<svg viewBox="0 0 180 32" style="width:100%;height:26px;background:#ffffff;border:1px solid #fde68a;border-radius:5px;display:block">
        <line x1="26" y1="16" x2="154" y2="16" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round"/>
        ${drawEnd(26, 1, sh)}${drawEnd(154, -1, eh)}
        <text x="90" y="29" fill="#92400e" font-size="7.5" font-weight="700" font-family="monospace" text-anchor="middle">3D End-Bend Profile (${esc(sh)} / ${esc(eh)})</text>
      </svg>`;
    };
    const curHookLenD = Number(dState.hookLenD || 0);
    const isPresetHookLenD = curHookLenD === 0 || HOOK_LEN_PRESETS.some(m => Math.abs(m - curHookLenD) < 0.05);
    const hookLenOptsHtml = [
      `<option value="0" ${curHookLenD === 0 ? "selected" : ""}>Auto</option>`,
      ...HOOK_LEN_PRESETS.map(m => `<option value="${m}" ${Math.abs(m - curHookLenD) < 0.05 ? "selected" : ""}>${m}d</option>`),
      ...(!isPresetHookLenD ? [`<option value="${curHookLenD}" selected>${curHookLenD}d</option>`] : []),
    ].join("");
    const activeHookDiaForReadout = isStirrupAuto ? Number(dState.autoStirrupDia || 10) : Number(dState.draftDia || 16);
    const hookLegMmReadout = curHookLenD > 0
      ? `${round1(Math.max(0.5 * activeHookDiaForReadout, curHookLenD * activeHookDiaForReadout))} mm`
      : `IRC Auto`;

    const hookBoxHtml = `
      <div style="padding:7px 8px;border-radius:7px;background:#fefce8;border:1px solid #fde047;display:flex;flex-direction:column;gap:5px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
          <span style="font-size:10.5px;font-weight:800;color:#854d0e">🪝 Bar Ending Shapes / Hooks</span>
          ${showHookDetails ? `<button type="button" class="dl-rs-btn" id="md-btn-hook-flip" style="padding:2px 7px;font-size:10px" title="Flip hook inward/outward direction">⇄ Flip</button>` : ""}
        </div>
        <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:3px">
          ${quickHookBtns.map(qb => `<button type="button" class="dl-rs-btn ${curHookPreset === qb.id ? "dl-rs-btn-pri" : ""}" data-md-quickhook="${qb.id}" style="padding:3px 2px;font-size:10px;font-weight:700;${curHookPreset === qb.id ? "background:#ca8a04;border-color:#a16207;color:#ffffff" : "background:#ffffff;border-color:#eab308;color:#713f12"}" title="${esc(qb.title)}">${qb.lbl}</button>`).join("")}
        </div>
        <select id="md-sel-hook-preset" style="width:100%;padding:4px 6px;border:1px solid #eab308;border-radius:5px;font-size:11px;font-weight:600;background:#ffffff;color:#0f172a">
          ${HOOK_PRESETS.map(hp => `<option value="${hp.id}" ${curHookPreset === hp.id ? "selected" : ""}>${esc(hp.label)}</option>`).join("")}
        </select>
        ${showHookDetails ? `
          ${isPointMode ? buildHookMiniSvg(dState.startHook || "none", dState.endHook || "none", Boolean(dState.hookFlip)) : ""}
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:5px">
            <label style="font-size:9.8px;color:#713f12">Start End
              <select id="md-sel-hook-start" style="width:100%;margin-top:2px;padding:3px 4px;border:1px solid #eab308;border-radius:5px;font-size:10.5px;background:#ffffff">
                ${SINGLE_HOOK_TYPES.map(ht => `<option value="${ht.id}" ${(dState.startHook || "none") === ht.id ? "selected" : ""}>${esc(ht.label)}</option>`).join("")}
              </select>
            </label>
            <label style="font-size:9.8px;color:#713f12">Far End
              <select id="md-sel-hook-end" style="width:100%;margin-top:2px;padding:3px 4px;border:1px solid #eab308;border-radius:5px;font-size:10.5px;background:#ffffff">
                ${SINGLE_HOOK_TYPES.map(ht => `<option value="${ht.id}" ${(dState.endHook || "none") === ht.id ? "selected" : ""}>${esc(ht.label)}</option>`).join("")}
              </select>
            </label>
          </div>
          <div style="display:grid;grid-template-columns:1fr 68px auto;gap:5px;align-items:end">
            <label style="font-size:9.8px;color:#713f12">End Size (1d–20d / Auto)
              <select id="md-sel-hook-lend" style="width:100%;margin-top:2px;padding:3px 4px;border:1px solid #eab308;border-radius:5px;font-size:10.5px;font-weight:700;background:#ffffff">
                ${hookLenOptsHtml}
              </select>
            </label>
            <label style="font-size:9.8px;color:#713f12">Custom ×d
              <input id="md-inp-hook-lend" type="number" min="0" max="50" step="0.5" value="${curHookLenD}" title="Enter any bar-end size in multiples of dia d (e.g. 1 = 1d, 1.5 = 1.5d, 3 = 3d; 0 = Auto)" style="width:100%;margin-top:2px;padding:3px 4px;border:1px solid #eab308;border-radius:5px;font-size:10.8px;font-weight:700;font-family:monospace;background:#ffffff;text-align:center"/>
            </label>
            <span style="font-family:monospace;font-size:9.8px;font-weight:800;color:#92400e;padding:4px 5px;background:#fef3c7;border-radius:5px;white-space:nowrap">${esc(hookLegMmReadout)}</span>
          </div>
        ` : ""}
      </div>`;

    // AutoCAD Polyline (PLINE: Line / Arc / Circle / Fillet) + Placement Depth + Vertical Z-Axis Rotation + Reference Pivot Card (K-95 + K-96!)
    const nAxisLbl = planeSpec.nAxis === 0 ? "X" : (planeSpec.nAxis === 1 ? "Y" : "Z");
    const uAxisLbl = planeSpec.uAxis === 0 ? "X" : (planeSpec.uAxis === 1 ? "Y" : "Z");
    const vAxisLbl = planeSpec.vAxis === 0 ? "X" : (planeSpec.vAxis === 1 ? "Y" : "Z");
    const effDepthVal = Math.round(getEffectivePlaceDepthMm(dState, planeSpec));
    const curRotZ = Number(dState.rotZDeg || 0);
    const curRefMode = dState.refPtMode || "first";
    const pivNow = resolveRefPivotUV(dState.draftPtsUV || [], dState, planeSpec);
    const isArcSegMode = dState.plineSegMode === "arc";
    const curvedSegCount = (Array.isArray(dState.draftSegArcs) ? dState.draftSegArcs : []).filter(a => a && Math.abs(Number(a.bulge || 0)) > 1e-4).length;
    const plineDepthRotHtml = (!isStirrupAuto && !isPointMode) ? `
      <div style="padding:7px 8px;border-radius:7px;background:#f5f3ff;border:1px solid #c4b5fd;display:flex;flex-direction:column;gap:6px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
          <span style="font-size:10.5px;font-weight:800;color:#5b21b6">📐 AutoCAD Polyline · Arc/Circle · Depth &amp; RotZ</span>
          <span style="font-family:monospace;font-size:9.8px;color:#6d28d9;font-weight:700">${(dState.draftPtsUV || []).length} pts${curvedSegCount > 0 ? ` · ${curvedSegCount} arc` : ""}</span>
        </div>
        <!-- AutoCAD PLINE Segment Mode (Line vs Arc) + Arc Radius + Flip Curve (K-96!) -->
        <div style="display:grid;grid-template-columns:1fr 1fr 64px auto;gap:4px;align-items:center">
          <button type="button" class="dl-rs-btn ${!isArcSegMode ? "dl-rs-btn-pri" : ""}" id="md-btn-seg-line" style="padding:3.5px 5px;font-size:10.5px;font-weight:700;${!isArcSegMode ? "background:#6d28d9;border-color:#5b21b6" : "background:#ffffff;border-color:#a78bfa;color:#5b21b6"}" title="AutoCAD PLINE Line mode (straight segments)">━ Line (L)</button>
          <button type="button" class="dl-rs-btn ${isArcSegMode ? "dl-rs-btn-pri" : ""}" id="md-btn-seg-arc" style="padding:3.5px 5px;font-size:10.5px;font-weight:700;${isArcSegMode ? "background:#7c3aed;border-color:#5b21b6" : "background:#ffffff;border-color:#a78bfa;color:#5b21b6"}" title="AutoCAD PLINE Arc mode — next clicks draw circular curves between polyline vertices! Drag violet mid-handles to bend any segment">⌒ Arc (A)</button>
          <input id="md-inp-arcrad" type="number" min="0" max="50000" step="25" value="${Math.round(Number(dState.plineArcRadiusMm || 0))}" placeholder="R Auto" title="Arc Radius R (mm) — 0 = Auto Tangent Curve" style="width:100%;padding:3px 4px;border:1px solid #a78bfa;border-radius:5px;font-size:10.5px;font-family:monospace;background:#ffffff;text-align:center"/>
          <button type="button" class="dl-rs-btn" id="md-btn-arc-flip" style="padding:3.5px 6px;font-size:10px;border-color:#a78bfa;color:#5b21b6" title="Flip Arc curve direction (CW / CCW)">⇄</button>
        </div>
        <!-- 1-Click AutoCAD Circle & Corner Fillet Bar -->
        <div style="display:grid;grid-template-columns:68px 1fr 1fr;gap:4px;align-items:center">
          <input id="md-inp-cirfil-r" type="number" min="10" max="20000" step="10" value="${Math.round(Number(dState.plineCircleRadMm || 250))}" title="Radius R (mm) for Circle hoop or Corner Fillet" style="width:100%;padding:3.5px 5px;border:1px solid #a78bfa;border-radius:5px;font-size:10.8px;font-weight:700;font-family:monospace;background:#ffffff;text-align:center"/>
          <button type="button" class="dl-rs-btn" id="md-btn-pline-circle" style="padding:3.5px 6px;font-size:10.5px;border-color:#7c3aed;color:#5b21b6;background:#ffffff;font-weight:700" title="Create a full closed circular rebar of Radius R at Pivot / last point">⭕ Circle (R)</button>
          <button type="button" class="dl-rs-btn" id="md-btn-pline-fillet" style="padding:3.5px 6px;font-size:10.5px;border-color:#7c3aed;color:#5b21b6;background:#ffffff;font-weight:700" title="AutoCAD FILLET: curve sharp corners of current polyline with Radius R">╭ Fillet (R)</button>
        </div>
        <div style="display:flex;gap:4px">
          <input id="md-inp-pline-cmd" type="text" value="${esc(dState.plineCmdInput || "")}" placeholder="@1200<45 | A | L | CIR 250 | F 80 | C" style="flex:1;padding:4px 6px;border:1px solid #a78bfa;border-radius:5px;font-size:11px;font-family:monospace;background:#ffffff;color:#0f172a" title="AutoCAD PLINE commands: @len<deg, @du,dv, u,v, A (Arc mode), L (Line mode), A @800<45, CIR 250, F 80 (Fillet), C (Close), U (Undo)"/>
          <button type="button" class="dl-rs-btn dl-rs-btn-pri" id="md-btn-pline-run" style="padding:3px 9px;font-size:11px;background:#7c3aed;border-color:#7c3aed;font-weight:800">+ Pt</button>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr auto;gap:4px;align-items:end">
          <label style="font-size:9.5px;color:#5b21b6">Seg Len (mm)<input id="md-inp-seglen" type="number" min="10" max="50000" step="25" value="${Math.round(Number(dState.plineSegLenMm || 500))}" style="width:100%;margin-top:1px;padding:3px 5px;border:1px solid #c4b5fd;border-radius:5px;font-size:11px;font-family:monospace;background:#ffffff"/></label>
          <label style="font-size:9.5px;color:#5b21b6">Angle (°)<input id="md-inp-segang" type="number" min="-360" max="360" step="5" value="${round1(Number(dState.plineSegAngDeg || 0))}" style="width:100%;margin-top:1px;padding:3px 5px;border:1px solid #c4b5fd;border-radius:5px;font-size:11px;font-family:monospace;background:#ffffff"/></label>
          <button type="button" class="dl-rs-btn" id="md-btn-add-seg" style="padding:4px 8px;font-size:10.5px;border-color:#7c3aed;color:#5b21b6;font-weight:700">+ Seg</button>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:5px">
          <label style="font-size:9.8px;color:#5b21b6;font-weight:700">Depth ${nAxisLbl} (mm)
            <input id="md-inp-depth" type="number" min="${Math.round(planeSpec.nMin - 5000)}" max="${Math.round(planeSpec.nMax + 5000)}" step="25" value="${effDepthVal}" style="width:100%;margin-top:2px;padding:4px 5px;border:1px solid #a78bfa;border-radius:5px;font-size:11.5px;font-weight:700;font-family:monospace;background:#ffffff" title="Placement depth along normal axis ${nAxisLbl} (${Math.round(planeSpec.nMin)}..${Math.round(planeSpec.nMax)} mm)"/>
          </label>
          <label style="font-size:9.8px;color:#5b21b6;font-weight:700">Rotate Z (°)
            <input id="md-inp-rotz" type="number" min="-180" max="180" step="5" value="${round1(curRotZ)}" style="width:100%;margin-top:2px;padding:4px 5px;border:1px solid #a78bfa;border-radius:5px;font-size:11.5px;font-weight:700;font-family:monospace;background:#ffffff" title="Rotation around vertical Z-axis passing through Reference Pivot"/>
          </label>
        </div>
        <div style="display:flex;justify-content:space-between;gap:4px;flex-wrap:wrap">
          <div style="display:flex;gap:3px">
            <button type="button" class="dl-rs-btn" data-md-depth-preset="min" style="padding:1.5px 5px;font-size:9.5px" title="Set depth to ${nAxisLbl} Min + Cover">${nAxisLbl} Min</button>
            <button type="button" class="dl-rs-btn" data-md-depth-preset="mid" style="padding:1.5px 5px;font-size:9.5px" title="Set depth to center">Mid</button>
            <button type="button" class="dl-rs-btn" data-md-depth-preset="max" style="padding:1.5px 5px;font-size:9.5px" title="Set depth to ${nAxisLbl} Max - Cover">${nAxisLbl} Max</button>
          </div>
          <div style="display:flex;gap:3px">
            ${[0, 30, 45, 90].map(a => `<button type="button" class="dl-rs-btn ${Math.abs(curRotZ - a) < 0.1 ? "dl-rs-btn-pri" : ""}" data-md-rotz-preset="${a}" style="padding:1.5px 5px;font-size:9.5px;${Math.abs(curRotZ - a) < 0.1 ? "background:#7c3aed;border-color:#7c3aed" : ""}">${a}°</button>`).join("")}
          </div>
        </div>
        <div style="display:grid;grid-template-columns:1fr auto;gap:4px;align-items:end">
          <label style="font-size:9.8px;color:#5b21b6;font-weight:700">Reference Point (Pivot)
            <select id="md-sel-refpt" style="width:100%;margin-top:2px;padding:4px 5px;border:1px solid #a78bfa;border-radius:5px;font-size:11px;font-weight:600;background:#ffffff">
              <option value="first" ${curRefMode === "first" ? "selected" : ""}>Start Point (P1)</option>
              <option value="center" ${curRefMode === "center" ? "selected" : ""}>Polyline Midpoint</option>
              <option value="last" ${curRefMode === "last" ? "selected" : ""}>End Point (Pn)</option>
              <option value="origin" ${curRefMode === "origin" ? "selected" : ""}>Component Origin (0,0)</option>
              <option value="custom" ${curRefMode === "custom" ? "selected" : ""}>Custom / Canvas Pivot</option>
            </select>
          </label>
          <button type="button" class="dl-rs-btn ${dState.pickingRefPt ? "dl-rs-btn-pri" : ""}" id="md-btn-pick-refpt" style="padding:4px 8px;font-size:10.5px;${dState.pickingRefPt ? "background:#c026d3;border-color:#a21caf;font-weight:800" : "border-color:#c026d3;color:#86198f;font-weight:700"}" title="Click on canvas to set exact rotation & placement pivot">🎯 ${dState.pickingRefPt ? "Click Canvas..." : "Pick Pivot"}</button>
        </div>
        ${curRefMode === "custom" ? `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:5px">
            <label style="font-size:9.5px;color:#86198f">Pivot ${uAxisLbl} (mm)<input id="md-inp-refu" type="number" step="10" value="${round1(pivNow[0])}" style="width:100%;margin-top:1px;padding:3px 5px;border:1px solid #e879f9;border-radius:5px;font-size:11px;font-family:monospace;background:#ffffff"/></label>
            <label style="font-size:9.5px;color:#86198f">Pivot ${vAxisLbl} (mm)<input id="md-inp-refv" type="number" step="10" value="${round1(pivNow[1])}" style="width:100%;margin-top:1px;padding:3px 5px;border:1px solid #e879f9;border-radius:5px;font-size:11px;font-family:monospace;background:#ffffff"/></label>
          </div>
        ` : `<div style="font-size:9.8px;color:#6d28d9;font-family:monospace">⊕ Pivot: ${uAxisLbl}=${round1(pivNow[0])}, ${vAxisLbl}=${round1(pivNow[1])}, ${nAxisLbl}=${effDepthVal} mm</div>`}
      </div>` : "";

    // Compact inline editor strip ONLY when an editable geometric path (Circle / Rect / Arc / Polyline) is active!
    let editablePathStripHtml = "";
    if (activePathShape === "circle" && dState.pathCircleUV) {
      editablePathStripHtml = `
        <div style="padding:7px 8px;border-radius:7px;background:#f0f9ff;border:1px solid #7dd3fc;display:flex;flex-direction:column;gap:6px">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
            <span style="font-size:10.5px;font-weight:800;color:#0369a1">⭕ Editable Circle Path</span>
            <button type="button" class="dl-rs-btn" id="md-btn-reset-path" style="padding:2px 7px;font-size:10.5px">↻ Reset</button>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
            <label style="font-size:10px;color:#0369a1">Radius R (mm)<input id="md-inp-prad" type="number" min="25" max="12000" step="10" value="${Math.round(dState.pathCircleUV.r)}" style="width:100%;margin-top:2px;padding:4px 6px;border:1px solid #7dd3fc;border-radius:5px;font-size:11.5px;font-weight:700"/></label>
            <div style="font-size:10px;color:#0c4a6e;align-self:center;line-height:1.35">Drag cyan <b>CTR</b> to move or <b>R</b> handle to resize.</div>
          </div>
          ${!isPointMode ? `<label style="display:flex;align-items:center;gap:6px;font-size:11px;color:#0c4a6e;cursor:pointer"><input type="checkbox" id="md-chk-protate" ${dState.rotateAlongPath ? "checked" : ""}/><span>↻ Rotate bar radially along circle</span></label>` : ""}
        </div>`;
    } else if (activePathShape === "rect") {
      editablePathStripHtml = `
        <div style="padding:7px 8px;border-radius:7px;background:#f0f9ff;border:1px solid #7dd3fc;display:flex;align-items:center;justify-content:space-between;gap:6px">
          <span style="font-size:10.5px;color:#0369a1"><b>▢ Editable Rect/Quad:</b> Drag cyan <b>C1–C4</b> corners</span>
          <button type="button" class="dl-rs-btn" id="md-btn-reset-path" style="padding:2px 7px;font-size:10.5px;flex-shrink:0">↻ Reset</button>
        </div>`;
    } else if (activePathShape === "arc") {
      editablePathStripHtml = `
        <div style="padding:7px 8px;border-radius:7px;background:#f0f9ff;border:1px solid #7dd3fc;display:flex;flex-direction:column;gap:5px">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
            <span style="font-size:10.5px;font-weight:800;color:#0369a1">⌒ Editable Circular Arc</span>
            <div style="display:flex;gap:4px">
              <button type="button" class="dl-rs-btn" id="md-btn-flip-arc" style="padding:2px 7px;font-size:10.5px">⇅ Flip</button>
              <button type="button" class="dl-rs-btn" id="md-btn-reset-path" style="padding:2px 7px;font-size:10.5px">↻ Reset</button>
            </div>
          </div>
          <div style="font-size:10px;color:#0c4a6e">Drag cyan <b>START</b>, <b>ARC</b> (bulge) &amp; <b>END</b> handles on canvas.</div>
          ${!isPointMode ? `<label style="display:flex;align-items:center;gap:6px;font-size:11px;color:#0c4a6e;cursor:pointer"><input type="checkbox" id="md-chk-protate" ${dState.rotateAlongPath ? "checked" : ""}/><span>↻ Rotate bar along arc</span></label>` : ""}
        </div>`;
    } else if (activePathShape === "polyline") {
      editablePathStripHtml = `
        <div style="padding:7px 8px;border-radius:7px;background:#f0f9ff;border:1px solid #7dd3fc;display:flex;flex-direction:column;gap:5px">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:4px;flex-wrap:wrap">
            <span style="font-size:10.5px;font-weight:800;color:#0369a1">📐 Polyline (${(dState.pathPolyUV || []).length} pts)</span>
            <div style="display:flex;gap:3px">
              <button type="button" class="dl-rs-btn" data-md-pathpreset="l_path" style="padding:2px 6px;font-size:10px">┗ L</button>
              <button type="button" class="dl-rs-btn" data-md-pathpreset="u_path" style="padding:2px 6px;font-size:10px">⊔ U</button>
              <button type="button" class="dl-rs-btn" id="md-btn-undo-pathpt" style="padding:2px 6px;font-size:10px" title="Undo last path vertex">↩</button>
              <button type="button" class="dl-rs-btn" id="md-btn-reset-path" style="padding:2px 6px;font-size:10px">↻</button>
            </div>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
            <label style="display:flex;align-items:center;gap:5px;font-size:10.5px;color:#0c4a6e;cursor:pointer"><input type="checkbox" id="md-chk-pclosed" ${dState.pathClosed ? "checked" : ""}/><span>↺ Closed Loop</span></label>
            ${!isPointMode ? `<button type="button" class="dl-rs-btn ${dState.tool === "array_path" ? "dl-rs-btn-pri" : ""}" id="md-btn-add-pathvtx" style="padding:2px 7px;font-size:10.5px">+ Click Canvas to Add Pt</button>` : `<span style="font-size:10px;color:#0369a1">Click canvas to add · Drag P1..Pn</span>`}
          </div>
        </div>`;
    }

    // Extract available dots by Mark & Sub-Zone (e.g. Girder 1 / Girder 2 / Girder 3) for 1-click bar selection!
    const availSnapGeo = isStirrupAuto ? extractCanvasSnapGeometry(dState, studioState, compiledSprayGroups, planeSpec) : { dots: [] };
    const dotMarksMap = {};
    (availSnapGeo.dots || []).forEach(dt => {
      if (!dotMarksMap[dt.mark]) dotMarksMap[dt.mark] = { mark: dt.mark, count: 0, dia: dt.dia, color: dt.color };
      dotMarksMap[dt.mark].count += 1;
    });
    const dotMarkList = Object.values(dotMarksMap);
    const subZones = isStirrupAuto ? clusterDotsBySubZone(cid, visP, availSnapGeo.dots || []) : [];
    const girderZones = subZones.filter(z => String(z.id || "").startsWith("girder_"));
    const crosstiePairsCount = (isStirrupAuto && dState.autoStirrupKind === "crosstie" && selDots.length >= 4)
      ? pairOppositeDots(selDots).length
      : 0;

    const quickBarHtml = isStirrupAuto
      ? `<div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap">
          <span style="font-size:11px;font-weight:800;color:#047857">STIRRUP KIND:</span>
          ${AUTO_STIRRUP_KINDS.map(k => `<button type="button" class="dl-rs-btn ${(dState.autoStirrupKind || "closed_rect") === k.id ? "dl-rs-btn-pri" : ""}" style="padding:4px 7px;font-size:11px" data-md-stkind="${k.id}">${esc(k.label.split(" ").slice(0, 2).join(" "))}</button>`).join("")}
        </div>
        <div style="display:flex;gap:5px">
          <button type="button" class="dl-rs-btn" id="md-btn-st-selall" style="padding:4px 8px;font-size:11px" title="Select all longitudinal bar dots">☑ All (${(availSnapGeo.dots || []).length})</button>
          <button type="button" class="dl-rs-btn" id="md-btn-st-selhull" style="padding:4px 8px;font-size:11px" title="Select outer perimeter bars">⬡ Perimeter</button>
          <button type="button" class="dl-rs-btn" id="md-btn-st-clear" style="padding:4px 8px;font-size:11px">✕ Clear</button>
        </div>`
      : (isPointMode
          ? `<div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap">
              <span style="font-size:11px;font-weight:800;color:#475569">QUICK DOTS:</span>
              <select id="md-sel-zone" style="width:auto;min-width:148px;padding:4px 8px;border-radius:6px;border:1px solid #cbd5e1;font-size:11.5px;background:#f8fafc;color:#0f172a;font-weight:600">${zoneOpts}</select>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-dotpreset="dots_bot">⋯ Bottom</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-dotpreset="dots_top">⋯ Top</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-dotpreset="dots_col">⋮ Face</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px;border-color:#0284c7;color:#0369a1;font-weight:700" data-md-dotpreset="dots_circle" title="Editable Circle Array Path">⭕ Circle</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px;border-color:#0284c7;color:#0369a1;font-weight:700" data-md-dotpreset="dots_rect" title="Editable Rectangle Perimeter Path">▢ Rect</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px;border-color:#0284c7;color:#0369a1;font-weight:700" data-md-dotpreset="dots_arc" title="Editable 3-Point Circular Arc Path">⌒ Arc</button>
              ${cid === "solid_slab" ? `<button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px;border-color:#059669;color:#047857;font-weight:700" data-md-dotpreset="dots_cb">🛡 Barrier</button>` : ""}
            </div>
            <div style="display:flex;gap:5px">
              <button type="button" class="dl-rs-btn" id="md-btn-undo-pt" style="padding:4px 8px;font-size:11.5px" title="Remove last dot">↩ Undo</button>
              <button type="button" class="dl-rs-btn" id="md-btn-clear-pts" style="padding:4px 8px;font-size:11.5px">✕ Clear</button>
            </div>`
          : `<div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap">
              <span style="font-size:11px;font-weight:800;color:#475569">QUICK SHAPE:</span>
              <select id="md-sel-zone" style="width:auto;min-width:148px;padding:4px 8px;border-radius:6px;border:1px solid #cbd5e1;font-size:11.5px;background:#f8fafc;color:#0f172a;font-weight:600">${zoneOpts}</select>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-preset="straight_bot">━ Straight</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-preset="l_bar">┗ L-Bar</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-preset="u_bar">⊔ U-Bar</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-preset="stirrup_135">▢ 135° Tie</button>
              <button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-preset="crank_45">⟋ Crank</button>
              ${cid === "solid_slab" ? `<button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px;border-color:#059669;color:#047857;font-weight:700" data-md-preset="cb_loop">🛡 Barrier</button>` : ""}
              ${isCircularComp ? `<button type="button" class="dl-rs-btn" style="padding:4px 8px;font-size:11.5px" data-md-preset="circ_hoop">⭕ Ring</button>` : ""}
            </div>
            <div style="display:flex;gap:5px">
              <button type="button" class="dl-rs-btn" id="md-btn-close-loop" style="padding:4px 8px;font-size:11.5px" title="Close loop with 135° seismic hooks">↺ Close 135°</button>
              <button type="button" class="dl-rs-btn" id="md-btn-undo-pt" style="padding:4px 8px;font-size:11.5px" title="Undo last vertex">↩ Undo</button>
              <button type="button" class="dl-rs-btn" id="md-btn-clear-pts" style="padding:4px 8px;font-size:11.5px">✕ Clear</button>
            </div>`);

    const stHookPreset = dState.autoStirrupHookPreset || inferHookPreset(dState.autoStirrupStartHook, dState.autoStirrupEndHook);
    const rightCard1Html = isStirrupAuto
      ? `<div class="dl-rs-lcard" style="display:flex;flex-direction:column;gap:8px;padding:12px;border-color:#059669;background:#f0fdf4">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <div style="font-size:12px;font-weight:800;color:#065f46">🔗 Auto-Stirrup from Bars</div>
            <span style="font-family:monospace;font-size:11px;font-weight:800;padding:2px 7px;border-radius:999px;background:#059669;color:#ffffff">${selDots.length} bars picked</span>
          </div>

          ${(dState.plane !== "secA" && dState.plane !== "detailCB") ? `
            <div style="font-size:11px;color:#92400e;background:#fffbeb;padding:7px;border-radius:6px;border:1px solid #fcd34d">
              Switch to <b>Cross-Section</b> view to pick longitudinal bars!
              <button type="button" class="dl-rs-btn" id="md-btn-st-go-seca" style="margin-top:5px;width:100%;padding:4px;font-size:11px">📐 Switch to Cross-Section</button>
            </div>
          ` : `
            ${subZones.length > 0 ? `
              <div style="display:flex;flex-wrap:wrap;gap:4px;align-items:center">
                <span style="font-size:9.8px;font-weight:800;color:#065f46">1-Click Zone:</span>
                ${subZones.map(z => `<button type="button" class="dl-rs-btn" data-md-st-pickzone="${esc(z.id)}" style="padding:2px 7px;font-size:10.5px;border-color:#059669;background:#ecfdf5;color:#065f46;font-weight:700">${esc(z.label)} (${z.dots.length})</button>`).join("")}
              </div>
            ` : ""}
            <div style="display:flex;flex-wrap:wrap;gap:4px">
              ${dotMarkList.map(m => `<button type="button" class="dl-rs-btn" data-md-st-pickmark="${esc(m.mark)}" style="padding:2px 7px;font-size:10.5px;border-color:${esc(m.color)}"><span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${esc(m.color)};margin-right:4px"></span>${esc(m.mark)} (${m.count}×T${m.dia})</button>`).join("") || `<span style="font-size:11px;color:#64748b">Add longitudinal dots first, then click them here!</span>`}
            </div>
          `}

          <label style="font-size:10.5px;color:#065f46;font-weight:700">Stirrup / Tie Type
            <select id="md-sel-stkind" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #34d399;border-radius:6px;font-size:12px;font-weight:700;background:#ffffff">
              ${AUTO_STIRRUP_KINDS.map(k => `<option value="${k.id}" ${(dState.autoStirrupKind || "closed_rect") === k.id ? "selected" : ""}>${esc(k.label)}</option>`).join("")}
            </select>
          </label>

          <div style="display:grid;grid-template-columns:68px 1fr 1fr;gap:6px">
            <label style="font-size:10.5px;color:#475569">Mark<input id="md-inp-mark" type="text" value="${esc(dState.draftMark)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
            <label style="font-size:10.5px;color:#475569">Tie Dia<select id="md-sel-stdia" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700">${stDiaOpts}</select></label>
            <label style="font-size:10.5px;color:#475569">Gap (mm)<input id="md-inp-stclr" type="number" min="0" max="50" step="1" value="${Number(dState.autoStirrupClrMm || 0)}" title="Extra clearance beyond exact tangent r_dot + r_tie (0 = exact tangent)" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
          </div>

          <div style="display:grid;grid-template-columns:1.35fr 1fr;gap:6px">
            <label style="font-size:10.5px;color:#475569">
              <span style="display:flex;justify-content:space-between;align-items:center"><span>Hook Shape</span><button type="button" class="dl-rs-btn" id="md-btn-hook-flip" style="padding:1px 6px;font-size:9.5px" title="Flip hook inward/outward">⇄ Flip</button></span>
              <select id="md-sel-sthook" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:11.5px;font-weight:600">
                ${HOOK_PRESETS.filter(hp => hp.id !== "custom").map(hp => `<option value="${hp.id}" ${stHookPreset === hp.id ? "selected" : ""}>${esc(hp.label)}</option>`).join("")}
              </select>
            </label>
            ${(dState.autoStirrupKind === "open_u" || dState.autoStirrupKind === "hairpin_c") ? `
              <label style="font-size:10.5px;color:#475569">Open Side
                <select id="md-sel-stopen" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:11.5px;font-weight:600">
                  <option value="top" ${(dState.autoStirrupOpenSide || "top") === "top" ? "selected" : ""}>Open Top ⊔</option>
                  <option value="bot" ${dState.autoStirrupOpenSide === "bot" ? "selected" : ""}>Open Bottom ⊓</option>
                  <option value="left" ${dState.autoStirrupOpenSide === "left" ? "selected" : ""}>Open Left ⊃</option>
                  <option value="right" ${dState.autoStirrupOpenSide === "right" ? "selected" : ""}>Open Right ⊂</option>
                </select>
              </label>
            ` : `
              <label style="font-size:10.5px;color:#475569">Hook Corner
                <select id="md-sel-stcorner" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:11.5px;font-weight:600">
                  <option value="tr" ${(dState.autoStirrupCorner || "tr") === "tr" ? "selected" : ""}>Top-Right ↗</option>
                  <option value="tl" ${dState.autoStirrupCorner === "tl" ? "selected" : ""}>Top-Left ↖</option>
                  <option value="br" ${dState.autoStirrupCorner === "br" ? "selected" : ""}>Bottom-Right ↘</option>
                  <option value="bl" ${dState.autoStirrupCorner === "bl" ? "selected" : ""}>Bottom-Left ↙</option>
                </select>
              </label>
            `}
          </div>

          <div style="display:grid;grid-template-columns:1fr 68px auto;gap:5px;align-items:end">
            <label style="font-size:10px;color:#065f46;font-weight:700">Hook End Size (1d–20d / Auto)
              <select id="md-sel-sthook-lend" style="width:100%;margin-top:2px;padding:4px;border:1px solid #34d399;border-radius:6px;font-size:11px;font-weight:700;background:#ffffff">
                ${hookLenOptsHtml}
              </select>
            </label>
            <label style="font-size:10px;color:#065f46;font-weight:700">Custom ×d
              <input id="md-inp-sthook-lend" type="number" min="0" max="50" step="0.5" value="${curHookLenD}" title="Enter stirrup hook size in multiples of tie dia d (even 1 = 1d, 2 = 2d; 0 = Auto)" style="width:100%;margin-top:2px;padding:4px;border:1px solid #34d399;border-radius:6px;font-size:11px;font-weight:700;font-family:monospace;background:#ffffff;text-align:center"/>
            </label>
            <span style="font-family:monospace;font-size:10px;font-weight:800;color:#065f46;padding:4px 6px;background:#dcfce7;border-radius:5px;white-space:nowrap">${esc(hookLegMmReadout)}</span>
          </div>

          ${girderZones.length >= 2 ? `
            <label style="display:flex;align-items:center;gap:7px;font-size:11.5px;cursor:pointer;padding:4px 8px;border-radius:6px;background:#ecfdf5;border:1px solid #6ee7b7">
              <input type="checkbox" id="md-chk-st-allgirders" ${dState.repeatAllGirders ? "checked" : ""}/>
              <span><b>🔁 Auto-Place on All ${girderZones.length} Girders</b> (1-click multi-web)</span>
            </label>
          ` : ""}

          <label style="display:flex;align-items:center;gap:7px;font-size:11.5px;cursor:pointer;padding:4px 8px;border-radius:6px;background:#ffffff;border:1px solid #bbf7d0">
            <input type="checkbox" id="md-chk-mirror" ${dState.mirrorX ? "checked" : ""}/>
            <span><b>⇄ Mirror Left &amp; Right</b> (twin girder / pier face)</span>
          </label>

          <div style="display:grid;grid-template-columns:1.2fr 1fr;gap:6px">
            <label style="font-size:10.5px;color:#475569">Spacing Mode
              <select id="md-sel-gmode" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px">
                <option value="gap" ${dState.gapMode === "gap" ? "selected" : ""}>Uniform (c/c mm)</option>
                <option value="zoned_gap" ${dState.gapMode === "zoned_gap" ? "selected" : ""}>3-Zone (End / Mid)</option>
                <option value="count" ${dState.gapMode === "count" ? "selected" : ""}>Exact Count (Nos)</option>
              </select>
            </label>
            ${dState.gapMode === "count" ? `
              <label style="font-size:10.5px;color:#475569">No. of Ties<input id="md-inp-cnt" type="number" min="1" max="160" value="${dState.count}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
            ` : (dState.gapMode === "zoned_gap" ? `
              <label style="font-size:10.5px;color:#475569">End Zone (%)<input id="md-inp-ezr" type="number" min="10" max="42" value="${Math.round(dState.endZoneRatio * 100)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
            ` : `
              <label style="font-size:10.5px;color:#475569">Spacing (mm)<input id="md-inp-gap" type="number" min="40" max="600" step="5" value="${dState.gapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
            `)}
          </div>
          ${dState.gapMode === "zoned_gap" ? `
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
              <label style="font-size:10.5px;color:#475569">End Spacing (mm)<input id="md-inp-egap" type="number" min="40" max="450" step="5" value="${dState.endGapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
              <label style="font-size:10.5px;color:#475569">Mid Spacing (mm)<input id="md-inp-mgap" type="number" min="40" max="600" step="5" value="${dState.midGapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
            </div>
          ` : ""}

          <div style="display:flex;flex-direction:column;gap:5px">
            ${crosstiePairsCount >= 2 ? `
              <button type="button" class="dl-rs-btn" id="md-btn-st-allpairs" style="width:100%;padding:6px 10px;font-size:11.5px;font-weight:800;border-color:#0284c7;color:#0369a1">
                ⚡ Place All ${crosstiePairsCount} Opposite Crosstie Pairs
              </button>
            ` : ""}
            ${canAdd ? `
              <button type="button" class="dl-rs-btn" id="md-btn-st-to-edit" style="width:100%;padding:5px 8px;font-size:11px">
                ✏️ Convert to Editable Vertices
              </button>
            ` : ""}
          </div>
        </div>`
      : (editingLayer
          ? `<div class="dl-rs-lcard" style="display:flex;flex-direction:column;gap:9px;padding:12px;border-color:#d97706;background:#fffbeb">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <div style="font-size:12.5px;font-weight:800;color:#92400e">✏️ Edit Bar "${esc(editingLayer.mark)}"</div>
                <button type="button" class="dl-rs-btn" id="md-btn-back-add" style="padding:3px 8px;font-size:11px">← Add New Bar</button>
              </div>
              <div style="font-size:11.5px;color:#78350f">${esc(editingLayer.desc || editingLayer.role)}</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
                <label style="font-size:10.5px;color:#475569">Bar Dia
                  <select id="md-edit-ly-dia" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700">
                    ${DIAS.map(d => `<option value="${d}" ${Number(editingLayer.dia) === d ? "selected" : ""}>T${d}</option>`).join("")}
                  </select>
                </label>
                <label style="font-size:10.5px;color:#475569">${editingLayer.mode === "spacing" ? "Spacing (mm c/c)" : "No. of Bars"}
                  <input id="md-edit-ly-qty" type="number" min="2" max="400" step="${editingLayer.mode === "spacing" ? 5 : 1}" value="${editingLayer.qty}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/>
                </label>
              </div>
              ${(editingLayer.role === "tie" || editingLayer.role === "diamond_tie") ? `
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
                  <label style="font-size:10.5px;color:#475569">End Spacing (mm)<input id="md-edit-ly-ep" type="number" min="60" max="300" step="5" value="${editingLayer.endPitchMm || editingLayer.qty}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
                  <label style="font-size:10.5px;color:#475569">Mid Spacing (mm)<input id="md-edit-ly-mp" type="number" min="75" max="350" step="5" value="${editingLayer.midPitchMm || editingLayer.qty}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
                </div>
              ` : ""}
              <div style="display:flex;gap:6px">
                <button type="button" class="dl-rs-btn" id="md-edit-ly-vis" style="flex:1;padding:6px;font-size:11.5px">${editingLayer.visible !== false ? "👁 Visible (Hide)" : "🚫 Hidden (Show)"}</button>
                <button type="button" class="dl-rs-btn" id="md-edit-ly-del" style="flex:1;padding:6px;font-size:11.5px;color:#dc2626;border-color:#fca5a5">🗑 Remove "${esc(editingLayer.mark)}"</button>
              </div>
              <button type="button" class="dl-rs-btn" id="md-edit-ly-promote" style="width:100%;padding:6px;font-size:11px;border-color:#ca8a04;color:#854d0e;background:#fefce8;font-weight:700" title="Convert this built-in bar into an editable custom shape so you can edit vertices, hooks, depth & rotation">🪝 Edit Custom Hooks / Shape / Depth</button>
            </div>`
          : `<div class="dl-rs-lcard" style="display:flex;flex-direction:column;gap:8px;padding:11px">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <div style="font-size:12px;font-weight:800;color:#0f172a">${isPointMode ? "⚫ Longitudinal Dots Setup" : "✏️ Bar & AutoCAD Polyline"}</div>
                ${isEditingCustom ? `<button type="button" class="dl-rs-btn" id="md-btn-back-add" style="padding:2px 7px;font-size:10.5px">+ New</button>` : ""}
              </div>

              <div style="display:grid;grid-template-columns:68px 1fr 1fr;gap:6px">
                <label style="font-size:10.5px;color:#475569">Mark<input id="md-inp-mark" type="text" value="${esc(dState.draftMark)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                <label style="font-size:10.5px;color:#475569">Bar Dia<select id="md-sel-dia" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700">${diaOpts}</select></label>
                <label style="font-size:10.5px;color:#475569">Cover (mm)<input id="md-inp-cov" type="number" min="20" max="120" step="5" value="${Math.round(dState.coverOverrideMm)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
              </div>

              ${plineDepthRotHtml}
              ${isPointMode ? `
                <label style="font-size:10.5px;color:#475569">Dot Placement / Array Path
                  <select id="md-sel-dotmode" style="width:100%;margin-top:2px;padding:6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:600">
                    <option value="click" ${dm === "click" ? "selected" : ""}>Click Dots (1-by-1 anywhere)</option>
                    <option value="row_2click" ${dm === "row_2click" ? "selected" : ""}>╱ Line Path (Click Start → End)</option>
                    <option value="horiz_row" ${dm === "horiz_row" ? "selected" : ""}>━ Horizontal Row (Auto-Fit Concrete)</option>
                    <option value="vert_col" ${dm === "vert_col" ? "selected" : ""}>┃ Vertical Column (Auto-Fit Concrete)</option>
                    <option value="circle" ${dm === "circle" ? "selected" : ""}>⭕ Circle Path (Editable Radius &amp; Center)</option>
                    <option value="rect" ${dm === "rect" ? "selected" : ""}>▢ Rectangle / Perimeter Path (Editable Corners)</option>
                    <option value="arc" ${dm === "arc" ? "selected" : ""}>⌒ Circular Arc Path (3-Point Editable)</option>
                    <option value="polyline" ${dm === "polyline" ? "selected" : ""}>📐 Polyline / L / U Path (Editable Vertices)</option>
                  </select>
                </label>
                ${editablePathStripHtml}
              ` : ""}

              <button type="button" class="dl-cad-jump-pill" data-md-itab="hooks" title="Configure Hooks, Mirror & Array Spacing">
                <span>🪝 Hooks: <b>${curHookPreset === "none" ? "0° Straight" : esc(curHookPreset.replace(/_/g, " "))}</b>${curHookLenD > 0 ? ` (${curHookLenD}d)` : ""} · Array: <b>${dState.gapMode === "count" ? `${dState.count} nos` : (dState.gapMode === "zoned_gap" ? `${dState.endGapMm}/${dState.midGapMm}mm` : (isSingleShape ? "Single" : `@${dState.gapMm}mm`))}</b></span>
                <span style="color:#0284c7;font-weight:800">Edit &rarr;</span>
              </button>
            </div>`);

    const hooksAndArrayCardHtml = (!isStirrupAuto && !editingLayer)
      ? `<div class="dl-rs-lcard" style="display:flex;flex-direction:column;gap:8px;padding:11px">
          ${hookBoxHtml}

          <label style="display:flex;align-items:center;gap:7px;font-size:11.8px;cursor:pointer;padding:5px 8px;border-radius:6px;background:#f8fafc;border:1px solid #e2e8f0">
            <input type="checkbox" id="md-chk-mirror" ${dState.mirrorX ? "checked" : ""}/>
            <span><b>⇄ Mirror Left &amp; Right</b> (symmetric twin)</span>
          </label>

          ${isPointMode ? `
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
              <label style="font-size:10.5px;color:#475569">Bar Start Cover (mm)<input id="md-inp-soff" type="number" min="0" max="20000" step="25" value="${Math.round(dState.startOffsetMm)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
              <label style="font-size:10.5px;color:#475569">Bar End Cover (mm)<input id="md-inp-eoff" type="number" min="0" max="20000" step="25" value="${Math.round(dState.endOffsetMm)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
            </div>
            ${showDotSpacing ? `
              <div style="display:grid;grid-template-columns:1.2fr 1fr;gap:6px">
                <label style="font-size:10.5px;color:#475569">Dot Spacing Mode
                  <select id="md-sel-gmode" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px">
                    <option value="gap" ${dState.gapMode === "gap" ? "selected" : ""}>Uniform (c/c mm)</option>
                    <option value="count" ${dState.gapMode === "count" ? "selected" : ""}>Exact Count (Nos)</option>
                    <option value="zoned_gap" ${dState.gapMode === "zoned_gap" ? "selected" : ""}>3-Zone (End / Mid)</option>
                  </select>
                </label>
                ${dState.gapMode === "count" ? `
                  <label style="font-size:10.5px;color:#475569">No. of Dots<input id="md-inp-cnt" type="number" min="1" max="160" value="${dState.count}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                ` : (dState.gapMode === "zoned_gap" ? `
                  <label style="font-size:10.5px;color:#475569">End Zone (%)<input id="md-inp-ezr" type="number" min="10" max="42" value="${Math.round(dState.endZoneRatio * 100)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
                ` : `
                  <label style="font-size:10.5px;color:#475569">Spacing (mm)<input id="md-inp-gap" type="number" min="40" max="600" step="5" value="${dState.gapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                `)}
              </div>
              ${dState.gapMode === "zoned_gap" ? `
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
                  <label style="font-size:10.5px;color:#475569">End Spacing (mm)<input id="md-inp-egap" type="number" min="40" max="450" step="5" value="${dState.endGapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                  <label style="font-size:10.5px;color:#475569">Mid Spacing (mm)<input id="md-inp-mgap" type="number" min="40" max="600" step="5" value="${dState.midGapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                </div>
              ` : ""}
            ` : `<div style="font-size:11px;color:#0369a1;background:#f0f9ff;padding:6px 8px;border-radius:6px;border:1px solid #bae6fd">Tip: Click directly inside concrete to drop dots (${dState.draftPtsUV.length} placed). Hover near stirrups for Tangent Snap!</div>`}
          ` : `
            <label style="font-size:10.5px;color:#475569">Array Path
              <select id="md-sel-path" style="width:100%;margin-top:2px;padding:6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:600">
                <option value="perp" ${shapePathVal === "perp" ? "selected" : ""}>Auto Along Span / Depth</option>
                <option value="y" ${shapePathVal === "y" ? "selected" : ""}>Along Span (Y)</option>
                <option value="x" ${shapePathVal === "x" ? "selected" : ""}>Across Width (X)</option>
                <option value="z" ${shapePathVal === "z" ? "selected" : ""}>Along Height (Z)</option>
                <option value="custom" ${shapePathVal === "custom" ? "selected" : ""}>╱ Line Path on Canvas (2-Click Editable)</option>
                <option value="circle" ${shapePathVal === "circle" ? "selected" : ""}>⭕ Circle Path (Editable Radius &amp; Center)</option>
                <option value="rect" ${shapePathVal === "rect" ? "selected" : ""}>▢ Rectangle / Perimeter Path (Editable)</option>
                <option value="arc" ${shapePathVal === "arc" ? "selected" : ""}>⌒ Circular Arc Path (3-Point Editable)</option>
                <option value="polyline" ${shapePathVal === "polyline" ? "selected" : ""}>📐 Polyline / L / U Path (Editable)</option>
                ${isCircularComp ? `<option value="helix" ${shapePathVal === "helix" ? "selected" : ""}>Helical Spiral</option>` : ""}
                <option value="single" ${shapePathVal === "single" ? "selected" : ""}>Single Bar (No Array)</option>
              </select>
            </label>
            ${editablePathStripHtml}
            ${!isSingleShape ? `
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
                <label style="font-size:10.5px;color:#475569">Start Offset (mm)<input id="md-inp-soff" type="number" min="0" max="20000" step="25" value="${Math.round(dState.startOffsetMm)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
                <label style="font-size:10.5px;color:#475569">End Offset (mm)<input id="md-inp-eoff" type="number" min="0" max="20000" step="25" value="${Math.round(dState.endOffsetMm)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
              </div>
              <div style="display:grid;grid-template-columns:1.2fr 1fr;gap:6px">
                <label style="font-size:10.5px;color:#475569">Spacing Mode
                  <select id="md-sel-gmode" style="width:100%;margin-top:2px;padding:5px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px">
                    <option value="gap" ${dState.gapMode === "gap" ? "selected" : ""}>Uniform (c/c mm)</option>
                    <option value="count" ${dState.gapMode === "count" ? "selected" : ""}>Exact Count (Nos)</option>
                    <option value="zoned_gap" ${dState.gapMode === "zoned_gap" ? "selected" : ""}>3-Zone (End / Mid)</option>
                  </select>
                </label>
                ${dState.gapMode === "count" ? `
                  <label style="font-size:10.5px;color:#475569">No. of Bars<input id="md-inp-cnt" type="number" min="1" max="160" value="${dState.count}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                ` : (dState.gapMode === "zoned_gap" ? `
                  <label style="font-size:10.5px;color:#475569">End Zone (%)<input id="md-inp-ezr" type="number" min="10" max="42" value="${Math.round(dState.endZoneRatio * 100)}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px"/></label>
                ` : `
                  <label style="font-size:10.5px;color:#475569">Spacing (mm)<input id="md-inp-gap" type="number" min="40" max="600" step="5" value="${dState.gapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                `)}
              </div>
              ${dState.gapMode === "zoned_gap" ? `
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
                  <label style="font-size:10.5px;color:#475569">End Spacing (mm)<input id="md-inp-egap" type="number" min="40" max="450" step="5" value="${dState.endGapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                  <label style="font-size:10.5px;color:#475569">Mid Spacing (mm)<input id="md-inp-mgap" type="number" min="40" max="600" step="5" value="${dState.midGapMm}" style="width:100%;margin-top:2px;padding:5px 6px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;font-weight:700"/></label>
                </div>
              ` : ""}
            ` : ""}
          `}
        </div>`
      : `<div class="dl-rs-lcard" style="padding:12px;font-size:11.5px;color:#475569">
          ${isStirrupAuto ? "Auto-Stirrup hooks, end sizes (`1d–20d`), mirror and spacing controls are directly in the <b>✏️ Setup</b> tab." : "Switch to <b>✏️ Draw Shape</b> or <b>⚫ Add Dots</b> to configure custom hooks and array spacing."}
          <button type="button" class="dl-rs-btn" data-md-itab="setup" style="margin-top:8px;width:100%;padding:5px">← Back to Setup</button>
        </div>`;

    const effLayout = getEffectiveViewLayout(dState);
    const show2dPane = effLayout === "2d" || effLayout === "split";
    const show3dPane = effLayout === "split" || effLayout === "3d";
    const isTB = dState.splitDir === "tb";
    const isDarkCad = dState.cadTheme === "dark";
    const activeITab = ["setup", "hooks", "bars"].includes(dState.inspectorTab) ? dState.inspectorTab : "setup";
    const availComps = Array.isArray(studioState.availableComponents) && studioState.availableComponents.length
      ? studioState.availableComponents
      : [{ id: cid, label: (studioState.activeCompLabel || cid) }];
    const compOptsHtml = availComps.map(c => `<option value="${esc(c.id)}" ${c.id === cid ? "selected" : ""}>${esc(c.label)}</option>`).join("");
    const isBrowserFs = typeof document !== "undefined" && Boolean(document.fullscreenElement);

    const split3dHtml = show3dPane
      ? `<div id="md-3d-wrap" class="dl-cad-pane-3d">
          <div class="dl-cad-3dhud">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span class="dl-cad-pane-badge">🧊 LIVE 3D CAGE</span>
              <label style="display:flex;align-items:center;gap:5px;font-size:10.5px;color:#cbd5e1;font-weight:600">
                <span>Concrete</span>
                <input id="md-3d-opac" type="range" min="0" max="90" step="2" value="${opacPct}" style="width:78px;accent-color:#38bdf8;cursor:pointer"/>
                <span id="md-3d-opac-val" style="font-family:monospace;min-width:30px;color:#38bdf8;font-weight:800">${opacPct}%</span>
              </label>
            </div>
            <div style="display:flex;align-items:center;gap:3px;flex-wrap:wrap">
              <button type="button" class="dl-cad-hudbtn" data-md-3dcam="iso" title="Isometric 3D view">Iso</button>
              <button type="button" class="dl-cad-hudbtn" data-md-3dcam="front" title="Front elevation 3D">Front</button>
              <button type="button" class="dl-cad-hudbtn" data-md-3dcam="side" title="Side / Cross-section 3D">Side</button>
              <button type="button" class="dl-cad-hudbtn" data-md-3dcam="top" title="Top Plan 3D">Top</button>
              <button type="button" class="dl-cad-hudbtn" data-md-3dcam="back" title="Rear 3D view">Back</button>
              <button type="button" class="dl-cad-hudbtn ${studioState.showSprayPaths ? "is-on" : ""}" id="md-btn-3d-paths" title="Highlight Master Bar & Array Path in 3D">🧭 Paths</button>
              <button type="button" class="dl-cad-hudbtn" id="md-btn-3d-expand" title="${effLayout === "3d" ? "Back to 2D + 3D Split" : "Expand 3D Full View"}">${effLayout === "3d" ? "◫ Split" : "⤢ Full 3D"}</button>
            </div>
          </div>
          <div id="md-three-host" style="flex:1;min-height:0;position:relative;overflow:hidden;background:#090f1d"></div>
        </div>`
      : "";

    const stageGridStyle = effLayout === "split"
      ? (isTB ? "grid-template-rows:minmax(0,1fr) minmax(0,1fr);grid-template-columns:minmax(0,1fr)" : "grid-template-columns:minmax(0,1.06fr) minmax(300px,0.94fr);grid-template-rows:minmax(0,1fr)")
      : "grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr)";

    const commitFooterHtml = !editingLayer ? `
      <div class="dl-cad-insp-foot">
        <div class="dl-cad-stat-pill">
          ${stats
            ? `<b>${stats.nos} ${isStirrupAuto ? "ties" : (isPointMode ? "dots" : "nos")}</b> · Cut <b>${stats.cutM.toFixed(2)} m</b> · <b>${stats.wtKg.toFixed(1)} kg</b>`
            : (isStirrupAuto
                ? `Pick at least <b>${stKindSpec.minDots}</b> longitudinal bar dots on 2D canvas`
                : (isPointMode
                    ? (dm === "row_2click" && dState.draftPtsUV.length === 1 ? "Click END point of your dot row" : "Click concrete or pick Quick Dots below")
                    : "Click vertices on 2D canvas or pick Quick Shape"))}
        </div>
        <button type="button" class="dl-rs-btn dl-rs-btn-pri dl-cad-commit-btn" id="md-btn-commit" style="${isStirrupAuto ? "background:#059669;border-color:#059669" : ""}" ${canAdd ? "" : "disabled"}>
          ${isStirrupAuto
            ? `➕ Auto-Place "${esc(dState.draftMark)}" Stirrup`
            : (isEditingCustom
                ? `✓ Update "${esc(dState.draftMark)}"`
                : (isPointMode ? `➕ Add "${esc(dState.draftMark)}" Dots to Template` : `➕ Add "${esc(dState.draftMark)}" to Template`))}
        </button>
      </div>` : "";

    return `
      <div id="rs-mouse-designer-root" class="dl-cad-fs ${isDarkCad ? "is-dark-cad" : ""}" data-fullscreen="true" data-vlayout="${effLayout}" style="position:fixed;inset:0;z-index:20000;width:100vw;height:100vh;background:${isDarkCad ? "#070c17" : "#e2e8f0"};display:flex;flex-direction:column;overflow:hidden;box-sizing:border-box">
        ${showToast ? `<div id="md-fs-toast" class="dl-cad-toast">✓ ${esc(dState.toastText)}</div>` : ""}

        <!-- EXECUTIVE DARK-NAVY FULL-SCREEN CAD RIBBON -->
        <div class="dl-cad-topbar">
          <div class="dl-cad-tb-grp">
            <span class="dl-cad-brand" title="Design Line Smart Bridge — Full-Screen Rebar CAD Studio">DL CAD</span>
            <select id="md-sel-comp" class="dl-cad-sel dl-cad-sel-comp" title="Switch Bridge Component directly inside Full-Screen">
              ${compOptsHtml}
            </select>
            <select id="md-sel-plane" class="dl-cad-sel" title="2D Drafting View Plane">
              <option value="secA" ${dState.plane === "secA" ? "selected" : ""}>📐 Cross-Section</option>
              ${cid === "solid_slab" ? `<option value="detailCB" ${dState.plane === "detailCB" ? "selected" : ""}>🔍 Crash Barrier</option>` : ""}
              <option value="elevation" ${dState.plane === "elevation" ? "selected" : ""}>📏 Elevation</option>
              <option value="plan" ${dState.plane === "plan" ? "selected" : ""}>🗺 Plan View</option>
            </select>
          </div>

          <!-- CENTER: 3-MODE VIEWPORT SWITCHER (2D | 2D+3D | 3D) + SPLIT DIR + CAD THEME -->
          <div class="dl-cad-tb-grp">
            <div class="dl-cad-seg" role="group" aria-label="CAD Viewport Layout">
              <button type="button" class="dl-cad-seg-btn ${effLayout === "2d" ? "is-on" : ""}" id="md-vmode-2d" data-md-vlayout="2d" title="Full-Screen 2D CAD Drafting">📐 2D</button>
              <button type="button" class="dl-cad-seg-btn ${effLayout === "split" ? "is-on" : ""}" id="md-btn-3d-toggle" data-md-vlayout="split" title="Synchronized 2D + Live 3D Split View">◫ 2D + 3D</button>
              <button type="button" class="dl-cad-seg-btn ${effLayout === "3d" ? "is-on" : ""}" id="md-vmode-3d" data-md-vlayout="3d" title="Full-Screen Interactive 3D Rebar Cage">🧊 3D</button>
            </div>
            ${effLayout === "split" ? `<button type="button" class="dl-cad-tbtn" id="md-btn-split-dir" title="Switch 2D/3D Split between Left/Right and Top/Bottom">${isTB ? "⬓ T/B" : "◫ L/R"}</button>` : ""}
            <button type="button" class="dl-cad-tbtn ${isDarkCad ? "is-on" : ""}" id="md-btn-cad-theme" title="Toggle AutoCAD Dark / White Print 2D Canvas">${isDarkCad ? "🌙 Dark" : "☀ Light"}</button>
          </div>

          <!-- RIGHT: PRECISION SNAPS + ZOOM + SAVE + MONITOR FULLSCREEN + EXIT -->
          <div class="dl-cad-tb-grp">
            <div class="dl-cad-gridbox" title="Grid Increment in mm (0 = Free)">
              <span>Grid</span>
              <select id="md-sel-grid">${gridSelOpts}</select>
              <input id="md-inp-grid" type="number" min="0" max="500" step="1" value="${curGrid}"/>
            </div>
            <button type="button" class="dl-cad-tbtn ${dState.tangentSnap ? "is-cyan" : ""}" id="md-btn-tansnap" title="Bidirectional Tangent Snap (Dots ↔ Lines)">🧲 Tan</button>
            <button type="button" class="dl-cad-tbtn ${dState.autoCover ? "is-green" : ""}" id="md-btn-autocover" title="Auto-Clamp inside concrete clear cover">🛡 Cov</button>
            <button type="button" class="dl-cad-tbtn ${dState.ortho ? "is-on" : ""}" id="md-btn-ortho" title="Orthogonal 90° lock">⊥</button>
            <div class="dl-cad-zoomgrp">
              <button type="button" class="dl-cad-zbtn" id="md-btn-zout" title="Zoom Out">−</button>
              <span>${zoomPct}%</span>
              <button type="button" class="dl-cad-zbtn" id="md-btn-zin" title="Zoom In">+</button>
              <button type="button" class="dl-cad-zbtn" id="md-btn-zfit" title="Fit to Screen">Fit</button>
            </div>
            <button type="button" class="dl-cad-tbtn" id="md-btn-fs-undo" title="Undo last bar change">↩</button>
            <button type="button" class="dl-cad-tbtn is-save" id="md-btn-fs-save" title="Save current arrangement as Custom Template">💾 Save</button>
            <button type="button" class="dl-cad-tbtn ${isBrowserFs ? "is-on" : ""}" id="md-btn-native-fs" title="Toggle True Monitor Full-Screen (F11)">${isBrowserFs ? "🗗 Window" : "⛶ Full"}</button>
            <button type="button" class="dl-cad-done" id="md-btn-fs-close" title="Exit Full-Screen CAD Studio (Esc)">✓ Done</button>
          </div>
        </div>

        <!-- PRO CAD WORKSPACE: LEFT TOOL RAIL + CENTER 2D/3D STAGE + RIGHT TABBED INSPECTOR -->
        <div class="dl-cad-body">
          <!-- LEFT VERTICAL CAD TOOL RAIL -->
          <nav class="dl-cad-rail" aria-label="CAD Drawing Tools">
            <button type="button" class="dl-cad-railbtn ${dState.tool === "sketch" ? "is-on" : ""}" data-md-tool="sketch" title="Draw Shape / AutoCAD Polyline (PLINE)">
              <span class="dl-cad-ri">✏️</span><span class="dl-cad-rl">Draw</span>
            </button>
            <button type="button" class="dl-cad-railbtn ${dState.tool === "point" ? "is-on" : ""}" data-md-tool="point" title="Add Longitudinal Bar Dots / Array Paths">
              <span class="dl-cad-ri">⚫</span><span class="dl-cad-rl">Dots</span>
            </button>
            <button type="button" class="dl-cad-railbtn is-emerald ${dState.tool === "stirrup_auto" ? "is-on" : ""}" data-md-tool="stirrup_auto" title="Auto-Stirrup / Ties around Selected Bars">
              <span class="dl-cad-ri">🔗</span><span class="dl-cad-rl">Stirrup</span>
            </button>
            <button type="button" class="dl-cad-railbtn ${dState.tool === "select" ? "is-on" : ""}" data-md-tool="select" title="Select Bar to Edit or Drag Handles">
              <span class="dl-cad-ri">👆</span><span class="dl-cad-rl">Edit</span>
            </button>
            <button type="button" class="dl-cad-railbtn is-danger ${dState.tool === "erase" ? "is-on" : ""}" data-md-tool="erase" title="Click any bar on canvas to remove it">
              <span class="dl-cad-ri">🗑</span><span class="dl-cad-rl">Del</span>
            </button>
            <div class="dl-cad-railsep"></div>
            <button type="button" class="dl-cad-railbtn ${dState.pickingRefPt ? "is-on" : ""}" data-md-rail-act="pivot" title="Pick Custom Rotation & Placement Pivot on Canvas">
              <span class="dl-cad-ri">🎯</span><span class="dl-cad-rl">Pivot</span>
            </button>
            <button type="button" class="dl-cad-railbtn" data-md-rail-act="fit" title="Zoom Fit 2D Canvas">
              <span class="dl-cad-ri">⬚</span><span class="dl-cad-rl">Fit</span>
            </button>
          </nav>

          <!-- CENTER FULL-BLEED VIEWPORT STAGE (2D, 2D+3D SPLIT, OR 3D ONLY) -->
          <div class="dl-cad-stage">
            <div class="dl-cad-viewgrid" style="${stageGridStyle}">
              ${show2dPane ? `
                <div class="dl-cad-pane-2d">
                  <div class="dl-cad-2dhud">
                    <label style="display:flex;align-items:center;gap:6px;font-size:10.8px;font-weight:700">
                      <span>🔪 Slice ${nAxisLbl}:</span>
                      <input id="md-inp-sliceratio" type="range" min="5" max="95" step="5" value="${Math.round(clamp(Number(dState.slicePosRatio != null ? dState.slicePosRatio : 0.5), 0.05, 0.95) * 100)}" style="width:120px;accent-color:#0284c7;cursor:pointer"/>
                      <span id="md-sliceratio-lbl" style="font-family:monospace;font-size:10.5px;color:#0284c7;font-weight:800;min-width:92px">${Math.round(clamp(Number(dState.slicePosRatio != null ? dState.slicePosRatio : 0.5), 0.05, 0.95) * 100)}% (${nAxisLbl}=${Math.round(planeSpec.coordMm)}mm)</span>
                    </label>
                    <div style="display:flex;align-items:center;gap:8px">
                      <label style="display:flex;align-items:center;gap:5px;font-size:10.8px;font-weight:700;color:#059669;cursor:pointer" title="Project off-plane 3D bars as dashed overlays so 100% of bars visible in 3D are always visible in 2D">
                        <input type="checkbox" id="md-chk-showall3d" ${dState.showAll3DBars !== false ? "checked" : ""}/>
                        <span>👁 Show All 3D Bars</span>
                      </label>
                      ${effLayout === "split" ? `<button type="button" class="dl-rs-btn" data-md-vlayout="2d" style="padding:2px 7px;font-size:10px" title="Expand 2D Full View">⤢ Full 2D</button>` : `<button type="button" class="dl-rs-btn" data-md-vlayout="split" style="padding:2px 7px;font-size:10px;border-color:#0284c7;color:#0369a1;font-weight:700" title="Show Live 3D Side-by-Side">◫ + 3D</button>`}
                    </div>
                  </div>
                  <div id="md-svg-wrap" style="flex:1;min-width:0;min-height:0;overflow:hidden;background:${isDarkCad ? "#0b1220" : "#ffffff"}">${svg}</div>
                  <div class="dl-cad-quickstrip">${quickBarHtml}</div>
                </div>
              ` : ""}
              ${split3dHtml}
            </div>
          </div>

          <!-- RIGHT DOCKED TABBED INSPECTOR + ALWAYS-VISIBLE ACTION FOOTER -->
          <aside class="dl-cad-inspector">
            <div class="dl-cad-itabs" role="tablist">
              <button type="button" class="dl-cad-itab ${activeITab === "setup" ? "is-on" : ""}" data-md-itab="setup">✏️ Setup</button>
              <button type="button" class="dl-cad-itab ${activeITab === "hooks" ? "is-on" : ""}" data-md-itab="hooks">🪝 Hooks &amp; Array</button>
              <button type="button" class="dl-cad-itab ${activeITab === "bars" ? "is-on" : ""}" data-md-itab="bars">📋 Bars (${activeBarRows.length})</button>
            </div>

            <div class="dl-cad-insp-scroll">
              <div class="dl-cad-ipane" data-md-ipane="setup" style="display:${activeITab === "setup" ? "flex" : "none"}">
                ${rightCard1Html}
              </div>

              <div class="dl-cad-ipane" data-md-ipane="hooks" style="display:${activeITab === "hooks" ? "flex" : "none"}">
                ${hooksAndArrayCardHtml}
              </div>

              <div class="dl-cad-ipane" data-md-ipane="bars" style="display:${activeITab === "bars" ? "flex" : "none"}">
                <div class="dl-rs-lcard" style="display:flex;flex-direction:column;gap:6px;padding:10px">
                  <div style="display:flex;justify-content:space-between;align-items:center">
                    <div style="font-size:12px;font-weight:800;color:#0f172a">Template Bars (${activeBarRows.length})</div>
                    <span style="font-size:10.5px;font-weight:700;color:#059669">${esc(studioState.activeTemplateName || "Active Template").slice(0, 26)}</span>
                  </div>
                  <div style="display:flex;flex-direction:column;gap:5px;max-height:330px;overflow-y:auto">
                    ${activeBarRows.map(r => `
                      <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;padding:5px 8px;border-radius:7px;border:1px solid ${(dState.selectedTarget && dState.selectedTarget.mark === r.mark) ? "#d97706" : "#e2e8f0"};background:${(dState.selectedTarget && dState.selectedTarget.mark === r.mark) ? "#fffbeb" : "#ffffff"};font-size:11.5px;opacity:${r.vis ? "1" : "0.45"}">
                        <div style="display:flex;align-items:center;gap:6px;min-width:0;overflow:hidden">
                          <span style="width:9px;height:9px;border-radius:50%;background:${esc(r.color)};flex-shrink:0"></span>
                          <b>${esc(r.mark)}</b>
                          <span style="font-family:monospace;color:#475569">T${r.dia} ${esc(r.lbl)}</span>
                        </div>
                        <div style="display:flex;gap:4px;flex-shrink:0">
                          <button type="button" class="dl-rs-btn" style="padding:2px 6px;font-size:11px" data-md-list-vis="${r.src}:${r.idx}" title="Show/Hide">${r.vis ? "👁" : "🚫"}</button>
                          <button type="button" class="dl-rs-btn" style="padding:2px 6px;font-size:11px" data-md-list-edit="${r.src}:${r.idx}" title="Edit bar">✏️</button>
                          <button type="button" class="dl-rs-btn" style="padding:2px 7px;font-size:11px;color:#dc2626;border-color:#fca5a5" data-md-list-del="${r.src}:${r.idx}" title="Remove">✕</button>
                        </div>
                      </div>
                    `).join("") || `<div style="font-size:11.5px;color:#64748b;text-align:center;padding:12px">No bars yet — click canvas or pick a Quick Shape / Dot.</div>`}
                  </div>
                </div>

                <!-- INLINE SAVE CUSTOM TEMPLATE RIGHT INSIDE FULL-SCREEN -->
                <div class="dl-rs-lcard" style="display:flex;flex-direction:column;gap:6px;padding:10px;background:#f0fdf4;border-color:#86efac">
                  <div style="font-size:11.5px;font-weight:800;color:#065f46">💾 Save as Custom Template</div>
                  <input id="md-save-tpl-name" type="text" placeholder="e.g. Custom T-Beam Heavy Shear + Arc Hooks" value="${esc(dState.saveTplName || studioState.manualSaveName || "")}" style="width:100%;padding:5px 7px;border:1px solid #86efac;border-radius:6px;font-size:11.5px;background:#ffffff"/>
                  <label style="display:flex;align-items:center;gap:6px;font-size:11px;color:#065f46;cursor:pointer">
                    <input type="checkbox" id="md-save-tpl-def" ${dState.saveTplDefault !== false ? "checked" : ""}/>
                    <span>★ Set as Default for Active Bridge &amp; 2D Drawings</span>
                  </label>
                  <button type="button" class="dl-rs-btn dl-rs-btn-pri" id="md-btn-save-tpl-go" style="width:100%;padding:7px;font-size:11.5px;font-weight:800;background:#059669;border-color:#059669">💾 Save &amp; Apply Template</button>
                </div>
              </div>
            </div>

            ${commitFooterHtml}
          </aside>
        </div>
      </div>`;
  }

  function bindDesignerEvents(root, dState, studioState, callbacks) {
    if (!root) return;
    const cid = studioState.activeComp;
    const visP = cid === "pile_cap" ? { ...studioState.params, pileLen: 3200 } : studioState.params;
    const compiled = callbacks.getCompiledSprayGroups();
    const initCanvas = renderInteractiveCanvasSvg(dState, studioState, compiled);
    let curXf = initCanvas.xf;
    let curSpec = initCanvas.planeSpec;
    let curEffCov = initCanvas.effCov;
    let curSnapGeo = extractCanvasSnapGeometry(dState, studioState, compiled, curSpec);

    let raf3dPending = false;
    const scheduleLive3DPreview = () => {
      if (!dState.show3dPreview || !callbacks.onUpdate3DPreview || raf3dPending) return;
      raf3dPending = true;
      requestAnimationFrame(() => {
        raf3dPending = false;
        if (!dState.show3dPreview) return;
        const draftSg = buildSprayGroupFromDraft(dState, curSpec, studioState);
        callbacks.onUpdate3DPreview(draftSg, Number(dState.preview3dOpacity != null ? dState.preview3dOpacity : 0.22));
      });
    };

    // Mount single shared Three.js WebGL preview immediately when `🧊 3D View` is ON
    const threeHost = root.querySelector("#md-three-host");
    if (dState.show3dPreview && threeHost && callbacks.onMount3DPreview) {
      const draftSg = buildSprayGroupFromDraft(dState, curSpec, studioState);
      callbacks.onMount3DPreview(threeHost, draftSg, Number(dState.preview3dOpacity != null ? dState.preview3dOpacity : 0.22));
    }

    const showFsToast = msg => {
      dState.toastText = msg;
      dState.toastAt = Date.now();
    };

    const removeBarBySource = (src, idx, markLbl) => {
      callbacks.pushHistory();
      if (src === "layer" && studioState.layers[idx]) studioState.layers.splice(idx, 1);
      else if (src === "custom" && studioState.customSprayGroups[idx]) studioState.customSprayGroups.splice(idx, 1);
      if (dState.selectedTarget && dState.selectedTarget.mark === markLbl) dState.selectedTarget = null;
      showFsToast(`Removed "${markLbl}" — synced to 3D, 2D & BBS`);
      callbacks.onTemplateChanged(`Removed bar "${markLbl}" from template!`);
    };

    const loadCustomIntoEditor = idx => {
      const sg = (studioState.customSprayGroups || [])[idx];
      if (!sg) return;
      dState.selectedTarget = { source: "custom", idx, mark: sg.mark };
      dState.draftMark = sg.mark || "U1";
      dState.draftDesc = sg.desc || "";
      dState.draftDia = sg.dia_mm || 16;
      dState.draftAltDia = sg.alt_dia_mm || 0;
      dState.draftColor = sg.color || "#ec4899";
      dState.draftShape = sg.shape || "21 (U-Bar)";
      dState.draftRole = sg.role || "main";
      dState.mirrorX = Boolean(sg.mirror_x);
      if (sg.gap) {
        dState.gapMode = (sg.array_path && sg.array_path.kind === "single") ? "single" : (sg.gap.mode || "gap");
        dState.gapMm = sg.gap.gap_mm || 150;
        dState.count = sg.gap.count || 6;
        dState.endGapMm = sg.gap.end_gap_mm || 100;
        dState.midGapMm = sg.gap.mid_gap_mm || 175;
        dState.endZoneRatio = sg.gap.end_zone_ratio || 0.25;
      }
      if (sg.array_path) dState.arrayKind = sg.array_path.kind || "linear";
      if (sg._mouseMeta) {
        dState.plane = sg._mouseMeta.plane || dState.plane;
        dState.draftMode = sg._mouseMeta.draftMode || "shape";
        dState.dotMode = sg._mouseMeta.dotMode || "click";
        dState.draftPtsUV = (sg._mouseMeta.draftPtsUV || []).map(q => [q[0], q[1]]);
        dState.draftSegArcs = Array.isArray(sg._mouseMeta.draftSegArcs)
          ? sg._mouseMeta.draftSegArcs.map(a => (a && isFinite(Number(a.bulge)) ? { bulge: Number(a.bulge) } : null))
          : [];
        dState.arrayAxis = sg._mouseMeta.arrayAxis || "perp";
        dState.shapePathMode = sg._mouseMeta.shapePathMode || "auto";
        dState.pathCircleUV = sg._mouseMeta.pathCircleUV ? { ...sg._mouseMeta.pathCircleUV } : null;
        dState.pathRectUV = Array.isArray(sg._mouseMeta.pathRectUV) ? sg._mouseMeta.pathRectUV.map(q => [q[0], q[1]]) : null;
        dState.pathArcUV = Array.isArray(sg._mouseMeta.pathArcUV) ? sg._mouseMeta.pathArcUV.map(q => [q[0], q[1]]) : [];
        dState.pathPolyUV = Array.isArray(sg._mouseMeta.pathPolyUV) ? sg._mouseMeta.pathPolyUV.map(q => [q[0], q[1]]) : [];
        dState.pathClosed = Boolean(sg._mouseMeta.pathClosed);
        dState.rotateAlongPath = Boolean(sg._mouseMeta.rotateAlongPath);
        dState.zonePreset = sg._mouseMeta.zonePreset || "full";
        dState.startOffsetMm = sg._mouseMeta.startOffsetMm != null ? sg._mouseMeta.startOffsetMm : dState.coverOverrideMm;
        dState.endOffsetMm = sg._mouseMeta.endOffsetMm != null ? sg._mouseMeta.endOffsetMm : dState.coverOverrideMm;
        dState.rowStartInsetMm = sg._mouseMeta.rowStartInsetMm || 0;
        dState.rowEndInsetMm = sg._mouseMeta.rowEndInsetMm || 0;
        dState.customPathUV = (sg._mouseMeta.customPathUV || []).map(q => [q[0], q[1]]);
        const hk = sg._mouseMeta.hooks || { hookPreset: "none", startHook: "none", endHook: "none", hookLenD: 0, hookFlip: false };
        dState.hookPreset = hk.hookPreset || inferHookPreset(hk.startHook, hk.endHook);
        dState.startHook = hk.startHook || "none";
        dState.endHook = hk.endHook || "none";
        dState.hookLenD = Number(hk.hookLenD || 0);
        dState.hookFlip = Boolean(hk.hookFlip);
        dState.placeDepthMm = sg._mouseMeta.placeDepthMm != null ? sg._mouseMeta.placeDepthMm : null;
        dState.rotZDeg = Number(sg._mouseMeta.rotZDeg || 0);
        dState.refPtMode = sg._mouseMeta.refPtMode || "first";
        dState.customRefUV = Array.isArray(sg._mouseMeta.customRefUV) ? sg._mouseMeta.customRefUV.slice(0, 2) : null;
        dState.pickingRefPt = false;
      } else if (sg.bar_line && Array.isArray(sg.bar_line.points) && sg.bar_line.coord_mode === "mm_abs") {
        dState.draftMode = "shape";
        dState.draftPtsUV = sg.bar_line.points.map(pt => [Number(pt[curSpec.uAxis] || 0), Number(pt[curSpec.vAxis] || 0)]);
        dState.hookPreset = "none"; dState.startHook = "none"; dState.endHook = "none"; dState.hookLenD = 0; dState.hookFlip = false;
        dState.placeDepthMm = null; dState.rotZDeg = 0; dState.refPtMode = "first"; dState.customRefUV = null; dState.pickingRefPt = false;
      }
      dState.tool = dState.draftMode === "point" ? "point" : "select";
      callbacks.rerenderDesigner();
    };

    const commitDraftToTemplate = () => {
      // Multi-girder 1-click Auto-Stirrup placement when `repeatAllGirders` is checked!
      if (dState.tool === "stirrup_auto" && dState.repeatAllGirders) {
        const gZones = clusterDotsBySubZone(cid, visP, curSnapGeo.dots || []).filter(z => String(z.id || "").startsWith("girder_"));
        if (gZones.length >= 2) {
          const used = new Set([
            ...(studioState.layers || []).map(l => String(l.mark || "").toUpperCase()),
            ...(studioState.customSprayGroups || []).map(g => String(g.mark || "").toUpperCase()),
          ]);
          const allocMk = () => {
            const pref = String(dState.draftMark || "").trim().toUpperCase();
            if (pref && !used.has(pref)) { used.add(pref); return pref; }
            for (let i = 1; i < 99; i++) {
              const m = `U${i}`;
              if (!used.has(m)) { used.add(m); return m; }
            }
            return `U${Math.floor(Math.random() * 90 + 10)}`;
          };
          const created = [];
          gZones.forEach(gz => {
            const sgOne = buildSprayGroupFromAutoStirrup({ ...dState, mirrorX: false }, curSpec, studioState, gz.dots, allocMk());
            if (sgOne) {
              sgOne.desc = `${sgOne.desc} (${gz.label})`;
              created.push(sgOne);
            }
          });
          if (created.length) {
            callbacks.pushHistory();
            created.forEach(sg => studioState.customSprayGroups.push(sg));
            dState.selectedBarDots = [];
            dState.draftMark = nextCustomMark(studioState);
            dState.draftColor = PALETTE[(studioState.customSprayGroups.length + 5) % PALETTE.length];
            showFsToast(`Auto-placed stirrups on ALL ${created.length} girders — synced to 3D, 2D & BBS`);
            callbacks.onTemplateChanged(`Auto-placed stirrups on all ${created.length} girders!`);
            return;
          }
        }
      }

      const sg = buildSprayGroupFromDraft(dState, curSpec, studioState);
      if (!sg) {
        showFsToast(
          dState.tool === "stirrup_auto"
            ? "Select longitudinal bar dots on canvas first!"
            : (dState.draftMode === "point" ? "Click inside concrete to place dots first!" : "Draw at least 2 points (or pick a Quick Shape) first!")
        );
        return callbacks.rerenderDesigner();
      }
      callbacks.pushHistory();
      if (dState.tool !== "stirrup_auto" && dState.selectedTarget && dState.selectedTarget.source === "custom" && studioState.customSprayGroups[dState.selectedTarget.idx]) {
        studioState.customSprayGroups[dState.selectedTarget.idx] = sg;
        showFsToast(`Updated "${sg.mark}" (T${sg.dia_mm}) — synced to 3D, 2D & BBS`);
        callbacks.onTemplateChanged(`Updated "${sg.mark}" (T${sg.dia_mm})!`);
      } else {
        studioState.customSprayGroups.push(sg);
        const addedMark = sg.mark;
        if (dState.tool === "stirrup_auto") {
          dState.selectedBarDots = [];
        } else {
          dState.draftPtsUV = [];
          dState.draftSegArcs = [];
          dState.customPathUV = [];
        }
        dState.draftMark = nextCustomMark(studioState);
        dState.draftColor = PALETTE[(studioState.customSprayGroups.length + 5) % PALETTE.length];
        dState.selectedTarget = null;
        showFsToast(`Added "${addedMark}" (T${sg.dia_mm}) — synced to 3D, 2D & BBS`);
        callbacks.onTemplateChanged(`Added "${addedMark}" (T${sg.dia_mm})!`);
      }
    };

    const togglePickedBarDot = dotObj => {
      if (!Array.isArray(dState.selectedBarDots)) dState.selectedBarDots = [];
      const exIdx = dState.selectedBarDots.findIndex(d => d.id === dotObj.id || Math.hypot(d.u - dotObj.u, d.v - dotObj.v) < 5);
      if (exIdx >= 0) dState.selectedBarDots.splice(exIdx, 1);
      else dState.selectedBarDots.push(dotObj);
    };

    // Fast in-place `<g id="md-base-layer">` update WITHOUT destroying `<svg id="rs-mouse-svg">`!
    const svgEl = root.querySelector("#rs-mouse-svg");
    const refreshBaseInPlace = () => {
      if (!svgEl) return;
      curXf = buildCanvasTransform(curSpec, 1240, 760, dState);
      const compNow = callbacks.getCompiledSprayGroups();
      curSnapGeo = extractCanvasSnapGeometry(dState, studioState, compNow, curSpec);
      const baseG = svgEl.querySelector("#md-base-layer");
      if (baseG) {
        baseG.innerHTML = renderCanvasBaseMarkup(dState, studioState, compNow, curXf, curSpec, curEffCov);
        bindBaseElementHandlers();
      }
      const liveG = svgEl.querySelector("#md-live-overlay");
      if (liveG) liveG.innerHTML = renderLiveOverlayMarkup(dState, curXf, curSpec);
    };

    const updateLiveOverlayOnly = () => {
      if (!svgEl) return;
      const liveG = svgEl.querySelector("#md-live-overlay");
      if (liveG) liveG.innerHTML = renderLiveOverlayMarkup(dState, curXf, curSpec);
      const cTxt = svgEl.querySelector("#md-cursor-text");
      if (cTxt && dState.hoverCursorUV) {
        const axU = curSpec.uAxis === 0 ? "X" : (curSpec.uAxis === 1 ? "Y" : "Z");
        const axV = curSpec.vAxis === 0 ? "X" : (curSpec.vAxis === 1 ? "Y" : "Z");
        cTxt.textContent = `${axU}=${round1(dState.hoverCursorUV[0])} mm, ${axV}=${round1(dState.hoverCursorUV[1])} mm${dState.hoverSnapTag ? " · 🧲 " + dState.hoverSnapTag : ""}`;
      }
    };

    const clientToRawUV = evt => {
      const rect = svgEl.getBoundingClientRect();
      const rW = Math.max(1, rect.width), rH = Math.max(1, rect.height);
      const s = Math.min(rW / curXf.W, rH / curXf.H);
      const offX = 0.5 * (rW - curXf.W * s);
      const offY = 0.5 * (rH - curXf.H * s);
      const px = (evt.clientX - rect.left - offX) / Math.max(1e-6, s);
      const py = (evt.clientY - rect.top - offY) / Math.max(1e-6, s);
      return [curXf.invU(px), curXf.invV(py)];
    };

    const clientToUV = (evt, freeNoCoverClamp = false) => {
      const [rawU, rawV] = clientToRawUV(evt);
      if (freeNoCoverClamp) return { u: round1(rawU), v: round1(rawV), snapTag: "", snapMeta: null };
      const snapTolMm = 14 / Math.max(0.01, curXf.sc);
      const prevPt = (dState.tool === "sketch" && dState.draftPtsUV.length)
        ? dState.draftPtsUV[dState.draftPtsUV.length - 1]
        : (dState.tool === "point" && dState.dotMode === "row_2click" && dState.draftPtsUV.length === 1 ? dState.draftPtsUV[0] : null);
      const tanMode = (dState.tool === "point" || (dState.dragVertexIdx >= 0 && dState.draftMode === "point")) ? "dot" : "line";
      const effSnapGeo = {
        dots: curSnapGeo.dots || [],
        lines: curSnapGeo.lines || [],
      };
      // Include active draft dots/lines so user can snap to their own just-drawn bars too!
      if (tanMode === "line" && dState.draftMode === "point" && dState.draftPtsUV.length) {
        effSnapGeo.dots = effSnapGeo.dots.concat(dState.draftPtsUV.map(([u, v], i) => ({ id: `DR_${i}`, u, v, dia: dState.draftDia || 16, mark: dState.draftMark || "U" })));
      }
      if (tanMode === "dot" && dState.draftMode === "shape" && dState.draftPtsUV.length >= 2) {
        effSnapGeo.lines = effSnapGeo.lines.concat([{ pts: dState.draftPtsUV, dia: dState.draftDia || 12, mark: dState.draftMark || "U" }]);
      }
      return snapAndClampPointToCover(rawU, rawV, curSpec, curEffCov, {
        autoCover: dState.autoCover,
        tangentSnap: Boolean(dState.tangentSnap) && dState.tool !== "stirrup_auto",
        tanMode,
        draftDia: dState.draftDia || 16,
        snapGeo: effSnapGeo,
        gridMm: dState.gridMm,
        snapTolMm,
        ortho: dState.ortho || evt.shiftKey,
        prevPt,
      });
    };

    const handleCanvasClick = evt => {
      // Reference Pivot Picking Mode (takes top priority so user can click exact pivot anywhere!)
      if (dState.pickingRefPt) {
        const pt = clientToUV(evt, !dState.autoCover);
        dState.customRefUV = [round1(pt.u), round1(pt.v)];
        dState.refPtMode = "custom";
        dState.pickingRefPt = false;
        showFsToast(`Reference Pivot set at (${round1(pt.u)}, ${round1(pt.v)}) mm`);
        callbacks.rerenderDesigner();
        return;
      }
      if (dState.tool === "erase" || dState.tool === "select") return;
      if (dState.tool === "stirrup_auto") {
        // Fallback nearest-dot click within generous radius so clicking close to any dot selects it cleanly!
        const [rawU, rawV] = clientToRawUV(evt);
        const tol = 18 / Math.max(0.01, curXf.sc);
        let bestDot = null, bestD = tol;
        (curSnapGeo.dots || []).forEach(dt => {
          const d = Math.hypot(dt.u - rawU, dt.v - rawV);
          if (d < bestD) { bestD = d; bestDot = dt; }
        });
        if (bestDot) {
          togglePickedBarDot(bestDot);
          callbacks.rerenderDesigner();
        }
        return;
      }
      const appendPolylineVertexUV = (nextU, nextV, forceArcFlag = false) => {
        if (!Array.isArray(dState.draftSegArcs)) dState.draftSegArcs = [];
        const prevLen = dState.draftPtsUV.length;
        const last = prevLen > 0 ? dState.draftPtsUV[prevLen - 1] : null;
        if (last && Math.hypot(nextU - last[0], nextV - last[1]) <= 4) return false;
        if (prevLen >= 1) {
          // Ensure draftSegArcs stays aligned to prevLen - 1
          while (dState.draftSegArcs.length < prevLen - 1) dState.draftSegArcs.push(null);
          if (dState.draftSegArcs.length > prevLen - 1) dState.draftSegArcs.length = prevLen - 1;
          const makeArc = forceArcFlag || dState.plineSegMode === "arc";
          if (makeArc) {
            const rExp = Number(dState.plineArcRadiusMm || 0);
            const flipSgn = dState.plineArcFlip ? 1 : -1;
            const bVal = (rExp > 0)
              ? radiusToBulgeUV(last, [nextU, nextV], rExp, flipSgn)
              : computeTangentBulgeUV(getLastPolylineEndTangentUV(dState.draftPtsUV, dState.draftSegArcs), last, [nextU, nextV], flipSgn);
            dState.draftSegArcs.push({ bulge: bVal });
          } else {
            dState.draftSegArcs.push(null);
          }
        }
        dState.draftPtsUV.push([round1(nextU), round1(nextV)]);
        return true;
      };

      const pt = clientToUV(evt);
      if (dState.tool === "sketch") {
        dState.draftMode = "shape";
        if (appendPolylineVertexUV(pt.u, pt.v, false)) {
          callbacks.rerenderDesigner();
        }
      } else if (dState.tool === "point") {
        dState.draftMode = "point";
        dState.draftShape = "00 (Straight)";
        if (dState.draftDesc === "Custom Mouse-Sketched Bar") dState.draftDesc = "Longitudinal Bars (Dots)";
        const dm = dState.dotMode || "click";
        if (dm === "click") {
          const dup = dState.draftPtsUV.some(([u, v]) => Math.hypot(u - pt.u, v - pt.v) < 5);
          if (!dup) dState.draftPtsUV.push([pt.u, pt.v]);
        } else if (dm === "row_2click") {
          if (dState.draftPtsUV.length >= 2) dState.draftPtsUV = [[pt.u, pt.v]];
          else dState.draftPtsUV.push([pt.u, pt.v]);
        } else if (dm === "circle") {
          if (!dState.pathCircleUV) initEditablePathInZone("circle", dState, cid, visP, curSpec, curEffCov, true);
          dState.pathCircleUV.cu = pt.u;
          dState.pathCircleUV.cv = pt.v;
          dState.draftPtsUV = [[round1(pt.u + dState.pathCircleUV.r), pt.v]];
        } else if (dm === "polyline") {
          if (!Array.isArray(dState.pathPolyUV)) dState.pathPolyUV = [];
          const lastP = dState.pathPolyUV[dState.pathPolyUV.length - 1];
          if (!lastP || Math.hypot(pt.u - lastP[0], pt.v - lastP[1]) > 5) {
            dState.pathPolyUV.push([pt.u, pt.v]);
            if (!dState.draftPtsUV.length) dState.draftPtsUV = [[pt.u, pt.v]];
          }
        } else if (dm === "rect" || dm === "arc") {
          showFsToast(dm === "rect" ? "Drag cyan C1–C4 handles to reshape rectangle!" : "Drag cyan START / ARC / END handles to reshape arc!");
        } else {
          dState.draftPtsUV = [[pt.u, pt.v]];
        }
        callbacks.rerenderDesigner();
      } else if (dState.tool === "array_path") {
        if (dState.shapePathMode === "polyline") {
          if (!Array.isArray(dState.pathPolyUV)) dState.pathPolyUV = [];
          const lastP = dState.pathPolyUV[dState.pathPolyUV.length - 1];
          if (!lastP || Math.hypot(pt.u - lastP[0], pt.v - lastP[1]) > 5) {
            dState.pathPolyUV.push([pt.u, pt.v]);
          }
        } else {
          if (dState.customPathUV.length >= 2) dState.customPathUV = [];
          dState.customPathUV.push([pt.u, pt.v]);
          dState.arrayAxis = "custom";
          dState.zonePreset = "custom";
        }
        callbacks.rerenderDesigner();
      }
    };

    function bindBaseElementHandlers() {
      if (!svgEl) return;
      svgEl.querySelectorAll("[data-md-pickdot]").forEach(el => {
        el.onclick = evt => {
          if (dState.tool !== "stirrup_auto") return;
          evt.stopPropagation();
          togglePickedBarDot({
            id: el.getAttribute("data-md-pickdot"),
            u: Number(el.getAttribute("data-md-picku")),
            v: Number(el.getAttribute("data-md-pickv")),
            dia: Number(el.getAttribute("data-md-pickdia") || 16),
            mark: el.getAttribute("data-md-pickmark") || "B",
            color: el.getAttribute("data-md-pickcol") || "#dc2626",
          });
          callbacks.rerenderDesigner();
        };
      });

      svgEl.querySelectorAll("[data-md-hit-mark]").forEach(el => {
        el.onmouseenter = () => {
          const mk = el.getAttribute("data-md-hit-mark");
          if (!dState.hoveredTarget || dState.hoveredTarget.mark !== mk) {
            dState.hoveredTarget = { mark: mk, source: el.getAttribute("data-md-hit-src") };
            refreshBaseInPlace();
          }
        };
        el.onmouseleave = () => {
          if (dState.hoveredTarget) {
            dState.hoveredTarget = null;
            refreshBaseInPlace();
          }
        };
        el.onclick = evt => {
          if (dState.tool !== "erase" && dState.tool !== "select") return;
          evt.stopPropagation();
          const mk = el.getAttribute("data-md-hit-mark");
          const lIdx = (studioState.layers || []).findIndex(l => l.mark === mk);
          const cIdx = (studioState.customSprayGroups || []).findIndex(g => g.mark === mk);
          if (dState.tool === "erase") {
            if (cIdx >= 0) removeBarBySource("custom", cIdx, mk);
            else if (lIdx >= 0) removeBarBySource("layer", lIdx, mk);
          } else {
            if (cIdx >= 0) loadCustomIntoEditor(cIdx);
            else if (lIdx >= 0) {
              dState.selectedTarget = { source: "layer", idx: lIdx, mark: mk };
              callbacks.rerenderDesigner();
            }
          }
        };
      });

      svgEl.querySelectorAll("[data-md-vtx]").forEach(el => {
        el.onmousedown = evt => {
          if (evt.button === 2 && dState.draftMode === "point" && dState.dotMode === "click") {
            evt.preventDefault();
            evt.stopPropagation();
            const vi = Number(el.getAttribute("data-md-vtx"));
            if (vi >= 0 && vi < dState.draftPtsUV.length) {
              dState.draftPtsUV.splice(vi, 1);
              callbacks.rerenderDesigner();
            }
            return;
          }
          if (evt.button !== 0) return;
          evt.stopPropagation();
          dState.dragVertexIdx = Number(el.getAttribute("data-md-vtx"));
        };
      });

      svgEl.querySelectorAll("[data-md-archandle]").forEach(el => {
        el.onmousedown = evt => {
          const segIdx = Number(el.getAttribute("data-md-archandle"));
          if (evt.button === 2) {
            evt.preventDefault();
            evt.stopPropagation();
            if (!Array.isArray(dState.draftSegArcs)) dState.draftSegArcs = [];
            dState.draftSegArcs[segIdx] = null;
            showFsToast("Straightened segment back to Line");
            callbacks.rerenderDesigner();
            return;
          }
          if (evt.button !== 0) return;
          evt.stopPropagation();
          dState.dragArcHandleIdx = segIdx;
        };
      });

      svgEl.querySelectorAll("[data-md-phandle]").forEach(el => {
        el.onmousedown = evt => {
          const pType = el.getAttribute("data-md-phandle");
          const pIdx = Number(el.getAttribute("data-md-pidx") || 0);
          if (evt.button === 2 && pType === "poly_pt" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length > 2) {
            evt.preventDefault();
            evt.stopPropagation();
            dState.pathPolyUV.splice(pIdx, 1);
            callbacks.rerenderDesigner();
            return;
          }
          if (evt.button !== 0) return;
          evt.stopPropagation();
          dState.dragPathHandle = { type: pType, idx: pIdx };
        };
      });
    }

    if (svgEl) {
      bindBaseElementHandlers();
      let leftDownPos = null;
      let marqueeStartUV = null;
      svgEl.oncontextmenu = evt => evt.preventDefault();
      svgEl.onwheel = evt => {
        evt.preventDefault();
        const factor = evt.deltaY < 0 ? 1.18 : 1 / 1.18;
        dState.zoom = clamp((Number(dState.zoom || 1)) * factor, 0.5, 8.0);
        callbacks.rerenderDesigner();
      };
      svgEl.onmousedown = evt => {
        if (evt.button === 1 || evt.button === 2 || evt.altKey) {
          evt.preventDefault();
          dState.isPanning = true;
          dState.panStartClient = [evt.clientX, evt.clientY];
          dState.panStartUV = [Number(dState.panU || 0), Number(dState.panV || 0)];
        } else if (evt.button === 0 && dState.dragVertexIdx < 0 && dState.dragArcHandleIdx < 0 && !dState.dragPathHandle) {
          leftDownPos = [evt.clientX, evt.clientY];
          if (dState.tool === "stirrup_auto") {
            const [ru, rv] = clientToRawUV(evt);
            marqueeStartUV = [ru, rv];
            dState.marqueeBoxUV = null;
          }
        }
      };
      svgEl.onmousemove = evt => {
        if (dState.isPanning && dState.panStartClient && dState.panStartUV) {
          const rect = svgEl.getBoundingClientRect();
          const s = Math.min(Math.max(1, rect.width) / curXf.W, Math.max(1, rect.height) / curXf.H);
          const dxSvg = (evt.clientX - dState.panStartClient[0]) / Math.max(1e-6, s);
          const dySvg = (evt.clientY - dState.panStartClient[1]) / Math.max(1e-6, s);
          dState.panU = round1(dState.panStartUV[0] - dxSvg / Math.max(1e-6, curXf.sc));
          dState.panV = round1(dState.panStartUV[1] + dySvg / Math.max(1e-6, curXf.sc));
          refreshBaseInPlace();
          return;
        }
        if (dState.tool === "stirrup_auto" && marqueeStartUV && leftDownPos) {
          const dPx = Math.hypot(evt.clientX - leftDownPos[0], evt.clientY - leftDownPos[1]);
          const [ru, rv] = clientToRawUV(evt);
          dState.hoverCursorUV = [round1(ru), round1(rv)];
          dState.hoverSnapTag = "Drag box to select bars";
          dState.hoverSnapMeta = null;
          if (dPx > 10) {
            dState.marqueeBoxUV = { u0: marqueeStartUV[0], v0: marqueeStartUV[1], u1: ru, v1: rv };
          }
          updateLiveOverlayOnly();
          return;
        }
        const dh = dState.dragPathHandle;
        if (dh) {
          const freeRim = dh.type === "circle_rim";
          const pt = clientToUV(evt, freeRim);
          dState.hoverCursorUV = [pt.u, pt.v];
          dState.hoverSnapTag = pt.snapTag;
          dState.hoverSnapMeta = pt.snapMeta || null;
          if (dh.type === "circle_center" && dState.pathCircleUV) {
            dState.pathCircleUV.cu = pt.u;
            dState.pathCircleUV.cv = pt.v;
            if (dState.draftMode === "point") dState.draftPtsUV = [[round1(pt.u + dState.pathCircleUV.r), pt.v]];
          } else if (dh.type === "circle_rim" && dState.pathCircleUV) {
            const c = dState.pathCircleUV;
            c.r = round1(clamp(Math.hypot(pt.u - c.cu, pt.v - c.cv), 25, 12000));
            c.rimAngDeg = round1(Math.atan2(pt.v - c.cv, pt.u - c.cu) * (180 / PI));
            if (dState.draftMode === "point") dState.draftPtsUV = [[round1(c.cu + c.r), c.cv]];
          } else if (dh.type === "rect_pt" && Array.isArray(dState.pathRectUV) && dState.pathRectUV[dh.idx]) {
            dState.pathRectUV[dh.idx] = [pt.u, pt.v];
            if (dState.draftMode === "point" && dh.idx === 0) dState.draftPtsUV = [[pt.u, pt.v]];
          } else if (dh.type === "arc_pt" && Array.isArray(dState.pathArcUV) && dState.pathArcUV[dh.idx]) {
            dState.pathArcUV[dh.idx] = [pt.u, pt.v];
            if (dState.draftMode === "point" && dh.idx === 0) dState.draftPtsUV = [[pt.u, pt.v]];
          } else if (dh.type === "poly_pt" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV[dh.idx]) {
            dState.pathPolyUV[dh.idx] = [pt.u, pt.v];
            if (dState.draftMode === "point" && dh.idx === 0) dState.draftPtsUV = [[pt.u, pt.v]];
          } else if (dh.type === "line_pt" && Array.isArray(dState.customPathUV) && dState.customPathUV[dh.idx]) {
            dState.customPathUV[dh.idx] = [pt.u, pt.v];
          }
          refreshBaseInPlace();
          scheduleLive3DPreview();
          return;
        }
        if (dState.dragArcHandleIdx >= 0 && dState.draftPtsUV[dState.dragArcHandleIdx] && dState.draftPtsUV[dState.dragArcHandleIdx + 1]) {
          const freePt = clientToUV(evt, true);
          const a = dState.draftPtsUV[dState.dragArcHandleIdx];
          const b = dState.draftPtsUV[dState.dragArcHandleIdx + 1];
          const newB = computeBulgeFromMidUV(a, b, freePt.u, freePt.v);
          if (!Array.isArray(dState.draftSegArcs)) dState.draftSegArcs = [];
          while (dState.draftSegArcs.length <= dState.dragArcHandleIdx) dState.draftSegArcs.push(null);
          dState.draftSegArcs[dState.dragArcHandleIdx] = Math.abs(newB) > 1e-4 ? { bulge: newB } : null;
          dState.hoverCursorUV = [freePt.u, freePt.v];
          dState.hoverSnapTag = Math.abs(newB) > 1e-4 ? `ARC R=${Math.round(computeArcMidpointUV(a, b, newB).radius)}mm` : "LINE (Straight)";
          refreshBaseInPlace();
          scheduleLive3DPreview();
          return;
        }
        const pt = clientToUV(evt);
        dState.hoverCursorUV = [pt.u, pt.v];
        dState.hoverSnapTag = pt.snapTag;
        dState.hoverSnapMeta = pt.snapMeta || null;
        if (dState.dragVertexIdx >= 0 && dState.draftPtsUV[dState.dragVertexIdx]) {
          dState.draftPtsUV[dState.dragVertexIdx] = [pt.u, pt.v];
          refreshBaseInPlace();
          scheduleLive3DPreview();
          return;
        }
        // ZERO DOM REPLACEMENT! Instant 60fps overlay update — clicks NEVER drop!
        updateLiveOverlayOnly();
      };
      svgEl.onmouseup = evt => {
        if (dState.isPanning) {
          dState.isPanning = false;
          dState.panStartClient = null;
          leftDownPos = null;
          marqueeStartUV = null;
          return;
        }
        if (dState.tool === "stirrup_auto" && dState.marqueeBoxUV) {
          const mb = dState.marqueeBoxUV;
          const uLo = Math.min(mb.u0, mb.u1), uHi = Math.max(mb.u0, mb.u1);
          const vLo = Math.min(mb.v0, mb.v1), vHi = Math.max(mb.v0, mb.v1);
          dState.marqueeBoxUV = null;
          marqueeStartUV = null;
          leftDownPos = null;
          const inBox = (curSnapGeo.dots || []).filter(dt => dt.u >= uLo && dt.u <= uHi && dt.v >= vLo && dt.v <= vHi);
          if (evt.shiftKey) {
            inBox.forEach(dt => {
              if (!(dState.selectedBarDots || []).some(x => x.id === dt.id)) dState.selectedBarDots.push(dt);
            });
          } else {
            dState.selectedBarDots = inBox.slice();
          }
          callbacks.rerenderDesigner();
          return;
        }
        marqueeStartUV = null;
        if (dState.dragPathHandle) {
          dState.dragPathHandle = null;
          leftDownPos = null;
          callbacks.rerenderDesigner();
          return;
        }
        if (dState.dragArcHandleIdx >= 0) {
          dState.dragArcHandleIdx = -1;
          leftDownPos = null;
          callbacks.rerenderDesigner();
          return;
        }
        if (dState.dragVertexIdx >= 0) {
          dState.dragVertexIdx = -1;
          leftDownPos = null;
          callbacks.rerenderDesigner();
          return;
        }
        if (evt.button === 0 && leftDownPos) {
          const distPx = Math.hypot(evt.clientX - leftDownPos[0], evt.clientY - leftDownPos[1]);
          leftDownPos = null;
          if (distPx <= 10) {
            handleCanvasClick(evt);
          }
        }
      };
      svgEl.ondblclick = evt => {
        evt.preventDefault();
        if (dState.tool === "sketch" && dState.draftPtsUV.length >= 2) {
          commitDraftToTemplate();
        }
      };
    }

    // Keyboard shortcuts (Enter = Add Bar/Dots, Backspace = Undo Last Point, Arrows = Precision Grid Nudge!)
    if (window._dlMouseDesignerKeyHandler) {
      window.removeEventListener("keydown", window._dlMouseDesignerKeyHandler);
    }
    window._dlMouseDesignerKeyHandler = evt => {
      if (!document.getElementById("rs-mouse-designer-root")) return;
      const tag = (evt.target && evt.target.tagName || "").toUpperCase();
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      if (evt.key === "Enter") {
        evt.preventDefault();
        commitDraftToTemplate();
      } else if ((evt.key === "a" || evt.key === "A") && dState.tool === "sketch" && !evt.ctrlKey && !evt.metaKey) {
        evt.preventDefault();
        dState.plineSegMode = "arc";
        showFsToast("AutoCAD PLINE switched to ARC (curved) segment mode");
        callbacks.rerenderDesigner();
      } else if ((evt.key === "l" || evt.key === "L") && dState.tool === "sketch" && !evt.ctrlKey && !evt.metaKey) {
        evt.preventDefault();
        dState.plineSegMode = "line";
        showFsToast("AutoCAD PLINE switched to LINE (straight) segment mode");
        callbacks.rerenderDesigner();
      } else if (evt.key === "Backspace" && dState.draftPtsUV.length > 0 && dState.tool !== "stirrup_auto") {
        evt.preventDefault();
        dState.draftPtsUV.pop();
        if (Array.isArray(dState.draftSegArcs) && dState.draftSegArcs.length >= dState.draftPtsUV.length) {
          dState.draftSegArcs.length = Math.max(0, dState.draftPtsUV.length - 1);
        }
        callbacks.rerenderDesigner();
      } else if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(evt.key) && dState.draftPtsUV.length > 0 && dState.tool !== "stirrup_auto") {
        evt.preventDefault();
        const step = Number(dState.gridMm || 0) > 0 ? Number(dState.gridMm) : 1;
        const idx = dState.draftPtsUV.length - 1;
        const p = dState.draftPtsUV[idx];
        if (evt.key === "ArrowLeft") p[0] = round1(p[0] - step);
        else if (evt.key === "ArrowRight") p[0] = round1(p[0] + step);
        else if (evt.key === "ArrowUp") p[1] = round1(p[1] + step);
        else if (evt.key === "ArrowDown") p[1] = round1(p[1] - step);
        callbacks.rerenderDesigner();
      }
    };
    window.addEventListener("keydown", window._dlMouseDesignerKeyHandler);

    // Top bar: Component Switcher, Viewport Layout (2D | 2D+3D | 3D), Split Dir, CAD Theme, Grid, Tangent Snap, Auto-Cover, Ortho, Zoom, Save & Native Fullscreen (K-97)
    const fsClose = root.querySelector("#md-btn-fs-close");
    if (fsClose) {
      fsClose.onclick = () => {
        try { if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(() => {}); } catch (_) {}
        if (callbacks.onCloseFullScreen) callbacks.onCloseFullScreen();
      };
    }
    const fsUndo = root.querySelector("#md-btn-fs-undo");
    if (fsUndo) fsUndo.onclick = () => callbacks.onUndo && callbacks.onUndo();
    const compSel = root.querySelector("#md-sel-comp");
    if (compSel) {
      compSel.onchange = () => {
        if (callbacks.onSwitchComponent) callbacks.onSwitchComponent(compSel.value);
      };
    }
    const setViewLayout = (lay) => {
      dState._userSetLayout = true;
      if (lay === "2d") {
        dState.viewLayout = "2d";
        dState.show3dPreview = false;
      } else if (lay === "3d") {
        dState.viewLayout = "3d";
        dState.show3dPreview = true;
      } else {
        dState.viewLayout = "split";
        dState.show3dPreview = true;
      }
      callbacks.rerenderDesigner();
    };
    root.querySelectorAll("[data-md-vlayout]").forEach(btn => {
      btn.onclick = () => {
        const lay = btn.getAttribute("data-md-vlayout") || "split";
        // Preserve legacy toggle semantics if clicking #md-btn-3d-toggle when already in split!
        if (btn.id === "md-btn-3d-toggle" && getEffectiveViewLayout(dState) === "split") {
          setViewLayout("2d");
        } else {
          setViewLayout(lay);
        }
      };
    });
    const splitDirBtn = root.querySelector("#md-btn-split-dir");
    if (splitDirBtn) {
      splitDirBtn.onclick = () => {
        dState.splitDir = dState.splitDir === "tb" ? "lr" : "tb";
        showFsToast(dState.splitDir === "tb" ? "Split layout: Top 2D / Bottom 3D" : "Split layout: Left 2D / Right 3D");
        callbacks.rerenderDesigner();
      };
    }
    const cadThemeBtn = root.querySelector("#md-btn-cad-theme");
    if (cadThemeBtn) {
      cadThemeBtn.onclick = () => {
        dState.cadTheme = dState.cadTheme === "dark" ? "light" : "dark";
        showFsToast(dState.cadTheme === "dark" ? "AutoCAD Dark Canvas ON" : "Light Print Canvas ON");
        callbacks.rerenderDesigner();
      };
    }
    const nativeFsBtn = root.querySelector("#md-btn-native-fs");
    if (nativeFsBtn) {
      nativeFsBtn.onclick = async () => {
        try {
          if (document.fullscreenElement) {
            if (document.exitFullscreen) await document.exitFullscreen();
          } else {
            const targetEl = document.getElementById("rs-mouse-designer-root") || document.documentElement;
            if (targetEl && targetEl.requestFullscreen) await targetEl.requestFullscreen();
          }
          setTimeout(() => callbacks.rerenderDesigner(), 80);
        } catch (_) {
          showFsToast("Fullscreen maximized inside browser window");
        }
      };
    }
    const switchInspectorTab = (tabName, focusSelector) => {
      dState.inspectorTab = tabName;
      root.querySelectorAll(".dl-cad-itab").forEach(tbBtn => {
        tbBtn.classList.toggle("is-on", tbBtn.getAttribute("data-md-itab") === tabName);
      });
      root.querySelectorAll(".dl-cad-ipane").forEach(pn => {
        pn.style.display = pn.getAttribute("data-md-ipane") === tabName ? "flex" : "none";
      });
      if (focusSelector) {
        const el = root.querySelector(focusSelector);
        if (el) setTimeout(() => { try { el.focus(); } catch (_) {} }, 25);
      }
    };
    root.querySelectorAll("[data-md-itab]").forEach(btn => {
      btn.onclick = () => switchInspectorTab(btn.getAttribute("data-md-itab") || "setup");
    });
    const fsSaveBtn = root.querySelector("#md-btn-fs-save");
    if (fsSaveBtn) {
      fsSaveBtn.onclick = () => switchInspectorTab("bars", "#md-save-tpl-name");
    }
    const saveNameInp = root.querySelector("#md-save-tpl-name");
    if (saveNameInp) saveNameInp.oninput = () => { dState.saveTplName = saveNameInp.value; };
    const saveDefChk = root.querySelector("#md-save-tpl-def");
    if (saveDefChk) saveDefChk.onchange = () => { dState.saveTplDefault = saveDefChk.checked; };
    const saveGoBtn = root.querySelector("#md-btn-save-tpl-go");
    if (saveGoBtn) {
      saveGoBtn.onclick = () => {
        const nm = (saveNameInp ? saveNameInp.value : dState.saveTplName) || "";
        const mkDef = saveDefChk ? saveDefChk.checked : (dState.saveTplDefault !== false);
        if (callbacks.onSaveTemplate) {
          callbacks.onSaveTemplate(nm, mkDef);
          showFsToast(`Saved template${mkDef ? " & starred as ★ Default" : ""}!`);
          callbacks.rerenderDesigner();
        }
      };
    }
    const expand3dBtn = root.querySelector("#md-btn-3d-expand");
    if (expand3dBtn) {
      expand3dBtn.onclick = () => setViewLayout(getEffectiveViewLayout(dState) === "3d" ? "split" : "3d");
    }
    const paths3dBtn = root.querySelector("#md-btn-3d-paths");
    if (paths3dBtn) {
      paths3dBtn.onclick = () => {
        if (callbacks.onToggle3DPaths) callbacks.onToggle3DPaths();
        callbacks.rerenderDesigner();
      };
    }
    root.querySelectorAll("[data-md-rail-act]").forEach(btn => {
      btn.onclick = () => {
        const act = btn.getAttribute("data-md-rail-act");
        if (act === "fit") {
          dState.zoom = 1; dState.panU = 0; dState.panV = 0;
          callbacks.rerenderDesigner();
        } else if (act === "pivot") {
          dState.tool = "sketch";
          dState.draftMode = "shape";
          dState.pickingRefPt = !dState.pickingRefPt;
          dState.inspectorTab = "setup";
          showFsToast(dState.pickingRefPt ? "Click anywhere on 2D canvas to set Pivot" : "Pivot pick cancelled");
          callbacks.rerenderDesigner();
        }
      };
    });
    const gridSel = root.querySelector("#md-sel-grid");
    if (gridSel) {
      gridSel.onchange = () => {
        dState.gridMm = clamp(Number(gridSel.value || 0), 0, 500);
        showFsToast(dState.gridMm > 0 ? `Grid increment set to ${dState.gridMm} mm` : "Grid snap OFF (Free precision)");
        callbacks.rerenderDesigner();
      };
    }
    const gridInp = root.querySelector("#md-inp-grid");
    if (gridInp) {
      gridInp.onchange = () => {
        const v = Number(gridInp.value);
        dState.gridMm = isFinite(v) ? round1(clamp(v, 0, 500)) : 25;
        showFsToast(dState.gridMm > 0 ? `Grid increment set to ${dState.gridMm} mm` : "Grid snap OFF (Free precision)");
        callbacks.rerenderDesigner();
      };
    }
    const tanBtn = root.querySelector("#md-btn-tansnap");
    if (tanBtn) {
      tanBtn.onclick = () => {
        dState.tangentSnap = !dState.tangentSnap;
        showFsToast(dState.tangentSnap ? "Tangent Snap ON: Dots ↔ Lines snap tangentially" : "Tangent Snap OFF");
        callbacks.rerenderDesigner();
      };
    }
    const opac3dInp = root.querySelector("#md-3d-opac");
    if (opac3dInp) {
      opac3dInp.oninput = () => {
        const pct = clamp(Number(opac3dInp.value || 0), 0, 90);
        dState.preview3dOpacity = pct / 100;
        const lbl = root.querySelector("#md-3d-opac-val");
        if (lbl) lbl.textContent = `${Math.round(pct)}%`;
        if (callbacks.onSet3DOpacity) callbacks.onSet3DOpacity(dState.preview3dOpacity);
      };
    }
    root.querySelectorAll("[data-md-3dcam]").forEach(b => {
      b.onclick = () => callbacks.onSet3DCam && callbacks.onSet3DCam(b.getAttribute("data-md-3dcam"));
    });
    const zIn = root.querySelector("#md-btn-zin");
    if (zIn) zIn.onclick = () => { dState.zoom = clamp((Number(dState.zoom || 1)) * 1.25, 0.5, 8.0); callbacks.rerenderDesigner(); };
    const zOut = root.querySelector("#md-btn-zout");
    if (zOut) zOut.onclick = () => { dState.zoom = clamp((Number(dState.zoom || 1)) / 1.25, 0.5, 8.0); callbacks.rerenderDesigner(); };
    const zFit = root.querySelector("#md-btn-zfit");
    if (zFit) zFit.onclick = () => { dState.zoom = 1; dState.panU = 0; dState.panV = 0; callbacks.rerenderDesigner(); };

    root.querySelectorAll("[data-md-tool]").forEach(b => {
      b.onclick = () => {
        const nextTool = b.getAttribute("data-md-tool");
        const prevMode = dState.draftMode;
        dState.tool = nextTool;
        dState.hoverSnapMeta = null;
        dState.hoverSnapTag = "";
        dState.marqueeBoxUV = null;
        if (nextTool === "sketch" || nextTool === "point" || nextTool === "stirrup_auto") {
          dState.inspectorTab = "setup";
        }
        if (nextTool === "sketch") {
          if (prevMode === "point") dState.draftPtsUV = [];
          dState.draftMode = "shape";
          dState.selectedTarget = null;
        } else if (nextTool === "point") {
          if (prevMode === "shape") dState.draftPtsUV = [];
          dState.draftMode = "point";
          dState.selectedTarget = null;
          if (!dState.dotMode) dState.dotMode = "click";
          if (["circle", "rect", "arc", "polyline"].includes(dState.dotMode)) {
            initEditablePathInZone(dState.dotMode, dState, cid, visP, curSpec, curEffCov, false);
          }
        } else if (nextTool === "stirrup_auto") {
          dState.selectedTarget = null;
          dState.draftMode = "shape";
          if (dState.plane !== "secA" && dState.plane !== "detailCB") dState.plane = "secA";
        }
        callbacks.rerenderDesigner();
      };
    });

    const acBtn = root.querySelector("#md-btn-autocover");
    if (acBtn) acBtn.onclick = () => { dState.autoCover = !dState.autoCover; callbacks.rerenderDesigner(); };
    const ortBtn = root.querySelector("#md-btn-ortho");
    if (ortBtn) ortBtn.onclick = () => { dState.ortho = !dState.ortho; callbacks.rerenderDesigner(); };
    const plSel = root.querySelector("#md-sel-plane");
    if (plSel) plSel.onchange = () => {
      dState.plane = plSel.value;
      dState.zoom = 1; dState.panU = 0; dState.panV = 0;
      dState.slicePosRatio = 0.5;
      dState.placeDepthMm = null;
      dState.pickingRefPt = false;
      dState.draftPtsUV = []; dState.draftSegArcs = []; dState.customPathUV = []; dState.selectedBarDots = [];
      dState.pathCircleUV = null; dState.pathRectUV = null; dState.pathArcUV = []; dState.pathPolyUV = [];
      callbacks.rerenderDesigner();
    };
    const zSel = root.querySelector("#md-sel-zone");
    if (zSel) zSel.onchange = () => { dState.zoneId = zSel.value; };

    // 3D <-> 2D Sync Controls: Cut Slice Slider + Show All 3D Bars toggle (K-95!)
    const sliceRatioInp = root.querySelector("#md-inp-sliceratio");
    if (sliceRatioInp) {
      sliceRatioInp.oninput = () => {
        dState.slicePosRatio = clamp(Number(sliceRatioInp.value || 50) / 100, 0.05, 0.95);
        curSpec = getPlaneSpecForDesigner(cid, visP, dState.plane, dState.slicePosRatio);
        const nLbl = curSpec.nAxis === 0 ? "X" : (curSpec.nAxis === 1 ? "Y" : "Z");
        const sLbl = root.querySelector("#md-sliceratio-lbl");
        if (sLbl) sLbl.textContent = `${Math.round(dState.slicePosRatio * 100)}% (${nLbl}=${Math.round(curSpec.coordMm)}mm)`;
        refreshBaseInPlace();
      };
      sliceRatioInp.onchange = () => {
        dState.slicePosRatio = clamp(Number(sliceRatioInp.value || 50) / 100, 0.05, 0.95);
        callbacks.rerenderDesigner();
      };
    }
    const showAll3dChk = root.querySelector("#md-chk-showall3d");
    if (showAll3dChk) {
      showAll3dChk.onchange = () => {
        dState.showAll3DBars = showAll3dChk.checked;
        callbacks.rerenderDesigner();
      };
    }

    // AutoCAD Polyline (PLINE: Line / Arc / Circle / Fillet) Command + Segment Len/Angle + Depth + Vertical Z-Axis Rotation + Reference Pivot (K-95 + K-96!)
    const pushPlinePtWithMode = (nextU, nextV, forceArcFlag = false) => {
      if (!Array.isArray(dState.draftSegArcs)) dState.draftSegArcs = [];
      const prevLen = dState.draftPtsUV.length;
      const last = prevLen > 0 ? dState.draftPtsUV[prevLen - 1] : null;
      if (last && Math.hypot(nextU - last[0], nextV - last[1]) <= 4) return false;
      if (prevLen >= 1) {
        while (dState.draftSegArcs.length < prevLen - 1) dState.draftSegArcs.push(null);
        if (dState.draftSegArcs.length > prevLen - 1) dState.draftSegArcs.length = prevLen - 1;
        if (forceArcFlag || dState.plineSegMode === "arc") {
          const rExp = Number(dState.plineArcRadiusMm || 0);
          const flipSgn = dState.plineArcFlip ? 1 : -1;
          const bVal = (rExp > 0)
            ? radiusToBulgeUV(last, [nextU, nextV], rExp, flipSgn)
            : computeTangentBulgeUV(getLastPolylineEndTangentUV(dState.draftPtsUV, dState.draftSegArcs), last, [nextU, nextV], flipSgn);
          dState.draftSegArcs.push({ bulge: bVal });
        } else {
          dState.draftSegArcs.push(null);
        }
      }
      dState.draftPtsUV.push([round1(nextU), round1(nextV)]);
      return true;
    };

    const runPlineCmd = rawText => {
      const parsed = parseAutoCadPlineInput(rawText, dState.draftPtsUV || []);
      if (!parsed) {
        showFsToast("Invalid PLINE syntax! Try @1200<45, A (Arc), L (Line), CIR 250, F 80 (Fillet), C (Close), or U (Undo)");
        return callbacks.rerenderDesigner();
      }
      dState.draftMode = "shape";
      if (dState.tool !== "sketch") dState.tool = "sketch";
      if (parsed.action === "mode_arc") {
        dState.plineSegMode = "arc";
        dState.plineCmdInput = "";
        showFsToast("PLINE Arc mode ON — next clicks or coordinates draw smooth circular curves!");
      } else if (parsed.action === "mode_line") {
        dState.plineSegMode = "line";
        dState.plineCmdInput = "";
        showFsToast("PLINE Line mode ON — next clicks or coordinates draw straight segments");
      } else if (parsed.action === "set_arc_r") {
        dState.plineArcRadiusMm = round1(parsed.radius);
        dState.plineSegMode = "arc";
        dState.plineCmdInput = "";
        showFsToast(parsed.radius > 0 ? `PLINE Arc Radius set to R=${round1(parsed.radius)} mm` : "PLINE Arc Radius set to Auto Tangent");
      } else if (parsed.action === "circle") {
        const ctr = (parsed.cu != null && parsed.cv != null)
          ? [parsed.cu, parsed.cv]
          : (dState.draftPtsUV.length ? dState.draftPtsUV[dState.draftPtsUV.length - 1] : resolveRefPivotUV([], dState, curSpec));
        const cir = buildCirclePolylineUV(ctr[0], ctr[1], parsed.radius);
        dState.draftPtsUV = cir.ptsUV;
        dState.draftSegArcs = cir.segArcs;
        dState.plineCircleRadMm = round1(parsed.radius);
        dState.draftShape = "77 (Circular Hoop)";
        dState.draftRole = "tie";
        dState.plineCmdInput = "";
        showFsToast(`Created Circle rebar R=${round1(parsed.radius)} mm at (${round1(ctr[0])}, ${round1(ctr[1])})`);
      } else if (parsed.action === "fillet") {
        if (dState.draftPtsUV.length < 3) {
          showFsToast("Draw at least 3 polyline points before applying Fillet!");
        } else {
          const fil = applyFilletToPolylineUV(dState.draftPtsUV, dState.draftSegArcs, parsed.radius);
          dState.draftPtsUV = fil.ptsUV;
          dState.draftSegArcs = fil.segArcs;
          dState.plineFilletRadMm = round1(parsed.radius);
          showFsToast(fil.filletedCount > 0 ? `Filleted ${fil.filletedCount} corner(s) with R=${round1(parsed.radius)} mm` : "No sharp straight corners available to fillet");
        }
        dState.plineCmdInput = "";
      } else if (parsed.action === "undo") {
        if (dState.draftPtsUV.length > 0) dState.draftPtsUV.pop();
        if (Array.isArray(dState.draftSegArcs)) dState.draftSegArcs.length = Math.max(0, dState.draftPtsUV.length - 1);
        dState.plineCmdInput = "";
        showFsToast("Undid last polyline vertex");
      } else if (parsed.action === "close") {
        if (dState.draftPtsUV.length >= 3) {
          const first = dState.draftPtsUV[0];
          const last = dState.draftPtsUV[dState.draftPtsUV.length - 1];
          if (Math.hypot(first[0] - last[0], first[1] - last[1]) > 4) {
            pushPlinePtWithMode(first[0], first[1], false);
          }
          showFsToast("Polyline closed back to P1");
        } else {
          showFsToast("Need at least 3 points to close polyline!");
        }
        dState.plineCmdInput = "";
      } else if (parsed.action === "point" && Array.isArray(parsed.pt)) {
        pushPlinePtWithMode(parsed.pt[0], parsed.pt[1], Boolean(parsed.forceArc));
        dState.plineCmdInput = "";
        const segTag = (parsed.forceArc || dState.plineSegMode === "arc") && dState.draftPtsUV.length >= 2 ? " [ARC]" : "";
        showFsToast(`Added P${dState.draftPtsUV.length}${segTag}: (${round1(parsed.pt[0])}, ${round1(parsed.pt[1])}) mm`);
      }
      callbacks.rerenderDesigner();
    };
    const segLineBtn = root.querySelector("#md-btn-seg-line");
    if (segLineBtn) segLineBtn.onclick = () => { dState.plineSegMode = "line"; showFsToast("PLINE Line mode ON"); callbacks.rerenderDesigner(); };
    const segArcBtn = root.querySelector("#md-btn-seg-arc");
    if (segArcBtn) segArcBtn.onclick = () => { dState.plineSegMode = "arc"; if (dState.tool !== "sketch") dState.tool = "sketch"; showFsToast("PLINE Arc mode ON — click canvas or drag violet handles!"); callbacks.rerenderDesigner(); };
    const arcRadInp = root.querySelector("#md-inp-arcrad");
    if (arcRadInp) arcRadInp.onchange = () => { dState.plineArcRadiusMm = Math.max(0, round1(Number(arcRadInp.value || 0))); callbacks.rerenderDesigner(); };
    const arcFlipBtn = root.querySelector("#md-btn-arc-flip");
    if (arcFlipBtn) {
      arcFlipBtn.onclick = () => {
        dState.plineArcFlip = !dState.plineArcFlip;
        // Also flip last curved segment if present so user sees instant visual response!
        if (Array.isArray(dState.draftSegArcs) && dState.draftSegArcs.length) {
          for (let k = dState.draftSegArcs.length - 1; k >= 0; k--) {
            if (dState.draftSegArcs[k] && Math.abs(Number(dState.draftSegArcs[k].bulge || 0)) > 1e-4) {
              dState.draftSegArcs[k].bulge = -Number(dState.draftSegArcs[k].bulge);
              break;
            }
          }
        }
        callbacks.rerenderDesigner();
      };
    }
    const cirFilRInp = root.querySelector("#md-inp-cirfil-r");
    if (cirFilRInp) {
      cirFilRInp.oninput = () => {
        const rv = clamp(Number(cirFilRInp.value || 250), 10, 20000);
        dState.plineCircleRadMm = rv;
        dState.plineFilletRadMm = rv;
      };
    }
    const plineCirBtn = root.querySelector("#md-btn-pline-circle");
    if (plineCirBtn) {
      plineCirBtn.onclick = () => {
        const r = clamp(Number((cirFilRInp && cirFilRInp.value) || dState.plineCircleRadMm || 250), 25, 20000);
        runPlineCmd(`CIR ${r}`);
      };
    }
    const plineFilBtn = root.querySelector("#md-btn-pline-fillet");
    if (plineFilBtn) {
      plineFilBtn.onclick = () => {
        const r = clamp(Number((cirFilRInp && cirFilRInp.value) || dState.plineFilletRadMm || 80), 10, 20000);
        runPlineCmd(`FILLET ${r}`);
      };
    }
    const plineCmdInp = root.querySelector("#md-inp-pline-cmd");
    if (plineCmdInp) {
      plineCmdInp.oninput = () => { dState.plineCmdInput = plineCmdInp.value; };
      plineCmdInp.onkeydown = evt => {
        if (evt.key === "Enter") {
          evt.preventDefault();
          evt.stopPropagation();
          runPlineCmd(plineCmdInp.value);
        }
      };
    }
    const plineRunBtn = root.querySelector("#md-btn-pline-run");
    if (plineRunBtn) plineRunBtn.onclick = () => runPlineCmd((plineCmdInp && plineCmdInp.value) || dState.plineCmdInput || "");
    const segLenInp = root.querySelector("#md-inp-seglen");
    if (segLenInp) segLenInp.oninput = () => { dState.plineSegLenMm = clamp(Number(segLenInp.value || 500), 10, 50000); };
    const segAngInp = root.querySelector("#md-inp-segang");
    if (segAngInp) segAngInp.oninput = () => { dState.plineSegAngDeg = clamp(Number(segAngInp.value || 0), -360, 360); };
    const addSegBtn = root.querySelector("#md-btn-add-seg");
    if (addSegBtn) {
      addSegBtn.onclick = () => {
        const len = clamp(Number((segLenInp && segLenInp.value) || dState.plineSegLenMm || 500), 10, 50000);
        const ang = clamp(Number((segAngInp && segAngInp.value) || dState.plineSegAngDeg || 0), -360, 360);
        dState.plineSegLenMm = len;
        dState.plineSegAngDeg = ang;
        if (!dState.draftPtsUV || dState.draftPtsUV.length === 0) {
          const piv0 = resolveRefPivotUV([], dState, curSpec);
          dState.draftPtsUV = [[round1(piv0[0]), round1(piv0[1])]];
        }
        runPlineCmd(`@${len}<${ang}`);
      };
    }
    const depthInp = root.querySelector("#md-inp-depth");
    if (depthInp) {
      depthInp.onchange = () => {
        const v = Number(depthInp.value);
        dState.placeDepthMm = isFinite(v) ? round1(v) : null;
        callbacks.rerenderDesigner();
      };
    }
    root.querySelectorAll("[data-md-depth-preset]").forEach(btn => {
      btn.onclick = () => {
        const mode = btn.getAttribute("data-md-depth-preset");
        const covEff = Math.max(20, Number(dState.coverOverrideMm || studioState.cover || 50));
        if (mode === "min") dState.placeDepthMm = round1(curSpec.nMin + covEff);
        else if (mode === "max") dState.placeDepthMm = round1(curSpec.nMax - covEff);
        else dState.placeDepthMm = round1(0.5 * (curSpec.nMin + curSpec.nMax));
        callbacks.rerenderDesigner();
      };
    });
    const rotZInp = root.querySelector("#md-inp-rotz");
    if (rotZInp) {
      rotZInp.onchange = () => {
        const v = Number(rotZInp.value);
        dState.rotZDeg = isFinite(v) ? round1(clamp(v, -180, 180)) : 0;
        callbacks.rerenderDesigner();
      };
    }
    root.querySelectorAll("[data-md-rotz-preset]").forEach(btn => {
      btn.onclick = () => {
        dState.rotZDeg = Number(btn.getAttribute("data-md-rotz-preset") || 0);
        callbacks.rerenderDesigner();
      };
    });
    const refPtSel = root.querySelector("#md-sel-refpt");
    if (refPtSel) {
      refPtSel.onchange = () => {
        dState.refPtMode = refPtSel.value;
        dState.pickingRefPt = false;
        if (dState.refPtMode === "custom" && !Array.isArray(dState.customRefUV)) {
          dState.customRefUV = resolveRefPivotUV(dState.draftPtsUV || [], { ...dState, refPtMode: "center" }, curSpec);
        }
        callbacks.rerenderDesigner();
      };
    }
    const pickRefBtn = root.querySelector("#md-btn-pick-refpt");
    if (pickRefBtn) {
      pickRefBtn.onclick = () => {
        dState.pickingRefPt = !dState.pickingRefPt;
        if (dState.pickingRefPt) showFsToast("Click anywhere on canvas to pick Reference Pivot");
        callbacks.rerenderDesigner();
      };
    }
    const refUInp = root.querySelector("#md-inp-refu");
    const refVInp = root.querySelector("#md-inp-refv");
    if (refUInp) {
      refUInp.onchange = () => {
        const curP = resolveRefPivotUV(dState.draftPtsUV || [], dState, curSpec);
        dState.customRefUV = [round1(Number(refUInp.value || 0)), curP[1]];
        dState.refPtMode = "custom";
        callbacks.rerenderDesigner();
      };
    }
    if (refVInp) {
      refVInp.onchange = () => {
        const curP = resolveRefPivotUV(dState.draftPtsUV || [], dState, curSpec);
        dState.customRefUV = [curP[0], round1(Number(refVInp.value || 0))];
        dState.refPtMode = "custom";
        callbacks.rerenderDesigner();
      };
    }

    // Universal Hook-Shape / Automatic Both-Ends Bend Controls (1-Click Quick Buttons + Preset + Independent Start/End)
    root.querySelectorAll("[data-md-quickhook]").forEach(btn => {
      btn.onclick = () => {
        const hp = btn.getAttribute("data-md-quickhook");
        dState.hookPreset = hp;
        const mapped = presetToHookEnds(hp);
        if (mapped) {
          dState.startHook = mapped.startHook;
          dState.endHook = mapped.endHook;
        }
        callbacks.rerenderDesigner();
      };
    });
    const hkPresetSel = root.querySelector("#md-sel-hook-preset");
    if (hkPresetSel) {
      hkPresetSel.onchange = () => {
        dState.hookPreset = hkPresetSel.value;
        const mapped = presetToHookEnds(dState.hookPreset);
        if (mapped) {
          dState.startHook = mapped.startHook;
          dState.endHook = mapped.endHook;
        }
        callbacks.rerenderDesigner();
      };
    }
    const hkStartSel = root.querySelector("#md-sel-hook-start");
    if (hkStartSel) {
      hkStartSel.onchange = () => {
        dState.startHook = hkStartSel.value;
        dState.hookPreset = inferHookPreset(dState.startHook, dState.endHook);
        callbacks.rerenderDesigner();
      };
    }
    const hkEndSel = root.querySelector("#md-sel-hook-end");
    if (hkEndSel) {
      hkEndSel.onchange = () => {
        dState.endHook = hkEndSel.value;
        dState.hookPreset = inferHookPreset(dState.startHook, dState.endHook);
        callbacks.rerenderDesigner();
      };
    }
    const hkLenSel = root.querySelector("#md-sel-hook-lend");
    if (hkLenSel) {
      hkLenSel.onchange = () => {
        dState.hookLenD = clamp(Number(hkLenSel.value || 0), 0, 50);
        callbacks.rerenderDesigner();
      };
    }
    const hkLenInp = root.querySelector("#md-inp-hook-lend");
    if (hkLenInp) {
      hkLenInp.onchange = () => {
        const v = Number(hkLenInp.value);
        dState.hookLenD = isFinite(v) ? clamp(round1(v), 0, 50) : 0;
        callbacks.rerenderDesigner();
      };
    }
    const stHkLenSel = root.querySelector("#md-sel-sthook-lend");
    if (stHkLenSel) {
      stHkLenSel.onchange = () => {
        dState.hookLenD = clamp(Number(stHkLenSel.value || 0), 0, 50);
        callbacks.rerenderDesigner();
      };
    }
    const stHkLenInp = root.querySelector("#md-inp-sthook-lend");
    if (stHkLenInp) {
      stHkLenInp.onchange = () => {
        const v = Number(stHkLenInp.value);
        dState.hookLenD = isFinite(v) ? clamp(round1(v), 0, 50) : 0;
        callbacks.rerenderDesigner();
      };
    }
    const hkFlipBtn = root.querySelector("#md-btn-hook-flip");
    if (hkFlipBtn) {
      hkFlipBtn.onclick = () => {
        dState.hookFlip = !dState.hookFlip;
        callbacks.rerenderDesigner();
      };
    }

    // Select-Bars Auto-Stirrup Controls (All 9 Stirrup Types!)
    const applyStirrupKind = nextKind => {
      dState.autoStirrupKind = nextKind;
      const spec = AUTO_STIRRUP_KINDS.find(k => k.id === nextKind);
      if (spec && spec.defaultHook) {
        dState.autoStirrupHookPreset = spec.defaultHook;
        const mp = presetToHookEnds(spec.defaultHook);
        if (mp) {
          dState.autoStirrupStartHook = mp.startHook;
          dState.autoStirrupEndHook = mp.endHook;
        }
      }
      callbacks.rerenderDesigner();
    };
    const stKindSel = root.querySelector("#md-sel-stkind");
    if (stKindSel) stKindSel.onchange = () => applyStirrupKind(stKindSel.value);
    root.querySelectorAll("[data-md-stkind]").forEach(btn => {
      btn.onclick = () => applyStirrupKind(btn.getAttribute("data-md-stkind"));
    });
    const stDiaSel = root.querySelector("#md-sel-stdia");
    if (stDiaSel) stDiaSel.onchange = () => { dState.autoStirrupDia = Number(stDiaSel.value || 10); callbacks.rerenderDesigner(); };
    const stClrInp = root.querySelector("#md-inp-stclr");
    if (stClrInp) stClrInp.onchange = () => { dState.autoStirrupClrMm = clamp(Number(stClrInp.value || 0), 0, 50); callbacks.rerenderDesigner(); };
    const stHookSel = root.querySelector("#md-sel-sthook");
    if (stHookSel) {
      stHookSel.onchange = () => {
        dState.autoStirrupHookPreset = stHookSel.value;
        const mp = presetToHookEnds(stHookSel.value);
        if (mp) {
          dState.autoStirrupStartHook = mp.startHook;
          dState.autoStirrupEndHook = mp.endHook;
        }
        callbacks.rerenderDesigner();
      };
    }
    const stCornerSel = root.querySelector("#md-sel-stcorner");
    if (stCornerSel) stCornerSel.onchange = () => { dState.autoStirrupCorner = stCornerSel.value; callbacks.rerenderDesigner(); };
    const stOpenSel = root.querySelector("#md-sel-stopen");
    if (stOpenSel) stOpenSel.onchange = () => { dState.autoStirrupOpenSide = stOpenSel.value; callbacks.rerenderDesigner(); };
    const stGoSecA = root.querySelector("#md-btn-st-go-seca");
    if (stGoSecA) stGoSecA.onclick = () => { dState.plane = "secA"; callbacks.rerenderDesigner(); };
    const stSelAll = root.querySelector("#md-btn-st-selall");
    if (stSelAll) stSelAll.onclick = () => { dState.selectedBarDots = (curSnapGeo.dots || []).slice(); callbacks.rerenderDesigner(); };
    const stSelHull = root.querySelector("#md-btn-st-selhull");
    if (stSelHull) stSelHull.onclick = () => { dState.selectedBarDots = computeConvexHull2D(curSnapGeo.dots || []); callbacks.rerenderDesigner(); };
    const stClear = root.querySelector("#md-btn-st-clear");
    if (stClear) stClear.onclick = () => { dState.selectedBarDots = []; callbacks.rerenderDesigner(); };
    // 1-Click Sub-Zone / Girder Selector Chips + Repeat on All Girders toggle (K-95!)
    root.querySelectorAll("[data-md-st-pickzone]").forEach(btn => {
      btn.onclick = () => {
        const zid = btn.getAttribute("data-md-st-pickzone");
        const zonesNow = clusterDotsBySubZone(cid, visP, curSnapGeo.dots || []);
        const found = zonesNow.find(z => z.id === zid);
        if (found) {
          dState.selectedBarDots = found.dots.slice();
          showFsToast(`Selected ${found.dots.length} bars in ${found.label}`);
          callbacks.rerenderDesigner();
        }
      };
    });
    const stAllGirdersChk = root.querySelector("#md-chk-st-allgirders");
    if (stAllGirdersChk) {
      stAllGirdersChk.onchange = () => {
        dState.repeatAllGirders = stAllGirdersChk.checked;
        callbacks.rerenderDesigner();
      };
    }
    root.querySelectorAll("[data-md-st-pickmark]").forEach(btn => {
      btn.onclick = () => {
        const mk = btn.getAttribute("data-md-st-pickmark");
        const mkDots = (curSnapGeo.dots || []).filter(d => d.mark === mk);
        if (!Array.isArray(dState.selectedBarDots)) dState.selectedBarDots = [];
        const allPicked = mkDots.length > 0 && mkDots.every(md => dState.selectedBarDots.some(s => s.id === md.id));
        if (allPicked) {
          dState.selectedBarDots = dState.selectedBarDots.filter(s => !mkDots.some(md => md.id === s.id));
        } else {
          mkDots.forEach(md => { if (!dState.selectedBarDots.some(s => s.id === md.id)) dState.selectedBarDots.push(md); });
        }
        callbacks.rerenderDesigner();
      };
    });
    const stAllPairsBtn = root.querySelector("#md-btn-st-allpairs");
    if (stAllPairsBtn) {
      stAllPairsBtn.onclick = () => {
        const sgs = buildAllCrosstiePairGroups(dState, curSpec, studioState);
        if (!sgs.length) return;
        callbacks.pushHistory();
        sgs.forEach(sg => studioState.customSprayGroups.push(sg));
        dState.selectedBarDots = [];
        dState.draftMark = nextCustomMark(studioState);
        showFsToast(`Auto-placed ${sgs.length} opposite crossties — synced to 3D, 2D & BBS`);
        callbacks.onTemplateChanged(`Auto-placed ${sgs.length} crosstie pairs!`);
      };
    }
    const stToEditBtn = root.querySelector("#md-btn-st-to-edit");
    if (stToEditBtn) {
      stToEditBtn.onclick = () => {
        const built = buildAutoStirrupPtsUV(dState.selectedBarDots, dState.autoStirrupKind || "closed_rect", dState.autoStirrupDia || 10, {
          startHook: dState.autoStirrupStartHook || "135_in",
          endHook: dState.autoStirrupEndHook || "135_in",
          hookLenD: Number(dState.hookLenD || 0),
          hookFlip: Boolean(dState.hookFlip),
          hookCorner: dState.autoStirrupCorner || "tr",
          openSide: dState.autoStirrupOpenSide || "top",
          clearanceMm: Number(dState.autoStirrupClrMm || 0),
          planeSpec: curSpec,
        });
        if (!built) return;
        dState.draftMode = "shape";
        dState.tool = "select";
        dState.draftDia = dState.autoStirrupDia || 10;
        dState.draftPtsUV = (dState.autoStirrupKind === "crosstie" ? built.hookedPtsUV : built.basePtsUV).map(q => [q[0], q[1]]);
        dState.draftRole = built.role;
        dState.draftShape = built.shape;
        dState.draftDesc = built.desc;
        if (dState.autoStirrupKind === "crosstie") {
          dState.hookPreset = "none"; dState.startHook = "none"; dState.endHook = "none";
        } else {
          dState.startHook = dState.autoStirrupStartHook || "135_in";
          dState.endHook = dState.autoStirrupEndHook || "135_in";
          dState.hookPreset = inferHookPreset(dState.startHook, dState.endHook);
        }
        dState.selectedBarDots = [];
        showFsToast("Converted stirrup to editable vertices — drag any orange handle!");
        callbacks.rerenderDesigner();
      };
    }

    // Quick Shape presets
    root.querySelectorAll("[data-md-preset]").forEach(btn => {
      btn.onclick = () => {
        const pid = btn.getAttribute("data-md-preset");
        const res = buildPresetVerticesUV(pid, cid, visP, curSpec, curEffCov, dState.draftDia, dState.zoneId);
        dState.draftMode = "shape";
        dState.draftPtsUV = res.pts;
        dState.draftSegArcs = [];
        dState.draftShape = res.shape;
        dState.draftRole = res.role;
        dState.selectedTarget = null;
        if (pid !== "straight_bot" && pid !== "straight_top") {
          dState.hookPreset = "none";
          dState.startHook = "none";
          dState.endHook = "none";
        }
        if (res.mirrorSuggest) dState.mirrorX = true;
        dState.draftDesc = `${btn.textContent.trim()} (Auto-Cover ${Math.round(dState.coverOverrideMm)}mm)`;
        dState.tool = "select";
        callbacks.rerenderDesigner();
      };
    });

    // Quick Dot presets (Bottom / Top / Face / Circle / Rect / Arc / Barrier!)
    root.querySelectorAll("[data-md-dotpreset]").forEach(btn => {
      btn.onclick = () => {
        const pid = btn.getAttribute("data-md-dotpreset");
        const res = buildDotPreset(pid, cid, visP, curSpec, curEffCov, dState.zoneId);
        dState.draftMode = "point";
        dState.tool = "point";
        dState.dotMode = res.dotMode;
        dState.draftPtsUV = res.pts;
        dState.draftDesc = res.desc;
        dState.draftRole = res.role;
        dState.draftShape = "00 (Straight)";
        dState.selectedTarget = null;
        if (res.mirrorSuggest != null) dState.mirrorX = Boolean(res.mirrorSuggest);
        if (res.initPath) initEditablePathInZone(res.initPath, dState, cid, visP, curSpec, curEffCov, true);
        callbacks.rerenderDesigner();
      };
    });

    // Inline Editable Path Controls (Radius input, Reset, Flip Arc, L/U presets, Closed toggle, Rotate toggle, Add Path Pt)
    const radInp = root.querySelector("#md-inp-prad");
    if (radInp) {
      radInp.onchange = () => {
        if (dState.pathCircleUV) {
          dState.pathCircleUV.r = round1(clamp(Number(radInp.value || 150), 25, 12000));
          if (dState.draftMode === "point") dState.draftPtsUV = [[round1(dState.pathCircleUV.cu + dState.pathCircleUV.r), dState.pathCircleUV.cv]];
          callbacks.rerenderDesigner();
        }
      };
    }
    const resetPathBtn = root.querySelector("#md-btn-reset-path");
    if (resetPathBtn) {
      resetPathBtn.onclick = () => {
        const sh = getActiveEditablePathShape(dState);
        if (["circle", "rect", "arc", "polyline"].includes(sh)) {
          initEditablePathInZone(sh, dState, cid, visP, curSpec, curEffCov, true);
          callbacks.rerenderDesigner();
        }
      };
    }
    const flipArcBtn = root.querySelector("#md-btn-flip-arc");
    if (flipArcBtn) {
      flipArcBtn.onclick = () => {
        if (Array.isArray(dState.pathArcUV) && dState.pathArcUV.length >= 3) {
          const [p0, p1, p2] = dState.pathArcUV;
          const mu = 0.5 * (p0[0] + p2[0]), mv = 0.5 * (p0[1] + p2[1]);
          dState.pathArcUV[1] = [round1(2 * mu - p1[0]), round1(2 * mv - p1[1])];
          callbacks.rerenderDesigner();
        }
      };
    }
    root.querySelectorAll("[data-md-pathpreset]").forEach(btn => {
      btn.onclick = () => {
        initEditablePathInZone(btn.getAttribute("data-md-pathpreset"), dState, cid, visP, curSpec, curEffCov, true);
        callbacks.rerenderDesigner();
      };
    });
    const undoPathPtBtn = root.querySelector("#md-btn-undo-pathpt");
    if (undoPathPtBtn) {
      undoPathPtBtn.onclick = () => {
        if (Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length > 2) {
          dState.pathPolyUV.pop();
          callbacks.rerenderDesigner();
        }
      };
    }
    const pClosedChk = root.querySelector("#md-chk-pclosed");
    if (pClosedChk) pClosedChk.onchange = () => { dState.pathClosed = pClosedChk.checked; callbacks.rerenderDesigner(); };
    const pRotChk = root.querySelector("#md-chk-protate");
    if (pRotChk) pRotChk.onchange = () => { dState.rotateAlongPath = pRotChk.checked; callbacks.rerenderDesigner(); };
    const addPathVtxBtn = root.querySelector("#md-btn-add-pathvtx");
    if (addPathVtxBtn) {
      addPathVtxBtn.onclick = () => {
        dState.tool = dState.tool === "array_path" ? "select" : "array_path";
        callbacks.rerenderDesigner();
      };
    }

    // NON-DESTRUCTIVE Close Loop + 135° Hooks (NEVER bakes hook tails into draftPtsUV — fixes double-hook bug forever!)
    const closeBtn = root.querySelector("#md-btn-close-loop");
    if (closeBtn) closeBtn.onclick = () => {
      if (dState.draftPtsUV.length < 3) { showFsToast("Draw at least 3 points first!"); return callbacks.rerenderDesigner(); }
      const first = dState.draftPtsUV[0];
      const last = dState.draftPtsUV[dState.draftPtsUV.length - 1];
      if (Math.hypot(first[0] - last[0], first[1] - last[1]) > 5) {
        dState.draftPtsUV.push([round1(first[0]), round1(first[1])]);
      }
      dState.hookPreset = "135_both_in";
      dState.startHook = "135_in";
      dState.endHook = "135_in";
      dState.draftShape = "51 (135° Tie)";
      dState.draftRole = "tie";
      showFsToast("Closed loop with editable 135° seismic hooks!");
      callbacks.rerenderDesigner();
    };
    const undoPtBtn = root.querySelector("#md-btn-undo-pt");
    if (undoPtBtn) undoPtBtn.onclick = () => {
      if (dState.draftMode === "point" && dState.dotMode === "polyline" && Array.isArray(dState.pathPolyUV) && dState.pathPolyUV.length > 2) {
        dState.pathPolyUV.pop();
      } else {
        dState.draftPtsUV.pop();
        if (Array.isArray(dState.draftSegArcs)) dState.draftSegArcs.length = Math.max(0, dState.draftPtsUV.length - 1);
      }
      callbacks.rerenderDesigner();
    };
    const clrPtBtn = root.querySelector("#md-btn-clear-pts");
    if (clrPtBtn) clrPtBtn.onclick = () => {
      dState.draftPtsUV = [];
      dState.draftSegArcs = [];
      dState.customPathUV = [];
      dState.pathCircleUV = null;
      dState.pathRectUV = null;
      dState.pathArcUV = [];
      dState.pathPolyUV = [];
      dState.selectedTarget = null;
      callbacks.rerenderDesigner();
    };

    // Built-In Layer Quick-Editor handlers
    const backAddBtn = root.querySelector("#md-btn-back-add");
    if (backAddBtn) backAddBtn.onclick = () => {
      dState.selectedTarget = null;
      dState.draftPtsUV = [];
      dState.draftSegArcs = [];
      dState.draftMark = nextCustomMark(studioState);
      if (dState.tool === "select") dState.tool = dState.draftMode === "point" ? "point" : "sketch";
      callbacks.rerenderDesigner();
    };
    if (dState.selectedTarget && dState.selectedTarget.source === "layer" && studioState.layers[dState.selectedTarget.idx]) {
      const lyIdx = dState.selectedTarget.idx;
      const ly = studioState.layers[lyIdx];
      const edDia = root.querySelector("#md-edit-ly-dia");
      if (edDia) edDia.onchange = () => { callbacks.pushHistory(); ly.dia = Number(edDia.value); showFsToast(`Updated ${ly.mark} to T${ly.dia}`); callbacks.onTemplateChanged(); };
      const edQty = root.querySelector("#md-edit-ly-qty");
      if (edQty) edQty.onchange = () => { callbacks.pushHistory(); ly.qty = Math.max(2, Number(edQty.value || ly.qty)); showFsToast(`Updated ${ly.mark} to ${ly.qty}`); callbacks.onTemplateChanged(); };
      const edEp = root.querySelector("#md-edit-ly-ep");
      if (edEp) edEp.onchange = () => { callbacks.pushHistory(); ly.endPitchMm = Math.max(60, Number(edEp.value || ly.endPitchMm)); ly.qty = ly.endPitchMm; showFsToast(`Updated ${ly.mark} end spacing`); callbacks.onTemplateChanged(); };
      const edMp = root.querySelector("#md-edit-ly-mp");
      if (edMp) edMp.onchange = () => { callbacks.pushHistory(); ly.midPitchMm = Math.max(75, Number(edMp.value || ly.midPitchMm)); showFsToast(`Updated ${ly.mark} mid spacing`); callbacks.onTemplateChanged(); };
      const edVis = root.querySelector("#md-edit-ly-vis");
      if (edVis) edVis.onclick = () => { ly.visible = ly.visible === false; showFsToast(`${ly.mark} ${ly.visible ? "shown" : "hidden"}`); callbacks.onTemplateChanged(); };
      const edDel = root.querySelector("#md-edit-ly-del");
      if (edDel) edDel.onclick = () => removeBarBySource("layer", lyIdx, ly.mark);
      const edPromote = root.querySelector("#md-edit-ly-promote");
      if (edPromote) {
        edPromote.onclick = () => {
          // Promote built-in layer's current 2D geometry into an editable custom shape (hiding original layer cleanly!)
          const S = window.DL_REBAR_SPRAY;
          const G = window.DL_REBAR_2D_GFC;
          let seedPts = [];
          let seedIsDot = false;
          if (S && G) {
            const ev = S.evaluateSprayGroups3D(cid, visP, Number(studioState.cover || 50), compiled || [], 260);
            const ge = (ev.groups_eval || []).find(g => g.mark === ly.mark);
            if (ge && Array.isArray(ge.polylines_3d_mm) && ge.polylines_3d_mm.length) {
              const proj = G.projectAllGroupsFor2DCanvas([ge], curSpec, { isSectionLike: dState.plane === "secA" || dState.plane === "detailCB", showAll3DBars: true });
              if (proj.lines && proj.lines.length) {
                seedPts = proj.lines[0].pts.map(q => [round1(q[0]), round1(q[1])]);
              } else if (proj.offPlaneLines && proj.offPlaneLines.length) {
                seedPts = proj.offPlaneLines[0].pts.map(q => [round1(q[0]), round1(q[1])]);
              } else if ((proj.dots && proj.dots.length) || (proj.offPlaneDots && proj.offPlaneDots.length)) {
                seedIsDot = true;
                const dts = (proj.dots && proj.dots.length) ? proj.dots : proj.offPlaneDots;
                seedPts = dts.slice(0, 24).map(d => [round1(d.u), round1(d.v)]);
              }
            }
          }
          if (!seedPts.length) {
            showFsToast(`Switch view or draw custom shape for "${ly.mark}"`);
            return callbacks.rerenderDesigner();
          }
          callbacks.pushHistory();
          ly.visible = false;
          dState.selectedTarget = null;
          dState.draftMark = `${ly.mark}C`;
          dState.draftDia = Number(ly.dia || 16);
          dState.draftColor = ly.color || "#ec4899";
          dState.draftDesc = `${ly.desc || ly.mark} (Custom Edited)`;
          dState.draftRole = ly.role || "main";
          dState.draftMode = seedIsDot ? "point" : "shape";
          dState.dotMode = "click";
          dState.tool = seedIsDot ? "point" : "select";
          dState.draftPtsUV = seedPts;
          dState.gapMode = ly.mode === "spacing" ? "gap" : "count";
          if (ly.mode === "spacing") dState.gapMm = Number(ly.qty || 150);
          else dState.count = Number(ly.qty || 6);
          showFsToast(`Promoted "${ly.mark}" to editable custom bar — adjust hooks, depth or vertices & click Add!`);
          callbacks.onTemplateChanged(`Editing custom copy of "${ly.mark}"`);
        };
      }
    }

    // Right-panel property & array setup controls
    const bindVal = (sel, prop, isNum = false, rerend = false) => {
      const el = root.querySelector(sel);
      if (!el) return;
      const fn = () => {
        dState[prop] = isNum ? Number(el.value || 0) : el.value;
        if (rerend) callbacks.rerenderDesigner();
      };
      el.onchange = fn;
      if (!rerend) el.oninput = fn;
    };
    bindVal("#md-inp-mark", "draftMark", false, false);
    bindVal("#md-sel-dia", "draftDia", true, true);
    const covEl = root.querySelector("#md-inp-cov");
    if (covEl) {
      covEl.onchange = () => {
        const oldCov = dState.coverOverrideMm;
        dState.coverOverrideMm = clamp(Number(covEl.value || 45), 20, 120);
        if (dState.startOffsetMm === oldCov) dState.startOffsetMm = dState.coverOverrideMm;
        if (dState.endOffsetMm === oldCov) dState.endOffsetMm = dState.coverOverrideMm;
        callbacks.rerenderDesigner();
      };
    }
    const dotModeSel = root.querySelector("#md-sel-dotmode");
    if (dotModeSel) {
      dotModeSel.onchange = () => {
        dState.dotMode = dotModeSel.value;
        dState.tool = "point";
        dState.draftMode = "point";
        if (["circle", "rect", "arc", "polyline"].includes(dState.dotMode)) {
          initEditablePathInZone(dState.dotMode, dState, cid, visP, curSpec, curEffCov, false);
        } else {
          if (dState.dotMode === "row_2click" && dState.draftPtsUV.length > 2) dState.draftPtsUV = dState.draftPtsUV.slice(0, 2);
          if ((dState.dotMode === "horiz_row" || dState.dotMode === "vert_col" || dState.dotMode === "ring") && dState.draftPtsUV.length > 1) {
            dState.draftPtsUV = [dState.draftPtsUV[0]];
          }
        }
        callbacks.rerenderDesigner();
      };
    }
    const pathSel = root.querySelector("#md-sel-path");
    if (pathSel) {
      pathSel.onchange = () => {
        const v = pathSel.value;
        if (v === "single") {
          dState.shapePathMode = "auto";
          dState.arrayKind = "single"; dState.gapMode = "single";
        } else if (["circle", "rect", "arc", "polyline"].includes(v)) {
          dState.shapePathMode = v;
          dState.arrayKind = (v === "circle" || v === "arc") ? "circle_abs" : "polyline_path";
          if (dState.gapMode === "single") dState.gapMode = "gap";
          initEditablePathInZone(v, dState, cid, visP, curSpec, curEffCov, false);
        } else if (v === "ring" || v === "helix") {
          dState.shapePathMode = "auto";
          dState.arrayKind = v; dState.arrayAxis = v === "helix" ? "z" : "perp";
          if (dState.gapMode === "single") dState.gapMode = "gap";
        } else {
          dState.shapePathMode = "auto";
          dState.arrayKind = "linear"; dState.arrayAxis = v;
          if (dState.gapMode === "single") dState.gapMode = "gap";
          if (v === "custom") { dState.tool = "array_path"; dState.customPathUV = []; }
        }
        callbacks.rerenderDesigner();
      };
    }
    bindVal("#md-inp-soff", "startOffsetMm", true, true);
    bindVal("#md-inp-eoff", "endOffsetMm", true, true);
    bindVal("#md-sel-gmode", "gapMode", false, true);
    bindVal("#md-inp-gap", "gapMm", true, true);
    bindVal("#md-inp-cnt", "count", true, true);
    bindVal("#md-inp-egap", "endGapMm", true, true);
    bindVal("#md-inp-mgap", "midGapMm", true, true);
    const ezrEl = root.querySelector("#md-inp-ezr");
    if (ezrEl) ezrEl.onchange = () => { dState.endZoneRatio = clamp(Number(ezrEl.value || 25) / 100, 0.10, 0.42); callbacks.rerenderDesigner(); };
    const mirChk = root.querySelector("#md-chk-mirror");
    if (mirChk) mirChk.onchange = () => { dState.mirrorX = mirChk.checked; callbacks.rerenderDesigner(); };

    const commitBtn = root.querySelector("#md-btn-commit");
    if (commitBtn) commitBtn.onclick = commitDraftToTemplate;

    // Active bar list actions (Show/Hide, Edit BOTH built-in & custom, Remove)
    root.querySelectorAll("[data-md-list-vis]").forEach(btn => {
      btn.onclick = () => {
        const [src, idxStr] = btn.getAttribute("data-md-list-vis").split(":");
        const idx = Number(idxStr);
        if (src === "layer" && studioState.layers[idx]) studioState.layers[idx].visible = !studioState.layers[idx].visible;
        if (src === "custom" && studioState.customSprayGroups[idx]) studioState.customSprayGroups[idx].visible = studioState.customSprayGroups[idx].visible === false;
        callbacks.onTemplateChanged();
      };
    });
    root.querySelectorAll("[data-md-list-edit]").forEach(btn => {
      btn.onclick = () => {
        const [src, idxStr] = btn.getAttribute("data-md-list-edit").split(":");
        const idx = Number(idxStr);
        dState.inspectorTab = "setup";
        if (src === "custom") loadCustomIntoEditor(idx);
        else if (src === "layer" && studioState.layers[idx]) {
          dState.selectedTarget = { source: "layer", idx, mark: studioState.layers[idx].mark };
          dState.tool = "select";
          callbacks.rerenderDesigner();
        }
      };
    });
    root.querySelectorAll("[data-md-list-del]").forEach(btn => {
      btn.onclick = () => {
        const [src, idxStr] = btn.getAttribute("data-md-list-del").split(":");
        const idx = Number(idxStr);
        const mk = src === "layer" ? (studioState.layers[idx] && studioState.layers[idx].mark) : (studioState.customSprayGroups[idx] && studioState.customSprayGroups[idx].mark);
        removeBarBySource(src, idx, mk || "Bar");
      };
    });
  }

  const api = {
    GRID_PRESETS,
    HOOK_PRESETS,
    HOOK_LEN_PRESETS,
    SINGLE_HOOK_TYPES,
    AUTO_STIRRUP_KINDS,
    createInitialState,
    getEffectiveViewLayout,
    getCanvasDimensions,
    offsetPolygon,
    getConcreteCoverInterval,
    snapToGridValue,
    computeVisualGridSteps,
    extractCanvasSnapGeometry,
    computeTangentSnap,
    snapAndClampPointToCover,
    solveCircumcircleArc,
    initEditablePathInZone,
    buildPresetVerticesUV,
    buildDotPreset,
    closeLoopWith135Hooks,
    resolveLocalInwardNormal,
    resolveHookLegMm,
    presetToHookEnds,
    inferHookPreset,
    applyEndHooksToPolylineUV,
    applyEndHooksToLongitudinalBar3D,
    tessellateBulgeArcUV,
    computeArcMidpointUV,
    computeBulgeFromMidUV,
    computeTangentBulgeUV,
    radiusToBulgeUV,
    expandPolylineWithArcsUV,
    buildCirclePolylineUV,
    applyFilletToPolylineUV,
    parseAutoCadPlineInput,
    getEffectivePlaceDepthMm,
    resolveRefPivotUV,
    transformBarPts3DWithDepthAndRotZ,
    clusterDotsBySubZone,
    computeConvexHull2D,
    pairOppositeDots,
    buildAutoStirrupPtsUV,
    buildSprayGroupFromAutoStirrup,
    buildAllCrosstiePairGroups,
    buildSprayGroupFromDraft,
    estimateDraftStats,
    renderInteractiveCanvasSvg,
    renderDesignerPanelHTML,
    bindDesignerEvents,
  };
  if (typeof window !== "undefined") window.DL_REBAR_MOUSE_DESIGNER = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
