/* Consulting-Grade 1:1 Parametric Three.js 3D WebGL Viewer for Foot Over Bridges (FOB) & Skywalks (v6.86.0 — K-239).
 *
 * Engineered to eliminate every visual & geometric defect (FM-14 .. FM-22):
 *   - All 9 structural systems with true cross-section profiles (CHS round pipes, I-beam flanges/webs/stiffeners,
 *     trapezoidal closed steel box, precast U/I concrete girders, curved parabolic bowstring arch ribs + K-bracing,
 *     fan cable-stayed H-frame pylons, Warren/Pratt/Howe tubular trusses with unobstructed landing openings).
 *   - All 6 plan layouts (H, I, Inline-Split, U-Plan 180-deg folded stairs, Z-Plan, full-framed L-Skywalk) + exact Skew!
 *   - All 3 support types (Twin X-Braced Steel Portal, Single Median Hammerhead T-Pier, RCC Pier + Cap)
 *     + IRC:6 Cl. 222 1.8m Median RCC Crash Barrier Jacket + Base Plates (BP1/BP2), Stiffeners & Anchor Bolts.
 *   - True multi-flight staircases (300x150 steps, mid-landing, 4-col braced tower, dual handrails, sloped canopy),
 *     full-chassis 30-deg outdoor escalators (steps, glass balustrades, black handrails, 1100mm RCC pit),
 *     flush-connected folded 1:12-1:20 accessible ramps (full 1.8m width, turn landings, columns, footings, handrails),
 *     and clash-free panoramic glass lifts (mullions, lift car, doors, lobby bridge, overhead cap, 1500mm pit).
 *   - True curved arch / pitched canopy with curved arch rafters, 5 purlins & supporting stanchions (ZERO floating roofs!).
 *   - Interactive X-Ray Subsurface mode revealing footings, pedestals, plinth beams, bored piles, pile caps & pits,
 *     plus highway dual carriageway / kerbs / footpaths / median island OR 25kV electrified BG railway tracks & OHE screen!
 */
