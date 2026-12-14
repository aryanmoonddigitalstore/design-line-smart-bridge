/* Paired 3D + 2–3 Parametric 2D Component Template Bundle Manager (v6.56.0 — K-181).
 *
 * Provides:
 *   1. Live Paired 2D Sheets Viewer inside the clean Template Panel (SH1 / SH2 / SH3 switcher
 *      that renders live 1:1 with current 3D concrete & rebar parameters).
 *   2. Focused "+ Add / Manage Component Bundle (3D + 2–3 2D Sheets)" Modal so Kapil Sir can
 *      carefully add each component's 3D template + 2 to 3 paired 2D sheet definitions/files,
 *      import/export .JSON/.ZIP bundles, and pin the active bundle.
 */
(function () {
  "use strict";

  const _state = {
    bundles: [],
    activeByComp: {},
    selectedSheetByComp: {},
    lastRenderKey: "",
    loading: false,
    modalOpen: false,
    lastHostEl: null,
    lastCtx: null,
  };

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function _getLiveGeometry3D(ctx) {
    if (ctx && ctx.geometry_3d && typeof ctx.geometry_3d === "object") return ctx.geometry_3d;
    try {
      if (typeof window.dlGetLiveGeometry3D === "function") {
        const g = window.dlGetLiveGeometry3D();
        if (g && typeof g === "object") return g;
      }
    } catch (_) {}
    try {
      if (window.DL_3D && typeof window.DL_3D.extractCanonicalGeometry === "function") {
        const gRaw = window.DL_3D.extractCanonicalGeometry();
        if (gRaw && typeof gRaw === "object") {
          return Object.assign({}, gRaw, {
            hydraulics_site: Object.assign({}, gRaw.hydraulics_site, { bed_fn: undefined, scour_fn: undefined }),
            raw_S: undefined,
            raw_sk: undefined,
          });
        }
      }
    } catch (_) {}
    try {
      if (window.DL_BRIDGE && typeof window.DL_BRIDGE.snapshotStage1 === "function") {
        const sn = window.DL_BRIDGE.snapshotStage1();
        if (sn && sn.geometry_3d) return sn.geometry_3d;
      }
    } catch (_) {}
    return null;
  }

  function _getLiveShapeCfg(ctx) {
    if (ctx && ctx.component_shapes && typeof ctx.component_shapes === "object") return ctx.component_shapes;
    if (ctx && ctx.shape_cfg && typeof ctx.shape_cfg === "object") return ctx.shape_cfg;
    try {
      if (window.DLComponentShapes && typeof window.DLComponentShapes.get === "function") {
        return window.DLComponentShapes.get();
      }
    } catch (_) {}
    return null;
  }

  function _getLiveRebarCfgs(ctx, Pobj) {
    if (ctx && ctx.rebar_cfgs && typeof ctx.rebar_cfgs === "object") return ctx.rebar_cfgs;
    if (Pobj && Pobj.rebarTplCfg && typeof Pobj.rebarTplCfg === "object") return Pobj.rebarTplCfg;
    try {
      if (window.P && window.P.rebarTplCfg && typeof window.P.rebarTplCfg === "object") return window.P.rebarTplCfg;
    } catch (_) {}
    return {};
  }

  async function fetchBundles(compId) {
    const url = compId ? `/api/template-bundles?component=${encodeURIComponent(compId)}` : "/api/template-bundles";
    const resp = await fetch(url);
    const data = await resp.json();
    if (resp.ok && data.ok) {
      if (!compId) _state.bundles = data.bundles || [];
      _state.activeByComp = data.active_by_comp || {};
      return data.bundles || [];
    }
    return [];
  }

  function _pickActiveBundle(bundles, compId) {
    if (!bundles || !bundles.length) return null;
    const pinnedId = _state.activeByComp[compId];
    if (pinnedId) {
      const m = bundles.find(b => b.bundle_id === pinnedId);
      if (m) return m;
    }
    const active = bundles.find(b => b.is_active);
    return active || bundles[0];
  }

  async function renderPaired2DSheetsView(hostEl, ctx) {
    if (!hostEl) return;
    _state.lastHostEl = hostEl;
    _state.lastCtx = ctx || {};
    const compId = (ctx && (ctx.component || ctx.componentId)) || "tbeam_3g";
    hostEl.innerHTML = `<div style="padding:20px;text-align:center;color:var(--muted,var(--ink2,#475569));font-size:var(--dl-fs-body,13px)">⏳ Loading live-synced Paired 2D Sheets for <b>${esc(compId)}</b>...</div>`;

    try {
      const bundles = await fetchBundles(compId);
      const bundle = _pickActiveBundle(bundles, compId);
      if (!bundle) {
        hostEl.innerHTML = `<div style="padding:20px;color:#b91c1c">No paired bundle found for ${esc(compId)}.</div>`;
        return;
      }

      const sheets = bundle.sheets_2d || [];
      let curSid = _state.selectedSheetByComp[compId] || (sheets[0] && sheets[0].sheet_id) || "SH1";
      if (!sheets.some(s => s.sheet_id === curSid) && sheets[0]) curSid = sheets[0].sheet_id;
      _state.selectedSheetByComp[compId] = curSid;

      const _rawP = (typeof P !== "undefined" && P) ? P : (window.P || {});
      const Pobj = Object.assign({}, _rawP);
      const Robj = (ctx && ctx.res && Object.keys(ctx.res).length) ? ctx.res : (window._dlLastRes || (typeof lastRes !== "undefined" ? lastRes : null) || (typeof res !== "undefined" && res) || (window.res || {}));
      try {
        const S0 = Robj && Robj.S ? Robj.S : null;
        if (S0) {
          if (Number(S0.Dsup || S0.D) > 0) Pobj._liveS_D = Number(S0.Dsup || S0.D);
          if (Number(S0.Dg) > 0) Pobj._liveS_Dg = Number(S0.Dg);
          if (Number(S0.ds) > 0) Pobj._liveS_ds = Number(S0.ds);
          if (Number(S0.bw) > 0) Pobj._liveS_bw = Number(S0.bw);
          if (Number(S0.nG) > 0) Pobj._liveS_nG = Number(S0.nG);
        }
      } catch (_) {}
      const _pscDefaultCov = compId === "cross_girder" ? 45 : ((compId === "psci_girder" || compId === "solid_slab") ? 40 : 50);
      const effCover = (ctx && ctx.cover != null) ? ctx.cover : (Number(Pobj.clearCover || Pobj.coverG) || _pscDefaultCov);
      const shapeCfg = _getLiveShapeCfg(ctx);
      const geo3dObj = _getLiveGeometry3D(ctx);
      const rebarCfgs = _getLiveRebarCfgs(ctx, Pobj);
      const activeTemplateId = (ctx && (ctx.activeTemplateId || ctx.templateId)) || "";
      const renderResp = await fetch(`/api/template-bundles/${encodeURIComponent(bundle.bundle_id)}/render-live-2d`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sheet_id: curSid,
          params: (ctx && ctx.params) || {},
          layers: (ctx && ctx.layers) || [],
          cover: effCover,
          P: Pobj,
          res: Robj,
          geometry_3d: geo3dObj,
          active_template_id: activeTemplateId || null,
          shape_cfg: shapeCfg,
          component_shapes: shapeCfg,
          rebar_cfgs: rebarCfgs,
        }),
      });
      const rendered = await renderResp.json();
      if (!renderResp.ok || !rendered.ok) throw new Error(rendered.detail || "Failed to render paired 2D sheet");

      const roleShort = (r, title, idx) => {
        if (r === "concrete_dimensions") return "Concrete Dimensions";
        if (r === "reinforcement_details") return "Reinforcement Details";
        if (r === "pt_cable_profile") return "PT Cable Profile";
        if (r === "endblock_anchorage") return "End-Block & Anchorage";
        if (r === "end_cross_girder_rebar") return "End Cross Girder Rebar";
        if (r === "int_cross_girder_rebar") return "Intermediate Diaphragm Rebar";
        if (r === "abutment_main_rebar") return "Footing, Shaft, Cap & DW Rebar";
        if (r === "return_wall_stoppers_rebar") return "Return Wall, Stoppers & Meshes";
        if (r === "gad_elevation_plan") return "GAD Sh-1 (Elev & Plan)";
        if (r === "gad_section_details") return "GAD Sh-2 (Sec 1-1 & Notes)";
        if (r === "bearing_layout_forces") return "Bearing Layout & Forces";
        if (r === "cross_girder_rebar") return "Cross Girder & Diaphragm";
        if (r === "deck_slab_rebar") return "Deck Slab & Crash Barrier";
        if (r === "bearing_pedestal_detail") return "Elastomeric Bearing (IRC:83-II)";
        if (r === "pile_and_pilecap_rebar") return "Abutment Piles & Pile Cap";
        if (r === "wall_abutment_return_dirt") return "Wall Abut., Return & Dirt Wall";
        if (r === "pier_pile_and_cap") return "Pier Piles & Pile Cap (PG2)";
        if (r === "wall_pier_and_piercap") return "Cutwater Wall Pier & Flared Cap";
        if (r === "composite_gad_sections") return "Composite GAD & Sections";
        if (r === "steel_girder_fabrication") return "Steel Girder, Splices & Studs";
        if (r === "composite_deck_rebar") return "Composite Deck & M40 CB Rebar";
        if (r === "main_rebar_sections") return "Main Rebar & Sections";
        if (r === "shear_details_bbs") return "Stirrups & IS:2502 BBS";
        return (title || `View ${idx + 1}`).split("—")[0].trim().slice(0, 26);
      };

      const sheetPillsHtml = sheets.map((s, idx) => {
        const isOn = s.sheet_id === curSid;
        const badge = s.has_attached_file ? " 📎" : "";
        return `<button type="button" class="dl-rs-btn ${isOn ? "dl-rs-btn-pri" : ""}" data-tb-sid="${esc(s.sheet_id)}" title="${esc(s.sheet_title || s.sheet_id)}" style="height:var(--dl-ctl-h-sm,28px);padding:0 10px;font-size:var(--dl-fs-label,12px);font-weight:700">
          ${esc(roleShort(s.sheet_role, s.sheet_title, idx))}${badge}
        </button>`;
      }).join("");

      const bundleSelHtml = bundles.length > 1
        ? `<select id="tb-sel-bundle" style="height:var(--dl-ctl-h-sm,28px);padding:0 8px;border-radius:6px;border:1px solid var(--border,var(--line,#e2e8f0));font-size:var(--dl-fs-label,12px);background:var(--card,var(--panel,#ffffff));color:var(--text,var(--ink,#0f172a))">
            ${bundles.map(b => `<option value="${esc(b.bundle_id)}" ${b.bundle_id === bundle.bundle_id ? "selected" : ""}>${esc(b.bundle_name)} (${b.sheet_count_2d} 2D)</option>`).join("")}
          </select>`
        : `<span style="font-size:var(--dl-fs-label,12px);font-weight:700;color:var(--text,var(--ink,#0f172a))">${esc(bundle.bundle_name)}</span>`;

      const _NATIVE_COMP_IDS = new Set([
        "psci_girder", "cross_girder", "solid_slab", "abutment", "psc_gad_bearings",
        "tbeam_3g", "elastomeric_bearing", "pile_abutment", "pile_pier", "pier_rect", "pier_cap", "pile_cap",
        "composite_steel_girder",
      ]);
      const isNativeComp = Boolean(rendered.native_engine && _NATIVE_COMP_IDS.has(compId));
      const isSuperPsc = compId === "psci_girder" || compId === "cross_girder" || compId === "solid_slab";
      const isPscFamily = isSuperPsc || compId === "abutment" || compId === "psc_gad_bearings";
      const isTbeamFamily = compId === "tbeam_3g" || compId === "elastomeric_bearing";
      const isCompositeSteelFamily = compId === "composite_steel_girder";
      const nSt = rendered.native_stats || {};
      const regBars = (rendered.bar_registry && Array.isArray(rendered.bar_registry.bars)) ? rendered.bar_registry.bars : [];
      const isComingSoon = Boolean(rendered.coming_soon && !rendered.native_engine);
      const nativeBadgeHtml = isNativeComp
        ? (compId === "psc_gad_bearings"
            ? `<span class="dl-dc-vet-pill is-vetted" style="font-size:var(--dl-fs-micro,11px);padding:2px 8px">✓ AutoCAD R2018 · ${Number(nSt.native_dimensions || 0)} Dims · GAD &amp; IRC:83</span>`
            : `<span class="dl-dc-vet-pill is-vetted" style="font-size:var(--dl-fs-micro,11px);padding:2px 8px">✓ AutoCAD R2018 · ${Number(nSt.native_dimensions || 0)} Dims · ${Number(nSt.rebar_polylines || 0)} PLs</span>`)
        : (isComingSoon
            ? `<span class="dl-dc-vet-pill" style="font-size:var(--dl-fs-micro,11px);padding:2px 8px;background:var(--amberSoft,#fef3c7);color:var(--amber,#92400e);border:1px solid var(--amber,#f59e0b)">🚧 Native 2D — Coming Soon</span>`
            : `<span class="dl-dc-vet-pill is-vetted" style="font-size:var(--dl-fs-micro,11px);padding:2px 8px">✓ Synced with 3D Concrete &amp; Steel</span>`);

      const zipLabel = (compId === "cross_girder" || compId === "abutment" || compId === "psc_gad_bearings" || compId === "composite_steel_girder")
        ? "📦 3D + 3×2D (.ZIP)"
        : (compId === "elastomeric_bearing"
            ? "📦 Bearing (.ZIP)"
            : ((compId === "solid_slab" || compId === "pile_abutment" || compId === "pile_pier" || compId === "pier_rect" || compId === "pier_cap" || compId === "pile_cap")
                ? "📦 2×2D (.ZIP)"
                : "📦 3D + 4×2D (.ZIP)"));
      const hideGadToggle = Boolean(ctx && ctx.hideGadToggle);
      const gadToggleBtnHtml = hideGadToggle
        ? ""
        : (compId === "psc_gad_bearings"
            ? (_state.gadReturnCtx ? `<button type="button" class="dl-rs-btn" id="tb-btn-back-from-gad" style="height:var(--dl-ctl-h-sm,28px);border-color:var(--border,var(--line,#475569));color:var(--text,var(--ink,#334155));font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)">← Back</button>` : "")
            : (isPscFamily ? `<button type="button" class="dl-rs-btn" id="tb-btn-open-gad" style="height:var(--dl-ctl-h-sm,28px);border-color:#7c3aed;color:#7c3aed;font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)" title="Preview Full-Bridge GAD SH-1, GAD SH-2 &amp; Spherical Bearing Force Schedule (3×2D AutoCAD R2018)">🗺️ GAD &amp; Bearings</button>` : ""));
      const pscMasterBtnHtml = (isPscFamily && !hideGadToggle)
        ? `<button type="button" class="dl-rs-btn" id="tb-btn-psc-15sheet-zip" style="height:var(--dl-ctl-h-sm,28px);border-color:var(--green,#047857);color:var(--green,#047857);font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)" title="Export ALL PSC Bridge Components (5×3D BIM + ALL Named 2D AutoCAD R2018 DXFs + Master BBS CSV)">📦 Full Bridge (.ZIP)</button>`
        : ((isTbeamFamily && !hideGadToggle)
            ? `<button type="button" class="dl-rs-btn" id="tb-btn-tbeam-master-zip" style="height:var(--dl-ctl-h-sm,28px);border-color:var(--green,#047857);color:var(--green,#047857);font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)" title="Export Complete RCC T-Girder Bridge Pack (Superstructure + Elastomeric Bearing + Shared Pile/Open Abutment + Shared Wall Pier)">📦 Full T-Girder (.ZIP)</button>`
            : ((isCompositeSteelFamily && !hideGadToggle)
                ? `<button type="button" class="dl-rs-btn" id="tb-btn-csg-master-zip" style="height:var(--dl-ctl-h-sm,28px);border-color:var(--green,#047857);color:var(--green,#047857);font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)" title="Export Complete Composite Steel Plate Girder Bridge Pack (GAD + Steel Fabrication/Splices/Studs + Deck Rebar + Shared Pile/Open Abutment + Shared Wall Pier)">📦 Full Steel (.ZIP)</button>`
                : ""));
      const regBtnLbl = compId === "psc_gad_bearings" ? `📋 Bearings (${regBars.length})` : `📋 Bar Registry (${regBars.length})`;
      const nativeActionBtns = isNativeComp
        ? `${gadToggleBtnHtml}
           <button type="button" class="dl-rs-btn" id="tb-btn-dxf-single" style="height:var(--dl-ctl-h-sm,28px);border-color:#0369a1;color:#0369a1;font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)">⬇ .DXF</button>
           <button type="button" class="dl-rs-btn" id="tb-btn-pdf-single" style="height:var(--dl-ctl-h-sm,28px);border-color:var(--red,#b91c1c);color:var(--red,#b91c1c);font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)">⬇ .PDF</button>
           <button type="button" class="dl-rs-btn dl-rs-btn-pri" id="tb-btn-native-zip" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px);font-weight:700">${zipLabel}</button>
           ${pscMasterBtnHtml}
           <button type="button" class="dl-rs-btn" id="tb-btn-toggle-reg" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">${regBtnLbl}</button>`
        : `<button type="button" class="dl-rs-btn" id="tb-btn-export-zip" style="height:var(--dl-ctl-h-sm,28px);padding:0 9px;font-size:var(--dl-fs-label,12px)">📦 Export Bundle (.ZIP)</button>`;

      const regUnitLbl = compId === "abutment" ? "Abutment" : (compId === "solid_slab" ? "Span" : (compId === "cross_girder" ? "End+Int XG" : "Girder"));
      const regQtyCol = compId === "abutment" ? "Qty/Abut." : (compId === "solid_slab" ? "Qty/Span" : (compId === "cross_girder" ? "Qty/XG" : "Qty/Girder"));
      const regTableHtml = isNativeComp && regBars.length
        ? (compId === "psc_gad_bearings"
            ? `<div id="tb-psc-reg-wrap" style="display:none;margin-top:10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:8px;background:var(--card,var(--panel,#ffffff));overflow:auto;max-height:360px">
                <div style="padding:8px 12px;background:var(--bg,var(--paper,#f8fafc));color:var(--text,var(--ink,#0f172a));border-bottom:1px solid var(--border,var(--line,#e2e8f0));font-size:var(--dl-fs-label,12px);font-weight:800;display:flex;justify-content:space-between;align-items:center">
                  <span>SPHERICAL BEARING FORCE &amp; MOVEMENT SCHEDULE (IRC:83 PART-IV)</span>
                  <span>Total Bearings: ${Number(rendered.total_steel_kg || 0)} Nos</span>
                </div>
                <table style="width:100%;border-collapse:collapse;font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#0f172a))">
                  <thead><tr style="background:var(--bg,var(--paper,#f8fafc));text-align:left;border-bottom:1px solid var(--border,var(--line,#e2e8f0))">
                    <th style="padding:6px 8px">Type</th><th style="padding:6px 8px">Qty/Span</th><th style="padding:6px 8px">Total Qty</th>
                    <th style="padding:6px 8px">SLS Vmax (t)</th><th style="padding:6px 8px">ULS Vmax (t)</th><th style="padding:6px 8px">ULS HL (t)</th>
                    <th style="padding:6px 8px">ULS HT (t)</th><th style="padding:6px 8px">Movements</th><th style="padding:6px 8px">SLS Rotation (rad)</th>
                  </tr></thead>
                  <tbody>${regBars.map(b => `<tr style="border-bottom:1px solid var(--border,var(--line2,#e2e8f0))">
                    <td style="padding:5px 8px;font-weight:800;color:var(--text,var(--ink,#0f172a))">${esc(b.mark)}</td>
                    <td style="padding:5px 8px;font-weight:700">${esc(b.qty_per_span)}</td>
                    <td style="padding:5px 8px;font-weight:700">${esc(b.total_qty)}</td>
                    <td style="padding:5px 8px">${esc(b.sls_vmax_t)}</td>
                    <td style="padding:5px 8px;font-weight:700;color:#0369a1">${esc(b.uls_vmax_t)}</td>
                    <td style="padding:5px 8px">${esc(b.uls_hl_t)}</td>
                    <td style="padding:5px 8px">${esc(b.uls_ht_t)}</td>
                    <td style="padding:5px 8px;font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px)">${esc(b.movements)}</td>
                    <td style="padding:5px 8px;color:var(--muted,var(--ink2,#475569))">${esc(b.sls_rot_rad)}</td>
                  </tr>`).join("")}</tbody>
                </table>
              </div>`
            : `<div id="tb-psc-reg-wrap" style="display:none;margin-top:10px;border:1px solid var(--border,var(--line,#e2e8f0));border-radius:8px;background:var(--card,var(--panel,#ffffff));overflow:auto;max-height:360px">
                <div style="padding:8px 12px;background:var(--bg,var(--paper,#f8fafc));color:var(--text,var(--ink,#0f172a));border-bottom:1px solid var(--border,var(--line,#e2e8f0));font-size:var(--dl-fs-label,12px);font-weight:800;display:flex;justify-content:space-between;align-items:center">
                  <span>MASTER BAR REGISTRY (${regBars.length} MARKS)</span>
                  <span>Total Steel / ${regUnitLbl}: ${Number(rendered.total_steel_kg || 0).toLocaleString()} kg</span>
                </div>
                <table style="width:100%;border-collapse:collapse;font-size:var(--dl-fs-label,12px);color:var(--text,var(--ink,#0f172a))">
                  <thead><tr style="background:var(--bg,var(--paper,#f8fafc));text-align:left;border-bottom:1px solid var(--border,var(--line,#e2e8f0))">
                    <th style="padding:6px 8px">Mark</th><th style="padding:6px 8px">Dia</th><th style="padding:6px 8px">Legs</th>
                    <th style="padding:6px 8px">Spacing</th><th style="padding:6px 8px">${regQtyCol}</th><th style="padding:6px 8px">Cut (mm)</th>
                    <th style="padding:6px 8px">Weight (kg)</th><th style="padding:6px 8px">Shape Code</th><th style="padding:6px 8px">Structural Function</th>
                  </tr></thead>
                  <tbody>${regBars.map(b => `<tr style="border-bottom:1px solid var(--border,var(--line2,#e2e8f0))">
                    <td style="padding:5px 8px;font-weight:800;color:var(--text,var(--ink,#0f172a))">${esc(b.mark)}</td>
                    <td style="padding:5px 8px">${esc(b.dia_mm)}Ø</td>
                    <td style="padding:5px 8px">${esc(b.legs)}L</td>
                    <td style="padding:5px 8px">${b.spacing_mm ? `${esc(b.spacing_mm)} c/c` : "—"}</td>
                    <td style="padding:5px 8px;font-weight:700">${esc(b.count_per_girder)}</td>
                    <td style="padding:5px 8px">${Number(b.cut_length_mm || 0).toLocaleString()}</td>
                    <td style="padding:5px 8px;font-weight:700">${Number(b.total_weight_kg || 0).toFixed(1)}</td>
                    <td style="padding:5px 8px;font-family:var(--mono,monospace);font-size:var(--dl-fs-label,12px)">${esc(b.shape_code_is2502)}</td>
                    <td style="padding:5px 8px;color:var(--muted,var(--ink2,#475569))">${esc(b.structural_function)}</td>
                  </tr>`).join("")}</tbody>
                </table>
              </div>`)
        : "";

      hostEl.innerHTML = `<div class="dl-tb-2d-wrap">
        <div class="dl-tb-2d-bar">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
            ${sheetPillsHtml}
            ${nativeBadgeHtml}
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
            ${bundleSelHtml}
            ${nativeActionBtns}
            <button type="button" class="dl-rs-btn" id="tb-btn-manage-inline" style="height:var(--dl-ctl-h-sm,28px);border-color:var(--green,#0f766e);color:var(--green,#0f766e);font-weight:700;padding:0 9px;font-size:var(--dl-fs-label,12px)">➕ 2D Sheets</button>
          </div>
        </div>
        <div class="dl-tb-svg-stage">${rendered.svg || ""}</div>
        ${regTableHtml}
      </div>`;

      async function _downloadPostBinary(url, bodyObj, fallbackName) {
        const r = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(bodyObj),
        });
        if (!r.ok) {
          const txt = await r.text();
          throw new Error(txt || `HTTP ${r.status}`);
        }
        const blob = await r.blob();
        const cd = r.headers.get("Content-Disposition") || "";
        const m = cd.match(/filename="([^"]+)"/i);
        const fname = (m && m[1]) || fallbackName;
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = fname;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
        if (typeof window.toast === "function") window.toast(`✓ Downloaded ${fname}`);
      }

      const dxfSingleBtn = hostEl.querySelector("#tb-btn-dxf-single");
      if (dxfSingleBtn) {
        dxfSingleBtn.onclick = async () => {
          dxfSingleBtn.disabled = true;
          try {
            await _downloadPostBinary(`/api/components/${encodeURIComponent(compId)}/export-sheet-dxf`, {
              sheet_id: curSid, P: Pobj, res: Robj, geometry_3d: geo3dObj, params: (ctx && ctx.params) || {}, layers: (ctx && ctx.layers) || [], cover: effCover, component_shapes: shapeCfg, shape_cfg: shapeCfg, rebar_cfgs: rebarCfgs,
            }, `${curSid}.dxf`);
          } catch (e) { alert("DXF export failed: " + (e && e.message || e)); }
          finally { dxfSingleBtn.disabled = false; }
        };
      }
      const pdfSingleBtn = hostEl.querySelector("#tb-btn-pdf-single");
      if (pdfSingleBtn) {
        pdfSingleBtn.onclick = async () => {
          pdfSingleBtn.disabled = true;
          const oldTxt = pdfSingleBtn.textContent;
          pdfSingleBtn.textContent = "⏳ PDF...";
          try {
            await _downloadPostBinary(`/api/components/${encodeURIComponent(compId)}/export-sheet-pdf`, {
              sheet_id: curSid, P: Pobj, res: Robj, geometry_3d: geo3dObj, params: (ctx && ctx.params) || {}, layers: (ctx && ctx.layers) || [], cover: effCover, component_shapes: shapeCfg, shape_cfg: shapeCfg, rebar_cfgs: rebarCfgs,
            }, `${curSid}.pdf`);
          } catch (e) { alert("PDF export failed: " + (e && e.message || e)); }
          finally { pdfSingleBtn.disabled = false; pdfSingleBtn.textContent = oldTxt; }
        };
      }
      const nativeZipBtn = hostEl.querySelector("#tb-btn-native-zip");
      if (nativeZipBtn) {
        nativeZipBtn.onclick = async () => {
          nativeZipBtn.disabled = true;
          const oldTxt = nativeZipBtn.textContent;
          nativeZipBtn.textContent = "⏳ Generating Native 3D + 2D DXFs...";
          try {
            await _downloadPostBinary(`/api/components/${encodeURIComponent(compId)}/export-native-zip`, {
              P: Pobj, res: Robj, geometry_3d: geo3dObj, params: (ctx && ctx.params) || {}, layers: (ctx && ctx.layers) || [], cover: effCover, component_shapes: shapeCfg, shape_cfg: shapeCfg, rebar_cfgs: rebarCfgs,
            }, `${compId}_Native_3D_and_2D_DXF.zip`);
          } catch (e) { alert("Native ZIP export failed: " + (e && e.message || e)); }
          finally { nativeZipBtn.disabled = false; nativeZipBtn.textContent = oldTxt; }
        };
      }
      const openGadBtn = hostEl.querySelector("#tb-btn-open-gad");
      if (openGadBtn) {
        openGadBtn.onclick = () => {
          _state.gadReturnCtx = ctx;
          renderPaired2DSheetsView(hostEl, { component: "psc_gad_bearings", params: (ctx && ctx.params) || {}, layers: [], cover: effCover, res: Robj, geometry_3d: geo3dObj, component_shapes: shapeCfg, rebar_cfgs: rebarCfgs });
        };
      }
      const backGadBtn = hostEl.querySelector("#tb-btn-back-from-gad");
      if (backGadBtn && _state.gadReturnCtx) {
        backGadBtn.onclick = () => {
          const prev = _state.gadReturnCtx;
          _state.gadReturnCtx = null;
          renderPaired2DSheetsView(hostEl, prev);
        };
      }
      const psc15ZipBtn = hostEl.querySelector("#tb-btn-psc-15sheet-zip");
      if (psc15ZipBtn) {
        psc15ZipBtn.onclick = async () => {
          psc15ZipBtn.disabled = true;
          const oldTxt = psc15ZipBtn.textContent;
          psc15ZipBtn.textContent = "⏳ Building 5×3D + 15×2D Master Pack...";
          try {
            // K-213: NEVER broadcast a single component's cover (e.g. Abutment 75mm) onto L-Girder/Deck/XG!
            await _downloadPostBinary(`/api/components/psc_complete_bridge/export-15sheet-pack-zip`, {
              P: Pobj, res: Robj, geometry_3d: geo3dObj, params: {}, component_shapes: shapeCfg, shape_cfg: shapeCfg, rebar_cfgs: rebarCfgs,
            }, `PSC_Complete_Bridge_5x3D_and_15x2D_Master_Pack.zip`);
          } catch (e) { alert("Complete 15-Sheet Bridge Pack export failed: " + (e && e.message || e)); }
          finally { psc15ZipBtn.disabled = false; psc15ZipBtn.textContent = oldTxt; }
        };
      }
      const tbMasterBtn = hostEl.querySelector("#tb-btn-tbeam-master-zip");
      if (tbMasterBtn) {
        tbMasterBtn.onclick = async () => {
          tbMasterBtn.disabled = true;
          const oldTxt = tbMasterBtn.textContent;
          tbMasterBtn.textContent = "⏳ Building RCC T-Girder Master Pack...";
          try {
            await _downloadPostBinary(`/api/components/tbeam_complete_bridge/export-master-pack-zip`, {
              P: Pobj, res: Robj, geometry_3d: geo3dObj, params: {}, component_shapes: shapeCfg, shape_cfg: shapeCfg, rebar_cfgs: rebarCfgs,
            }, `RCC_TBeam_Complete_Bridge_Master_Pack.zip`);
          } catch (e) { alert("T-Girder Bridge Pack export failed: " + (e && e.message || e)); }
          finally { tbMasterBtn.disabled = false; tbMasterBtn.textContent = oldTxt; }
        };
      }
      const csgMasterBtn = hostEl.querySelector("#tb-btn-csg-master-zip");
      if (csgMasterBtn) {
        csgMasterBtn.onclick = async () => {
          csgMasterBtn.disabled = true;
          const oldTxt = csgMasterBtn.textContent;
          csgMasterBtn.textContent = "⏳ Building Composite Steel Bridge Pack...";
          try {
            await _downloadPostBinary(`/api/components/composite_steel_complete_bridge/export-master-pack-zip`, {
              P: Pobj, res: Robj, geometry_3d: geo3dObj, params: {}, component_shapes: shapeCfg, shape_cfg: shapeCfg, rebar_cfgs: rebarCfgs,
            }, `Composite_Steel_Complete_Bridge_Master_Pack.zip`);
          } catch (e) { alert("Composite Steel Bridge Pack export failed: " + (e && e.message || e)); }
          finally { csgMasterBtn.disabled = false; csgMasterBtn.textContent = oldTxt; }
        };
      }
      const regToggleBtn = hostEl.querySelector("#tb-btn-toggle-reg");
      const regWrap = hostEl.querySelector("#tb-psc-reg-wrap");
      if (regToggleBtn && regWrap) {
        regToggleBtn.onclick = () => {
          regWrap.style.display = regWrap.style.display === "none" ? "block" : "none";
        };
      }

      hostEl.querySelectorAll("[data-tb-sid]").forEach(btn => {
        btn.onclick = () => {
          _state.selectedSheetByComp[compId] = btn.getAttribute("data-tb-sid");
          renderPaired2DSheetsView(hostEl, ctx);
        };
      });
      const bSel = hostEl.querySelector("#tb-sel-bundle");
      if (bSel) {
        bSel.onchange = async () => {
          await fetch("/api/template-bundles/active", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ component_id: compId, bundle_id: bSel.value }),
          });
          renderPaired2DSheetsView(hostEl, ctx);
        };
      }
      const mBtn = hostEl.querySelector("#tb-btn-manage-inline");
      if (mBtn) mBtn.onclick = () => openBundleModal(ctx, () => renderPaired2DSheetsView(hostEl, ctx));
      const zBtn = hostEl.querySelector("#tb-btn-export-zip");
      if (zBtn) zBtn.onclick = () => { window.location.href = `/api/template-bundles/${encodeURIComponent(bundle.bundle_id)}/export-zip`; };
    } catch (err) {
      hostEl.innerHTML = `<div style="padding:16px;color:#b91c1c">⚠ ${esc(err && err.message || err)}</div>`;
    }
  }

  function _closeModal() {
    const old = document.getElementById("dl-bundle-modal-overlay");
    if (old) old.remove();
    _state.modalOpen = false;
  }

  async function openBundleModal(ctx, onSaved) {
    _closeModal();
    _state.modalOpen = true;
    const compId = (ctx && (ctx.component || ctx.componentId)) || "tbeam_3g";
    const compName = (ctx && ctx.componentName) || compId;
    const bundles = await fetchBundles(compId);

    const draftSheets = [
      { sheet_id: `01_${compId}_Concrete_Dimensions`, sheet_title: `${compName} — Concrete Dimensions & Framing`, sheet_role: "concrete_dimensions", scale_hint: "1:50", show_rebar: false, source_file_name: "", source_file_text: "" },
      { sheet_id: `02_${compId}_Main_Reinforcement`, sheet_title: `${compName} — Main Rebar Elevation & Sections`, sheet_role: "main_rebar_sections", scale_hint: "1:25", show_rebar: true, source_file_name: "", source_file_text: "" },
      { sheet_id: `03_${compId}_Sections_Ties_BBS`, sheet_title: `${compName} — Stirrups, Details & IS:2502 BBS`, sheet_role: "shear_details_bbs", scale_hint: "1:20", show_rebar: true, source_file_name: "", source_file_text: "" },
    ];
    let attached3dFile = { name: "", text: "" };

    const overlay = document.createElement("div");
    overlay.id = "dl-bundle-modal-overlay";
    overlay.className = "dl-tb-modal-ov";

    function renderModalInner() {
      const savedListHtml = bundles.map(b => `
        <div class="dl-tb-saved-row ${b.is_active ? "is-active" : ""}">
          <div>
            <b>${esc(b.bundle_name)}</b>
            <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569))">${b.is_builtin ? "Built-in Standard" : "Custom Saved"} · 3D (${b.layer_count_3d} bars) + ${b.sheet_count_2d} Paired 2D Sheets</div>
          </div>
          <div style="display:flex;gap:5px;flex-wrap:wrap">
            ${b.is_active ? `<span class="m-badge ok">Active</span>` : `<button type="button" class="m-btn sm" data-bm-act="${esc(b.bundle_id)}">Activate</button>`}
            <button type="button" class="m-btn sm" data-bm-exp="${esc(b.bundle_id)}">⬇ .ZIP</button>
            ${!b.is_builtin ? `<button type="button" class="m-btn sm" style="color:#b91c1c" data-bm-del="${esc(b.bundle_id)}">🗑</button>` : ""}
          </div>
        </div>`).join("");

      const sheetsFormHtml = draftSheets.map((s, idx) => `
        <div class="dl-tb-sheet-card" data-sh-idx="${idx}">
          <div class="dl-tb-sheet-top">
            <input type="text" class="dl-dc-inp" data-sh-k="sheet_id" value="${esc(s.sheet_id)}" style="width:68px;font-weight:800" placeholder="SH${idx + 1}"/>
            <input type="text" class="dl-dc-inp" data-sh-k="sheet_title" value="${esc(s.sheet_title)}" style="flex:1;min-width:180px" placeholder="2D Sheet Title"/>
            <select class="dl-dc-inp" data-sh-k="sheet_role">
              <option value="concrete_dimensions" ${s.sheet_role === "concrete_dimensions" ? "selected" : ""}>Concrete Dimensions</option>
              <option value="main_rebar_sections" ${s.sheet_role === "main_rebar_sections" ? "selected" : ""}>Main Rebar &amp; Sections</option>
              <option value="shear_details_bbs" ${s.sheet_role === "shear_details_bbs" ? "selected" : ""}>Shear / Details &amp; BBS</option>
              <option value="custom_2d" ${s.sheet_role === "custom_2d" ? "selected" : ""}>Custom 2D Sheet</option>
            </select>
            <input type="text" class="dl-dc-inp" data-sh-k="scale_hint" value="${esc(s.scale_hint)}" style="width:64px" placeholder="1:25"/>
            <label style="font-size:var(--dl-fs-label,12px);display:inline-flex;align-items:center;gap:4px;white-space:nowrap">
              <input type="checkbox" data-sh-k="show_rebar" ${s.show_rebar ? "checked" : ""}/> Rebar
            </label>
            ${draftSheets.length > 1 ? `<button type="button" class="m-btn sm" data-sh-rem="${idx}" style="color:var(--red,#b91c1c)">✕</button>` : ""}
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-top:6px;flex-wrap:wrap">
            <input type="file" class="dl-tb-sh-file" data-sh-fidx="${idx}" accept=".dxf,.lsp,.json,.txt" style="display:none"/>
            <button type="button" class="m-btn sm" data-sh-pick="${idx}">📎 Attach 2D Template (.DXF / .LSP / .JSON)</button>
            <span style="font-size:var(--dl-fs-label,12px);color:${s.source_file_name ? "var(--green,#047857)" : "var(--muted,var(--ink2,#475569))"};font-weight:${s.source_file_name ? "700" : "400"}">
              ${s.source_file_name ? `✓ Attached: ${esc(s.source_file_name)}` : "Optional — auto-uses live parametric 2D sync if empty"}
            </span>
          </div>
        </div>`).join("");

      overlay.innerHTML = `<div class="dl-tb-modal">
        <div class="dl-tb-modal-hdr">
          <div>
            <h3 style="margin:0;font-size:var(--dl-fs-head,16px);color:var(--text,var(--ink,#0f172a))">➕ Paired Component Bundle (3D + 2D Sheets)</h3>
            <div style="font-size:var(--dl-fs-label,12px);color:var(--muted,var(--ink2,#475569));margin-top:2px">Component: <b>${esc(compName)}</b> — Live-synced 3D &amp; 2D sheets.</div>
          </div>
          <div style="display:flex;gap:6px">
            <input type="file" id="dl-bm-imp-file" accept=".json,.zip" style="display:none"/>
            <button type="button" class="m-btn sm" id="dl-bm-imp-btn">📥 Import Bundle</button>
            <button type="button" class="m-btn sm" id="dl-bm-close">✕ Close</button>
          </div>
        </div>

        <div class="dl-tb-modal-body">
          <div class="dl-tb-section">
            <div class="dl-tb-sec-title">1. Create New Paired Bundle (1× 3D + 2–3 Paired 2D Sheets)</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px">
              <label class="dl-dc-inp-grp"><span>Bundle Name</span>
                <input type="text" id="dl-bm-name" class="dl-dc-inp" value="${esc(compName)} — Consultant Set" style="width:100%"/>
              </label>
              <label class="dl-dc-inp-grp"><span>3D Template Source</span>
                <div style="display:flex;gap:6px;align-items:center">
                  <input type="file" id="dl-bm-3d-file" accept=".json,.lsp,.txt" style="display:none"/>
                  <button type="button" class="m-btn sm" id="dl-bm-3d-pick">📎 Optional 3D (.JSON/.LSP)</button>
                  <span id="dl-bm-3d-lbl" style="font-size:var(--dl-fs-label,12px);color:var(--green,#0f766e);font-weight:700">${attached3dFile.name ? `✓ ${esc(attached3dFile.name)}` : "Uses Live 3D Studio Bars (" + ((ctx && ctx.layers && ctx.layers.length) || 0) + ")"}</span>
                </div>
              </label>
            </div>

            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
              <span style="font-size:var(--dl-fs-label,12px);font-weight:800;color:var(--text,var(--ink,#0f172a))">Paired 2D Drawing Sheets (${draftSheets.length})</span>
              ${draftSheets.length < 5 ? `<button type="button" class="m-btn sm" id="dl-bm-add-sheet">+ Add 2D Sheet</button>` : ""}
            </div>
            <div style="display:flex;flex-direction:column;gap:8px">${sheetsFormHtml}</div>

            <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:12px">
              <button type="button" class="m-btn primary" id="dl-bm-save">✓ Save &amp; Activate Paired Bundle</button>
            </div>
          </div>

          <div class="dl-tb-section" style="margin-top:14px">
            <div class="dl-tb-sec-title">2. Saved Paired Bundles for ${esc(compName)} (${bundles.length})</div>
            <div style="display:flex;flex-direction:column;gap:6px">${savedListHtml}</div>
          </div>
        </div>
      </div>`;

      // Bind modal events
      const closeBtn = overlay.querySelector("#dl-bm-close");
      if (closeBtn) closeBtn.onclick = _closeModal;
      overlay.onclick = e => { if (e.target === overlay) _closeModal(); };

      const impBtn = overlay.querySelector("#dl-bm-imp-btn");
      const impInp = overlay.querySelector("#dl-bm-imp-file");
      if (impBtn && impInp) {
        impBtn.onclick = () => { impInp.value = ""; impInp.click(); };
        impInp.onchange = async () => {
          const f = impInp.files && impInp.files[0];
          if (!f) return;
          const buf = await f.arrayBuffer();
          const u8 = new Uint8Array(buf);
          let bin = "";
          for (let i = 0; i < u8.length; i++) bin += String.fromCharCode(u8[i]);
          const resp = await fetch("/api/template-bundles/import", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ filename: f.name, content_b64: btoa(bin) }),
          });
          const out = await resp.json();
          if (!resp.ok || !out.ok) { alert(out.detail || "Import failed"); return; }
          if (typeof window.toast === "function") window.toast(`✓ Imported Paired Bundle '${out.bundle_id}'!`);
          _closeModal();
          if (typeof onSaved === "function") onSaved(out);
        };
      }

      const pick3d = overlay.querySelector("#dl-bm-3d-pick");
      const inp3d = overlay.querySelector("#dl-bm-3d-file");
      if (pick3d && inp3d) {
        pick3d.onclick = () => { inp3d.value = ""; inp3d.click(); };
        inp3d.onchange = async () => {
          const f = inp3d.files && inp3d.files[0];
          if (!f) return;
          attached3dFile = { name: f.name, text: await f.text() };
          renderModalInner();
        };
      }

      const addShBtn = overlay.querySelector("#dl-bm-add-sheet");
      if (addShBtn) {
        addShBtn.onclick = () => {
          const n = draftSheets.length + 1;
          draftSheets.push({ sheet_id: `SH${n}`, sheet_title: `${compName} — Additional 2D Sheet ${n}`, sheet_role: "custom_2d", scale_hint: "1:25", show_rebar: true, source_file_name: "", source_file_text: "" });
          renderModalInner();
        };
      }

      overlay.querySelectorAll(".dl-tb-sheet-card").forEach(card => {
        const idx = Number(card.getAttribute("data-sh-idx"));
        card.querySelectorAll("[data-sh-k]").forEach(el => {
          el.onchange = () => {
            const k = el.getAttribute("data-sh-k");
            draftSheets[idx][k] = el.type === "checkbox" ? el.checked : el.value;
          };
        });
      });
      overlay.querySelectorAll("[data-sh-rem]").forEach(btn => {
        btn.onclick = () => { draftSheets.splice(Number(btn.getAttribute("data-sh-rem")), 1); renderModalInner(); };
      });
      overlay.querySelectorAll("[data-sh-pick]").forEach(btn => {
        btn.onclick = () => {
          const idx = Number(btn.getAttribute("data-sh-pick"));
          const fi = overlay.querySelector(`[data-sh-fidx="${idx}"]`);
          if (fi) { fi.value = ""; fi.click(); }
        };
      });
      overlay.querySelectorAll(".dl-tb-sh-file").forEach(fi => {
        fi.onchange = async () => {
          const idx = Number(fi.getAttribute("data-sh-fidx"));
          const f = fi.files && fi.files[0];
          if (!f) return;
          draftSheets[idx].source_file_name = f.name;
          draftSheets[idx].source_file_text = await f.text();
          renderModalInner();
        };
      });

      const saveBtn = overlay.querySelector("#dl-bm-save");
      if (saveBtn) {
        saveBtn.onclick = async () => {
          const bName = (overlay.querySelector("#dl-bm-name") && overlay.querySelector("#dl-bm-name").value.trim()) || `${compName} Bundle`;
          let layers3d = (ctx && Array.isArray(ctx.layers)) ? ctx.layers : [];
          if (attached3dFile.text && attached3dFile.name.toLowerCase().endsWith(".json")) {
            try {
              const parsed = JSON.parse(attached3dFile.text);
              if (Array.isArray(parsed.layers)) layers3d = parsed.layers;
              else if (parsed.studioState && Array.isArray(parsed.studioState.layers)) layers3d = parsed.studioState.layers;
            } catch (_) {}
          }
          const resp = await fetch("/api/template-bundles/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              component_id: compId,
              bundle_name: bName,
              set_active: true,
              template_3d: {
                source_file_name: attached3dFile.name,
                cover: (ctx && ctx.cover != null) ? ctx.cover : 50,
                params: (ctx && ctx.params) || {},
                layers: layers3d,
              },
              sheets_2d: draftSheets,
            }),
          });
          const out = await resp.json();
          if (!resp.ok || !out.ok) { alert(out.detail || "Save failed"); return; }
          if (typeof window.toast === "function") window.toast(`✓ Saved & Activated Paired Bundle (${out.sheet_count_2d} Paired 2D Sheets + 3D)!`);
          _closeModal();
          if (typeof onSaved === "function") onSaved(out);
        };
      }

      overlay.querySelectorAll("[data-bm-act]").forEach(btn => {
        btn.onclick = async () => {
          await fetch("/api/template-bundles/active", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ component_id: compId, bundle_id: btn.getAttribute("data-bm-act") }),
          });
          _closeModal();
          if (typeof onSaved === "function") onSaved();
        };
      });
      overlay.querySelectorAll("[data-bm-exp]").forEach(btn => {
        btn.onclick = () => { window.location.href = `/api/template-bundles/${encodeURIComponent(btn.getAttribute("data-bm-exp"))}/export-zip`; };
      });
      overlay.querySelectorAll("[data-bm-del]").forEach(btn => {
        btn.onclick = async () => {
          const bid = btn.getAttribute("data-bm-del");
          await fetch(`/api/template-bundles/${encodeURIComponent(bid)}`, { method: "DELETE" });
          _closeModal();
          if (typeof onSaved === "function") onSaved();
        };
      });
    }

    renderModalInner();
    document.body.appendChild(overlay);
  }

  function refreshVisible() {
    if (_state.lastHostEl && document.body.contains(_state.lastHostEl)) {
      const studioSt = (window.DL_REBAR_STUDIO && typeof window.DL_REBAR_STUDIO.getState === "function")
        ? window.DL_REBAR_STUDIO.getState()
        : null;
      const baseCtx = Object.assign({}, _state.lastCtx || {});
      if (studioSt && studioSt.activeComp && (!baseCtx.fixedComponent || studioSt.activeComp === baseCtx.component)) {
        baseCtx.component = studioSt.activeComp;
        baseCtx.params = Object.assign({}, studioSt.params || {});
        baseCtx.layers = Array.isArray(studioSt.layers) ? studioSt.layers : (baseCtx.layers || []);
        baseCtx.cover = studioSt.cover != null ? studioSt.cover : baseCtx.cover;
      }
      baseCtx.res = window._dlLastRes || (typeof lastRes !== "undefined" ? lastRes : null) || baseCtx.res || {};
      baseCtx.geometry_3d = _getLiveGeometry3D(null) || baseCtx.geometry_3d || null;
      baseCtx.component_shapes = _getLiveShapeCfg(null) || baseCtx.component_shapes || null;
      baseCtx.rebar_cfgs = _getLiveRebarCfgs(null, (typeof P !== "undefined" ? P : window.P));
      renderPaired2DSheetsView(_state.lastHostEl, baseCtx);
    }
  }

  window.DL_TEMPLATE_BUNDLE_MGR = {
    fetchBundles,
    renderPaired2DSheetsView,
    openBundleModal,
    refreshVisible,
  };
})();
