/* ============================================================================
 * Design Line Smart Bridge — Middle Substructure & Foundation Control Studio
 * Wave 2 (v6.90.0) — Runs AFTER stage1_upgrade.js & diagrams_pro.js
 *
 * Non-destructively wraps window.foundHTML & window.startFound to deliver a
 * transparent, consulting-grade 4-Zone Control Studio inside #tabbody (tab="found"):
 *   Zone 1: Live Hydraulics, Levels & Safety Guardrail Bar (clashes, fm %, quick actions)
 *   Zone 2: Full-Bridge Interactive Vertical Levels & Support Control Matrix (A1..Pn..A2)
 *   Zone 3: 4 Live-Editable Spec Cards (Pier Sub, Abut Sub, Pier Fnd, Abut Fnd)
 *   Zone 4: Live Synced 2D proFoundSVG Diagrams, Borehole Summary & 7-Option Sweep
 * ============================================================================ */
(function () {
  "use strict";

  const _prevFoundHTML = typeof window.foundHTML === "function" ? window.foundHTML : null;
  const _prevStartFound = typeof window.startFound === "function" ? window.startFound : null;

  const numOk = v => v !== null && v !== undefined && v !== "" && Number.isFinite(Number(v));
  const posOk = v => numOk(v) && Number(v) > 0;
  const f0 = v => (numOk(v) ? Math.round(Number(v)).toLocaleString("en-IN") : "—");
  const f1 = v => (numOk(v) ? Number(v).toFixed(1) : "—");
  const f2 = v => (numOk(v) ? Number(v).toFixed(2) : "—");
  const f3 = v => (numOk(v) ? Number(v).toFixed(3) : "—");
  const esc = s => String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

  const FOUND_CHOICES = [
    ["auto", "Auto (Most Economical)"],
    ["open", "Open Footing"],
    ["raft", "Raft Foundation"],
    ["pile10", "Bored Piles Ø1.0 m"],
    ["pile12", "Bored Piles Ø1.2 m"],
    ["pile15", "Bored Piles Ø1.5 m"],
    ["pile20", "Bored Piles Ø2.0 m"],
    ["well", "Well Foundation"],
  ];

  const FOUND_SHORT = {
    auto: "Auto",
    open: "Open Footing",
    raft: "Raft",
    pile10: "Piles Ø1.0m",
    pile12: "Piles Ø1.2m",
    pile15: "Piles Ø1.5m",
    pile20: "Piles Ø2.0m",
    well: "Well Caisson",
  };

  const PIER_SIZE_KEYS = ["pfB", "pfL", "pfT", "pfN", "pfNl", "pfNt", "pfPitch", "pfOvh", "pfLen", "pfNW", "pfD", "pfDf"];
  const ABUT_SIZE_KEYS = ["afB", "afL", "afT", "afN", "afNl", "afNt", "afPitch", "afOvh", "afLen", "afNW", "afD", "afDf"];
  let _activeStudioSupport = "ALL";
  let _scourCardOpen = true;
  let _globalDrawerOpen = false;

  const SPAN_TYPE_SHORT = {
    slab: "Slab",
    tbeam: "T-Beam",
    psci: "PSC-I",
    box: "PSC Box",
    splate: "Steel Pl.",
    sbox: "Steel Box",
    truss: "Truss",
    arch: "Arch",
    cs: "Cable-St.",
    extra: "Extrados.",
    susp: "Susp.",
    boxb: "Box Culv.",
  };

  function shortSpanType(t) {
    const k = String(t || "").toLowerCase();
    return SPAN_TYPE_SHORT[k] || (t ? String(t).toUpperCase() : "—");
  }

  function resolvePileCodeLocal(dp, soil, ovhMm, sFactor) {
    if (window.DLComponentShapes && typeof window.DLComponentShapes.resolvePileCodeGeom === "function") {
      return window.DLComponentShapes.resolvePileCodeGeom(dp, soil, ovhMm, sFactor);
    }
    const d = Math.max(0.4, Number(dp) || 1.2);
    const sMinM = String(soil || "").toLowerCase() === "rock" ? +(2.5 * d).toFixed(3) : +(3.0 * d).toFixed(3);
    const sCodeM = +Math.max(sMinM, (Number(sFactor) > 0 ? Number(sFactor) : 3.0) * d).toFixed(3);
    const ovhMinM = +Math.max(0.15, ((Number(ovhMm) > 0 ? Number(ovhMm) : 150) / 1000)).toFixed(3);
    const edgeCodeM = +(Math.ceil((0.5 * d + ovhMinM) * 20 - 1e-6) / 20).toFixed(3);
    const tcMinM = +Math.max(1.5, 1.5 * d).toFixed(2);
    return { sMinM, sCodeM, ovhMinM, edgeCodeM, tcMinM };
  }

  function getP(r) {
    if (typeof P !== "undefined" && P) return P;
    return (r && r.P) || {};
  }

  function getShapes() {
    if (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") {
      try { return window.DLComponentShapes.get() || {}; } catch (_) {}
    }
    return {};
  }

  function getShapeDefaults() {
    return (window.DLComponentShapes && window.DLComponentShapes.DEFAULTS) || {};
  }

  function hasPiersFor(p, r) {
    if (!p || p.type === "boxb") return false;
    if (r && r.long) return Boolean(r.towerFound);
    if (r && r.pier) return true;
    const nS = (r && r.nS) || (typeof effectiveSpanCount === "function" ? effectiveSpanCount(p) : (+p.spans || 1));
    return nS > 1;
  }

  function resolvedKindLabel(f) {
    if (!f) return "—";
    if (f.kind === "pile") return `Piles Ø${f1(f.Dp || 1.2)}m`;
    if (f.kind === "well") return `Well Ø${f1(f.D || 5.0)}m`;
    if (f.kind === "raft") return "Raft";
    return "Open Footing";
  }

  function getPierFnd(r) {
    if (!r) return null;
    if (r.long) return r.towerFound || null;
    return (r.pier && r.pier.fnd) || null;
  }

  function getAbutFnd(r) {
    return (r && r.ab && r.ab.f) || null;
  }

  function getSoilEff(r, p) {
    if (r && r.soilEff) return r.soilEff;
    if (typeof soilOf === "function") {
      try { return soilOf(p); } catch (_) {}
    }
    if (typeof SOIL !== "undefined" && SOIL[p.soil]) return SOIL[p.soil];
    return { sbc: 200, phi: 30, c: 0, gam: 18, key: p.soil || "medium" };
  }

  function normSeverity(s) {
    const t = String(s || "info").toLowerCase();
    if (t === "error" || t === "err" || t === "fail" || t === "critical") return "error";
    if (t === "warn" || t === "warning") return "warn";
    return "info";
  }

  function resolveHydraulics(r, p) {
    const sc = (r && r.siteCtx) || {};
    const hr = (r && r.hydraulics_resolved) || null;
    const isRiver = hr && hr.isRiver != null ? Boolean(hr.isRiver) : Boolean(p.river);
    const isSurvey = hr && hr.isSurvey != null ? Boolean(hr.isSurvey) : Boolean(sc.isSurvey);
    const scope = (hr && (hr.scope || hr.scope_label))
      || (isRiver ? (isSurvey ? "River · Survey" : "River · Simple") : (isSurvey ? "Dry · Survey" : "Dry Crossing"));

    const frl = numOk(hr && hr.frl) ? +hr.frl
      : numOk(hr && hr.frl_m) ? +hr.frl_m
      : numOk(sc.frlDef) ? +sc.frlDef
      : numOk(p.frl) ? +p.frl : (+p.H || 8);

    const hfl = isRiver
      ? (numOk(hr && hr.hfl) ? +hr.hfl : numOk(hr && hr.hfl_m) ? +hr.hfl_m : numOk(sc.hfl) ? +sc.hfl : null)
      : null;

    const afflux = isRiver
      ? (numOk(hr && hr.afflux) ? +hr.afflux : numOk(hr && hr.afflux_m) ? +hr.afflux_m : numOk(sc.afflux) ? +sc.afflux : 0)
      : 0;

    const designHfl = isRiver && hfl != null
      ? (numOk(hr && hr.designHfl) ? +hr.designHfl
          : numOk(hr && hr.design_hfl_m) ? +hr.design_hfl_m
          : +(hfl + afflux).toFixed(3))
      : null;

    const lwl = isRiver
      ? (numOk(hr && hr.lwl) ? +hr.lwl : numOk(hr && hr.lwl_m) ? +hr.lwl_m : numOk(sc.lwl) ? +sc.lwl : null)
      : null;

    const pierMsl = isRiver
      ? (numOk(hr && hr.pierMsl) ? +hr.pierMsl : numOk(hr && hr.pier_msl_m) ? +hr.pier_msl_m : numOk(sc.pierScourRL) ? +sc.pierScourRL : null)
      : null;

    const abutMsl = isRiver
      ? (numOk(hr && hr.abutMsl) ? +hr.abutMsl : numOk(hr && hr.abut_msl_m) ? +hr.abut_msl_m : numOk(sc.abutScourRL) ? +sc.abutScourRL : null)
      : null;

    let clashes = [];
    if (hr && Array.isArray(hr.clashes)) {
      clashes = hr.clashes.map(c => ({
        severity: normSeverity(c.severity || c.level || c.sev),
        message: String(c.message || c.msg || c.text || c.label || "Check warning"),
        detail: String(c.detail || c.note || c.message || c.msg || ""),
      }));
    } else {
      // Fallback live invariant checks if Wave 1 hydraulics_resolved is not attached
      if (isRiver && hfl != null && lwl != null && lwl >= hfl - 0.01) {
        clashes.push({ severity: "error", message: `LWL (${f2(lwl)}) ≥ HFL (${f2(hfl)})`, detail: "Low Water Level must be strictly below High Flood Level." });
      }
      if (isRiver && hfl != null && numOk(sc.minSafeFrl) && frl < sc.minSafeFrl - 0.02) {
        clashes.push({
          severity: "error",
          message: `FRL ${f2(frl)}m < Min Safe ${f2(sc.minSafeFrl)}m`,
          detail: `Available vertical clearance ${f2(sc.availVC)} m is below IRC:5 requirement ${f2(sc.reqVC)} m.`,
        });
      }
      if (isRiver && numOk(sc.reqClearWaterway) && numOk(sc.clearWaterwayProvided) && sc.clearWaterwayProvided < sc.reqClearWaterway - 0.05) {
        clashes.push({
          severity: "warn",
          message: `Clear waterway ${f1(sc.clearWaterwayProvided)}m < req ${f1(sc.reqClearWaterway)}m`,
          detail: "IRC:SP:13 linear waterway deficit; lengthen bridge or reduce in-water piers.",
        });
      }
      const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
      sls.forEach(sl => {
        if (numOk(sl.req_founding_rl_m) && numOk(sl.founding_rl_m) && sl.founding_rl_m > sl.req_founding_rl_m + 0.02) {
          clashes.push({
            severity: "error",
            message: `${sl.name} FL ${f2(sl.founding_rl_m)}m > req ≤ ${f2(sl.req_founding_rl_m)}m`,
            detail: `${sl.name} founding level is shallower than IRC:78 requirement (${sl.req_basis || "scour/embedment"}).`,
          });
        }
        if (numOk(sl.cap_top_rl_m) && numOk(sl.founding_rl_m) && sl.cap_top_rl_m <= sl.founding_rl_m + 0.05) {
          clashes.push({
            severity: "error",
            message: `${sl.name} Cap Top RL ≤ Founding RL`,
            detail: `${sl.name} foundation cap top (${f2(sl.cap_top_rl_m)} m) collides with founding toe (${f2(sl.founding_rl_m)} m).`,
          });
        }
      });
      if (r && r.soilEff && r.soilEff.liqRisk) {
        clashes.push({
          severity: "warn",
          message: "Liquefaction alert in borehole sand layer",
          detail: "Loose saturated sand detected (SPT N < 15); use piles/wells anchored below liquefiable zone.",
        });
      }
    }

    return {
      scope, isRiver, isSurvey, frl, hfl, afflux, designHfl, lwl, pierMsl, abutMsl,
      deepestBed: numOk(sc.deepestBed) ? +sc.deepestBed : (numOk(sc.simpleDatum) ? +sc.simpleDatum : 0),
      availVC: numOk(sc.availVC) ? +sc.availVC : null,
      reqVC: numOk(sc.reqVC) ? +sc.reqVC : null,
      vEff: numOk(sc.vEff) ? +sc.vEff : (+p.floodV || 3.0),
      clashes,
    };
  }

  function shortReqBasis(sl, isRiver) {
    const raw = String((sl && sl.req_basis) || "");
    if (!raw) {
      if (sl && sl.scour_rl_m != null && numOk(sl.scour_grip_req_m)) return `MSL − ${f1(sl.scour_grip_req_m)}m grip`;
      if (sl && numOk(sl.dry_min_df_m)) return `Dry GL − ${f1(sl.dry_min_df_m)}m`;
      return isRiver ? "IRC:78 scour/grip" : "Dry min embedment";
    }
    if (/2H:1V/i.test(raw)) return "2H:1V Bank Slope";
    if (/Dry-bank/i.test(raw)) return `Dry GL − ${f1(sl.dry_min_df_m || 2.0)}m Cl.705.2`;
    if (/Dry crossing/i.test(raw)) return `Dry GL − ${f1(sl.dry_min_df_m || 2.0)}m`;
    if (/below max pier scour/i.test(raw)) return `MSL − ${f1(sl.scour_grip_req_m || 2.0)}m grip`;
    if (/below abutment scour/i.test(raw)) return `MSL − ${f1(sl.scour_grip_req_m || 2.0)}m grip`;
    return raw.length > 26 ? raw.slice(0, 24) + "…" : raw;
  }

  function supportGovCheck(r, sl, isA, isA1) {
    const checks = (r && Array.isArray(r.checks)) ? r.checks : [];
    const name = sl.name;
    let maxU = 0;
    let status = "ok";
    let govLabel = "";

    // Prefer Wave 1 / K-251 independent A1/A2 and P1..Pn check records when available
    const abMap = r && r.abSupportChecks;
    const pierMap = r && r.pierSupportChecks;
    if (isA && abMap && abMap[name]) {
      const rec = abMap[name];
      const u = numOk(rec.maxUtil) ? +rec.maxUtil
        : numOk(rec.max_util) ? +rec.max_util
        : numOk(rec.util) ? +rec.util : null;
      if (u != null) maxU = u;
      if (rec.status) status = String(rec.status).toLowerCase();
      else if (rec.ok === false || rec.pass === false) status = "fail";
      else if (u != null && u > 1.001) status = "fail";
      else if (u != null && u > 0.90) status = "warn";
      govLabel = rec.govCheck || rec.gov_label || rec.governing || "";
      if (Array.isArray(rec.checks)) {
        rec.checks.forEach(c => {
          const cu = numOk(c.util) ? +c.util : 0;
          if (cu >= maxU) { maxU = cu; govLabel = c.label || govLabel; }
          if (c.status === "fail") status = "fail";
          else if (c.status === "warn" && status !== "fail") status = "warn";
        });
      }
    } else if (!isA && pierMap && pierMap[name]) {
      const rec = pierMap[name];
      const u = numOk(rec.util) ? +rec.util : 0;
      maxU = u;
      status = rec.status || (u > 1.001 ? "fail" : u > 0.90 ? "warn" : "ok");
      govLabel = rec.govLabel || `${name} check`;
    } else {
      const grpTarget = isA ? "Abutment" : (r && r.long ? (r.P && r.P.type === "susp" ? "Tower foundation" : "Pylon foundation") : "Pier foundation");
      const nameRx = new RegExp(`^${name}\\b|\\b${name}\\b`, "i");
      const rel = checks.filter(c => {
        if (nameRx.test(c.label || "")) return true;
        if (c.group === grpTarget && !/^(A1|A2|P\d+)\b/i.test(c.label || "")) return true;
        if (!isA && c.group === "Pier" && !/^(A1|A2|P\d+)\b/i.test(c.label || "")) return true;
        return false;
      });
      rel.forEach(c => {
        const u = Number(c.util) || 0;
        if (u >= maxU) { maxU = u; govLabel = c.label || ""; }
        if (c.status === "fail") status = "fail";
        else if (c.status === "warn" && status !== "fail") status = "warn";
      });
    }

    // Explicit founding RL safety check for this exact support
    if (numOk(sl.req_founding_rl_m) && numOk(sl.founding_rl_m) && sl.founding_rl_m > sl.req_founding_rl_m + 0.02) {
      status = "fail";
      const deficit = +(sl.founding_rl_m - sl.req_founding_rl_m).toFixed(2);
      const uFl = Math.max(1.05, +(1 + deficit / 2.0).toFixed(2));
      if (uFl > maxU) {
        maxU = uFl;
        govLabel = `${name} Founding RL shallow by ${f2(deficit)} m`;
      }
    }

    return {
      utilPct: Math.round(maxU * 100),
      status: status === "fail" ? "fail" : status === "warn" ? "warn" : "ok",
      label: govLabel || (status === "ok" ? "All checks pass" : "Check limit"),
    };
  }

  function badgeHTML(isMan, isClamped, clampTip) {
    if (isClamped) {
      return `<span class="dl-fs-tag is-clamp" title="${esc(clampTip || "Clamped for geometric clearance")}">CLAMP</span>`;
    }
    return isMan
      ? `<span class="dl-fs-tag is-man">MAN</span>`
      : `<span class="dl-fs-tag is-auto">AUTO</span>`;
  }

  function resetBtnHTML(attrs, title) {
    return `<button type="button" class="dl-fs-rst" ${attrs} title="${esc(title || "Reset to Auto")}">↺</button>`;
  }

  function renderSelectOpts(opts, curVal) {
    return opts.map(([val, lbl]) =>
      `<option value="${esc(val)}" ${String(val) === String(curVal) ? "selected" : ""}>${esc(lbl)}</option>`
    ).join("");
  }

  function renderSpecField(opts) {
    const {
      label, unit, isMan, controlHtml, resetAttr, hintText,
    } = opts;
    return `<div class="dl-fs-row${isMan ? " is-man-row" : ""}">
      <div class="dl-fs-row-lbl">
        <span>${esc(label)}${unit ? ` <small>(${esc(unit)})</small>` : ""}</span>
        <span class="dl-fs-row-meta">
          ${badgeHTML(isMan, false)}
          ${isMan && resetAttr ? resetBtnHTML(resetAttr, `Reset ${label} to Auto`) : ""}
        </span>
      </div>
      <div class="dl-fs-row-ctl">${controlHtml}</div>
      ${hintText ? `<div class="dl-fs-row-sub">${esc(hintText)}</div>` : ""}
    </div>`;
  }

  function numInputHTML({ id, pKey, supOv, mirrorKey, shpNumKey, val, ph, signed, step, min, max, isInt, disabled }) {
    const attrs = [
      `class="dl-fs-inp${numOk(val) ? " has-val" : ""}"`,
      `type="text"`,
      `inputmode="${isInt ? "numeric" : "decimal"}"`,
      `data-fs-id="${esc(id)}"`,
    ];
    if (pKey) attrs.push(`data-fs-p="${esc(pKey)}"`);
    if (supOv) attrs.push(`data-fs-sup-ov="${esc(supOv)}"`);
    if (mirrorKey) attrs.push(`data-fs-mirror="${esc(mirrorKey)}"`);
    if (shpNumKey) attrs.push(`data-fs-shp-num="${esc(shpNumKey)}"`);
    if (signed) attrs.push(`data-fs-signed="1"`);
    if (isInt) attrs.push(`data-fs-int="1"`);
    if (min != null) attrs.push(`data-fs-min="${min}"`);
    if (max != null) attrs.push(`data-fs-max="${max}"`);
    if (step != null) attrs.push(`data-fs-step="${step}"`);
    if (disabled) attrs.push(`disabled`);
    attrs.push(`value="${numOk(val) ? esc(val) : ""}"`);
    attrs.push(`placeholder="${esc(ph != null ? ph : "")}"`);
    return `<input ${attrs.join(" ")}>`;
  }

  /* ==================== ZONE 1: GUARDRAIL BAR ==================== */
  function renderZone1(r, p, hyd, hasPiers) {
    const sc = (r && r.siteCtx) || {};
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    const isRockBed = Boolean(sc.isRockBed || (sc.scour_trace && sc.scour_trace.is_rock_bed));
    const allAbOutside = Boolean(sls.length >= 2 && sls[0].abut_outside_river && sls[sls.length - 1].abut_outside_river);
    const soilTop = getSoilEff(r, p);
    const waterPills = hyd.isRiver
      ? [
          hyd.hfl != null ? `<span class="dl-kpi-chip"><span class="k">HFL</span><span class="v">${f2(hyd.hfl)} m</span></span>` : "",
          hyd.designHfl != null ? `<span class="dl-kpi-chip" title="HFL + Afflux (${f2(hyd.afflux)} m)"><span class="k">Design HFL</span><span class="v">${f2(hyd.designHfl)} m</span></span>` : "",
          hyd.lwl != null ? `<span class="dl-kpi-chip"><span class="k">LWL</span><span class="v">${f2(hyd.lwl)} m</span></span>` : "",
          isRockBed
            ? `<span class="dl-kpi-chip is-ok"><span class="k">Bed</span><span class="v">Hard Rock</span></span>`
            : (hasPiers && hyd.pierMsl != null ? `<span class="dl-kpi-chip is-warn"><span class="k">Pier Scour RL</span><span class="v">${f2(hyd.pierMsl)} m</span></span>` : ""),
          !isRockBed && (allAbOutside
            ? `<span class="dl-kpi-chip"><span class="k">Abut</span><span class="v">Dry Bank</span></span>`
            : (hyd.abutMsl != null ? `<span class="dl-kpi-chip is-warn"><span class="k">Abut Scour RL</span><span class="v">${f2(hyd.abutMsl)} m</span></span>` : "")),
          soilTop && numOk(soilTop.sbc) ? `<span class="dl-kpi-chip"><span class="k">Safe SBC</span><span class="v">${f0(soilTop.sbc)} kPa</span></span>` : "",
        ].filter(Boolean).join("")
      : [
          `<span class="dl-kpi-chip"><span class="k">Ground RL</span><span class="v">${f2(hyd.deepestBed)} m</span></span>`,
          hyd.availVC != null ? `<span class="dl-kpi-chip"><span class="k">Clearance</span><span class="v">${f2(hyd.availVC)} m</span></span>` : "",
          soilTop && numOk(soilTop.sbc) ? `<span class="dl-kpi-chip"><span class="k">Safe SBC</span><span class="v">${f0(soilTop.sbc)} kPa</span></span>` : "",
        ].filter(Boolean).join("");

    const clashPills = hyd.clashes.length === 0
      ? `<span class="dl-fs-pill is-ok">✓ Hydraulics &amp; Levels OK</span>`
      : hyd.clashes.map(c => {
          const cls = c.severity === "error" ? "is-err" : c.severity === "warn" ? "is-warn" : "is-info";
          const ico = c.severity === "error" ? "⛔" : c.severity === "warn" ? "⚠" : "ℹ";
          return `<span class="dl-fs-pill ${cls}" title="${esc(c.detail || c.message)}">${ico} ${esc(c.message)}</span>`;
        }).join("");

    return `<div class="dl-fs-guardbar">
      <div class="dl-fs-guard-top">
        <div class="dl-fs-guard-left">
          <span class="dl-fs-scope-pill ${hyd.isRiver ? "is-river" : "is-dry"}">${hyd.isRiver ? "🌊" : "🛣"} ${esc(hyd.scope)}</span>
          <div class="dl-kpi-strip dl-fs-rl-strip">
            <span class="dl-kpi-chip"><span class="k">FRL</span><span class="v">${f2(hyd.frl)} m</span></span>
            ${waterPills}
          </div>
        </div>
        <div class="dl-fs-guard-actions">
          <label class="dl-fs-fm-ctl" title="Extra safety margin on auto-sized foundations (P.fm)">
            <span>Safety Margin fm (%)</span>
            <input type="number" step="5" min="0" max="50" data-fs-id="fm" data-fs-p="fm" data-fs-allow-zero="1" value="${numOk(p.fm) ? +p.fm : 0}">
          </label>
          <button type="button" class="dl-fs-btn" data-fs-act="auto-size-all" title="Reset fm=0 and clear manual foundation sizes while keeping types &amp; levels">Auto-Size All</button>
          <button type="button" class="dl-fs-btn is-subtle" data-fs-act="reset-all-overrides" title="Reset all manual substructure, per-support, level, depth &amp; soil overrides to Auto">Reset All Overrides</button>
          <button type="button" class="dl-fs-btn is-primary" data-fs-act="open-3d" title="Switch hero canvas to live 3D Parametric Model">Open 3D Model</button>
        </div>
      </div>
      <div class="dl-fs-clashes">${clashPills}</div>
    </div>`;
  }

  /* ==================== ZONE 1B: TRANSPARENT IRC:78 SCOUR & WATERWAYS DERIVATION CARD ==================== */
  function renderScourBreakdownCard(r, p, hyd, hasPiers) {
    if (!hyd.isRiver || p.type === "boxb") return "";
    const sc = (r && r.siteCtx) || {};
    const hr = (r && r.hydraulics_resolved) || {};
    const st = sc.scour_trace || hr.scour_trace || null;
    if (!st) return "";
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    const allAbDry = Boolean(sls.length >= 2 && sls[0].abut_outside_river && sls[sls.length - 1].abut_outside_river);
    const modeTag = st.is_rock_bed
      ? `<span class="dl-fs-pill is-ok">Hard Rock · Non-Scourable (0.0 m)</span>`
      : st.mode === "auto"
        ? `<span class="dl-fs-pill is-info">IRC:78 Auto Lacey (${sc.scourZoneEff === "confined" ? "Confined HFL" : "Full Khadir"})</span>`
        : `<span class="dl-fs-pill is-warn">${hyd.isSurvey ? "Manual Below Bed" : "Simple Mode · HFL Datum"}</span>`;

    const catchCtl = hyd.isSurvey
      ? `<div class="dl-fs-scour-catch" onclick="event.stopPropagation()">
          <label>
            <span>Catchment Area (km²)</span>
            ${numInputHTML({ id: "catchmentKm2", pKey: "catchmentKm2", val: posOk(p.catchmentKm2) ? +p.catchmentKm2 : null, ph: "Auto from Q", min: 1, max: 500000 })}
          </label>
          ${posOk(p.catchmentKm2) ? resetBtnHTML(`data-fs-reset-p="catchmentKm2"`, "Reset Catchment Area to Auto from Q") : ""}
        </div>`
      : "";

    let stepsHtml = "";
    if (st.is_rock_bed) {
      stepsHtml = `<div class="dl-fs-scour-grid">
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">1. Bed Stratum</div>
          <div class="dl-fs-sc-v"><b>Hard Rock</b> (Non-Scourable)</div>
          <div class="dl-fs-sc-sub">IRC:78 Cl. 703.2.2.2 / 705.2.2</div>
        </div>
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">2. Scour Depth</div>
          <div class="dl-fs-sc-v"><b>0.00 m</b> below bed</div>
          <div class="dl-fs-sc-sub">Bed RL = ${f2(hyd.deepestBed)} m · HFL = ${f2(hyd.hfl)} m</div>
        </div>
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">3. Rock Socketing &amp; Req FL</div>
          <div class="dl-fs-sc-v"><b>${esc(st.grip_basis || "≥ 0.6 m into rock")}</b></div>
          <div class="dl-fs-sc-sub">Pier/Abut Req FL = GL − socket (no alluvial Lacey scour)</div>
        </div>
      </div>`;
    } else if (st.mode === "auto") {
      const rockCutTxt = st.rock_cutoff_rl_m != null ? `Rock cutoff RL ${f2(st.rock_cutoff_rl_m)} m` : `Stratum: ${st.soil}`;
      const bermTxt = st.is_compound_berm
        ? `Compound berm W_main=${f2(st.w_main_eff)}m (Cl. 703.2.3)`
        : `Smooth channel W_HFL=${f2(st.w_hfl)}m (no berm shrinkage)`;
      stepsHtml = `<div class="dl-fs-scour-grid">
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">1. Design Discharge Q<sub>f</sub></div>
          <div class="dl-fs-sc-v">${f0(st.q_hfl)} × <b>${f3(st.q_fac)}</b> = <b>${f0(st.q_design)} m³/s</b></div>
          <div class="dl-fs-sc-sub">${esc(st.q_fac_basis || "IRC:78 Cl. 703.1.1")}</div>
        </div>
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">2. Effective Waterway L<sub>eff</sub></div>
          <div class="dl-fs-sc-v"><b>${f2(st.le_eff)} m</b> <small>(P<sub>w</sub>=${f1(st.pw_lacey_qf)}m)</small></div>
          <div class="dl-fs-sc-sub">${esc(bermTxt)} − ${f2(st.pier_obs_width)}m piers · Cl. 703.2.1</div>
        </div>
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">3. Lacey Normal Scour d<sub>sm</sub></div>
          <div class="dl-fs-sc-v">D<sub>b</sub>=${f3(st.db)} · f=${f2(st.ksf)} → <b>d<sub>sm</sub> = ${f2(st.d_sm)} m</b></div>
          <div class="dl-fs-sc-sub">1.34 × (D<sub>b</sub>² / f)<sup>1/3</sup> measured below HFL ${f2(hyd.hfl)} m</div>
        </div>
        ${hasPiers ? `<div class="dl-fs-scour-step is-hl">
          <div class="dl-fs-sc-k">4. Pier Max Scour (2.0 × d<sub>sm</sub>)</div>
          <div class="dl-fs-sc-v"><b>MSL ${f2(st.pier_msl_rl)} m</b> <small>(−${f2(st.pier_scour_below_bed)}m bed)</small></div>
          <div class="dl-fs-sc-sub">${f2(st.d_pier_below_hfl)} m below HFL · IRC:78 Cl. 703.2.2</div>
        </div>` : ""}
        <div class="dl-fs-scour-step${allAbDry ? "" : " is-hl"}">
          <div class="dl-fs-sc-k">${hasPiers ? "5." : "4."} Abutment Scour (${st.abut_mult} × d<sub>sm</sub>)</div>
          <div class="dl-fs-sc-v"><b>${allAbDry ? "Dry Bank" : `MSL ${f2(st.abut_msl_rl)} m`}</b> <small>(${f2(st.d_abut_below_hfl)}m &lt; HFL)</small></div>
          <div class="dl-fs-sc-sub">${allAbDry ? `Channel ref RL ${f2(st.abut_msl_rl)} m · A1 & A2 Outside River` : `${f2(st.abut_scour_below_bed)} m below bed · IRC:78 Cl. 703.3.1`}</div>
        </div>
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">${hasPiers ? "6." : "5."} Strata &amp; Grip Basis</div>
          <div class="dl-fs-sc-v"><b>${esc(rockCutTxt)}</b></div>
          <div class="dl-fs-sc-sub">${esc(st.grip_basis || "IRC:78 Cl. 705.2 / 705.3 / 709.1")}</div>
        </div>
      </div>`;
    } else {
      stepsHtml = `<div class="dl-fs-scour-grid">
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">1. Input Datum (Below Bed)</div>
          <div class="dl-fs-sc-v">Bed <b>${f2(hyd.deepestBed)} m</b> · HFL <b>${f2(hyd.hfl)} m</b></div>
          <div class="dl-fs-sc-sub">Manual scour below bed = <b>${f2(st.pier_scour_below_bed)} m</b></div>
        </div>
        ${hasPiers ? `<div class="dl-fs-scour-step is-hl">
          <div class="dl-fs-sc-k">2. Pier MSL &amp; Implied d<sub>sm</sub></div>
          <div class="dl-fs-sc-v"><b>MSL ${f2(st.pier_msl_rl)} m</b> · d<sub>sm</sub> = <b>${f2(st.d_sm)} m</b></div>
          <div class="dl-fs-sc-sub">HFL − MSL = ${f2(st.d_pier_below_hfl)} m → d<sub>sm</sub> = (HFL − MSL) / 2.0</div>
        </div>` : ""}
        <div class="dl-fs-scour-step${allAbDry ? "" : " is-hl"}">
          <div class="dl-fs-sc-k">${hasPiers ? "3." : "2."} Abutment MSL (${st.abut_mult} × d<sub>sm</sub> &lt; HFL)</div>
          <div class="dl-fs-sc-v"><b>${allAbDry ? "Dry Bank" : `MSL ${f2(st.abut_msl_rl)} m`}</b> <small>(−${f2(st.abut_scour_below_bed)}m bed)</small></div>
          <div class="dl-fs-sc-sub">HFL − ${st.abut_mult}×${f2(st.d_sm)} = ${f2(st.d_abut_below_hfl)} m below HFL (IRC:78 datum)</div>
        </div>
        <div class="dl-fs-scour-step">
          <div class="dl-fs-sc-k">${hasPiers ? "4." : "3."} Strata &amp; Grip Basis</div>
          <div class="dl-fs-sc-v"><b>Stratum: ${esc(st.soil)}</b>${st.rock_cutoff_rl_m != null ? ` · Rock RL ${f2(st.rock_cutoff_rl_m)}m` : ""}</div>
          <div class="dl-fs-sc-sub">${esc(st.grip_basis || "IRC:78 Cl. 705.2 / 705.3 / 709.1")}</div>
        </div>
      </div>`;
    }

    const clayWarnHtml = st.cohesive_warning
      ? `<div class="dl-fs-scour-warn">⚠ ${esc(st.cohesive_warning)}</div>`
      : "";

    return `<details class="dl-fs-scour-card" data-fs-scour-card="1"${_scourCardOpen ? " open" : ""}>
      <summary class="dl-fs-scour-sum">
        <div class="dl-fs-scour-sum-l">
          <span class="dl-fs-scour-title">📐 IRC:78 Scour &amp; Waterways Calculation Breakdown</span>
          ${modeTag}
          ${st.cohesive_warning ? `<span class="dl-fs-pill is-warn">⚠ Cohesive Clay Bed</span>` : ""}
        </div>
        ${catchCtl}
      </summary>
      <div class="dl-fs-scour-body">
        ${stepsHtml}
        ${clayWarnHtml}
      </div>
    </details>`;
  }

  /* ==================== ZONE 2: VERTICAL LEVELS & SUPPORT CONTROL MATRIX ==================== */
  function renderZone2(r, p, hyd, hasPiers) {
    const sc = (r && r.siteCtx) || {};
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    if (!sls.length) return "";

    const fP = getPierFnd(r);
    const fA = getAbutFnd(r);
    const pedBrgH = numOk(p.midasPedBrgH) ? +p.midasPedBrgH : 0.55;
    const wcM = (numOk(p.midasWcMm) ? +p.midasWcMm : 65) / 1000;
    const dSup = (r.S && (r.S.Dsup || r.S.D)) || 1.6;
    const pierSls = sls.slice(1, -1);
    const p0 = pierSls[0] || null;
    const pierCapMode = p.pierCapTopMode || "auto";
    const pierDepthMode = p.pierDepthMode || "auto";
    const abutDepthMode = p.abutDepthMode || "auto";
    const riverAware = p.abutRiverAware !== false;

    const uniformPierCapInputs = (hasPiers && pierCapMode === "uniform")
      ? `<div class="dl-fs-mode-inline">
          <label><span>Shaft H (m)</span>${numInputHTML({ id: "pfShaftH", pKey: "pfShaftH", val: p.pfShaftH, ph: p0 && numOk(p0.pier_shaft_h_m) ? f2(p0.pier_shaft_h_m) : "5.00", min: 0.5 })}</label>
          <label><span>Cap Below GL (m)</span>${numInputHTML({ id: "pfCapBelow", pKey: "pfCapBelow", val: p.pfCapBelow, ph: p0 && numOk(p0.cap_below_gl_m) ? f2(p0.cap_below_gl_m) : "0.00", signed: true })}</label>
          <label><span>Cap Top RL (m)</span>${numInputHTML({ id: "pfCapRl", pKey: "pfCapRl", val: p.pfCapRl, ph: p0 && numOk(p0.cap_top_rl_m) ? f2(p0.cap_top_rl_m) : "", signed: true })}</label>
        </div>`
      : "";

    const modeBar = `<div class="dl-fs-modebar">
      ${hasPiers ? `
        <label class="dl-fs-mode-ctl">
          <span>Pier Cap Top</span>
          <select data-fs-id="pierCapTopMode" data-fs-p="pierCapTopMode">
            ${renderSelectOpts([["auto", "Auto (At Bed)"], ["uniform", "Uniform (All)"], ["individual", "Individual (P1..Pn)"]], pierCapMode)}
          </select>
        </label>
        ${uniformPierCapInputs}
        <label class="dl-fs-mode-ctl">
          <span>Pier Depth</span>
          <select data-fs-id="pierDepthMode" data-fs-p="pierDepthMode">
            ${renderSelectOpts([["auto", "Auto (IRC:78)"], ["uniform", "Uniform (All)"], ["individual", "Individual (P1..Pn)"]], pierDepthMode)}
          </select>
        </label>
      ` : ""}
      <label class="dl-fs-mode-ctl">
        <span>Abutment Depth</span>
        <select data-fs-id="abutDepthMode" data-fs-p="abutDepthMode">
          ${renderSelectOpts([["auto", "Auto (IRC:78)"], ["uniform", "Uniform (A1 & A2)"], ["individual", "Individual (A1 / A2)"]], abutDepthMode)}
        </select>
      </label>
      ${hyd.isRiver ? `
        <label class="dl-fs-chk-pill" title="Apply IRC:78 Cl. 705.2 / Bank Slope Stability 2H:1V independent Inside vs Outside River rules for A1 &amp; A2">
          <input type="checkbox" data-fs-id="abutRiverAware" data-fs-p-bool="abutRiverAware" ${riverAware ? "checked" : ""}>
          <span>River-Aware Abutments</span>
        </label>
      ` : ""}
    </div>`;

    const rowsHtml = sls.map((sl, idx) => {
      const isA1 = idx === 0;
      const isA2 = idx === sls.length - 1;
      const isA = isA1 || isA2;
      const fObj = isA1
        ? ((r.abL && r.abL.f) || fA)
        : isA2
          ? ((r.abR && r.abR.f) || fA)
          : ((Array.isArray(r.piers) && r.piers[idx - 1] && r.piers[idx - 1].fnd) || fP);
      const supOvRow = isA
        ? ((p.abutOverrides && p.abutOverrides[sl.name]) || {})
        : ((p.pierOverrides && p.pierOverrides[sl.name]) || {});
      const hasSupOvRow = Object.keys(supOvRow).length > 0;
      const capT = fObj
        ? (fObj.kind === "pile" ? (fObj.tc || 1.5) : fObj.kind === "well" ? (fObj.capT || 1.5) : (fObj.tf || 1.2))
        : 1.2;

      const frlM = numOk(sl.frl_m) ? +sl.frl_m : hyd.frl;
      const soffitM = numOk(sl.soffit_m) ? +sl.soffit_m : +(frlM - wcM - dSup).toFixed(3);
      const seatM = numOk(sl.brg_seat_rl_m) ? +sl.brg_seat_rl_m : +(soffitM - pedBrgH).toFixed(3);
      const sofL = numOk(sl.soffit_left_m) ? +sl.soffit_left_m : soffitM;
      const sofR = numOk(sl.soffit_right_m) ? +sl.soffit_right_m : soffitM;
      const seatL = numOk(sl.z_cap_top_left_m) ? +sl.z_cap_top_left_m : (numOk(sl.seat_left_rl_m) ? +sl.seat_left_rl_m : seatM);
      const seatR = numOk(sl.z_cap_top_right_m) ? +sl.z_cap_top_right_m : (numOk(sl.seat_right_rl_m) ? +sl.seat_right_rl_m : seatM);
      const capStepM = numOk(sl.cap_step_m) ? +sl.cap_step_m : 0;
      const deltaSeatM = numOk(sl.delta_seat_m) ? +sl.delta_seat_m : +Math.abs(sofL - sofR).toFixed(3);
      const isTransPier = !isA && (Boolean(sl.is_transition_pier) || capStepM > 0.01 || Math.abs(sofL - sofR) > 0.01);
      const transBadgeHtml = isTransPier
        ? `<div class="dl-fs-trans-meta">
            <span class="dl-fs-step-badge ${sl.is_stepped_cap ? "is-step" : "is-ped"}" title="${sl.is_stepped_cap ? `Stepped pier cap bench (${sl.step_side || ""} higher by ${f2(capStepM)} m)` : `Level pier cap with tall pedestal (${f2(deltaSeatM)} m differential)`}">${sl.is_stepped_cap ? `🪜 Stepped Cap +${f2(capStepM)}m` : `Tall Ped +${f2(deltaSeatM)}m`}</span>
            ${(sl.span_left_type || sl.span_right_type) ? `<span class="dl-fs-span-pair">${esc(shortSpanType(sl.span_left_type))} | ${esc(shortSpanType(sl.span_right_type))}</span>` : ""}
          </div>`
        : "";
      const glM = numOk(sl.gl_m) ? +sl.gl_m : hyd.deepestBed;
      const fndRlM = numOk(sl.founding_rl_m) ? +sl.founding_rl_m : +(glM - (isA ? (fA && fA.Df ? fA.Df : 2.5) : (fP && fP.Df ? fP.Df : 4.0))).toFixed(3);
      const effDfM = numOk(sl.eff_df_m) ? +sl.eff_df_m : +(glM - fndRlM).toFixed(2);

      // Cap Top RL & Substructure Shaft/Stem Height (NEVER blank for A1/A2!)
      let capTopM;
      let capManRaw = null;
      let isCapMan = false;
      if (isA) {
        const sideCap = isA1 ? p.afCapRlL : p.afCapRlR;
        if (numOk(sideCap)) { capManRaw = +sideCap; isCapMan = true; }
        else if (numOk(p.afCapRl)) { capManRaw = +p.afCapRl; isCapMan = true; }
        else if (numOk(p.afCapBelow)) { capManRaw = +(glM - +p.afCapBelow).toFixed(3); isCapMan = true; }

        if (numOk(sl.cap_top_rl_m)) capTopM = +sl.cap_top_rl_m;
        else if (capManRaw != null) capTopM = capManRaw;
        else if (fObj && (fObj.kind === "open" || fObj.kind === "raft")) capTopM = +(fndRlM + capT).toFixed(3);
        else {
          const defCb = (fObj && numOk(fObj.capTopBelow)) ? +fObj.capTopBelow : ((hyd.isRiver && !sl.abut_outside_river) ? 0.0 : 0.5);
          capTopM = +(glM - defCb).toFixed(3);
        }
      } else {
        const pCapOv = (p.pierCapTops && p.pierCapTops[sl.name]) || null;
        if (pCapOv && numOk(pCapOv.capRl)) { capManRaw = +pCapOv.capRl; isCapMan = true; }
        else if (pCapOv && (numOk(pCapOv.capBelow) || posOk(pCapOv.shaftH))) { isCapMan = true; }
        else if (numOk(p.pfCapRl)) { capManRaw = +p.pfCapRl; isCapMan = true; }
        else if (numOk(p.pfCapBelow) || posOk(p.pfShaftH)) { isCapMan = true; }
        else if (sl.is_manual_pier_h) { isCapMan = true; }

        if (numOk(sl.cap_top_rl_m)) capTopM = +sl.cap_top_rl_m;
        else if (capManRaw != null) capTopM = capManRaw;
        else if (fObj && (fObj.kind === "open" || fObj.kind === "raft")) capTopM = +(fndRlM + capT).toFixed(3);
        else capTopM = +(glM - (hyd.isRiver ? 0.0 : 0.5)).toFixed(3);
      }
      const capBotM = +(capTopM - capT).toFixed(3);
      const isCapClamped = isCapMan && capManRaw != null && Math.abs(capTopM - capManRaw) > 0.02;

      const shaftH = isA
        ? (numOk(sl.abut_stem_h_m) ? +sl.abut_stem_h_m : +Math.max(1.2, seatM - capTopM).toFixed(2))
        : (numOk(sl.pier_shaft_h_m)
            ? +sl.pier_shaft_h_m
            : +Math.max(1.2, (numOk(sl.z_cap_bot_m) ? +sl.z_cap_bot_m : (seatM - ((r.pier && r.pier.capD) || 1.4))) - capTopM).toFixed(2));

      // Founding RL manual/clamped status
      let fndManRaw = null;
      let isFndMan = Boolean(sl.is_manual_depth);
      let dfManRaw = null;
      if (isA) {
        const sRl = isA1 ? p.afRlL : p.afRlR;
        if (numOk(sRl)) { fndManRaw = +sRl; isFndMan = true; }
        else if (posOk(p.afDf)) { dfManRaw = +p.afDf; isFndMan = true; }
        else if (posOk(p.afLen)) { isFndMan = true; }
      } else {
        const pDOv = (p.pierDepths && p.pierDepths[sl.name]) || null;
        if (pDOv && numOk(pDOv.rl)) { fndManRaw = +pDOv.rl; isFndMan = true; }
        else if (pDOv && posOk(pDOv.df)) { dfManRaw = +pDOv.df; isFndMan = true; }
        else if (numOk(p.pfRl)) { fndManRaw = +p.pfRl; isFndMan = true; }
        else if (posOk(p.pfDf)) { dfManRaw = +p.pfDf; isFndMan = true; }
        else if (posOk(p.pfLen)) { isFndMan = true; }
      }
      const isFndClamped = isFndMan && fndManRaw != null && Math.abs(fndRlM - fndManRaw) > 0.02;

      // Col 1: Position control / pill
      let posCell = "";
      if (isA) {
        if (hyd.isRiver && riverAware) {
          const posKey = isA1 ? "abutPosL" : "abutPosR";
          const posVal = String(p[posKey] || "auto").toLowerCase();
          posCell = `<select class="dl-fs-pos-sel" data-fs-id="${posKey}" data-fs-p="${posKey}">
            ${renderSelectOpts([["auto", "Auto"], ["inside", "Inside River"], ["outside", "Outside River"]], posVal)}
          </select>
          <div class="dl-fs-pos-sub">
            <span class="dl-fs-mini-pill ${sl.abut_outside_river ? "is-dry" : "is-water"}">${sl.abut_outside_river ? "Outside River" : "Inside River"}</span>
            ${sl.bank_setback_m > 0 ? `<span>Setback ${f1(sl.bank_setback_m)}m</span>` : ""}
          </div>`;
        } else if (hyd.isRiver) {
          posCell = `<span class="dl-fs-mini-pill is-water">River (Legacy)</span>`;
        } else {
          posCell = `<span class="dl-fs-mini-pill is-dry">Dry Bank</span>`;
        }
      } else {
        posCell = `<span class="dl-fs-mini-pill ${sl.in_water ? "is-water" : "is-dry"}">${sl.in_water ? "In Channel" : "Dry Bank"}</span>`;
      }

      // Col 4: GL & MSL
      const mslHtml = sl.scour_rl_m != null
        ? `<div class="dl-fs-msl">MSL <b>${f2(sl.scour_rl_m)}</b> m</div>`
        : `<div class="dl-fs-dry-tag">— Dry</div>`;
      const submHtml = (hyd.isRiver && hyd.hfl != null && glM <= hyd.hfl + 0.05)
        ? `<div class="dl-fs-subm-tag">🌊 ${f1(hyd.hfl - glM)}m &lt; HFL</div>`
        : "";

      // Col 5: Req Founding RL & Basis
      const reqRlTxt = numOk(sl.req_founding_rl_m) ? `≤ ${f2(sl.req_founding_rl_m)} m` : `≤ ${f2(glM - 2.0)} m`;
      const reqBadge = shortReqBasis(sl, hyd.isRiver);

      // Col 8: Grip / Embedment & Governing check
      let gripTxt = "";
      if (sl.scour_rl_m != null) {
        const actGrip = +(sl.scour_rl_m - fndRlM).toFixed(2);
        const reqGrip = numOk(sl.scour_grip_req_m) ? +sl.scour_grip_req_m : 2.0;
        const gripBad = actGrip < reqGrip - 0.02;
        gripTxt = `<div class="dl-fs-grip${gripBad ? " is-bad" : ""}">Grip: <b>${f2(actGrip)}</b> / ${f2(reqGrip)} m</div>`;
      } else {
        const minDry = numOk(sl.dry_min_df_m) ? +sl.dry_min_df_m : 2.0;
        const dryBad = effDfM < minDry - 0.02;
        gripTxt = `<div class="dl-fs-grip${dryBad ? " is-bad" : ""}">Dry Df <b>${f2(effDfM)}</b> m</div>`;
      }
      const gov = supportGovCheck(r, sl, isA, isA1);
      const govBadgeCls = gov.status === "fail" ? "is-err" : gov.status === "warn" ? "is-warn" : "is-ok";
      const govText = gov.status === "fail" ? "FAIL" : gov.status === "warn" ? "WARN" : "PASS";

      return `<tr class="${isA ? "is-abut-row" : "is-pier-row"}${gov.status === "fail" ? " is-row-fail" : ""}${_activeStudioSupport === sl.name ? " is-row-selected" : ""}">
        <td class="dl-fs-col-sup">
          <div class="dl-fs-sup-name">
            <button type="button" class="dl-fs-sup-jump" data-fs-select-sup="${esc(sl.name)}" title="Open ${esc(sl.name)} Individual Studio below">
              <b>${esc(sl.name)}</b> <small>${isA1 ? "Left" : isA2 ? "Right" : "Pier"} · Ch ${f1(sl.chainage_m)}m</small>
              ${hasSupOvRow ? `<span class="dl-fs-tag is-man">MAN</span>` : ""}
            </button>
          </div>
          ${posCell}
          ${transBadgeHtml}
        </td>
        <td class="dl-fs-col-stack">
          <div><span class="dl-fs-k">FRL</span> <b>${f2(frlM)}</b></div>
          ${isTransPier
            ? `<div><span class="dl-fs-k">Sof</span> ${f2(sofL)}/${f2(sofR)}</div>
               <div><span class="dl-fs-k">Seat</span> <b>${f2(seatL)}</b>/<b>${f2(seatR)}</b></div>`
            : `<div><span class="dl-fs-k">Sof</span> ${f2(soffitM)}</div>
               <div><span class="dl-fs-k">Seat</span> ${f2(seatM)}</div>`}
        </td>
        <td class="dl-fs-col-edit">
          <div class="dl-fs-cell-top">${isA ? "Stem H" : "Shaft H"}: <b>${f2(shaftH)} m</b></div>
          <div class="dl-fs-inline-ctl">
            <input type="text" inputmode="decimal" class="dl-fs-cell-inp${isCapMan ? " has-val" : ""}"
              data-fs-id="capRl-${esc(sl.name)}" data-fs-cap-rl="${esc(sl.name)}" data-fs-signed="1"
              value="${isCapMan ? f2(capTopM) : ""}" placeholder="${f2(capTopM)}"
              title="Cap Top RL (m) — clear to revert to Auto">
            ${badgeHTML(isCapMan, isCapClamped, `Requested ${f2(capManRaw)} m, clamped to ${f2(capTopM)} m`)}
            ${isCapMan ? resetBtnHTML(`data-fs-reset-cap="${esc(sl.name)}"`, `Reset ${sl.name} Cap Top RL to Auto`) : ""}
          </div>
          <div class="dl-fs-cell-bot">Cap Bot: ${f2(capBotM)} m <small>(t=${f2(capT)}m)</small></div>
        </td>
        <td class="dl-fs-col-stack">
          <div><span class="dl-fs-k">GL</span> <b>${f2(glM)}</b> m</div>
          ${mslHtml}
          ${submHtml}
        </td>
        <td class="dl-fs-col-req">
          <div class="dl-fs-req-rl"><b>${reqRlTxt}</b></div>
          <span class="dl-fs-basis-tag" title="${esc(sl.req_basis || reqBadge)}">${esc(reqBadge)}</span>
        </td>
        <td class="dl-fs-col-edit">
          <div class="dl-fs-inline-ctl">
            <input type="text" inputmode="decimal" class="dl-fs-cell-inp${isFndMan ? " has-val" : ""}"
              data-fs-id="fndRl-${esc(sl.name)}" data-fs-fnd-rl="${esc(sl.name)}" data-fs-signed="1"
              value="${fndManRaw != null ? f2(fndRlM) : ""}" placeholder="${f2(fndRlM)}"
              title="Adopted Founding / Toe RL (m) — signed decimal allowed, clear for Auto">
            ${badgeHTML(isFndMan, isFndClamped, `Requested ${f2(fndManRaw)} m, clamped to ${f2(fndRlM)} m`)}
            ${isFndMan ? resetBtnHTML(`data-fs-reset-fnd="${esc(sl.name)}"`, `Reset ${sl.name} Founding RL/Depth to Auto`) : ""}
          </div>
        </td>
        <td class="dl-fs-col-edit">
          <div class="dl-fs-inline-ctl">
            <input type="text" inputmode="decimal" class="dl-fs-cell-inp dl-fs-df-inp${dfManRaw != null ? " has-val" : ""}"
              data-fs-id="fndDf-${esc(sl.name)}" data-fs-fnd-df="${esc(sl.name)}" data-fs-gl="${glM}"
              value="${dfManRaw != null ? f2(effDfM) : ""}" placeholder="${f2(effDfM)}"
              title="Effective Depth Df below GL (m) — clear for Auto">
            ${dfManRaw != null ? resetBtnHTML(`data-fs-reset-fnd="${esc(sl.name)}"`, `Reset ${sl.name} Depth Df to Auto`) : ""}
          </div>
        </td>
        <td class="dl-fs-col-gov">
          ${gripTxt}
          <div class="dl-fs-gov-line" title="${esc(gov.label)}">
            <span class="dl-fs-util">${gov.utilPct}%</span>
            <span class="dl-fs-pill ${govBadgeCls}">${govText}</span>
          </div>
        </td>
      </tr>`;
    }).join("");

    return `<div class="dl-fs-card dl-fs-levels-card">
      <div class="dl-fs-card-hdr">
        <h3>Vertical Levels &amp; Support Matrix</h3>
        <span class="dl-tip-btn" title="Edit Cap Top RL, Founding RL, Depth Df, or River Position inline — updates checks, BOQ, 2D &amp; 3D live.">?</span>
      </div>
      ${modeBar}
      <div class="dl-fs-tbl-wrap">
        <table class="dl-fs-lvl-tbl">
          <thead>
            <tr>
              <th>Support</th>
              <th>FRL / Sof / Seat</th>
              <th>Shaft &amp; Cap RL</th>
              <th>GL &amp; MSL</th>
              <th>Req. FL</th>
              <th>Founding RL</th>
              <th>D<sub>f</sub> (m)</th>
              <th>Grip / Check</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    </div>`;
  }

  /* ==================== ZONE 3: 4 TRANSPARENT SPEC CARDS ==================== */
  function renderCardAPierSub(r, p, hyd, shp, shpDef, hasPiers) {
    if (!hasPiers) {
      return `<div class="dl-fs-card dl-fs-card-muted">
        <div class="dl-fs-card-hdr"><h3>A · Pier Substructure Studio</h3><span class="dl-fs-tag is-auto">0 Piers</span></div>
        <p class="dl-fs-empty-note">${p.type === "arch" ? "Single-Span Arch Bridge (No Intermediate Pier)." : "Single-Span Bridge (No Intermediate Pier). Increase spans to ≥ 2 to configure piers."}</p>
      </div>`;
    }

    const pier = r.pier || null;
    const b = (pier && pier.best) || {};
    const curD = posOk(p.pierD) ? +p.pierD : (posOk(p.pColD) ? +p.pColD : null);
    const curCols = posOk(p.pierCols) ? Math.round(+p.pierCols) : null;
    const curPedH = numOk(p.midasPedBrgH) ? +p.midasPedBrgH : null;
    const pedIsMan = curPedH != null && Math.abs(curPedH - 0.55) > 1e-4;
    const curCutwater = shp.pier_wall_cutwater || "semicircular";
    const curCapProf = shp.pier_cap_profile || "curved";
    const curCollar = shp.pier_col_collar !== false;
    const curBrg = p.brgType || "auto";
    const curFck = +p.fckS || 35;
    const curRebar = p.rebarGrade || "Fe500D";

    // P-M Utilization
    let pmUtilPct = null;
    if (b.found) {
      const ratios = [];
      if (b.found.r1 > 0 && b.cM1 >= 0) ratios.push(b.cM1 / b.found.r1);
      if (b.found.r2 > 0 && b.cM2 >= 0) ratios.push(b.cM2 / b.found.r2);
      if (b.found.r3 > 0 && b.cM3 >= 0) ratios.push(b.cM3 / b.found.r3);
      if (b.found.r3 > 0 && b.cM4 >= 0) ratios.push(b.cM4 / b.found.r3);
      if (ratios.length) pmUtilPct = Math.round(Math.max(...ratios) * 100);
    }
    if (pmUtilPct == null) {
      const pmChk = (r.checks || []).find(c => /pier/i.test(c.group || "") && /P-M|column|bending|interaction/i.test(c.label || ""));
      if (pmChk && numOk(pmChk.util)) pmUtilPct = Math.round(+pmChk.util * 100);
    }

    // Water current readout (reads authoritative pier.waterCurrent produced by IRC:6 Cl. 210 solver)
    const wcObj = (pier && pier.waterCurrent) || {};
    const vMean = numOk(wcObj.vMean) ? +wcObj.vMean : (numOk(b.Vw) ? +b.Vw : (hyd.isRiver ? hyd.vEff : 0));
    const vMax = numOk(wcObj.vMax) ? +wcObj.vMax : (numOk(b.Vmax) ? +b.Vmax : (numOk(b.V_max) ? +b.V_max : +(Math.SQRT2 * vMean).toFixed(2)));
    const kWc = numOk(wcObj.Kw) ? +wcObj.Kw : (numOk(b.Kw) ? +b.Kw : (numOk(b.K_wc) ? +b.K_wc : (pier && pier.isCirc ? 0.66 : 1.5)));
    const pMax = numOk(wcObj.pMaxKpa) ? +wcObj.pMaxKpa : (numOk(b.pMax) ? +b.pMax : (numOk(b.p_max) ? +b.p_max : (numOk(b.Ps) ? +b.Ps : 0)));
    const fWc = numOk(wcObj.FwcKn) ? +wcObj.FwcKn : (numOk(b.Fwc) ? +b.Fwc : (numOk(b.F_wc) ? +b.F_wc : 0));

    const fields = [];
    if (!r.long) {
      fields.push(renderSpecField({
        label: "Pier Type",
        isMan: p.pier !== "multi",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="pier" data-fs-p="pier">${renderSelectOpts([
          ["multi", "Multi-Column Circular"],
          ["single", "Single Circular Column"],
          ["hammer", "Hammerhead Pier"],
          ["wall", "Solid Wall Pier"],
        ], p.pier || "multi")}</select>`,
      }));
      fields.push(renderSpecField({
        label: p.pier === "wall" ? "Wall Thickness" : "Col Dia / Width",
        unit: "m",
        isMan: curD != null,
        resetAttr: `data-fs-reset-p="pierD,pColD"`,
        controlHtml: numInputHTML({ id: "pierD", pKey: "pierD", mirrorKey: "pColD", val: curD, ph: b.d ? f2(b.d) : "1.20", min: 0.5, max: 4.0 }),
      }));
      if ((p.pier || "multi") === "multi") {
        const autoCols = (pier && pier.nCol) || 2;
        fields.push(renderSpecField({
          label: "No. of Columns",
          isMan: curCols != null,
          resetAttr: `data-fs-reset-p="pierCols"`,
          controlHtml: `<select class="dl-fs-sel" data-fs-id="pierCols" data-fs-p="pierCols" data-fs-num-or-null="1">${renderSelectOpts(
            [["", `Auto (${autoCols})`], ["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"], ["5", "5"], ["6", "6"]],
            curCols != null ? String(curCols) : ""
          )}</select>`,
        }));
      }
      fields.push(renderSpecField({
        label: "Pier Cutwater",
        isMan: curCutwater !== (shpDef.pier_wall_cutwater || "semicircular"),
        resetAttr: `data-fs-reset-shp="pier_wall_cutwater"`,
        controlHtml: `<select class="dl-fs-sel" data-fs-id="pier_wall_cutwater" data-fs-shp="pier_wall_cutwater">${renderSelectOpts([
          ["semicircular", "Semicircular"],
          ["pointed", "Pointed (Cutwater)"],
          ["square", "Square Ends"],
        ], curCutwater)}</select>`,
      }));
      fields.push(renderSpecField({
        label: "Pier Cap Profile",
        isMan: curCapProf !== (shpDef.pier_cap_profile || "curved"),
        resetAttr: `data-fs-reset-shp="pier_cap_profile"`,
        controlHtml: `<select class="dl-fs-sel" data-fs-id="pier_cap_profile" data-fs-shp="pier_cap_profile">${renderSelectOpts([
          ["curved", "Curved Haunch"],
          ["chamfered", "Chamfered"],
          ["flat", "Flat Rectangular"],
        ], curCapProf)}</select>`,
      }));
      fields.push(renderSpecField({
        label: "Col Base Collar",
        isMan: curCollar !== (shpDef.pier_col_collar !== false),
        resetAttr: `data-fs-reset-shp="pier_col_collar"`,
        controlHtml: `<label class="dl-fs-chk"><input type="checkbox" data-fs-id="pier_col_collar" data-fs-shp-bool="pier_col_collar" ${curCollar ? "checked" : ""}><span>${curCollar ? "Enabled" : "Off"}</span></label>`,
      }));
      const curSeatMode = shp.pier_cap_seat_mode || "auto";
      const curStepThr = numOk(shp.pier_cap_step_threshold_mm) ? Math.round(+shp.pier_cap_step_threshold_mm) : 400;
      fields.push(renderSpecField({
        label: "Seat Mode",
        isMan: curSeatMode !== (shpDef.pier_cap_seat_mode || "auto"),
        resetAttr: `data-fs-reset-shp="pier_cap_seat_mode"`,
        controlHtml: `<select class="dl-fs-sel" data-fs-id="pier_cap_seat_mode" data-fs-shp="pier_cap_seat_mode">${renderSelectOpts([
          ["auto", `Auto (Stepped > ${curStepThr}mm)`],
          ["stepped_cap", "Always Stepped Cap"],
          ["tall_pedestal", "Tall Pedestal"],
        ], curSeatMode)}</select>`,
      }));
      fields.push(renderSpecField({
        label: "Step Threshold",
        unit: "mm",
        isMan: Math.abs(curStepThr - (shpDef.pier_cap_step_threshold_mm || 400)) > 1,
        resetAttr: `data-fs-reset-shp="pier_cap_step_threshold_mm"`,
        controlHtml: numInputHTML({ id: "pier_cap_step_threshold_mm", shpNumKey: "pier_cap_step_threshold_mm", val: curStepThr, ph: "400", min: 150, max: 800, isInt: true, disabled: curSeatMode !== "auto" }),
      }));
    }
    fields.push(renderSpecField({
      label: "Bearing Type",
      isMan: curBrg !== "auto",
      resetAttr: `data-fs-reset-p-val="brgType:auto"`,
      controlHtml: `<select class="dl-fs-sel" data-fs-id="brgType" data-fs-p="brgType" data-fs-sync-brg="1">${renderSelectOpts([
        ["auto", `Auto (${(r.brg && r.brg.selType) || "IRC:83"})`],
        ["elastomeric", "Elastomeric"],
        ["pot_ptfe", "POT-PTFE"],
        ["spherical", "Spherical"],
      ], curBrg)}</select>`,
    }));
    fields.push(renderSpecField({
      label: "Pedestal + Brg H",
      unit: "m",
      isMan: pedIsMan,
      resetAttr: `data-fs-reset-p-val="midasPedBrgH:0.55"`,
      controlHtml: numInputHTML({ id: "midasPedBrgH", pKey: "midasPedBrgH", val: pedIsMan ? curPedH : null, ph: "0.55", min: 0.15, max: 2.0 }),
    }));
    fields.push(renderSpecField({
      label: "Concrete Grade",
      isMan: curFck !== 35,
      controlHtml: `<select class="dl-fs-sel" data-fs-id="fckS" data-fs-p="fckS" data-fs-num="1">${renderSelectOpts(
        [25, 30, 35, 40, 45, 50, 55, 60].map(g => [g, `M${g}`]),
        curFck
      )}</select>`,
    }));
    fields.push(renderSpecField({
      label: "Rebar Grade",
      isMan: curRebar !== "Fe500D",
      controlHtml: `<select class="dl-fs-sel" data-fs-id="rebarGrade" data-fs-p="rebarGrade">${renderSelectOpts([
        ["Fe500", "Fe 500"],
        ["Fe500D", "Fe 500D"],
        ["Fe550D", "Fe 550D"],
      ], curRebar)}</select>`,
    }));

    const readoutStrip = pier
      ? `<div class="dl-fs-readout">
          <div class="dl-fs-ro-grid">
            <div><span>Pier Cap (W×D×L)</span><b>${f2(b.bc)} × ${f2(pier.capD)} × ${f2(b.Lcap)} m</b></div>
            <div><span>${pier.isCirc ? "Columns" : "Wall Length Lw"}</span><b>${pier.isCirc ? `${pier.nCol} × Ø${f2(b.d)} m` : `${f2(pier.Lw)} m (t=${f2(b.d)}m)`}</b></div>
            <div><span>P-M Util</span><b>${pmUtilPct != null ? pmUtilPct + " %" : "—"}</b></div>
            <div><span>Steel ρ</span><b>${b.found && b.found.rho != null ? (b.found.rho * 100).toFixed(2) + " %" : "—"}</b>${b.fit && b.fit.text ? ` <small>(${esc(b.fit.text)})</small>` : ""}</div>
          </div>
          <div class="dl-fs-ro-bar ${hyd.isRiver ? "is-river" : ""}">
            ${hyd.isRiver
              ? `<b>Water Current (IRC:6 Cl. 210):</b> V<sub>mean</sub> = ${f2(vMean)} (V<sub>max</sub> = ${f2(vMax)} m/s) · K = ${f2(kWc)} · p<sub>max</sub> = ${f2(pMax)} kPa · F<sub>wc</sub> = <b>${f0(fWc)} kN</b>`
              : `<b>Water Current:</b> Dry Crossing (F<sub>wc</sub> = 0 kN)`}
          </div>
        </div>`
      : "";

    return `<div class="dl-fs-card">
      <div class="dl-fs-card-hdr">
        <h3>A · ${r.long ? "Tower / Pylon Substructure" : "Pier Substructure Studio"}</h3>
        <span class="dl-fs-tag is-auto">M${curFck} · ${esc(curRebar)}</span>
      </div>
      <div class="dl-fs-fields-grid">${fields.join("")}</div>
      ${readoutStrip}
    </div>`;
  }

  function renderCardBAbutSub(r, p, hyd, shp, shpDef) {
    const ab = r.ab || {};
    const fA = getAbutFnd(r);
    const stab = (fA && (fA.stab || fA.abStab)) || null;
    const soil = getSoilEff(r, p);
    const sc = (r && r.siteCtx) || {};
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    const slA1 = sls[0] || null;
    const slA2 = sls.length >= 2 ? sls[sls.length - 1] : null;

    const curAbT = posOk(p.abT) ? +p.abT : (posOk(p.abutT) ? +p.abutT : null);
    const frontAuto = shp.abut_cap_front_auto !== false;
    const frontMm = numOk(shp.abut_cap_front_proj_mm) ? Math.round(+shp.abut_cap_front_proj_mm) : 200;
    const apprOn = p.approachSlab !== false;
    const apprLen = numOk(shp.approach_slab_len_m) ? +shp.approach_slab_len_m : 3.5;
    const wwType = shp.wing_wall_type || "return_parallel";
    const wwTop = shp.wing_top_profile || "sloped";
    const wwBase = shp.wing_base_profile || "stepped";
    const wwLenMode = shp.wing_len_mode || "auto";
    const wwLenMan = numOk(shp.wing_len_manual_m) ? +shp.wing_len_manual_m : 4.0;
    const wwPitch = shp.wing_stone_pitching !== false;

    const pedBrgH = numOk(p.midasPedBrgH) ? +p.midasPedBrgH : 0.55;
    const resolveAbutStemH = (sl, isLeft) => {
      if (!sl) return ab.H || 5.0;
      if (numOk(sl.abut_stem_h_m)) return +sl.abut_stem_h_m;
      const glM = numOk(sl.gl_m) ? +sl.gl_m : 100.0;
      const seatM = numOk(sl.bearing_seat_rl_m) ? +sl.bearing_seat_rl_m : (numOk(sl.soffit_m) ? (+sl.soffit_m - pedBrgH) : (glM + (ab.H || 5.0)));
      const sideCap = isLeft ? p.afCapRlL : p.afCapRlR;
      let capTopM;
      if (numOk(sl.cap_top_rl_m)) capTopM = +sl.cap_top_rl_m;
      else if (numOk(sideCap)) capTopM = +sideCap;
      else if (numOk(p.afCapRl)) capTopM = +p.afCapRl;
      else if (numOk(p.afCapBelow)) capTopM = glM - +p.afCapBelow;
      else if (fA && (fA.kind === "open" || fA.kind === "raft")) capTopM = (numOk(sl.founding_rl_m) ? +sl.founding_rl_m : (glM - 3.0)) + ((fA && fA.tf) || 1.2);
      else {
        const defCb = (fA && numOk(fA.capTopBelow)) ? +fA.capTopBelow : ((hyd.isRiver && !sl.abut_outside_river) ? 0.0 : 0.5);
        capTopM = glM - defCb;
      }
      return +Math.max(1.2, seatM - capTopM).toFixed(2);
    };
    const a1H = resolveAbutStemH(slA1, true);
    const a2H = resolveAbutStemH(slA2, false);

    const gsDry = (stab && numOk(stab.gsDry)) ? +stab.gsDry : (numOk(soil.gam) ? +soil.gam : 18.0);
    const gsSub = +(gsDry - 9.81).toFixed(1);
    const kaVal = stab && numOk(stab.Ka) ? +stab.Ka : Math.pow(Math.tan((45 - (soil.phi || 30) / 2) * Math.PI / 180), 2);
    const kaeVal = stab && stab.seis && numOk(stab.seis.Kae) ? +stab.seis.Kae : null;
    const dSup = (r.S && (r.S.Dsup || r.S.D)) || 1.6;
    const dSpanA1 = (slA1 && numOk(slA1.span_right_d_m))
      ? +slA1.span_right_d_m
      : ((r.spanDetails && r.spanDetails[0] && numOk(r.spanDetails[0].Dsup || r.spanDetails[0].D)) ? +(r.spanDetails[0].Dsup || r.spanDetails[0].D) : dSup);
    const dSpanA2 = (slA2 && numOk(slA2.span_left_d_m))
      ? +slA2.span_left_d_m
      : ((r.spanDetails && r.spanDetails.length && numOk(r.spanDetails[r.spanDetails.length - 1].Dsup || r.spanDetails[r.spanDetails.length - 1].D)) ? +(r.spanDetails[r.spanDetails.length - 1].Dsup || r.spanDetails[r.spanDetails.length - 1].D) : dSup);
    const dirtH1 = +(dSpanA1 + 0.6).toFixed(2);
    const dirtH2 = +(dSpanA2 + 0.6).toFixed(2);
    const diffEndDirt = Math.abs(dirtH1 - dirtH2) > 0.02;
    const fsOT = stab && numOk(stab.fsOT) ? +stab.fsOT : (stab && stab.Mo ? stab.Mr / stab.Mo : null);
    const fsSlide = stab && numOk(stab.fsSlide) ? +stab.fsSlide : null;
    const eOverB = stab && numOk(stab.e) && fA && (fA.B || fA.Ly) ? Math.abs(stab.e) / (fA.B || fA.Ly) : null;

    const coreFields = [
      renderSpecField({
        label: "Abutment Type",
        isMan: (p.abutType || "wall") !== "wall",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="abutType" data-fs-p="abutType">${renderSelectOpts([
          ["wall", "Cantilever / Solid Wall"],
          ["counterfort", "Counterfort"],
          ["spill", "Spill-Through (Open)"],
        ], p.abutType || "wall")}</select>`,
      }),
      renderSpecField({
        label: "Stem Thickness",
        unit: "m",
        isMan: curAbT != null,
        resetAttr: `data-fs-reset-p="abT,abutT"`,
        controlHtml: numInputHTML({ id: "abT", pKey: "abT", mirrorKey: "abutT", val: curAbT, ph: ab.ts ? f2(ab.ts) : "1.10", min: 0.4, max: 3.0 }),
      }),
      renderSpecField({
        label: "Abut Cap Profile",
        isMan: (shp.abut_cap_profile || "curved") !== (shpDef.abut_cap_profile || "curved"),
        resetAttr: `data-fs-reset-shp="abut_cap_profile"`,
        controlHtml: `<select class="dl-fs-sel" data-fs-id="abut_cap_profile" data-fs-shp="abut_cap_profile">${renderSelectOpts([
          ["curved", "Curved Haunch"],
          ["chamfered", "Chamfered"],
          ["flat", "Flat"],
        ], shp.abut_cap_profile || "curved")}</select>`,
      }),
      renderSpecField({
        label: "Front Overhang",
        unit: frontAuto ? "" : "mm",
        isMan: !frontAuto,
        resetAttr: `data-fs-reset-shp="abut_cap_front_auto,abut_cap_front_proj_mm"`,
        controlHtml: `<div class="dl-fs-split-ctl">
          <select class="dl-fs-sel" data-fs-id="abut_cap_front_auto" data-fs-shp-bool-sel="abut_cap_front_auto">
            ${renderSelectOpts([["true", "Auto"], ["false", "Manual"]], String(frontAuto))}
          </select>
          ${!frontAuto ? numInputHTML({ id: "abut_cap_front_proj_mm", shpNumKey: "abut_cap_front_proj_mm", val: frontMm, ph: "200", min: 100, max: 600, isInt: true }) : ""}
        </div>`,
      }),
      renderSpecField({
        label: "Stoppers / Corbel",
        isMan: (shp.abut_seismic_stoppers === false) || (shp.abut_approach_corbel === false),
        controlHtml: `<div class="dl-fs-chk-pair">
          <label class="dl-fs-chk"><input type="checkbox" data-fs-id="abut_seismic_stoppers" data-fs-shp-bool="abut_seismic_stoppers" ${shp.abut_seismic_stoppers !== false ? "checked" : ""}><span>Stoppers</span></label>
          <label class="dl-fs-chk"><input type="checkbox" data-fs-id="abut_approach_corbel" data-fs-shp-bool="abut_approach_corbel" ${shp.abut_approach_corbel !== false ? "checked" : ""}><span>Corbel</span></label>
        </div>`,
      }),
      renderSpecField({
        label: "Approach Slab",
        unit: "m",
        isMan: !apprOn || Math.abs(apprLen - (shpDef.approach_slab_len_m || 3.5)) > 0.05,
        controlHtml: `<div class="dl-fs-split-ctl">
          <label class="dl-fs-chk"><input type="checkbox" data-fs-id="approachSlab" data-fs-p-bool="approachSlab" ${apprOn ? "checked" : ""}><span>${apprOn ? "Yes" : "Off"}</span></label>
          ${apprOn ? numInputHTML({ id: "approach_slab_len_m", shpNumKey: "approach_slab_len_m", val: apprLen, ph: "3.5", min: 0, max: 6.0 }) : ""}
        </div>`,
      }),
    ].join("");

    const wingFields = [
      renderSpecField({
        label: "Wing Wall Type",
        isMan: wwType !== (shpDef.wing_wall_type || "return_parallel"),
        resetAttr: `data-fs-reset-shp="wing_wall_type"`,
        controlHtml: `<select class="dl-fs-sel" data-fs-id="wing_wall_type" data-fs-shp="wing_wall_type">${renderSelectOpts([
          ["return_parallel", "Return Parallel"],
          ["splayed_30", "Splayed 30°"],
          ["splayed_45", "Splayed 45°"],
          ["straight_90", "Straight 90°"],
          ["l_shaped", "L-Shaped"],
          ["none", "None"],
        ], wwType)}</select>`,
      }),
      renderSpecField({
        label: "Wing Profile",
        isMan: wwTop !== (shpDef.wing_top_profile || "sloped") || wwBase !== (shpDef.wing_base_profile || "stepped"),
        controlHtml: `<div class="dl-fs-split-ctl">
          <select class="dl-fs-sel" data-fs-id="wing_top_profile" data-fs-shp="wing_top_profile" title="Wing Top Profile">${renderSelectOpts([
            ["sloped", "Top: Sloped"], ["stepped", "Top: Stepped"], ["level", "Top: Level"],
          ], wwTop)}</select>
          <select class="dl-fs-sel" data-fs-id="wing_base_profile" data-fs-shp="wing_base_profile" title="Wing Base Profile">${renderSelectOpts([
            ["stepped", "Base: Stepped"], ["uniform_abut", "Base: Uniform"], ["bank_level", "Base: Bank"],
          ], wwBase)}</select>
        </div>`,
      }),
      renderSpecField({
        label: "Wing Length",
        unit: wwLenMode === "manual" ? "m" : "",
        isMan: wwLenMode === "manual",
        resetAttr: `data-fs-reset-shp="wing_len_mode,wing_len_manual_m"`,
        controlHtml: `<div class="dl-fs-split-ctl">
          <select class="dl-fs-sel" data-fs-id="wing_len_mode" data-fs-shp="wing_len_mode">${renderSelectOpts([
            ["auto", "Auto (IRC:78)"], ["manual", "Manual"],
          ], wwLenMode)}</select>
          ${wwLenMode === "manual" ? numInputHTML({ id: "wing_len_manual_m", shpNumKey: "wing_len_manual_m", val: wwLenMan, ph: "4.0", min: 2.5, max: 12.0 }) : ""}
        </div>`,
      }),
      renderSpecField({
        label: "Stone Pitching",
        isMan: wwPitch !== (shpDef.wing_stone_pitching !== false),
        resetAttr: `data-fs-reset-shp="wing_stone_pitching"`,
        controlHtml: `<label class="dl-fs-chk"><input type="checkbox" data-fs-id="wing_stone_pitching" data-fs-shp-bool="wing_stone_pitching" ${wwPitch ? "checked" : ""}><span>${wwPitch ? "Apron + Pitching" : "Off"}</span></label>`,
      }),
    ].join("");

    const soilFields = [
      renderSpecField({
        label: "SBC",
        unit: "kPa",
        isMan: posOk(p.sbcOv),
        resetAttr: `data-fs-reset-p="sbcOv"`,
        controlHtml: numInputHTML({ id: "sbcOv", pKey: "sbcOv", val: posOk(p.sbcOv) ? +p.sbcOv : null, ph: f0(soil.sbc), min: 30, max: 5000 }),
      }),
      renderSpecField({
        label: "Friction φ",
        unit: "deg",
        isMan: numOk(p.phiOv),
        resetAttr: `data-fs-reset-p="phiOv"`,
        controlHtml: numInputHTML({ id: "phiOv", pKey: "phiOv", val: numOk(p.phiOv) ? +p.phiOv : null, ph: f1(soil.phi), min: 0, max: 45 }),
      }),
      renderSpecField({
        label: "Cohesion c",
        unit: "kPa",
        isMan: numOk(p.cOv),
        resetAttr: `data-fs-reset-p="cOv"`,
        controlHtml: numInputHTML({ id: "cOv", pKey: "cOv", val: numOk(p.cOv) ? +p.cOv : null, ph: f1(soil.c), min: 0, max: 500 }),
      }),
      renderSpecField({
        label: "GWT below GL",
        unit: "m",
        isMan: numOk(p.gwtDepth),
        resetAttr: `data-fs-reset-p="gwtDepth"`,
        controlHtml: numInputHTML({ id: "gwtDepth", pKey: "gwtDepth", val: numOk(p.gwtDepth) ? +p.gwtDepth : null, ph: soil.gwtDepth != null ? f1(soil.gwtDepth) : (hyd.isRiver ? "0.0" : "6.0"), min: 0, max: 40 }),
      }),
    ].join("");

    return `<div class="dl-fs-card">
      <div class="dl-fs-card-hdr">
        <h3>B · Abutment Substructure Studio (A1 &amp; A2)</h3>
        <span class="dl-fs-tag is-auto">${esc(p.abutType || "wall")}</span>
      </div>
      <div class="dl-fs-fields-grid">${coreFields}</div>
      <div class="dl-fs-subgrp-title">Return / Wing Wall Geometry</div>
      <div class="dl-fs-fields-grid">${wingFields}</div>
      <div class="dl-fs-subgrp-title">Backfill &amp; Soil Overrides</div>
      <div class="dl-fs-fields-grid">${soilFields}</div>
      <div class="dl-fs-readout">
        <div class="dl-fs-ro-grid">
          <div><span>γ<sub>dry</sub> / γ<sub>sub</sub></span><b>${f1(gsDry)} / ${f1(gsSub)} kN/m³</b></div>
          <div><span>K<sub>a</sub> / K<sub>ae</sub></span><b>${f3(kaVal)} / ${kaeVal != null ? f3(kaeVal) : "—"}</b></div>
          <div><span>${diffEndDirt ? "Dirt Wall (A1/A2)" : "Dirt Wall"}</span><b>0.40 × ${diffEndDirt ? `${f2(dirtH1)} / ${f2(dirtH2)}` : f2(dirtH1)} m</b></div>
          <div><span>Stem H (A1/A2)</span><b>${f2(a1H)} / ${f2(a2H)} m</b></div>
          <div><span>FS<sub>OT</sub> / FS<sub>Slide</sub></span><b>${fsOT != null ? f2(fsOT) : "—"} / ${fsSlide != null ? f2(fsSlide) : "—"}</b></div>
          <div><span>Eccentricity e/B</span><b>${eOverB != null ? f3(eOverB) : "—"}</b> <small>(≤0.167)</small></div>
        </div>
      </div>
    </div>`;
  }

  function renderCheckChip(label, val, lim, ok, warn) {
    const cls = ok === false ? "is-err" : warn ? "is-warn" : "is-ok";
    return `<div class="dl-fs-chk-chip ${cls}">
      <span class="dl-fs-chk-l">${label}</span>
      <span class="dl-fs-chk-v"><b>${val}</b> <small>${lim}</small></span>
    </div>`;
  }

  function renderCheckDetails(checks, summaryTitle) {
    if (!checks || !checks.length) return "";
    const rows = checks.map(c => {
      const cls = c.status === "fail" ? "is-err" : c.status === "warn" ? "is-warn" : "is-ok";
      const pct = numOk(c.util) ? Math.round(+c.util * 100) + "%" : "—";
      return `<div class="dl-fs-deriv-row">
        <div class="dl-fs-deriv-top">
          <span><b>${esc(c.label)}</b></span>
          <span class="dl-fs-pill ${cls}">${pct}</span>
        </div>
        <div class="dl-fs-deriv-eq">${esc(c.demand)} vs ${esc(c.cap)}</div>
        ${c.calc ? `<div class="dl-fs-deriv-note">${esc(c.calc)}</div>` : (c.note ? `<div class="dl-fs-deriv-note">${esc(c.note)}</div>` : "")}
      </div>`;
    }).join("");
    return `<details class="dl-fs-deriv"><summary>${esc(summaryTitle)} (${checks.length} checks)</summary><div class="dl-fs-deriv-body">${rows}</div></details>`;
  }

  function renderFoundCheckStrip(f, r, grpName) {
    if (!f) return "";
    const grpChecks = (r.checks || []).filter(c => c.group === grpName);
    const chips = [];

    if (f.kind === "open" || f.kind === "raft") {
      const allow = f.kind === "raft" ? 1.25 * (f.sbc || 200) : 1.25 * (f.sbc || 200);
      const qMax = numOk(f.qmax) ? +f.qmax : 0;
      const qMin = numOk(f.qmin) ? +f.qmin : 0;
      chips.push(renderCheckChip("q_max / q_min vs SBC", `${f0(qMax)} / ${f0(qMin)}`, `≤ ${f0(allow)} kPa`, qMax <= allow && qMin >= 0, qMax > 0.9 * allow));

      const sc = f.structChk || f;
      if (numOk(sc.Mu)) {
        const uFl = numOk(sc.uFlex) ? +sc.uFlex : (sc.bars && sc.bars.ok === false ? 1.2 : 0.7);
        chips.push(renderCheckChip("Flexure M_u", `${f0(sc.Mu)} kNm/m`, sc.bars ? sc.bars.text : "", uFl <= 1.0, uFl > 0.9));
      }
      if (numOk(sc.Vu) && numOk(sc.Vrd)) {
        const uSh = sc.Vu / Math.max(1, sc.Vrd);
        chips.push(renderCheckChip("1-Way Shear", `${f0(sc.Vu)}`, `≤ ${f0(sc.Vrd)} kN/m`, uSh <= 1.0, uSh > 0.9));
      }
      if (numOk(sc.vPun) && numOk(sc.vRun) && (f.pad || f.structChk)) {
        const uPn = sc.vPun / Math.max(0.01, sc.vRun);
        chips.push(renderCheckChip("Punching Shear", `${f2(sc.vPun)}`, `≤ ${f2(sc.vRun)} MPa`, uPn <= 1.0, uPn > 0.9));
      }
      const slChk = grpChecks.find(c => /sliding/i.test(c.label || ""));
      if (slChk) chips.push(renderCheckChip("Sliding", slChk.demand, slChk.cap, slChk.status !== "fail", slChk.status === "warn"));
      const otChk = grpChecks.find(c => /overturning/i.test(c.label || ""));
      if (otChk) chips.push(renderCheckChip("Overturning", otChk.demand, otChk.cap, otChk.status !== "fail", otChk.status === "warn"));
    } else if (f.kind === "pile") {
      const gp = f.groupPhys || null;
      const pMax = gp ? gp.Pmax : (f.Pmax || (f.N / Math.max(1, f.n || 1)));
      const qaEff = gp ? gp.QaEff : (f.QaEff || f.Qa || 1);
      const eta = gp ? gp.etaG : (f.etaG || 1);
      const uAx = pMax / Math.max(1, qaEff);
      chips.push(renderCheckChip("P_max = N/n + M·x/Σx²", `${f0(pMax)} kN`, `≤ η·Q_a ${f0(qaEff)} (η=${f2(eta)})`, uAx <= 1.0, uAx > 0.9));
      if (gp) {
        chips.push(renderCheckChip(
          "P_min (Uplift)",
          gp.inTension ? `Tens ${f0(Math.abs(gp.Pmin))} kN` : `Comp ${f0(gp.Pmin)} kN`,
          gp.inTension ? `≤ ${f0(gp.Qtens)}` : "≥ 0",
          !gp.inTension || gp.uTens <= 1.0,
          gp.inTension && gp.uTens <= 1.0
        ));
        chips.push(renderCheckChip("Lateral H_pile", `${f0(gp.Hpile)} kN`, `≤ ${f0(gp.Hallow)} kN`, gp.uLat <= 1.0, gp.uLat > 0.9));
        chips.push(renderCheckChip(
          "Pile Cap (Flex/Sh/Pun)",
          `${Math.round(gp.uCapMax * 100)}%`,
          `F:${Math.round(gp.uCapFlex * 100)} S:${Math.round(gp.uCapShear * 100)} P:${Math.round(gp.uCapPun * 100)}`,
          gp.capOk,
          gp.uCapMax > 0.9 && gp.capOk
        ));
        if (gp.spacingOk === false || gp.ovhOk === false || gp.tcCodeOk === false) {
          const errs = [];
          if (gp.spacingOk === false) errs.push(`s<${f1((gp.sMinReq || 3 * (f.Dp || 1.2)) / (f.Dp || 1.2))}D`);
          if (gp.ovhOk === false) errs.push(`ovh<150mm`);
          if (gp.tcCodeOk === false) errs.push(`tc<${f2(gp.tcMinReq || 1.5)}m`);
          chips.push(renderCheckChip("IRC:78 Cl. 709 Detailing", errs.join(" · "), "FAIL", false, false));
        }
      }
      chips.push(renderCheckChip("Scour Ls / Embed Le", `${f1(f.Ls || 0)} / ${f1(f.Le || 0)} m`, `Ltot ${f1(f.Ltot || 0)} m`, (f.Le || 0) <= 40 && (f.Le || 0) >= 2.0, false));
    } else if (f.kind === "well") {
      const allow = f.allow || (1.25 * (f.sbc || 200));
      chips.push(renderCheckChip("Base q_max / q_min", `${f0(f.qmax)} / ${f0(f.qmin)}`, `≤ ${f0(allow)} kPa`, f.qmax <= allow && f.qmin >= 0, f.qmax > 0.9 * allow));
      chips.push(renderCheckChip("Lateral Grip FS", f2(f.latFS), "≥ 2.0", (f.latFS || 0) >= 2.0, (f.latFS || 0) < 2.2));
      chips.push(renderCheckChip("Steining Stress", `${f2(f.sigSt)} MPa`, `≤ ${f2(f.sigAll)} MPa`, (f.sigSt || 0) <= (f.sigAll || 6), false));
      chips.push(renderCheckChip("Sinking Effort", f2(f.sinkU), "≤ 1.0", true, (f.sinkU || 0) > 1.0));
    }

    return `<div class="dl-fs-chk-strip">${chips.join("")}</div>` + renderCheckDetails(grpChecks, `Show ${grpName} IRC/IS Derivations`);
  }

  function renderCardCPierFound(r, p, shp, shpDef, hasPiers) {
    if (!hasPiers) {
      return `<div class="dl-fs-card dl-fs-card-muted">
        <div class="dl-fs-card-hdr"><h3>C · Pier Foundation Studio</h3><span class="dl-fs-tag is-auto">N/A</span></div>
        <p class="dl-fs-empty-note">Single-span bridge — intermediate pier foundation is not applicable.</p>
      </div>`;
    }

    const fP = getPierFnd(r);
    const curSel = p.foundPier || p.found || "auto";
    const autoVerdict = curSel === "auto" && fP
      ? `<span class="dl-fs-verdict-pill">Auto chose: ${esc(resolvedKindLabel(fP))}</span>`
      : "";

    const fields = [
      renderSpecField({
        label: "Foundation Type",
        isMan: curSel !== "auto",
        resetAttr: `data-fs-reset-p-val="foundPier:auto"`,
        controlHtml: `<select class="dl-fs-sel" data-fs-id="foundPier" data-fs-p="foundPier">${renderSelectOpts(FOUND_CHOICES, curSel)}</select>`,
      }),
    ];

    let readout = "";
    if (fP && (fP.kind === "open" || fP.kind === "raft")) {
      fields.push(
        renderSpecField({
          label: "Width B", unit: "m", isMan: posOk(p.pfB), resetAttr: `data-fs-reset-p="pfB"`,
          controlHtml: numInputHTML({ id: "pfB", pKey: "pfB", val: posOk(p.pfB) ? +p.pfB : null, ph: f2(fP.B), min: 1.0, max: 60 }),
        }),
        renderSpecField({
          label: "Length L", unit: "m", isMan: posOk(p.pfL), resetAttr: `data-fs-reset-p="pfL"`,
          controlHtml: numInputHTML({ id: "pfL", pKey: "pfL", val: posOk(p.pfL) ? +p.pfL : null, ph: f2(fP.Lt), min: 1.0, max: 60 }),
        }),
        renderSpecField({
          label: "Thickness T", unit: "m", isMan: posOk(p.pfT), resetAttr: `data-fs-reset-p="pfT"`,
          controlHtml: numInputHTML({ id: "pfT", pKey: "pfT", val: posOk(p.pfT) ? +p.pfT : null, ph: f2(fP.tf), min: 0.4, max: 5.0 }),
        }),
        renderSpecField({
          label: "Depth Df", unit: "m", isMan: posOk(p.pfDf), resetAttr: `data-fs-reset-p="pfDf"`,
          controlHtml: numInputHTML({ id: "pfDf", pKey: "pfDf", val: posOk(p.pfDf) ? +p.pfDf : null, ph: f2(fP.Df), min: 0.5, max: 40 }),
        }),
        renderSpecField({
          label: "Footing Profile", isMan: (shp.footing_profile || "sloped") !== (shpDef.footing_profile || "sloped"), resetAttr: `data-fs-reset-shp="footing_profile"`,
          controlHtml: `<select class="dl-fs-sel" data-fs-id="footing_profile_p" data-fs-shp="footing_profile">${renderSelectOpts([
            ["sloped", "Sloped Pedestal"], ["stepped", "Stepped"], ["flat", "Flat"],
          ], shp.footing_profile || "sloped")}</select>`,
        }),
        renderSpecField({
          label: "Ratio / Collar", unit: "mm",
          isMan: Math.abs((shp.footing_edge_ratio || 0.5) - 0.5) > 0.01 || Math.abs((shp.footing_collar_mm || 220) - 220) > 5,
          controlHtml: `<div class="dl-fs-split-ctl">
            ${numInputHTML({ id: "footing_edge_ratio", shpNumKey: "footing_edge_ratio", val: shp.footing_edge_ratio ?? 0.5, ph: "0.50", min: 0.35, max: 0.80 })}
            ${numInputHTML({ id: "footing_collar_mm", shpNumKey: "footing_collar_mm", val: shp.footing_collar_mm ?? 220, ph: "220", min: 150, max: 350, isInt: true })}
          </div>`,
        })
      );
    } else if (fP && fP.kind === "pile") {
      const dp = fP.Dp || 1.2;
      const gp = fP.groupPhys || null;
      const soilKeyP = (getSoilEff(r, p) || {}).key || p.soil || "medium";
      const ovhDefMmP = posOk(p.pfOvh) ? Math.round(+p.pfOvh) : Math.round(Number(shp.pile_edge_overhang_mm || 150));
      const pgP = resolvePileCodeLocal(dp, soilKeyP, ovhDefMmP, shp.pile_spacing_factor || 3.0);
      const shaftAuto = Math.max(1, +((fP.Ltot || 12) - 0.5).toFixed(2));
      const nLAuto = fP.nL || fP.ny || 2;
      const nTAuto = fP.nT || fP.nx || 3;
      const capAlongAuto = r.long ? (fP.Lx != null ? fP.Lx : fP.Ly) : (fP.Ly != null ? fP.Ly : fP.Lx);
      const capAcrossAuto = r.long ? (fP.Ly != null ? fP.Ly : fP.Lx) : (fP.Lx != null ? fP.Lx : fP.Ly);
      const sLAct = gp && nLAuto > 1 ? gp.sy : (nLAuto > 1 ? pgP.sCodeM : null);
      const sTAct = gp && nTAuto > 1 ? gp.sx : (nTAuto > 1 ? pgP.sCodeM : null);
      const ovhLMm = gp && numOk(gp.ovhY) ? Math.round(gp.ovhY * 1000) : Math.round(pgP.ovhMinM * 1000);
      const ovhTMm = gp && numOk(gp.ovhX) ? Math.round(gp.ovhX * 1000) : Math.round(pgP.ovhMinM * 1000);
      const sMinReqP = (gp && numOk(gp.sMinReq)) ? +gp.sMinReq : pgP.sMinM;
      const tcMinReqP = (gp && numOk(gp.tcMinReq)) ? +gp.tcMinReq : pgP.tcMinM;
      const spBadP = gp ? gp.spacingOk === false : false;
      const ovhBadP = gp ? gp.ovhOk === false : (ovhLMm < 150 || ovhTMm < 150);
      const tcBadP = gp ? gp.tcCodeOk === false : ((fP.tc || 0) < tcMinReqP - 0.005);

      fields.push(
        renderSpecField({
          label: "Total Piles N", isMan: posOk(p.pfN), resetAttr: `data-fs-reset-p="pfN"`,
          controlHtml: numInputHTML({ id: "pfN", pKey: "pfN", val: posOk(p.pfN) ? Math.round(+p.pfN) : null, ph: String(fP.n || 6), min: 1, max: 64, isInt: true }),
        }),
        renderSpecField({
          label: "Grid nL × nT", isMan: posOk(p.pfNl) || posOk(p.pfNt), resetAttr: `data-fs-reset-p="pfNl,pfNt"`,
          controlHtml: `<div class="dl-fs-grid-pair">
            ${numInputHTML({ id: "pfNl", pKey: "pfNl", val: posOk(p.pfNl) ? Math.round(+p.pfNl) : null, ph: String(nLAuto), min: 1, max: 12, isInt: true })}
            <span class="dl-fs-times">×</span>
            ${numInputHTML({ id: "pfNt", pKey: "pfNt", val: posOk(p.pfNt) ? Math.round(+p.pfNt) : null, ph: String(nTAuto), min: 1, max: 12, isInt: true })}
          </div>`,
        }),
        renderSpecField({
          label: "Pitch c/c", unit: "m", isMan: posOk(p.pfPitch), resetAttr: `data-fs-reset-p="pfPitch"`,
          controlHtml: numInputHTML({ id: "pfPitch", pKey: "pfPitch", val: posOk(p.pfPitch) ? +p.pfPitch : null, ph: `${f2(pgP.sCodeM)} (${f1(pgP.sCodeM / dp)}D)`, min: 1.5, max: 10.0 }),
        }),
        renderSpecField({
          label: "Edge Overhang", unit: "mm", isMan: posOk(p.pfOvh), resetAttr: `data-fs-reset-p="pfOvh"`,
          controlHtml: numInputHTML({ id: "pfOvh", pKey: "pfOvh", val: posOk(p.pfOvh) ? Math.round(+p.pfOvh) : null, ph: `${Math.round(pgP.ovhMinM * 1000)} (≥150)`, min: 150, max: 500, isInt: true }),
        }),
        renderSpecField({
          label: "Shaft Len", unit: "m", isMan: posOk(p.pfLen), resetAttr: `data-fs-reset-p="pfLen"`,
          controlHtml: numInputHTML({ id: "pfLen", pKey: "pfLen", val: posOk(p.pfLen) ? +p.pfLen : null, ph: f2(shaftAuto), min: 2.0, max: 60 }),
        }),
        renderSpecField({
          label: "Cap Width Ly", unit: "m", isMan: posOk(p.pfB), resetAttr: `data-fs-reset-p="pfB"`,
          controlHtml: numInputHTML({ id: "pfB_pile", pKey: "pfB", val: posOk(p.pfB) ? +p.pfB : null, ph: f2(capAlongAuto), min: 1.2, max: 40 }),
        }),
        renderSpecField({
          label: "Cap Length Lx", unit: "m", isMan: posOk(p.pfL), resetAttr: `data-fs-reset-p="pfL"`,
          controlHtml: numInputHTML({ id: "pfL_pile", pKey: "pfL", val: posOk(p.pfL) ? +p.pfL : null, ph: f2(capAcrossAuto), min: 1.2, max: 40 }),
        }),
        renderSpecField({
          label: "Pile Cap tc", unit: "m", isMan: posOk(p.pfT), resetAttr: `data-fs-reset-p="pfT"`,
          controlHtml: numInputHTML({ id: "pfT_pile", pKey: "pfT", val: posOk(p.pfT) ? +p.pfT : null, ph: f2(fP.tc), min: 0.6, max: 5.0 }),
        })
      );
      const sTxtP = `${sLAct != null ? `${f2(sLAct)}m (${f1(sLAct / dp)}D)` : "1-row"} / ${sTAct != null ? `${f2(sTAct)}m (${f1(sTAct / dp)}D)` : "1-col"}`;
      readout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip ${spBadP ? "is-fail" : "is-ok"}" title="IRC:78 min pitch ≥ ${f2(sMinReqP)} m"><span class="k">s<sub>L</sub>/s<sub>T</sub></span><span class="v">${sTxtP} ${spBadP ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${ovhBadP ? "is-fail" : "is-ok"}" title="Clear edge overhang (min 150 mm)"><span class="k">Overhang</span><span class="v">${ovhLMm}/${ovhTMm} mm ${ovhBadP ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${tcBadP ? "is-fail" : "is-ok"}" title="Cap thickness (req ≥ ${f2(tcMinReqP)} m)"><span class="k">Cap t<sub>c</sub></span><span class="v">${f2(fP.tc)} m ${tcBadP ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip"><span class="k">Cover/Embed</span><span class="v">75 / 75 mm</span></span>
        <span class="dl-kpi-chip"><span class="k">L<sub>s</sub>/L<sub>e</sub>/L<sub>tot</sub></span><span class="v">${f1(fP.Ls || 0)}/${f1(fP.Le || 0)}/${f1(fP.Ltot || 0)} m</span></span>
      </div>`;
    } else if (fP && fP.kind === "well") {
      fields.push(
        renderSpecField({
          label: "No. of Wells", isMan: posOk(p.pfNW), resetAttr: `data-fs-reset-p="pfNW"`,
          controlHtml: numInputHTML({ id: "pfNW", pKey: "pfNW", val: posOk(p.pfNW) ? Math.round(+p.pfNW) : null, ph: String(fP.nW || 1), min: 1, max: 6, isInt: true }),
        }),
        renderSpecField({
          label: "Outer Dia OD", unit: "m", isMan: posOk(p.pfD), resetAttr: `data-fs-reset-p="pfD"`,
          controlHtml: numInputHTML({ id: "pfD", pKey: "pfD", val: posOk(p.pfD) ? +p.pfD : null, ph: f2(fP.D), min: 2.5, max: 18 }),
        }),
        renderSpecField({
          label: "Depth Df", unit: "m", isMan: posOk(p.pfDf), resetAttr: `data-fs-reset-p="pfDf"`,
          controlHtml: numInputHTML({ id: "pfDf_w", pKey: "pfDf", val: posOk(p.pfDf) ? +p.pfDf : null, ph: f2(fP.Df), min: 3.0, max: 60 }),
        })
      );
      readout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip"><span class="k">Steining t</span><span class="v">${f0((fP.t || 0.7) * 1000)} mm</span></span>
        <span class="dl-kpi-chip"><span class="k">Inner d<sub>i</sub></span><span class="v">${f2(fP.di)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Well Cap</span><span class="v">${f2(fP.capB)}×${f2(fP.capL)}×${f2(fP.capT)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Curb/Plug</span><span class="v">${f1(fP.hc || 1.8)}/${f1(fP.hp || 1.5)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Grip</span><span class="v">${f1(fP.de != null ? fP.de : (fP.Df - (fP.scour || 0)))} m</span></span>
      </div>`;
    }

    const grpName = r.long ? (p.type === "susp" ? "Tower foundation" : "Pylon foundation") : "Pier foundation";
    return `<div class="dl-fs-card">
      <div class="dl-fs-card-hdr">
        <h3>C · ${r.long ? "Tower / Pylon Foundation Studio" : "Pier Foundation Studio"}</h3>
        ${autoVerdict || `<span class="dl-fs-tag is-man">${esc(FOUND_SHORT[curSel] || curSel)}</span>`}
      </div>
      <div class="dl-fs-fields-grid">${fields.join("")}</div>
      ${readout}
      ${renderFoundCheckStrip(fP, r, grpName)}
    </div>`;
  }

  function renderAbutSideTile(sideName, sl, fA, r, p, hyd) {
    const abMap = (r && r.abSupportChecks) || {};
    const rec = abMap[sideName] || null;
    const isSubm = rec && rec.submerged != null
      ? Boolean(rec.submerged)
      : Boolean(hyd.isRiver && (!sl || !sl.abut_outside_river || p.abutRiverAware === false));
    const gov = sl ? supportGovCheck(r, sl, true, sideName === "A1") : { utilPct: 0, status: "ok", label: "OK" };
    const badgeCls = gov.status === "fail" ? "is-err" : gov.status === "warn" ? "is-warn" : "is-ok";
    const badgeTxt = gov.status === "fail" ? "FAIL" : gov.status === "warn" ? "WARN" : "PASS";

    const lines = [];
    if (fA && (fA.kind === "open" || fA.kind === "raft")) {
      const st = (rec && rec.stab) || fA.stab || {};
      const fsOT = rec && numOk(rec.fsOT) ? +rec.fsOT : (numOk(st.fsOT) ? +st.fsOT : null);
      const fsSl = rec && numOk(rec.fsSlide) ? +rec.fsSlide : (numOk(st.fsSlide) ? +st.fsSlide : null);
      const qMax = rec && numOk(rec.qmax) ? +rec.qmax : (numOk(st.qmax_st) ? +st.qmax_st : fA.qmax);
      const qMin = rec && numOk(rec.qmin) ? +rec.qmin : (numOk(st.qmin_st) ? +st.qmin_st : fA.qmin);
      const allow = fA.kind === "raft" ? 1.25 * (fA.sbc || 200) : (fA.sbc || 200);
      lines.push(`FS<sub>OT</sub>: <b>${fsOT != null ? f2(fsOT) : "—"}</b> · FS<sub>Slide</sub>: <b>${fsSl != null ? f2(fsSl) : "—"}</b>`);
      lines.push(`q<sub>max</sub>/q<sub>min</sub>: <b>${f0(qMax)} / ${f0(qMin)}</b> vs ${f0(allow)} kPa`);
    } else if (fA && fA.kind === "pile") {
      const gp = (rec && rec.groupPhys) || fA.groupPhys || null;
      const pMax = rec && numOk(rec.Pmax) ? +rec.Pmax : (gp ? gp.Pmax : fA.Pmax);
      const qaEff = rec && numOk(rec.QaEff) ? +rec.QaEff : (gp ? gp.QaEff : (fA.QaEff || fA.Qa));
      const hPile = rec && numOk(rec.Hpile) ? +rec.Hpile : (gp ? gp.Hpile : null);
      const hAllow = rec && numOk(rec.Hallow) ? +rec.Hallow : (gp ? gp.Hallow : null);
      const capOk = rec && rec.capOk != null ? rec.capOk : (gp ? gp.capOk : true);
      lines.push(`P<sub>max</sub>/Q<sub>a,eff</sub>: <b>${f0(pMax)}</b> / ${f0(qaEff)} kN`);
      lines.push(`H<sub>pile</sub>: <b>${hPile != null ? f0(hPile) : "—"}</b> / ${hAllow != null ? f0(hAllow) : "—"} kN · Cap: <b>${capOk ? "OK" : "FAIL"}</b>`);
    } else if (fA && fA.kind === "well") {
      lines.push(`q<sub>max</sub>: <b>${f0(fA.qmax)}</b> / ${f0(fA.allow || 1.25 * fA.sbc)} kPa`);
      lines.push(`Lat FS: <b>${f2(fA.latFS)}</b> · Grip: <b>${f1(fA.de)} m</b>`);
    }
    if (sl) {
      lines.push(`FL: <b>${f2(sl.founding_rl_m)} m</b> (Req ≤ ${f2(sl.req_founding_rl_m)} m)`);
    }

    return `<div class="dl-fs-ab-tile ${badgeCls}">
      <div class="dl-fs-ab-tile-top">
        <b>${sideName} (${sideName === "A1" ? "Left" : "Right"})</b>
        <span class="dl-fs-mini-pill ${isSubm ? "is-water" : "is-dry"}">${isSubm ? "Submerged" : "Dry Bank"}</span>
        <span class="dl-fs-pill ${badgeCls}">${gov.utilPct}% ${badgeTxt}</span>
      </div>
      <div class="dl-fs-ab-tile-lines">${lines.map(l => `<div>${l}</div>`).join("")}</div>
    </div>`;
  }

  function renderCardDAbutFound(r, p, hyd, shp, shpDef) {
    const fA = getAbutFnd(r);
    const ab = r.ab || {};
    const sc = (r && r.siteCtx) || {};
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    const slA1 = sls[0] || null;
    const slA2 = sls.length >= 2 ? sls[sls.length - 1] : null;

    const curSel = p.foundAbut || p.found || "auto";
    const autoVerdict = curSel === "auto" && fA
      ? `<span class="dl-fs-verdict-pill">Auto chose: ${esc(resolvedKindLabel(fA))}</span>`
      : "";

    const fields = [
      renderSpecField({
        label: "Foundation Type",
        isMan: curSel !== "auto",
        resetAttr: `data-fs-reset-p-val="foundAbut:auto"`,
        controlHtml: `<select class="dl-fs-sel" data-fs-id="foundAbut" data-fs-p="foundAbut">${renderSelectOpts(FOUND_CHOICES, curSel)}</select>`,
      }),
    ];

    let readout = "";
    if (fA && (fA.kind === "open" || fA.kind === "raft")) {
      const sym = shp.footing_abut_symmetry || "asymmetric";
      const B = fA.B || 4.0;
      const ts = ab.ts || 1.0;
      const toe = sym === "symmetric" ? Math.max(0.2, (B - ts) / 2) : (fA.stab && numOk(fA.stab.toe) ? +fA.stab.toe : 0.25 * B);
      const heel = Math.max(0.2, B - toe - ts);

      fields.push(
        renderSpecField({
          label: "Width B", unit: "m", isMan: posOk(p.afB), resetAttr: `data-fs-reset-p="afB"`,
          controlHtml: numInputHTML({ id: "afB", pKey: "afB", val: posOk(p.afB) ? +p.afB : null, ph: f2(fA.B), min: 1.5, max: 60 }),
        }),
        renderSpecField({
          label: "Length L", unit: "m", isMan: posOk(p.afL), resetAttr: `data-fs-reset-p="afL"`,
          controlHtml: numInputHTML({ id: "afL", pKey: "afL", val: posOk(p.afL) ? +p.afL : null, ph: f2(fA.Lt), min: 2.0, max: 60 }),
        }),
        renderSpecField({
          label: "Thickness T", unit: "m", isMan: posOk(p.afT), resetAttr: `data-fs-reset-p="afT"`,
          controlHtml: numInputHTML({ id: "afT", pKey: "afT", val: posOk(p.afT) ? +p.afT : null, ph: f2(fA.tf), min: 0.4, max: 5.0 }),
        }),
        renderSpecField({
          label: "Depth Df", unit: "m", isMan: posOk(p.afDf), resetAttr: `data-fs-reset-p="afDf"`,
          controlHtml: numInputHTML({ id: "afDf", pKey: "afDf", val: posOk(p.afDf) ? +p.afDf : null, ph: f2(fA.Df), min: 0.5, max: 40 }),
        }),
        renderSpecField({
          label: "Footing Symmetry", isMan: sym !== (shpDef.footing_abut_symmetry || "asymmetric"), resetAttr: `data-fs-reset-shp="footing_abut_symmetry"`,
          controlHtml: `<select class="dl-fs-sel" data-fs-id="footing_abut_symmetry" data-fs-shp="footing_abut_symmetry">${renderSelectOpts([
            ["asymmetric", "Asymmetric (Toe / Heel)"], ["symmetric", "Symmetric"],
          ], sym)}</select>`,
        }),
        renderSpecField({
          label: "Footing Profile", isMan: (shp.footing_profile || "sloped") !== (shpDef.footing_profile || "sloped"), resetAttr: `data-fs-reset-shp="footing_profile"`,
          controlHtml: `<select class="dl-fs-sel" data-fs-id="footing_profile_a" data-fs-shp="footing_profile">${renderSelectOpts([
            ["sloped", "Sloped Pedestal"], ["stepped", "Stepped"], ["flat", "Flat"],
          ], shp.footing_profile || "sloped")}</select>`,
        })
      );
      readout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip"><span class="k">Toe</span><span class="v">${f2(toe)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Stem t<sub>s</sub></span><span class="v">${f2(ts)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Heel</span><span class="v">${f2(heel)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Total B</span><span class="v">${f2(B)} m</span></span>
      </div>`;
    } else if (fA && fA.kind === "pile") {
      const dp = fA.Dp || 1.0;
      const gpA = fA.groupPhys || null;
      const soilKeyA = (getSoilEff(r, p) || {}).key || p.soil || "medium";
      const ovhDefMmA = posOk(p.afOvh) ? Math.round(+p.afOvh) : Math.round(Number(shp.pile_edge_overhang_mm || 150));
      const pgA = resolvePileCodeLocal(dp, soilKeyA, ovhDefMmA, shp.pile_spacing_factor || 3.0);
      const shaftAuto = Math.max(1, +((fA.Ltot || 12) - 0.5).toFixed(2));
      const nLAuto = fA.nL || fA.ny || 2;
      const nTAuto = fA.nT || fA.nx || 3;
      const capAlongAuto = fA.Ly != null ? fA.Ly : fA.Lx;
      const capAcrossAuto = fA.Lx != null ? fA.Lx : fA.Ly;
      const sLActA = gpA && nLAuto > 1 ? gpA.sy : (nLAuto > 1 ? pgA.sCodeM : null);
      const sTActA = gpA && nTAuto > 1 ? gpA.sx : (nTAuto > 1 ? pgA.sCodeM : null);
      const ovhLMmA = gpA && numOk(gpA.ovhY) ? Math.round(gpA.ovhY * 1000) : Math.round(pgA.ovhMinM * 1000);
      const ovhTMmA = gpA && numOk(gpA.ovhX) ? Math.round(gpA.ovhX * 1000) : Math.round(pgA.ovhMinM * 1000);
      const sMinReqA = (gpA && numOk(gpA.sMinReq)) ? +gpA.sMinReq : pgA.sMinM;
      const tcMinReqA = (gpA && numOk(gpA.tcMinReq)) ? +gpA.tcMinReq : pgA.tcMinM;
      const spBadA = gpA ? gpA.spacingOk === false : false;
      const ovhBadA = gpA ? gpA.ovhOk === false : (ovhLMmA < 150 || ovhTMmA < 150);
      const tcBadA = gpA ? gpA.tcCodeOk === false : ((fA.tc || 0) < tcMinReqA - 0.005);

      fields.push(
        renderSpecField({
          label: "Total Piles N", isMan: posOk(p.afN), resetAttr: `data-fs-reset-p="afN"`,
          controlHtml: numInputHTML({ id: "afN", pKey: "afN", val: posOk(p.afN) ? Math.round(+p.afN) : null, ph: String(fA.n || 6), min: 1, max: 64, isInt: true }),
        }),
        renderSpecField({
          label: "Grid nL × nT", isMan: posOk(p.afNl) || posOk(p.afNt), resetAttr: `data-fs-reset-p="afNl,afNt"`,
          controlHtml: `<div class="dl-fs-grid-pair">
            ${numInputHTML({ id: "afNl", pKey: "afNl", val: posOk(p.afNl) ? Math.round(+p.afNl) : null, ph: String(nLAuto), min: 1, max: 12, isInt: true })}
            <span class="dl-fs-times">×</span>
            ${numInputHTML({ id: "afNt", pKey: "afNt", val: posOk(p.afNt) ? Math.round(+p.afNt) : null, ph: String(nTAuto), min: 1, max: 12, isInt: true })}
          </div>`,
        }),
        renderSpecField({
          label: "Pitch c/c", unit: "m", isMan: posOk(p.afPitch), resetAttr: `data-fs-reset-p="afPitch"`,
          controlHtml: numInputHTML({ id: "afPitch", pKey: "afPitch", val: posOk(p.afPitch) ? +p.afPitch : null, ph: `${f2(pgA.sCodeM)} (${f1(pgA.sCodeM / dp)}D)`, min: 1.5, max: 10.0 }),
        }),
        renderSpecField({
          label: "Edge Overhang", unit: "mm", isMan: posOk(p.afOvh), resetAttr: `data-fs-reset-p="afOvh"`,
          controlHtml: numInputHTML({ id: "afOvh", pKey: "afOvh", val: posOk(p.afOvh) ? Math.round(+p.afOvh) : null, ph: `${Math.round(pgA.ovhMinM * 1000)} (≥150)`, min: 150, max: 500, isInt: true }),
        }),
        renderSpecField({
          label: "Shaft Len", unit: "m", isMan: posOk(p.afLen), resetAttr: `data-fs-reset-p="afLen"`,
          controlHtml: numInputHTML({ id: "afLen", pKey: "afLen", val: posOk(p.afLen) ? +p.afLen : null, ph: f2(shaftAuto), min: 2.0, max: 60 }),
        }),
        renderSpecField({
          label: "Cap Width Ly", unit: "m", isMan: posOk(p.afB), resetAttr: `data-fs-reset-p="afB"`,
          controlHtml: numInputHTML({ id: "afB_pile", pKey: "afB", val: posOk(p.afB) ? +p.afB : null, ph: f2(capAlongAuto), min: 1.2, max: 40 }),
        }),
        renderSpecField({
          label: "Cap Length Lx", unit: "m", isMan: posOk(p.afL), resetAttr: `data-fs-reset-p="afL"`,
          controlHtml: numInputHTML({ id: "afL_pile", pKey: "afL", val: posOk(p.afL) ? +p.afL : null, ph: f2(capAcrossAuto), min: 1.2, max: 40 }),
        }),
        renderSpecField({
          label: "Pile Cap tc", unit: "m", isMan: posOk(p.afT), resetAttr: `data-fs-reset-p="afT"`,
          controlHtml: numInputHTML({ id: "afT_pile", pKey: "afT", val: posOk(p.afT) ? +p.afT : null, ph: f2(fA.tc), min: 0.6, max: 5.0 }),
        })
      );
      const sTxtA = `${sLActA != null ? `${f2(sLActA)}m (${f1(sLActA / dp)}D)` : "1-row"} / ${sTActA != null ? `${f2(sTActA)}m (${f1(sTActA / dp)}D)` : "1-col"}`;
      readout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip ${spBadA ? "is-fail" : "is-ok"}" title="IRC:78 min pitch ≥ ${f2(sMinReqA)} m"><span class="k">s<sub>L</sub>/s<sub>T</sub></span><span class="v">${sTxtA} ${spBadA ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${ovhBadA ? "is-fail" : "is-ok"}" title="Clear edge overhang (min 150 mm)"><span class="k">Overhang</span><span class="v">${ovhLMmA}/${ovhTMmA} mm ${ovhBadA ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${tcBadA ? "is-fail" : "is-ok"}" title="Cap thickness (req ≥ ${f2(tcMinReqA)} m)"><span class="k">Cap t<sub>c</sub></span><span class="v">${f2(fA.tc)} m ${tcBadA ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip"><span class="k">Cover/Embed</span><span class="v">75 / 75 mm</span></span>
        <span class="dl-kpi-chip"><span class="k">L<sub>s</sub>/L<sub>e</sub>/L<sub>tot</sub></span><span class="v">${f1(fA.Ls || 0)}/${f1(fA.Le || 0)}/${f1(fA.Ltot || 0)} m</span></span>
      </div>`;
    } else if (fA && fA.kind === "well") {
      fields.push(
        renderSpecField({
          label: "No. of Wells", isMan: posOk(p.afNW), resetAttr: `data-fs-reset-p="afNW"`,
          controlHtml: numInputHTML({ id: "afNW", pKey: "afNW", val: posOk(p.afNW) ? Math.round(+p.afNW) : null, ph: String(fA.nW || 1), min: 1, max: 6, isInt: true }),
        }),
        renderSpecField({
          label: "Outer Dia OD", unit: "m", isMan: posOk(p.afD), resetAttr: `data-fs-reset-p="afD"`,
          controlHtml: numInputHTML({ id: "afD", pKey: "afD", val: posOk(p.afD) ? +p.afD : null, ph: f2(fA.D), min: 2.5, max: 18 }),
        }),
        renderSpecField({
          label: "Depth Df", unit: "m", isMan: posOk(p.afDf), resetAttr: `data-fs-reset-p="afDf"`,
          controlHtml: numInputHTML({ id: "afDf_w", pKey: "afDf", val: posOk(p.afDf) ? +p.afDf : null, ph: f2(fA.Df), min: 3.0, max: 60 }),
        })
      );
      readout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip"><span class="k">Steining t</span><span class="v">${f0((fA.t || 0.7) * 1000)} mm</span></span>
        <span class="dl-kpi-chip"><span class="k">Inner d<sub>i</sub></span><span class="v">${f2(fA.di)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Well Cap</span><span class="v">${f2(fA.capB)}×${f2(fA.capL)}×${f2(fA.capT)} m</span></span>
      </div>`;
    }

    // Always include A1 / A2 Founding RL & Cap Top RL quick editors cleanly synced to Zone 2
    fields.push(
      renderSpecField({
        label: "A1/A2 Found. RL", unit: "m", isMan: numOk(p.afRlL) || numOk(p.afRlR), resetAttr: `data-fs-reset-p="afRlL,afRlR"`,
        controlHtml: `<div class="dl-fs-split-ctl">
          ${numInputHTML({ id: "afRlL_card", pKey: "afRlL", val: numOk(p.afRlL) ? +p.afRlL : null, ph: slA1 ? "A1: " + f2(slA1.founding_rl_m) : "A1 RL", signed: true })}
          ${numInputHTML({ id: "afRlR_card", pKey: "afRlR", val: numOk(p.afRlR) ? +p.afRlR : null, ph: slA2 ? "A2: " + f2(slA2.founding_rl_m) : "A2 RL", signed: true })}
        </div>`,
      }),
      renderSpecField({
        label: "A1/A2 Cap RL", unit: "m", isMan: numOk(p.afCapRlL) || numOk(p.afCapRlR), resetAttr: `data-fs-reset-p="afCapRlL,afCapRlR"`,
        controlHtml: `<div class="dl-fs-split-ctl">
          ${numInputHTML({ id: "afCapRlL_card", pKey: "afCapRlL", val: numOk(p.afCapRlL) ? +p.afCapRlL : null, ph: slA1 && numOk(slA1.cap_top_rl_m) ? "A1: " + f2(slA1.cap_top_rl_m) : "A1 Cap", signed: true })}
          ${numInputHTML({ id: "afCapRlR_card", pKey: "afCapRlR", val: numOk(p.afCapRlR) ? +p.afCapRlR : null, ph: slA2 && numOk(slA2.cap_top_rl_m) ? "A2: " + f2(slA2.cap_top_rl_m) : "A2 Cap", signed: true })}
        </div>`,
      })
    );

    const sideTiles = `<div class="dl-fs-ab-tiles">
      ${renderAbutSideTile("A1", slA1, fA, r, p, hyd)}
      ${renderAbutSideTile("A2", slA2, fA, r, p, hyd)}
    </div>`;

    const abChecks = (r.checks || []).filter(c => c.group === "Abutment");

    return `<div class="dl-fs-card">
      <div class="dl-fs-card-hdr">
        <h3>D · Abutment Foundation Studio (A1 &amp; A2)</h3>
        ${autoVerdict || `<span class="dl-fs-tag is-man">${esc(FOUND_SHORT[curSel] || curSel)}</span>`}
      </div>
      <div class="dl-fs-fields-grid">${fields.join("")}</div>
      ${readout}
      ${sideTiles}
      ${renderCheckDetails(abChecks, "Show Abutment IRC:78 / IS:6403 / IS:2911 Derivations")}
    </div>`;
  }

  /* ==================== ZONE 3B (K-251): SEPARATE INDIVIDUAL STUDIO PER ABUTMENT (A1/A2) & PER PIER (P1..Pn) ==================== */
  function _hasAnySupOverride(p, supName, isA) {
    if (!p) return false;
    if (isA) {
      const ov = (p.abutOverrides && p.abutOverrides[supName]) || {};
      if (Object.keys(ov).length > 0) return true;
      if (supName === "A1" && (numOk(p.afRlL) || numOk(p.afCapRlL) || (p.abutPosL && p.abutPosL !== "auto"))) return true;
      if (supName === "A2" && (numOk(p.afRlR) || numOk(p.afCapRlR) || (p.abutPosR && p.abutPosR !== "auto"))) return true;
      return false;
    }
    const ov = (p.pierOverrides && p.pierOverrides[supName]) || {};
    if (Object.keys(ov).length > 0) return true;
    if (p.pierDepths && p.pierDepths[supName]) return true;
    if (p.pierCapTops && p.pierCapTops[supName]) return true;
    return false;
  }

  function renderSingleAbutmentStudio(sideName, r, p, hyd, shp, shpDef) {
    const isA1 = sideName === "A1";
    const otherSide = isA1 ? "A2" : "A1";
    const sc = (r && r.siteCtx) || {};
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    const sl = isA1 ? (sls[0] || null) : (sls.length >= 2 ? sls[sls.length - 1] : (sls[0] || null));
    const abObj = (isA1 ? r.abL : r.abR) || r.ab || {};
    const fSide = (abObj && abObj.f) || getAbutFnd(r);
    const ov = (p.abutOverrides && p.abutOverrides[sideName]) || {};
    const hasOv = _hasAnySupOverride(p, sideName, true);
    const gov = sl ? supportGovCheck(r, sl, true, isA1) : { utilPct: 0, status: "ok", label: "OK" };
    const govCls = gov.status === "fail" ? "is-err" : gov.status === "warn" ? "is-warn" : "is-ok";
    const govTxt = gov.status === "fail" ? "FAIL" : gov.status === "warn" ? "WARN" : "PASS";
    const abMap = (r && r.abSupportChecks) || {};
    const rec = abMap[sideName] || null;
    const stab = (rec && rec.stab) || (fSide && (fSide.stab || fSide.abStab)) || null;
    const soil = getSoilEff(r, p);
    const soilKey = (soil && soil.key) || p.soil || "medium";

    const spAdj = (r.spanDetails && r.spanDetails.length)
      ? (isA1 ? r.spanDetails[0] : r.spanDetails[r.spanDetails.length - 1])
      : null;
    const adjSpanTxt = spAdj
      ? `Span ${isA1 ? 1 : r.spanDetails.length}: ${f1(spAdj.len)} m (${shortSpanType(spAdj.type)})`
      : `End Span`;
    const isOutRiv = Boolean(hyd.isRiver && sl && sl.abut_outside_river);
    const posPill = hyd.isRiver
      ? `<span class="dl-fs-mini-pill ${isOutRiv ? "is-dry" : "is-water"}">${isOutRiv ? "Outside River (Dry Bank)" : "Inside River (Submerged)"}</span>`
      : `<span class="dl-fs-mini-pill is-dry">Dry Bank</span>`;

    // Effective abutment type & stem thickness for THIS exact side
    const effAbutType = String(ov.abutType || abObj.abutType || p.abutType || "wall").toLowerCase();
    const isTypeOv = Boolean(ov.abutType);
    const curAbTOv = posOk(ov.abT) ? +ov.abT : null;
    const pedBrgH = numOk(p.midasPedBrgH) ? +p.midasPedBrgH : 0.55;
    const glM = sl && numOk(sl.gl_m) ? +sl.gl_m : hyd.deepestBed;
    const frlM = sl && numOk(sl.frl_m) ? +sl.frl_m : hyd.frl;
    const soffitM = sl && numOk(sl.soffit_m) ? +sl.soffit_m : +(frlM - 1.7).toFixed(3);
    const seatM = sl && numOk(sl.brg_seat_rl_m) ? +sl.brg_seat_rl_m : +(soffitM - pedBrgH).toFixed(3);
    const fndRlM = sl && numOk(sl.founding_rl_m) ? +sl.founding_rl_m : +(glM - ((fSide && fSide.Df) || 2.5)).toFixed(3);
    const effDfM = sl && numOk(sl.eff_df_m) ? +sl.eff_df_m : +(glM - fndRlM).toFixed(2);
    const capT = fSide ? (fSide.kind === "pile" ? (fSide.tc || 1.5) : fSide.kind === "well" ? (fSide.capT || 1.5) : (fSide.tf || 1.2)) : 1.2;
    const sideCapRlIn = isA1 ? p.afCapRlL : p.afCapRlR;
    const sideFndRlIn = isA1 ? p.afRlL : p.afRlR;
    const capTopM = sl && numOk(sl.cap_top_rl_m)
      ? +sl.cap_top_rl_m
      : (numOk(sideCapRlIn) ? +sideCapRlIn : (fSide && (fSide.kind === "open" || fSide.kind === "raft") ? +(fndRlM + capT).toFixed(3) : +(glM - (hyd.isRiver && !isOutRiv ? 0 : 0.5)).toFixed(3)));
    const stemH = sl && numOk(sl.abut_stem_h_m) ? +sl.abut_stem_h_m : +Math.max(1.2, seatM - capTopM).toFixed(2);
    const dSpanSide = (spAdj && numOk(spAdj.Dsup || spAdj.D)) ? +(spAdj.Dsup || spAdj.D) : ((r.S && (r.S.Dsup || r.S.D)) || 1.6);
    const dirtH = +(dSpanSide + 0.6).toFixed(2);

    // LEFT CARD: Substructure Studio for THIS Abutment
    const subFields = [
      renderSpecField({
        label: "Abutment Type",
        isMan: isTypeOv,
        resetAttr: isTypeOv ? `data-fs-reset-sup-key="${sideName}:abutType"` : "",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="sup-${sideName}-abutType" data-fs-sup-ov="${sideName}:abutType">${renderSelectOpts([
          ["inherit", `Inherit Global (${p.abutType || "wall"})`],
          ["wall", "Cantilever / Solid Wall"],
          ["counterfort", "Counterfort"],
          ["spill", "Spill-Through (Open)"],
        ], isTypeOv ? ov.abutType : "inherit")}</select>`,
      }),
      renderSpecField({
        label: "Stem Thickness",
        unit: "m",
        isMan: curAbTOv != null,
        resetAttr: curAbTOv != null ? `data-fs-reset-sup-key="${sideName}:abT"` : "",
        controlHtml: numInputHTML({ id: `sup-${sideName}-abT`, supOv: `${sideName}:abT`, val: curAbTOv, ph: f2(abObj.ts || 1.1), min: 0.4, max: 3.0 }),
      }),
    ];
    if (hyd.isRiver && p.abutRiverAware !== false) {
      const posKey = isA1 ? "abutPosL" : "abutPosR";
      const posVal = String(p[posKey] || "auto").toLowerCase();
      subFields.push(renderSpecField({
        label: "River Position",
        isMan: posVal !== "auto",
        resetAttr: posVal !== "auto" ? `data-fs-reset-p-val="${posKey}:auto"` : "",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="sup-${sideName}-${posKey}" data-fs-p="${posKey}">${renderSelectOpts([
          ["auto", "Auto (Survey GL vs HFL)"],
          ["inside", "Inside River"],
          ["outside", "Outside River (Dry Bank)"],
        ], posVal)}</select>`,
      }));
    }

    const fsOT = rec && numOk(rec.fsOT) ? +rec.fsOT : (stab && numOk(stab.fsOT) ? +stab.fsOT : null);
    const fsSl = rec && numOk(rec.fsSlide) ? +rec.fsSlide : (stab && numOk(stab.fsSlide) ? +stab.fsSlide : null);
    const qMaxS = rec && numOk(rec.qmax) ? +rec.qmax : (fSide && numOk(fSide.qmax) ? +fSide.qmax : null);
    const qMinS = rec && numOk(rec.qmin) ? +rec.qmin : (fSide && numOk(fSide.qmin) ? +fSide.qmin : null);
    const kaVal = stab && numOk(stab.Ka) ? +stab.Ka : Math.pow(Math.tan((45 - (soil.phi || 30) / 2) * Math.PI / 180), 2);
    const kaeVal = stab && stab.seis && numOk(stab.seis.Kae) ? +stab.seis.Kae : null;
    const eOverB = stab && numOk(stab.e) && fSide && (fSide.B || fSide.Ly) ? Math.abs(stab.e) / (fSide.B || fSide.Ly) : null;

    const subCardHtml = `<div class="dl-fs-sup-col">
      <div class="dl-fs-sup-col-hdr">
        <h4>Substructure · ${sideName} (${isA1 ? "Left" : "Right"} Abutment)</h4>
        <span class="dl-fs-tag ${isTypeOv || curAbTOv != null ? "is-man" : "is-auto"}">${esc(effAbutType)} · ts ${f2(abObj.ts || 1.1)}m</span>
      </div>
      <div class="dl-fs-fields-grid">${subFields.join("")}</div>
      <div class="dl-fs-readout">
        <div class="dl-fs-ro-grid">
          <div><span>FRL / Soffit</span><b>${f2(frlM)} / ${f2(soffitM)} m</b></div>
          <div><span>Seat / Cap Top</span><b>${f2(seatM)} / ${f2(capTopM)} m</b></div>
          <div><span>Stem H / Dirt Wall</span><b>${f2(stemH)} m / 0.40×${f2(dirtH)} m</b></div>
          <div><span>GL / Scour MSL</span><b>${f2(glM)} m / ${sl && sl.scour_rl_m != null ? f2(sl.scour_rl_m) + " m" : "Dry"}</b></div>
          <div><span>FS<sub>OT</sub> / FS<sub>Slide</sub></span><b>${fsOT != null ? f2(fsOT) : "—"} / ${fsSl != null ? f2(fsSl) : "—"}</b></div>
          <div><span>K<sub>a</sub> / K<sub>ae</sub> · e/B</span><b>${f3(kaVal)} / ${kaeVal != null ? f3(kaeVal) : "—"}</b>${eOverB != null ? ` <small>(${f3(eOverB)})</small>` : ""}</div>
        </div>
        ${qMaxS != null ? `<div class="dl-fs-ro-bar"><b>Base Bearing (${sideName}):</b> q<sub>max</sub> = <b>${f0(qMaxS)} kPa</b> · q<sub>min</sub> = <b>${f0(qMinS)} kPa</b> · Req FL ≤ <b>${sl && numOk(sl.req_founding_rl_m) ? f2(sl.req_founding_rl_m) + " m" : "—"}</b></div>` : ""}
      </div>
    </div>`;

    // RIGHT CARD: Foundation Studio for THIS Abutment
    const isFndTypeOv = Boolean(ov.foundAbut);
    const fndFields = [
      renderSpecField({
        label: "Foundation Type",
        isMan: isFndTypeOv,
        resetAttr: isFndTypeOv ? `data-fs-reset-sup-key="${sideName}:foundAbut"` : "",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="sup-${sideName}-foundAbut" data-fs-sup-ov="${sideName}:foundAbut">${renderSelectOpts(
          [["inherit", `Inherit Global (${FOUND_SHORT[p.foundAbut || p.found || "auto"] || "Auto"} → ${resolvedKindLabel(fSide)})`]].concat(FOUND_CHOICES),
          isFndTypeOv ? ov.foundAbut : "inherit"
        )}</select>`,
      }),
      renderSpecField({
        label: "Founding RL",
        unit: "m",
        isMan: numOk(sideFndRlIn),
        resetAttr: numOk(sideFndRlIn) ? `data-fs-reset-fnd="${sideName}"` : "",
        controlHtml: `<input type="text" inputmode="decimal" class="dl-fs-inp${numOk(sideFndRlIn) ? " has-val" : ""}" data-fs-id="sup-fndRl-${sideName}" data-fs-fnd-rl="${sideName}" data-fs-signed="1" value="${numOk(sideFndRlIn) ? f2(sideFndRlIn) : ""}" placeholder="${f2(fndRlM)}">`,
      }),
      renderSpecField({
        label: "Cap Top RL",
        unit: "m",
        isMan: numOk(sideCapRlIn),
        resetAttr: numOk(sideCapRlIn) ? `data-fs-reset-cap="${sideName}"` : "",
        controlHtml: `<input type="text" inputmode="decimal" class="dl-fs-inp${numOk(sideCapRlIn) ? " has-val" : ""}" data-fs-id="sup-capRl-${sideName}" data-fs-cap-rl="${sideName}" data-fs-signed="1" value="${numOk(sideCapRlIn) ? f2(sideCapRlIn) : ""}" placeholder="${f2(capTopM)}">`,
      }),
      renderSpecField({
        label: "Depth Df",
        unit: "m",
        isMan: posOk(ov.afDf) || numOk(sideFndRlIn),
        resetAttr: posOk(ov.afDf) ? `data-fs-reset-sup-key="${sideName}:afDf"` : (numOk(sideFndRlIn) ? `data-fs-reset-fnd="${sideName}"` : ""),
        controlHtml: `<input type="text" inputmode="decimal" class="dl-fs-inp${posOk(ov.afDf) ? " has-val" : ""}" data-fs-id="sup-fndDf-${sideName}" data-fs-fnd-df="${sideName}" data-fs-gl="${glM}" value="${posOk(ov.afDf) ? f2(ov.afDf) : ""}" placeholder="${f2(effDfM)}">`,
      }),
    ];

    let fndReadout = "";
    if (fSide && (fSide.kind === "open" || fSide.kind === "raft")) {
      const sym = shp.footing_abut_symmetry || "asymmetric";
      const B = fSide.B || 4.0, ts = abObj.ts || 1.0;
      const toe = sym === "symmetric" ? Math.max(0.2, (B - ts) / 2) : (fSide.stab && numOk(fSide.stab.toe) ? +fSide.stab.toe : 0.25 * B);
      const heel = Math.max(0.2, B - toe - ts);
      fndFields.push(
        renderSpecField({ label: "Width B", unit: "m", isMan: posOk(ov.afB), resetAttr: posOk(ov.afB) ? `data-fs-reset-sup-key="${sideName}:afB"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afB`, supOv: `${sideName}:afB`, val: posOk(ov.afB) ? +ov.afB : null, ph: f2(fSide.B), min: 1.5, max: 60 }) }),
        renderSpecField({ label: "Length L", unit: "m", isMan: posOk(ov.afL), resetAttr: posOk(ov.afL) ? `data-fs-reset-sup-key="${sideName}:afL"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afL`, supOv: `${sideName}:afL`, val: posOk(ov.afL) ? +ov.afL : null, ph: f2(fSide.Lt), min: 2.0, max: 60 }) }),
        renderSpecField({ label: "Thickness T", unit: "m", isMan: posOk(ov.afT), resetAttr: posOk(ov.afT) ? `data-fs-reset-sup-key="${sideName}:afT"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afT`, supOv: `${sideName}:afT`, val: posOk(ov.afT) ? +ov.afT : null, ph: f2(fSide.tf), min: 0.4, max: 5.0 }) })
      );
      fndReadout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip"><span class="k">Toe</span><span class="v">${f2(toe)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Stem t<sub>s</sub></span><span class="v">${f2(ts)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Heel</span><span class="v">${f2(heel)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Total B</span><span class="v">${f2(B)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Safe SBC</span><span class="v">${f0(soil.sbc)} kPa</span></span>
      </div>`;
    } else if (fSide && fSide.kind === "pile") {
      const dp = fSide.Dp || 1.0;
      const gp = fSide.groupPhys || null;
      const ovhDefMm = posOk(ov.afOvh) ? Math.round(+ov.afOvh) : (posOk(p.afOvh) ? Math.round(+p.afOvh) : Math.round(Number(shp.pile_edge_overhang_mm || 150)));
      const pg = resolvePileCodeLocal(dp, soilKey, ovhDefMm, shp.pile_spacing_factor || 3.0);
      const shaftAuto = Math.max(1, +((fSide.Ltot || 12) - 0.5).toFixed(2));
      const nLAuto = fSide.nL || fSide.ny || 2, nTAuto = fSide.nT || fSide.nx || 3;
      const capAlongAuto = fSide.Ly != null ? fSide.Ly : fSide.Lx;
      const capAcrossAuto = fSide.Lx != null ? fSide.Lx : fSide.Ly;
      const sLAct = gp && nLAuto > 1 ? gp.sy : (nLAuto > 1 ? pg.sCodeM : null);
      const sTAct = gp && nTAuto > 1 ? gp.sx : (nTAuto > 1 ? pg.sCodeM : null);
      const ovhLMm = gp && numOk(gp.ovhY) ? Math.round(gp.ovhY * 1000) : Math.round(pg.ovhMinM * 1000);
      const ovhTMm = gp && numOk(gp.ovhX) ? Math.round(gp.ovhX * 1000) : Math.round(pg.ovhMinM * 1000);
      const sMinReq = (gp && numOk(gp.sMinReq)) ? +gp.sMinReq : pg.sMinM;
      const tcMinReq = (gp && numOk(gp.tcMinReq)) ? +gp.tcMinReq : pg.tcMinM;
      const spBad = gp ? gp.spacingOk === false : false;
      const ovhBad = gp ? gp.ovhOk === false : (ovhLMm < 150 || ovhTMm < 150);
      const tcBad = gp ? gp.tcCodeOk === false : ((fSide.tc || 0) < tcMinReq - 0.005);
      fndFields.push(
        renderSpecField({ label: "Total Piles N", isMan: posOk(ov.afN), resetAttr: posOk(ov.afN) ? `data-fs-reset-sup-key="${sideName}:afN"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afN`, supOv: `${sideName}:afN`, val: posOk(ov.afN) ? Math.round(+ov.afN) : null, ph: String(fSide.n || 6), min: 1, max: 64, isInt: true }) }),
        renderSpecField({
          label: "Grid nL × nT", isMan: posOk(ov.afNl) || posOk(ov.afNt), resetAttr: (posOk(ov.afNl) || posOk(ov.afNt)) ? `data-fs-reset-sup-key="${sideName}:afNl,afNt"` : "",
          controlHtml: `<div class="dl-fs-grid-pair">${numInputHTML({ id: `sup-${sideName}-afNl`, supOv: `${sideName}:afNl`, val: posOk(ov.afNl) ? Math.round(+ov.afNl) : null, ph: String(nLAuto), min: 1, max: 12, isInt: true })}<span class="dl-fs-times">×</span>${numInputHTML({ id: `sup-${sideName}-afNt`, supOv: `${sideName}:afNt`, val: posOk(ov.afNt) ? Math.round(+ov.afNt) : null, ph: String(nTAuto), min: 1, max: 12, isInt: true })}</div>`,
        }),
        renderSpecField({ label: "Pitch c/c", unit: "m", isMan: posOk(ov.afPitch), resetAttr: posOk(ov.afPitch) ? `data-fs-reset-sup-key="${sideName}:afPitch"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afPitch`, supOv: `${sideName}:afPitch`, val: posOk(ov.afPitch) ? +ov.afPitch : null, ph: `${f2(pg.sCodeM)} (${f1(pg.sCodeM / dp)}D)`, min: 1.5, max: 10.0 }) }),
        renderSpecField({ label: "Edge Overhang", unit: "mm", isMan: posOk(ov.afOvh), resetAttr: posOk(ov.afOvh) ? `data-fs-reset-sup-key="${sideName}:afOvh"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afOvh`, supOv: `${sideName}:afOvh`, val: posOk(ov.afOvh) ? Math.round(+ov.afOvh) : null, ph: `${Math.round(pg.ovhMinM * 1000)} (≥150)`, min: 150, max: 500, isInt: true }) }),
        renderSpecField({ label: "Shaft Len", unit: "m", isMan: posOk(ov.afLen), resetAttr: posOk(ov.afLen) ? `data-fs-reset-sup-key="${sideName}:afLen"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afLen`, supOv: `${sideName}:afLen`, val: posOk(ov.afLen) ? +ov.afLen : null, ph: f2(shaftAuto), min: 2.0, max: 60 }) }),
        renderSpecField({ label: "Cap Ly × Lx", unit: "m", isMan: posOk(ov.afB) || posOk(ov.afL), resetAttr: (posOk(ov.afB) || posOk(ov.afL)) ? `data-fs-reset-sup-key="${sideName}:afB,afL"` : "", controlHtml: `<div class="dl-fs-grid-pair">${numInputHTML({ id: `sup-${sideName}-afB`, supOv: `${sideName}:afB`, val: posOk(ov.afB) ? +ov.afB : null, ph: f2(capAlongAuto), min: 1.2, max: 40 })}<span class="dl-fs-times">×</span>${numInputHTML({ id: `sup-${sideName}-afL`, supOv: `${sideName}:afL`, val: posOk(ov.afL) ? +ov.afL : null, ph: f2(capAcrossAuto), min: 1.2, max: 40 })}</div>` }),
        renderSpecField({ label: "Pile Cap tc", unit: "m", isMan: posOk(ov.afT), resetAttr: posOk(ov.afT) ? `data-fs-reset-sup-key="${sideName}:afT"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afT`, supOv: `${sideName}:afT`, val: posOk(ov.afT) ? +ov.afT : null, ph: f2(fSide.tc), min: 0.6, max: 5.0 }) })
      );
      const sTxt = `${sLAct != null ? `${f2(sLAct)}m (${f1(sLAct / dp)}D)` : "1-row"} / ${sTAct != null ? `${f2(sTAct)}m (${f1(sTAct / dp)}D)` : "1-col"}`;
      fndReadout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip ${spBad ? "is-fail" : "is-ok"}" title="IRC:78 min pitch ≥ ${f2(sMinReq)} m"><span class="k">s<sub>L</sub>/s<sub>T</sub></span><span class="v">${sTxt} ${spBad ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${ovhBad ? "is-fail" : "is-ok"}" title="Clear edge overhang (min 150 mm)"><span class="k">Overhang</span><span class="v">${ovhLMm}/${ovhTMm} mm ${ovhBad ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${tcBad ? "is-fail" : "is-ok"}" title="Cap thickness (req ≥ ${f2(tcMinReq)} m)"><span class="k">Cap t<sub>c</sub></span><span class="v">${f2(fSide.tc)} m ${tcBad ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip"><span class="k">Found. RL</span><span class="v">${f2(fndRlM)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">D<sub>f</sub></span><span class="v">${f2(effDfM)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">L<sub>s</sub>/L<sub>e</sub>/L<sub>tot</sub></span><span class="v">${f1(fSide.Ls || 0)}/${f1(fSide.Le || 0)}/${f1(fSide.Ltot || 0)} m</span></span>
      </div>`;
    } else if (fSide && fSide.kind === "well") {
      fndFields.push(
        renderSpecField({ label: "No. of Wells", isMan: posOk(ov.afNW), resetAttr: posOk(ov.afNW) ? `data-fs-reset-sup-key="${sideName}:afNW"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afNW`, supOv: `${sideName}:afNW`, val: posOk(ov.afNW) ? Math.round(+ov.afNW) : null, ph: String(fSide.nW || 1), min: 1, max: 6, isInt: true }) }),
        renderSpecField({ label: "Outer Dia OD", unit: "m", isMan: posOk(ov.afD), resetAttr: posOk(ov.afD) ? `data-fs-reset-sup-key="${sideName}:afD"` : "", controlHtml: numInputHTML({ id: `sup-${sideName}-afD`, supOv: `${sideName}:afD`, val: posOk(ov.afD) ? +ov.afD : null, ph: f2(fSide.D), min: 2.5, max: 18 }) })
      );
      fndReadout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip"><span class="k">Steining t</span><span class="v">${f0((fSide.t || 0.7) * 1000)} mm</span></span>
        <span class="dl-kpi-chip"><span class="k">Inner d<sub>i</sub></span><span class="v">${f2(fSide.di)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Well Cap</span><span class="v">${f2(fSide.capB)}×${f2(fSide.capL)}×${f2(fSide.capT)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Grip</span><span class="v">${f1(fSide.de != null ? fSide.de : (fSide.Df - (fSide.scour || 0)))} m</span></span>
      </div>`;
    }

    const svgFn = typeof window.foundSVG === "function" ? window.foundSVG : null;
    const svgHtml = (svgFn && fSide)
      ? `<div class="dl-fs-sup-svg"><div class="dl-fs-diag-hdr"><b>${sideName} Foundation Plan &amp; Elevation</b><span>${esc(resolvedKindLabel(fSide))} · FL ${f2(fndRlM)} m · Df ${f2(effDfM)} m</span></div><div class="dl-fs-svg-box">${svgFn(fSide, { name: sideName, isAbut: true, abutType: effAbutType, abTs: abObj.ts || 1.1, sl, ov })}</div></div>`
      : "";

    const fndCardHtml = `<div class="dl-fs-sup-col">
      <div class="dl-fs-sup-col-hdr">
        <h4>Foundation · ${sideName} (${esc(resolvedKindLabel(fSide))})</h4>
        <span class="dl-fs-tag ${isFndTypeOv ? "is-man" : "is-auto"}">${isFndTypeOv ? "CUSTOM" : "AUTO / GLOBAL"}</span>
      </div>
      <div class="dl-fs-fields-grid">${fndFields.join("")}</div>
      ${fndReadout}
      ${renderFoundCheckStrip(fSide, r, "Abutment")}
      ${svgHtml}
    </div>`;

    return `<section class="dl-fs-sup-studio${hasOv ? " has-sup-ov" : ""}" data-fs-studio-card="${sideName}" id="dl-fs-sup-${sideName}">
      <div class="dl-fs-sup-studio-hdr">
        <div class="dl-fs-sup-studio-title">
          <span class="dl-fs-sup-badge is-abut">${sideName}</span>
          <div>
            <h3>${sideName} · ${isA1 ? "Left" : "Right"} Abutment Studio ${hasOv ? `<span class="dl-fs-tag is-man">MAN OVERRIDE</span>` : `<span class="dl-fs-tag is-auto">INHERITS GLOBAL</span>`}</h3>
            <div class="dl-fs-sup-meta">
              <span>Ch ${sl ? f1(sl.chainage_m) : "0.0"} m</span> · <span>${esc(adjSpanTxt)}</span> · ${posPill}
            </div>
          </div>
        </div>
        <div class="dl-fs-sup-studio-acts">
          <span class="dl-fs-pill ${govCls}" title="${esc(gov.label)}">${gov.utilPct}% ${govTxt}</span>
          <button type="button" class="dl-fs-btn" data-fs-sync-abut="${sideName}" title="Copy ${sideName} substructure &amp; foundation overrides to ${otherSide}">⇄ Copy ${sideName} → ${otherSide}</button>
          <button type="button" class="dl-fs-btn is-subtle" data-fs-reset-sup="${sideName}" title="Reset ${sideName} back to Global defaults"${hasOv ? "" : " disabled"}>↺ Reset to Global</button>
        </div>
      </div>
      <div class="dl-fs-sup-body">
        ${subCardHtml}
        ${fndCardHtml}
      </div>
    </section>`;
  }

  function renderSinglePierStudio(pierIdx, r, p, hyd, shp, shpDef, nPiersTotal) {
    const pName = "P" + (pierIdx + 1);
    const sc = (r && r.siteCtx) || {};
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    const sl = sls[pierIdx + 1] || null;
    const pierObj = (Array.isArray(r.piers) && r.piers[pierIdx]) || r.pier || {};
    const b = (pierObj && pierObj.best) || {};
    const fPier = (pierObj && pierObj.fnd) || getPierFnd(r);
    const ov = (p.pierOverrides && p.pierOverrides[pName]) || {};
    const hasOv = _hasAnySupOverride(p, pName, false);
    const gov = sl ? supportGovCheck(r, sl, false, false) : { utilPct: 0, status: "ok", label: "OK" };
    const govCls = gov.status === "fail" ? "is-err" : gov.status === "warn" ? "is-warn" : "is-ok";
    const govTxt = gov.status === "fail" ? "FAIL" : gov.status === "warn" ? "WARN" : "PASS";
    const soil = getSoilEff(r, p);
    const soilKey = (soil && soil.key) || p.soil || "medium";

    const spL = (r.spanDetails && r.spanDetails[pierIdx]) || null;
    const spR = (r.spanDetails && r.spanDetails[pierIdx + 1]) || null;
    const spanPairTxt = (spL && spR)
      ? `Spans: ${f1(spL.len)}m (${shortSpanType(spL.type)}) | ${f1(spR.len)}m (${shortSpanType(spR.type)})`
      : `Intermediate Pier`;
    const isTrans = Boolean(sl && (sl.is_transition_pier || (sl.cap_step_m || 0) > 0.01));
    const transPill = isTrans
      ? `<span class="dl-fs-step-badge ${sl.is_stepped_cap ? "is-step" : "is-ped"}">${sl.is_stepped_cap ? `🪜 Stepped Cap +${f2(sl.cap_step_m)}m` : `Tall Ped +${f2(sl.delta_seat_m)}m`}</span>`
      : "";
    const posPill = sl
      ? `<span class="dl-fs-mini-pill ${sl.in_water ? "is-water" : "is-dry"}">${sl.in_water ? "In Channel" : "Dry Bank"}</span>`
      : "";

    const effPierType = String(ov.pier || pierObj.ptype || p.pier || "multi").toLowerCase();
    const isPTypeOv = Boolean(ov.pier);
    const curDOv = posOk(ov.pierD) ? +ov.pierD : null;
    const curColsOv = posOk(ov.pierCols) ? Math.round(+ov.pierCols) : null;
    const curSeatOv = ov.seatMode || "";

    const glM = sl && numOk(sl.gl_m) ? +sl.gl_m : hyd.deepestBed;
    const frlM = sl && numOk(sl.frl_m) ? +sl.frl_m : hyd.frl;
    const sofL = sl && numOk(sl.soffit_left_m) ? +sl.soffit_left_m : (sl && numOk(sl.soffit_m) ? +sl.soffit_m : frlM - 1.7);
    const sofR = sl && numOk(sl.soffit_right_m) ? +sl.soffit_right_m : sofL;
    const seatL = sl && numOk(sl.z_cap_top_left_m) ? +sl.z_cap_top_left_m : (sl && numOk(sl.brg_seat_rl_m) ? +sl.brg_seat_rl_m : sofL - 0.55);
    const seatR = sl && numOk(sl.z_cap_top_right_m) ? +sl.z_cap_top_right_m : seatL;
    const fndRlM = sl && numOk(sl.founding_rl_m) ? +sl.founding_rl_m : +(glM - ((fPier && fPier.Df) || 4.0)).toFixed(3);
    const effDfM = sl && numOk(sl.eff_df_m) ? +sl.eff_df_m : +(glM - fndRlM).toFixed(2);
    const capTopM = sl && numOk(sl.cap_top_rl_m) ? +sl.cap_top_rl_m : glM;
    const shaftH = sl && numOk(sl.pier_shaft_h_m) ? +sl.pier_shaft_h_m : (b.hcol || 5.0);

    const pDepthOv = (p.pierDepths && p.pierDepths[pName]) || null;
    const pCapOv = (p.pierCapTops && p.pierCapTops[pName]) || null;
    const isFndRlMan = Boolean((pDepthOv && numOk(pDepthOv.rl)) || (p.pierDepthMode === "uniform" && numOk(p.pfRl)));
    const isCapRlMan = Boolean((pCapOv && numOk(pCapOv.capRl)) || (p.pierCapTopMode === "uniform" && numOk(p.pfCapRl)));

    // P-M util & water current for THIS pier
    let pmUtilPct = null;
    if (b.found) {
      const rs = [];
      if (b.found.r1 > 0 && b.cM1 >= 0) rs.push(b.cM1 / b.found.r1);
      if (b.found.r2 > 0 && b.cM2 >= 0) rs.push(b.cM2 / b.found.r2);
      if (b.found.r3 > 0 && b.cM3 >= 0) rs.push(b.cM3 / b.found.r3);
      if (b.found.r3 > 0 && b.cM4 >= 0) rs.push(b.cM4 / b.found.r3);
      if (rs.length) pmUtilPct = Math.round(Math.max(...rs) * 100);
    }
    const wcObj = (pierObj && pierObj.waterCurrent) || {};
    const vMean = numOk(wcObj.vMean) ? +wcObj.vMean : (hyd.isRiver ? hyd.vEff : 0);
    const vMax = numOk(wcObj.vMax) ? +wcObj.vMax : +(Math.SQRT2 * vMean).toFixed(2);
    const kWc = numOk(wcObj.Kw) ? +wcObj.Kw : (pierObj.isCirc ? 0.66 : 1.5);
    const pMaxW = numOk(wcObj.pMaxKpa) ? +wcObj.pMaxKpa : 0;
    const fWc = numOk(wcObj.FwcKn) ? +wcObj.FwcKn : 0;

    // LEFT CARD: Substructure Studio for THIS Pier
    const subFields = [
      renderSpecField({
        label: "Pier Type",
        isMan: isPTypeOv,
        resetAttr: isPTypeOv ? `data-fs-reset-sup-key="${pName}:pier"` : "",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="sup-${pName}-pier" data-fs-sup-ov="${pName}:pier">${renderSelectOpts([
          ["inherit", `Inherit Global (${p.pier || "multi"})`],
          ["multi", "Multi-Column Circular"],
          ["single", "Single Circular Column"],
          ["hammer", "Hammerhead Pier"],
          ["wall", "Solid Wall Pier"],
        ], isPTypeOv ? ov.pier : "inherit")}</select>`,
      }),
      renderSpecField({
        label: effPierType === "wall" ? "Wall Thickness" : "Col Dia / Width",
        unit: "m",
        isMan: curDOv != null,
        resetAttr: curDOv != null ? `data-fs-reset-sup-key="${pName}:pierD"` : "",
        controlHtml: numInputHTML({ id: `sup-${pName}-pierD`, supOv: `${pName}:pierD`, val: curDOv, ph: b.d ? f2(b.d) : "1.20", min: 0.5, max: 4.0 }),
      }),
    ];
    if (effPierType === "multi") {
      const autoCols = pierObj.nCol || 2;
      subFields.push(renderSpecField({
        label: "No. of Columns",
        isMan: curColsOv != null,
        resetAttr: curColsOv != null ? `data-fs-reset-sup-key="${pName}:pierCols"` : "",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="sup-${pName}-pierCols" data-fs-sup-ov="${pName}:pierCols" data-fs-num-or-null="1">${renderSelectOpts(
          [["", `Inherit / Auto (${autoCols})`], ["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"], ["5", "5"], ["6", "6"]],
          curColsOv != null ? String(curColsOv) : ""
        )}</select>`,
      }));
    }
    subFields.push(renderSpecField({
      label: "Seat Mode",
      isMan: Boolean(curSeatOv),
      resetAttr: curSeatOv ? `data-fs-reset-sup-key="${pName}:seatMode"` : "",
      controlHtml: `<select class="dl-fs-sel" data-fs-id="sup-${pName}-seatMode" data-fs-sup-ov="${pName}:seatMode">${renderSelectOpts([
        ["inherit", `Inherit Global (${shp.pier_cap_seat_mode || "auto"})`],
        ["auto", "Auto (Stepped > Threshold)"],
        ["stepped_cap", "Always Stepped Cap"],
        ["tall_pedestal", "Tall Pedestal"],
      ], curSeatOv || "inherit")}</select>`,
    }));

    const subCardHtml = `<div class="dl-fs-sup-col">
      <div class="dl-fs-sup-col-hdr">
        <h4>Substructure · ${pName} (${esc(effPierType)})</h4>
        <span class="dl-fs-tag ${isPTypeOv || curDOv != null || curColsOv != null ? "is-man" : "is-auto"}">${pierObj.isCirc ? `${pierObj.nCol || 1}×Ø${f2(b.d)}m` : `t=${f2(b.d)}m · Lw=${f2(pierObj.Lw)}m`}</span>
      </div>
      <div class="dl-fs-fields-grid">${subFields.join("")}</div>
      <div class="dl-fs-readout">
        <div class="dl-fs-ro-grid">
          <div><span>Pier Cap (W×D×L)</span><b>${f2(b.bc)} × ${f2(pierObj.capD)} × ${f2(b.Lcap)} m</b></div>
          <div><span>Shaft H / Cap Top</span><b>${f2(shaftH)} m / RL ${f2(capTopM)} m</b></div>
          <div><span>Seat L / R</span><b>${f2(seatL)} / ${f2(seatR)} m</b></div>
          <div><span>GL / Scour MSL</span><b>${f2(glM)} m / ${sl && sl.scour_rl_m != null ? f2(sl.scour_rl_m) + " m" : "Dry"}</b></div>
          <div><span>P-M Util (${pName})</span><b>${pmUtilPct != null ? pmUtilPct + " %" : "—"}</b></div>
          <div><span>Steel ρ</span><b>${b.found && b.found.rho != null ? (b.found.rho * 100).toFixed(2) + " %" : "—"}</b>${b.fit && b.fit.text ? ` <small>(${esc(b.fit.text)})</small>` : ""}</div>
        </div>
        <div class="dl-fs-ro-bar ${hyd.isRiver ? "is-river" : ""}">
          ${hyd.isRiver
            ? `<b>Water Current (IRC:6 Cl. 210):</b> V<sub>mean</sub>=${f2(vMean)} (V<sub>max</sub>=${f2(vMax)} m/s) · K=${f2(kWc)} · p<sub>max</sub>=${f2(pMaxW)} kPa · F<sub>wc</sub>=<b>${f0(fWc)} kN</b>`
            : `<b>Water Current:</b> Dry Crossing (F<sub>wc</sub> = 0 kN)`}
        </div>
      </div>
    </div>`;

    // RIGHT CARD: Foundation Studio for THIS Pier
    const isFndTypeOv = Boolean(ov.foundPier);
    const fndFields = [
      renderSpecField({
        label: "Foundation Type",
        isMan: isFndTypeOv,
        resetAttr: isFndTypeOv ? `data-fs-reset-sup-key="${pName}:foundPier"` : "",
        controlHtml: `<select class="dl-fs-sel" data-fs-id="sup-${pName}-foundPier" data-fs-sup-ov="${pName}:foundPier">${renderSelectOpts(
          [["inherit", `Inherit Global (${FOUND_SHORT[p.foundPier || p.found || "auto"] || "Auto"} → ${resolvedKindLabel(fPier)})`]].concat(FOUND_CHOICES),
          isFndTypeOv ? ov.foundPier : "inherit"
        )}</select>`,
      }),
      renderSpecField({
        label: "Founding RL",
        unit: "m",
        isMan: isFndRlMan,
        resetAttr: isFndRlMan ? `data-fs-reset-fnd="${pName}"` : "",
        controlHtml: `<input type="text" inputmode="decimal" class="dl-fs-inp${isFndRlMan ? " has-val" : ""}" data-fs-id="sup-fndRl-${pName}" data-fs-fnd-rl="${pName}" data-fs-signed="1" value="${isFndRlMan ? f2(fndRlM) : ""}" placeholder="${f2(fndRlM)}">`,
      }),
      renderSpecField({
        label: "Cap Top RL",
        unit: "m",
        isMan: isCapRlMan,
        resetAttr: isCapRlMan ? `data-fs-reset-cap="${pName}"` : "",
        controlHtml: `<input type="text" inputmode="decimal" class="dl-fs-inp${isCapRlMan ? " has-val" : ""}" data-fs-id="sup-capRl-${pName}" data-fs-cap-rl="${pName}" data-fs-signed="1" value="${isCapRlMan ? f2(capTopM) : ""}" placeholder="${f2(capTopM)}">`,
      }),
      renderSpecField({
        label: "Depth Df",
        unit: "m",
        isMan: posOk(ov.pfDf) || Boolean(pDepthOv && posOk(pDepthOv.df)),
        resetAttr: posOk(ov.pfDf) ? `data-fs-reset-sup-key="${pName}:pfDf"` : (pDepthOv ? `data-fs-reset-fnd="${pName}"` : ""),
        controlHtml: `<input type="text" inputmode="decimal" class="dl-fs-inp${(posOk(ov.pfDf) || (pDepthOv && posOk(pDepthOv.df))) ? " has-val" : ""}" data-fs-id="sup-fndDf-${pName}" data-fs-fnd-df="${pName}" data-fs-gl="${glM}" value="${posOk(ov.pfDf) ? f2(ov.pfDf) : ((pDepthOv && posOk(pDepthOv.df)) ? f2(pDepthOv.df) : "")}" placeholder="${f2(effDfM)}">`,
      }),
    ];

    let fndReadout = "";
    if (fPier && (fPier.kind === "open" || fPier.kind === "raft")) {
      fndFields.push(
        renderSpecField({ label: "Width B", unit: "m", isMan: posOk(ov.pfB), resetAttr: posOk(ov.pfB) ? `data-fs-reset-sup-key="${pName}:pfB"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfB`, supOv: `${pName}:pfB`, val: posOk(ov.pfB) ? +ov.pfB : null, ph: f2(fPier.B), min: 1.0, max: 60 }) }),
        renderSpecField({ label: "Length L", unit: "m", isMan: posOk(ov.pfL), resetAttr: posOk(ov.pfL) ? `data-fs-reset-sup-key="${pName}:pfL"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfL`, supOv: `${pName}:pfL`, val: posOk(ov.pfL) ? +ov.pfL : null, ph: f2(fPier.Lt), min: 1.0, max: 60 }) }),
        renderSpecField({ label: "Thickness T", unit: "m", isMan: posOk(ov.pfT), resetAttr: posOk(ov.pfT) ? `data-fs-reset-sup-key="${pName}:pfT"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfT`, supOv: `${pName}:pfT`, val: posOk(ov.pfT) ? +ov.pfT : null, ph: f2(fPier.tf), min: 0.4, max: 5.0 }) })
      );
      fndReadout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip"><span class="k">Found. RL</span><span class="v">${f2(fndRlM)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">D<sub>f</sub></span><span class="v">${f2(effDfM)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Safe SBC</span><span class="v">${f0(soil.sbc)} kPa</span></span>
      </div>`;
    } else if (fPier && fPier.kind === "pile") {
      const dp = fPier.Dp || 1.2;
      const gp = fPier.groupPhys || null;
      const ovhDefMm = posOk(ov.pfOvh) ? Math.round(+ov.pfOvh) : (posOk(p.pfOvh) ? Math.round(+p.pfOvh) : Math.round(Number(shp.pile_edge_overhang_mm || 150)));
      const pg = resolvePileCodeLocal(dp, soilKey, ovhDefMm, shp.pile_spacing_factor || 3.0);
      const shaftAuto = Math.max(1, +((fPier.Ltot || 12) - 0.5).toFixed(2));
      const nLAuto = fPier.nL || fPier.ny || 2, nTAuto = fPier.nT || fPier.nx || 3;
      const capAlongAuto = fPier.Ly != null ? fPier.Ly : fPier.Lx;
      const capAcrossAuto = fPier.Lx != null ? fPier.Lx : fPier.Ly;
      const sLAct = gp && nLAuto > 1 ? gp.sy : (nLAuto > 1 ? pg.sCodeM : null);
      const sTAct = gp && nTAuto > 1 ? gp.sx : (nTAuto > 1 ? pg.sCodeM : null);
      const ovhLMm = gp && numOk(gp.ovhY) ? Math.round(gp.ovhY * 1000) : Math.round(pg.ovhMinM * 1000);
      const ovhTMm = gp && numOk(gp.ovhX) ? Math.round(gp.ovhX * 1000) : Math.round(pg.ovhMinM * 1000);
      const sMinReq = (gp && numOk(gp.sMinReq)) ? +gp.sMinReq : pg.sMinM;
      const tcMinReq = (gp && numOk(gp.tcMinReq)) ? +gp.tcMinReq : pg.tcMinM;
      const spBad = gp ? gp.spacingOk === false : false;
      const ovhBad = gp ? gp.ovhOk === false : (ovhLMm < 150 || ovhTMm < 150);
      const tcBad = gp ? gp.tcCodeOk === false : ((fPier.tc || 0) < tcMinReq - 0.005);
      fndFields.push(
        renderSpecField({ label: "Total Piles N", isMan: posOk(ov.pfN), resetAttr: posOk(ov.pfN) ? `data-fs-reset-sup-key="${pName}:pfN"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfN`, supOv: `${pName}:pfN`, val: posOk(ov.pfN) ? Math.round(+ov.pfN) : null, ph: String(fPier.n || 6), min: 1, max: 64, isInt: true }) }),
        renderSpecField({
          label: "Grid nL × nT", isMan: posOk(ov.pfNl) || posOk(ov.pfNt), resetAttr: (posOk(ov.pfNl) || posOk(ov.pfNt)) ? `data-fs-reset-sup-key="${pName}:pfNl,pfNt"` : "",
          controlHtml: `<div class="dl-fs-grid-pair">${numInputHTML({ id: `sup-${pName}-pfNl`, supOv: `${pName}:pfNl`, val: posOk(ov.pfNl) ? Math.round(+ov.pfNl) : null, ph: String(nLAuto), min: 1, max: 12, isInt: true })}<span class="dl-fs-times">×</span>${numInputHTML({ id: `sup-${pName}-pfNt`, supOv: `${pName}:pfNt`, val: posOk(ov.pfNt) ? Math.round(+ov.pfNt) : null, ph: String(nTAuto), min: 1, max: 12, isInt: true })}</div>`,
        }),
        renderSpecField({ label: "Pitch c/c", unit: "m", isMan: posOk(ov.pfPitch), resetAttr: posOk(ov.pfPitch) ? `data-fs-reset-sup-key="${pName}:pfPitch"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfPitch`, supOv: `${pName}:pfPitch`, val: posOk(ov.pfPitch) ? +ov.pfPitch : null, ph: `${f2(pg.sCodeM)} (${f1(pg.sCodeM / dp)}D)`, min: 1.5, max: 10.0 }) }),
        renderSpecField({ label: "Edge Overhang", unit: "mm", isMan: posOk(ov.pfOvh), resetAttr: posOk(ov.pfOvh) ? `data-fs-reset-sup-key="${pName}:pfOvh"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfOvh`, supOv: `${pName}:pfOvh`, val: posOk(ov.pfOvh) ? Math.round(+ov.pfOvh) : null, ph: `${Math.round(pg.ovhMinM * 1000)} (≥150)`, min: 150, max: 500, isInt: true }) }),
        renderSpecField({ label: "Shaft Len", unit: "m", isMan: posOk(ov.pfLen), resetAttr: posOk(ov.pfLen) ? `data-fs-reset-sup-key="${pName}:pfLen"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfLen`, supOv: `${pName}:pfLen`, val: posOk(ov.pfLen) ? +ov.pfLen : null, ph: f2(shaftAuto), min: 2.0, max: 60 }) }),
        renderSpecField({ label: "Cap Ly × Lx", unit: "m", isMan: posOk(ov.pfB) || posOk(ov.pfL), resetAttr: (posOk(ov.pfB) || posOk(ov.pfL)) ? `data-fs-reset-sup-key="${pName}:pfB,pfL"` : "", controlHtml: `<div class="dl-fs-grid-pair">${numInputHTML({ id: `sup-${pName}-pfB`, supOv: `${pName}:pfB`, val: posOk(ov.pfB) ? +ov.pfB : null, ph: f2(capAlongAuto), min: 1.2, max: 40 })}<span class="dl-fs-times">×</span>${numInputHTML({ id: `sup-${pName}-pfL`, supOv: `${pName}:pfL`, val: posOk(ov.pfL) ? +ov.pfL : null, ph: f2(capAcrossAuto), min: 1.2, max: 40 })}</div>` }),
        renderSpecField({ label: "Pile Cap tc", unit: "m", isMan: posOk(ov.pfT), resetAttr: posOk(ov.pfT) ? `data-fs-reset-sup-key="${pName}:pfT"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfT`, supOv: `${pName}:pfT`, val: posOk(ov.pfT) ? +ov.pfT : null, ph: f2(fPier.tc), min: 0.6, max: 5.0 }) })
      );
      const sTxt = `${sLAct != null ? `${f2(sLAct)}m (${f1(sLAct / dp)}D)` : "1-row"} / ${sTAct != null ? `${f2(sTAct)}m (${f1(sTAct / dp)}D)` : "1-col"}`;
      fndReadout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip ${spBad ? "is-fail" : "is-ok"}" title="IRC:78 min pitch ≥ ${f2(sMinReq)} m"><span class="k">s<sub>L</sub>/s<sub>T</sub></span><span class="v">${sTxt} ${spBad ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${ovhBad ? "is-fail" : "is-ok"}" title="Clear edge overhang (min 150 mm)"><span class="k">Overhang</span><span class="v">${ovhLMm}/${ovhTMm} mm ${ovhBad ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip ${tcBad ? "is-fail" : "is-ok"}" title="Cap thickness (req ≥ ${f2(tcMinReq)} m)"><span class="k">Cap t<sub>c</sub></span><span class="v">${f2(fPier.tc)} m ${tcBad ? "⚠" : "✓"}</span></span>
        <span class="dl-kpi-chip"><span class="k">Found. RL</span><span class="v">${f2(fndRlM)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">D<sub>f</sub></span><span class="v">${f2(effDfM)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">L<sub>s</sub>/L<sub>e</sub>/L<sub>tot</sub></span><span class="v">${f1(fPier.Ls || 0)}/${f1(fPier.Le || 0)}/${f1(fPier.Ltot || 0)} m</span></span>
      </div>`;
    } else if (fPier && fPier.kind === "well") {
      fndFields.push(
        renderSpecField({ label: "No. of Wells", isMan: posOk(ov.pfNW), resetAttr: posOk(ov.pfNW) ? `data-fs-reset-sup-key="${pName}:pfNW"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfNW`, supOv: `${pName}:pfNW`, val: posOk(ov.pfNW) ? Math.round(+ov.pfNW) : null, ph: String(fPier.nW || 1), min: 1, max: 6, isInt: true }) }),
        renderSpecField({ label: "Outer Dia OD", unit: "m", isMan: posOk(ov.pfD), resetAttr: posOk(ov.pfD) ? `data-fs-reset-sup-key="${pName}:pfD"` : "", controlHtml: numInputHTML({ id: `sup-${pName}-pfD`, supOv: `${pName}:pfD`, val: posOk(ov.pfD) ? +ov.pfD : null, ph: f2(fPier.D), min: 2.5, max: 18 }) })
      );
      fndReadout = `<div class="dl-kpi-strip dl-fs-ro-code">
        <span class="dl-kpi-chip"><span class="k">Steining t</span><span class="v">${f0((fPier.t || 0.7) * 1000)} mm</span></span>
        <span class="dl-kpi-chip"><span class="k">Inner d<sub>i</sub></span><span class="v">${f2(fPier.di)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Well Cap</span><span class="v">${f2(fPier.capB)}×${f2(fPier.capL)}×${f2(fPier.capT)} m</span></span>
        <span class="dl-kpi-chip"><span class="k">Grip</span><span class="v">${f1(fPier.de != null ? fPier.de : (fPier.Df - (fPier.scour || 0)))} m</span></span>
      </div>`;
    }

    const svgFn = typeof window.foundSVG === "function" ? window.foundSVG : null;
    const svgHtml = (svgFn && fPier)
      ? `<div class="dl-fs-sup-svg"><div class="dl-fs-diag-hdr"><b>${pName} Foundation Plan &amp; Elevation</b><span>${esc(resolvedKindLabel(fPier))} · FL ${f2(fndRlM)} m · Df ${f2(effDfM)} m</span></div><div class="dl-fs-svg-box">${svgFn(fPier, { name: pName, isAbut: false, pierObj, sl, ov })}</div></div>`
      : "";

    const fndCardHtml = `<div class="dl-fs-sup-col">
      <div class="dl-fs-sup-col-hdr">
        <h4>Foundation · ${pName} (${esc(resolvedKindLabel(fPier))})</h4>
        <span class="dl-fs-tag ${isFndTypeOv ? "is-man" : "is-auto"}">${isFndTypeOv ? "CUSTOM" : "AUTO / GLOBAL"}</span>
      </div>
      <div class="dl-fs-fields-grid">${fndFields.join("")}</div>
      ${fndReadout}
      ${renderFoundCheckStrip(fPier, r, "Pier foundation")}
      ${svgHtml}
    </div>`;

    return `<section class="dl-fs-sup-studio${hasOv ? " has-sup-ov" : ""}" data-fs-studio-card="${pName}" id="dl-fs-sup-${pName}">
      <div class="dl-fs-sup-studio-hdr">
        <div class="dl-fs-sup-studio-title">
          <span class="dl-fs-sup-badge is-pier">${pName}</span>
          <div>
            <h3>${pName} · Pier ${pierIdx + 1} Studio ${hasOv ? `<span class="dl-fs-tag is-man">MAN OVERRIDE</span>` : `<span class="dl-fs-tag is-auto">INHERITS GLOBAL</span>`}</h3>
            <div class="dl-fs-sup-meta">
              <span>Ch ${sl ? f1(sl.chainage_m) : "—"} m</span> · <span>${esc(spanPairTxt)}</span> ${transPill} ${posPill}
            </div>
          </div>
        </div>
        <div class="dl-fs-sup-studio-acts">
          <span class="dl-fs-pill ${govCls}" title="${esc(gov.label)}">${gov.utilPct}% ${govTxt}</span>
          ${nPiersTotal > 1 ? `<button type="button" class="dl-fs-btn" data-fs-copy-pier="${pName}" title="Copy ${pName} substructure &amp; foundation overrides to all piers P1..P${nPiersTotal}">📋 Copy to All Piers</button>` : ""}
          <button type="button" class="dl-fs-btn is-subtle" data-fs-reset-sup="${pName}" title="Reset ${pName} back to Global defaults"${hasOv ? "" : " disabled"}>↺ Reset to Global</button>
        </div>
      </div>
      <div class="dl-fs-sup-body">
        ${subCardHtml}
        ${fndCardHtml}
      </div>
    </section>`;
  }

  function renderZone3SupportStudios(r, p, hyd, shp, shpDef, hasPiers) {
    // Long-span bridges (cable-stayed / extradosed / suspension / arch) keep native 4-card tower/abutment studio
    if (r.long) {
      return `<div class="dl-fs-grid2">
        ${renderCardAPierSub(r, p, hyd, shp, shpDef, hasPiers)}
        ${renderCardBAbutSub(r, p, hyd, shp, shpDef)}
        ${renderCardCPierFound(r, p, shp, shpDef, hasPiers)}
        ${renderCardDAbutFound(r, p, hyd, shp, shpDef)}
      </div>`;
    }

    const sc = (r && r.siteCtx) || {};
    const sls = Array.isArray(sc.supportLevels) ? sc.supportLevels : [];
    const nPiers = hasPiers ? (Array.isArray(r.piers) ? r.piers.length : Math.max(0, sls.length - 2)) : 0;

    // Build ordered support list: A1, P1, P2, ..., Pn, A2
    const supOrder = [{ name: "A1", label: "A1 · Left Abutment", isA: true, isA1: true, sl: sls[0] || null }];
    for (let k = 0; k < nPiers; k++) {
      supOrder.push({ name: "P" + (k + 1), label: `P${k + 1} · Pier ${k + 1}`, isA: false, pierIdx: k, sl: sls[k + 1] || null });
    }
    supOrder.push({ name: "A2", label: "A2 · Right Abutment", isA: true, isA1: false, sl: sls.length >= 2 ? sls[sls.length - 1] : null });

    const validNames = new Set(supOrder.map(s => s.name));
    if (_activeStudioSupport !== "ALL" && !validNames.has(_activeStudioSupport)) {
      _activeStudioSupport = "ALL";
    }

    const tabsHtml = supOrder.map(item => {
      const gov = item.sl ? supportGovCheck(r, item.sl, item.isA, item.isA1) : { status: "ok", utilPct: 0 };
      const dotCls = gov.status === "fail" ? "is-err" : gov.status === "warn" ? "is-warn" : "is-ok";
      const hasOv = _hasAnySupOverride(p, item.name, item.isA);
      const isAct = _activeStudioSupport === item.name;
      return `<button type="button" class="dl-fs-sup-tab${isAct ? " is-active" : ""}${hasOv ? " has-ov" : ""}" data-fs-sup-tab="${item.name}">
        <span class="dl-fs-dot ${dotCls}"></span>
        <span>${esc(item.label)}</span>
        ${hasOv ? `<span class="dl-fs-mini-man">MAN</span>` : ""}
      </button>`;
    }).join("") + `<button type="button" class="dl-fs-sup-tab is-all${_activeStudioSupport === "ALL" ? " is-active" : ""}" data-fs-sup-tab="ALL">⊞ Show All Studios (${supOrder.length})</button>`;

    const studiosHtml = supOrder
      .filter(item => _activeStudioSupport === "ALL" || _activeStudioSupport === item.name)
      .map(item => item.isA
        ? renderSingleAbutmentStudio(item.name, r, p, hyd, shp, shpDef)
        : renderSinglePierStudio(item.pierIdx, r, p, hyd, shp, shpDef, nPiers))
      .join("");

    const globalDrawerHtml = `<details class="dl-fs-global-drawer" data-fs-global-drawer="1"${_globalDrawerOpen ? " open" : ""}>
      <summary>⚙ Global Defaults (Wing Walls, Materials &amp; Soil)</summary>
      <div class="dl-fs-grid2" style="margin-top:10px">
        ${renderCardAPierSub(r, p, hyd, shp, shpDef, hasPiers)}
        ${renderCardBAbutSub(r, p, hyd, shp, shpDef)}
        ${renderCardCPierFound(r, p, shp, shpDef, hasPiers)}
        ${renderCardDAbutFound(r, p, hyd, shp, shpDef)}
      </div>
    </details>`;

    return `<div class="dl-fs-sup-studio-wrap" id="dl-fs-sup-studio-wrap">
      <div class="dl-fs-sup-tabs" role="tablist" aria-label="Individual Support Studios">
        ${tabsHtml}
      </div>
      <div class="dl-fs-sup-stack">
        ${studiosHtml}
      </div>
      ${globalDrawerHtml}
    </div>`;
  }

  /* ==================== ZONE 4: 2D DIAGRAMS (LONG-SPAN), BOREHOLE & 7-OPTION COMPARISON ==================== */
  function renderZone4(r, p, hasPiers) {
    const fP = getPierFnd(r);
    const fA = getAbutFnd(r);
    const svgFn = typeof window.foundSVG === "function" ? window.foundSVG : null;

    // Normal bridges already render a dedicated 2D Plan & Elevation SVG inside EVERY individual support studio (A1, P1..Pn, A2).
    // Keep Zone 4 diagrams for long-span tower/pylon bridges where Zone 3 uses the 4-card tower studio.
    let diagHtml = "";
    if (r.long && svgFn && (fP || fA)) {
      const cards = [];
      if (hasPiers && fP) {
        const sub = fP.kind === "pile"
          ? `${fP.n} × Ø${f0((fP.Dp || 1.2) * 1000)} mm · Cap ${f2(fP.Lx)}×${f2(fP.Ly)}×${f2(fP.tc)} m`
          : fP.kind === "well"
            ? `${fP.nW} × Ø${f1(fP.D)} m · Df ${f1(fP.Df)} m`
            : `${f2(fP.B)} × ${f2(fP.Lt)} × ${f2(fP.tf)} m · Df ${f1(fP.Df)} m`;
        cards.push(`<div class="dl-fs-diag-card">
          <div class="dl-fs-diag-hdr"><b>Tower / Pylon Foundation — Plan &amp; Elevation</b><span>${esc(sub)}</span></div>
          <div class="dl-fs-svg-box">${svgFn(fP)}</div>
        </div>`);
      }
      if (fA) {
        const sub = fA.kind === "pile"
          ? `${fA.n} × Ø${f0((fA.Dp || 1.0) * 1000)} mm · Cap ${f2(fA.Lx)}×${f2(fA.Ly)}×${f2(fA.tc)} m`
          : fA.kind === "well"
            ? `${fA.nW} × Ø${f1(fA.D)} m · Df ${f1(fA.Df)} m`
            : `${f2(fA.B)} × ${f2(fA.Lt)} × ${f2(fA.tf)} m · Df ${f1(fA.Df)} m`;
        cards.push(`<div class="dl-fs-diag-card">
          <div class="dl-fs-diag-hdr"><b>Abutment Foundation — Plan &amp; Elevation</b><span>${esc(sub)}</span></div>
          <div class="dl-fs-svg-box">${svgFn(fA)}</div>
        </div>`);
      }
      diagHtml = `<div class="dl-fs-diag-grid${cards.length === 1 ? " is-single" : ""}">${cards.join("")}</div>`;
    }

    let bhHtml = "";
    if (r.soilEff && r.soilEff.fromBorehole) {
      const se = r.soilEff;
      bhHtml = `<div class="dl-fs-bh-strip">
        <div class="dl-fs-bh-top">
          <b>Borehole Strata (${se.layersCount} layers)</b>
          <span class="dl-fs-pill ${se.liqRisk ? "is-warn" : "is-ok"}">${se.liqRisk ? "⚠ Liquefaction Alert" : "✓ No Liquefaction"}</span>
        </div>
        <div class="dl-kpi-strip" style="margin-top:6px">
          <span class="dl-kpi-chip"><span class="k">Safe SBC</span><span class="v">${f0(se.sbc)} kPa</span></span>
          <span class="dl-kpi-chip"><span class="k">Avg SPT N</span><span class="v">${se.avgN ?? "n/a"}</span></span>
          <span class="dl-kpi-chip"><span class="k">GWT</span><span class="v">${se.gwtDepth != null ? f1(se.gwtDepth) + " m" : "n/a"}</span></span>
          <span class="dl-kpi-chip"><span class="k">Rock</span><span class="v">${se.rockDepth != null ? f1(se.rockDepth) + " m" : "none"}</span></span>
          <span class="dl-kpi-chip"><span class="k">Soil Class</span><span class="v">${esc(se.seisClass)}</span></span>
        </div>
      </div>`;
    }

    const optsHtml = typeof window.foundOptsHTML === "function" ? window.foundOptsHTML(r) : "";
    return `${diagHtml}${bhHtml}<div id="foundopts" class="dl-fs-opts-wrap">${optsHtml}</div>`;
  }

  /* ==================== MASTER RENDERER ==================== */
  function renderStudioHTML(r) {
    if (!r) return _prevFoundHTML ? _prevFoundHTML(r) : "";
    const p = getP(r);
    const hyd = resolveHydraulics(r, p);
    const hasPiers = hasPiersFor(p, r);

    // Graceful degradation for Box Culvert: show Guardrail Bar + native Box Base Slab summary
    if (p.type === "boxb") {
      const fallback = _prevFoundHTML ? _prevFoundHTML(r) : "";
      return `<div id="dl-found-studio" class="dl-fs-wrap dl-fs-boxb">
        ${renderZone1(r, p, hyd, false)}
        ${fallback}
      </div>`;
    }

    const shp = getShapes();
    const shpDef = getShapeDefaults();

    return `<div id="dl-found-studio" class="dl-fs-wrap">
      ${renderZone1(r, p, hyd, hasPiers)}
      ${renderScourBreakdownCard(r, p, hyd, hasPiers)}
      ${renderZone2(r, p, hyd, hasPiers)}
      ${renderZone3SupportStudios(r, p, hyd, shp, shpDef, hasPiers)}
      ${renderZone4(r, p, hasPiers)}
    </div>`;
  }

  /* ==================== ATOMIC TWO-WAY SYNC & MUTATIONS ==================== */
  let _inShapeSync = false;

  function commitPipeline(focusId) {
    try {
      if (typeof fixState !== "undefined" && fixState) fixState.key = "";
      if (typeof foundState !== "undefined" && foundState) foundState.key = "";
      if (typeof rangeOnly !== "undefined") rangeOnly = false;
      if (typeof keepBody !== "undefined") keepBody = false;
      if (typeof window.calc === "function") window.calc();
      if (typeof window.renderInputs === "function") window.renderInputs();
      if (typeof window.renderBody === "function") window.renderBody();
      if (window.DL_BRIDGE && typeof window.DL_BRIDGE.updateJourneyBar === "function") {
        window.DL_BRIDGE.updateJourneyBar();
      }
    } catch (err) {
      console.error("[DL_FOUND_STUDIO commit]", err);
    }
    if (focusId) {
      try {
        const escId = (typeof CSS !== "undefined" && CSS.escape) ? CSS.escape(focusId) : focusId.replace(/["\\]/g, "\\$&");
        const el = document.querySelector(`#dl-found-studio [data-fs-id="${escId}"]`);
        if (el && typeof el.focus === "function") {
          el.focus({ preventScroll: true });
          if (el.tagName === "INPUT" && el.type === "text" && typeof el.select === "function") {
            el.select();
          }
        }
      } catch (_) {}
    }
  }

  function applyShapePatch(patch, focusId) {
    if (!window.DLComponentShapes || typeof window.DLComponentShapes.set !== "function") return;
    _inShapeSync = true;
    try {
      const maybeProm = window.DLComponentShapes.set(patch);
      const after = () => {
        _inShapeSync = false;
        if (typeof tab !== "undefined" && tab === "found" && typeof window.renderBody === "function") {
          window.renderBody();
          if (focusId) {
            try {
              const escId = (typeof CSS !== "undefined" && CSS.escape) ? CSS.escape(focusId) : focusId.replace(/["\\]/g, "\\$&");
              const el = document.querySelector(`#dl-found-studio [data-fs-id="${escId}"]`);
              if (el && typeof el.focus === "function") el.focus({ preventScroll: true });
            } catch (_) {}
          }
        }
      };
      if (maybeProm && typeof maybeProm.then === "function") {
        maybeProm.then(after, after);
      } else {
        after();
      }
    } catch (err) {
      _inShapeSync = false;
      console.error("[DL_FOUND_STUDIO shape set]", err);
    }
  }

  function applyPMutation(k, val, opts) {
    if (typeof P === "undefined" || !P) return;
    const o = opts || {};

    // Special foundation type switches
    if (k === "foundPier") {
      PIER_SIZE_KEYS.forEach(sk => { P[sk] = null; });
      P.pfRl = null;
      P.pierDepths = {};
      P.pierDepthMode = "auto";
      P.foundPier = val;
      P.found = val;
      return;
    }
    if (k === "foundAbut") {
      ABUT_SIZE_KEYS.forEach(sk => { P[sk] = null; });
      P.afRlL = null;
      P.afRlR = null;
      P.abutDepthMode = "auto";
      P.foundAbut = val;
      return;
    }

    // Pier Cap Top Mode & Uniform Mutual Exclusion
    if (k === "pierCapTopMode") {
      P.pierCapTopMode = val;
      if (val === "auto") {
        P.pfShaftH = null; P.pfCapBelow = null; P.pfCapRl = null; P.pierCapTops = {};
      } else if (val === "uniform") {
        P.pierCapTops = {};
      }
      return;
    }
    if (k === "pfShaftH" || k === "pfCapBelow" || k === "pfCapRl") {
      P[k] = val;
      if (numOk(val)) {
        ["pfShaftH", "pfCapBelow", "pfCapRl"].forEach(ok => { if (ok !== k) P[ok] = null; });
        P.pierCapTops = {};
        P.pierCapTopMode = "uniform";
        P._auto = false;
      } else if (!numOk(P.pfShaftH) && !numOk(P.pfCapBelow) && !numOk(P.pfCapRl) && !(P.pierCapTops && Object.keys(P.pierCapTops).length)) {
        P.pierCapTopMode = "auto";
      }
      return;
    }

    // Pier Depth Mode & Mutual Exclusion
    if (k === "pierDepthMode") {
      P.pierDepthMode = val;
      if (val === "auto") {
        P.pfRl = null; P.pfDf = null; P.pfLen = null; P.pierDepths = {};
      } else if (val === "uniform") {
        P.pierDepths = {};
      }
      return;
    }
    if (k === "pfRl") {
      P.pfRl = val;
      if (numOk(val)) {
        P.pfDf = null; P.pfLen = null; P.pierDepths = {};
        P.pierDepthMode = "uniform"; P._auto = false;
      } else if (!posOk(P.pfDf) && !posOk(P.pfLen) && !(P.pierDepths && Object.keys(P.pierDepths).length)) {
        P.pierDepthMode = "auto";
      }
      return;
    }
    if (k === "pfDf") {
      P.pfDf = val;
      if (posOk(val)) {
        P.pfRl = null; P.pfLen = null; P.pierDepths = {};
        P.pierDepthMode = "uniform"; P._auto = false;
      } else if (!numOk(P.pfRl) && !posOk(P.pfLen) && !(P.pierDepths && Object.keys(P.pierDepths).length)) {
        P.pierDepthMode = "auto";
      }
      return;
    }
    if (k === "pfLen") {
      P.pfLen = val;
      if (posOk(val)) {
        P.pfRl = null; P.pfDf = null; P.pierDepths = {};
        P.pierDepthMode = "uniform"; P._auto = false;
      } else if (!numOk(P.pfRl) && !posOk(P.pfDf) && !(P.pierDepths && Object.keys(P.pierDepths).length)) {
        P.pierDepthMode = "auto";
      }
      return;
    }

    // Abutment Depth Mode & Mutual Exclusion
    if (k === "abutDepthMode") {
      P.abutDepthMode = val;
      if (val === "auto") {
        P.afDf = null; P.afLen = null; P.afRlL = null; P.afRlR = null;
      } else if (val === "uniform") {
        P.afRlL = null; P.afRlR = null;
      }
      return;
    }
    if (k === "afRlL" || k === "afRlR") {
      P[k] = val;
      if (numOk(val)) {
        P.afDf = null; P.afLen = null;
        P.abutDepthMode = "individual"; P._auto = false;
      } else if (!numOk(P.afRlL) && !numOk(P.afRlR) && !posOk(P.afDf) && !posOk(P.afLen)) {
        P.abutDepthMode = "auto";
      }
      return;
    }
    if (k === "afDf") {
      P.afDf = val;
      if (posOk(val)) {
        P.afRlL = null; P.afRlR = null; P.afLen = null;
        P.abutDepthMode = "uniform"; P._auto = false;
      } else if (!numOk(P.afRlL) && !numOk(P.afRlR) && !posOk(P.afLen)) {
        P.abutDepthMode = "auto";
      }
      return;
    }
    if (k === "afLen") {
      P.afLen = val;
      if (posOk(val)) {
        P.afRlL = null; P.afRlR = null; P.afDf = null;
        P.abutDepthMode = "uniform"; P._auto = false;
      } else if (!numOk(P.afRlL) && !numOk(P.afRlR) && !posOk(P.afDf)) {
        P.abutDepthMode = "auto";
      }
      return;
    }

    // Pile Grid vs Total Count Mutual Exclusion
    if (k === "pfN") {
      P.pfN = val;
      if (posOk(val)) { P.pfNl = null; P.pfNt = null; P._auto = false; }
      return;
    }
    if (k === "pfNl" || k === "pfNt") {
      P[k] = val;
      if (posOk(val)) { P.pfN = null; P._auto = false; }
      return;
    }
    if (k === "afN") {
      P.afN = val;
      if (posOk(val)) { P.afNl = null; P.afNt = null; P._auto = false; }
      return;
    }
    if (k === "afNl" || k === "afNt") {
      P[k] = val;
      if (posOk(val)) { P.afN = null; P._auto = false; }
      return;
    }

    // Manual sizing fields clear P._auto
    if (PIER_SIZE_KEYS.includes(k) || ABUT_SIZE_KEYS.includes(k) || k === "afCapRlL" || k === "afCapRlR") {
      P[k] = val;
      if (numOk(val)) P._auto = false;
      return;
    }

    // Standard + Mirror assignment (pierD <-> pColD, abT <-> abutT)
    P[k] = val;
    if (o.mirrorKey) P[o.mirrorKey] = val;

    // Bearing type sync to DLComponentShapes
    if (k === "brgType" && o.syncBrg && window.DLComponentShapes && typeof window.DLComponentShapes.set === "function") {
      _inShapeSync = true;
      try {
        const pr = window.DLComponentShapes.set({ bearing_style: String(val || "auto") });
        if (pr && typeof pr.then === "function") pr.then(() => { _inShapeSync = false; }, () => { _inShapeSync = false; });
        else _inShapeSync = false;
      } catch (_) { _inShapeSync = false; }
    }
  }

  function commitSupportCapRl(name, val) {
    if (typeof P === "undefined" || !P) return;
    if (name === "A1") {
      P.afCapRlL = val;
      if (numOk(val)) P._auto = false;
      else if (!numOk(P.afCapRlR)) { P.afCapRl = null; P.afCapBelow = null; }
      return;
    }
    if (name === "A2") {
      P.afCapRlR = val;
      if (numOk(val)) P._auto = false;
      else if (!numOk(P.afCapRlL)) { P.afCapRl = null; P.afCapBelow = null; }
      return;
    }
    // Pier P1..Pn
    if (P.pierCapTopMode === "uniform") {
      P.pfCapRl = val;
      P.pfShaftH = null;
      P.pfCapBelow = null;
      P.pierCapTops = {};
      if (numOk(val)) P._auto = false;
      else P.pierCapTopMode = "auto";
      return;
    }
    P.pfShaftH = null;
    P.pfCapBelow = null;
    P.pfCapRl = null;
    if (!P.pierCapTops || typeof P.pierCapTops !== "object") P.pierCapTops = {};
    if (!numOk(val)) {
      delete P.pierCapTops[name];
      if (!Object.keys(P.pierCapTops).length) P.pierCapTopMode = "auto";
    } else {
      P.pierCapTopMode = "individual";
      P.pierCapTops[name] = { shaftH: null, capBelow: null, capRl: val };
      P._auto = false;
    }
  }

  function commitSupportFndRl(name, val) {
    if (typeof P === "undefined" || !P) return;
    if (name === "A1" || name === "A2") {
      P.afDf = null;
      P.afLen = null;
      if (name === "A1") P.afRlL = val;
      else P.afRlR = val;
      if (numOk(P.afRlL) || numOk(P.afRlR)) {
        P.abutDepthMode = "individual";
        P._auto = false;
      } else {
        P.abutDepthMode = "auto";
      }
      return;
    }
    // Pier P1..Pn
    if (P.pierDepthMode === "uniform") {
      P.pfDf = null;
      P.pfLen = null;
      P.pierDepths = {};
      P.pfRl = val;
      if (numOk(val)) P._auto = false;
      else P.pierDepthMode = "auto";
      return;
    }
    P.pfRl = null;
    P.pfDf = null;
    P.pfLen = null;
    if (!P.pierDepths || typeof P.pierDepths !== "object") P.pierDepths = {};
    if (!numOk(val)) {
      delete P.pierDepths[name];
      if (!Object.keys(P.pierDepths).length) P.pierDepthMode = "auto";
    } else {
      P.pierDepthMode = "individual";
      P.pierDepths[name] = { df: null, rl: val };
      P._auto = false;
    }
  }

  function commitSupportFndDf(name, val, glM) {
    if (typeof P === "undefined" || !P) return;
    if (name === "A1" || name === "A2") {
      const otherRl = name === "A1" ? P.afRlR : P.afRlL;
      if (P.abutDepthMode === "individual" || numOk(otherRl)) {
        P.afDf = null;
        P.afLen = null;
        const rlNew = posOk(val) && numOk(glM) ? +(Number(glM) - Number(val)).toFixed(3) : null;
        if (name === "A1") P.afRlL = rlNew;
        else P.afRlR = rlNew;
        if (numOk(P.afRlL) || numOk(P.afRlR)) {
          P.abutDepthMode = "individual";
          P._auto = false;
        } else {
          P.abutDepthMode = "auto";
        }
      } else {
        P.afRlL = null;
        P.afRlR = null;
        P.afLen = null;
        P.afDf = posOk(val) ? +val : null;
        P.abutDepthMode = posOk(val) ? "uniform" : "auto";
        if (posOk(val)) P._auto = false;
      }
      return;
    }
    // Pier P1..Pn
    if (P.pierDepthMode === "uniform") {
      P.pfRl = null;
      P.pfLen = null;
      P.pierDepths = {};
      P.pfDf = posOk(val) ? +val : null;
      P.pierDepthMode = posOk(val) ? "uniform" : "auto";
      if (posOk(val)) P._auto = false;
      return;
    }
    P.pfRl = null;
    P.pfDf = null;
    P.pfLen = null;
    if (!P.pierDepths || typeof P.pierDepths !== "object") P.pierDepths = {};
    if (!posOk(val)) {
      delete P.pierDepths[name];
      if (!Object.keys(P.pierDepths).length) P.pierDepthMode = "auto";
    } else {
      P.pierDepthMode = "individual";
      P.pierDepths[name] = { df: +val, rl: null };
      P._auto = false;
    }
  }

  function autoSizeAll() {
    if (typeof P === "undefined" || !P) return;
    P.fm = 0;
    PIER_SIZE_KEYS.forEach(k => { P[k] = null; });
    ABUT_SIZE_KEYS.forEach(k => { P[k] = null; });
    if (P.pierOverrides && typeof P.pierOverrides === "object") {
      Object.keys(P.pierOverrides).forEach(pk => {
        const ov = P.pierOverrides[pk];
        if (!ov || typeof ov !== "object") return;
        PIER_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
        if (!Object.keys(ov).length) delete P.pierOverrides[pk];
      });
    }
    if (P.abutOverrides && typeof P.abutOverrides === "object") {
      Object.keys(P.abutOverrides).forEach(ak => {
        const ov = P.abutOverrides[ak];
        if (!ov || typeof ov !== "object") return;
        ABUT_SIZE_KEYS.forEach(sk => { delete ov[sk]; });
        if (!Object.keys(ov).length) delete P.abutOverrides[ak];
      });
    }
    delete P._auto;
    commitPipeline(null);
    if (typeof toast === "function") toast("Auto-sized all foundations (fm = 0%, manual sizes cleared).");
  }

  function resetAllOverrides() {
    if (typeof P === "undefined" || !P) return;
    P.fm = 0;
    PIER_SIZE_KEYS.forEach(k => { P[k] = null; });
    ABUT_SIZE_KEYS.forEach(k => { P[k] = null; });
    P.pfRl = null; P.pierDepths = {}; P.pierDepthMode = "auto";
    P.pfShaftH = null; P.pfCapBelow = null; P.pfCapRl = null; P.pierCapTops = {}; P.pierCapTopMode = "auto";
    P.afRlL = null; P.afRlR = null; P.afCapRlL = null; P.afCapRlR = null; P.afCapRl = null; P.afCapBelow = null;
    P.abutDepthMode = "auto";
    P.pierD = null; P.pColD = null; P.pierCols = null;
    P.abT = null; P.abutT = null;
    P.abutOverrides = {};
    P.pierOverrides = {};
    P.catchmentKm2 = null;
    P.sbcOv = null; P.phiOv = null; P.cOv = null; P.gwtDepth = null;
    P.abutPosL = "auto"; P.abutPosR = "auto";
    delete P._auto;
    commitPipeline(null);
    if (typeof toast === "function") toast("Reset all substructure, per-support, level, depth & soil overrides to Auto.");
  }

  function open3DModel() {
    if (window.DL_3D && typeof window.DL_3D.setViewMode === "function") {
      try {
        window.DL_3D.setViewMode("3d");
        if (typeof window.DL_3D.refresh === "function") window.DL_3D.refresh();
      } catch (err) {
        console.error("[DL_FOUND_STUDIO open3D]", err);
      }
    } else {
      const btn = document.querySelector('[data-hero-mode="3d"], #dl-hero-3d-btn');
      if (btn) btn.click();
    }
    const target = document.getElementById("dl-3d-panel") || document.querySelector('section[aria-label="Bridge sketch and summary"]');
    if (target && typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  /* ==================== EVENT DELEGATION (ISOLATED FROM BASE #tabbody) ==================== */
  function parseControlNumber(el) {
    const raw = String(el.value || "").trim();
    if (raw === "") return { ok: true, val: null };
    if (raw === "-" || raw === "." || raw === "-." || raw === "+") return { ok: false, intermediate: true };
    const x = parseFloat(raw);
    if (!Number.isFinite(x)) return { ok: false };
    const signed = el.dataset.fsSigned === "1";
    const allowZero = el.dataset.fsAllowZero === "1" || el.dataset.fsMin === "0";
    if (!signed && (allowZero ? x < 0 : x <= 0)) return { ok: false };
    let v = el.dataset.fsInt === "1" ? Math.round(x) : x;
    if (el.dataset.fsMin != null && Number.isFinite(+el.dataset.fsMin)) v = Math.max(+el.dataset.fsMin, v);
    if (el.dataset.fsMax != null && Number.isFinite(+el.dataset.fsMax)) v = Math.min(+el.dataset.fsMax, v);
    return { ok: true, val: v };
  }

  function handleCommitControl(el, focusId) {
    const ds = el.dataset || {};

    // 1. Component Shapes (<select>, checkbox, numeric)
    if (ds.fsShp) {
      applyShapePatch({ [ds.fsShp]: el.value }, focusId);
      return;
    }
    if (ds.fsShpBool) {
      applyShapePatch({ [ds.fsShpBool]: Boolean(el.checked) }, focusId);
      return;
    }
    if (ds.fsShpBoolSel) {
      applyShapePatch({ [ds.fsShpBoolSel]: el.value === "true" }, focusId);
      return;
    }
    if (ds.fsShpNum) {
      const parsed = parseControlNumber(el);
      if (!parsed.ok) return;
      const def = getShapeDefaults()[ds.fsShpNum];
      applyShapePatch({ [ds.fsShpNum]: parsed.val != null ? parsed.val : def }, focusId);
      return;
    }

    // 2. Per-Support Levels Matrix Inline Inputs
    if (ds.fsCapRl) {
      const parsed = parseControlNumber(el);
      if (!parsed.ok) return;
      commitSupportCapRl(ds.fsCapRl, parsed.val);
      commitPipeline(focusId);
      return;
    }
    if (ds.fsFndRl) {
      const parsed = parseControlNumber(el);
      if (!parsed.ok) return;
      commitSupportFndRl(ds.fsFndRl, parsed.val);
      commitPipeline(focusId);
      return;
    }
    if (ds.fsFndDf) {
      const parsed = parseControlNumber(el);
      if (!parsed.ok) return;
      commitSupportFndDf(ds.fsFndDf, parsed.val, ds.fsGl);
      commitPipeline(focusId);
      return;
    }

    // 2B. Per-Support Studio Overrides (A1, A2, P1..Pn via DL_SET_SUPPORT_OVERRIDE)
    if (ds.fsSupOv) {
      const [supNm, keyNm] = String(ds.fsSupOv).split(":");
      if (!supNm || !keyNm) return;
      let val;
      if (el.tagName === "SELECT") {
        if (el.value === "inherit" || el.value === "") val = null;
        else if (ds.fsNumOrNull === "1" || ds.fsNum === "1") val = Number(el.value);
        else val = el.value;
      } else {
        const parsed = parseControlNumber(el);
        if (!parsed.ok) return;
        val = parsed.val;
      }
      if (typeof window.DL_SET_SUPPORT_OVERRIDE === "function") {
        window.DL_SET_SUPPORT_OVERRIDE(supNm, keyNm, val, { commit: false });
      }
      commitPipeline(focusId);
      return;
    }

    // 3. Boolean P.* checkbox
    if (ds.fsPBool) {
      applyPMutation(ds.fsPBool, Boolean(el.checked));
      commitPipeline(focusId);
      return;
    }

    // 4. Direct P.* controls (<select> or <input>)
    if (ds.fsP) {
      let val;
      if (el.tagName === "SELECT") {
        if (ds.fsNumOrNull === "1") val = el.value === "" ? null : Number(el.value);
        else if (ds.fsNum === "1") val = Number(el.value);
        else val = el.value;
      } else {
        const parsed = parseControlNumber(el);
        if (!parsed.ok) return;
        val = parsed.val;
        if (ds.fsP === "fm" && val == null) val = 0;
      }
      applyPMutation(ds.fsP, val, { mirrorKey: ds.fsMirror || "", syncBrg: ds.fsSyncBrg === "1" });
      commitPipeline(focusId);
    }
  }

  function bindStudioListeners() {
    const tb = document.getElementById("tabbody");
    if (!tb || tb.dataset.dlFsBound === "1") return;
    tb.dataset.dlFsBound = "1";

    let _pendingFocusId = null;
    let _pendingTimer = null;
    const setPendingFocus = id => {
      _pendingFocusId = id || null;
      if (_pendingTimer) clearTimeout(_pendingTimer);
      if (id) _pendingTimer = setTimeout(() => { _pendingFocusId = null; }, 400);
    };

    // Preserve intended target across click/Tab re-renders & stop reset/action buttons from needing double-click while typing
    tb.addEventListener("mousedown", e => {
      const t = e.target;
      if (!t || !t.closest || !t.closest("#dl-found-studio")) return;
      const btn = t.closest("[data-fs-act], [data-fs-reset-cap], [data-fs-reset-fnd], [data-fs-reset-p], [data-fs-reset-p-val], [data-fs-reset-shp], [data-fs-sup-tab], [data-fs-select-sup], [data-fs-copy-pier], [data-fs-sync-abut], [data-fs-reset-sup], [data-fs-reset-sup-key]");
      if (btn) {
        e.preventDefault();
        return;
      }
      const nextCtl = t.closest("[data-fs-id]");
      if (nextCtl && nextCtl !== document.activeElement) {
        setPendingFocus(nextCtl.dataset.fsId);
      }
    }, true);

    // Capture-phase isolation: stop Base HTML's #tabbody input listener from touching Foundation Studio inputs!
    tb.addEventListener("input", e => {
      const t = e.target;
      if (!t || !t.closest || !t.closest("#dl-found-studio")) return;
      e.stopPropagation();
      if (t.tagName === "INPUT" && (t.type === "text" || t.type === "number")) {
        const raw = String(t.value || "").trim();
        const isInter = raw === "" || raw === "-" || raw === "." || raw === "-." || raw === "+";
        const ok = isInter || Number.isFinite(parseFloat(raw));
        t.classList.toggle("is-invalid", !ok);
      }
    }, true);

    tb.addEventListener("keydown", e => {
      const t = e.target;
      if (!t || !t.closest || !t.closest("#dl-found-studio")) return;
      if (e.key === "Enter" && t.tagName === "INPUT" && (t.type === "text" || t.type === "number")) {
        e.preventDefault();
        e.stopPropagation();
        setPendingFocus(null);
        handleCommitControl(t, t.dataset.fsId || null);
        return;
      }
      if (e.key === "Tab" && t.dataset && t.dataset.fsId) {
        const list = Array.from(document.querySelectorAll("#dl-found-studio [data-fs-id]")).filter(el => !el.disabled && el.offsetParent !== null);
        const idx = list.indexOf(t);
        if (idx >= 0) {
          const nxt = list[e.shiftKey ? idx - 1 : idx + 1];
          if (nxt && nxt.dataset.fsId) setPendingFocus(nxt.dataset.fsId);
        }
      }
    }, true);

    tb.addEventListener("change", e => {
      const t = e.target;
      if (!t || !t.closest || !t.closest("#dl-found-studio")) return;
      e.stopPropagation();
      const targetFocus = _pendingFocusId || ((t.tagName === "SELECT" || t.type === "checkbox") ? (t.dataset.fsId || null) : null);
      setPendingFocus(null);
      handleCommitControl(t, targetFocus);
    }, true);

    tb.addEventListener("click", e => {
      const t = e.target;
      if (!t || !t.closest) return;

      // Also clear pfNl/pfNt or afNl/afNt cleanly when 7-option buttons are clicked (let stage1_upgrade.js proceed!)
      if (typeof P !== "undefined" && P) {
        if (t.closest("[data-usefound]")) { P.pfNl = null; P.pfNt = null; P.afNl = null; P.afNt = null; }
        else if (t.closest("[data-usefound-p]")) { P.pfNl = null; P.pfNt = null; }
        else if (t.closest("[data-usefound-a]")) { P.afNl = null; P.afNt = null; }
      }

      if (!t.closest("#dl-found-studio")) return;

      const actBtn = t.closest("[data-fs-act]");
      if (actBtn) {
        e.preventDefault();
        e.stopPropagation();
        const act = actBtn.dataset.fsAct;
        if (act === "auto-size-all") autoSizeAll();
        else if (act === "reset-all-overrides") resetAllOverrides();
        else if (act === "open-3d") open3DModel();
        return;
      }

      const rstCap = t.closest("[data-fs-reset-cap]");
      if (rstCap) {
        e.preventDefault();
        e.stopPropagation();
        commitSupportCapRl(rstCap.dataset.fsResetCap, null);
        commitPipeline(null);
        return;
      }

      const rstFnd = t.closest("[data-fs-reset-fnd]");
      if (rstFnd) {
        e.preventDefault();
        e.stopPropagation();
        const nm = rstFnd.dataset.fsResetFnd;
        if (nm === "A1") { P.afRlL = null; if (!numOk(P.afRlR)) { P.afDf = null; P.afLen = null; P.abutDepthMode = "auto"; } }
        else if (nm === "A2") { P.afRlR = null; if (!numOk(P.afRlL)) { P.afDf = null; P.afLen = null; P.abutDepthMode = "auto"; } }
        else {
          if (P.pierDepthMode === "uniform") { P.pfRl = null; P.pfDf = null; P.pfLen = null; P.pierDepthMode = "auto"; }
          else if (P.pierDepths && P.pierDepths[nm]) {
            delete P.pierDepths[nm];
            if (!Object.keys(P.pierDepths).length) P.pierDepthMode = "auto";
          } else {
            P.pfRl = null; P.pfDf = null; P.pfLen = null; P.pierDepthMode = "auto";
          }
        }
        commitPipeline(null);
        return;
      }

      const rstP = t.closest("[data-fs-reset-p]");
      if (rstP) {
        e.preventDefault();
        e.stopPropagation();
        String(rstP.dataset.fsResetP || "").split(",").map(s => s.trim()).filter(Boolean).forEach(k => {
          applyPMutation(k, null);
        });
        commitPipeline(null);
        return;
      }

      const rstPVal = t.closest("[data-fs-reset-p-val]");
      if (rstPVal) {
        e.preventDefault();
        e.stopPropagation();
        const [k, raw] = String(rstPVal.dataset.fsResetPVal || "").split(":");
        if (k) {
          const v = raw === "true" ? true : raw === "false" ? false : (!isNaN(Number(raw)) && raw !== "" ? Number(raw) : raw);
          applyPMutation(k, v, { syncBrg: k === "brgType" });
          commitPipeline(null);
        }
        return;
      }

      const rstShp = t.closest("[data-fs-reset-shp]");
      if (rstShp) {
        e.preventDefault();
        e.stopPropagation();
        const def = getShapeDefaults();
        const patch = {};
        String(rstShp.dataset.fsResetShp || "").split(",").map(s => s.trim()).filter(Boolean).forEach(k => {
          if (k in def) patch[k] = def[k];
        });
        applyShapePatch(patch, null);
        return;
      }

      // K-251: Support Studio Tabs, Zone 2 Row Jump, Copy/Sync & Reset per Support
      const supTab = t.closest("[data-fs-sup-tab]");
      if (supTab) {
        e.preventDefault();
        e.stopPropagation();
        _activeStudioSupport = supTab.dataset.fsSupTab || "ALL";
        if (typeof window.renderBody === "function") window.renderBody();
        return;
      }

      const selSup = t.closest("[data-fs-select-sup]");
      if (selSup) {
        e.preventDefault();
        e.stopPropagation();
        const nm = selSup.dataset.fsSelectSup;
        if (nm) {
          _activeStudioSupport = nm;
          if (typeof window.renderBody === "function") window.renderBody();
          setTimeout(() => {
            const card = document.getElementById("dl-fs-sup-" + nm) || document.getElementById("dl-fs-sup-studio-wrap");
            if (card && typeof card.scrollIntoView === "function") card.scrollIntoView({ behavior: "smooth", block: "start" });
          }, 30);
        }
        return;
      }

      const cpPier = t.closest("[data-fs-copy-pier]");
      if (cpPier) {
        e.preventDefault();
        e.stopPropagation();
        const src = cpPier.dataset.fsCopyPier;
        if (src && typeof window.DL_COPY_PIER_TO_ALL === "function") {
          window.DL_COPY_PIER_TO_ALL(src, { commit: false });
          commitPipeline(null);
          if (typeof toast === "function") toast(`Copied ${src} substructure & foundation settings to all piers.`);
        }
        return;
      }

      const syncAb = t.closest("[data-fs-sync-abut]");
      if (syncAb) {
        e.preventDefault();
        e.stopPropagation();
        const src = syncAb.dataset.fsSyncAbut;
        if (src && typeof window.DL_SYNC_ABUTMENTS === "function") {
          window.DL_SYNC_ABUTMENTS(src, { commit: false });
          commitPipeline(null);
          if (typeof toast === "function") toast(`Copied ${src} settings to ${src === "A1" ? "A2" : "A1"}.`);
        }
        return;
      }

      const rstSup = t.closest("[data-fs-reset-sup]");
      if (rstSup) {
        e.preventDefault();
        e.stopPropagation();
        const nm = rstSup.dataset.fsResetSup;
        if (nm && typeof window.DL_RESET_SUPPORT_OVERRIDE === "function") {
          window.DL_RESET_SUPPORT_OVERRIDE(nm, { commit: false });
          commitPipeline(null);
          if (typeof toast === "function") toast(`Reset ${nm} back to Global defaults.`);
        }
        return;
      }

      const rstSupKey = t.closest("[data-fs-reset-sup-key]");
      if (rstSupKey) {
        e.preventDefault();
        e.stopPropagation();
        const [nm, keysRaw] = String(rstSupKey.dataset.fsResetSupKey || "").split(":");
        if (nm && keysRaw && typeof window.DL_SET_SUPPORT_OVERRIDE === "function") {
          keysRaw.split(",").map(s => s.trim()).filter(Boolean).forEach(k => {
            window.DL_SET_SUPPORT_OVERRIDE(nm, k, null, { commit: false });
          });
          commitPipeline(null);
        }
        return;
      }
    }, true);

    tb.addEventListener("toggle", e => {
      const t = e.target;
      if (!t || !t.dataset) return;
      if (t.dataset.fsScourCard === "1") _scourCardOpen = Boolean(t.open);
      else if (t.dataset.fsGlobalDrawer === "1") _globalDrawerOpen = Boolean(t.open);
    }, true);
  }

  // Re-render Foundation Studio when Component Shapes change externally (e.g., from Settings modal)
  window.addEventListener("dl-component-shapes-changed", () => {
    if (_inShapeSync) return;
    if (typeof tab !== "undefined" && tab === "found" && typeof window.renderBody === "function") {
      const ae = document.activeElement;
      if (ae && ae.closest && ae.closest("#dl-found-studio") && ae.tagName === "INPUT" && ae.type === "text") return;
      try { window.renderBody(); } catch (_) {}
    }
  });

  /* ==================== NON-DESTRUCTIVE HOOKS ==================== */
  window.foundHTML = function foundHTML(r) {
    try {
      return renderStudioHTML(r);
    } catch (err) {
      console.error("[DL_FOUND_STUDIO foundHTML]", err);
      return _prevFoundHTML ? _prevFoundHTML(r) : "";
    }
  };

  window.startFound = function startFound(r) {
    bindStudioListeners();
    if (_prevStartFound) {
      try { _prevStartFound(r); } catch (err) { console.error("[DL_FOUND_STUDIO startFound]", err); }
    }
  };

  window.DL_FOUND_STUDIO = {
    version: "6.91.0",
    renderStudioHTML,
    autoSizeAll,
    resetAllOverrides,
    open3DModel,
    commitPipeline,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      bindStudioListeners();
      if (typeof tab !== "undefined" && tab === "found" && typeof window.renderBody === "function") {
        window.renderBody();
      }
    });
  } else {
    bindStudioListeners();
    if (typeof tab !== "undefined" && tab === "found" && typeof window.renderBody === "function") {
      window.renderBody();
    }
  }
})();
