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

  const PIER_SIZE_KEYS = ["pfB", "pfL", "pfT", "pfN", "pfNl", "pfNt", "pfLen", "pfNW", "pfD", "pfDf"];
  const ABUT_SIZE_KEYS = ["afB", "afL", "afT", "afN", "afNl", "afNt", "afLen", "afNW", "afD", "afDf"];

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

    // Prefer Wave 1 independent A1 / A2 check records when available
    const abMap = r && r.abSupportChecks;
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

  function numInputHTML({ id, pKey, mirrorKey, shpNumKey, val, ph, signed, step, min, max, isInt, disabled }) {
    const attrs = [
      `class="dl-fs-inp${numOk(val) ? " has-val" : ""}"`,
      `type="text"`,
      `inputmode="${isInt ? "numeric" : "decimal"}"`,
      `data-fs-id="${esc(id)}"`,
    ];
    if (pKey) attrs.push(`data-fs-p="${esc(pKey)}"`);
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
    const waterPills = hyd.isRiver
      ? [
          hyd.hfl != null ? `<span class="dl-fs-rl-item"><b>HFL</b> ${f2(hyd.hfl)} m</span>` : "",
          hyd.designHfl != null ? `<span class="dl-fs-rl-item"><b>+Afflux</b> ${f2(hyd.afflux)} = <b>${f2(hyd.designHfl)} m</b></span>` : "",
          hyd.lwl != null ? `<span class="dl-fs-rl-item"><b>LWL</b> ${f2(hyd.lwl)} m</span>` : "",
          hasPiers && hyd.pierMsl != null ? `<span class="dl-fs-rl-item is-scour"><b>Pier MSL</b> ${f2(hyd.pierMsl)} m</span>` : "",
          hyd.abutMsl != null ? `<span class="dl-fs-rl-item is-scour"><b>Abut MSL</b> ${f2(hyd.abutMsl)} m</span>` : "",
        ].filter(Boolean).join("")
      : [
          `<span class="dl-fs-rl-item"><b>Ground RL</b> ${f2(hyd.deepestBed)} m</span>`,
          hyd.availVC != null ? `<span class="dl-fs-rl-item"><b>Clearance</b> ${f2(hyd.availVC)} m</span>` : "",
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
          <div class="dl-fs-rl-strip">
            <span class="dl-fs-rl-item"><b>FRL</b> ${f2(hyd.frl)} m</span>
            ${waterPills}
          </div>
        </div>
        <div class="dl-fs-guard-actions">
          <label class="dl-fs-fm-ctl" title="Extra safety margin on auto-sized foundations (P.fm)">
            <span>Safety Margin fm (%)</span>
            <input type="number" step="5" min="0" max="50" data-fs-id="fm" data-fs-p="fm" data-fs-allow-zero="1" value="${numOk(p.fm) ? +p.fm : 0}">
          </label>
          <button type="button" class="dl-fs-btn" data-fs-act="auto-size-all" title="Reset fm=0 and clear manual foundation sizes while keeping types &amp; levels">Auto-Size All</button>
          <button type="button" class="dl-fs-btn is-subtle" data-fs-act="reset-all-overrides" title="Reset all manual substructure, level, depth &amp; soil overrides to Auto">Reset All Overrides</button>
          <button type="button" class="dl-fs-btn is-primary" data-fs-act="open-3d" title="Switch hero canvas to live 3D Parametric Model">Open 3D Model</button>
        </div>
      </div>
      <div class="dl-fs-clashes">${clashPills}</div>
    </div>`;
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
        <label class="dl-fs-chk-pill" title="Apply IRC:78 Cl. 703.3.2 independent Inside vs Outside River rules for A1 &amp; A2">
          <input type="checkbox" data-fs-id="abutRiverAware" data-fs-p-bool="abutRiverAware" ${riverAware ? "checked" : ""}>
          <span>River-Aware Abutments</span>
        </label>
      ` : ""}
    </div>`;

    const rowsHtml = sls.map((sl, idx) => {
      const isA1 = idx === 0;
      const isA2 = idx === sls.length - 1;
      const isA = isA1 || isA2;
      const fObj = isA ? fA : fP;
      const capT = fObj
        ? (fObj.kind === "pile" ? (fObj.tc || 1.5) : fObj.kind === "well" ? (fObj.capT || 1.5) : (fObj.tf || 1.2))
        : 1.2;

      const frlM = numOk(sl.frl_m) ? +sl.frl_m : hyd.frl;
      const soffitM = numOk(sl.soffit_m) ? +sl.soffit_m : +(frlM - wcM - dSup).toFixed(3);
      const seatM = numOk(sl.brg_seat_rl_m) ? +sl.brg_seat_rl_m : +(soffitM - pedBrgH).toFixed(3);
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

      return `<tr class="${isA ? "is-abut-row" : "is-pier-row"}${gov.status === "fail" ? " is-row-fail" : ""}">
        <td class="dl-fs-col-sup">
          <div class="dl-fs-sup-name"><b>${esc(sl.name)}</b> <small>${isA1 ? "Left" : isA2 ? "Right" : "Pier"} · Ch ${f1(sl.chainage_m)}m</small></div>
          ${posCell}
        </td>
        <td class="dl-fs-col-stack">
          <div><span class="dl-fs-k">FRL</span> <b>${f2(frlM)}</b></div>
          <div><span class="dl-fs-k">Sof</span> ${f2(soffitM)}</div>
          <div><span class="dl-fs-k">Seat</span> ${f2(seatM)}</div>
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
        <div>
          <h3>Full-Bridge Vertical Levels &amp; Support Control Matrix</h3>
          <p class="dl-fs-card-sub">Edit any support&apos;s Cap Top RL, Founding RL, Depth D<sub>f</sub>, or River Position inline — updates checks, BOQ, 2D &amp; 3D live.</p>
        </div>
      </div>
      ${modeBar}
      <div class="dl-fs-tbl-wrap">
        <table class="dl-fs-lvl-tbl">
          <thead>
            <tr>
              <th>Support &amp; Position</th>
              <th>FRL / Sof / Seat (m)</th>
              <th>Shaft H &amp; Cap Top RL (m)</th>
              <th>GL / Bed &amp; MSL (m)</th>
              <th>IRC:78 Req. FL &amp; Basis</th>
              <th>Adopted Founding RL (m)</th>
              <th>Depth D<sub>f</sub> (m)</th>
              <th>Grip &amp; Governing Check</th>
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
    const dirtH = +(dSup + 0.6).toFixed(2);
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
        label: "Stoppers & Corbel",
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
        label: "Return / Wing Type",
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
        label: "Top / Base Profile",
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
      <div class="dl-fs-subgrp-title">Backfill &amp; Soil Overrides (Live Synced)</div>
      <div class="dl-fs-fields-grid dl-fs-grid-4">${soilFields}</div>
      <div class="dl-fs-readout">
        <div class="dl-fs-ro-grid">
          <div><span>γ<sub>dry</sub> / γ<sub>sub</sub></span><b>${f1(gsDry)} / ${f1(gsSub)} kN/m³</b></div>
          <div><span>K<sub>a</sub> / K<sub>ae</sub></span><b>${f3(kaVal)} / ${kaeVal != null ? f3(kaeVal) : "—"}</b></div>
          <div><span>Dirt Wall</span><b>0.40 × ${f2(dirtH)} m</b></div>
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
          label: "B along bridge", unit: "m", isMan: posOk(p.pfB), resetAttr: `data-fs-reset-p="pfB"`,
          controlHtml: numInputHTML({ id: "pfB", pKey: "pfB", val: posOk(p.pfB) ? +p.pfB : null, ph: f2(fP.B), min: 1.0, max: 60 }),
        }),
        renderSpecField({
          label: "L across bridge", unit: "m", isMan: posOk(p.pfL), resetAttr: `data-fs-reset-p="pfL"`,
          controlHtml: numInputHTML({ id: "pfL", pKey: "pfL", val: posOk(p.pfL) ? +p.pfL : null, ph: f2(fP.Lt), min: 1.0, max: 60 }),
        }),
        renderSpecField({
          label: "Thickness T", unit: "m", isMan: posOk(p.pfT), resetAttr: `data-fs-reset-p="pfT"`,
          controlHtml: numInputHTML({ id: "pfT", pKey: "pfT", val: posOk(p.pfT) ? +p.pfT : null, ph: f2(fP.tf), min: 0.4, max: 5.0 }),
        }),
        renderSpecField({
          label: "Founding Depth Df", unit: "m", isMan: posOk(p.pfDf), resetAttr: `data-fs-reset-p="pfDf"`,
          controlHtml: numInputHTML({ id: "pfDf", pKey: "pfDf", val: posOk(p.pfDf) ? +p.pfDf : null, ph: f2(fP.Df), min: 0.5, max: 40 }),
        }),
        renderSpecField({
          label: "Footing Profile", isMan: (shp.footing_profile || "sloped") !== (shpDef.footing_profile || "sloped"), resetAttr: `data-fs-reset-shp="footing_profile"`,
          controlHtml: `<select class="dl-fs-sel" data-fs-id="footing_profile_p" data-fs-shp="footing_profile">${renderSelectOpts([
            ["sloped", "Sloped Pedestal"], ["stepped", "Stepped"], ["flat", "Flat"],
          ], shp.footing_profile || "sloped")}</select>`,
        }),
        renderSpecField({
          label: "Edge Ratio / Collar", unit: "mm",
          isMan: Math.abs((shp.footing_edge_ratio || 0.5) - 0.5) > 0.01 || Math.abs((shp.footing_collar_mm || 220) - 220) > 5,
          controlHtml: `<div class="dl-fs-split-ctl">
            ${numInputHTML({ id: "footing_edge_ratio", shpNumKey: "footing_edge_ratio", val: shp.footing_edge_ratio ?? 0.5, ph: "0.50", min: 0.35, max: 0.80 })}
            ${numInputHTML({ id: "footing_collar_mm", shpNumKey: "footing_collar_mm", val: shp.footing_collar_mm ?? 220, ph: "220", min: 150, max: 350, isInt: true })}
          </div>`,
        })
      );
    } else if (fP && fP.kind === "pile") {
      const dp = fP.Dp || 1.2;
      const pitch = +(3 * dp).toFixed(2);
      const edge = +Math.max(0.60, 0.625 * dp).toFixed(2);
      const shaftAuto = Math.max(1, +((fP.Ltot || 12) - 0.5).toFixed(2));
      const nLAuto = fP.nL || fP.ny || 2;
      const nTAuto = fP.nT || fP.nx || 3;
      const capAlongAuto = r.long ? (fP.Lx != null ? fP.Lx : fP.Ly) : (fP.Ly != null ? fP.Ly : fP.Lx);
      const capAcrossAuto = r.long ? (fP.Ly != null ? fP.Ly : fP.Lx) : (fP.Lx != null ? fP.Lx : fP.Ly);

      fields.push(
        renderSpecField({
          label: "Total Piles N", isMan: posOk(p.pfN), resetAttr: `data-fs-reset-p="pfN"`,
          controlHtml: numInputHTML({ id: "pfN", pKey: "pfN", val: posOk(p.pfN) ? Math.round(+p.pfN) : null, ph: String(fP.n || 6), min: 1, max: 64, isInt: true }),
        }),
        renderSpecField({
          label: "Grid nL (along) × nT (across)", isMan: posOk(p.pfNl) || posOk(p.pfNt), resetAttr: `data-fs-reset-p="pfNl,pfNt"`,
          controlHtml: `<div class="dl-fs-grid-pair">
            ${numInputHTML({ id: "pfNl", pKey: "pfNl", val: posOk(p.pfNl) ? Math.round(+p.pfNl) : null, ph: String(nLAuto), min: 1, max: 12, isInt: true })}
            <span class="dl-fs-times">×</span>
            ${numInputHTML({ id: "pfNt", pKey: "pfNt", val: posOk(p.pfNt) ? Math.round(+p.pfNt) : null, ph: String(nTAuto), min: 1, max: 12, isInt: true })}
          </div>`,
        }),
        renderSpecField({
          label: "Pile Shaft Len", unit: "m", isMan: posOk(p.pfLen), resetAttr: `data-fs-reset-p="pfLen"`,
          controlHtml: numInputHTML({ id: "pfLen", pKey: "pfLen", val: posOk(p.pfLen) ? +p.pfLen : null, ph: f2(shaftAuto), min: 2.0, max: 60 }),
        }),
        renderSpecField({
          label: "Pile Cap Lx (along)", unit: "m", isMan: posOk(p.pfB), resetAttr: `data-fs-reset-p="pfB"`,
          controlHtml: numInputHTML({ id: "pfB_pile", pKey: "pfB", val: posOk(p.pfB) ? +p.pfB : null, ph: f2(capAlongAuto), min: 1.5, max: 40 }),
        }),
        renderSpecField({
          label: "Pile Cap Ly (across)", unit: "m", isMan: posOk(p.pfL), resetAttr: `data-fs-reset-p="pfL"`,
          controlHtml: numInputHTML({ id: "pfL_pile", pKey: "pfL", val: posOk(p.pfL) ? +p.pfL : null, ph: f2(capAcrossAuto), min: 1.5, max: 40 }),
        }),
        renderSpecField({
          label: "Pile Cap tc", unit: "m", isMan: posOk(p.pfT), resetAttr: `data-fs-reset-p="pfT"`,
          controlHtml: numInputHTML({ id: "pfT_pile", pKey: "pfT", val: posOk(p.pfT) ? +p.pfT : null, ph: f2(fP.tc), min: 0.6, max: 5.0 }),
        })
      );
      readout = `<div class="dl-fs-ro-bar">
        <span><b>Pitch s:</b> ${f2(pitch)} m (3D)</span> ·
        <span><b>Edge e:</b> ${f2(edge)} m</span> ·
        <span><b>Scour L<sub>s</sub>:</b> ${f2(fP.Ls || 0)} m</span> ·
        <span><b>Embed L<sub>e</sub>:</b> ${f2(fP.Le || 0)} m</span> ·
        <span><b>Total L<sub>tot</sub>:</b> ${f2(fP.Ltot || 0)} m</span>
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
          label: "Founding Depth Df", unit: "m", isMan: posOk(p.pfDf), resetAttr: `data-fs-reset-p="pfDf"`,
          controlHtml: numInputHTML({ id: "pfDf_w", pKey: "pfDf", val: posOk(p.pfDf) ? +p.pfDf : null, ph: f2(fP.Df), min: 3.0, max: 60 }),
        })
      );
      readout = `<div class="dl-fs-ro-bar">
        <span><b>Steining t:</b> ${f0((fP.t || 0.7) * 1000)} mm</span> ·
        <span><b>Inner d<sub>i</sub>:</b> ${f2(fP.di)} m</span> ·
        <span><b>Well Cap:</b> ${f2(fP.capB)}×${f2(fP.capL)}×${f2(fP.capT)} m</span> ·
        <span><b>Curb h<sub>c</sub>:</b> ${f1(fP.hc || 1.8)} m</span> ·
        <span><b>Plug h<sub>p</sub>:</b> ${f1(fP.hp || 1.5)} m</span> ·
        <span><b>Grip:</b> ${f1(fP.de != null ? fP.de : (fP.Df - (fP.scour || 0)))} m</span>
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
          label: "B along bridge", unit: "m", isMan: posOk(p.afB), resetAttr: `data-fs-reset-p="afB"`,
          controlHtml: numInputHTML({ id: "afB", pKey: "afB", val: posOk(p.afB) ? +p.afB : null, ph: f2(fA.B), min: 1.5, max: 60 }),
        }),
        renderSpecField({
          label: "L across bridge", unit: "m", isMan: posOk(p.afL), resetAttr: `data-fs-reset-p="afL"`,
          controlHtml: numInputHTML({ id: "afL", pKey: "afL", val: posOk(p.afL) ? +p.afL : null, ph: f2(fA.Lt), min: 2.0, max: 60 }),
        }),
        renderSpecField({
          label: "Thickness T", unit: "m", isMan: posOk(p.afT), resetAttr: `data-fs-reset-p="afT"`,
          controlHtml: numInputHTML({ id: "afT", pKey: "afT", val: posOk(p.afT) ? +p.afT : null, ph: f2(fA.tf), min: 0.4, max: 5.0 }),
        }),
        renderSpecField({
          label: "Uniform Depth Df", unit: "m", isMan: posOk(p.afDf), resetAttr: `data-fs-reset-p="afDf"`,
          controlHtml: numInputHTML({ id: "afDf", pKey: "afDf", val: posOk(p.afDf) ? +p.afDf : null, ph: f2(fA.Df), min: 0.5, max: 40 }),
        }),
        renderSpecField({
          label: "Abutment Symmetry", isMan: sym !== (shpDef.footing_abut_symmetry || "asymmetric"), resetAttr: `data-fs-reset-shp="footing_abut_symmetry"`,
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
      readout = `<div class="dl-fs-ro-bar">
        <span><b>Toe:</b> ${f2(toe)} m</span> ·
        <span><b>Stem t<sub>s</sub>:</b> ${f2(ts)} m</span> ·
        <span><b>Heel:</b> ${f2(heel)} m</span> ·
        <span><b>Total B:</b> ${f2(B)} m</span>
      </div>`;
    } else if (fA && fA.kind === "pile") {
      const dp = fA.Dp || 1.0;
      const shaftAuto = Math.max(1, +((fA.Ltot || 12) - 0.5).toFixed(2));
      const nLAuto = fA.nL || fA.ny || 2;
      const nTAuto = fA.nT || fA.nx || 3;
      const capAlongAuto = fA.Ly != null ? fA.Ly : fA.Lx;
      const capAcrossAuto = fA.Lx != null ? fA.Lx : fA.Ly;

      fields.push(
        renderSpecField({
          label: "Total Piles N", isMan: posOk(p.afN), resetAttr: `data-fs-reset-p="afN"`,
          controlHtml: numInputHTML({ id: "afN", pKey: "afN", val: posOk(p.afN) ? Math.round(+p.afN) : null, ph: String(fA.n || 6), min: 1, max: 64, isInt: true }),
        }),
        renderSpecField({
          label: "Grid nL (along) × nT (across)", isMan: posOk(p.afNl) || posOk(p.afNt), resetAttr: `data-fs-reset-p="afNl,afNt"`,
          controlHtml: `<div class="dl-fs-grid-pair">
            ${numInputHTML({ id: "afNl", pKey: "afNl", val: posOk(p.afNl) ? Math.round(+p.afNl) : null, ph: String(nLAuto), min: 1, max: 12, isInt: true })}
            <span class="dl-fs-times">×</span>
            ${numInputHTML({ id: "afNt", pKey: "afNt", val: posOk(p.afNt) ? Math.round(+p.afNt) : null, ph: String(nTAuto), min: 1, max: 12, isInt: true })}
          </div>`,
        }),
        renderSpecField({
          label: "Pile Shaft Len", unit: "m", isMan: posOk(p.afLen), resetAttr: `data-fs-reset-p="afLen"`,
          controlHtml: numInputHTML({ id: "afLen", pKey: "afLen", val: posOk(p.afLen) ? +p.afLen : null, ph: f2(shaftAuto), min: 2.0, max: 60 }),
        }),
        renderSpecField({
          label: "Pile Cap Lx (along)", unit: "m", isMan: posOk(p.afB), resetAttr: `data-fs-reset-p="afB"`,
          controlHtml: numInputHTML({ id: "afB_pile", pKey: "afB", val: posOk(p.afB) ? +p.afB : null, ph: f2(capAlongAuto), min: 1.5, max: 40 }),
        }),
        renderSpecField({
          label: "Pile Cap Ly (across)", unit: "m", isMan: posOk(p.afL), resetAttr: `data-fs-reset-p="afL"`,
          controlHtml: numInputHTML({ id: "afL_pile", pKey: "afL", val: posOk(p.afL) ? +p.afL : null, ph: f2(capAcrossAuto), min: 1.5, max: 40 }),
        }),
        renderSpecField({
          label: "Pile Cap tc", unit: "m", isMan: posOk(p.afT), resetAttr: `data-fs-reset-p="afT"`,
          controlHtml: numInputHTML({ id: "afT_pile", pKey: "afT", val: posOk(p.afT) ? +p.afT : null, ph: f2(fA.tc), min: 0.6, max: 5.0 }),
        })
      );
      readout = `<div class="dl-fs-ro-bar">
        <span><b>Pitch s:</b> ${f2(3 * dp)} m (3D)</span> ·
        <span><b>Scour L<sub>s</sub>:</b> ${f2(fA.Ls || 0)} m</span> ·
        <span><b>Embed L<sub>e</sub>:</b> ${f2(fA.Le || 0)} m</span> ·
        <span><b>Total L<sub>tot</sub>:</b> ${f2(fA.Ltot || 0)} m</span>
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
          label: "Founding Depth Df", unit: "m", isMan: posOk(p.afDf), resetAttr: `data-fs-reset-p="afDf"`,
          controlHtml: numInputHTML({ id: "afDf_w", pKey: "afDf", val: posOk(p.afDf) ? +p.afDf : null, ph: f2(fA.Df), min: 3.0, max: 60 }),
        })
      );
      readout = `<div class="dl-fs-ro-bar">
        <span><b>Steining t:</b> ${f0((fA.t || 0.7) * 1000)} mm</span> ·
        <span><b>Inner d<sub>i</sub>:</b> ${f2(fA.di)} m</span> ·
        <span><b>Well Cap:</b> ${f2(fA.capB)}×${f2(fA.capL)}×${f2(fA.capT)} m</span>
      </div>`;
    }

    // Always include A1 / A2 Founding RL & Cap Top RL quick editors cleanly synced to Zone 2
    fields.push(
      renderSpecField({
        label: "A1 / A2 Founding RL", unit: "m", isMan: numOk(p.afRlL) || numOk(p.afRlR), resetAttr: `data-fs-reset-p="afRlL,afRlR"`,
        controlHtml: `<div class="dl-fs-split-ctl">
          ${numInputHTML({ id: "afRlL_card", pKey: "afRlL", val: numOk(p.afRlL) ? +p.afRlL : null, ph: slA1 ? "A1: " + f2(slA1.founding_rl_m) : "A1 RL", signed: true })}
          ${numInputHTML({ id: "afRlR_card", pKey: "afRlR", val: numOk(p.afRlR) ? +p.afRlR : null, ph: slA2 ? "A2: " + f2(slA2.founding_rl_m) : "A2 RL", signed: true })}
        </div>`,
      }),
      renderSpecField({
        label: "A1 / A2 Cap Top RL", unit: "m", isMan: numOk(p.afCapRlL) || numOk(p.afCapRlR), resetAttr: `data-fs-reset-p="afCapRlL,afCapRlR"`,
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

  /* ==================== ZONE 4: 2D DIAGRAMS, BOREHOLE & 7-OPTION COMPARISON ==================== */
  function renderZone4(r, p, hasPiers) {
    const fP = getPierFnd(r);
    const fA = getAbutFnd(r);
    const svgFn = typeof window.foundSVG === "function" ? window.foundSVG : null;

    let diagHtml = "";
    if (svgFn && (fP || fA)) {
      const cards = [];
      if (hasPiers && fP) {
        const sub = fP.kind === "pile"
          ? `${fP.n} × Ø${f0((fP.Dp || 1.2) * 1000)} mm · Cap ${f2(fP.Lx)}×${f2(fP.Ly)}×${f2(fP.tc)} m`
          : fP.kind === "well"
            ? `${fP.nW} × Ø${f1(fP.D)} m · Df ${f1(fP.Df)} m`
            : `${f2(fP.B)} × ${f2(fP.Lt)} × ${f2(fP.tf)} m · Df ${f1(fP.Df)} m`;
        cards.push(`<div class="dl-fs-diag-card">
          <div class="dl-fs-diag-hdr"><b>${r.long ? "Tower / Pylon Foundation" : "Pier Foundation"} — Plan &amp; Elevation</b><span>${esc(sub)}</span></div>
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
          <b>Borehole &amp; GWT Strata Summary (${se.layersCount} layers)</b>
          <span class="dl-fs-pill ${se.liqRisk ? "is-warn" : "is-ok"}">${se.liqRisk ? "⚠ Liquefaction Alert" : "✓ No Liquefaction"}</span>
        </div>
        <div class="dl-fs-bh-meta">
          Effective SBC <b>${f0(se.sbc)} kPa</b> · Avg SPT N = <b>${se.avgN ?? "n/a"}</b> · GWT = <b>${se.gwtDepth != null ? f1(se.gwtDepth) + " m" : "n/a"}</b> · Rock stratum = <b>${se.rockDepth != null ? f1(se.rockDepth) + " m" : "not met"}</b> · Soil Class <b>${esc(se.seisClass)}</b>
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
      ${renderZone2(r, p, hyd, hasPiers)}
      <div class="dl-fs-grid2">
        ${renderCardAPierSub(r, p, hyd, shp, shpDef, hasPiers)}
        ${renderCardBAbutSub(r, p, hyd, shp, shpDef)}
        ${renderCardCPierFound(r, p, shp, shpDef, hasPiers)}
        ${renderCardDAbutFound(r, p, hyd, shp, shpDef)}
      </div>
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
    P.sbcOv = null; P.phiOv = null; P.cOv = null; P.gwtDepth = null;
    P.abutPosL = "auto"; P.abutPosR = "auto";
    delete P._auto;
    commitPipeline(null);
    if (typeof toast === "function") toast("Reset all substructure, level, depth & soil overrides to Auto.");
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
      const btn = t.closest("[data-fs-act], [data-fs-reset-cap], [data-fs-reset-fnd], [data-fs-reset-p], [data-fs-reset-p-val], [data-fs-reset-shp]");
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
      }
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
    version: "6.90.0",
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
