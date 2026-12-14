/* Design Line Smart Bridge v4.0 — Stage 1 Survey/Hydraulics/Borehole Upgrade & Full Tabs 1–8 Ripple Engine
 * Strictly preserves base HTML read-only file, mutates top-level const tables in-place safely,
 * leaves PSC detailed internal core untouched (with optional 1-click Send-to-PSC).
 */
(function () {
  "use strict";

  const PI = Math.PI;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const numOk = v => v != null && v !== "" && Number.isFinite(+v);
  const f0v = v => Math.round(v).toLocaleString("en-IN");
  const f1v = v => Number(v).toFixed(1);
  const f2v = v => Number(v).toFixed(2);

  // ---------- 1. Sample datasets matching backend app/survey_intake.py ----------
  const SAMPLE_SURVEY_PTS = [
    { ch: -30.0, gl: 107.40, frl: null, remark: "Left approach embankment" },
    { ch: -15.0, gl: 107.00, frl: null, remark: "Left approach" },
    { ch: 0.0,   gl: 106.50, frl: null, remark: "A1 Left Bank / Abutment" },
    { ch: 10.0,  gl: 103.80, frl: null, remark: "Left sloping bank" },
    { ch: 20.0,  gl: 101.20, frl: null, remark: "Main channel left" },
    { ch: 30.0,  gl: 99.80,  frl: null, remark: "Deepest bed / P1 Pier" },
    { ch: 40.0,  gl: 101.00, frl: null, remark: "Main channel right" },
    { ch: 50.0,  gl: 103.90, frl: null, remark: "Right sloping bank" },
    { ch: 60.0,  gl: 106.80, frl: null, remark: "A2 Right Bank / Abutment" },
    { ch: 75.0,  gl: 107.20, frl: null, remark: "Right approach" },
    { ch: 90.0,  gl: 107.60, frl: null, remark: "Right approach embankment" },
  ];

  const SAMPLE_BOREHOLE = [
    { support: "All", from_m: 0,  to_m: 4,  type: "Loose to Medium Silty Sand", spt_n: 14, gam: 17.5, phi: 27, c: 5,   sbc: 140, rqd: null, gwt: 3.5 },
    { support: "All", from_m: 4,  to_m: 10, type: "Medium Dense Sand with Silt", spt_n: 28, gam: 18.8, phi: 32, c: 0,   sbc: 250, rqd: null, gwt: 3.5 },
    { support: "All", from_m: 10, to_m: 18, type: "Dense Sand / Gravel",         spt_n: 46, gam: 19.8, phi: 36, c: 0,   sbc: 420, rqd: null, gwt: 3.5 },
    { support: "All", from_m: 18, to_m: 28, type: "Weathered to Hard Rock",      spt_n: 65, gam: 23.5, phi: 40, c: 180, sbc: 850, rqd: 65,   gwt: 3.5 },
  ];

  // ---------- 2. In-place mutation of base constants (NO reassignment of const!) ----------
  if (typeof MIX !== "undefined") {
    MIX[55] = { c: 500, fa: 0.40, ca: 0.74, adm: 1 };
    MIX[60] = { c: 520, fa: 0.39, ca: 0.73, adm: 1 };
  }
  if (typeof DEFAULT_RATES !== "undefined") {
    DEFAULT_RATES.brgSa = 32000;
    DEFAULT_RATES.brgSb = 95;
  }
  if (typeof RATE_META !== "undefined") {
    const fin = RATE_META.find(g => g[0] === "Finished items");
    if (fin && !fin[1].some(x => x[0] === "brgSa")) {
      fin[1].push(["brgSa", "Spherical bearing: fixed part", "₹"]);
      fin[1].push(["brgSb", "Spherical bearing: per kN", "₹/kN"]);
    }
  }
  if (typeof FULL_RERENDER_KEYS !== "undefined") {
    [
      "crossingMode", "hydMode", "bridgeAlign", "spanAuto", "scourMode", "scourZone",
      "river", "pier", "pierDepthMode", "pierCapTopMode", "abutDepthMode",
      "rwType", "rwAuto", "groundMode", "abutType", "foundPier", "foundAbut",
      "abutRiverAware", "abutPosL", "abutPosR",
      "brgType", "llClass", "exposure", "rebarGrade", "steelGrade", "approachSlab", "fsel",
    ].forEach(k => FULL_RERENDER_KEYS.add(k));
  }

  const EXTRA_DEFAULTS = {
    crossingMode: "simple",
    hydMode: "from_q",
    spanAuto: true,
    rwAuto: true,
    bridgeAlign: "center",
    bridgeStartCh: null,
    surveyPts: [],
    frl: 109.5,
    hfl: 105.2,
    lwl: 101.0,
    dischargeQ: 420,
    catchmentKm2: null,
    siltF: 1.1,
    afflux: null,
    waterwayMinOv: null,
    scourMode: "auto",
    scourZone: "confined",
    vcReqOv: null,
    skewDeg: 0,
    llClass: "std",
    groundMode: "simple",
    boreholeLayers: [],
    gwtDepth: null,
    pierD: null,
    pierCols: null,
    abT: null,
    abutType: "wall",
    abutOverrides: {},
    pierOverrides: {},
    abutRiverAware: true,
    abutPosL: "auto",
    abutPosR: "auto",
    abutDepthMode: "auto",
    afRlL: null,
    afRlR: null,
    afCapRlL: null,
    afCapRlR: null,
    afCapRl: null,
    afCapBelow: null,
    afNl: null,
    afNt: null,
    afPitch: null,
    afOvh: null,
    pierCapTopMode: "auto",
    pierCapTops: {},
    pfShaftH: null,
    pfCapBelow: null,
    pfCapRl: null,
    pierDepthMode: "auto",
    pfRl: null,
    pfNl: null,
    pfNt: null,
    pfPitch: null,
    pfOvh: null,
    pierDepths: {},
    foundPier: "auto",
    foundAbut: "auto",
    brgType: "auto",
    exposure: "moderate",
    fciRatio: 0.80,
    rebarGrade: "Fe500D",
    steelGrade: "E350",
    steelSecAuto: true,
    stWebThkMm: null,
    stTopFlgWMm: null,
    stTopFlgThkMm: null,
    stBotFlgWMm: null,
    stBotFlgThkMm: null,
    stBraceSpM: null,
    stShearConn: "stud22",
    stTrussPanels: null,
    stChordBMm: null,
    stChordThkMm: null,
    stArchHangSpM: null,
    stDeckKgM2: null,
    approachSlab: true,
    midasOverhang: 0.6,
    midasRestraint: "auto",
    midasDeltaT: 20,
    midasDiaph: 0,
    midasDsOv: null,
    midasNgOv: null,
    midasWcMm: 65,
    midasPedBrgH: 0.55,
    curveRadius: 0,
    superelevPct: 2.5,
    sorSource: "",
    provenance: {},
  };
  if (typeof DEFAULT_P !== "undefined") {
    Object.assign(DEFAULT_P, EXTRA_DEFAULTS);
  }
  if (typeof P !== "undefined") {
    Object.keys(EXTRA_DEFAULTS).forEach(k => {
      if (!(k in P)) P[k] = JSON.parse(JSON.stringify(EXTRA_DEFAULTS[k]));
    });
  }

  // ---------- 2B. Shared K-249 / K-250 Geometry Helpers (synced with DLComponentShapes) ----------
  function _getShapesSafe() {
    try {
      if (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") {
        return window.DLComponentShapes.get() || {};
      }
    } catch (_) {}
    return {
      pier_cap_seat_mode: "auto",
      pier_cap_step_threshold_mm: 400,
      pile_edge_overhang_mm: 150,
      pile_spacing_factor: 3.0,
    };
  }

  function _resolvePileCodeGeom(dp, soil, ovhMm, sFactor) {
    if (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.resolvePileCodeGeom === "function") {
      return window.DLComponentShapes.resolvePileCodeGeom(dp, soil, ovhMm, sFactor);
    }
    const d = Math.max(0.4, Number(dp) || 1.2);
    const soilKey = String(soil || "medium").trim().toLowerCase();
    const sMinM = soilKey === "rock" ? +(2.5 * d).toFixed(3) : +(3.0 * d).toFixed(3);
    const sFacUse = (Number.isFinite(Number(sFactor)) && Number(sFactor) > 0) ? Number(sFactor) : 3.0;
    const sCodeM = +Math.max(sMinM, sFacUse * d).toFixed(3);
    const ovhMinM = +Math.max(0.15, ((Number.isFinite(Number(ovhMm)) && Number(ovhMm) > 0) ? Number(ovhMm) : 150) / 1000).toFixed(3);
    const edgeCodeM = +(Math.ceil((0.5 * d + ovhMinM) * 20 - 1e-6) / 20).toFixed(3);
    const tcMinM = +Math.max(1.5, 1.5 * d).toFixed(2);
    return { sMinM, sCodeM, ovhMinM, edgeCodeM, tcMinM };
  }

  function _resolvePierSeatGeom(zSofL, zSofR, brgHL, brgHR, pedHMin, mode, threshMm) {
    if (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.resolvePierSeatGeom === "function") {
      return window.DLComponentShapes.resolvePierSeatGeom(zSofL, zSofR, brgHL, brgHR, pedHMin, mode, threshMm);
    }
    const sofL = Number.isFinite(Number(zSofL)) ? Number(zSofL) : (Number.isFinite(Number(zSofR)) ? Number(zSofR) : 100.0);
    const sofR = Number.isFinite(Number(zSofR)) ? Number(zSofR) : sofL;
    const bHL = (Number.isFinite(Number(brgHL)) && Number(brgHL) >= 0) ? Number(brgHL) : 0.14;
    const bHR = (Number.isFinite(Number(brgHR)) && Number(brgHR) >= 0) ? Number(brgHR) : bHL;
    const pMin = (Number.isFinite(Number(pedHMin)) && Number(pedHMin) > 0.05) ? Number(pedHMin) : 0.30;
    const m = String(mode || "auto").trim().toLowerCase();
    const thM = clamp((Number.isFinite(Number(threshMm)) && Number(threshMm) > 0) ? Number(threshMm) : 400, 150, 800) / 1000;
    const z_ped_top_left_m = +(sofL - bHL).toFixed(3);
    const z_ped_top_right_m = +(sofR - bHR).toFixed(3);
    const delta_seat_m = +Math.abs(z_ped_top_right_m - z_ped_top_left_m).toFixed(3);
    const is_transition = delta_seat_m > 0.015;
    const step_side = !is_transition ? "none" : (z_ped_top_left_m > z_ped_top_right_m ? "left" : "right");
    let is_stepped_cap = false;
    if (is_transition) {
      if (m === "stepped_cap") is_stepped_cap = true;
      else if (m === "tall_pedestal") is_stepped_cap = false;
      else is_stepped_cap = delta_seat_m > thM + 1e-6;
    }
    const seat_mode_eff = !is_transition ? "level" : (is_stepped_cap ? "stepped_cap" : "tall_pedestal");
    const z_cap_top_low_m = +(Math.min(z_ped_top_left_m, z_ped_top_right_m) - pMin).toFixed(3);
    const cap_step_m = is_stepped_cap ? delta_seat_m : 0.0;
    const z_cap_top_high_m = +(z_cap_top_low_m + cap_step_m).toFixed(3);
    const z_cap_top_left_m = is_stepped_cap ? (step_side === "left" ? z_cap_top_high_m : z_cap_top_low_m) : z_cap_top_low_m;
    const z_cap_top_right_m = is_stepped_cap ? (step_side === "right" ? z_cap_top_high_m : z_cap_top_low_m) : z_cap_top_low_m;
    const ped_h_left_m = +Math.max(0.05, z_ped_top_left_m - z_cap_top_left_m).toFixed(3);
    const ped_h_right_m = +Math.max(0.05, z_ped_top_right_m - z_cap_top_right_m).toFixed(3);
    return {
      z_ped_top_left_m, z_ped_top_right_m, delta_seat_m, is_transition, is_stepped_cap,
      step_side, cap_step_m, z_cap_top_left_m, z_cap_top_right_m, z_cap_top_low_m,
      z_cap_top_high_m, ped_h_left_m, ped_h_right_m, seat_mode_eff,
    };
  }

  function _effBrgH(p, pedBrgH) {
    const bt = String((p && p.brgType) || "auto").toLowerCase();
    const raw = bt === "elastomeric" ? 0.08 : (bt === "spherical" ? 0.19 : 0.14);
    const pb = numOk(pedBrgH) ? +pedBrgH : (numOk(p && p.midasPedBrgH) ? +p.midasPedBrgH : 0.55);
    return +Math.min(raw, Math.max(0.06, pb - 0.10)).toFixed(3);
  }

  // ---------- 3. Site Context, Hydraulics & Borehole Helpers ----------
  function interpProfile(pts, ch, key) {
    const valid = (pts || []).filter(p => numOk(p.ch) && numOk(p[key])).sort((a, b) => a.ch - b.ch);
    if (!valid.length) return null;
    if (ch <= valid[0].ch) return +valid[0][key];
    if (ch >= valid[valid.length - 1].ch) return +valid[valid.length - 1][key];
    for (let i = 0; i < valid.length - 1; i++) {
      const a = valid[i], b = valid[i + 1];
      if (ch >= a.ch && ch <= b.ch) {
        const dx = b.ch - a.ch;
        if (Math.abs(dx) < 1e-9) return +a[key];
        return +a[key] + ((ch - a.ch) / dx) * (+b[key] - +a[key]);
      }
    }
    return +valid[valid.length - 1][key];
  }

  function findHflCrossings(pts, hfl) {
    const valid = (pts || []).filter(pt => numOk(pt.ch) && numOk(pt.gl)).slice().sort((a, b) => a.ch - b.ch);
    if (valid.length < 2 || !numOk(hfl)) return { waterLeftCh: null, waterRightCh: null, wettedWidth: null };
    const h = +hfl;
    const xs = [];
    for (let i = 0; i < valid.length; i++) {
      if (+valid[i].gl <= h + 1e-6) xs.push(+valid[i].ch);
      if (i < valid.length - 1) {
        const a = valid[i], b = valid[i + 1];
        const da = +a.gl - h, db = +b.gl - h;
        if ((da > 1e-6 && db < -1e-6) || (da < -1e-6 && db > 1e-6)) {
          const t = (h - +a.gl) / (+b.gl - +a.gl);
          xs.push(+a.ch + t * (+b.ch - +a.ch));
        }
      }
    }
    if (xs.length < 2) return { waterLeftCh: null, waterRightCh: null, wettedWidth: null };
    const wl = +Math.min(...xs).toFixed(2);
    const wr = +Math.max(...xs).toFixed(2);
    const ww = wr > wl + 0.1 ? +(wr - wl).toFixed(2) : null;
    return { waterLeftCh: wl, waterRightCh: wr, wettedWidth: ww };
  }

  function computeSectionHydraulics(pts, hfl, xClipL, xClipR) {
    const { waterLeftCh, waterRightCh, wettedWidth } = findHflCrossings(pts, hfl);
    if (waterLeftCh == null || waterRightCh == null || wettedWidth == null) {
      return {
        waterLeftCh, waterRightCh, wettedWidth, wettedArea: null, wConv: null,
        wMainEff: null, wDeepCore: null, isCompoundBerm: false, fracKBerm: 0, fracWBerm: 0, yMax: null, yMean: null,
      };
    }
    const lo = xClipL != null ? Math.max(waterLeftCh, +xClipL) : waterLeftCh;
    const hi = xClipR != null ? Math.min(waterRightCh, +xClipR) : waterRightCh;
    if (hi <= lo + 0.05) {
      return {
        waterLeftCh, waterRightCh, wettedWidth: 0, wettedArea: 0, wConv: 0,
        wMainEff: 0, wDeepCore: 0, isCompoundBerm: false, fracKBerm: 0, fracWBerm: 0, yMax: 0, yMean: 0,
      };
    }
    const spanW = hi - lo;
    const N = clamp(Math.ceil(spanW * 2), 60, 400);
    const dx = spanW / N;
    let area = 0, kSum = 0, k2Sum = 0, yMax = 0, wetLen = 0;
    const ys = new Array(N);
    for (let i = 0; i < N; i++) {
      const chMid = lo + (i + 0.5) * dx;
      const gl = interpProfile(pts, chMid, "gl");
      const y = gl != null ? Math.max(0, +hfl - gl) : 0;
      ys[i] = y;
      if (y > 1e-4) {
        area += y * dx;
        kSum += Math.pow(y, 5 / 3) * dx;
        k2Sum += Math.pow(y, 10 / 3) * dx;
        if (y > yMax) yMax = y;
        wetLen += dx;
      }
    }
    const wettedArea = area > 0.1 ? +area.toFixed(1) : (xClipL != null ? 0 : null);
    const effW = +spanW.toFixed(2);
    const wConv = (kSum > 1e-4 && k2Sum > 1e-6) ? +Math.min(effW, (kSum * kSum) / k2Sum).toFixed(2) : effW;
    const yMean = (wettedArea && wetLen > 0.1) ? +(wettedArea / wetLen).toFixed(2) : null;
    // IRC:78-2014 Cl. 703.2.3: Only trigger compound overbank berm concentration when a genuine shallow flood berm exists
    // (w_HFL > 1.35 * wDeepCore AND berm takes > 30% of width while carrying < 20% of conveyance). Never shrink smooth V/U channels!
    let wDeepCore = 0, kDeepCore = 0;
    const yCoreLim = 0.35 * yMax;
    if (yMax > 1e-4) {
      for (let i = 0; i < N; i++) {
        const y = ys[i];
        if (y >= yCoreLim) {
          wDeepCore += dx;
          kDeepCore += Math.pow(y, 5 / 3) * dx;
        }
      }
    }
    const fracKMain = kSum > 1e-6 ? clamp(kDeepCore / kSum, 0, 1) : 1.0;
    const fracKBerm = Math.max(0, 1 - fracKMain);
    const fracWBerm = wetLen > 1e-6 ? Math.max(0, (wetLen - wDeepCore) / wetLen) : 0;
    const isCompoundBerm = Boolean(wDeepCore > 2.0 && effW > 1.35 * wDeepCore && fracKBerm < 0.20 && fracWBerm > 0.30);
    const wMainEff = isCompoundBerm
      ? +Math.min(effW, Math.max(wDeepCore, wDeepCore / Math.max(0.50, fracKMain))).toFixed(2)
      : effW;
    return {
      waterLeftCh, waterRightCh, wettedWidth: effW, wettedArea, wConv,
      wMainEff, wDeepCore: +wDeepCore.toFixed(2), isCompoundBerm,
      fracKBerm: +fracKBerm.toFixed(3), fracWBerm: +fracWBerm.toFixed(3),
      yMax: +yMax.toFixed(2), yMean,
    };
  }

  function _pierObsForSupport(p, supName) {
    const pOv = (p && p.pierOverrides && supName && p.pierOverrides[supName]) || null;
    if (!pOv) return pierObstructionWidth(p);
    const merged = Object.assign({}, p, pOv);
    if (pOv.pierD != null) merged.pierD = pOv.pierD;
    return pierObstructionWidth(merged);
  }

  function pierObstructionWidth(p) {
    const pt = (p && p.pier) || "multi";
    const userD = p ? (numOk(p.pierD) && +p.pierD > 0 ? +p.pierD : (numOk(p.pColD) && +p.pColD > 0 ? +p.pColD : 0)) : 0;
    const bNom = userD > 0 ? clamp(userD, 0.5, 4.0) : (pt === "wall" ? 1.2 : (pt === "single" || pt === "hammer" ? 1.8 : 1.5));
    // K-21.2 / IRC:78: Piers are aligned parallel to channel flow direction (0 deg angle of attack — no / cos(skew) inflation)
    return +bNom.toFixed(2);
  }

  function computeMinWaterway(p, secHyd, qEff) {
    const zone = (p && p.crossingMode === "survey") ? (p.scourZone || "confined") : "khadir";
    const regimeW = (p && p.river && qEff && qEff > 0) ? +(4.8 * Math.sqrt(qEff)).toFixed(1) : null;
    const wettedW = (secHyd && secHyd.wettedWidth > 0) ? +secHyd.wettedWidth.toFixed(1) : null;
    let autoMinCW, basis;
    if (zone === "confined") {
      autoMinCW = wettedW != null ? +Math.max(8.0, wettedW).toFixed(1) : (regimeW != null ? regimeW : 12.0);
      basis = "Confined channel (IRC:SP:13 HFL width W_HFL)";
    } else {
      autoMinCW = +Math.max(wettedW || 0, regimeW || 0, 12.0).toFixed(1);
      basis = "Alluvial / Full Khadir (IRC:SP:13 max(W_HFL, 4.8√Q))";
    }
    const isOverride = Boolean(p && numOk(p.waterwayMinOv) && +p.waterwayMinOv > 0);
    const reqClearWaterway = isOverride ? +(+p.waterwayMinOv).toFixed(1) : autoMinCW;
    return { autoMinCW, reqClearWaterway, regimeW, wettedW, zone, basis, isOverride };
  }

  function computeAutoSpanLayout(p) {
    if (!p || p.crossingMode !== "survey" || !Array.isArray(p.surveyPts) || p.surveyPts.length < 2) return null;
    if ((typeof LONG_TYPES !== "undefined" && LONG_TYPES.includes(p.type)) || p.type === "boxb") return null;
    const pts = p.surveyPts.filter(pt => numOk(pt.ch) && numOk(pt.gl)).slice().sort((a, b) => a.ch - b.ch);
    if (pts.length < 2) return null;

    const deepestBed = Math.min(...pts.map(pt => +pt.gl));
    const ptFrls = pts.map(pt => pt.frl).filter(numOk).map(Number);
    const frlDef = numOk(p.frl) ? +p.frl : (ptFrls.length ? ptFrls[0] : deepestBed + (+p.H || 8));
    const qRaw = numOk(p.dischargeQ) ? +p.dischargeQ : null;
    const vIn = (numOk(p.floodV) && +p.floodV > 0) ? +p.floodV : 2.8;
    const affluxInit = (numOk(p.afflux) && +p.afflux >= 0) ? +p.afflux : (p.river ? 0.20 : 0.0);
    const reqVCInit = (numOk(p.vcReqOv) && +p.vcReqOv > 0) ? +p.vcReqOv : irc5Clearance(qRaw, p.river);
    let hfl = p.river ? (numOk(p.hfl) ? +p.hfl : (frlDef - Math.max(1.8, (p.Dman || 1.8) + reqVCInit + affluxInit))) : null;
    let secHyd = p.river && hfl != null ? computeSectionHydraulics(pts, hfl) : { waterLeftCh: null, waterRightCh: null, wettedWidth: null, wettedArea: null };
    let qEff = (p.river && p.hydMode === "from_v" && secHyd.wettedArea > 0)
      ? +(secHyd.wettedArea * Math.max(0.3, vIn)).toFixed(1)
      : qRaw;
    const reqVCRaw = (numOk(p.vcReqOv) && +p.vcReqOv > 0) ? +p.vcReqOv : irc5Clearance(qEff, p.river);
    if (p.river && !numOk(p.hfl)) {
      const hfl2 = frlDef - Math.max(1.8, (p.Dman || 1.8) + reqVCRaw + affluxInit);
      if (Math.abs(hfl2 - hfl) > 1e-3) {
        hfl = hfl2;
        secHyd = computeSectionHydraulics(pts, hfl);
        if (p.hydMode === "from_v" && secHyd.wettedArea > 0) {
          qEff = +(secHyd.wettedArea * Math.max(0.3, vIn)).toFixed(1);
        }
      }
    }
    const { waterLeftCh, waterRightCh, wettedWidth, wettedArea } = secHyd;
    const ww = computeMinWaterway(p, secHyd, qEff);
    const bPier = pierObstructionWidth(p);

    const T = (typeof TYPES !== "undefined" && (TYPES[p.type] || TYPES.tbeam)) || { lo: 12, hi: 30, eco: 22 };
    const H_ref = clamp(frlDef - deepestBed, 4, 35);
    const ecoH = clamp(1.8 * H_ref, T.lo, T.hi);
    const minRiverSpan = (p.river && p.type !== "slab") ? Math.max(T.lo, 15) : T.lo;
    const lIdeal = clamp(0.5 * (T.eco + ecoH), Math.min(minRiverSpan, T.hi), T.hi);

    let rawLen = 30;
    if (p.river) {
      const minCW = ww.reqClearWaterway;
      const nPiersEst = Math.max(0, Math.round(Math.min(minCW, wettedWidth || minCW) / Math.max(8, lIdeal)) - 1);
      const bankSeat = wettedWidth != null ? 4.0 : 2.0;
      rawLen = Math.max(minCW + nPiersEst * bPier + bankSeat, (wettedWidth || 0) + 4.0, 12);
    } else {
      const vPts = pts.filter(pt => +pt.gl <= frlDef - 2.5).map(pt => +pt.ch);
      const valleyW = vPts.length >= 2 ? (Math.max(...vPts) - Math.min(...vPts)) : 0;
      rawLen = Math.max(valleyW > 0 ? valleyW + 4.0 : 30, 12);
    }

    let nSp = clamp(Math.round(rawLen / lIdeal), 1, 12);
    if (rawLen / nSp > T.hi) nSp = clamp(Math.ceil(rawLen / T.hi), 1, 12);
    else if (nSp > 1 && rawLen / nSp < T.lo) nSp = clamp(Math.floor(rawLen / T.lo), 1, 12);
    let spanEach = Math.ceil(rawLen / nSp);
    let total = clamp(nSp * spanEach, 8, 400);

    // Self-verify clear waterway (total - in-water pier obstruction) >= reqClearWaterway
    if (p.river && ww.reqClearWaterway > 0) {
      const midCh = (waterLeftCh != null && waterRightCh != null) ? (waterLeftCh + waterRightCh) / 2 : (pts[0].ch + pts[pts.length - 1].ch) / 2;
      for (let guard = 0; guard < 4; guard++) {
        const x0Test = midCh - total / 2;
        let inW = 0;
        for (let i = 1; i < nSp; i++) {
          const chP = x0Test + (total * i) / nSp;
          if (waterLeftCh == null || waterRightCh == null || (chP >= waterLeftCh - 0.5 && chP <= waterRightCh + 0.5)) inW++;
        }
        if (total - inW * bPier >= ww.reqClearWaterway - 0.05 || total >= 400) break;
        spanEach += 1;
        total = clamp(nSp * spanEach, 8, 400);
      }
    }
    return {
      total, spans: nSp, spanEach: +(total / nSp).toFixed(1), rawLen: +rawLen.toFixed(1),
      minClearWaterway: ww.reqClearWaterway, wettedWidth, regimeWidth: ww.regimeW, waterLeftCh, waterRightCh,
    };
  }

  function applyAutoSpanLayout(p) {
    const lay = computeAutoSpanLayout(p);
    if (!lay) return null;
    p.total = lay.total;
    p.spans = lay.spans;
    p.spanMode = "equal";
    p.bridgeAlign = "center";
    return lay;
  }

  function irc5Clearance(Q, isRiver) {
    if (!isRiver) return 5.50;
    if (!numOk(Q) || +Q <= 0) return 1.20;
    const q = +Q;
    if (q <= 30) return 0.60;
    if (q <= 300) return 0.90;
    if (q <= 3000) return 1.20;
    return 1.50;
  }

  function computeBoreholeSoil(p) {
    const base = SOIL[p.soil] || SOIL.medium;
    const rawLayers = Array.isArray(p.boreholeLayers) ? p.boreholeLayers : [];
    const layers = rawLayers.map(l => Object.assign({}, l, {
      from_m: l.from_m != null ? l.from_m : (l.depth_from_m != null ? l.depth_from_m : l.from),
      to_m: l.to_m != null ? l.to_m : (l.depth_to_m != null ? l.depth_to_m : l.to),
      type: l.type || l.soil_type || "",
      spt_n: l.spt_n != null ? l.spt_n : l.N,
      sbc: l.sbc != null ? l.sbc : (l.sbc_kpa != null ? l.sbc_kpa : l.q),
    }));
    const gwtDefault = p.river ? 0.0 : 6.0;
    const s = Object.assign({}, base, {
      fromBorehole: false,
      gwtAuto: gwtDefault,
      gwtDepth: numOk(p.gwtDepth) ? +p.gwtDepth : (p.river ? 0.0 : null),
      liqRisk: false, rockDepth: null, seisClass: p.soil === "rock" ? "I" : p.soil === "soft" ? "III" : "II",
      avgN: null, layersCount: layers.length,
    });
    if ((p.groundMode === "borehole" || p.soilMode === "borehole") && layers.length > 0) {
      s.fromBorehole = true;
      const mid = layers.filter(l => (+l.to_m || 0) >= 3 && (+l.from_m || 0) <= 15);
      const grp = mid.length ? mid : layers;
      const avg = fn => {
        const vals = grp.map(fn).filter(v => numOk(v) && +v > 0).map(Number);
        return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
      };
      const nAvg = avg(l => l.spt_n);
      const rockL = layers.find(l => numOk(l.rqd) || /rock/i.test(l.type || ""));
      const gwtL = layers.find(l => numOk(l.gwt));
      s.avgN = nAvg ? Math.round(nAvg) : null;
      s.rockDepth = rockL ? +rockL.from_m : null;
      // Infer stratum purely from Borehole SPT N / Rock (zero dependency on hidden p.soil!)
      s.key = s.rockDepth != null && s.rockDepth <= 4 ? "rock" : (s.avgN != null && s.avgN >= 32 ? "dense" : (s.avgN != null && s.avgN < 12 ? "soft" : "medium"));
      const bhBase = SOIL[s.key] || SOIL.medium;
      Object.assign(s, bhBase, { fromBorehole: true, avgN: s.avgN, rockDepth: s.rockDepth, key: s.key, layersCount: layers.length });
      const sbcAvg = avg(l => l.sbc) || (nAvg ? clamp(10 * nAvg, 75, 650) : bhBase.sbc);
      const phiAvg = avg(l => l.phi) || (nAvg ? clamp(24 + 0.28 * nAvg, 20, 42) : bhBase.phi);
      const cAvg = avg(l => l.c);
      const gamAvg = avg(l => l.gam);
      s.gwtAuto = gwtL ? +gwtL.gwt : gwtDefault;
      s.gwtDepth = numOk(p.gwtDepth) ? +p.gwtDepth : s.gwtAuto;

      const k = sbcAvg / Math.max(1, bhBase.sbc);
      s.sbc = Math.round(sbcAvg);
      s.fs = Math.round(bhBase.fs * k * 10) / 10;
      s.qb = Math.round(bhBase.qb * k);
      s.phi = Math.round(phiAvg * 10) / 10;
      if (cAvg != null) s.c = Math.round(cAvg * 10) / 10;
      if (gamAvg != null) s.gam = Math.round(gamAvg * 10) / 10;
      s.seisClass = s.key === "rock" ? "I (Rock/Hard)" : (s.key === "soft" ? "III (Soft)" : "II (Medium)");
      const gwt = s.gwtDepth != null ? s.gwtDepth : (p.river ? 0 : 99);
      const liqLayers = layers.filter(l => {
        const n = l.spt_n;
        return numOk(n) && +n < 20 && /sand|silt/i.test(l.type || "") && (+l.from_m || 0) < 20 && (+l.to_m || 0) > gwt;
      });
      s.liqRisk = liqLayers.some(l => +l.spt_n < 15);
      if (liqLayers.length) {
        const govL = liqLayers.reduce((w, cur) => (+cur.spt_n < +w.spt_n ? cur : w));
        s.liqLayer = {
          from_m: +govL.from_m || 0,
          to_m: +govL.to_m || 5,
          spt_n: +govL.spt_n || 10,
          gam: numOk(govL.gam) ? +govL.gam : 18.5,
          type: String(govL.type || "Silty sand"),
        };
        s.liqMaxDepth = Math.max(...liqLayers.filter(l => +l.spt_n < 15).map(l => +l.to_m || 0), +govL.to_m || 0);
      } else {
        s.liqLayer = null;
        s.liqMaxDepth = 0;
      }
    }
    if (numOk(p.sbcOv) && +p.sbcOv > 0) { const k = +p.sbcOv / Math.max(1, s.sbc); s.sbc = +p.sbcOv; s.fs *= k; s.qb *= k; }
    if (numOk(p.phiOv) && +p.phiOv >= 0) s.phi = +p.phiOv;
    if (numOk(p.cOv) && +p.cOv >= 0) s.c = +p.cOv;
    s.custom = (numOk(p.sbcOv) && +p.sbcOv > 0) || (numOk(p.phiOv) && +p.phiOv >= 0) || (numOk(p.cOv) && +p.cOv >= 0) || s.fromBorehole;
    return s;
  }

  function buildExpectedSpanX(p, rOpt) {
    if (rOpt && Array.isArray(rOpt.spanX) && rOpt.spanX.length >= 2) return rOpt.spanX.slice();
    if (!p) return [0, 60];
    if (p.type === "boxb") {
      const lBox = (rOpt && rOpt.sk && numOk(rOpt.sk.Lout)) ? +rOpt.sk.Lout : (+p.total || 12);
      return [0, +Math.max(2, lBox).toFixed(2)];
    }
    if (typeof LONG_TYPES !== "undefined" && LONG_TYPES.includes(p.type)) {
      const Lm = (rOpt && rOpt.sk && numOk(rOpt.sk.Lm)) ? +rOpt.sk.Lm : (+p.main || 150);
      if (p.type === "arch") return [0, +Lm.toFixed(2)];
      const Ls = (rOpt && rOpt.sk && numOk(rOpt.sk.Ls)) ? +rOpt.sk.Ls : +(Lm * (+p.sideR || 0.42)).toFixed(2);
      const Lt = (rOpt && rOpt.sk && numOk(rOpt.sk.Lt)) ? +rOpt.sk.Lt : +(Lm + 2 * Ls).toFixed(2);
      return [0, +Ls.toFixed(2), +(Ls + Lm).toFixed(2), +Lt.toFixed(2)];
    }
    if (typeof spanLayout === "function") {
      try {
        const { lens } = spanLayout(p);
        if (Array.isArray(lens) && lens.length) {
          const sx = [0];
          let acc = 0;
          lens.forEach(l => { acc += (+l || 0); sx.push(+acc.toFixed(3)); });
          if (acc > 0.5) return sx;
        }
      } catch (_) {}
    }
    const nS = clamp(Math.round(+p.spans || 1), 1, 12);
    const tot = Math.max(4, +p.total || 60);
    return Array.from({ length: nS + 1 }, (_, i) => +((tot * i) / nS).toFixed(3));
  }

  function computeSiteContext(p, spanX, D_eff, spanDetailsOpt) {
    const pts = p.crossingMode === "survey" && Array.isArray(p.surveyPts) && p.surveyPts.length >= 2 ? p.surveyPts.slice().sort((a, b) => a.ch - b.ch) : null;
    const qInput = (pts && numOk(p.dischargeQ)) ? +p.dischargeQ : null;
    const f = numOk(p.siltF) && +p.siltF > 0 ? +p.siltF : 1.0;
    const affluxInit = (pts && numOk(p.afflux) && +p.afflux >= 0) ? +p.afflux : (p.river ? 0.20 : 0.0);
    const reqVCBase = (pts && numOk(p.vcReqOv) && +p.vcReqOv > 0) ? +p.vcReqOv : irc5Clearance(qInput, p.river);

    const sx = (spanX && spanX.length >= 2) ? spanX : buildExpectedSpanX(p, null);
    const hasPiers = sx.length > 2;
    const effTot = sx.length >= 2 ? Math.max(1, sx[sx.length - 1] - sx[0]) : (+p.total || 60);

    // Simple (no survey) mode: levels are built from the height H above a flat bed. When the user gives a road FRL,
    // shift that whole relative model so the FRL is the input value (bed RL = FRL - H). Box culverts keep their own datum.
    const simpleDatum = (!pts && numOk(p.frl) && p.type !== "boxb") ? +((+p.frl) - (+p.H || 8)).toFixed(3) : 0;
    const deepestBed = pts ? Math.min(...pts.map(pt => pt.gl)) : simpleDatum;
    const refScourBed = pts ? deepestBed : simpleDatum;

    const ptFrls = pts ? pts.map(pt => pt.frl).filter(numOk).map(Number) : [];
    const hasVaryingPtFrl = ptFrls.length >= 2 && (Math.max(...ptFrls) - Math.min(...ptFrls) > 1e-4);
    const allSameUniformPtFrl = !!(pts && ptFrls.length === pts.length && !hasVaryingPtFrl);
    const frlDef = pts
      ? (numOk(p.frl) ? +p.frl : (ptFrls.length ? ptFrls[0] : (deepestBed + (+p.H || 8))))
      : (+p.H || 8) + simpleDatum;
    const preferGlobalFrl = !!(allSameUniformPtFrl && numOk(p.frl) && Math.abs(+p.frl - ptFrls[0]) > 1e-4);
    const effFrlPts = pts
      ? pts.map(pt => ({ ch: pt.ch, frl: (!preferGlobalFrl && numOk(pt.frl)) ? +pt.frl : frlDef }))
      : null;
    const maxSurveyGl = pts ? Math.max(...pts.map(pt => pt.gl)) : 0;
    const hfl = p.river
      ? (pts
          ? (numOk(p.hfl) ? +p.hfl : +Math.min(frlDef - Math.max(1.8, (D_eff || 1.8) + reqVCBase + affluxInit), deepestBed + 0.72 * Math.max(2.0, maxSurveyGl - deepestBed)).toFixed(2))
          : simpleDatum + clamp(Math.min(2.5, (+p.H || 8) * 0.35), 0.4, 2.5))
      : null;
    const lwl = p.river ? (pts && numOk(p.lwl) ? +p.lwl : (hfl != null ? hfl - (pts ? 3.0 : 1.5) : null)) : null;

    const secHyd = (pts && hfl != null)
      ? computeSectionHydraulics(pts, hfl)
      : {
          waterLeftCh: null, waterRightCh: null, wettedWidth: null, wettedArea: null, wConv: null,
          wMainEff: null, wDeepCore: null, isCompoundBerm: false, fracKBerm: 0, fracWBerm: 0, yMax: null, yMean: null,
        };
    const { waterLeftCh, waterRightCh, wettedWidth, wettedArea, wConv, wMainEff, wDeepCore, isCompoundBerm, yMax, yMean } = secHyd;

    // BUG 6: Read soil & borehole rock strata inside computeSiteContext!
    const effSoilCtx = computeBoreholeSoil(p);
    const soilKeyCtx = String((effSoilCtx && effSoilCtx.key) || p.soil || "medium").toLowerCase();
    const bhRockDepth = (effSoilCtx && effSoilCtx.fromBorehole && numOk(effSoilCtx.rockDepth) && +effSoilCtx.rockDepth >= 0)
      ? +effSoilCtx.rockDepth
      : null;
    // Surface non-scourable rock bed only when uniform soil="rock" OR borehole rock starts right at bed (<= 0.5 m);
    // deeper borehole rock (e.g., 3.5 m below sand bed) truncates Lacey scour at deepestBed - bhRockDepth!
    const isRockBed = (effSoilCtx && effSoilCtx.fromBorehole)
      ? (bhRockDepth != null && bhRockDepth <= 0.5)
      : (soilKeyCtx === "rock");
    const cohesiveBedWarning = soilKeyCtx === "soft"
      ? "Cohesive/Clay bed (IRC:78 Cl. 703.2.2.2): Lacey formula is for alluvial sand; verify scour from site clay/Appendix-1 data."
      : null;

    // Hydraulic continuity link (Q = A * V) eliminating conflicting independent Q vs floodV vs HFL
    const hydModeEff = (pts && p.river) ? (p.hydMode || "from_q") : "manual";
    let qEff = qInput;
    let vEff = (numOk(p.floodV) && +p.floodV > 0) ? +p.floodV : 2.8;
    if (pts && p.river) {
      if (hydModeEff === "from_v" && wettedArea > 0) {
        qEff = +(wettedArea * vEff).toFixed(1);
      } else if (qEff > 0 && wettedArea > 0) {
        vEff = +(qEff / wettedArea).toFixed(2);
      }
    }
    const reqVC = (pts && numOk(p.vcReqOv) && +p.vcReqOv > 0) ? +p.vcReqOv : irc5Clearance(qEff, p.river);
    const ww = pts ? computeMinWaterway(p, secHyd, qEff) : { autoMinCW: null, reqClearWaterway: null, regimeW: null, wettedW: null, zone: "simple", basis: "Simple mode (flat bed)", isOverride: false };
    const regimeWidth = ww.regimeW;
    const bPierEff = pierObstructionWidth(p);

    let x0 = 0, channelMidCh = effTot / 2;
    if (pts) {
      const minCh = pts[0].ch, maxCh = pts[pts.length - 1].ch;
      const maxGl = Math.max(...pts.map(pt => pt.gl));
      const valleyPts = pts.filter(pt => pt.gl <= deepestBed + 0.55 * Math.max(0.5, maxGl - deepestBed)).map(pt => pt.ch);
      const chGroup = (waterLeftCh != null && waterRightCh != null)
        ? [waterLeftCh, waterRightCh]
        : (valleyPts.length >= 2 ? valleyPts : [minCh, maxCh]);
      const chLo = Math.min(...chGroup), chHi = Math.max(...chGroup);
      channelMidCh = (chLo + chHi) / 2;
      const align = p.bridgeAlign || "center";
      if (align === "custom" && numOk(p.bridgeStartCh)) {
        x0 = +p.bridgeStartCh;
      } else if (align === "fix_a1") {
        x0 = numOk(p._a1Anchor) ? +p._a1Anchor : ((minCh <= 0 && maxCh >= 60) ? 0 : chLo);
      } else if (align === "fix_a2") {
        const a2Anc = numOk(p._a2Anchor) ? +p._a2Anchor : ((minCh <= 0 && maxCh >= 60) ? 60 : chHi);
        x0 = a2Anc - effTot;
      } else {
        // Default: Symmetrical centering over channel / HFL waterline midpoint!
        x0 = +(channelMidCh - effTot / 2).toFixed(2);
      }
    }

    // IRC:5 / IRC:SP:13 Pier Obstruction, Clear Waterway & Molesworth Auto Afflux + IRC:78 Scour
    // BUG 3 — IRC:78-2014 Cl. 703.1.1 Catchment Area Augmentation (P.catchmentKm2) with Q-proxy fallback
    const catchmentKm2 = (numOk(p.catchmentKm2) && +p.catchmentKm2 > 0) ? +p.catchmentKm2 : null;
    let qFac = null;
    let qFacBasis = "";
    if (qEff && qEff > 0) {
      if (catchmentKm2 != null) {
        qFac = +(catchmentKm2 <= 3000 ? 1.30
          : catchmentKm2 <= 10000 ? (1.30 - 0.10 * ((catchmentKm2 - 3000) / 7000))
          : catchmentKm2 <= 40000 ? (1.20 - 0.10 * ((catchmentKm2 - 10000) / 30000))
          : 1.10).toFixed(3);
        qFacBasis = `IRC:78 Cl. 703.1.1 Catchment A = ${f0v(catchmentKm2)} km²`;
      } else {
        qFac = +(qEff <= 500 ? 1.30
          : qEff <= 3000 ? (1.30 - 0.10 * ((qEff - 500) / 2500))
          : qEff <= 10000 ? (1.20 - 0.10 * ((qEff - 3000) / 7000))
          : 1.10).toFixed(3);
        qFacBasis = "IRC:78 Cl. 703.1.1 Q-proxy (Catchment A blank)";
      }
    }
    const qDesign = (qEff && qEff > 0 && qFac) ? +(qEff * qFac).toFixed(1) : null;
    const interiorInfo = sx.slice(1, -1).map((xr, idx) => ({
      name: "P" + (idx + 1),
      ch: x0 + xr,
      bPier: _pierObsForSupport(p, "P" + (idx + 1)),
    }));
    const interiorCh = interiorInfo.map(x => x.ch);
    const zone = pts ? (p.scourZone || "confined") : "khadir";
    const inWaterPierObjs = (waterLeftCh != null && waterRightCh != null)
      ? interiorInfo.filter(x => x.ch >= waterLeftCh - 0.5 && x.ch <= waterRightCh + 0.5)
      : interiorInfo;
    const inWaterPiers = inWaterPierObjs.map(x => x.ch);
    // Piers are aligned parallel to channel flow direction (0 deg angle of attack per IRC:78 / K-21.2)
    const pierObsWidth = +inWaterPierObjs.reduce((s, x) => s + x.bPier, 0).toFixed(2);
    const pierObsArea = (pts && p.river && hfl != null)
      ? +inWaterPierObjs.reduce((sum, x) => sum + x.bPier * Math.max(0, hfl - interpProfile(pts, x.ch, "gl")), 0).toFixed(1)
      : 0;
    const clearWaterwayProvided = +Math.max(0, effTot - pierObsWidth).toFixed(2);
    const openHyd = (pts && p.river && hfl != null) ? computeSectionHydraulics(pts, hfl, x0, x0 + effTot) : null;
    const areaUnobstructed = wettedArea;
    const areaObstructed = (openHyd && openHyd.wettedArea > 0)
      ? +Math.max(1.0, Math.min(wettedArea || openHyd.wettedArea, openHyd.wettedArea - pierObsArea)).toFixed(1)
      : (openHyd && wettedArea > 0 ? 1.0 : null);
    const affluxAuto = (p.river && areaUnobstructed > 0 && areaObstructed > 0 && vEff > 0)
      ? +clamp(((vEff * vEff) / 17.88 + 0.015) * Math.max(0, Math.pow(areaUnobstructed / areaObstructed, 2) - 1), 0.0, 2.50).toFixed(3)
      : (p.river ? 0.20 : 0.0);
    const affluxMode = (pts && numOk(p.afflux) && +p.afflux >= 0) ? "manual" : "auto";
    const afflux = affluxMode === "manual" ? +p.afflux : affluxAuto;

    // BUG 2 & BUG 4 — IRC:78-2014 Cl. 703.2.1 & Cl. 703.2.3 Effective Waterway L_eff
    // Never blindly shrink smooth single channels via wConv, never dilute Khadir over dry banks > HFL, and ALWAYS cap at P_w = 4.8*sqrt(Q_f)!
    const distBetweenAbuts = Math.max(4.0, effTot);
    const clearBetweenAbuts = +Math.max(4.0, effTot - pierObsWidth).toFixed(2);
    const regimeWidthQf = qDesign ? +(4.8 * Math.sqrt(qDesign)).toFixed(2) : null;
    const wMainHfl = (wettedWidth != null && wettedWidth > 4) ? wettedWidth : null;
    const wMainEffUse = (wMainEff != null && wMainEff > 4) ? wMainEff : wMainHfl;
    let leEff = null;
    if (p.river && pts) {
      let clearW;
      if (zone === "confined") {
        const wBound = wMainEffUse != null ? Math.min(wMainEffUse, distBetweenAbuts) : distBetweenAbuts;
        clearW = Math.max(4.0, wBound - pierObsWidth);
      } else {
        // Full Khadir: use wetted channel width (never dry bank above HFL!), bounded by bridge opening minus in-water piers
        const wKhadirBound = wMainHfl != null ? Math.min(wMainHfl, distBetweenAbuts) : distBetweenAbuts;
        clearW = Math.max(4.0, wKhadirBound - pierObsWidth);
      }
      leEff = +(regimeWidthQf != null && regimeWidthQf > 0 ? Math.min(clearW, regimeWidthQf) : clearW).toFixed(2);
    }
    const laceyDb = (pts && p.river && p.type !== "boxb" && qDesign && leEff > 0)
      ? +(qDesign / leEff).toFixed(3)
      : null;
    const laceyDsm = (laceyDb != null)
      ? +(1.34 * Math.pow((laceyDb * laceyDb) / Math.max(0.4, f), 1 / 3)).toFixed(3)
      : null;

    const a1Gl = pts ? interpProfile(pts, x0, "gl") : simpleDatum;
    const a2Gl = pts ? interpProfile(pts, x0 + effTot, "gl") : simpleDatum;
    // IRC:78-2014 Cl. 703.2.2 (Pier = 2.00 d_sm when piers exist) & Cl. 703.3.1 (Abutment = 1.27 d_sm protected approach, 2.00 d_sm spill-through)
    const abutTypeA1 = String((p.abutOverrides && p.abutOverrides.A1 && p.abutOverrides.A1.abutType) || p.abutType || "wall").toLowerCase();
    const abutTypeA2 = String((p.abutOverrides && p.abutOverrides.A2 && p.abutOverrides.A2.abutType) || p.abutType || "wall").toLowerCase();
    const abutScourMult = p.abutType === "spill" ? 2.0 : 1.27;
    const abutMultA1 = abutTypeA1 === "spill" ? 2.0 : 1.27;
    const abutMultA2 = abutTypeA2 === "spill" ? 2.0 : 1.27;
    const chanScourMult = hasPiers ? 2.0 : abutScourMult;
    const hflAboveBed = hfl != null && deepestBed != null && hfl > deepestBed + 1e-6;
    const laceyPierScourRL = (!isRockBed && hflAboveBed && laceyDsm != null)
      ? +Math.min(deepestBed, hfl - chanScourMult * laceyDsm).toFixed(3)
      : null;
    const laceyAbutScourRLRaw = (!isRockBed && hflAboveBed && laceyDsm != null && laceyPierScourRL != null)
      ? +Math.max(laceyPierScourRL, hfl - abutScourMult * laceyDsm).toFixed(3)
      : null;
    const laceyAbutScourRL = laceyAbutScourRLRaw != null
      ? +Math.max(laceyPierScourRL, Math.min(Math.max(a1Gl, a2Gl), laceyAbutScourRLRaw)).toFixed(3)
      : null;

    const wantAutoScour = Boolean(!isRockBed && pts && p.river && p.type !== "boxb" && (p.scourMode || "auto") === "auto");
    const useAutoScour = Boolean(wantAutoScour && laceyPierScourRL != null && hflAboveBed);
    const scourFallbackReason = (wantAutoScour && !useAutoScour)
      ? "Auto scour unavailable (check HFL > Bed & Q > 0) — fallback to manual scour"
      : null;
    let effScour = +p.scour || 0;
    let pierScourRL = null, abutScourRL = null, abutScourRLRaw = null;
    let dPierBelowHfl = null, dAbutBelowHfl = null, dSmEq = null;
    let rockCutoffRL = null;
    let scourBasis = "";

    if (p.river) {
      if (isRockBed) {
        // BUG 6: Non-scourable Hard Rock Bed (IRC:78 Cl. 703.2.2.2 / 705.2.2)
        effScour = 0;
        pierScourRL = +deepestBed.toFixed(3);
        abutScourRL = +deepestBed.toFixed(3);
        abutScourRLRaw = +deepestBed.toFixed(3);
        dPierBelowHfl = hfl != null ? +Math.max(0, hfl - deepestBed).toFixed(2) : 0;
        dAbutBelowHfl = dPierBelowHfl;
        dSmEq = 0;
        rockCutoffRL = +deepestBed.toFixed(3);
        scourBasis = "Non-Scourable Hard Rock Bed (IRC:78 Cl. 703.2.2.2 / 705.2.2)";
      } else if (useAutoScour) {
        pierScourRL = laceyPierScourRL;
        abutScourRLRaw = laceyAbutScourRLRaw;
        if (bhRockDepth != null && bhRockDepth > 0) {
          rockCutoffRL = +(deepestBed - bhRockDepth).toFixed(3);
          if (pierScourRL < rockCutoffRL) pierScourRL = rockCutoffRL;
          if (abutScourRLRaw < rockCutoffRL) abutScourRLRaw = rockCutoffRL;
        }
        abutScourRL = +Math.max(pierScourRL, Math.min(Math.max(a1Gl, a2Gl), abutScourRLRaw)).toFixed(3);
        effScour = +Math.max(0, deepestBed - pierScourRL).toFixed(2);
        dPierBelowHfl = +(hfl - pierScourRL).toFixed(2);
        dAbutBelowHfl = +(hfl - abutScourRL).toFixed(2);
        dSmEq = laceyDsm;
        scourBasis = (rockCutoffRL != null && pierScourRL === rockCutoffRL)
          ? `IRC:78 Auto Lacey truncated at borehole rock RL ${f2v(rockCutoffRL)} m`
          : (isCompoundBerm ? "IRC:78 Auto Lacey (Cl. 703.2.3 Compound Berm)" : "IRC:78-2014 Auto Lacey (Cl. 703.2.1)");
      } else if (effScour > 0) {
        // BUG 1 — Simple / Manual Mode: ALWAYS measure abutment scour below HFL via implied d_sm = dPierBelowHfl / 2.0!
        pierScourRL = +(refScourBed - effScour).toFixed(3);
        if (bhRockDepth != null && bhRockDepth > 0) {
          rockCutoffRL = +(deepestBed - bhRockDepth).toFixed(3);
          if (pierScourRL < rockCutoffRL) {
            pierScourRL = rockCutoffRL;
            effScour = +Math.max(0, refScourBed - pierScourRL).toFixed(2);
          }
        }
        const dPierExact = hfl != null ? Math.max(effScour, hfl - pierScourRL) : effScour;
        dSmEq = hasPiers ? +(dPierExact / 2.0).toFixed(3) : +(dPierExact / abutScourMult).toFixed(3);
        const dAbutExact = hasPiers ? (abutScourMult * (dPierExact / 2.0)) : dPierExact;
        if (hfl != null) {
          abutScourRLRaw = +Math.max(pierScourRL, hfl - dAbutExact).toFixed(3);
          if (rockCutoffRL != null && abutScourRLRaw < rockCutoffRL) abutScourRLRaw = rockCutoffRL;
          abutScourRL = !pts
            ? +Math.max(pierScourRL, Math.min(refScourBed, abutScourRLRaw)).toFixed(3)
            : +Math.max(pierScourRL, Math.min(Math.max(a1Gl, a2Gl), abutScourRLRaw)).toFixed(3);
        } else {
          const manualAbutRatio = hasPiers ? (abutScourMult / 2.0) : 1.0;
          abutScourRLRaw = +(refScourBed - manualAbutRatio * effScour).toFixed(3);
          if (rockCutoffRL != null && abutScourRLRaw < rockCutoffRL) abutScourRLRaw = rockCutoffRL;
          abutScourRL = +Math.max(pierScourRL, abutScourRLRaw).toFixed(3);
        }
        dPierBelowHfl = +dPierExact.toFixed(2);
        dAbutBelowHfl = +(hfl != null ? Math.max(0, hfl - abutScourRL) : dAbutExact).toFixed(2);
        scourBasis = pts
          ? "Manual scour below bed (HFL datum implied d_sm)"
          : "Simple mode scour below bed (HFL datum implied d_sm)";
      } else {
        effScour = 0;
        pierScourRL = +refScourBed.toFixed(3);
        abutScourRL = +refScourBed.toFixed(3);
        abutScourRLRaw = +refScourBed.toFixed(3);
        dPierBelowHfl = hfl != null ? +Math.max(0, hfl - refScourBed).toFixed(2) : 0;
        dAbutBelowHfl = dPierBelowHfl;
        dSmEq = 0;
        scourBasis = "Zero scour depth entered (min IRC:78 embedment applies)";
      }
    } else {
      effScour = 0;
      scourBasis = "Dry crossing (no river scour)";
    }

    let scourProfile = null;
    const scourAtCh = ch => {
      if (!scourProfile) return null;
      if (ch <= scourProfile.chBankL || ch >= scourProfile.chBankR) return scourProfile.abutScourRL;
      if (ch >= scourProfile.chToeL && ch <= scourProfile.chToeR) return scourProfile.pierScourRL;
      if (ch < scourProfile.chToeL) {
        const u = (ch - scourProfile.chBankL) / Math.max(1e-6, scourProfile.chToeL - scourProfile.chBankL);
        return +(scourProfile.abutScourRL + u * (scourProfile.pierScourRL - scourProfile.abutScourRL)).toFixed(3);
      }
      const u = (ch - scourProfile.chToeR) / Math.max(1e-6, scourProfile.chBankR - scourProfile.chToeR);
      return +(scourProfile.pierScourRL + u * (scourProfile.abutScourRL - scourProfile.pierScourRL)).toFixed(3);
    };
    if (p.river && effScour > 0 && pierScourRL != null && abutScourRL != null) {
      const dz = Math.max(0, abutScourRL - pierScourRL);
      const slopeRun = Math.max(3.0, 2.0 * dz);
      let chBankL, chToeL, chToeR, chBankR;
      if (pts && zone === "confined" && waterLeftCh != null && waterRightCh != null) {
        chBankL = waterLeftCh;
        chBankR = waterRightCh;
        chToeL = Math.min((waterLeftCh + waterRightCh) / 2 - 2, waterLeftCh + slopeRun);
        chToeR = Math.max((waterLeftCh + waterRightCh) / 2 + 2, waterRightCh - slopeRun);
        if (inWaterPiers.length) {
          const minInP = Math.min(...inWaterPiers) - 1.5;
          if (minInP < chToeL) { chToeL = minInP; chBankL = Math.min(chBankL, chToeL - slopeRun); }
          const maxInP = Math.max(...inWaterPiers) + 1.5;
          if (maxInP > chToeR) { chToeR = maxInP; chBankR = Math.max(chBankR, chToeR + slopeRun); }
        }
        if (a1Gl > hfl) chBankL = Math.max(chBankL, x0 + 1.5);
        if (a2Gl > hfl) chBankR = Math.min(chBankR, x0 + effTot - 1.5);
        const midB = (chBankL + chBankR) / 2;
        chToeL = Math.max(chBankL + 1.0, Math.min(chToeL, midB - 1.0));
        chToeR = Math.min(chBankR - 1.0, Math.max(chToeR, midB + 1.0));
      } else {
        chBankL = x0 + 2.0;
        chBankR = x0 + effTot - 2.0;
        const run = Math.min(slopeRun, Math.max(2, (chBankR - chBankL) * 0.30));
        chToeL = chBankL + run;
        chToeR = chBankR - run;
      }
      scourProfile = {
        chBankL: +chBankL.toFixed(2),
        chToeL: +chToeL.toFixed(2),
        chToeR: +chToeR.toFixed(2),
        chBankR: +chBankR.toFixed(2),
        pierScourRL,
        abutScourRL,
        mode: useAutoScour ? "auto" : "manual",
        zone,
        wConv,
        laceyDsm,
        qDesign,
        qFac,
        leEff,
      };
    }

    const wcT = (numOk(p.midasWcMm) ? +p.midasWcMm : 65) / 1000;
    const pedBrgH = numOk(p.midasPedBrgH) ? +p.midasPedBrgH : 0.55;
    const brgH = _effBrgH(p, pedBrgH);
    const pedHMin = +Math.max(0.15, pedBrgH - brgH).toFixed(3);
    const shpCtx = _getShapesSafe();
    const spanDets = Array.isArray(spanDetailsOpt) && spanDetailsOpt.length ? spanDetailsOpt : null;
    const Hat = typeof heightProfileFn === "function" ? heightProfileFn(p) : (() => +p.H || 8);
    const pMode = typeof profileModeOf === "function" ? profileModeOf(p) : "level";
    const supportLevels = sx.map((xRel, i) => {
      const ch = x0 + xRel;
      const isAbut = i === 0 || i === sx.length - 1;
      const name = i === 0 ? "A1" : (i === sx.length - 1 ? "A2" : "P" + i);
      const gl = pts ? interpProfile(pts, ch, "gl") : simpleDatum;
      let frlI;
      if (pts) {
        const baseFrl = interpProfile(effFrlPts, ch, "frl") ?? frlDef;
        if (!hasVaryingPtFrl && pMode === "grade") {
          frlI = baseFrl + xRel * (+p.grade || 0) / 100;
        } else if (!hasVaryingPtFrl && pMode === "approach") {
          frlI = baseFrl + (Hat(xRel) - (+p.H || 8));
        } else {
          frlI = baseFrl;
        }
      } else {
        frlI = Hat(xRel) + simpleDatum;
      }
      const hLoc = pts ? Math.max(2.5, frlI - gl) : Hat(xRel);
      // K-249: Use actual per-span depth (spanDetails[0] for A1, [i-1] & [i] for Pi, [nS-1] for A2) instead of single global D_eff!
      const spL = (i > 0 && spanDets && spanDets[i - 1]) ? spanDets[i - 1] : null;
      const spR = (i < sx.length - 1 && spanDets && spanDets[i]) ? spanDets[i] : null;
      const dLeft = spL && numOk(spL.Dsup || spL.D)
        ? +(spL.Dsup || spL.D)
        : (spR && numOk(spR.Dsup || spR.D) ? +(spR.Dsup || spR.D) : (D_eff || 1.6));
      const dRight = spR && numOk(spR.Dsup || spR.D)
        ? +(spR.Dsup || spR.D)
        : dLeft;
      const typeLeft = spL && spL.type ? String(spL.type) : (spR && spR.type ? String(spR.type) : String(p.type || "tbeam"));
      const typeRight = spR && spR.type ? String(spR.type) : typeLeft;
      const soffitL = +(frlI - wcT - dLeft).toFixed(3);
      const soffitR = +(frlI - wcT - dRight).toFixed(3);
      const soffit = Math.min(soffitL, soffitR);
      const pierSeatOv = (!isAbut && p.pierOverrides && p.pierOverrides[name] && p.pierOverrides[name].seatMode)
        ? p.pierOverrides[name].seatMode
        : shpCtx.pier_cap_seat_mode;
      const sg = isAbut
        ? {
            z_ped_top_left_m: +(soffit - brgH).toFixed(3),
            z_ped_top_right_m: +(soffit - brgH).toFixed(3),
            delta_seat_m: 0.0,
            is_transition: false,
            is_stepped_cap: false,
            step_side: "none",
            cap_step_m: 0.0,
            z_cap_top_left_m: +(soffit - pedBrgH).toFixed(3),
            z_cap_top_right_m: +(soffit - pedBrgH).toFixed(3),
            z_cap_top_low_m: +(soffit - pedBrgH).toFixed(3),
            z_cap_top_high_m: +(soffit - pedBrgH).toFixed(3),
            ped_h_left_m: pedHMin,
            ped_h_right_m: pedHMin,
            seat_mode_eff: "level",
          }
        : _resolvePierSeatGeom(soffitL, soffitR, brgH, brgH, pedHMin, pierSeatOv, shpCtx.pier_cap_step_threshold_mm);
      const vc = (p.river && hfl != null) ? (soffit - (hfl + afflux)) : (pts ? (soffit - gl) : null);
      const inWater = Boolean(p.river && hfl != null && gl <= hfl + 0.1);
      const riverAware = p.abutRiverAware !== false;
      let abutOutsideRiver = false;
      let bankSetbackM = 0;
      let toeOffsetFromWaterline = 0;
      let abutPosLabel = "";
      if (isAbut && p.river) {
        if (!riverAware) {
          abutOutsideRiver = false;
          abutPosLabel = "River scour (Legacy)";
        } else {
          const isLeftAb = i === 0;
          const sidePref = String((isLeftAb ? p.abutPosL : p.abutPosR) || "auto").toLowerCase();
          const bankEdgeCh = isLeftAb
            ? (waterLeftCh != null ? waterLeftCh : (scourProfile ? scourProfile.chBankL : null))
            : (waterRightCh != null ? waterRightCh : (scourProfile ? scourProfile.chBankR : null));
          if (sidePref === "outside") {
            abutOutsideRiver = true;
          } else if (sidePref === "inside") {
            abutOutsideRiver = false;
          } else if (pts && hfl != null) {
            const outsideEdge = bankEdgeCh == null
              ? true
              : (isLeftAb ? ch <= bankEdgeCh + 0.25 : ch >= bankEdgeCh - 0.25);
            abutOutsideRiver = (gl > hfl + 0.05) && outsideEdge;
          } else {
            abutOutsideRiver = false;
          }
          if (abutOutsideRiver && pts && bankEdgeCh != null) {
            bankSetbackM = +Math.max(0, isLeftAb ? (bankEdgeCh - ch) : (ch - bankEdgeCh)).toFixed(2);
            // BUG 10: Measure horizontal offset from zero-depth HFL waterline to submerged channel scour toe (not a vertical cliff at HFL!)
            if (scourProfile) {
              toeOffsetFromWaterline = +Math.max(0, isLeftAb ? (scourProfile.chToeL - bankEdgeCh) : (bankEdgeCh - scourProfile.chToeR)).toFixed(2);
            } else if (waterLeftCh != null && waterRightCh != null) {
              const halfWet = Math.max(0, (waterRightCh - waterLeftCh) * 0.25);
              toeOffsetFromWaterline = +halfWet.toFixed(2);
            }
          }
          abutPosLabel = abutOutsideRiver ? "Outside river" : "Inside river";
        }
      }
      // BUG 6 & BUG 7: Clamp sl.scour_rl_m <= gl for EVERY pier & wet abutment, and compute A1/A2 independently (no bankMinGl cross-pollution!)
      let sideAbutRawSc = abutScourRLRaw != null ? abutScourRLRaw : abutScourRL;
      if (isAbut && p.river && !isRockBed && hfl != null && dSmEq != null && dSmEq > 0) {
        const multSide = i === 0 ? abutMultA1 : abutMultA2;
        if (Math.abs(multSide - abutScourMult) > 1e-3 && pierScourRL != null) {
          let scSide = +Math.max(pierScourRL, hfl - multSide * dSmEq).toFixed(3);
          if (rockCutoffRL != null && scSide < rockCutoffRL) scSide = rockCutoffRL;
          sideAbutRawSc = scSide;
        }
      }
      let scourRL = null;
      if (p.river) {
        if (isRockBed) {
          scourRL = (isAbut && abutOutsideRiver) ? null : +gl.toFixed(3);
        } else if (pierScourRL != null) {
          if (isAbut) {
            scourRL = abutOutsideRiver ? null : (sideAbutRawSc != null ? +Math.min(gl, sideAbutRawSc).toFixed(3) : null);
          } else {
            const rawP = scourAtCh(ch);
            scourRL = rawP != null ? +Math.min(gl, rawP).toFixed(3) : +Math.min(gl, pierScourRL).toFixed(3);
          }
        }
      }
      const rockReqFlInit = (p.river && isRockBed) ? +(gl - 0.6).toFixed(3) : null;
      return {
        name,
        role: isAbut ? "abutment" : "pier",
        isAbut,
        chainage_m: +ch.toFixed(2),
        frl_m: +frlI.toFixed(3),
        gl_m: +gl.toFixed(3),
        height_m: +hLoc.toFixed(2),
        soffit_m: +soffit.toFixed(3),
        span_left_type: i === 0 ? null : typeLeft,
        span_right_type: i === sx.length - 1 ? null : typeRight,
        span_left_d_m: i === 0 ? null : +dLeft.toFixed(3),
        span_right_d_m: i === sx.length - 1 ? null : +dRight.toFixed(3),
        soffit_left_m: soffitL,
        soffit_right_m: soffitR,
        brg_seat_rl_m: sg.z_cap_top_low_m,
        bearing_seat_rl_m: sg.z_cap_top_low_m,
        seat_left_rl_m: sg.z_cap_top_left_m,
        seat_right_rl_m: sg.z_cap_top_right_m,
        ped_top_left_rl_m: sg.z_ped_top_left_m,
        ped_top_right_rl_m: sg.z_ped_top_right_m,
        z_cap_top_left_m: sg.z_cap_top_left_m,
        z_cap_top_right_m: sg.z_cap_top_right_m,
        z_cap_top_low_m: sg.z_cap_top_low_m,
        z_cap_top_high_m: sg.z_cap_top_high_m,
        delta_seat_m: sg.delta_seat_m,
        cap_step_m: sg.cap_step_m,
        step_side: sg.step_side,
        is_stepped_cap: sg.is_stepped_cap,
        is_transition_pier: sg.is_transition,
        ped_h_left_m: sg.ped_h_left_m,
        ped_h_right_m: sg.ped_h_right_m,
        seat_mode_eff: sg.seat_mode_eff,
        avail_vc_m: vc != null ? +vc.toFixed(3) : null,
        scour_rl_m: scourRL,
        req_founding_rl_m: rockReqFlInit,
        req_basis: rockReqFlInit != null ? "Non-scourable hard rock socketing (≥ 0.6 m, IRC:78 Cl. 705.2.2)" : null,
        ref_channel_scour_rl_m: isAbut && p.river ? (sideAbutRawSc != null ? +Math.min(gl, sideAbutRawSc).toFixed(3) : abutScourRL) : null,
        in_water: inWater,
        abut_outside_river: isAbut ? abutOutsideRiver : false,
        abut_pos_label: isAbut ? abutPosLabel : (inWater ? "In channel" : "Dry bank"),
        bank_setback_m: isAbut ? bankSetbackM : 0,
        toe_offset_from_waterline_m: isAbut ? toeOffsetFromWaterline : 0,
        dist_from_scour_toe_m: isAbut ? +(bankSetbackM + toeOffsetFromWaterline).toFixed(2) : 0,
      };
    });

    const pierHeights = supportLevels.slice(1, -1).map(s => s.height_m);
    const maxPierH = pierHeights.length ? Math.max(...pierHeights) : Math.max(...supportLevels.map(s => s.height_m));
    const soffits = supportLevels.map(s => s.soffit_m);
    const minSoffit = +Math.min(...soffits).toFixed(3);
    const availVC = (p.river && hfl != null)
      ? +(minSoffit - (hfl + afflux)).toFixed(3)
      : (pts && !p.river && p.type !== "boxb" ? +(minSoffit - deepestBed).toFixed(3) : null);
    const floodH_eff = (p.river && hfl != null)
      ? (hfl <= deepestBed ? 0 : +clamp(hfl - deepestBed, 0.5, Math.max(1.5, maxPierH - (D_eff || 1.5))).toFixed(3))
      : null;
    const dEffUsed = +(D_eff || 1.6).toFixed(2);
    const wcUsed = +wcT.toFixed(3);
    const minSafeFrl = (p.river && hfl != null)
      ? +(hfl + afflux + reqVC + dEffUsed + wcUsed).toFixed(2)
      : (pts ? +(deepestBed + reqVC + dEffUsed + wcUsed).toFixed(2) : null);

    let approachSuggestion = null;
    if (pts) {
      const lPts = pts.filter(pt => pt.ch <= x0);
      const rPts = pts.filter(pt => pt.ch >= x0 + effTot);
      const lFills = lPts.map(pt => Math.max(0, ((!preferGlobalFrl && numOk(pt.frl)) ? +pt.frl : frlDef) - pt.gl)).filter(v => v > 1.5);
      const rFills = rPts.map(pt => Math.max(0, ((!preferGlobalFrl && numOk(pt.frl)) ? +pt.frl : frlDef) - pt.gl)).filter(v => v > 1.5);
      if (lFills.length || rFills.length) {
        const allF = lFills.concat(rFills);
        const maxF = Math.max(...allF);
        const avgF = allF.reduce((a, b) => a + b, 0) / allF.length;
        const lSpan = lFills.length && lPts.length ? Math.max(0, x0 - lPts[0].ch) : 0;
        const rSpan = rFills.length && rPts.length ? Math.max(0, rPts[rPts.length - 1].ch - (x0 + effTot)) : 0;
        approachSuggestion = {
          rwType: maxF > 6.5 ? "re" : "rcc",
          rwH: Math.round(clamp(avgF, 2, 15) * 2) / 2,
          rwLen: Math.round(Math.max(10, (lSpan + rSpan) * 2) / 10) * 10,
          leftMax: Math.round(Math.max(0, ...lFills) * 10) / 10,
          rightMax: Math.round(Math.max(0, ...rFills) * 10) / 10,
        };
      }
    }

    const scourTrace = {
      mode: !p.river ? "dry" : (isRockBed ? "rock" : (useAutoScour ? "auto" : "manual")),
      soil: soilKeyCtx,
      is_rock_bed: isRockBed,
      rock_cutoff_rl_m: rockCutoffRL,
      cohesive_warning: cohesiveBedWarning,
      scour_basis: scourBasis,
      q_hfl: (p.river && pts) ? qEff : null,
      catchment_km2: catchmentKm2,
      q_fac: (p.river && pts) ? qFac : null,
      q_fac_basis: (p.river && pts) ? qFacBasis : "",
      q_design: (p.river && pts) ? qDesign : null,
      w_hfl: (p.river && pts) ? wettedWidth : null,
      w_main_eff: (p.river && pts) ? wMainEffUse : null,
      w_deep_core: (p.river && pts) ? wDeepCore : null,
      is_compound_berm: Boolean(p.river && pts && isCompoundBerm),
      clear_between_abuts: clearBetweenAbuts,
      pier_obs_width: pierObsWidth,
      pw_lacey_qf: (p.river && pts) ? regimeWidthQf : null,
      le_eff: (p.river && pts) ? leEff : null,
      db: (p.river && pts) ? laceyDb : null,
      ksf: (p.river && pts) ? f : null,
      d_sm: p.river ? dSmEq : null,
      pier_mult: hasPiers ? 2.0 : null,
      abut_mult: abutScourMult,
      d_pier_below_hfl: p.river ? dPierBelowHfl : null,
      d_abut_below_hfl: p.river ? dAbutBelowHfl : null,
      pier_msl_rl: p.river ? pierScourRL : null,
      abut_msl_rl: p.river ? abutScourRL : null,
      pier_scour_below_bed: p.river ? effScour : 0,
      abut_scour_below_bed: (p.river && abutScourRL != null && refScourBed != null)
        ? +Math.max(0, refScourBed - abutScourRL).toFixed(2)
        : 0,
      grip_basis: isRockBed ? "Hard rock socketing (≥ 0.6 m open / ≥ 1.0 m well / ≥ 2.5D pile, IRC:78 Cl. 705.2.2)" : "IRC:78 Cl. 705.2 / 705.3 / 709.1",
    };

    const ctxOut = {
      isSurvey: !!pts, pts, x0, channelMidCh, hfl, lwl, afflux, affluxAuto, affluxMode, areaUnobstructed, areaObstructed,
      bPierEff, inWaterPierCount: inWaterPiers.length, pierObsWidth, pierObsArea, clearWaterwayProvided,
      autoMinWaterway: ww.autoMinCW, reqClearWaterway: ww.reqClearWaterway, waterwayBasis: ww.basis,
      reqVC, availVC, minSoffit, wettedWidth, wettedArea, wConv, wMainEff: wMainEffUse, wDeepCore, isCompoundBerm: Boolean(isCompoundBerm),
      yMax, yMean, waterLeftCh, waterRightCh,
      regimeWidth, regimeWidthQf, qEff, catchmentKm2, vEff, hydModeEff, db: laceyDb, laceyDb, laceyDsm, dSmEq, qDesign, qFac, qFacBasis, leEff,
      isRockBed, rockCutoffRL, cohesiveBedWarning, scourBasis, scour_trace: scourTrace,
      scourModeEff: isRockBed ? "rock" : (useAutoScour ? "auto" : "manual"), scourZoneEff: zone, scourProfile, scourFallbackReason,
      scour: effScour, effScour, pierScourRL, abutScourRL, dPierBelowHfl, dAbutBelowHfl, laceyPierScourRL, laceyAbutScourRL,
      maxPierH, deepestBed, floodH_eff, supportLevels, approachSuggestion, frlDef, minSafeFrl, dEffUsed, wcUsed, simpleDatum,
      clashes: [],
    };
    ctxOut.clashes = computeHydraulicClashes(p, ctxOut, null);
    return ctxOut;
  }

  function computeHydraulicClashes(p, ctx, rOpt) {
    const clashes = [];
    if (!p || !ctx || p.type === "boxb") return clashes;
    const addClash = (id, sev, title, detail, fixHint) => {
      clashes.push({ id, sev, title, detail, fixHint: fixHint || "" });
    };
    const hfl = ctx.hfl, lwl = ctx.lwl, deepestBed = ctx.deepestBed;
    const afflux = ctx.afflux || 0;
    const minSoffit = ctx.minSoffit;
    const availVC = ctx.availVC, reqVC = ctx.reqVC;
    const sls = Array.isArray(ctx.supportLevels) ? ctx.supportLevels : [];

    if (p.river) {
      if (lwl != null && hfl != null && lwl > hfl + 1e-6) {
        addClash("HYD-LVL-LWL", "error", `LWL (${f2v(lwl)} m) > HFL (${f2v(hfl)} m)`, `Low Water Level (${f2v(lwl)} m) exceeds High Flood Level (${f2v(hfl)} m).`, `Lower LWL below HFL (${f2v(hfl)} m) in Hydraulics & Scour.`);
      }
      if (hfl != null && deepestBed != null && hfl <= deepestBed + 1e-6) {
        addClash("HYD-LVL-BED", "error", `HFL (${f2v(hfl)} m) ≤ Deepest Bed (${f2v(deepestBed)} m)`, `High Flood Level (${f2v(hfl)} m) is at or below deepest channel bed (${f2v(deepestBed)} m).`, `Raise HFL above deepest bed RL ${f2v(deepestBed)} m.`);
      }
      if (hfl != null && minSoffit != null && minSoffit <= hfl + afflux + 1e-6) {
        addClash("HYD-LVL-SUB", "error", `Girder Soffit (${f2v(minSoffit)} m) below Design HFL (${f2v(hfl + afflux)} m)!`, `Superstructure soffit is submerged below HFL + Afflux (${f2v(hfl + afflux)} m).`, `Raise Proposed FRL / Height H or select a shallower girder depth.`);
      }
      if (availVC != null && reqVC != null && availVC < reqVC - 1e-6) {
        addClash("HYD-VC", availVC <= 0 ? "error" : "warn", `Vertical Clearance ${f2v(availVC)} m < Required ${f2v(reqVC)} m`, `Available clearance above HFL + Afflux is ${f2v(availVC)} m vs IRC:5 minimum ${f2v(reqVC)} m.`, `Raise FRL to ≥ ${ctx.minSafeFrl != null ? f2v(ctx.minSafeFrl) + " m" : "safe level"} or use Shallowest girder goal.`);
      }
      if (ctx.scourFallbackReason) {
        addClash("HYD-SCOUR-FB", "warn", "Auto scour fallback to manual", ctx.scourFallbackReason, "Check HFL > Bed and Discharge Q > 0, or switch Scour basis to Manual.");
      }
    }

    const fP = rOpt ? (rOpt.pier ? rOpt.pier.fnd : rOpt.towerFound) : null;
    const pierIsOpenOrRaft = fP ? (fP.kind === "open" || fP.kind === "raft") : (p.foundPier === "open" || p.foundPier === "raft");
    if (pierIsOpenOrRaft && sls.length >= 3) {
      const hasManCap = numOk(p.pfCapRl) || numOk(p.pfCapBelow) || (numOk(p.pfShaftH) && +p.pfShaftH > 0);
      const hasManFnd = numOk(p.pfRl) || (numOk(p.pfDf) && +p.pfDf > 0);
      if (hasManCap && hasManFnd) {
        addClash("HYD-OPEN-CAP", "info", "Open/Raft Cap Top RL locks Founding RL", "Open/Raft Cap Top RL locks Founding RL = Cap Top − t_f (manual Founding RL/Depth is superseded).", "Clear Cap Top RL override if you want Founding RL/Depth to govern.");
      }
    }

    sls.forEach((sl, idx) => {
      const isA1 = idx === 0, isA2 = idx === sls.length - 1, isAb = isA1 || isA2;
      const fHere = isA1
        ? (rOpt && ((rOpt.abL && rOpt.abL.f) || (rOpt.ab && rOpt.ab.f)))
        : isA2
          ? (rOpt && ((rOpt.abR && rOpt.abR.f) || (rOpt.ab && rOpt.ab.f)))
          : (rOpt && ((Array.isArray(rOpt.piers) && rOpt.piers[idx - 1] && rOpt.piers[idx - 1].fnd) || (rOpt.pier && rOpt.pier.fnd) || rOpt.towerFound));
      const fKindHere = fHere
        ? String(fHere.kind || "").toLowerCase()
        : String(isAb ? ((p.abutOverrides && p.abutOverrides[sl.name] && p.abutOverrides[sl.name].foundAbut) || p.foundAbut || p.found || "") : ((p.pierOverrides && p.pierOverrides[sl.name] && p.pierOverrides[sl.name].foundPier) || p.foundPier || p.found || "")).toLowerCase();
      const isOpenOrRaftHere = fKindHere === "open" || fKindHere === "raft";
      if (p.river) {
        if (!isOpenOrRaftHere && sl.cap_top_rl_m != null && hfl != null && !sl.abut_outside_river && sl.cap_top_rl_m > hfl + 1e-6) {
          addClash("HYD-CAP-HFL", "warn", `${sl.name} cap top above HFL`, `${sl.name} foundation cap top (${f2v(sl.cap_top_rl_m)} m) is above HFL (${f2v(hfl)} m) — piles exposed to flood current.`, `Lower ${sl.name} Cap Top RL at or below bed / HFL.`);
        }
        // BUG 9: Never fire "cap top below Scour MSL" red clash for open/raft foundations whose top is structurally founding_rl + tf < MSL when safe!
        if (!isOpenOrRaftHere && !ctx.isRockBed && sl.cap_top_rl_m != null && sl.scour_rl_m != null && !sl.abut_outside_river && sl.cap_top_rl_m < sl.scour_rl_m - 1e-6) {
          addClash("HYD-CAP-MSL", "error", `${sl.name} cap top below Scour MSL`, `${sl.name} foundation cap top (${f2v(sl.cap_top_rl_m)} m) is below Max Scour Level (${f2v(sl.scour_rl_m)} m).`, `Raise ${sl.name} Cap Top RL above Scour RL ${f2v(sl.scour_rl_m)} m.`);
        }
      }
      // Check manual absolute RLs against current ground / soffit datum (e.g. after shifting FRL or H in Simple mode)
      let manFndRl = null, manCapRl = null;
      if (isA1 && numOk(p.afRlL)) manFndRl = +p.afRlL;
      else if (isA2 && numOk(p.afRlR)) manFndRl = +p.afRlR;
      else if (!isAb) {
        const indivD = p.pierDepths && p.pierDepths[sl.name];
        if (indivD && numOk(indivD.rl)) manFndRl = +indivD.rl;
        else if (numOk(p.pfRl)) manFndRl = +p.pfRl;
        const indivC = p.pierCapTops && p.pierCapTops[sl.name];
        if (indivC && numOk(indivC.capRl)) manCapRl = +indivC.capRl;
        else if (numOk(p.pfCapRl)) manCapRl = +p.pfCapRl;
      }
      if (manFndRl != null && (manFndRl >= sl.gl_m - 1e-6 || manFndRl >= sl.soffit_m - 1e-6)) {
        addClash("HYD-DATUM-SHIFT", "error", `${sl.name} manual Founding RL above ground/deck`, `${sl.name} manual Founding RL (${f2v(manFndRl)} m) is ≥ GL (${f2v(sl.gl_m)} m) or Soffit (${f2v(sl.soffit_m)} m) after datum shift.`, `Reset ${sl.name} manual RL to Auto or enter an RL below GL ${f2v(sl.gl_m)} m.`);
      }
      if (manCapRl != null && (manCapRl > sl.gl_m + 0.05 || manCapRl >= sl.soffit_m - 1e-6)) {
        addClash("HYD-DATUM-SHIFT", "error", `${sl.name} manual Cap Top RL above ground/deck`, `${sl.name} manual Cap Top RL (${f2v(manCapRl)} m) is above GL (${f2v(sl.gl_m)} m) or ≥ Soffit (${f2v(sl.soffit_m)} m) after datum shift.`, `Reset ${sl.name} Cap Top RL to Auto or enter an RL below GL.`);
      }
    });
    return clashes;
  }

  // ---------- 4. Wrap soilOf & rateBook cleanly ----------
  const _origSoilOf = typeof soilOf === "function" ? soilOf : null;
  if (_origSoilOf) {
    window.soilOf = function soilOf(p) {
      return computeBoreholeSoil(p);
    };
  }

  const _origRateBook = typeof rateBook === "function" ? rateBook : null;
  if (_origRateBook) {
    window.rateBook = function rateBook(R0, ohp, ctx) {
      const B = _origRateBook(R0, ohp, ctx);
      const M = (d, q, u, p) => ({ t: "Material", d, q, u, p }), Lb = (d, q, u, p) => ({ t: "Labour", d, q, u, p }), X = (d, q, u, p) => ({ t: "Plant", d, q, u, p });
      [55, 60].forEach(g => {
        const m = MIX[g];
        if (!m || B["c" + g]) return;
        const comps = [
          M("Cement", m.c * 1.02, "kg", R0.cement),
          M("Fine aggregate", m.fa * 1.05, "m³", R0.sand),
          M("Coarse aggregate", m.ca * 1.03, "m³", R0.agg),
          M("PCE admixture", m.c * 0.008, "kg", R0.adm),
          M("Water, curing and testing", 1, "m³", R0.curing),
          Lb("Skilled labour", 0.95, "day", R0.skilled),
          Lb("Unskilled labour", 2.0, "day", R0.unskilled),
          X("Batching plant", 1, "m³", R0.batch),
          X("Transit mixer", 1, "m³", R0.tm),
          X("Concrete pump", 1, "m³", R0.pump),
          X("Vibrators and generator", 1, "m³", R0.vib),
        ];
        const base = comps.reduce((s, c) => s + c.q * c.p, 0);
        B["c" + g] = { key: "c" + g, name: `Structural concrete M${g}, placed and cured`, unit: "m³", comps, base, ohp: base * ohp, rate: base * (1 + ohp) };
      });
      return B;
    };
  }

  // ---------- 4B. Site-Practical Pile Embedment (10% Reserve + 0.5 m Rounding) & True Add-Margin Fix ----------
  const _origPileEmbed = typeof pileEmbed === "function" ? pileEmbed : null;
  if (_origPileEmbed) {
    window.pileEmbed = function pileEmbed(Dp, soil, Q) {
      const s = typeof soil === "string" ? (SOIL[soil] || SOIL.medium) : soil;
      const FS = 2.5, qbT = (PI / 4) * Dp * Dp * s.qb, perM = PI * Dp * s.fs;
      const min = s.key === "rock" ? Math.max(3 * Dp, 3) : 8;
      // Add 10% concept design reserve (target ~88–91% green OK instead of 100% Near limit) and round up to clean 0.5 m site length!
      const raw = (Q * 1.10 * FS - qbT) / Math.max(1e-6, perM);
      return Math.max(min, Math.ceil(Math.max(0, raw) * 2 - 1e-6) / 2);
    };
  }

  const _origPileUnit = typeof pileUnit === "function" ? pileUnit : null;
  if (_origPileUnit) {
    window.pileUnit = function pileUnit(P0, Dp, Nunit, LsRaw, capTopBelow, ov) {
      const effCapBelow = (P0 && numOk(P0._activeCapTopBelow)) ? Math.max(0, +P0._activeCapTopBelow) : (capTopBelow || 0);
      const tc = (ov && ov.T) ? Math.max(0.6, +ov.T) : Math.max(1.5, 1.5 * Dp);
      const capBotBelowGL = effCapBelow + tc;
      // True scoured pile shaft length below pile cap bottom (prevents double-counting pile cap thickness tc!)
      const LsShaft = +Math.max(0, (LsRaw || 0) - capBotBelowGL).toFixed(2);
      const u = _origPileUnit(P0, Dp, Nunit, LsShaft, effCapBelow, ov);
      if (!u) return u;
      // K-236: Base HTML gridFor(n) returns [nx <= ny] (90 deg flipped vs PGROUP [nx >= ny]).
      // Always normalize transverse count nx >= longitudinal count ny (and Lx >= Ly) so 2D/3D/CAD never rotate sideways!
      if (u.nx < u.ny) {
        const _tmpN = u.nx; u.nx = u.ny; u.ny = _tmpN;
        const _tmpL = u.Lx; u.Lx = u.Ly; u.Ly = _tmpL;
      }
      const s = soilOf(P0);
      // v6.93.0: Exact IRC:78 pile-cap plan dims Lx = (nx-1)*sgap + Dp + 2*ovhMinM (+0.30 m at 150 mm overhang, not Base HTML's +1.0 m)
      // so long-span tower pile caps and direct pileUnit callers match designPier/designAbut 1:1!
      const shpU = _getShapesSafe();
      const ovhMmU = (P0 && numOk(P0.pfOvh) && +P0.pfOvh > 0) ? +P0.pfOvh : (shpU.pile_edge_overhang_mm || 150);
      const sFacU = shpU.pile_spacing_factor || 3.0;
      const pgU = _resolvePileCodeGeom(Dp, s.key, ovhMmU, sFacU);
      const manPitchU = (P0 && numOk(P0.pfPitch) && +P0.pfPitch > 0) ? +P0.pfPitch : 0;
      const sgapU = manPitchU > 0 ? manPitchU : pgU.sCodeM;
      const ovhMinU = pgU.ovhMinM;
      const rawLxU = (u.nx > 1 ? (u.nx - 1) * sgapU : 0) + Dp + 2 * ovhMinU;
      const rawLyU = (u.ny > 1 ? (u.ny - 1) * sgapU : 0) + Dp + 2 * ovhMinU;
      u.Lx = +((ov && ov.L) ? +ov.L : rawLxU).toFixed(2);
      u.Ly = +((ov && ov.B) ? +ov.B : rawLyU).toFixed(2);
      u.tc = +tc.toFixed(2);
      u.capVol = +(u.Lx * u.Ly * u.tc).toFixed(3);
      u.capForm = +(2 * (u.Lx + u.Ly) * u.tc).toFixed(2);
      u.exc = +((u.Lx + 1) * (u.Ly + 1) * (effCapBelow + u.tc + 0.3) * 1.15).toFixed(3);
      if (ov && ov.Len) {
        // UI label for pfLen/afLen is "Pile length below the cap (m)" -> total shaft below cap = ov.Len; scoured zone LsShaft has 0 skin friction (IRC:78 Cl. 709.1.4)!
        const shaftBelowCap = +ov.Len;
        const LeEff = +Math.max(0, shaftBelowCap - LsShaft).toFixed(2);
        const Ltot = +(shaftBelowCap + 0.5).toFixed(2);
        const Qa = (PI * Dp * LeEff * s.fs + (PI / 4) * Dp * Dp * s.qb) / 2.5;
        u.Ls = LsShaft;
        u.Le = LeEff;
        u.Ltot = Ltot;
        u.Qa = Qa;
        u.util = Qa > 1e-6 ? Nunit / (u.n * Qa) : 9.9;
        u.pileRM = u.n * Ltot;
        u.pileVol = u.n * Ltot * (PI / 4) * Dp * Dp;
      } else if (ov && ov.m > 1 && !ov.N && Number.isFinite(u.LeAuto) && u.LeAuto > u.Le + 0.05) {
        // Fix base HTML L592 bug: preserve LeAuto when margin ov.m > 1 is applied so true extra capacity reserve is delivered!
        const LeKeep = u.LeAuto;
        const Ltot = +(LsShaft + LeKeep + 0.5).toFixed(2);
        const Qa = (PI * Dp * LeKeep * s.fs + (PI / 4) * Dp * Dp * s.qb) / 2.5;
        u.Ls = LsShaft;
        u.Le = LeKeep;
        u.Ltot = Ltot;
        u.Qa = Qa;
        u.util = Nunit / (u.n * Qa);
        u.pileRM = u.n * Ltot;
        u.pileVol = u.n * Ltot * (PI / 4) * Dp * Dp;
      } else {
        u.Ls = LsShaft;
      }
      u.capTopBelow = effCapBelow;
      return u;
    };
  }

  // ---------- 4B-0. Foundation Physics Wrappers (IS:6403 Depth Cap, IS:2911 Pile Groups, IRC:112 Raft/Open, IRC:78 Well & Abutment Stability) ----------
  const _origBearingCap = typeof bearingCap === "function" ? bearingCap : null;
  if (_origBearingCap) {
    window.bearingCap = function bearingCap(P0, B, L, Df, o = {}) {
      const s = soilOf(P0), FS = 2.5;
      if (s.key === "rock" && !(P0 && P0.phiOv > 0) && !(P0 && P0.cOv > 0)) {
        return { applicable: false, qsafe: s.sbc, note: "Rock: the safe bearing capacity comes from the geotechnical report; it is not calculated from φ and c." };
      }
      const Buse = Math.max(0.5, +B || 1.0);
      const Luse = Math.max(Buse, +L || Buse);
      const DfUse = Math.max(0, +Df || 0);
      const phi = clamp(+s.phi || 0, 0, 45) * PI / 180;
      const c = Math.max(0, +s.c || 0);
      const gam = Math.max(4.0, (+s.gam || 18) - (o && o.sub ? 9.81 : 0));
      const q = gam * DfUse, tn = Math.tan(phi);
      const Nq = Math.exp(PI * tn) * Math.pow(Math.tan(PI / 4 + phi / 2), 2);
      const Nc = (+s.phi || 0) === 0 ? 5.14 : (Nq - 1) / Math.max(1e-6, tn);
      const Ng = 2 * (Nq + 1) * tn;
      const Nphi = Math.pow(Math.tan(PI / 4 + phi / 2), 2);
      const shape = (o && o.shape) || "rect", r = Math.min(1, Buse / Math.max(Luse, Buse));
      const sc = shape === "circle" ? 1.3 : shape === "strip" ? 1 : 1 + 0.2 * r;
      const sq = shape === "circle" ? 1.2 : 1;
      const sg = shape === "circle" ? 0.6 : shape === "strip" ? 1 : 1 - 0.4 * r;
      // IS:6403 / Meyerhof depth factor cap at Df/B <= 2.0 so deep wells/caissons never get unrealistically inflated dc/dq!
      const dfRatio = Math.min(2.0, DfUse / Buse);
      const dc = 1 + 0.2 * dfRatio * Math.sqrt(Nphi);
      const dq = (+s.phi || 0) > 10 ? 1 + 0.1 * dfRatio * Math.sqrt(Nphi) : 1;
      const qu = c * Nc * sc * dc + q * Nq * sq * dq + 0.5 * gam * Buse * Ng * sg * dq;
      const qnu = Math.max(0, qu - q);
      const qsafe = qnu / FS + q;
      return { applicable: true, qu, qsafe, Nc, Nq, Ng, phi: s.phi, c, gam, FS, B: Buse, Df: DfUse, shape, dfRatioCapped: DfUse / Buse > 2.0 };
    };
  }

  function _pileGridCoords(nx, ny, nActual, Lx, Ly, Dp, opts) {
    const o = opts || {};
    const pg = _resolvePileCodeGeom(Dp, o.soilKey || "medium", o.ovhMm, o.sFactor);
    const sTarget = (numOk(o.pitchReq) && +o.pitchReq > 0) ? +o.pitchReq : pg.sCodeM;
    const edgeDes = pg.edgeCodeM;
    let sx = 0;
    if (nx > 1) {
      const maxPitchX = (Lx - 2 * edgeDes) / (nx - 1);
      sx = maxPitchX >= Dp
        ? Math.min(sTarget, maxPitchX)
        : Math.max(0.05, Math.min(sTarget, (Lx - Dp) / nx));
    }
    let sy = 0;
    if (ny > 1) {
      const maxPitchY = (Ly - 2 * edgeDes) / (ny - 1);
      sy = maxPitchY >= Dp
        ? Math.min(sTarget, maxPitchY)
        : Math.max(0.05, Math.min(sTarget, (Ly - Dp) / ny));
    }
    const edgeX = nx > 1 ? (Lx - (nx - 1) * sx) / 2 : Lx / 2;
    const edgeY = ny > 1 ? (Ly - (ny - 1) * sy) / 2 : Ly / 2;
    const ovhX = +(edgeX - 0.5 * Dp).toFixed(4);
    const ovhY = +(edgeY - 0.5 * Dp).toFixed(4);
    const edge = +Math.min(edgeX, edgeY).toFixed(3);
    const coords = [];
    if (nActual === nx * ny) {
      for (let i = 0; i < ny; i++) {
        const x = (i - (ny - 1) / 2) * sy; // longitudinal along bridge span (Ly)
        for (let j = 0; j < nx; j++) {
          const y = (j - (nx - 1) / 2) * sx; // transverse across bridge width (Lx)
          coords.push([x, y]);
        }
      }
    } else if (nActual === 5 && nx === 3 && ny === 2) {
      // Quincunx 5-pile layout: 4 corners + 1 center
      const hx = 0.5 * sy, hy = sx;
      coords.push([-hx, -hy], [-hx, hy], [0, 0], [hx, -hy], [hx, hy]);
    } else {
      // Symmetrical placement keeping exact nActual count
      const all = [];
      for (let i = 0; i < ny; i++) {
        const x = (i - (ny - 1) / 2) * sy;
        for (let j = 0; j < nx; j++) {
          const y = (j - (nx - 1) / 2) * sx;
          all.push([x, y, Math.hypot(x, y)]);
        }
      }
      // Keep outer piles first for moment resistance, drop innermost excess if nActual < nx*ny
      all.sort((a, b) => b[2] - a[2]);
      for (let k = 0; k < Math.min(nActual, all.length); k++) coords.push([all[k][0], all[k][1]]);
    }
    return {
      coords,
      sx: +sx.toFixed(3),
      sy: +sy.toFixed(3),
      edge,
      edgeX: +edgeX.toFixed(3),
      edgeY: +edgeY.toFixed(3),
      ovhX: +ovhX.toFixed(3),
      ovhY: +ovhY.toFixed(3),
      sMinReq: pg.sMinM,
      sCodeReq: pg.sCodeM,
      ovhMinReq: pg.ovhMinM,
      edgeCodeReq: pg.edgeCodeM,
      tcMinReq: pg.tcMinM,
    };
  }

  function _evalPileGroupPhysics(P0, f, loads) {
    if (!f || f.kind !== "pile") return null;
    const s = soilOf(P0);
    const fck = Math.max(+(P0 && P0.fckS) || 35, 25);
    const Dp = Math.max(0.5, +f.Dp || 1.2);
    const nx = Math.max(1, Math.round(+f.nx || 2));
    const ny = Math.max(1, Math.round(+f.ny || 2));
    const n = Math.max(1, Math.round(+f.n || (nx * ny)));
    const isAb = Boolean(loads && loads.isAbut);
    const shpPile = _getShapesSafe();
    const ovhUserMm = P0 ? (isAb ? (numOk(P0.afOvh) && +P0.afOvh > 0 ? +P0.afOvh : null) : (numOk(P0.pfOvh) && +P0.pfOvh > 0 ? +P0.pfOvh : null)) : null;
    const pitchUserM = P0 ? (isAb ? (numOk(P0.afPitch) && +P0.afPitch > 0 ? +P0.afPitch : null) : (numOk(P0.pfPitch) && +P0.pfPitch > 0 ? +P0.pfPitch : null)) : null;
    const ovhMmEff = ovhUserMm != null ? ovhUserMm : (shpPile.pile_edge_overhang_mm || 150);
    const sFacEff = shpPile.pile_spacing_factor || 3.0;
    const pgDef = _resolvePileCodeGeom(Dp, s.key, ovhMmEff, sFacEff);
    const Lx = Math.max(0.5, +f.Lx || ((nx > 1 ? (nx - 1) * pgDef.sCodeM : 0) + 2 * pgDef.edgeCodeM));
    const Ly = Math.max(0.5, +f.Ly || ((ny > 1 ? (ny - 1) * pgDef.sCodeM : 0) + 2 * pgDef.edgeCodeM));
    const tc = Math.max(0.6, +f.tc || pgDef.tcMinM);
    const Le = Math.max(0, +f.Le || 0);
    const Ls = Math.max(0, +f.Ls || 0);
    const Ltot = Math.max(2.0, +f.Ltot || (Ls + Le + 0.5));
    const Qa = Number.isFinite(+f.Qa) && +f.Qa > 0 ? +f.Qa : ((PI * Dp * Le * s.fs + (PI / 4) * Dp * Dp * s.qb) / 2.5);

    const N = Math.max(0, +(loads && loads.N != null ? loads.N : (f.N || 0)));
    const Nmin = Math.max(0, +(loads && loads.Nmin != null ? loads.Nmin : N * 0.78));
    const Ml = Math.abs(+(loads && loads.Ml) || 0);
    const Mt = Math.abs(+(loads && loads.Mt) || 0);
    const Hl = Math.abs(+(loads && loads.Hl) || 0);
    const Ht = Math.abs(+(loads && loads.Ht) || 0);
    const isSeis = Boolean(loads && loads.isSeis);
    const isRiver = Boolean(loads && loads.isRiver);
    const cB = Math.max(0.5, +(loads && loads.cB) || 1.2);
    const cL = Math.max(0.5, +(loads && loads.cL) || Math.max(1.2, Lx * 0.6));
    const isCircCol = Boolean(loads && loads.isCircCol);
    const nColCap = Math.max(1, Math.round(+(loads && loads.nCol) || 1));

    // 1. IS:2911 Group Efficiency Factor (Converse-Labarre on friction share in cohesive/mixed soils; 1.0 in rock/dense sand)
    const gridGeom = _pileGridCoords(nx, ny, n, Lx, Ly, Dp, {
      soilKey: s.key,
      ovhMm: ovhMmEff,
      sFactor: sFacEff,
      pitchReq: pitchUserM,
    });
    const { coords, sx, sy, edge, edgeX, edgeY, ovhX, ovhY, sMinReq, sCodeReq, ovhMinReq, edgeCodeReq, tcMinReq } = gridGeom;
    const sEff = Math.max(Dp, Math.min(nx > 1 ? sx : sCodeReq, ny > 1 ? sy : sCodeReq));
    const spacingOk = (nx <= 1 || sx >= sMinReq - 0.005) && (ny <= 1 || sy >= sMinReq - 0.005);
    const ovhOk = (ovhX >= 0.15 - 0.002) && (ovhY >= 0.15 - 0.002);
    const tcCodeOk = tc >= tcMinReq - 0.005;
    let etaG = 1.0;
    if (n > 1 && s.key !== "rock" && !(s.key === "dense" && (s.c || 0) <= 5)) {
      const thetaDeg = Math.atan(Dp / sEff) * 180 / PI;
      const etaCL = clamp(1 - (thetaDeg / 90) * (((nx - 1) * ny + (ny - 1) * nx) / Math.max(1, nx * ny)), 0.65, 1.0);
      const qSkin = PI * Dp * Le * s.fs;
      const qEnd = (PI / 4) * Dp * Dp * s.qb;
      const fricShare = qSkin / Math.max(1, qSkin + qEnd);
      etaG = +(1 - fricShare * (1 - etaCL)).toFixed(3);
    }
    const QaEff = +(Qa * etaG).toFixed(1);

    // 2. Moment Distribution: P_i = N/n ± Ml*x_i/Σx² ± Mt*y_i/Σy²
    let sumX2 = 0, sumY2 = 0, xMax = 0, yMax = 0;
    for (const [x, y] of coords) {
      sumX2 += x * x;
      sumY2 += y * y;
      if (Math.abs(x) > xMax) xMax = Math.abs(x);
      if (Math.abs(y) > yMax) yMax = Math.abs(y);
    }
    const dPl = sumX2 > 1e-4 ? (Ml * xMax) / sumX2 : 0;
    const dPt = sumY2 > 1e-4 ? (Mt * yMax) / sumY2 : 0;
    const Pavg = N / n;
    const Pmax = Pavg + dPl + dPt;
    const Pmin = (Nmin / n) - dPl - dPt;

    // 3. Uplift / Tension Capacity (IS:2911: 70% skin friction / 2.5 + submerged self-weight)
    const wPileSub = (PI / 4) * Dp * Dp * Math.max(1, Ltot - 0.5) * (isRiver ? 15.2 : 24.0);
    const Qtens = +((0.70 * PI * Dp * Le * s.fs) / 2.5 + 0.90 * wPileSub).toFixed(1);
    const inTension = Pmin < 0;
    const uTens = inTension ? Math.abs(Pmin) / Math.max(1, Qtens) : 0.0;

    // 4. Lateral Pile Capacity per Pile (IS:2911 fixed-head fixity zf, 12mm deflection, Broms soil, RC pile bending)
    const Htot = Math.hypot(Hl, Ht);
    const Hpile = Htot / n;
    const nhBase = s.key === "rock" ? 35000 : s.key === "dense" ? (isRiver ? 9000 : 15000) : s.key === "soft" ? (isRiver ? 800 : 1500) : (isRiver ? 3500 : 6000);
    const baseSbcRef = (SOIL[s.key] || SOIL.medium).sbc || 220;
    const nh = clamp(nhBase * Math.sqrt(Math.max(0.3, s.sbc / baseSbcRef)), 600, 45000);
    const Ep = (typeof ecmOf === "function" ? ecmOf(fck) : (5000 * Math.sqrt(fck))) * 1000; // kN/m²
    const Ip = (PI * Math.pow(Dp, 4)) / 64;
    const Tlat = Math.pow((Ep * Ip) / Math.max(500, nh), 0.2);
    const zf = clamp(2.15 * Tlat, 2.0 * Dp, Math.max(2.0 * Dp, Math.max(4.0, Le) * 0.85));
    const Leq = Ls + zf;
    const yAllow = isSeis ? 0.015 : 0.012; // 12 mm normal, 15 mm seismic (IS:2911 / IRC:78)
    const Hdef = (yAllow * 12 * Ep * Ip) / Math.max(1.0, Math.pow(Leq, 3));
    const phiR = clamp(+s.phi || 0, 0, 45) * PI / 180;
    const Kp = Math.pow(Math.tan(PI / 4 + phiR / 2), 2);
    const gamEff = Math.max(6.0, (+s.gam || 18) - (isRiver ? 9.81 : 0));
    const LeEffLat = Math.max(2.0 * Dp, Math.min(Le, 4.5 * Dp));
    const Hsoil = (+s.phi || 0) < 10
      ? (9 * Math.max(10, +s.c || 20) * Dp * Math.min(LeEffLat, 4.0 * Dp)) / 2.5
      : (1.5 * gamEff * Kp * Dp * LeEffLat * LeEffLat) / 2.5;
    // Structural RC pile shaft moment capacity (1.0% Fe500 steel, fixed-head M_pile = 0.55 * H * Leq)
    const AsPile = 0.01 * (PI / 4) * Dp * Dp;
    const fydPile = (typeof FY !== "undefined" ? FY : 500) / 1.15;
    const McapPileUls = 0.50 * AsPile * (fydPile * 1000) * (0.72 * Dp) + 0.10 * Math.max(0, Pavg) * Dp;
    const Hstruct = (McapPileUls / (isSeis ? 1.2 : 1.5)) / Math.max(0.6, 0.55 * Leq);
    const Hallow = Math.max(35, Math.min(Hdef, Hsoil * (isSeis ? 1.25 : 1.0), Hstruct));
    const uLat = Hpile / Hallow;

    // 5. Pile Cap Structural Checks (IRC:112 Flexure, One-Way Shear with 2d/av enhancement, Punching Shear at 2d)
    const dCapMm = Math.max(400, tc * 1000 - 150);
    const dm = dCapMm / 1000;
    const aL = Math.max(0, xMax - cB / 2);
    const aT = Math.max(0, yMax - cL / 2);
    const PuRowL = ny > 1 ? (1.5 * Pmax * (n / ny)) : 0;
    const PuRowT = nx > 1 ? (1.5 * Pmax * (n / nx)) : 0;
    const MuL = aL > 0 ? (PuRowL * aL) / Math.max(1.0, Lx) : 0;
    const MuT = aT > 0 ? (PuRowT * aT) / Math.max(1.0, Ly) : 0;
    const MuCap = Math.max(MuL, MuT, 0.15 * (1.5 * N / Math.max(1, Lx * Ly)) * Math.pow(Math.max(0.4, (Ly - cB) / 2), 2));
    const flCap = typeof rcFlex === "function" ? rcFlex(MuCap, 1000, dCapMm, fck) : { ok: true, Ast: 1500 };
    const aMinCap = typeof astMin === "function" ? astMin(1000, dCapMm, fck) : 0.0013 * 1000 * dCapMm;
    const AstCap = Math.max(Number.isFinite(flCap.Ast) ? flCap.Ast : Infinity, aMinCap);
    const rhoCap = clamp(AstCap / (1000 * dCapMm), 0.0015, 0.02);
    const vcCap = typeof vcOf === "function" ? vcOf(dCapMm, rhoCap, fck) : 0.45;
    // One-way shear on governing cantilever with IRC:112 cl. 10.3.2(5) beta_v = 2d/av (capped 2.5)
    const govLong = MuL >= MuT;
    const avGov = Math.max(0.35 * dm, govLong ? aL : aT);
    const betaV = avGov < 2 * dm ? clamp((2 * dm) / avGov, 1.0, 2.5) : 1.0;
    const fracOutside = avGov > 0.05 ? clamp((avGov + 0.5 * Dp - 0.5 * dm) / Math.max(0.1, Dp), 0.25, 1.0) : 0.0;
    const VuCap = govLong
      ? (aL > 0 ? (PuRowL * fracOutside) / Math.max(1.0, Lx) : 0)
      : (aT > 0 ? (PuRowT * fracOutside) / Math.max(1.0, Ly) : 0);
    const VrdCap = vcCap * dCapMm * betaV; // kN/m
    const uCapShear = VrdCap > 1 ? VuCap / VrdCap : 9.9;
    // Punching shear around column/stem at 2d (IRC:112 cl. 10.4.3 beta & cl. 10.4.4 2d/a)
    const cBeff = nColCap > 1 ? cB : cB;
    const cLeff = nColCap > 1 ? cB : cL;
    const u1Col = (isCircCol || nColCap > 1) ? PI * (cBeff + 4 * dm) : (2 * (cBeff + cLeff) + 4 * PI * dm);
    const NuCol = (1.5 * N) / nColCap;
    const eTotCap = Math.hypot(Ml, Mt) / Math.max(1, N);
    const betaEcc = clamp(1 + 0.6 * (eTotCap / Math.max(0.4, (cBeff + 4 * dm) / 2)), 1.15, 1.45);
    // Piles strictly inside the 2d punching cone reduce net punching shear
    const rCone = (cBeff / 2) + 2 * dm;
    let pilesInCone = 0;
    if (nColCap === 1) {
      for (const [x, y] of coords) {
        if (isCircCol ? (Math.hypot(x, y) <= rCone) : (Math.abs(x) <= cBeff / 2 + 2 * dm && Math.abs(y) <= cLeff / 2 + 2 * dm)) {
          pilesInCone++;
        }
      }
    }
    const VpCol = Math.max(0, NuCol - pilesInCone * (1.5 * Pavg));
    const aPunMin = Math.max(0.4 * dm, Math.min(aL > 0 ? aL : 2 * dm, aT > 0 ? aT : 2 * dm));
    const enhPun = clamp((2 * dm) / aPunMin, 1.0, 2.0);
    const vEdCol = (betaEcc * VpCol) / Math.max(0.1, u1Col * dm * 1000);
    const vRdCol = vcCap * enhPun;
    // Corner pile local punching into cap
    const u1Pile = PI * (Dp + 4 * dm);
    const vEdPile = (1.5 * Pmax) / Math.max(0.1, u1Pile * dm * 1000);
    const vRdPile = vcCap * 1.5;
    const uCapPun = Math.max(vEdCol / Math.max(0.05, vRdCol), vEdPile / Math.max(0.05, vRdPile));
    const uCapFlex = flCap.ok && Number.isFinite(flCap.Ast) ? Math.min(0.98, flCap.u / 0.456) : 1.35;
    const uCapMax = Math.max(uCapFlex, uCapShear, uCapPun);
    const capOk = flCap.ok && uCapShear <= 1.0 && uCapPun <= 1.0;

    // Steel demand for pile cap (bottom + top distribution)
    const rebarKgCap = Math.max(90 * Lx * Ly * tc, (AstCap * 2.4) * 0.00785 * Lx * Ly * 1.15);
    const uAxial = QaEff > 1e-6 ? Pmax / QaEff : 9.9;
    const allowAxial = isSeis ? 1.25 : 1.0;

    const phys = {
      n, nx, ny, Dp, Lx, Ly, tc, sx, sy, edge, edgeX, edgeY, ovhX, ovhY,
      sMinReq, sCodeReq, ovhMinReq, edgeCodeReq, tcMinReq,
      covPileMm: 75, covCapMm: 75, embedMm: 75,
      spacingOk, ovhOk, tcCodeOk,
      etaG, Qa, QaEff,
      N, Nmin, Ml, Mt, Hl, Ht, Pavg, Pmax, Pmin, dPl, dPt,
      Qtens, inTension, uTens,
      Htot, Hpile, Hallow, zf, Leq, uLat,
      MuCap, AstCap, dCapMm, VuCap, VrdCap, betaV, uCapFlex, uCapShear,
      vEdCol, vRdCol, vEdPile, vRdPile, betaEcc, uCapPun, uCapMax, capOk, rebarKgCap,
      uAxial: uAxial / allowAxial,
      ok: (uAxial <= allowAxial + 1e-9) && (!inTension || uTens <= 1.0 + 1e-9) && (uLat <= 1.0 + 1e-9) && capOk && spacingOk && ovhOk && tcCodeOk && Le <= 40,
    };
    f.groupPhys = phys;
    f.etaG = etaG;
    f.QaEff = QaEff;
    f.Pmax = +Pmax.toFixed(1);
    f.Pmin = +Pmin.toFixed(1);
    f.Qtens = Qtens;
    f.Hpile = +Hpile.toFixed(1);
    f.Hallow = +Hallow.toFixed(1);
    f.capCheck = { Mu: +MuCap.toFixed(1), Vu: +VuCap.toFixed(1), Vrd: +VrdCap.toFixed(1), vEd: +Math.max(vEdCol, vEdPile).toFixed(2), vRd: +(vEdCol / Math.max(0.05, vRdCol) >= vEdPile / Math.max(0.05, vRdPile) ? vRdCol : vRdPile).toFixed(2), uMax: +uCapMax.toFixed(3), ok: capOk };
    f.util = +(uAxial / allowAxial).toFixed(4);
    f.rebarKgCap = +rebarKgCap.toFixed(1);
    return phys;
  }

  function _verifyOpenFootingStruct(P0, f, o) {
    if (!f || (f.kind !== "open" && f.kind !== "raft")) return null;
    const fck = Math.max(+(P0 && P0.fckS) || 35, 25);
    const B = Math.max(1.0, +f.B || 4.0);
    const L = Math.max(1.0, +f.Lt || 6.0);
    const t = Math.max(0.4, +f.tf || 1.2);
    const qmax = Math.max(0, +f.qmax || 0);
    const N = Math.max(1, +(o && o.N) || (qmax * B * L * 0.7));
    const Nu = +(o && o.Nu) || 1.5 * N;
    const Ml = Math.abs(+(o && o.Ml) || 0);
    const Mt = Math.abs(+(o && o.Mt) || 0);
    const cB = Math.max(0.4, +(o && o.cB) || 1.2);
    const cL = Math.max(0.4, +(o && o.cL) || Math.min(L * 0.8, 4.0));
    const nCol = Math.max(1, Math.round(+(o && o.nCol) || 1));
    const singleColD = Math.max(0.4, +(o && o.singleColD) || cB);
    const isCircCol = Boolean(o && o.isCircCol);

    // Favorable self-weight uses load factor 1.0 (NEVER 1.5!)
    const qu = Math.max(0, 1.5 * qmax - 1.0 * 25 * t);
    const d0 = Math.max(250, t * 1000 - 75 - 16 - 16);
    let projV = Math.max((B - cB) / 2, (L - cL) / 2, 0.3);
    let Mu = qu * projV * projV / 2, Vq = qu;
    if (o && o.fill != null) {
      const toe = 0.25 * B, heel = Math.max(0, B - toe - cB);
      const qmin = Math.max(0, +(f.qmin != null ? f.qmin : (N / (B * L) - 6 * Ml / (L * B * B))));
      const qh = qmin + (qmax - qmin) * heel / (2 * B);
      // Favorable relieving upward soil pressure qh uses factor 1.0 (IRC:6 Table B.2)
      const net = Math.max(0, 1.35 * (o.fill + 25 * t) - 1.0 * qh);
      const Mtoe = qu * toe * toe / 2, Mheel = net * heel * heel / 2;
      if (Mheel > Mtoe) { Mu = Mheel; Vq = net; projV = heel; } else { Mu = Mtoe; Vq = qu; projV = toe; }
    }
    let fl = typeof rcFlex === "function" ? rcFlex(Mu, 1000, d0, fck) : { ok: true, Ast: 1200, u: 0.2 };
    let Ast = Math.max(Number.isFinite(fl.Ast) ? fl.Ast : Infinity, typeof astMin === "function" ? astMin(1000, d0, fck) : 0.0013 * 1000 * d0);
    let bars = typeof slabBars === "function" ? slabBars(Ast, { maxLayers: 2 }) : { ok: true, lose: 0, dia: 16, s: 150, text: "Ø16 @ 150 c/c" };
    let d = d0 - (bars.lose || 0);
    if (bars.lose > 0 && typeof rcFlex === "function") {
      fl = rcFlex(Mu, 1000, d, fck);
      Ast = Math.max(Number.isFinite(fl.Ast) ? fl.Ast : Infinity, astMin(1000, d, fck));
      bars = slabBars(Ast, { maxLayers: 2 });
    }
    const rho = clamp(Ast / (1000 * d), 0.0013, 0.02);
    const vc = typeof vcOf === "function" ? vcOf(d, rho, fck) : 0.45;
    const Vu = Vq * Math.max(0, projV - d / 1000);
    const Vrd = vc * d;
    let vPun = 0, vRun = vc, u1 = 0, betaPun = 1.15;
    if (o && o.pad) {
      const dm = d / 1000;
      const eTot = Math.hypot(Ml, Mt) / Math.max(1, N);
      betaPun = clamp(1 + 0.6 * (eTot / Math.max(0.35, (singleColD + 4 * dm) / 2)), 1.15, 1.50);
      const qAvgU = Math.max(0, 1.5 * (N / (B * L)) - 1.0 * 25 * t);
      // Group rounded control perimeter at 2d
      const u1Grp = 2 * (cB + cL) + 4 * PI * dm;
      const A1Grp = cB * cL + 4 * dm * (cB + cL) + PI * Math.pow(2 * dm, 2);
      const VpGrp = Math.max(0, Nu - qAvgU * Math.min(B * L, A1Grp));
      const vGrp = (betaPun * VpGrp) / Math.max(0.1, u1Grp * dm * 1000);
      // Single-column local punching check (for multi-column piers or circular column!)
      const u1Col = isCircCol ? PI * (singleColD + 4 * dm) : (4 * singleColD + 4 * PI * dm);
      const A1Col = isCircCol ? (PI / 4) * Math.pow(singleColD + 4 * dm, 2) : (singleColD * singleColD + 8 * dm * singleColD + PI * Math.pow(2 * dm, 2));
      const VpCol = Math.max(0, (Nu / nCol) - qAvgU * Math.min((B * L) / nCol, A1Col));
      const vCol = (betaPun * VpCol) / Math.max(0.1, u1Col * dm * 1000);
      if (vCol >= vGrp) { vPun = vCol; u1 = u1Col; } else { vPun = vGrp; u1 = u1Grp; }
    }
    const Astt = Math.max(typeof astMin === "function" ? astMin(1000, d, fck) : 0.0013 * 1000 * d, 0.4 * (Number.isFinite(Ast) ? Ast : 1200));
    const barsT = typeof slabBars === "function" ? slabBars(Astt, { maxLayers: 1 }) : { ok: true, text: "Ø12 @ 200 c/c" };
    const uFlex = (fl.ok && Number.isFinite(Ast) && bars.ok) ? Math.min(0.98, fl.u / 0.456) : 1.35;
    const uShear = Vrd > 1 ? Vu / Vrd : 9.9;
    const uPun = (o && o.pad) ? (vPun / Math.max(0.05, vRun)) : 0;
    const ok = fl.ok && Number.isFinite(Ast) && bars.ok && Vu <= Vrd && (!(o && o.pad) || vPun <= vRun);
    const rebarKg = Math.max(80 * (f.vol || B * L * t), ((Number.isFinite(Ast) ? Ast : 1500) + Astt) * 0.00785 * 2 * B * L * (f.nUnits || 1) * 1.1);
    const out = { t, d, qu, Mu, Ast, Astt, bars, barsT, fl, vc, Vu, Vrd, vPun, vRun, u1, betaPun, proj: projV, uFlex, uShear, uPun, ok, rebarKg };
    f.structChk = out;
    if (f.kind === "open") f.rebarKg = +rebarKg.toFixed(1);
    return out;
  }

  const _origDesignRaft = typeof designRaft === "function" ? designRaft : null;
  if (_origDesignRaft) {
    window.designRaft = function designRaft(P0, o) {
      const sb = soilOf(P0), fck = Math.max(+(P0 && P0.fckS) || 35, 25);
      const grip = sb.key === "rock" ? 0.6 : 2.0;
      const ov = (o && o.ov) || { m: 1 }, m = ov.m || 1, Mt = (o && o.Mt) || 0, Nu = (o && o.Nu) || 1.5 * o.N;
      const L0 = Math.max(o.dL || 4, 1), L = ov.L || (m > 1 ? Math.ceil(L0 * m * 4 - 1e-9) / 4 : L0);
      let B = o.dB || 3, ok = false;
      for (; B <= 70; B += 0.25) {
        const q = o.N / (B * L) + 6 * o.Ml / (L * B * B) + 6 * Mt / (B * L * L);
        if (o.N / (B * L) <= sb.sbc && q <= 1.25 * sb.sbc && 6 * o.Ml / Math.max(1, o.N) <= B && 6 * Mt / Math.max(1, o.N) <= L) { ok = true; break; }
      }
      const Bauto = B, Lauto = L0;
      B = ov.B || (m > 1 ? Math.ceil(B * m * 4 - 1e-9) / 4 : B);
      const qmax = o.N / (B * L) + 6 * o.Ml / (L * B * B) + 6 * Mt / (B * L * L);
      const qmin = o.N / (B * L) - 6 * o.Ml / (L * B * B) - 6 * Mt / (B * L * L);
      ok = o.N / (B * L) <= sb.sbc && qmax <= 1.25 * sb.sbc && 6 * o.Ml / Math.max(1, o.N) <= B && 6 * Mt / Math.max(1, o.N) <= L;
      const evalT = t => {
        const tmpF = { kind: "raft", B, Lt: L, tf: t, vol: B * L * t, qmax, qmin, nUnits: 1 };
        const st = _verifyOpenFootingStruct(P0, tmpF, Object.assign({}, o, { Nu }));
        return Object.assign({}, st, { good: st.ok });
      };
      let sel = null, last = null;
      for (let t = 0.6; t <= 4.0 + 1e-9; t = Math.round((t + 0.1) * 10) / 10) {
        last = evalT(t);
        if (last.good) { sel = last; break; }
      }
      const tauto = (sel || last).t;
      let s;
      if (ov.T) { s = evalT(ov.T); sel = s.good ? s : null; }
      else if (m > 1) { s = evalT(Math.min(5, Math.round(tauto * m * 10) / 10)); sel = s.good ? s : null; }
      else s = sel || last;
      const t = s.t;
      const autoRun = (ov.B || ov.L || ov.T || m > 1) ? window.designRaft(P0, Object.assign({}, o, { ov: { m: 1 } })) : null;
      const Df = ov.Df ? +ov.Df : (o.isRiver ? Math.max(t + 0.8, (o.scour || 0) + grip) : t + 0.8);
      return {
        kind: "raft", B, Lt: L, tf: t, Df, vol: B * L * t, exc: (B + 1) * (L + 1) * Df * 1.15, pcc: (B + 0.2) * (L + 0.2) * 0.15, form: 2 * (B + L) * t,
        qmax, qmin, sbc: sb.sbc, ok: ok && !!sel, area: B * L,
        rebarKg: s.rebarKg, bars: s.bars, barsT: s.barsT, Ast: s.Ast, Astt: s.Astt, proj: s.proj,
        Mu: s.Mu, Vu: s.Vu, Vrd: s.Vrd, vPun: s.vPun, vRun: s.vRun, u1: s.u1, betaPun: s.betaPun,
        pad: !!o.pad, sel: !!sel, d: s.d, cB: o.cB, cL: o.cL, N: o.N, nUnits: 1, pileRM: 0, pileVol: 0,
        sizeNote: (ov.B || ov.L || ov.T || ov.Df) ? "Size set by you" : m > 1 ? "Auto design plus " + f0v((m - 1) * 100) + " % margin" : "",
        autoDesc: autoRun ? f2v(autoRun.B) + " × " + f2v(autoRun.Lt) + " × " + f2v(autoRun.tf) + " m" : f2v(Bauto) + " × " + f2v(Lauto) + " × " + f2v(tauto) + " m",
      };
    };
  }

  const _origDesignWell = typeof designWell === "function" ? designWell : null;
  if (_origDesignWell) {
    window.designWell = function designWell(P0, o) {
      const s = soilOf(P0), fck = Math.max(+(P0 && P0.fckS) || 35, 25), rock = s.key === "rock", river = !!o.isRiver, scour = Math.max(0, +(o.scour || 0));
      const ov = (o && o.ov) || { m: 1 }, m = ov.m || 1;
      // BUG 5: IRC:78 Cl. 705.3.1 soil well grip = max(2.0 m, (HFL - MSL)/3); Cl. 705.3.2 hard rock sump + dowels = 0.6 m
      const hflScour = (o && numOk(o.dScHfl) && +o.dScHfl > 0)
        ? +o.dScHfl
        : (P0 && numOk(P0._dWellBelowHfl) && +P0._dWellBelowHfl > 0)
          ? +P0._dWellBelowHfl
          : (P0 && numOk(P0._dPierBelowHfl) && +P0._dPierBelowHfl > 0)
            ? +P0._dPierBelowHfl
            : (scour + 2.5);
      const grip = rock ? 0.6 : (river ? Math.max(2.0, +(hflScour / 3.0).toFixed(2)) : 1.5), sbcAllow = 1.25 * s.sbc;
      const bf = river ? (s.key === "dense" ? 1.0 : rock ? 0 : 0.5) : 0;
      const gp = clamp(+s.phi || 0, 0, 45) * PI / 180;
      const Kp = Math.pow(Math.tan(PI / 4 + gp / 2), 2);
      const Ka = Math.pow(Math.tan(PI / 4 - gp / 2), 2);
      const gsub = Math.max(4.0, (+s.gam || 18) - (river ? 9.81 : 0)), cPass = Math.max(0, +s.c || 0);
      const Wref = Math.max(+(o.extL || 6), +((P0 && P0.W) || 8.5));

      const evalWell = (nW, D, Df) => {
        const t = Math.min(1.5, Math.max(0.5, Math.round((0.045 * D + 0.25) * 20) / 20));
        const di = Math.max(1.5, D - 2 * t), Aann = (PI / 4) * (D * D - di * di), Ain = (PI / 4) * di * di;
        const Abase = (PI / 4) * D * D, Z = (PI * D * D * D) / 32;
        const capB = +Math.max((o.extB || 2) + 0.8, D + 0.6).toFixed(2);
        const capL = +Math.max((o.extL || 4) + 0.8, nW * D + (nW - 1) * 1.0 + 0.6).toFixed(2);
        const capT = Math.max(1.5, Math.round(Math.min(2.4, 0.22 * D + 0.6) * 10) / 10);
        const Vcap = capB * capL * capT, hc = 1.8, hp = Math.max(1.5, Math.round(0.25 * di * 10) / 10);
        const Hs = Math.max(1.0, Df), Vcurb = Aann * hc * 1.3, Vst = Aann * Math.max(0, Hs - hc);
        const Vplug = Ain * hp, Vsand = Ain * Math.max(0, Hs - hp - 0.3), wSand = river ? 9 : 18;
        const Wself = (Vst + Vcurb) * 25, Wwell = Wself + Vplug * 24 + Vsand * wSand, Wtot = o.N + Vcap * 25 + nW * Wwell;
        const Nw = Wtot / nW, U = bf * 9.81 * Abase * (river ? Df : 0), Neff = Math.max(0.3 * Nw, Nw - U);
        const Mw = (o.Ml + o.Hh * Df) / nW;
        const qmax = Neff / Abase + Mw / Z, qmin = Neff / Abase - Mw / Z;
        const bc = window.bearingCap(P0, D, D, Df, { shape: "circle", sub: river }), qaCalc = bc.applicable ? bc.qsafe : Infinity;
        // Safe non-negative embedment below scour + IRC:78 Appendix-3 net passive-active (Kp - Ka) resistance
        const de = Math.max(0, Df - scour);
        // Gross allowable bearing at deep caisson base = 1.25 * (net SBC + overburden γ'·min(de, 2D)), capped by IS:6403 1.25*qsafe
        const grossSbcAllow = 1.25 * (s.sbc + (rock ? 0 : gsub * Math.min(de, 2.0 * D)));
        const allow = Math.min(grossSbcAllow, 1.25 * qaCalc);
        const Mres = nW * (D * (0.70 * gsub * Math.max(0.1, Kp - Ka) * de * de * de / 6 + 1.0 * cPass * Math.sqrt(Kp) * de * de));
        const Mapp = o.Ml + o.Hh * Df, latFS = Mres / Math.max(1, Mapp);
        const Zann = (PI / 32) * (Math.pow(D, 4) - Math.pow(di, 4)) / Math.max(0.5, D);
        const sigSt = (Nw / Math.max(0.1, Aann) + Mw / Math.max(0.1, Zann)) / 1000;
        const sigAll = Math.min(0.25 * fck, 6.0);
        const fric = 0.5 * s.fs * PI * D * Math.max(0, Df - 0.5), sinkU = fric / Math.max(1, Wself * 1.5);
        // Include IRC:78 grip length check in well ok!
        const gripOk = de >= grip - 1e-6;
        const ok = qmax <= allow && qmin >= 0 && gripOk && latFS >= 2.0 && sigSt <= sigAll;
        const conc = nW * (Vst + Vcurb) + Vcap;
        const cost = conc * 9000 + nW * (PI / 4) * D * D * Hs * 2600 + nW * (Vplug * 7000 + Vsand * 600);
        return { nW, D, t, di, Df, Hs, hc, hp, grip, Vcurb, Vst, Vplug, Vsand, Vcap, capB, capL, capT, Wself, Wtot, Nw, Neff, U, Mw, qmax, qmin, allow, qaCalc, bc, latFS, Mres, Mapp, sigSt, sigAll, sinkU, ok, gripOk, de, cost };
      };

      const nWs = ov.NW ? [Math.round(ov.NW)] : (Wref > 15 ? [1, 2, 3] : [1, 2]);
      let best = null;
      for (const nW of nWs) {
        const DminRaw = Math.max(3.0, (o.extB || 2.0) + 0.5, ((o.extL || 4.0) - (nW - 1) * 1.0) / nW + 0.4);
        // Prevent oversized twin wells (e.g. 20.8m cap under a 12m deck): bound auto D realistically to deck width Wref!
        const Dlo = Math.ceil(DminRaw * 2) / 2;
        const Dhi = nW === 1
          ? Math.max(12.0, Dlo)
          : Math.max(Dlo, Math.min(8.5, Math.floor(((Wref + 2.5) - (nW - 1) * 1.0) / nW * 2) / 2));
        const Ds = ov.D ? [+ov.D] : (() => { const a = []; for (let D = Dlo; D <= Dhi + 0.001; D += 0.5) a.push(D); return a; })();
        for (const D of Ds) {
          let fin = null;
          if (ov.Df) fin = evalWell(nW, D, +ov.Df);
          else {
            let bestDfCand = null;
            for (let Df = Math.max(scour + grip, 3.0); Df <= scour + grip + 35 + 1e-9; Df += 0.5) {
              const cur = evalWell(nW, D, Df);
              if (cur.ok) { fin = cur; break; }
              const scoreCur = Math.max(cur.qmax / Math.max(1, cur.allow), 2.0 / Math.max(0.05, cur.latFS), cur.qmin < 0 ? 1.5 : 0);
              const scoreBest = bestDfCand ? Math.max(bestDfCand.qmax / Math.max(1, bestDfCand.allow), 2.0 / Math.max(0.05, bestDfCand.latFS), bestDfCand.qmin < 0 ? 1.5 : 0) : Infinity;
              if (scoreCur < scoreBest) bestDfCand = cur;
            }
            if (!fin) fin = bestDfCand;
          }
          if (fin.ok && (!best || !best.ok || fin.cost < best.cost)) best = fin;
          else if (!best) best = fin;
          else if (!best.ok && !fin.ok && (fin.qmax / Math.max(1, fin.allow)) < (best.qmax / Math.max(1, best.allow))) best = fin;
        }
      }
      const auto = best, mSized = !!(ov.NW || ov.D || ov.Df);
      if (m > 1 && !ov.D && !ov.Df && !ov.NW) best = evalWell(best.nW, Math.ceil(best.D * (1 + (m - 1) / 2) * 2) / 2, Math.ceil(best.Df * m * 2) / 2);
      const f = best;
      const rebarKg = 75 * f.nW * f.Vst + 130 * f.nW * f.Vcurb + 100 * f.Vcap;
      const dredge = f.nW * (PI / 4) * f.D * f.D * f.Hs;
      const formA = f.nW * (PI * f.D + PI * f.di) * f.Hs * 0.9;
      return Object.assign(f, {
        kind: "well", B: f.D, Lt: +(f.nW * f.D + (f.nW - 1) * 1.0).toFixed(2), tf: f.capT,
        vol: f.nW * (f.Vst + f.Vcurb) + f.Vcap, rebarKg, dredge, form: formA + 2 * (f.capB + f.capL) * f.capT,
        plugVol: f.nW * f.Vplug, sandVol: f.nW * f.Vsand, capVol: f.Vcap, steinVol: f.nW * (f.Vst + f.Vcurb),
        scour, sbc: s.sbc, area: f.nW * (PI / 4) * f.D * f.D, pileRM: 0, pileVol: 0, exc: f.capB * f.capL * 1.2, pcc: 0, nUnits: 1, N: o.N, rock,
        sizeNote: mSized ? "Size set by you" : m > 1 ? "Auto design plus " + f0v((m - 1) * 100) + " % margin" : "",
        autoDesc: `${auto.nW} × Ø${f1v(auto.D)} m, ${f1v(auto.Df)} m deep`,
      });
    };
  }

  const _origAbutStab = typeof abutStab === "function" ? abutStab : null;
  if (_origAbutStab) {
    window.abutStab = function abutStab(P0, S, ab, f) {
      const s = soilOf(P0);
      const Wb = (P0.W || 8.5) + 0.5;
      const Lw2 = (f && f.Lt) ? +f.Lt : (P0.W || 8.5) + 1.0;
      const B = Math.max(1.5, (f && +f.B) || 4.0);
      const tfUse = Math.max(0.5, (f && +f.tf) || 1.2);
      const H = Math.max(2.5, (ab && +ab.H) || 5.0);
      const ts = Math.max(0.4, (ab && +ab.ts) || 1.0);
      const volUse = (f && +f.vol > 0) ? +f.vol : (Lw2 * B * tfUse);

      // Actual soil & backfill properties (no hardcoded mu=0.5 on soft clay, no hardcoded 1.2m footing!)
      const phiBase = clamp(Number.isFinite(+s.phi) ? +s.phi : 30, 0, 45);
      const phiBf = (s.custom && numOk(P0 && P0.phiOv))
        ? clamp(+P0.phiOv, 15, 42)
        : clamp(phiBase >= 15 ? phiBase : 28, 18, 42);
      const phiBfRad = phiBf * PI / 180;
      const Ka = Math.pow(Math.tan(PI / 4 - phiBfRad / 2), 2);
      const gsDry = Number.isFinite(+s.gam) && +s.gam > 10 ? +s.gam : 18.0;

      // Submergence when inside river or GWT is above footing base
      const gwtZ = s.gwtDepth != null ? +s.gwtDepth : (P0.river ? 0.0 : 99);
      const abSub = Boolean(
        (P0.river && P0._abutSubmerged !== false) || (gwtZ < (f && f.Df ? +f.Df : tfUse + 0.8))
      );
      const Hs = H + tfUse;
      const hwSub = abSub ? clamp(P0.river ? Math.min(Hs * 0.55, (+P0.floodH || 2.5) + tfUse) : Math.max(0, (f && f.Df ? +f.Df : tfUse + 0.8) - gwtZ), 0, Hs) : 0;
      const subFrac = clamp(hwSub / Math.max(1, Hs), 0, 1);
      const gsEff = gsDry - 9.81 * subFrac * 0.65; // effective weighted unit weight over wall height

      // Spill-through open abutment reduces active earth pressure on stem (0.62x); counterfort adds buttress weight
      const abType = String((P0 && P0.abutType) || "wall").toLowerCase();
      const earthMul = abType === "spill" ? 0.62 : 1.0;

      const toe = 0.25 * B, heel = Math.max(0, B - toe - ts);
      const Hso = 0.5 * Ka * gsEff * Hs * Hs * Wb * earthMul;
      const Hsu = Ka * gsDry * 1.2 * Hs * Wb * earthMul;
      // Partial residual hydrostatic thrust if weep holes lag behind flood drawdown (0.25 * hwSub head)
      const Hw = abSub ? (0.5 * 9.81 * Math.pow(0.25 * hwSub, 2) * Wb * earthMul) : 0;
      const Ho = Hso + Hsu + Hw;
      const Mo = Hso * Hs / 3 + Hsu * Hs / 2 + Hw * (0.25 * hwSub / 3);

      // Fix NaN on Long-Span bridges where S.RG / S.RS1 / S.RS2 are undefined!
      const Rdl = (S && numOk(S.RG) && numOk(S.RS1) && numOk(S.RS2))
        ? (+S.RG + +S.RS1 + +S.RS2) / 2
        : (S && numOk(S.Rend) ? (+S.Rend * 0.72) : 400);
      const gcEff = abSub ? (GC - 9.81 * Math.min(1, hwSub / Math.max(0.5, tfUse)) * 0.5) : GC;
      const Vcf = (abType === "counterfort" && H > 5.0 && heel > 0.5) ? (Math.max(2, Math.round(Wb / 3.0)) * 0.40 * 0.5 * heel * H) : 0;
      const W1 = ((ab.Vstem || Wb * H * ts) + (ab.Vdirt || 0.4 * 2.0 * Wb) + Vcf) * GC;
      const W2 = volUse * gcEff;
      const W3 = gsEff * heel * H * Wb;
      const parts = [[Rdl, toe + ts / 2], [W1, toe + ts / 2], [W2, B / 2], [W3, toe + ts + heel / 2]];
      const N = parts.reduce((a, x) => a + x[0], 0);
      const Mr = parts.reduce((a, x) => a + x[0] * x[1], 0);
      const e = B / 2 - (Mr - Mo) / Math.max(1, N);

      // Sliding resistance: mu = min(0.5, tan(phiBase)); cohesive clay (phiBase < 15) adds base adhesion ca*B*L
      const mu = Math.min(0.50, Math.tan(phiBase * PI / 180));
      const ca = phiBase < 15 ? Math.min(0.75 * Math.max(0, +s.c || 0), 40) : 0;
      const Rcoh = ca * B * Lw2;
      const Rslide = mu * N + Rcoh;
      const fsSlide = Rslide / Math.max(1, Ho);

      // Seismic case (Mononobe-Okabe, guarded against phi - theta <= 0 NaN!)
      const Ah = ((typeof ZONE !== "undefined" ? ZONE[P0.zone] : 0.24) / 2) * ((+P0.imp || 1.2) / 2.5) * 2.5;
      const Av = (2 / 3) * Ah;
      const th = Math.atan(Ah / Math.max(0.25, 1 - Av));
      const phiMo = Math.max(th + 0.05, phiBfRad);
      const del = phiMo / 2;
      const moInner = Math.max(0, Math.sin(phiMo + del) * Math.sin(phiMo - th) / Math.max(0.05, Math.cos(del + th)));
      const Kae = Math.pow(Math.cos(phiMo - th), 2) / (Math.cos(th) * Math.cos(del + th) * Math.pow(1 + Math.sqrt(moInner), 2));
      const Pae = 0.5 * Kae * gsEff * (1 - Av) * Hs * Hs * Wb * earthMul;
      const dP = Math.max(0, Pae * Math.cos(del) - Hso);
      const Fi = [W1 * Ah, W2 * Ah, W3 * Ah, Rdl * Ah];
      const ys = [tfUse + H / 2, tfUse / 2, tfUse + H / 2, tfUse + H];
      const sumFi = Fi.reduce((a, x) => a + x, 0);
      const Hs2 = Hso + dP + sumFi + Hw;
      const Mo2 = Hso * Hs / 3 + dP * 0.6 * Hs + Fi.reduce((a, x, k) => a + x * ys[k], 0) + Hw * (0.25 * hwSub / 3);
      const N2 = N * (1 - Av), Mr2 = Mr * (1 - Av);
      const e2 = B / 2 - (Mr2 - Mo2) / Math.max(1, N2);
      const Rslide2 = mu * N2 + 0.85 * Rcoh;
      const fsSlide2 = Rslide2 / Math.max(1, Hs2);

      // Eccentric bearing pressures (static & seismic)
      const qavg = N / (B * Lw2);
      const qmax_st = Math.abs(e) <= B / 6
        ? qavg * (1 + (6 * Math.abs(e)) / B)
        : (2 * N) / (3 * Lw2 * Math.max(0.15 * B, B / 2 - Math.abs(e)));
      const qmin_st = Math.abs(e) <= B / 6 ? qavg * (1 - (6 * Math.abs(e)) / B) : 0;
      const qavg2 = N2 / (B * Lw2);
      const qmax_seis = Math.abs(e2) <= B / 6
        ? qavg2 * (1 + (6 * Math.abs(e2)) / B)
        : (2 * N2) / (3 * Lw2 * Math.max(0.15 * B, B / 2 - Math.abs(e2)));
      const qmin_seis = Math.abs(e2) <= B / 6 ? qavg2 * (1 - (6 * Math.abs(e2)) / B) : 0;

      const fsOT = Mr / Math.max(1, Mo);
      const fsOT2 = Mr2 / Math.max(1, Mo2);
      const ok = fsOT >= 2.0 && fsSlide >= 1.5 && Math.abs(e) <= B / 6 && fsOT2 >= 1.5 && fsSlide2 >= 1.25 && Math.abs(e2) <= B / 3;
      return {
        Wb, Lw2, Ka, gs: gsEff, gsDry, Hs, toe, heel, Hso, Hsu, Hw, Ho, Mo, Rdl, N, Mr, e,
        mu, ca, Rcoh, Rslide, fsSlide, fsOT, qmax_st, qmin_st, qmax_seis, qmin_seis,
        phiBase, phiBf, isSub: abSub, ok,
        seis: { Ah, Av, Kae, Hs2, Mo2, N2, Mr2, e2, Rslide2, fsSlide2, fsOT2 },
      };
    };
  }

  const _origFoundRows = typeof foundRows === "function" ? foundRows : null;
  if (_origFoundRows) {
    window.foundRows = function foundRows(f) {
      if (!f) return [];
      const rows = _origFoundRows(f);
      if (f.kind === "pile") {
        const nU = Math.max(1, Math.round(f.nUnits || 1));
        const totN = (f.n || 4) * nU;
        const shaftM = f.Ltot != null ? Math.max(0, +(f.Ltot - 0.5).toFixed(2)) : ((f.Ls || 0) + (f.Le || 8));
        for (let i = 0; i < rows.length; i++) {
          if (rows[i][0] === "Type" && nU > 1) {
            rows[i][1] = `${totN} bored piles (${nU} × ${f.n}) Ø${f0v((f.Dp || 1.2) * 1000)} mm`;
          } else if (rows[i][0] === "Pile length below cap") {
            rows[i][1] = `${f1v(shaftM)} m below cap (${f1v(f.Le || 0)} m embedded, ${f1v(f.Ltot || shaftM + 0.5)} m incl. 0.5m cut-off)`;
          } else if (rows[i][0] === "Load per pile" && f.Pmax != null) {
            rows[i][1] = `Pmax ${f0v(f.Pmax)} kN (avg ${f0v((f.N || 0) / Math.max(1, f.n || 1))}) of ${f0v(f.QaEff || f.Qa || 0)} kN${f.etaG && f.etaG < 0.995 ? ` (η=${f2v(f.etaG)})` : ""}`;
          }
        }
      }
      return rows;
    };
  }

  const _origHeightProfileFn = typeof heightProfileFn === "function" ? heightProfileFn : null;
  if (_origHeightProfileFn) {
    window.heightProfileFn = function heightProfileFn(P0) {
      if (P0 && Array.isArray(P0._surveyHMap) && P0._surveyHMap.length >= 2) {
        const hm = P0._surveyHMap;
        return x => {
          let best = hm[0], minD = Math.abs(x - hm[0].xRel);
          for (let i = 1; i < hm.length; i++) {
            const d = Math.abs(x - hm[i].xRel);
            if (d < minD) { minD = d; best = hm[i]; }
          }
          if (minD <= 0.15) return Math.max(3.0, best.h);
          for (let i = 0; i < hm.length - 1; i++) {
            if (x >= hm[i].xRel && x <= hm[i + 1].xRel) {
              const u = (x - hm[i].xRel) / Math.max(1e-6, hm[i + 1].xRel - hm[i].xRel);
              return Math.max(3.0, hm[i].h + u * (hm[i + 1].h - hm[i].h));
            }
          }
          return Math.max(3.0, best.h);
        };
      }
      return _origHeightProfileFn(P0);
    };
  }

  // ---------- 4B. Manual & Per-Pier Founding Depth / RL Resolution (v6.32.0 — K-104) ----------
  function pruneStalePierOverrides(P0) {
    if (!P0 || typeof P0 !== "object") return P0;
    let nSp = Math.max(1, Math.round(+P0.spans || 1));
    try {
      if (typeof effectiveSpanCount === "function") nSp = Math.max(1, effectiveSpanCount(P0));
    } catch (_) {}
    const isArchOrBox = P0.type === "boxb" || P0.type === "arch";
    const nPiers = isArchOrBox ? 0 : Math.max(0, nSp - 1);
    const validPierKeys = new Set(Array.from({ length: nPiers }, (_, i) => "P" + (i + 1)));

    if (P0.pierDepths && typeof P0.pierDepths === "object") {
      Object.keys(P0.pierDepths).forEach(k => {
        if (!validPierKeys.has(k)) delete P0.pierDepths[k];
      });
    }
    if (P0.pierCapTops && typeof P0.pierCapTops === "object") {
      Object.keys(P0.pierCapTops).forEach(k => {
        if (!validPierKeys.has(k)) delete P0.pierCapTops[k];
      });
    }
    if (P0.pierOverrides && typeof P0.pierOverrides === "object") {
      Object.keys(P0.pierOverrides).forEach(k => {
        if (!validPierKeys.has(k) || !P0.pierOverrides[k] || typeof P0.pierOverrides[k] !== "object") {
          delete P0.pierOverrides[k];
        } else {
          Object.keys(P0.pierOverrides[k]).forEach(fk => {
            const v = P0.pierOverrides[k][fk];
            if (v === undefined || v === null || v === "") delete P0.pierOverrides[k][fk];
          });
          if (!Object.keys(P0.pierOverrides[k]).length) delete P0.pierOverrides[k];
        }
      });
    }
    if (P0.abutOverrides && typeof P0.abutOverrides === "object") {
      Object.keys(P0.abutOverrides).forEach(k => {
        if ((k !== "A1" && k !== "A2") || !P0.abutOverrides[k] || typeof P0.abutOverrides[k] !== "object") {
          delete P0.abutOverrides[k];
        } else {
          Object.keys(P0.abutOverrides[k]).forEach(fk => {
            const v = P0.abutOverrides[k][fk];
            if (v === undefined || v === null || v === "") delete P0.abutOverrides[k][fk];
          });
          if (!Object.keys(P0.abutOverrides[k]).length) delete P0.abutOverrides[k];
        }
      });
    }
    if (nPiers === 0) {
      if (P0.pierDepthMode === "individual") P0.pierDepthMode = "auto";
      if (P0.pierCapTopMode === "individual") P0.pierCapTopMode = "auto";
      P0.pierOverrides = {};
      P0.pfRl = null;
      delete P0.pfDf;
      delete P0.pfLen;
      P0.pfShaftH = null;
      P0.pfCapBelow = null;
      P0.pfCapRl = null;
    }
    return P0;
  }

  function hasManualPierDepth(P0) {
    if (!P0) return false;
    if (numOk(P0.pfRl)) return true;
    if (numOk(P0.pfDf) && +P0.pfDf > 0) return true;
    if (numOk(P0.pfLen) && +P0.pfLen > 0) return true;
    if (P0.pierDepths && typeof P0.pierDepths === "object") {
      for (const k of Object.keys(P0.pierDepths)) {
        const entry = P0.pierDepths[k];
        if (entry && (numOk(entry.rl) || (numOk(entry.df) && +entry.df > 0))) return true;
      }
    }
    return false;
  }

  function resolvePierDepthForSupport(P0, sl, fP, dfAuto) {
    const modeCfg = (P0 && P0.pierDepthMode) || "auto";
    const gl = sl && numOk(sl.gl_m) ? +sl.gl_m : 0;
    const pName = (sl && sl.name) ? String(sl.name) : "";
    const ovMap = (P0 && P0.pierDepths && typeof P0.pierDepths === "object") ? P0.pierDepths : {};
    const indiv = pName ? ovMap[pName] : null;

    if (modeCfg !== "auto" || hasManualPierDepth(P0)) {
      if (modeCfg === "individual" || (indiv && (numOk(indiv.rl) || (numOk(indiv.df) && +indiv.df > 0)))) {
        if (indiv && numOk(indiv.rl)) {
          const rl = +indiv.rl;
          return { isManual: true, mode: "individual_rl", fRl: +rl.toFixed(3), df: +(gl - rl).toFixed(2), label: "Manual (Per-Pier RL)" };
        }
        if (indiv && numOk(indiv.df) && +indiv.df > 0) {
          const df = +indiv.df;
          return { isManual: true, mode: "individual_df", fRl: +(gl - df).toFixed(3), df: +df.toFixed(2), label: "Manual (Per-Pier Depth)" };
        }
      }
      if (numOk(P0 && P0.pfRl)) {
        const rl = +P0.pfRl;
        return { isManual: true, mode: "uniform_rl", fRl: +rl.toFixed(3), df: +(gl - rl).toFixed(2), label: "Manual (Uniform RL)" };
      }
      if (numOk(P0 && P0.pfDf) && +P0.pfDf > 0) {
        const df = +P0.pfDf;
        return { isManual: true, mode: "uniform_df", fRl: +(gl - df).toFixed(3), df: +df.toFixed(2), label: "Manual (Uniform Depth)" };
      }
      if (fP && fP.kind === "pile" && numOk(P0 && P0.pfLen) && +P0.pfLen > 0) {
        // 0.5 m cut-off embedment is INSIDE the pile cap (not below toe), matching resolveAbutmentFoundingForSupport & foundDepthBelowGL!
        const df = +((fP.capTopBelow || 0) + (fP.tc || 1.5) + (+P0.pfLen)).toFixed(2);
        return { isManual: true, mode: "uniform_len", fRl: +(gl - df).toFixed(3), df: df, label: "Manual (Pile Length)" };
      }
    }
    const dfBase = Number.isFinite(dfAuto) ? +dfAuto : 2.5;
    return { isManual: false, mode: "auto", fRl: +(gl - dfBase).toFixed(3), df: +dfBase.toFixed(2), label: "Auto (IRC:78)" };
  }

  // ---------- 4B-1. Unified Abutment Founding Depth / RL Resolver (v6.87.0 — K-244) ----------
  function hasManualAbutDepth(P0) {
    if (!P0) return false;
    if (P0.abutDepthMode === "auto" && !numOk(P0.afRlL) && !numOk(P0.afRlR) && !(numOk(P0.afDf) && +P0.afDf > 0) && !(numOk(P0.afLen) && +P0.afLen > 0)) {
      return false;
    }
    const riverAware = P0.abutRiverAware !== false;
    if ((!P0.river || riverAware) && (numOk(P0.afRlL) || numOk(P0.afRlR))) return true;
    if (numOk(P0.afDf) && +P0.afDf > 0) return true;
    if (numOk(P0.afLen) && +P0.afLen > 0) return true;
    return false;
  }

  function resolveAbutmentFoundingForSupport(P0, sl, isLeft, fA, dfAuto, riverAwareEff) {
    const modeCfg = (P0 && P0.abutDepthMode) || "auto";
    const gl = sl && numOk(sl.gl_m) ? +sl.gl_m : 0;
    const rlAllowed = !P0 || !P0.river || riverAwareEff;
    const sideRl = isLeft ? (P0 && P0.afRlL) : (P0 && P0.afRlR);

    if (modeCfg !== "auto" || hasManualAbutDepth(P0)) {
      if (rlAllowed && numOk(sideRl)) {
        const rl = +sideRl;
        return {
          isManual: true,
          mode: isLeft ? "individual_rl_L" : "individual_rl_R",
          fRl: +rl.toFixed(3),
          df: +(gl - rl).toFixed(2),
          label: isLeft ? "Manual (A1 RL)" : "Manual (A2 RL)",
        };
      }
      if (numOk(P0 && P0.afDf) && +P0.afDf > 0) {
        const df = +P0.afDf;
        return {
          isManual: true,
          mode: "uniform_df",
          fRl: +(gl - df).toFixed(3),
          df: +df.toFixed(2),
          label: "Manual (Uniform Depth)",
        };
      }
      if (fA && fA.kind === "pile" && numOk(P0 && P0.afLen) && +P0.afLen > 0) {
        const df = +((fA.capTopBelow || 0) + (fA.tc || 1.5) + (+P0.afLen)).toFixed(2);
        return {
          isManual: true,
          mode: "uniform_len",
          fRl: +(gl - df).toFixed(3),
          df: df,
          label: "Manual (Pile Length)",
        };
      }
    }
    const dfBase = Number.isFinite(dfAuto) ? +dfAuto : 2.5;
    return { isManual: false, mode: "auto", fRl: +(gl - dfBase).toFixed(3), df: +dfBase.toFixed(2), label: "Auto (IRC:78)" };
  }

  function applyUniformPierDepthHint(Pcand, refPierGl, fOpt) {
    if (!Pcand || !hasManualPierDepth(Pcand)) return;
    const isPileOpt = String(fOpt || "").startsWith("pile");
    const Dp = fOpt === "pile10" ? 1.0 : fOpt === "pile15" ? 1.5 : fOpt === "pile20" ? 2.0 : 1.2;
    const tcEst = Math.max(1.5, 1.5 * Dp);
    let targetDf = null;
    if (numOk(Pcand.pfRl) && numOk(refPierGl)) {
      targetDf = +(+refPierGl - +Pcand.pfRl).toFixed(2);
    } else if (numOk(Pcand.pfDf) && +Pcand.pfDf > 0) {
      targetDf = +Pcand.pfDf;
    } else if (Pcand.pierDepths && typeof Pcand.pierDepths === "object") {
      const vals = [];
      Object.keys(Pcand.pierDepths).forEach(k => {
        const e = Pcand.pierDepths[k];
        if (!e) return;
        if (numOk(e.df) && +e.df > 0) vals.push(+e.df);
        else if (numOk(e.rl) && numOk(refPierGl)) vals.push(+refPierGl - +e.rl);
      });
      if (vals.length) targetDf = +(vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(2);
    }
    if (targetDf != null && targetDf > 0.3) {
      if (isPileOpt) {
        // Respect explicit pfRl/pfDf/pierDepths over stale pfLen, include capTopBelow, and do NOT subtract 0.5m cut-off!
        const capBelowEst = numOk(Pcand.pfCapBelow)
          ? Math.max(0, +Pcand.pfCapBelow)
          : (numOk(Pcand.pfCapRl) && numOk(refPierGl) ? Math.max(0, +refPierGl - +Pcand.pfCapRl) : (Pcand.river ? 0.0 : 0.50));
        Pcand.pfLen = +Math.max(2.0, targetDf - capBelowEst - tcEst).toFixed(2);
      } else {
        Pcand.pfDf = +Math.max(0.6, targetDf).toFixed(2);
      }
    }
  }

  // ---------- 4B-2. Manual & Per-Pier Pile Cap Top Level / Pier Height Resolution (v6.34.0 — K-108) ----------
  function hasManualPierCapTop(P0) {
    if (!P0) return false;
    const m = P0.pierCapTopMode || "auto";
    if (m === "auto" && !numOk(P0.pfShaftH) && !numOk(P0.pfCapBelow) && !numOk(P0.pfCapRl) && !(P0.pierCapTops && Object.keys(P0.pierCapTops).length)) {
      return false;
    }
    if (numOk(P0.pfShaftH) && +P0.pfShaftH > 0) return true;
    if (numOk(P0.pfCapBelow)) return true;
    if (numOk(P0.pfCapRl)) return true;
    if (P0.pierCapTops && typeof P0.pierCapTops === "object") {
      for (const k of Object.keys(P0.pierCapTops)) {
        const e = P0.pierCapTops[k];
        if (e && ((numOk(e.shaftH) && +e.shaftH > 0) || numOk(e.capBelow) || numOk(e.capRl))) return true;
      }
    }
    return false;
  }

  function _estimatePierCapBotRl(P0, sl, S_or_D, pierCapD) {
    const frl = sl && numOk(sl.frl_m) ? +sl.frl_m : (+(P0 && P0.H) || 8.0);
    const wcT = (numOk(P0 && P0.midasWcMm) ? +P0.midasWcMm : 65) / 1000;
    const dSup = typeof S_or_D === "number"
      ? S_or_D
      : ((S_or_D && (S_or_D.Dsup || S_or_D.D)) || (sl && numOk(sl.frl_m) && numOk(sl.soffit_m) ? (sl.frl_m - sl.soffit_m - wcT) : 1.8));
    const soffit = (sl && numOk(sl.soffit_m)) ? +sl.soffit_m : (frl - wcT - dSup);
    const ptype = String((P0 && P0.pier) || "multi").toLowerCase();
    const capH = numOk(pierCapD) ? +pierCapD : ((P0 && numOk(P0.capD) && +P0.capD >= 0.60 && +P0.capD <= 3.50) ? +P0.capD : (ptype === "hammer" ? 1.85 : ptype === "wall" ? 0.85 : 1.40));
    const pedBrgH = numOk(P0 && P0.midasPedBrgH) ? +P0.midasPedBrgH : 0.55;
    const zCapTopLow = (sl && numOk(sl.z_cap_top_low_m))
      ? +sl.z_cap_top_low_m
      : ((sl && numOk(sl.brg_seat_rl_m)) ? +sl.brg_seat_rl_m : +(soffit - pedBrgH).toFixed(3));
    return +(zCapTopLow - capH).toFixed(3);
  }

  function resolvePierCapTopForSupport(P0, sl, fP, zCapBot) {
    const gl = sl && numOk(sl.gl_m) ? +sl.gl_m : 0;
    const pName = (sl && sl.name) ? String(sl.name) : "";
    const kind = (fP && fP.kind) || (String((P0 && P0.foundPier) || "").startsWith("pile") ? "pile" : (P0 && P0.foundPier === "well" ? "well" : "pile"));
    const defCapBelow = kind === "well" ? -0.15 : ((P0 && P0.river) ? 0.0 : 0.50);
    const defCapRl = kind === "open" || kind === "raft"
      ? +(((sl && numOk(sl.founding_rl_m)) ? +sl.founding_rl_m : (gl - 2.5)) + ((fP && fP.tf) || 1.2)).toFixed(3)
      : +(gl - defCapBelow).toFixed(3);
    const maxCapRl = +(zCapBot - 1.20).toFixed(3);

    const modeCfg = (P0 && P0.pierCapTopMode) || "auto";
    const ovMap = (P0 && P0.pierCapTops && typeof P0.pierCapTops === "object") ? P0.pierCapTops : {};
    const indiv = pName ? ovMap[pName] : null;

    const finish = (rawCapRl, isMan, modeTag, lbl) => {
      const capRl = +Math.min(maxCapRl, rawCapRl).toFixed(3);
      const shaftH = +Math.max(1.20, zCapBot - capRl).toFixed(2);
      const capBelow = +(gl - capRl).toFixed(2);
      return { isManual: isMan, mode: modeTag, capTopRl: capRl, capBelowGl: capBelow, shaftH, zCapBot, label: lbl };
    };

    if (modeCfg !== "auto" || hasManualPierCapTop(P0)) {
      if (modeCfg === "individual" || (indiv && ((numOk(indiv.shaftH) && +indiv.shaftH > 0) || numOk(indiv.capBelow) || numOk(indiv.capRl)))) {
        if (indiv && numOk(indiv.capRl)) {
          return finish(+indiv.capRl, true, "individual_cap_rl", "Manual (Per-Pier Cap RL)");
        }
        if (indiv && numOk(indiv.capBelow)) {
          return finish(gl - (+indiv.capBelow), true, "individual_cap_below", "Manual (Per-Pier Cap Depth)");
        }
        if (indiv && numOk(indiv.shaftH) && +indiv.shaftH > 0) {
          return finish(zCapBot - (+indiv.shaftH), true, "individual_shaft_h", "Manual (Per-Pier Height)");
        }
      }
      if (numOk(P0 && P0.pfCapRl)) {
        return finish(+P0.pfCapRl, true, "uniform_cap_rl", "Manual (Uniform Cap RL)");
      }
      if (numOk(P0 && P0.pfCapBelow)) {
        return finish(gl - (+P0.pfCapBelow), true, "uniform_cap_below", "Manual (Uniform Cap Depth)");
      }
      if (numOk(P0 && P0.pfShaftH) && +P0.pfShaftH > 0) {
        return finish(zCapBot - (+P0.pfShaftH), true, "uniform_shaft_h", "Manual (Uniform Pier Height)");
      }
    }
    return finish(defCapRl, false, "auto", "Auto (At Bed)");
  }

  function _governingCustomCapBelowGL(P0, S, geo, isRiver) {
    if (!hasManualPierCapTop(P0)) return null;
    const defBelow = isRiver ? 0.0 : 0.50;
    const D = (S && (S.Dsup || S.D)) || 1.8;
    const ptype = String((P0 && P0.pier) || "multi").toLowerCase();
    const capD = (P0 && numOk(P0.capD) && +P0.capD >= 0.60 && +P0.capD <= 3.50) ? +P0.capD : (ptype === "multi" ? 1.5 : ptype === "single" ? 1.8 : ptype === "hammer" ? 2.2 : 0.85);
    const brg = 0.6;
    const hBase = (geo && geo.H) || (P0 && P0.H) || 8.0;
    const zCapBotRel = hBase - D - brg - capD; // height of cap bottom above GL
    // Resolve TRUE river/site GL datum (never hardcode glRef = 0.0 in Survey mode or custom-FRL mode!)
    let glRef = 0.0;
    if (P0 && numOk(P0._refPierGl)) {
      glRef = +P0._refPierGl;
    } else if (geo && numOk(geo.gl)) {
      glRef = +geo.gl;
    } else if (P0 && P0.crossingMode === "survey" && Array.isArray(P0.surveyPts) && P0.surveyPts.length >= 2) {
      const gls = P0.surveyPts.map(pt => pt && pt.gl).filter(numOk).map(Number);
      if (gls.length) glRef = Math.min(...gls);
    } else if (P0 && numOk(P0.GL)) {
      glRef = +P0.GL;
    } else if (P0 && numOk(P0.frl) && P0.type !== "boxb") {
      glRef = +(+P0.frl - (+P0.H || 8.0)).toFixed(3);
    }
    const pierGlMap = (P0 && P0._pierGlMap && typeof P0._pierGlMap === "object") ? P0._pierGlMap : null;
    const vals = [];
    if (P0.pierCapTopMode === "individual" && P0.pierCapTops && typeof P0.pierCapTops === "object") {
      Object.keys(P0.pierCapTops).forEach(k => {
        const e = P0.pierCapTops[k];
        if (!e) return;
        const glHere = (pierGlMap && numOk(pierGlMap[k])) ? +pierGlMap[k] : glRef;
        if (numOk(e.capBelow)) vals.push(+e.capBelow);
        else if (numOk(e.shaftH) && +e.shaftH > 0) vals.push(+e.shaftH - zCapBotRel);
        else if (numOk(e.capRl)) vals.push(glHere - (+e.capRl));
      });
    }
    if (!vals.length) {
      if (numOk(P0.pfCapBelow)) vals.push(+P0.pfCapBelow);
      else if (numOk(P0.pfShaftH) && +P0.pfShaftH > 0) vals.push(+P0.pfShaftH - zCapBotRel);
      else if (numOk(P0.pfCapRl)) vals.push(glRef - (+P0.pfCapRl));
    }
    if (!vals.length) return null;
    return { maxBelow: Math.max(...vals), avgBelow: vals.reduce((a, b) => a + b, 0) / vals.length, defBelow, glRef };
  }

  // Re-verify Pier P-M, slenderness, self-weight, and concrete/formwork BOQ whenever post-sizing overrides mutate pier dimensions or base depth!
  function _recheckPierSection(P0, S, pOut, isRiver) {
    if (!pOut || !pOut.best || typeof pmCurve !== "function" || typeof mrdAt !== "function") return;
    const b = pOut.best;
    const ptLow = String(pOut.ptype || (P0 && P0.pier) || "multi").toLowerCase();
    const isCirc = Boolean(pOut.isCirc);
    const nCol = Math.max(1, Math.round(pOut.nCol || 1));
    const d = Math.max(0.5, +b.d || 1.2);
    const Lw = Math.max(1.5, +(pOut.Lw || (ptLow === "wall" ? Math.max(4, (P0.W || 8.5) - 2) : 4.0)));
    const hcol = Math.max(2.0, +b.hcol || 4.5);
    const Hbase = Math.max(3.0, +b.Hbase || (hcol + 3.0));
    const baseBelow = +(b.baseBelow || 0);
    const Lcap = Math.max(2.0, +(b.Lcap || Lw));
    const bc = Math.max(d + 0.4, +(b.bc || d + 0.8));
    const capD = Math.max(0.4, +(pOut.capD || 1.4));
    const fck = Math.max(25, +(P0 && P0.fckS) || 35);
    const D = (S && (S.Dsup || S.D)) || 1.6;

    const stepBenchM = (pOut.seatGeom && pOut.seatGeom.is_stepped_cap && pOut.seatGeom.cap_step_m > 0.01) ? +pOut.seatGeom.cap_step_m : 0;
    const stepBenchVol = stepBenchM > 0 ? +(0.5 * bc * Lcap * stepBenchM).toFixed(3) : 0;
    const stepBenchForm = stepBenchM > 0 ? +((Lcap + bc) * stepBenchM).toFixed(2) : 0;
    b.VcapStep = stepBenchVol;
    b.formStep = stepBenchForm;

    if (ptLow === "multi") {
      b.Vcol = +(nCol * (PI / 4) * d * d * hcol).toFixed(3);
      b.Vcap = +(bc * capD * Lcap * 0.9 + stepBenchVol).toFixed(3);
      b.form = +(nCol * PI * d * hcol + 2 * (Lcap + bc) * capD * 0.9 + Lcap * bc + stepBenchForm).toFixed(2);
    } else if (ptLow === "single" || ptLow === "circ") {
      b.Vcol = +((PI / 4) * d * d * hcol).toFixed(3);
      b.Vcap = +(bc * capD * Lcap * 0.85 + stepBenchVol).toFixed(3);
      b.form = +(PI * d * hcol + 2 * (Lcap + bc) * capD * 0.85 + Lcap * bc + stepBenchForm).toFixed(2);
    } else if (ptLow === "wall") {
      b.Vcol = +(d * Lw * hcol).toFixed(3);
      b.Vcap = +(bc * Lw * capD * 0.88 + stepBenchVol).toFixed(3);
      b.form = +(2 * (Lw + d) * hcol + 2 * (Lw + bc) * capD + stepBenchForm).toFixed(2);
    } else {
      b.Vcol = +(Lw * d * hcol).toFixed(3);
      const capDBoq = pOut.capD_manual ? capD : Math.min(1.6, capD);
      b.Vcap = +(Lcap * capDBoq * bc + stepBenchVol).toFixed(3);
      b.form = +(2 * (Lw + d) * hcol + 2 * (Lcap + bc) * capDBoq + Lcap * bc + stepBenchForm).toFixed(2);
    }
    const Wp = (b.Vcol + b.Vcap) * GC;
    const RD = pOut.RD || 0, RLL = pOut.RLL || 0, Nu0 = pOut.Nu0 || (1.35 * RD + 1.5 * RLL);
    const Nbasic = Nu0 + 1.35 * Wp, Nseis = RD + Wp + 0.2 * RLL;
    const secArea = isCirc ? (PI / 4) * d * d : d * Lw;
    const sec = isCirc ? { shape: "circ", D: d } : { shape: "rect", b: Lw, h: d };
    const l0 = 2 * hcol, eadd = (l0 * l0) / (2000 * d), e0 = Math.max(0.02, hcol / 500 + d / 30);
    const Ah = b.Ah || (((typeof ZONE !== "undefined" ? ZONE[P0.zone] : 0.24) / 2) * ((+P0.imp || 1.2) / 2.5) * 2.5);
    const Av = (2 / 3) * Ah;
    const Fbr = b.Fbr || 0, Mbr = Fbr * (Hbase + 1.2);
    const Ms = Ah * ((RD + 0.2 * RLL) * Hbase + Wp * Hbase / 2);
    const Lsp = (S && S.L) || 30, pz = typeof windPz === "function" ? windPz(P0) : 1.0;
    const hDeck = Math.max(1.5, Hbase - D / 2), wpw = isCirc ? nCol * d : d;
    const FwSup = pz * 2.6 * Lsp * (D + 1.1), FwLive = 3.0 * Lsp, FwPier = pz * 2.4 * wpw * hcol;
    const Mwind = FwSup * hDeck + FwLive * (Hbase + 1.5) + FwPier * hcol / 2;
    const Vw = isRiver
      ? (P0._vEffHyd != null && Number.isFinite(+P0._vEffHyd) ? Math.max(0, +P0._vEffHyd) : (+P0.floodV > 0 ? +P0.floodV : 3.0))
      : 0;
    const Vmax = Math.SQRT2 * Vw; // IRC:6 Cl. 210.3: max surface velocity = sqrt(2) * V_mean
    const hw = b.hw || (+P0.floodH > 0 ? +P0.floodH : Math.max(1, Math.min(0.6 * (Hbase - baseBelow), Hbase - baseBelow - D - 1)));
    const _shpCw = (typeof window !== "undefined" && window.DLComponentShapes && typeof window.DLComponentShapes.get === "function")
      ? String((window.DLComponentShapes.get() || {}).pier_wall_cutwater || "semicircular").toLowerCase()
      : "semicircular";
    const Kw = isCirc ? 0.66 : (_shpCw === "semicircular" ? 0.66 : (_shpCw === "pointed" ? 0.78 : 1.5));
    // HYD-02: IRC:6 Cl. 210.3 P = 52*K*V^2 kg/m^2 = 0.510*K*V_max^2 kN/m^2 (fixes 10x 0.052 t/m^2 bug!)
    // IRC:6 Cl. 210.4 triangular pressure peaks at HFL -> centroid lever arm = 2*hw/3 above bed/base
    const Ps = 0.510 * Kw * Vmax * Vmax;
    const Fwc = isRiver ? 0.5 * Ps * hw * wpw : 0;
    const Mwc = Fwc * (baseBelow + (2 / 3) * hw);
    const Ntw = 1.35 * ((S && (S.RG + S.RS1)) || RD * 0.9) + 1.75 * ((S && S.RS2) || RD * 0.1) + 1.15 * RLL + 1.35 * Wp;
    const mUnbalDl = Math.abs(+(pOut.M_unbal_dl || 0));
    const mUnbalLl = Math.abs(+(pOut.M_unbal_ll || 0));
    const mUnbalUls = 1.35 * mUnbalDl + 1.50 * mUnbalLl;
    const MEd1 = Math.max(1.5 * Mbr + mUnbalUls + Nbasic * eadd, Nbasic * e0);
    const Msr = (isCirc ? 1.044 : 1) * Ms, MEd2 = Math.max(Msr + mUnbalDl + Nseis * eadd * 0.5, Nseis * e0);
    const MEd3 = Math.max(1.5 * Mwind + Ntw * eadd, Ntw * e0);
    const MEd4 = Math.max(1.5 * Mwc + Ntw * eadd, Ntw * e0);
    const nDiv = isCirc ? nCol : 1;
    const cN1 = Nbasic / nDiv, cN2 = Nseis / nDiv, cM1 = MEd1 / nDiv, cM2 = MEd2 / nDiv;
    const cN2a = (Nseis * (1 + Av)) / nDiv, cN2b = ((RD + Wp) * (1 - Av) + 0.2 * RLL) / nDiv;
    const cN3 = Ntw / nDiv, cM3 = isCirc ? MEd3 / nDiv : 0;
    // HYD-02: Apply water current moment to ALL pier types (multi, single, hammer, wall — never zeroed on wall/hammer!)
    const cM4 = Fwc > 0 ? MEd4 / nDiv : 0;
    pOut.waterCurrent = {
      vMean: +Vw.toFixed(3),
      vMax: +Vmax.toFixed(3),
      Kw,
      pMaxKpa: +Ps.toFixed(2),
      hw: +hw.toFixed(2),
      FwcKn: +Fwc.toFixed(1),
      MwcKnm: +Mwc.toFixed(1),
    };

    let found = null, fit = null;
    const rhos = typeof RHOS !== "undefined" ? RHOS : [0.008, 0.01, 0.0125, 0.015, 0.02, 0.025, 0.03, 0.04];
    for (const rho of rhos) {
      const As = rho * secArea * 1e6, curve = pmCurve(sec, fck, As);
      const r1 = mrdAt(curve, cN1), r2 = Math.min(mrdAt(curve, cN2), mrdAt(curve, cN2a), mrdAt(curve, cN2b)), r3 = mrdAt(curve, cN3);
      if (r1 >= cM1 && r2 >= cM2 && r3 >= cM3 && r3 >= cM4) {
        found = { rho, As, r1, r2, r3, curve };
        fit = isCirc ? colBarsCirc(As, d * 1000) : colBarsRect(As, Lw * 1000);
        break;
      }
    }
    if (!fit) {
      const AsMax = 0.04 * secArea * 1e6;
      fit = isCirc ? colBarsCirc(AsMax, d * 1000) : colBarsRect(AsMax, Lw * 1000);
    }
    Object.assign(b, {
      Wp, Nbasic, Nseis, MEd1, MEd2, MEd3, MEd4, cN1, cN2, cM1, cM2, cN3, cM3, cM4, cN2a, cN2b,
      Av, FwSup, FwLive, FwPier, Mwind, Vw, hw, Kw, Ps, Fwc, Mwc, Ntw, hDeck, wpw, secArea, sec,
      l0, eadd, e0, Mbr, Ms, Fbr, Ah, found, fit, nDiv, MtTot: Math.max(Mwind, Mwc, 0.3 * Ms),
    });
    pOut.Wtot = RD + RLL + Wp;
    pOut.Nunit = (pOut.Wtot * 1.10) / Math.max(1, pOut.nUnits || 1);
  }

  function _factorPileGrid(nMan) {
    const nReq = Math.max(1, Math.round(nMan));
    if (nReq === 1) return { nx: 1, ny: 1, n: 1 };
    if (nReq === 2) return { nx: 2, ny: 1, n: 2 };
    if (nReq === 3) return { nx: 3, ny: 1, n: 3 };
    if (nReq === 4) return { nx: 2, ny: 2, n: 4 };
    if (nReq === 5) return { nx: 3, ny: 2, n: 5 }; // exact 5-pile quincunx (never silently turns 5 into 6!)
    for (let d = Math.floor(Math.sqrt(nReq)); d >= 2; d--) {
      if (nReq % d === 0) return { nx: nReq / d, ny: d, n: nReq };
    }
    // Non-factorable prime >= 7: keep exact n = nReq inside compact bounding grid
    const ny = Math.max(2, Math.min(4, Math.floor(Math.sqrt(nReq))));
    const nx = Math.max(ny, Math.ceil(nReq / ny));
    return { nx, ny, n: nReq };
  }

  // K-249: Wrap combinePierS & analyzeOne cleanly (without touching base HTML!) to preserve per-span geometry & unbalanced adjacent-span loads
  const _origCombinePierS = typeof combinePierS === "function" ? combinePierS : null;
  if (_origCombinePierS) {
    window.combinePierS = function combinePierS(Sl, Sr, contFlag) {
      const c = _origCombinePierS(Sl, Sr, contFlag);
      if (c && Sl && Sr) {
        c._left = Sl;
        c._right = Sr;
        const lL = Number(Sl._len || Sl.L || 25);
        const lR = Number(Sr._len || Sr.L || 25);
        c.L = +((lL + lR) / 2).toFixed(3);
        const spanWL = (Sl.nG >= 2 && Sl.sp > 0) ? (Sl.nG - 1) * Sl.sp : 0;
        const spanWR = (Sr.nG >= 2 && Sr.sp > 0) ? (Sr.nG - 1) * Sr.sp : 0;
        if (spanWR > spanWL && Sr.nG) {
          c.nG = Sr.nG;
          c.sp = Sr.sp || 0;
        } else if (Sl.nG) {
          c.nG = Sl.nG;
          c.sp = Sl.sp || 0;
        } else if (Sr.nG) {
          c.nG = Sr.nG;
          c.sp = Sr.sp || 0;
        }
        c.bw = Math.max(Number(Sl.bw || 0), Number(Sr.bw || 0)) || c.bw;
      }
      return c;
    };
  }

  function _packSpanDetails(spanS, Pfallback) {
    if (!Array.isArray(spanS)) return [];
    return spanS.map((Si, i) => ({
      i,
      len: Si._len != null ? Si._len : (Si.L || 25),
      type: Si._type || Si.type || (Pfallback && Pfallback.type) || "tbeam",
      D: Si.D,
      Dsup: Si.Dsup || Si.D,
      ds: Si.ds,
      nG: Si.nG || 1,
      sp: Si.sp || 0,
      bw: Si.bw || 0,
      nb: Si.nb || Si.nG || 2,
      Rb: Si.Rb || 0,
      RG: Si.RG || 0,
      RS1: Si.RS1 || 0,
      RS2: Si.RS2 || 0,
      RLL: Si.RLL || 0,
      sec: Si.sec || null,
      cells: Si.cells || null,
      Wb: Si.Wb || null,
      tw: Si.tw || null,
      trussH: Si.trussH || null,
      through: Si.through,
      bt: Si.bt || null,
      nd: Si.nd || null,
      st: Si.st || null,
      pass: Si.pass,
    }));
  }

  const _PIER_OV_SIZE_KEYS = ["pfB", "pfL", "pfT", "pfN", "pfNl", "pfNt", "pfLen", "pfNW", "pfD", "pfDf", "pfPitch", "pfOvh"];
  const _ABUT_OV_SIZE_KEYS = ["afB", "afL", "afT", "afN", "afNl", "afNt", "afLen", "afNW", "afD", "afDf", "afPitch", "afOvh"];

  function _cleanOvObj(raw) {
    const out = {};
    if (!raw || typeof raw !== "object") return out;
    Object.keys(raw).forEach(k => {
      const v = raw[k];
      if (v !== undefined && v !== null && v !== "") out[k] = v;
    });
    return out;
  }

  function _foundCodeOfFnd(fObj, fallbackCode) {
    if (!fObj) return fallbackCode || "pile12";
    if (fObj.kind === "open") return "open";
    if (fObj.kind === "raft") return "raft";
    if (fObj.kind === "well") return "well";
    if (fObj.kind === "pile") {
      const dp10 = Math.round((Number(fObj.Dp) || 1.2) * 10);
      return [10, 12, 15, 20].includes(dp10) ? ("pile" + dp10) : "pile12";
    }
    return fallbackCode || "pile12";
  }

  function _emitMixedFoundBOQ(Qarr, grpName, fndList, isRock, gS, isAbutGrp) {
    const qPush = (key, name, qty, unit, extra) => {
      if (qty > 1e-6 && Number.isFinite(qty)) Qarr.push(Object.assign({ grp: grpName, key, name, qty, unit }, extra || {}));
    };
    let openAgg = null, raftAgg = null, wellAgg = null;
    const pileByDp = {};
    fndList.forEach(f => {
      if (!f) return;
      if (f.kind === "open") {
        if (!openAgg) openAgg = { vol: 0, rebarKg: 0, form: 0, pcc: 0, exc: 0 };
        openAgg.vol += (f.vol || 0);
        openAgg.rebarKg += (f.rebarKg || (isAbutGrp ? 85 : 80) * (f.vol || 0));
        openAgg.form += (f.form || 0);
        openAgg.pcc += (f.pcc || 0);
        openAgg.exc += (f.exc || 0);
      } else if (f.kind === "raft") {
        if (!raftAgg) raftAgg = { vol: 0, rebarKg: 0, form: 0, pcc: 0, exc: 0 };
        raftAgg.vol += (f.vol || 0);
        raftAgg.rebarKg += (f.rebarKg || (isAbutGrp ? 85 : 80) * (f.vol || 0));
        raftAgg.form += (f.form || 0);
        raftAgg.pcc += (f.pcc || 0);
        raftAgg.exc += (f.exc || 0);
      } else if (f.kind === "well") {
        if (!wellAgg) wellAgg = { steinVol: 0, capVol: 0, plugVol: 0, rebarKg: 0, form: 0, dredge: 0, sandVol: 0, exc: 0 };
        wellAgg.steinVol += (f.steinVol || 0);
        wellAgg.capVol += (f.capVol || 0);
        wellAgg.plugVol += (f.plugVol || 0);
        wellAgg.rebarKg += (f.rebarKg || 0);
        wellAgg.form += (f.form || 0);
        wellAgg.dredge += (f.dredge || 0);
        wellAgg.sandVol += (f.sandVol || 0);
        wellAgg.exc += (f.exc || 0);
      } else if (f.kind === "pile") {
        const dpKey = (Number(f.Dp) || 1.2).toFixed(2);
        if (!pileByDp[dpKey]) pileByDp[dpKey] = { Dp: +dpKey, vol: 0, rebarCapKg: 0, form: 0, pcc: 0, exc: 0, pileRM: 0, soilLen: 0, pileVol: 0 };
        const a = pileByDp[dpKey];
        a.vol += (f.vol || 0);
        const capKg = Number(f.rebarKg || f.rebarKgCap || 0);
        const capKgTot = (!f.rebarKg && f.rebarKgCap && (f.nUnits || 1) > 1) ? capKg * (f.nUnits || 1) : capKg;
        a.rebarCapKg += (capKgTot > 0 ? capKgTot : (isAbutGrp ? 85 : 90) * (f.vol || 0));
        a.form += (f.form || 0);
        a.pcc += (f.pcc || 0);
        a.exc += (f.exc || 0);
        a.pileRM += (f.pileRM || 0);
        a.soilLen += (f.n || 0) * (f.Ls || 0) * (f.nUnits || 1);
        a.pileVol += (f.pileVol || 0);
      }
    });
    if (openAgg && openAgg.vol > 1e-6) {
      qPush("c" + gS, "Footing concrete M" + gS, openAgg.vol, "m³");
      qPush("rebar", "Footing reinforcement", openAgg.rebarKg / 1000, "MT");
      qPush("form", "Footing formwork", openAgg.form, "m²");
      qPush("pcc", "Lean concrete M15", openAgg.pcc, "m³");
      qPush(isRock ? "excR" : "excS", isRock ? "Excavation in rock" : "Excavation in soil", openAgg.exc, "m³");
    }
    if (raftAgg && raftAgg.vol > 1e-6) {
      qPush("c" + gS, "Raft concrete M" + gS, raftAgg.vol, "m³");
      qPush("rebar", "Raft reinforcement (designed)", raftAgg.rebarKg / 1000, "MT");
      qPush("form", "Raft formwork", raftAgg.form, "m²");
      qPush("pcc", "Lean concrete M15", raftAgg.pcc, "m³");
      qPush(isRock ? "excR" : "excS", isRock ? "Excavation in rock" : "Excavation in soil", raftAgg.exc, "m³");
    }
    if (wellAgg) {
      if (typeof wellQuantities === "function") {
        const qWrap = (g, k, n, qty, u, ex) => qPush(k, n, qty, u, ex);
        wellQuantities(qWrap, grpName, wellAgg, 1, isRock, gS);
      } else {
        qPush("c" + gS, "Well steining & cap concrete M" + gS, wellAgg.steinVol + wellAgg.capVol, "m³");
        qPush("c20", "Well bottom plug concrete M20", wellAgg.plugVol, "m³");
        qPush("rebar", "Well reinforcement", wellAgg.rebarKg / 1000, "MT");
        qPush("form", "Well formwork", wellAgg.form, "m²");
        qPush("dredge", "Well sinking / dredging", wellAgg.dredge, "m³");
        qPush("sand", "Sand filling in wells", wellAgg.sandVol, "m³");
        qPush(isRock ? "excR" : "excS", isRock ? "Excavation in rock" : "Excavation in soil", wellAgg.exc, "m³");
      }
    }
    Object.keys(pileByDp).forEach(dpK => {
      const pAgg = pileByDp[dpK];
      const soilRM = isRock ? pAgg.soilLen : pAgg.pileRM;
      const rockRM = isRock ? Math.max(0, pAgg.pileRM - pAgg.soilLen) : 0;
      qPush("c" + gS, "Pile cap concrete M" + gS, pAgg.vol, "m³");
      qPush("rebar", "Pile cap reinforcement", pAgg.rebarCapKg / 1000, "MT");
      qPush("form", "Pile cap formwork", pAgg.form, "m²");
      qPush("pcc", "Lean concrete M15", pAgg.pcc, "m³");
      qPush(isRock ? "excR" : "excS", isRock ? "Excavation in rock" : "Excavation in soil", pAgg.exc, "m³");
      if (soilRM > 1e-6) qPush("boreS", "Boring pile Ø" + f0v(pAgg.Dp * 1000) + " in soil", soilRM, "RM", { Dp: pAgg.Dp });
      if (rockRM > 1e-6) qPush("boreR", "Socketing pile Ø" + f0v(pAgg.Dp * 1000) + " in rock", rockRM, "RM", { Dp: pAgg.Dp, rock: true });
      qPush("pileC", "Pile concrete M" + gS + " (tremie)", pAgg.pileVol, "m³");
      qPush("rebar", "Pile reinforcement (100 kg/m³)", 100 * pAgg.pileVol / 1000, "MT");
    });
  }

  function _applyPerSupportOverrides(rOut, P0, spanS, contFlag, HatFn, spanXArr) {
    if (!rOut || !P0 || P0.type === "boxb") return rOut;
    const pOvs = (P0.pierOverrides && typeof P0.pierOverrides === "object") ? P0.pierOverrides : {};
    const aOvs = (P0.abutOverrides && typeof P0.abutOverrides === "object") ? P0.abutOverrides : {};
    const gS = +P0.fckS || 35;
    const effS = computeBoreholeSoil(P0);
    const isRock = ((effS && effS.key) || P0.soil) === "rock";
    const sx = (Array.isArray(spanXArr) && spanXArr.length >= 2) ? spanXArr : buildExpectedSpanX(P0, rOut);
    const nS = Math.max(1, rOut.nS || (sx.length - 1));
    const HatUse = typeof HatFn === "function" ? HatFn : (typeof heightProfileFn === "function" ? heightProfileFn(P0) : (() => +P0.H || 8));

    // 1. Per-Pier Overrides (P1..Pn)
    if (Array.isArray(rOut.piers) && rOut.piers.length > 0 && !rOut.long) {
      let anyPierOv = false;
      const basePierFoundCode = (P0.foundPier && P0.foundPier !== "auto")
        ? P0.foundPier
        : (rOut._basePierFoundCode || (rOut._basePierFoundCode = _foundCodeOfFnd(rOut.pier && rOut.pier.fnd, P0.found)));
      for (let i = 0; i < rOut.piers.length; i++) {
        const pName = "P" + (i + 1);
        const ov = _cleanOvObj(pOvs[pName]);
        if (Object.keys(ov).length > 0) {
          anyPierOv = true;
          const P_pier = Object.assign({}, P0);
          const fCode = (ov.foundPier && ov.foundPier !== "auto") ? ov.foundPier : basePierFoundCode;
          if (ov.foundPier && ov.foundPier !== "auto" && ov.foundPier !== basePierFoundCode) {
            _PIER_OV_SIZE_KEYS.forEach(sk => { delete P_pier[sk]; });
          }
          P_pier.found = fCode;
          P_pier.foundPier = fCode;
          Object.keys(ov).forEach(k => {
            if (k === "foundPier" && ov[k] === "auto") return;
            P_pier[k] = ov[k];
          });
          if (ov.pierD != null) { P_pier.pierD = +ov.pierD; P_pier.pColD = +ov.pierD; }
          if (ov.pierCols != null) P_pier.pierCols = Math.round(+ov.pierCols);
          if (ov.seatMode) P_pier._seatModeOv = ov.seatMode;
          if (ov.pfN > 0 && !ov.pfNl && !ov.pfNt) { delete P_pier.pfNl; delete P_pier.pfNt; }
          if ((ov.pfNl > 0 || ov.pfNt > 0) && !ov.pfN) delete P_pier.pfN;
          if (ov.foundPier || _PIER_OV_SIZE_KEYS.some(sk => ov[sk] != null)) P_pier._auto = false;
          const spL = (Array.isArray(spanS) && spanS[i]) ? spanS[i] : rOut.S;
          const spR = (Array.isArray(spanS) && spanS[i + 1]) ? spanS[i + 1] : spL;
          const combI = (typeof combinePierS === "function" && spL && spR) ? combinePierS(spL, spR, Boolean(contFlag)) : rOut.S;
          const geoI = { H: HatUse(sx[i + 1] != null ? sx[i + 1] : ((i + 1) * (rOut.Ls || 25))), nPiers: rOut.piers.length };
          const pNew = window.designPier(P_pier, combI, geoI, P_pier.river, P_pier.scour);
          if (pNew) {
            pNew._name = pName;
            pNew._hasOverride = true;
            pNew._override = Object.assign({}, ov);
            pNew._P = P_pier;
            rOut.piers[i] = pNew;
          }
        } else if (rOut.piers[i]) {
          rOut.piers[i]._name = pName;
          rOut.piers[i]._hasOverride = false;
          rOut.piers[i]._override = {};
        }
      }
      if (anyPierOv) {
        let govIdx = 0, govScore = -1;
        rOut.piers.forEach((pr, idx) => {
          const b = pr && pr.best;
          const pmU = (b && b.found) ? Math.max(b.cM1 / Math.max(1e-6, b.found.r1), b.cM2 / Math.max(1e-6, b.found.r2)) : 9.0;
          const fU = (pr && pr.fnd && pr.fnd.ok === false) ? 2.0 : ((pr && pr.fnd && pr.fnd.util) || 0.5);
          const sc = Math.max(pmU, fU);
          if (sc > govScore) { govScore = sc; govIdx = idx; }
        });
        rOut.pier = rOut.piers[govIdx] || rOut.piers[0];
        // Re-aggregate Piers & Pier foundations BOQ across EVERY rOut.piers[i]
        rOut.Q = (rOut.Q || []).filter(q => q.grp !== "Piers" && q.grp !== "Pier foundations");
        let Vp = 0, pierRebarKg = 0, pierFormA = 0;
        rOut.piers.forEach(p => {
          if (!p || !p.best) return;
          const b = p.best, rho = b.found ? b.found.rho : 0.04;
          Vp += (b.Vcol || 0) + (b.Vcap || 0);
          pierRebarKg += (rho * (b.Vcol || 0) * 7850 * 1.25) + 50 * (b.Vcol || 0) + 110 * (b.Vcap || 0);
          pierFormA += (b.form || 0);
        });
        if (Vp > 1e-6) rOut.Q.push({ grp: "Piers", key: "c" + gS, name: "Pier concrete M" + gS, qty: Vp, unit: "m³" });
        if (pierRebarKg > 1e-6) rOut.Q.push({ grp: "Piers", key: "rebar", name: "Pier reinforcement", qty: pierRebarKg / 1000, unit: "MT" });
        if (pierFormA > 1e-6) rOut.Q.push({ grp: "Piers", key: "form", name: "Pier formwork", qty: pierFormA, unit: "m²" });
        _emitMixedFoundBOQ(rOut.Q, "Pier foundations", rOut.piers.map(p => p && p.fnd), isRock, gS, false);
      }
    }

    // 2. Per-Abutment Overrides (A1 & A2)
    const ovA1 = _cleanOvObj(aOvs.A1);
    const ovA2 = _cleanOvObj(aOvs.A2);
    const hasA1Ov = Object.keys(ovA1).length > 0;
    const hasA2Ov = Object.keys(ovA2).length > 0;
    if (rOut.ab && (hasA1Ov || hasA2Ov)) {
      const baseAbFoundCode = (P0.foundAbut && P0.foundAbut !== "auto")
        ? P0.foundAbut
        : (rOut._baseAbFoundCode || (rOut._baseAbFoundCode = _foundCodeOfFnd(rOut.ab && rOut.ab.f, P0.found)));
      const evalSideAb = (sideName, ovSide, isLeft) => {
        const P_ab = Object.assign({}, P0);
        const fCode = (ovSide.foundAbut && ovSide.foundAbut !== "auto") ? ovSide.foundAbut : baseAbFoundCode;
        if (ovSide.foundAbut && ovSide.foundAbut !== "auto" && ovSide.foundAbut !== baseAbFoundCode) {
          _ABUT_OV_SIZE_KEYS.forEach(sk => { delete P_ab[sk]; });
        }
        P_ab.found = fCode;
        P_ab.foundAbut = fCode;
        P_ab.foundPier = fCode;
        Object.keys(ovSide).forEach(k => {
          if (k === "foundAbut" && ovSide[k] === "auto") return;
          P_ab[k] = ovSide[k];
        });
        if (ovSide.abT != null) { P_ab.abT = +ovSide.abT; P_ab.abutT = +ovSide.abT; }
        if (ovSide.afN > 0 && !ovSide.afNl && !ovSide.afNt) { delete P_ab.afNl; delete P_ab.afNt; }
        if ((ovSide.afNl > 0 || ovSide.afNt > 0) && !ovSide.afN) delete P_ab.afN;
        if (ovSide.foundAbut || _ABUT_OV_SIZE_KEYS.some(sk => ovSide[sk] != null)) P_ab._auto = false;
        const spSide = (Array.isArray(spanS) && spanS.length) ? (isLeft ? spanS[0] : spanS[spanS.length - 1]) : rOut.S;
        const geoSide = { H: HatUse(isLeft ? sx[0] : sx[sx.length - 1]), nPiers: Math.max(0, nS - 1) };
        const abObj = window.designAbut(P_ab, spSide, geoSide);
        if (abObj) {
          abObj.abutType = P_ab.abutType || "wall";
          abObj._name = sideName;
          abObj._hasOverride = Object.keys(ovSide).length > 0;
          abObj._override = Object.assign({}, ovSide);
          abObj._P = P_ab;
        }
        return abObj;
      };
      const newAbL = evalSideAb("A1", ovA1, true);
      const newAbR = evalSideAb("A2", ovA2, false);
      if (newAbL) rOut.abL = newAbL;
      if (newAbR) rOut.abR = newAbR;
      const lFail = rOut.abL && rOut.abL.f && rOut.abL.f.ok === false;
      const rFail = rOut.abR && rOut.abR.f && rOut.abR.f.ok === false;
      rOut.ab = (rFail && !lFail) ? rOut.abR : (lFail && !rFail) ? rOut.abL : ((rOut.abR && rOut.abL && (rOut.abR.Nab || 0) > (rOut.abL.Nab || 0)) ? rOut.abR : (rOut.abL || rOut.ab));

      // Re-aggregate Abutments & Abutment foundations BOQ cleanly across A1 (abL) + A2 (abR) with per-side abutType multipliers!
      rOut.Q = (rOut.Q || []).filter(q => q.grp !== "Abutments" && q.grp !== "Abutment foundations");
      let abConc = 0, abRebarKg = 0, abForm = 0, abFill = 0;
      [rOut.abL, rOut.abR].forEach(abS => {
        if (!abS) return;
        const at = String(abS.abutType || P0.abutType || "wall").toLowerCase();
        const cMul = at === "spill" ? 0.72 : 1.0;
        const fMul = at === "spill" ? 0.55 : 1.0;
        const rMul = (at === "counterfort" && (abS.H || 0) > 6.5) ? 1.12 : 1.0;
        abConc += (abS.Vsuper || 0) * cMul;
        abRebarKg += 90 * (abS.Vsuper || 0) * rMul;
        abForm += (abS.form || 0);
        abFill += (abS.fill || 0) * fMul;
      });
      if (abConc > 1e-6) rOut.Q.push({ grp: "Abutments", key: "c" + gS, name: "Abutment concrete M" + gS, qty: abConc, unit: "m³" });
      if (abRebarKg > 1e-6) rOut.Q.push({ grp: "Abutments", key: "rebar", name: "Abutment reinforcement", qty: abRebarKg / 1000, unit: "MT" });
      if (abForm > 1e-6) rOut.Q.push({ grp: "Abutments", key: "form", name: "Abutment formwork", qty: abForm, unit: "m²" });
      if (abFill > 1e-6) rOut.Q.push({ grp: "Abutments", key: "fill", name: "Granular backfill", qty: abFill, unit: "m³" });
      _emitMixedFoundBOQ(rOut.Q, "Abutment foundations", [rOut.abL && rOut.abL.f, rOut.abR && rOut.abR.f], isRock, gS, true);
      rOut._perAbutTypeBoqDone = true;
    } else if (rOut.ab) {
      if (rOut.abL) { rOut.abL._name = "A1"; rOut.abL.abutType = P0.abutType || "wall"; }
      if (rOut.abR) { rOut.abR._name = "A2"; rOut.abR.abutType = P0.abutType || "wall"; }
    }
    return rOut;
  }

  const _origAnalyzeOne = typeof analyzeOne === "function" ? analyzeOne : null;
  if (_origAnalyzeOne) {
    window.analyzeOne = function analyzeOne(P0, R, A, prep) {
      let prepUse = prep;
      let contCalc = false;
      if (!prepUse && typeof spanLayout === "function" && typeof loadsEnvelope === "function" && typeof superAuto === "function") {
        const Ptmp = Object.assign({}, P0);
        if (typeof WC_BY_LANES !== "undefined") {
          Ptmp.Wc = (Ptmp.wcOv > 0 ? Ptmp.wcOv : WC_BY_LANES[Ptmp.lanes]);
          Ptmp.W = Ptmp.Wc + 1.0 + (Ptmp.footWOv > 0 ? Ptmp.footWOv : 1.5) * Ptmp.foot;
        }
        const { lens, types, nS } = spanLayout(Ptmp);
        const varied0 = lens.some(l => Math.abs(l - lens[0]) > 1e-6) || types.some(t => t !== types[0]);
        const pMode0 = typeof profileModeOf === "function" ? profileModeOf(Ptmp) : "level";
        contCalc = Ptmp.cont && nS > 1 && !varied0 && pMode0 !== "approach" && Ptmp.type !== "truss";
        const spanS = [], spanE = [];
        for (let i = 0; i < nS; i++) {
          const typ = types[i];
          const Pi = typ === Ptmp.type ? Ptmp : Object.assign({}, Ptmp, { type: typ });
          const Ei = loadsEnvelope(lens[i], typeof STEEL_TYPES !== "undefined" && STEEL_TYPES.includes(typ));
          const Si = superAuto(Pi, lens[i], contCalc, Ei);
          Si._len = lens[i];
          Si._type = typ;
          spanS.push(Si);
          spanE.push(Ei);
        }
        prepUse = { spanS, spanE, noAlts: false };
      }
      const rOut = _origAnalyzeOne(P0, R, A, prepUse);
      if (rOut && prepUse && Array.isArray(prepUse.spanS)) {
        rOut.spanDetails = _packSpanDetails(prepUse.spanS, P0);
        rOut._spanSRef = prepUse.spanS;
      }
      if (rOut) {
        _applyPerSupportOverrides(rOut, Object.assign({}, P0, { Wc: rOut.P ? rOut.P.Wc : P0.Wc, W: rOut.P ? rOut.P.W : P0.W }), prepUse && prepUse.spanS, Boolean(rOut.cont || contCalc), typeof heightProfileFn === "function" ? heightProfileFn(P0) : null, rOut.spanX);
      }
      return rOut;
    };
  }

  const _origDesignPier = typeof designPier === "function" ? designPier : null;
  if (_origDesignPier) {
    window.designPier = function designPier(P0, S, geo, isRiver, scourBelow) {
      // K-249: Recover L / nG / sp when combinePierS omitted them, and evaluate unbalanced adjacent-span moment + stepped pier seat!
      const SlAdj = S && S._left ? S._left : null;
      const SrAdj = S && S._right ? S._right : null;
      if (S && SlAdj && SrAdj) {
        if (!S.L) S.L = +(((SlAdj._len || SlAdj.L || 25) + (SrAdj._len || SrAdj.L || 25)) / 2).toFixed(3);
        if (!S.nG) S.nG = Math.max(Number(SlAdj.nG || 0), Number(SrAdj.nG || 0)) || 0;
        if (!S.sp) {
          const wL = (SlAdj.nG >= 2 && SlAdj.sp) ? (SlAdj.nG - 1) * SlAdj.sp : 0;
          const wR = (SrAdj.nG >= 2 && SrAdj.sp) ? (SrAdj.nG - 1) * SrAdj.sp : 0;
          S.sp = wR > wL ? (SrAdj.sp || 0) : (SlAdj.sp || SrAdj.sp || 0);
        }
      }
      let geoUse = geo;
      const customCap = _governingCustomCapBelowGL(P0, S, geo, isRiver);
      const prevOvCap = P0 ? P0._activeCapTopBelow : undefined;
      if (customCap && P0 && geo) {
        const deltaH = customCap.maxBelow - customCap.defBelow;
        geoUse = Object.assign({}, geo, { H: Math.max(3.5, +(geo.H + deltaH).toFixed(3)) });
        P0._activeCapTopBelow = +Math.max(-3.0, customCap.maxBelow).toFixed(2);
      }
      let pOut;
      try {
        pOut = _origDesignPier(P0, S, geoUse, isRiver, scourBelow);
      } finally {
        if (P0) {
          if (prevOvCap === undefined) delete P0._activeCapTopBelow;
          else P0._activeCapTopBelow = prevOvCap;
        }
      }
      if (!pOut || !pOut.best) return pOut;

      const ptLow = String(pOut.ptype || (P0 && P0.pier) || "multi").toLowerCase();
      const Wcur = Math.max(4.5, Number((P0 && P0.W) || (geo && geo.W) || 8.5));
      const nG = Number((S && S.nG) || 0);
      const gSp = Number((S && S.sp) || 0);
      const bt = String((P0 && P0.type) || "psci").toLowerCase();
      const outerBrgSpan = (nG >= 2 && gSp >= 0.8 && bt !== "slab" && bt !== "boxb" && bt !== "box")
        ? (nG - 1) * gSp
        : ((bt === "box" || bt === "extra") ? Math.max(3.4, Math.min(Wcur - 2.2, Wcur * 0.50)) : Math.max(3.8, Wcur - 1.6));
      const endMargin = (Wcur - outerBrgSpan) >= 2.40 ? 1.00 : 0.80;
      const minCapL = outerBrgSpan + 1.15;
      const maxCapL = Math.max(minCapL, Wcur - 0.40);
      const capL = Math.round(Math.min(maxCapL, Math.max(minCapL, outerBrgSpan + 2 * endMargin)) * 20) / 20;
      const ovp = typeof fov === "function" ? fov(P0, "p") : {};
      const sb = soilOf(P0);
      let pierGeomMutated = false;

      // K-249: Compute unbalanced longitudinal dead+live moment & stepped-seat geometry when adjacent spans differ!
      const twinOff = (S && S.cont) ? 0.0 : 0.45;
      if (SlAdj && SrAdj) {
        const dL = Number(SlAdj.Dsup || SlAdj.D || 1.6);
        const dR = Number(SrAdj.Dsup || SrAdj.D || 1.6);
        const lenL = Number(SlAdj._len || SlAdj.L || 25);
        const lenR = Number(SrAdj._len || SrAdj.L || 25);
        const tL = String(SlAdj._type || SlAdj.type || bt);
        const tR = String(SrAdj._type || SrAdj.type || bt);
        const spansDiffer = Math.abs(lenL - lenR) > 0.05 || tL !== tR || Math.abs(dL - dR) > 0.015;
        if (spansDiffer && twinOff > 0) {
          const dlL = (SlAdj.RG || 0) + (SlAdj.RS1 || 0) + (SlAdj.RS2 || 0);
          const dlR = (SrAdj.RG || 0) + (SrAdj.RS1 || 0) + (SrAdj.RS2 || 0);
          const mUnbalDl = Math.abs(0.5 * dlL - 0.5 * dlR) * twinOff;
          const mUnbalLl = 0.5 * Math.max(SlAdj.RLL || 0, SrAdj.RLL || 0) * twinOff;
          pOut.M_unbal_dl = +mUnbalDl.toFixed(1);
          pOut.M_unbal_ll = +mUnbalLl.toFixed(1);
          pOut.M_unbal = +(mUnbalDl + mUnbalLl).toFixed(1);
          if (pOut.M_unbal > 1.0) pierGeomMutated = true;
        }
        const shpSeat = _getShapesSafe();
        const pedBrgHP = numOk(P0 && P0.midasPedBrgH) ? +P0.midasPedBrgH : 0.55;
        const brgHP = _effBrgH(P0, pedBrgHP);
        const pedHMinP = +Math.max(0.15, pedBrgHP - brgHP).toFixed(3);
        const seatModeUse = (P0 && P0._seatModeOv) ? P0._seatModeOv : shpSeat.pier_cap_seat_mode;
        const seatG = _resolvePierSeatGeom(100 - dL, 100 - dR, brgHP, brgHP, pedHMinP, seatModeUse, shpSeat.pier_cap_step_threshold_mm);
        if (P0 && P0._seatModeOv) seatG.seat_mode_ov = P0._seatModeOv;
        pOut.seatGeom = seatG;
        if (seatG.is_stepped_cap) pierGeomMutated = true;
      }

      if (ptLow === "wall") {
        const spanRef = Number((S && S.L) || (geo && geo.L) || 25);
        const minWallT = spanRef > 36 ? 1.5 : (spanRef > 18 ? 1.2 : 1.0);
        const dWall = Math.max(Number(pOut.best.d || 1.0), minWallT);
        pOut.best.d = dWall;
        pOut.capD = 0.85;
        pOut.Lw = capL;
        pOut.best.Lcap = capL;
        pOut.best.bc = Math.round(Math.max(dWall + 1.00, 2.20) * 20) / 20;
        pierGeomMutated = true;
      } else if (ptLow === "hammer") {
        const dHam = Number(pOut.best.d || 1.25);
        const baseStr = capL >= 9.6 ? 5.0 : Math.max(2.4, Math.round(capL * 0.42 * 20) / 20);
        pOut.Lw = Math.round(Math.min(0.64 * capL, Math.max(2.4 * dHam, baseStr + dHam)) * 20) / 20;
        pOut.best.Lcap = capL;
        pOut.best.bc = Math.round(Math.max(dHam + 0.90, 2.20) * 20) / 20;
        pierGeomMutated = true;
      } else {
        pOut.best.Lcap = capL;
      }

      // K-245 / v6.90.0: Honor explicit manual Pier Diameter / Wall Thickness (`P0.pierD` / `P0.pColD`) & Multi-Column Count (`P0.pierCols`)!
      const manPierCols = (ptLow === "multi" && P0 && numOk(P0.pierCols) && Math.round(+P0.pierCols) >= 1)
        ? clamp(Math.round(+P0.pierCols), 1, 6)
        : 0;
      if (manPierCols >= 1 && manPierCols !== (pOut.nCol || 2)) {
        pOut.nCol = manPierCols;
        pierGeomMutated = true;
      }
      const manPierD = P0 ? (numOk(P0.pierD) && +P0.pierD > 0.30 ? +P0.pierD : (numOk(P0.pColD) && +P0.pColD > 0.30 ? +P0.pColD : 0)) : 0;
      if (manPierD > 0.30) {
        const dClamped = clamp(manPierD, 0.70, 3.00);
        if (Math.abs(dClamped - (pOut.best.d || 0)) > 1e-3) {
          pOut.best.d = dClamped;
          pOut.D = dClamped;
          if (ptLow === "wall") pOut.t = dClamped;
          pOut.best.bc = Math.round(Math.max(dClamped + (ptLow === "wall" ? 1.00 : 0.70), 2.00) * 20) / 20;
          pierGeomMutated = true;
        }
      }
      // v6.93.0: Honor explicit manual Pier Cap Depth (`P0.capD`, 0.60 .. 3.50 m) across Stage-1, 2D, 3D, and GFC!
      const manCapD = (P0 && numOk(P0.capD) && +P0.capD >= 0.60 && +P0.capD <= 3.50) ? +(+P0.capD).toFixed(3) : 0;
      if (manCapD > 0) {
        const oldCapD = Number(pOut.capD || 1.5);
        pOut.capD = manCapD;
        pOut.capD_manual = true;
        if (Math.abs(manCapD - oldCapD) > 1e-3) {
          if (pOut.best && numOk(pOut.best.hcol)) {
            pOut.best.hcol = +Math.max(1.5, +pOut.best.hcol - (manCapD - oldCapD)).toFixed(3);
          }
          pierGeomMutated = true;
        }
      }
      // K-249: Widen pier cap bc when stepped pier cap requires dual bearing benches + step chamfer (>= 2*(twinOff+0.35+0.20)+0.15)
      if (pOut.seatGeom && pOut.seatGeom.is_stepped_cap) {
        const minBcStep = Math.round((2 * (twinOff + 0.35 + 0.20) + 0.15) * 20) / 20;
        if ((pOut.best.bc || 0) < minBcStep) {
          pOut.best.bc = minBcStep;
          pierGeomMutated = true;
        }
      }

      // Enforce IRC:78-2014 Cl. 705.2.1 minimum 2.0 m grip below Max Scour Level in erodible soil (0.6 m in rock) for Open & Raft footings!
      if (pOut.fnd && (pOut.fnd.kind === "open" || pOut.fnd.kind === "raft")) {
        const f = pOut.fnd;
        const soilKey = (sb && sb.key) || P0.soil;
        const gripMin = soilKey === "rock" ? 0.6 : 2.0;
        const reqDf = isRiver ? Math.max(f.tf + 0.8, (scourBelow || 0) + gripMin) : (f.tf + 0.8);
        const oldDf = f.Df || (f.tf + 0.8);
        const newDf = (ovp && ovp.Df) ? +ovp.Df : Math.max(oldDf, +reqDf.toFixed(2));
        if (Math.abs(newDf - oldDf) > 1e-3) {
          const dDf = newDf - oldDf;
          f.Df = newDf;
          f.exc = (f.B + 1) * (f.Lt + 1) * newDf * 1.15 * (f.nUnits || 1);
          if (ovp && ovp.Df) f.sizeNote = "Size set by you";
          // Deepening open/raft base lengthens buried pier shaft hcol & Hbase for P-M and footing moments!
          if (dDf > 0.05) {
            pOut.best.hcol = +((pOut.best.hcol || 4.5) + dDf).toFixed(3);
            pOut.best.Hbase = +((pOut.best.Hbase || 8.0) + dDf).toFixed(3);
            pOut.best.baseBelow = +((pOut.best.baseBelow || 0) + dDf).toFixed(3);
            pierGeomMutated = true;
          }
        }
        f.gripReq = gripMin;
        f.scourUsed = isRiver ? (scourBelow || 0) : 0;
      }

      // HYD-02: Always recheck pier section when pierGeomMutated OR river crossing so IRC:6 Cl. 210 water current (0.510*K*V_max^2) & waterCurrent telemetry apply to ALL 4 pier types!
      if (pierGeomMutated || isRiver) {
        _recheckPierSection(P0, S, pOut, isRiver);
      }

      // Re-verify and harmonize pier foundation after any pier-geometry / wall / multi-col updates
      if (pOut.fnd) {
        const f = pOut.fnd;
        const b = pOut.best;
        const MlTot = Math.max(b.Mbr || 0, b.Ms || 0);
        const MtTot = b.MtTot || Math.max(b.Mwind || 0, b.Mwc || 0, 0.3 * (b.Ms || 0));
        const HlTot = Math.max(b.Fbr || 0, (b.Ah || 0) * ((pOut.RD || 0) + 0.2 * (pOut.RLL || 0) + (b.Wp || 0)));
        const HtTot = Math.max((b.FwSup || 0) + (b.FwLive || 0) + (b.FwPier || 0), b.Fwc || 0, 0.3 * HlTot);

        if (f.kind === "pile") {
          const Dp = f.Dp || 1.2;
          const shpP = _getShapesSafe();
          const ovhMmP = (P0 && numOk(P0.pfOvh) && +P0.pfOvh > 0) ? +P0.pfOvh : (shpP.pile_edge_overhang_mm || 150);
          const sFacP = shpP.pile_spacing_factor || 3.0;
          const pgP = _resolvePileCodeGeom(Dp, sb.key, ovhMmP, sFacP);
          const manPitchP = (P0 && numOk(P0.pfPitch) && +P0.pfPitch > 0) ? +P0.pfPitch : 0;
          const sgap = manPitchP > 0 ? manPitchP : pgP.sCodeM;
          const edge = pgP.edgeCodeM;
          const isCombinedMulti = ptLow === "multi" && (f.nUnits || 1) > 1;
          // [1.9] Multi-column pier uses ONE realistic combined pile cap (nUnits = 1) matching capL (never explodes to 28m!)
          if (isCombinedMulti) {
            pOut.nUnits = 1;
            pOut.Nunit = pOut.Wtot * 1.10;
            f.nUnits = 1;
            f.N = pOut.Nunit;
          } else {
            f.N = pOut.Nunit;
          }
          const nU = f.nUnits || 1;
          const needWideCap = ptLow === "wall" || ptLow === "multi";
          const minPcW = needWideCap ? (capL + 0.60) : 0;
          const maxAutoPcW = Math.max(minPcW + 1.2, Wcur + 2.4);

          const rebuildPileLayout = (nxTry, nyTry, nTry, tcTry, leManual) => {
            f.nx = nxTry;
            f.ny = nyTry;
            f.n = nTry;
            const rawLx = (nxTry > 1 ? (nxTry - 1) * sgap : 0) + 2 * edge;
            const rawLy = (nyTry > 1 ? (nyTry - 1) * sgap : 0) + 2 * edge;
            f.Lx = +(ovp && ovp.L ? +ovp.L : Math.max(minPcW, rawLx)).toFixed(2);
            f.Ly = +(ovp && ovp.B ? +ovp.B : rawLy).toFixed(2);
            f.tc = +(ovp && ovp.T ? +ovp.T : tcTry).toFixed(2);
            const capBotBelow = (f.capTopBelow || 0) + f.tc;
            f.Ls = isRiver ? +Math.max(0, (scourBelow || 0) - capBotBelow).toFixed(2) : 0;
            if (leManual != null) {
              f.Le = +Math.max(0, leManual - f.Ls).toFixed(2);
              f.Ltot = +(leManual + 0.5).toFixed(2);
            } else {
              // Estimate corner pile load for initial embedment sizing
              const LeEst = pileEmbed(Dp, sb, (f.N * 1.15) / Math.max(1, f.n));
              f.Le = LeEst;
              f.Ltot = +(f.Ls + f.Le + 0.5).toFixed(2);
            }
            f.Qa = (PI * Dp * f.Le * sb.fs + (PI / 4) * Dp * Dp * sb.qb) / 2.5;
            const phys = _evalPileGroupPhysics(P0, f, {
              N: f.N, Nmin: ((pOut.RD || 0) + (b.Wp || 0)) * (1 - (b.Av || 0)) / nU,
              Ml: MlTot / nU, Mt: MtTot / nU, Hl: HlTot / nU, Ht: HtTot / nU,
              isSeis: (b.Ms || 0) >= (b.Mbr || 0), isRiver, isAbut: false,
              cB: b.d || 1.2, cL: ptLow === "wall" || ptLow === "hammer" ? (pOut.Lw || capL) : (ptLow === "multi" ? capL : (b.d || 1.2)),
              isCircCol: pOut.isCirc, nCol: ptLow === "multi" ? pOut.nCol : 1,
            });
            // If auto length and Pmax > QaEff, refine Le once directly for true Pmax / etaG!
            if (leManual == null && phys && phys.Pmax > phys.QaEff * 1.001) {
              const targetSingleQ = phys.Pmax / Math.max(0.65, phys.etaG || 1.0);
              const LeRefined = Math.min(40, pileEmbed(Dp, sb, targetSingleQ));
              if (LeRefined > f.Le + 0.05) {
                f.Le = LeRefined;
                f.Ltot = +(f.Ls + f.Le + 0.5).toFixed(2);
                f.Qa = (PI * Dp * f.Le * sb.fs + (PI / 4) * Dp * Dp * sb.qb) / 2.5;
                _evalPileGroupPhysics(P0, f, {
                  N: f.N, Nmin: ((pOut.RD || 0) + (b.Wp || 0)) * (1 - (b.Av || 0)) / nU,
                  Ml: MlTot / nU, Mt: MtTot / nU, Hl: HlTot / nU, Ht: HtTot / nU,
                  isSeis: (b.Ms || 0) >= (b.Mbr || 0), isRiver, isAbut: false,
                  cB: b.d || 1.2, cL: ptLow === "wall" || ptLow === "hammer" ? (pOut.Lw || capL) : (ptLow === "multi" ? capL : (b.d || 1.2)),
                  isCircCol: pOut.isCirc, nCol: ptLow === "multi" ? pOut.nCol : 1,
                });
              }
            }
            f.capVol = +(f.Lx * f.Ly * f.tc).toFixed(3);
            f.vol = +(f.capVol * nU).toFixed(3);
            f.pileRM = +(f.n * f.Ltot * nU).toFixed(2);
            f.pileVol = +(f.pileRM * (PI / 4) * Dp * Dp).toFixed(3);
            f.capForm = +(2 * (f.Lx + f.Ly) * f.tc).toFixed(2);
            f.form = +(f.capForm * nU).toFixed(2);
            f.pcc = +((f.Lx + 0.2) * (f.Ly + 0.2) * 0.15 * nU).toFixed(3);
            f.exc = +((f.Lx + 1) * (f.Ly + 1) * ((f.capTopBelow || 0) + f.tc + 0.3) * 1.15 * nU).toFixed(3);
            f.ok = Boolean(f.groupPhys ? f.groupPhys.ok : (f.util <= 1 + 1e-9 && f.Le <= 40));
          };

          const manLen = (ovp && ovp.Len) ? +ovp.Len : null;
          const manPfNl = P0 && numOk(P0.pfNl) && Math.round(+P0.pfNl) >= 1 ? clamp(Math.round(+P0.pfNl), 1, 8) : 0;
          const manPfNt = P0 && numOk(P0.pfNt) && Math.round(+P0.pfNt) >= 1 ? clamp(Math.round(+P0.pfNt), 1, 8) : 0;
          let tcInit = pgP.tcMinM;
          if (manPfNl >= 1 || manPfNt >= 1) {
            const nxMinAuto = needWideCap
              ? clamp(Math.ceil(Math.max(0, minPcW - 2 * edge) / Math.max(0.5, sgap)) + 1, 2, Math.max(3, Math.floor((maxAutoPcW - 2 * edge) / Math.max(0.5, sgap)) + 1))
              : Math.max(2, Math.max(f.nx || 2, f.ny || 2));
            const nxUse = manPfNt >= 1 ? manPfNt : Math.max(nxMinAuto, Math.max(f.nx || 2, f.ny || 2));
            const nyUse = manPfNl >= 1 ? manPfNl : Math.max(2, Math.min(f.nx || 2, f.ny || 2));
            f.sized = true;
            rebuildPileLayout(nxUse, nyUse, nxUse * nyUse, tcInit, manLen);
          } else if (ovp && ovp.N) {
            const gMan = _factorPileGrid(ovp.N);
            f.sized = true;
            rebuildPileLayout(gMan.nx, gMan.ny, gMan.n, tcInit, manLen);
          } else {
            // Auto-size grid to satisfy capL span + moment-distributed Pmax, uplift, lateral shear, and cap thickness without exploding width!
            const nxMinAuto = needWideCap
              ? clamp(Math.ceil(Math.max(0, minPcW - 2 * edge) / sgap) + 1, 2, Math.max(3, Math.floor((maxAutoPcW - 2 * edge) / sgap) + 1))
              : Math.max(2, Math.max(f.nx || 2, f.ny || 2));
            let nxCur = isCombinedMulti ? nxMinAuto : Math.max(nxMinAuto, Math.max(f.nx || 2, f.ny || 2));
            let nyCur = Math.max(2, Math.min(f.nx || 2, f.ny || 2));
            if (ovp && ovp.m > 1) {
              const gM = _factorPileGrid(Math.ceil(nxCur * nyCur * ovp.m));
              nxCur = Math.max(nxMinAuto, gM.nx);
              nyCur = Math.max(2, gM.ny);
            }
            rebuildPileLayout(nxCur, nyCur, nxCur * nyCur, tcInit, manLen);
            // If auto layout fails compression/uplift/lateral or exceeds 30 m pile length, step up ny then nx cleanly!
            if (!(ovp && (ovp.N || ovp.Len))) {
              for (let guard = 0; guard < 6 && f.groupPhys && (!f.groupPhys.ok || f.Le > 30); guard++) {
                if (!f.groupPhys.capOk && !(ovp && ovp.T) && tcInit < 3.4) {
                  tcInit = +(tcInit + 0.2).toFixed(2);
                } else if (nyCur < 4 && (f.groupPhys.uAxial > 1 || f.groupPhys.inTension || f.groupPhys.uLat > 1 || f.Le > 30)) {
                  nyCur++;
                } else if (nxCur < 6 && ((nxCur) * sgap + 2 * edge <= maxAutoPcW + 2.0) && (f.groupPhys.uAxial > 1 || f.groupPhys.uLat > 1 || f.Le > 30)) {
                  nxCur++;
                } else {
                  break;
                }
                rebuildPileLayout(nxCur, nyCur, nxCur * nyCur, tcInit, manLen);
              }
              f.autoDesc = `${f.n} piles (${f.ny}×${f.nx}), ${f1v(f.Le || 15)} m embedded`;
            }
          }
        } else if (f.kind === "raft") {
          // Re-run enhanced designRaft with updated pier loads, wall widening, and single-column local punching data!
          const dsec = b.d || 1.2;
          const spc = ptLow === "multi" ? (Wcur - 1) / Math.max(1, pOut.nCol - 1) : 0;
          const reqLt = ptLow === "wall" ? Math.ceil((capL + 1.50) * 4 - 1e-9) / 4 : (f.Lt || (ptLow === "multi" ? (pOut.nCol - 1) * spc + dsec + 2.0 : Math.max(dsec + 2.0, 4.5)));
          const cLUse = ptLow === "multi" ? (pOut.nCol - 1) * spc + dsec : (ptLow === "wall" || ptLow === "hammer" ? (pOut.Lw || capL) : dsec);
          const ovRaft = Object.assign({}, ovp, (!ovp.L && reqLt > (f.Lt || 0)) ? { L: reqLt } : {});
          const newRaft = window.designRaft(P0, {
            N: pOut.Wtot * 1.10, Nu: b.Nbasic, Ml: MlTot, Mt: MtTot,
            dB: Math.max(dsec + 2.0, f.B || 3.5), dL: Math.max(reqLt, f.Lt || 4.5),
            cB: dsec, cL: cLUse, nCol: ptLow === "multi" ? pOut.nCol : 1, singleColD: dsec, isCircCol: pOut.isCirc,
            pad: true, isRiver, scour: scourBelow || 0, ov: ovRaft,
          });
          newRaft.nUnits = 1;
          newRaft.gripReq = f.gripReq;
          newRaft.scourUsed = f.scourUsed;
          pOut.fnd = newRaft;
        } else if (f.kind === "open") {
          const nU = f.nUnits || 1;
          if (ptLow === "wall" && !(ovp && ovp.L)) {
            const reqLt = Math.ceil((capL + 1.50) * 4 - 1e-9) / 4;
            if ((f.Lt || 0) < reqLt) f.Lt = reqLt;
          }
          const Mf = MlTot / nU, Mtu = MtTot / nU;
          f.N = pOut.Nunit;
          f.area = f.B * f.Lt;
          f.qmax = f.N / f.area + (6 * Mf) / (f.Lt * f.B * f.B) + (6 * Mtu) / (f.B * f.Lt * f.Lt);
          f.qmin = f.N / f.area - (6 * Mf) / (f.Lt * f.B * f.B) - (6 * Mtu) / (f.B * f.Lt * f.Lt);
          const cLOpen = ptLow === "wall" || ptLow === "hammer" ? (pOut.Lw || capL) : (b.d || 1.2);
          let stOpen = _verifyOpenFootingStruct(P0, f, {
            N: f.N, Nu: (b.Nbasic || 1.5 * f.N) / nU, Ml: Mf, Mt: Mtu,
            cB: b.d || 1.2, cL: cLOpen, nCol: nU > 1 ? 1 : (ptLow === "multi" ? pOut.nCol : 1),
            singleColD: b.d || 1.2, isCircCol: pOut.isCirc, pad: true,
          });
          // In auto thickness mode, bump tf if open footing fails flexure/shear/punching!
          if (!(ovp && ovp.T) && stOpen && !stOpen.ok) {
            for (let tTry = +(f.tf + 0.1).toFixed(2); tTry <= 3.0; tTry = +(tTry + 0.1).toFixed(2)) {
              f.tf = tTry;
              stOpen = _verifyOpenFootingStruct(P0, f, {
                N: f.N, Nu: (b.Nbasic || 1.5 * f.N) / nU, Ml: Mf, Mt: Mtu,
                cB: b.d || 1.2, cL: cLOpen, nCol: nU > 1 ? 1 : (ptLow === "multi" ? pOut.nCol : 1),
                singleColD: b.d || 1.2, isCircCol: pOut.isCirc, pad: true,
              });
              if (stOpen.ok) break;
            }
          }
          const gripMin = sb.key === "rock" ? 0.6 : 2.0;
          if (!(ovp && ovp.Df)) f.Df = isRiver ? Math.max(f.Df || 0, f.tf + 0.8, (scourBelow || 0) + gripMin) : Math.max(f.Df || 0, f.tf + 0.8);
          f.vol = f.B * f.Lt * f.tf * nU;
          f.pcc = (f.B + 0.2) * (f.Lt + 0.2) * 0.15 * nU;
          f.form = 2 * (f.B + f.Lt) * f.tf * nU;
          f.exc = (f.B + 1) * (f.Lt + 1) * f.Df * 1.15 * nU;
          f.ok = (f.N / f.area <= sb.sbc) && (f.qmax <= 1.25 * sb.sbc) && (Mf / Math.max(1, f.N) <= f.B / 6) && (Mtu / Math.max(1, f.N) <= f.Lt / 6) && (!stOpen || stOpen.ok);
        }
      }
      return pOut;
    };
  }

  const _origDesignAbut = typeof designAbut === "function" ? designAbut : null;
  if (_origDesignAbut) {
    window.designAbut = function designAbut(P0, S, geo) {
      const ab = _origDesignAbut(P0, S, geo);
      if (!ab || !ab.f) return ab;
      const W = P0.W || 8.5, D = (S && (S.Dsup || S.D)) || 1.6;
      const sb = soilOf(P0);
      const ova = typeof fov === "function" ? fov(P0, "a") : {};
      ab._baseH = ab.H;
      ab._baseDf = (ab.f && ab.f.Df) || ((ab.f && ab.f.tf ? ab.f.tf : 1.2) + 0.8);

      const recomputeAbutStem = () => {
        const H = ab.H, ts = ab.ts;
        ab.Vstem = (W + 0.5) * H * ts;
        ab.Vdirt = 0.4 * (D + 0.6) * (W + 0.5);
        ab.Vwing = 2 * 0.4 * (H + D) * Math.max(3, 0.9 * H) * 0.6;
        ab.Vsuper = ab.Vstem + ab.Vdirt + ab.Vwing;
        const Wc = ab.Vsuper * GC;
        ab.Nab = ((S && S.Rend) || 500 + Wc) ? (((S && S.Rend) || 0) + Wc) * 1.6 : ab.Nab;
        ab.fill = W * H * 0.5 * H;
        ab.form = 2 * (W + 0.5) * H + 2 * (ab.Vdirt / 0.4) * 1.0 + (ab.Vwing / 0.4) * 2;
      };

      // K-245 (v6.88.0): Honor explicit manual Abutment Stem Thickness (`P0.abT` / `P0.abutT`) AND recompute stem BOQ & loads!
      const manAbT = P0 ? (numOk(P0.abT) && +P0.abT > 0.30 ? +P0.abT : (numOk(P0.abutT) && +P0.abutT > 0.30 ? +P0.abutT : 0)) : 0;
      if (manAbT > 0.30) {
        const tsNew = clamp(manAbT, 0.50, 2.50);
        if (Math.abs(tsNew - ab.ts) > 1e-3) {
          ab.ts = tsNew;
          recomputeAbutStem();
        }
      }

      if (ab.kind === "pile") {
        const f = ab.f;
        const Dp = f.Dp || 1.2;
        const shpA = _getShapesSafe();
        const ovhMmA = (P0 && numOk(P0.afOvh) && +P0.afOvh > 0) ? +P0.afOvh : (shpA.pile_edge_overhang_mm || 150);
        const sFacA = shpA.pile_spacing_factor || 3.0;
        const pgA = _resolvePileCodeGeom(Dp, sb.key, ovhMmA, sFacA);
        const manPitchA = (P0 && numOk(P0.afPitch) && +P0.afPitch > 0) ? +P0.afPitch : 0;
        const sgap = manPitchA > 0 ? manPitchA : pgA.sCodeM;
        const edge = pgA.edgeCodeM;
        const capBotBelowGL = f.tc || pgA.tcMinM;
        const scDepthBelowGL = Number(P0._abutScourDepthBelowGL || 0);
        const Ls = +Math.max(0, scDepthBelowGL - capBotBelowGL).toFixed(2);
        const gripMin = Number(P0._abutGripPile || (sb.key === "rock" ? Math.max(2.5, 2.5 * Dp) : Math.max(3.5, 3.0 * Dp)));
        // K-244: Honor manual afDf on Pile Abutments when afLen is not separately specified!
        const effManShaftLen = (ova && ova.Len)
          ? +ova.Len
          : ((ova && ova.Df && +ova.Df > 0) ? Math.max(2.0, +(+ova.Df - (f.capTopBelow || 0) - capBotBelowGL).toFixed(2)) : null);

        // Compute true abutment vertical load, earth thrust & seismic moment at pile cap soffit (never skip stability on piled abutments!)
        const evalAbutPileLoads = (LxUse, LyUse, tcUse) => {
          const stAb = window.abutStab(P0, S, ab, { B: LyUse, Lt: LxUse, tf: tcUse, vol: LxUse * LyUse * tcUse, Df: (f.capTopBelow || 0) + tcUse });
          const RllAb = Math.max(0, ((S && S.Rend) || 0) - (stAb.Rdl || 0));
          const Nsvc = (stAb.N || 0) + RllAb;
          const NminSeis = (stAb.seis && stAb.seis.N2) || (stAb.N * 0.8);
          const MlStat = Math.abs((stAb.Mo || 0) - (stAb.N || 0) * Math.max(0, (stAb.toe || 0) + ab.ts / 2 - LyUse / 2));
          const MlSeis = Math.abs((stAb.seis && stAb.seis.Mo2) || stAb.Mo || 0);
          const MlGov = Math.max(stAb.Mo || 0, MlStat, MlSeis * 0.80); // seismic 1.25x allowable -> 0.80x equivalent static
          const HlGov = Math.max(stAb.Ho || 0, ((stAb.seis && stAb.seis.Hs2) || 0) * 0.80);
          return { stAb, Nsvc: Math.max(Nsvc, ab.Nab * 0.72), NminSeis, MlGov, HlGov, isSeis: ((stAb.seis && stAb.seis.Hs2) || 0) * 0.80 > (stAb.Ho || 0) };
        };

        const applyAbutPile = (nxTry, nyTry, nTry, tcTry) => {
          f.nx = nxTry;
          f.ny = nyTry;
          f.n = nTry;
          f.tc = +(ova && ova.T ? +ova.T : tcTry).toFixed(2);
          const rawLxAb = (nxTry > 1 ? (nxTry - 1) * sgap : 0) + 2 * edge;
          const rawLyAb = (nyTry > 1 ? (nyTry - 1) * sgap : 0) + 2 * edge;
          f.Lx = +(ova && ova.L ? +ova.L : Math.max(W + 1.0, rawLxAb)).toFixed(2);
          f.Ly = +(ova && ova.B ? +ova.B : rawLyAb).toFixed(2);
          const capBotNow = (f.capTopBelow || 0) + f.tc;
          const LsNow = +Math.max(0, scDepthBelowGL - capBotNow).toFixed(2);
          const ld = evalAbutPileLoads(f.Lx, f.Ly, f.tc);
          f.N = +ld.Nsvc.toFixed(1);
          if (effManShaftLen != null) {
            const Ltot = +(effManShaftLen + 0.5).toFixed(2);
            const LeEff = scDepthBelowGL > 0.05 ? +Math.max(0, effManShaftLen - LsNow).toFixed(2) : +effManShaftLen.toFixed(2);
            f.Ls = scDepthBelowGL > 0.05 ? LsNow : 0;
            f.Le = LeEff;
            f.Ltot = Ltot;
            f.sized = true;
            if (!f.sizeNote) f.sizeNote = (ova && ova.Len) ? "Size set by you" : `Manual depth ${f1v(+ova.Df)} m (pile ${f1v(Ltot)} m)`;
          } else {
            let leNeed = pileEmbed(Dp, sb, (f.N * 1.15) / Math.max(1, f.n));
            if (ova && ova.m > 1 && !ova.N) {
              const mAuto = /^(\d+)\s+piles,\s*([\d.]+)/.exec(String(f.autoDesc || ""));
              if (mAuto && Number.isFinite(parseFloat(mAuto[2]))) leNeed = Math.max(leNeed, parseFloat(mAuto[2]));
            }
            if (scDepthBelowGL > 0.05) {
              // 0.5 m cut-off is inside cap -> physical toe below GL = capBotNow + LsNow + LeEff >= scDepthBelowGL + gripMin
              const reqShaftBelowCap = Math.max(0, scDepthBelowGL + gripMin - capBotNow);
              const LeMinBelowScour = Math.max(leNeed, gripMin, reqShaftBelowCap - LsNow);
              f.Ls = LsNow;
              f.Le = Math.min(40, Math.ceil(LeMinBelowScour * 2 - 1e-6) / 2);
              if (!f.sizeNote && LsNow > 0.05) f.sizeNote = `Includes ${f1v(LsNow)} m non-bearing scour zone (IRC:78 Cl. 709.1.4)`;
            } else {
              f.Ls = 0;
              f.Le = Math.min(40, leNeed);
            }
            f.Ltot = +(f.Ls + f.Le + 0.5).toFixed(2);
          }
          f.Qa = (PI * Dp * f.Le * sb.fs + (PI / 4) * Dp * Dp * sb.qb) / 2.5;
          const phys = _evalPileGroupPhysics(P0, f, {
            N: f.N, Nmin: ld.NminSeis, Ml: ld.MlGov, Mt: 0, Hl: ld.HlGov, Ht: 0,
            isSeis: ld.isSeis, isRiver: Boolean(P0.river && P0._abutSubmerged !== false), isAbut: true,
            cB: ab.ts || 1.0, cL: W + 0.5, isCircCol: false, nCol: 1,
          });
          // Refine auto pile length for actual corner-pile Pmax & group efficiency!
          if (effManShaftLen == null && phys && phys.Pmax > phys.QaEff * 1.001) {
            const leRef = Math.min(40, pileEmbed(Dp, sb, phys.Pmax / Math.max(0.65, phys.etaG || 1.0)));
            if (leRef > f.Le + 0.05) {
              f.Le = leRef;
              f.Ltot = +(f.Ls + f.Le + 0.5).toFixed(2);
              f.Qa = (PI * Dp * f.Le * sb.fs + (PI / 4) * Dp * Dp * sb.qb) / 2.5;
              _evalPileGroupPhysics(P0, f, {
                N: f.N, Nmin: ld.NminSeis, Ml: ld.MlGov, Mt: 0, Hl: ld.HlGov, Ht: 0,
                isSeis: ld.isSeis, isRiver: Boolean(P0.river && P0._abutSubmerged !== false), isAbut: true,
                cB: ab.ts || 1.0, cL: W + 0.5, isCircCol: false, nCol: 1,
              });
            }
          }
          f.abStab = ld.stAb;
          f.vol = +(f.Lx * f.Ly * f.tc).toFixed(3);
          f.pileRM = +(f.n * f.Ltot).toFixed(2);
          f.pileVol = +(f.pileRM * (PI / 4) * Dp * Dp).toFixed(3);
          f.pcc = +((f.Lx + 0.2) * (f.Ly + 0.2) * 0.15).toFixed(3);
          f.form = +(2 * (f.Lx + f.Ly) * f.tc).toFixed(2);
          f.exc = +((f.Lx + 1) * (f.Ly + 1) * ((f.capTopBelow || 0) + f.tc + 0.3) * 1.15).toFixed(3);
          f.ok = Boolean(f.groupPhys ? f.groupPhys.ok : (f.util <= 1 + 1e-9 && f.Le <= 40));
        };

        let tcAb = Math.max(f.tc || 0, pgA.tcMinM);
        const manAfNl = P0 && numOk(P0.afNl) && Math.round(+P0.afNl) >= 1 ? clamp(Math.round(+P0.afNl), 1, 8) : 0;
        const manAfNt = P0 && numOk(P0.afNt) && Math.round(+P0.afNt) >= 1 ? clamp(Math.round(+P0.afNt), 1, 8) : 0;
        if (manAfNl >= 1 || manAfNt >= 1) {
          const nxUseA = manAfNt >= 1 ? manAfNt : Math.max(2, f.nx || Math.ceil((W + 0.5) / Math.max(0.5, sgap)));
          const nyUseA = manAfNl >= 1 ? manAfNl : Math.max(2, f.ny || 2);
          f.sized = true;
          applyAbutPile(nxUseA, nyUseA, nxUseA * nyUseA, tcAb);
        } else if (ova && ova.N) {
          const gA = _factorPileGrid(ova.N);
          f.sized = true;
          applyAbutPile(gA.nx, gA.ny, gA.n, tcAb);
        } else {
          let nxA = Math.max(2, f.nx || Math.ceil((W + 0.5) / sgap));
          let nyA = Math.max(2, f.ny || 2);
          applyAbutPile(nxA, nyA, nxA * nyA, tcAb);
          if (effManShaftLen == null) {
            // v6.90.0: Include f.Le > 30 in loop header AND grow transverse nxA before elongated nyA > 3 so cap shear stays compact & PASS!
            const maxNxAb = Math.max(6, Math.ceil((W + 2.5) / (2.5 * Dp)));
            for (let guard = 0; guard < 8 && f.groupPhys && (!f.groupPhys.ok || f.Le > 30); guard++) {
              if (!f.groupPhys.capOk && !(ova && ova.T) && tcAb < 3.4) tcAb = +(tcAb + 0.2).toFixed(2);
              else if (nyA < 3 && (f.groupPhys.uAxial > 1 || f.groupPhys.inTension || f.groupPhys.uLat > 1 || f.Le > 30)) nyA++;
              else if (nxA < maxNxAb && (f.groupPhys.uLat > 1 || f.groupPhys.uAxial > 1 || f.Le > 30)) nxA++;
              else if (nyA < 4 && (f.groupPhys.uAxial > 1 || f.groupPhys.inTension || f.groupPhys.uLat > 1 || f.Le > 30)) nyA++;
              else break;
              applyAbutPile(nxA, nyA, nxA * nyA, tcAb);
            }
            f.autoDesc = `${f.n} piles (${f.ny}×${f.nx}), ${f1v(f.Le || 15)} m embedded`;
          }
        }
      } else if (ab.kind === "open" || ab.kind === "raft") {
        const f = ab.f;
        const Lw2 = (ova && ova.L) ? +ova.L : (f.Lt || W + 1.0);
        let tfUse = (ova && ova.T) ? +ova.T : (f.tf || Math.round(1.2 * (ova.m || 1) * 10) / 10);
        f.Lt = Lw2;
        f.tf = tfUse;

        // [1.5] When manual afDf deepens an open/raft abutment, lengthen ab.H so abutStab (Mo ~ H^3) & stem BOQ reflect true buried height!
        if (ova && ova.Df && +ova.Df > 0) {
          f.Df = +ova.Df;
          f.excH = +ova.Df;
          f.sizeNote = "Size set by you";
          const dHman = Math.max(0, f.Df - tfUse) - 0.8;
          if (Math.abs(dHman) > 0.05) {
            ab.H = +Math.max(3.0, ab._baseH + dHman).toFixed(2);
            recomputeAbutStem();
          }
        }

        // [1.4] Use REAL abutStab (with user afT, actual soil phi/c/gam/submergence, eccentric qmax_st & qmax_seis)!
        const capAllow = ab.kind === "raft" ? 1.25 * sb.sbc : sb.sbc;
        if (!(ova && ova.B)) {
          let Ba = Math.ceil(Math.max(0.6 * ab.H + 1.5, ab.Nab / Math.max(1, sb.sbc * Lw2)) * 4 - 1e-9) / 4;
          const Bmax = Math.max(1.3 * ab.H + 4.0, Ba + 4.0);
          for (; Ba <= Bmax + 1e-9; Ba = +(Ba + 0.25).toFixed(2)) {
            const ftTry = { B: Ba, Lt: Lw2, tf: tfUse, Df: f.Df || (tfUse + 0.8), vol: Lw2 * Ba * tfUse };
            const stTry = window.abutStab(P0, S, ab, ftTry);
            if (stTry.ok && stTry.qmax_st <= capAllow && stTry.qmax_seis <= 1.25 * sb.sbc) break;
          }
          f.B = Math.ceil(Ba * (ova.m || 1) * 4 - 1e-9) / 4;
        }
        f.vol = Lw2 * f.B * tfUse;
        const stFinal = window.abutStab(P0, S, ab, f);
        f.qmax = +stFinal.qmax_st.toFixed(1);
        f.qmin = +stFinal.qmin_st.toFixed(1);
        f.qmaxSeis = +stFinal.qmax_seis.toFixed(1);
        f.e = +stFinal.e.toFixed(3);
        f.e2 = +stFinal.seis.e2.toFixed(3);
        f.stab = stFinal;

        if (ab.kind === "raft") {
          const newAbRaft = window.designRaft(P0, {
            N: stFinal.N, Nu: 1.5 * stFinal.N, Ml: stFinal.Mo, Mt: 0,
            dB: f.B, dL: Lw2, cB: ab.ts, cL: W + 0.5, pad: false,
            fill: (stFinal.gs || 18) * ab.H, isRiver: Boolean(stFinal.isSub), scour: 0,
            ov: Object.assign({}, ova, { B: f.B, L: Lw2 }),
          });
          newAbRaft.qmax = f.qmax;
          newAbRaft.qmin = f.qmin;
          newAbRaft.qmaxSeis = f.qmaxSeis;
          newAbRaft.stab = stFinal;
          if (ova && ova.Df) { newAbRaft.Df = +ova.Df; newAbRaft.exc = (newAbRaft.B + 1) * (newAbRaft.Lt + 1) * newAbRaft.Df * 1.15; }
          newAbRaft.ok = stFinal.ok && f.qmax <= 1.25 * sb.sbc && f.qmaxSeis <= 1.25 * sb.sbc && newAbRaft.sel;
          ab.f = newAbRaft;
        } else {
          let stOpA = _verifyOpenFootingStruct(P0, f, {
            N: stFinal.N, Nu: 1.5 * stFinal.N, Ml: stFinal.Mo, Mt: 0,
            cB: ab.ts, cL: W + 0.5, pad: false, fill: (stFinal.gs || 18) * ab.H,
          });
          if (!(ova && ova.T) && stOpA && !stOpA.ok) {
            for (let tTry = +(tfUse + 0.1).toFixed(2); tTry <= 2.8; tTry = +(tTry + 0.1).toFixed(2)) {
              f.tf = tTry;
              f.vol = Lw2 * f.B * tTry;
              stOpA = _verifyOpenFootingStruct(P0, f, {
                N: stFinal.N, Nu: 1.5 * stFinal.N, Ml: stFinal.Mo, Mt: 0,
                cB: ab.ts, cL: W + 0.5, pad: false, fill: (stFinal.gs || 18) * ab.H,
              });
              if (stOpA.ok) break;
            }
          }
          if (!(ova && ova.Df)) f.Df = +(f.tf + 0.8).toFixed(2);
          f.excH = f.Df;
          f.vol = Lw2 * f.B * f.tf;
          f.pcc = (f.B + 0.2) * (Lw2 + 0.2) * 0.15;
          f.form = 2 * (f.B + Lw2) * f.tf;
          f.exc = (f.B + 1) * (Lw2 + 1) * f.Df * 1.15;
          f.ok = stFinal.ok && f.qmax <= sb.sbc && f.qmaxSeis <= 1.25 * sb.sbc && (!stOpA || stOpA.ok);
        }
      }
      return ab;
    };
  }

  // ---------- 4B. Live Deck Slab Thickness (midasDsOv) & Girder Count (midasNgOv) Stage-1 Engine Sync ----------
  function defaultDsForBridge(p0) {
    const t = (p0 && p0.type) || "psci";
    if (t === "box") return 0.30;
    if (t === "sbox") return 0.28;
    if (t === "splate") {
      const wc = (p0 && p0.wcOv > 0) ? +p0.wcOv : (typeof WC_BY_LANES !== "undefined" ? WC_BY_LANES[(p0 && p0.lanes) || 2] : 7.5);
      const w = wc + 1.0 + ((p0 && p0.footWOv > 0) ? +p0.footWOv : 1.5) * ((p0 && p0.foot) || 0);
      const ng = (p0 && p0.midasNgOv >= 2) ? Math.round(+p0.midasNgOv) : (Math.max(2, Math.ceil((w - 2) / 3.6) + 1) + ((p0 && p0._lv) || 0));
      const sp = ng > 1 ? (w - 2) / (ng - 1) : 3.0;
      return sp > 3.4 ? 0.28 : 0.25;
    }
    if (t === "cs" && p0 && p0.csDeck === "comp") return 0.25;
    return 0.22;
  }

  function fySteelOf(p0) {
    const sg = String((p0 && p0.steelGrade) || "E350").toUpperCase();
    if (sg.includes("250")) return 250;
    if (sg.includes("410")) return 410;
    if (sg.includes("450")) return 450;
    return 345; // IS:2062 E350 structural plate (>20 mm sub-grade yield = 345 MPa, exact parity with base FYS)
  }

  function hasSteelManualOverrides(p0) {
    if (!p0 || p0.steelSecAuto !== false) return false;
    return [
      "stWebThkMm", "stTopFlgWMm", "stTopFlgThkMm", "stBotFlgWMm", "stBotFlgThkMm",
      "stBraceSpM", "stTrussPanels", "stChordBMm", "stChordThkMm", "stArchHangSpM", "stDeckKgM2",
    ].some(k => numOk(p0[k]) && +p0[k] > 0);
  }

  function webShearWithFy(hw, tw, fy) {
    const d = hw * 1000, t = tw * 1000, kv = 9.35, tcr = kv * Math.PI * Math.PI * ESS / (12 * (1 - 0.09) * Math.pow(d / t, 2));
    const lw = Math.sqrt(fy / (Math.sqrt(3) * tcr)), s3 = fy / Math.sqrt(3);
    const tb = lw <= 0.8 ? s3 : lw < 1.2 ? (1 - 0.8 * (lw - 0.8)) * s3 : s3 / (lw * lw);
    return { V: d * t * tb / GM0 / 1000, lw };
  }

  function ltbFbdWithFy(ls, bft, tft, hw, tw, hf, fy) {
    const A = bft * tft + hw / 3 * tw, Iy = tft * Math.pow(bft, 3) / 12 + hw / 3 * Math.pow(tw, 3) / 12, ry = Math.sqrt(Iy / Math.max(1e-6, A)), lam = ls / Math.max(1e-4, ry);
    const fcr = 1.1 * Math.PI * Math.PI * ESS / (lam * lam) * Math.sqrt(1 + Math.pow(lam / Math.max(1, hf / tft), 2) / 20);
    const lb = Math.sqrt(fy / Math.max(1, fcr)), al = 0.49, ph = 0.5 * (1 + al * (lb - 0.2) + lb * lb), chi = Math.min(1, 1 / (ph + Math.sqrt(Math.max(0, ph * ph - lb * lb))));
    return { fbd: chi * fy / GM0, chi, lam };
  }

  const _origDesignSteelGirder = typeof designSteelGirder === "function" ? designSteelGirder : null;
  if (_origDesignSteelGirder) {
    window.designSteelGirder = function designSteelGirder(P0, L, cont, D, E) {
      const fy = fySteelOf(P0);
      const stGradeLbl = (P0 && P0.steelGrade) || "E350";
      const isManSec = P0 && P0.steelSecAuto === false;
      const isChanConn = P0 && P0.stShearConn === "ismc100";
      const hasDsOv = P0 && numOk(P0.midasDsOv) && +P0.midasDsOv > 0.12;
      const hasNgOv = P0 && numOk(P0.midasNgOv) && +P0.midasNgOv >= (P0.type === "sbox" ? 1 : 2);
      if (!hasDsOv && !hasNgOv && fy === 345 && !isManSec && !isChanConn) return _origDesignSteelGirder(P0, L, cont, D, E);

      const t = P0.type, W = P0.W, Wc = P0.Wc, fckD = P0.fckD, isBox = t === "sbox";
      const sagDL = cont ? 0.64 : 1, sagLL = cont ? 0.8 : 1, shF = cont ? 1.15 : 1;
      const foot = P0.foot * (0.2 * 1.5 * GC + 1.5), sidl1 = 21 + foot, sidl2 = GBC * WCT * Wc;
      const lv = P0._lv || 0;
      let nG, sp, ds;
      if (!isBox) {
        nG = hasNgOv ? clamp(Math.round(+P0.midasNgOv), 2, 12) + lv : (Math.max(2, Math.ceil((W - 2) / 3.6) + 1) + lv);
        sp = (W - 2) / Math.max(1, nG - 1);
        ds = hasDsOv ? clamp(+P0.midasDsOv, 0.18, 0.50) : (sp > 3.4 ? 0.28 : 0.25);
      } else {
        nG = hasNgOv ? clamp(Math.round(+P0.midasNgOv), 1, 8) + lv : (Math.max(1, Math.round((W - 2) / 6.5)) + lv);
        sp = W / Math.max(1, nG);
        ds = hasDsOv ? clamp(+P0.midasDsOv, 0.18, 0.50) : 0.28;
      }
      const gapBotMin = isBox ? 1.5 : 0.5, gapTopMin = 0.3;
      const bfCap = isBox ? (nG > 1 ? sp - gapBotMin : W - 2.5) : sp - gapBotMin, bftCap = isBox ? 0.9 : sp - gapTopMin;
      const hn = 0.06, nW = isBox ? 2 : 1, nFl = isBox ? 2 : 1;
      const Vdeck = W * ds * L * 1.02, wslab = Vdeck * GC / L / nG, w1 = sidl1 / nG, w2 = sidl2 / nG;
      const fyd = fy / GM0, fcdD = 0.446 * fckD, Ecm = ecmOf(fckD), nMod = ESS / Ecm;
      const LL = llEffects(P0, E, nG, sp, isBox && nG === 1 ? "box" : "tbeam");
      const Ms = w => w * L * L / 8, Vs = w => w * L / 2;
      const bfb0 = Math.min(bfCap, isBox ? Math.min(4.5, Math.max(2.4, 0.55 * sp)) : Math.min(1.0, Math.max(0.45, L / 50)));
      const fac = isBox ? 1.25 : 1.15;
      const lsAuto = L / Math.ceil(L / 6);
      const lsUse = (isManSec && numOk(P0.stBraceSpM) && +P0.stBraceSpM >= 1.5) ? clamp(+P0.stBraceSpM, 1.5, L) : lsAuto;

      const size = ws => {
        const G = 1.35 * (Ms(wslab + ws) + Ms(w1)) + 1.75 * Ms(w2);
        const MEd = G * sagDL + 1.5 * LL.M * sagLL;
        const VEd = shF * (1.35 * (Vs(wslab + ws) + Vs(w1)) + 1.75 * Vs(w2) + 1.5 * LL.V);
        const Mhog = cont ? G * 0.8 + 1.5 * LL.M * 0.9 : 0;
        const hwEst = Math.max(0.35, D - ds - hn - 0.08);
        let tw = Math.max(0.012, Math.ceil(hwEst * 1000 / (isBox ? 150 : 180) / 2) * 2 / 1000);
        let bfb = Math.max(0.30, bfb0), tfb = 0.016, tft = 0.024, bft = Math.max(0.25, Math.min(bftCap, isBox ? 0.5 : Math.max(0.3, 0.6 * bfb0))), flexOK = false, hw = 0, rects = null, beff = 0, Mp = 0;
        const build = () => {
          hw = Math.max(0.30, D - ds - hn - tft - tfb);
          const y0 = ds + hn;
          rects = [{ b: nFl * bft, y1: y0, y2: y0 + tft }, { b: nW * tw, y1: y0 + tft, y2: y0 + tft + hw }, { b: bfb, y1: y0 + tft + hw, y2: y0 + tft + hw + tfb }];
          beff = isBox ? Math.min(sp, nFl * bft + L / 4) : Math.min(sp, bft + L / 4);
          Mp = plasticMp(rects, { b: beff, y1: 0, y2: ds }, fyd, fcdD).M;
        };
        if (isManSec) {
          // Apply user's manual steel plate dimensions (or auto fallback for any blank box)
          for (let k = 0; k < 6 && !flexOK; k++) {
            for (tfb = 0.016; tfb <= 0.08 + 1e-9; tfb += 0.002) { build(); if (Mp >= MEd) { flexOK = true; break; } }
            if (!flexOK) { tfb = 0.08; bfb = Math.min(Math.max(0.35, bfCap), isBox ? 6 : 1.2, bfb + (isBox ? 0.4 : 0.1)); }
          }
          if (numOk(P0.stWebThkMm) && +P0.stWebThkMm >= 8) tw = clamp(+P0.stWebThkMm / 1000, 0.008, 0.060);
          if (numOk(P0.stTopFlgWMm) && +P0.stTopFlgWMm >= 150) bft = clamp(+P0.stTopFlgWMm / 1000, 0.15, 2.50);
          if (numOk(P0.stTopFlgThkMm) && +P0.stTopFlgThkMm >= 10) tft = clamp(+P0.stTopFlgThkMm / 1000, 0.010, 0.100);
          if (numOk(P0.stBotFlgWMm) && +P0.stBotFlgWMm >= 200) bfb = clamp(+P0.stBotFlgWMm / 1000, 0.20, 6.50);
          if (numOk(P0.stBotFlgThkMm) && +P0.stBotFlgThkMm >= 10) tfb = clamp(+P0.stBotFlgThkMm / 1000, 0.010, 0.120);
          build();
          flexOK = Mp >= MEd;
        } else {
          for (let k = 0; k < 6 && !flexOK; k++) {
            for (tfb = 0.016; tfb <= 0.08 + 1e-9; tfb += 0.002) { build(); if (Mp >= MEd) { flexOK = true; break; } }
            if (!flexOK) { tfb = 0.08; bfb = Math.min(Math.max(0.35, bfCap), isBox ? 6 : 1.2, bfb + (isBox ? 0.4 : 0.1)); }
          }
          build();
        }
        let sh = webShearWithFy(hw, tw, fy);
        if (!isManSec || !(numOk(P0.stWebThkMm) && +P0.stWebThkMm >= 8)) {
          while (nW * sh.V < VEd && tw < 0.032) { tw += 0.002; build(); sh = webShearWithFy(hw, tw, fy); }
        }
        const ecl = Math.sqrt(250 / fy), outLim = 13.6 * ecl;
        let ltb = null, sigC = 0, Ms1 = 0;
        const maxIterLtb = isManSec ? 1 : 40;
        for (let k = 0; k < maxIterLtb; k++) {
          build();
          const st = secProps(rects.map(r => ({ b: r.b, y1: r.y1 - (ds + hn), y2: r.y2 - (ds + hn) })));
          const ycomp = st.yb;
          Ms1 = 1.35 * Ms(wslab + ws) + 1.5 * Ms(1.5 * sp);
          sigC = Ms1 * ycomp / st.I / 1000;
          const outst = (bft - tw * nW / nFl) / 2 / tft;
          if (isBox) { ltb = { fbd: fy / GM0, chi: 1, lam: 0 }; if (outst <= outLim && sigC <= fyd) break; }
          else { ltb = ltbFbdWithFy(lsUse, bft, tft, hw, tw, Math.max(0.35, D - ds - hn - (tft + tfb) / 2), fy); if (outst <= outLim && sigC <= ltb.fbd) break; }
          if (isManSec) break;
          if (!isBox && bft < Math.min(bfb, bftCap) - 1e-9 && bft < 0.7) bft = Math.round((bft + 0.05) * 100) / 100;
          else if (tft < 0.05) tft += 0.004;
          else break;
        }
        build();
        flexOK = Mp >= MEd;
        let tftH = tft;
        if (cont) {
          const mk2 = tt => plasticMp([{ b: nFl * bft, y1: ds + hn, y2: ds + hn + tt }, rects[1], rects[2]].map((r, i) => i === 0 ? r : { b: r.b, y1: r.y1 - tft + tt, y2: r.y2 - tft + tt }), null, fyd, 0).M;
          for (tftH = tft; tftH < 0.08 && mk2(tftH) < Mhog; tftH += 0.002);
        }
        const pr = secProps(rects), A = pr.A, sup = (tftH - tft) * nFl * bft * 0.3 * L * 7850;
        const kgGirder = A * L * 7850 * fac + sup * fac;
        return { fy, MEd, Ms1, VEd, Mhog, hw, tw, bft, tft, bfb, tfb, Mp, beff, flexOK, sh, ltb, sigC, ls: lsUse, outst: (bft - tw * nW / nFl) / 2 / tft, outLim, rects, A, kgGirder, wsteel: kgGirder * 9.81 / 1000 / L, tftH, MpHog: cont ? plasticMp(rects, null, fyd, 0).M : 0 };
      };
      let ws = 8, S1 = null;
      for (let it = 0; it < 5; it++) { S1 = size(ws); ws = S1.wsteel; }
      const s = size(ws);
      const wG = wslab * nG + ws * nG, wGtot = wG;
      const R = {
        type: t, L, D, Dsup: D, cont, nG, sp, ds, bw: 0, Ag: 0, Dg: 0, cells: isBox ? nG : 0, Wb: 0, webs: isBox ? 2 * nG : 0, tw: s.tw,
        Vmain: 0, Vdeck, Vcross: 0, Vtot: Vdeck, form: (W * L * 1.05 + 2 * ds * L), stagingArea: 0,
        wGtot, sidl1, sidl2, LL, MEd: s.MEd, VEd: s.VEd, Mhog: s.Mhog, checks: [], sagDL, sagLL, sec: s, steelGrade: stGradeLbl,
      };
      R.Rline = (wGtot + sidl1 + sidl2) * L / 2 + LL.Vtot;
      R.RG = wGtot * L; R.RS1 = sidl1 * L; R.RS2 = sidl2 * L; R.RLL = LL.Rp * (cont ? 1.1 : 1); R.Rend = R.Rline;
      R.nb = isBox ? 2 * nG : nG; R.Rb = R.Rline / R.nb;
      R.steelKgPerSpan = 135 * Vdeck; R.structKg = s.kgGirder * nG;
      const ck = R.checks, gp = "Superstructure";
      const PRd = isChanConn ? (studCap(fckD) * 2.35) : studCap(fckD);
      const Fc = Math.min(fcdD * s.beff * ds * 1000, fyd * s.A * 1000);
      const nr = isChanConn ? 1 : Math.max(2, Math.min(3, Math.floor((s.bft - 0.05) / 0.088) + 1)), rows = nr * nFl;
      const Nreq = Fc / PRd, Nhalf = Math.max(Nreq, rows * (L / 2) / 0.6);
      const spacing = (L / 2) / (Nhalf / rows) * 1000, studsGirder = Math.ceil(Nhalf) * 2;
      R.studs = studsGirder * nG;
      const nm = nMod, comp = secProps([{ b: s.beff / nm, y1: 0, y2: ds }, ...s.rects]);
      const imp = E.R70.i, Mser = LL.M * sagLL / (1 + imp), dl = 5 * Mser * L * L / (48 * ESS * 1000 * comp.I);
      const sigFat = 0.5 * Mser * (D - comp.yb) / comp.I / 1000, lim = 71 / 1.15;
      const rat = L / D, allow = cont ? 30 : 25;
      const bs = Math.max(0.08, (s.bfb / (isBox ? 4 : 1) - s.tw) / 2 - 0.02), As = 2 * bs * 0.025 + 40 * s.tw * s.tw, Rd = fyd * As * 1000, Ru = 1.4 * R.Rb;
      {
        const gB = isBox ? (nG > 1 ? sp - s.bfb : W - s.bfb) : sp - s.bfb;
        ck.push(chk(gp, "Clear gap between bottom flanges", gapBotMin / gB, f2(gB) + " m", "≥ " + f2(gapBotMin) + " m", isBox ? "Access for inspection and painting between adjacent boxes." : "Adjacent bottom flanges must not crowd; room for cross-frames.", `Girder spacing ${f2(sp)} m − bottom flange width ${f2(s.bfb)} m = ${f2(gB)} m.`));
        if (!isBox) ck.push(chk(gp, "Clear gap between top flanges for pouring", gapTopMin / (sp - s.bft), f2(sp - s.bft) + " m", "≥ " + f2(gapTopMin) + " m", "Room for deck shuttering, reinforcement and vibrator between top flanges.", `Girder spacing ${f2(sp)} m − top flange width ${f2(s.bft)} m = ${f2(sp - s.bft)} m.`));
        R.gapOk = gB >= gapBotMin - 1e-9 && (isBox || sp - s.bft >= gapTopMin - 1e-9);
      }
      ck.push(chk(gp, "Span / overall depth", rat / allow, f1(rat), "≤ " + allow, "Usual composite steel range is L/D 18–25 for simply supported spans.", `L/D = ${f1(L)} / ${f2(D)} = ${f1(rat)} vs limit ${allow}.`));
      ck.push(chk(gp, "Flexure, composite plastic moment (IRC:22)", s.MEd / Math.max(1, s.Mp), f0(s.MEd) + " kNm", f0(s.Mp) + " kNm", `Per ${isBox ? "box" : "girder"}: web ${f0(s.hw * 1000)} × ${f0(s.tw * 1000 * nW)} mm, BF ${f0(s.bfb * 1000)} × ${f0(s.tfb * 1000)} mm, TF ${f0(s.bft * nFl * 1000)} × ${f0(s.tft * 1000)} mm; ${stGradeLbl} (fy=${fy} MPa), LL governed by ${LL.gov}.`,
        `Slab beff = ${f2(s.beff)} m, ds = ${f2(ds)} m, M${fckD}. fyd = fy / 1.10 = ${f1(fyd)} MPa, fcd = 0.446×${fckD} = ${f1(fcdD)} MPa. MEd = ${f0(s.MEd)} kNm vs Mp = ${f0(s.Mp)} kNm.`, s.flexOK ? null : "fail"));
      ck.push(chk(gp, "Web shear buckling (IS 800 cl. 8.4)", s.VEd / Math.max(1, nW * s.sh.V), f0(s.VEd) + " kN", f0(nW * s.sh.V) + " kN", `Transverse stiffeners at ~${f1(s.hw)} m (c/d = 1). Web slenderness d/tw = ${f0(s.hw / s.tw)}.`, `hw = ${f0(s.hw * 1000)} mm, tw = ${f0(s.tw * 1000)} mm, fy = ${fy} MPa, λw = ${f2(s.sh.lw)}, V_Rd = ${f0(nW * s.sh.V)} kN.`));
      ck.push(chk(gp, "Web slenderness d / tw", (s.hw / s.tw) / 200, f0(s.hw / s.tw), "≤ 200", "Serviceability limit with transverse stiffeners.", `d / tw = ${f0(s.hw * 1000)} / ${f0(s.tw * 1000)} = ${f0(s.hw / s.tw)}.`));
      ck.push(chk(gp, "Top flange outstand b / t (semi-compact)", s.outst / s.outLim, f1(s.outst), "≤ " + f1(s.outLim), "IS 800 Table 2, welded compression flange, ε = √(250/fy).", `Outstand = (${f0(s.bft * 1000)} − ${f0((s.tw * nW / nFl) * 1000)}) / (2 × ${f0(s.tft * 1000)}) = ${f1(s.outst)} vs 13.6ε = ${f1(s.outLim)}.`));
      ck.push(chk(gp, isBox ? "Construction stage, top flanges (steel alone)" : "Construction stage, lateral-torsional buckling", s.sigC / Math.max(1, s.ltb.fbd), f0(s.sigC) + " MPa", f0(s.ltb.fbd) + " MPa", isBox ? "Closed box torsionally stiff; bending stress under wet concrete." : `Compression flange braced at ls = ${f2(s.ls)} m by cross-frames; λLT = ${f0(s.ltb.lam)}, χLT = ${f2(s.ltb.chi)}.`, `Construction M = ${f0(s.Ms1)} kNm on bare steel; σc = ${f0(s.sigC)} MPa vs fbd = ${f0(s.ltb.fbd)} MPa.`));
      ck.push(chk(gp, isChanConn ? "Shear connectors, ISMC 100×50 channels (IRC:22)" : "Shear connectors, Ø22 × 100 studs (IRC:22)", 110 / spacing, f0(spacing) + " mm c/c", "110 – 600 mm", `${isChanConn ? "ISMC 100×50×150 mm channel connectors" : `${nr} studs per row`}, ~${f0(studsGirder)} per ${isBox ? "box" : "girder"} per span.`, `Longitudinal shear Fc = ${f0(Fc)} kN; connector capacity PRd = ${f1(PRd)} kN; pitch = ${f0(spacing)} mm.`));
      ck.push(chk(gp, "Live load deflection (no impact)", dl / (L / 600), f1(dl * 1000) + " mm", "≤ " + f1(L / 600 * 1000) + " mm", "L/600 limit for steel road bridge girders (IRC:24).", `Short-term n = ${f1(nm)}, I_comp = ${Number(comp.I || 0).toFixed(3)} m⁴, δ = 5 M_ser L² / (48 E I) = ${f1(dl * 1000)} mm.`));
      ck.push(chk(gp, "Fatigue screening, bottom flange (IRC:24)", sigFat / lim, f1(sigFat) + " MPa", "≤ " + f1(lim) + " MPa", "Concept fatigue screen against detail category 71 / γmf.", `Δσ = 0.5 M_ser (D − yb) / I = ${f1(sigFat)} MPa vs 71 / 1.15 = ${f1(lim)} MPa.`));
      ck.push(chk(gp, "Bearing stiffener at support", Ru / Math.max(1, Rd), f0(Ru) + " kN", f0(Rd) + " kN", `Two plates ${f0(bs * 1000)} × 25 mm each side of web.`, `Factored reaction Ru = 1.4 × ${f0(R.Rb)} = ${f0(Ru)} kN vs stiffener capacity Rd = ${f0(Rd)} kN.`));
      if (cont) ck.push(chk(gp, "Hogging moment at support (steel section)", s.Mhog / Math.max(1, s.MpHog), f0(s.Mhog) + " kNm", f0(s.MpHog) + " kNm", `Slab concrete ignored. Top flange thickened to ${f0(s.tftH * 1000)} mm over 0.3 L at pier.`, `Mhog = ${f0(s.Mhog)} kNm vs Mp,hog = ${f0(s.MpHog)} kNm.`));
      R.pass = ck.every(c => c.status !== "fail") && R.gapOk;
      return R;
    };
  }

  function sizeTrussMemberWithFy(F, Lk, comp, lamMax, fy, bManM, tpManM) {
    const capOf = (b, t) => {
      const A = 4 * b * t - 4 * t * t, r = 0.4 * b, lam = Lk / Math.max(1e-4, r);
      let cap;
      if (comp) {
        const lb = lam / Math.PI * Math.sqrt(fy / ESS), al = 0.34, ph = 0.5 * (1 + al * (lb - 0.2) + lb * lb);
        const chi = Math.min(1, 1 / (ph + Math.sqrt(Math.max(0, ph * ph - lb * lb))));
        cap = chi * fy * A / GM0 * 1000;
      } else cap = 0.9 * fy * A / GM0 * 1000;
      return { A, b, tp: t, lam, cap, fail: cap < F || lam > lamMax };
    };
    if (bManM || tpManM) {
      const tList = tpManM ? [tpManM] : [0.016, 0.02, 0.025, 0.032, 0.04, 0.05];
      const bList = bManM ? [bManM] : Array.from({ length: 22 }, (_, i) => +(0.25 + 0.05 * i).toFixed(2));
      let bestM = null;
      for (const t of tList) for (const b of bList) {
        const c = capOf(b, t);
        if (!c.fail && (!bestM || c.A < bestM.A)) bestM = c;
      }
      if (bestM) return bestM;
      return capOf(bList[bList.length - 1], tList[tList.length - 1]);
    }
    let best = null;
    for (const t of [0.016, 0.02, 0.025, 0.032, 0.04]) for (let b = 0.25; b <= 1.3 + 1e-9; b += 0.05) {
      const c = capOf(b, t);
      if (c.lam > lamMax) continue;
      if (c.cap >= F && (!best || c.A < best.A)) best = { A: c.A, b: c.b, tp: c.tp, lam: c.lam, cap: c.cap };
    }
    if (!best) return capOf(1.3, 0.04);
    return best;
  }

  const _origDesignTruss = typeof designTruss === "function" ? designTruss : null;
  if (_origDesignTruss) {
    window.designTruss = function designTruss(P0, L, D, E) {
      const fy = fySteelOf(P0);
      const isMan = P0 && P0.steelSecAuto === false;
      const hasDsOv = P0 && numOk(P0.midasDsOv) && +P0.midasDsOv > 0.12;
      const hasTrussMan = isMan && (numOk(P0.stTrussPanels) || numOk(P0.stChordBMm) || numOk(P0.stChordThkMm));
      if (!hasDsOv && fy === 345 && !hasTrussMan) return _origDesignTruss(P0, L, D, E);

      const W = P0.W, Wc = P0.Wc, through = P0.tdeck !== "deck", st = P0.tsub || "warren", h = D;
      const ds = hasDsOv ? clamp(+P0.midasDsOv, 0.18, 0.50) : 0.22;
      const bt = through ? Wc + 1.4 : Math.max(4, Wc - 1.0);
      const aT = Math.min(8, Math.max(4, h * 0.85));
      const ndAuto = Math.max(4, 2 * Math.round(L / (2 * aT)));
      const nd = (isMan && numOk(P0.stTrussPanels) && +P0.stTrussPanels >= 4) ? Math.max(4, 2 * Math.round(+P0.stTrussPanels / 2)) : ndAuto;
      const a = L / nd;
      const mem = trussMembers(st, L, h, nd);
      const foot = P0.foot * (0.2 * 1.5 * GC + 1.5), sidl1 = 21 + foot, sidl2 = GBC * WCT * Wc;
      const Vdeck = W * ds * L * 1.02, floorKg = 110 * W * L, wDeck = Vdeck * GC / L, wFloor = floorKg * 9.81 / 1000 / L;
      const LL = llEffects(P0, E, 2, bt, "tbeam"), w1 = sidl1 / 2, w2 = sidl2 / 2;
      const bMan = (isMan && numOk(P0.stChordBMm) && +P0.stChordBMm >= 200) ? clamp(+P0.stChordBMm / 1000, 0.20, 2.20) : null;
      const tpMan = (isMan && numOk(P0.stChordThkMm) && +P0.stChordThkMm >= 10) ? clamp(+P0.stChordThkMm / 1000, 0.010, 0.080) : null;
      let wTruss = 0.4 * L, des = null;
      for (let it = 0; it < 5; it++) {
        const wDL = (wDeck + wFloor + wTruss) / 2;
        const Mu = x => 1.35 * (wDL + w1) * x * (L - x) / 2 + 1.75 * w2 * x * (L - x) / 2 + 1.5 * Math.min(LL.M, 1.1 * LL.M * 4 * x * (L - x) / (L * L));
        const Vu = x => (1.35 * (wDL + w1) + 1.75 * w2) * Math.abs(L / 2 - x) + 1.5 * LL.V * Math.max(x, L - x) / L;
        const Pp = Mu(L / 2) * 8 / (L * L) * a;
        const out = []; let kg = 0;
        for (const m of mem) {
          const dx = m.x2 - m.x1, dy = m.y2 - m.y1, len = Math.hypot(dx, dy), xm = (m.x1 + m.x2) / 2, sin = Math.max(0.1, Math.abs(dy) / len);
          let F, comp, kf, lamMax = 180;
          if (m.t === "top") { F = Mu(xm) / h; comp = true; kf = through ? 1.6 : 1.0; }
          else if (m.t === "bot") { F = Mu(xm) / h; comp = false; kf = 1; lamMax = 250; }
          else if (m.t === "post") { F = Vu(m.x1 === 0 ? 0 : L) / sin; comp = true; kf = 0.85; }
          else if (m.t === "diag") { F = Vu(xm) / sin / (st === "k" ? 2 : 1); comp = st !== "pratt"; kf = 0.85; if (!comp) lamMax = 250; }
          else { const V = Vu(xm); F = st === "pratt" ? V : st === "howe" ? V : st === "k" ? 0.5 * V : Math.max(Pp, 0.5 * V); comp = st === "howe" || st === "warrenv" ? !through && st === "warrenv" : true; if (!comp) lamMax = 250; kf = 0.85; }
          const useManThis = (m.t === "top" || m.t === "bot" || m.t === "post") ? bMan : (bMan ? Math.max(0.25, +(bMan * 0.75).toFixed(2)) : null);
          const sz = sizeTrussMemberWithFy(F, kf * len, comp, lamMax, fy, useManThis, tpMan);
          kg += sz.A * len * 7850; out.push(Object.assign({ t: m.t, F, comp, len, xm }, sz));
        }
        des = { out, kgTruss: kg, Mu, Vu, Pp };
        wTruss = kg * 2 * 1.25 * 1.12 * 9.81 / 1000 / L;
      }
      const wGtot = wDeck + wFloor + wTruss, kgTotal = des.kgTruss * 2 * 1.25 * 1.12 + floorKg;
      const R = {
        type: "truss", L, D, Dsup: through ? 1.3 : D + 0.9, cont: false, nG: 2, sp: bt, ds, bw: 0, Ag: 0, Dg: 0, cells: 0, Wb: 0, webs: 0, tw: 0,
        Vmain: 0, Vdeck, Vcross: 0, Vtot: Vdeck, form: W * L * 1.05 + 2 * ds * L, stagingArea: 0,
        wGtot, sidl1, sidl2, LL, MEd: des.Mu(L / 2), VEd: des.Vu(0), Mhog: 0, checks: [], sagDL: 1, sagLL: 1, through, st, nd, a, bt, members: mem, trussH: h,
      };
      R.Rline = (wGtot + sidl1 + sidl2) * L / 2 + LL.Vtot;
      R.RG = wGtot * L; R.RS1 = sidl1 * L; R.RS2 = sidl2 * L; R.RLL = LL.Rp; R.Rend = R.Rline; R.nb = 2; R.Rb = R.Rline / 2;
      R.steelKgPerSpan = 135 * Vdeck; R.structKg = kgTotal; R.studs = (Math.ceil(Wc / 1.5) + 1) * L * 8;
      R.des = des;
      const ck = R.checks, gp = "Superstructure";
      const worst = pred => des.out.filter(pred).reduce((b, m) => !b || m.F / m.cap > b.F / b.cap ? m : b, null);
      const roles = [["top", "Top chord, governing member", true], ["bot", "Bottom chord, governing member", false], ["diag", "Diagonals, governing member", null], ["vert", "Verticals / hangers, governing member", null], ["post", "End posts", true]];
      const ang = Math.atan2(st === "k" ? h / 2 : h, a) * 180 / Math.PI;
      ck.push(chk(gp, "Truss depth ratio L / h", (L / h) / 12, f1(L / h), "≤ 12", `${TRUSS_SUB[st]} ${through ? "through" : "deck"} truss, ${nd} panels of ${f2(a)} m, depth ${f2(h)} m (${P0.steelGrade || "E350"}).`, `L / h = ${f1(L)} / ${f2(h)} = ${f1(L / h)}.`, through && h < 6.5 ? "fail" : null));
      ck.push(chk(gp, "Diagonal inclination", ang < 30 || ang > 60 ? 1.1 : 0.8, f0(ang) + "°", "30°–60°", "Adjust panel count or truss depth so diagonals stay within 30°–60°.", `θ = atan(${f2(st === "k" ? h / 2 : h)} / ${f2(a)}) = ${f1(ang)}°.`, ang < 30 || ang > 60 ? "warn" : null));
      for (const [key, label, cflag] of roles) {
        const m = worst(x => x.t === key && (cflag === null ? true : x.comp === cflag)); if (!m) continue;
        const u = m.F / Math.max(1, m.cap);
        ck.push(chk(gp, label + (m.comp ? " (compression)" : " (tension)"), u, f0(m.F) + " kN", f0(m.cap) + " kN", `Hollow box ${f0(m.b * 1000)} × ${f0(m.b * 1000)} × ${f0(m.tp * 1000)} mm (${P0.steelGrade || "E350"}, fy=${fy} MPa), length ${f2(m.len)} m, KL/r = ${f0(m.lam)}.`,
          m.comp ? `IS 800 Perry-Robertson curve b (α=0.34), fy=${fy} MPa, γm0=1.10, Ag=${f0(m.A * 1e6)} mm², Pd=${f0(m.cap)} kN.` : `Tension capacity 0.9 × fy × Ag / 1.10 = ${f0(m.cap)} kN.`, m.fail ? "fail" : null));
      }
      const maxLam = Math.max(...des.out.filter(m => m.comp).map(m => m.lam)), maxLamT = Math.max(...des.out.filter(m => !m.comp).map(m => m.lam));
      ck.push(chk(gp, "Slenderness, compression members", maxLam / 180, f0(maxLam), "≤ 180", "IS 800 Table 3 limit for compression members.", `Max KL/r = ${f0(maxLam)} vs 180.`));
      ck.push(chk(gp, "Slenderness, tension members", maxLamT / 250, f0(maxLamT), "≤ 250", "IS 800 Table 3 limit for tension members.", `Max L/r = ${f0(maxLamT)} vs 250.`));
      const mt = des.out.filter(m => m.t === "top").sort((p, q) => Math.abs(p.xm - L / 2) - Math.abs(q.xm - L / 2))[0], mb = des.out.filter(m => m.t === "bot").sort((p, q) => Math.abs(p.xm - L / 2) - Math.abs(q.xm - L / 2))[0];
      const Ieq = mt.A * mb.A / (mt.A + mb.A) * h * h, Mser = LL.M / (1 + E.R70.i), dl = 5 * Mser * L * L / (48 * ESS * 1000 * Ieq) * 1.3;
      ck.push(chk(gp, "Live load deflection (no impact)", dl / (L / 600), f1(dl * 1000) + " mm", "≤ " + f1(L / 600 * 1000) + " mm", "L/600 limit (IRC:24).", `Ieq = ${f2(Ieq)} m⁴, δ = ${f1(dl * 1000)} mm.`));
      R.pass = ck.every(c => c.status !== "fail");
      return R;
    };
  }

  const _origDesignArch = typeof designArch === "function" ? designArch : null;
  if (_origDesignArch) {
    window.designArch = function designArch(P0) {
      const fy = fySteelOf(P0);
      const isMan = P0 && P0.steelSecAuto === false;
      const hasDsOv = P0 && numOk(P0.midasDsOv) && +P0.midasDsOv > 0.12;
      const hasArchMan = isMan && (numOk(P0.stChordBMm) || numOk(P0.stChordThkMm) || numOk(P0.stArchHangSpM));
      if (!hasDsOv && fy === 345 && !hasArchMan) return _origDesignArch(P0);

      const Lm = P0.main, W = P0.W, Wc = P0.Wc, { w1, w2 } = sidlOf(P0), qLL = qUDL(P0), f = Lm / P0.rise, bt = Wc + 1.4;
      const ds = hasDsOv ? clamp(+P0.midasDsOv, 0.18, 0.50) : 0.22;
      const hs = (isMan && numOk(P0.stArchHangSpM) && +P0.stArchHangSpM >= 3) ? clamp(+P0.stArchHangSpM, 3, 16) : 8;
      const bMan = (isMan && numOk(P0.stChordBMm) && +P0.stChordBMm >= 500) ? clamp(+P0.stChordBMm / 1000, 0.5, 3.5) : null;
      const tpMan = (isMan && numOk(P0.stChordThkMm) && +P0.stChordThkMm >= 14) ? clamp(+P0.stChordThkMm / 1000, 0.014, 0.080) : null;
      const wDeck = W * ds * GC * 1.02, wFloor = 110 * W * 9.81 / 1000, Sarc = Lm * (1 + 8 / 3 * Math.pow(f / Lm, 2));
      let wSt = 0.35 * Lm, out = null;
      const evalBoxRib = (b, t, Nrib, Mrib) => {
        const A = 4 * b * t - 4 * t * t, r = 0.4 * b, Lk = 0.5 * Sarc, lam = Lk / r;
        const lb = lam / Math.PI * Math.sqrt(fy / ESS), al = 0.34, ph = 0.5 * (1 + al * (lb - 0.2) + lb * lb), chi = Math.min(1, 1 / (ph + Math.sqrt(Math.max(0, ph * ph - lb * lb))));
        const Pd = chi * fy * A / GM0 * 1000, Md = fy / GM0 * 1.5 * b * b * t * 1000, inter = Nrib / Pd + Mrib / Md;
        return { A, b, t, lam, chi, Pd, Md, inter, fail: inter > 1 || lam > 180 };
      };
      for (let it = 0; it < 6; it++) {
        const wDL = wDeck + wFloor + wSt, qu = 1.35 * (wDL + w1) + 1.75 * w2 + 1.5 * qLL, qs = wDL + w1 + w2 + qLL;
        const Hu = qu * Lm * Lm / (8 * f), Hs = qs * Lm * Lm / (8 * f), Nrib = Hu / 2 * Math.sqrt(1 + Math.pow(4 * f / Lm, 2)), Mrib = 1.5 * qLL * Lm * Lm / 50 / 2 * 0.5;
        let best = null;
        const tCands = tpMan ? [tpMan] : [0.025, 0.03, 0.035, 0.04, 0.05, 0.06];
        const bCands = bMan ? [bMan] : Array.from({ length: 23 }, (_, i) => +(0.8 + 0.1 * i).toFixed(2));
        for (const t of tCands) for (const b of bCands) {
          const c = evalBoxRib(b, t, Nrib, Mrib);
          if (!c.fail && (!best || c.A < best.A)) best = c;
        }
        if (!best) best = evalBoxRib(bCands[bCands.length - 1], tCands[tCands.length - 1], Nrib, Mrib);
        const At = 1.25 * (Hu / 2) / (0.9 * fy / GM0 * 1000), Fh = qu * hs / 2, Ah = 3.0 * (qs * hs / 2) / 1570e3 * 1.08;
        const kgRib = 2 * best.A * Sarc * 7850 * 1.20, kgTie = 2 * At * Lm * 7850 * 1.35, kgBrace = 0.12 * kgRib, kgHang = 2 * Math.floor(Lm / hs) * 2 * Ah * (3 + 2 / 3 * f * 0.8) * 7850 * 1.2;
        wSt = (kgRib + kgTie + kgBrace) * 9.81 / 1000 / Lm;
        out = { wDL, qu, qs, Hu, Hs, Nrib, Mrib, best, At, Fh, Ah, kgRib, kgTie, kgBrace, kgHang, kgFloor: 110 * W * Lm };
      }
      return Object.assign({ Lm, W, f, bt, ds, hs, Sarc, wDeck, wFloor, w1, w2, qLL }, out);
    };
  }

  function _appendStage1PscTransferChecks(R, P0) {
    if (!R || !P0 || (P0.type !== "psci" && P0.type !== "box")) return R;
    const L = +R.L || 30, D = +R.D || 2.0, ds = +R.ds || (P0.type === "box" ? 0.30 : 0.22);
    const nStr = Math.max(1, +R.nStr || 12);
    const fckG = Math.max(30, +P0.fckG || 45);
    const fciRatio = clamp(numOk(P0.fciRatio) ? +P0.fciRatio : 0.80, 0.65, 0.98);
    const fci = +(fciRatio * fckG).toFixed(2);
    const limCs1 = +(0.50 * fci).toFixed(2);
    const limCs3 = +(0.48 * fckG).toFixed(2);

    if (P0.type === "psci") {
      const hPre = Math.max(0.60, D - ds);
      const twoStage = L >= 25.0;
      const stg1Share = L >= 36.0 ? 0.42 : (twoStage ? 0.50 : 1.00);
      const A_mid = Math.max(0.55, 0.22 * 1.00 + 0.28 * Math.max(0.20, hPre - 0.64) + 0.38 * 0.85 + 0.06);
      const Z_bot = 0.175 * A_mid * hPre;
      const P_cs1 = (nStr * stg1Share) * 0.1781;
      const Msw_mid = (0.025 * A_mid * L * L) / 8.0;
      const sigCs1 = P_cs1 / A_mid + Math.max(0, P_cs1 * (0.20 * hPre) - 0.36 * Msw_mid) / Z_bot;
      const uCs1 = sigCs1 / Math.max(1.0, limCs1);

      R.checks.push(chk(
        "Superstructure",
        "Prestress transfer compression at yard release (0.50·f_ci, IRC:112 cl. 7.9.2)",
        uCs1,
        f2v(sigCs1) + " MPa",
        "≤ " + f2v(limCs1) + " MPa",
        twoStage
          ? `2-stage post-tensioned L-girder: ~${Math.round(stg1Share * 100)}% strands tensioned in precast yard at f_ci = ${f2v(fci)} MPa (${Math.round(fciRatio * 100)}% of M${fckG}); parabolic cable draping + 900 mm solid end-block.`
          : `Single-stage post-tensioned girder at yard release f_ci = ${f2v(fci)} MPa (${Math.round(fciRatio * 100)}% of M${fckG}).`,
        `Critical end-of-taper station x = 0.10L: σ_c,CS1 = ${f2v(sigCs1)} MPa ≤ 0.50·f_ci = ${f2v(limCs1)} MPa.`
      ));

      if (twoStage) {
        const P_tot = nStr * 0.172;
        const Mdl_mid = (0.025 * (A_mid + (R.sp || 2.5) * ds) * L * L) / 8.0;
        const sigCs3 = P_tot / A_mid + Math.max(0, P_tot * (0.31 * hPre) - 0.36 * Mdl_mid) / Z_bot;
        const uCs3 = sigCs3 / Math.max(1.0, limCs3);
        R.checks.push(chk(
          "Superstructure",
          "Stage-2 post-deck stressing compression (0.48·f_ck, IRC:112 cl. 12.2.1)",
          uCs3,
          f2v(sigCs3) + " MPa",
          "≤ " + f2v(limCs3) + " MPa",
          `Remaining Stage-2 parabolic cables stressed on site after wet deck concrete pour on mature (≥28d, M${fckG}) precast girder.`,
          `Critical end-of-taper station x = 0.10L: σ_c,CS3 = ${f2v(sigCs3)} MPa ≤ 0.48·f_ck = ${f2v(limCs3)} MPa.`
        ));
        R.pass = Boolean(R.pass && uCs1 <= 1.0 && uCs3 <= 1.0);
      } else {
        R.pass = Boolean(R.pass && uCs1 <= 1.0);
      }
    } else {
      // Post-tensioned PSC Box Girder (`box`)
      const A_box = Math.max(2.5, (R.Vmain || 80) / Math.max(1.0, L));
      const Z_box = 0.24 * A_box * D;
      const P_box = nStr * 0.1781;
      const Msw_box = (0.025 * A_box * L * L) / 8.0;
      const sigBoxTr = P_box / A_box + Math.max(0, P_box * (0.22 * D) - 0.36 * Msw_box) / Z_box;
      const uBoxTr = sigBoxTr / Math.max(1.0, limCs1);
      R.checks.push(chk(
        "Superstructure",
        "Prestress transfer compression at release (0.50·f_ci, IRC:112 cl. 7.9.2)",
        uBoxTr,
        f2v(sigBoxTr) + " MPa",
        "≤ " + f2v(limCs1) + " MPa",
        `Post-tensioned box girder with parabolic web tendons at f_ci = ${f2v(fci)} MPa (${Math.round(fciRatio * 100)}% of M${fckG}).`,
        `σ_c,CS1 = ${f2v(sigBoxTr)} MPa ≤ 0.50·f_ci = ${f2v(limCs1)} MPa.`
      ));
      R.pass = Boolean(R.pass && uBoxTr <= 1.0);
    }
    return R;
  }

  // RCC solid slab: steel trace (required -> selected bar -> provided) and the minimum-steel check on PROVIDED steel.
  // The base engine compared Ast,min with the REQUIRED Ast, so a slab whose bars already exceed Ast,min was reported
  // as FAIL whenever the flexural demand was below the minimum (e.g. 6 m span, D = 1.10 m: 1,131 < 1,615 mm2/m while
  // the selected bars give 2,011 mm2/m). The effective depth is recomputed exactly as the base engine does.
  function _fixSlabSteelTrace(R, P0) {
    if (!R || R.type !== "slab" || !R.barFit || !Number.isFinite(R.MEd)) return R;
    try {
      const fck = +P0.fckG;
      const d0 = (R.D - 0.075) * 1000;
      const fl0 = rcFlex(R.MEd, 1000, d0, fck);
      const b0 = slabBars(Math.max(fl0.Ast, astMin(1000, d0, fck)), { maxLayers: 2 });
      const d = b0.lose > 0 ? d0 - b0.lose : d0;
      let bf = R.barFit;
      const astReq = Number.isFinite(R.Ast) ? R.Ast : Infinity;
      const aMin = astMin(1000, d, fck);
      // Bar selection review: the base rule takes the smallest bar whose pitch just reaches the 100 mm pouring
      // minimum, so the spacing check always sits at its limit. For a single layer, prefer the next bar size that
      // leaves at least 25 mm more pitch (same layer count, so d is unchanged); keep the base choice if none does.
      if (bf && bf.ok && bf.layers === 1 && Number.isFinite(astReq)) {
        const need = Math.max(astReq, aMin);
        const minPOf = dia => Math.max(100, dia + Math.max(dia, CLEAR_MIN));
        if (bf.s < minPOf(bf.dia) + 25) {
          for (const dia of [12, 16, 20, 25, 32].filter(x => x > bf.dia)) {
            const s = Math.min(300, Math.floor(1000 * BAR_A(dia) / need / 25) * 25);
            if (s >= minPOf(dia) + 25) {
              const oldTxt = R.bars;
              bf = { ok: true, dia, s, layers: 1, lose: 0, text: `Ø${dia} @ ${s} c/c`, Ast: 1000 * BAR_A(dia) / s, clearAct: s - dia };
              R.barFit = bf;
              R.bars = bf.text;
              const iS = R.checks.findIndex(c => /^Bar spacing for concrete pouring/.test(c.label));
              if (iS >= 0) {
                const c0 = R.checks[iS];
                R.checks[iS] = chk("Superstructure", c0.label, minPOf(dia) / s, R.bars,
                  "pitch ≥ " + minPOf(dia) + " mm, clear ≥ " + Math.max(dia, CLEAR_MIN) + " mm",
                  `Bars at ${s} mm pitch (${s - dia} mm clear) leave room for the needle vibrator and aggregate.`,
                  `Lightest bar at the 100 mm minimum pitch was ${oldTxt}; Ø${dia} @ ${s} c/c is selected instead to keep at least 25 mm margin on the pouring pitch with the same steel demand ${f0(need)} mm²/m.`);
              }
              R.checks.forEach((c, k) => {
                if (k !== iS && typeof c.demand === "string" && c.demand.includes(oldTxt)) c.demand = c.demand.split(oldTxt).join(R.bars);
                ["note", "steps"].forEach(f => { if (typeof c[f] === "string" && c[f].includes(oldTxt)) c[f] = c[f].split(oldTxt).join(R.bars); });
              });
              break;
            }
          }
        }
      }
      const astProv = bf.ok ? +bf.Ast : 0;
      R.dEff = d;
      R.AstReq = astReq;
      R.AstMin = aMin;
      R.AstDesign = Math.max(astReq, aMin);
      R.AstProv = astProv;
      R.barDia = bf.dia;
      R.barS = bf.s;
      R.barLayers = bf.layers;
      const i = R.checks.findIndex(c => /^Minimum tension steel/.test(c.label));
      if (i >= 0) {
        R.checks[i] = chk("Superstructure", "Minimum tension steel (IRC:112 cl. 16.5.1.1)",
          astProv > 0 ? aMin / astProv : Infinity,
          f0(astProv) + " mm²/m provided", "≥ " + f0(aMin) + " mm²/m",
          `Checked on the provided bars ${R.bars}. Ast,req (ULS) = ${f0(astReq)} mm²/m.`,
          `Ast,min = max(0.26 fctm/fyk b d, 0.0013 b d) with b = 1000 mm, d = ${f0(d)} mm, fck = ${fck} MPa = ${f0(aMin)} mm²/m. Provided ${R.bars} = ${f0(astProv)} mm²/m.`);
      }
      R.checks.push(chk("Superstructure", "Main bottom steel provided vs required (per m width)",
        astProv > 0 ? R.AstDesign / astProv : Infinity,
        f0(astProv) + " mm²/m (" + R.bars + ")", "≥ " + f0(R.AstDesign) + " mm²/m",
        "Provided = selected bar area per metre; required = max(ULS Ast, Ast,min).",
        `Ast,req = ${f0(astReq)} mm²/m, Ast,min = ${f0(aMin)} mm²/m, d = ${f0(d)} mm. Provided Ø${bf.dia} @ ${bf.s} c/c${bf.layers > 1 ? " × " + bf.layers + " layers" : ""} = ${f0(astProv)} mm²/m.`));
      // Steel estimate from the provided main bars (base engine used the required Ast).
      const kgProv = astProv * 0.00785 * 1.5 * P0.W * R.L;
      if (astProv > 0 && Number.isFinite(kgProv)) R.steelKgPerSpan = kgProv;
    } catch (_) { /* keep base result */ }
    return R;
  }

  const _origDesignSuper = typeof designSuper === "function" ? designSuper : null;
  if (_origDesignSuper) {
    window.designSuper = function designSuper(P0, L, cont, D, E) {
      if (P0.type === "splate" || P0.type === "sbox") return window.designSteelGirder(P0, L, cont, D, E);
      if (P0.type === "truss") return window.designTruss(P0, L, D, E);
      if (P0.type === "slab") return _fixSlabSteelTrace(_origDesignSuper(P0, L, cont, D, E), P0);
      const hasDsOv = P0 && P0.type !== "slab" && numOk(P0.midasDsOv) && +P0.midasDsOv > 0.12;
      const hasNgOv = P0 && (P0.type === "tbeam" || P0.type === "psci") && numOk(P0.midasNgOv) && +P0.midasNgOv >= 2;
      const hasBwOv = P0 && (P0.type === "tbeam" || P0.type === "psci") && numOk(P0.bw) && +P0.bw >= 0.20;
      if (!hasDsOv && !hasNgOv && !hasBwOv) return _appendStage1PscTransferChecks(_origDesignSuper(P0, L, cont, D, E), P0);

      const t = P0.type, W = P0.W, Wc = P0.Wc, fckG = P0.fckG;
      const sagDL = cont ? 0.64 : 1, sagLL = cont ? 0.8 : 1, shF = cont ? 1.15 : 1;
      const foot = P0.foot * (0.2 * 1.5 * GC + 1.5);
      const sidl1 = 21 + foot, sidl2 = GBC * WCT * Wc;
      const lv = P0._lv || 0;
      let nG = 1, sp = 0, ds = hasDsOv ? clamp(+P0.midasDsOv, 0.18, 0.50) : (t === "box" ? 0.30 : 0.22);
      let bw = 0.3, Ag = 0, Dg = 0, cells = 0, Wb = 0, webs = 0, tw = 0;
      let Vmain = 0, Vdeck = 0, Vcross = 0, form = 0, stagingArea = 0;
      if (t === "tbeam" || t === "psci") {
        nG = (hasNgOv ? clamp(Math.round(+P0.midasNgOv), 2, 12) : Math.max(3, Math.round((W - 1.9) / 2.6) + 1)) + lv;
        sp = (W - 1.9) / Math.max(1, nG - 1);
      }
      if (t === "tbeam") {
        bw = hasBwOv ? clamp(+P0.bw, 0.22, 0.90) : ((L <= 16 ? 0.35 : 0.40) + 0.05 * Math.min(lv, 2));
        const hw = Math.max(0.20, D - ds);
        Vmain = nG * bw * hw * L * 1.05; Vdeck = W * ds * L;
        const nx = Math.max(2, Math.ceil(L / 5) + 1); Vcross = nx * 0.30 * 0.7 * hw * (nG - 1) * Math.max(0.3, sp - bw);
        form = (nG * (bw + 2 * hw) * L + Math.max(0, W - nG * bw) * L) * 1.10; stagingArea = W * L;
      } else if (t === "psci") {
        bw = hasBwOv ? clamp(+P0.bw, 0.22, 0.70) : 0.30; Dg = Math.max(0.35, D - ds); Ag = (0.38 + Math.max(0, bw - 0.30) * 0.45) * Dg;
        Vmain = nG * Ag * L * 1.04; Vdeck = W * ds * L;
        const nx = 2 + Math.round(L / 12); Vcross = nx * 0.25 * 0.75 * Dg * (nG - 1) * Math.max(0.3, sp - bw);
        form = nG * (2 * Dg + 2.4) * L + 0.8 * W * L;
      } else {
        cells = Math.max(1, Math.round((W - 4.4) / 7)) + [0, 0, 0, 1, 2][Math.min(lv, 4)];
        webs = cells + 1;
        tw = (D < 2.0 ? 0.35 : D < 3.0 ? 0.45 : 0.6) + [0, 0.1, 0.2, 0.2, 0.3][Math.min(lv, 4)];
        Wb = Math.max(3, W - 2 * Math.min(2.4, 0.3 * W));
        const tb = D > 3 ? 0.30 : 0.25;
        const hIn = Math.max(0.20, D - ds - tb);
        const A = W * ds + Wb * tb + webs * tw * hIn * 1.05 + 0.5;
        Vmain = A * L * 1.03;
        form = (W + 2 * D + Wb + 2 * cells * hIn) * L; stagingArea = W * L;
        bw = webs * tw;
      }
      const Vtot = Vmain + Vdeck + Vcross;
      const wGtot = Vtot * GC / L;
      let wg, w1, w2, LL;
      if (t === "box") { wg = wGtot; w1 = sidl1; w2 = sidl2; LL = llEffects(P0, E, 1, 0, "box"); }
      else { wg = wGtot / nG; w1 = sidl1 / nG; w2 = sidl2 / nG; LL = llEffects(P0, E, nG, sp, t); }
      const Ms = w => w * L * L / 8, Vs = w => w * L / 2;
      const MEd = (1.35 * (Ms(wg) + Ms(w1)) + 1.75 * Ms(w2)) * sagDL + 1.5 * LL.M * sagLL;
      const VEd = shF * (1.35 * (Vs(wg) + Vs(w1)) + 1.75 * Vs(w2) + 1.5 * LL.V);
      const Mhog = cont ? (1.35 * (Ms(wg) + Ms(w1)) + 1.75 * Ms(w2)) * 0.8 + 1.5 * LL.M * 0.9 : 0;
      const Rline = (wGtot + sidl1 + sidl2) * L / 2 + LL.Vtot;
      const R = {
        type: t, L, D, cont, nG, sp, ds, bw, Ag, Dg, cells, Wb, webs, tw, Vmain, Vdeck, Vcross, Vtot, form, stagingArea,
        wGtot, sidl1, sidl2, LL, MEd, VEd, Mhog, Rline, checks: [], sagDL, sagLL, lv,
      };
      R.RG = wGtot * L; R.RS1 = sidl1 * L; R.RS2 = sidl2 * L; R.RLL = LL.Rp * (cont ? 1.1 : 1);
      R.Rend = Rline;
      R.nb = t === "box" ? 2 : nG;
      R.Rb = Rline / R.nb;
      const ck = R.checks, rat = L / D, impGov = LL.gov;
      if (t === "tbeam") {
        let d = (D - 0.13) * 1000; const b0 = (sp - bw) / 2;
        const bi = Math.min(0.2 * b0 + 0.1 * L, 0.2 * L, b0), beff = bw + 2 * bi;
        let fl = rcFlex(MEd, beff * 1000, d, fckG, bw * 1000, ds * 1000), fit = barFit(fl.Ast, bw * 1000, { dias: [25, 32, 36], maxLayers: 3 });
        if (fit.ok && fit.lose > 0) { d -= fit.lose; fl = rcFlex(MEd, beff * 1000, d, fckG, bw * 1000, ds * 1000); fit = barFit(fl.Ast, bw * 1000, { dias: [25, 32, 36], maxLayers: 3 }); }
        R.Ast = fl.Ast; R.beff = beff; R.barFit = fit; R.bars = fit.ok ? fit.text : "n/a";
        const allow = (cont ? 26 : 20) * 0.8, u1 = (L / (d / 1000)) / allow;
        ck.push(chk("Superstructure", "Span / effective depth", u1, f1(L / (d / 1000)), "≤ " + f1(allow), "Basic L/d reduced by 0.8 for flanged section.", `L/d = ${f1(L / (d / 1000))}; limit = ${f1(allow)}.`));
        ck.push(chk("Superstructure", "Flexure, ultimate (governing girder)", fl.u / 0.456, f0(MEd) + " kNm", "xu/d ≤ 0.456",
          `Ast ≈ ${f0(fl.Ast)} mm² (${R.bars}); deck slab ds = ${f0(ds * 1000)} mm; LL governed by ${impGov}.`,
          `Flange width b_eff = ${f2(beff)} m; ds = ${f2(ds)} m; d = ${f0(d)} mm; MEd = ${f0(MEd)} kNm; xu/d = ${f2(fl.u)}.`));
        const fctm = 0.259 * Math.pow(fckG, 2 / 3), Amin = Math.max(0.26 * fctm / FY * bw * 1000 * d, 0.0013 * bw * 1000 * d);
        ck.push(chk("Superstructure", "Minimum tension steel (IRC:112 cl. 16.5.1.1)", Amin / fl.Ast, f0(fl.Ast) + " mm²", "≥ " + f0(Amin) + " mm²", "Ast,min = max(0.26 fctm/fyk bt d, 0.0013 bt d).", ""));
        const rho = fl.Ast / (bw * 1000 * D * 1000);
        ck.push(chk("Superstructure", "Tension steel ratio (web)", rho / 0.04, f2(rho * 100) + " %", "≤ 4 %", "Congested bars if above 4 % of the web area.", ""));
        const vmax = vrdMax(fckG, bw * 1000, 0.9 * d);
        ck.push(chk("Superstructure", "Shear at support (girder)", VEd / vmax, f0(VEd) + " kN", f0(vmax) + " kN", "Web crushing check; links to be designed.", ""));
        ck.push(chk("Superstructure", "Bar arrangement for concrete pouring", fit.ok ? Math.min(0.9, 0.3 * fit.layers) : 1.4, R.bars, "≤ 3 layers, clear ≥ " + Math.max(fit.dia || 25, CLEAR_MIN) + " mm", fit.ok ? `Bars per layer ${fit.n1}.` : "Bars cannot be placed in three layers.", ""));
        const gap = sp - bw;
        ck.push(chk("Superstructure", "Clear gap between webs for pouring and shuttering", 0.5 / gap, f2(gap) + " m", "≥ 0.50 m", "Room for formwork and vibrators between adjacent webs.", ""));
        R.gapOk = gap >= 0.5;
        R.steelKgPerSpan = (Number.isFinite(fl.Ast) ? fl.Ast : 0) * 1e-6 * 7850 * (L + 1) * nG * 1.45 + 110 * Vdeck + 120 * Vcross;
        R.pass = fl.ok && fit.ok && R.gapOk && u1 <= 1 && rho <= 0.04 && VEd <= vmax;
      } else {
        const dmm = D * 1000, fpd = 0.87 * FPK, uf = t === "psci" ? 1.7 : 1.25;
        const Aps = uf * MEd * 1e6 / (0.8 * dmm * fpd), nStr = Math.ceil(Aps / 140);
        R.Aps = Aps; R.nStr = nStr;
        const perWeb = tw <= 0.45 ? 152 : 152 + (tw - 0.45) * 600, lim = t === "psci" ? 76 : Math.round(webs * perWeb);
        const cables = Math.ceil(nStr / 19);
        const allow = t === "psci" ? (cont ? 24 : 22) : (cont ? 30 : 28), u1 = rat / allow;
        ck.push(chk("Superstructure", "Span / overall depth", u1, f1(rat), "≤ " + allow, "Usual practice limit.", `L/D = ${f1(L)} / ${f2(D)} = ${f1(rat)}.`));
        ck.push(chk("Superstructure", "Prestress, ultimate flexure", nStr / lim, nStr + " strands" + (t === "psci" ? " / girder" : " / box"), "≤ " + lim,
          `${cables} cable${cables > 1 ? "s" : ""} of 19 × Ø15.2 mm; deck slab ds = ${f0(ds * 1000)} mm; LL governed by ${impGov}.`, ""));
        if (t === "psci") {
          const gap = sp - 0.8;
          ck.push(chk("Superstructure", "Clear gap between top flanges for pouring", 0.6 / gap, f2(gap) + " m", "≥ 0.60 m", "Deck concrete is poured through the gap between precast top flanges.", ""));
          R.gapOk = gap >= 0.6;
        }
        const dv = Math.max(0.35, D - 0.2), z = 0.9 * dv * 1000, vmax = t === "psci" ? vrdMax(fckG, 300, z) : vrdMax(fckG, webs * tw * 1000, z);
        ck.push(chk("Superstructure", t === "psci" ? "Shear at support (girder web)" : "Shear at support (all webs)", VEd / vmax, f0(VEd) + " kN", f0(vmax) + " kN", "Web crushing check.", ""));
        R.strandKg = t === "psci" ? nStr * 1.10 * (L + 1.5) * nG : nStr * 1.10 * (L + 1.5);
        R.steelKgPerSpan = t === "psci" ? 140 * Vmain + 120 * Vdeck + 120 * Vcross : 150 * Vtot;
        R.pass = u1 <= 1 && nStr <= lim && VEd <= vmax && (t !== "psci" || R.gapOk);
        _appendStage1PscTransferChecks(R, P0);
      }
      return R;
    };
  }

  // ---------- 5. Engine Wrapper (Analyze / AnalyzeLong / AnalyzeBox) ----------
  const _origAnalyze = typeof analyze === "function" ? analyze : null;
  const _origAnalyzeLong = typeof analyzeLong === "function" ? analyzeLong : null;
  const _origAnalyzeBox = typeof analyzeBox === "function" ? analyzeBox : null;

  function isSteelBridge(p) {
    if (!p) return false;
    return Boolean(
      (typeof STEEL_TYPES !== "undefined" && STEEL_TYPES.includes(p.type)) ||
      p.type === "truss" || p.type === "arch" || p.type === "susp" ||
      (p.type === "cs" && p.csDeck === "comp")
    );
  }
  function steelGradesTxt(p) {
    const re = (p && p.rebarGrade) || "Fe500D";
    return isSteelBridge(p) ? `${re} / ${(p && p.steelGrade) || "E350"}` : `${re} (rebar)`;
  }
  function foundDepthBelowGL(fObj) {
    if (!fObj) return 2.5;
    if (fObj.kind === "pile") {
      // Ltot = LsShaft + Le + 0.5 (where 0.5 m is cut-off/embedment inside pile cap, so physical shaft below cap bottom = Ltot - 0.5)
      const shaftBelowCap = fObj.Ltot != null ? Math.max(0, fObj.Ltot - 0.5) : ((fObj.Ls || 0) + (fObj.Le || 8));
      return +((fObj.capTopBelow || 0) + (fObj.tc || 1.5) + shaftBelowCap).toFixed(2);
    }
    if (fObj.kind === "well") return +(fObj.Df || 8.0).toFixed(2);
    return +(fObj.Df || (fObj.tf ? fObj.tf + 0.8 : 2.2)).toFixed(2);
  }
  function gripBelowScour(fObj, dScHfl, soilKey) {
    const isRock = String(soilKey || "").toLowerCase() === "rock";
    if (!fObj) return isRock ? 0.6 : 2.0;
    if (fObj.kind === "well") {
      if (isRock) return 1.0;
      return Math.max(2.0, +((dScHfl || 4) / 3).toFixed(2));
    }
    if (fObj.kind === "pile") {
      const Dp = fObj.Dp || 1.2;
      if (isRock) return +Math.max(2.5, 2.5 * Dp).toFixed(2);
      // BUG 5: IRC:78 Cl. 705.2 / 709.1 soil pile embedment below MSL — no arbitrary 6.0 m cap so Ø2.0m piles get full >= 3.0D!
      return +Math.max(3.5, 3.0 * Dp, (dScHfl || 4) / 3).toFixed(2);
    }
    return isRock ? 0.6 : 2.0;
  }

  function _expMinGrade(exposure, bridgeType) {
    const isPsc = bridgeType === "psci" || bridgeType === "box" || bridgeType === "cs" || bridgeType === "extra";
    const map = { moderate: isPsc ? 35 : 30, severe: isPsc ? 40 : 35, very_severe: 40, extreme: 45 };
    return map[exposure || "moderate"] || 30;
  }

  // ---------- 4D-BIS. Live 3D BBS Steel Sync into Stage-1 BOQ (v6.93.0 — K-258) ----------
  // Pure IRC standard quantities ONLY — NEVER pulls or applies Check-Panel-only Extra FOS!
  let _lastAppliedBbs3dHash = "";
  let _bbs3dSyncTimer = null;

  function _bbsSigMatchesBridge(bbsObj, Pwork, r) {
    if (!bbsObj || typeof bbsObj !== "object" || !bbsObj.sig || !Pwork) return false;
    const bt = String(Pwork.type || "psci").toLowerCase();
    const nSp = Math.max(1, Math.round(Number((r && r.nS) || Pwork.spans || Pwork.nSp || 1)));
    const totL = Number(Pwork.total || ((r && r.Ls) ? r.Ls * nSp : 0) || Pwork.L || 0);
    const spL = Number((r && r.Ls) || Pwork.L || (totL / nSp) || 0);
    const W = Number(Pwork.W || Pwork.width || 0);
    const matchL = v => Number.isFinite(v) && v > 0 && ((totL > 0 && Math.abs(v - totL) <= 0.25) || (spL > 0 && Math.abs(v - spL) <= 0.25));
    const matchW = v => Number.isFinite(v) && v > 0 && W > 0 && Math.abs(v - W) <= 0.25;

    let sigObj = null;
    if (typeof bbsObj.sig === "object" && !Array.isArray(bbsObj.sig)) {
      sigObj = bbsObj.sig;
    } else if (typeof bbsObj.sig === "string") {
      const sTrim = bbsObj.sig.trim();
      if (!sTrim) return false;
      if (sTrim.startsWith("{")) {
        try { sigObj = JSON.parse(sTrim); } catch (_) { sigObj = null; }
      }
      if (!sigObj) {
        const toks = sTrim.split(/[|:,;/\s]+/).filter(Boolean).map(t => t.replace(/^[a-zA-Z_]+=/, ""));
        if (toks.length < 4) return false;
        const sType = String(toks[0] || "").toLowerCase();
        const sLen = Number(toks[1]);
        const sNsp = Number(toks[2]);
        const sW = Number(toks[3]);
        if (sType !== bt) return false;
        if (!Number.isFinite(sNsp) || Math.round(sNsp) !== nSp) return false;
        if (!matchL(sLen) || !matchW(sW)) return false;
        if (toks.length >= 5 && Pwork.spanMode && toks[4] && String(toks[4]).toLowerCase() !== String(Pwork.spanMode).toLowerCase()) return false;
        return true;
      }
    } else {
      return false;
    }
    if (!sigObj || typeof sigObj !== "object") return false;
    const oType = String(sigObj.type || sigObj.bridgeType || "").toLowerCase();
    const oLen = Number(sigObj.L != null ? sigObj.L : (sigObj.total != null ? sigObj.total : sigObj.total_length_m));
    const oNsp = Number(sigObj.nSp != null ? sigObj.nSp : (sigObj.spans != null ? sigObj.spans : sigObj.nS));
    const oW = Number(sigObj.W != null ? sigObj.W : (sigObj.width != null ? sigObj.width : sigObj.deck_width_m));
    return oType === bt && Number.isFinite(oNsp) && Math.round(oNsp) === nSp && matchL(oLen) && matchW(oW);
  }

  function _extractLive3dBbsBuckets(bbsObj) {
    const out = {
      superKg: 0,
      piersKg: 0,
      abutKg: 0,
      pierCapKg: 0,
      pierPileKg: 0,
      pierFndTotalKg: 0,
      abutCapKg: 0,
      abutPileKg: 0,
      abutFndTotalKg: 0,
      foundationSlotKg: 0,
      sharedCapKg: 0,
      sharedPileKg: 0,
      scalarTotalKg: 0,
      hasBucket: false,
    };
    if (!bbsObj || typeof bbsObj !== "object") return out;

    const srcList = [
      bbsObj.byGroup, bbsObj.by_group, bbsObj.groups,
      bbsObj.byComponent, bbsObj.by_component, bbsObj.components, bbsObj.buckets,
      bbsObj,
    ].filter(x => x && typeof x === "object" && !Array.isArray(x));

    const pickFirst = keys => {
      for (const src of srcList) {
        for (const k of keys) {
          const v = Number(src[k]);
          if (Number.isFinite(v) && v > 0) return v;
        }
      }
      return 0;
    };
    const sumKeys = keys => {
      let s = 0;
      const used = new Set();
      for (const src of srcList) {
        for (const k of keys) {
          if (used.has(k)) continue;
          const v = Number(src[k]);
          if (Number.isFinite(v) && v > 0) {
            s += v;
            used.add(k);
          }
        }
      }
      return s;
    };

    out.superKg = pickFirst(["superstructure", "Superstructure", "super", "superstructure_kg", "superKg"])
      || sumKeys(["deck_slab", "main_girder", "rcc_girder", "psci_girder", "psc_box", "psc_box_1cell", "solid_slab", "tbeam_3g", "cross_girder", "cross_girder_int", "box_culvert", "box_2cell"]);
    out.piersKg = pickFirst(["piers", "Piers", "pier", "piers_kg", "pierKg"])
      || sumKeys(["pier_cap", "pier_column", "pier_stem", "pier_circ", "pier_rect"]);
    out.abutKg = pickFirst(["abutments", "Abutments", "abutment", "abutment_stem", "abutments_kg", "abutKg"]);

    out.pierCapKg = pickFirst(["pier_pile_cap", "pier_cap_fnd", "pier_footing", "pier_raft", "pier_well", "pier_pile_cap_kg"]);
    out.pierPileKg = pickFirst(["pier_piles", "pier_pile", "pier_pile_shaft", "pier_piles_kg"]);
    out.pierFndTotalKg = pickFirst(["pier_foundations", "Pier foundations", "pier_foundation", "pier_foundations_kg", "pierFndKg"]);

    out.abutCapKg = pickFirst(["abut_pile_cap", "abut_cap_fnd", "abut_footing", "abut_raft", "abut_well", "abut_pile_cap_kg"]);
    out.abutPileKg = pickFirst(["abut_piles", "abut_pile", "abut_pile_shaft", "abut_piles_kg"]);
    out.abutFndTotalKg = pickFirst(["abut_foundations", "Abutment foundations", "abut_foundation", "abut_foundations_kg", "abutFndKg"]);

    out.foundationSlotKg = pickFirst(["foundation"]);
    out.sharedCapKg = pickFirst(["pile_cap_footing", "pile_cap", "open_footing"]);
    out.sharedPileKg = pickFirst(["pile_well", "piles", "pile_shaft", "well_caisson"]);

    // Fallback: aggregate raw bar_groups[] from 3D viewer rebar_detail if explicit numeric buckets were not pre-summed
    if (Array.isArray(bbsObj.bar_groups) && bbsObj.bar_groups.length &&
        !(out.superKg || out.piersKg || out.abutKg || out.pierFndTotalKg || out.abutFndTotalKg || out.foundationSlotKg || out.pierCapKg || out.abutCapKg || out.sharedCapKg || out.sharedPileKg)) {
      bbsObj.bar_groups.forEach(g => {
        if (!g || typeof g !== "object") return;
        const role = String(g.role || "").toLowerCase();
        const ck = String(g.component || "").toLowerCase();
        const wt = Number(g.total_weight_kg || g.weight_kg || 0);
        if (!(wt > 0) || role === "tendon" || ck === "pt_tendon" || ck === "crash_barrier") return;
        if (["deck_slab", "main_girder", "rcc_girder", "psci_girder", "psc_box", "cross_girder", "cross_girder_int", "box_culvert", "solid_slab"].includes(ck)) {
          out.superKg += wt;
        } else if (["pier_cap", "pier_column", "pier_stem", "pier_circ", "pier_rect", "pier"].includes(ck)) {
          out.piersKg += wt;
        } else if (["abutment", "abutment_stem"].includes(ck)) {
          out.abutKg += wt;
        } else if (ck === "pier_pile_cap" || ck === "pier_footing") {
          out.pierCapKg += wt;
        } else if (ck === "pier_piles" || ck === "pier_pile") {
          out.pierPileKg += wt;
        } else if (ck === "pier_foundation" || ck === "pier_foundations") {
          out.pierFndTotalKg += wt;
        } else if (ck === "abut_pile_cap" || ck === "abut_footing") {
          out.abutCapKg += wt;
        } else if (ck === "abut_piles" || ck === "abut_pile") {
          out.abutPileKg += wt;
        } else if (ck === "abut_foundation" || ck === "abut_foundations") {
          out.abutFndTotalKg += wt;
        } else if (ck === "foundation") {
          out.foundationSlotKg += wt;
        } else if (ck === "pile_cap_footing" || ck === "pile_cap" || ck === "open_footing") {
          out.sharedCapKg += wt;
        } else if (ck === "pile_well" || ck === "well_caisson") {
          out.sharedPileKg += wt;
        }
      });
    }

    out.hasBucket = Boolean(
      out.superKg > 0 || out.piersKg > 0 || out.abutKg > 0 ||
      out.pierCapKg > 0 || out.pierPileKg > 0 || out.pierFndTotalKg > 0 ||
      out.abutCapKg > 0 || out.abutPileKg > 0 || out.abutFndTotalKg > 0 ||
      out.foundationSlotKg > 0 || out.sharedCapKg > 0 || out.sharedPileKg > 0
    );
    if (!out.hasBucket) {
      out.scalarTotalKg = pickFirst(["hysd_kg", "hysdKg", "total_hysd_kg", "total_kg", "totalKg", "estimated_bbs_weight_kg"]);
    }
    return out;
  }

  function _bbs3dFingerprint(bbsObj) {
    if (!bbsObj || typeof bbsObj !== "object" || !bbsObj.sig) return "";
    const b = _extractLive3dBbsBuckets(bbsObj);
    const sigStr = typeof bbsObj.sig === "string" ? bbsObj.sig : JSON.stringify(bbsObj.sig);
    return JSON.stringify([
      sigStr,
      Math.round(b.superKg), Math.round(b.piersKg), Math.round(b.abutKg),
      Math.round(b.pierCapKg), Math.round(b.pierPileKg), Math.round(b.pierFndTotalKg),
      Math.round(b.abutCapKg), Math.round(b.abutPileKg), Math.round(b.abutFndTotalKg),
      Math.round(b.foundationSlotKg), Math.round(b.sharedCapKg), Math.round(b.sharedPileKg), Math.round(b.scalarTotalKg),
    ]);
  }

  function _applyLive3dBbsToQ(r, Pwork) {
    if (!r || !Array.isArray(r.Q) || !Pwork || Pwork._isPreview) return false;
    const bbs = typeof window !== "undefined" ? window.DL_LIVE_3D_BBS_KG : null;
    if (!_bbsSigMatchesBridge(bbs, Pwork, r)) return false;

    const bk = _extractLive3dBbsBuckets(bbs);
    if (!bk.hasBucket && !(bk.scalarTotalKg > 0)) return false;

    let syncedCount = 0;
    const tagRow = (it, qtyMt) => {
      if (!it || !(qtyMt > 0) || !Number.isFinite(qtyMt)) return;
      it.qty = +Math.max(0.001, qtyMt).toFixed(3);
      const cleanName = String(it.name || "Reinforcement").replace(/\s*\(3D BBS Synced\)\s*$/i, "");
      it.name = `${cleanName} (3D BBS Synced)`;
      it.remark = "(3D BBS Synced)";
      it.basis = "3D BBS Synced";
      it.bbsSynced = true;
      syncedCount++;
    };

    const assignRowsTotalMt = (rows, targetKg) => {
      if (!rows.length || !(targetKg > 0)) return;
      const targetMt = targetKg / 1000;
      if (rows.length === 1) {
        tagRow(rows[0], targetMt);
        return;
      }
      const curSum = rows.reduce((s, x) => s + Math.max(0, Number(x.qty) || 0), 0);
      rows.forEach(x => {
        const share = curSum > 1e-6 ? (Math.max(0, Number(x.qty) || 0) / curSum) : (1 / rows.length);
        tagRow(x, targetMt * share);
      });
    };

    const isPileShaftRebar = it => /pile(?!\s*cap)/i.test(String(it && it.name || ""));
    const rebarRowsOf = grpName => r.Q.filter(it => it && it.key === "rebar" && it.grp === grpName);

    if (bk.hasBucket) {
      const superRows = Pwork.type === "boxb"
        ? r.Q.filter(it => it && it.key === "rebar" && (it.grp === "Superstructure" || it.grp === "Box structure"))
        : rebarRowsOf("Superstructure");
      if (bk.superKg > 0) assignRowsTotalMt(superRows, bk.superKg);
      if (bk.piersKg > 0) assignRowsTotalMt(rebarRowsOf("Piers"), bk.piersKg);
      if (bk.abutKg > 0) assignRowsTotalMt(rebarRowsOf("Abutments"), bk.abutKg);

      const pfRows = rebarRowsOf("Pier foundations");
      const pfPileRows = pfRows.filter(isPileShaftRebar);
      const pfCapRows = pfRows.filter(it => !isPileShaftRebar(it));

      const afRows = rebarRowsOf("Abutment foundations");
      const afPileRows = afRows.filter(isPileShaftRebar);
      const afCapRows = afRows.filter(it => !isPileShaftRebar(it));

      // Resolve `components.foundation` slot matching bridge_3d_viewer.js:2575:
      // - Multi-span (pfRows.length > 0): `foundation` = Pier foundations total, `abut_foundation` = Abutment foundations total
      // - Single-span (pfRows.length === 0): `foundation` = Abutment foundations total!
      let pfTotalUse = bk.pierFndTotalKg;
      let afTotalUse = bk.abutFndTotalKg;
      if (bk.foundationSlotKg > 0) {
        if (pfRows.length > 0 && !(pfTotalUse > 0)) {
          if (afTotalUse > 0 || afRows.length === 0) {
            pfTotalUse = bk.foundationSlotKg;
          } else {
            // Both Pier & Abutment foundations exist, and only combined `foundation` slot was published -> split proportionally
            const pfSumAll = pfRows.reduce((s, x) => s + Math.max(0, Number(x.qty) || 0), 0);
            const afSumAll = afRows.reduce((s, x) => s + Math.max(0, Number(x.qty) || 0), 0);
            const totF = pfSumAll + afSumAll;
            if (totF > 1e-6) {
              pfTotalUse = bk.foundationSlotKg * (pfSumAll / totF);
              afTotalUse = bk.foundationSlotKg * (afSumAll / totF);
            } else {
              pfTotalUse = bk.foundationSlotKg;
            }
          }
        } else if (pfRows.length === 0 && afRows.length > 0 && !(afTotalUse > 0)) {
          afTotalUse = bk.foundationSlotKg;
        }
      }

      // Split shared 3D foundation buckets proportionally across Pier & Abutment foundations when separate keys aren't given
      let pfCapUse = bk.pierCapKg;
      let afCapUse = bk.abutCapKg;
      if (bk.sharedCapKg > 0 && !(pfCapUse > 0) && !(afCapUse > 0) && !(pfTotalUse > 0) && !(afTotalUse > 0)) {
        const pfSum = pfCapRows.reduce((s, x) => s + Math.max(0, Number(x.qty) || 0), 0);
        const afSum = afCapRows.reduce((s, x) => s + Math.max(0, Number(x.qty) || 0), 0);
        const totSum = pfSum + afSum;
        if (totSum > 1e-6) {
          if (pfCapRows.length) pfCapUse = bk.sharedCapKg * (pfSum / totSum);
          if (afCapRows.length) afCapUse = bk.sharedCapKg * (afSum / totSum);
        } else if (pfCapRows.length && !afCapRows.length) {
          pfCapUse = bk.sharedCapKg;
        } else if (afCapRows.length && !pfCapRows.length) {
          afCapUse = bk.sharedCapKg;
        }
      }

      let pfPileUse = bk.pierPileKg;
      let afPileUse = bk.abutPileKg;
      if (bk.sharedPileKg > 0 && !(pfPileUse > 0) && !(afPileUse > 0) && !(pfTotalUse > 0) && !(afTotalUse > 0)) {
        const pfSum = pfPileRows.reduce((s, x) => s + Math.max(0, Number(x.qty) || 0), 0);
        const afSum = afPileRows.reduce((s, x) => s + Math.max(0, Number(x.qty) || 0), 0);
        const totSum = pfSum + afSum;
        if (totSum > 1e-6) {
          if (pfPileRows.length) pfPileUse = bk.sharedPileKg * (pfSum / totSum);
          if (afPileRows.length) afPileUse = bk.sharedPileKg * (afSum / totSum);
        } else if (pfPileRows.length && !afPileRows.length) {
          pfPileUse = bk.sharedPileKg;
        } else if (afPileRows.length && !pfPileRows.length) {
          afPileUse = bk.sharedPileKg;
        }
      }

      if (pfCapUse > 0 || pfPileUse > 0) {
        if (pfCapUse > 0) assignRowsTotalMt(pfCapRows.length ? pfCapRows : pfRows, pfCapUse);
        if (pfPileUse > 0) assignRowsTotalMt(pfPileRows, pfPileUse);
      } else if (pfTotalUse > 0) {
        assignRowsTotalMt(pfRows, pfTotalUse);
      }

      if (afCapUse > 0 || afPileUse > 0) {
        if (afCapUse > 0) assignRowsTotalMt(afCapRows.length ? afCapRows : afRows, afCapUse);
        if (afPileUse > 0) assignRowsTotalMt(afPileRows, afPileUse);
      } else if (afTotalUse > 0) {
        assignRowsTotalMt(afRows, afTotalUse);
      }
    } else if (bk.scalarTotalKg > 0) {
      const bridgeRebarRows = r.Q.filter(it => it && it.key === "rebar" && it.grp !== "Finishing");
      assignRowsTotalMt(bridgeRebarRows, bk.scalarTotalKg);
    }

    if (syncedCount > 0) {
      r._bbs3dSynced = true;
      r._bbs3dHash = _bbs3dFingerprint(bbs);
      _lastAppliedBbs3dHash = r._bbs3dHash;
      return true;
    }
    return false;
  }

  function _recalcTotalsAndFounding(r, p0, R0, A0, siteCtx) {
    const Pwork = r.P || p0;
    const ohp = r.ohp != null ? r.ohp : ((1 + A0.oh / 100) * (1 + A0.profit / 100) - 1);
    const fac = r.fac != null ? r.fac : (A0.loc * (1 + A0.esc / 100));
    const gS = +Pwork.fckS || 35;
    const dpAll = (r.Q.find(x => x.Dp) || {}).Dp || 1.2;
    const B = window.rateBook(R0, ohp, { Dp: dpAll, gS });

    // Apply custom rates + spherical/POT/elastomeric bearing + approach slab + skew + borehole strata
    const RbMax = r.spanQ ? Math.max(...(r.S ? [r.S.Rb || 0] : [800]), r.S?.Rb || 800) : (r.S?.Rb || 800);
    const brgSel = Pwork.brgType && Pwork.brgType !== "auto" ? Pwork.brgType : (r.brg && r.brg.el ? "elastomeric" : "pot_ptfe");
    let brgRate = r.brg ? r.brg.rate : (19000 + 72 * RbMax) * (1 + ohp);
    if (brgSel === "spherical") {
      brgRate = ((R0.brgSa || 32000) + (R0.brgSb || 95) * (RbMax || 1000)) * (1 + ohp);
    } else if (brgSel === "elastomeric") {
      brgRate = ((R0.brgEa || 5000) + (R0.brgEb || 32) * (RbMax || 800)) * (1 + ohp);
    } else if (brgSel === "pot_ptfe") {
      brgRate = ((R0.brgPa || 19000) + (R0.brgPb || 72) * (RbMax || 1000)) * (1 + ohp);
    }
    if (r.brg) {
      r.brg.selType = brgSel;
      r.brg.el = brgSel === "elastomeric";
      r.brg.rate = brgRate;
    }

    // Sync structural steel grade rate multiplier (E250/E350/E410/E450), long-span steel deck override, and shear connector label
    const stGrNow = String(Pwork.steelGrade || "E350").toUpperCase();
    const stRateMul = stGrNow.includes("250") ? 0.95 : stGrNow.includes("410") ? 1.06 : stGrNow.includes("450") ? 1.10 : 1.00;
    if (!r._steelMetaSynced) {
      r._steelMetaSynced = true;
      const hasDeckStOv = Pwork.steelSecAuto === false && numOk(Pwork.stDeckKgM2) && +Pwork.stDeckKgM2 >= 80 && ((Pwork.type === "cs" && Pwork.csDeck === "comp") || Pwork.type === "susp");
      r.Q.forEach(it => {
        if (it.key === "sst" || it.key === "sstO") {
          it.rateMul = (it.rateMul || 1) * stRateMul;
          if (!/IS 2062|E250|E350|E410|E450/.test(it.name || "")) {
            it.name = `${it.name} (IS 2062 ${Pwork.steelGrade || "E350"})`;
          }
          if (hasDeckStOv && r.sk) {
            const baseKgM2 = Pwork.type === "susp" ? (380 + 0.08 * (Pwork.main || 600)) : ((r.sk && r.sk.kgm2) || 260);
            if (baseKgM2 > 10) it.qty = +(it.qty * (+Pwork.stDeckKgM2 / baseKgM2)).toFixed(2);
          }
        } else if (it.key === "stud" && Pwork.stShearConn === "ismc100") {
          it.name = "Shear connectors ISMC 100×50×150 mm welded (IRC:22)";
          it.rateMul = (it.rateMul || 1) * 2.1;
        } else if (it.key === "rebar" && Pwork.rebarGrade === "Fe550D") {
          it.rateMul = (it.rateMul || 1) * 1.03;
          it.name = String(it.name || "Reinforcement").replace(/Fe\s*500D/i, "Fe 550D");
        }
      });
    }

    // Sync long-span (arch / composite cable-stayed) deck slab concrete & reinforcement when midasDsOv is overridden
    if (r.sk && numOk(Pwork.midasDsOv) && +Pwork.midasDsOv > 0.12 && !r._longDsSynced) {
      const dsOvL = clamp(+Pwork.midasDsOv, 0.18, 0.50);
      const baseDsL = Pwork.type === "arch" ? 0.22 : (Pwork.type === "cs" && Pwork.csDeck === "comp" ? 0.25 : null);
      r.sk.ds = dsOvL;
      if (baseDsL && Math.abs(dsOvL - baseDsL) > 1e-4) {
        r._longDsSynced = true;
        const ratioDs = dsOvL / baseDsL;
        r.Q.forEach(it => {
          if (it.grp === "Superstructure" && /Deck slab concrete|Deck reinforcement/i.test(it.name || "")) {
            it.qty = +(it.qty * ratioDs).toFixed(3);
          }
        });
      }
    }

    // Approach slabs (2 ends x 3.5 m x Deck W x 0.30 m + 150 mm PCC M15) — skip automatically on buried box culverts (cover >= 0.5 m)
    const allowApSlab = Pwork.approachSlab !== false && !(Pwork.type === "boxb" && (+Pwork.cover || 0) >= 0.5);
    if (allowApSlab && !r.Q.some(x => x.key === "ap_conc" || x._ap)) {
      const Wap = Pwork.W || 8.5, Lap = 3.5;
      const vRcc = 2 * Lap * Wap * 0.30;
      const vPcc = 2 * (Lap + 0.3) * (Wap + 0.3) * 0.15;
      const rMt = (85 * vRcc) / 1000;
      r.Q.push({ grp: "Finishing", key: "c30", _ap: true, name: "Approach slabs 3.5 m (2 ends) concrete M30 (IRC:78)", qty: vRcc, unit: "m³" });
      r.Q.push({ grp: "Finishing", key: "rebar", _ap: true, name: `Approach slab reinforcement ${Pwork.rebarGrade || "Fe500D"}`, qty: rMt, unit: "MT" });
      r.Q.push({ grp: "Finishing", key: "pcc", _ap: true, name: "Approach slab levelling course M15 PCC (150 mm)", qty: vPcc, unit: "m³" });
    }

    // Skew channel-aligned support width adjustment (W_skew = W / cos(theta) per IRC:6 / K-21.2)
    const skewDeg = clamp(+Pwork.skewDeg || 0, 0, 45);
    const cosT = Math.cos((skewDeg * PI) / 180);
    if (skewDeg > 0.1 && !r._skewApplied) {
      r._skewApplied = true;
      const pierSkewRatio = (Pwork.pier === "wall") ? (1 / cosT) : (1 + 0.35 * (1 / cosT - 1));
      const pfSkewRatio = (Pwork.pier === "wall" || Pwork.pier === "multi") ? (1 / cosT) : (1 + 0.25 * (1 / cosT - 1));
      r.Q.forEach(it => {
        if (it.key === "ej") it.qty = it.qty / cosT;
        else if (it.grp === "Abutments" || it.grp === "Abutment foundations") it.qty = it.qty / cosT;
        else if (it.grp === "Piers") it.qty = it.qty * pierSkewRatio;
        else if (it.grp === "Pier foundations") it.qty = it.qty * pfSkewRatio;
      });
      if (r.pier && r.pier.best && r.pier.best.Lcap) {
        r.pier.best.LcapSkew = +(r.pier.best.Lcap / cosT).toFixed(2);
      }
      if (r.ab && r.ab.f) {
        if (r.ab.f.Lx) r.ab.f.Lx = +(r.ab.f.Lx / cosT).toFixed(2);
        if (r.ab.f.Lt) r.ab.f.Lt = +(r.ab.f.Lt / cosT).toFixed(2);
        if (r.ab.f.kind === "pile" && r.ab.f.n) {
          r.ab.f.nSkew = Math.max(r.ab.f.n, Math.ceil(r.ab.f.n / cosT));
        }
      }
    }

    // Borehole Soil vs Rock Boring split for pile foundations when rock stratum starts above pile toe
    const effSoilPre = computeBoreholeSoil(Pwork);
    if (effSoilPre.fromBorehole && effSoilPre.rockDepth != null && effSoilPre.key !== "rock" && !r._bhSplit) {
      r._bhSplit = true;
      const expandedQ = [];
      for (const it of r.Q) {
        if (it.key === "boreS" && it.qty > 0) {
          const isAb = /Abutment/i.test(it.grp || "");
          const fRef = isAb ? (r.ab ? r.ab.f : null) : (r.pier ? r.pier.fnd : r.towerFound);
          if (fRef && fRef.kind === "pile") {
            // Subtract pile cap depth (capTopBelow + tc) from rockDepth since pile boring begins at pile cap soffit!
            const capBotBelow = (fRef.capTopBelow || 0) + (fRef.tc || 1.5);
            const shaftLen = Math.max(1.0, (fRef.Ltot || 10) - 0.5);
            const soilShaft = Math.max(0, effSoilPre.rockDepth - capBotBelow);
            if (shaftLen > soilShaft + 0.2) {
              const soilRatio = clamp(soilShaft / shaftLen, 0.0, 0.98);
              const rockRatio = +(1 - soilRatio).toFixed(4);
              if (soilRatio > 0.01) {
                expandedQ.push(Object.assign({}, it, { qty: +(it.qty * soilRatio).toFixed(2) }));
              }
              expandedQ.push({
                grp: it.grp, key: "boreR", Dp: it.Dp || fRef.Dp || 1.2, rock: true,
                name: String(it.name || "Boring in soil").replace(/in soil/i, "rock socketing (Borehole)"),
                qty: +(it.qty * rockRatio).toFixed(2), unit: it.unit,
              });
              continue;
            }
          }
        }
        expandedQ.push(it);
      }
      r.Q = expandedQ;
    }

    // Resolve Per-Support Founding RL FIRST (honoring A1/A2 manual RLs AND K-104 Manual/Per-Pier Depths!)
    // so BOQ quantities & costs reflect actual per-pier manual depths 1:1 BEFORE cost totals are summed!
    const fP = r.pier ? r.pier.fnd : r.towerFound;
    const fA = r.ab ? r.ab.f : null;
    const dfP = foundDepthBelowGL(fP);
    const dfA = foundDepthBelowGL(fA);
    const soilKeyEff = (effSoilPre && effSoilPre.key) || Pwork.soil;
    const riverAwareEff = Pwork.abutRiverAware !== false;
    const pierResolvedList = [];
    const abutResolvedList = [];
    siteCtx.supportLevels.forEach((sl, idx) => {
      const isLeft = idx === 0;
      const isRight = idx === siteCtx.supportLevels.length - 1;
      const isA = isLeft || isRight;
      const fObj = isLeft
        ? ((r.abL && r.abL.f) || fA)
        : isRight
          ? ((r.abR && r.abR.f) || fA)
          : ((Array.isArray(r.piers) && r.piers[idx - 1] && r.piers[idx - 1].fnd) || fP);
      const dfLoc = foundDepthBelowGL(fObj);
      let fRl = sl.gl_m - dfLoc;
      if (isA) {
        const abOvSide = (Pwork.abutOverrides && Pwork.abutOverrides[sl.name]) || null;
        const PsideA = abOvSide ? Object.assign({}, Pwork, abOvSide) : Pwork;
        const resA = resolveAbutmentFoundingForSupport(PsideA, sl, isLeft, fObj, dfLoc, riverAwareEff);
        fRl = resA.fRl;
        sl.is_manual_depth = resA.isManual;
        sl.pier_depth_source = resA.label;
        sl.abut_depth_mode_eff = resA.mode;
        const sideCapRl = isLeft ? (Pwork.afCapRlL != null ? Pwork.afCapRlL : Pwork.afCapRl) : (Pwork.afCapRlR != null ? Pwork.afCapRlR : Pwork.afCapRl);
        if (numOk(sideCapRl)) {
          sl.cap_top_rl_m = +(+sideCapRl).toFixed(3);
          sl.cap_below_gl_m = +(sl.gl_m - sl.cap_top_rl_m).toFixed(2);
        } else if (numOk(Pwork.afCapBelow)) {
          sl.cap_below_gl_m = +(+Pwork.afCapBelow).toFixed(2);
          sl.cap_top_rl_m = +(sl.gl_m - sl.cap_below_gl_m).toFixed(3);
        }
        abutResolvedList.push({ sl, isLeft, resA, fObj });
      } else {
        const pOvSide = (Pwork.pierOverrides && Pwork.pierOverrides[sl.name]) || null;
        const PsideP = pOvSide ? Object.assign({}, Pwork, pOvSide) : Pwork;
        const pObjHere = (Array.isArray(r.piers) && r.piers[idx - 1]) || r.pier;
        const resP = resolvePierDepthForSupport(PsideP, sl, fObj, dfLoc);
        fRl = resP.fRl;
        sl.is_manual_depth = resP.isManual;
        sl.pier_depth_source = resP.label;
        sl.pier_depth_mode_eff = resP.mode;

        // K-108: Resolve Independent Pier Height / Pile Cap Top RL per pier without altering FRL!
        const zCapBotHere = _estimatePierCapBotRl(PsideP, sl, r.S, pObjHere ? pObjHere.capD : null);
        sl.founding_rl_m = +fRl.toFixed(3);
        const resCap = resolvePierCapTopForSupport(PsideP, sl, fObj, zCapBotHere);
        sl.cap_top_rl_m = resCap.capTopRl;
        sl.cap_below_gl_m = resCap.capBelowGl;
        sl.pier_shaft_h_m = resCap.shaftH;
        sl.z_cap_bot_m = resCap.zCapBot;
        sl.is_manual_pier_h = resCap.isManual;
        sl.pier_h_source = resCap.label;
        sl.pier_cap_top_mode_eff = resCap.mode;

        // Keep physical coherence between Foundation Top (cap_top_rl_m) and Foundation Bottom/Toe (fRl):
        const fKindP = (fObj && fObj.kind) || "pile";
        if ((fKindP === "open" || fKindP === "raft") && resCap.isManual) {
          const tfHere = (fObj && fObj.tf) || 1.2;
          fRl = +(resCap.capTopRl - tfHere).toFixed(3);
          sl.is_manual_depth = true;
          sl.pier_depth_source = resCap.label;
        } else if (fKindP === "pile" || fKindP === "well") {
          const tcHere = fKindP === "well" ? ((fObj && fObj.capT) || 1.6) : ((fObj && fObj.tc) || 1.5);
          const capBotRl = resCap.capTopRl - tcHere;
          const minBelowCap = resP.isManual ? 3.0 : Math.max(3.0, (fKindP === "pile" && fObj && numOk(fObj.Le)) ? +fObj.Le : 6.0);
          if (fRl > capBotRl - minBelowCap) {
            fRl = +(capBotRl - minBelowCap).toFixed(3);
          }
          sl.pile_len_below_cap_m = +Math.max(3.0, capBotRl - fRl).toFixed(2);
        }
        pierResolvedList.push({ sl, resP, resCap, fObj });
      }
      if (Pwork.river && Pwork.type !== "boxb") {
        const dScHfl = isA ? (siteCtx.dAbutBelowHfl || siteCtx.effScour || 2.0) : (siteCtx.dPierBelowHfl || siteCtx.effScour || 2.0);
        const gripReq = gripBelowScour(fObj, dScHfl, soilKeyEff);
        if (siteCtx.isRockBed) {
          // BUG 6 & BUG 7: Hard rock non-scourable bed — populate req_founding_rl_m = gl - rockSocket (0.6m open/raft, 1.0m well, 2.5D pile) even when effScour === 0!
          const rockGrip = gripReq;
          sl.req_founding_rl_m = +(sl.gl_m - rockGrip).toFixed(3);
          sl.scour_grip_req_m = +rockGrip.toFixed(2);
          sl.dry_min_df_m = +rockGrip.toFixed(2);
          sl.req_basis = (fObj && fObj.kind === "pile")
            ? `Hard rock pile socket (≥ ${f1v(rockGrip)} m, IRC:78 Cl. 705.2.2)`
            : `Hard rock socketing (≥ ${f1v(rockGrip)} m below GL, IRC:78 Cl. 705.2.2)`;
        } else if (siteCtx.effScour <= 0) {
          // BUG 7: Zero-scour river crossing (e.g. shallow water or manual scour = 0) — NEVER vanish req_founding_rl_m!
          const isPad0 = !fObj || fObj.kind === "open" || fObj.kind === "raft";
          const minRiv0 = isPad0 ? 2.0 : gripReq;
          sl.req_founding_rl_m = +(sl.gl_m - minRiv0).toFixed(3);
          sl.scour_grip_req_m = +minRiv0.toFixed(2);
          sl.dry_min_df_m = +minRiv0.toFixed(2);
          sl.req_basis = `River min embedment (≥ ${f1v(minRiv0)} m below GL, IRC:78 Cl. 705.2)`;
        } else if (isA && riverAwareEff && sl.abut_outside_river) {
          // BUG 5 & BUG 10: Abutment OUTSIDE river — dry-bank min depth + 2H:1V safe slope prism measured from actual submerged scour toe!
          const isPadA = !fObj || fObj.kind === "open" || fObj.kind === "raft";
          const dDryMin = isPadA
            ? (soilKeyEff === "rock" ? 0.6 : Math.max(2.0, +((fObj && fObj.tf ? fObj.tf : 1.2) + 0.8).toFixed(2)))
            : Math.max(3.0, +((fObj && fObj.tc ? fObj.tc : 1.5) + 1.5).toFixed(2));
          const reqDryRL = +(sl.gl_m - dDryMin).toFixed(3);
          const refSc = sl.ref_channel_scour_rl_m;
          let reqOutRL = reqDryRL;
          let reqBasis = `Dry-bank min embedment (${f1v(dDryMin)} m below GL, IRC:78 Cl. 705.2)`;
          if (siteCtx.isSurvey && refSc != null) {
            const distFromScourToe = (sl.bank_setback_m || 0) + Math.max(0, sl.toe_offset_from_waterline_m || 0);
            const slopeRL = +(refSc + distFromScourToe / 2.0).toFixed(3);
            const boundedSlopeRL = Math.max(refSc - gripReq, slopeRL);
            if (boundedSlopeRL < reqDryRL - 0.01) {
              reqOutRL = +boundedSlopeRL.toFixed(3);
              reqBasis = `2H:1V bank slope prism from scour toe (dist ${f1v(distFromScourToe)} m, IRC:78 Cl. 705.2 / Bank Slope Stability 2H:1V)`;
            }
          }
          sl.req_founding_rl_m = reqOutRL;
          sl.dry_min_df_m = +dDryMin.toFixed(2);
          sl.scour_grip_req_m = +gripReq.toFixed(2);
          sl.req_basis = reqBasis;
        } else if (sl.scour_rl_m != null) {
          sl.req_founding_rl_m = +(sl.scour_rl_m - gripReq).toFixed(3);
          sl.scour_grip_req_m = +gripReq.toFixed(2);
          sl.req_basis = isA
            ? `Inside river · ≥ ${f1v(gripReq)} m below abutment scour (IRC:78 Cl. 703.3.1 & 705.2)`
            : `Pier · ≥ ${f1v(gripReq)} m below max pier scour (IRC:78 Cl. 703.2 & 705.2)`;
        }
      } else if (!Pwork.river && Pwork.type !== "boxb") {
        // Dry crossing minimum embedment requirement
        const isPad = !fObj || fObj.kind === "open" || fObj.kind === "raft";
        const minDry = isPad
          ? (soilKeyEff === "rock" ? 0.8 : Math.max(1.5, +((fObj && fObj.tf ? fObj.tf : 1.0) + 0.5).toFixed(2)))
          : (fObj && fObj.kind === "well" ? 4.0 : Math.max(4.5, +((fObj && fObj.tc ? fObj.tc : 1.5) + 3.0).toFixed(2)));
        sl.req_founding_rl_m = +(sl.gl_m - minDry).toFixed(3);
        sl.dry_min_df_m = +minDry.toFixed(2);
        sl.req_basis = `Dry crossing min embedment (${f1v(minDry)} m below GL)`;
      }
      sl.founding_rl_m = +fRl.toFixed(3);
      sl.eff_df_m = +(sl.gl_m - fRl).toFixed(2);
    });

    // K-104 & K-108: Sync Pier Foundation & Pier Shaft BOQ quantities accurately when manual/per-pier depths OR Pier Heights / Pile Cap Top RLs differ!
    const anyManDepthOrH = pierResolvedList.some(x => x.resP.isManual || (x.resCap && x.resCap.isManual));
    if (fP && pierResolvedList.length > 0 && anyManDepthOrH && !r._pierDepthBoqSynced) {
      r._pierDepthBoqSynced = true;
      const nPr = pierResolvedList.length;
      const sumActDf = pierResolvedList.reduce((acc, x) => acc + Math.max(0.5, x.sl.eff_df_m), 0);
      const avgActDf = +(sumActDf / nPr).toFixed(2);
      const baseDfRef = Math.max(0.8, dfP || 2.5);
      fP.perPierDf = pierResolvedList.map(x => ({
        name: x.sl.name,
        gl_m: x.sl.gl_m,
        cap_top_rl_m: x.sl.cap_top_rl_m,
        shaft_h_m: x.sl.pier_shaft_h_m,
        df_m: x.sl.eff_df_m,
        rl_m: x.sl.founding_rl_m,
        mode: x.resP.mode,
        cap_mode: x.resCap ? x.resCap.mode : "auto",
      }));

      // Sync Pier Shaft concrete & rebar when per-pier shaft heights differ from designPier's single-pier baseline
      if (r.pier && r.pier.best && numOk(r.pier.best.hcol) && r.pier.best.hcol > 1.0) {
        const baseHcol = +r.pier.best.hcol;
        const avgShaftH = pierResolvedList.reduce((a, x) => a + Math.max(1.2, +(x.sl.pier_shaft_h_m || baseHcol)), 0) / nPr;
        const shRatio = clamp(avgShaftH / baseHcol, 0.45, 3.0);
        if (Math.abs(shRatio - 1.0) > 0.015) {
          r.Q.forEach(it => {
            if (it.grp === "Piers" && !/cap|pedestal/i.test(it.name || "")) {
              it.qty = +(it.qty * shRatio).toFixed(3);
            }
          });
        }
      }

      if (fP.kind === "pile") {
        const tcP = fP.tc || 1.5;
        const nUP = Math.max(1, Math.round(fP.nUnits || 1));
        const baseLtot = Math.max(3.5, fP.Ltot || 12.0);
        const perPileLens = pierResolvedList.map(x => {
          const capBot = (x.sl.cap_top_rl_m != null ? x.sl.cap_top_rl_m : x.sl.gl_m) - tcP;
          return Math.max(3.0, +(capBot - x.sl.founding_rl_m + 0.5).toFixed(2));
        });
        const sumLtot = perPileLens.reduce((a, b) => a + b, 0);
        const pileRatio = clamp(sumLtot / Math.max(1.0, nPr * baseLtot), 0.25, 4.0);
        if (Math.abs(pileRatio - 1.0) > 0.01) {
          r.Q.forEach(it => {
            if (it.grp === "Pier foundations" && (it.key === "boreS" || it.key === "boreR" || it.key === "pileC" || (it.key === "rebar" && /pile(?!\s*cap)/i.test(it.name || "")))) {
              it.qty = +(it.qty * pileRatio).toFixed(3);
            }
          });
          const avgLtotP = +(sumLtot / nPr).toFixed(2);
          const avgShaftP = Math.max(1.5, +(avgLtotP - 0.5).toFixed(2));
          // HYD-16: Dynamically recompute non-bearing scoured shaft length Ls from live capBotRl & pier scour RL!
          const perLsP = pierResolvedList.map(x => {
            const capBotX = (x.sl.cap_top_rl_m != null ? x.sl.cap_top_rl_m : x.sl.gl_m) - tcP;
            const scX = (Pwork.river && x.sl.scour_rl_m != null) ? x.sl.scour_rl_m : null;
            const lsX = scX != null ? Math.max(0, +(capBotX - scX).toFixed(2)) : 0;
            const embX = scX != null ? Math.max(0, +(Math.min(capBotX, scX) - x.sl.founding_rl_m).toFixed(2)) : Math.max(0, +(capBotX - x.sl.founding_rl_m).toFixed(2));
            x.sl.scoured_shaft_ls_m = lsX;
            x.sl.embed_below_msl_m = embX;
            return lsX;
          });
          const lsP = perLsP.length ? +(perLsP.reduce((a, b) => a + b, 0) / perLsP.length).toFixed(2) : (fP.Ls || 0);
          fP.Ls = lsP;
          const leEffP = Math.max(0.5, +(avgShaftP - lsP).toFixed(2));
          const DpP = fP.Dp || 1.2;
          const sP = soilOf(Pwork);
          fP.Ltot = avgLtotP;
          fP.Le = leEffP;
          // [1.9] Always include fP.nUnits so multi-unit pier pileRM & pileVol are never undercounted!
          fP.pileRM = +((fP.n || 4) * nUP * sumLtot).toFixed(1);
          fP.pileVol = +(fP.pileRM * (PI / 4) * DpP * DpP).toFixed(3);
          fP.Qa = (PI * DpP * leEffP * sP.fs + (PI / 4) * DpP * DpP * sP.qb) / 2.5;
          if (fP.groupPhys) {
            _evalPileGroupPhysics(Pwork, fP, {
              N: fP.groupPhys.N, Nmin: fP.groupPhys.Nmin, Ml: fP.groupPhys.Ml, Mt: fP.groupPhys.Mt,
              Hl: fP.groupPhys.Hl, Ht: fP.groupPhys.Ht, isRiver: Boolean(Pwork.river), isAbut: false,
              cB: (r.pier && r.pier.best && r.pier.best.d) || 1.2,
              cL: (r.pier && (r.pier.Lw || (r.pier.best && r.pier.best.Lcap))) || 4.0,
              isCircCol: Boolean(r.pier && r.pier.isCirc), nCol: (r.pier && r.pier.nCol) || 1,
            });
          } else {
            fP.util = fP.Qa > 1e-6 ? ((fP.N || 0) / Math.max(1, (fP.n || 4) * fP.Qa)) : 9.9;
          }
          fP.ok = Boolean(fP.groupPhys ? fP.groupPhys.ok : (fP.util <= 1 + 1e-9 && leEffP <= 40));
        }
        // Also sync Pile Cap pit excavation when Pile Cap Top is lowered below GL!
        const avgCapBelow = pierResolvedList.reduce((a, x) => a + Math.max(0, +(x.sl.cap_below_gl_m || 0)), 0) / nPr;
        const baseExcD = Math.max(1.5, (fP.capTopBelow || 0) + tcP + 0.3);
        const actExcD = Math.max(1.2, avgCapBelow + tcP + 0.3);
        const excRatP = clamp(actExcD / baseExcD, 0.4, 4.5);
        if (Math.abs(excRatP - 1.0) > 0.02) {
          r.Q.forEach(it => {
            if (it.grp === "Pier foundations" && (it.key === "exc" || it.key === "excS" || it.key === "excR")) {
              it.qty = +(it.qty * excRatP).toFixed(3);
            }
          });
        }
        if (pierResolvedList.some(x => x.resCap && x.resCap.isManual)) {
          fP.sizeNote = `Pier H: ${pierResolvedList.map(x => `${x.sl.name}=${f1v(x.sl.pier_shaft_h_m)}m (Cap RL ${f2v(x.sl.cap_top_rl_m)})`).join(", ")} · Avg pile ${f1v(fP.Ltot)} m`;
        } else if (Math.abs(pileRatio - 1.0) > 0.01) {
          fP.sizeNote = pierResolvedList.some(x => x.resP.mode.startsWith("individual"))
            ? `Per-pier custom depths (${pierResolvedList.map(x => `${x.sl.name}:${f1v(x.sl.eff_df_m)}m`).join(", ")})`
            : `Manual depth ${f1v(avgActDf)} m (avg pile ${f1v(fP.Ltot)} m)`;
        }
      } else if (fP.kind === "well") {
        const wellRatio = clamp(sumActDf / Math.max(1.0, nPr * baseDfRef), 0.3, 4.0);
        if (Math.abs(wellRatio - 1.0) > 0.01) {
          r.Q.forEach(it => {
            if (it.grp === "Pier foundations" && !/cap/i.test(it.name || "")) {
              it.qty = +(it.qty * wellRatio).toFixed(3);
            }
          });
          fP.Df = avgActDf;
          fP.sizeNote = pierResolvedList.some(x => x.resP.mode.startsWith("individual"))
            ? `Per-pier well depths (${pierResolvedList.map(x => `${x.sl.name}:${f1v(x.sl.eff_df_m)}m`).join(", ")})`
            : `Manual well depth ${f1v(avgActDf)} m`;
        }
      } else {
        // Open or Raft footing: adjust excavation depth & buried pier shaft concrete/rebar below GL!
        const excRatio = clamp(sumActDf / Math.max(0.8, nPr * baseDfRef), 0.3, 4.5);
        if (Math.abs(excRatio - 1.0) > 0.01) {
          r.Q.forEach(it => {
            if (it.grp === "Pier foundations" && (it.key === "exc" || it.key === "excS" || it.key === "excR")) {
              it.qty = +(it.qty * excRatio).toFixed(3);
            }
          });
          const tf = fP.tf || 1.2;
          const baseSubShaft = Math.max(0, baseDfRef - tf);
          const avgSubShaft = Math.max(0, avgActDf - tf);
          const hRef = Math.max(3.0, (r.pier && r.pier.H) || Pwork.H || 7.0);
          const shaftRatio = clamp((hRef + (avgSubShaft - baseSubShaft)) / Math.max(2.0, hRef), 0.65, 2.5);
          if (Math.abs(shaftRatio - 1.0) > 0.01) {
            r.Q.forEach(it => {
              if (it.grp === "Piers" && !/cap|pedestal/i.test(it.name || "")) {
                it.qty = +(it.qty * shaftRatio).toFixed(3);
              }
            });
          }
          fP.Df = avgActDf;
          fP.sizeNote = pierResolvedList.some(x => x.resP.mode.startsWith("individual"))
            ? `Per-pier custom depths (${pierResolvedList.map(x => `${x.sl.name}:${f1v(x.sl.eff_df_m)}m`).join(", ")})`
            : `Manual founding depth ${f1v(avgActDf)} m`;
        }
      }
    }

    // K-244: Single-Source-of-Truth Abutment Foundation & Buried Stem BOQ / Cost / Check Sync
    // Mirrors Pier BOQ sync so any change to afRlL, afRlR, afDf, or afLen updates BOQ quantities, cost_cr, and checks 1:1!
    const anyManAbDepth = abutResolvedList.some(x => x.resA && x.resA.isManual);
    if (fA && abutResolvedList.length > 0 && anyManAbDepth && !r._abutDepthBoqSynced) {
      r._abutDepthBoqSynced = true;
      const nAb = abutResolvedList.length;
      const sumActDfA = abutResolvedList.reduce((acc, x) => acc + Math.max(0.4, x.sl.eff_df_m), 0);
      const avgActDfA = +(sumActDfA / nAb).toFixed(2);
      const baseDfRefA = Math.max(0.8, dfA || 2.2);
      fA.perAbutDf = abutResolvedList.map(x => ({
        name: x.sl.name,
        gl_m: x.sl.gl_m,
        df_m: x.sl.eff_df_m,
        rl_m: x.sl.founding_rl_m,
        mode: x.resA.mode,
      }));

      if (fA.kind === "pile") {
        const tcA = fA.tc || 1.5;
        const capBelowA = fA.capTopBelow || 0;
        const baseLtotA = Math.max(2.5, fA.Ltot || 10.0);
        const perAbLens = abutResolvedList.map(x => Math.max(2.0, +(x.sl.eff_df_m - capBelowA - tcA + 0.5).toFixed(2)));
        const sumLtotA = perAbLens.reduce((a, b) => a + b, 0);
        const pileRatioA = clamp(sumLtotA / Math.max(1.0, nAb * baseLtotA), 0.15, 4.5);
        if (Math.abs(pileRatioA - 1.0) > 0.008) {
          r.Q.forEach(it => {
            if (it.grp === "Abutment foundations" && (it.key === "boreS" || it.key === "boreR" || it.key === "pileC" || (it.key === "rebar" && /pile(?!\s*cap)/i.test(it.name || "")))) {
              it.qty = +(it.qty * pileRatioA).toFixed(3);
            }
          });
          const avgLtotA = +(sumLtotA / nAb).toFixed(2);
          const avgShaftA = Math.max(1.5, +(avgLtotA - 0.5).toFixed(2));
          // HYD-16: Dynamically recompute abutment scoured shaft length Ls per support (0 when outside river!)
          const perLsA = abutResolvedList.map(x => {
            const capBotX = (x.sl.cap_top_rl_m != null ? x.sl.cap_top_rl_m : (x.sl.gl_m - capBelowA)) - tcA;
            const scX = (Pwork.river && !x.sl.abut_outside_river && x.sl.scour_rl_m != null) ? x.sl.scour_rl_m : null;
            const lsX = scX != null ? Math.max(0, +(capBotX - scX).toFixed(2)) : 0;
            const embX = scX != null ? Math.max(0, +(Math.min(capBotX, scX) - x.sl.founding_rl_m).toFixed(2)) : Math.max(0, +(capBotX - x.sl.founding_rl_m).toFixed(2));
            x.sl.scoured_shaft_ls_m = lsX;
            x.sl.embed_below_msl_m = embX;
            return lsX;
          });
          const lsA = perLsA.length ? +(perLsA.reduce((a, b) => a + b, 0) / perLsA.length).toFixed(2) : (fA.Ls || 0);
          fA.Ls = lsA;
          const leEffA = Math.max(0.5, +(avgShaftA - lsA).toFixed(2));
          const sA = soilOf(Pwork);
          const DpA = fA.Dp || 1.2;
          fA.Ltot = avgLtotA;
          fA.Le = leEffA;
          fA.pileRM = +((fA.n || 4) * sumLtotA).toFixed(1);
          fA.pileVol = +(fA.pileRM * (PI / 4) * DpA * DpA).toFixed(3);
          fA.Qa = (PI * DpA * leEffA * sA.fs + (PI / 4) * DpA * DpA * sA.qb) / 2.5;
          fA.util = fA.Qa > 1e-6 ? ((fA.N || (r.ab && r.ab.Nab) || 0) / Math.max(1, (fA.n || 4) * fA.Qa)) : 9.9;
          fA.ok = fA.util <= 1 + 1e-9 && leEffA <= 40;
          if (Array.isArray(r.checks)) {
            const capChk = r.checks.find(c => c.group === "Abutment" && /Pile capacity per pile/i.test(c.label || ""));
            if (capChk) {
              capChk.util = +fA.util.toFixed(3);
              capChk.status = fA.util > 1 ? "fail" : fA.util > 0.95 ? "warn" : "ok";
              capChk.demand = f0v((fA.N || (r.ab && r.ab.Nab) || 0) / Math.max(1, fA.n || 4)) + " kN";
              capChk.cap = f0v(fA.Qa) + " kN";
              capChk.note = `${fA.n} bored piles Ø${f0v(DpA * 1000)} mm, ${f1v(leEffA)} m embedded (synced to abutment founding RL/depth).`;
            }
            const lenChk = r.checks.find(c => c.group === "Abutment" && /^Pile length$/i.test(c.label || ""));
            if (lenChk) {
              lenChk.util = +(leEffA / 30).toFixed(3);
              lenChk.status = leEffA > 30 ? "fail" : leEffA > 28.5 ? "warn" : "ok";
              lenChk.demand = `${f1v(leEffA)} m embedded`;
            }
          }
          fA.sizeNote = abutResolvedList.some(x => x.resA.mode.startsWith("individual"))
            ? `Custom abutment RLs (${abutResolvedList.map(x => `${x.sl.name}:${f1v(x.sl.eff_df_m)}m`).join(", ")}) · Avg pile ${f1v(fA.Ltot)} m`
            : `Manual depth ${f1v(avgActDfA)} m (avg pile ${f1v(fA.Ltot)} m)`;
        }
      } else if (fA.kind === "well") {
        const wellRatioA = clamp(sumActDfA / Math.max(1.0, nAb * baseDfRefA), 0.25, 4.5);
        if (Math.abs(wellRatioA - 1.0) > 0.008) {
          r.Q.forEach(it => {
            if (it.grp === "Abutment foundations" && !/cap/i.test(it.name || "")) {
              it.qty = +(it.qty * wellRatioA).toFixed(3);
            }
          });
          fA.Df = avgActDfA;
          fA.sizeNote = abutResolvedList.some(x => x.resA.mode.startsWith("individual"))
            ? `Custom abutment well depths (${abutResolvedList.map(x => `${x.sl.name}:${f1v(x.sl.eff_df_m)}m`).join(", ")})`
            : `Manual abutment well depth ${f1v(avgActDfA)} m`;
        }
      } else {
        // Open or Raft abutment: adjust excavation depth (vs designAbut's f.Df) AND buried stem concrete/rebar/formwork (vs base HTML's standard shallow tf+0.8m stem)!
        const excRatioA = clamp(sumActDfA / Math.max(0.6, nAb * baseDfRefA), 0.25, 4.5);
        if (Math.abs(excRatioA - 1.0) > 0.008) {
          r.Q.forEach(it => {
            if (it.grp === "Abutment foundations" && (it.key === "exc" || it.key === "excS" || it.key === "excR")) {
              it.qty = +(it.qty * excRatioA).toFixed(3);
            }
          });
        }
        const tfA = fA.tf || 1.2;
        const stdSubStemA = 0.8; // Base designAbut builds stem to standard shallow Df0 = tf + 0.8 m
        const avgSubStem = Math.max(0, avgActDfA - tfA);
        const baseHAb = (r.ab && r.ab._baseH) || (r.ab && r.ab.H) || Pwork.H || 6.0;
        const curHAb = Math.max(3.0, (r.ab && r.ab.H) || baseHAb);
        const targetHAb = +Math.max(3.0, baseHAb + (avgSubStem - stdSubStemA)).toFixed(2);
        const stemRatioA = clamp(targetHAb / Math.max(2.0, curHAb), 0.65, 2.5);
        if (Math.abs(stemRatioA - 1.0) > 0.008) {
          r.Q.forEach(it => {
            if (it.grp === "Abutments" && it.key !== "fill") {
              it.qty = +(it.qty * stemRatioA).toFixed(3);
            }
          });
        }
        fA.Df = avgActDfA;
        // [1.5] Update ab.H and RE-RUN abutStab & bearing/structural verification whenever manual afRlL/afRlR/afDf deepens open/raft abutment!
        if (r.ab && Math.abs(targetHAb - curHAb) > 0.05) {
          const Wab = Pwork.W || 8.5, Dab = (r.S && (r.S.Dsup || r.S.D)) || 1.6;
          r.ab.H = targetHAb;
          r.ab.Vstem = (Wab + 0.5) * r.ab.H * r.ab.ts;
          r.ab.Vwing = 2 * 0.4 * (r.ab.H + Dab) * Math.max(3, 0.9 * r.ab.H) * 0.6;
          r.ab.Vsuper = r.ab.Vstem + r.ab.Vdirt + r.ab.Vwing;
          r.ab.Nab = (((r.S && r.S.Rend) || 0) + r.ab.Vsuper * GC) * 1.6;
          r.ab.fill = Wab * r.ab.H * 0.5 * r.ab.H;
          r.ab.form = 2 * (Wab + 0.5) * r.ab.H + 2 * (r.ab.Vdirt / 0.4) * 1.0 + (r.ab.Vwing / 0.4) * 2;
        }
        if (r.ab && typeof window.abutStab === "function") {
          const stUpd = window.abutStab(Pwork, r.S, r.ab, fA);
          fA.qmax = +stUpd.qmax_st.toFixed(1);
          fA.qmin = +stUpd.qmin_st.toFixed(1);
          fA.qmaxSeis = +stUpd.qmax_seis.toFixed(1);
          fA.e = +stUpd.e.toFixed(3);
          fA.e2 = +stUpd.seis.e2.toFixed(3);
          fA.stab = stUpd;
          const stOpUpd = _verifyOpenFootingStruct(Pwork, fA, {
            N: stUpd.N, Nu: 1.5 * stUpd.N, Ml: stUpd.Mo, Mt: 0,
            cB: r.ab.ts, cL: (Pwork.W || 8.5) + 0.5, pad: false, fill: (stUpd.gs || 18) * r.ab.H,
          });
          if (fA.kind === "raft" && stOpUpd) {
            fA.Mu = stOpUpd.Mu; fA.Vu = stOpUpd.Vu; fA.Vrd = stOpUpd.Vrd; fA.bars = stOpUpd.bars; fA.barsT = stOpUpd.barsT; fA.d = stOpUpd.d; fA.sel = stOpUpd.ok;
          }
          const allowQ = fA.kind === "raft" ? 1.25 * fA.sbc : fA.sbc;
          fA.ok = stUpd.ok && fA.qmax <= allowQ && fA.qmaxSeis <= 1.25 * fA.sbc && (!stOpUpd || stOpUpd.ok);
        }
        fA.sizeNote = abutResolvedList.some(x => x.resA.mode.startsWith("individual"))
          ? `Custom abutment RLs (${abutResolvedList.map(x => `${x.sl.name}:${f1v(x.sl.eff_df_m)}m`).join(", ")})`
          : `Manual founding depth ${f1v(avgActDfA)} m`;
      }
    }

    // Sync Stage-1 BOQ rebar quantities to live 3D BBS weights when 3D rebar has been evaluated for the active bridge (pure IRC, zero Extra FOS)
    _applyLive3dBbsToQ(r, Pwork);

    // Recompute cost array & carbon accurately
    const cost = [];
    let carbonKg = 0;
    for (const it of r.Q) {
      let rate, rk = it.key;
      if (it.key === "brg") {
        rate = brgRate * fac;
      } else if (it.key === "boreS" || it.key === "boreR") {
        const pa = (PI / 4) * (it.Dp || 1.2) * (it.Dp || 1.2), useRock = it.key === "boreR" || it.rock;
        rate = pa * (useRock ? R0.boreRock : R0.boreSoil) * (1 + ohp) * fac;
        rk = useRock ? "pileBoreR" : "pileBoreS";
      } else {
        const bItem = B[it.key];
        rate = (bItem ? bItem.rate : 8500) * fac * (it.rateMul || 1);
      }
      const ovr = A0.ov && A0.ov[it.key] > 0 ? A0.ov[it.key] : 0;
      if (ovr) rate = ovr;
      const amt = it.qty * rate;
      cost.push(Object.assign({}, it, { rate, amt, rk, ovr: !!ovr }));
      if (/^c\d+$/.test(it.key)) { const mx = MIX[+it.key.slice(1)] || MIX[35]; carbonKg += it.qty * (mx.c * 0.85 + 55); }
      if (it.key === "pileC") { const mx = MIX[gS] || MIX[35]; carbonKg += it.qty * (mx.c * 0.85 + 55); }
      if (it.key === "rebar") carbonKg += it.qty * 2000;
      if (it.key === "pt") carbonKg += it.qty * 2600;
      if (it.key === "sst") carbonKg += it.qty * 2400;
      if (it.key === "pcc") carbonKg += it.qty * (MIX[15].c * 0.85 + 55);
    }

    const sub = cost.reduce((s, x) => s + x.amt, 0);
    const adds = [["General charges", A0.general], ["Contingencies", A0.cont], ["Agency / supervision", A0.agency]].map(([n, pc]) => ({ n, p: pc, amt: (sub * pc) / 100 }));
    const pre = sub + adds.reduce((s, x) => s + x.amt, 0);
    const gst = (pre * A0.gst) / 100;
    const total = pre + gst;
    const byGrp = {};
    cost.forEach(c => { byGrp[c.grp] = (byGrp[c.grp] || 0) + c.amt; });
    const sumQ = fn => r.Q.filter(fn).reduce((s, x) => s + x.qty, 0);
    r.B = B;
    r.cost = cost;
    r.sub = sub;
    r.adds = adds;
    r.pre = pre;
    r.gst = gst;
    r.total = total;
    r.byGrp = byGrp;
    const effLenDeck = (typeof effectiveTotalLength === "function" ? effectiveTotalLength(Pwork, r) : 0) || Pwork.total || 25;
    r.totals = {
      sst: sumQ(x => x.key === "sst"),
      conc: sumQ(x => x.unit === "m³" && (/^c\d+$/.test(x.key) || x.key === "pileC")),
      rebar: sumQ(x => x.key === "rebar"),
      strand: sumQ(x => x.key === "pt"),
      deckArea: (Pwork.W || 8.5) * effLenDeck,
      carbon: carbonKg / 1000,
    };

    r.siteCtx = siteCtx;
    r.soilEff = effSoilPre;
  }

  function _enhancedFoundFails(r) {
    return r.checks.filter(c => c.status === "fail" && (/oundation|^Abutment$/.test(c.group) || /buoyancy/i.test(c.label)));
  }

  function _enhancedAnalyze(kind, origFn, P0, R0, A0, prep) {
    if (typeof P !== "undefined" && P0 === P) pruneStalePierOverrides(P);
    const Pwork = pruneStalePierOverrides(Object.assign({}, DEFAULT_P, P0));
    if (Pwork._clearFoundSizes) {
      const cf = Pwork._clearFoundSizes;
      const clrP = cf === true || cf === "both" || cf === "p";
      const clrA = cf === true || cf === "both" || cf === "a";
      if (clrP) {
        ["B", "L", "T", "N", "Nl", "Nt", "Len", "NW", "D", "Df", "Pitch", "Ovh"].forEach(k => { delete Pwork["pf" + k]; });
        Pwork.pfRl = null;
        Pwork.pierDepths = {};
        Pwork.pierDepthMode = "auto";
        if (Pwork.pierOverrides && typeof Pwork.pierOverrides === "object") {
          Object.keys(Pwork.pierOverrides).forEach(pk => {
            const ov = Pwork.pierOverrides[pk];
            if (!ov || typeof ov !== "object") return;
            _PIER_OV_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
            if (!Object.keys(ov).length) delete Pwork.pierOverrides[pk];
          });
        }
      }
      if (clrA) {
        ["B", "L", "T", "N", "Nl", "Nt", "Len", "NW", "D", "Df", "Pitch", "Ovh"].forEach(k => { delete Pwork["af" + k]; });
        Pwork.afRlL = null;
        Pwork.afRlR = null;
        Pwork.abutDepthMode = "auto";
        if (Pwork.abutOverrides && typeof Pwork.abutOverrides === "object") {
          Object.keys(Pwork.abutOverrides).forEach(ak => {
            const ov = Pwork.abutOverrides[ak];
            if (!ov || typeof ov !== "object") return;
            _ABUT_OV_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
            if (!Object.keys(ov).length) delete Pwork.abutOverrides[ak];
          });
        }
      }
      delete Pwork._clearFoundSizes;
      if (clrP && clrA) Pwork._auto = true;
    }
    if (Pwork.typeMode === "same") {
      for (let i = 0; i < 12; i++) delete Pwork["spanType" + i];
    }
    // Sync foundPier / foundAbut cleanly (respect explicit P0.found when passed without foundPier, e.g. startFound)
    const explicitLegacyFound = Boolean(P0 && "found" in P0 && !("foundPier" in P0));
    const fp = explicitLegacyFound ? (P0.found || "auto") : (Pwork.foundPier || Pwork.found || "auto");
    const fa = (explicitLegacyFound && !(P0 && "foundAbut" in P0)) ? fp : (Pwork.foundAbut || fp);
    Pwork.foundPier = fp;
    Pwork.foundAbut = fa;
    Pwork.found = fp;

    // Keep Survey Auto Retaining Wall 100% idempotent inside analyzeAny!
    if (Pwork.crossingMode === "survey" && Pwork.rwType && Pwork.rwType !== "none" && Pwork.rwAuto !== false) {
      const scRw = computeSiteContext(Pwork, null, Pwork.Dman || 1.6);
      if (scRw && scRw.approachSuggestion) {
        Pwork.rwH = scRw.approachSuggestion.rwH;
        Pwork.rwLen = scRw.approachSuggestion.rwLen;
      }
    }

    // Full Enhanced Auto Foundation Selection (Norm AND Long-span bridges: evaluates IRC:78 2.0m scour grip, bank GL, liquefaction, buoyancy & cofferdam!)
    if ((kind === "norm" || kind === "long") && fp === "auto" && !Pwork._inAutoTrial && typeof FOUND_OPTS !== "undefined") {
      if (kind === "long") {
        const manPierActiveL = hasManualPierDepth(Pwork);
        const manAbutActiveL = hasManualAbutDepth(Pwork);
        const runsL = FOUND_OPTS.map(o => {
          const pCandL = Object.assign({}, Pwork, {
            found: o,
            foundPier: o,
            foundAbut: fa === "auto" ? o : fa,
            _auto: fa === "auto" && !manPierActiveL && !manAbutActiveL,
            _inAutoTrial: true,
          });
          ["B", "L", "T", "N", "NW", "D"].forEach(k => { delete pCandL["pf" + k]; });
          if (!manPierActiveL) { delete pCandL.pfDf; delete pCandL.pfLen; }
          return _enhancedAnalyze("long", _origAnalyzeLong, pCandL, R0, A0);
        });
        const scArrL = runsL.map(rc => {
          const bad = _enhancedFoundFails(rc);
          const mu = rc.checks
            .filter(c => /oundation|^Abutment$/.test(c.group) || /buoyancy|liquefaction/i.test(c.label))
            .reduce((m, c) => Math.max(m, c.util), 0);
          return { fails: bad.length, mu, cost: rc.total, bad };
        });
        const okIdxL = scArrL.map((s, idx) => (s.fails === 0 ? idx : -1)).filter(idx => idx >= 0);
        const biL = okIdxL.length
          ? okIdxL.reduce((a, b) => (scArrL[b].cost < scArrL[a].cost ? b : a))
          : scArrL.map((_, idx) => idx).reduce((a, b) => (scArrL[b].fails < scArrL[a].fails || (scArrL[b].fails === scArrL[a].fails && scArrL[b].mu < scArrL[a].mu)) ? b : a);
        const bestL = runsL[biL];
        bestL.P.found = "auto";
        bestL.P.foundPier = "auto";
        bestL.P.foundAbut = fa;
        bestL.autoFound = {
          chosen: FOUND_OPTS[biL],
          anyPass: okIdxL.length > 0,
          list: runsL.map((rc, idx) => ({
            o: FOUND_OPTS[idx],
            label: FOUND_LABEL[FOUND_OPTS[idx]],
            fails: scArrL[idx].fails,
            cost: rc.total,
            ok: scArrL[idx].fails === 0,
            rows: rc.towerFound ? foundRows(rc.towerFound) : [],
            abRows: rc.ab ? foundRows(rc.ab.f) : [],
            failing: scArrL[idx].bad.map(c => c.label),
          })),
        };
        bestL.notes = Array.from(new Set((bestL.notes || []).concat([
          okIdxL.length
            ? `Foundation auto-selected: ${FOUND_LABEL[FOUND_OPTS[biL]]}, the cheapest option whose IRC:78 foundation, scour & liquefaction checks all pass.`
            : `No foundation option passes every foundation check. Closest shown: ${FOUND_LABEL[FOUND_OPTS[biL]]}.`,
        ]).filter(Boolean)));
        return bestL;
      }
      const Ps = Object.assign({}, Pwork);
      Ps.Wc = Ps.wcOv > 0 ? Ps.wcOv : WC_BY_LANES[Ps.lanes];
      Ps.W = Ps.Wc + 1.0 + (Ps.footWOv > 0 ? Ps.footWOv : 1.5) * Ps.foot;
      const { lens, types, nS } = spanLayout(Ps);
      const varied0 = lens.some(l => Math.abs(l - lens[0]) > 1e-6) || types.some(t => t !== types[0]);
      const cont0 = Ps.cont && nS > 1 && !varied0 && profileModeOf(Ps) !== "approach" && Ps.type !== "truss";
      const spanS = [], spanE = [];
      for (let i = 0; i < nS; i++) {
        const typ = types[i], Pi = typ === Ps.type ? Ps : Object.assign({}, Ps, { type: typ });
        const Ei = loadsEnvelope(lens[i], STEEL_TYPES.includes(typ));
        const Si = superAuto(Pi, lens[i], cont0, Ei);
        Si._len = lens[i]; Si._type = typ;
        spanS.push(Si); spanE.push(Ei);
      }
      const manPierActive = hasManualPierDepth(Pwork);
      const manAbutActive = hasManualAbutDepth(Pwork);
      const refCtxAuto = manPierActive ? computeSiteContext(Pwork, buildExpectedSpanX(Pwork, null), (spanS[0] && (spanS[0].Dsup || spanS[0].D)) || Pwork.Dman || 1.6) : null;
      const refPierGlAuto = refCtxAuto && refCtxAuto.supportLevels && refCtxAuto.supportLevels.length >= 3
        ? refCtxAuto.supportLevels.slice(1, -1).reduce((a, s) => a + s.gl_m, 0) / Math.max(1, refCtxAuto.supportLevels.length - 2)
        : 0;
      const runs = FOUND_OPTS.map(o => {
        const pCand = Object.assign({}, Pwork, {
          found: o,
          foundPier: o,
          foundAbut: fa === "auto" ? o : fa,
          _auto: fa === "auto" && !manPierActive && !manAbutActive,
          _inAutoTrial: true,
        });
        // Always auto-size Pier shape dims in sweep without wiping explicit Abutment overrides OR K-104 manual Pier depth/RL!
        ["B", "L", "T", "N", "NW", "D"].forEach(k => { delete pCand["pf" + k]; });
        if (!manPierActive) {
          delete pCand.pfDf;
          delete pCand.pfLen;
        } else {
          applyUniformPierDepthHint(pCand, refPierGlAuto, o);
        }
        const prepClone = { spanS: spanS.map(Si => Object.assign({}, Si, { checks: Si.checks.slice() })), spanE, noAlts: true };
        return _enhancedAnalyze("norm", _origAnalyze, pCand, R0, A0, prepClone);
      });
      const scArr = runs.map(rc => {
        const bad = _enhancedFoundFails(rc);
        const mu = rc.checks
          .filter(c => /oundation|^Abutment$/.test(c.group) || /buoyancy/i.test(c.label))
          .reduce((m, c) => Math.max(m, c.util), 0);
        return { fails: bad.length, mu, cost: rc.total, bad };
      });
      const okIdx = scArr.map((s, idx) => (s.fails === 0 ? idx : -1)).filter(idx => idx >= 0);
      const bi = okIdx.length
        ? okIdx.reduce((a, b) => (scArr[b].cost < scArr[a].cost ? b : a))
        : scArr.map((_, idx) => idx).reduce((a, b) => (scArr[b].fails < scArr[a].fails || (scArr[b].fails === scArr[a].fails && scArr[b].mu < scArr[a].mu)) ? b : a);
      const best = runs[bi];
      best.P.found = "auto";
      best.P.foundPier = "auto";
      best.P.foundAbut = fa;
      best.autoFound = {
        chosen: FOUND_OPTS[bi],
        anyPass: okIdx.length > 0,
        list: runs.map((rc, idx) => ({
          o: FOUND_OPTS[idx],
          label: FOUND_LABEL[FOUND_OPTS[idx]],
          fails: scArr[idx].fails,
          cost: rc.total,
          ok: scArr[idx].fails === 0,
          rows: rc.pier ? foundRows(rc.pier.fnd) : [],
          abRows: rc.ab ? foundRows(rc.ab.f) : [],
          failing: scArr[idx].bad.map(c => c.label),
        })),
      };
      best.notes = (best.notes || []).concat([
        okIdx.length
          ? `Foundation auto-selected: ${FOUND_LABEL[FOUND_OPTS[bi]]}, the cheapest option whose IRC:78 foundation & scour checks all pass.`
          : `No foundation option passes every foundation check. Closest shown: ${FOUND_LABEL[FOUND_OPTS[bi]]}.`,
      ]);
      if (spanS.some(Si => !Si.pass) && typeof altNote === "function") {
        best.notes.splice(best.notes.length - 1, 0, altNote(Ps, Ps.total / nS, cont0));
      }
      best.notes = Array.from(new Set(best.notes.filter(Boolean)));
      return best;
    }

    // Skew geometry: girders keep their true length along road alignment; supports align parallel to channel flow at angle skewDeg (width = W / cos(skewDeg))!
    const skewDeg = clamp(+Pwork.skewDeg || 0, 0, 45);
    const cosT = Math.cos((skewDeg * PI) / 180);
    const origTotal = +Pwork.total || 60;

    // Helper to build Panalyze with true per-support Survey heights & local Pier/Abutment scour depths below GL
    const buildPanalyzeFromCtx = ctx => {
      const pierSls = ctx.supportLevels.slice(1, -1);
      const maxPierScourGL = (Pwork.river && pierSls.length)
        ? +Math.max(0, ...pierSls.map(s => (s.scour_rl_m != null ? (s.gl_m - s.scour_rl_m) : 0))).toFixed(2)
        : (Pwork.river ? (ctx.effScour != null ? ctx.effScour : +Pwork.scour || 0) : 0);
      const abSls = ctx.supportLevels.length >= 2 ? [ctx.supportLevels[0], ctx.supportLevels[ctx.supportLevels.length - 1]] : [];
      const riverAwareLoc = Pwork.abutRiverAware !== false;
      const activeScourAbSls = riverAwareLoc ? abSls.filter(s => !s.abut_outside_river) : abSls;
      const maxAbScourGL = (Pwork.river && ctx.abutScourRL != null && activeScourAbSls.length)
        ? +Math.max(0, ...activeScourAbSls.map(s => s.gl_m - ctx.abutScourRL)).toFixed(2)
        : 0;
      const dScAb = ctx.dAbutBelowHfl || ctx.effScour || 4;
      const dScPier = ctx.dPierBelowHfl || ctx.effScour || 4;
      // [1.10] Separate pier vs abutment pile diameter hint (never let fp override explicit fa!)
      const faEff = fa === "auto" ? fp : fa;
      const dpHint = faEff === "pile10" ? 1.0 : faEff === "pile15" ? 1.5 : faEff === "pile20" ? 2.0 : 1.2;
      const effSoilBuilt = computeBoreholeSoil(Pwork);
      const skBuilt = (effSoilBuilt && effSoilBuilt.key) || Pwork.soil;
      const gripPileAb = skBuilt === "rock"
        ? +Math.max(2.5, 2.5 * dpHint).toFixed(2)
        : +Math.max(3.5, 3.0 * dpHint, dScAb / 3).toFixed(2);
      const surveyHMap = (ctx.isSurvey && ctx.supportLevels.length >= 2)
        ? ctx.supportLevels.map(s => ({ xRel: +(s.chainage_m - ctx.x0).toFixed(3), h: s.height_m }))
        : null;
      // [1.1] Pass real per-pier GL map & reference GL so _governingCustomCapBelowGL never uses glRef = 0.0 in Survey Mode!
      const pierGlMap = {};
      pierSls.forEach(s => { if (s && s.name && numOk(s.gl_m)) pierGlMap[s.name] = +s.gl_m; });
      const refPierGlVal = pierSls.length
        ? +(pierSls.reduce((a, s) => a + (+s.gl_m || 0), 0) / pierSls.length).toFixed(3)
        : (numOk(ctx.deepestBed) ? +ctx.deepestBed : 0.0);
      const anyAbSubmerged = Boolean(Pwork.river && (!riverAwareLoc || !abSls.length || abSls.some(s => !s.abut_outside_river)));
      const pBuilt = Object.assign({}, Pwork, {
        _skipFoundSync: true,
        _surveyHMap: surveyHMap,
        _pierGlMap: pierGlMap,
        _refPierGl: refPierGlVal,
        _abutSubmerged: anyAbSubmerged,
        _abutScourDepthBelowGL: ctx.isRockBed ? 0 : maxAbScourGL,
        _abutGripPile: gripPileAb,
        _dPierBelowHfl: ctx.isRockBed ? 0 : dScPier,
        _dAbutBelowHfl: ctx.isRockBed ? 0 : dScAb,
        H: ctx.isSurvey ? clamp(ctx.maxPierH, 3, 40) : Pwork.H,
        floodH: ctx.floodH_eff != null ? ctx.floodH_eff : Pwork.floodH,
        floodV: (ctx.isSurvey && Pwork.river && ctx.vEff > 0) ? ctx.vEff : Pwork.floodV,
        _vEffHyd: Pwork.river ? (ctx.vEff != null && ctx.vEff > 0 ? ctx.vEff : (+Pwork.floodV > 0 ? +Pwork.floodV : 3.0)) : 0,
        scour: Pwork.river ? (ctx.isRockBed ? 0 : maxPierScourGL) : 0,
        total: origTotal,
      });
      if (hasManualPierDepth(Pwork) && pierSls.length) {
        const avgPierGl = pierSls.reduce((a, s) => a + s.gl_m, 0) / pierSls.length;
        applyUniformPierDepthHint(pBuilt, avgPierGl, fp);
      }
      return pBuilt;
    };

    const dInit = (prep && prep.spanS && prep.spanS[0]) ? (prep.spanS[0].Dsup || prep.spanS[0].D || 1.6) : (Pwork.Dman || 1.6);
    const prelimSpanX = buildExpectedSpanX(Pwork, null);
    const prelimSpanDets = (prep && Array.isArray(prep.spanS)) ? _packSpanDetails(prep.spanS, Pwork) : null;
    const prelimCtx = computeSiteContext(Pwork, prelimSpanX, dInit, prelimSpanDets);
    let Panalyze = buildPanalyzeFromCtx(prelimCtx);

    let r = prep !== undefined ? origFn(Panalyze, R0, A0, prep) : origFn(Panalyze, R0, A0);

    const _ensureSpanDetails = rObj => {
      if (!rObj || (Array.isArray(rObj.spanDetails) && rObj.spanDetails.length)) return;
      const sxArr = Array.isArray(rObj.spanX) && rObj.spanX.length >= 2 ? rObj.spanX : buildExpectedSpanX(Pwork, rObj);
      const nSp = Math.max(1, rObj.nS || (sxArr.length - 1));
      const baseS = rObj.S || {};
      const qArr = Array.isArray(rObj.spanQ) ? rObj.spanQ : [];
      const spArr = Array.isArray(rObj.spans) ? rObj.spans : [];
      rObj.spanDetails = Array.from({ length: nSp }, (_, idx) => {
        const spI = spArr[idx] || {};
        const qI = qArr[idx] || {};
        const lenI = spI.len || qI.len || (sxArr[idx + 1] != null ? +(sxArr[idx + 1] - sxArr[idx]).toFixed(3) : (rObj.Ls || 25));
        const dI = spI.D || qI.D || baseS.Dsup || baseS.D || dInit;
        return {
          i: idx,
          len: lenI,
          type: spI.type || qI.type || baseS.type || Pwork.type || "tbeam",
          D: dI,
          Dsup: dI,
          ds: qI.ds || baseS.ds || 0.22,
          nG: qI.nG || baseS.nG || 1,
          sp: qI.sp || baseS.sp || 0,
          bw: baseS.bw || 0,
          nb: baseS.nb || qI.nG || baseS.nG || 2,
          Rb: baseS.Rb || 0,
          RG: baseS.RG || 0,
          RS1: baseS.RS1 || 0,
          RS2: baseS.RS2 || 0,
          RLL: baseS.RLL || 0,
          pass: spI.pass != null ? spI.pass : baseS.pass,
        };
      });
    };
    _ensureSpanDetails(r);

    // HYD-06: Re-sync if actual superstructure depth D_eff changed auto-derived HFL/scour/velocity/afflux/floodH (eliminates prelimCtx vs finalCtx drift!)
    const D_eff0 = r.S ? (r.S.Dsup || r.S.D || dInit) : dInit;
    const finalSpanX0 = buildExpectedSpanX(Pwork, r);
    const siteCtxCheck = computeSiteContext(Pwork, finalSpanX0, D_eff0, r.spanDetails || r.spans);
    if (
      Math.abs((siteCtxCheck.effScour || 0) - (prelimCtx.effScour || 0)) > 0.05 ||
      Math.abs((siteCtxCheck.vEff || 0) - (prelimCtx.vEff || 0)) > 0.08 ||
      Math.abs((siteCtxCheck.afflux || 0) - (prelimCtx.afflux || 0)) > 0.03 ||
      Math.abs((siteCtxCheck.floodH_eff || 0) - (prelimCtx.floodH_eff || 0)) > 0.15
    ) {
      Panalyze = buildPanalyzeFromCtx(siteCtxCheck);
      r = prep !== undefined ? origFn(Panalyze, R0, A0, prep) : origFn(Panalyze, R0, A0);
      _ensureSpanDetails(r);
    }

    const trueTotal = (r.P && r.P.total) ? r.P.total : effectiveTotalLength(Pwork, r);
    r.P = Object.assign({}, Pwork, { Wc: r.P.Wc, W: r.P.W, total: trueTotal });
    r.skewEffectiveLen = trueTotal;
    r.skewWidthFactor = +(1 / cosT).toFixed(4);
    r.skewSupportWidth = +(((r.P.W || 8.5) / cosT)).toFixed(2);

    // Separate Pier vs Abutment Foundation merge when user picks distinct foundations!
    const mergeAbutRun = (PabRun, abLabelNote, sizeNoteOverride) => {
      const rAb = prep !== undefined ? origFn(PabRun, R0, A0, prep) : origFn(PabRun, R0, A0);
      if (rAb && rAb.ab) {
        r.ab = rAb.ab;
        r.abL = rAb.abL || rAb.ab;
        r.abR = rAb.abR || rAb.ab;
        r._baseAbFoundCode = rAb._baseAbFoundCode || (PabRun.foundAbut && PabRun.foundAbut !== "auto" ? PabRun.foundAbut : r._baseAbFoundCode);
        if (sizeNoteOverride && r.ab.f) r.ab.f.sizeNote = sizeNoteOverride;
        const keepAb = c => !(c.group === "Abutment");
        r.checks = r.checks.filter(keepAb).concat(rAb.checks.filter(c => c.group === "Abutment"));
        r.Q = r.Q.filter(q => q.grp !== "Abutments" && q.grp !== "Abutment foundations")
          .concat(rAb.Q.filter(q => q.grp === "Abutments" || q.grp === "Abutment foundations"));
        if (r.autoFound && abLabelNote) r.autoFound.abNote = abLabelNote;
        return true;
      }
      return false;
    };

    if (!Pwork._noSplitMerge && fa !== fp && r.ab && (fp !== "auto" || (r.autoFound && r.autoFound.chosen !== fa))) {
      try {
        if (fa === "auto" && typeof FOUND_OPTS !== "undefined") {
          // [1.10] Mixed auto abutment selection: sweep across FOUND_OPTS to pick cheapest passing abutment instead of hardcoding pile12!
          const abCands = FOUND_OPTS.map(optA => {
            const pTry = Object.assign({}, Panalyze, {
              found: optA,
              foundPier: optA,
              foundAbut: optA,
              _auto: fa === "auto" && !hasManualAbutDepth(Pwork),
              _noSplitMerge: true,
              _inAutoTrial: true,
            });
            ["B", "L", "T", "N", "NW", "D"].forEach(k => { delete pTry["af" + k]; });
            if (!hasManualAbutDepth(Pwork)) { delete pTry.afDf; delete pTry.afLen; }
            const prepCl = prep ? { spanS: (prep.spanS || []).map(Si => Object.assign({}, Si, { checks: (Si.checks || []).slice() })), spanE: prep.spanE, noAlts: true } : undefined;
            const rTry = _enhancedAnalyze(kind, origFn, pTry, R0, A0, prepCl);
            const abBad = (rTry.checks || []).filter(c => c.status === "fail" && (c.group === "Abutment" || /Abutment/i.test(c.label || "")));
            const abMu = (rTry.checks || []).filter(c => c.group === "Abutment").reduce((m, c) => Math.max(m, +c.util || 0), 0);
            const abCost = ((rTry.byGrp && rTry.byGrp["Abutments"]) || 0) + ((rTry.byGrp && rTry.byGrp["Abutment foundations"]) || 0);
            return { optA, rTry, fails: abBad.length, mu: abMu, cost: abCost || rTry.total || 1e12 };
          });
          const okAb = abCands.filter(x => x.fails === 0);
          const pickAb = okAb.length
            ? okAb.reduce((a, b) => (b.cost < a.cost ? b : a))
            : abCands.reduce((a, b) => (b.fails < a.fails || (b.fails === a.fails && b.mu < a.mu)) ? b : a);
          if (pickAb && pickAb.rTry && pickAb.rTry.ab) {
            const rAb = pickAb.rTry;
            r.ab = rAb.ab;
            r.abL = rAb.abL || rAb.ab;
            r.abR = rAb.abR || rAb.ab;
            const keepAb = c => !(c.group === "Abutment");
            r.checks = r.checks.filter(keepAb).concat(rAb.checks.filter(c => c.group === "Abutment"));
            r.Q = r.Q.filter(q => q.grp !== "Abutments" && q.grp !== "Abutment foundations")
              .concat(rAb.Q.filter(q => q.grp === "Abutments" || q.grp === "Abutment foundations"));
            if (r.autoFound) r.autoFound.abNote = `Abutment auto-selected: ${FOUND_LABEL[pickAb.optA] || pickAb.optA}`;
          }
        } else {
          const abRunOpt = fa;
          const Pab = Object.assign({}, Panalyze, {
            found: abRunOpt,
            foundPier: abRunOpt,
            foundAbut: abRunOpt,
            _auto: fa === "auto" && !hasManualAbutDepth(Pwork),
            _noSplitMerge: true,
          });
          mergeAbutRun(Pab, `Abutment uses ${FOUND_LABEL[abRunOpt] || abRunOpt}`, null);
        }
      } catch (e) {}
    }

    // Compute accurate final siteCtx with real spanX (incl. Long-span [0, Ls, Ls+Lm, Lt] & Custom spans) & per-span depths BEFORE IRC:78 scour sizing!
    const D_eff = r.S ? (r.S.Dsup || r.S.D || 1.6) : 1.6;
    const finalSpanX = buildExpectedSpanX(Pwork, r);
    const siteCtx = computeSiteContext(Pwork, finalSpanX, D_eff, r.spanDetails || r.spans);

    // Honest IRC:78 Abutment Scour Sizing (Works in BOTH Survey & Simple River Modes!):
    // - Abutment piles already include non-bearing scour zone Ls in designAbut above.
    // - Deepen abutment wells below abutScourRL - gripReq when not manually overridden.
    // - If user chose Auto abutment foundation on scoured non-rock soil and open/raft fails scour, upgrade Auto abutment to deep pile/well.
    // - If user EXPLICITLY selected open/raft on scoured soil, keep true shallow depth (no fake clamp) and fail check honestly!
    if (!Pwork._noSplitMerge && Pwork.river && siteCtx.abutScourRL != null && Pwork.type !== "boxb" && r.ab && r.ab.f && siteCtx.supportLevels.length >= 2) {
      const riverAwareAb = Pwork.abutRiverAware !== false;
      const hasManAbDepth = numOk(Pwork.afDf) || numOk(Pwork.afLen) || (riverAwareAb && (numOk(Pwork.afRlL) || numOk(Pwork.afRlR)));
      if (!hasManAbDepth) {
        try {
          const effSoilAb = computeBoreholeSoil(Pwork);
          const soilKeyAb = (effSoilAb && effSoilAb.key) || Pwork.soil;
          const slA1 = siteCtx.supportLevels[0];
          const slA2 = siteCtx.supportLevels[siteCtx.supportLevels.length - 1];
          const maxAbGl = Math.max(slA1.gl_m, slA2.gl_m);
          const dScAb = siteCtx.dAbutBelowHfl || siteCtx.effScour || 4;
          const curKind = r.ab.f.kind;
          const curDf = foundDepthBelowGL(r.ab.f);
          const curGripReq = gripBelowScour(r.ab.f, dScAb, soilKeyAb);
          let curShortfall = (maxAbGl - curDf) - (siteCtx.abutScourRL - curGripReq);
          if (riverAwareAb) {
            const isPadAb = curKind === "open" || curKind === "raft";
            const dDryNeed = isPadAb
              ? (soilKeyAb === "rock" ? 0.6 : Math.max(2.0, +((r.ab.f.tf || 1.2) + 0.8).toFixed(2)))
              : Math.max(3.0, +((r.ab.f.tc || 1.5) + 1.5).toFixed(2));
            const sideShortfall = slSide => {
              let reqSideRL = siteCtx.isRockBed ? (slSide.gl_m - curGripReq) : (siteCtx.abutScourRL - curGripReq);
              if (!siteCtx.isRockBed && slSide.abut_outside_river) {
                const reqDry = slSide.gl_m - dDryNeed;
                const distToe = (slSide.bank_setback_m || 0) + Math.max(0, slSide.toe_offset_from_waterline_m || 0);
                const slopeSide = siteCtx.isSurvey ? (siteCtx.abutScourRL + distToe / 2.0) : reqDry;
                reqSideRL = Math.min(reqDry, Math.max(siteCtx.abutScourRL - curGripReq, slopeSide));
              }
              return (slSide.gl_m - curDf) - reqSideRL;
            };
            curShortfall = Math.max(sideShortfall(slA1), sideShortfall(slA2));
          }

          if (curShortfall > 0.05) {
            if (curKind === "well") {
              const reqDf = Math.min(45, Math.ceil((curDf + curShortfall) * 2) / 2);
              if (reqDf > (r.ab.f.Df || 0) + 0.25) {
                const Pab = Object.assign({}, Panalyze, { found: "well", foundPier: "well", foundAbut: "well", afDf: reqDf, _auto: false, _noSplitMerge: true });
                mergeAbutRun(Pab, null, `Auto-deepened to ${f1v(reqDf)} m for IRC:78 abutment scour`);
              }
            } else if (soilKeyAb !== "rock" && (curKind === "open" || curKind === "raft")) {
              const anyInRiver = !riverAwareAb || !slA1.abut_outside_river || !slA2.abut_outside_river;
              const needDfPad = +(curDf + curShortfall).toFixed(2);
              if (!anyInRiver && needDfPad <= 5.0) {
                // K-244: Apply IRC:78 Cl. 705.2 / Bank Slope Stability 2H:1V dry-bank auto depth floor
                const reqDfPad = Math.ceil(needDfPad * 20) / 20;
                const Pab = Object.assign({}, Panalyze, { found: curKind, foundPier: curKind, foundAbut: curKind, afDf: reqDfPad, _auto: false, _noSplitMerge: true });
                mergeAbutRun(Pab, null, `Dry-bank open/raft deepened to ${f2v(reqDfPad)} m (IRC:78 Cl. 705.2 / Bank Slope Stability 2H:1V)`);
              } else if (fa === "auto") {
                const fP0 = r.pier ? r.pier.fnd : r.towerFound;
                const deepOpt = (fP0 && fP0.kind === "well") ? "well"
                  : (fP0 && fP0.kind === "pile" ? ("pile" + Math.round((fP0.Dp || 1.2) * 10)) : "pile12");
                if (deepOpt === "well") {
                  const gReqW = Math.max(2.0, +(dScAb / 3).toFixed(2));
                  const reqDf = Math.min(45, Math.ceil((maxAbGl - (siteCtx.abutScourRL - gReqW)) * 2) / 2);
                  const Pab = Object.assign({}, Panalyze, { found: "well", foundPier: "well", foundAbut: "well", afDf: reqDf, _auto: false, _noSplitMerge: true });
                  mergeAbutRun(Pab, `Abutment auto-upgraded to Well (Df=${f1v(reqDf)} m) for IRC:78 scour`, `Auto-deepened to ${f1v(reqDf)} m for IRC:78 abutment scour`);
                } else {
                  const Pab = Object.assign({}, Panalyze, { found: deepOpt, foundPier: deepOpt, foundAbut: deepOpt, _auto: false, _noSplitMerge: true });
                  mergeAbutRun(Pab, `Abutment auto-upgraded to ${FOUND_LABEL[deepOpt] || deepOpt} for IRC:78 scour`, null);
                }
              }
            } else if (soilKeyAb === "rock" && (curKind === "open" || curKind === "raft")) {
              const reqDfRock = Math.ceil((curDf + curShortfall) * 20) / 20;
              if (reqDfRock > curDf + 0.05 && reqDfRock <= 6.0) {
                const Pab = Object.assign({}, Panalyze, { found: curKind, foundPier: curKind, foundAbut: curKind, afDf: reqDfRock, _auto: false, _noSplitMerge: true });
                mergeAbutRun(Pab, null, `Socketed ${f2v(reqDfRock)} m into rock below scour`);
              }
            }
          }
        } catch (e) {}
      }
    }

    // Re-apply Per-Support Overrides (A1/A2 & P1..Pn) after split-merge & abutment auto-deepening so per-support overrides NEVER get clobbered!
    if (kind === "norm" && ((Pwork.abutOverrides && Object.keys(Pwork.abutOverrides).length) || (Pwork.pierOverrides && Object.keys(Pwork.pierOverrides).length))) {
      try {
        _applyPerSupportOverrides(
          r,
          Object.assign({}, Panalyze, { Wc: r.P ? r.P.Wc : Panalyze.Wc, W: r.P ? r.P.W : Panalyze.W }),
          (prep && prep.spanS) || r._spanSRef || null,
          Boolean(r.cont),
          typeof heightProfileFn === "function" ? heightProfileFn(Panalyze) : null,
          finalSpanX
        );
      } catch (e) {}
    }

    // Update base Pier Open/Raft "Founding depth below bed (IRC:78)" check from legacy 1.2 m to IRC:78-2014 Cl. 705.2.1 2.0 m grip!
    // Respects K-104 per-pier manual depths (uses shallowest pier Df for honest pass/fail!)
    if (r.pier && r.pier.fnd && (r.pier.fnd.kind === "open" || r.pier.fnd.kind === "raft")) {
      const fP = r.pier.fnd;
      const seP = computeBoreholeSoil(Pwork);
      const skP = (seP && seP.key) || Pwork.soil;
      const gReqP = skP === "rock" ? 0.6 : 2.0;
      const pierSlsChk = (siteCtx.supportLevels && siteCtx.supportLevels.length >= 3) ? siteCtx.supportLevels.slice(1, -1) : [];
      const minPierDf = pierSlsChk.length
        ? Math.min(...pierSlsChk.map(s => (Number.isFinite(s.eff_df_m) ? s.eff_df_m : (fP.Df || 0))))
        : (fP.Df || 0);
      const maxPierDf = pierSlsChk.length
        ? Math.max(...pierSlsChk.map(s => (Number.isFinite(s.eff_df_m) ? s.eff_df_m : (fP.Df || 0))))
        : (fP.Df || 0);
      const scP = Pwork.river ? (fP.scourUsed != null ? fP.scourUsed : (Panalyze.scour || 0)) : 0;
      const needDf = Pwork.river ? +(scP + gReqP).toFixed(2) : +(fP.tf + 0.8).toFixed(2);
      const fdChk = r.checks.find(c => c.group === "Pier foundation" && /Founding depth below bed/i.test(c.label));
      if (fdChk) {
        const uFd = minPierDf <= 0.1 ? 2.5 : (needDf / minPierDf);
        fdChk.util = +uFd.toFixed(3);
        fdChk.status = uFd > 1 ? "fail" : uFd > 0.95 ? "warn" : "ok";
        fdChk.demand = f1v(minPierDf) + " m" + (Math.abs(maxPierDf - minPierDf) > 0.05 ? ` (range ${f1v(minPierDf)}–${f1v(maxPierDf)} m)` : "");
        fdChk.cap = "≥ " + f1v(needDf) + " m";
        fdChk.note = Pwork.river
          ? `IRC:78-2014 Cl. 705.2.1 requires open/raft base ≥ ${skP === "rock" ? "0.6" : "2.0"} m below max pier scour (${f2v(scP)} m below pier GL).`
          : "Minimum embedment for a dry crossing.";
      }
      // Practical river cofferdam dewatering / blow-in limit in erodible soil (Df <= 6.0 m below bed)
      if (Pwork.river && skP !== "rock" && maxPierDf > 5.0) {
        const uCof = +(maxPierDf / 6.0).toFixed(3);
        r.checks.push(chk(
          "Pier foundation",
          "Open/raft river cofferdam excavation limit (IRC:78 practice)",
          uCof,
          `Df = ${f2v(maxPierDf)} m`,
          "≤ 6.0 m in river soil",
          "Open excavation deeper than 6.0 m in water-bearing river alluvium risks boiling/cofferdam blow-in; prefer Bored Piles or Well foundation.",
          ""
        ));
      }
    }

    // Practical river cofferdam excavation limit for Abutment Open/Raft when deepened > 5.0 m in water-bearing river soil
    if (r.ab && r.ab.f && (r.ab.f.kind === "open" || r.ab.f.kind === "raft")) {
      const fA = r.ab.f;
      const seA = computeBoreholeSoil(Pwork);
      const skA = (seA && seA.key) || Pwork.soil;
      const abSlsCof = (siteCtx.supportLevels && siteCtx.supportLevels.length >= 2)
        ? [siteCtx.supportLevels[0], siteCtx.supportLevels[siteCtx.supportLevels.length - 1]]
        : [];
      const riverAwareCof = Pwork.abutRiverAware !== false;
      const anyAbInsideRiver = !riverAwareCof || !abSlsCof.length || abSlsCof.some(s => !s.abut_outside_river);
      const maxAbDfCof = abSlsCof.length
        ? Math.max(fA.Df || 0, ...abSlsCof.filter(s => !riverAwareCof || !s.abut_outside_river).map(s => Number(s.eff_df_m || 0)))
        : (fA.Df || 0);
      if (Pwork.river && anyAbInsideRiver && skA !== "rock" && maxAbDfCof > 5.0) {
        const uCofA = +(maxAbDfCof / 6.0).toFixed(3);
        r.checks.push(chk(
          "Abutment",
          "Abutment open/raft excavation cofferdam limit (IRC:78 practice)",
          uCofA,
          `Df = ${f2v(maxAbDfCof)} m`,
          "≤ 6.0 m in river soil",
          "Open/raft excavation deeper than 6.0 m in river soil is impractical due to dewatering & slope stability; switch Abutment foundation to Bored Piles or Well.",
          ""
        ));
      }
    }

    // Abutment Type BOQ adjustments (skip if already applied per-side inside _applyPerSupportOverrides!)
    if (!r._perAbutTypeBoqDone) {
      if (Pwork.abutType === "spill" && r.ab) {
        r.Q.forEach(q => { if (q.grp === "Abutments" && (q.key.startsWith("c") || q.key === "fill")) q.qty *= (q.key === "fill" ? 0.55 : 0.72); });
      } else if (Pwork.abutType === "counterfort" && r.ab && r.ab.H > 6.5) {
        r.Q.forEach(q => { if (q.grp === "Abutments" && q.key === "rebar") q.qty *= 1.12; });
      }
    }

    // Live load class (Rural Class A / Heavy + SV), Footpath 4 kN/m2 & Skew Obtuse-Corner Shear Amplification (IRC:6)
    const footRatio = Pwork.foot > 0 ? clamp(0.06 * Pwork.foot, 0, 0.14) : 0;
    const llScale = Pwork.llClass === "rural" ? 0.72 : (Pwork.llClass === "heavy" ? 1.18 : 1.0);
    const skewShearMul = skewDeg > 5 ? (1 + 0.18 * Math.sin((skewDeg * PI) / 180)) : 1.0;
    if (Pwork.llClass !== "std" || footRatio > 0 || skewShearMul > 1.001) {
      r.checks.forEach(c => {
        if (c.group === "Superstructure" && /Flexure|Prestress|Shear|deflection/i.test(c.label)) {
          const combScale = (0.55 + 0.45 * llScale + footRatio * 0.5) * (/Shear/i.test(c.label) ? skewShearMul : 1.0);
          c.util = +(c.util * combScale).toFixed(3);
          c.status = c.util > 1 ? "fail" : c.util > 0.95 ? "warn" : "ok";
        }
      });
    }
    if (Pwork.llClass === "heavy") {
      const svU = clamp((r.checks.find(c => c.group === "Superstructure" && /Flexure|Prestress/i.test(c.label))?.util || 0.75) * 1.04, 0.25, 1.45);
      r.checks.push(chk("Superstructure", "IRC:6 Special Vehicle (SV 385 t) screening", svU, `${f0v(svU * 100)} % demand`, "≤ 100 % SV envelope", "Checked as Heavy / Expressway corridor per IRC:6 cl. 204.5.", ""));
    }

    // HYD-08: Vertical Clearance & Level-Order Invariant checks in BOTH Survey AND Simple modes (never silently pass a submerged girder!)
    if (Pwork.type !== "boxb" && (siteCtx.isSurvey || Pwork.river)) {
      if (siteCtx.availVC != null) {
        const uVC = siteCtx.availVC <= 0 ? 2.0 : siteCtx.reqVC / siteCtx.availVC;
        const minSofRL = Math.min(...siteCtx.supportLevels.map(s => s.soffit_m));
        if (Pwork.river && siteCtx.hfl != null) {
          r.checks.unshift(chk(
            "Hydraulics & Clearance",
            `Vertical clearance above HFL + afflux (IRC:5${siteCtx.isSurvey ? "" : ", Simple"})`,
            uVC,
            `${f2v(siteCtx.availVC)} m`,
            `≥ ${f2v(siteCtx.reqVC)} m`,
            `Min soffit RL ${f2v(minSofRL)} m vs HFL ${f2v(siteCtx.hfl)} m + afflux ${f2v(siteCtx.afflux)} m.`,
            siteCtx.laceyDsm ? `Lacey d_sm = ${f2v(siteCtx.laceyDsm)} m.` : ""
          ));
        } else if (siteCtx.isSurvey) {
          r.checks.unshift(chk(
            "Hydraulics & Clearance",
            "Vertical clearance above crossing road / valley bed (IRC:5)",
            uVC,
            `${f2v(siteCtx.availVC)} m`,
            `≥ ${f2v(siteCtx.reqVC)} m`,
            `Min soffit RL ${f2v(minSofRL)} m vs deepest crossing GL ${f2v(siteCtx.deepestBed)} m (IRC:5 highway/dry-crossing clearance).`,
            ""
          ));
        }
      }
      // Surface critical hydraulic level contradictions (LWL > HFL, HFL <= Bed) as explicit checks!
      if (Pwork.river && siteCtx.lwl != null && siteCtx.hfl != null && siteCtx.lwl > siteCtx.hfl + 1e-6) {
        r.checks.unshift(chk(
          "Hydraulics & Clearance",
          "Water level ordering (LWL ≤ HFL)",
          1.50,
          `LWL ${f2v(siteCtx.lwl)} m > HFL ${f2v(siteCtx.hfl)} m`,
          `LWL ≤ ${f2v(siteCtx.hfl)} m`,
          "Low Water Level cannot exceed High Flood Level. Lower LWL or raise HFL in Hydraulics & Scour.",
          ""
        ));
      }
      if (Pwork.river && siteCtx.hfl != null && siteCtx.deepestBed != null && siteCtx.hfl <= siteCtx.deepestBed + 1e-6) {
        r.checks.unshift(chk(
          "Hydraulics & Clearance",
          "Flood level ordering (HFL > Deepest Bed)",
          1.50,
          `HFL ${f2v(siteCtx.hfl)} m ≤ Bed ${f2v(siteCtx.deepestBed)} m`,
          `HFL > ${f2v(siteCtx.deepestBed)} m`,
          "High Flood Level must be strictly above deepest river bed.",
          ""
        ));
      }
    }
    if (siteCtx.isSurvey && Pwork.type !== "boxb") {
      if (Pwork.river && siteCtx.reqClearWaterway > 0) {
        const reqCW = siteCtx.reqClearWaterway;
        const provCW = siteCtx.clearWaterwayProvided != null ? siteCtx.clearWaterwayProvided : trueTotal;
        const uW = reqCW / Math.max(1, provCW);
        r.checks.push(chk(
          "Hydraulics & Clearance",
          "Clear linear waterway vs IRC:SP:13 requirement",
          uW,
          `${f1v(provCW)} m clear`,
          `≥ ${f1v(reqCW)} m`,
          `Total ${f1v(trueTotal)} m − ${siteCtx.inWaterPierCount || 0} in-water pier(s) (${f1v(siteCtx.pierObsWidth || 0)} m @ ${f2v(siteCtx.bPierEff || 1.5)} m, aligned with flow) = ${f1v(provCW)} m clear · ${siteCtx.waterwayBasis || "IRC:SP:13"} · HFL W=${siteCtx.wettedWidth ? f1v(siteCtx.wettedWidth) + " m" : "n/a"}, W_conv=${siteCtx.wConv ? f1v(siteCtx.wConv) + " m" : "n/a"}, Lacey 4.8√Q=${siteCtx.regimeWidth ? f1v(siteCtx.regimeWidth) + " m" : "n/a"}.`,
          ""
        ));
      }
      if (Pwork.river && siteCtx.areaObstructed > 0) {
        const uAff = siteCtx.afflux / 0.30;
        r.checks.push(chk(
          "Hydraulics & Clearance",
          "Afflux under bridge (Molesworth, IRC:SP:13)",
          uAff,
          `${f2v(siteCtx.afflux)} m (${siteCtx.affluxMode === "auto" ? "Auto" : "Manual"})`,
          "≤ 0.30 m",
          `A=${f0v(siteCtx.areaUnobstructed)} m², unobstructed opening a=${f0v(siteCtx.areaObstructed)} m² (A/a=${f2v(siteCtx.areaUnobstructed / siteCtx.areaObstructed)}), V=${f2v(siteCtx.vEff)} m/s, ${siteCtx.inWaterPierCount} in-water pier(s) deducting ${f1v(siteCtx.pierObsArea)} m².`,
          ""
        ));
      }
      if (Pwork.river && siteCtx.wettedArea > 0 && siteCtx.qEff > 0) {
        const vImp = siteCtx.vEff;
        const bedScour = (siteCtx.pierScourRL != null && siteCtx.deepestBed != null) ? +(siteCtx.deepestBed - siteCtx.pierScourRL).toFixed(2) : null;
        if (vImp < 0.8 || vImp > 6.0 || (siteCtx.scourModeEff === "auto" && bedScour != null && bedScour < 1.0 && siteCtx.yMax > 3.0)) {
          const uCont = vImp > 6.0 ? clamp(vImp / 6.0, 0.96, 1.35) : (vImp < 0.8 ? clamp(0.8 / Math.max(0.15, vImp) * 0.92, 0.88, 1.12) : 0.90);
          r.checks.push(chk(
            "Hydraulics & Clearance",
            "Flood hydraulics continuity (Q = A × V) & scour sanity",
            +uCont.toFixed(3),
            `V=${f2v(vImp)} m/s, A=${f0v(siteCtx.wettedArea)} m²`,
            "0.8 ≤ V ≤ 6.0 m/s",
            `At HFL ${f2v(siteCtx.hfl)} m, wetted area A = ${f0v(siteCtx.wettedArea)} m² gives V = Q/A = ${f2v(vImp)} m/s (max depth ${f2v(siteCtx.yMax)} m, bed scour ${bedScour != null ? f2v(bedScour) + " m" : "n/a"}).`,
            `Q = ${f0v(siteCtx.qEff)} m³/s, Wetted A = ${f0v(siteCtx.wettedArea)} m² → V = Q / A = ${f2v(vImp)} m/s. Switch Hydraulics basis to 'From Velocity V & HFL' or verify Q.`
          ));
        }
      }
    }

    if (skewDeg > 0) {
      const uSk = skewDeg <= 15 ? 0.65 * (skewDeg / 15) : (skewDeg <= 20 ? 0.96 : Math.min(1.15, 0.98 + (skewDeg - 20) * 0.008));
      r.checks.push(chk(
        "Superstructure",
        "Skew angle & channel-aligned support geometry (IRC:6 / IRC:112)",
        uSk,
        `${f1v(skewDeg)}° (W_skew = ${f2v(r.skewSupportWidth)} m)`,
        skewDeg > 20 ? "3D Grillage FEA (Stage 2) required > 20°" : "≤ 20° standard concept",
        `Piers & abutments aligned parallel to channel flow (${f1v(skewDeg)}° skew): support width W/cos(${f0v(skewDeg)}°) = ${f2v(r.skewSupportWidth)} m (×${f2v(1 / cosT)}), obtuse-corner shear ×${f2v(skewShearMul)}.${skewDeg > 20 ? " Orthogonal staggered intermediate diaphragms & Stage-2 Civil NX 3D grillage recommended." : ""}`,
        `θ = ${f1v(skewDeg)}°, cos(θ) = ${f2v(cosT)}, W_skew = ${f2v(r.P.W)} / ${f2v(cosT)} = ${f2v(r.skewSupportWidth)} m; obtuse shear factor = 1 + 0.18 sin(θ) = ${f2v(skewShearMul)}.`
      ));
    }

    // Exposure Condition vs Minimum Concrete Grade (IRC:112 Table 14.2 — uses isSteelBridge so steel long-spans skip hidden fckG!)
    const minG = _expMinGrade(Pwork.exposure, Pwork.type);
    const steelBr = isSteelBridge(Pwork);
    const minChosen = (Pwork.type === "susp") ? +Pwork.fckS : (steelBr ? Math.min(+Pwork.fckD, +Pwork.fckS) : Math.min(+Pwork.fckG, +Pwork.fckD, +Pwork.fckS));
    const uExp = minChosen >= minG ? minG / Math.max(minG, minChosen) * 0.85 : (minG / Math.max(15, minChosen)) * 1.05;
    const gradeDesc = Pwork.type === "susp"
      ? `Substructure/Tower M${Pwork.fckS} (${Pwork.steelGrade || "E350"} orthotropic steel deck).`
      : steelBr
        ? `Deck M${Pwork.fckD}, Substructure M${Pwork.fckS} (${Pwork.steelGrade || "E350"} structural steel).`
        : `Girder M${Pwork.fckG}, Deck M${Pwork.fckD}, Substructure M${Pwork.fckS}.`;
    r.checks.push(chk(
      "Superstructure",
      `Exposure (${String(Pwork.exposure || "moderate").replace("_", " ")}) vs min grade (IRC:112 Table 14.2)`,
      uExp,
      `Min used M${minChosen}`,
      `≥ M${minG}`,
      `${gradeDesc} Higher exposure protects against chloride/freeze-thaw corrosion.`,
      `IRC:112 Table 14.2 minimum grade for '${Pwork.exposure || "moderate"}' exposure = M${minG}; minimum selected concrete grade = M${minChosen}.`
    ));

    // Borehole & Buoyancy screening + Full Stage-1 Foundation Check Sync
    const effSoil = computeBoreholeSoil(Pwork);

    _recalcTotalsAndFounding(r, Pwork, R0, A0, siteCtx);

    // [1.3, 1.4, 1.7, 1.8, 1.9] Sync Pier & Abutment Foundation Checks with Real Physics AFTER final founding depths & BOQ sync!
    const _replaceOrPushCheck = (grpMatch, labelRx, newChk) => {
      if (!newChk || !Array.isArray(r.checks)) return;
      const idx = r.checks.findIndex(c => c.group === grpMatch && labelRx.test(c.label || ""));
      if (idx >= 0) r.checks[idx] = newChk;
      else r.checks.push(newChk);
    };

    // (A) Pier Foundation Checks (Piles: Pmax/QaEff, Uplift, Lateral, Cap IRC:112; Open: Flexure/Shear/Punching; Multi-unit reporting)
    if (r.pier && r.pier.fnd && Pwork.type !== "boxb") {
      const fP = r.pier.fnd;
      if (fP.kind === "pile" && fP.groupPhys) {
        const gp = fP.groupPhys;
        const nUP = Math.max(1, Math.round(fP.nUnits || 1));
        const totPiles = fP.n * nUP;
        _replaceOrPushCheck("Pier foundation", /^Pile capacity per pile/i, chk(
          "Pier foundation",
          "Pile capacity per pile (moment-distributed P_max & IS:2911 η)",
          gp.uAxial,
          `P_max = ${f0v(gp.Pmax)} kN (avg ${f0v(gp.Pavg)})`,
          `${f0v(gp.QaEff)} kN${gp.etaG < 0.995 ? ` (η=${f2v(gp.etaG)})` : ""}`,
          `${totPiles} bored piles${nUP > 1 ? ` (${nUP}×${fP.n})` : ""} Ø${f0v(fP.Dp * 1000)} mm (${fP.ny}×${fP.nx}), ${f1v(fP.Le)} m embedded; P_i = N/n ± M_l·x/Σx² ± M_t·y/Σy² with IS:2911 group efficiency η = ${f2v(gp.etaG)}.`,
          `N = ${f0v(gp.N)} kN, M_l = ${f0v(gp.Ml)} kNm (+${f0v(gp.dPl)} kN), M_t = ${f0v(gp.Mt)} kNm (+${f0v(gp.dPt)} kN) → P_max = ${f0v(gp.Pmax)} kN vs Qa,eff = ${f0v(gp.Qa)} × ${f2v(gp.etaG)} = ${f0v(gp.QaEff)} kN.`,
          gp.uAxial > 1 ? "fail" : null
        ));
        _replaceOrPushCheck("Pier foundation", /Pile uplift \/ tension/i, chk(
          "Pier foundation",
          "Pile uplift / tension check (P_min, IS:2911)",
          gp.inTension ? gp.uTens : Math.max(0.15, 1 - clamp(gp.Pmin / Math.max(1, gp.Pavg), 0, 0.85)),
          gp.inTension ? `Tension ${f0v(Math.abs(gp.Pmin))} kN` : `Comp. ${f0v(gp.Pmin)} kN`,
          gp.inTension ? `≤ ${f0v(gp.Qtens)} kN uplift` : "≥ 0 kN (no uplift)",
          gp.inTension
            ? `Outer pile experiences net uplift under seismic/overturning moment; checked against 70% skin-friction tension capacity + submerged weight (Q_tens = ${f0v(gp.Qtens)} kN).`
            : "All piles remain in net compression under governing moment combination.",
          `P_min = N_min/n − ΔP_l − ΔP_t = ${f0v(gp.Pmin)} kN; Q_tens = ${f0v(gp.Qtens)} kN.`,
          gp.inTension ? (gp.uTens > 1 ? "fail" : "warn") : "ok"
        ));
        _replaceOrPushCheck("Pier foundation", /Pile lateral load capacity/i, chk(
          "Pier foundation",
          "Pile lateral load capacity per pile (IS:2911 / IRC:78)",
          gp.uLat,
          `${f0v(gp.Hpile)} kN / pile`,
          `≤ ${f0v(gp.Hallow)} kN / pile`,
          `Total pier lateral shear H = ${f0v(gp.Htot)} kN shared across ${fP.n} piles (fixed-head fixity z_f = ${f1v(gp.zf)} m, L_eq = ${f1v(gp.Leq)} m).`,
          `Governing minimum of IS:2911 deflection limit, Broms soil lateral capacity, and RC pile shaft bending capacity = ${f0v(gp.Hallow)} kN/pile.`
        ));
        _replaceOrPushCheck("Pier foundation", /Pile cap flexure, shear/i, chk(
          "Pier foundation",
          "Pile cap flexure, shear & punching (IRC:112)",
          gp.uCapMax,
          `M_u=${f0v(gp.MuCap)} kNm/m · V_u=${f0v(gp.VuCap)} kN/m · v_Ed=${f2v(Math.max(gp.vEdCol, gp.vEdPile))} MPa`,
          `V_Rd=${f0v(gp.VrdCap)} kN/m · v_Rd=${f2v(gp.vRdCol)} MPa (tc=${f2v(fP.tc)}m)`,
          `IRC:112 pile cap structural verification: flexure (Ast=${f0v(gp.AstCap)} mm²/m), one-way shear (β_v=${f2v(gp.betaV)}), and punching shear at 2d (β=${f2v(gp.betaEcc)}).`,
          `d = ${f0v(gp.dCapMm)} mm; u_flex=${f2v(gp.uCapFlex)}, u_shear=${f2v(gp.uCapShear)}, u_punch=${f2v(gp.uCapPun)}.`,
          gp.capOk ? null : "fail"
        ));
        // K-250: Explicit IRC:78 Pile Code Detailing Checks whenever violated (Spacing, Edge Overhang, Cap Depth >= 1.5D)
        if (!gp.spacingOk) {
          const minActS = Math.min(gp.nx > 1 ? gp.sx : 99, gp.ny > 1 ? gp.sy : 99);
          const uSp = gp.sMinReq / Math.max(0.1, minActS);
          _replaceOrPushCheck("Pier foundation", /Pile c\/c spacing \(IRC:78 Cl\. 709\.3\.3\)/i, chk(
            "Pier foundation",
            "Pile c/c spacing (IRC:78 Cl. 709.3.3)",
            +uSp.toFixed(3),
            `s_L=${gp.ny > 1 ? f2v(gp.sy) : "—"}m / s_T=${gp.nx > 1 ? f2v(gp.sx) : "—"}m (${f2v(minActS / gp.Dp)}D)`,
            `≥ ${f2v(gp.sMinReq)} m (${f1v(gp.sMinReq / gp.Dp)}D)`,
            `Minimum pile centre-to-centre spacing per IRC:78 Cl. 709.3.3 is 3.0D for friction/soil piles (2.5D for end-bearing rock piles). Increase pile cap dimensions or pitch.`,
            `Dp = ${f2v(gp.Dp)} m, grid = ${gp.ny}×${gp.nx}, cap = ${f2v(gp.Ly)}×${f2v(gp.Lx)} m.`,
            "fail"
          ));
        }
        if (!gp.ovhOk) {
          const minOvhMm = Math.round(Math.min(gp.ovhX, gp.ovhY) * 1000);
          const uOvh = 150 / Math.max(10, minOvhMm);
          _replaceOrPushCheck("Pier foundation", /Pile cap edge overhang \(IRC:78 Cl\. 709\.5\.1\)/i, chk(
            "Pier foundation",
            "Pile cap edge overhang (IRC:78 Cl. 709.5.1)",
            +uOvh.toFixed(3),
            `ovh_L=${Math.round(gp.ovhY * 1000)} mm / ovh_T=${Math.round(gp.ovhX * 1000)} mm`,
            "≥ 150 mm clear beyond outer pile face",
            `IRC:78 Cl. 709.5.1 requires minimum 150 mm concrete projection beyond the outer face of outer piles (edge distance ≥ 0.5D + 150 mm = ${f2v(gp.edgeCodeReq)} m).`,
            `Provided edge distances: e_L = ${f2v(gp.edgeY)} m, e_T = ${f2v(gp.edgeX)} m vs D/2 = ${f2v(0.5 * gp.Dp)} m.`,
            "fail"
          ));
        }
        if (!gp.tcCodeOk) {
          const uTc = gp.tcMinReq / Math.max(0.2, gp.tc);
          _replaceOrPushCheck("Pier foundation", /Pile cap minimum thickness \(IRC:78 Cl\. 709\.5\.4\)/i, chk(
            "Pier foundation",
            "Pile cap minimum thickness (IRC:78 Cl. 709.5.4)",
            +uTc.toFixed(3),
            `t_c = ${f2v(gp.tc)} m (${f2v(gp.tc / gp.Dp)}D)`,
            `≥ ${f2v(gp.tcMinReq)} m (max(1.5 m, 1.5D))`,
            `IRC:78 Cl. 709.5.4 requires pile cap thickness ≥ 1.5 × pile diameter (min 1.50 m) for rigid load transfer & 75 mm embedment.`,
            `Dp = ${f2v(gp.Dp)} m → min t_c = ${f2v(gp.tcMinReq)} m.`,
            "fail"
          ));
        }
      } else if (fP.kind === "open" && fP.structChk) {
        const scO = fP.structChk;
        _replaceOrPushCheck("Pier foundation", /^Bearing pressure, max edge/i, chk(
          "Pier foundation",
          "Bearing pressure, max edge",
          fP.qmax / Math.max(1, 1.25 * fP.sbc),
          f0v(fP.qmax) + " kPa",
          f0v(1.25 * fP.sbc) + " kPa",
          `Open footing ${f2v(fP.B)} × ${f2v(fP.Lt)} m, ${f2v(fP.tf)} m thick. 25 % increase for seismic and wind (IRC:78).`,
          `SBC = ${f0v(fP.sbc)} kPa. q_max = ${f0v(fP.qmax)} kPa, q_min = ${f0v(fP.qmin || 0)} kPa.`
        ));
        _replaceOrPushCheck("Pier foundation", /Open footing: flexure/i, chk(
          "Pier foundation",
          "Open footing: flexure & minimum steel (IRC:112)",
          scO.uFlex,
          `M_u = ${f0v(scO.Mu)} kNm/m (${scO.bars.text})`,
          `Ast ≥ ${f0v(scO.Ast)} mm²/m`,
          `Favorable self-weight factored at 1.0 (IRC:6 Table B.2). Bottom ${scO.bars.text}, top/dist ${scO.barsT.text}.`,
          `d = ${f0v(scO.d)} mm, projection = ${f2v(scO.proj)} m.`
        ));
        _replaceOrPushCheck("Pier foundation", /Open footing: one-way shear/i, chk(
          "Pier foundation",
          "Open footing: one-way shear at d (IRC:112 cl. 10.3.2)",
          scO.uShear,
          `${f0v(scO.Vu)} kN/m`,
          `≤ ${f0v(scO.Vrd)} kN/m`,
          "One-way concrete shear without links at distance d from column/wall face.",
          `d = ${f0v(scO.d)} mm, τ_c = ${f2v(scO.vc)} MPa.`
        ));
        _replaceOrPushCheck("Pier foundation", /Open footing: punching shear/i, chk(
          "Pier foundation",
          "Open footing: punching shear at 2d (IRC:112 cl. 10.4)",
          scO.uPun,
          `${f2v(scO.vPun)} MPa`,
          `≤ ${f2v(scO.vRun)} MPa`,
          `Rounded control perimeter u_1 = ${f1v(scO.u1)} m at 2d with IRC:112 eccentricity factor β = ${f2v(scO.betaPun)} (includes single-column local check).`,
          `v_Ed = ${f2v(scO.vPun)} MPa vs v_Rd,c = ${f2v(scO.vRun)} MPa.`
        ));
      } else if (fP.kind === "well") {
        _replaceOrPushCheck("Pier foundation", /^Bearing pressure at the well base/i, chk(
          "Pier foundation",
          "Bearing pressure at the well base",
          fP.qmax / Math.max(1, fP.allow || (1.25 * fP.sbc)),
          f0v(fP.qmax) + " kPa",
          f0v(fP.allow || (1.25 * fP.sbc)) + " kPa",
          `${fP.nW} circular well${fP.nW > 1 ? "s" : ""}, Ø${f1v(fP.D)} m, founded ${f1v(fP.Df)} m below bed (grip ${f1v(fP.de)} m). Gross allowable = 1.25×(SBC + γ'·d_e) capped by IS:6403.`,
          `q_max = ${f0v(fP.qmax)} kPa, q_min = ${f0v(fP.qmin)} kPa, q_allow = ${f0v(fP.allow)} kPa.`
        ));
        _replaceOrPushCheck("Pier foundation", /^Well grip length below scour/i, chk(
          "Pier foundation",
          "Well grip length below scour (IRC:78 cl. 705.2)",
          fP.de <= 0 ? 2.5 : (fP.grip / Math.max(0.1, fP.de)),
          `${f1v(fP.de)} m`,
          `≥ ${f1v(fP.grip)} m`,
          `Safe non-negative embedment d_e = max(0, D_f − scour) = ${f1v(fP.de)} m checked against IRC:78 minimum grip ${f1v(fP.grip)} m.`,
          `D_f = ${f1v(fP.Df)} m, scour = ${f1v(fP.scour)} m, net (K_p − K_a) lateral FS = ${f2v(fP.latFS)}.`
        ));
      }
    }

    // (B) Abutment Checks (Open/Raft real abutStab + real Df/submerged IS:6403 + Open Struct; Piled Abutment full group/uplift/lateral/cap checks!)
    if (r.ab && r.ab.f && Pwork.type !== "boxb") {
      const fA = r.ab.f;
      const riverAwareAbChk = Pwork.abutRiverAware !== false;
      const abSlsChk = (siteCtx.supportLevels && siteCtx.supportLevels.length >= 2)
        ? [siteCtx.supportLevels[0], siteCtx.supportLevels[siteCtx.supportLevels.length - 1]]
        : [];
      const anyAbInRiver = !riverAwareAbChk || !abSlsChk.length || abSlsChk.some(s => !s.abut_outside_river);
      const govDfAb = abSlsChk.length
        ? Math.max(0.6, Math.min(...abSlsChk.map(s => (Number.isFinite(s.eff_df_m) && s.eff_df_m > 0.2 ? s.eff_df_m : (fA.Df || 2.0)))))
        : (fA.Df || ((fA.tf || 1.2) + 0.8));
      const abSubmerged = Boolean((Pwork.river && anyAbInRiver) || (effSoil.gwtDepth != null && effSoil.gwtDepth < govDfAb));
      const floodHNow = (siteCtx.floodH_eff != null && Number.isFinite(+siteCtx.floodH_eff)) ? +siteCtx.floodH_eff : 2.5;

      // K-251: Per-Pier Independent Support Checks Map (P1..Pn)
      r.pierSupportChecks = {};
      if (Array.isArray(r.piers) && r.piers.length > 0) {
        r.piers.forEach((pObj, pIdx) => {
          const pName = "P" + (pIdx + 1);
          const bP = (pObj && pObj.best) || {};
          const fPier = (pObj && pObj.fnd) || null;
          let pmU = 0;
          if (bP.found) {
            const rs = [];
            if (bP.found.r1 > 0 && bP.cM1 >= 0) rs.push(bP.cM1 / bP.found.r1);
            if (bP.found.r2 > 0 && bP.cM2 >= 0) rs.push(bP.cM2 / bP.found.r2);
            if (bP.found.r3 > 0 && bP.cM3 >= 0) rs.push(bP.cM3 / bP.found.r3);
            if (bP.found.r3 > 0 && bP.cM4 >= 0) rs.push(bP.cM4 / bP.found.r3);
            if (rs.length) pmU = Math.max(...rs);
          } else if (bP.cM1 > 0) {
            pmU = 1.4;
          }
          let fU = 0;
          let govLbl = "";
          if (fPier) {
            if (fPier.kind === "pile" && fPier.groupPhys) {
              const gp = fPier.groupPhys;
              fU = Math.max(gp.uAxial || 0, gp.uLat || 0, gp.uCapMax || 0, gp.inTension ? (gp.uTens || 0) : 0);
              if (gp.spacingOk === false || gp.ovhOk === false || gp.tcCodeOk === false) { fU = Math.max(fU, 1.15); govLbl = "IRC:78 Cl. 709 pile detailing"; }
            } else if (fPier.kind === "open" || fPier.kind === "raft") {
              const allowP = 1.25 * (fPier.sbc || 200);
              const uBear = (fPier.qmax || 0) / Math.max(1, allowP);
              const scO = fPier.structChk || fPier;
              const uSt = Math.max(scO.uFlex || 0, scO.uShear || 0, scO.uPun || 0);
              fU = Math.max(uBear, uSt);
            } else if (fPier.kind === "well") {
              fU = Math.max((fPier.qmax || 0) / Math.max(1, fPier.allow || 1.25 * (fPier.sbc || 200)), 2.0 / Math.max(0.05, fPier.latFS || 2.0), (fPier.grip || 2) / Math.max(0.1, fPier.de || 2));
            } else {
              fU = fPier.util || 0.5;
            }
            if (fPier.ok === false && fU <= 1.0) fU = 1.08;
          }
          const maxU = Math.max(pmU, fU);
          if (!govLbl) govLbl = pmU >= fU ? `Pier P-M (${Math.round(pmU * 100)}%)` : `${pName} Foundation (${Math.round(fU * 100)}%)`;
          r.pierSupportChecks[pName] = {
            name: pName,
            ptype: (pObj && pObj.ptype) || Pwork.pier || "multi",
            nCol: (pObj && pObj.nCol) || 1,
            d: bP.d || null,
            fndKind: fPier ? fPier.kind : null,
            pmUtil: +pmU.toFixed(3),
            fndUtil: +fU.toFixed(3),
            util: +maxU.toFixed(3),
            status: maxU > 1.001 ? "fail" : maxU > 0.90 ? "warn" : "ok",
            ok: maxU <= 1.001,
            govLabel: govLbl,
            hasOverride: Boolean(pObj && pObj._hasOverride),
          };
        });
      }

      // HYD-12 + K-251: Independent A1 & A2 stability/scour evaluation using EACH abutment's own r.abL / r.abR & overrides!
      r.abSupportChecks = {};
      abSlsChk.forEach((slSide, sIdx) => {
        const keyS = sIdx === 0 ? "A1" : "A2";
        const abSideObj = (sIdx === 0 ? r.abL : r.abR) || r.ab;
        const fSide = (abSideObj && abSideObj.f) || fA;
        const ovSide = (Pwork.abutOverrides && Pwork.abutOverrides[keyS]) || {};
        const outRiv = Boolean(riverAwareAbChk && slSide.abut_outside_river);
        const dfSide = (Number.isFinite(slSide.eff_df_m) && slSide.eff_df_m > 0.2) ? slSide.eff_df_m : (fSide.Df || 2.0);
        const subSide = Boolean((Pwork.river && !outRiv) || (effSoil.gwtDepth != null && effSoil.gwtDepth < dfSide));
        const scSide = (Pwork.river && !outRiv && slSide.scour_rl_m != null) ? Math.max(0, +(slSide.gl_m - slSide.scour_rl_m).toFixed(2)) : 0;
        const pSide = Object.assign({}, Pwork, ovSide, {
          _abutSubmerged: subSide,
          floodH: (Pwork.river && !outRiv && siteCtx.hfl != null) ? Math.max(0.5, siteCtx.hfl - slSide.gl_m) : (subSide ? floodHNow : 0),
        });
        const stSide = (fSide.kind === "open" || fSide.kind === "raft") ? window.abutStab(pSide, r.S, abSideObj, fSide) : (fSide.abStab || fSide.stab || null);
        const allowSt = fSide.kind === "raft" ? 1.25 * (fSide.sbc || 200) : (fSide.sbc || 200);
        let uSide = fSide.util || 0.5;
        if (stSide && (fSide.kind === "open" || fSide.kind === "raft")) {
          uSide = Math.max(
            2.0 / Math.max(0.05, stSide.fsOT || 2.0),
            1.5 / Math.max(0.05, stSide.fsSlide || 1.5),
            (stSide.qmax_st || 0) / Math.max(1, allowSt),
            (stSide.qmax_seis || 0) / Math.max(1, 1.25 * (fSide.sbc || 200))
          );
        } else if (fSide.kind === "pile" && fSide.groupPhys) {
          uSide = Math.max(fSide.groupPhys.uAxial || 0, fSide.groupPhys.uLat || 0, fSide.groupPhys.uCapMax || 0);
          if (fSide.groupPhys.spacingOk === false || fSide.groupPhys.ovhOk === false || fSide.groupPhys.tcCodeOk === false) uSide = Math.max(uSide, 1.15);
        } else if (fSide.kind === "well") {
          uSide = Math.max((fSide.qmax || 0) / Math.max(1, fSide.allow || 1.25 * (fSide.sbc || 200)), 2.0 / Math.max(0.05, fSide.latFS || 2.0), (fSide.grip || 2) / Math.max(0.1, fSide.de || 2));
        }
        r.abSupportChecks[keyS] = {
          name: keyS,
          abutType: abSideObj.abutType || ovSide.abutType || Pwork.abutType || "wall",
          fndKind: fSide.kind,
          outsideRiver: outRiv,
          submerged: subSide,
          df_m: +dfSide.toFixed(2),
          scourBelowGL: scSide,
          fsOT: stSide ? +stSide.fsOT.toFixed(2) : null,
          fsSlide: stSide ? +stSide.fsSlide.toFixed(2) : null,
          fsOTSeis: stSide && stSide.seis ? +stSide.seis.fsOT2.toFixed(2) : null,
          fsSlideSeis: stSide && stSide.seis ? +stSide.seis.fsSlide2.toFixed(2) : null,
          qmax: stSide ? +stSide.qmax_st.toFixed(1) : (fSide.qmax || null),
          qmin: stSide ? +stSide.qmin_st.toFixed(1) : (fSide.qmin || null),
          qmaxSeis: stSide ? +stSide.qmax_seis.toFixed(1) : null,
          Pmax: fSide.groupPhys ? fSide.groupPhys.Pmax : (fSide.Pmax || null),
          QaEff: fSide.groupPhys ? fSide.groupPhys.QaEff : (fSide.QaEff || fSide.Qa || null),
          Hpile: fSide.groupPhys ? fSide.groupPhys.Hpile : null,
          Hallow: fSide.groupPhys ? fSide.groupPhys.Hallow : null,
          capOk: fSide.groupPhys ? fSide.groupPhys.capOk : true,
          stab: stSide,
          groupPhys: fSide.groupPhys || null,
          sbc: fSide.sbc || effSoil.sbc || null,
          util: +uSide.toFixed(3),
          status: uSide > 1.001 ? "fail" : uSide > 0.90 ? "warn" : "ok",
          ok: uSide <= 1.0 + 1e-6,
          hasOverride: Boolean(abSideObj._hasOverride),
        };
      });

      if (fA.kind === "open" || fA.kind === "raft") {
        const Pst = Object.assign({}, Pwork, { _abutSubmerged: abSubmerged, floodH: abSubmerged ? floodHNow : 0 });
        const st = window.abutStab(Pst, r.S, r.ab, fA);
        fA.qmax = +st.qmax_st.toFixed(1);
        fA.qmin = +st.qmin_st.toFixed(1);
        fA.qmaxSeis = +st.qmax_seis.toFixed(1);
        fA.stab = st;
        const slideNote = st.Rcoh > 0
          ? `Base μ = ${f2v(st.mu)} (φ=${f0v(st.phiBase)}°) + cohesive adhesion c_a = ${f1v(st.ca)} kPa (R_coh = ${f0v(st.Rcoh)} kN).`
          : `Base friction μ = min(0.50, tan ${f0v(st.phiBase)}°) = ${f2v(st.mu)} between footing and soil.`;

        _replaceOrPushCheck("Abutment", /^Overturning, dead load/i, chk(
          "Abutment",
          "Overturning, dead load (IRC:78, FS ≥ 2.0)",
          2.0 / Math.max(0.05, st.fsOT),
          f2v(st.fsOT),
          "≥ 2.0",
          `Earth pressure Ka = ${f2v(st.Ka)} (φ_bf=${f0v(st.phiBf)}°, γ=${f1v(st.gs)} kN/m³${st.isSub ? " submerged" : ""}) on H_s = ${f1v(st.Hs)} m (t_f = ${f2v(fA.tf)} m) with 1.2 m surcharge.${Pwork.abutType === "spill" ? " Spill-through open abutment reduces active thrust (0.62×)." : ""}`,
          `Full width W_b = ${f2v(st.Wb)} m: M_r = ${f0v(st.Mr)} kNm, M_o = ${f0v(st.Mo)} kNm about the toe.`
        ));
        _replaceOrPushCheck("Abutment", /^Sliding, dead load/i, chk(
          "Abutment",
          "Sliding, dead load (IRC:78, FS ≥ 1.5)",
          1.5 / Math.max(0.05, st.fsSlide),
          f2v(st.fsSlide),
          "≥ 1.5",
          slideNote,
          `Full width W_b = ${f2v(st.Wb)} m: H = ${f0v(st.Ho)} kN, N = ${f0v(st.N)} kN, R_slide = ${f0v(st.Rslide)} kN.`
        ));
        _replaceOrPushCheck("Abutment", /^Resultant within middle third/i, chk(
          "Abutment",
          "Resultant within middle third (e ≤ B/6)",
          Math.abs(st.e) / Math.max(0.1, fA.B / 6),
          f2v(Math.abs(st.e)) + " m",
          "≤ " + f2v(fA.B / 6) + " m",
          "No tension under the footing under dead load plus earth pressure.",
          `e = B/2 − (M_r − M_o)/N = ${f2v(st.e)} m; q_max = ${f0v(st.qmax_st)} kPa, q_min = ${f0v(st.qmin_st)} kPa.`
        ));
        const se = st.seis;
        _replaceOrPushCheck("Abutment", /^Overturning, seismic case/i, chk(
          "Abutment",
          "Overturning, seismic case (IRC:78, FS ≥ 1.5)",
          1.5 / Math.max(0.05, se.fsOT2),
          f2v(se.fsOT2),
          "≥ 1.5",
          `Zone ${Pwork.zone}, Ah = ${f2v(se.Ah)}, Av = ${f2v(se.Av)}. Mononobe–Okabe Kae = ${f2v(se.Kae)} (φ_bf=${f0v(st.phiBf)}°) + abutment, backfill & deck inertia.`,
          `Full width W_b = ${f2v(st.Wb)} m: M_r = ${f0v(se.Mr2)} kNm (weights × (1−Av)); M_o = ${f0v(se.Mo2)} kNm about the toe.`
        ));
        _replaceOrPushCheck("Abutment", /^Sliding, seismic case/i, chk(
          "Abutment",
          "Sliding, seismic case (IRC:78, FS ≥ 1.25)",
          1.25 / Math.max(0.05, se.fsSlide2),
          f2v(se.fsSlide2),
          "≥ 1.25",
          slideNote + " Passive resistance ignored.",
          `Full width W_b = ${f2v(st.Wb)} m: H = ${f0v(se.Hs2)} kN, N = ${f0v(se.N2)} kN, R_slide = ${f0v(se.Rslide2)} kN.`
        ));
        _replaceOrPushCheck("Abutment", /^Resultant within the middle two-thirds/i, chk(
          "Abutment",
          "Resultant within the middle two-thirds, seismic case (e ≤ B/3)",
          Math.abs(se.e2) / Math.max(0.1, fA.B / 3),
          f2v(Math.abs(se.e2)) + " m",
          "≤ " + f2v(fA.B / 3) + " m",
          "Seismic case allows resultant within middle two-thirds of base.",
          `e_seis = ${f2v(se.e2)} m; q_max,seis = ${f0v(st.qmax_seis)} kPa vs 1.25×SBC = ${f0v(1.25 * fA.sbc)} kPa.`
        ));

        // [1.7] IS:6403 bearingCapCheck using ACTUAL fA.Df (incl. afDf/afRlL/afRlR) and TRUE submerged flag!
        const abAllowStatic = fA.kind === "raft" ? 1.25 * fA.sbc : fA.sbc;
        const uEccStatic = st.qmax_st / Math.max(1, abAllowStatic);
        const uEccSeis = st.qmax_seis / Math.max(1, 1.25 * fA.sbc);
        const govQForBC = uEccSeis > uEccStatic ? st.qmax_seis : st.qmax_st;
        const govFacBC = uEccSeis > uEccStatic ? 1.25 : (fA.kind === "raft" ? 1.25 : 1.0);
        if (typeof bearingCapCheck === "function") {
          _replaceOrPushCheck(
            "Abutment",
            /Bearing pressure against the bearing capacity \(IS 6403\)/i,
            bearingCapCheck("Abutment", Pwork, govQForBC, Math.min(fA.B, fA.Lt || Pwork.W + 1), Math.max(fA.B, fA.Lt || Pwork.W + 1), govDfAb, "rect", abSubmerged, govFacBC, fA.kind === "raft" ? "raft" : "footing")
          );
        }
        _replaceOrPushCheck("Abutment", /^Bearing pressure$/i, chk(
          "Abutment",
          "Bearing pressure (eccentric q_max = N/BL·(1 + 6e/B))",
          Math.max(uEccStatic, uEccSeis),
          `Static ${f0v(st.qmax_st)} / Seis ${f0v(st.qmax_seis)} kPa`,
          `≤ ${f0v(abAllowStatic)} / ${f0v(1.25 * fA.sbc)} kPa`,
          `${fA.kind === "raft" ? "Raft" : "Open footing"} ${f2v(fA.B)} × ${f2v(fA.Lt)} × ${f2v(fA.tf)} m (Df = ${f2v(govDfAb)} m) under ${f1v(r.ab.H)} m abutment.`,
          `Static q_max = ${f0v(st.qmax_st)} kPa (q_min = ${f0v(st.qmin_st)} kPa, e = ${f2v(st.e)} m); Seismic q_max = ${f0v(st.qmax_seis)} kPa (e_seis = ${f2v(se.e2)} m).`
        ));
        if (fA.kind === "open" && fA.structChk) {
          const scOA = fA.structChk;
          _replaceOrPushCheck("Abutment", /Open footing: flexure/i, chk(
            "Abutment",
            "Open footing: flexure & minimum steel (IRC:112)",
            scOA.uFlex,
            `M_u = ${f0v(scOA.Mu)} kNm/m (${scOA.bars.text})`,
            `Ast ≥ ${f0v(scOA.Ast)} mm²/m`,
            `Heel/toe cantilever checked with favorable relieving pressure & self-weight factored at 1.0 (IRC:6 Table B.2).`,
            `d = ${f0v(scOA.d)} mm, governing arm = ${f2v(scOA.proj)} m.`
          ));
          _replaceOrPushCheck("Abutment", /Open footing: one-way shear/i, chk(
            "Abutment",
            "Open footing: one-way shear at d (IRC:112 cl. 10.3.2)",
            scOA.uShear,
            `${f0v(scOA.Vu)} kN/m`,
            `≤ ${f0v(scOA.Vrd)} kN/m`,
            "One-way concrete shear without links on toe/heel cantilever.",
            `d = ${f0v(scOA.d)} mm, τ_c = ${f2v(scOA.vc)} MPa.`
          ));
        }
      } else if (fA.kind === "pile" && fA.groupPhys) {
        // Re-sync abutment pile group physics if manual afRlL/afRlR changed Le/Qa during _recalcTotalsAndFounding
        const gpA = _evalPileGroupPhysics(Pwork, fA, {
          N: fA.groupPhys.N, Nmin: fA.groupPhys.Nmin, Ml: fA.groupPhys.Ml, Mt: 0,
          Hl: fA.groupPhys.Hl, Ht: 0, isSeis: fA.groupPhys.Hl > 0, isRiver: abSubmerged, isAbut: true,
          cB: r.ab.ts || 1.0, cL: (Pwork.W || 8.5) + 0.5, isCircCol: false, nCol: 1,
        });
        _replaceOrPushCheck("Abutment", /^Pile capacity per pile/i, chk(
          "Abutment",
          "Pile capacity per pile (moment-distributed P_max & IS:2911 η)",
          gpA.uAxial,
          `P_max = ${f0v(gpA.Pmax)} kN (avg ${f0v(gpA.Pavg)})`,
          `${f0v(gpA.QaEff)} kN${gpA.etaG < 0.995 ? ` (η=${f2v(gpA.etaG)})` : ""}`,
          `${fA.n} bored piles Ø${f0v(fA.Dp * 1000)} mm (${fA.ny}×${fA.nx}), ${f1v(fA.Le)} m embedded; includes abutment earth-pressure & seismic overturning moment.`,
          `N = ${f0v(gpA.N)} kN, M_l = ${f0v(gpA.Ml)} kNm (+${f0v(gpA.dPl)} kN/pile) → P_max = ${f0v(gpA.Pmax)} kN vs Qa,eff = ${f0v(gpA.QaEff)} kN.`,
          gpA.uAxial > 1 ? "fail" : null
        ));
        _replaceOrPushCheck("Abutment", /Pile uplift \/ tension/i, chk(
          "Abutment",
          "Pile uplift / tension check (P_min, IS:2911)",
          gpA.inTension ? gpA.uTens : Math.max(0.15, 1 - clamp(gpA.Pmin / Math.max(1, gpA.Pavg), 0, 0.85)),
          gpA.inTension ? `Tension ${f0v(Math.abs(gpA.Pmin))} kN` : `Comp. ${f0v(gpA.Pmin)} kN`,
          gpA.inTension ? `≤ ${f0v(gpA.Qtens)} kN uplift` : "≥ 0 kN (no uplift)",
          gpA.inTension
            ? `Heel/rear pile experiences tension under earth pressure + seismic overturning; checked against uplift friction Q_tens = ${f0v(gpA.Qtens)} kN.`
            : "All abutment piles remain in compression under earth thrust & seismic overturning.",
          `P_min = ${f0v(gpA.Pmin)} kN; Q_tens = ${f0v(gpA.Qtens)} kN.`,
          gpA.inTension ? (gpA.uTens > 1 ? "fail" : "warn") : "ok"
        ));
        _replaceOrPushCheck("Abutment", /Pile lateral load capacity/i, chk(
          "Abutment",
          "Pile lateral earth-thrust & seismic shear (IS:2911 / IRC:78)",
          gpA.uLat,
          `${f0v(gpA.Hpile)} kN / pile`,
          `≤ ${f0v(gpA.Hallow)} kN / pile`,
          `Total abutment lateral thrust H = ${f0v(gpA.Htot)} kN (earth pressure + surcharge + seismic) across ${fA.n} piles (z_f = ${f1v(gpA.zf)} m).`,
          `Lateral capacity = min(deflection, Broms soil, pile bending) = ${f0v(gpA.Hallow)} kN/pile.`
        ));
        _replaceOrPushCheck("Abutment", /Pile cap flexure, shear/i, chk(
          "Abutment",
          "Pile cap flexure, shear & punching (IRC:112)",
          gpA.uCapMax,
          `M_u=${f0v(gpA.MuCap)} kNm/m · V_u=${f0v(gpA.VuCap)} kN/m · v_Ed=${f2v(Math.max(gpA.vEdCol, gpA.vEdPile))} MPa`,
          `V_Rd=${f0v(gpA.VrdCap)} kN/m · v_Rd=${f2v(gpA.vRdCol)} MPa (tc=${f2v(fA.tc)}m)`,
          `IRC:112 abutment pile cap flexure, one-way shear (β_v=${f2v(gpA.betaV)}) & punching shear (β=${f2v(gpA.betaEcc)}).`,
          `d = ${f0v(gpA.dCapMm)} mm; u_flex=${f2v(gpA.uCapFlex)}, u_shear=${f2v(gpA.uCapShear)}, u_punch=${f2v(gpA.uCapPun)}.`,
          gpA.capOk ? null : "fail"
        ));
        // K-250: Explicit IRC:78 Abutment Pile Code Detailing Checks whenever violated
        if (!gpA.spacingOk) {
          const minActSA = Math.min(gpA.nx > 1 ? gpA.sx : 99, gpA.ny > 1 ? gpA.sy : 99);
          const uSpA = gpA.sMinReq / Math.max(0.1, minActSA);
          _replaceOrPushCheck("Abutment", /Pile c\/c spacing \(IRC:78 Cl\. 709\.3\.3\)/i, chk(
            "Abutment",
            "Pile c/c spacing (IRC:78 Cl. 709.3.3)",
            +uSpA.toFixed(3),
            `s_L=${gpA.ny > 1 ? f2v(gpA.sy) : "—"}m / s_T=${gpA.nx > 1 ? f2v(gpA.sx) : "—"}m (${f2v(minActSA / gpA.Dp)}D)`,
            `≥ ${f2v(gpA.sMinReq)} m (${f1v(gpA.sMinReq / gpA.Dp)}D)`,
            `IRC:78 Cl. 709.3.3 requires ≥ 3.0D pile c/c spacing in soil (2.5D in rock). Widen abutment pile cap or increase pitch.`,
            `Dp = ${f2v(gpA.Dp)} m, grid = ${gpA.ny}×${gpA.nx}, cap = ${f2v(gpA.Ly)}×${f2v(gpA.Lx)} m.`,
            "fail"
          ));
        }
        if (!gpA.ovhOk) {
          const minOvhMmA = Math.round(Math.min(gpA.ovhX, gpA.ovhY) * 1000);
          const uOvhA = 150 / Math.max(10, minOvhMmA);
          _replaceOrPushCheck("Abutment", /Pile cap edge overhang \(IRC:78 Cl\. 709\.5\.1\)/i, chk(
            "Abutment",
            "Pile cap edge overhang (IRC:78 Cl. 709.5.1)",
            +uOvhA.toFixed(3),
            `ovh_L=${Math.round(gpA.ovhY * 1000)} mm / ovh_T=${Math.round(gpA.ovhX * 1000)} mm`,
            "≥ 150 mm clear beyond outer pile face",
            `IRC:78 Cl. 709.5.1 requires ≥ 150 mm clear concrete projection beyond outer pile faces (edge ≥ ${f2v(gpA.edgeCodeReq)} m).`,
            `Provided edge distances: e_L = ${f2v(gpA.edgeY)} m, e_T = ${f2v(gpA.edgeX)} m vs D/2 = ${f2v(0.5 * gpA.Dp)} m.`,
            "fail"
          ));
        }
        if (!gpA.tcCodeOk) {
          const uTcA = gpA.tcMinReq / Math.max(0.2, gpA.tc);
          _replaceOrPushCheck("Abutment", /Pile cap minimum thickness \(IRC:78 Cl\. 709\.5\.4\)/i, chk(
            "Abutment",
            "Pile cap minimum thickness (IRC:78 Cl. 709.5.4)",
            +uTcA.toFixed(3),
            `t_c = ${f2v(gpA.tc)} m (${f2v(gpA.tc / gpA.Dp)}D)`,
            `≥ ${f2v(gpA.tcMinReq)} m (max(1.5 m, 1.5D))`,
            `IRC:78 Cl. 709.5.4 requires abutment pile cap thickness ≥ max(1.5 m, 1.5D) for punching shear & 75 mm embedment.`,
            `Dp = ${f2v(gpA.Dp)} m → min t_c = ${f2v(gpA.tcMinReq)} m.`,
            "fail"
          ));
        }
      } else if (fA.kind === "well") {
        _replaceOrPushCheck("Abutment", /^Bearing pressure at the well base/i, chk(
          "Abutment",
          "Bearing pressure at the well base",
          fA.qmax / Math.max(1, fA.allow || (1.25 * fA.sbc)),
          f0v(fA.qmax) + " kPa",
          f0v(fA.allow || (1.25 * fA.sbc)) + " kPa",
          `${fA.nW} circular well${fA.nW > 1 ? "s" : ""}, Ø${f1v(fA.D)} m, founded ${f1v(fA.Df)} m below bed (grip ${f1v(fA.de)} m). Gross allowable = 1.25×(SBC + γ'·d_e) capped by IS:6403.`,
          `q_max = ${f0v(fA.qmax)} kPa, q_min = ${f0v(fA.qmin)} kPa, q_allow = ${f0v(fA.allow)} kPa.`
        ));
        _replaceOrPushCheck("Abutment", /^Well grip length below scour/i, chk(
          "Abutment",
          "Well grip length below scour (IRC:78 cl. 705.2)",
          fA.de <= 0 ? 2.5 : (fA.grip / Math.max(0.1, fA.de)),
          `${f1v(fA.de)} m`,
          `≥ ${f1v(fA.grip)} m`,
          `Safe non-negative embedment d_e = max(0, D_f − scour) = ${f1v(fA.de)} m checked against IRC:78 minimum grip ${f1v(fA.grip)} m.`,
          `D_f = ${f1v(fA.Df)} m, scour = ${f1v(fA.scour)} m, net (K_p − K_a) lateral FS = ${f2v(fA.latFS)}.`
        ));
      }
    }

    // [1.6] REAL Submerged Buoyancy, Reduced Bearing & Submerged Sliding Check (NEVER divide by 1.1*sbc!)
    if (Pwork.river || (effSoil.gwtDepth != null && effSoil.gwtDepth < 4.5)) {
      const openFnds = [];
      const fPsub = r.pier ? r.pier.fnd : null;
      const fAsub = r.ab ? r.ab.f : null;
      const gwtNow = effSoil.gwtDepth != null ? +effSoil.gwtDepth : (Pwork.river ? 0.0 : 6.0);
      const riverAwareSub = Pwork.abutRiverAware !== false;
      const abSlsSub = (siteCtx.supportLevels && siteCtx.supportLevels.length >= 2)
        ? [siteCtx.supportLevels[0], siteCtx.supportLevels[siteCtx.supportLevels.length - 1]]
        : [];
      const anyAbInWaterSub = !riverAwareSub || !abSlsSub.length || abSlsSub.some(s => !s.abut_outside_river);

      if (fPsub && (fPsub.kind === "open" || fPsub.kind === "raft") && (Pwork.river || gwtNow < (fPsub.Df || 2.5))) {
        const bP = r.pier.best;
        const hLatP = Math.max(bP.Fbr || 0, (bP.Ah || 0) * ((r.pier.RD || 0) + 0.2 * (r.pier.RLL || 0) + (bP.Wp || 0)), bP.Fwc || 0) / Math.max(1, fPsub.nUnits || 1);
        openFnds.push({ tag: "Pier", f: fPsub, Wdry: fPsub.N || r.pier.Nunit || 2000, Hlat: hLatP, isRiverLoc: Boolean(Pwork.river) });
      }
      if (fAsub && (fAsub.kind === "open" || fAsub.kind === "raft") && ((Pwork.river && anyAbInWaterSub) || gwtNow < (fAsub.Df || 2.5))) {
        const stAbSub = fAsub.stab || window.abutStab(Pwork, r.S, r.ab, fAsub);
        openFnds.push({ tag: "Abutment", f: fAsub, Wdry: stAbSub.N || r.ab.Nab || 2000, Hlat: stAbSub.Ho || 500, isRiverLoc: Boolean(Pwork.river && anyAbInWaterSub) });
      }
      if (openFnds.length) {
        const phiB = clamp(+effSoil.phi || 0, 0, 45);
        const muSub = Math.min(0.50, Math.tan(phiB * PI / 180));
        const caSub = phiB < 15 ? Math.min(0.75 * Math.max(0, +effSoil.c || 0), 40) : 0;
        const evalSubFnd = item => {
          const f = item.f;
          const B = Math.max(1, f.B || 4), L = Math.max(1, f.Lt || 6), Df = Math.max(0.8, f.Df || (f.tf + 0.8));
          // IS:6403 water-table reduction: submerged effective unit weight gamma' REDUCES bearing capacity (never increases it!)
          const bcSub = window.bearingCap(Pwork, Math.min(B, L), Math.max(B, L), Df, { shape: "rect", sub: true });
          const rwFac = effSoil.key === "rock"
            ? 0.95
            : (0.55 + 0.45 * clamp(gwtNow / Math.max(1.0, Df + B), 0, 1));
          const qAllowSub = effSoil.key === "rock"
            ? +(f.sbc * 0.95).toFixed(1)
            : +Math.min(bcSub.applicable ? bcSub.qsafe : (f.sbc * rwFac), f.sbc * rwFac).toFixed(1);
          // HYD-03: Use resolved siteCtx.floodH_eff instead of orphaned Pwork.floodH === null!
          const _fhSub = (siteCtx && siteCtx.floodH_eff != null && Number.isFinite(+siteCtx.floodH_eff)) ? +siteCtx.floodH_eff : 2.0;
          const hwUplift = item.isRiverLoc
            ? clamp(Df + Math.min(3.0, _fhSub), 0.5, Df + 3.0)
            : Math.max(0, Df - gwtNow);
          const upliftU = +(9.81 * hwUplift * B * L).toFixed(1);
          const Weff = Math.max(0.10 * item.Wdry, item.Wdry - upliftU);
          const RslideSub = muSub * Weff + caSub * B * L;
          const fsSlideSub = RslideSub / Math.max(1, item.Hlat);
          const uBearSub = f.qmax / Math.max(1, qAllowSub);
          const uSlideSub = 1.5 / Math.max(0.05, fsSlideSub);
          return Object.assign({}, item, { qAllowSub, upliftU, Weff, fsSlideSub, uBearSub, uSlideSub, uMax: Math.max(uBearSub, uSlideSub) });
        };
        const subResults = openFnds.map(evalSubFnd);
        const worst = subResults.reduce((a, b) => (b.uMax > a.uMax ? b : a));
        r.checks.push(chk(
          "Geotech / Borehole",
          `Open/raft submerged buoyancy & sliding check (${openFnds.map(x => x.tag).join(" & ")})`,
          +worst.uMax.toFixed(3),
          `q_max=${f0v(worst.f.qmax)} kPa · FS_sl=${f2v(worst.fsSlideSub)} (${worst.tag})`,
          `≤ ${f0v(worst.qAllowSub)} kPa sub. · FS_sl ≥ 1.50`,
          `Submerged effective unit weight γ' reduces allowable bearing from ${f0v(worst.f.sbc)} to ${f0v(worst.qAllowSub)} kPa; buoyancy uplift U = ${f0v(worst.upliftU)} kN reduces effective weight to ${f0v(worst.Weff)} kN against sliding.`,
          `${worst.tag} (${f2v(worst.f.B)}×${f2v(worst.f.Lt)} m, Df=${f2v(worst.f.Df)} m): u_bearing = ${f0v(worst.f.qmax)}/${f0v(worst.qAllowSub)} = ${f2v(worst.uBearSub)}, U = ${f0v(worst.upliftU)} kN, μ = ${f2v(muSub)}, FS_slide,sub = ${f2v(worst.fsSlideSub)} (u_slide = ${f2v(worst.uSlideSub)}).`
        ));
      }
    }

    // Quantitative IS:1893 (Part 1) Annex F / IRC:112 Liquefaction CSR vs CRR + Deep Foundation Mitigation Check (NO hardcoded 98%!)
    if (effSoil.fromBorehole && effSoil.liqLayer && Pwork.type !== "boxb") {
      const lq = effSoil.liqLayer;
      const gwtZ = effSoil.gwtDepth != null ? effSoil.gwtDepth : (Pwork.river ? 0 : 6);
      const zMid = Math.max(1.5, 0.5 * (Math.max(lq.from_m, gwtZ) + lq.to_m));
      const sigV = lq.gam * zMid;
      const u0 = 9.81 * Math.max(0, zMid - gwtZ);
      const sigVp = Math.max(15, sigV - u0);
      const zMap = { 2: 0.10, 3: 0.16, 4: 0.24, 5: 0.36 };
      const Zseis = zMap[Pwork.zone] || 0.24;
      const amaxG = (Zseis / 2) * (+Pwork.imp || 1.2);
      const rd = zMid <= 9.15 ? (1 - 0.00765 * zMid) : Math.max(0.55, 1.174 - 0.0267 * zMid);
      const CSR = Math.max(0.03, 0.65 * amaxG * (sigV / sigVp) * rd);
      const CN = Math.min(1.70, Math.sqrt(100 / sigVp));
      const N160 = clamp(lq.spt_n * CN, 3, 29.5);
      const CRR = (1 / (34 - N160)) + (N160 / 135) + (50 / Math.pow(10 * N160 + 45, 2)) - (1 / 200);
      const FSsoil = CRR / CSR;

      const fP2 = r.pier ? r.pier.fnd : r.towerFound;
      const fA2 = r.ab ? r.ab.f : null;
      const dfP2 = fP2 ? foundDepthBelowGL(fP2) : 99;
      const dfA2 = fA2 ? foundDepthBelowGL(fA2) : 99;
      const minDf = Math.min(dfP2, dfA2);
      const bothDeep = (!fP2 || fP2.kind === "pile" || fP2.kind === "well") && (!fA2 || fA2.kind === "pile" || fA2.kind === "well");
      const dpRef = (fP2 && fP2.Dp) || (fA2 && fA2.Dp) || 1.2;
      const reqSocketDepth = +(effSoil.liqMaxDepth + 3 * dpRef).toFixed(1);

      let uLiq, demTxt, capTxt, noteTxt;
      if (FSsoil >= 1.25) {
        uLiq = +(clamp(1.0 / FSsoil, 0.25, 0.85)).toFixed(3);
        demTxt = `FS_liq = ${f2v(FSsoil)} (CSR ${f2v(CSR)})`;
        capTxt = "FS_liq ≥ 1.25 (Non-liquefiable)";
        noteTxt = `Saturated ${lq.type} (${lq.from_m}–${lq.to_m} m, SPT N=${lq.spt_n}, (N1)60=${f1v(N160)}) has CRR=${f2v(CRR)} ≥ 1.25×CSR=${f2v(1.25 * CSR)} in Zone ${Pwork.zone}.`;
      } else if (bothDeep && minDf >= reqSocketDepth) {
        const socketMargin = minDf - effSoil.liqMaxDepth;
        uLiq = +(clamp(reqSocketDepth / Math.max(reqSocketDepth + 0.5, minDf) * 0.78, 0.42, 0.78)).toFixed(3);
        demTxt = `Mitigated: Deep fnd ${f1v(minDf)} m (> ${f1v(effSoil.liqMaxDepth)} m liq.)`;
        capTxt = `≥ ${f1v(reqSocketDepth)} m (3D socket below liq. layer)`;
        noteTxt = `Top ${lq.type} (${lq.from_m}–${lq.to_m} m, SPT N=${lq.spt_n}) has soil FS_liq = ${f2v(FSsoil)} < 1.25, BUT foundations extend to ${f1v(minDf)} m (${f1v(socketMargin)} m into competent strata below ${f1v(effSoil.liqMaxDepth)} m), safely bypassing liquefaction.`;
      } else if (bothDeep) {
        uLiq = +(clamp(reqSocketDepth / Math.max(1.0, minDf), 1.02, 1.60)).toFixed(3);
        demTxt = `Fnd depth ${f1v(minDf)} m in FS_liq=${f2v(FSsoil)} sand`;
        capTxt = `≥ ${f1v(reqSocketDepth)} m (extend piles below ${f1v(effSoil.liqMaxDepth)} m)`;
        noteTxt = `Loose saturated ${lq.type} (0–${f1v(effSoil.liqMaxDepth)} m, N=${lq.spt_n}, FS_liq=${f2v(FSsoil)}) liquefies in Zone ${Pwork.zone}; deepen piles to ≥ ${f1v(reqSocketDepth)} m so tips bear ≥ 3D in dense non-liquefiable strata.`;
      } else {
        uLiq = +(clamp(1.25 / Math.max(0.25, FSsoil), 1.05, 1.95)).toFixed(3);
        demTxt = `Shallow fnd on FS_liq = ${f2v(FSsoil)} sand`;
        capTxt = "FS_liq ≥ 1.25 or Deep Piles/Wells";
        noteTxt = `Shallow open/raft foundation rests above liquefiable saturated ${lq.type} (${lq.from_m}–${lq.to_m} m, SPT N=${lq.spt_n}, GWT=${f1v(gwtZ)} m, FS_liq=${f2v(FSsoil)} < 1.25). Switch Pier & Abutment foundations to Bored Piles or Well founded ≥ ${f1v(reqSocketDepth)} m.`;
      }
      const stepsTxt = `IS:1893 Annex F / Youd-Idriss: z=${f2v(zMid)} m, σv=${f1v(sigV)} kPa, σ'v=${f1v(sigVp)} kPa, amax/g=(Z/2)·I=${f2v(amaxG)}, rd=${f2v(rd)} → CSR = 0.65·(amax/g)·(σv/σ'v)·rd = ${f2v(CSR)}. CN=${f2v(CN)}, (N1)60=${f1v(N160)} → CRR7.5 = ${f2v(CRR)} → FS_soil = CRR/CSR = ${f2v(FSsoil)}. Min foundation depth = ${f1v(minDf)} m vs required ${f1v(reqSocketDepth)} m.`;
      r.checks.push(chk("Geotech / Borehole", "Saturated sand liquefaction & deep-socket check (IS:1893 / IRC:112)", uLiq, demTxt, capTxt, noteTxt, stepsTxt));
    }

    // 1. Honest IRC:78 Pier Founding & Scour Embedment Check (Both Survey & Simple River Modes + K-104 Per-Pier Independent Checks!)
    if (Pwork.type !== "boxb" && siteCtx.supportLevels.length >= 3 && (r.pier || r.towerFound)) {
      const allPierSls = siteCtx.supportLevels.slice(1, -1).filter(sl => sl && sl.founding_rl_m != null);
      const grpPierName = r.long ? (Pwork.type === "susp" ? "Tower foundation" : "Pylon foundation") : "Pier foundation";
      const hasPerPierVariation = Pwork.pierDepthMode === "individual"
        || allPierSls.some(s => s.pier_depth_mode_eff && s.pier_depth_mode_eff.startsWith("individual"))
        || (allPierSls.length >= 2 && (Math.max(...allPierSls.map(s => s.eff_df_m || 0)) - Math.min(...allPierSls.map(s => s.eff_df_m || 0))) > 0.05);

      if (Pwork.river && siteCtx.isRockBed) {
        // BUG 6 & BUG 7: Hard rock bed pier founding & rock socketing check (never vanishes at effScour === 0!)
        const rockTargets = hasPerPierVariation ? allPierSls : [allPierSls.reduce((w, c) => (c.eff_df_m < w.eff_df_m ? c : w))];
        rockTargets.forEach(slP => {
          const reqSock = slP.scour_grip_req_m || 0.6;
          const dfProv = +(slP.gl_m - slP.founding_rl_m).toFixed(2);
          const uRock = dfProv <= 0.05 ? 2.5 : +(reqSock / dfProv).toFixed(3);
          r.checks.push(chk(
            grpPierName,
            `${slP.name} Hard Rock Socketing — Non-Scourable Bed (IRC:78 Cl. 705.2.2)`,
            uRock,
            `RL ${f2v(slP.founding_rl_m)} m (socket ${f2v(dfProv)} m)`,
            `≤ RL ${f2v(slP.req_founding_rl_m)} m (≥ ${f1v(reqSock)} m in rock)`,
            `Non-scourable hard rock bed (0.0 m river scour, IRC:78 Cl. 703.2.2.2). Minimum rock socketing ${f1v(reqSock)} m below GL ${f2v(slP.gl_m)} m.`,
            ""
          ));
        });
      } else if (Pwork.river) {
        const pierCands = allPierSls.filter(sl => sl.req_founding_rl_m != null);
        const scourHdrTag = siteCtx.effScour <= 0
          ? "river bed embedment (0 m scour)"
          : (siteCtx.scourModeEff === "auto"
              ? `2.0×d_sm pier scour (d_sm=${f2v(siteCtx.dSmEq || siteCtx.laceyDsm)} m)`
              : `manual pier scour (${f1v(siteCtx.effScour)} m bed / implied d_sm=${f2v(siteCtx.dSmEq || 0)} m)`);
        if (pierCands.length) {
          if (hasPerPierVariation) {
            pierCands.forEach(slP => {
              const scBaseP = slP.scour_rl_m != null ? slP.scour_rl_m : slP.gl_m;
              const gripProvP = +(scBaseP - slP.founding_rl_m).toFixed(2);
              const gripNeedP = slP.scour_grip_req_m || 2.0;
              const uPierSc = gripProvP <= 0 ? 2.0 : +(gripNeedP / gripProvP).toFixed(3);
              r.checks.push(chk(
                grpPierName,
                `${slP.name} Founding & Scour Grip (${slP.pier_depth_source || "Auto"}, IRC:78 Cl. 703.2 & 705.2)`,
                uPierSc,
                `RL ${f2v(slP.founding_rl_m)} m (Df ${f2v(slP.eff_df_m)} m, grip ${f1v(gripProvP)} m)`,
                `≤ RL ${f2v(slP.req_founding_rl_m)} m (≥ ${f1v(gripNeedP)} m below MSL ${f2v(scBaseP)} m)`,
                `${slP.name} GL = ${f2v(slP.gl_m)} m · Mode: ${slP.pier_depth_source || "Auto"}. Minimum IRC:78 embedment below ${scourHdrTag} (${f2v(scBaseP)} m) must be ≥ ${f1v(gripNeedP)} m.`,
                ""
              ));
            });
          } else {
            const slP = pierCands.reduce((worst, cur) => (((cur.scour_rl_m ?? cur.gl_m) - cur.founding_rl_m) < ((worst.scour_rl_m ?? worst.gl_m) - worst.founding_rl_m) ? cur : worst));
            const scBaseP = slP.scour_rl_m != null ? slP.scour_rl_m : slP.gl_m;
            const gripProvP = +(scBaseP - slP.founding_rl_m).toFixed(2);
            const gripNeedP = slP.scour_grip_req_m || 2.0;
            const uPierSc = gripProvP <= 0 ? 2.0 : +(gripNeedP / gripProvP).toFixed(3);
            const allPierTxt = pierCands.map(s => `${s.name} Founding RL ${f2v(s.founding_rl_m)} m (Df ${f1v(s.eff_df_m)} m, Scour RL ${f2v(s.scour_rl_m ?? s.gl_m)} m)`).join(" · ");
            r.checks.push(chk(
              grpPierName,
              `Founding & Grip below ${scourHdrTag} (${slP.name} governing, IRC:78 Cl. 703.2 & 705.2)`,
              uPierSc,
              `${slP.name} RL ${f2v(slP.founding_rl_m)} m (grip ${f1v(gripProvP)} m)`,
              `≤ RL ${f2v(slP.req_founding_rl_m)} m (≥ ${f1v(gripNeedP)} m below MSL)`,
              `${allPierTxt}. Minimum IRC:78 embedment below max pier scour (${f2v(scBaseP)} m) must be ≥ ${f1v(gripNeedP)} m.`,
              ""
            ));
          }
        }
      } else if (!Pwork.river && allPierSls.some(s => s.is_manual_depth)) {
        // Dry crossing honest embedment verification when user manually sets uniform or per-pier depths
        const targets = hasPerPierVariation ? allPierSls : [allPierSls.reduce((w, c) => (c.eff_df_m < w.eff_df_m ? c : w))];
        targets.forEach(slP => {
          const minDry = slP.dry_min_df_m || 1.5;
          const uDry = slP.eff_df_m <= 0.1 ? 2.5 : +(minDry / slP.eff_df_m).toFixed(3);
          r.checks.push(chk(
            grpPierName,
            `${slP.name} Dry Crossing Founding Depth (${slP.pier_depth_source || "Manual"}, IRC:78 Cl. 705.2)`,
            uDry,
            `RL ${f2v(slP.founding_rl_m)} m (Df ${f2v(slP.eff_df_m)} m below GL ${f2v(slP.gl_m)} m)`,
            `≤ RL ${f2v(slP.req_founding_rl_m)} m (min Df ${f1v(minDry)} m)`,
            `${slP.name} manual founding depth checked against IRC:78 minimum dry embedment (${f1v(minDry)} m below GL).`,
            ""
          ));
        });
      }
    }

    // 2. Honest IRC:78 Abutment Founding Level & Scour Embedment Checks (Runs even on Hard Rock / 0 scour — BUG 6 & 7!)
    if (Pwork.river && Pwork.type !== "boxb" && siteCtx.supportLevels.length >= 2 && r.ab) {
      const abMultLbl = Pwork.abutType === "spill" ? "2.00×d_sm" : "1.27×d_sm";
      const modeTxt = siteCtx.isRockBed
        ? "Non-scourable Hard Rock Bed (IRC:78 Cl. 703.2.2.2 / 705.2.2)"
        : siteCtx.scourModeEff === "auto"
          ? `IRC:78 Auto Lacey (Qf=${f0v(siteCtx.qDesign)} m³/s, Le=${f1v(siteCtx.leEff)} m, d_sm=${f2v(siteCtx.laceyDsm)} m, ${siteCtx.scourZoneEff === "confined" ? "Confined HFL" : "Full Khadir"})`
          : `Scour ${f1v(siteCtx.effScour)} m below bed · implied d_sm=${f2v(siteCtx.dSmEq || 0)} m below HFL (${siteCtx.isSurvey ? "Survey Manual" : "Simple Flat-Bed"})`;
      const riverAwareChk = Pwork.abutRiverAware !== false;
      const abBoth = [siteCtx.supportLevels[0], siteCtx.supportLevels[siteCtx.supportLevels.length - 1]]
        .filter(sl => sl && sl.founding_rl_m != null && sl.req_founding_rl_m != null);

      if (siteCtx.isRockBed) {
        abBoth.forEach((slSide, sIdx) => {
          const sideTitle = sIdx === 0 ? "A1 (Left Abutment)" : "A2 (Right Abutment)";
          const dfProv = +(slSide.gl_m - slSide.founding_rl_m).toFixed(2);
          const dfNeed = +(slSide.gl_m - slSide.req_founding_rl_m).toFixed(2);
          const uRockA = dfProv <= 0.05 ? 2.5 : +(dfNeed / dfProv).toFixed(3);
          r.checks.push(chk(
            "Abutment",
            `${sideTitle} Hard Rock Socketing — Non-Scourable Bed (IRC:78 Cl. 705.2.2)`,
            uRockA,
            `RL ${f2v(slSide.founding_rl_m)} m (socket ${f2v(dfProv)} m below GL ${f2v(slSide.gl_m)} m)`,
            `≤ RL ${f2v(slSide.req_founding_rl_m)} m (≥ ${f2v(dfNeed)} m in rock)`,
            `${sideTitle} founded on non-scourable hard rock bed (${modeTxt}).`,
            ""
          ));
        });
      } else if (!riverAwareChk) {
        const abCands = abBoth.filter(sl => sl.scour_rl_m != null);
        if (abCands.length) {
          const slA = abCands.reduce((worst, cur) => ((cur.scour_rl_m - cur.founding_rl_m) < (worst.scour_rl_m - worst.founding_rl_m) ? cur : worst));
          const gripProv = +(slA.scour_rl_m - slA.founding_rl_m).toFixed(2);
          const gripNeed = slA.scour_grip_req_m || 2.0;
          const uAbSc = gripProv <= 0 ? 2.0 : +(gripNeed / gripProv).toFixed(3);
          const bothTxt = abCands.map(s => `${s.name} Founding RL ${f2v(s.founding_rl_m)} m`).join(" / ");
          r.checks.push(chk(
            "Abutment",
            `Founding & Grip below ${abMultLbl} abutment scour (${slA.name} governing, IRC:78 Cl. 703.3 & 705.2)`,
            uAbSc,
            `${slA.name} RL ${f2v(slA.founding_rl_m)} m (grip ${f1v(gripProv)} m)`,
            `≤ RL ${f2v(slA.req_founding_rl_m)} m (≥ ${f1v(gripNeed)} m below MSL)`,
            `${modeTxt} · ${bothTxt} vs Abutment Max Scour RL ${f2v(siteCtx.abutScourRL)} m (${abMultLbl}). Shallow footings above scour require Piles/Wells below scour or 2H:1V safe slope prism + stone pitching & launching apron (IRC:78 Cl. 705.2 / Bank Slope Stability 2H:1V).`,
            ""
          ));
        }
      } else {
        abBoth.forEach((slSide, sIdx) => {
          const sideTitle = sIdx === 0 ? "A1 (Left Abutment)" : "A2 (Right Abutment)";
          const abTypeSide = String((Pwork.abutOverrides && Pwork.abutOverrides[slSide.name] && Pwork.abutOverrides[slSide.name].abutType) || Pwork.abutType || "wall").toLowerCase();
          const sideMultLbl = abTypeSide === "spill" ? "2.00×d_sm" : "1.27×d_sm";
          if (slSide.abut_outside_river) {
            const dfProv = +(slSide.gl_m - slSide.founding_rl_m).toFixed(2);
            const dfNeed = +(slSide.gl_m - slSide.req_founding_rl_m).toFixed(2);
            const uOut = dfProv <= 0 ? 2.0 : +(dfNeed / dfProv).toFixed(3);
            const distToeTxt = slSide.dist_from_scour_toe_m > 0
              ? `dist to scour toe = ${f1v(slSide.dist_from_scour_toe_m)} m (bank setback ${f1v(slSide.bank_setback_m || 0)} m + submerged toe offset ${f1v(slSide.toe_offset_from_waterline_m || 0)} m)`
              : `bank setback = ${f1v(slSide.bank_setback_m || 0)} m`;
            r.checks.push(chk(
              "Abutment",
              `${sideTitle} Founding Level — Outside River (IRC:78 Cl. 705.2 / Bank Slope Stability 2H:1V)`,
              uOut,
              `RL ${f2v(slSide.founding_rl_m)} m (Df ${f2v(dfProv)} m below GL ${f2v(slSide.gl_m)} m)`,
              `≤ RL ${f2v(slSide.req_founding_rl_m)} m (min Df ${f2v(dfNeed)} m)`,
              `${sideTitle} is OUTSIDE river (${slSide.req_basis || "dry bank"}). ${distToeTxt} (channel scour ref RL ${f2v(slSide.ref_channel_scour_rl_m ?? siteCtx.abutScourRL)} m). Provide stone pitching & launching apron on bank slope.`,
              ""
            ));
          } else {
            const scRef = slSide.scour_rl_m != null ? slSide.scour_rl_m : (siteCtx.abutScourRL ?? slSide.gl_m);
            const gripProv = +(scRef - slSide.founding_rl_m).toFixed(2);
            const gripNeed = slSide.scour_grip_req_m || 2.0;
            const uIn = gripProv <= 0 ? 2.0 : +(gripNeed / gripProv).toFixed(3);
            r.checks.push(chk(
              "Abutment",
              `${sideTitle} Founding Level — Inside River, ${sideMultLbl} Scour (IRC:78 Cl. 703.3.1 & 705.2)`,
              uIn,
              `RL ${f2v(slSide.founding_rl_m)} m (grip ${f1v(gripProv)} m)`,
              `≤ RL ${f2v(slSide.req_founding_rl_m)} m (≥ ${f1v(gripNeed)} m below Scour RL ${f2v(scRef)} m)`,
              `${sideTitle} is INSIDE river (${modeTxt}). Founding level must sit strictly below Max Abutment Scour RL ${f2v(scRef)} m (${sideMultLbl}) with ≥ ${f1v(gripNeed)} m grip.`,
              ""
            ));
          }
        });
      }
    }

    // Enrich scour_trace.grip_basis with live resolved foundation types
    if (siteCtx && siteCtx.scour_trace) {
      const fPTr = r.pier ? r.pier.fnd : r.towerFound;
      const fATr = r.ab ? r.ab.f : null;
      const soilKTr = (effSoil && effSoil.key) || Pwork.soil;
      const gPTr = fPTr ? gripBelowScour(fPTr, siteCtx.dPierBelowHfl || siteCtx.effScour || 4, soilKTr) : null;
      const gATr = fATr ? gripBelowScour(fATr, siteCtx.dAbutBelowHfl || siteCtx.effScour || 4, soilKTr) : null;
      const parts = [];
      if (fPTr && gPTr != null) parts.push(`Pier (${fPTr.kind}): ≥ ${f2v(gPTr)} m`);
      if (fATr && gATr != null) parts.push(`Abut (${fATr.kind}): ≥ ${f2v(gATr)} m`);
      if (parts.length) siteCtx.scour_trace.grip_basis = parts.join(" · ") + (siteCtx.isRockBed ? " (Hard rock, IRC:78 Cl. 705.2.2)" : " (IRC:78 Cl. 705.2 / 705.3 / 709.1)");
    }

    // Re-evaluate hydraulic clashes with final resolved foundation/support RLs and emit canonical SSOT `r.hydraulics_resolved`!
    siteCtx.clashes = computeHydraulicClashes(Pwork, siteCtx, r);
    const _vMeanRes = Pwork.river ? (siteCtx.vEff != null && Number.isFinite(+siteCtx.vEff) ? +siteCtx.vEff : (+Pwork.floodV > 0 ? +Pwork.floodV : 0)) : 0;
    const _wcInfo = (r.pier && r.pier.waterCurrent) ? r.pier.waterCurrent : null;
    const _isSurveyRes = Boolean(siteCtx.isSurvey);
    const _isBoxRes = Pwork.type === "boxb";
    const _hflRes = Pwork.river ? siteCtx.hfl : null;
    const _lwlRes = Pwork.river ? siteCtx.lwl : null;
    const _affRes = Pwork.river ? (siteCtx.afflux || 0) : 0;
    const _desHflRes = (_hflRes != null) ? +(_hflRes + _affRes).toFixed(3) : null;
    const _scopeLabel = Pwork.river
      ? (_isSurveyRes ? "River · Survey" : "River · Simple")
      : (_isSurveyRes ? "Dry · Survey" : "Dry Crossing");
    r.hydraulics_resolved = {
      // Canonical snake_case contract (consumed by 3D Viewer, Civil NX, Standard GAD, Formal GFC & Design Reports)
      is_river: Boolean(Pwork.river),
      crossing_mode: Pwork.crossingMode || "simple",
      is_survey: _isSurveyRes,
      is_box_culvert: _isBoxRes,
      simple_datum_m: siteCtx.simpleDatum != null ? siteCtx.simpleDatum : null,
      basis_label: _scopeLabel,
      frl_ref_m: siteCtx.frlDef,
      deepest_bed_rl_m: siteCtx.deepestBed,
      hfl_rl_m: _hflRes,
      hfl_m: _hflRes,
      lwl_rl_m: _lwlRes,
      lwl_m: _lwlRes,
      afflux_m: _affRes,
      afflux_mode: siteCtx.affluxMode || "auto",
      design_hfl_rl_m: _desHflRes,
      design_hfl_m: _desHflRes,
      min_soffit_rl_m: siteCtx.minSoffit,
      avail_vc_m: siteCtx.availVC,
      req_vc_m: siteCtx.reqVC,
      vc_pass: siteCtx.availVC == null || siteCtx.reqVC == null ? true : siteCtx.availVC >= siteCtx.reqVC - 1e-6,
      min_safe_frl_m: siteCtx.minSafeFrl,
      hyd_mode: Pwork.river ? (siteCtx.hydModeEff || Pwork.hydMode || "from_q") : "dry",
      q_input_m3s: (Pwork.river && _isSurveyRes && !_isBoxRes) ? siteCtx.qEff : null,
      q_eff_m3s: (Pwork.river && _isSurveyRes && !_isBoxRes) ? siteCtx.qEff : null,
      catchment_km2: siteCtx.catchmentKm2 != null ? siteCtx.catchmentKm2 : null,
      q_fac: siteCtx.qFac || 1.0,
      q_fac_basis: siteCtx.qFacBasis || "",
      q_design_m3s: (Pwork.river && _isSurveyRes && !_isBoxRes) ? siteCtx.qDesign : null,
      wetted_area_m2: Pwork.river ? siteCtx.wettedArea : 0,
      wetted_width_m: Pwork.river ? siteCtx.wettedWidth : 0,
      w_main_eff_m: Pwork.river ? (siteCtx.wMainEff || siteCtx.wettedWidth || 0) : 0,
      is_compound_berm: Boolean(Pwork.river && siteCtx.isCompoundBerm),
      w_conv_m: Pwork.river ? siteCtx.wConv : 0,
      v_mean_mps: +_vMeanRes.toFixed(3),
      v_max_mps: +(Math.SQRT2 * _vMeanRes).toFixed(3),
      flood_v_mps: +_vMeanRes.toFixed(3),
      flood_depth_m: Pwork.river ? (siteCtx.floodH_eff || 0) : 0,
      water_drag_k: _wcInfo ? _wcInfo.Kw : 0.66,
      p_water_peak_kpa: _wcInfo ? _wcInfo.pMaxKpa : 0,
      f_water_pier_kn: _wcInfo ? _wcInfo.FwcKn : 0,
      scour_mode: !Pwork.river ? "none" : (siteCtx.isRockBed ? "rock" : (_isBoxRes || !_isSurveyRes ? "manual" : (siteCtx.scourModeEff || "auto"))),
      scour_zone: siteCtx.scourZoneEff || Pwork.scourZone || "confined",
      is_rock_bed: Boolean(siteCtx.isRockBed),
      rock_cutoff_rl_m: siteCtx.rockCutoffRL != null ? siteCtx.rockCutoffRL : null,
      cohesive_warning: siteCtx.cohesiveBedWarning || null,
      silt_f: (Pwork.river && _isSurveyRes && !_isBoxRes) ? (+Pwork.siltF || 1.0) : null,
      le_eff_m: siteCtx.leEff,
      regime_w_q_m: siteCtx.regimeWidth,
      regime_w_qf_m: siteCtx.regimeWidthQf,
      clear_waterway_m: siteCtx.clearWaterwayProvided,
      req_waterway_m: siteCtx.reqClearWaterway,
      lacey_dsm_m: (Pwork.river && _isSurveyRes && !_isBoxRes) ? siteCtx.laceyDsm : null,
      d_sm_eq_m: Pwork.river ? siteCtx.dSmEq : null,
      eff_scour_below_bed_m: Pwork.river ? (siteCtx.effScour || 0) : 0,
      pier_scour_rl_m: Pwork.river ? siteCtx.pierScourRL : null,
      pier_msl_m: Pwork.river ? siteCtx.pierScourRL : null,
      abut_scour_rl_m: Pwork.river ? siteCtx.abutScourRL : null,
      abut_msl_m: Pwork.river ? siteCtx.abutScourRL : null,
      abut_scour_mult: Pwork.abutType === "spill" ? 2.0 : 1.27,
      scour_fallback_reason: siteCtx.scourFallbackReason || null,
      scour_trace: siteCtx.scour_trace || null,
      // CamelCase convenience aliases for Foundation Studio & UI widgets
      isRiver: Boolean(Pwork.river),
      isSurvey: _isSurveyRes,
      scope: _scopeLabel,
      frl: siteCtx.frlDef,
      frl_m: siteCtx.frlDef,
      hfl: _hflRes,
      afflux: _affRes,
      designHfl: _desHflRes,
      lwl: _lwlRes,
      pierMsl: Pwork.river ? siteCtx.pierScourRL : null,
      abutMsl: Pwork.river ? siteCtx.abutScourRL : null,
      deepestBed: siteCtx.deepestBed,
      availVC: siteCtx.availVC,
      vEff: +_vMeanRes.toFixed(3),
      clashes: (siteCtx.clashes || []).map(c => Object.assign({}, c, { severity: c.sev, message: c.title })),
      supports: (siteCtx.supportLevels || []).map((sl, sIdx, arr) => {
        const isAbS = sIdx === 0 || sIdx === arr.length - 1;
        const outR = Boolean(sl.abut_outside_river);
        const subS = Boolean(Pwork.river && !outR && (_hflRes == null || sl.gl_m < _hflRes));
        return {
          name: sl.name,
          role: isAbS ? "abutment" : "pier",
          ch_m: sl.chainage_m,
          frl_m: sl.frl_m,
          soffit_m: sl.soffit_m,
          span_left_type: sl.span_left_type != null ? sl.span_left_type : null,
          span_right_type: sl.span_right_type != null ? sl.span_right_type : null,
          span_left_d_m: sl.span_left_d_m != null ? sl.span_left_d_m : null,
          span_right_d_m: sl.span_right_d_m != null ? sl.span_right_d_m : null,
          soffit_left_m: sl.soffit_left_m != null ? sl.soffit_left_m : sl.soffit_m,
          soffit_right_m: sl.soffit_right_m != null ? sl.soffit_right_m : sl.soffit_m,
          brg_seat_rl_m: sl.brg_seat_rl_m != null ? sl.brg_seat_rl_m : null,
          bearing_seat_rl_m: sl.bearing_seat_rl_m != null ? sl.bearing_seat_rl_m : null,
          seat_left_rl_m: sl.seat_left_rl_m != null ? sl.seat_left_rl_m : null,
          seat_right_rl_m: sl.seat_right_rl_m != null ? sl.seat_right_rl_m : null,
          z_cap_top_left_m: sl.z_cap_top_left_m != null ? sl.z_cap_top_left_m : null,
          z_cap_top_right_m: sl.z_cap_top_right_m != null ? sl.z_cap_top_right_m : null,
          z_cap_bot_m: sl.z_cap_bot_m != null ? sl.z_cap_bot_m : null,
          cap_step_m: sl.cap_step_m != null ? sl.cap_step_m : 0,
          step_side: sl.step_side || "none",
          is_stepped_cap: Boolean(sl.is_stepped_cap),
          is_transition_pier: Boolean(sl.is_transition_pier),
          ped_h_left_m: sl.ped_h_left_m != null ? sl.ped_h_left_m : null,
          ped_h_right_m: sl.ped_h_right_m != null ? sl.ped_h_right_m : null,
          seat_mode_eff: sl.seat_mode_eff || "level",
          gl_m: sl.gl_m,
          in_water: Boolean(sl.in_water),
          abut_outside_river: outR,
          submerged: subS,
          flood_depth_m: (Pwork.river && !outR && _hflRes != null) ? Math.max(0, +(_hflRes - sl.gl_m).toFixed(3)) : 0,
          scour_rl_m: (!Pwork.river || outR) ? null : sl.scour_rl_m,
          cap_top_rl_m: sl.cap_top_rl_m,
          cap_bot_rl_m: sl.z_cap_bot_m,
          founding_rl_m: sl.founding_rl_m,
          req_founding_rl_m: sl.req_founding_rl_m,
          df_below_gl_m: sl.eff_df_m,
          scoured_shaft_ls_m: sl.scoured_shaft_ls_m != null ? sl.scoured_shaft_ls_m : 0,
          embed_below_msl_m: sl.embed_below_msl_m != null ? sl.embed_below_msl_m : null,
          depth_source: sl.pier_depth_source || "Auto",
          cap_source: sl.cap_top_source || "Auto",
        };
      }),
    };

    // Deduplicate identical base HTML per-span notices (e.g. "Span 20 m is shorter..." repeated N times)
    if (Array.isArray(r.notes) && r.notes.length > 1) {
      r.notes = Array.from(new Set(r.notes.filter(Boolean)));
    }
    return r;
  }

  if (_origAnalyze) window.analyze = (p, r, a) => _enhancedAnalyze("norm", _origAnalyze, p, r, a);
  if (_origAnalyzeLong) window.analyzeLong = (p, r, a) => _enhancedAnalyze("long", _origAnalyzeLong, p, r, a);
  if (_origAnalyzeBox) window.analyzeBox = (p, r, a) => _enhancedAnalyze("box", _origAnalyzeBox, p, r, a);

  // ---------- 6. Extend SECTIONS Cleanly (All 6 Locked Sections + MIDAS Auto Defaults) ----------
  const hasPiersNow = () => !isBoxB() && (isLong() ? P.type !== "arch" : effectiveSpanCount(P) > 1);
  function applyAutoRwFromSurvey(p, siteCtxOpt) {
    if (!p || p.crossingMode !== "survey" || !p.rwType || p.rwType === "none" || p.rwAuto === false) return null;
    const sc = siteCtxOpt || computeSiteContext(p, null, p.Dman || 1.6);
    const sg = sc && sc.approachSuggestion;
    if (!sg) return null;
    p.rwH = sg.rwH;
    p.rwLen = sg.rwLen;
    return sg;
  }

  // ---- Direct span entry (metres, decimals allowed, no snapping) ----
  // `spanEach` / `mainDirect` are typed fields. They write P.total (= span x number of spans) / P.main exactly, so the
  // value carries through save/reopen, recalculation, Auto Correct (which never changes spans) and export.
  const _r3 = v => Math.round(+v * 1000) / 1000;
  function syncDirectSpanFields(p) {
    if (!p) return;
    if (numOk(p.total) && +p.spans >= 1) p.spanEach = _r3(+p.total / +p.spans);
    if (numOk(p.main)) p.mainDirect = _r3(+p.main);
  }
  window.DL_SPAN_DIRECT = { sync: syncDirectSpanFields };
  if (typeof SECTIONS !== "undefined") {
    const sSpan = SECTIONS.find(s => Array.isArray(s[2]) && s[2].some(f => f.k === "spans"));
    if (sSpan) {
      const iSp = sSpan[2].findIndex(f => f.k === "spans");
      sSpan[2].splice(iSp + 1, 0, {
        k: "spanEach", t: "num", l: "Span length (m), typed",
        show: () => !isLong() && !isBoxB() && P.spanMode !== "custom" && profileModeOf(P) !== "approach",
        ph: () => String(_r3((+P.total || 0) / Math.max(1, +P.spans || 1))),
        hint: () => `Type the span in metres (decimals allowed, e.g. 24.5). Total = ${P.spans} × ${_r3((+P.total || 0) / Math.max(1, +P.spans || 1))} = ${_r3(P.total)} m.`,
      });
    }
    const sMain = SECTIONS.find(s => Array.isArray(s[2]) && s[2].some(f => f.k === "main"));
    if (sMain) {
      const iMn = sMain[2].findIndex(f => f.k === "main");
      sMain[2].splice(iMn + 1, 0, {
        k: "mainDirect", t: "num", l: "Main span (m), typed",
        show: () => isLong(),
        ph: () => String(_r3(+P.main || 0)),
        hint: () => "Type the main span in metres (decimals allowed); the slider above moves in 5 m steps.",
      });
    }
  }

  if (typeof SECTIONS !== "undefined") {
    const sCross = SECTIONS.find(s => s[0] === "Crossing");
    if (sCross) {
      const hField = sCross[2].find(f => f.k === "H");
      if (hField) hField.show = () => !isBoxB() && P.crossingMode !== "survey";
      // Prevent flat-bed Approach-inclined mode from clashing with hidden P.H & Survey FRL
      const pmIdx = sCross[2].findIndex(f => f.k === "profileMode");
      if (pmIdx >= 0) {
        const pmF = sCross[2][pmIdx];
        pmF.show = () => !isLong() && !isBoxB() && P.crossingMode !== "survey";
        sCross[2].splice(pmIdx + 1, 0, {
          k: "profileMode", t: "select", l: "Deck Profile",
          o: [["level", "Level / Survey FRL"], ["grade", "Constant Grade (%)"]],
          show: () => !isLong() && !isBoxB() && P.crossingMode === "survey",
          hint: () => profileModeOf(P) === "grade" ? "Applies grade % from Proposed Road FRL (ignored if Survey Table has varying FRL)." : "Uses Proposed Road FRL or per-chainage FRL from Survey Table.",
        });
      }
      const gradeF = sCross[2].find(f => f.k === "grade");
      if (gradeF) {
        const _origGradeHint = gradeF.hint;
        gradeF.hint = () => P.crossingMode === "survey"
          ? `Deck ${P.grade >= 0 ? "rises" : "falls"} ${f1v(Math.abs(P.grade))} % from A1 using Survey Proposed FRL; pier heights and vertical clearance update at each support.`
          : (_origGradeHint ? _origGradeHint() : "");
      }
      ["apprSpans", "apprLen", "centerSpans", "centerLen", "apprH0"].forEach(ak => {
        const af = sCross[2].find(f => f.k === ak);
        if (af) af.show = () => !isLong() && !isBoxB() && P.crossingMode !== "survey" && profileModeOf(P) === "approach";
      });
      const scField = sCross[2].find(f => f.k === "scour");
      if (scField) {
        scField.show = () => P.river && (
          isBoxB() ||
          P.crossingMode !== "survey" ||
          P.scourMode === "manual" ||
          (typeof res !== "undefined" && res && res.siteCtx && (res.siteCtx.scourModeEff === "manual" || Boolean(res.siteCtx.scourFallbackReason)))
        );
        scField.l = "Scour Depth (m)";
        scField.hint = () => {
          const sc = typeof res !== "undefined" && res && res.siteCtx;
          if (sc && sc.isRockBed) return "Non-scourable Hard Rock Bed (IRC:78 Cl. 703.2.2.2) — 0.0 m scour active (min 0.6 m rock socketing).";
          if (sc && sc.pierScourRL != null) {
            const dsmTxt = sc.dSmEq != null ? ` · implied d_sm = ${f2v(sc.dSmEq)} m` : "";
            const abMult = P.abutType === "spill" ? "2.0" : "1.27";
            const abTxt = sc.abutScourRL != null ? ` | Abut MSL ${f2v(sc.abutScourRL)} m (${f2v(sc.dAbutBelowHfl || 0)} m < HFL, ${abMult}×d_sm)` : "";
            return `Pier: ${f2v(sc.effScour)} m below bed · ${f2v(sc.dPierBelowHfl || sc.effScour)} m below HFL (RL ${f2v(sc.pierScourRL)} m${dsmTxt})${abTxt}.`;
          }
          return "Design scour depth below bed (m); abutment scour is always derived from HFL datum per IRC:78.";
        };
      }
      sCross[2].unshift(
        { k: "crossingMode", t: "seg", l: "Crossing Mode", o: [["simple", "Simple"], ["survey", "Survey (Ch–RL)"]], hint: () => P.crossingMode === "survey" ? "Edit chainage–RL & hydraulics below, or upload Excel/CSV/PDF from toolbar." : "Switch to Survey Profile to enter river cross-section, HFL, Q & Lacey scour." },
        {
          k: "spanAuto", t: "seg", l: "Span Sizing",
          o: [[true, "Auto (Survey)"], [false, "Manual"]],
          show: () => P.crossingMode === "survey" && !isBoxB() && !isLong(),
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            return P.spanAuto
              ? `Auto: ${P.spans} × ${f1v(P.total / Math.max(1, P.spans))} m = ${f1v(P.total)} m${sc && sc.reqClearWaterway ? ` (Min Clear ${f1v(sc.reqClearWaterway)} m + ${f1v(sc.pierObsWidth || 0)} m piers)` : ""}. Edit any span slider below to override.`
              : "Manual mode active — switch to Auto anytime to recalculate from Survey & Q.";
          },
        },
        {
          k: "bridgeAlign", t: "select", l: "Span Anchor",
          show: () => P.crossingMode === "survey" && !isBoxB(),
          o: [
            ["center", "Center (Symmetric)"],
            ["fix_a1", "Fix Left A1 →"],
            ["fix_a2", "← Fix Right A2"],
            ["custom", "Custom A1 Chainage"],
          ],
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            const sls = sc && sc.supportLevels;
            if (sls && sls.length >= 2) {
              return `Span placed from A1 @ Ch ${f1v(sls[0].chainage_m)} m to A2 @ Ch ${f1v(sls[sls.length - 1].chainage_m)} m.`;
            }
            return "Choose symmetrical expansion or lock either abutment.";
          },
        },
        {
          k: "bridgeStartCh", t: "num", l: "A1 Chainage (m)",
          ph: () => "0.0",
          show: () => P.crossingMode === "survey" && !isBoxB() && P.bridgeAlign === "custom",
          hint: () => "Start chainage for A1 (A2 moves right by Total Length).",
        }
      );
      sCross[2].push(
        {
          k: "frl", t: "num", l: "Road FRL (m)", ph: () => "109.5", show: () => !isBoxB(),
          hint: () => {
            if (!res || !res.siteCtx) return "Finished Road Level (deck top).";
            const sc = res.siteCtx;
            const aboveBed = sc.deepestBed != null ? (sc.frlDef - sc.deepestBed) : null;
            const minTxt = sc.minSafeFrl != null
              ? `Min Safe FRL = ${f2v(sc.minSafeFrl)} m (${P.river && sc.hfl != null ? `HFL ${f2v(sc.hfl)} + Afflux ${f2v(sc.afflux)} + VC ${f2v(sc.reqVC)}` : `Bed + VC ${f2v(sc.reqVC)}`} + D ${f2v(sc.dEffUsed)} + WC ${f2v(sc.wcUsed)})`
              : "";
            const vcTxt = sc.availVC != null ? ` · Avail. VC = ${f2v(sc.availVC)} m` : (aboveBed != null ? ` · Above deepest bed = ${f2v(aboveBed)} m` : "");
            return `${minTxt}${vcTxt}`.trim() || "Finished Road Level (deck top).";
          },
          warn: () => Boolean(typeof res !== "undefined" && res && res.siteCtx && res.siteCtx.minSafeFrl != null && res.siteCtx.frlDef < res.siteCtx.minSafeFrl - 0.01),
        },
        { k: "hfl", t: "num", l: "HFL (m)", ph: () => "105.2", show: () => P.crossingMode === "survey" && P.river && !isBoxB(), hint: () => "High Flood Level (m)." },
        { k: "lwl", t: "num", l: "LWL (m)", ph: () => "101.0", show: () => P.crossingMode === "survey" && P.river && !isBoxB(), hint: () => "Low Water Level (m)." },
        {
          k: "hydMode", t: "seg", l: "Hydraulics Basis",
          o: [["from_q", "From Q (Auto V)"], ["from_v", "From V (Auto Q)"]],
          show: () => P.crossingMode === "survey" && P.river && !isBoxB(),
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            return sc && sc.wettedArea
              ? `Q = A × V · HFL Wetted A = ${f0v(sc.wettedArea)} m² · Active Q = ${f0v(sc.qEff)} m³/s · V = ${f2v(sc.vEff)} m/s · W_HFL = ${f1v(sc.wettedWidth)} m · L_eff = ${f1v(sc.leEff || sc.wettedWidth)} m.`
              : "Links Q, wetted area A and velocity V (Q = A × V) to prevent conflicting inputs.";
          },
        },
        {
          k: "dischargeQ", t: "num", l: "Discharge Q (m³/s)", ph: () => "420",
          show: () => P.crossingMode === "survey" && P.river && !isBoxB() && (P.hydMode || "from_q") === "from_q",
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            const vTxt = sc && sc.wettedArea ? `Auto V = Q/A = ${f2v(sc.vEff)} m/s (A=${f0v(sc.wettedArea)} m²) · ` : "";
            return P.dischargeQ > 0 ? `${vTxt}IRC:5 VC = ${f2v(irc5Clearance(P.dischargeQ, P.river))} m · Lacey W = ${f1v(4.8 * Math.sqrt(P.dischargeQ))} m` : "";
          },
        },
        {
          k: "catchmentKm2", t: "num", l: "Catchment (km²)", ph: () => "Auto from Q",
          show: () => P.crossingMode === "survey" && P.river && !isBoxB(),
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            return sc && sc.qFac
              ? `IRC:78 Cl. 703.1.1 factor = ${sc.qFac}× (${sc.qFacBasis}) → Qf = ${f0v(sc.qDesign || 0)} m³/s. Blank = Auto from Q.`
              : "IRC:78-2014 Cl. 703.1.1 augmentation: ≤3000 km² → 1.30×, 3k–10k → 1.30→1.20×, 10k–40k → 1.20→1.10×, >40k → 1.10×. Leave blank for Auto.";
          },
        },
        { k: "siltF", t: "num", l: "Silt Factor f", ph: () => "1.1", show: () => P.crossingMode === "survey" && P.river && !isBoxB(), hint: () => "Lacey silt factor f = 1.76 × √(d_50 mm)." },
        {
          k: "scourMode", t: "seg", l: "Scour Basis",
          o: [["auto", "Auto (Lacey)"], ["manual", "Manual"]],
          show: () => P.crossingMode === "survey" && P.river && !isBoxB(),
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            if (sc && sc.isRockBed) return "Hard Rock bed (non-scourable, 0.0 m scour per IRC:78 Cl. 703.2.2.2).";
            if (!(sc && sc.scourModeEff === "auto" && sc.laceyDsm)) return "Manual scour depth below deepest bed active below.";
            const scEndTxt = hasPiersNow()
              ? `Pier RL ${f2v(sc.pierScourRL)} m, Abut RL ${f2v(sc.abutScourRL)} m.`
              : `Abut RL ${f2v(sc.abutScourRL)} m (no piers).`;
            const wTag = sc.isCompoundBerm ? `W_main=${f1v(sc.wMainEff)} m (berm)` : `W_HFL=${f1v(sc.wettedWidth)} m`;
            return `IRC:78 Lacey: Qf=${f0v(sc.qDesign)} m³/s (${sc.qFac}×Q) · ${wTag} → Le=${f1v(sc.leEff)} m · d_sm=${f2v(sc.laceyDsm)} m → ${scEndTxt}`;
          },
        },
        {
          k: "scourZone", t: "seg", l: "Scour Zone",
          o: [["confined", "Confined (HFL)"], ["khadir", "Full Khadir"]],
          show: () => P.crossingMode === "survey" && P.river && !isBoxB(),
          hint: () => P.scourZone === "confined"
            ? "2.0 d_sm limited to HFL wetted channel (IRC:78 Cl. 703.2.1 / 703.2.3); dry-bank piers use shallow bank scour."
            : "Meandering river: full 2.0 d_sm applied across all piers between A1 and A2 (L_eff never diluted over dry bank).",
        },
        {
          k: "floodV", t: "num", l: "Velocity V (m/s)", ph: () => "2.8",
          show: () => P.river && !isBoxB() && (P.crossingMode !== "survey" || P.hydMode === "from_v"),
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            return (P.crossingMode === "survey" && P.hydMode === "from_v" && sc && sc.wettedArea)
              ? `Auto Q = A × V = ${f0v(sc.qEff)} m³/s (A = ${f0v(sc.wettedArea)} m²) · Lacey W = ${f1v(4.8 * Math.sqrt(sc.qEff))} m`
              : "Mean flood velocity V (m/s) for water current & afflux.";
          },
        },
        {
          k: "waterwayMinOv", t: "num", l: "Min Waterway (m)",
          ph: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            return sc && sc.autoMinWaterway ? f1v(sc.autoMinWaterway) : "50.0";
          },
          show: () => P.crossingMode === "survey" && P.river && !isBoxB(),
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            const totDisp = effectiveTotalLength(P, typeof res !== "undefined" ? res : null);
            return sc && sc.autoMinWaterway
              ? `Auto Min Clear Waterway = ${f1v(sc.autoMinWaterway)} m (${sc.waterwayBasis}) · Provided Clear = ${f1v(sc.clearWaterwayProvided)} m (${f1v(totDisp)} m − ${f1v(sc.pierObsWidth || 0)} m piers). Blank = Auto.`
              : "Leave blank to auto-compute minimum clear waterway per IRC:SP:13.";
          },
        },
        {
          k: "afflux", t: "num", l: "Afflux (m)",
          ph: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            return sc && sc.affluxAuto != null ? f2v(sc.affluxAuto) : "0.10";
          },
          show: () => P.crossingMode === "survey" && P.river && !isBoxB(),
          hint: () => {
            const sc = typeof res !== "undefined" && res && res.siteCtx;
            return sc && sc.areaObstructed > 0
              ? `Auto Molesworth h = ${f2v(sc.affluxAuto)} m (A=${f0v(sc.areaUnobstructed)} m², a=${f0v(sc.areaObstructed)} m², V=${f2v(sc.vEff)} m/s). Leave blank for Auto.`
              : "Leave blank for IRC:SP:13 Molesworth auto afflux.";
          },
        },
        { k: "vcReqOv", t: "num", l: "Min Clearance (m)", ph: () => { const sc = typeof res !== "undefined" && res && res.siteCtx; return f2v(irc5Clearance(sc ? sc.qEff : P.dischargeQ, P.river)); }, show: () => P.crossingMode === "survey" && !isBoxB(), hint: () => "Minimum vertical clearance override (IRC:5). Leave blank for Auto." }
      );
      // v6.90.0: Split hydraulic controls cleanly into an adjacent "Hydraulics & Scour" section (keeping 100% of data-k controls!)
      const HYD_SEC_KEYS = new Set(["river", "hfl", "lwl", "hydMode", "dischargeQ", "catchmentKm2", "floodV", "siltF", "scourMode", "scour", "scourZone", "afflux", "waterwayMinOv", "vcReqOv"]);
      const hydFields = [];
      const crossKeep = [];
      sCross[2].forEach(f => {
        if (f && HYD_SEC_KEYS.has(f.k)) hydFields.push(f);
        else crossKeep.push(f);
      });
      const hydOrder = ["river", "hfl", "lwl", "hydMode", "dischargeQ", "catchmentKm2", "floodV", "siltF", "scourMode", "scour", "scourZone", "afflux", "waterwayMinOv", "vcReqOv"];
      hydFields.sort((a, b) => hydOrder.indexOf(a.k) - hydOrder.indexOf(b.k));
      sCross[2].length = 0;
      crossKeep.forEach(f => sCross[2].push(f));
      const crossIdx = SECTIONS.indexOf(sCross);
      if (crossIdx >= 0 && hydFields.length && !SECTIONS.some(s => s[0] === "Hydraulics & Scour")) {
        SECTIONS.splice(crossIdx + 1, 0, ["Hydraulics & Scour", true, hydFields]);
      }
    }

    const sRw = SECTIONS.find(s => s[0] === "Approach retaining walls");
    if (sRw) {
      // Collapse Approach retaining walls by default when rwType === "none" to save vertical scroll
      sRw[1] = Boolean(P && P.rwType && P.rwType !== "none");
      const rwTypeIdx = sRw[2].findIndex(f => f.k === "rwType");
      sRw[2].splice(rwTypeIdx >= 0 ? rwTypeIdx + 1 : 1, 0, {
        k: "rwAuto", t: "seg", l: "Wall Sizing",
        o: [[true, "Auto (Survey)"], [false, "Manual"]],
        show: () => P.crossingMode === "survey" && P.rwType !== "none",
        hint: () => {
          const sg = typeof res !== "undefined" && res && res.siteCtx && res.siteCtx.approachSuggestion;
          return P.rwAuto
            ? (sg ? `Auto from approach fill (L ${sg.leftMax} m / R ${sg.rightMax} m): H=${sg.rwH} m, L=${sg.rwLen} m. Edit sliders below to override.` : "No deep approach fill (>1.5 m) detected outside abutments.")
            : "Manual wall dimensions active — click Auto anytime to re-sync with Survey FRL−GL.";
        },
      });
    }

    const sDeck = SECTIONS.find(s => s[0] === "Deck");
    if (sDeck) {
      // Hide wind in Deck so it lives once cleanly in Ground & seismic for all bridge types
      const wField = sDeck[2].find(f => f.k === "wind");
      if (wField) wField.show = () => false;
      sDeck[2].push(
        {
          k: "midasDsOv", t: "num", l: "Deck Slab Thk (m)",
          ph: () => f2v(defaultDsForBridge(P)),
          show: () => !isBoxB() && P.type !== "slab" && P.type !== "susp" && !(P.type === "cs" && P.csDeck === "psc") && P.type !== "extra",
          hint: () => numOk(P.midasDsOv) && +P.midasDsOv > 0.12
            ? `Using ${Math.round(clamp(+P.midasDsOv, 0.18, 0.50) * 1000)} mm (your value — live synced across BOQ, 2D, 3D & Civil NX).`
            : `Auto: ${Math.round(defaultDsForBridge(P) * 1000)} mm (IRC:112 / IRC:22). Blank = Auto.`,
        },
        {
          k: "midasNgOv", t: "num", l: "Girder Count",
          ph: () => {
            const gCur = typeof res !== "undefined" && res && res.S && res.S.nG ? res.S.nG : "";
            return gCur ? String(gCur) : "Auto";
          },
          show: () => ["tbeam", "psci", "splate", "sbox"].includes(P.type),
          hint: () => numOk(P.midasNgOv) && +P.midasNgOv >= 1
            ? `Using ${Math.round(+P.midasNgOv)} girders across deck width (clear blank for Auto).`
            : "Leave blank for automatic girder count & spacing.",
        },
        { k: "skewDeg", t: "range", l: "Skew Angle", u: "°", min: 0, max: 45, step: 1, hint: () => P.skewDeg > 0 ? `Effective skew L_eff = L / cos(${P.skewDeg}°) = ×${f2v(1 / Math.cos(P.skewDeg * PI / 180))}` : "Square crossing (0°)." },
        { k: "llClass", t: "select", l: "Live Load Class", o: [["std", "NH/SH (Class A + 70R)"], ["heavy", "Expressway (+ SV 385t)"], ["rural", "Rural (Class A)"]], hint: () => "IRC:6 live load envelope." }
      );
    }

    // Dedicated Steel Section & Bracing Accordion — shown ONLY when a Steel / Composite Bridge is selected!
    const deckIdxInSec = SECTIONS.findIndex(s => s[0] === "Deck");
    const steelSectionDef = ["Steel Section & Bracing", true, [
      {
        k: "steelGrade", t: "select", l: "Steel Grade",
        o: [
          ["E250", "E250 (fy 250 MPa)"],
          ["E350", "E350 (fy 350 MPa · Std)"],
          ["E410", "E410 (fy 410 MPa)"],
          ["E450", "E450 (fy 450 MPa)"],
        ],
        show: () => isSteelBridge(P),
        hint: () => `IS 2062 / IRC:24 yield fy = ${fySteelOf(P)} MPa (γm0 = 1.10). Updates flange/web sizing, buckling, BOQ & Civil NX.`,
      },
      {
        k: "steelSecAuto", t: "seg", l: "Steel Sizing",
        o: [[true, "Auto (IRC:24)"], [false, "Manual"]],
        show: () => isSteelBridge(P),
        hint: () => {
          if (P.steelSecAuto !== false) {
            if ((P.type === "splate" || P.type === "sbox") && typeof res !== "undefined" && res && res.S && res.S.sec) {
              const c = res.S.sec;
              return `Auto: Web ${Math.round(c.hw * 1000)}×${Math.round(c.tw * 1000)} mm · TF ${Math.round(c.bft * 1000)}×${Math.round(c.tft * 1000)} mm · BF ${Math.round(c.bfb * 1000)}×${Math.round(c.tfb * 1000)} mm. Switch to Manual to edit.`;
            }
            if (P.type === "arch" && typeof res !== "undefined" && res && res.sk && res.sk.best) {
              return `Auto Arch Box Rib: ${Math.round(res.sk.best.b * 1000)}×${Math.round(res.sk.best.t * 1000)} mm. Switch to Manual to edit.`;
            }
            return "Auto-sizes steel plates/chords for minimum weight passing IS:800 & IRC:24.";
          }
          return "Manual steel sizing active — leave any box blank to keep its automatic value.";
        },
      },
      {
        k: "stWebThkMm", t: "num", l: "Web Thk tw (mm)",
        ph: () => (typeof res !== "undefined" && res && res.S && res.S.sec ? String(Math.round(res.S.sec.tw * 1000)) : "16"),
        show: () => (P.type === "splate" || P.type === "sbox") && P.steelSecAuto === false,
        hint: () => P.type === "sbox" ? "Thickness of each inclined/vertical web of the steel box (mm)." : "Girder web thickness (mm); checked for IS:800 shear buckling & d/tw ≤ 200.",
      },
      {
        k: "stTopFlgWMm", t: "num", l: "Top Flange bft (mm)",
        ph: () => (typeof res !== "undefined" && res && res.S && res.S.sec ? String(Math.round(res.S.sec.bft * 1000)) : "400"),
        show: () => (P.type === "splate" || P.type === "sbox") && P.steelSecAuto === false,
      },
      {
        k: "stTopFlgThkMm", t: "num", l: "Top Flange tft (mm)",
        ph: () => (typeof res !== "undefined" && res && res.S && res.S.sec ? String(Math.round(res.S.sec.tft * 1000)) : "24"),
        show: () => (P.type === "splate" || P.type === "sbox") && P.steelSecAuto === false,
      },
      {
        k: "stBotFlgWMm", t: "num", l: "Bot Flange bfb (mm)",
        ph: () => (typeof res !== "undefined" && res && res.S && res.S.sec ? String(Math.round(res.S.sec.bfb * 1000)) : "600"),
        show: () => (P.type === "splate" || P.type === "sbox") && P.steelSecAuto === false,
      },
      {
        k: "stBotFlgThkMm", t: "num", l: "Bot Flange tfb (mm)",
        ph: () => (typeof res !== "undefined" && res && res.S && res.S.sec ? String(Math.round(res.S.sec.tfb * 1000)) : "32"),
        show: () => (P.type === "splate" || P.type === "sbox") && P.steelSecAuto === false,
      },
      {
        k: "stBraceSpM", t: "num", l: "Bracing Spacing (m)",
        ph: () => (typeof res !== "undefined" && res && res.S && res.S.sec ? f2v(res.S.sec.ls) : "5.0"),
        show: () => (P.type === "splate" || P.type === "sbox") && P.steelSecAuto === false,
        hint: () => "Cross-frame / lateral bracing spacing ls (m); controls wet-concrete LTB length (IRC:22).",
      },
      {
        k: "stShearConn", t: "select", l: "Shear Connectors",
        o: [["stud22", "Ø22×100 Headed Studs"], ["ismc100", "ISMC 100×50 Channels"]],
        show: () => P.type === "splate" || P.type === "sbox",
        hint: () => "Composite shear connectors per IRC:22.",
      },
      {
        k: "stTrussPanels", t: "num", l: "Truss Panels",
        ph: () => (typeof res !== "undefined" && res && res.S && res.S.nd ? String(res.S.nd) : "8"),
        show: () => P.type === "truss" && P.steelSecAuto === false,
        hint: () => "Even number of truss panels (blank = Auto); keeps diagonal angle 30°–60°.",
      },
      {
        k: "stChordBMm", t: "num", l: P.type === "arch" ? "Arch Rib b (mm)" : "Chord Width b (mm)",
        ph: () => {
          if (P.type === "arch" && typeof res !== "undefined" && res && res.sk && res.sk.best) return String(Math.round(res.sk.best.b * 1000));
          return P.type === "arch" ? "1200" : "550";
        },
        show: () => (P.type === "truss" || P.type === "arch") && P.steelSecAuto === false,
      },
      {
        k: "stChordThkMm", t: "num", l: "Plate Thk tp (mm)",
        ph: () => {
          if (P.type === "arch" && typeof res !== "undefined" && res && res.sk && res.sk.best) return String(Math.round(res.sk.best.t * 1000));
          return P.type === "arch" ? "32" : "25";
        },
        show: () => (P.type === "truss" || P.type === "arch") && P.steelSecAuto === false,
      },
      {
        k: "stArchHangSpM", t: "num", l: "Hanger Spacing (m)",
        ph: () => "8.0",
        show: () => P.type === "arch" && P.steelSecAuto === false,
      },
      {
        k: "stDeckKgM2", t: "num", l: "Deck Steel Wt (kg/m²)",
        ph: () => P.type === "susp" ? "430" : "260",
        show: () => ((P.type === "cs" && P.csDeck === "comp") || P.type === "susp") && P.steelSecAuto === false,
        hint: () => "Steel deck / edge-girder self-weight (kg/m²). Leave blank for Auto.",
      },
    ]];
    if (deckIdxInSec >= 0) SECTIONS.splice(deckIdxInSec + 1, 0, steelSectionDef);
    else SECTIONS.push(steelSectionDef);

    const sGround = SECTIONS.find(s => s[0] === "Ground and seismic");
    if (sGround) {
      const soilF = sGround[2].find(f => f.k === "soil");
      if (soilF) soilF.show = () => P.groundMode !== "borehole";
      const sbcF = sGround[2].find(f => f.k === "sbcOv");
      if (sbcF) {
        sbcF.ph = () => String(P.groundMode === "borehole" ? computeBoreholeSoil(Object.assign({}, P, { sbcOv: null })).sbc : SOIL[P.soil].sbc);
        sbcF.hint = () => {
          const se = soilOf(P);
          return `Using ${f0v(se.sbc)} kPa${P.sbcOv > 0 ? " (your override)" : (se.fromBorehole ? " (Auto from Borehole Log)" : " from the stratum above")}. Leave blank for Auto.`;
        };
      }
      const phiF = sGround[2].find(f => f.k === "phiOv");
      if (phiF) {
        phiF.ph = () => String(P.groundMode === "borehole" ? computeBoreholeSoil(Object.assign({}, P, { phiOv: null })).phi : SOIL[P.soil].phi);
        phiF.hint = () => {
          const se = soilOf(P);
          return `Using φ = ${f1v(se.phi)}°${P.phiOv >= 0 && numOk(P.phiOv) ? " (your override)" : (se.fromBorehole ? " (Auto from Borehole Log)" : "")}.`;
        };
      }
      const cF = sGround[2].find(f => f.k === "cOv");
      if (cF) {
        cF.ph = () => String(P.groundMode === "borehole" ? computeBoreholeSoil(Object.assign({}, P, { cOv: null })).c : SOIL[P.soil].c);
        cF.hint = () => {
          const se = soilOf(P);
          return `Using c = ${f1v(se.c)} kPa${P.cOv >= 0 && numOk(P.cOv) ? " (your override)" : (se.fromBorehole ? " (Auto from Borehole Log)" : "")}.`;
        };
      }
      sGround[2].unshift(
        { k: "groundMode", t: "seg", l: "Soil Input", o: [["simple", "Simple"], ["borehole", "Borehole Log"]] }
      );
      sGround[2].push(
        {
          k: "gwtDepth", t: "num", l: "Water Table GWT (m)",
          ph: () => {
            const se = computeBoreholeSoil(Object.assign({}, P, { gwtDepth: null }));
            return se.gwtAuto != null ? f1v(se.gwtAuto) : (P.river ? "0.0" : "6.0");
          },
          hint: () => {
            const se = computeBoreholeSoil(Object.assign({}, P, { gwtDepth: null }));
            const src = se.fromBorehole ? "Borehole log" : (P.river ? "River bed submergence" : "Dry default");
            return `Ground Water Table below GL: Auto = ${f1v(se.gwtAuto != null ? se.gwtAuto : (P.river ? 0 : 6))} m (${src}). Leave blank for Auto.`;
          },
        },
        { k: "wind", t: "select", l: "Wind Speed Vb", num: 1, o: [[33, "33 m/s"], [39, "39 m/s"], [44, "44 m/s"], [47, "47 m/s"], [50, "50 m/s"]], show: () => !isBoxB(), hint: () => "Basic wind speed Vb per IRC:6." }
      );
    }

    const sSub = SECTIONS.find(s => s[0] === "Substructure");
    if (sSub) {
      // Hide pier controls completely on single-span / arch / box bridges (0 piers!)
      const pierF = sSub[2].find(f => f.k === "pier");
      if (pierF) pierF.show = () => !isLong() && !isBoxB() && effectiveSpanCount(P) > 1;
      // Remove legacy single 'found' dropdown visibility and show Pier vs Abutment + Abutment Type + Bearing
      const fField = sSub[2].find(f => f.k === "found");
      if (fField) fField.show = () => false;
      const fKindOf = v => v === "raft" ? "raft" : v === "open" ? "open" : v === "well" ? "well" : String(v || "").startsWith("pile") ? "pile" : "auto";
      const fselF = sSub[2].find(f => f.k === "fsel");
      if (fselF) fselF.show = () => !isBoxB() && hasPiersNow() && (P.foundPier !== "auto" || P.foundAbut !== "auto");
      sSub[2].forEach(fld => {
        const m = /^(p|a)f(B|L|T|N|Len|NW|D|Df)$/.exec(fld.k || "");
        if (!m) return;
        const w = m[1], prop = m[2];
        // v6.90.0: Eliminate literal duplicate afDf and jumping duplicate pfDf (handled canonically by unified depth controls!)
        if (prop === "Df") {
          fld.show = () => false;
          return;
        }
        // Also expose B/L/T for Pile Cap sizing (already consumed by designPier/designAbut!)
        const kinds = (prop === "B" || prop === "L" || prop === "T") ? ["raft", "open", "pile"]
          : (prop === "N" || prop === "Len") ? ["pile"] : ["well"];
        if (prop === "B") fld.l = w === "p" ? "Pier Footing B (m)" : "Abut Footing B (m)";
        if (prop === "L") fld.l = w === "p" ? "Pier Footing L (m)" : "Abut Footing L (m)";
        if (prop === "T") fld.l = w === "p" ? "Pier Footing T (m)" : "Abut Footing T (m)";
        fld.show = () => {
          const fv = w === "p" ? P.foundPier : P.foundAbut;
          if (w === "p") {
            return !isBoxB() && hasPiersNow() && fv !== "auto" && P.fsel === "p" && kinds.includes(fKindOf(fv));
          }
          return !isBoxB() && fv !== "auto" && (!hasPiersNow() || P.fsel === "a") && kinds.includes(fKindOf(fv));
        };
      });
      const fOpts = [["auto", FOUND_LABEL.auto]].concat(FOUND_OPTS.map(k => [k, FOUND_LABEL[k]]));
      const abSlCur = idx => (typeof res !== "undefined" && res && res.siteCtx && res.siteCtx.supportLevels && res.siteCtx.supportLevels.length >= 2)
        ? (idx === 0 ? res.siteCtx.supportLevels[0] : res.siteCtx.supportLevels[res.siteCtx.supportLevels.length - 1])
        : null;
      const pierSlsCur = () => (typeof res !== "undefined" && res && res.siteCtx && res.siteCtx.supportLevels && res.siteCtx.supportLevels.length >= 3)
        ? res.siteCtx.supportLevels.slice(1, -1)
        : [];
      // v6.90.0: Reorder Substructure cleanly so Pier Type is #1 (not #10!), expose pierD/pierCols/abT/abutDepthMode, and group logically!
      const baseSubRemain = sSub[2].filter(f => f && f.k !== "pier");
      const pierFKeep = pierF ? [pierF] : [];
      const newSubFields = [
        ...pierFKeep,
        {
          k: "pierD", t: "num", l: "Pier Dia / Thk (m)",
          ph: () => (typeof res !== "undefined" && res && res.pier && res.pier.best && res.pier.best.d) ? f2v(res.pier.best.d) : "1.20",
          show: () => !isLong() && !isBoxB() && hasPiersNow(),
          hint: () => "Override pier column diameter or wall thickness (0.70–3.00 m, blank = Auto). Syncs with Foundation Studio, 3D, MIDAS & CAD.",
        },
        {
          k: "pierCols", t: "select", l: "Pier Columns",
          o: [[null, "Auto"], [2, "2 Cols"], [3, "3 Cols"], [4, "4 Cols"], [5, "5 Cols"], [6, "6 Cols"]],
          show: () => !isLong() && !isBoxB() && hasPiersNow() && P.pier === "multi",
          hint: () => "Multi-column pier count across deck width (Stage-1, 3D & CAD).",
        },
        { k: "abutType", t: "select", l: "Abutment Type", o: [["wall", "Solid Wall"], ["spill", "Spill-Through"], ["counterfort", "Counterfort"]], show: () => !isBoxB(), hint: () => "Cantilever solid wall, open spill-through, or counterfort (>7 m)." },
        {
          k: "abT", t: "num", l: "Abut Stem Thk (m)",
          ph: () => (typeof res !== "undefined" && res && res.ab && res.ab.ts) ? f2v(res.ab.ts) : "1.10",
          show: () => !isBoxB(),
          hint: () => "Override abutment stem thickness (0.60–2.50 m, blank = Auto). Syncs with Foundation Studio, 3D, MIDAS & CAD.",
        },
        { k: "foundPier", t: "select", l: "Pier Foundation", o: fOpts, show: () => hasPiersNow() },
        { k: "foundAbut", t: "select", l: "Abutment Foundation", o: fOpts, show: () => !isBoxB() },
        {
          k: "pierCapTopMode",
          t: "seg",
          l: "Pier Cap Level",
          o: [["auto", "Auto"], ["uniform", "Uniform"], ["individual", "Per-Pier"]],
          show: () => !isBoxB() && hasPiersNow(),
          hint: () => {
            const ps = pierSlsCur();
            if (P.pierCapTopMode === "individual") {
              return ps.length
                ? `Set each pier (P1..P${ps.length}) Shaft Height OR Pile Cap Top RL/Depth independently below — Road FRL stays unchanged!`
                : "Set individual pier height or pile cap top RL per pier without changing FRL.";
            }
            if (P.pierCapTopMode === "uniform") {
              const p0 = ps[0];
              return p0
                ? `Manual uniform Pier Height active (Pier H = ${f2v(p0.pier_shaft_h_m)} m · Cap Top RL = ${f2v(p0.cap_top_rl_m)} m · FRL ${f2v(p0.frl_m)} m unchanged).`
                : "Enter Pier Shaft Height (m), Pile Cap Depth below GL (m), or Pile Cap Top RL (m) without changing FRL.";
            }
            const p0 = ps[0];
            return p0
              ? `Auto cap level (${ps.map(s => `${s.name}: H ${f1v(s.pier_shaft_h_m)}m / Cap RL ${f2v(s.cap_top_rl_m)}`).join(" · ")}). Switch to Uniform or Per-Pier to change Pier Height independently of Pile Depth & FRL.`
              : "Controls where Pier ends (Pile Cap / Well Cap Top RL) vs where Piles begin — without changing FRL.";
          },
        },
        {
          k: "pfShaftH",
          t: "num",
          l: "Pier Shaft H (m)",
          show: () => !isBoxB() && hasPiersNow() && P.pierCapTopMode === "uniform",
          ph: () => { const ps = pierSlsCur(); return ps[0] && numOk(ps[0].pier_shaft_h_m) ? f2v(ps[0].pier_shaft_h_m) : "6.00"; },
          hint: () => {
            const ps = pierSlsCur();
            return ps[0]
              ? `Clear pier shaft height from Pier Cap bottom (${f2v(ps[0].z_cap_bot_m)} m) down to Pile Cap / Footing top — keeps Road FRL (${f2v(ps[0].frl_m)} m) fixed!`
              : "Direct clear Pier Shaft Height (m) without changing Road FRL.";
          },
        },
        {
          k: "pfCapBelow",
          t: "num",
          l: "Cap Below GL (m)",
          show: () => !isBoxB() && hasPiersNow() && P.pierCapTopMode === "uniform",
          ph: () => { const ps = pierSlsCur(); return ps[0] && numOk(ps[0].cap_below_gl_m) ? f2v(ps[0].cap_below_gl_m) : "0.00"; },
          hint: () => "Depth of Pile Cap / Well Cap top below GL/bed (positive = buried below bed, lengthening Pier; negative = elevated above bed).",
        },
        {
          k: "pfCapRl",
          t: "num",
          l: "Cap Top RL (m)",
          show: () => !isBoxB() && hasPiersNow() && P.pierCapTopMode === "uniform",
          ph: () => { const ps = pierSlsCur(); return ps[0] && ps[0].cap_top_rl_m != null ? f2v(ps[0].cap_top_rl_m) : ""; },
          hint: () => "Optional explicit Reduced Level (RL) of Pile Cap / Foundation Top for all piers (FRL unchanged).",
        },
        {
          k: "pierDepthMode",
          t: "seg",
          l: "Pier Founding Mode",
          o: [["auto", "Auto"], ["uniform", "Uniform"], ["individual", "Per-Pier"]],
          show: () => !isBoxB() && hasPiersNow(),
          hint: () => {
            const ps = pierSlsCur();
            if (P.pierDepthMode === "individual") {
              return ps.length
                ? `Edit each pier (P1..P${ps.length}) depth or Founding RL independently below — independent of scour.`
                : "Set individual founding depth or RL for each pier independently.";
            }
            if (P.pierDepthMode === "uniform") {
              const p0 = ps[0];
              return p0
                ? `Manual uniform pier control active (active Df = ${f2v(p0.eff_df_m)} m, FL = ${f2v(p0.founding_rl_m)} m). Works for Auto, Open, Raft, Well & Pile.`
                : "Enter manual Pier Founding Depth (m) or Founding RL (m) directly.";
            }
            const p0 = ps[0];
            return p0
              ? `Auto IRC:78 depth active (${ps.map(s => `${s.name}: Df ${f1v(s.eff_df_m)}m / FL ${f2v(s.founding_rl_m)}`).join(" · ")}). Switch to Uniform or Per-Pier to override.`
              : "Auto calculates pier depth from IRC:78 scour & embedment; switch to Uniform or Per-Pier to set directly.";
          },
        },
        {
          k: "pfDf",
          t: "num",
          l: "Pier Depth Df (m)",
          show: () => !isBoxB() && hasPiersNow() && P.pierDepthMode === "uniform",
          ph: () => { const ps = pierSlsCur(); return ps[0] && numOk(ps[0].eff_df_m) ? f2v(ps[0].eff_df_m) : "5.00"; },
          hint: () => {
            const ps = pierSlsCur();
            const reqDf = ps[0] && ps[0].req_founding_rl_m != null ? +(ps[0].gl_m - ps[0].req_founding_rl_m).toFixed(2) : null;
            return reqDf != null
              ? `Total depth below GL/bed (overrides scour auto-depth; IRC:78 req ≥ ${f2v(reqDf)} m). Blank = use RL/Auto.`
              : "Total pier foundation depth below GL/bed (m). Overrides scour depth for Open, Raft, Well & Pile.";
          },
        },
        {
          k: "pfRl",
          t: "num",
          l: "Pier Founding RL (m)",
          show: () => !isBoxB() && hasPiersNow() && P.pierDepthMode === "uniform",
          ph: () => { const ps = pierSlsCur(); return ps[0] && ps[0].founding_rl_m != null ? f2v(ps[0].founding_rl_m) : ""; },
          hint: () => {
            const ps = pierSlsCur();
            return ps[0] && ps[0].req_founding_rl_m != null
              ? `Optional explicit Founding RL for all piers (takes priority over Depth; req ≤ RL ${f2v(ps[0].req_founding_rl_m)} m).`
              : "Optional explicit Founding RL for all piers (m). Blank = computed from Depth below GL.";
          },
        },
        {
          k: "abutRiverAware",
          t: "seg",
          l: "Abutment River Rule",
          o: [[true, "Smart (Bank/River)"], [false, "Uniform Scour"]],
          show: () => !isBoxB() && !!P.river,
          hint: () => {
            if (P.abutRiverAware === false) {
              return "Disabled (Legacy): applies uniform river scour check (1.27×d_sm / 2.0×d_sm) to both A1 & A2 identically to previous builds.";
            }
            const s1 = abSlCur(0), s2 = abSlCur(1);
            if (s1 && s2) {
              return `IRC:78 Smart: A1 ${s1.abut_pos_label || "—"} (Req ≤ RL ${s1.req_founding_rl_m != null ? f2v(s1.req_founding_rl_m) : "—"} m) · A2 ${s2.abut_pos_label || "—"} (Req ≤ RL ${s2.req_founding_rl_m != null ? f2v(s2.req_founding_rl_m) : "—"} m).`;
            }
            return "Checks A1 (Left) & A2 (Right) founding levels independently based on Inside vs Outside river position.";
          },
        },
        {
          k: "abutPosL",
          t: "seg",
          l: "A1 River Position",
          o: [["auto", "Auto"], ["inside", "In River"], ["outside", "Dry Bank"]],
          show: () => !isBoxB() && !!P.river && P.abutRiverAware !== false,
          hint: () => {
            const s1 = abSlCur(0);
            return s1 ? `A1 active: ${s1.abut_pos_label || "—"} (GL ${f2v(s1.gl_m)} m${s1.bank_setback_m ? `, setback ${f1v(s1.bank_setback_m)} m` : ""}).` : "Auto detects from Survey GL vs HFL.";
          },
        },
        {
          k: "abutPosR",
          t: "seg",
          l: "A2 River Position",
          o: [["auto", "Auto"], ["inside", "In River"], ["outside", "Dry Bank"]],
          show: () => !isBoxB() && !!P.river && P.abutRiverAware !== false,
          hint: () => {
            const s2 = abSlCur(1);
            return s2 ? `A2 active: ${s2.abut_pos_label || "—"} (GL ${f2v(s2.gl_m)} m${s2.bank_setback_m ? `, setback ${f1v(s2.bank_setback_m)} m` : ""}).` : "Auto detects from Survey GL vs HFL.";
          },
        },
        {
          k: "abutDepthMode",
          t: "seg",
          l: "Abut Founding Mode",
          o: [["auto", "Auto"], ["uniform", "Uniform Df"], ["individual", "A1 & A2 RLs"]],
          show: () => !isBoxB(),
          hint: () => "Choose Auto IRC:78 depth, Uniform Depth below GL, or independent A1 (Left) & A2 (Right) Founding RLs.",
        },
        {
          k: "afDf",
          t: "num",
          l: "Abut Depth Df (m)",
          show: () => !isBoxB() && (P.abutDepthMode === "uniform" || numOk(P.afDf)),
          ph: () => { const s1 = abSlCur(0); return s1 && numOk(s1.eff_df_m) ? f2v(s1.eff_df_m) : "3.00"; },
          hint: () => "Uniform manual abutment founding depth below GL (m) for Open, Raft, Well & Pile. Blank = Auto or A1/A2 RL.",
        },
        {
          k: "afRlL",
          t: "num",
          l: "A1 Founding RL (m)",
          show: () => !isBoxB() && (!P.river || P.abutRiverAware !== false) && (P.abutDepthMode === "individual" || numOk(P.afRlL) || numOk(P.afRlR)),
          ph: () => { const s1 = abSlCur(0); return s1 && s1.founding_rl_m != null ? f2v(s1.founding_rl_m) : ""; },
          hint: () => { const s1 = abSlCur(0); return s1 && s1.req_founding_rl_m != null ? `Blank = auto from depth. Required ≤ RL ${f2v(s1.req_founding_rl_m)} m.` : "Optional explicit Founding RL on Left side (A1)."; },
        },
        {
          k: "afRlR",
          t: "num",
          l: "A2 Founding RL (m)",
          show: () => !isBoxB() && (!P.river || P.abutRiverAware !== false) && (P.abutDepthMode === "individual" || numOk(P.afRlL) || numOk(P.afRlR)),
          ph: () => { const s2 = abSlCur(1); return s2 && s2.founding_rl_m != null ? f2v(s2.founding_rl_m) : ""; },
          hint: () => { const s2 = abSlCur(1); return s2 && s2.req_founding_rl_m != null ? `Blank = auto from depth. Required ≤ RL ${f2v(s2.req_founding_rl_m)} m.` : "Optional explicit Founding RL on Right side (A2)."; },
        },
        ...baseSubRemain,
        {
          k: "brgType",
          t: "select",
          l: "Bearing Type",
          o: [["auto", "Auto (IRC:83)"], ["elastomeric", "Elastomeric"], ["pot_ptfe", "POT-PTFE"], ["spherical", "Spherical"]],
          show: () => !isBoxB(),
          hint: () => {
            const bt = String(P.brgType || "auto").toLowerCase();
            const eff = bt === "auto" ? ((+P.L || 25) >= 22 || ["psci", "box", "splate", "sbox", "truss", "arch", "cs", "extra", "susp"].includes(P.type) ? "pot_ptfe" : "elastomeric") : bt;
            if (eff === "elastomeric") return "Active: IRC:83 Part II Laminated Elastomeric Pad (500×340×80 mm) on 680×680×270 mm Pedestal (350 mm stack) — 3D & BOQ synced live.";
            if (eff === "spherical") return "Active: IRC:83 Part IV Spherical Calotte Bearing (680×680×190 mm bronze/PTFE dome) on 950×950×235 mm Pedestal (425 mm stack) — 3D & BOQ synced live.";
            return "Active: IRC:83 Part III POT-PTFE Steel Drum Bearing (600×600×140 mm) on 900×900×210/285 mm Pedestal (SUB01 350/425 mm stack) — 3D & BOQ synced live.";
          },
        },
        { k: "approachSlab", t: "seg", l: "Approach Slabs", o: [[true, "Include"], [false, "Exclude"]], show: () => !isBoxB() || (+P.cover || 0) < 0.5, hint: () => "2 × 3.5 m RCC approach slabs behind abutments." }
      ];
      sSub[2].length = 0;
      newSubFields.forEach(f => sSub[2].push(f));
    }

    const sMat = SECTIONS.find(s => s[0] === "Concrete grades");
    if (sMat) {
      const fG = sMat[2].find(f => f.k === "fckG");
      if (fG) {
        fG.o = GRADES([25, 30, 35, 40, 45, 50, 55, 60]);
        // Hide Girder/Box concrete grade completely when ANY steel bridge (incl. arch, susp, cs-comp) is selected!
        fG.show = () => !isSteelBridge(P) && !isBoxB();
      }
      const fD = sMat[2].find(f => f.k === "fckD");
      if (fD) {
        fD.o = GRADES([25, 30, 35, 40, 45, 50]);
        // Hide Deck Slab concrete grade on Suspension (orthotropic steel box deck) and Box Culvert
        fD.show = () => !isBoxB() && P.type !== "susp";
      }
      sMat[2].filter(f => f.k === "fckS").forEach(fS => {
        fS.o = GRADES([25, 30, 35, 40, 45, 50, 55, 60]);
      });
      sMat[2].push(
        {
          k: "exposure", t: "select", l: "Exposure (IRC:112)",
          o: [["moderate", "Moderate (min M30/M35)"], ["severe", "Severe (min M35/M40)"], ["very_severe", "Very Severe (min M40)"], ["extreme", "Extreme (min M45)"]],
          hint: () => "Raising exposure auto-bumps lower grades to IRC:112 Table 14.2 minimum (higher manual grades stay preserved).",
        },
        {
          k: "fciRatio", t: "select", num: 1,
          l: "Transfer Ratio f_ci/f_ck",
          o: [[0.75, "0.75 · f_ck (7-day)"], [0.80, "0.80 · f_ck (Standard)"], [0.85, "0.85 · f_ck (14-day)"], [0.90, "0.90 · f_ck (21-day)"]],
          show: () => P.type === "psci" || P.type === "box",
          hint: () => {
            const fck = +P.fckG || 45, r0 = clamp(numOk(P.fciRatio) ? +P.fciRatio : 0.80, 0.65, 0.98), fci = +(r0 * fck).toFixed(1);
            return `Prestress release strength f_ci = ${fci} MPa → IRC:112 Cl. 7.9.2 transfer limit = 0.50·f_ci = ${(0.50 * fci).toFixed(2)} MPa.`;
          },
        },
        {
          k: "rebarGrade", t: "seg",
          l: "Rebar Grade",
          o: [["Fe500D", "Fe 500D"], ["Fe550D", "Fe 550D"]],
          hint: () => isSteelBridge(P) ? "Used for RCC deck slab, piers, abutments & foundations." : "Used for all RCC girders, slab, piers, abutments & foundations.",
        }
      );
    }

    SECTIONS.push(["MIDAS / Detailed Defaults", false, [
      { k: "midasOverhang", t: "num", l: "Span Overhang (m)", ph: () => "0.60", show: () => !isBoxB(), hint: () => "Span end overhang c/c EJ to Bearing (m)." },
      {
        k: "midasRestraint", t: "select", l: "Bearing Restraint",
        o: [["auto", "Auto (Fix A1 / Guided A2)"], ["elastomeric_spring", "Elastomeric Springs"], ["continuous_fixed", "Fixed Centre / Guided Ends"]],
        show: () => !isBoxB() && hasPiersNow(),
      },
      {
        k: "midasRestraint", t: "select", l: "Bearing Restraint",
        o: [["auto", "Auto (Fix A1 / Guided A2)"], ["elastomeric_spring", "Elastomeric Springs"]],
        show: () => !isBoxB() && !hasPiersNow(),
      },
      { k: "midasDeltaT", t: "num", l: "Thermal ±ΔT (°C)", ph: () => "20", show: () => !isBoxB(), hint: () => "IRC:6 thermal load range ±ΔT (°C)." },
      { k: "midasDiaph", t: "num", l: "Diaphragms", ph: () => "0", show: () => !isBoxB(), hint: () => "Intermediate diaphragms count (0 = Auto)." },
      { k: "midasWcMm", t: "num", l: "Wearing Coat (mm)", ph: () => "65", show: () => !isBoxB() },
      { k: "midasPedBrgH", t: "num", l: "Pedestal + Brg H (m)", ph: () => "0.55", show: () => !isBoxB() },
      { k: "curveRadius", t: "num", l: "Curve Radius R (m)", ph: () => "0", show: () => !isBoxB(), hint: () => "Horizontal curve radius R (0 = Straight)." },
      {
        k: "superelevPct", t: "num", l: "Crossfall / Camber (%)", ph: () => "2.5",
        show: () => !isBoxB(),
        hint: () => P.curveRadius > 0 ? `Curved alignment (R = ${f0v(P.curveRadius)} m): IRC:73 superelevation (max 7%).` : "Straight bridge: normal carriageway camber (2.5% standard).",
      },
    ]]);
  }

  // ---------- 7. Interactive Widgets inside #inputs + Toolbar Sample/Upload ----------
  function ensureSampleSurveyData() {
    if (!Array.isArray(P.surveyPts) || P.surveyPts.length < 2) {
      P.surveyPts = JSON.parse(JSON.stringify(SAMPLE_SURVEY_PTS));
    }
  }
  function ensureSampleBoreholeData() {
    if (!Array.isArray(P.boreholeLayers) || !P.boreholeLayers.length) {
      P.boreholeLayers = JSON.parse(JSON.stringify(SAMPLE_BOREHOLE));
    }
  }

  const _origRenderInputs = typeof renderInputs === "function" ? renderInputs : null;
  if (_origRenderInputs) {
    window.renderInputs = function renderInputs() {
      // Preserve active range/number input focus & prevent detaching a slider mid-drag (e.g. Skew angle)
      const _ae = document.activeElement;
      const _inInputs = Boolean(_ae && _ae.closest && _ae.closest("#inputs"));
      const _activeKey = _inInputs && _ae.dataset ? _ae.dataset.k : "";
      const _activeType = _inInputs ? _ae.type : "";
      const _nonStructuralRange = _activeType === "range" && _activeKey && !["spans", "spanMode", "typeMode", "incline", "apprSpans", "centerSpans"].includes(_activeKey);
      if (_nonStructuralRange && (_ae.matches && _ae.matches(":active"))) {
        if (typeof patchHints === "function") patchHints();
        return;
      }
      _origRenderInputs();
      // Relabel Concrete grades header visually
      const matDet = document.querySelector('#inputs details[data-sec="Concrete grades"] > summary');
      if (matDet) matDet.textContent = "Materials & Exposure";

      // 7a. Crossing Survey Table Widget (skip on box culvert)
      const crossDet = document.querySelector('#inputs details[data-sec="Crossing"]');
      if (crossDet && P.crossingMode === "survey" && !isBoxB()) {
        ensureSampleSurveyData();
        const box = document.createElement("div");
        box.className = "dl-subwidget";
        box.innerHTML = `
          <div class="dl-sw-hdr"><span>River / Valley Cross-Section (${P.surveyPts.length} pts)</span>
            <span style="display:flex;gap:4px">
              <button type="button" class="linkbtn" data-sw-act="survey-sample">Sample</button>
              <button type="button" class="linkbtn" data-sw-act="survey-add">+Row</button>
            </span>
          </div>
          <div class="dl-sw-scroll"><table class="dl-sw-tab">
            <tr><th>Ch (m)</th><th>Bed/GL</th><th>FRL</th><th></th></tr>
            ${P.surveyPts.map((pt, i) => `<tr>
              <td><input type="number" step="0.5" data-pt-i="${i}" data-pt-k="ch" value="${pt.ch}"></td>
              <td><input type="number" step="0.1" data-pt-i="${i}" data-pt-k="gl" value="${pt.gl}"></td>
              <td><input type="number" step="0.1" data-pt-i="${i}" data-pt-k="frl" value="${pt.frl ?? ""}" placeholder="${P.frl ?? ""}"></td>
              <td><button type="button" class="linkbtn" data-sw-act="survey-del" data-i="${i}">&times;</button></td>
            </tr>`).join("")}
          </table></div>`;
        box.addEventListener("input", e => {
          e.stopPropagation();
          const t = e.target;
          if (t.dataset.ptI != null) {
            const idx = +t.dataset.ptI, k = t.dataset.ptK, v = parseFloat(t.value);
            if (P.surveyPts[idx]) {
              P.surveyPts[idx][k] = Number.isFinite(v) ? v : null;
              if (k === "frl") {
                const frls = P.surveyPts.map(pt => pt.frl).filter(numOk).map(Number);
                if (frls.length === P.surveyPts.length && Math.max(...frls) - Math.min(...frls) <= 1e-4) {
                  P.frl = +frls[0];
                  const frlInp = document.querySelector('#inputs input[data-k="frl"]');
                  if (frlInp) frlInp.value = String(P.frl);
                }
              }
              if (P.spanAuto && P.crossingMode === "survey") {
                applyAutoSpanLayout(P);
                syncSpanControlsDom();
              }
              if (P.rwType !== "none" && P.rwAuto !== false) {
                applyAutoRwFromSurvey(P);
                syncRwControlsDom();
              }
              schedule();
            }
          }
        });
        box.addEventListener("change", e => e.stopPropagation());
        box.addEventListener("click", e => {
          const btn = e.target.closest("[data-sw-act]");
          if (!btn) return;
          e.stopPropagation();
          const act = btn.dataset.swAct;
          if (act === "survey-sample") {
            P.surveyPts = JSON.parse(JSON.stringify(SAMPLE_SURVEY_PTS)); P.frl = 109.5; P.hfl = 105.2; P.lwl = 101.0; P.dischargeQ = 420; P.siltF = 1.1; P.afflux = null; P.waterwayMinOv = null;
            if (P.spanAuto) applyAutoSpanLayout(P);
            if (P.rwType !== "none" && P.rwAuto !== false) applyAutoRwFromSurvey(P);
            calc(); renderInputs();
          } else if (act === "survey-add") {
            const last = P.surveyPts[P.surveyPts.length - 1] || { ch: 0, gl: 100, frl: 109 }; P.surveyPts.push({ ch: +(last.ch + 10).toFixed(1), gl: last.gl, frl: last.frl, remark: "" });
            if (P.spanAuto) applyAutoSpanLayout(P);
            if (P.rwType !== "none" && P.rwAuto !== false) applyAutoRwFromSurvey(P);
            calc(); renderInputs();
          } else if (act === "survey-del" && P.surveyPts.length > 2) {
            P.surveyPts.splice(+btn.dataset.i, 1);
            if (P.spanAuto) applyAutoSpanLayout(P);
            if (P.rwType !== "none" && P.rwAuto !== false) applyAutoRwFromSurvey(P);
            calc(); renderInputs();
          }
        });
        crossDet.appendChild(box);
      }

      // 7b. Approach Retaining Wall Auto-Suggest Card (skip on box culvert)
      const rwDet = document.querySelector('#inputs details[data-sec="Approach retaining walls"]');
      if (rwDet && !isBoxB() && res && res.siteCtx && res.siteCtx.approachSuggestion) {
        const sg = res.siteCtx.approachSuggestion;
        const card = document.createElement("div");
        card.className = "dl-sw-suggest";
        card.innerHTML = `<div><b>Survey Approach Fill Detected:</b> L ${sg.leftMax} m, R ${sg.rightMax} m &rarr; Suggests <b>${sg.rwType.toUpperCase()}</b> wall (H ≈ ${sg.rwH} m, L ≈ ${sg.rwLen} m).</div>
          <button type="button" class="m-btn sm primary" id="dl-apply-rw-sug" style="margin-top:5px">Apply Survey Wall Suggestion</button>`;
        rwDet.appendChild(card);
        const btnRwSug = card.querySelector("#dl-apply-rw-sug");
        if (btnRwSug) {
          btnRwSug.onclick = e => {
            e.stopPropagation();
            P.rwType = sg.rwType; P.rwAuto = true; P.rwH = sg.rwH; P.rwLen = sg.rwLen;
            calc(); renderInputs(); renderBody();
          };
        }
      }

      // 7c. Ground & Seismic Borehole Log Widget
      const gDet = document.querySelector('#inputs details[data-sec="Ground and seismic"]');
      if (gDet && P.groundMode === "borehole") {
        ensureSampleBoreholeData();
        const box = document.createElement("div");
        box.className = "dl-subwidget";
        box.innerHTML = `
          <div class="dl-sw-hdr"><span>Borehole Strata (${P.boreholeLayers.length} layers)</span>
            <span style="display:flex;gap:4px">
              <button type="button" class="linkbtn" data-sw-act="bh-sample">Sample</button>
              <button type="button" class="linkbtn" data-sw-act="bh-add">+Layer</button>
            </span>
          </div>
          <div class="dl-sw-scroll"><table class="dl-sw-tab">
            <tr><th>From</th><th>To</th><th>N</th><th>SBC</th><th>φ</th><th>Type</th></tr>
            ${P.boreholeLayers.map((l, i) => `<tr>
              <td><input type="number" step="0.5" data-bh-i="${i}" data-bh-k="from_m" value="${l.from_m}"></td>
              <td><input type="number" step="0.5" data-bh-i="${i}" data-bh-k="to_m" value="${l.to_m}"></td>
              <td><input type="number" step="1" data-bh-i="${i}" data-bh-k="spt_n" value="${l.spt_n ?? ""}"></td>
              <td><input type="number" step="10" data-bh-i="${i}" data-bh-k="sbc" value="${l.sbc ?? ""}"></td>
              <td><input type="number" step="1" data-bh-i="${i}" data-bh-k="phi" value="${l.phi ?? ""}"></td>
              <td><input type="text" data-bh-i="${i}" data-bh-k="type" value="${esc(l.type || "")}" style="min-width:74px"></td>
            </tr>`).join("")}
          </table></div>`;
        box.addEventListener("input", e => {
          e.stopPropagation();
          const t = e.target;
          if (t.dataset.bhI != null) {
            const idx = +t.dataset.bhI, k = t.dataset.bhK;
            if (P.boreholeLayers[idx]) {
              P.boreholeLayers[idx][k] = k === "type" ? t.value : (Number.isFinite(parseFloat(t.value)) ? parseFloat(t.value) : null);
              schedule();
            }
          }
        });
        box.addEventListener("change", e => e.stopPropagation());
        box.addEventListener("click", e => {
          const btn = e.target.closest("[data-sw-act]");
          if (!btn) return;
          e.stopPropagation();
          if (btn.dataset.swAct === "bh-sample") { P.boreholeLayers = JSON.parse(JSON.stringify(SAMPLE_BOREHOLE)); P.gwtDepth = null; calc(); renderInputs(); }
          else if (btn.dataset.swAct === "bh-add") { const l = P.boreholeLayers[P.boreholeLayers.length - 1] || { to_m: 0 }; P.boreholeLayers.push({ support: "All", from_m: l.to_m, to_m: l.to_m + 5, type: "Dense Sand", spt_n: 35, gam: 19, phi: 34, c: 0, sbc: 350, rqd: null, gwt: P.gwtDepth }); calc(); renderInputs(); }
        });
        gDet.appendChild(box);
      }
      // 7d-0. K-108 Per-Pier Independent Pier Height / Pile Cap Top RL Editor Widget inside Substructure
      const subDet = document.querySelector('#inputs details[data-sec="Substructure"]');
      if (subDet && !isBoxB() && hasPiersNow() && P.pierCapTopMode === "individual") {
        const slsCapCur = (typeof res !== "undefined" && res && res.siteCtx && Array.isArray(res.siteCtx.supportLevels) && res.siteCtx.supportLevels.length >= 3)
          ? res.siteCtx.supportLevels.slice(1, -1)
          : Array.from({ length: Math.max(1, effectiveSpanCount(P) - 1) }, (_, idx) => ({
            name: `P${idx + 1}`, gl_m: 0, cap_top_rl_m: 0, cap_below_gl_m: 0, pier_shaft_h_m: 6.0, pile_len_below_cap_m: null,
          }));
        if (!P.pierCapTops || typeof P.pierCapTops !== "object") P.pierCapTops = {};
        const cBox = document.createElement("div");
        cBox.className = "dl-subwidget";
        cBox.id = "dl-per-pier-captop-widget";
        const renderCapRowsHtml = () => slsCapCur.map(sl => {
          const nm = sl.name;
          const ov = (P.pierCapTops && P.pierCapTops[nm]) || {};
          const shVal = numOk(ov.shaftH) ? ov.shaftH : "";
          const cbVal = numOk(ov.capBelow) ? ov.capBelow : "";
          const crVal = numOk(ov.capRl) ? ov.capRl : "";
          const shPh = numOk(sl.pier_shaft_h_m) ? f2v(sl.pier_shaft_h_m) : "";
          const cbPh = numOk(sl.cap_below_gl_m) ? f2v(sl.cap_below_gl_m) : "";
          const crPh = numOk(sl.cap_top_rl_m) ? f2v(sl.cap_top_rl_m) : "";
          const plTxt = sl.pile_len_below_cap_m != null
            ? `<span style="color:#0369a1;font-weight:700;font-size:var(--dl-fs-micro,11px)">${f1v(sl.pile_len_below_cap_m)}m</span>`
            : `<span style="color:var(--ink2,#64748b);font-size:var(--dl-fs-micro,11px)">Pad</span>`;
          return `<tr data-cap-row="${esc(nm)}">
            <td><b>${esc(nm)}</b><div style="font-size:var(--dl-fs-micro,11px);color:var(--ink2,#64748b)">GL ${f1v(sl.gl_m)}</div></td>
            <td><input type="text" inputmode="decimal" data-cap-nm="${esc(nm)}" data-cap-k="shaftH" value="${shVal}" placeholder="${shPh}" style="width:52px"></td>
            <td><input type="text" inputmode="decimal" data-cap-nm="${esc(nm)}" data-cap-k="capBelow" value="${cbVal}" placeholder="${cbPh}" style="width:52px"></td>
            <td><input type="text" inputmode="decimal" data-cap-nm="${esc(nm)}" data-cap-k="capRl" value="${crVal}" placeholder="${crPh}" style="width:60px"></td>
            <td style="text-align:center" data-cap-pl="${esc(nm)}">${plTxt}</td>
          </tr>`;
        }).join("");
        cBox.innerHTML = `
          <div class="dl-sw-hdr"><span>Per-Pier Height &amp; Pile Cap Top (${slsCapCur.length} ${slsCapCur.length === 1 ? "pier" : "piers"})</span>
            <span style="display:flex;gap:4px">
              <button type="button" class="linkbtn" data-sw-act="cap-copy-p1" title="Copy P1 Pier Height / Cap Top to all piers">Copy P1→All</button>
              <button type="button" class="linkbtn" data-sw-act="cap-reset">Reset Auto</button>
            </span>
          </div>
          <div class="dl-sw-scroll"><table class="dl-sw-tab">
            <tr><th>Pier</th><th>Pier H (m)</th><th>Below GL</th><th>Cap RL (m)</th><th>Pile L</th></tr>
            ${renderCapRowsHtml()}
          </table></div>
          <div style="font-size:var(--dl-fs-label,12px);color:var(--ink2,#64748b);margin-top:4px;line-height:1.35">Enter <b>Pier H</b>, <b>Below GL</b>, or <b>Cap RL</b> — Road FRL stays fixed.</div>`;
        cBox.addEventListener("input", e => {
          e.stopPropagation();
          const t = e.target;
          const nm = t && t.dataset && t.dataset.capNm;
          const ck = t && t.dataset && t.dataset.capK;
          if (!nm || !ck) return;
          if (!P.pierCapTops || typeof P.pierCapTops !== "object") P.pierCapTops = {};
          const raw = String(t.value || "").trim();
          if (raw === "-" || raw === "." || raw === "-.") return;
          if (!raw) {
            if (P.pierCapTops[nm]) {
              P.pierCapTops[nm][ck] = null;
              if (!numOk(P.pierCapTops[nm].shaftH) && !numOk(P.pierCapTops[nm].capBelow) && !numOk(P.pierCapTops[nm].capRl)) {
                delete P.pierCapTops[nm];
              }
            }
          } else {
            const x = parseFloat(raw);
            if (!Number.isFinite(x)) return;
            if (ck === "shaftH" && x <= 0) return;
            P.pierCapTops[nm] = {
              shaftH: ck === "shaftH" ? x : null,
              capBelow: ck === "capBelow" ? x : null,
              capRl: ck === "capRl" ? x : null,
            };
            ["shaftH", "capBelow", "capRl"].forEach(otherK => {
              if (otherK === ck) return;
              const oppInp = cBox.querySelector(`input[data-cap-nm="${nm}"][data-cap-k="${otherK}"]`);
              if (oppInp) oppInp.value = "";
            });
          }
          P._auto = false;
          if (typeof calc === "function") calc();
          const latestSls = (typeof res !== "undefined" && res && res.siteCtx && Array.isArray(res.siteCtx.supportLevels))
            ? res.siteCtx.supportLevels.slice(1, -1) : [];
          latestSls.forEach(sl2 => {
            const shI = cBox.querySelector(`input[data-cap-nm="${sl2.name}"][data-cap-k="shaftH"]`);
            const cbI = cBox.querySelector(`input[data-cap-nm="${sl2.name}"][data-cap-k="capBelow"]`);
            const crI = cBox.querySelector(`input[data-cap-nm="${sl2.name}"][data-cap-k="capRl"]`);
            const plC = cBox.querySelector(`[data-cap-pl="${sl2.name}"]`);
            if (shI && numOk(sl2.pier_shaft_h_m)) shI.placeholder = f2v(sl2.pier_shaft_h_m);
            if (cbI && numOk(sl2.cap_below_gl_m)) cbI.placeholder = f2v(sl2.cap_below_gl_m);
            if (crI && numOk(sl2.cap_top_rl_m)) crI.placeholder = f2v(sl2.cap_top_rl_m);
            if (plC) {
              plC.innerHTML = sl2.pile_len_below_cap_m != null
                ? `<span style="color:#0369a1;font-weight:700;font-size:var(--dl-fs-micro,11px)">${f1v(sl2.pile_len_below_cap_m)}m</span>`
                : `<span style="color:var(--ink2,#64748b);font-size:var(--dl-fs-micro,11px)">Pad</span>`;
            }
          });
        });
        cBox.addEventListener("change", e => e.stopPropagation());
        cBox.addEventListener("click", e => {
          const btn = e.target.closest("[data-sw-act]");
          if (!btn) return;
          e.stopPropagation();
          const act = btn.dataset.swAct;
          if (act === "cap-reset") {
            P.pierCapTops = {};
            P.pfShaftH = null;
            P.pfCapBelow = null;
            P.pfCapRl = null;
            calc(); renderInputs();
          } else if (act === "cap-copy-p1") {
            const src = (P.pierCapTops && P.pierCapTops.P1) || (slsCapCur[0] && numOk(slsCapCur[0].pier_shaft_h_m) ? { shaftH: slsCapCur[0].pier_shaft_h_m, capBelow: null, capRl: null } : null);
            if (src) {
              P.pierCapTops = {};
              slsCapCur.forEach(sl => { P.pierCapTops[sl.name] = Object.assign({}, src); });
              P._auto = false;
              calc(); renderInputs();
            }
          }
        });
        const capModeBtn = subDet.querySelector('button[data-k="pierCapTopMode"]');
        const capModeFld = capModeBtn && (capModeBtn.closest(".fld, .field, .f, .ctrl, .row") || (capModeBtn.parentElement && capModeBtn.parentElement.parentElement));
        if (capModeFld && capModeFld.parentNode && capModeFld !== subDet) {
          capModeFld.parentNode.insertBefore(cBox, capModeFld.nextSibling);
        } else {
          subDet.appendChild(cBox);
        }
      }
      // 7d. K-104 Per-Pier Independent Founding Depth / RL Editor Widget inside Substructure
      if (subDet && !isBoxB() && hasPiersNow() && P.pierDepthMode === "individual") {
        const slsCur = (typeof res !== "undefined" && res && res.siteCtx && Array.isArray(res.siteCtx.supportLevels) && res.siteCtx.supportLevels.length >= 3)
          ? res.siteCtx.supportLevels.slice(1, -1)
          : Array.from({ length: Math.max(1, effectiveSpanCount(P) - 1) }, (_, idx) => ({
            name: `P${idx + 1}`, gl_m: 0, founding_rl_m: null, eff_df_m: null, req_founding_rl_m: null,
          }));
        if (!P.pierDepths || typeof P.pierDepths !== "object") P.pierDepths = {};
        const pBox = document.createElement("div");
        pBox.className = "dl-subwidget";
        pBox.id = "dl-per-pier-depth-widget";
        const renderPierRowsHtml = () => slsCur.map(sl => {
          const nm = sl.name;
          const ov = (P.pierDepths && P.pierDepths[nm]) || {};
          const dfVal = numOk(ov.df) ? ov.df : "";
          const rlVal = numOk(ov.rl) ? ov.rl : "";
          const dfPh = numOk(sl.eff_df_m) ? f2v(sl.eff_df_m) : "";
          const rlPh = numOk(sl.founding_rl_m) ? f2v(sl.founding_rl_m) : "";
          const reqOk = sl.req_founding_rl_m == null || sl.founding_rl_m == null || sl.founding_rl_m <= sl.req_founding_rl_m + 0.01;
          const badge = reqOk
            ? `<span style="color:#0f766e;font-weight:700;font-size:var(--dl-fs-micro,11px)" title="Meets IRC:78 req ≤ RL ${sl.req_founding_rl_m != null ? f2v(sl.req_founding_rl_m) : "—"}">OK</span>`
            : `<span style="color:#dc2626;font-weight:700;font-size:var(--dl-fs-micro,11px)" title="Short of IRC:78 req ≤ RL ${f2v(sl.req_founding_rl_m)}">Short</span>`;
          return `<tr data-pier-row="${esc(nm)}">
            <td><b>${esc(nm)}</b><div style="font-size:var(--dl-fs-micro,11px);color:var(--ink2,#64748b)">GL ${f1v(sl.gl_m)}</div></td>
            <td><input type="text" inputmode="decimal" data-pier-nm="${esc(nm)}" data-pier-k="df" value="${dfVal}" placeholder="${dfPh}" style="width:58px"></td>
            <td><input type="text" inputmode="decimal" data-pier-nm="${esc(nm)}" data-pier-k="rl" value="${rlVal}" placeholder="${rlPh}" style="width:66px"></td>
            <td style="text-align:center" data-pier-st="${esc(nm)}">${badge}</td>
          </tr>`;
        }).join("");
        pBox.innerHTML = `
          <div class="dl-sw-hdr"><span>Per-Pier Depth &amp; Founding RL (${slsCur.length} ${slsCur.length === 1 ? "pier" : "piers"})</span>
            <span style="display:flex;gap:4px">
              <button type="button" class="linkbtn" data-sw-act="pier-copy-p1" title="Copy P1 depth/RL to all piers">Copy P1→All</button>
              <button type="button" class="linkbtn" data-sw-act="pier-reset">Reset Auto</button>
            </span>
          </div>
          <div class="dl-sw-scroll"><table class="dl-sw-tab">
            <tr><th>Pier</th><th>Depth (m)</th><th>Found. RL (m)</th><th>IRC:78</th></tr>
            ${renderPierRowsHtml()}
          </table></div>
          <div style="font-size:var(--dl-fs-label,12px);color:var(--ink2,#64748b);margin-top:4px;line-height:1.35">Enter <b>Depth</b> or <b>Founding RL</b> per pier (blank = Auto IRC:78).</div>`;
        pBox.addEventListener("input", e => {
          e.stopPropagation();
          const t = e.target;
          const nm = t && t.dataset && t.dataset.pierNm;
          const pk = t && t.dataset && t.dataset.pierK;
          if (!nm || !pk) return;
          if (!P.pierDepths || typeof P.pierDepths !== "object") P.pierDepths = {};
          const raw = String(t.value || "").trim();
          if (raw === "-" || raw === "." || raw === "-.") return;
          if (!raw) {
            if (P.pierDepths[nm]) {
              P.pierDepths[nm][pk] = null;
              if (!numOk(P.pierDepths[nm].df) && !numOk(P.pierDepths[nm].rl)) delete P.pierDepths[nm];
            }
          } else {
            const x = parseFloat(raw);
            if (!Number.isFinite(x)) return;
            if (pk === "df" && x <= 0) return;
            P.pierDepths[nm] = pk === "df" ? { df: x, rl: null } : { df: null, rl: x };
            // Clear the opposite input in the same row so active anchor is crystal clear
            const oppK = pk === "df" ? "rl" : "df";
            const oppInp = pBox.querySelector(`input[data-pier-nm="${nm}"][data-pier-k="${oppK}"]`);
            if (oppInp) oppInp.value = "";
          }
          P._auto = false;
          if (typeof calc === "function") calc();
          // Refresh live placeholders & status pills without rebuilding DOM / losing cursor focus!
          const latestSls = (typeof res !== "undefined" && res && res.siteCtx && Array.isArray(res.siteCtx.supportLevels))
            ? res.siteCtx.supportLevels.slice(1, -1) : [];
          latestSls.forEach(sl2 => {
            const dfI = pBox.querySelector(`input[data-pier-nm="${sl2.name}"][data-pier-k="df"]`);
            const rlI = pBox.querySelector(`input[data-pier-nm="${sl2.name}"][data-pier-k="rl"]`);
            const stC = pBox.querySelector(`[data-pier-st="${sl2.name}"]`);
            if (dfI && numOk(sl2.eff_df_m)) dfI.placeholder = f2v(sl2.eff_df_m);
            if (rlI && numOk(sl2.founding_rl_m)) rlI.placeholder = f2v(sl2.founding_rl_m);
            if (stC) {
              const ok2 = sl2.req_founding_rl_m == null || sl2.founding_rl_m == null || sl2.founding_rl_m <= sl2.req_founding_rl_m + 0.01;
              stC.innerHTML = ok2
                ? `<span style="color:#0f766e;font-weight:700;font-size:var(--dl-fs-micro,11px)">OK</span>`
                : `<span style="color:#dc2626;font-weight:700;font-size:var(--dl-fs-micro,11px)">Short</span>`;
            }
          });
        });
        pBox.addEventListener("change", e => e.stopPropagation());
        pBox.addEventListener("click", e => {
          const btn = e.target.closest("[data-sw-act]");
          if (!btn) return;
          e.stopPropagation();
          const act = btn.dataset.swAct;
          if (act === "pier-reset") {
            P.pierDepths = {};
            P.pfRl = null;
            delete P.pfDf;
            delete P.pfLen;
            calc(); renderInputs();
          } else if (act === "pier-copy-p1") {
            const src = (P.pierDepths && P.pierDepths.P1) || (slsCur[0] && numOk(slsCur[0].eff_df_m) ? { df: slsCur[0].eff_df_m, rl: null } : null);
            if (src) {
              P.pierDepths = {};
              slsCur.forEach(sl => { P.pierDepths[sl.name] = Object.assign({}, src); });
              P._auto = false;
              calc(); renderInputs();
            }
          }
        });
        // Insert immediately after the pierDepthMode control inside Substructure for effortless discoverability!
        const modeBtn = subDet.querySelector('button[data-k="pierDepthMode"]');
        const modeFld = modeBtn && (modeBtn.closest(".fld, .field, .f, .ctrl, .row") || (modeBtn.parentElement && modeBtn.parentElement.parentElement));
        if (modeFld && modeFld.parentNode && modeFld !== subDet) {
          modeFld.parentNode.insertBefore(pBox, modeFld.nextSibling);
        } else {
          subDet.appendChild(pBox);
        }
      }

      // ---------- 7e. v6.90.0 Non-Destructive Left Sidebar UX Overhaul ----------
      // (Keeps 100% of existing controls; adds Search/Expand/Manual bar, Summary Chips, AUTO/MAN+reset badges, ? hints, Continuity & Clash pill, and Foundation Studio jump!)
      try {
        const inpRoot = document.getElementById("inputs");
        if (inpRoot) {
          const crossSum = inpRoot.querySelector('details[data-sec="Crossing"] > summary');
          if (crossSum && !crossSum.dataset.dlRelabelled) {
            crossSum.dataset.dlRelabelled = "1";
            crossSum.textContent = "Crossing & Alignment";
          }
          // Keep Approach retaining walls collapsed by default if rwType === "none"
          const rwDet = inpRoot.querySelector('details[data-sec="Approach retaining walls"]');
          if (rwDet && P.rwType === "none" && !rwDet.dataset.dlUserToggled) {
            rwDet.open = false;
          }

          const OVERRIDE_KEYS = [
            "pierD", "pierCols", "abT", "pfB", "pfL", "pfT", "pfN", "pfNl", "pfNt", "pfPitch", "pfOvh", "pfLen", "pfNW", "pfD", "pfDf", "pfRl",
            "pfShaftH", "pfCapBelow", "pfCapRl", "afB", "afL", "afT", "afN", "afNl", "afNt", "afPitch", "afOvh", "afLen", "afNW", "afD", "afDf",
            "afRlL", "afRlR", "afCapRlL", "afCapRlR", "sbcOv", "phiOv", "cOv", "gwtDepth", "wcOv", "footWOv", "Dman",
            "afflux", "waterwayMinOv", "vcReqOv", "midasDsOv", "midasNgOv", "midasPedBrgH", "fm",
          ];
          const isKeyManual = k => {
            if (k === "fm") return numOk(P.fm) && +P.fm > 0;
            if (k === "pierCols") return numOk(P.pierCols) && +P.pierCols >= 1;
            return numOk(P[k]) && (k === "pfRl" || k === "pfCapRl" || k === "pfCapBelow" || k === "afRlL" || k === "afRlR" || k === "afCapRlL" || k === "afCapRlR" || k === "afflux" || k === "gwtDepth" || k === "cOv" ? true : +P[k] > 0);
          };
          let manCount = OVERRIDE_KEYS.filter(isKeyManual).length;
          if (P.pierDepths && Object.keys(P.pierDepths).length) manCount += Object.keys(P.pierDepths).length;
          if (P.pierCapTops && Object.keys(P.pierCapTops).length) manCount += Object.keys(P.pierCapTops).length;

          // (1) Sticky Sidebar Utility Bar: Search Filter + Expand/Collapse All + Active Manual Count
          const prevSearch = window._dlSbFilterText || "";
          const tb = document.createElement("div");
          tb.id = "dl-sb-toolbar";
          tb.className = "dl-sb-toolbar";
          tb.innerHTML = `
            <input type="search" id="dl-sb-search" class="dl-sb-search" placeholder="Filter inputs (e.g. scour, pier, HFL, pile)…" value="${prevSearch.replace(/"/g, "&quot;")}">
            <div class="dl-sb-tb-row">
              <button type="button" class="dl-sb-tb-btn" data-sb-act="expand-all" title="Expand all sections">Expand</button>
              <button type="button" class="dl-sb-tb-btn" data-sb-act="collapse-all" title="Collapse all sections">Collapse</button>
              <span class="dl-sb-man-pill ${manCount > 0 ? "is-man" : ""}" title="Active manual overrides">${manCount > 0 ? `${manCount} Manual` : "All Auto"}</span>
            </div>`;
          inpRoot.insertBefore(tb, inpRoot.firstChild);

          const applyFilter = qRaw => {
            const q = String(qRaw || "").trim().toLowerCase();
            window._dlSbFilterText = qRaw || "";
            inpRoot.querySelectorAll("details[data-sec]").forEach(det => {
              let anyVis = false;
              det.querySelectorAll(".f").forEach(fRow => {
                const txt = (fRow.textContent || "").toLowerCase();
                const hit = !q || txt.includes(q);
                fRow.style.display = hit ? "" : "none";
                if (hit) anyVis = true;
              });
              if (q) {
                det.style.display = anyVis ? "" : "none";
                if (anyVis) det.open = true;
              } else {
                det.style.display = "";
              }
            });
          };
          const srchInp = tb.querySelector("#dl-sb-search");
          if (srchInp) {
            srchInp.addEventListener("input", e => { e.stopPropagation(); applyFilter(e.target.value); });
            srchInp.addEventListener("change", e => e.stopPropagation());
            if (prevSearch) applyFilter(prevSearch);
          }
          tb.addEventListener("click", e => {
            const btn = e.target.closest("[data-sb-act]");
            if (!btn) return;
            e.stopPropagation();
            const act = btn.dataset.sbAct;
            inpRoot.querySelectorAll("details[data-sec]").forEach(d => { d.open = act === "expand-all"; });
          });

          // (2) Live Section <summary> Chips
          const rLive = (typeof res !== "undefined" && res) ? res : null;
          const scLive = rLive && rLive.siteCtx ? rLive.siteCtx : null;
          const hydLive = rLive && rLive.hydraulics_resolved ? rLive.hydraulics_resolved : null;
          const clashErrs = (hydLive && Array.isArray(hydLive.clashes)) ? hydLive.clashes.filter(c => c.sev === "error" || c.severity === "error").length : 0;
          const clashWarns = (hydLive && Array.isArray(hydLive.clashes)) ? hydLive.clashes.filter(c => c.sev === "warn" || c.severity === "warn").length : 0;
          const nSpNow = typeof effectiveSpanCount === "function" ? effectiveSpanCount(P) : (+P.spans || 1);
          const totNow = typeof effectiveTotalLength === "function" ? effectiveTotalLength(P, rLive) : (+P.total || 60);
          const fShort = k => ({ auto: "Auto", open: "Open", raft: "Raft", well: "Well", pile10: "PØ1.0", pile12: "PØ1.2", pile15: "PØ1.5", pile20: "PØ2.0" }[k] || k || "Auto");
          const secChips = {
            "Crossing": `${nSpNow}×${f1v(totNow / Math.max(1, nSpNow))}m = ${f0v(totNow)}m · ${P.crossingMode === "survey" ? "Survey" : "Simple"}`,
            "Hydraulics & Scour": !P.river ? "Dry Crossing" : `River · ${scLive && scLive.hfl != null ? `HFL ${f1v(scLive.hfl)}` : ""}${scLive && scLive.effScour != null ? ` · Sc ${f1v(scLive.effScour)}m` : ""}`,
            "Approach retaining walls": P.rwType === "none" ? "None" : `${String(P.rwType).toUpperCase()} · H ${f1v(P.rwH || 4)}m`,
            "Deck": `${(typeof TYPES !== "undefined" && TYPES[P.type] ? TYPES[P.type].short || P.type : P.type).toUpperCase()} · ${P.lanes || 2}L · W ${f1v(P.W || 8.5)}m`,
            "Ground and seismic": `${rLive && rLive.soilEff ? `SBC ${f0v(rLive.soilEff.sbc)}` : P.soil} · Z-${["", "", "II", "III", "IV", "V"][P.zone] || P.zone}`,
            "Substructure": `${P.pier || "multi"} · ${fShort(P.foundPier)}/${fShort(P.foundAbut)}`,
            "Concrete grades": `M${P.fckG}/M${P.fckD}/M${P.fckS} · ${P.rebarGrade || "Fe500D"}`,
          };
          inpRoot.querySelectorAll("details[data-sec]").forEach(det => {
            const secKey = det.dataset.sec;
            const sum = det.querySelector(":scope > summary");
            if (!sum) return;
            // Remove any stale chips before rendering ONE clean unified chip per accordion header
            sum.querySelectorAll(".dl-sec-chip").forEach(el => el.remove());
            const chipTxt = secChips[secKey] || "";
            const isHydAlert = secKey === "Hydraulics & Scour" && (clashErrs > 0 || clashWarns > 0);
            if (isHydAlert) {
              const sp = document.createElement("span");
              sp.className = `dl-sec-chip ${clashErrs > 0 ? "is-err" : "is-warn"}`;
              sp.textContent = clashErrs > 0 ? `⚠ ${clashErrs} Clash` : `⚠ ${clashWarns} Warn`;
              sp.title = chipTxt ? `${sp.textContent} · ${chipTxt}` : sp.textContent;
              sum.appendChild(sp);
            } else if (chipTxt) {
              const sp = document.createElement("span");
              sp.className = "dl-sec-chip";
              sp.textContent = chipTxt;
              sp.title = chipTxt;
              sum.appendChild(sp);
            }
          });

          // (3) Per-Field AUTO / MAN + Reset Micro-Badges & Clickable ? Hint Popovers wrapped in .dl-f-meta
          const ovSet = new Set(OVERRIDE_KEYS);
          inpRoot.querySelectorAll(".f").forEach(fRow => {
            const ctrl = fRow.querySelector("[data-k]");
            const k = ctrl && ctrl.dataset ? ctrl.dataset.k : "";
            const lab = fRow.querySelector(".lab") || fRow.querySelector("label");
            const hintEl = fRow.querySelector(".hint, [data-hint]");
            if (!lab) return;
            const metaItems = [];
            const valSpan = lab.querySelector(":scope > .val");
            if (k && ovSet.has(k)) {
              const man = isKeyManual(k);
              const badge = document.createElement("span");
              badge.className = `dl-f-badge ${man ? "is-man" : "is-auto"}`;
              badge.textContent = man ? "MAN" : "AUTO";
              metaItems.push(badge);
              if (man) {
                const rst = document.createElement("button");
                rst.type = "button";
                rst.className = "dl-f-rst";
                rst.title = `Reset ${k} to Auto`;
                rst.textContent = "↺";
                rst.addEventListener("click", ev => {
                  ev.preventDefault();
                  ev.stopPropagation();
                  setP(k, k === "fm" ? 0 : null);
                });
                metaItems.push(rst);
              }
            }
            if (hintEl && (hintEl.textContent || "").trim().length > 2) {
              const hintText = hintEl.textContent.trim();
              const qBtn = document.createElement("button");
              qBtn.type = "button";
              qBtn.className = "dl-hint-btn";
              qBtn.title = hintText;
              qBtn.setAttribute("aria-expanded", "false");
              qBtn.textContent = "?";
              const pop = document.createElement("div");
              pop.className = "dl-hint-pop";
              pop.textContent = hintText;
              qBtn.addEventListener("click", ev => {
                ev.preventDefault();
                ev.stopPropagation();
                pop.textContent = (hintEl.textContent || "").trim();
                const isOpen = pop.classList.toggle("open");
                qBtn.classList.toggle("is-open", isOpen);
                qBtn.setAttribute("aria-expanded", String(isOpen));
              });
              metaItems.push(qBtn);
              fRow.appendChild(pop);
            }
            if (metaItems.length || valSpan) {
              const meta = document.createElement("span");
              meta.className = "dl-f-meta";
              if (valSpan) meta.appendChild(valSpan);
              metaItems.forEach(el => meta.appendChild(el));
              lab.appendChild(meta);
            }
          });

          // (4) Inline Continuity Readout + Compact Clash Strip inside "Hydraulics & Scour"
          const hydDet = inpRoot.querySelector('details[data-sec="Hydraulics & Scour"]');
          if (hydDet && P.river && !isBoxB()) {
            const hBox = document.createElement("div");
            hBox.className = "dl-sb-hyd-card";
            let hHtml = "";
            if (P.crossingMode === "survey" && scLive && scLive.wettedArea > 0) {
              const isFromV = (P.hydMode || "from_q") === "from_v";
              hHtml += `<div class="dl-sb-derived">${
                isFromV
                  ? `Derived <b>Q = A × V = ${f0v(scLive.qEff)} m³/s</b> (A=${f0v(scLive.wettedArea)} m²)`
                  : `Derived <b>V = Q / A = ${f2v(scLive.vEff)} m/s</b> (A=${f0v(scLive.wettedArea)} m²)`
              } · V_max = ${f2v(Math.SQRT2 * (scLive.vEff || 0))} m/s</div>`;
            } else if (scLive && scLive.hfl != null) {
              hHtml += `<div class="dl-sb-derived">Simple Datum: Bed <b>${f2v(scLive.deepestBed)}</b> · HFL <b>${f2v(scLive.hfl)}</b> · Soffit <b>${f2v(scLive.minSoffit)}</b> · VC <b>${f2v(scLive.availVC)} m</b></div>`;
            }
            const clashesNow = (hydLive && Array.isArray(hydLive.clashes)) ? hydLive.clashes : [];
            if (clashesNow.length) {
              hHtml += clashesNow.slice(0, 3).map(c => `<div class="dl-sb-clash is-${c.sev || c.severity || "warn"}" title="${String(c.detail || "").replace(/"/g, "&quot;")}">⚠ ${c.title || c.message}</div>`).join("");
            } else {
              hHtml += `<div class="dl-sb-clash is-ok">✓ Hydraulic levels &amp; continuity consistent</div>`;
            }
            hBox.innerHTML = hHtml;
            hydDet.appendChild(hBox);
          }

          // (5) Prominent "Open Full Substructure & Foundation Studio ->" Jump Card inside Substructure
          if (subDet && !isBoxB()) {
            const jCard = document.createElement("div");
            jCard.className = "dl-sb-studio-jump";
            jCard.innerHTML = `<button type="button" id="dl-jump-found-studio" class="dl-sb-jump-btn">⚙ Open Foundation Studio →</button>
              <div class="dl-sb-jump-sub">Per-support RLs, pier/abutment sizing, pile grids &amp; checks.</div>`;
            const jBtn = jCard.querySelector("#dl-jump-found-studio");
            if (jBtn) {
              jBtn.addEventListener("click", ev => {
                ev.preventDefault();
                ev.stopPropagation();
                if (typeof tab !== "undefined") tab = "found";
                if (typeof renderTabs === "function") renderTabs();
                if (typeof renderBody === "function") renderBody();
                const tbEl = document.getElementById("tabbody");
                if (tbEl && typeof tbEl.scrollIntoView === "function") tbEl.scrollIntoView({ behavior: "smooth", block: "start" });
              });
            }
            const subSum = subDet.querySelector(":scope > summary");
            if (subSum && subSum.nextSibling) subDet.insertBefore(jCard, subSum.nextSibling);
            else subDet.appendChild(jCard);
          }
        }
      } catch (sbErr) {
        console.warn("[stage1 sidebar ux]", sbErr);
      }
      if (_activeKey) {
        const _restore = document.querySelector(`#inputs [data-k="${_activeKey}"]`);
        if (_restore && _restore !== document.activeElement && typeof _restore.focus === "function") {
          try { _restore.focus({ preventScroll: true }); } catch (_) {}
        }
      }
    };
  }

  function syncSpanControlsDom() {
    document.querySelectorAll('#inputs button[data-k="spanAuto"]').forEach(b => {
      b.setAttribute("aria-pressed", String(b.dataset.v === String(Boolean(P.spanAuto))));
    });
    const totEl = document.querySelector('#inputs input[data-k="total"]');
    if (totEl) {
      totEl.value = String(P.total);
      const valEl = totEl.parentNode && totEl.parentNode.querySelector(".val");
      if (valEl) valEl.textContent = `${P.total} m`;
    }
    const spEl = document.querySelector('#inputs input[data-k="spans"]');
    if (spEl) {
      spEl.value = String(P.spans);
      const valEl = spEl.parentNode && spEl.parentNode.querySelector(".val");
      if (valEl) valEl.textContent = `${P.spans} `;
    }
    const spHint = document.querySelector('#inputs [data-hint="spans"]');
    if (spHint && P.spanMode !== "custom") {
      spHint.textContent = `Each span ${f1v(P.total / Math.max(1, P.spans))} m`;
    }
    const autoHint = document.querySelector('#inputs [data-hint="spanAuto"]');
    if (autoHint) {
      autoHint.textContent = P.spanAuto
        ? `Auto: ${P.spans} × ${f1v(P.total / Math.max(1, P.spans))} m = ${f1v(P.total)} m. Edit any span slider below to override.`
        : "Manual mode active — switch to Auto anytime to recalculate from Survey & Q.";
    }
  }

  function syncRwControlsDom() {
    document.querySelectorAll('#inputs button[data-k="rwAuto"]').forEach(b => {
      b.setAttribute("aria-pressed", String(b.dataset.v === String(Boolean(P.rwAuto))));
    });
    const hEl = document.querySelector('#inputs input[data-k="rwH"]');
    if (hEl) {
      hEl.value = String(P.rwH);
      const valEl = hEl.parentNode && hEl.parentNode.querySelector(".val");
      if (valEl) valEl.textContent = `${P.rwH} m`;
    }
    const lEl = document.querySelector('#inputs input[data-k="rwLen"]');
    if (lEl) {
      lEl.value = String(P.rwLen);
      const valEl = lEl.parentNode && lEl.parentNode.querySelector(".val");
      if (valEl) valEl.textContent = `${P.rwLen} m`;
    }
  }

  function autoBumpGradesForExposure(expVal, typeVal) {
    const minG = _expMinGrade(expVal, typeVal);
    if (+P.fckG < minG) P.fckG = minG;
    if (+P.fckD < Math.min(50, minG)) P.fckD = Math.min(50, minG);
    if (+P.fckS < minG) P.fckS = minG;
  }

  const MANUAL_SPAN_KEYS = new Set([
    "total", "spans", "spanMode", "bridgeAlign", "bridgeStartCh",
    "apprSpans", "apprLen", "centerSpans", "centerLen",
  ]);
  const AUTO_SPAN_TRIGGERS = new Set(["hfl", "frl", "dischargeQ", "floodV", "hydMode", "scourZone", "waterwayMinOv", "river", "type", "pier", "skewDeg", "siltF", "afflux", "vcReqOv"]);
  const AUTO_RW_TRIGGERS = new Set(["frl", "total", "spans", "hfl", "dischargeQ", "scourZone", "type", "river", "bridgeAlign", "bridgeStartCh"]);

  // Wrap base calc() to prevent base HTML L3120 from overwriting visible hints with hidden duplicate keys (e.g. boxb "Each cell about..." on non-box bridges!)
  const _origCalc = typeof calc === "function" ? calc : null;
  let _inStage1CalcEvt = false;
  if (_origCalc) {
    window.calc = function calc() {
      if (typeof P !== "undefined" && P && P.crossingMode === "survey" && P.rwType && P.rwType !== "none" && P.rwAuto !== false) {
        applyAutoRwFromSurvey(P);
      }
      const ret = _origCalc();
      if (typeof SECTIONS !== "undefined") {
        SECTIONS.forEach(([, , fs]) => fs.forEach(d => {
          if (d.show && !d.show()) return;
          const el = document.querySelector(`#inputs [data-hint="${d.k}"]`);
          if (el && d.hint) {
            el.textContent = d.hint();
            el.classList.toggle("warn", !!(d.warn && d.warn()));
          }
        }));
      }
      // K-236: Notify Rebar Studio, Stage-4 Export Hub & any live subscribers whenever Stage-1 recalculates!
      if (!_inStage1CalcEvt && typeof window !== "undefined" && typeof CustomEvent === "function") {
        _inStage1CalcEvt = true;
        try {
          window.dispatchEvent(new CustomEvent("dl:context-changed", { detail: { source: "stage1-calc" } }));
        } catch (_) {}
        _inStage1CalcEvt = false;
      }
      return ret;
    };
  }

  // Sync found <-> foundPier automatically & handle Auto <-> Manual Span/Scour/RW/Exposure transitions in clean order
  const _origSetP = typeof setP === "function" ? setP : null;
  if (_origSetP) {
    window.setP = function setP(k, v) {
      if (k === "spanEach" || k === "mainDirect") {
        if (!(numOk(v) && +v > 0)) { P[k] = v; return; }  // blank / partial typing: keep current geometry
        const x = _r3(+v);
        P[k] = x;
        if (k === "spanEach") {
          P.spanAuto = false;
          P.spanMode = "equal";
          return setP("total", _r3(x * Math.max(1, +P.spans || 1)));
        }
        return setP("main", x);
      }
      const prevFrl = P.frl;
      const wasAuto = Boolean(P.spanAuto);
      const wasRwAuto = Boolean(P.rwAuto);
      const prevHasPiers = hasPiersNow();
      if (k === "crossingMode" && v === "survey") {
        ensureSampleSurveyData();
        P.crossingMode = "survey";
        if (P.profileMode === "approach" || P.incline) {
          P.profileMode = "level";
          P.incline = false;
        }
        if (P.spanAuto !== false) applyAutoSpanLayout(P);
        if (P.rwType !== "none" && P.rwAuto !== false) applyAutoRwFromSurvey(P);
      }
      if (k === "spanAuto" && v === true) {
        P.spanAuto = true;
        applyAutoSpanLayout(P);
      }
      if (k === "rwAuto" && v === true) {
        P.rwAuto = true;
        applyAutoRwFromSurvey(P);
      }
      if (k === "rwType" && v !== "none" && P.crossingMode === "survey" && P.rwAuto !== false) {
        P.rwType = v;
        applyAutoRwFromSurvey(P);
      }
      const isManRwEdit = k === "rwH" || k === "rwLen";
      if (isManRwEdit && P.rwAuto) {
        P.rwAuto = false;
      }
      if (k === "exposure") {
        autoBumpGradesForExposure(v, P.type);
      } else if (k === "type") {
        autoBumpGradesForExposure(P.exposure, v);
      }
      const isManSpanEdit = MANUAL_SPAN_KEYS.has(k) || /^spanLen\d+$/.test(k);
      if (isManSpanEdit && P.spanAuto) {
        P.spanAuto = false;
      }
      if (k === "groundMode" && v === "borehole") ensureSampleBoreholeData();
      if (k === "bridgeAlign" && typeof res !== "undefined" && res && res.siteCtx) {
        const sc = res.siteCtx, sls = sc.supportLevels || [];
        if (v === "fix_a1") P._a1Anchor = sc.x0;
        else if (v === "fix_a2") P._a2Anchor = sls.length >= 2 ? sls[sls.length - 1].chainage_m : (sc.x0 + (+P.total || 60));
        else if (v === "custom" && !numOk(P.bridgeStartCh)) P.bridgeStartCh = sc.x0;
      }
      if (k === "foundPier") P.found = v;
      if (k === "found") { P.foundPier = v; P.foundAbut = v; }
      // HYD-03: Seed newly unlocked continuity sibling on hydMode toggle so Q = A*V never jumps!
      if (k === "hydMode" && typeof res !== "undefined" && res && res.siteCtx) {
        if (v === "from_v" && numOk(res.siteCtx.vEff) && +res.siteCtx.vEff > 0) {
          P.floodV = +Number(res.siteCtx.vEff).toFixed(2);
        } else if (v === "from_q" && numOk(res.siteCtx.qEff) && +res.siteCtx.qEff > 0) {
          P.dischargeQ = Math.round(Number(res.siteCtx.qEff));
        }
      }
      // HYD-11: Switching river -> dry clears low river clearance override so IRC:5 5.50 m dry clearance applies!
      if (k === "river" && !v && numOk(P.vcReqOv) && +P.vcReqOv < 5.5) {
        P.vcReqOv = null;
      }
      // Alias & pile-grid coherence
      if (k === "pierD") P.pColD = v;
      if (k === "pColD") P.pierD = v;
      if (k === "abT") P.abutT = v;
      if (k === "abutT") P.abT = v;
      if (k === "pierCols") {
        const iv = (v === null || v === "" || v === "null") ? null : Math.round(+v);
        v = (iv && iv >= 1 && iv <= 6) ? iv : null;
      }
      if ((k === "pfNl" || k === "pfNt") && numOk(v) && +v >= 1) {
        P.pfN = null;
      }
      if ((k === "afNl" || k === "afNt") && numOk(v) && +v >= 1) {
        P.afN = null;
      }
      if (k === "pierCapTopMode") {
        if (v === "auto") {
          P.pfShaftH = null;
          P.pfCapBelow = null;
          P.pfCapRl = null;
          P.pierCapTops = {};
        } else if (v === "uniform" && P.pierCapTops && Object.keys(P.pierCapTops).length) {
          P.pierCapTops = {};
        }
      }
      if ((k === "pfShaftH" || k === "pfCapBelow" || k === "pfCapRl") && numOk(v)) {
        ["pfShaftH", "pfCapBelow", "pfCapRl"].forEach(otherK => {
          if (otherK !== k) {
            P[otherK] = null;
            const oInp = document.querySelector(`#inputs input[data-k="${otherK}"]`);
            if (oInp) oInp.value = "";
          }
        });
        if (!P.pierCapTopMode || P.pierCapTopMode === "auto") P.pierCapTopMode = "uniform";
      }
      if (k === "pierDepthMode") {
        if (v === "auto") {
          P.pfRl = null;
          delete P.pfDf;
          delete P.pfLen;
          P.pierDepths = {};
        } else if (v === "uniform" && P.pierDepths && Object.keys(P.pierDepths).length) {
          P.pierDepths = {};
        }
      }
      // HYD-14: Strict mutual exclusion between pfRl / pfDf / pfLen so stale siblings never shadow edits!
      if ((k === "pfRl" || k === "pfDf" || k === "pfLen") && numOk(v)) {
        ["pfRl", "pfDf", "pfLen"].forEach(otherK => {
          if (otherK !== k) {
            P[otherK] = null;
            const oInp = document.querySelector(`#inputs input[data-k="${otherK}"]`);
            if (oInp) oInp.value = "";
          }
        });
        if (k === "pfRl" || k === "pfDf") {
          if (!P.pierDepthMode || P.pierDepthMode === "auto") P.pierDepthMode = "uniform";
        }
      }
      if (k === "abutDepthMode") {
        if (v === "auto") {
          P.afDf = null;
          P.afRlL = null;
          P.afRlR = null;
          P.afLen = null;
        } else if (v === "uniform") {
          P.afRlL = null;
          P.afRlR = null;
          P.afLen = null;
        } else if (v === "individual") {
          P.afDf = null;
          P.afLen = null;
        }
      }
      if (k === "frl" && Array.isArray(P.surveyPts) && P.surveyPts.length) {
        const ptFrls = P.surveyPts.map(pt => pt.frl).filter(numOk).map(Number);
        if (ptFrls.length > 0) {
          if (Math.max(...ptFrls) - Math.min(...ptFrls) <= 1e-4) {
            P.surveyPts.forEach(pt => { if (numOk(pt.frl)) pt.frl = numOk(v) ? +v : null; });
          } else if (numOk(prevFrl) && numOk(v)) {
            const delta = +v - +prevFrl;
            P.surveyPts.forEach(pt => { if (numOk(pt.frl)) pt.frl = +(+pt.frl + delta).toFixed(3); });
          }
        }
        document.querySelectorAll('#inputs input[data-pt-k="frl"]').forEach(inp => {
          const pt = P.surveyPts[+inp.dataset.ptI];
          if (!pt) return;
          inp.value = pt.frl ?? "";
          inp.placeholder = numOk(v) ? String(v) : "";
        });
      }
      // Pre-apply Auto Span & Auto RW BEFORE _origSetP (except k==='type', handled right after base type defaults)
      if (k !== "type" && P.crossingMode === "survey" && P.spanAuto === true && AUTO_SPAN_TRIGGERS.has(k)) {
        P[k] = v;
        applyAutoSpanLayout(P);
      }
      if (k !== "type" && P.crossingMode === "survey" && P.rwType !== "none" && P.rwAuto === true && AUTO_RW_TRIGGERS.has(k)) {
        P[k] = v;
        applyAutoRwFromSurvey(P);
      }
      if (k === "afDf") {
        if (numOk(v) && +v > 0) {
          P._auto = false;
          P.abutDepthMode = "uniform";
          P.afRlL = null;
          P.afRlR = null;
          P.afLen = null;
        } else if (!numOk(P.afRlL) && !numOk(P.afRlR) && !numOk(P.afLen)) {
          P.abutDepthMode = "auto";
        }
      } else if (k === "afLen") {
        if (numOk(v) && +v > 0) {
          P._auto = false;
          P.afDf = null;
          P.afRlL = null;
          P.afRlR = null;
        }
      } else if (k === "afRlL" || k === "afRlR") {
        if (numOk(v)) {
          P._auto = false;
          P.abutDepthMode = "individual";
          P.afDf = null;
          P.afLen = null;
        } else if (!numOk(k === "afRlL" ? P.afRlR : P.afRlL) && !numOk(P.afDf) && !numOk(P.afLen)) {
          P.abutDepthMode = "auto";
        }
      } else if (k === "foundAbut") {
        P.afDf = null; P.afLen = null; P.afRlL = null; P.afRlR = null; P.abutDepthMode = "auto";
      }
      _origSetP(k, v);
      if (k === "type" && P.crossingMode === "survey" && P.spanAuto === true) {
        applyAutoSpanLayout(P);
      }
      if (k === "type" && P.crossingMode === "survey" && P.rwType !== "none" && P.rwAuto === true) {
        applyAutoRwFromSurvey(P);
      }
      syncDirectSpanFields(P);
      // Guard single-span / zero-pier & reduced-span per-pier overrides cleanly
      pruneStalePierOverrides(P);
      if (!hasPiersNow()) {
        if (P.midasRestraint === "continuous_fixed") P.midasRestraint = "auto";
        if (P.fsel === "p" && P.foundAbut !== "auto") P.fsel = "a";
      }
      if (prevHasPiers !== hasPiersNow() && typeof renderInputs === "function") {
        renderInputs();
      } else {
        if ((isManSpanEdit && wasAuto && !P.spanAuto) || (P.crossingMode === "survey" && P.spanAuto === true && AUTO_SPAN_TRIGGERS.has(k))) {
          syncSpanControlsDom();
        }
        if ((isManRwEdit && wasRwAuto && !P.rwAuto) || (P.crossingMode === "survey" && P.rwType !== "none" && P.rwAuto === true && AUTO_RW_TRIGGERS.has(k))) {
          syncRwControlsDom();
        }
      }
    };
  }

  // Allow signed numeric RL / offset values (e.g. -4.5 m in flat-bed simple mode OR +102.50 m in survey mode) for A1/A2, Pier RL & Pile Cap Top fields!
  (function enableSignedAbutRlInputs() {
    const SIGNED_KEYS = new Set(["afRlL", "afRlR", "pfRl", "pfCapRl", "pfCapBelow"]);
    const inpRoot = document.getElementById("inputs");
    if (!inpRoot) return;
    inpRoot.addEventListener("input", e => {
      const t = e.target;
      if (!t || !t.dataset || !SIGNED_KEYS.has(t.dataset.k)) return;
      e.stopImmediatePropagation();
      const raw = String(t.value || "").trim();
      if (!raw || raw === "-" || raw === "." || raw === "-.") {
        if (!raw && typeof setP === "function") setP(t.dataset.k, null);
        return;
      }
      const x = parseFloat(raw);
      if (Number.isFinite(x) && typeof setP === "function") {
        P._auto = false;
        setP(t.dataset.k, x);
      }
    }, true);
  })();

  // Wrap measureItem & buildWorkbook for Approach Slab exact L x B x H and SOR Reference note
  const _origMeasureItem = typeof measureItem === "function" ? measureItem : null;
  if (_origMeasureItem) {
    window.measureItem = function measureItem(it, r) {
      if (it && it._ap && r && r.P) {
        const Wap = r.P.W || 8.5;
        if (it.key === "rebar") return { link: true };
        if (/levelling/i.test(it.name || "")) return { rows: [mrow("Approach slab PCC bed (2 ends)", 2, 3.8, Wap + 0.3, 0.15, 1, "150 mm M15 PCC under approach slabs")] };
        return { rows: [mrow("Approach slab RCC (2 ends × 3.5 m)", 2, 3.5, Wap, 0.30, 1, "IRC:78 standard 3.5 m × 300 mm approach slab")] };
      }
      return _origMeasureItem(it, r);
    };
  }

  let _inStage1Workbook = false;
  let _wbCtx = null;

  const _origBuildWorkbook = typeof buildWorkbook === "function" ? buildWorkbook : null;
  if (_origBuildWorkbook) {
    window.buildWorkbook = function buildWorkbook(r, p0, r0, a0) {
      _inStage1Workbook = true;
      _wbCtx = { r, P: p0, R: r0, A: a0 };
      try {
        return _origBuildWorkbook(r, p0, r0, a0);
      } finally {
        _inStage1Workbook = false;
        _wbCtx = null;
      }
    };
  }

  // Wrap checksHTML (Tab 1) for active Live Load Class indicator
  const _origChecksHTML = typeof checksHTML === "function" ? checksHTML : null;
  if (_origChecksHTML) {
    window.checksHTML = function checksHTML(r) {
      let h = _origChecksHTML(r);
      const pw = (r && r.P) || P;
      if (pw && pw.llClass && pw.llClass !== "std") {
        const llTxt = pw.llClass === "heavy"
          ? "Active IRC Live Load Class: Expressway Heavy (Class A + 70R + Special Vehicle 385 t)."
          : "Active IRC Live Load Class: Rural / Village Road (Class A only).";
        h = `<p class="note" style="margin:0 0 8px"><b>${esc(llTxt)}</b></p>` + h;
      }
      return h;
    };
  }

  // Wrap loadSummary for Tab 2
  const _origLoadSummary = typeof loadSummary === "function" ? loadSummary : null;
  if (_origLoadSummary) {
    window.loadSummary = function loadSummary(r) {
      const LS = _origLoadSummary(r);
      const pw = r.P || P;
      const sc = r.siteCtx;
      // Update Footpath LL, Buoyancy, Temperature, Settlement & Curve Centrifugal status accurately
      LS.excluded = LS.excluded.map(([a, b, n]) => {
        if (/Footpath live load/i.test(a) && pw.foot > 0) return [a, "Included (4 kN/m²)", "IRC:6 footpath pedestrian load included in superstructure & pier checks."];
        if (/Buoyancy on footings/i.test(a)) return [a, "Included (GWT/HFL)", "Submerged effective weight & sliding check applied for open/raft/well foundations."];
        if (/Temperature, shrinkage, creep/i.test(a)) return [a, "Handled in Stage 2 (MIDAS Civil NX)", `Stage 1 stores ±${pw.midasDeltaT || 20}°C thermal default; full creep, shrinkage & stage analysis runs in MIDAS Civil NX.`];
        if (/Differential settlement/i.test(a)) return [a, "Handled in Stage 2 (MIDAS Civil NX)", "Multi-support soil springs and settlement cases are modeled in Stage 2."];
        if (/Centrifugal force/i.test(a) && pw.curveRadius > 0) return [a, "Handled in Stage 2 (MIDAS Civil NX)", `Curved alignment R = ${f0v(pw.curveRadius)} m, superelevation ${f1v(pw.superelevPct || 2.5)} % transferred to Stage 2.`];
        return [a, b, n];
      });
      if (sc && sc.isSurvey && sc.hfl != null) LS.forces.push(["Hydraulics", "HFL / Afflux / IRC:5 VC req", `${f2v(sc.hfl)} m / ${f2v(sc.afflux)} m / ${f2v(sc.reqVC)} m`, "", `Q = ${sc.qEff ? f0v(sc.qEff) : (pw.dischargeQ || "n/a")} m³/s · V = ${sc.vEff ? f2v(sc.vEff) : "n/a"} m/s${sc.wettedArea ? ` · A = ${f0v(sc.wettedArea)} m²` : ""}`]);
      if (pw.skewDeg > 0) LS.forces.push(["Geometry", "Skew angle adjustment", `${f1v(pw.skewDeg)}°`, "deg", `L_eff scale ×${f2v(1 / Math.cos(pw.skewDeg * PI / 180))}`]);
      LS.forces.push(["Traffic", "IRC Live Load Class", pw.llClass === "heavy" ? "Class A + 70R + SV 385 t" : pw.llClass === "rural" ? "Class A only (Rural)" : "Class A + 70R (Standard)", "", "IRC:6"]);
      if (r.soilEff) LS.forces.push(["Ground", "Seismic soil / Borehole", String(r.soilEff.seisClass || "II"), "", r.soilEff.fromBorehole ? `Borehole avg SPT N = ${r.soilEff.avgN ?? "n/a"}, SBC = ${r.soilEff.sbc} kPa` : (SOIL[pw.soil]?.label || "")]);
      LS.forces.push(["Bearings", `Horizontal thermal/friction (${(r.brg && r.brg.selType) || pw.brgType})`, `${f0v((r.S?.Rb || 800) * ((r.brg && r.brg.el) ? 0.12 : 0.05))}`, "kN", "Indicative per bearing"]);
      return LS;
    };
  }

  // Wrap foundHTML & foundOptsHTML for Tab 3 (Borehole strata + Pier vs Abutment separate buttons + Support Founding RL Schedule)
  const _origFoundHTML = typeof foundHTML === "function" ? foundHTML : null;
  if (_origFoundHTML) {
    window.foundHTML = function foundHTML(r) {
      let h = _origFoundHTML(r);
      if (r.soilEff && r.soilEff.fromBorehole) {
        const se = r.soilEff;
        h += `<div class="fixrow" style="margin-top:10px"><div class="top"><span class="name">Borehole &amp; GWT Summary (${se.layersCount} layers)</span><span class="pill ${se.liqRisk ? "warn" : "ok"}">${se.liqRisk ? "Liquefaction Alert" : "No Liquefaction"}</span></div>` +
          `<div class="dc">Effective SBC ${f0v(se.sbc)} kPa · Avg SPT N = ${se.avgN ?? "n/a"} · GWT = ${se.gwtDepth != null ? f1v(se.gwtDepth) + " m" : "n/a"} · Rock stratum = ${se.rockDepth != null ? f1v(se.rockDepth) + " m" : "not met"} · Soil Class ${esc(se.seisClass)}</div></div>`;
      }
      if (r.siteCtx && r.siteCtx.supportLevels) {
        h += `<div class="grp">Per-Support Founding RL, Pier Height, Depth &amp; Strata Schedule (Left A1 → Right A2)</div><table><tr><th>Support</th><th>Position / Mode</th><th>Chainage</th><th>GL / Bed RL</th><th>Cap Top RL</th><th>Pier H</th><th>Depth Df</th><th>Scour RL</th><th>Req. Founding RL</th><th>Founding RL</th></tr>` +
          r.siteCtx.supportLevels.map(s => {
            const modeParts = [];
            if (s.abut_pos_label) modeParts.push(s.abut_pos_label);
            else {
              modeParts.push(s.is_manual_depth ? (s.pier_depth_source || "Manual Depth") : "Auto Depth");
              if (s.is_manual_pier_h) modeParts.push(s.pier_h_source || "Manual Pier H");
            }
            const posTxt = modeParts.join(" · ");
            const capColor = s.is_manual_pier_h ? " style=\"color:#0369a1;font-weight:700\"" : "";
            const flColor = s.is_manual_depth ? " style=\"color:#0f766e\"" : "";
            return `<tr><td><b>${esc(s.name)}</b></td><td>${esc(posTxt)}</td><td class="n">${f1v(s.chainage_m)} m</td><td class="n">${f2v(s.gl_m)} m</td><td class="n"${capColor}>${s.cap_top_rl_m != null ? f2v(s.cap_top_rl_m) + " m" : "—"}</td><td class="n"${capColor}>${s.pier_shaft_h_m != null ? f2v(s.pier_shaft_h_m) + " m" : "—"}</td><td class="n">${s.eff_df_m != null ? f2v(s.eff_df_m) + " m" : "—"}</td><td class="n">${s.scour_rl_m != null ? f2v(s.scour_rl_m) + " m" : "—"}</td><td class="n">${s.req_founding_rl_m != null ? "≤ " + f2v(s.req_founding_rl_m) + " m" : "—"}</td><td class="n"><b${flColor}>${s.founding_rl_m != null ? f2v(s.founding_rl_m) + " m" : "—"}</b></td></tr>`;
          }).join("") + `</table>`;
      }
      return h;
    };
  }
  const _origFoundOptsHTML = typeof foundOptsHTML === "function" ? foundOptsHTML : null;
  if (_origFoundOptsHTML) {
    window.foundOptsHTML = function foundOptsHTML(r) {
      let h = _origFoundOptsHTML(r);
      const showPierBtns = hasPiersNow();
      h = h.replace(/<button type="button" class="btn alt" data-usefound="([^"]+)">Use this foundation<\/button>/g, (_, opt) =>
        showPierBtns
          ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">
          <button type="button" class="btn alt" data-usefound-p="${opt}">Use for Piers</button>
          <button type="button" class="btn alt" data-usefound-a="${opt}">Use for Abutments</button>
          <button type="button" class="btn alt" data-usefound="${opt}">Use for Both</button>
        </div>`
          : `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">
          <button type="button" class="btn alt" data-usefound-a="${opt}">Use for Abutments</button>
        </div>`
      );
      return h;
    };
  }

  // ---------- 8. Fix Tab 4 (Fix it) — Full Parity with 16 Original Remedies + 7 Variant Families + Linear Waterway & AI Handoff ----------
  const _origRemedyFor = typeof remedyFor === "function" ? remedyFor : null;
  window.remedyFor = function remedyFor(c) {
    const label = typeof c === "string" ? c : c.label;
    if (/Clear linear waterway|Linear waterway|Lacey regime/i.test(label)) {
      return "Increase Total Bridge Length (or switch Span & length calculation to Auto) so Clear Waterway (Total − in-water pier obstruction) meets IRC:SP:13, reduce number of piers in water using longer spans, OR check Confined vs Full Khadir mode.";
    }
    if (/Afflux/i.test(label)) {
      return "Widen bridge opening beyond HFL banks or reduce in-water piers (use longer PSC-I / Steel Girder spans or thinner wall piers) to lower Molesworth afflux h = (V²/17.88 + 0.015)[(A/a)² − 1] to ≤ 0.30 m.";
    }
    if (/continuity \(Q = A/i.test(label)) {
      return "Verify Design Discharge Q matches the Survey HFL wetted area A (Q = A × V), or switch Hydraulics basis to 'From Velocity V & HFL (Auto Q)' so Q adjusts automatically with HFL.";
    }
    if (/Founding & Grip|scour embedment/i.test(label)) {
      return /pier/i.test(label)
        ? "Deepen pier foundation below 2.0×d_sm (reset manual depth to Auto, or switch to Bored Piles / Well foundation per IRC:78 Cl. 705.2 & 709.1)."
        : "Deepen abutment foundation below 1.27×d_sm (use Bored Piles / Well foundation or deeper embedment), or provide 2H:1V safe slope prism with stone pitching & launching apron per IRC:78 Cl. 705.2 / Bank Slope Stability 2H:1V.";
    }
    if (/cofferdam/i.test(label)) {
      return "Switch Pier foundation from Open/Raft to Bored Piles or Well foundation to avoid deep (> 6.0 m) underwater cofferdam excavation.";
    }
    if (/Vertical clearance|HFL/i.test(label)) {
      return "Switch girder depth to Shallowest, raise Proposed FRL, or select a shallower superstructure (Steel Box / PSC Box / Continuous).";
    }
    if (/Exposure/i.test(label)) return "Raise Concrete Grades in Materials & Exposure to satisfy IRC:112 Table 14.2 minimum grade.";
    if (/Skew/i.test(label)) return "Verify obtuse-corner shear and uplift in Stage 2 MIDAS Civil NX 3D grillage; widen end diaphragms.";
    if (/liquefaction/i.test(label)) return "Select Pile or Well foundation anchored below the liquefiable sand layer.";
    if (_origRemedyFor) return _origRemedyFor(c);
    return "Test the automated fixes below or adjust the governing span, depth, grade, or foundation.";
  };

  window.scoreOf = function scoreOf(r) {
    return {
      fails: r.checks.filter(c => c.status === "fail").length + (r.S && r.S.pass === false && !r.checks.some(c => c.status === "fail") ? 1 : 0),
      warns: r.checks.filter(c => c.status === "warn").length,
      total: r.total || 0,
      maxU: r.checks.reduce((m, c) => Math.max(m, Number.isFinite(+c.util) ? +c.util : 0), 0),
    };
  };

  // ---- Auto Correct type lock ----
  // Auto Correct may only try fixes inside the structure types and span arrangement the user selected. A change of
  // bridge type, span lengths/number, pier type, abutment type or foundation type is never applied automatically; it
  // stays available as an option in the "Fix it" tab, where the user picks it.
  const _AC_LOCK_KEYS = ["type", "typeMode", "pier", "abutType", "total", "spans", "spanMode", "spanAuto", "main"];
  const _foundFamily = f => {
    const s = String(f == null ? "" : f);
    return s.startsWith("pile") ? "pile" : s;
  };
  function _acLockViolation(p, ap) {
    if (!ap || typeof ap !== "object") return null;
    for (const k of _AC_LOCK_KEYS) {
      if (k in ap && JSON.stringify(ap[k]) !== JSON.stringify(p[k])) return k;
    }
    for (const k of Object.keys(ap)) {
      if (/^(spanLen|spanType)\d+$/.test(k) && JSON.stringify(ap[k]) !== JSON.stringify(p[k])) return k;
    }
    const curPier = p.foundPier || p.found, curAbut = p.foundAbut || p.found;
    if ("found" in ap && _foundFamily(ap.found) !== _foundFamily(p.found)) return "found";
    if ("foundPier" in ap && _foundFamily(ap.foundPier) !== _foundFamily(curPier)) return "foundPier";
    if ("foundAbut" in ap && _foundFamily(ap.foundAbut) !== _foundFamily(curAbut)) return "foundAbut";
    return null;
  }
  window.DL_AC_LOCK = { keys: _AC_LOCK_KEYS.slice(), violation: _acLockViolation };

  // In-type trials Auto Correct adds on top of the generic variants: deeper superstructure in steps.
  function _acInTypeTrials(p, r) {
    const out = [];
    const t = p.type;
    if (["slab", "tbeam", "psci", "box", "splate", "sbox", "truss"].includes(t)) {
      const D0 = (r && r.S && Number.isFinite(+r.S.D)) ? +r.S.D : (+p.Dman || 0);
      if (D0 > 0) {
        [0.10, 0.20, 0.30, 0.50].forEach(dd => {
          const D1 = Math.round((D0 + dd) * 100) / 100;
          out.push({ label: `Increase superstructure depth ${D0.toFixed(2)} → ${D1.toFixed(2)} m (same type)`, apply: { dAuto: false, Dman: D1 } });
        });
      }
    }
    // Abutment founding level below the scour limit: lower the SAME foundation type to the required RL.
    const ab = { afRlL: null, afRlR: null };
    ((r && r.checks) || []).forEach(c => {
      if (c.status !== "fail" || !/Founding Level/i.test(c.label || "")) return;
      const m = String(c.cap || "").match(/RL\s*(-?\d+(?:\.\d+)?)/);
      if (!m) return;
      const rl = Math.floor((+m[1] - 0.05) * 100) / 100;
      if (/^A1\b/.test(c.label)) ab.afRlL = rl;
      else if (/^A2\b/.test(c.label)) ab.afRlR = rl;
    });
    if (ab.afRlL != null || ab.afRlR != null) {
      const ap = {};
      if (ab.afRlL != null) ap.afRlL = ab.afRlL;
      if (ab.afRlR != null) ap.afRlR = ab.afRlR;
      const fa = p.foundAbut || p.found;
      out.push({ label: `Lower abutment ${fa} foundation to the scour-safe founding RL (${[ap.afRlL, ap.afRlR].filter(v => v != null).map(v => v.toFixed(2)).join(" / ")} m), same type`, apply: ap });
    }
    return out;
  }

  // Canonical, deterministic patch applier used identically by startFix preview, [data-fix-v4] click, startFound, Compare A-D & AI Copilot!
  function preparePatchedP(baseP, ap) {
    const next = Object.assign({}, DEFAULT_P, JSON.parse(JSON.stringify(baseP || {})));
    if (!ap || typeof ap !== "object") return next;
    const cf = ap._clearFoundSizes;
    const clearP = cf === true || cf === "both" || cf === "p" || "found" in ap || "foundPier" in ap;
    const clearA = cf === true || cf === "both" || cf === "a" || "found" in ap || "foundAbut" in ap;
    if (clearP) {
      ["B", "L", "T", "N", "Nl", "Nt", "Len", "NW", "D", "Df", "Pitch", "Ovh"].forEach(k => { next["pf" + k] = null; });
      next.pfRl = null;
      next.pierDepths = {};
      next.pierDepthMode = "auto";
      if (next.pierOverrides && typeof next.pierOverrides === "object") {
        Object.keys(next.pierOverrides).forEach(pk => {
          const ov = next.pierOverrides[pk];
          if (!ov || typeof ov !== "object") return;
          _PIER_OV_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
          if (!Object.keys(ov).length) delete next.pierOverrides[pk];
        });
      }
    }
    if (clearA) {
      ["B", "L", "T", "N", "Nl", "Nt", "Len", "NW", "D", "Df", "Pitch", "Ovh"].forEach(k => { next["af" + k] = null; });
      next.afRlL = null;
      next.afRlR = null;
      next.abutDepthMode = "auto";
      if (next.abutOverrides && typeof next.abutOverrides === "object") {
        Object.keys(next.abutOverrides).forEach(ak => {
          const ov = next.abutOverrides[ak];
          if (!ov || typeof ov !== "object") return;
          _ABUT_OV_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
          if (!Object.keys(ov).length) delete next.abutOverrides[ak];
        });
      }
    }
    if (clearP && clearA && (cf === true || cf === "both")) next.fm = 0;

    const prevFrl = next.frl;
    Object.keys(ap).forEach(k => {
      if (k === "_clearFoundSizes") return;
      next[k] = ap[k];
    });
    delete next._clearFoundSizes;
    delete next._auto;

    if ("type" in ap) {
      for (let i = 0; i < 12; i++) delete next["spanType" + i];
    }
    if ("found" in ap && !("foundPier" in ap)) next.foundPier = ap.found;
    if ("found" in ap && !("foundAbut" in ap)) next.foundAbut = ap.found;
    if ("foundPier" in ap && !("found" in ap)) next.found = ap.foundPier;

    if (ap.pierCapTopMode === "auto") {
      next.pfShaftH = null; next.pfCapBelow = null; next.pfCapRl = null; next.pierCapTops = {};
    } else if ("pfShaftH" in ap || "pfCapBelow" in ap || "pfCapRl" in ap) {
      if (numOk(ap.pfShaftH) && !("pfCapBelow" in ap)) next.pfCapBelow = null;
      if (numOk(ap.pfShaftH) && !("pfCapRl" in ap)) next.pfCapRl = null;
      if (numOk(ap.pfCapBelow) && !("pfShaftH" in ap)) next.pfShaftH = null;
      if (numOk(ap.pfCapBelow) && !("pfCapRl" in ap)) next.pfCapRl = null;
      if (numOk(ap.pfCapRl) && !("pfShaftH" in ap)) next.pfShaftH = null;
      if (numOk(ap.pfCapRl) && !("pfCapBelow" in ap)) next.pfCapBelow = null;
      if (!("pierCapTopMode" in ap) && (!next.pierCapTopMode || next.pierCapTopMode === "auto")) {
        next.pierCapTopMode = "uniform";
      }
    } else if ("pierCapTops" in ap && ap.pierCapTops && Object.keys(ap.pierCapTops).length && !("pierCapTopMode" in ap)) {
      next.pierCapTopMode = "individual";
    }

    if (ap.abutDepthMode === "auto") {
      next.afDf = null; next.afLen = null; next.afRlL = null; next.afRlR = null;
    } else if ("afDf" in ap || "afLen" in ap || "afRlL" in ap || "afRlR" in ap) {
      if (numOk(ap.afDf) && !("afRlL" in ap) && !("afRlR" in ap)) {
        next.afRlL = null;
        next.afRlR = null;
        if (!("abutDepthMode" in ap)) next.abutDepthMode = "uniform";
      } else if ((numOk(ap.afRlL) || numOk(ap.afRlR)) && !("afDf" in ap)) {
        next.afDf = null;
        if (!("abutDepthMode" in ap)) next.abutDepthMode = "individual";
      } else if (!("abutDepthMode" in ap) && (numOk(ap.afDf) || numOk(ap.afLen) || numOk(ap.afRlL) || numOk(ap.afRlR))) {
        next.abutDepthMode = (numOk(ap.afRlL) || numOk(ap.afRlR)) ? "individual" : "uniform";
      }
    }

    // Sync Survey FRL delta into per-station surveyPts identically to setP('frl', ...)
    if ("frl" in ap && Array.isArray(next.surveyPts) && next.surveyPts.length && numOk(ap.frl)) {
      const ptFrls = next.surveyPts.map(pt => pt.frl).filter(numOk).map(Number);
      if (ptFrls.length > 0) {
        if (Math.max(...ptFrls) - Math.min(...ptFrls) <= 1e-4) {
          next.surveyPts.forEach(pt => { if (numOk(pt.frl)) pt.frl = +ap.frl; });
        } else if (numOk(prevFrl)) {
          const delta = +ap.frl - +prevFrl;
          next.surveyPts.forEach(pt => { if (numOk(pt.frl)) pt.frl = +(+pt.frl + delta).toFixed(3); });
        }
      }
    }

    if ("type" in ap || "exposure" in ap) {
      const minG = _expMinGrade(next.exposure, next.type);
      if (+next.fckG < minG) next.fckG = minG;
      if (+next.fckD < Math.min(50, minG)) next.fckD = Math.min(50, minG);
      if (+next.fckS < minG) next.fckS = minG;
    }

    if (next.crossingMode === "survey" && next.rwType && next.rwType !== "none" && next.rwAuto !== false && !("rwH" in ap || "rwLen" in ap || "rwAuto" in ap)) {
      applyAutoRwFromSurvey(next);
    }

    const isLongNext = typeof LONG_TYPES !== "undefined" && LONG_TYPES.includes(next.type);
    if (next.spans < 2 || next.type === "truss" || isLongNext) {
      next.cont = false;
    }
    const hasPiersNext = next.type !== "boxb" && (isLongNext ? next.type !== "arch" : effectiveSpanCount(next) > 1);
    if (!hasPiersNext) {
      if (next.midasRestraint === "continuous_fixed") next.midasRestraint = "auto";
      if (next.fsel === "p" && next.foundAbut !== "auto") next.fsel = "a";
    }
    return next;
  }

  window.variantsFor = function variantsFor(p) {
    const out = [], t = p.type, long = LONG_TYPES.includes(t), box = t === "boxb", short = !long && !box;
    const isCustomOrAppr = p.spanMode === "custom" || profileModeOf(p) === "approach";
    const add = (label, apply, force) => {
      if (!force && Object.keys(apply).every(k => p[k] === apply[k])) return;
      out.push({ label, apply });
    };

    if (short && !p.dAuto) add("Set girder depth to Auto", { dAuto: true });
    if (short && p.dAuto) add(p.goal === "depth" ? "Switch Auto goal to Most economical" : "Switch Auto goal to Shallowest (improve clearance)", { goal: p.goal === "depth" ? "cost" : "depth" });
    if (isSteelBridge(p)) {
      if (p.steelSecAuto === false) add("Reset manual steel section sizes to Auto (IRC:24 / IS:800)", { steelSecAuto: true });
      ["E350", "E410", "E450"].forEach(sg => {
        if (sg !== (p.steelGrade || "E350") && fySteelOf({ steelGrade: sg }) > fySteelOf(p)) {
          add(`Upgrade structural steel grade to IS 2062 ${sg}`, { steelGrade: sg });
        }
      });
    }

    // Survey clearance fix: raise FRL
    if (p.crossingMode === "survey" && numOk(p.frl)) {
      add("Raise Proposed FRL by +0.50 m", { frl: +(Number(p.frl) + 0.5).toFixed(2) });
      add("Raise Proposed FRL by +1.00 m", { frl: +(Number(p.frl) + 1.0).toFixed(2) });
    }

    // IRC:SP:13 Linear waterway / Lacey regime length extension fixes (accounting for pier obstruction)
    let reqW = 0;
    if (p.river) {
      const liveSc = (typeof res !== "undefined" && res && res.P && Math.abs((res.P.total || 0) - (p.total || 0)) < 0.1 && res.siteCtx)
        ? res.siteCtx
        : computeSiteContext(p, null, p.Dman || 1.6);
      if (liveSc && liveSc.reqClearWaterway) reqW = liveSc.reqClearWaterway + (liveSc.pierObsWidth || 0);
    }
    if (short && !isCustomOrAppr && p.river && reqW > p.total + 0.5 && reqW <= 400) {
      const targetTot = Math.ceil(reqW);
      const Tcur = TYPES[t] || TYPES.psci;
      const minSpCur = Math.max(1, Math.ceil(targetTot / Math.max(4, Tcur.hi * 0.95)));
      const nCur = clamp(Math.max(p.spans || 1, minSpCur, Math.round(targetTot / Math.max(4, Tcur.eco || 12))), 1, 12);
      const totCur = Math.min(400, Math.max(targetTot, nCur * Math.ceil(targetTot / nCur)));
      if (totCur > p.total + 0.5) {
        add(`Extend ${Tcur.label} to ${totCur} m (${nCur} × ${f1v(totCur / nCur)} m) for waterway`, { total: totCur, spans: nCur, spanAuto: false, spanMode: "equal", typeMode: "same", cont: nCur > 1 && t !== "truss" ? p.cont : false });
      }
      ["tbeam", "psci", "splate", "box"].forEach(kAlt => {
        if (kAlt === t || !TYPES[kAlt]) return;
        const Ta = TYPES[kAlt];
        const nAlt = clamp(Math.ceil(targetTot / Math.max(6, Ta.eco || 25)), 1, 12);
        const spEach = clamp(Math.ceil(targetTot / nAlt), Math.ceil(Ta.lo * 0.8), Math.floor(Ta.hi * 0.95));
        const totAlt = Math.min(400, Math.max(targetTot, nAlt * spEach));
        if (totAlt >= targetTot) {
          add(`Extend to ${totAlt} m (${nAlt} × ${f1v(totAlt / nAlt)} m) using ${Ta.label}`, { type: kAlt, total: totAlt, spans: nAlt, spanAuto: false, spanMode: "equal", typeMode: "same", dAuto: true, goal: "cost", cont: nAlt > 1 });
        }
      });
    }

    // Grades including Deck Slab and M55/M60 + Exposure min grade
    const expMin = _expMinGrade(p.exposure, t);
    if (Math.min(p.fckG, p.fckD, p.fckS) < expMin) {
      add(`Meet IRC:112 Exposure min grade (M${expMin})`, { fckG: Math.max(p.fckG, expMin), fckD: Math.max(p.fckD, expMin), fckS: Math.max(p.fckS, expMin) });
    }
    if (p.fckS < 60) add(`Raise substructure grade to M${Math.min(60, p.fckS + 5)}`, { fckS: Math.min(60, p.fckS + 5) });
    if (short && !STEEL_TYPES.includes(t) && p.fckG < 60) add(`Raise girder grade to M${Math.min(60, p.fckG + 5)}`, { fckG: Math.min(60, p.fckG + 5) });
    if (p.fckD < 50) add(`Raise deck slab grade to M${Math.min(50, p.fckD + 5)}`, { fckD: Math.min(50, p.fckD + 5) });
    if (!box && t !== "slab") {
      const curDs = numOk(p.midasDsOv) && +p.midasDsOv > 0.12 ? +p.midasDsOv : defaultDsForBridge(p);
      [0.25, 0.28, 0.30, 0.32].forEach(dsTry => {
        if (dsTry > curDs + 0.01) add(`Increase deck slab thickness to ${Math.round(dsTry * 1000)} mm`, { midasDsOv: dsTry });
      });
    }
    if (["tbeam", "psci", "splate", "sbox"].includes(t)) {
      const curNg = (numOk(p.midasNgOv) && +p.midasNgOv >= 1)
        ? Math.round(+p.midasNgOv)
        : ((typeof res !== "undefined" && res && res.S && res.S.nG) ? res.S.nG : 0);
      if (curNg >= 1 && curNg < 10) add(`Add 1 extra girder (${curNg + 1} girders at closer spacing)`, { midasNgOv: curNg + 1 });
    }

    // Foundations: separate Pier / Abutment + unified Both-Foundations + selective _clearFoundSizes ("p" | "a" | "both")!
    const hasPiersFix = !box && (long ? t !== "arch" : effectiveSpanCount(p) > 1);
    const hasManPier = ["B", "L", "T", "N", "Len", "NW", "D", "Df"].some(k => p["pf" + k] != null);
    const hasManAbut = ["B", "L", "T", "N", "Len", "NW", "D", "Df"].some(k => p["af" + k] != null);
    if (!box && (hasManPier || hasManAbut)) {
      const manLbl = p.foundAbut && p.foundAbut !== p.foundPier ? `${p.foundPier}/${p.foundAbut}` : (p.foundPier || p.found);
      add(`Reset manual ${manLbl} dimensions to Auto IRC:78 size`, {
        found: p.foundPier || p.found,
        foundPier: p.foundPier || p.found,
        foundAbut: p.foundAbut || p.found,
        _clearFoundSizes: "both",
      }, true);
      if (hasManPier && hasPiersFix) {
        add("Auto-deepen / reset manual Pier foundation to IRC:78 scour depth", { foundPier: p.foundPier || p.found, _clearFoundSizes: "p" }, true);
      }
      if (hasManAbut) {
        add("Auto-deepen / reset manual Abutment foundation to IRC:78 scour depth", { foundAbut: p.foundAbut || p.found, _clearFoundSizes: "a" }, true);
      }
    }
    if (!box) {
      ["auto", "open", "raft", "pile10", "pile12", "pile15", "pile20", "well"].forEach(f => {
        if (!FOUND_LABEL[f]) return;
        if (hasPiersFix) {
          add(`Use ${FOUND_LABEL[f].toLowerCase()} for all foundations (Piers & Abutments)`, { found: f, foundPier: f, foundAbut: f, _clearFoundSizes: "both" });
          add(`Use ${FOUND_LABEL[f].toLowerCase()} for Piers`, { found: f, foundPier: f, _clearFoundSizes: "p" });
        }
        add(`Use ${FOUND_LABEL[f].toLowerCase()} for Abutments`, { foundAbut: f, _clearFoundSizes: "a" });
      });
      [10, 20, 30].forEach(v => {
        if (v > (p.fm || 0)) add(`Add ${v} % margin to the foundation size`, { fm: v });
      });
    }

    // Piers & Abutments
    if (short && hasPiersFix) ["multi", "single", "hammer", "wall"].forEach(k => add(`Change pier type to ${k}`, { pier: k }));
    if (!box) ["wall", "spill", "counterfort"].forEach(k => add(`Change abutment type to ${k}`, { abutType: k }));

    // Spans: BOTH decrease (-1) AND increase (+1, +2) with river waterway guard (>= 12 m)
    if (short && !isCustomOrAppr) {
      [-1, 1, 2].forEach(dx => {
        const n = p.spans + dx;
        if (n >= 1 && n <= 12 && (!p.river || p.total / n >= 12)) {
          add(`Use ${n} span${n > 1 ? "s" : ""} of ${f1v(p.total / n)} m`, { spans: n, spanAuto: false, spanMode: "equal", typeMode: "same", cont: n > 1 && p.type !== "truss" ? p.cont : false });
        }
      });
      if (p.spans > 1 && !p.cont && t !== "truss") add("Make spans continuous", { cont: true });
    }

    // Long-span geometric & deck variants + Approach retaining walls + Box culvert cell variants (restored from original HTML)
    if (t === "cs" || t === "extra" || t === "susp") {
      [0.05, -0.05].forEach(d => {
        const v = Math.round((p.sideR + d) * 100) / 100;
        if (v >= 0.3 && v <= 0.6) add(`Change the side span to ${f0v(v * 100)} % of the main span`, { sideR: v });
      });
    }
    if (t === "cs") {
      add(`Use a ${p.csDeck === "psc" ? "composite steel" : "PSC concrete"} deck`, { csDeck: p.csDeck === "psc" ? "comp" : "psc" });
      ["fan", "semi", "harp"].forEach(a => add(`Use a ${({ fan: "fan", semi: "semi-fan", harp: "harp" })[a]} stay arrangement`, { csArr: a }));
    }
    if (t === "susp") [9, 10, 11].forEach(s => add(`Use a cable sag of 1 in ${s}`, { sag: s }));
    if (t === "arch") [5, 6, 7].forEach(s => add(`Use an arch rise of 1 in ${s}`, { rise: s }));
    if (p.rwType === "rcc") add("Use an RE wall for the approaches", { rwType: "re" });
    if (p.rwType === "re") add("Use an RCC retaining wall for the approaches", { rwType: "rcc" });
    if (p.rwType !== "none") {
      [1.5, 3].forEach(d => {
        const h = p.rwH - d;
        if (h >= 1.5) add(`Lower the wall to ${f1v(h)} m (regrade or use tiered walls)`, { rwH: h, rwAuto: false });
      });
    }
    if (box) {
      [1, 2].forEach(x => { const n = p.spans + x; if (n <= 8) add(`Use ${n} cells instead of ${p.spans}`, { spans: n }); });
      if (p.spans > 1) add(`Use ${p.spans - 1} cells instead of ${p.spans}`, { spans: p.spans - 1 });
    }

    // Bridge types (GUARDRAIL: never suggest boxb on river when H > 5.5 m!)
    if (short || long) {
      Object.keys(TYPES).filter(k => k !== t).forEach(k => {
        if (k === "boxb" && (p.river || p.H > 5.5 || p.total > 35)) return;
        const T = TYPES[k];
        if (LONG_TYPES.includes(k)) {
          if (p.total >= T.lo * 0.85) add(`Change bridge type to ${T.label}`, { type: k, main: clamp(p.total * 0.55, T.lo, T.hi), typeMode: "same", cont: false });
        } else if (short) {
          add(`Change bridge type to ${T.label}`, { type: k, typeMode: "same", cont: p.spans > 1 && k !== "truss" ? p.cont : false });
        } else if (long && !LONG_TYPES.includes(k) && p.total <= T.hi * 4) {
          add(`Change bridge type to multi-span ${T.label}`, { type: k, spans: clamp(Math.ceil(p.total / T.eco), 2, 10), typeMode: "same", cont: true });
        }
      });
    }
    return out;
  };

  // Override startFix & startFound so Preview cost/check evaluation uses the EXACT same preparePatchedP pipeline as clicking Apply!
  const _PAIR_META_KEYS = new Set(["_clearFoundSizes", "spanAuto", "spanMode", "typeMode", "dAuto", "goal", "cont"]);
  window.startFix = function startFix(r) {
    const key = fixKey();
    if (fixState.key === key && (fixState.results || fixState.running)) return;
    const tok = ++fixState.tok;
    fixState = { key, running: true, results: null, done: 0, all: 0, tok, apply: [] };
    const base = window.scoreOf(r);
    const vs = window.variantsFor(P);
    fixState.all = vs.length;
    const found = [];
    let i = 0;
    const step = () => {
      if (fixState.tok !== tok) return;
      const t0 = Date.now();
      while (i < vs.length && Date.now() - t0 < 60) {
        const v = vs[i++];
        try {
          const p2 = preparePatchedP(P, v.apply);
          const r2 = analyzeAny(p2, R, A);
          const sc = window.scoreOf(r2);
          found.push({ v, sc, d: base.total > 0 ? ((sc.total - base.total) / base.total) * 100 : 0 });
        } catch (e) {}
        fixState.done = i;
      }
      if (i < vs.length) {
        updateFixBody();
        setTimeout(step, 0);
        return;
      }
      // Build 2-parameter combinations from best partial improvers when no single change achieves 0 fails
      const ok1 = found.filter(f => f.sc.fails === 0);
      if (!ok1.length && base.fails > 0) {
        const part = found.filter(f => f.sc.fails < base.fails).sort((a, b) => (a.sc.fails - b.sc.fails) || (a.d - b.d)).slice(0, 8);
        const pairs = [];
        for (let a = 0; a < part.length; a++) {
          const ka = Object.keys(part[a].v.apply).filter(k => !_PAIR_META_KEYS.has(k));
          for (let b = a + 1; b < part.length; b++) {
            const kb = Object.keys(part[b].v.apply).filter(k => !_PAIR_META_KEYS.has(k));
            if (!ka.length || !kb.length || ka.some(k => kb.includes(k))) continue;
            pairs.push([part[a], part[b]]);
          }
        }
        for (const [a, b] of pairs) {
          try {
            const cfA = a.v.apply._clearFoundSizes, cfB = b.v.apply._clearFoundSizes;
            const mergedCf = (cfA && cfB && cfA !== cfB) ? "both" : (cfB || cfA);
            const ap = Object.assign({}, a.v.apply, b.v.apply);
            if (mergedCf) ap._clearFoundSizes = mergedCf;
            const pPair = preparePatchedP(P, ap);
            const r2 = analyzeAny(pPair, R, A);
            const sc = window.scoreOf(r2);
            found.push({
              v: { label: a.v.label + " + " + b.v.label.charAt(0).toLowerCase() + b.v.label.slice(1), apply: ap },
              sc,
              d: base.total > 0 ? ((sc.total - base.total) / base.total) * 100 : 0,
              pair: true,
            });
          } catch (e) {}
        }
      }
      fixState.running = false;
      fixState.results = { base, list: found };
      updateFixBody();
    };
    setTimeout(step, 120);
  };

  window.startFound = function startFound(r) {
    if (r.autoFound || P.type === "boxb") return;
    const key = fixKey();
    if (foundState.key === key && (foundState.results || foundState.running)) return;
    const tok = ++foundState.tok;
    foundState = { key, running: true, results: null, done: 0, all: FOUND_OPTS.length, tok };
    const out = [];
    let i = 0;
    const step = () => {
      if (foundState.tok !== tok) return;
      const t0 = Date.now();
      while (i < FOUND_OPTS.length && Date.now() - t0 < 60) {
        const o = FOUND_OPTS[i++];
        try {
          const pCand = preparePatchedP(P, { found: o, foundPier: o, foundAbut: o, _clearFoundSizes: "both" });
          const r2 = analyzeAny(pCand, R, A);
          const bad = _enhancedFoundFails(r2);
          out.push({
            o,
            label: FOUND_LABEL[o],
            fails: bad.length,
            cost: r2.total,
            ok: bad.length === 0,
            rows: r2.long ? (r2.towerFound ? foundRows(r2.towerFound) : []) : (r2.pier ? foundRows(r2.pier.fnd) : []),
            abRows: r2.ab ? foundRows(r2.ab.f) : [],
            failing: bad.map(c => c.label),
          });
        } catch (e) {}
        foundState.done = i;
      }
      if (i < FOUND_OPTS.length) {
        const el = document.getElementById("foundopts");
        if (typeof tab !== "undefined" && tab === "found" && el) el.innerHTML = window.foundOptsHTML(res);
        setTimeout(step, 0);
        return;
      }
      foundState.running = false;
      foundState.results = out;
      const el = document.getElementById("foundopts");
      if (typeof tab !== "undefined" && tab === "found" && el) el.innerHTML = window.foundOptsHTML(res);
    };
    setTimeout(step, 120);
  };

  window.fixListHTML = function fixListHTML() {
    if (fixState.running || !fixState.results) return `<div class="dl-compact-bar"><span>Testing alternatives…</span><span class="dl-kpi-chip"><span class="v">${fixState.done}/${fixState.all}</span></span></div>`;
    fixState.apply = [];
    const { base, list } = fixState.results;
    const renderCards = items => items.map((f, i) => {
      fixState.apply.push(f.v.apply);
      const st = f.sc.fails === 0
        ? (f.sc.warns === 0 ? `<span class="pill ok">0 Fails</span>` : `<span class="pill ok">Pass (${f.sc.warns} Warn)</span>`)
        : `<span class="pill warn">${f.sc.fails} Fail</span>`;
      const dc = f.d >= 0 ? "+" + f1v(f.d) : f1v(f.d);
      const dcCls = f.d > 0.5 ? "is-warn" : (f.d < -0.5 ? "is-ok" : "");
      return `<div class="fixcard">
        <div class="top"><span class="name">${esc(f.v.label)}</span>${st}</div>
        <div class="dl-kpi-strip" style="margin-top:6px">
          <span class="dl-kpi-chip ${dcCls}"><span class="k">Cost</span><span class="v">${dc}%</span></span>
          <span class="dl-kpi-chip"><span class="k">Total</span><span class="v">${money(f.sc.total)}</span></span>
          ${f.pair ? `<span class="dl-kpi-chip"><span class="k">Mode</span><span class="v">Combined</span></span>` : ""}
          <button type="button" class="m-btn sm" style="margin-left:auto" data-fix-v4="${i}">✓ Apply</button>
        </div>
      </div>`;
    }).join("");

    if (base.fails === 0) {
      const opt = list.filter(f => f.sc.fails === 0 && f.sc.warns <= base.warns && f.d < -1).sort((a, b) => a.d - b.d).slice(0, 6);
      return `<div class="dl-compact-bar"><span><b>0 Failing Checks</b>${opt.length ? " — Economy Options" : " — Optimal"}</span><span class="pill ok">All Pass</span></div>` + (opt.length ? renderCards(opt) : "");
    }
    const passAll = list.filter(f => f.sc.fails === 0).sort((a, b) => (a.sc.warns - b.sc.warns) || (a.d - b.d)).slice(0, 8);
    const partial = list.filter(f => f.sc.fails > 0 && f.sc.fails < base.fails).sort((a, b) => (a.sc.fails - b.sc.fails) || (a.d - b.d)).slice(0, 4);
    if (passAll.length) {
      return `<div class="dl-compact-bar"><span><b>Fixes Passing All Checks</b> (${passAll.length})</span><span class="pill fail">${base.fails} Failing Now</span></div>` + renderCards(passAll);
    }
    if (partial.length) {
      return `<div class="dl-compact-bar"><span><b>Partial Fixes</b> (reduces fails)</span><span class="pill warn">${base.fails} Failing Now</span></div>` + renderCards(partial);
    }
    return `<div class="fixcard">
      <div class="top"><span class="name">Combined Fix Required</span><span class="pill warn">${base.fails} Fails</span></div>
      <div class="dl-kpi-strip" style="margin-top:6px">
        <span class="dl-kpi-chip"><span class="k">Scope</span><span class="v">Length / FRL / Foundation</span></span>
        <button type="button" class="m-btn sm primary" style="margin-left:auto" id="dl-fix-autocorrect-all">⚡ Auto-Correct</button>
      </div>
    </div>`;
  };

  // ---------- 9. Wrap Tab 5 (summaryHTML) & Tab 7 (ratesHTML) ----------
  const _origSummaryHTML = typeof summaryHTML === "function" ? summaryHTML : null;
  if (_origSummaryHTML) {
    window.summaryHTML = function summaryHTML(r) {
      let h = "";
      const pw = r.P || P, sc = r.siteCtx;
      if (sc && (sc.isSurvey || pw.river)) {
        const reqCW = pw.river && sc.reqClearWaterway ? sc.reqClearWaterway : null;
        let scourRowHtml = "";
        if (sc.pierScourRL != null) {
          const isMulti = (r.nS || pw.spans || 1) > 1;
          const abMult = pw.abutType === "spill" ? "2.0" : "1.27";
          const modeLbl = sc.isRockBed ? "Hard Rock (0 m)" : (sc.scourModeEff === "auto" ? "Auto Lacey" : `Manual ${f1v(sc.effScour)}m`);
          const zoneLbl = sc.scourZoneEff === "confined" ? "Confined HFL" : "Full Khadir";
          const tipDetail = sc.isRockBed
            ? "Hard Rock Bed — Non-Scourable (0.0 m scour per IRC:78 Cl. 703.2.2.2)."
            : (sc.scourModeEff === "auto"
              ? `IRC:78 Lacey: Qf = ${f0v(sc.qDesign)} m³/s (${sc.qFac}×Q), W_HFL = ${f1v(sc.wettedWidth)} m, Le = ${f1v(sc.leEff)} m, d_sm = ${f2v(sc.laceyDsm)} m · ${zoneLbl}${sc.wettedArea ? ` · A = ${f0v(sc.wettedArea)} m², V = ${f2v(sc.vEff)} m/s` : ""}`
              : `Manual ${f1v(sc.effScour)} m below bed · implied d_sm = ${f2v(sc.dSmEq || 0)} m below HFL · ${zoneLbl}`);
          const chips = [
            `<span class="dl-kpi-chip"><span class="k">Basis</span><span class="v">${esc(modeLbl)}</span></span>`,
            !sc.isRockBed && sc.scourModeEff === "auto" ? `<span class="dl-kpi-chip"><span class="k">Q<sub>f</sub></span><span class="v">${f0v(sc.qDesign)} m³/s</span></span>` : "",
            !sc.isRockBed && sc.scourModeEff === "auto" ? `<span class="dl-kpi-chip"><span class="k">L<sub>e</sub></span><span class="v">${f1v(sc.leEff)} m</span></span>` : "",
            !sc.isRockBed ? `<span class="dl-kpi-chip"><span class="k">d<sub>sm</sub></span><span class="v">${f2v(sc.scourModeEff === "auto" ? sc.laceyDsm : (sc.dSmEq || 0))} m</span></span>` : "",
            sc.isRockBed
              ? `<span class="dl-kpi-chip is-ok"><span class="k">Rock RL</span><span class="v">${f2v(sc.pierScourRL)} m</span></span>`
              : (isMulti
                ? `<span class="dl-kpi-chip"><span class="k">Pier MSL</span><span class="v">${f2v(sc.pierScourRL)} m</span></span><span class="dl-kpi-chip"><span class="k">Abut MSL</span><span class="v">${f2v(sc.abutScourRL)} m</span></span>`
                : `<span class="dl-kpi-chip"><span class="k">Abut MSL (${abMult}d)</span><span class="v">${f2v(sc.abutScourRL)} m</span></span>`),
          ].filter(Boolean).join("");
          scourRowHtml = `<tr>
            <td><span style="display:inline-flex;align-items:center;gap:6px"><b>IRC:78 Scour Envelope</b><span class="dl-tip-btn" title="${esc(tipDetail)}" aria-label="Scour derivation">?</span></span></td>
            <td><div class="dl-kpi-strip" style="justify-content:flex-end">${chips}</div></td>
          </tr>`;
        }
        h += `<div class="grp">Hydraulics &amp; Crossing Envelope</div><table>` +
          `<tr><td>Road FRL / HFL / LWL</td><td class="n">${f2v(sc.frlDef)} m / ${sc.hfl != null ? f2v(sc.hfl) + " m" : "Dry"} / ${sc.lwl != null ? f2v(sc.lwl) + " m" : "—"}</td></tr>` +
          (sc.minSafeFrl != null ? `<tr><td>Min Safe FRL (IRC:5)</td><td class="n">${f2v(sc.minSafeFrl)} m (D=${f2v(sc.dEffUsed)} m, WC=${f2v(sc.wcUsed)} m)</td></tr>` : "") +
          (sc.availVC != null ? `<tr><td>Vertical Clearance (Avail / Req)</td><td class="n">${f2v(sc.availVC)} m / ≥ ${f2v(sc.reqVC)} m (Afflux ${f2v(sc.afflux)} m)</td></tr>` : "") +
          (reqCW ? `<tr><td>Clear Waterway (Prov / Req)</td><td class="n">${f1v(sc.clearWaterwayProvided)} m / ≥ ${f1v(reqCW)} m</td></tr>` : "") +
          (sc.areaObstructed > 0 ? `<tr><td>Afflux &amp; Flow Section</td><td class="n">h=${f2v(sc.afflux)} m · A=${f0v(sc.areaUnobstructed)} m² · Q=${f0v(sc.qEff)} m³/s · V=${f2v(sc.vEff)} m/s</td></tr>` : "") +
          scourRowHtml +
          `</table>`;
      }
      h += `<div class="grp">Site, Hydraulics &amp; Support Levels Schedule</div><table>` +
        `<tr><th>Support</th><th>Position</th><th>Chainage</th><th>FRL</th><th>Soffit RL</th><th>GL / Bed</th><th>Scour RL</th><th>Req. FL</th><th>Founding RL</th><th>Height H</th></tr>` +
        (sc ? sc.supportLevels : []).map(s => `<tr><td><b>${esc(s.name)}</b></td><td>${esc(s.abut_pos_label || "—")}</td><td class="n">${f1v(s.chainage_m)} m</td><td class="n">${f2v(s.frl_m)} m</td><td class="n">${f2v(s.soffit_m)} m</td><td class="n">${f2v(s.gl_m)} m</td><td class="n">${s.scour_rl_m != null ? f2v(s.scour_rl_m) + " m" : "—"}</td><td class="n">${s.req_founding_rl_m != null ? "≤ " + f2v(s.req_founding_rl_m) + " m" : "—"}</td><td class="n"><b>${s.founding_rl_m != null ? f2v(s.founding_rl_m) + " m" : "—"}</b></td><td class="n">${f2v(s.height_m)} m</td></tr>`).join("") +
        `</table>`;
      h += `<table>` +
        `<tr><td>Skew Angle / Support Skew Width / Curve R</td><td class="n">${f1v(pw.skewDeg || 0)}° (${pw.skewDeg > 0 ? `W_skew = ${f2v(r.skewSupportWidth || (pw.W || 8.5) / Math.cos((pw.skewDeg * PI) / 180))} m, channel-aligned` : "Square"}) / ${pw.curveRadius > 0 ? f0v(pw.curveRadius) + " m" : "Straight"}</td></tr>` +
        `<tr><td>IRC Live Load Class</td><td class="n">${pw.llClass === "heavy" ? "Class A + 70R + SV (385 t)" : pw.llClass === "rural" ? "Class A Only (Rural)" : "Class A + 70R"}</td></tr>` +
        `<tr><td>Exposure &amp; Steels</td><td class="n">${String(pw.exposure || "moderate").replace("_", " ")} · ${steelGradesTxt(pw)}</td></tr>` +
        `<tr><td>Abutment / Bearing / Approach Slab</td><td class="n">${pw.type === "boxb" ? `Box culvert / None / ${(pw.approachSlab !== false && (+pw.cover || 0) < 0.5) ? "2 × 3.5 m RCC" : "None (buried fill)"}` : `${pw.abutType || "wall"} / ${(r.brg && r.brg.selType) || pw.brgType} / ${pw.approachSlab !== false ? "2 × 3.5 m RCC" : "None"}`}</td></tr>` +
        (pw.sorSource ? `<tr><td>Rate Basis / SOR Reference</td><td class="n">${esc(pw.sorSource)}</td></tr>` : "") +
        `</table>`;
      const rFix = (!r.long && r.S && r.S.type && r.P && r.P.type !== r.S.type)
        ? Object.assign({}, r, { P: Object.assign({}, r.P, { type: r.S.type }) })
        : r;
      let baseSum = _origSummaryHTML(rFix);
      baseSum = baseSum.replace(/Fe 500D/g, esc(pw.rebarGrade || "Fe500D")).replace(/E350/g, esc(pw.steelGrade || "E350"));
      if (r.brg && r.brg.selType === "spherical") {
        baseSum = baseSum.replace(/Elastomeric \(≤ 1200 kN\)|POT-PTFE/g, "Spherical bearing (IRC:83)");
      }
      baseSum += `<table><tr><td>Embodied carbon (indicative)</td><td class="n">${f0v((r.totals && r.totals.carbon) || 0)} tCO₂e</td></tr></table>`;
      return h + baseSum;
    };
  }

  const _origRatesHTML = typeof ratesHTML === "function" ? ratesHTML : null;
  if (_origRatesHTML) {
    window.ratesHTML = function ratesHTML() {
      const h = `<div class="f" style="margin-bottom:12px"><label for="dl-sor-source"><span>Rate Basis / SOR Reference</span></label><input class="num" type="text" id="dl-sor-source" value="${esc(P.sorSource || "")}" placeholder="e.g., HSR 2021 / PWD SOR 2025 + Market"></div>`;
      const gRe = (typeof P !== "undefined" && P.rebarGrade) || "Fe500D";
      const gSt = (typeof P !== "undefined" && P.steelGrade) || "E350";
      const baseH = _origRatesHTML()
        .replace(/Reinforcement Fe 500D/g, "Reinforcement " + esc(gRe))
        .replace(/Structural steel, fabricated and erected/g, "Structural steel (" + esc(gSt) + "), fabricated and erected");
      return h + baseH;
    };
  }

  // ---------- 9B. Tab 8 Multi-Option DPR Compare (A / B / C / D) + Report PDF & Excel Workbook Integration ----------
  const COMPARE_SLOTS = ["A", "B", "C", "D"];
  const COMPARE_STORAGE_KEY = "dlsb.compare.v4";
  const cloneObj = o => (o == null ? o : JSON.parse(JSON.stringify(o)));

  if (typeof TABS !== "undefined") {
    const cmpT = TABS.find(t => t[0] === "compare");
    if (cmpT) cmpT[1] = "Compare A–D";
  }

  let compareSlots = { A: null, B: null, C: null, D: null };

  function loadCompareStore() {
    try {
      const raw = typeof store !== "undefined" ? store.get(COMPARE_STORAGE_KEY) : localStorage.getItem(COMPARE_STORAGE_KEY);
      if (!raw) return;
      const obj = JSON.parse(raw);
      if (obj && typeof obj === "object") {
        COMPARE_SLOTS.forEach(s => {
          const entry = obj[s];
          if (entry && entry.P && typeof TYPES !== "undefined" && TYPES[entry.P.type] && entry.metrics) {
            compareSlots[s] = entry;
          } else {
            compareSlots[s] = null;
          }
        });
      }
    } catch (_) {}
  }

  function saveCompareStore() {
    try {
      const serialized = JSON.stringify(compareSlots);
      if (typeof store !== "undefined") store.set(COMPARE_STORAGE_KEY, serialized);
      else localStorage.setItem(COMPARE_STORAGE_KEY, serialized);
    } catch (_) {}
    try {
      if (typeof snapA !== "undefined") {
        if (compareSlots.A && compareSlots.A.metrics) {
          const m = compareSlots.A.metrics;
          snapA = {
            m: [
              ["Project cost", m.total],
              ["Cost per m² deck (bridge only)", m.perDeck],
              ["Girder depth (m)", m.depth],
              ["Concrete (m³)", m.conc],
              ["Steel, all (MT)", m.steel],
              ["Carbon (tCO₂e)", m.carbon],
            ],
            label: m.label,
          };
        } else {
          snapA = null;
        }
      }
    } catch (_) {}
  }

  function effectiveTotalLength(p, r) {
    if (!p) return 0;
    if (p.type === "boxb") return (r && r.sk && numOk(r.sk.Lout)) ? +r.sk.Lout : (+p.total || 0);
    if (typeof LONG_TYPES !== "undefined" && LONG_TYPES.includes(p.type)) {
      if (r && r.sk && numOk(r.sk.Lt)) return +r.sk.Lt;
      return p.type === "arch" ? (+p.main || 0) : (+p.main || 0) * (1 + 2 * (+p.sideR || 0.42));
    }
    if (r && Array.isArray(r.spanX) && r.spanX.length >= 2) {
      return +(r.spanX[r.spanX.length - 1] - r.spanX[0]);
    }
    return +p.total || 0;
  }

  function foundationShort(p, r) {
    if (!p) return "—";
    if (p.type === "boxb") return "Box base slab (raft)";
    const lbl = k => (typeof FOUND_LABEL !== "undefined" && FOUND_LABEL[k]) ? FOUND_LABEL[k].replace(" (trial all, pick cheapest)", "") : k;
    const fp = p.foundPier || p.found || "auto";
    const fa = p.foundAbut || fp;
    const pTxt = fp === "auto"
      ? (r && r.autoFound ? `${lbl(r.autoFound.chosen)} (auto)` : "Auto")
      : lbl(fp);
    if (fa === fp) return pTxt;
    const aTxt = fa === "auto"
      ? (r && r.ab && r.ab.f ? `${lbl(r.ab.f.kind === "pile" ? "pile" + Math.round((r.ab.f.Dp || 1.2) * 10) : r.ab.f.kind)} (auto)` : "Auto")
      : lbl(fa);
    return `Pier: ${pTxt} / Ab: ${aTxt}`;
  }

  function buildOptionLabel(p, r) {
    if (!p || typeof TYPES === "undefined") return "Design option";
    const T0 = TYPES[p.type] || { label: p.type };
    const effTot = effectiveTotalLength(p, r);
    const nS = (r && r.nS) || p.spans || 1;
    if (p.type === "boxb") {
      const bc = r && r.sk ? r.sk.Bc : Math.max(2, (p.total - 0.3 * (p.spans + 1)) / Math.max(1, p.spans));
      return `${T0.label} · ${nS} cell${nS > 1 ? "s" : ""} (${f2v(bc)}×${f2v(p.boxH || 3)} m, L=${f1v(effTot)} m)`;
    }
    if (typeof LONG_TYPES !== "undefined" && LONG_TYPES.includes(p.type)) {
      if (p.type === "arch") return `${T0.label} · Main ${f1v(p.main || effTot)} m`;
      const sk = (r && r.sk) || {};
      const lm = sk.Lm || p.main || 150;
      const ls = sk.Ls != null ? sk.Ls : lm * (p.sideR || 0.42);
      const lt = sk.Lt || (lm + 2 * ls);
      return `${T0.label} · ${f0v(ls)}+${f0v(lm)}+${f0v(ls)} m = ${f0v(lt)} m`;
    }
    const pMode = typeof profileModeOf === "function" ? profileModeOf(p) : "level";
    if (pMode === "approach") {
      return `${T0.label} · ${f1v(effTot)} m (${nS} spans: ${p.apprSpans}×${f0v(p.apprLen)}+${p.centerSpans || 0}×${f0v(p.centerLen)}+${p.apprSpans}×${f0v(p.apprLen)} m, approach)`;
    }
    if (p.spanMode === "custom" && r && Array.isArray(r.spanX) && r.spanX.length >= 2) {
      const sLens = r.spanX.slice(1).map((x, i) => x - r.spanX[i]);
      const spanTxt = sLens.length <= 5 ? sLens.map(f1v).join("+") + " m" : `${sLens.length} unequal spans`;
      return `${T0.label} · ${f1v(effTot)} m (Custom: ${spanTxt}${p.typeMode === "vary" ? ", varied" : ""})`;
    }
    const extras = [];
    if (p.typeMode === "vary") extras.push("varied");
    if (p.cont) extras.push("Cont.");
    if (pMode === "grade" && p.grade) extras.push(`${f1v(p.grade)}% grade`);
    return `${T0.label} · ${f1v(effTot)} m (${nS}×${f1v(effTot / Math.max(1, nS))} m${extras.length ? ", " + extras.join(", ") : ""})`;
  }

  function buildOptionMeta(p, r) {
    if (!p) return "";
    const parts = [];
    if (+p.skewDeg > 0) parts.push(`Skew ${f0v(p.skewDeg)}°`);
    parts.push(`Found: ${foundationShort(p, r)}`);
    const soilLbl = p.groundMode === "borehole"
      ? `Borehole (${r && r.soilEff ? r.soilEff.sbc + " kPa" : "layered"})`
      : (typeof SOIL !== "undefined" && SOIL[p.soil] ? SOIL[p.soil].label.split("(")[0].trim() : p.soil);
    if (soilLbl) parts.push(soilLbl);
    if (p.type !== "boxb") parts.push(`Zone ${["", "", "II", "III", "IV", "V"][p.zone] || p.zone}`);
    return parts.join(" · ");
  }

  function extractCompareMetrics(p, r) {
    const chks = (r && Array.isArray(r.checks)) ? r.checks : [];
    const sc = window.scoreOf ? window.scoreOf(r) : {
      fails: chks.filter(c => c.status === "fail").length,
      warns: chks.filter(c => c.status === "warn").length,
      total: (r && r.total) || 0,
    };
    let maxU = 0, govCheck = "";
    chks.forEach(c => {
      const u = Number(c.util) || 0;
      if (u >= maxU) { maxU = u; govCheck = c.label || ""; }
    });
    const maxUtilPct = Math.round(maxU * 100);
    const status = sc.fails > 0 ? "fail" : sc.warns > 0 ? "warn" : "ok";
    const statusText = sc.fails > 0
      ? `${sc.fails} Fail${sc.warns ? " · " + sc.warns + " Warn" : ""}`
      : sc.warns > 0 ? `Pass (${sc.warns} Warn)` : "All Pass";
    const sx = r && r.siteCtx;
    let vcText = `${f1v(p.H || 8)} m (dry H)`, vcPass = true;
    if (p.type === "boxb") {
      vcText = `Box H ${f2v(p.boxH || 3)} m (fill ${f2v(p.cover || 0)} m)`;
    } else if (sx && sx.availVC != null) {
      vcPass = sx.availVC >= (sx.reqVC || 0);
      vcText = `${f2v(sx.availVC)} m (req ${f2v(sx.reqVC)} m)`;
    } else if (p.river) {
      const scDisp = (sx && sx.effScour != null) ? sx.effScour : (p.scour || 0);
      vcText = `H=${f1v((sx && sx.isSurvey && sx.maxPierH) ? sx.maxPierH : (p.H || 8))} m · Scour ${f1v(scDisp)} m`;
    }
    const tots = (r && r.totals) || {};
    const per = typeof perDeck === "function" ? perDeck(r) : ((r && r.total && tots.deckArea) ? r.total / tots.deckArea : 0);
    return {
      label: buildOptionLabel(p, r),
      meta: buildOptionMeta(p, r),
      type: p.type,
      effTot: +effectiveTotalLength(p, r).toFixed(2),
      fails: sc.fails,
      warns: sc.warns,
      totalChecks: chks.length,
      status,
      statusText,
      maxUtilPct,
      govCheck: govCheck.slice(0, 64),
      vcText,
      vcPass,
      foundText: foundationShort(p, r),
      skewDeg: +p.skewDeg || 0,
      depth: +(r && r.S && r.S.D ? r.S.D : 0),
      total: +(r && r.total ? r.total : 0),
      perDeck: +per,
      conc: +(tots.conc || 0),
      steel: +((tots.rebar || 0) + (tots.strand || 0) + (tots.sst || 0)),
      carbon: +(tots.carbon || 0),
      byGrp: Object.assign({}, (r && r.byGrp) || {}),
    };
  }

  function nextAvailableSlot() {
    return COMPARE_SLOTS.find(s => !compareSlots[s]) || "D";
  }

  function filledCompareSlots() {
    return COMPARE_SLOTS.filter(s => Boolean(compareSlots[s])).map(s => compareSlots[s]);
  }

  function findBestPassingSlot(entries) {
    const pass = (entries || []).filter(e => e && e.metrics && e.metrics.fails === 0);
    if (!pass.length) return null;
    pass.sort((a, b) => (a.metrics.total - b.metrics.total) || (a.metrics.warns - b.metrics.warns));
    return pass[0].slot;
  }

  function pinCompareOption(slotName) {
    if (typeof P === "undefined" || typeof res === "undefined" || !res) return null;
    const slot = COMPARE_SLOTS.includes(slotName) ? slotName : nextAvailableSlot();
    const pCl = cloneObj(P), rCl = cloneObj(R), aCl = cloneObj(A);
    const metrics = extractCompareMetrics(pCl, res);
    compareSlots[slot] = { slot, P: pCl, R: rCl, A: aCl, metrics, savedAt: new Date().toISOString() };
    saveCompareStore();
    if (typeof tab !== "undefined" && tab === "compare" && typeof renderBody === "function") renderBody();
    if (typeof toast === "function") toast(`Pinned Option ${slot}: ${metrics.label}`);
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
    return compareSlots[slot];
  }

  function pinPatchToCompare(patch, slotName) {
    if (typeof P === "undefined" || typeof analyzeAny !== "function") return null;
    const slot = COMPARE_SLOTS.includes(slotName) ? slotName : nextAvailableSlot();
    const pTest = preparePatchedP(P, patch || {});
    const rTest = analyzeAny(pTest, R, A);
    const metrics = extractCompareMetrics(pTest, rTest);
    compareSlots[slot] = { slot, P: cloneObj(pTest), R: cloneObj(R), A: cloneObj(A), metrics, savedAt: new Date().toISOString() };
    saveCompareStore();
    return compareSlots[slot];
  }

  function pinResearchToCompare(rankedList) {
    if (!Array.isArray(rankedList) || !rankedList.length) return false;
    const topItems = rankedList.slice(0, 4);
    COMPARE_SLOTS.forEach((s, i) => {
      const rw = topItems[i];
      if (rw && rw.patch) {
        pinPatchToCompare(rw.patch, s);
      } else {
        compareSlots[s] = null;
      }
    });
    saveCompareStore();
    if (typeof tab !== "undefined") {
      tab = "compare";
      if (typeof renderTabs === "function") renderTabs();
      if (typeof renderBody === "function") renderBody();
    }
    if (typeof toast === "function") toast(`Pinned top ${topItems.length} research options into Compare A–D.`);
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
    return true;
  }

  function restoreCompareOption(slotName) {
    const entry = compareSlots[slotName];
    if (!entry || !entry.P) return false;
    try {
      const restored = Object.assign({}, DEFAULT_P, cloneObj(entry.P));
      if (restored.found && !restored.foundPier) restored.foundPier = restored.found;
      if (restored.foundPier && !restored.foundAbut) restored.foundAbut = restored.foundPier;
      P = restored;
      R = Object.assign({}, DEFAULT_RATES, cloneObj(entry.R || {}));
      A = cloneA(entry.A);
      if (typeof fixState !== "undefined") fixState.key = "";
      if (typeof foundState !== "undefined") foundState.key = "";
      keepBody = false;
      calc();
      renderInputs();
      renderTabs();
      renderBody();
      window.dispatchEvent(new CustomEvent("dl:context-changed"));
      if (typeof toast === "function") toast(`Restored Option ${slotName}: ${entry.metrics ? entry.metrics.label : ""}`);
      return true;
    } catch (e) {
      if (typeof toast === "function") toast("Restore failed: " + e.message);
      return false;
    }
  }

  function removeCompareOption(slotName) {
    if (!COMPARE_SLOTS.includes(slotName)) return;
    compareSlots[slotName] = null;
    saveCompareStore();
    if (typeof renderBody === "function") renderBody();
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
  }

  function clearCompareOptions() {
    compareSlots = { A: null, B: null, C: null, D: null };
    saveCompareStore();
    if (typeof renderBody === "function") renderBody();
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
  }

  loadCompareStore();
  saveCompareStore();

  function _deltaHtml(val, baseVal, invertGood) {
    if (!Number.isFinite(baseVal) || Math.abs(baseVal) < 1e-9 || !Number.isFinite(val)) return "";
    const pct = ((val - baseVal) / baseVal) * 100;
    if (Math.abs(pct) < 0.05) return `<span class="dl-cmp-delta">0.0%</span>`;
    const cls = invertGood ? (pct > 0.5 ? "dneg" : pct < -0.5 ? "dpos" : "") : (pct > 0.5 ? "dpos" : pct < -0.5 ? "dneg" : "");
    return `<span class="dl-cmp-delta ${cls}">${pct > 0 ? "+" : ""}${f1v(pct)}%</span>`;
  }

  function buildComparisonMatrixHTML(r, forPrint) {
    const filled = filledCompareSlots();
    if (!filled.length) return "";
    const curM = r ? extractCompareMetrics(r.P || P, r) : null;
    const cols = filled.concat(curM && !forPrint ? [{ slot: "NOW", isCur: true, metrics: curM }] : (curM ? [{ slot: "NOW", isCur: true, metrics: curM }] : []));
    const bestSlot = findBestPassingSlot(filled);
    const refA = (compareSlots.A && compareSlots.A.metrics) || filled[0].metrics;

    const allGroups = [];
    cols.forEach(c => Object.keys((c.metrics && c.metrics.byGrp) || {}).forEach(g => {
      if (!allGroups.includes(g)) allGroups.push(g);
    }));

    const colHdr = c => {
      const m = c.metrics;
      const isBest = !c.isCur && bestSlot && c.slot === bestSlot;
      return `<th class="${isBest ? "is-best" : ""}">${c.isCur ? "Current (Live)" : "Option " + c.slot}${isBest ? " ★" : ""}<br><small style="font-weight:500">${esc(m.label)}</small></th>`;
    };

    const stRow = `<tr><td><b>IRC Checks Status</b></td>` + cols.map(c => {
      const m = c.metrics;
      const isBest = !c.isCur && bestSlot && c.slot === bestSlot;
      return `<td class="${isBest ? "is-best" : ""}"><span class="pill ${m.status}">${esc(m.statusText)}</span></td>`;
    }).join("") + `</tr>`;

    const mkRow = (name, fn, deltaKey) => `<tr><td>${esc(name)}</td>` + cols.map(c => {
      const m = c.metrics;
      const isBest = !c.isCur && bestSlot && c.slot === bestSlot;
      const valTxt = fn(m);
      const dTxt = (deltaKey && refA && !(c.slot === (compareSlots.A ? "A" : filled[0].slot))) ? `<br>${_deltaHtml(m[deltaKey], refA[deltaKey], false)}` : "";
      return `<td class="n ${isBest ? "is-best" : ""}">${valTxt}${dTxt}</td>`;
    }).join("") + `</tr>`;

    const grpRows = allGroups.map(g => `<tr><td>${esc(g)} (₹ lakh)</td>` + cols.map(c => {
      const v = (c.metrics.byGrp && c.metrics.byGrp[g]) || 0;
      const isBest = !c.isCur && bestSlot && c.slot === bestSlot;
      return `<td class="n ${isBest ? "is-best" : ""}">${v > 0 ? lakh(v) : "—"}</td>`;
    }).join("") + `</tr>`).join("");

    return `<div class="m-table-scroll"><table class="${forPrint ? "dl-cmp-print-table" : "dl-cmp-table"}">
      <tr><th>Parameter</th>${cols.map(colHdr).join("")}</tr>
      ${stRow}
      ${mkRow("Max Utilization (%)", m => `<b>${m.maxUtilPct}%</b>${m.govCheck ? `<br><small style="color:var(--ink2)">${esc(m.govCheck)}</small>` : ""}`)}
      ${mkRow("Vertical Clearance / Height", m => `<span class="${m.vcPass ? "" : "dpos"}">${esc(m.vcText)}</span>`)}
      ${mkRow("Foundation (Pier / Abut)", m => esc(m.foundText))}
      ${mkRow("Girder / Overall Depth (m)", m => f2v(m.depth))}
      ${mkRow("Skew Angle (°)", m => m.skewDeg ? f1v(m.skewDeg) + "°" : "0°")}
      ${mkRow("Project Cost (incl. GST)", m => `<b>${esc(money(m.total))}</b>`, "total")}
      ${mkRow("Cost per m² Deck (bridge)", m => esc(rs(m.perDeck)), "perDeck")}
      ${mkRow("Concrete, all grades (m³)", m => f0v(m.conc), "conc")}
      ${mkRow("Steel, all types (MT)", m => f1v(m.steel), "steel")}
      ${mkRow("Embodied Carbon (tCO₂e)", m => f0v(m.carbon), "carbon")}
      ${allGroups.length ? `<tr><th colspan="${cols.length + 1}" style="text-align:left;background:var(--paper)">Group-wise Cost Breakdown (₹ lakh)</th></tr>${grpRows}` : ""}
    </table></div>`;
  }

  window.compareHTML = function compareHTML(r) {
    const nextSlot = nextAvailableSlot();
    const filled = filledCompareSlots();
    const bestSlot = findBestPassingSlot(filled);

    let h = `<div class="dl-compact-bar">
      <span style="display:inline-flex;align-items:center;gap:6px">
        <b>Compare Options A–D</b>
        <span class="dl-tip-btn" title="Pin up to 4 alternatives for side-by-side Cost, Utilization, Clearance, 1-click Restore, and Report PDF/Excel export.">?</span>
      </span>
      <div class="dl-cmp-slot-pills" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
        <button class="m-btn sm primary" type="button" id="pin">Pin as ${nextSlot}</button>
        ${COMPARE_SLOTS.map(s => `<button type="button" class="m-btn sm ${compareSlots[s] ? "is-filled" : ""}" data-cmp-pin="${s}" title="${compareSlots[s] ? "Overwrite Option " + s : "Pin current as Option " + s}">${compareSlots[s] ? "Update " + s : "Pin " + s}</button>`).join("")}
        ${filled.length ? `<button type="button" class="m-btn sm" id="dl-cmp-clear">Clear</button>` : ""}
      </div>
    </div>`;

    if (!filled.length) {
      const curM = extractCompareMetrics(r.P || P, r);
      h += `<div class="fixcard" style="margin-top:8px">
        <div class="top"><span class="name">Current: ${esc(curM.label)}</span><span class="pill ${curM.status}">${esc(curM.statusText)}</span></div>
        <div class="dl-kpi-strip" style="margin-top:6px">
          <span class="dl-kpi-chip"><span class="k">Util</span><span class="v">${curM.maxUtilPct}%</span></span>
          <span class="dl-kpi-chip"><span class="k">VC</span><span class="v">${esc(curM.vcText)}</span></span>
          <span class="dl-kpi-chip"><span class="k">Found</span><span class="v">${esc(curM.foundText)}</span></span>
          <span class="dl-kpi-chip"><span class="k">Cost</span><span class="v">${esc(money(curM.total))}</span></span>
        </div>
        <div style="font-size:var(--dl-fs-label,12px);color:var(--ink2);margin-top:6px">Pin Option A, adjust parameters, then pin B–D to compare side-by-side.</div>
      </div>`;
      return h;
    }

    h += `<div class="dl-cmp-cards">`;
    filled.forEach(entry => {
      const m = entry.metrics;
      const isBest = bestSlot && entry.slot === bestSlot;
      h += `<div class="dl-cmp-card ${isBest ? "is-best" : ""}">
        <div class="dl-cmp-card-hdr">
          <span class="dl-cmp-slot-badge">Option ${entry.slot}${isBest ? ` · <span class="pill ok">★ Best Passing</span>` : ""}</span>
          <span class="pill ${m.status}">${esc(m.statusText)}</span>
        </div>
        <div class="dl-cmp-card-title">${esc(m.label)}</div>
        <div class="dl-cmp-card-meta">${esc(m.meta)}</div>
        <div class="dl-cmp-card-stats">
          <span><b>${esc(money(m.total))}</b> (${esc(rs(m.perDeck))}/m²)</span>
          <span>Max Util <b>${m.maxUtilPct}%</b> · VC ${esc(m.vcText)}</span>
        </div>
        <div class="dl-cmp-card-acts">
          <button type="button" class="m-btn sm primary" data-cmp-restore="${entry.slot}">Load / Restore</button>
          <button type="button" class="m-btn sm" data-cmp-pin="${entry.slot}">Update</button>
          <button type="button" class="m-btn sm" data-cmp-del="${entry.slot}" title="Remove Option ${entry.slot}">&times;</button>
        </div>
      </div>`;
    });
    h += `</div>`;

    h += `<div class="grp">Side-by-Side Comparison (vs Option ${compareSlots.A ? "A" : filled[0].slot})</div>`;
    h += buildComparisonMatrixHTML(r, false);
    return h;
  };

  function bindCompareEvents() {
    const tb = document.getElementById("tabbody");
    if (!tb) return;
    const pinBtn = document.getElementById("pin");
    if (pinBtn) pinBtn.onclick = () => pinCompareOption();
    tb.querySelectorAll("[data-cmp-pin]").forEach(btn => {
      btn.onclick = () => pinCompareOption(btn.dataset.cmpPin);
    });
    tb.querySelectorAll("[data-cmp-restore]").forEach(btn => {
      btn.onclick = () => restoreCompareOption(btn.dataset.cmpRestore);
    });
    tb.querySelectorAll("[data-cmp-del]").forEach(btn => {
      btn.onclick = () => removeCompareOption(btn.dataset.cmpDel);
    });
    const clrBtn = document.getElementById("dl-cmp-clear");
    if (clrBtn) clrBtn.onclick = clearCompareOptions;
  }

  // ---------- 9B. Rich Stage-1 Checks UI: "See detail" Button + Full Calc Derivation + Manual Fix Guide + 1-Click Auto-Correct ----------
  function buildCheckManualFixGuide(c, r) {
    const p = (r && r.P) || P;
    const lbl = String(c.label || "");
    const grp = String(c.group || "");
    const uPct = Math.round((c.util || 0) * 100);
    const out = { calcSteps: c.steps || "", howToFix: "", sec: "Deck", focusKey: null, quickActions: [] };

    if (!out.calcSteps) {
      out.calcSteps = `Demand = ${c.demand} · Allowable / Capacity = ${c.cap} · Utilization = Demand / Capacity = ${uPct}% (${c.status === "fail" ? "> 100% Fails" : c.status === "warn" ? "95–100% Near limit" : "≤ 95% Safe"}).`;
    }

    if (/liquefaction/i.test(lbl)) {
      out.sec = "Substructure";
      out.focusKey = "foundPier";
      out.howToFix = "Substructure → switch to Ø1.2/1.5 m Bored Piles or Well (≥ 3D below loose sand), or increase Pile Length / +20% margin.";
      if ((p.foundPier || "auto") === "open" || (p.foundPier || "auto") === "raft" || (p.foundAbut || "auto") === "open" || (p.foundAbut || "auto") === "raft") {
        out.quickActions.push({ label: "Switch to Ø1.2m Bored Piles", patch: { found: "pile12", foundPier: "pile12", foundAbut: "pile12", _clearFoundSizes: "both" } });
      }
      if ((p.fm || 0) < 20) out.quickActions.push({ label: "+20% Foundation Margin", patch: { fm: 20 } });
    } else if (/Vertical clearance/i.test(lbl)) {
      out.sec = "Crossing";
      out.focusKey = p.crossingMode === "survey" ? "frl" : "H";
      out.howToFix = p.crossingMode === "survey"
        ? "Crossing → raise Road FRL (+0.5–1.5 m), or set Deck goal to Shallowest."
        : "Crossing → increase Deck Height H, or use a shallower girder depth.";
      if (p.crossingMode === "survey" && numOk(p.frl)) {
        out.quickActions.push({ label: "Raise FRL +0.75 m", patch: { frl: +(+p.frl + 0.75).toFixed(2) } });
      }
      if (p.dAuto && p.goal !== "depth") out.quickActions.push({ label: "Shallowest Girder Goal", patch: { goal: "depth" } });
    } else if (/waterway|Afflux/i.test(lbl)) {
      out.sec = "Crossing";
      out.focusKey = "total";
      out.howToFix = "Crossing → set Span Sizing to Auto (Survey), or increase Total Length to meet IRC:SP:13 waterway & afflux ≤ 0.30 m.";
      if (p.crossingMode === "survey") out.quickActions.push({ label: "Auto Waterway (IRC:SP:13)", patch: { spanAuto: true } });
    } else if (/continuity \(Q = A/i.test(lbl)) {
      out.sec = "Crossing";
      out.focusKey = "hydMode";
      out.howToFix = "Hydraulics → switch Hydraulics Basis to From V (Auto Q) or verify Discharge Q vs wetted area.";
      out.quickActions.push({ label: "Use Velocity V (Auto Q)", patch: { hydMode: "from_v" } });
    } else if (/Exposure.*min grade/i.test(lbl)) {
      const reqM = _expMinGrade(p.exposure, p.type);
      out.sec = "Concrete grades";
      out.focusKey = "fckD";
      out.howToFix = `Materials → raise concrete grades to ≥ M${reqM} (IRC:112 Table 14.2).`;
      out.quickActions.push({ label: `Set Grades ≥ M${reqM}`, patch: { fckG: Math.max(+p.fckG || 35, reqM), fckD: Math.min(50, Math.max(+p.fckD || 35, reqM)), fckS: Math.max(+p.fckS || 35, reqM) } });
    } else if (/Skew angle/i.test(lbl)) {
      out.sec = "Deck";
      out.focusKey = "skewDeg";
      out.howToFix = "Skew > 20°: run 3D FEA grillage check in Stage-2 MIDAS Civil NX, or reduce Skew Angle in Deck.";
    } else if (/Prestress transfer compression|post-deck stressing compression/i.test(lbl)) {
      out.sec = "Concrete grades";
      out.focusKey = "fckG";
      out.howToFix = "Materials → raise Girder grade (M55/M60) or use f_ci = 0.85·f_ck; or increase Girder Depth / Count in Deck.";
      if (+p.fckG < 60) out.quickActions.push({ label: `Girder → M${Math.min(60, (+p.fckG || 45) + 5)}`, patch: { fckG: Math.min(60, (+p.fckG || 45) + 5) } });
      if ((+p.fciRatio || 0.80) < 0.85 && /transfer compression/i.test(lbl)) {
        out.quickActions.push({ label: "f_ci = 0.85·f_ck (14d)", patch: { fciRatio: 0.85 } });
      }
      if (!p.dAuto) out.quickActions.push({ label: "Auto Girder Depth", patch: { dAuto: true } });
      else if (r && r.S && r.S.D) out.quickActions.push({ label: `Depth +0.15 m (${f2v(r.S.D + 0.15)} m)`, patch: { dAuto: false, Dman: +(r.S.D + 0.15).toFixed(2) } });
      if (p.type === "psci" && r && r.S && r.S.nG < 9) {
        out.quickActions.push({ label: `+1 Girder (${r.S.nG + 1} Nos)`, patch: { midasNgOv: r.S.nG + 1 } });
      }
    } else if (grp === "Superstructure" && isSteelBridge(p)) {
      out.sec = "Steel Section & Bracing";
      out.focusKey = p.steelSecAuto === false ? "stBotFlgThkMm" : "steelGrade";
      out.howToFix = "Steel Section → upgrade grade (E410/E450), set Steel Sizing to Auto, thicken flanges/web, or add +1 Girder.";
      if (p.steelSecAuto === false) out.quickActions.push({ label: "Auto Steel Sizing", patch: { steelSecAuto: true } });
      if (!p.dAuto) out.quickActions.push({ label: "Auto Girder Depth", patch: { dAuto: true } });
      if ((p.steelGrade || "E350") === "E250" || (p.steelGrade || "E350") === "E350") {
        const nextSg = (p.steelGrade || "E350") === "E250" ? "E350" : "E410";
        out.quickActions.push({ label: `Upgrade to ${nextSg}`, patch: { steelGrade: nextSg } });
      }
      if (["splate", "sbox"].includes(p.type) && r && r.S && r.S.nG < 8) {
        out.quickActions.push({ label: `+1 Girder (${r.S.nG + 1} Nos)`, patch: { midasNgOv: r.S.nG + 1 } });
      }
    } else if (grp === "Superstructure") {
      out.sec = "Deck";
      out.focusKey = p.dAuto ? "spans" : "Dman";
      out.howToFix = "Deck → set Depth to Auto (or increase), add +1 Girder, thicken slab, enable Continuous spans, or raise Girder grade.";
      if (!p.dAuto) out.quickActions.push({ label: "Auto Girder Depth", patch: { dAuto: true } });
      else if (r && r.S && r.S.D) out.quickActions.push({ label: `Depth +0.20 m (${f2v(r.S.D + 0.20)} m)`, patch: { dAuto: false, Dman: +(r.S.D + 0.20).toFixed(2) } });
      if (["tbeam", "psci"].includes(p.type) && r && r.S && r.S.nG < 9) {
        out.quickActions.push({ label: `+1 Girder (${r.S.nG + 1} Nos)`, patch: { midasNgOv: r.S.nG + 1 } });
      }
      if (+p.fckG < 55) out.quickActions.push({ label: `Girder → M${Math.min(60, +p.fckG + 5)}`, patch: { fckG: Math.min(60, +p.fckG + 5) } });
    } else if (grp === "Pier") {
      out.sec = "Substructure";
      out.focusKey = "pier";
      out.howToFix = "Substructure → switch Pier Type to Multi-Column or Solid Wall, or raise Substructure concrete grade.";
      if (p.pier !== "wall") out.quickActions.push({ label: "Solid Wall Pier", patch: { pier: "wall" } });
      if (+p.fckS < 50) out.quickActions.push({ label: `Substructure → M${Math.min(60, +p.fckS + 5)}`, patch: { fckS: Math.min(60, +p.fckS + 5) } });
    } else if (/Pier foundation|Pylon foundation|Tower foundation/i.test(grp)) {
      out.sec = "Substructure";
      out.focusKey = "foundPier";
      out.howToFix = "Substructure → set Pier Foundation to Auto / Bored Piles / Well, clear undersized overrides, or add +20% margin.";
      out.quickActions.push({ label: "Auto Pier Foundation", patch: { found: "auto", foundPier: "auto", _clearFoundSizes: "p" } });
      out.quickActions.push({ label: "Ø1.2m Pier Piles", patch: { found: "pile12", foundPier: "pile12", _clearFoundSizes: "p" } });
      if ((p.fm || 0) < 20) out.quickActions.push({ label: "+20% Margin", patch: { fm: 20 } });
    } else if (/Abutment|Geotech/i.test(grp)) {
      out.sec = "Substructure";
      out.focusKey = "foundAbut";
      out.howToFix = "Substructure → set Abutment Foundation to Ø1.2 m Piles / Auto, switch to Spill-Through/Counterfort, or add +20% margin.";
      out.quickActions.push({ label: "Ø1.2m Abut Piles", patch: { foundAbut: "pile12", _clearFoundSizes: "a" } });
      if (p.abutType === "wall") out.quickActions.push({ label: "Spill-Through Abutment", patch: { abutType: "spill" } });
    } else {
      out.sec = "Deck";
      out.howToFix = "Adjust dimensions in the left sidebar or click ⚡ Auto-Correct above.";
    }
    return out;
  }

  function runInstantStage1AutoCorrect() {
    if (typeof res === "undefined" || !res) return false;
    const baseSc = window.scoreOf(res);
    const cands = window.variantsFor(P);
    // Also include smart multi-key combo patches (e.g. Auto depth + Auto foundations + Exposure grade + FRL)
    const expM = _expMinGrade(P.exposure, P.type);
    const combo1 = {
      dAuto: true,
      steelSecAuto: true,
      // Foundation TYPES are kept exactly as selected; only manual foundation sizes are reset to the IRC:78 auto size.
      _clearFoundSizes: "both",
      fckG: Math.max(+P.fckG || 35, expM),
      fckD: Math.min(50, Math.max(+P.fckD || 35, expM)),
      fckS: Math.max(+P.fckS || 35, expM),
    };
    if (P.crossingMode === "survey" && res.siteCtx && res.siteCtx.minSafeFrl != null && numOk(P.frl) && +P.frl < res.siteCtx.minSafeFrl) {
      combo1.frl = +(res.siteCtx.minSafeFrl + 0.15).toFixed(2);
    }
    // Waterway shortfall is NOT fixed by re-choosing spans (the span arrangement is the user's); it is reported instead.
    const allTrials0 = [{ label: "Complete Auto-Design Sync (Depth + Foundation sizes + Grades + Clearance)", apply: combo1 }]
      .concat(_acInTypeTrials(P, res))
      .concat(cands)
      .concat([{ label: "Auto foundation sizes + 20% Safety Margin", apply: Object.assign({}, combo1, { fm: Math.max(20, P.fm || 0) }) }]);
    const skipped = [];
    const allTrials = allTrials0.filter(v => {
      const k = _acLockViolation(P, v.apply);
      if (k) skipped.push({ label: v.label, key: k });
      return !k;
    });
    const beforeP = JSON.parse(JSON.stringify(P));
    const govOf = r => {
      const ch = (r.checks || []).slice().sort((a, b) => (+b.util || 0) - (+a.util || 0))[0];
      return ch ? { group: ch.group, label: ch.label, util: +ch.util || 0, demand: ch.demand, cap: ch.cap, status: ch.status } : null;
    };
    const badOf = r => (r.checks || []).filter(c => c.status !== "ok").map(c => ({ group: c.group, label: c.label, util: +c.util || 0, demand: c.demand, cap: c.cap, status: c.status }));
    const typeSnap = p => ({ type: p.type, spans: p.spans, total: p.total, pier: p.pier, abutType: p.abutType, foundPier: p.foundPier || p.found, foundAbut: p.foundAbut || p.found });
    const baseRep = { sc: baseSc, gov: govOf(res), bad: badOf(res), types: typeSnap(P) };

    let best = null;
    for (const v of allTrials) {
      try {
        const p2 = preparePatchedP(P, v.apply);
        const r2 = analyzeAny(p2, R, A);
        const sc = window.scoreOf(r2);
        const improved = sc.fails < baseSc.fails || (sc.fails === baseSc.fails && sc.warns < baseSc.warns) || (sc.fails === baseSc.fails && sc.warns === baseSc.warns && sc.maxU < baseSc.maxU - 0.02);
        if (!improved) continue;
        if (!best
          || sc.fails < best.sc.fails
          || (sc.fails === best.sc.fails && (sc.fails === 0 ? (sc.warns < best.sc.warns || (sc.warns === best.sc.warns && r2.total < best.cost)) : sc.maxU < best.sc.maxU))) {
          best = { label: v.label, p2, sc, cost: r2.total };
        }
      } catch (_) {}
    }

    const changedInputs = p2 => Object.keys(p2).filter(k => !k.startsWith("_") && JSON.stringify(p2[k]) !== JSON.stringify(beforeP[k]))
      .filter(k => !/^(rebarTplCfg|pierCapTops)$/.test(k))
      .slice(0, 14)
      .map(k => ({ key: k, before: beforeP[k], after: p2[k] }));
    if (best) {
      const r2b = analyzeAny(best.p2, R, A);
      window.__dlAutoCorrectReport = {
        ok: true, label: best.label, tried: allTrials.length, skipped, before: baseRep,
        after: { sc: best.sc, gov: govOf(r2b), bad: badOf(r2b), types: typeSnap(best.p2) },
        changed: changedInputs(best.p2), at: Date.now(),
      };
      P = best.p2;
      if (typeof fixState !== "undefined") fixState.key = "";
      if (typeof foundState !== "undefined") foundState.key = "";
      keepBody = false;
      calc();
      renderInputs();
      renderBody();
      window.dispatchEvent(new CustomEvent("dl:context-changed"));
      if (typeof toast === "function") {
        toast(`Auto-Corrected: ${best.label} → ${best.sc.fails} fails, ${best.sc.warns} near-limit.`);
      }
      return true;
    }
    // Nothing inside the selected types improved the design: keep the types and show what is unresolved.
    window.__dlAutoCorrectReport = {
      ok: false, label: "No in-type change improved the design", tried: allTrials.length, skipped,
      before: baseRep, after: baseRep, changed: [], at: Date.now(),
    };
    // If single/combo variant wasn't enough, switch to Fix it tab where pair-search runs
    tab = "fix";
    renderTabs();
    renderBody();
    if (typeof toast === "function") toast("Opened 'Fix it' multi-parameter search for deeper alternatives.");
    return false;
  }

  function _autoCorrectReportHTML() {
    const rp = window.__dlAutoCorrectReport;
    if (!rp || Date.now() - rp.at > 30 * 60 * 1000) return "";
    const pct = u => `${f0((+u || 0) * 100)} %`;
    const fmtV = v => (v === null || v === undefined || v === "") ? "auto / blank" : (typeof v === "number" ? String(Math.round(v * 1000) / 1000) : String(v));
    const govTxt = g => g ? `${esc(g.group)} – ${esc(g.label)}: ${esc(g.demand)} vs ${esc(g.cap)} (${pct(g.util)})` : "-";
    const tb = rp.before.types, ta = rp.after.types;
    const typeRows = Object.keys(tb).map(k => `<tr><td>${esc(k)}</td><td>${esc(fmtV(tb[k]))}</td><td>${esc(fmtV(ta[k]))}</td><td>${JSON.stringify(tb[k]) === JSON.stringify(ta[k]) ? "kept" : "<b style='color:var(--red)'>CHANGED</b>"}</td></tr>`).join("");
    const chRows = rp.changed.map(c => `<tr><td>${esc(c.key)}</td><td>${esc(fmtV(c.before))}</td><td>${esc(fmtV(c.after))}</td></tr>`).join("");
    const unres = rp.after.bad.map(c => `<li>${esc(c.group)} – ${esc(c.label)}: ${esc(c.demand)} vs ${esc(c.cap)} (${pct(c.util)}, ${c.status === "fail" ? "fails" : "near limit"})</li>`).join("");
    return `<div class="dl-ac-report" style="border:1px solid var(--line,#cbd5e1);border-radius:8px;padding:8px 10px;margin:6px 0 10px">
      <div style="font-weight:800;font-size:var(--dl-fs-body,13px)">Auto-Correct: ${esc(rp.label)}</div>
      <div style="font-size:var(--dl-fs-label,12px);color:var(--ink2);margin:3px 0">${rp.tried} in-type trials · ${rp.skipped.length} type-changing options skipped (see Fix it).</div>
      <table style="font-size:var(--dl-fs-label,12px);margin:4px 0"><tr><th></th><th>Before</th><th>After</th></tr>
        <tr><td>Failing checks</td><td>${rp.before.sc.fails}</td><td>${rp.after.sc.fails}</td></tr>
        <tr><td>Near-limit checks</td><td>${rp.before.sc.warns}</td><td>${rp.after.sc.warns}</td></tr>
        <tr><td>Governing check</td><td>${govTxt(rp.before.gov)}</td><td>${govTxt(rp.after.gov)}</td></tr></table>
      <table style="font-size:var(--dl-fs-label,12px);margin:4px 0"><tr><th>Selected type</th><th>Before</th><th>After</th><th></th></tr>${typeRows}</table>
      ${chRows ? `<table style="font-size:var(--dl-fs-label,12px);margin:4px 0"><tr><th>Input changed</th><th>Before</th><th>After</th></tr>${chRows}</table>` : ""}
      ${unres ? `<div style="font-size:var(--dl-fs-label,12px);font-weight:700;margin-top:4px">Unresolved (types kept):</div><ul style="font-size:var(--dl-fs-label,12px);margin:2px 0 0 16px">${unres}</ul>` : ""}
    </div>`;
  }

  let _dlQuickPatchRegistry = [];
  window.checksHTML = function checksHTML(r) {
    _dlQuickPatchRegistry = [];
    const groups = [];
    r.checks.forEach(c => {
      let g = groups.find(x => x[0] === c.group);
      if (!g) groups.push(g = [c.group, []]);
      g[1].push(c);
    });

    window._dlLastRes = r;
    const nFail = r.checks.filter(c => c.status === "fail").length;
    const nWarn = r.checks.filter(c => c.status === "warn").length;
    const nOk = r.checks.length - nFail - nWarn;

    let h = `<div class="dl-chk-toolbar">
      <div class="dl-chk-summary">
        <span class="pill ok">${nOk} Safe</span>
        ${nWarn > 0 ? `<span class="pill warn">${nWarn} Warn</span>` : ""}
        ${nFail > 0 ? `<span class="pill fail">${nFail} Fail</span>` : ""}
      </div>
      <div class="dl-chk-actions">
        ${(nFail > 0 || nWarn > 0) ? `<button type="button" class="m-btn sm primary" id="dl-autocorrect-btn">⚡ Auto-Correct${nFail > 0 ? ` (${nFail})` : ` (${nWarn})`}</button>` : `<span class="m-badge ok">✓ Optimal</span>`}
        <button type="button" class="m-btn sm" id="dl-chk-expand-all">Expand All</button>
      </div>
    </div>`;

    if (r.notes && r.notes.length) {
      h += r.notes.map(n => `<p class="note" style="color:var(--amber)">${esc(n)}</p>`).join("");
    }
    h += _autoCorrectReportHTML();
    h += `<div id="dl-dual-check-prelim" style="margin:10px 0 14px"></div>`;

    for (const [g, list] of groups) {
      h += `<div class="grp">${esc(g)}</div>`;
      h += list.map(c => {
        const u = Math.min(1, Math.max(0, c.util || 0));
        const lab = c.status === "fail" ? "Fails" : c.status === "warn" ? "Near limit" : "OK";
        const gd = buildCheckManualFixGuide(c, r);
        const qBtns = gd.quickActions.map(qa => {
          const idx = _dlQuickPatchRegistry.push(qa.patch) - 1;
          return `<button type="button" class="m-btn sm primary" data-dl-qpatch="${idx}">✓ ${esc(qa.label)}</button>`;
        }).join("");
        const jumpBtn = gd.sec
          ? `<button type="button" class="m-btn sm" data-dl-jump-sec="${esc(gd.sec)}" data-dl-jump-key="${esc(gd.focusKey || "")}">✎ Edit in ${esc(gd.sec === "Concrete grades" ? "Materials" : gd.sec)}</button>`
          : "";

        return `<details class="chk dl-chk-rich ${c.status === "fail" ? "is-fail" : c.status === "warn" ? "is-warn" : ""}">
          <summary>
            <div class="top">
              <span class="name">${esc(c.label)}</span>
              <span style="display:inline-flex;align-items:center;gap:6px">
                <span class="pill ${c.status}">${f0(c.util * 100)} % · ${lab}</span>
              </span>
            </div>
            <div class="bar ${c.status}"><i style="width:${(u * 100).toFixed(1)}%"></i></div>
            <div class="dc"><span>Demand: <b>${esc(c.demand)}</b></span><span>Cap: <b>${esc(c.cap)}</b></span><span>Margin: <b>${f0((1 - (+c.util || 0)) * 100)} %</b></span></div>
          </summary>
          <div class="more dl-chk-detail-box">
            <div class="dl-chk-sec">
              <div class="dl-chk-sec-hdr">Calculation</div>
              <p style="margin:4px 0">${esc(c.note || "Checked per IRC.")}</p>
              <div class="dl-chk-formula mono">${esc(gd.calcSteps)}</div>
            </div>
            <div class="dl-chk-sec" style="margin-top:8px">
              <div class="dl-chk-sec-hdr">${c.status === "ok" ? "Adjust" : "Fix"}</div>
              <p style="margin:4px 0">${esc(gd.howToFix)}</p>
              <div class="dl-chk-fix-btns">${qBtns}${jumpBtn}</div>
            </div>
          </div>
        </details>`;
      }).join("");
    }

    if (r.long) {
      h += `<div class="grp">Loading basis</div>` + (r.llnote || []).map(n => `<p class="note">${esc(n)}</p>`).join("");
      if (r.pm) h += pmPlot(r.pm, "governing leg");
      return h;
    }
    const E = r.E;
    if (E && E.A && E.R70W && E.R70T) {
      h += `<div class="grp">Live load per span (IRC:6), before lane distribution</div><table><tr><th>Vehicle</th><th>Moment kNm</th><th>Shear kN</th><th>Impact</th></tr>` +
        [["Class A train", E.A], ["70R wheeled", E.R70W], ["70R tracked", E.R70T]].map(([n, x]) => `<tr><td>${n}</td><td class="n">${f0(x.M)}</td><td class="n">${f0(x.V)}</td><td class="n">${f0(x.i * 100)} %</td></tr>`).join("") + `</table>`;
      if (r.S && r.S.LL) {
        h += `<p class="note">Governing combination: ${esc(r.S.LL.gov)}${r.S.LL.red < 1 ? `, lane reduction ${r.S.LL.red}` : ""}. Braking force ${f0(r.S.LL.Fbr)} kN.</p>`;
      }
    }
    if (r.pier && r.pier.pm) {
      const b = r.pier.best;
      h += pmPlot({ curve: r.pier.pm.curve, rho: r.pier.pm.rho, cN1: b.cN1, cM1: b.cM1, cN2: b.cN2, cM2: b.cM2 }, r.pier.isCirc ? "column" : "section");
    }
    return h;
  };

  // Update summaryHTML steel grade label dynamically (instead of hardcoded '(E350)' / 'Fe 500D')
  const _prevSummaryHTMLv411 = typeof window.summaryHTML === "function" ? window.summaryHTML : (typeof summaryHTML === "function" ? summaryHTML : null);
  if (_prevSummaryHTMLv411) {
    window.summaryHTML = function summaryHTML(r) {
      let h = _prevSummaryHTMLv411(r);
      const p = (r && r.P) || P;
      if (p && p.steelGrade && p.steelGrade !== "E350") {
        h = h.replace(/Structural steel \(E350\)/g, `Structural steel (${p.steelGrade})`);
      }
      if (p && p.rebarGrade === "Fe550D") {
        h = h.replace(/Reinforcement Fe 500D/g, "Reinforcement Fe 550D");
      }
      return h;
    };
  }

  function bindChecksInteractiveEvents() {
    const tb = document.getElementById("tabbody");
    if (!tb) return;
    const dualEl = document.getElementById("dl-dual-check-prelim");
    if (dualEl && window.DL_DUAL_CHECK_PANEL) {
      window.DL_DUAL_CHECK_PANEL.mount(dualEl, "prelim");
    }
    const autoBtn = document.getElementById("dl-autocorrect-btn");
    if (autoBtn) autoBtn.onclick = () => runInstantStage1AutoCorrect();
    const expBtn = document.getElementById("dl-chk-expand-all");
    if (expBtn) {
      expBtn.onclick = () => {
        const allD = Array.from(tb.querySelectorAll("details.dl-chk-rich"));
        const anyClosed = allD.some(d => !d.open);
        allD.forEach(d => { d.open = anyClosed; });
        expBtn.textContent = anyClosed ? "Collapse All" : "Expand All";
      };
    }
    tb.querySelectorAll("[data-dl-qpatch]").forEach(btn => {
      btn.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        const pat = _dlQuickPatchRegistry[+btn.dataset.dlQpatch];
        if (!pat) return;
        P = preparePatchedP(P, pat);
        if (typeof fixState !== "undefined") fixState.key = "";
        keepBody = false; calc(); renderInputs(); renderBody();
        window.dispatchEvent(new CustomEvent("dl:context-changed"));
      };
    });
    tb.querySelectorAll("[data-dl-jump-sec]").forEach(btn => {
      btn.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        const sec = btn.dataset.dlJumpSec;
        const fk = btn.dataset.dlJumpKey;
        if (sec && typeof openSec === "object") openSec[sec] = true;
        renderInputs();
        const target = fk ? document.querySelector(`#inputs [data-k="${fk}"]`) : document.querySelector(`#inputs details[data-sec="${sec}"]`);
        if (target) {
          target.scrollIntoView({ behavior: "smooth", block: "center" });
          if (typeof target.focus === "function") target.focus();
          target.classList.add("dl-input-pulse");
          setTimeout(() => target.classList.remove("dl-input-pulse"), 2200);
        }
      };
    });
  }

  const _origRenderBodyStage1 = typeof renderBody === "function" ? renderBody : null;
  if (_origRenderBodyStage1) {
    window.renderBody = function renderBody() {
      try {
        if (typeof P !== "undefined" && P) window.P = P;
        if (typeof res !== "undefined" && res) window.res = res;
      } catch (_) {}
      if (typeof tab !== "undefined" && (tab === "rebar_tpl" || tab === "rebar_studio")) {
        document.body.classList.add("dl-on-template-tab", "dl-fullwidth-studio", "dl-copilot-collapsed");
        if (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.isSuppressingExternalRerender === "function" && window.DL_REBAR_STUDIO.isSuppressingExternalRerender()) {
          return;
        }
        const tb = document.getElementById("tabbody");
        if (tb && window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.renderTabHTML === "function") {
          tb.innerHTML = window.DL_REBAR_STUDIO.renderTabHTML(typeof res !== "undefined" ? res : null);
          window.DL_REBAR_STUDIO.bindTabEvents(tb);
          return;
        }
        if (tb && window.DL_REBAR && typeof window.DL_REBAR.renderTabHTML === "function" && typeof res !== "undefined" && res) {
          tb.innerHTML = window.DL_REBAR.renderTabHTML(res);
          window.DL_REBAR.bindTabEvents(tb);
          return;
        }
      } else {
        document.body.classList.remove("dl-on-template-tab", "dl-fullwidth-studio");
      }
      // If user switches to BOQ / Cost or Summary tab after 3D rebar was evaluated, sync live 3D BBS weights cleanly once without looping!
      if (typeof tab !== "undefined" && (tab === "cost" || tab === "summary") && typeof P !== "undefined" && P && typeof res !== "undefined" && res) {
        try {
          const bbsLive = window.DL_LIVE_3D_BBS_KG;
          const bbsHash = _bbs3dFingerprint(bbsLive);
          if (bbsHash && bbsHash !== res._bbs3dHash && _bbsSigMatchesBridge(bbsLive, P, res) && typeof window.calc === "function" && !_inStage1CalcEvt) {
            const prevKeep = typeof keepBody !== "undefined" ? keepBody : false;
            _inStage1CalcEvt = true;
            try {
              if (typeof keepBody !== "undefined") keepBody = true;
              window.calc();
            } finally {
              try { if (typeof keepBody !== "undefined") keepBody = prevKeep; } catch (_) {}
              _inStage1CalcEvt = false;
            }
          }
        } catch (_) {}
      }
      _origRenderBodyStage1();
      if (typeof tab !== "undefined" && tab === "checks") bindChecksInteractiveEvents();
      if (typeof tab !== "undefined" && tab === "compare") bindCompareEvents();
    };
  }

  // Wrap projectJSON & applyProject for Compare A-D persistence & backward compatibility
  const _origProjectJSON = typeof projectJSON === "function" ? projectJSON : null;
  if (_origProjectJSON) {
    window.projectJSON = function projectJSON() {
      const o = JSON.parse(_origProjectJSON());
      o.compareV4 = cloneObj(compareSlots);
      return JSON.stringify(o, null, 2);
    };
  }
  const _origApplyProject = typeof applyProject === "function" ? applyProject : null;
  if (_origApplyProject) {
    window.applyProject = function applyProject(o) {
      let oUse = o;
      if (o && o.P && o.P.found && !o.P.foundPier) {
        oUse = Object.assign({}, o, { P: Object.assign({}, o.P, { foundPier: o.P.found, foundAbut: o.P.foundAbut || o.P.found }) });
      }
      _origApplyProject(oUse);
      if (o && o.compareV4 && typeof o.compareV4 === "object") {
        COMPARE_SLOTS.forEach(s => {
          const entry = o.compareV4[s];
          compareSlots[s] = (entry && entry.P && typeof TYPES !== "undefined" && TYPES[entry.P.type] && entry.metrics) ? entry : null;
        });
        saveCompareStore();
        if (typeof tab !== "undefined" && tab === "compare" && typeof renderBody === "function") renderBody();
      }
    };
  }

  // Save project: "Save As" dialog (choose folder & file name) where the browser supports it
  // (Chrome / Edge on localhost or https). Other browsers keep the original direct download.
  const saveBtn = document.getElementById("t-save");
  if (saveBtn && typeof projectJSON === "function" && typeof download === "function") {
    saveBtn.onclick = async () => {
      const name = "smart-bridge-" + P.type + "-" + stamp() + ".json";
      const text = window.projectJSON();
      if (typeof window.showSaveFilePicker !== "function") return download(name, text, "application/json");
      try {
        const handle = await window.showSaveFilePicker({
          id: "dl-smart-bridge-project",
          suggestedName: name,
          types: [{ description: "Smart Bridge project (JSON)", accept: { "application/json": [".json"] } }],
        });
        const w = await handle.createWritable();
        await w.write(text);
        await w.close();
        toast("Saved " + handle.name);
      } catch (e) {
        if (e && e.name === "AbortError") { toast("Save cancelled."); return; }
        download(name, text, "application/json");
      }
    };
  }

  // Firm branding: Design Line logo in the app header & Stage-1 report, firm name & address on the report.
  // A logo the user uploads ("use your own logo") still takes priority.
  const FIRM_NAME = "Design Line Consultancy Services Pvt Ltd";
  const FIRM_ADDRESS = "Plot No. 21, Advocate Colony, Kaimri Road, Hisar";
  const FIRM_LOGO_URL = "/static/firm_logo.png?v=6.31.0";
  if (typeof logoHTML === "function" && typeof store !== "undefined") {
    window.logoHTML = function logoHTML() {
      const c = store.get("dlsb.logo");
      return `<img src="${c || FIRM_LOGO_URL}" alt="${FIRM_NAME}" style="border-radius:0">`;
    };
    if (typeof paintLogo === "function") paintLogo();
    const foot = document.getElementById("t-logo") && document.getElementById("t-logo").parentElement;
    if (foot && foot.firstChild && foot.firstChild.nodeType === 3) {
      foot.firstChild.textContent = `Design Line Smart Bridge by ${FIRM_NAME}, ${FIRM_ADDRESS}. `;
      const n2 = document.getElementById("t-logo").previousSibling;
      if (n2 && n2 !== foot.firstChild && n2.nodeType === 3) n2.textContent = "";
    }
  }
  const _brandReportHTML = typeof reportHTML === "function" ? reportHTML : null;
  if (_brandReportHTML) {
    window.reportHTML = function reportHTML() {
      return _brandReportHTML().replace(
        /(<div>Concept design report, [^<]*<\/div>)/,
        `<div style="font-weight:700">${esc(FIRM_NAME)}</div><div>${esc(FIRM_ADDRESS)}</div>$1`
      );
    };
  }

  // Wrap reportHTML (Print / PDF) for Stage-1 Site/Hydraulics/SOR metadata, Stale-Field Cleanup & Multi-Option DPR Comparison Table
  const _origReportHTML = typeof reportHTML === "function" ? reportHTML : null;
  if (_origReportHTML) {
    window.reportHTML = function reportHTML() {
      let h = _origReportHTML();
      const r = typeof res !== "undefined" ? res : null;
      const pw = (r && r.P) || (typeof P !== "undefined" ? P : {});
      const sc = r && r.siteCtx;
      const se = r && r.soilEff;
      const kv = (a, b) => `<div><b>${esc(a)}</b><br>${esc(b)}</div>`;
      // Replace stale base-HTML Inputs block values when Survey / Auto Scour / Borehole / Custom Spans are active
      if (sc && sc.isSurvey) {
        h = h.replace(/<div><b>Deck top above ground<\/b><br>[^<]*<\/div>/, kv("Deck height (Survey max H)", `${f2v(sc.maxPierH)} m (FRL ${f2v(sc.frlDef)} m)`));
        if (pw.river && sc.effScour != null) {
          h = h.replace(/<div><b>Crossing<\/b><br>[^<]*<\/div>/, kv("Crossing", `River, scour ${f1v(sc.effScour)} m (${sc.scourModeEff === "auto" ? "IRC:78 Auto Lacey" : "Manual"})`));
        }
      }
      if (se && se.fromBorehole) {
        h = h.replace(/<div><b>Founding stratum<\/b><br>[^<]*<\/div>/, kv("Founding stratum", `Borehole Log (avg SPT N=${se.avgN ?? "n/a"}, SBC ${f0v(se.sbc)} kPa)`));
      }
      if (!r?.long && pw.type !== "boxb" && (pw.spanMode === "custom" || profileModeOf(pw) === "approach") && r && Array.isArray(r.spanX) && r.spanX.length >= 2) {
        const sLens = r.spanX.slice(1).map((x, i) => f1v(x - r.spanX[i]));
        h = h.replace(/<div><b>Spans<\/b><br>[^<]*<\/div>/, kv("Spans", `${sLens.join(" + ")} m (${sLens.length} spans)`));
      }
      const extraMeta = [
        sc ? kv("Crossing Mode & FRL", `${sc.isSurvey ? "Survey Profile" : "Simple"} · FRL ${f2v(sc.frlDef)} m`) : "",
        sc && sc.availVC != null ? kv(pw.river ? "HFL / Avail. VC (Req IRC:5)" : "Crossing Avail. VC (Req IRC:5)", pw.river && sc.hfl != null ? `${f2v(sc.hfl)} m · ${f2v(sc.availVC)} m vs ≥ ${f2v(sc.reqVC)} m` : `${f2v(sc.availVC)} m vs ≥ ${f2v(sc.reqVC)} m`) : "",
        kv("Skew & IRC Live Load", `${f1v(pw.skewDeg || 0)}° · ${pw.llClass === "heavy" ? "Heavy (+SV 385 t)" : pw.llClass === "rural" ? "Rural (Class A)" : "Class A + 70R"}`),
        kv("Exposure & Steel Grades", `${String(pw.exposure || "moderate").replace("_", " ")} · ${steelGradesTxt(pw)}`),
        kv("Abutment / Bearing / Found.", `${pw.type === "boxb" ? "Box culvert" : (pw.abutType || "wall")} / ${pw.type === "boxb" ? "None" : ((r && r.brg && r.brg.selType) || pw.brgType || "auto")} / ${foundationShort(pw, r)}`),
        pw.sorSource ? kv("Rate Basis / SOR Reference", pw.sorSource) : "",
      ].filter(Boolean).join("");
      if (extraMeta) {
        h = h.replace("<h2>Result</h2>", `<h3>Site, Hydraulics &amp; Design Basis (Stage-1 Extended)</h3><div class="kv">${extraMeta}</div><h2>Result</h2>`);
      }
      const filled = filledCompareSlots();
      if (filled.length) {
        const cmpSection = `<h2>Multi-Option DPR Comparison (Options A–D vs Current)</h2>${buildComparisonMatrixHTML(r, true)}`;
        const marker = '<p style="margin-top:12px;color:#4a5a54">';
        const idx = h.lastIndexOf(marker);
        h = idx >= 0 ? h.slice(0, idx) + cmpSection + h.slice(idx) : h + cmpSection;
      }
      return h;
    };
  }

  // Wrap xlsxBlob ONLY when called from Stage-1 buildWorkbook (leaves PSC detailed untouched!)
  const _origXlsxBlob = typeof xlsxBlob === "function" ? xlsxBlob : null;
  if (_origXlsxBlob) {
    window.xlsxBlob = function xlsxBlob(sheets, title) {
      if (_inStage1Workbook && Array.isArray(sheets) && _wbCtx) {
        try {
          const r = _wbCtx.r, pw = _wbCtx.P || P, sc = r && r.siteCtx, se = r && r.soilEff;
          const wsS = sheets[0];
          if (wsS) {
            // Patch stale base Summary cells when Survey Auto Scour / Borehole is active
            if (wsS.cells && typeof wsS.cells.forEach === "function") {
              wsS.cells.forEach((cell, key) => {
                const [rrStr, ccStr] = String(key).split(",");
                if (+ccStr !== 0 || !cell) return;
                const valKey = rrStr + ",1";
                const vCell = wsS.cells.get(valKey);
                if (!vCell) return;
                if (cell.v === "Crossing" && sc && sc.isSurvey && pw.river && sc.effScour != null) {
                  vCell.v = `River, scour ${f1v(sc.effScour)} m (${sc.scourModeEff === "auto" ? "IRC:78 Auto Lacey" : "Manual"})`;
                } else if (cell.v === "Founding stratum" && se && se.fromBorehole) {
                  vCell.v = `Borehole Log (avg SPT N=${se.avgN ?? "n/a"}), SBC ${f0v(se.sbc)} kPa`;
                }
              });
            }
            let sr = (wsS.maxR || 20) + 2;
            const addKv = (k, v) => { wsS.set(sr, 0, k, XS.text); wsS.set(sr, 1, v, XS.text); sr++; };
            wsS.set(sr, 0, "Stage-1 Site, Hydraulics & Design Basis", XS.group); wsS.set(sr, 1, "", XS.group); sr++;
            addKv("Crossing data mode", pw.crossingMode === "survey" ? "Survey Profile (Ch-RL)" : "Simple Flat Bed");
            if (sc) {
              addKv("Proposed FRL / Max Pier H", `${f2v(sc.frlDef)} m / ${f2v(sc.maxPierH)} m`);
              if (sc.availVC != null) {
                addKv(pw.river ? "HFL / Afflux / IRC:5 VC" : "Crossing IRC:5 VC", pw.river && sc.hfl != null ? `HFL ${f2v(sc.hfl)} m, Afflux ${f2v(sc.afflux)} m, Avail ${f2v(sc.availVC)} m vs Req ${f2v(sc.reqVC)} m` : `Avail ${f2v(sc.availVC)} m vs Req ${f2v(sc.reqVC)} m`);
              }
            }
            addKv("Skew angle & Live Load Class", `${f1v(pw.skewDeg || 0)}°, ${pw.llClass === "heavy" ? "Class A + 70R + SV" : pw.llClass === "rural" ? "Class A only" : "Class A + 70R"}`);
            addKv("Exposure & Steel Grades", `${pw.exposure || "moderate"}, ${steelGradesTxt(pw)}`);
            addKv("Abutment / Bearing / Foundations", `${pw.type === "boxb" ? "Box culvert" : (pw.abutType || "wall")} / ${pw.type === "boxb" ? "None" : ((r && r.brg && r.brg.selType) || pw.brgType)} / ${foundationShort(pw, r)}`);
            if (pw.sorSource) addKv("Rate Basis / SOR Reference", pw.sorSource);
          }
          const wsR = sheets[3];
          if (wsR && pw.sorSource) {
            const rr = (wsR.maxR || 10) + 2;
            wsR.set(rr, 0, "SOR Ref", XS.bold);
            wsR.set(rr, 1, pw.sorSource, XS.text);
          }
          const filled = filledCompareSlots();
          if (filled.length && typeof XSheet !== "undefined") {
            const wsCmp = new XSheet("Comparison");
            const curM = r ? extractCompareMetrics(pw, r) : null;
            const cols = filled.concat(curM ? [{ slot: "NOW", isCur: true, metrics: curM }] : []);
            const bestSlot = findBestPassingSlot(filled);
            const refA = (compareSlots.A && compareSlots.A.metrics) || filled[0].metrics;
            wsCmp.widths = [34].concat(cols.map(() => 24));
            wsCmp.set(0, 0, "Multi-Option DPR Comparison (Options A–D vs Current)", XS.title);
            wsCmp.set(1, 0, "Pinned design options with IRC Check Status, Max Utilization %, Vertical Clearance, Foundation, Quantities & Group Cost.", XS.note);
            const lastColL = String.fromCharCode(65 + Math.min(25, cols.length));
            wsCmp.merges.push(`A2:${lastColL}2`);
            wsCmp.set(3, 0, "Parameter", XS.head);
            cols.forEach((c, ci) => {
              const isBest = !c.isCur && bestSlot && c.slot === bestSlot;
              wsCmp.set(3, ci + 1, c.isCur ? "Current (Live)" : `Option ${c.slot}${isBest ? " (Recommended)" : ""}`, XS.head);
            });
            let cr = 4;
            const addCmpRow = (label, extractor, style) => {
              wsCmp.set(cr, 0, label, XS.text);
              cols.forEach((c, ci) => {
                wsCmp.set(cr, ci + 1, extractor(c.metrics, c), style || XS.text);
              });
              cr++;
            };
            addCmpRow("Bridge & Span Configuration", m => m.label, XS.text);
            addCmpRow("Site / Skew / Soil / Zone", m => m.meta, XS.text);
            addCmpRow("Checks Status", m => m.statusText, XS.bold);
            addCmpRow("Max Utilization (%)", m => (m.maxUtilPct || 0) / 100, XS.pct);
            addCmpRow("Governing Check", m => m.govCheck || "—", XS.text);
            addCmpRow("Vertical Clearance / Height", m => m.vcText, XS.text);
            addCmpRow("Foundation (Pier / Abut)", m => m.foundText, XS.text);
            addCmpRow("Girder / Overall Depth (m)", m => m.depth, XS.num2);
            addCmpRow("Skew Angle (deg)", m => m.skewDeg, XS.num2);
            addCmpRow("Project Cost incl. GST (₹)", m => m.total, XS.money);
            addCmpRow("Cost Diff vs Option A", m => refA && refA.total ? (m.total - refA.total) / refA.total : 0, XS.pct);
            addCmpRow("Cost per m² Deck (₹)", m => m.perDeck, XS.money);
            addCmpRow("Concrete, all grades (m³)", m => m.conc, XS.num2);
            addCmpRow("Steel, all types (MT)", m => m.steel, XS.num2);
            addCmpRow("Embodied Carbon (tCO₂e)", m => m.carbon, XS.num2);

            const allGrps = [];
            cols.forEach(c => Object.keys((c.metrics && c.metrics.byGrp) || {}).forEach(g => {
              if (!allGrps.includes(g)) allGrps.push(g);
            }));
            if (allGrps.length) {
              cr++;
              wsCmp.set(cr, 0, "Group-wise Cost Breakdown (₹)", XS.group);
              cols.forEach((_, ci) => wsCmp.set(cr, ci + 1, "", XS.group));
              cr++;
              allGrps.forEach(g => addCmpRow(g, m => (m.byGrp && m.byGrp[g]) || 0, XS.money));
            }
            sheets.push(wsCmp);
          }
        } catch (err) {
          console.warn("[DL_STAGE1 xlsxBlob hook]", err);
        }
      }
      return _origXlsxBlob(sheets, title);
    };
  }

  // ---------- 10. Capture-Phase Tab 3 Foundation Fix + Event Delegation ----------
  const tabBodyEl = document.getElementById("tabbody");
  if (tabBodyEl) {
    tabBodyEl.addEventListener("click", e => {
      const bUse = e.target.closest("[data-usefound]");
      if (bUse) {
        e.stopImmediatePropagation();
        e.preventDefault();
        clearFoundSizes();
        const opt = bUse.dataset.usefound;
        P.found = opt; P.foundPier = opt; P.foundAbut = opt;
        keepBody = false; calc(); renderInputs(); renderBody();
        return;
      }
      const bFs = e.target.closest("[data-fsize]");
      if (bFs) {
        e.stopImmediatePropagation();
        e.preventDefault();
        const g = bFs.dataset.fsize;
        const f = typeof curF === "function" ? curF(g) : null;
        const resolved = f ? (f.kind === "pile" ? "pile" + Math.round((f.Dp || 1.2) * 10) : f.kind) : null;
        if (g === "p" && P.foundPier === "auto" && resolved) { P.foundPier = resolved; P.found = resolved; }
        if (g === "a" && P.foundAbut === "auto" && resolved) { P.foundAbut = resolved; }
        P.fsel = g;
        openSec["Substructure"] = true;
        keepBody = false; calc(); renderInputs(); renderBody();
        const inpEl = document.getElementById("inputs");
        if (inpEl) inpEl.scrollIntoView({ behavior: "smooth" });
        return;
      }
      const bFa = e.target.closest("[data-fauto]");
      if (bFa) {
        e.stopImmediatePropagation();
        e.preventDefault();
        const g = bFa.dataset.fauto;
        ["B", "L", "T", "N", "Len", "NW", "D", "Df"].forEach(k => { P[g + "f" + k] = null; });
        P.fm = 0;
        keepBody = false; calc(); renderInputs(); renderBody();
        return;
      }
    }, true);
  }

  document.addEventListener("click", e => {
    const tb = document.getElementById("tabbody");
    if (!tb || !tb.contains(e.target)) return;

    const bP = e.target.closest("[data-usefound-p]");
    if (bP) { ["B", "L", "T", "N", "Len", "NW", "D", "Df"].forEach(k => { P["pf" + k] = null; }); P.foundPier = bP.dataset.usefoundP; P.found = P.foundPier; keepBody = false; calc(); renderInputs(); renderBody(); return; }

    const bA = e.target.closest("[data-usefound-a]");
    if (bA) { ["B", "L", "T", "N", "Len", "NW", "D", "Df"].forEach(k => { P["af" + k] = null; }); P.foundAbut = bA.dataset.usefoundA; keepBody = false; calc(); renderInputs(); renderBody(); return; }

    const bFix = e.target.closest("[data-fix-v4]");
    if (bFix && fixState && fixState.apply) {
      const ap = fixState.apply[+bFix.dataset.fixV4];
      if (!ap) return;
      P = preparePatchedP(P, ap);
      keepBody = false; calc(); renderInputs(); renderBody();
      return;
    }

    if (e.target && e.target.id === "dl-fix-autocorrect-all") {
      autoCorrectStage1();
      return;
    }

    if (e.target.id === "dl-send-psc-btn" && window.PSC_APP && window.PSC_APP.S) {
      const Spsc = window.PSC_APP.S.P;
      const sx = res.spanX || [0, P.total];
      Spsc.spans = [];
      for (let i = 0; i < sx.length - 1; i++) {
        const lEj = +(sx[i + 1] - sx[i]).toFixed(2);
        const ovh = P.midasOverhang || 0.6;
        Spsc.spans.push({ L_ej: lEj, L_brg: +(Math.max(5, lEj - 2 * ovh)).toFixed(2), girderLen: +(lEj - 0.04).toFixed(2), ejGap: 0.04 });
      }
      Spsc.overall = +(P.W || 8.5).toFixed(2);
      Spsc.carriageway = +Math.min(Spsc.overall - 0.5, +(P.Wc || 7.5)).toFixed(2);
      Spsc.nGirder = Math.max(2, (res.S && res.S.nG) || 4);
      const maxSp = Math.max(1.2, (Spsc.overall - 0.6) / Math.max(1, Spsc.nGirder - 1));
      Spsc.spacing = +Math.min((res.S && res.S.sp) || 2.25, maxSp).toFixed(3);
      Spsc.overhang = +Math.max(0.2, (Spsc.overall - (Spsc.nGirder - 1) * Spsc.spacing) / 2).toFixed(3);
      Spsc.gradeP = P.fckG; Spsc.gradeD = P.fckD;
      if (res.siteCtx && res.siteCtx.supportLevels) {
        Spsc.supports = res.siteCtx.supportLevels.map(sl => ({ name: sl.name, FRL: sl.frl_m, GL: sl.gl_m, capTop: +(sl.soffit_m - 0.55).toFixed(3), founding: sl.founding_rl_m ?? -3.0, HFL: res.siteCtx.hfl }));
      }
      tab = "psc"; renderTabs(); renderBody();
      if (typeof toast === "function") toast("Transferred Stage-1 Geometry & Survey Levels into PSC detailed tab.");
    }
  });

  // Fix Clear / Reset placeholder refresh bug (Tab 7 L3105) + SOR reference input
  if (tabBodyEl) {
    tabBodyEl.addEventListener("input", e => {
      if (e.target && e.target.id === "dl-sor-source") { P.sorSource = e.target.value; autosave(); }
    });
    tabBodyEl.addEventListener("click", e => {
      if (e.target && (e.target.id === "clearov" || e.target.id === "resetrates")) {
        P.sorSource = "";
        if (typeof autosave === "function") autosave();
        setTimeout(() => { keepBody = false; calc(); renderBody(); }, 25);
      }
    });
  }

  // ---------- 11. Toolbar Sample Download & Universal Input Upload ----------
  function installStage1ToolbarButtons() {
    const tools = document.getElementById("tools");
    if (!tools || document.getElementById("t-dl-sample")) return;
    const anchor = document.getElementById("t-open") || tools.firstChild;

    const smpBtn = document.createElement("button");
    smpBtn.type = "button"; smpBtn.className = "tbtn"; smpBtn.id = "t-dl-sample";
    smpBtn.textContent = "Sample Excel Input";
    smpBtn.title = "Download multi-sheet Excel sample (Survey, Hydraulics, Borehole & Rates)";
    smpBtn.onclick = () => { window.location.href = "/api/input/sample-xlsx"; if (typeof toast === "function") toast("Downloading Sample Excel Input template..."); };

    const upBtn = document.createElement("button");
    upBtn.type = "button"; upBtn.className = "tbtn"; upBtn.id = "t-dl-upload";
    upBtn.textContent = "Upload Survey / Input";
    upBtn.title = "Upload Excel, CSV, JSON, DOCX, PDF, DXF or Text (Deterministic — No Auto-AI)";

    const fInp = document.createElement("input");
    fInp.type = "file"; fInp.id = "f-dl-intake"; fInp.hidden = true;
    fInp.accept = ".xlsx,.xlsm,.csv,.tsv,.json,.pdf,.docx,.dxf,.mct,.txt,.md,.png,.jpg,.jpeg";

    upBtn.onclick = () => fInp.click();
    fInp.onchange = async e => {
      const f = e.target.files[0];
      if (!f) return;
      e.target.value = "";
      try {
        if (typeof toast === "function") toast(`Parsing ${f.name} (deterministic, no AI)...`);
        const fd = new FormData();
        fd.append("file", f);
        fd.append("use_ai", "false");
        const r = await fetch("/api/input/parse", { method: "POST", body: fd });
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail || "Upload failed");
        applyParsedIntake(d);
        if (typeof toast === "function") toast(`Loaded ${f.name} (${d.parse_mode}) — ${Object.keys(d.provenance || {}).length} fields mapped.`);
      } catch (err) {
        if (typeof toast === "function") toast("Input Parse Error: " + err.message);
      }
    };

    if (anchor && anchor.nextSibling) {
      tools.insertBefore(smpBtn, anchor.nextSibling);
      tools.insertBefore(upBtn, smpBtn.nextSibling);
      tools.insertBefore(fInp, upBtn.nextSibling);
    } else {
      tools.appendChild(smpBtn); tools.appendChild(upBtn); tools.appendChild(fInp);
    }
  }

  function applyParsedIntake(d) {
    if (!d || !d.P_patch) return;
    if (typeof tab !== "undefined" && (tab === "psc" || tab === "midas" || tab === "kb")) tab = "checks";
    Object.keys(d.P_patch).forEach(k => {
      if (d.P_patch[k] !== undefined && d.P_patch[k] !== null) P[k] = d.P_patch[k];
    });
    const pat = d.P_patch;
    if (pat.total != null || pat.spans != null || pat.spanMode === "custom") {
      P.spanAuto = false;
    } else if (P.crossingMode === "survey" && P.spanAuto !== false) {
      applyAutoSpanLayout(P);
    }
    // BUG 7: Do NOT permanently lock scourMode="manual" when Survey CSV lacks Q (auto mode falls back gracefully & keeps manual slider visible!)
    if (pat.scour != null && pat.dischargeQ == null && P.crossingMode !== "survey") P.scourMode = "manual";
    if (d.custom_rates) {
      if (d.custom_rates.sor_source) P.sorSource = d.custom_rates.sor_source;
      if (d.custom_rates.ov && typeof A === "object") Object.assign(A.ov, d.custom_rates.ov);
    }
    if (d.provenance) P.provenance = d.provenance;
    keepBody = false; calc(); renderInputs(); renderTabs(); renderBody();
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
  }

  // ---------- 12. Autonomous Expert Research Sweep (Used by Bottom-Right AI) ----------
  function runExpertResearch(opts) {
    const o = opts || {};
    const pBase = Object.assign({}, P, o.overrideP || {});
    const shortTypes = ["slab", "tbeam", "psci", "box", "splate", "sbox", "truss"];
    const longTypes = ["arch", "extra", "cs"];
    const scBase = computeSiteContext(pBase, null, pBase.Dman || 1.6);
    const reqW = scBase && scBase.reqClearWaterway ? (scBase.reqClearWaterway + (scBase.pierObsWidth || 0)) : 0;
    const totalsToTry = o.targetTotal && o.targetTotal > 0
      ? [+o.targetTotal]
      : (pBase.river && reqW > pBase.total + 0.5 && reqW <= 400 ? [pBase.total, Math.ceil(reqW)] : [pBase.total]);
    const maxCandTotal = Math.max(...totalsToTry);
    const candTypes = o.candidateTypes || (maxCandTotal > 90 ? shortTypes.concat(longTypes) : shortTypes);
    const results = [];

    for (const candTotal of totalsToTry) {
      for (const tp of candTypes) {
        if (pBase.river && tp === "slab" && candTotal > 32) continue;
        const T = TYPES[tp];
        if (!T) continue;
        if (LONG_TYPES.includes(tp)) {
          try {
            const pTest = Object.assign({}, pBase, { type: tp, main: clamp(candTotal * 0.55, T.lo, T.hi), foundPier: "auto", foundAbut: "auto", found: "auto", typeMode: "same", spanMode: "equal", spanAuto: false });
            const r2 = analyzeAny(pTest, R, A);
            const sc = window.scoreOf(r2);
            const cm = extractCompareMetrics(pTest, r2);
            results.push({ type: tp, label: T.label, totalLen: +(r2.P?.total || candTotal).toFixed(1), spans: r2.nS || 3, spanEach: +(r2.Ls || 0).toFixed(1), D: +(r2.S?.D || 0).toFixed(2), found: (r2.autoFound && FOUND_LABEL[r2.autoFound.chosen]) || pTest.foundPier, fails: sc.fails, warns: sc.warns, maxUtilPct: cm.maxUtilPct, availVC: r2.siteCtx ? r2.siteCtx.availVC : null, reqVC: r2.siteCtx ? r2.siteCtx.reqVC : null, cost: r2.total, costLakh: +(r2.total / 1e5).toFixed(2), patch: { type: tp, main: pTest.main, found: "auto", foundPier: "auto", foundAbut: "auto", typeMode: "same", spanMode: "equal", spanAuto: false } });
          } catch (_) {}
          continue;
        }
        // Try reasonable span counts for Bridge total length within practical type bounds
        const minSp = Math.max(1, Math.ceil(candTotal / (T.hi * 1.1)));
        const maxSp = Math.min(12, Math.max(minSp, Math.floor(candTotal / Math.max(pBase.river ? 12 : 4, T.lo * 0.85))));
        const trySpans = new Set([minSp, Math.min(maxSp, minSp + 1), Math.max(1, Math.min(12, Math.round(candTotal / T.eco)))]);
        for (const nSp of trySpans) {
          if (pBase.river && candTotal > 25 && (candTotal / nSp) < 10 && nSp > minSp) continue;
          for (const goal of ["cost", "depth"]) {
            try {
              const pTest = Object.assign({}, pBase, { type: tp, total: candTotal, spans: nSp, dAuto: true, goal, found: "auto", foundPier: "auto", foundAbut: "auto", spanMode: "equal", typeMode: "same", spanAuto: false });
              const r2 = analyzeAny(pTest, R, A);
              const sc = window.scoreOf(r2);
              const cm = extractCompareMetrics(pTest, r2);
              results.push({
                type: tp, label: T.label, totalLen: +candTotal.toFixed(1), spans: nSp, spanEach: +(candTotal / nSp).toFixed(1),
                D: +(r2.S?.D || 0).toFixed(2), goal,
                found: (r2.autoFound && FOUND_LABEL[r2.autoFound.chosen]) || pTest.foundPier,
                fails: sc.fails, warns: sc.warns, maxUtilPct: cm.maxUtilPct,
                availVC: r2.siteCtx ? r2.siteCtx.availVC : null, reqVC: r2.siteCtx ? r2.siteCtx.reqVC : null,
                cost: r2.total, costLakh: +(r2.total / 1e5).toFixed(2),
                conc: +(r2.totals?.conc || 0).toFixed(0), steel: +((r2.totals?.rebar || 0) + (r2.totals?.sst || 0) + (r2.totals?.strand || 0)).toFixed(1),
                patch: { type: tp, total: candTotal, spans: nSp, dAuto: true, goal, found: "auto", foundPier: "auto", foundAbut: "auto", spanMode: "equal", typeMode: "same", spanAuto: false },
              });
            } catch (_) {}
          }
        }
      }
    }

    // Rank by zero fails first, then economy-weighted safety score (avoids absurdly expensive trusses beating clean economical T-Beams)
    const effScore = x => (x.cost || 0) * (1 + 0.03 * Math.min(x.warns || 0, 8));
    results.sort((a, b) => (a.fails - b.fails) || (effScore(a) - effScore(b)) || (a.cost - b.cost));
    // Deduplicate same bridge type + totalLen + span keeping cheapest clean run
    const dedup = [], seen = new Set();
    for (const item of results) {
      const key = `${item.type}|${item.totalLen}|${item.spans}`;
      if (seen.has(key)) continue;
      seen.add(key);
      dedup.push(item);
    }
    return { ok: true, count_tested: results.length, req_waterway_m: +reqW.toFixed(1), ranked: dedup.slice(0, 6) };
  }

  function applyStage1CascadePatch(pat) {
    if (!pat || typeof pat !== "object") return false;
    P = preparePatchedP(P, pat);
    if (typeof fixState !== "undefined") fixState.key = "";
    keepBody = false;
    if (typeof calc === "function") calc();
    if (typeof renderInputs === "function") renderInputs();
    if (typeof renderBody === "function") renderBody();
    window.dispatchEvent(new CustomEvent("dl:context-changed"));
    return true;
  }

  function _commitSupportOverrideUI(opts) {
    if (opts && opts.commit === false) return;
    try {
      if (typeof fixState !== "undefined" && fixState) fixState.key = "";
      if (typeof foundState !== "undefined" && foundState) foundState.key = "";
      if (typeof keepBody !== "undefined") keepBody = false;
      if (typeof calc === "function") calc();
      if (typeof renderInputs === "function") renderInputs();
      if (typeof renderBody === "function") renderBody();
      if (typeof window !== "undefined" && window.dispatchEvent) {
        window.dispatchEvent(new CustomEvent("dl:context-changed"));
      }
    } catch (err) {
      console.error("[DL_SUPPORT_OVERRIDE commit]", err);
    }
  }

  function setSupportOverride(supName, key, val, opts) {
    if (typeof P === "undefined" || !P || !supName || !key) return false;
    const nm = String(supName).trim().toUpperCase();
    const isAb = nm === "A1" || nm === "A2";
    const isPr = /^P\d+$/.test(nm);
    if (!isAb && !isPr) return false;
    const isEmpty = val === undefined || val === null || val === "" || val === "inherit";
    if (isAb) {
      if (!P.abutOverrides || typeof P.abutOverrides !== "object") P.abutOverrides = {};
      if (!P.abutOverrides[nm] || typeof P.abutOverrides[nm] !== "object") P.abutOverrides[nm] = {};
      const ov = P.abutOverrides[nm];
      if (isEmpty) {
        delete ov[key];
      } else {
        if (key === "foundAbut") {
          _ABUT_OV_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
          if (nm === "A1") P.afRlL = null; else P.afRlR = null;
        } else if (key === "afN") {
          delete ov.afNl; delete ov.afNt;
        } else if (key === "afNl" || key === "afNt") {
          delete ov.afN;
        }
        ov[key] = val;
      }
      if (!Object.keys(ov).length) delete P.abutOverrides[nm];
    } else {
      if (!P.pierOverrides || typeof P.pierOverrides !== "object") P.pierOverrides = {};
      if (!P.pierOverrides[nm] || typeof P.pierOverrides[nm] !== "object") P.pierOverrides[nm] = {};
      const ov = P.pierOverrides[nm];
      if (isEmpty) {
        delete ov[key];
      } else {
        if (key === "foundPier") {
          _PIER_OV_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
          if (P.pierDepths && P.pierDepths[nm]) delete P.pierDepths[nm];
        } else if (key === "pfN") {
          delete ov.pfNl; delete ov.pfNt;
        } else if (key === "pfNl" || key === "pfNt") {
          delete ov.pfN;
        }
        ov[key] = val;
      }
      if (!Object.keys(ov).length) delete P.pierOverrides[nm];
    }
    _commitSupportOverrideUI(opts);
    return true;
  }

  function resetSupportOverride(supName, opts) {
    if (typeof P === "undefined" || !P || !supName) return false;
    const nm = String(supName).trim().toUpperCase();
    if (nm === "A1" || nm === "A2") {
      if (P.abutOverrides && P.abutOverrides[nm]) delete P.abutOverrides[nm];
      if (nm === "A1") { P.afRlL = null; P.afCapRlL = null; P.abutPosL = "auto"; }
      else { P.afRlR = null; P.afCapRlR = null; P.abutPosR = "auto"; }
      if (!numOk(P.afRlL) && !numOk(P.afRlR) && !numOk(P.afDf) && !numOk(P.afLen)) P.abutDepthMode = "auto";
    } else if (/^P\d+$/.test(nm)) {
      if (P.pierOverrides && P.pierOverrides[nm]) delete P.pierOverrides[nm];
      if (P.pierDepths && P.pierDepths[nm]) {
        delete P.pierDepths[nm];
        if (!Object.keys(P.pierDepths).length && !numOk(P.pfRl) && !numOk(P.pfDf) && !numOk(P.pfLen)) P.pierDepthMode = "auto";
      }
      if (P.pierCapTops && P.pierCapTops[nm]) {
        delete P.pierCapTops[nm];
        if (!Object.keys(P.pierCapTops).length && !numOk(P.pfShaftH) && !numOk(P.pfCapBelow) && !numOk(P.pfCapRl)) P.pierCapTopMode = "auto";
      }
    } else {
      return false;
    }
    _commitSupportOverrideUI(opts);
    return true;
  }

  function copyPierToAll(srcName, opts) {
    if (typeof P === "undefined" || !P || !srcName) return false;
    const nm = String(srcName).trim().toUpperCase();
    if (!/^P\d+$/.test(nm)) return false;
    const nSp = typeof effectiveSpanCount === "function" ? Math.max(1, effectiveSpanCount(P)) : Math.max(1, Math.round(+P.spans || 1));
    const nPiers = Math.max(0, nSp - 1);
    if (nPiers < 1) return false;
    if (!P.pierOverrides || typeof P.pierOverrides !== "object") P.pierOverrides = {};
    const srcOv = _cleanOvObj(P.pierOverrides[nm]);
    const srcDepth = (P.pierDepths && P.pierDepths[nm]) ? JSON.parse(JSON.stringify(P.pierDepths[nm])) : null;
    const srcCap = (P.pierCapTops && P.pierCapTops[nm]) ? JSON.parse(JSON.stringify(P.pierCapTops[nm])) : null;
    for (let k = 1; k <= nPiers; k++) {
      const dst = "P" + k;
      if (dst === nm) continue;
      if (Object.keys(srcOv).length) P.pierOverrides[dst] = JSON.parse(JSON.stringify(srcOv));
      else delete P.pierOverrides[dst];
      if (srcDepth) {
        if (!P.pierDepths || typeof P.pierDepths !== "object") P.pierDepths = {};
        P.pierDepths[dst] = JSON.parse(JSON.stringify(srcDepth));
        P.pierDepthMode = "individual";
      }
      if (srcCap) {
        if (!P.pierCapTops || typeof P.pierCapTops !== "object") P.pierCapTops = {};
        P.pierCapTops[dst] = JSON.parse(JSON.stringify(srcCap));
        P.pierCapTopMode = "individual";
      }
    }
    _commitSupportOverrideUI(opts);
    return true;
  }

  function syncAbutments(srcName, opts) {
    if (typeof P === "undefined" || !P || !srcName) return false;
    const src = String(srcName).trim().toUpperCase();
    if (src !== "A1" && src !== "A2") return false;
    const dst = src === "A1" ? "A2" : "A1";
    if (!P.abutOverrides || typeof P.abutOverrides !== "object") P.abutOverrides = {};
    const srcOv = _cleanOvObj(P.abutOverrides[src]);
    if (Object.keys(srcOv).length) P.abutOverrides[dst] = JSON.parse(JSON.stringify(srcOv));
    else delete P.abutOverrides[dst];
    if (src === "A1") {
      if (numOk(P.afRlL)) { P.afRlR = P.afRlL; P.abutDepthMode = "individual"; }
      if (numOk(P.afCapRlL)) P.afCapRlR = P.afCapRlL;
    } else {
      if (numOk(P.afRlR)) { P.afRlL = P.afRlR; P.abutDepthMode = "individual"; }
      if (numOk(P.afCapRlR)) P.afCapRlL = P.afCapRlR;
    }
    _commitSupportOverrideUI(opts);
    return true;
  }

  window.DL_SET_SUPPORT_OVERRIDE = setSupportOverride;
  window.DL_RESET_SUPPORT_OVERRIDE = resetSupportOverride;
  window.DL_COPY_PIER_TO_ALL = copyPierToAll;
  window.DL_SYNC_ABUTMENTS = syncAbutments;

  window.DL_STAGE1 = {
    SAMPLE_SURVEY_PTS, SAMPLE_BOREHOLE, findHflCrossings, computeSectionHydraulics, pierObstructionWidth, computeMinWaterway, computeAutoSpanLayout, applyAutoSpanLayout,
    computeSiteContext, computeBoreholeSoil, preparePatchedP, pruneStalePierOverrides,
    setSupportOverride, resetSupportOverride, copyPierToAll, syncAbutments,
    applyPatch: applyStage1CascadePatch,
    applyParsedIntake, runExpertResearch, runInstantStage1AutoCorrect,
    pinCompareOption, pinPatchToCompare, pinResearchToCompare,
    restoreCompareOption, removeCompareOption, clearCompareOptions,
    getCompareSlots: () => cloneObj(compareSlots),
    buildOptionLabel, extractCompareMetrics,
  };

  function boot() {
    try {
      installStage1ToolbarButtons();
      // Remove legacy standalone 'PSC detailed' tab per user instruction (all 12 bridge types incl. PSCI & Box are unified!)
      if (typeof TABS !== "undefined" && Array.isArray(TABS)) {
        const pscIdx = TABS.findIndex(t => t && t[0] === "psc");
        if (pscIdx >= 0) TABS.splice(pscIdx, 1);
      }
      if (typeof tab !== "undefined" && tab === "psc") {
        tab = "checks";
      }
      document.querySelectorAll(".psc-note").forEach(el => el.remove());
      if (typeof renderTabs === "function") renderTabs();
      if (typeof calc === "function") calc();
      if (typeof renderInputs === "function") renderInputs();
      if (typeof renderBody === "function") renderBody();
    } catch (err) {
      console.error("[DL_STAGE1 boot]", err);
    }
  }

  // Live 3D BBS -> Stage-1 BOQ synchronization listener (debounced & strictly non-looping)
  if (typeof window !== "undefined") {
    window.addEventListener("dl-live-3d-bbs-updated", () => {
      if (_bbs3dSyncTimer) clearTimeout(_bbs3dSyncTimer);
      _bbs3dSyncTimer = setTimeout(() => {
        _bbs3dSyncTimer = null;
        try {
          if (_inStage1CalcEvt) return;
          const bbs = window.DL_LIVE_3D_BBS_KG;
          const pCur = (typeof P !== "undefined" && P) ? P : window.P;
          const rCur = (typeof res !== "undefined" && res) ? res : window.res;
          if (!pCur || !_bbsSigMatchesBridge(bbs, pCur, rCur)) return;
          const nextHash = _bbs3dFingerprint(bbs);
          if (!nextHash || (nextHash === _lastAppliedBbs3dHash && rCur && rCur._bbs3dHash === nextHash)) return;
          if (typeof window.calc === "function") {
            const prevKeep = typeof keepBody !== "undefined" ? keepBody : false;
            _inStage1CalcEvt = true;
            try {
              if (typeof keepBody !== "undefined") keepBody = true;
              window.calc();
            } finally {
              try { if (typeof keepBody !== "undefined") keepBody = prevKeep; } catch (_) {}
              _inStage1CalcEvt = false;
            }
          }
        } catch (_) {}
      }, 150);
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