(function () {
  "use strict";

  const V = {
    renderer: null,
    scene: null,
    camera: null,
    rootGroup: null,
    layers: {},
    mats: {},
    animId: null,
    host: null,
    analysis: null,
    bounds: { L_main: 30, B: 3.0, H_clr: 6.6, H_tr: 3.0, xOff: -15, L_land: 4.0 },
    yaw: 0.62,
    pitch: 0.30,
    dist: 42,
    target: { x: 0, y: 4.5, z: 0 },
    xray: false,
    vis: { canopy: true, access: true, railings: true, foundations: true, hoarding: true, env: true },
    dragging: false,
    panning: false,
    lastX: 0,
    lastY: 0,
    onMouseUp: null,
    onResize: null,
  };

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function addBox(group, cx, cy, cz, sx, sy, sz, mat, cast = true, recv = true) {
    const THREE = window.THREE;
    if (sx <= 0.004 || sy <= 0.004 || sz <= 0.004) return null;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), mat);
    mesh.position.set(cx, cy, cz);
    mesh.castShadow = cast;
    mesh.receiveShadow = recv;
    group.add(mesh);
    return mesh;
  }

  function addCyl(group, p1, p2, radius, mat, segs = 12, cast = true) {
    const THREE = window.THREE;
    const v1 = new THREE.Vector3(p1[0], p1[1], p1[2]);
    const v2 = new THREE.Vector3(p2[0], p2[1], p2[2]);
    const dir = new THREE.Vector3().subVectors(v2, v1);
    const len = dir.length();
    if (len < 0.02) return null;
    const geom = new THREE.CylinderGeometry(radius, radius, len, segs);
    const mesh = new THREE.Mesh(geom, mat);
    mesh.position.copy(v1).add(v2).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    mesh.castShadow = cast;
    mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  }

  function addRectMember(group, p1, p2, w, h, mat, cast = true) {
    const THREE = window.THREE;
    const v1 = new THREE.Vector3(p1[0], p1[1], p1[2]);
    const v2 = new THREE.Vector3(p2[0], p2[1], p2[2]);
    const dir = new THREE.Vector3().subVectors(v2, v1);
    const len = dir.length();
    if (len < 0.02) return null;
    const geom = new THREE.BoxGeometry(w, len, h);
    const mesh = new THREE.Mesh(geom, mat);
    mesh.position.copy(v1).add(v2).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    mesh.castShadow = cast;
    mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  }

  function addMember(group, p1, p2, secSpec, mat, minSize = 0.08) {
    const kind = (secSpec && secSpec.kind) || "SHS";
    const bM = Math.max(minSize, ((secSpec && secSpec.b_mm) || 180) / 1000.0);
    const hM = Math.max(minSize, ((secSpec && secSpec.h_mm) || (secSpec && secSpec.b_mm) || 180) / 1000.0);
    if (kind === "CHS") {
      return addCyl(group, p1, p2, bM * 0.5, mat, 12, true);
    }
    return addRectMember(group, p1, p2, bM, hM, mat, true);
  }

  /* Skewed parallelogram horizontal slab from [x0..x1] across [z0..z1] with X shift = z * tanSk */
  function addSkewSlab(group, x0, x1, yTop, thk, z0, z1, tanSk, mat, cast = true, recv = true) {
    const THREE = window.THREE;
    const shape = new THREE.Shape();
    shape.moveTo(x0 + z0 * tanSk, z0);
    shape.lineTo(x1 + z0 * tanSk, z0);
    shape.lineTo(x1 + z1 * tanSk, z1);
    shape.lineTo(x0 + z1 * tanSk, z1);
    shape.closePath();
    const geom = new THREE.ExtrudeGeometry(shape, { depth: thk, bevelEnabled: false });
    // ExtrudeGeometry extrudes in +Z of shape space; rotateX(+PI/2) maps (sx, sy, sz) -> (sx, -sz, sy)
    geom.rotateX(Math.PI / 2);
    const mesh = new THREE.Mesh(geom, mat);
    mesh.position.y = yTop;
    mesh.castShadow = cast;
    mesh.receiveShadow = recv;
    group.add(mesh);
    return mesh;
  }

  /* Continuous tubular IRC:103 pedestrian handrail (+100mm toe-guard, +760mm & +900mm dual rails, +1200mm top rail, posts & balusters) */
  function addRailingRun(group, pStart, pEnd, matPost, matRail, opts) {
    const o = opts || {};
    const H = o.height || 1.20;
    const toeH = o.toeH || 0.11;
    const postSpc = o.postSpc || 1.8;
    const balSpc = o.balSpc || 0.42;
    const oheScreen = !!o.oheScreen;
    const matScreen = o.matScreen;
    const dx = pEnd[0] - pStart[0];
    const dy = pEnd[1] - pStart[1];
    const dz = pEnd[2] - pStart[2];
    const len = Math.hypot(dx, dy, dz);
    if (len < 0.25) return;

    // Top rail (+1.2m), Dual IRC:103 handrails (+0.90m & +0.76m), lower rail (+0.15m)
    const railHeights = oheScreen ? [0.15, 0.76, 0.90, 1.20, 1.65, 2.10] : [0.15, 0.76, 0.90, H];
    railHeights.forEach((rh, idx) => {
      const r = idx === railHeights.length - 1 ? 0.026 : 0.020;
      addCyl(group, [pStart[0], pStart[1] + rh, pStart[2]], [pEnd[0], pEnd[1] + rh, pEnd[2]], r, matRail, 8, false);
    });
    // 100mm Toe-guard kickplate along bottom
    addRectMember(group, [pStart[0], pStart[1] + toeH * 0.5, pStart[2]], [pEnd[0], pEnd[1] + toeH * 0.5, pEnd[2]], 0.025, toeH, matPost, false);

    // Main posts
    const nPosts = Math.max(2, Math.round(len / postSpc));
    const topH = oheScreen ? 2.10 : H;
    for (let i = 0; i <= nPosts; i++) {
      const t = i / nPosts;
      const px = pStart[0] + dx * t;
      const py = pStart[1] + dy * t;
      const pz = pStart[2] + dz * t;
      addCyl(group, [px, py, pz], [px, py + topH, pz], 0.024, matPost, 8, false);
    }
    // Intermediate balusters
    const nBal = Math.min(48, Math.max(2, Math.floor(len / balSpc)));
    for (let i = 1; i < nBal; i++) {
      const t = i / nBal;
      const px = pStart[0] + dx * t;
      const py = pStart[1] + dy * t;
      const pz = pStart[2] + dz * t;
      addCyl(group, [px, py + 0.14, pz], [px, py + H, pz], 0.011, matRail, 6, false);
    }
    // RDSO 25kV OHE anti-throw protective translucent mesh panel (+1.20m .. +2.10m)
    if (oheScreen && matScreen) {
      const THREE = window.THREE;
      const horizL = Math.hypot(dx, dz);
      const ang = Math.atan2(-dz, dx);
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(horizL, 0.90, 0.025), matScreen);
      mesh.position.set(pStart[0] + dx * 0.5, pStart[1] + dy * 0.5 + 1.65, pStart[2] + dz * 0.5);
      mesh.rotation.y = ang;
      group.add(mesh);
    }
  }

  /* Base Plate (BP1 / BP2) + 50mm Non-Shrink Grout + 4 Triangular Stiffeners + Anchor Bolts */
  function addBasePlateDetail(group, x, yTopPed, z, bpSizeM, bpThkM, colWM, matSteel, matPlate, matGrout, matBolt) {
    // 50mm Non-shrink grout pad
    addBox(group, x, yTopPed + 0.025, z, bpSizeM + 0.04, 0.05, bpSizeM + 0.04, matGrout, false, true);
    // Steel Base Plate
    addBox(group, x, yTopPed + 0.05 + bpThkM * 0.5, z, bpSizeM, bpThkM, bpSizeM, matPlate, true, true);
    const yBP = yTopPed + 0.05 + bpThkM;
    // 4 Anchor Bolts (corners)
    const bo = bpSizeM * 0.38;
    [[-bo, -bo], [bo, -bo], [-bo, bo], [bo, bo]].forEach(([ox, oz]) => {
      addCyl(group, [x + ox, yTopPed, z + oz], [x + ox, yBP + 0.06, z + oz], 0.022, matBolt, 8, false);
    });
    // 4 Gusset Stiffeners welded between column face and base plate edge
    const stH = 0.18;
    const stW = Math.max(0.06, (bpSizeM - colWM) * 0.45);
    addBox(group, x - colWM * 0.5 - stW * 0.5, yBP + stH * 0.5, z, stW, stH, 0.02, matSteel, false, true);
    addBox(group, x + colWM * 0.5 + stW * 0.5, yBP + stH * 0.5, z, stW, stH, 0.02, matSteel, false, true);
    addBox(group, x, yBP + stH * 0.5, z - colWM * 0.5 - stW * 0.5, 0.02, stH, stW, matSteel, false, true);
    addBox(group, x, yBP + stH * 0.5, z + colWM * 0.5 + stW * 0.5, 0.02, stH, stW, matSteel, false, true);
  }

  /* Individual Foundation (Isolated Footing OR Pile Cap + 2/4 Bored Piles + 100mm PCC) */
  function addSingleFoundation(group, x, z, df, fL, fB, fD, pedSz, isPile, nPiles, pileDiaM, pileLenVis, mats) {
    // Concrete Pedestal from footing/cap top up to +0.30m above NGL
    const capTopY = -df;
    const pedH = df + 0.30;
    addBox(group, x, capTopY + pedH * 0.5, z, pedSz, pedH, pedSz, mats.pedestal, true, true);
    // Footing / Pile Cap
    addBox(group, x, capTopY - fD * 0.5, z, fL, fD, fB, mats.footing, true, true);
    // 100mm M15 PCC Bed
    addBox(group, x, capTopY - fD - 0.05, z, fL + 0.20, 0.10, fB + 0.20, mats.pcc, false, true);
    if (isPile) {
      const pR = pileDiaM * 0.5;
      const pitchX = Math.max(pileDiaM * 1.4, fL * 0.56);
      const pitchZ = Math.max(pileDiaM * 1.4, fB * 0.56);
      const pOffsets = nPiles <= 2
        ? [[-pitchX * 0.5, 0], [pitchX * 0.5, 0]]
        : [
            [-pitchX * 0.5, -pitchZ * 0.5],
            [pitchX * 0.5, -pitchZ * 0.5],
            [-pitchX * 0.5, pitchZ * 0.5],
            [pitchX * 0.5, pitchZ * 0.5],
          ];
      pOffsets.forEach(([ox, oz]) => {
        const pTop = capTopY - fD + 0.05;
        addCyl(group, [x + ox, pTop, z + oz], [x + ox, pTop - pileLenVis, z + oz], pR, mats.pile, 14, true);
      });
    }
  }

  /* Curved Arch OR Pitched Canopy Roof along X-axis (for main span) with Arch Rafters, 5 Purlins & Supporting Stanchions */
  function addMainCanopy(group, x0, x1, ySpring, spanW, rise, tanSk, roofType, nBays, ySupportBase, mats) {
    if (roofType === "open") return;
    const THREE = window.THREE;
    const ovh = 0.38;
    const halfW = spanW * 0.5 + ovh;
    const segs = roofType === "pitched_sheet" ? 2 : 12;
    const roofMat = roofType === "polycarbonate_skylight" ? mats.roofPoly : mats.roofMetal;

    // 1. Curved / Pitched Canopy Shell built as smooth strip quads respecting skew!
    const lenX = x1 - x0;
    const nX = Math.max(8, Math.min(28, nBays));
    const positions = [];
    const indices = [];
    function yCurve(u) {
      // u in [-1..+1]
      if (roofType === "pitched_sheet") {
        return ySpring + rise * (1.0 - Math.abs(u));
      }
      return ySpring + rise * (1.0 - u * u);
    }
    for (let ix = 0; ix <= nX; ix++) {
      const fx = x0 + (lenX * ix) / nX;
      for (let iz = 0; iz <= segs; iz++) {
        const u = -1.0 + (2.0 * iz) / segs;
        const z = u * halfW;
        const x = fx + z * tanSk;
        const y = yCurve(u) + 0.04;
        positions.push(x, y, z);
      }
    }
    const stride = segs + 1;
    for (let ix = 0; ix < nX; ix++) {
      for (let iz = 0; iz < segs; iz++) {
        const a = ix * stride + iz;
        const b = a + 1;
        const c = (ix + 1) * stride + iz;
        const d = c + 1;
        indices.push(a, c, b, b, c, d);
      }
    }
    const geom = new THREE.BufferGeometry();
    geom.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geom.setIndex(indices);
    geom.computeVertexNormals();
    const shell = new THREE.Mesh(geom, roofMat);
    shell.castShadow = true;
    shell.receiveShadow = true;
    group.add(shell);

    // 2. Curved / Pitched Arch Rafters (SHS 100x100x6) & Canopy Stanchions at every panel!
    const dx = lenX / nBays;
    for (let k = 0; k <= nBays; k++) {
      const fx = x0 + k * dx;
      for (let iz = 0; iz < segs; iz++) {
        const u0 = -1.0 + (2.0 * iz) / segs;
        const u1 = -1.0 + (2.0 * (iz + 1)) / segs;
        const z0 = u0 * halfW;
        const z1 = u1 * halfW;
        addRectMember(
          group,
          [fx + z0 * tanSk, yCurve(u0), z0],
          [fx + z1 * tanSk, yCurve(u1), z1],
          0.075,
          0.075,
          mats.rafter,
          false
        );
      }
      // Vertical Canopy Stanchions whenever ySupportBase < ySpring - 0.08 (e.g., Plate Girder / Steel Box / Composite!)
      if (ySupportBase < ySpring - 0.08 && (k % 2 === 0 || k === nBays)) {
        const zEdge = spanW * 0.5;
        [-zEdge, zEdge].forEach((ze) => {
          const xe = fx + ze * tanSk;
          addRectMember(group, [xe, ySupportBase, ze], [xe, ySpring + 0.02, ze], 0.09, 0.09, mats.steelWeb, true);
        });
      }
    }

    // 3. 5 Continuous Longitudinal Roof Purlins (SHS 80x80x5)
    [-0.92, -0.46, 0.0, 0.46, 0.92].forEach((u) => {
      const z = u * halfW;
      const y = yCurve(u);
      addRectMember(group, [x0 + z * tanSk, y, z], [x1 + z * tanSk, y, z], 0.06, 0.06, mats.purlin, false);
    });
  }

  /* Sloped or Level Roof Canopy along Z-axis (for Staircases, Escalators & L-Skywalk Arm) */
  function addAxisZCanopy(group, cx, widthX, z0, y0, z1, y1, rise, roofType, mats, nBays = 4) {
    if (roofType === "open") return;
    const THREE = window.THREE;
    const halfX = widthX * 0.5 + 0.28;
    const segs = roofType === "pitched_sheet" ? 2 : 8;
    const roofMat = roofType === "polycarbonate_skylight" ? mats.roofPoly : mats.roofMetal;
    const yC = (u) => (roofType === "pitched_sheet" ? rise * (1 - Math.abs(u)) : rise * (1 - u * u));

    const pos = [];
    const idx = [];
    const nZ = Math.max(2, nBays);
    for (let iz = 0; iz <= nZ; iz++) {
      const t = iz / nZ;
      const z = z0 + (z1 - z0) * t;
      const yb = y0 + (y1 - y0) * t;
      for (let ix = 0; ix <= segs; ix++) {
        const u = -1 + (2 * ix) / segs;
        pos.push(cx + u * halfX, yb + yC(u) + 0.04, z);
      }
    }
    const stride = segs + 1;
    for (let iz = 0; iz < nZ; iz++) {
      for (let ix = 0; ix < segs; ix++) {
        const a = iz * stride + ix;
        const b = a + 1;
        const c = (iz + 1) * stride + ix;
        const d = c + 1;
        idx.push(a, b, c, b, d, c);
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setIndex(idx);
    g.computeVertexNormals();
    const m = new THREE.Mesh(g, roofMat);
    m.castShadow = true;
    group.add(m);

    // Rafters & Purlins
    for (let iz = 0; iz <= nZ; iz++) {
      const t = iz / nZ;
      const z = z0 + (z1 - z0) * t;
      const yb = y0 + (y1 - y0) * t;
      for (let ix = 0; ix < segs; ix++) {
        const u0 = -1 + (2 * ix) / segs;
        const u1 = -1 + (2 * (ix + 1)) / segs;
        addRectMember(group, [cx + u0 * halfX, yb + yC(u0), z], [cx + u1 * halfX, yb + yC(u1), z], 0.055, 0.055, mats.rafter, false);
      }
    }
    [-0.85, 0.0, 0.85].forEach((u) => {
      addRectMember(group, [cx + u * halfX, y0 + yC(u), z0], [cx + u * halfX, y1 + yC(u), z1], 0.05, 0.05, mats.purlin, false);
    });
  }

  /* =========================================================================
   * TRUE MULTI-FLIGHT STAIRCASE BUILDER (Straight 2-Flight OR 180-deg Folded U-Plan!)
   * Features: 300x150 steps, twin SHS stringers, solid mid-landing on 4 braced columns,
   * pedestals + BP2 + footings, dual pipe handrails, and sloped canopy roof!
   * ========================================================================= */
  function buildStaircase(gAccess, gRail, gCanopy, gFound, params, mats) {
    const {
      cx, zStart, wd, H_clr, stW, riserM, treadM,
      foldedU, foldDirX, roofType, dfStair, pedStair, ftgStair,
    } = params;
    const totR = Math.max(20, Math.round(H_clr / riserM));
    const nR1 = Math.ceil(totR / 2);
    const nR2 = totR - nR1;
    const run1 = nR1 * treadM;
    const run2 = nR2 * treadM;
    const yMid = H_clr * (nR2 / totR);
    const landLen = 1.65;
    const hW = stW * 0.5;
    const canopyH = 2.65;

    // Helper: draw one stepped flight from (fx, zA, yA) -> (fx, zB, yB)
    function drawFlight(fx, zA, yA, zB, yB, nSteps, addRoofPosts) {
      const fDir = Math.sign(zB - zA) || wd;
      const stepRun = Math.abs(zB - zA) / nSteps;
      const stepRise = (yA - yB) / nSteps;
      // Twin SHS Stringer beams (SHS 200x200x8)
      [-hW, hW].forEach((ox) => {
        addRectMember(gAccess, [fx + ox, yA - 0.14, zA], [fx + ox, yB - 0.14, zB], 0.12, 0.22, mats.steelMain, true);
      });
      // Solid inclined waist plate under steps
      const slopeLen = Math.hypot(zB - zA, yA - yB);
      const THREE = window.THREE;
      const waist = new THREE.Mesh(new THREE.BoxGeometry(stW - 0.08, 0.08, slopeLen), mats.deck);
      waist.position.set(fx, (yA + yB) * 0.5 - 0.12, (zA + zB) * 0.5);
      const ang = Math.atan2(yA - yB, Math.abs(zB - zA));
      waist.rotation.x = fDir > 0 ? ang : -ang;
      waist.castShadow = true;
      waist.receiveShadow = true;
      gAccess.add(waist);

      // Actual 3D Stepped Treads & Risers!
      for (let s = 0; s < nSteps; s++) {
        const yStepTop = yA - (s + 0.5) * stepRise;
        const zStepCtr = zA + fDir * (s + 0.5) * stepRun;
        // Tread horizontal plate + closed riser block
        addBox(gAccess, fx, yStepTop - stepRise * 0.45, zStepCtr, stW - 0.12, stepRise * 0.92, stepRun + 0.02, mats.stairStep, true, true);
        // Yellow anti-skid contrast nosing strip (IRC:103 50mm contrast edge!)
        addBox(gAccess, fx, yStepTop + 0.008, zStepCtr + fDir * (stepRun * 0.42), stW - 0.14, 0.012, 0.055, mats.nosing, false, false);
      }

      // Dual Pipe Handrails on both sides of flight
      [-hW + 0.04, hW - 0.04].forEach((ox) => {
        addRailingRun(gRail, [fx + ox, yA, zA], [fx + ox, yB, zB], mats.railPost, mats.railPipe, { height: 1.05, postSpc: 1.8, balSpc: 0.45 });
      });

      // Sloped Canopy + Support Posts
      if (roofType !== "open" && addRoofPosts) {
        addAxisZCanopy(gCanopy, fx, stW, zA, yA + canopyH, zB, yB + canopyH, 0.35, roofType, mats, 4);
        [0.05, 0.5, 0.95].forEach((t) => {
          const zp = zA + (zB - zA) * t;
          const yp = yA + (yB - yA) * t;
          [-hW, hW].forEach((ox) => {
            addRectMember(gCanopy, [fx + ox, yp, zp], [fx + ox, yp + canopyH + 0.02, zp], 0.08, 0.08, mats.steelWeb, true);
          });
        });
      }
    }

    // Helper: Stair support column + pedestal + BP2 + footing
    function addStairCol(colX, colZ, topY, hasCanopyTop) {
      addRectMember(gAccess, [colX, 0.32, colZ], [colX, topY, colZ], 0.18, 0.18, mats.steelCol, true);
      if (hasCanopyTop && roofType !== "open") {
        addRectMember(gCanopy, [colX, topY, colZ], [colX, topY + canopyH, colZ], 0.09, 0.09, mats.steelWeb, true);
      }
      addBasePlateDetail(gFound, colX, 0.30, colZ, 0.45, 0.02, 0.18, mats.steelCol, mats.plate, mats.grout, mats.bolt);
      addSingleFoundation(gFound, colX, colZ, dfStair, ftgStair.L, ftgStair.B, ftgStair.D, pedStair, false, 0, 0.75, 0, mats);
    }

    // Flight 1: Top Landing -> Mid Landing
    const zMidStart = zStart + wd * run1;
    const zMidEnd = zMidStart + wd * landLen;
    drawFlight(cx, zStart, H_clr, zMidStart, yMid, nR1, true);

    if (foldedU) {
      // Compact 180-deg Folded U-Plan Mid-Landing & Return Flight (Sector-14 29m standard!)
      const gap = 0.25;
      const cx2 = cx + foldDirX * (stW + gap);
      const landCx = 0.5 * (cx + cx2);
      const landW = stW * 2 + gap;
      addBox(gAccess, landCx, yMid - 0.08, 0.5 * (zMidStart + zMidEnd), landW, 0.16, landLen, mats.deck, true, true);
      // 4 Columns supporting U-turn mid-landing + transverse/longitudinal bracing
      const xL = landCx - landW * 0.5 + 0.10;
      const xR = landCx + landW * 0.5 - 0.10;
      [xL, xR].forEach((px) => {
        [zMidStart, zMidEnd].forEach((pz) => addStairCol(px, pz, yMid, true));
        addRectMember(gAccess, [px, 0.35, zMidStart], [px, yMid - 0.15, zMidEnd], 0.065, 0.065, mats.brace, false);
        addRectMember(gAccess, [px, 0.35, zMidEnd], [px, yMid - 0.15, zMidStart], 0.065, 0.065, mats.brace, false);
      });
      // Back & outer railings around U-turn mid-landing
      addRailingRun(gRail, [xL, yMid, zMidEnd], [xR, yMid, zMidEnd], mats.railPost, mats.railPipe, { height: 1.15 });
      addRailingRun(gRail, [xL, yMid, zMidStart], [xL, yMid, zMidEnd], mats.railPost, mats.railPipe, { height: 1.15 });
      addRailingRun(gRail, [xR, yMid, zMidStart], [xR, yMid, zMidEnd], mats.railPost, mats.railPipe, { height: 1.15 });
      if (roofType !== "open") {
        addAxisZCanopy(gCanopy, landCx, landW, zMidStart, yMid + canopyH, zMidEnd, yMid + canopyH, 0.38, roofType, mats, 2);
      }
      // Return Flight 2: Mid-Landing -> Ground back towards bridge footpath!
      const zBot = zMidStart - wd * run2;
      drawFlight(cx2, zMidStart, yMid, zBot, 0.15, nR2, true);
      // Ground landing apron + F5 pedestals
      addBox(gAccess, cx2, 0.09, zBot - wd * 0.75, stW + 0.2, 0.14, 1.5, mats.footpath, false, true);
      addBox(gAccess, cx2, 0.165, zBot - wd * 0.25, stW, 0.015, 0.35, mats.tactile, false, false);
      addSingleFoundation(gFound, cx2 - hW + 0.1, zBot, dfStair, ftgStair.L * 0.85, ftgStair.B * 0.85, ftgStair.D, pedStair, false, 0, 0.75, 0, mats);
      addSingleFoundation(gFound, cx2 + hW - 0.1, zBot, dfStair, ftgStair.L * 0.85, ftgStair.B * 0.85, ftgStair.D, pedStair, false, 0, 0.75, 0, mats);
      return { maxZAbs: Math.abs(zMidEnd) + 0.5, minX: Math.min(xL, cx2 - hW), maxX: Math.max(xR, cx2 + hW) };
    }

    // Standard Straight 2-Flight Staircase (Sheetla Mata / CD Chowk / Raheja Mall)
    addBox(gAccess, cx, yMid - 0.08, 0.5 * (zMidStart + zMidEnd), stW, 0.16, landLen, mats.deck, true, true);
    // 4 Columns under Mid-Landing + X-bracing + Plinth Tie Beams
    const colXs = [cx - hW + 0.09, cx + hW - 0.09];
    colXs.forEach((px) => {
      [zMidStart, zMidEnd].forEach((pz) => addStairCol(px, pz, yMid, true));
      addRectMember(gAccess, [px, 0.35, zMidStart], [px, yMid - 0.15, zMidEnd], 0.06, 0.06, mats.brace, false);
      addRectMember(gAccess, [px, 0.35, zMidEnd], [px, yMid - 0.15, zMidStart], 0.06, 0.06, mats.brace, false);
      addBox(gFound, px, -0.15, 0.5 * (zMidStart + zMidEnd), 0.23, 0.45, Math.abs(zMidEnd - zMidStart), mats.plinth, false, true);
    });
    addBox(gFound, cx, -0.15, zMidStart, stW, 0.45, 0.23, mats.plinth, false, true);
    addBox(gFound, cx, -0.15, zMidEnd, stW, 0.45, 0.23, mats.plinth, false, true);
    // Railings & Canopy over Mid-Landing
    [-hW + 0.04, hW - 0.04].forEach((ox) => {
      addRailingRun(gRail, [cx + ox, yMid, zMidStart], [cx + ox, yMid, zMidEnd], mats.railPost, mats.railPipe, { height: 1.1 });
    });
    if (roofType !== "open") {
      addAxisZCanopy(gCanopy, cx, stW, zMidStart, yMid + canopyH, zMidEnd, yMid + canopyH, 0.35, roofType, mats, 2);
    }

    // Flight 2: Mid-Landing -> Footpath Ground
    const zBot = zMidEnd + wd * run2;
    drawFlight(cx, zMidEnd, yMid, zBot, 0.15, nR2, true);
    // Ground landing plinth + 300mm IRC:103 yellow tactile warning tiles + F5 footings
    addBox(gAccess, cx, 0.09, zBot + wd * 0.75, stW + 0.2, 0.14, 1.5, mats.footpath, false, true);
    addBox(gAccess, cx, 0.165, zBot + wd * 0.25, stW, 0.015, 0.35, mats.tactile, false, false);
    colXs.forEach((px) => {
      addSingleFoundation(gFound, px, zBot, dfStair, ftgStair.L * 0.85, ftgStair.B * 0.85, ftgStair.D, pedStair, false, 0, 0.75, 0, mats);
    });
    return { maxZAbs: Math.abs(zBot) + 1.6, minX: cx - hW - 0.3, maxX: cx + hW + 0.3 };
  }

  /* =========================================================================
   * TRUE HEAVY-DUTY OUTDOOR ESCALATOR BUILDER (30-deg, 1000mm Step Width + 1100mm RCC Pit)
   * Features: Steel truss box chassis, horizontal upper/lower decks, metallic steps,
   * tempered-glass balustrades, glossy black handrails, intermediate prop, canopy & RCC pit!
   * ========================================================================= */
  function buildEscalator(gAccess, gCanopy, gFound, params, mats) {
    const { cx, zStart, wd, H_clr, roofType } = params;
    const escW = 1.50;
    const hW = escW * 0.5;
    const topDeckL = 1.60;
    const botDeckL = 1.90;
    const incRun = H_clr / Math.tan((30 * Math.PI) / 180); // ~11.43m for 6.6m headroom
    const zTopEnd = zStart + wd * topDeckL;
    const zBotStart = zTopEnd + wd * incRun;
    const zBotEnd = zBotStart + wd * botDeckL;
    const canopyH = 2.75;

    // 1. Upper horizontal escalator drive landing box
    addBox(gAccess, cx, H_clr - 0.42, 0.5 * (zStart + zTopEnd), escW, 0.84, topDeckL, mats.escChassis, true, true);
    addBox(gAccess, cx, H_clr + 0.01, 0.5 * (zStart + zTopEnd), escW - 0.36, 0.04, topDeckL, mats.escStep, false, true);

    // 2. Inclined Escalator Truss Chassis Box (30 degrees)
    const THREE = window.THREE;
    const slopeL = Math.hypot(incRun, H_clr);
    const ang = Math.atan2(H_clr, incRun);
    const chassis = new THREE.Mesh(new THREE.BoxGeometry(escW, 0.86, slopeL), mats.escChassis);
    chassis.position.set(cx, H_clr * 0.5 - 0.36, 0.5 * (zTopEnd + zBotStart));
    chassis.rotation.x = wd > 0 ? ang : -ang;
    chassis.castShadow = true;
    chassis.receiveShadow = true;
    gAccess.add(chassis);

    // Side metallic trim strips along chassis
    [-hW - 0.01, hW + 0.01].forEach((ox) => {
      const sideTrim = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.22, slopeL), mats.escTrim);
      sideTrim.position.set(cx + ox, H_clr * 0.5 - 0.08, 0.5 * (zTopEnd + zBotStart));
      sideTrim.rotation.x = wd > 0 ? ang : -ang;
      gAccess.add(sideTrim);
    });

    // 3. Stepped Metallic Moving Treads along the 30° incline!
    const nSteps = Math.max(16, Math.round(H_clr / 0.22));
    for (let s = 0; s < nSteps; s++) {
      const f = (s + 0.5) / nSteps;
      const ys = H_clr * (1 - f) + 0.04;
      const zs = zTopEnd + wd * incRun * f;
      addBox(gAccess, cx, ys - 0.09, zs, escW - 0.42, 0.18, (incRun / nSteps) * 0.96, mats.escStep, false, true);
      addBox(gAccess, cx, ys + 0.005, zs + wd * 0.15, escW - 0.44, 0.012, 0.04, mats.nosing, false, false);
    }

    // 4. Tempered-Glass Balustrades (+1.0m) + Glossy Black Moving Handrails on BOTH sides!
    [-hW + 0.14, hW - 0.14].forEach((ox) => {
      // Inclined glass panel
      const glass = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.92, slopeL), mats.glass);
      glass.position.set(cx + ox, H_clr * 0.5 + 0.50, 0.5 * (zTopEnd + zBotStart));
      glass.rotation.x = wd > 0 ? ang : -ang;
      gAccess.add(glass);
      // Top & bottom horizontal glass panels
      addBox(gAccess, cx + ox, H_clr + 0.50, 0.5 * (zStart + zTopEnd), 0.03, 0.92, topDeckL, mats.glass, false, false);
      addBox(gAccess, cx + ox, 0.58, 0.5 * (zBotStart + zBotEnd), 0.03, 0.92, botDeckL, mats.glass, false, false);
      // Continuous glossy black moving handrail
      addCyl(gAccess, [cx + ox, H_clr + 0.98, zStart], [cx + ox, H_clr + 0.98, zTopEnd], 0.042, mats.escHandrail, 8, false);
      addCyl(gAccess, [cx + ox, H_clr + 0.98, zTopEnd], [cx + ox, 1.06, zBotStart], 0.042, mats.escHandrail, 8, false);
      addCyl(gAccess, [cx + ox, 1.06, zBotStart], [cx + ox, 1.06, zBotEnd], 0.042, mats.escHandrail, 8, false);
    });

    // 5. Lower Horizontal Landing + 1100mm Deep Concrete Escalator Pit (RCC Walls + Slab + PCC)!
    addBox(gAccess, cx, 0.08, 0.5 * (zBotStart + zBotEnd), escW, 0.14, botDeckL, mats.escChassis, false, true);
    const pitZ = 0.5 * (zBotStart + zBotEnd) + wd * 0.15;
    const pitL = botDeckL + 1.3;
    const pitW = escW + 0.56;
    // Pit base slab (200mm) + PCC (100mm) + 4 side walls (230mm) down to -1.30m!
    addBox(gFound, cx, -1.20, pitZ, pitW, 0.22, pitL, mats.footing, false, true);
    addBox(gFound, cx, -1.36, pitZ, pitW + 0.2, 0.10, pitL + 0.2, mats.pcc, false, true);
    addBox(gFound, cx - pitW * 0.5 + 0.115, -0.55, pitZ, 0.23, 1.10, pitL, mats.pedestal, false, true);
    addBox(gFound, cx + pitW * 0.5 - 0.115, -0.55, pitZ, 0.23, 1.10, pitL, mats.pedestal, false, true);
    addBox(gFound, cx, -0.55, pitZ + wd * (pitL * 0.5 - 0.115), pitW, 1.10, 0.23, mats.pedestal, false, true);
    addBox(gFound, cx, -0.55, pitZ - wd * (pitL * 0.5 - 0.115), pitW, 1.10, 0.23, mats.pedestal, false, true);

    // 6. Intermediate Steel Support Portal under Mid-Escalator Truss + Footings
    const zMidEsc = 0.5 * (zTopEnd + zBotStart);
    const yMidEsc = H_clr * 0.5 - 0.65;
    [-hW + 0.12, hW - 0.12].forEach((ox) => {
      addRectMember(gAccess, [cx + ox, 0.30, zMidEsc], [cx + ox, yMidEsc, zMidEsc], 0.18, 0.18, mats.steelCol, true);
      addBasePlateDetail(gFound, cx + ox, 0.30, zMidEsc, 0.45, 0.02, 0.18, mats.steelCol, mats.plate, mats.grout, mats.bolt);
      addSingleFoundation(gFound, cx + ox, zMidEsc, 2.0, 1.4, 1.4, 0.35, 0.50, false, 0, 0.75, 0, mats);
    });
    addRectMember(gAccess, [cx - hW + 0.12, yMidEsc, zMidEsc], [cx + hW - 0.12, yMidEsc, zMidEsc], 0.18, 0.22, mats.steelMain, true);

    // 7. Protective Canopy Cover Over Outdoor Escalator
    if (roofType !== "open") {
      addAxisZCanopy(gCanopy, cx, escW + 0.25, zStart, H_clr + canopyH, zTopEnd, H_clr + canopyH, 0.32, roofType, mats, 1);
      addAxisZCanopy(gCanopy, cx, escW + 0.25, zTopEnd, H_clr + canopyH, zBotStart, canopyH + 0.15, 0.32, roofType, mats, 4);
      addAxisZCanopy(gCanopy, cx, escW + 0.25, zBotStart, canopyH + 0.15, zBotEnd, canopyH + 0.15, 0.32, roofType, mats, 1);
      // Canopy support posts
      [
        [zTopEnd, H_clr],
        [zMidEsc, H_clr * 0.5],
        [zBotStart, 0.15],
        [zBotEnd, 0.15],
      ].forEach(([zp, yp]) => {
        [-hW, hW].forEach((ox) => {
          addRectMember(gCanopy, [cx + ox, yp, zp], [cx + ox, yp + canopyH + 0.02, zp], 0.08, 0.08, mats.steelWeb, true);
        });
      });
    }
    return { maxZAbs: Math.abs(zBotEnd) + 0.8, minX: cx - hW - 0.3, maxX: cx + hW + 0.3 };
  }

  /* =========================================================================
   * TRUE FLUSH-CONNECTED FOLDED ACCESSIBLE RAMP BUILDER (IRC:103 / HG 2021)
   * Zero floating sticks! Connects flush to end landing via entry lobby,
   * full 1.8m walkway deck, twin stringers, 3 switchback runs with 1.8m rest landings,
   * dual handrails (760/900mm) + wheel kerbs, and full column towers + footings down to ground!
   * ========================================================================= */
  function buildAccessibleRamp(gAccess, gRail, gCanopy, gFound, params, mats) {
    const {
      xConnect, xVestBridgeStart, eSgn, zEntry, wd, H_clr, rampW, rampGrad, roofType, dfStair, pedStair,
    } = params;
    const nRuns = 3; // 3 compact switchback flights along outer footpath edge!
    const runDrop = H_clr / nRuns;
    // Cap individual run visual length smoothly while preserving true gentle wheelchair slope look (1:12..1:15!)
    const rawRunL = runDrop * clamp(rampGrad, 12, 16);
    const runL = clamp(rawRunL, 16.0, 26.0);
    const landL = Math.max(1.85, rampW);
    const gap = 0.22;
    const hW = rampW * 0.5;
    const canopyH = 2.55;

    // 0. Optional connecting lobby walkway deck when ramp vestibule is shifted outward clear of skewed/U-plan stairs!
    const bridgeL = Math.abs(xConnect - (xVestBridgeStart !== undefined ? xVestBridgeStart : xConnect));
    if (bridgeL > 0.15) {
      const bCx = 0.5 * (xConnect + xVestBridgeStart);
      addBox(gAccess, bCx, H_clr - 0.09, zEntry, bridgeL + 0.16, 0.18, landL + 0.16, mats.deck, true, true);
      addRailingRun(gRail, [xVestBridgeStart, H_clr, zEntry - landL * 0.48], [xConnect, H_clr, zEntry - landL * 0.48], mats.railPost, mats.railPipe, { height: 1.10 });
      addRailingRun(gRail, [xVestBridgeStart, H_clr, zEntry + landL * 0.48], [xConnect, H_clr, zEntry + landL * 0.48], mats.railPost, mats.railPipe, { height: 1.10 });
    }

    // 1. Entry Vestibule Platform connecting FLUSH to FOB outer landing face (or bridge) at (xConnect, H_clr, zEntry)!
    const xVestCtr = xConnect + eSgn * (rampW * 0.5);
    addBox(gAccess, xVestCtr, H_clr - 0.09, zEntry, rampW + 0.12, 0.18, landL + 0.2, mats.rampDeck, true, true);
    // Vestibule outer support columns down to ground + footings
    const xVestOut = xConnect + eSgn * rampW;
    [zEntry - landL * 0.45, zEntry + landL * 0.45].forEach((zp) => {
      addRectMember(gAccess, [xVestOut, 0.30, zp], [xVestOut, H_clr - 0.10, zp], 0.18, 0.18, mats.steelCol, true);
      addBasePlateDetail(gFound, xVestOut, 0.30, zp, 0.45, 0.02, 0.18, mats.steelCol, mats.plate, mats.grout, mats.bolt);
      addSingleFoundation(gFound, xVestOut, zp, dfStair, 1.45, 1.45, 0.35, pedStair, false, 0, 0.75, 0, mats);
    });
    // Vestibule guard railings on outer edge & back edge (leaving zEntry+wd*landL/2 open to Run 1 and xConnect open to FOB!)
    addRailingRun(gRail, [xVestOut - eSgn * 0.05, H_clr, zEntry - landL * 0.48], [xVestOut - eSgn * 0.05, H_clr, zEntry + landL * 0.48], mats.railPost, mats.railPipe, { height: 1.10 });
    addRailingRun(gRail, [xConnect, H_clr, zEntry - wd * landL * 0.48], [xVestOut, H_clr, zEntry - wd * landL * 0.48], mats.railPost, mats.railPipe, { height: 1.10 });

    let maxZ = Math.abs(zEntry) + landL;
    let minX = Math.min(xConnect, xVestOut);
    let maxX = Math.max(xConnect, xVestOut);
    const THREE = window.THREE;

    function addRampColPair(fx, pz, py) {
      if (py < 0.45) {
        addSingleFoundation(gFound, fx - hW + 0.1, pz, dfStair, 1.25, 1.25, 0.30, pedStair, false, 0, 0.75, 0, mats);
        addSingleFoundation(gFound, fx + hW - 0.1, pz, dfStair, 1.25, 1.25, 0.30, pedStair, false, 0, 0.75, 0, mats);
        return;
      }
      [fx - hW + 0.10, fx + hW - 0.10].forEach((px) => {
        addRectMember(gAccess, [px, 0.30, pz], [px, py - 0.10, pz], 0.16, 0.16, mats.steelCol, true);
        addBasePlateDetail(gFound, px, 0.30, pz, 0.42, 0.02, 0.16, mats.steelCol, mats.plate, mats.grout, mats.bolt);
        addSingleFoundation(gFound, px, pz, dfStair, 1.35, 1.35, 0.32, pedStair, false, 0, 0.75, 0, mats);
      });
      addRectMember(gAccess, [fx - hW + 0.10, py - 0.15, pz], [fx + hW - 0.10, py - 0.15, pz], 0.14, 0.18, mats.steelMain, true);
      if (py > 2.2) {
        addRectMember(gAccess, [fx - hW + 0.10, 0.35, pz], [fx + hW - 0.10, py - 0.25, pz], 0.055, 0.055, mats.brace, false);
        addRectMember(gAccess, [fx + hW - 0.10, 0.35, pz], [fx - hW + 0.10, py - 0.25, pz], 0.055, 0.055, mats.brace, false);
      }
    }

    // Build 3 Folded Switchback Runs stepping smoothly outward in eSgn direction!
    let curZStart = zEntry + wd * (landL * 0.5);
    let curDirZ = wd;
    let curY = H_clr;

    for (let r = 0; r < nRuns; r++) {
      const fx = xVestCtr + eSgn * r * (rampW + gap);
      const nextY = r === nRuns - 1 ? 0.15 : curY - runDrop;
      const curZEnd = curZStart + curDirZ * runL;
      const slopeLen = Math.hypot(runL, curY - nextY);
      const ang = Math.atan2(curY - nextY, runL);

      // Solid anti-skid ramp walkway slab
      const slab = new THREE.Mesh(new THREE.BoxGeometry(rampW, 0.14, slopeLen), mats.rampDeck);
      slab.position.set(fx, 0.5 * (curY + nextY) - 0.07, 0.5 * (curZStart + curZEnd));
      slab.rotation.x = curDirZ > 0 ? ang : -ang;
      slab.castShadow = true;
      slab.receiveShadow = true;
      gAccess.add(slab);

      // Twin steel side stringers + 100mm wheelchair kerb + dual handrails (760/900mm)
      [-hW + 0.05, hW - 0.05].forEach((ox) => {
        addRectMember(gAccess, [fx + ox, curY - 0.18, curZStart], [fx + ox, nextY - 0.18, curZEnd], 0.12, 0.22, mats.steelMain, true);
        addRailingRun(gRail, [fx + ox, curY, curZStart], [fx + ox, nextY, curZEnd], mats.railPost, mats.railPipe, { height: 1.05, postSpc: 2.0, balSpc: 0.50 });
      });

      // Mid-run intermediate support bent so ramp NEVER spans > 12m unsupported!
      const zMidRun = 0.5 * (curZStart + curZEnd);
      const yMidRun = 0.5 * (curY + nextY);
      addRampColPair(fx, zMidRun, yMidRun);

      // Sloped Canopy over ramp run
      if (roofType !== "open") {
        addAxisZCanopy(gCanopy, fx, rampW, curZStart, curY + canopyH, curZEnd, nextY + canopyH, 0.28, roofType, mats, 4);
        [0.05, 0.5, 0.95].forEach((t) => {
          const zp = curZStart + (curZEnd - curZStart) * t;
          const yp = curY + (nextY - curY) * t;
          [-hW + 0.05, hW - 0.05].forEach((ox) => {
            addRectMember(gCanopy, [fx + ox, yp, zp], [fx + ox, yp + canopyH + 0.02, zp], 0.075, 0.075, mats.steelWeb, false);
          });
        });
      }

      maxZ = Math.max(maxZ, Math.abs(curZEnd) + landL + 0.5);
      minX = Math.min(minX, fx - hW - 0.3);
      maxX = Math.max(maxX, fx + hW + 0.3);

      // Switchback Resting Landing (between Run r and Run r+1)
      if (r < nRuns - 1) {
        const fxNext = xVestCtr + eSgn * (r + 1) * (rampW + gap);
        const lCx = 0.5 * (fx + fxNext);
        const lW = rampW * 2 + gap;
        const lCz = curZEnd + curDirZ * (landL * 0.5);
        addBox(gAccess, lCx, nextY - 0.09, lCz, lW, 0.18, landL, mats.rampLanding, true, true);
        // 4 Support columns under switchback landing + cross bracing!
        const lX0 = lCx - lW * 0.5 + 0.10;
        const lX1 = lCx + lW * 0.5 - 0.10;
        const lZ0 = curZEnd;
        const lZ1 = curZEnd + curDirZ * landL;
        [lX0, lX1].forEach((px) => {
          [lZ0, lZ1].forEach((pz) => {
            addRectMember(gAccess, [px, 0.30, pz], [px, nextY - 0.10, pz], 0.17, 0.17, mats.steelCol, true);
            addBasePlateDetail(gFound, px, 0.30, pz, 0.44, 0.02, 0.17, mats.steelCol, mats.plate, mats.grout, mats.bolt);
            addSingleFoundation(gFound, px, pz, dfStair, 1.40, 1.40, 0.35, pedStair, false, 0, 0.75, 0, mats);
          });
          addRectMember(gAccess, [px, 0.35, lZ0], [px, nextY - 0.20, lZ1], 0.06, 0.06, mats.brace, false);
          addRectMember(gAccess, [px, 0.35, lZ1], [px, nextY - 0.20, lZ0], 0.06, 0.06, mats.brace, false);
        });
        // Railings around switchback landing
        addRailingRun(gRail, [lX0, nextY, lZ1], [lX1, nextY, lZ1], mats.railPost, mats.railPipe, { height: 1.10 });
        addRailingRun(gRail, [lX0, nextY, lZ0], [lX0, nextY, lZ1], mats.railPost, mats.railPipe, { height: 1.10 });
        addRailingRun(gRail, [lX1, nextY, lZ0], [lX1, nextY, lZ1], mats.railPost, mats.railPipe, { height: 1.10 });
        if (roofType !== "open") {
          addAxisZCanopy(gCanopy, lCx, lW, lZ0, nextY + canopyH, lZ1, nextY + canopyH, 0.32, roofType, mats, 2);
        }
        curZStart = curZEnd;
        curDirZ = -curDirZ;
        curY = nextY;
      } else {
        // Ground apron + tactile tiles at ramp toe
        addBox(gAccess, fx, 0.08, curZEnd + curDirZ * 0.9, rampW + 0.3, 0.14, 1.8, mats.footpath, false, true);
        addBox(gAccess, fx, 0.155, curZEnd + curDirZ * 0.25, rampW, 0.015, 0.35, mats.tactile, false, false);
        addRampColPair(fx, curZEnd, 0.15);
      }
    }
    return { maxZAbs: maxZ, minX, maxX };
  }

  /* =========================================================================
   * TRUE CLASH-FREE PANORAMIC GLASS LIFT SHAFT BUILDER (HG 2021 / IS:14665)
   * Features: Steel SHS corner frame + mullions, laminated glass cladding,
   * illuminated internal cabin, brushed-steel sliding doors at Ground & Deck,
   * flush lobby walkway bridge, overhead machine cap & 1500mm RCC lift pit!
   * ========================================================================= */
  function buildGlassLift(gAccess, gRail, gFound, params, mats) {
    const { lx, lz, lobbyDirX, lobbyDirZ, lobbyLen, H_clr } = params;
    const sW = 2.50;
    const hS = sW * 0.5;
    const shaftH = H_clr + 4.10; // Overhead >= 4.1m per HG 2021

    // 1. 4 Corner SHS Steel Columns + Horizontal Mullions every 1.65m
    [[-hS, -hS], [hS, -hS], [-hS, hS], [hS, hS]].forEach(([ox, oz]) => {
      addRectMember(gAccess, [lx + ox, 0.0, lz + oz], [lx + ox, shaftH, lz + oz], 0.16, 0.16, mats.steelCol, true);
    });
    const nRings = Math.max(5, Math.round(shaftH / 1.75));
    for (let k = 0; k <= nRings; k++) {
      const yr = (shaftH * k) / nRings;
      addRectMember(gAccess, [lx - hS, yr, lz - hS], [lx + hS, yr, lz - hS], 0.08, 0.10, mats.steelMain, false);
      addRectMember(gAccess, [lx - hS, yr, lz + hS], [lx + hS, yr, lz + hS], 0.08, 0.10, mats.steelMain, false);
      addRectMember(gAccess, [lx - hS, yr, lz - hS], [lx - hS, yr, lz + hS], 0.08, 0.10, mats.steelMain, false);
      addRectMember(gAccess, [lx + hS, yr, lz - hS], [lx + hS, yr, lz + hS], 0.08, 0.10, mats.steelMain, false);
    }

    // 2. Glazed Panoramic Shaft Enclosure (4 translucent glass faces)
    addBox(gAccess, lx, shaftH * 0.5, lz - hS + 0.03, sW - 0.16, shaftH - 0.2, 0.03, mats.glass, false, false);
    addBox(gAccess, lx, shaftH * 0.5, lz + hS - 0.03, sW - 0.16, shaftH - 0.2, 0.03, mats.glass, false, false);
    addBox(gAccess, lx - hS + 0.03, shaftH * 0.5, lz, 0.03, shaftH - 0.2, sW - 0.16, mats.glass, false, false);
    addBox(gAccess, lx + hS - 0.03, shaftH * 0.5, lz, 0.03, shaftH - 0.2, sW - 0.16, mats.glass, false, false);

    // 3. Architectural Overhead Cap Roof (silver-slate cap overhang)
    addBox(gAccess, lx, shaftH + 0.16, lz, sW + 0.36, 0.28, sW + 0.36, mats.steelMain, true, true);
    addBox(gAccess, lx, shaftH + 0.34, lz, sW - 0.3, 0.12, sW - 0.3, mats.escTrim, false, false);

    // 4. Visible Internal Illuminated Lift Cabin (positioned cleanly at mid-upper height) + Guide Rails
    const carY = H_clr * 0.62;
    addBox(gAccess, lx, carY, lz, 1.72, 2.25, 1.72, mats.liftCar, true, false);
    addBox(gAccess, lx, carY + 1.05, lz, 1.55, 0.14, 1.55, mats.liftLight, false, false);
    addRectMember(gAccess, [lx - 0.96, 0, lz], [lx - 0.96, shaftH - 0.2, lz], 0.05, 0.06, mats.steelMain, false);
    addRectMember(gAccess, [lx + 0.96, 0, lz], [lx + 0.96, shaftH - 0.2, lz], 0.05, 0.06, mats.steelMain, false);

    // 5. Brushed Steel Sliding Lift Door Frames at Ground (y=0.15) & Deck (y=H_clr)
    const doorOffX = lobbyDirX * (hS - 0.05);
    const doorOffZ = lobbyDirZ * (hS - 0.05);
    [0.15, H_clr].forEach((yd) => {
      if (Math.abs(lobbyDirX) > 0.5) {
        addBox(gAccess, lx + doorOffX, yd + 1.10, lz, 0.10, 2.20, 1.24, mats.escTrim, false, false);
        addBox(gAccess, lx + doorOffX + lobbyDirX * 0.02, yd + 1.05, lz, 0.08, 2.02, 0.96, mats.liftDoor, false, false);
      } else {
        addBox(gAccess, lx, yd + 1.10, lz + doorOffZ, 1.24, 2.20, 0.10, mats.escTrim, false, false);
        addBox(gAccess, lx, yd + 1.05, lz + doorOffZ + lobbyDirZ * 0.02, 0.96, 2.02, 0.08, mats.liftDoor, false, false);
      }
    });

    // 6. Flush Lobby Walkway Bridge connecting Lift Door to FOB Deck!
    if (lobbyLen > 0.15) {
      const bCx = lx + lobbyDirX * (hS + lobbyLen * 0.5);
      const bCz = lz + lobbyDirZ * (hS + lobbyLen * 0.5);
      if (Math.abs(lobbyDirX) > 0.5) {
        addBox(gAccess, bCx, H_clr - 0.08, bCz, lobbyLen + 0.12, 0.16, 2.10, mats.deck, true, true);
        addRailingRun(gRail, [bCx - lobbyLen * 0.5, H_clr, bCz - 1.0], [bCx + lobbyLen * 0.5, H_clr, bCz - 1.0], mats.railPost, mats.railPipe, { height: 1.15 });
        addRailingRun(gRail, [bCx - lobbyLen * 0.5, H_clr, bCz + 1.0], [bCx + lobbyLen * 0.5, H_clr, bCz + 1.0], mats.railPost, mats.railPipe, { height: 1.15 });
      } else {
        addBox(gAccess, bCx, H_clr - 0.08, bCz, 2.10, 0.16, lobbyLen + 0.12, mats.deck, true, true);
        addRailingRun(gRail, [bCx - 1.0, H_clr, bCz - lobbyLen * 0.5], [bCx - 1.0, H_clr, bCz + lobbyLen * 0.5], mats.railPost, mats.railPipe, { height: 1.15 });
        addRailingRun(gRail, [bCx + 1.0, H_clr, bCz - lobbyLen * 0.5], [bCx + 1.0, H_clr, bCz + lobbyLen * 0.5], mats.railPost, mats.railPipe, { height: 1.15 });
      }
    }

    // 7. 1500mm Deep Concrete Lift Pit + Combined Raft CF2 + PCC!
    const pitW = sW + 0.55;
    addBox(gFound, lx, -1.65, lz, pitW + 0.30, 0.30, pitW + 0.30, mats.footing, false, true);
    addBox(gFound, lx, -1.85, lz, pitW + 0.50, 0.10, pitW + 0.50, mats.pcc, false, true);
    addBox(gFound, lx - pitW * 0.5 + 0.125, -0.75, lz, 0.25, 1.50, pitW, mats.pedestal, false, true);
    addBox(gFound, lx + pitW * 0.5 - 0.125, -0.75, lz, 0.25, 1.50, pitW, mats.pedestal, false, true);
    addBox(gFound, lx, -0.75, lz - pitW * 0.5 + 0.125, pitW, 1.50, 0.25, mats.pedestal, false, true);
    addBox(gFound, lx, -0.75, lz + pitW * 0.5 - 0.125, pitW, 1.50, 0.25, mats.pedestal, false, true);
    return { maxZAbs: Math.abs(lz) + hS + 0.5, minX: lx - hS - 0.5, maxX: lx + hS + 0.5 };
  }

  /* =========================================================================
   * MAIN 3D SCENE ASSEMBLY
   * ========================================================================= */
  function buildFobGeometry(root, analysis) {
    const THREE = window.THREE;
    const cfg = analysis.config;
    const geo = analysis.geometry;
    const sdims = geo.section_dims || {};
    const ftype = String(cfg.fob_type || "warren_truss");
    const layout = String(cfg.layout_plan || "I_plan");
    const supType = String(cfg.support_type || "twin_braced_portal");
    const crossType = String(cfg.crossing_type || "national_highway");
    const roofType = String(cfg.roof_type || "arch_galvalume");
    const spans = geo.spans_m || [25];
    const L_land = geo.landing_len_m || 4.0;
    const L_main = (geo.main_spans_sum_m || 25) + 2 * L_land;
    const xOff = -L_main / 2.0;
    const B = geo.walkway_width_m || 3.0;
    const hB = B / 2.0;
    const H_clr = geo.clear_headroom_m || 6.6;
    const H_tr = geo.truss_depth_m || 3.0;
    const roofRise = cfg.roof_rise_m || 0.55;
    const archRise = geo.arch_rise_m || 6.2;
    const pylonH = geo.pylon_height_m || 15.0;
    const tanSk = Math.tan(((cfg.skew_deg || 0) * Math.PI) / 180.0);
    const isTruss = ftype === "warren_truss" || ftype === "pratt_truss" || ftype === "howe_truss";
    const isPile = cfg.foundation_type === "bored_piles";
    const isRaft = cfg.foundation_type === "raft";
    const isRailOHE = crossType === "railway_25kv_ohe";

    V.bounds = { L_main, B, H_clr, H_tr, xOff, L_land, ftype, layout };

    // Organized Toggleable Layer Groups
    const gEnv = new THREE.Group();
    const gGround = new THREE.Group();
    const gFound = new THREE.Group();
    const gStruct = new THREE.Group();
    const gRail = new THREE.Group();
    const gCanopy = new THREE.Group();
    const gHoard = new THREE.Group();
    const gAccess = new THREE.Group();
    [gEnv, gGround, gFound, gStruct, gRail, gCanopy, gHoard, gAccess].forEach((g) => root.add(g));
    V.layers = { env: gEnv, ground: gGround, foundations: gFound, struct: gStruct, railings: gRail, canopy: gCanopy, hoarding: gHoard, access: gAccess };

    // Refined Architectural & Structural Materials
    const mats = {
      steelCol: new THREE.MeshStandardMaterial({ color: 0x1e40af, metalness: 0.48, roughness: 0.36 }),
      steelMain: new THREE.MeshStandardMaterial({ color: 0x0f2942, metalness: 0.52, roughness: 0.34 }),
      steelWeb: new THREE.MeshStandardMaterial({ color: 0x0284c7, metalness: 0.42, roughness: 0.40 }),
      steelGirderWeb: new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.48, roughness: 0.42 }),
      brace: new THREE.MeshStandardMaterial({ color: 0x6d28d9, metalness: 0.38, roughness: 0.44 }),
      stay: new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.35, roughness: 0.30 }),
      rafter: new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.45, roughness: 0.42 }),
      purlin: new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.45, roughness: 0.45 }),
      plate: new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.65, roughness: 0.32 }),
      bolt: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.78, roughness: 0.22 }),
      deck: new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.25, roughness: 0.72 }),
      deckConc: new THREE.MeshStandardMaterial({ color: 0xb8c0cc, roughness: 0.84 }),
      stairStep: new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.35, roughness: 0.55 }),
      nosing: new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.45 }),
      tactile: new THREE.MeshStandardMaterial({ color: 0xeab308, roughness: 0.65 }),
      rampDeck: new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.72 }),
      rampLanding: new THREE.MeshStandardMaterial({ color: 0x166534, roughness: 0.70 }),
      railPost: new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.72, roughness: 0.25 }),
      railPipe: new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.80, roughness: 0.18 }),
      oheScreen: new THREE.MeshStandardMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.35, side: THREE.DoubleSide }),
      footing: new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.86 }),
      pedestal: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.80 }),
      plinth: new THREE.MeshStandardMaterial({ color: 0xa8b5c4, roughness: 0.82 }),
      pcc: new THREE.MeshStandardMaterial({ color: 0xd6d3d1, roughness: 0.94 }),
      grout: new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.88 }),
      pile: new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.86 }),
      rccPier: new THREE.MeshStandardMaterial({ color: 0xd1d5db, roughness: 0.82 }),
      crashBarrier: new THREE.MeshStandardMaterial({ color: 0xfef08a, roughness: 0.72 }),
      roofMetal: new THREE.MeshStandardMaterial({ color: 0x0d9488, metalness: 0.35, roughness: 0.42, transparent: true, opacity: 0.86, side: THREE.DoubleSide }),
      roofPoly: new THREE.MeshStandardMaterial({ color: 0x38bdf8, metalness: 0.12, roughness: 0.22, transparent: true, opacity: 0.56, side: THREE.DoubleSide }),
      glass: new THREE.MeshStandardMaterial({ color: 0x7dd3fc, metalness: 0.18, roughness: 0.15, transparent: true, opacity: 0.38, side: THREE.DoubleSide }),
      escChassis: new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.55, roughness: 0.38 }),
      escTrim: new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.50, roughness: 0.35 }),
      escStep: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.65, roughness: 0.35 }),
      escHandrail: new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.15, roughness: 0.25 }),
      liftCar: new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.45, roughness: 0.32 }),
      liftLight: new THREE.MeshBasicMaterial({ color: 0xfef9c3 }),
      liftDoor: new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.75, roughness: 0.22 }),
      hoardFrame: new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.5, roughness: 0.4 }),
      hoardFace: new THREE.MeshStandardMaterial({ color: 0xfef08a, roughness: 0.45 }),
      road: new THREE.MeshStandardMaterial({ color: 0x27303f, roughness: 0.92, transparent: true, opacity: 1.0 }),
      ground: new THREE.MeshStandardMaterial({ color: 0xdbe4ee, roughness: 0.95, transparent: true, opacity: 0.95 }),
      footpath: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.86, transparent: true, opacity: 1.0 }),
      kerb: new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.80 }),
      median: new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.82 }),
      medianGrass: new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.92 }),
      ballast: new THREE.MeshStandardMaterial({ color: 0x78716c, roughness: 0.95 }),
      railSteel: new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.80, roughness: 0.28 }),
    };
    V.mats = mats;

    // Parse real foundation dimensions from backend analysis!
    const ftgs = analysis.footings || [];
    const ftgMain = ftgs.find((f) => f.mark === "PC1" || f.mark === "F1" || f.mark === "RF1") || { L_m: 1.9, B_m: 1.9, D_m: 0.45, n_piles_per_cap: 4 };
    const ftgMid = ftgs.find((f) => f.mark === "PC3" || f.mark === "F3" || f.mark === "RF2") || ftgMain;
    const ftgSt = ftgs.find((f) => f.mark === "F4") || { L_m: 1.45, B_m: 1.45, D_m: 0.35 };
    const pedMain = (cfg.ped_main_mm || 650) / 1000.0;
    const pedStair = (cfg.ped_stair_mm || 550) / 1000.0;
    const bp1Sz = (geo.bp1_size_mm || 500) / 1000.0;
    const bp1Thk = (geo.bp1_thk_mm || 25) / 1000.0;
    const pileDiaM = (cfg.pile_dia_mm || 750) / 1000.0;
    const pileLenVis = clamp((cfg.pile_len_m || 14.0) * 0.55, 4.5, 9.5);
    const colW = Math.max(0.18, ((sdims.col && sdims.col.b_mm) || 250) / 1000.0);

    // Support X stations (0, L_land, ..., L_main-L_land, L_main)
    const supXs = [0, L_land];
    let acc = L_land;
    for (let i = 0; i < spans.length; i++) {
      acc += spans[i];
      supXs.push(acc);
    }
    supXs.push(acc + L_land);

    const colTopY = isTruss ? (H_clr + H_tr) : H_clr;

    // Track overall footprint for dynamic ground/road sizing!
    let footMinX = xOff - 8;
    let footMaxX = xOff + L_main + 8;
    let footMaxZ = hB + 14;

    // -----------------------------------------------------------------------
    // 1. PORTAL COLUMNS / SINGLE MEDIAN T-PIER / RCC PIERS + FOUNDATIONS + PLINTH BEAMS
    // -----------------------------------------------------------------------
    supXs.forEach((sx, sIdx) => {
      const xC = xOff + sx;
      const isMid = sIdx > 1 && sIdx < supXs.length - 2;
      const df = isMid ? (cfg.df_mid_m || 2.0) : (cfg.df_main_m || 2.0);
      const fm = isMid ? ftgMid : ftgMain;
      const nP = fm.n_piles_per_cap || 4;

      if (isMid && supType === "single_median_pier") {
        // Single Central Hammerhead T-Pier at Z = 0 + Cantilever Cap Arms + Knee Braces!
        const shaftW = Math.max(0.55, colW * 2.1);
        addRectMember(gStruct, [xC, 0.32, 0], [xC, H_clr - 0.55, 0], shaftW, shaftW, mats.steelCol, true);
        // Tapered Hammerhead Cross Cap Beam supporting both chords at ±hB
        addBox(gStruct, xC, H_clr - 0.30, 0, shaftW * 1.05, 0.58, B + 0.55, mats.steelMain, true, true);
        // Diagonal knee struts from shaft up to outer chords
        [-hB, hB].forEach((zPos) => {
          addRectMember(gStruct, [xC, H_clr - 1.9, 0], [xC + zPos * tanSk, H_clr - 0.25, zPos], 0.16, 0.16, mats.brace, true);
        });
        addBasePlateDetail(gFound, xC, 0.30, 0, Math.max(0.75, bp1Sz * 1.3), bp1Thk + 0.01, shaftW, mats.steelCol, mats.plate, mats.grout, mats.bolt);
        addSingleFoundation(gFound, xC, 0, df, Math.max(2.4, fm.L_m), Math.max(2.4, fm.B_m), Math.max(0.55, fm.D_m), Math.max(0.85, pedMain * 1.2), isPile, nP, pileDiaM, pileLenVis, mats);
        // IRC:6 Cl. 222 Rigid RCC Crash Barrier Jacket (1.8m high) around median pier!
        if (cfg.pier_crash_protected !== false && !isRailOHE) {
          addBox(gFound, xC, 0.90, 0, shaftW + 0.72, 1.80, shaftW + 1.20, mats.crashBarrier, true, true);
          addBox(gFound, xC, 0.22, 0, shaftW + 0.92, 0.44, shaftW + 1.50, mats.median, true, true);
        }
        return;
      }

      if (supType === "rcc_pier") {
        // Architectural Circular RCC Piers (Ø650mm) + RCC Pier Cap Beam + Elastomeric Bearings!
        const pRad = Math.max(0.32, pedMain * 0.48);
        [-hB, hB].forEach((zPos) => {
          const xSk = xC + zPos * tanSk;
          addCyl(gStruct, [xSk, 0.0, zPos], [xSk, H_clr - 0.65, zPos], pRad, mats.rccPier, 16, true);
          // Elastomeric bearing pad
          addBox(gStruct, xSk, H_clr - 0.10, zPos, 0.45, 0.14, 0.45, mats.plate, false, true);
          if (!isRaft) {
            addSingleFoundation(gFound, xSk, zPos, df, fm.L_m, fm.B_m, fm.D_m, pRad * 2.1, isPile, nP, pileDiaM, pileLenVis, mats);
          }
        });
        // Transverse RCC Pier Cap Beam connecting both circular columns
        addRectMember(gStruct, [xC - (hB + 0.45) * tanSk, H_clr - 0.42, -(hB + 0.45)], [xC + (hB + 0.45) * tanSk, H_clr - 0.42, hB + 0.45], 0.75, 0.56, mats.rccPier, true);
        if (isMid && cfg.pier_crash_protected !== false && !isRailOHE) {
          addBox(gFound, xC, 0.85, 0, 1.15, 1.70, B + 1.4, mats.crashBarrier, true, true);
        }
      } else {
        // Twin-Column X-Braced Steel Portal (Standard GMDA / NHAI)
        [-hB, hB].forEach((zPos) => {
          const xSk = xC + zPos * tanSk;
          addMember(gStruct, [xSk, 0.35, zPos], [xSk, colTopY, zPos], sdims.col, mats.steelCol, 0.18);
          addBasePlateDetail(gFound, xSk, 0.30, zPos, bp1Sz, bp1Thk, colW, mats.steelCol, mats.plate, mats.grout, mats.bolt);
          if (!isRaft) {
            addSingleFoundation(gFound, xSk, zPos, df, fm.L_m, fm.B_m, fm.D_m, pedMain, isPile, nP, pileDiaM, pileLenVis, mats);
          } else {
            // Pedestal sitting on combined raft below
            addBox(gFound, xSk, -df * 0.5 + 0.15, zPos, pedMain, df + 0.30, pedMain, mats.pedestal, true, true);
          }
        });
        // Transverse Portal X-Bracing (3 bays) + Horizontal Struts
        for (let b = 0; b < 3; b++) {
          const y0 = 0.45 + (b * (H_clr - 0.55)) / 3;
          const y1 = 0.45 + ((b + 1) * (H_clr - 0.55)) / 3;
          const xL = xC - hB * tanSk;
          const xR = xC + hB * tanSk;
          addMember(gStruct, [xL, y0, -hB], [xR, y1, hB], sdims.bracing, mats.brace, 0.09);
          addMember(gStruct, [xR, y0, hB], [xL, y1, -hB], sdims.bracing, mats.brace, 0.09);
          if (b > 0) addMember(gStruct, [xL, y0, -hB], [xR, y0, hB], sdims.bracing, mats.brace, 0.09);
        }
        // IRC:6 Cl. 222 Median Pier Concrete Crash Jacket (1.8m)
        if (isMid && cfg.pier_crash_protected !== false && !isRailOHE) {
          addBox(gFound, xC, 0.90, 0, colW + 0.65, 1.80, B + 1.15, mats.crashBarrier, true, true);
        }
      }

      // Transverse Plinth Beam (PB1: 230x450mm) tying the two pedestals at ground level!
      const pbB = (cfg.plinth_b_mm || 230) / 1000.0;
      const pbD = (cfg.plinth_d_mm || 450) / 1000.0;
      addRectMember(gFound, [xC - hB * tanSk, -0.18, -hB], [xC + hB * tanSk, -0.18, hB], pbB, pbD, mats.plinth, false);
    });

    // Combined Raft Slabs (if foundation_type === "raft") + Longitudinal End-Bay Portal Bracing & Plinth Beams
    [
      [supXs[0], supXs[1]],
      [supXs[supXs.length - 2], supXs[supXs.length - 1]],
    ].forEach(([sa, sb]) => {
      const xa = xOff + sa;
      const xb = xOff + sb;
      if (isRaft) {
        const df = cfg.df_main_m || 2.0;
        addBox(gFound, 0.5 * (xa + xb), -df - 0.28, 0, Math.abs(xb - xa) + 2.2, 0.55, B + 2.2, mats.footing, true, true);
        addBox(gFound, 0.5 * (xa + xb), -df - 0.60, 0, Math.abs(xb - xa) + 2.4, 0.10, B + 2.4, mats.pcc, false, true);
      }
      // Longitudinal Plinth Beams + Longitudinal Portal Bracing in end tower bays!
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        addBox(gFound, 0.5 * (xa + xb) + dz, -0.18, zPos, Math.abs(xb - xa), 0.45, 0.23, mats.plinth, false, true);
        if (supType !== "rcc_pier") {
          for (let b = 0; b < 2; b++) {
            const y0 = 0.45 + (b * (H_clr - 0.55)) / 2;
            const y1 = 0.45 + ((b + 1) * (H_clr - 0.55)) / 2;
            addMember(gStruct, [xa + dz, y0, zPos], [xb + dz, y1, zPos], sdims.bracing, mats.brace, 0.085);
            addMember(gStruct, [xb + dz, y0, zPos], [xa + dz, y1, zPos], sdims.bracing, mats.brace, 0.085);
            if (b > 0) addMember(gStruct, [xa + dz, y0, zPos], [xb + dz, y0, zPos], sdims.bracing, mats.brace, 0.085);
          }
        }
      });
    });
    if (isRaft && supXs.length > 4) {
      for (let si = 2; si < supXs.length - 2; si++) {
        const xm = xOff + supXs[si];
        const df = cfg.df_mid_m || 2.0;
        addBox(gFound, xm, -df - 0.28, 0, 2.6, 0.55, B + 2.0, mats.footing, true, true);
        addBox(gFound, xm, -df - 0.60, 0, 2.8, 0.10, B + 2.2, mats.pcc, false, true);
      }
    }

    // -----------------------------------------------------------------------
    // 2. TRUE SKEWED WALKWAY DECK SLAB + LONGITUDINAL FLOOR STRINGERS + CROSS BEAMS
    // -----------------------------------------------------------------------
    const deckMat = (String(cfg.deck_type || "").includes("composite") || ftype === "psc_rcc_girder") ? mats.deckConc : mats.deck;
    addSkewSlab(gStruct, xOff, xOff + L_main, H_clr, 0.14, -hB, hB, tanSk, deckMat, true, true);
    // 3 Longitudinal floor stringers under walkway deck
    [-0.55, 0.0, 0.55].forEach((frac) => {
      const zs = frac * hB;
      addRectMember(gStruct, [xOff + zs * tanSk, H_clr - 0.19, zs], [xOff + L_main + zs * tanSk, H_clr - 0.19, zs], 0.10, 0.14, mats.steelMain, false);
    });

    // Build panel X stations aligned EXACTLY to every support station!
    const xPanels = [];
    for (let si = 0; si < supXs.length - 1; si++) {
      const xa = xOff + supXs[si];
      const xb = xOff + supXs[si + 1];
      const isLandBay = si === 0 || si === supXs.length - 2;
      const nDiv = isLandBay ? 1 : Math.max(4, Math.round((xb - xa) / Math.max(1.8, cfg.panel_spacing_m || 2.2)));
      for (let k = 0; k < nDiv; k++) {
        xPanels.push({ x: xa + ((xb - xa) * k) / nDiv, isLandBay, isSup: k === 0 });
      }
    }
    xPanels.push({ x: xOff + L_main, isLandBay: true, isSup: true });

    // Transverse floor cross-beams + Bottom Plan Wind Bracing
    for (let k = 0; k < xPanels.length; k++) {
      const xk = xPanels[k].x;
      addRectMember(gStruct, [xk - hB * tanSk, H_clr - 0.16, -hB], [xk + hB * tanSk, H_clr - 0.16, hB], 0.14, 0.18, mats.steelMain, true);
      if (k < xPanels.length - 1) {
        const xnx = xPanels[k + 1].x;
        if (k % 2 === 0) addRectMember(gStruct, [xk - hB * tanSk, H_clr - 0.18, -hB], [xnx + hB * tanSk, H_clr - 0.18, hB], 0.075, 0.075, mats.brace, false);
        else addRectMember(gStruct, [xk + hB * tanSk, H_clr - 0.18, hB], [xnx - hB * tanSk, H_clr - 0.18, -hB], 0.075, 0.075, mats.brace, false);
      }
    }

    // -----------------------------------------------------------------------
    // 3. SUPERSTRUCTURE TYPE-SPECIFIC 3D FRAMING (ALL 9 TYPES!)
    // -----------------------------------------------------------------------
    let canopySpringY = H_clr + H_tr;
    let canopySupportY = H_clr + H_tr;

    if (ftype === "bowstring_arch") {
      // Twin Rectangular Tie Girders + Smooth 20-Segment Parabolic Arch Ribs + Vertical CHS Hangers + Overhead K-Bracing!
      const tieH = 0.42;
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        addRectMember(gStruct, [xOff + dz, H_clr + 0.05, zPos], [xOff + L_main + dz, H_clr + 0.05, zPos], 0.24, tieH, mats.steelMain, true);
      });
      for (let si = 1; si < supXs.length - 2; si++) {
        const xa = xOff + supXs[si];
        const xb = xOff + supXs[si + 1];
        const segN = 20;
        for (let k = 0; k < segN; k++) {
          const u0 = k / segN;
          const u1 = (k + 1) / segN;
          const x0 = xa + u0 * (xb - xa);
          const x1 = xa + u1 * (xb - xa);
          const y0 = H_clr + 4 * archRise * u0 * (1 - u0);
          const y1 = H_clr + 4 * archRise * u1 * (1 - u1);
          [-hB, hB].forEach((zPos) => {
            const dz = zPos * tanSk;
            addRectMember(gStruct, [x0 + dz, y0, zPos], [x1 + dz, y1, zPos], 0.26, 0.34, mats.steelCol, true);
            // Vertical CHS hangers every 2nd segment
            if (k > 0 && k % 2 === 0) {
              addCyl(gStruct, [x0 + dz, H_clr + 0.15, zPos], [x0 + dz, y0 - 0.10, zPos], 0.055, mats.steelWeb, 10, true);
              // Hanger anchor gusset plates at tie & arch
              addBox(gStruct, x0 + dz, H_clr + 0.32, zPos, 0.24, 0.24, 0.08, mats.plate, false, false);
            }
          });
          // Overhead Portal K-Bracing Struts between Twin Arch Ribs where headroom >= 2.8m!
          if (k > 0 && k % 2 === 0 && y0 > H_clr + 2.8) {
            addRectMember(gStruct, [x0 - hB * tanSk, y0, -hB], [x0 + hB * tanSk, y0, hB], 0.14, 0.14, mats.brace, true);
            const uNext = Math.min(1, (k + 2) / segN);
            const x2 = xa + uNext * (xb - xa);
            const y2 = H_clr + 4 * archRise * uNext * (1 - uNext);
            if (y2 > H_clr + 2.8) {
              const xm = 0.5 * (x0 + x2);
              const ym = 0.5 * (y0 + y2);
              addRectMember(gStruct, [x0 - hB * tanSk, y0, -hB], [xm, ym, 0], 0.09, 0.09, mats.brace, false);
              addRectMember(gStruct, [x0 + hB * tanSk, y0, hB], [xm, ym, 0], 0.09, 0.09, mats.brace, false);
              addRectMember(gStruct, [xm, ym, 0], [x2 - hB * tanSk, y2, -hB], 0.09, 0.09, mats.brace, false);
              addRectMember(gStruct, [xm, ym, 0], [x2 + hB * tanSk, y2, hB], 0.09, 0.09, mats.brace, false);
            }
          }
        }
      }
      canopySpringY = H_clr + 2.95;
      canopySupportY = H_clr + 0.20;
    } else if (ftype === "cable_stayed") {
      // Edge Stiffening Box Girders + Architectural Twin H-Frame Pylons + Full-Span Symmetric Fan Stay Cables!
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        addRectMember(gStruct, [xOff + dz, H_clr + 0.05, zPos], [xOff + L_main + dz, H_clr + 0.05, zPos], 0.24, 0.44, mats.steelMain, true);
      });
      const pIdxs = supXs.length > 4 ? supXs.slice(2, -2) : [supXs[1], supXs[supXs.length - 2]];
      const maxSpan = Math.max(...spans);
      pIdxs.forEach((pxRaw) => {
        const px = xOff + pxRaw;
        // Twin tapered steel/concrete pylon legs + architectural crown cap
        [-hB - 0.15, hB + 0.15].forEach((zPos) => {
          const dz = zPos * tanSk;
          addRectMember(gStruct, [px + dz, H_clr, zPos], [px + dz, H_clr + pylonH, zPos], 0.42, 0.48, mats.steelCol, true);
          addBox(gStruct, px + dz, H_clr + pylonH + 0.25, zPos, 0.56, 0.35, 0.60, mats.plate, true, false);
        });
        // 3 Horizontal Pylon Cross-Struts + Upper X-bracing
        [0.42, 0.72, 0.94].forEach((fr) => {
          const yc = H_clr + pylonH * fr;
          addRectMember(gStruct, [px - (hB + 0.15) * tanSk, yc, -(hB + 0.15)], [px + (hB + 0.15) * tanSk, yc, hB + 0.15], 0.30, 0.36, mats.steelMain, true);
        });
        // Symmetric Fan Stay Cables covering FULL span reach (7 pairs per side of pylon)!
        const nStays = 7;
        const reach = pIdxs.length === 1 ? maxSpan * 0.94 : maxSpan * 0.46;
        for (let st = 1; st <= nStays; st++) {
          const frac = st / nStays;
          const pyAnchor = H_clr + pylonH * (0.44 + 0.48 * frac);
          [-1, 1].forEach((sgn) => {
            const tx = px + sgn * reach * frac;
            if (tx >= xOff + L_land * 0.6 && tx <= xOff + L_main - L_land * 0.6) {
              [-hB, hB].forEach((zPos) => {
                const dz = zPos * tanSk;
                addCyl(gStruct, [px + dz, pyAnchor, zPos], [tx + dz, H_clr + 0.18, zPos], 0.036, mats.stay, 8, false);
                // Deck stay anchor trumpet sleeve
                addCyl(gStruct, [tx + dz, H_clr + 0.12, zPos], [tx + dz - sgn * 0.35, H_clr + 0.42, zPos], 0.07, mats.plate, 8, false);
              });
            }
          });
        }
      });
      canopySpringY = H_clr + 2.95;
      canopySupportY = H_clr + 0.20;
    } else if (ftype === "plate_girder" || ftype === "composite_deck") {
      // True Built-Up Welded Steel I-Girders (Top Flange + Recessed Web + Bottom Flange + Vertical Web Stiffeners!)
      const gH = clamp(H_tr * 0.45, 0.95, 1.35);
      const flW = 0.32;
      const flT = 0.045;
      const webT = 0.04;
      const yG = ftype === "composite_deck" ? (H_clr - gH * 0.5 - 0.14) : (H_clr + gH * 0.30);
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        // Top Flange, Bottom Flange, Web
        addBox(gStruct, dz, yG + gH * 0.5 - flT * 0.5, zPos, L_main, flT, flW, mats.steelMain, true, true);
        addBox(gStruct, dz, yG - gH * 0.5 + flT * 0.5, zPos, L_main, flT, flW, mats.steelMain, true, true);
        addBox(gStruct, dz, yG, zPos, L_main, gH - 2 * flT, webT, mats.steelGirderWeb, true, true);
        // Vertical Bearing & Intermediate Web Stiffeners at EVERY panel!
        xPanels.forEach((xp) => {
          addBox(gStruct, xp.x + dz, yG, zPos, 0.04, gH - 2 * flT, flW * 0.92, mats.steelWeb, false, true);
        });
      });
      canopySpringY = H_clr + Math.max(2.75, H_tr);
      canopySupportY = yG + gH * 0.5;
    } else if (ftype === "steel_box") {
      // Sleek Trapezoidal Closed Steel Box Spine underneath deck + cantilevered cross-ribs!
      const boxH = 0.95;
      const topW = B * 0.78;
      const botW = B * 0.50;
      const shape = new THREE.Shape();
      shape.moveTo(-botW * 0.5, -boxH);
      shape.lineTo(botW * 0.5, -boxH);
      shape.lineTo(topW * 0.5, 0);
      shape.lineTo(-topW * 0.5, 0);
      shape.closePath();
      const boxGeom = new THREE.ExtrudeGeometry(shape, { depth: L_main, bevelEnabled: false });
      boxGeom.rotateY(Math.PI / 2);
      const boxMesh = new THREE.Mesh(boxGeom, mats.steelMain);
      boxMesh.position.set(xOff, H_clr - 0.14, 0);
      boxMesh.castShadow = true;
      boxMesh.receiveShadow = true;
      gStruct.add(boxMesh);
      // Edge fascia beams & sleek cantilevered steel deck ribs at every panel!
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        addRectMember(gStruct, [xOff + dz, H_clr - 0.08, zPos], [xOff + L_main + dz, H_clr - 0.08, zPos], 0.16, 0.22, mats.steelWeb, true);
      });
      xPanels.forEach((xp) => {
        addRectMember(gStruct, [xp.x - hB * tanSk, H_clr - 0.16, -hB], [xp.x + hB * tanSk, H_clr - 0.16, hB], 0.14, 0.24, mats.steelCol, false);
      });
      canopySpringY = H_clr + Math.max(2.75, H_tr);
      canopySupportY = H_clr;
    } else if (ftype === "psc_rcc_girder") {
      // Precast PSC / RCC Concrete U-Girder (Monolithic trough walls + bottom soffit slab + solid end diaphragms!)
      const wallH = 1.25;
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        addBox(gStruct, dz, H_clr + wallH * 0.38, zPos, L_main, wallH, 0.28, mats.rccPier, true, true);
        // Chamfered architectural concrete coping cap
        addBox(gStruct, dz, H_clr + wallH * 0.38 + wallH * 0.5 + 0.05, zPos, L_main, 0.10, 0.36, mats.pedestal, false, true);
      });
      addSkewSlab(gStruct, xOff, xOff + L_main, H_clr - 0.14, 0.26, -hB, hB, tanSk, mats.rccPier, true, true);
      canopySpringY = H_clr + Math.max(2.80, H_tr);
      canopySupportY = H_clr + wallH * 0.38 + wallH * 0.5;
    } else {
      // Warren / Pratt / Howe Tubular Steel Truss (EXACT section sizes + UNOBSTRUCTED end landing entry bays!)
      const nP = xPanels.length - 1;
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        addMember(gStruct, [xOff + dz, H_clr, zPos], [xOff + L_main + dz, H_clr, zPos], sdims.chord, mats.steelMain, 0.15);
        addMember(gStruct, [xOff + dz, H_clr + H_tr, zPos], [xOff + L_main + dz, H_clr + H_tr, zPos], sdims.chord, mats.steelMain, 0.15);
        for (let k = 0; k <= nP; k++) {
          const xk = xPanels[k].x + dz;
          addMember(gStruct, [xk, H_clr, zPos], [xk, H_clr + H_tr, zPos], sdims.web, mats.steelWeb, 0.12);
          // Field splice plates (SP1) near quarter & mid span
          if (k > 2 && k < nP - 2 && k % 4 === 0) {
            addBox(gStruct, xk, H_clr, zPos, 0.08, 0.34, 0.34, mats.plate, false, false);
            addBox(gStruct, xk, H_clr + H_tr, zPos, 0.08, 0.34, 0.34, mats.plate, false, false);
          }
          // Diagonals ONLY in main spans (NEVER obstructing end landing bays k=0 and k=nP-1 where pedestrians enter!)
          if (k > 0 && k < nP - 1) {
            const xnx = xPanels[k + 1].x + dz;
            const goUp = ftype === "pratt_truss" ? k >= nP / 2 : ftype === "howe_truss" ? k < nP / 2 : k % 2 === 0;
            if (goUp) addMember(gStruct, [xk, H_clr, zPos], [xnx, H_clr + H_tr, zPos], sdims.web, mats.steelWeb, 0.12);
            else addMember(gStruct, [xk, H_clr + H_tr, zPos], [xnx, H_clr, zPos], sdims.web, mats.steelWeb, 0.12);
          }
        }
      });
      // Top Transverse Struts + Top Plan Wind Bracing
      for (let k = 0; k <= nP; k++) {
        const xk = xPanels[k].x;
        addMember(gStruct, [xk - hB * tanSk, H_clr + H_tr, -hB], [xk + hB * tanSk, H_clr + H_tr, hB], sdims.web, mats.steelWeb, 0.11);
        if (k < nP) {
          const xnx = xPanels[k + 1].x;
          if (k % 2 === 0) addMember(gStruct, [xk - hB * tanSk, H_clr + H_tr, -hB], [xnx + hB * tanSk, H_clr + H_tr, hB], sdims.bracing, mats.brace, 0.08);
          else addMember(gStruct, [xk + hB * tanSk, H_clr + H_tr, hB], [xnx - hB * tanSk, H_clr + H_tr, -hB], sdims.bracing, mats.brace, 0.08);
        }
      }
      canopySpringY = H_clr + H_tr;
      canopySupportY = H_clr + H_tr;
    }

    // -----------------------------------------------------------------------
    // 4. CONTINUOUS PEDESTRIAN SAFETY RAILINGS (+ 2.1m RDSO 25kV OHE SCREEN)
    //    Runs along Main Span(s) only (leaves End Landing Bays open for access wings!)
    // -----------------------------------------------------------------------
    const mainX0 = xOff + L_land;
    const mainX1 = xOff + L_main - L_land;
    [-hB + 0.06, hB - 0.06].forEach((zPos) => {
      const dz = zPos * tanSk;
      addRailingRun(
        gRail,
        [mainX0 + dz, H_clr, zPos],
        [mainX1 + dz, H_clr, zPos],
        mats.railPost,
        mats.railPipe,
        { height: 1.20, postSpc: 2.0, balSpc: 0.42, oheScreen: isRailOHE, matScreen: mats.oheScreen }
      );
    });

    // -----------------------------------------------------------------------
    // 5. TRUE CURVED / PITCHED CANOPY ROOF + ARCH RAFTERS + PURLINS + STANCHIONS
    // -----------------------------------------------------------------------
    if (roofType !== "open" && ftype !== "bowstring_arch" && ftype !== "cable_stayed") {
      addMainCanopy(gCanopy, xOff, xOff + L_main, canopySpringY, B, roofRise, tanSk, roofType, Math.max(10, xPanels.length - 1), canopySupportY, mats);
    }

    // -----------------------------------------------------------------------
    // 6. ADVERTISEMENT HOARDING PANELS (Framed with Brackets — IS:875 Wind Area!)
    // -----------------------------------------------------------------------
    if (cfg.has_hoarding) {
      const hHt = cfg.hoarding_height_m || 1.6;
      const hLen = Math.max(8.0, (mainX1 - mainX0) * 0.84);
      const hY = H_clr + Math.min(H_tr * 0.58, 1.85);
      [-1, 1].forEach((sgn) => {
        const zH = sgn * (hB + 0.24);
        const dz = zH * tanSk;
        addBox(gHoard, dz, hY, zH, hLen + 0.20, hHt + 0.16, 0.08, mats.hoardFrame, true, false);
        addBox(gHoard, dz, hY, zH + sgn * 0.03, hLen - 0.12, hHt - 0.12, 0.05, mats.hoardFace, false, false);
        // Steel mounting brackets back to truss/girder
        for (let b = -3; b <= 3; b++) {
          const bx = dz + (hLen * 0.44 * b) / 3;
          addBox(gHoard, bx, hY, sgn * (hB + 0.11), 0.08, 0.08, 0.22, mats.hoardFrame, false, false);
        }
      });
    }

    // -----------------------------------------------------------------------
    // 7. CLASH-FREE UNIVERSAL ACCESS: STAIRS, ESCALATORS, RAMPS, GLASS LIFTS & L-SKYWALK
    // -----------------------------------------------------------------------
    const nStairs = cfg.n_stairs || 0;
    const nEsc = cfg.n_escalators || 0;
    const nRamps = cfg.n_ramps || 0;
    const nLifts = cfg.n_lifts || 0;
    const stW = cfg.stair_width_m || 2.2;
    const riserM = (cfg.stair_riser_mm || 150) / 1000.0;
    const treadM = (cfg.stair_tread_mm || 300) / 1000.0;
    const rampW = cfg.ramp_width_m || 1.8;
    const rampGrad = cfg.ramp_gradient || 15;
    const dfStair = cfg.df_stair_m || 2.0;

    const endDefs = [
      { idx: 0, xOuter: xOff, xInner: xOff + L_land, xCtr: xOff + L_land * 0.5, eSgn: -1 },
      { idx: 1, xOuter: xOff + L_main, xInner: xOff + L_main - L_land, xCtr: xOff + L_main - L_land * 0.5, eSgn: 1 },
    ];

    endDefs.forEach((ep) => {
      // Determine occupied Z wings (+1 / -1) per layout_plan
      let wings = [1];
      if (layout === "H_plan" || layout === "inline_split") wings = [-1, 1];
      else if (layout === "Z_plan") wings = [ep.eSgn];
      else if (layout === "U_plan") wings = nEsc > 0 ? [-1, 1] : [1];
      else if (layout === "L_skywalk") wings = [1]; // -1 reserved for Left L-Skywalk arm!

      const wingOpen = { "-1": false, "1": false };
      let endWingOuterX = ep.xOuter;

      wings.forEach((wd) => {
        const wantStair = nStairs > 0 && (layout === "inline_split" ? wd > 0 : layout === "U_plan" ? wd > 0 : true);
        const wantEsc = nEsc > 0 && (layout === "inline_split" ? wd < 0 : layout === "U_plan" ? wd < 0 : true);
        if (!wantStair && !wantEsc) return;
        wingOpen[String(wd)] = true;

        const zEdge = wd * hB;
        const skOff = zEdge * tanSk;

        if (wantStair && wantEsc) {
          // Side-by-Side Staircase + Escalator on a wide shared Landing Platform Extension (ZERO clash!)
          const escW = 1.50;
          const xEsc = ep.xInner + ep.eSgn * (escW * 0.5 + 0.35) + skOff;
          const xSt = xEsc + ep.eSgn * (escW * 0.5 + stW * 0.5 + 0.35);
          // Extend landing platform cleanly outward to cover stair + escalator width!
          const extX0 = Math.min(ep.xOuter + skOff, xSt - stW * 0.5 - 0.15);
          const extX1 = Math.max(ep.xInner + skOff, xSt + stW * 0.5 + 0.15);
          const extW = Math.abs(extX1 - extX0);
          const extCx = 0.5 * (extX0 + extX1);
          if (extW > L_land + 0.1) {
            addBox(gAccess, extCx, H_clr - 0.08, wd * (hB * 0.5), extW, 0.16, hB + 0.1, mats.deck, true, true);
            const farX = ep.eSgn < 0 ? extX0 + 0.12 : extX1 - 0.12;
            addRectMember(gAccess, [farX, 0.30, zEdge], [farX, H_clr - 0.1, zEdge], 0.20, 0.20, mats.steelCol, true);
            addBasePlateDetail(gFound, farX, 0.30, zEdge, 0.45, 0.02, 0.20, mats.steelCol, mats.plate, mats.grout, mats.bolt);
            addSingleFoundation(gFound, farX, zEdge, dfStair, ftgSt.L_m, ftgSt.B_m, ftgSt.D_m, pedStair, false, 0, 0.75, 0, mats);
          }
          const r1 = buildEscalator(gAccess, gCanopy, gFound, { cx: xEsc, zStart: zEdge, wd, H_clr, roofType }, mats);
          const r2 = buildStaircase(gAccess, gRail, gCanopy, gFound, {
            cx: xSt, zStart: zEdge, wd, H_clr, stW, riserM, treadM,
            foldedU: false, foldDirX: ep.eSgn, roofType, dfStair, pedStair,
            ftgStair: { L: ftgSt.L_m, B: ftgSt.B_m, D: ftgSt.D_m },
          }, mats);
          footMaxZ = Math.max(footMaxZ, r1.maxZAbs, r2.maxZAbs);
          footMinX = Math.min(footMinX, r1.minX, r2.minX);
          footMaxX = Math.max(footMaxX, r1.maxX, r2.maxX);
          endWingOuterX = ep.eSgn < 0 ? Math.min(endWingOuterX, r1.minX, r2.minX) : Math.max(endWingOuterX, r1.maxX, r2.maxX);
        } else if (wantStair) {
          const xSt = ep.xCtr + skOff;
          const r = buildStaircase(gAccess, gRail, gCanopy, gFound, {
            cx: xSt, zStart: zEdge, wd, H_clr, stW, riserM, treadM,
            foldedU: layout === "U_plan", foldDirX: ep.eSgn, roofType, dfStair, pedStair,
            ftgStair: { L: ftgSt.L_m, B: ftgSt.B_m, D: ftgSt.D_m },
          }, mats);
          footMaxZ = Math.max(footMaxZ, r.maxZAbs);
          footMinX = Math.min(footMinX, r.minX);
          footMaxX = Math.max(footMaxX, r.maxX);
          endWingOuterX = ep.eSgn < 0 ? Math.min(endWingOuterX, r.minX) : Math.max(endWingOuterX, r.maxX);
        } else if (wantEsc) {
          const xEsc = ep.xCtr + skOff;
          const r = buildEscalator(gAccess, gCanopy, gFound, { cx: xEsc, zStart: zEdge, wd, H_clr, roofType }, mats);
          footMaxZ = Math.max(footMaxZ, r.maxZAbs);
          footMinX = Math.min(footMinX, r.minX);
          footMaxX = Math.max(footMaxX, r.maxX);
          endWingOuterX = ep.eSgn < 0 ? Math.min(endWingOuterX, r.minX) : Math.max(endWingOuterX, r.maxX);
        }
      });

      // Accessible Folded Ramp (connected FLUSH to outer end face xOuter via clear lobby bridge so ZERO canopy brush even on Skew/U-Plan!)
      let endOuterHasRamp = false;
      if (nRamps > 0 && (ep.idx < nRamps || nRamps >= 2)) {
        endOuterHasRamp = true;
        const rWd = layout === "Z_plan" ? ep.eSgn : 1;
        const zEntry = rWd * Math.max(0.25, hB - rampW * 0.5);
        const xBridgeStart = ep.xOuter + zEntry * tanSk;
        const clearMargin = 0.72;
        const xClear = ep.eSgn < 0
          ? Math.min(xBridgeStart, endWingOuterX - clearMargin)
          : Math.max(xBridgeStart, endWingOuterX + clearMargin);
        const rr = buildAccessibleRamp(gAccess, gRail, gCanopy, gFound, {
          xConnect: xClear, xVestBridgeStart: xBridgeStart, eSgn: ep.eSgn, zEntry, wd: rWd, H_clr, rampW, rampGrad, roofType, dfStair, pedStair,
        }, mats);
        footMaxZ = Math.max(footMaxZ, rr.maxZAbs);
        footMinX = Math.min(footMinX, rr.minX);
        footMaxX = Math.max(footMaxX, rr.maxX);
      }

      // Clash-Free Panoramic Glass Lift Shaft!
      let endOuterHasLift = false;
      if (nLifts > 0 && (ep.idx < nLifts || nLifts >= 2)) {
        // Choose guaranteed clash-free slot:
        // 1) If -Z wing is free (not occupied by stairs/escalator/L-skywalk), mount flush on -Z side!
        // 2) Else if +Z wing is free, mount flush on +Z side!
        // 3) Else (H-plan / Inline-Split where BOTH ±Z wings have stairs/escalators), mount flush at outer end (xOuter + eSgn * 1.65)!
        const skyBlocksNegZ = layout === "L_skywalk" && ep.idx === 0;
        let rl;
        if (!wingOpen["-1"] && !skyBlocksNegZ) {
          wingOpen["-1"] = true;
          const lobbyL = 0.65;
          const lz = -(hB + lobbyL + 1.25);
          const lx = ep.xCtr + (-hB) * tanSk;
          rl = buildGlassLift(gAccess, gRail, gFound, { lx, lz, lobbyDirX: 0, lobbyDirZ: 1, lobbyLen: lobbyL, H_clr }, mats);
        } else if (!wingOpen["1"]) {
          wingOpen["1"] = true;
          const lobbyL = 0.65;
          const lz = hB + lobbyL + 1.25;
          const lx = ep.xCtr + hB * tanSk;
          rl = buildGlassLift(gAccess, gRail, gFound, { lx, lz, lobbyDirX: 0, lobbyDirZ: -1, lobbyLen: lobbyL, H_clr }, mats);
        } else {
          endOuterHasLift = true;
          const lobbyL = 0.70;
          const lz = endOuterHasRamp ? -hB * 0.75 : 0.0;
          const lx = ep.xOuter + lz * tanSk + ep.eSgn * (lobbyL + 1.25);
          rl = buildGlassLift(gAccess, gRail, gFound, { lx, lz, lobbyDirX: -ep.eSgn, lobbyDirZ: 0, lobbyLen: lobbyL, H_clr }, mats);
        }
        footMaxZ = Math.max(footMaxZ, rl.maxZAbs);
        footMinX = Math.min(footMinX, rl.minX);
        footMaxX = Math.max(footMaxX, rl.maxX);
      }

      // Close railings cleanly on any UNUSED side of the End Landing Bay!
      [-1, 1].forEach((wd) => {
        const skyHere = layout === "L_skywalk" && ep.idx === 0 && wd === -1;
        if (!wingOpen[String(wd)] && !skyHere) {
          const zR = wd * (hB - 0.06);
          const dz = zR * tanSk;
          addRailingRun(gRail, [ep.xOuter + dz, H_clr, zR], [ep.xInner + dz, H_clr, zR], mats.railPost, mats.railPipe, { height: 1.20 });
        }
      });
      if (!endOuterHasRamp && !endOuterHasLift) {
        addRailingRun(gRail, [ep.xOuter - hB * tanSk, H_clr, -hB + 0.06], [ep.xOuter + hB * tanSk, H_clr, hB - 0.06], mats.railPost, mats.railPipe, { height: 1.20 });
      }
    });

    // -----------------------------------------------------------------------
    // 8. FULL-FRAMED L-SKYWALK PERPENDICULAR ARM (Truss/Girders + Piers + Railings + Canopy!)
    // -----------------------------------------------------------------------
    if (layout === "L_skywalk" && (cfg.skywalk_arm_m || 0) > 2.0) {
      const armL = Math.min(38.0, cfg.skywalk_arm_m);
      const ax = xOff + Math.max(B, L_land) * 0.5 - hB * tanSk;
      const z0 = -hB;
      const z1 = -hB - armL;
      const nArmP = Math.max(6, Math.round(armL / 2.5));
      const dzA = armL / nArmP;
      // Deck slab + cross-beams
      addBox(gAccess, ax, H_clr - 0.07, 0.5 * (z0 + z1), B, 0.14, armL, deckMat, true, true);
      // Side Truss / Girders along Skywalk Arm
      [-hB, hB].forEach((ox) => {
        addMember(gAccess, [ax + ox, H_clr, z0], [ax + ox, H_clr, z1], sdims.chord, mats.steelMain, 0.15);
        addMember(gAccess, [ax + ox, H_clr + H_tr, z0], [ax + ox, H_clr + H_tr, z1], sdims.chord, mats.steelMain, 0.15);
        for (let k = 0; k <= nArmP; k++) {
          const zk = z0 - k * dzA;
          addMember(gAccess, [ax + ox, H_clr, zk], [ax + ox, H_clr + H_tr, zk], sdims.web, mats.steelWeb, 0.11);
          if (k < nArmP) {
            const znx = z0 - (k + 1) * dzA;
            if (k % 2 === 0) addMember(gAccess, [ax + ox, H_clr, zk], [ax + ox, H_clr + H_tr, znx], sdims.web, mats.steelWeb, 0.10);
            else addMember(gAccess, [ax + ox, H_clr + H_tr, zk], [ax + ox, H_clr, znx], sdims.web, mats.steelWeb, 0.10);
          }
        }
        addRailingRun(gRail, [ax + ox * 0.94, H_clr, z0], [ax + ox * 0.94, H_clr, z1], mats.railPost, mats.railPipe, { height: 1.20 });
      });
      // Top cross struts + intermediate & end support portals (with footings & bracing!)
      for (let k = 1; k <= nArmP; k++) {
        const zk = z0 - k * dzA;
        addMember(gAccess, [ax - hB, H_clr + H_tr, zk], [ax + hB, H_clr + H_tr, zk], sdims.web, mats.steelWeb, 0.10);
        if (k === nArmP || (nArmP >= 6 && k === Math.round(nArmP / 2))) {
          [-hB, hB].forEach((ox) => {
            addMember(gAccess, [ax + ox, 0.35, zk], [ax + ox, H_clr + H_tr, zk], sdims.col, mats.steelCol, 0.18);
            addBasePlateDetail(gFound, ax + ox, 0.30, zk, bp1Sz, bp1Thk, colW, mats.steelCol, mats.plate, mats.grout, mats.bolt);
            addSingleFoundation(gFound, ax + ox, zk, cfg.df_main_m || 2.0, ftgMain.L_m, ftgMain.B_m, ftgMain.D_m, pedMain, isPile, 4, pileDiaM, pileLenVis, mats);
          });
          addMember(gAccess, [ax - hB, 0.45, zk], [ax + hB, H_clr - 0.2, zk], sdims.bracing, mats.brace, 0.085);
          addMember(gAccess, [ax + hB, 0.45, zk], [ax - hB, H_clr - 0.2, zk], sdims.bracing, mats.brace, 0.085);
        }
      }
      // Properly Supported Arched/Pitched Canopy over Skywalk Arm (resting directly on H_clr + H_tr!)
      if (roofType !== "open") {
        addAxisZCanopy(gCanopy, ax, B, z0, H_clr + H_tr, z1, H_clr + H_tr, roofRise, roofType, mats, Math.max(6, Math.round(nArmP / 2)));
      }
      footMaxZ = Math.max(footMaxZ, Math.abs(z1) + 4.0);
    }

    // -----------------------------------------------------------------------
    // 9. DYNAMIC HIGHWAY / 25kV RAILWAY CORRIDOR, KERBS, FOOTPATHS, MEDIAN ISLAND & GROUND
    // -----------------------------------------------------------------------
    const gMinX = footMinX - 6.0;
    const gMaxX = footMaxX + 6.0;
    const gW = gMaxX - gMinX;
    const gCx = 0.5 * (gMinX + gMaxX);
    const gD = Math.max(40.0, footMaxZ * 2.0 + 12.0);
    const roadW = Math.max(8.0, (geo.main_spans_sum_m || 24.0) - 0.8);

    // Subsurface-toggleable Ground Soil Plane (sized dynamically so NO stair/ramp ever overhangs!)
    addBox(gGround, gCx, -0.10, 0, gW, 0.18, gD, mats.ground, false, true);

    if (isRailOHE) {
      // Electrified 25kV AC BG Railway Corridor: Ballast Bed + Concrete Sleepers + Twin Steel Rails + OHE Catenary Wire!
      addBox(gEnv, 0, 0.04, 0, roadW, 0.12, gD - 2.0, mats.ballast, false, true);
      const trackCenters = roadW >= 12 ? [-roadW * 0.24, roadW * 0.24] : [0];
      const bgGauge = 1.676; // Indian Broad Gauge 1676 mm!
      trackCenters.forEach((tx) => {
        // Sleepers every 1.2m
        for (let z = -gD * 0.46; z <= gD * 0.46; z += 1.2) {
          addBox(gEnv, tx, 0.11, z, 2.65, 0.08, 0.24, mats.pedestal, false, true);
        }
        // Twin Steel I-Rails
        [-bgGauge * 0.5, bgGauge * 0.5].forEach((ro) => {
          addBox(gEnv, tx + ro, 0.19, 0, 0.09, 0.12, gD - 3.0, mats.railSteel, false, false);
        });
        // 25kV OHE Contact Wire (+5.60m) & Catenary Wire (+6.05m) passing safely beneath FOB!
        addCyl(gEnv, [tx, 5.55, -gD * 0.45], [tx, 5.55, gD * 0.45], 0.018, mats.escTrim, 6, false);
        addCyl(gEnv, [tx, 6.02, -gD * 0.45], [tx, 6.02, gD * 0.45], 0.016, mats.escTrim, 6, false);
      });
    } else {
      // Highway Dual Carriageway Asphalt + White Shoulder Lines + Dashed Lane Markers + Raised Kerbs + Pedestrian Footpaths + Median Island!
      addBox(gEnv, 0, 0.02, 0, roadW, 0.06, gD - 1.0, mats.road, false, true);
      const mMark = new THREE.MeshBasicMaterial({ color: 0xf8fafc });
      const mYel = new THREE.MeshBasicMaterial({ color: 0xfacc15 });
      // Outer shoulder lines & raised highway kerbs + paved footpaths on LHS & RHS!
      [-1, 1].forEach((sgn) => {
        const edgeX = sgn * (roadW * 0.5);
        addBox(gEnv, edgeX - sgn * 0.25, 0.055, 0, 0.14, 0.015, gD - 2.0, mMark, false, false);
        // Raised Kerb
        addBox(gEnv, edgeX + sgn * 0.18, 0.09, 0, 0.36, 0.18, gD - 1.5, mats.kerb, false, true);
        // Paved Pedestrian Footpath Strip under end landings & stairs
        const fpW = Math.max(5.5, L_land + 3.0);
        addBox(gEnv, edgeX + sgn * (0.36 + fpW * 0.5), 0.06, 0, fpW, 0.12, gD - 1.5, mats.footpath, false, true);
      });
      // Concrete Raised Median Island (whenever there are 2+ spans!)
      if (spans.length >= 2) {
        for (let si = 2; si < supXs.length - 2; si++) {
          const mx = xOff + supXs[si];
          addBox(gEnv, mx, 0.10, 0, 1.40, 0.20, gD - 2.0, mats.median, false, true);
          addBox(gEnv, mx, 0.21, 0, 1.00, 0.04, gD - 3.0, mats.medianGrass, false, true);
          addBox(gEnv, mx - 0.78, 0.055, 0, 0.12, 0.015, gD - 2.0, mYel, false, false);
          addBox(gEnv, mx + 0.78, 0.055, 0, 0.12, 0.015, gD - 2.0, mYel, false, false);
        }
        // Dashed lane markings on LHS & RHS carriageways
        [-roadW * 0.25, roadW * 0.25].forEach((lx) => {
          for (let z = -gD * 0.44; z <= gD * 0.44; z += 4.5) {
            addBox(gEnv, lx, 0.056, z, 0.18, 0.012, 2.1, mMark, false, false);
          }
        });
      } else {
        // Single Clear Span: dashed centerline & 2 lane lines
        [-roadW * 0.25, 0, roadW * 0.25].forEach((lx, idx) => {
          for (let z = -gD * 0.44; z <= gD * 0.44; z += 4.5) {
            addBox(gEnv, lx, 0.056, z, 0.18, 0.012, 2.1, idx === 1 ? mYel : mMark, false, false);
          }
        });
      }
    }

    // Apply current visibility & X-Ray states
    applyLayerStates();
  }

  function applyLayerStates() {
    if (!V.layers || !V.mats) return;
    Object.keys(V.vis).forEach((k) => {
      if (V.layers[k]) V.layers[k].visible = !!V.vis[k];
    });
    if (V.mats.ground) {
      V.mats.ground.opacity = V.xray ? 0.10 : 0.95;
      V.mats.ground.depthWrite = !V.xray;
    }
    if (V.mats.road) {
      V.mats.road.opacity = V.xray ? 0.20 : 1.0;
      V.mats.road.depthWrite = !V.xray;
    }
    if (V.mats.footpath) {
      V.mats.footpath.opacity = V.xray ? 0.16 : 1.0;
      V.mats.footpath.depthWrite = !V.xray;
    }
  }

  function updateCamera() {
    if (!V.camera) return;
    const cp = Math.cos(V.pitch);
    const sp = Math.sin(V.pitch);
    const cy = Math.cos(V.yaw);
    const sy = Math.sin(V.yaw);
    V.camera.position.set(
      V.target.x + V.dist * cp * sy,
      V.target.y + V.dist * sp,
      V.target.z + V.dist * cp * cy
    );
    V.camera.lookAt(V.target.x, V.target.y, V.target.z);
  }

  function disposeScene() {
    if (V.animId) {
      cancelAnimationFrame(V.animId);
      V.animId = null;
    }
    if (V.onMouseUp) {
      window.removeEventListener("mouseup", V.onMouseUp);
      V.onMouseUp = null;
    }
    if (V.onResize) {
      window.removeEventListener("resize", V.onResize);
      V.onResize = null;
    }
    if (V.renderer) {
      try { V.renderer.dispose(); } catch (_) {}
      V.renderer = null;
    }
    V.scene = null;
    V.camera = null;
    V.rootGroup = null;
    V.layers = {};
  }

  function mount(container, analysis, opts) {
    if (!container || !analysis || !window.THREE) {
      if (container) {
        container.innerHTML = `<div style="padding:32px;text-align:center;color:#64748b">Three.js WebGL unavailable — use 2D Views or Pure 3D DXF export.</div>`;
      }
      return;
    }
    const THREE = window.THREE;
    disposeScene();
    V.host = container;
    V.analysis = analysis;
    if (opts && typeof opts.xray === "boolean") V.xray = opts.xray;
    container.innerHTML = "";

    const w = Math.max(480, container.clientWidth || 920);
    const h = Math.max(420, container.clientHeight || 520);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xeef4fb);
    scene.fog = new THREE.Fog(0xeef4fb, 140, 340);
    const camera = new THREE.PerspectiveCamera(40, w / h, 0.2, 650);
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    container.appendChild(renderer.domElement);

    // 3-Point Engineering Studio Daylight Lighting
    scene.add(new THREE.HemisphereLight(0xf8fafc, 0x94a3b8, 0.85));
    const sun = new THREE.DirectionalLight(0xffffff, 0.90);
    sun.position.set(42, 65, 48);
    sun.castShadow = true;
    sun.shadow.mapSize.width = 1024;
    sun.shadow.mapSize.height = 1024;
    sun.shadow.camera.near = 5;
    sun.shadow.camera.far = 220;
    sun.shadow.camera.left = -65;
    sun.shadow.camera.right = 65;
    sun.shadow.camera.top = 55;
    sun.shadow.camera.bottom = -55;
    scene.add(sun);
    const rim = new THREE.DirectionalLight(0xbae6fd, 0.35);
    rim.position.set(-40, 28, -42);
    scene.add(rim);

    const root = new THREE.Group();
    scene.add(root);
    V.scene = scene;
    V.camera = camera;
    V.renderer = renderer;
    V.rootGroup = root;

    buildFobGeometry(root, analysis);
    setView("iso");

    const dom = renderer.domElement;
    dom.style.cursor = "grab";
    dom.addEventListener("mousedown", (e) => {
      V.dragging = e.button === 0 && !e.shiftKey;
      V.panning = e.button === 2 || e.shiftKey;
      V.lastX = e.clientX;
      V.lastY = e.clientY;
      dom.style.cursor = "grabbing";
    });
    V.onMouseUp = () => {
      V.dragging = false;
      V.panning = false;
      if (dom) dom.style.cursor = "grab";
    };
    window.addEventListener("mouseup", V.onMouseUp);
    dom.addEventListener("mousemove", (e) => {
      if (!V.dragging && !V.panning) return;
      const dx = e.clientX - V.lastX;
      const dy = e.clientY - V.lastY;
      V.lastX = e.clientX;
      V.lastY = e.clientY;
      if (V.panning) {
        const sc = V.dist * 0.0014;
        const cosY = Math.cos(V.yaw);
        const sinY = Math.sin(V.yaw);
        V.target.x -= dx * sc * cosY;
        V.target.z += dx * sc * sinY;
        V.target.y += dy * sc;
      } else {
        V.yaw -= dx * 0.0075;
        V.pitch = clamp(V.pitch + dy * 0.0065, -0.55, 1.48);
      }
      updateCamera();
    });
    dom.addEventListener("wheel", (e) => {
      e.preventDefault();
      V.dist = clamp(V.dist * (e.deltaY > 0 ? 1.09 : 0.92), 4.0, 240.0);
      updateCamera();
    }, { passive: false });
    dom.addEventListener("contextmenu", (e) => e.preventDefault());

    V.onResize = () => resize();
    window.addEventListener("resize", V.onResize);

    function tick() {
      V.animId = requestAnimationFrame(tick);
      if (V.renderer && V.scene && V.camera) {
        V.renderer.render(V.scene, V.camera);
      }
    }
    tick();
  }

  function resize() {
    if (!V.host || !V.renderer || !V.camera) return;
    const w = Math.max(360, V.host.clientWidth || 900);
    const h = Math.max(360, V.host.clientHeight || 500);
    V.camera.aspect = w / h;
    V.camera.updateProjectionMatrix();
    V.renderer.setSize(w, h);
  }

  function setView(preset) {
    const b = V.bounds;
    const L = b.L_main || 36;
    const Hc = b.H_clr || 6.6;
    if (preset === "iso") {
      V.target = { x: 0, y: Hc * 0.62, z: 0 };
      V.dist = Math.max(30, L * 1.18);
      V.yaw = 0.62;
      V.pitch = 0.30;
    } else if (preset === "elev") {
      V.target = { x: 0, y: Hc * 0.65, z: 0 };
      V.dist = Math.max(28, L * 1.15);
      V.yaw = 0.0;
      V.pitch = 0.05;
    } else if (preset === "plan") {
      V.target = { x: 0, y: Hc * 0.4, z: 0 };
      V.dist = Math.max(34, L * 1.30);
      V.yaw = 0.001;
      V.pitch = 1.46;
    } else if (preset === "end") {
      V.target = { x: 0, y: Hc * 0.65, z: 0 };
      V.dist = Math.max(26, L * 0.85);
      V.yaw = Math.PI / 2;
      V.pitch = 0.14;
    } else if (preset === "access") {
      // Close-Up of Left End Landing, Stairs, Escalator, Ramp & Glass Lift!
      V.target = { x: b.xOff + b.L_land * 0.5, y: Hc * 0.55, z: b.B * 1.2 };
      V.dist = 20.0;
      V.yaw = -0.68;
      V.pitch = 0.26;
    } else if (preset === "substruct") {
      // Crystal-Clear Underground Subsurface View revealing Footings, Pedestals, Plinth Beams, Bored Piles & Pits + FOB above!
      V.xray = true;
      applyLayerStates();
      V.target = { x: 0, y: 0.2, z: 0 };
      V.dist = Math.max(30, L * 0.95);
      V.yaw = 0.56;
      V.pitch = 0.08;
    } else if (preset === "walk") {
      // Pedestrian Eye-Level Walkthrough Perspective down the FOB deck!
      V.target = { x: L * 0.25, y: Hc + 1.65, z: 0 };
      V.dist = L * 0.65;
      V.yaw = -Math.PI / 2 + 0.04;
      V.pitch = 0.02;
    }
    updateCamera();
  }

  function setCamera(yaw, pitch, dist, tx, ty, tz) {
    V.yaw = yaw;
    V.pitch = pitch;
    V.dist = dist;
    if (typeof tx === "number") V.target.x = tx;
    if (typeof ty === "number") V.target.y = ty;
    if (typeof tz === "number") V.target.z = tz;
    updateCamera();
  }

  function setXray(on) {
    V.xray = !!on;
    applyLayerStates();
  }

  function setLayer(name, visible) {
    if (name === "xray") {
      setXray(visible);
      return;
    }
    V.vis[name] = !!visible;
    applyLayerStates();
  }

  function getState() {
    return { xray: V.xray, vis: Object.assign({}, V.vis) };
  }

  window.DL_FOB_3D = { mount, setView, setCamera, setXray, setLayer, getState, resize, dispose: disposeScene };
})();
