/* Interactive Three.js 3D WebGL Viewer for Dedicated Foot Over Bridge (FOB) Suite (v6.85.0 — K-237).
 * Supports all 9 structural types (Warren/Pratt/Howe Truss, Plate Girder, Steel Box, Bowstring Arch,
 * Cable-Stayed, Composite Deck, PSC/RCC), 6 plan layouts, stairs, accessible ramps, escalators,
 * panoramic glass lifts, arched canopy, hoarding boards, and Open/Raft/Bored-Pile foundations.
 */
(function () {
  "use strict";

  const V = {
    renderer: null,
    scene: null,
    camera: null,
    rootGroup: null,
    animId: null,
    host: null,
    yaw: 0.68,
    pitch: 0.34,
    dist: 42,
    target: { x: 0, y: 4.5, z: 0 },
    dragging: false,
    panning: false,
    lastX: 0,
    lastY: 0,
  };

  function addBeam(group, p1, p2, radius, mat) {
    const THREE = window.THREE;
    const v1 = new THREE.Vector3(p1[0], p1[1], p1[2]);
    const v2 = new THREE.Vector3(p2[0], p2[1], p2[2]);
    const dir = new THREE.Vector3().subVectors(v2, v1);
    const len = dir.length();
    if (len < 0.03) return;
    const geom = new THREE.BoxGeometry(radius * 2, len, radius * 2);
    const mesh = new THREE.Mesh(geom, mat);
    mesh.position.copy(v1).add(v2).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    group.add(mesh);
  }

  function addBox(group, cx, cy, cz, sx, sy, sz, mat) {
    const THREE = window.THREE;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), mat);
    mesh.position.set(cx, cy, cz);
    group.add(mesh);
    return mesh;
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
    if (V.renderer) {
      try { V.renderer.dispose(); } catch (_) {}
      V.renderer = null;
    }
    V.scene = null;
    V.camera = null;
    V.rootGroup = null;
  }

  function mount(container, analysis) {
    if (!container || !analysis || !window.THREE) {
      if (container) {
        container.innerHTML = `<div style="padding:32px;text-align:center;color:#64748b">Three.js WebGL unavailable — use 2D Views or Pure 3D DXF export.</div>`;
      }
      return;
    }
    const THREE = window.THREE;
    disposeScene();
    V.host = container;
    container.innerHTML = "";

    const w = Math.max(480, container.clientWidth || 860);
    const h = Math.max(380, container.clientHeight || 460);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf1f5f9);
    const camera = new THREE.PerspectiveCamera(42, w / h, 0.2, 600);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    container.appendChild(renderer.domElement);

    scene.add(new THREE.AmbientLight(0xffffff, 0.72));
    const dl1 = new THREE.DirectionalLight(0xffffff, 0.75);
    dl1.position.set(35, 55, 40);
    scene.add(dl1);
    const dl2 = new THREE.DirectionalLight(0xcbd5e1, 0.35);
    dl2.position.set(-30, 20, -35);
    scene.add(dl2);

    const root = new THREE.Group();
    scene.add(root);
    V.scene = scene;
    V.camera = camera;
    V.renderer = renderer;
    V.rootGroup = root;

    buildFobGeometry(root, analysis);

    const cfg = analysis.config;
    const geo = analysis.geometry;
    const L_tot = (geo.main_spans_sum_m || 30) + 2 * (geo.landing_len_m || 4);
    V.target = { x: 0, y: (geo.clear_headroom_m || 6.5) * 0.65, z: 0 };
    V.dist = Math.max(26, L_tot * 1.18);
    V.yaw = 0.62;
    V.pitch = 0.32;
    updateCamera();

    const dom = renderer.domElement;
    dom.style.cursor = "grab";
    dom.addEventListener("mousedown", (e) => {
      V.dragging = e.button === 0;
      V.panning = e.button === 2 || e.shiftKey;
      V.lastX = e.clientX;
      V.lastY = e.clientY;
      dom.style.cursor = "grabbing";
    });
    window.addEventListener("mouseup", () => {
      V.dragging = false;
      V.panning = false;
      if (dom) dom.style.cursor = "grab";
    });
    dom.addEventListener("mousemove", (e) => {
      if (!V.dragging && !V.panning) return;
      const dx = e.clientX - V.lastX;
      const dy = e.clientY - V.lastY;
      V.lastX = e.clientX;
      V.lastY = e.clientY;
      if (V.panning) {
        V.target.x -= dx * 0.04;
        V.target.y += dy * 0.04;
      } else {
        V.yaw -= dx * 0.008;
        V.pitch = Math.max(-0.25, Math.min(1.42, V.pitch + dy * 0.007));
      }
      updateCamera();
    });
    dom.addEventListener("wheel", (e) => {
      e.preventDefault();
      V.dist = Math.max(10, Math.min(220, V.dist * (e.deltaY > 0 ? 1.09 : 0.92)));
      updateCamera();
    }, { passive: false });
    dom.addEventListener("contextmenu", (e) => e.preventDefault());

    function tick() {
      V.animId = requestAnimationFrame(tick);
      if (V.renderer && V.scene && V.camera) {
        V.renderer.render(V.scene, V.camera);
      }
    }
    tick();
  }

  function buildFobGeometry(root, analysis) {
    const THREE = window.THREE;
    const cfg = analysis.config;
    const geo = analysis.geometry;
    const ftype = String(cfg.fob_type || "warren_truss");
    const spans = geo.spans_m || [25];
    const L_land = geo.landing_len_m || 4.0;
    const L_main = (geo.main_spans_sum_m || 25) + 2 * L_land;
    const xOff = -L_main / 2.0;
    const B = geo.walkway_width_m || 3.0;
    const hB = B / 2.0;
    const H_clr = geo.clear_headroom_m || 6.6;
    const H_tr = geo.truss_depth_m || 3.0;
    const H_rf = geo.roof_apex_level_m || (H_clr + H_tr + 0.55);
    const archRise = geo.arch_rise_m || 6.2;
    const pylonH = geo.pylon_height_m || 14.5;
    const tanSk = Math.tan(((cfg.skew_deg || 0) * Math.PI) / 180.0);

    const mSteelCol = new THREE.MeshStandardMaterial({ color: 0x1d4ed8, metalness: 0.45, roughness: 0.4 });
    const mSteelMain = new THREE.MeshStandardMaterial({ color: 0x0f2b46, metalness: 0.5, roughness: 0.35 });
    const mSteelWeb = new THREE.MeshStandardMaterial({ color: 0x0284c7, metalness: 0.4, roughness: 0.45 });
    const mBrace = new THREE.MeshStandardMaterial({ color: 0x7c3aed, metalness: 0.35, roughness: 0.5 });
    const mStay = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.6, roughness: 0.3 });
    const mDeck = new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.75 });
    const mConc = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.85 });
    const mPile = new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.85 });
    const mRoof = new THREE.MeshStandardMaterial({ color: 0xf97316, transparent: true, opacity: 0.52, side: THREE.DoubleSide });
    const mGlass = new THREE.MeshStandardMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.42, side: THREE.DoubleSide });
    const mEsc = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.4, roughness: 0.4 });
    const mRamp = new THREE.MeshStandardMaterial({ color: 0x16a34a, roughness: 0.65 });
    const mRoad = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.92 });
    const mGround = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.95 });
    const mHoard = new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.5 });

    // Ground & Roadway below
    addBox(root, 0, -0.08, 0, L_main + 24, 0.14, Math.max(36, B + 28), mGround);
    const roadW = Math.max(8, geo.main_spans_sum_m - 0.6);
    addBox(root, 0, 0.02, 0, roadW, 0.06, Math.max(32, B + 24), mRoad);
    // White dashed road lane markers
    const mMark = new THREE.MeshBasicMaterial({ color: 0xf8fafc });
    for (let z = -12; z <= 12; z += 4) {
      addBox(root, 0, 0.06, z, 0.25, 0.02, 2.0, mMark);
    }

    // Support X stations
    const supXs = [0, L_land];
    let acc = L_land;
    for (let i = 0; i < spans.length; i++) {
      acc += spans[i];
      supXs.push(acc);
    }
    supXs.push(acc + L_land);

    const isPile = cfg.foundation_type === "bored_piles";
    const colTopY = (ftype === "warren_truss" || ftype === "pratt_truss" || ftype === "howe_truss") ? (H_clr + H_tr) : H_clr;

    // 1. Portal Columns, Bracing, Pedestals & Footings/Piles
    supXs.forEach((sx, sIdx) => {
      const xC = xOff + sx;
      const isMid = sIdx > 1 && sIdx < supXs.length - 2;
      const df = isMid ? (cfg.df_mid_m || 2.0) : (cfg.df_main_m || 2.0);
      [-hB, hB].forEach((zPos) => {
        const xSk = xC + zPos * tanSk;
        // Steel column
        addBeam(root, [xSk, 0.3, zPos], [xSk, colTopY, zPos], 0.13, mSteelCol);
        // Pedestal
        addBox(root, xSk, -df / 2 + 0.15, zPos, 0.65, df + 0.3, 0.65, mConc);
        // Footing / Pile Cap
        addBox(root, xSk, -df - 0.25, zPos, isPile ? 2.1 : 1.9, isPile ? 0.85 : 0.45, isPile ? 2.1 : 1.9, mConc);
        if (isPile) {
          const pL = Math.min(8.0, (cfg.pile_len_m || 14.0) * 0.45);
          const pR = (cfg.pile_dia_mm || 750) / 2000.0;
          [[-0.65, -0.65], [0.65, -0.65], [-0.65, 0.65], [0.65, 0.65]].forEach(([ox, oz]) => {
            const cyl = new THREE.Mesh(new THREE.CylinderGeometry(pR, pR, pL, 12), mPile);
            cyl.position.set(xSk + ox, -df - 0.65 - pL / 2, zPos + oz);
            root.add(cyl);
          });
        }
      });
      // Portal X-bracing across Y (Three.js Z)
      for (let b = 0; b < 3; b++) {
        const y0 = 0.3 + (b * (H_clr - 0.3)) / 3;
        const y1 = 0.3 + ((b + 1) * (H_clr - 0.3)) / 3;
        const xL = xC - hB * tanSk;
        const xR = xC + hB * tanSk;
        addBeam(root, [xL, y0, -hB], [xR, y1, hB], 0.055, mBrace);
        addBeam(root, [xR, y0, hB], [xL, y1, -hB], 0.055, mBrace);
        if (b > 0) addBeam(root, [xL, y0, -hB], [xR, y0, hB], 0.06, mBrace);
      }
    });

    // 2. Deck Plate / Slab
    addBox(root, 0, H_clr - 0.06, 0, L_main, 0.12, B, mDeck);

    // 3. Superstructure Type-Specific 3D Framing
    const nPan = Math.max(10, Math.round(L_main / Math.max(1.8, cfg.panel_spacing_m || 2.2)));
    const dx = L_main / nPan;

    if (ftype === "bowstring_arch") {
      // Twin bottom tie girders + parabolic arch ribs per main span + vertical hangers
      [-hB, hB].forEach((zPos) => {
        addBeam(root, [xOff + zPos * tanSk, H_clr, zPos], [xOff + L_main + zPos * tanSk, H_clr, zPos], 0.14, mSteelMain);
      });
      for (let si = 1; si < supXs.length - 2; si++) {
        const xa = xOff + supXs[si];
        const xb = xOff + supXs[si + 1];
        const segN = 12;
        for (let k = 0; k < segN; k++) {
          const u0 = k / segN;
          const u1 = (k + 1) / segN;
          const x0 = xa + u0 * (xb - xa);
          const x1 = xa + u1 * (xb - xa);
          const y0 = H_clr + 4 * archRise * u0 * (1 - u0);
          const y1 = H_clr + 4 * archRise * u1 * (1 - u1);
          [-hB, hB].forEach((zPos) => {
            addBeam(root, [x0 + zPos * tanSk, y0, zPos], [x1 + zPos * tanSk, y1, zPos], 0.14, mSteelCol);
            if (k > 0) addBeam(root, [x0 + zPos * tanSk, H_clr, zPos], [x0 + zPos * tanSk, y0, zPos], 0.055, mSteelWeb);
          });
          if (k > 0 && y0 > H_clr + 2.6) {
            addBeam(root, [x0 - hB * tanSk, y0, -hB], [x0 + hB * tanSk, y0, hB], 0.07, mBrace);
          }
        }
      }
    } else if (ftype === "cable_stayed") {
      [-hB, hB].forEach((zPos) => {
        addBeam(root, [xOff + zPos * tanSk, H_clr, zPos], [xOff + L_main + zPos * tanSk, H_clr, zPos], 0.16, mSteelMain);
      });
      const pIdxs = supXs.length > 4 ? supXs.slice(2, -2) : [supXs[1], supXs[supXs.length - 2]];
      pIdxs.forEach((pxRaw) => {
        const px = xOff + pxRaw;
        [-hB, hB].forEach((zPos) => {
          addBeam(root, [px + zPos * tanSk, H_clr, zPos], [px + zPos * tanSk, H_clr + pylonH, zPos], 0.18, mSteelCol);
        });
        addBeam(root, [px - hB * tanSk, H_clr + pylonH * 0.92, -hB], [px + hB * tanSk, H_clr + pylonH * 0.92, hB], 0.14, mSteelCol);
        addBeam(root, [px - hB * tanSk, H_clr + pylonH * 0.55, -hB], [px + hB * tanSk, H_clr + pylonH * 0.55, hB], 0.12, mSteelCol);
        for (let st = 1; st <= 5; st++) {
          [-1, 1].forEach((sgn) => {
            const tx = px + sgn * st * (Math.max(...spans) / 11.0);
            if (tx >= xOff && tx <= xOff + L_main) {
              const pyAnchor = H_clr + pylonH * (0.45 + 0.10 * st);
              [-hB, hB].forEach((zPos) => {
                addBeam(root, [px + zPos * tanSk, pyAnchor, zPos], [tx + zPos * tanSk, H_clr, zPos], 0.038, mStay);
              });
            }
          });
        }
      });
    } else if (ftype === "plate_girder" || ftype === "steel_box" || ftype === "composite_deck" || ftype === "psc_rcc_girder") {
      const gMat = ftype === "psc_rcc_girder" ? mConc : mSteelMain;
      const gH = Math.min(1.4, H_tr * 0.45);
      [-hB, hB].forEach((zPos) => {
        addBox(root, zPos * tanSk, H_clr + gH * 0.35, zPos, L_main, gH, 0.24, gMat);
      });
      if (ftype === "steel_box") {
        addBox(root, 0, H_clr - 0.55, 0, L_main, 0.95, B * 0.72, mSteelMain);
      }
    } else {
      // Warren / Pratt / Howe Tubular Steel Truss
      [-hB, hB].forEach((zPos) => {
        const dz = zPos * tanSk;
        addBeam(root, [xOff + dz, H_clr, zPos], [xOff + L_main + dz, H_clr, zPos], 0.10, mSteelMain);
        addBeam(root, [xOff + dz, H_clr + H_tr, zPos], [xOff + L_main + dz, H_clr + H_tr, zPos], 0.10, mSteelMain);
        for (let k = 0; k <= nPan; k++) {
          const xk = xOff + k * dx + dz;
          addBeam(root, [xk, H_clr, zPos], [xk, H_clr + H_tr, zPos], 0.075, mSteelWeb);
          if (k < nPan) {
            const xnx = xOff + (k + 1) * dx + dz;
            const goUp = ftype === "pratt_truss" ? k >= nPan / 2 : ftype === "howe_truss" ? k < nPan / 2 : k % 2 === 0;
            if (goUp) addBeam(root, [xk, H_clr, zPos], [xnx, H_clr + H_tr, zPos], 0.075, mSteelWeb);
            else addBeam(root, [xk, H_clr + H_tr, zPos], [xnx, H_clr, zPos], 0.075, mSteelWeb);
          }
        }
      });
      // Top struts & plan wind bracing
      for (let k = 0; k <= nPan; k++) {
        const xk = xOff + k * dx;
        addBeam(root, [xk - hB * tanSk, H_clr + H_tr, -hB], [xk + hB * tanSk, H_clr + H_tr, hB], 0.065, mSteelWeb);
        addBeam(root, [xk - hB * tanSk, H_clr, -hB], [xk + hB * tanSk, H_clr, hB], 0.07, mSteelMain);
      }
    }

    // 4. Arched / Pitched Canopy Roof & Advertisement Hoarding
    if (cfg.roof_type !== "open" && ftype !== "bowstring_arch" && ftype !== "cable_stayed") {
      const roofMesh = addBox(root, 0, H_rf, 0, L_main + 0.6, 0.09, B + 0.8, mRoof);
      roofMesh.rotation.z = 0;
    }
    if (cfg.has_hoarding) {
      const hHt = cfg.hoarding_height_m || 1.6;
      addBox(root, 0, H_clr + H_tr * 0.62, hB + 0.16, L_main * 0.72, hHt, 0.08, mHoard);
      addBox(root, 0, H_clr + H_tr * 0.62, -hB - 0.16, L_main * 0.72, hHt, 0.08, mHoard);
    }

    // 5. Staircases, Escalators, Accessible Ramps & Panoramic Glass Lifts at Both Ends
    const layout = cfg.layout_plan || "I_plan";
    const endPairs = [
      { x: xOff + L_land * 0.5, sgn: -1 },
      { x: xOff + L_main - L_land * 0.5, sgn: 1 },
    ];
    endPairs.forEach((ep) => {
      const dirs = layout === "H_plan" || layout === "inline_split" ? [-1, 1] : layout === "Z_plan" ? [ep.sgn] : [1];
      dirs.forEach((wd) => {
        const zStart = wd * (hB + 0.2);
        const zEnd = wd * (hB + 12.5);
        // Staircase flight
        if ((cfg.n_stairs || 0) > 0 && (layout !== "inline_split" || wd > 0)) {
          const sx = ep.x - 1.0;
          addBeam(root, [sx, H_clr, zStart], [sx, 0.1, zEnd], 0.14, mSteelMain);
          addBeam(root, [sx + 1.4, H_clr, zStart], [sx + 1.4, 0.1, zEnd], 0.14, mSteelMain);
          // Stepped stair columns
          addBeam(root, [sx, 0, zStart + wd * 5.5], [sx, H_clr * 0.55, zStart + wd * 5.5], 0.10, mSteelCol);
          addBeam(root, [sx + 1.4, 0, zStart + wd * 5.5], [sx + 1.4, H_clr * 0.55, zStart + wd * 5.5], 0.10, mSteelCol);
        }
        // Heavy-Duty Escalator
        if ((cfg.n_escalators || 0) > 0 && (layout !== "inline_split" || wd < 0)) {
          const ex = ep.x + 1.2;
          addBeam(root, [ex, H_clr, zStart], [ex, 0.15, zEnd], 0.22, mEsc);
          addBox(root, ex, -0.55, zEnd + wd * 1.1, 1.8, 1.1, 2.8, mConc); // Escalator pit
        }
      });
      // Accessible 1:12-1:20 Ramp (folded double run!)
      if ((cfg.n_ramps || 0) > 0) {
        const rx = ep.x + ep.sgn * 2.8;
        addBeam(root, [rx, H_clr, hB + 0.3], [rx, H_clr * 0.5, hB + 15.0], 0.18, mRamp);
        addBeam(root, [rx + ep.sgn * 1.8, H_clr * 0.5, hB + 15.0], [rx + ep.sgn * 1.8, 0.1, hB + 0.6], 0.18, mRamp);
        addBox(root, rx + ep.sgn * 0.9, H_clr * 0.5, hB + 15.5, 3.6, 0.18, 2.0, mRamp);
      }
      // Panoramic Glass Lift Shaft
      if ((cfg.n_lifts || 0) > 0) {
        const lx = ep.x;
        const lz = -(hB + 2.0);
        const lh = H_clr + 3.8;
        addBox(root, lx, lh / 2, lz, 2.4, lh, 2.4, mGlass);
        [[-1.2, -1.2], [1.2, -1.2], [-1.2, 1.2], [1.2, 1.2]].forEach(([ox, oz]) => {
          addBeam(root, [lx + ox, 0, lz + oz], [lx + ox, lh, lz + oz], 0.08, mSteelCol);
        });
        addBox(root, lx, -0.75, lz, 2.8, 1.5, 2.8, mConc); // 1500mm Lift Pit
      }
    });

    // L-Plan Skywalk Arm
    if (layout === "L_skywalk" && (cfg.skywalk_arm_m || 0) > 2.0) {
      const armL = Math.min(35.0, cfg.skywalk_arm_m);
      const ax = xOff + L_land * 0.5;
      addBox(root, ax, H_clr - 0.06, -hB - armL / 2, B, 0.12, armL, mDeck);
      addBox(root, ax, H_rf, -hB - armL / 2, B + 0.6, 0.09, armL, mRoof);
      addBeam(root, [ax - hB, 0, -hB - armL], [ax - hB, colTopY, -hB - armL], 0.13, mSteelCol);
      addBeam(root, [ax + hB, 0, -hB - armL], [ax + hB, colTopY, -hB - armL], 0.13, mSteelCol);
    }
  }

  function setView(preset) {
    if (preset === "iso") { V.yaw = 0.62; V.pitch = 0.32; }
    else if (preset === "elev") { V.yaw = 0.0; V.pitch = 0.04; }
    else if (preset === "plan") { V.yaw = 0.01; V.pitch = 1.40; }
    else if (preset === "end") { V.yaw = Math.PI / 2; V.pitch = 0.15; }
    updateCamera();
  }

  window.DL_FOB_3D = { mount, setView, dispose: disposeScene };
})();
