# Design Line Smart Bridge (`v6.90.0` / `K-247`)
## Forensic Audit & Resolution Ledger: Middle Substructure & Foundation Control Studio · Non-Destructive Left Sidebar UX · 21 Hydraulic Input Clashes (`HYD-01`–`HYD-21`)

**Date:** 2026-12-14  
**Version:** `v6.90.0`  
**Protected Master Lock:** `assets/Design Line Smart Bridge.html` = `809,216 B` (**100% Untouched**)

---

## 1. Executive Summary of Resolved Defects & New Capabilities

1. **All 21 Hydraulic Design Input Clashes Resolved (`HYD-01`–`HYD-21`) via Single-Source-of-Truth `res.hydraulics_resolved`:**
   - One canonical hydraulic state (`res.hydraulics_resolved`, mirrored 1:1 into `geometry_3d.hydraulics_site` and `design_output.hydraulics_site`) is now emitted by Stage-1 and consumed verbatim across Stage-1 checks, 2D Elevation & Foundation SVGs (`diagrams_pro.js`), 3D WebGL (`bridge_3d_viewer.js`), MIDAS Civil NX builders (`common.py`, `substructure_3d.py`, `tbeam_full_3d.py`), Standard GAD (`universal_standard_gad_parametric.py`), Formal GFC (`parametric_gfc_context.py`), Design Reports (`design_report_generator.py`, `design_report_deep_calc.py`), and Survey Intake (`survey_intake.py`).
   - **Critical Safety & Accuracy Fixes:**
     - `HYD-02`: Fixed Stage-1 Water Current Force `0.052` (`t/m²`) → `0.510 · K · V_max²` (`kN/m²`, IRC:6 Cl. 210.3 with `V_max = √2 · V_mean`), fixed lever arm `hw/3` → `2·hw/3` (IRC:6 Cl. 210.4), enabled `cM4` on ALL 4 pier types (`multi`, `single`, `hammer`, `wall` — previously `0` on `wall`/`hammer`!), and synced the exact same formula into `substructure_3d.py`, `tbeam_full_3d.py`, and `design_report_deep_calc.py`.
     - `HYD-07`: Fixed Simple Mode `diagrams_pro.js` hardcoded `RL 0.0 / -0.8` datum (which caused a 104.8 m deep blue void on default startup) and aligned `bridge_3d_viewer.js` Simple Mode banks/bed to `simpleDatum` (eliminating floating pier caps).
     - `HYD-01` / `HYD-10` / `HYD-11`: Stopped Box Culvert Lacey hijack, eliminated Simple-mode hidden Survey default leaks (`hfl=105.2`, `dischargeQ=420`), and zeroed scour/water loads on Dry Crossings (`river=false`) in `common.py` (no more `-4.0 m` pile shaft penalty on dry ROBs) while clearing `< 5.5 m` river `vcReqOv`.
     - `HYD-03` / `HYD-04` / `HYD-05` / `HYD-06` / `HYD-08` / `HYD-09`: Added automatic `Q ↔ V` continuity seeding on `hydMode` toggle, preserved `siteCtx.floodH_eff` for abutment stability & buoyancy, included `afflux` in GFC & 2D Elevation clearance, removed K-21.2-violating `1/cos(skew)` pier obstruction double-penalty, added `"pier", "skewDeg", "siltF", "afflux", "vcReqOv"` to `AUTO_SPAN_TRIGGERS`, and enabled Simple Mode vertical clearance & level-order invariant checks (`LWL <= HFL`, `HFL > Bed`, `Soffit > Design HFL`).
     - `HYD-12` / `HYD-14` / `HYD-15` / `HYD-16`: Independent `A1` & `A2` abutment stability/exposure evaluation (`res.abSupportChecks.A1/A2`, `fnd_checks_detail["abut_per_side"]`, suppressed false `(ABOVE SCOUR!)` alarm on dry-bank `proFoundSVG`), strict mutual exclusion on `pfRl/pfDf/pfLen` & `afRlL/afRlR/afDf/afLen` in `setP`, fixed `bridge_3d_viewer.js:719` `pfLen` precedence inversion and `line 669` `!isAbut` cap-top guard, and dynamically recomputed scoured shaft length `Ls` when cap top RL moves.
     - `HYD-17` / `HYD-18` / `HYD-19` / `HYD-20` / `HYD-21`: Fixed `substructure_3d.py:246` `hfl_m` → `hfl_rl_m`, Standard GAD 6-bug hydraulic divergence (`P.scour`, `P.siltF`, sliding IRC:78 `qFac`, no arbitrary `9.5/7.5 m` caps, `siteCtx.supportLevels`), GFC double-scour (`lowest_bed - pfDf` & `bank_gl - afDf`), Report manual-scour contradiction & un-augmented `Q_input` in `Pw_lacey`/`vc_req`, and Survey Intake linear HFL-crossing interpolation + sliding `qFac`.
     - **Default Abutment Pile Fix (`stage1_upgrade.js`):** Added `f.Le > 30` to auto-sizing loop header, grew transverse `nxA` before elongated `nyA > 3`, and updated `f.autoDesc` (default `2×30m` PSC bridge moved from `9 piles, 37.5 m 125% FAIL` → `15 piles (3×5), 25.0 m embedded 83% PASS`).

2. **New Transparent Middle "Substructure & Foundation Control Studio" (`frontend/foundation_studio_panel.js`):**
   - Replaced passive read-only Foundation tab (`0` inputs) with a 4-Zone live-editable Control Studio (`64+` live `<input>` and `<select>` controls on default bridge):
     - **Zone 1:** Live Hydraulics, Levels & Safety Guardrail Bar (`clashes[]` pills, inline `fm %`, `[Auto-Size All]`, `[Reset All Overrides]`, `[Open 3D Model]`).
     - **Zone 2:** Full-Bridge Interactive Vertical Levels & Support Matrix (`A1 | P1..Pn | A2`) exposing inline-editable `abutPosL/R`, stacked `FRL / Soffit / Seat`, non-blank `Stem H / Shaft H`, editable signed `Cap Top RL`, `Cap Bot RL`, `GL / MSL`, `IRC:78 Req. FL & Basis`, editable signed `Adopted Founding RL`, editable `Df`, `AUTO`/`MAN`/`CLAMP` + `↺` resets, and per-support `Grip / Util`.
     - **Zone 3:** 4 Transparent Live-Editable Spec Cards (2×2 grid) unifying `P.*` and `DLComponentShapes.*` for **Pier Substructure** (`pier`, `pierD`, `pierCols`, cutwater, cap profile, collar, bearings, grades, water current), **Abutment Substructure** (`abutType`, `abT`, cap profile, overhang, stoppers, corbel, approach slab, wing/return walls, soil/backfill `SBC/φ/c/GWT`), **Pier Foundation** (`foundPier`, adaptive Open/Raft/Pile `pfNl×pfNt` + Pile Cap `pfB/L/T` / Well + live equation derivations), and **Abutment Foundation** (`foundAbut`, adaptive `af*` + Toe/Heel symmetry + independent A1/A2 status tiles).
     - **Zone 4:** Live-synced dual `proFoundSVG` diagrams (fixing `diagrams_pro.js:2124` `renderBody()` hook!) + Borehole summary + upgraded 7-option comparison sweep.

3. **Non-Destructive Left Sidebar (`#inputs`) UX Overhaul (Zero Controls Removed):**
   - Split `Crossing` into **`Crossing & Alignment`** + **`Hydraulics & Scour`** (keeping `data-sec="Crossing"` and all `data-k` attributes backward-compatible).
   - Fixed `Substructure` ordering (`Pier type` moved from #10 → #1!), eliminated literal duplicate `afDf` and jumping duplicate `pfDf`, exposed `pierD`, `pierCols`, `abT`, `abutDepthMode`, and pile-cap `pfB/L/T` & `afB/L/T`, and auto-collapsed `Approach retaining walls` when `"None"`.
   - Added sticky **Search Filter + Expand/Collapse All + Active Manual Count Bar**, live **Section `<summary>` Chips** (including live hydraulic clash count), compact **`AUTO` / `MAN` + `↺` Reset Badges**, clickable **`?` Formula Popovers**, inline **Continuity Readout (`Q = A·V`)**, and prominent **`⚙ Open Full Substructure & Foundation Studio →`** quick-jump card.

---

## 2. Modified & Created Files Inventory

- **Created:** `frontend/foundation_studio_panel.js`, `tests/test_v6_90_0_foundation_studio_hydraulics.py`, `docs/FOUNDATION_STUDIO_AND_HYDRAULICS_CLASHES_AUDIT.md`
- **Modified Frontend:** `frontend/stage1_upgrade.js`, `frontend/diagrams_pro.js`, `frontend/bridge_3d_viewer.js`, `frontend/midas_plugin.js`, `frontend/component_shape_settings.js`, `frontend/midas_plugin.css`
- **Modified Backend:** `app/app_paths.py`, `app/html_wrapper.py`, `app/civil_nx_builders/common.py`, `app/civil_nx_builders/substructure_3d.py`, `app/civil_nx_builders/tbeam_full_3d.py`, `app/components/universal_standard_gad_parametric.py`, `app/parametric_gfc_context.py`, `app/design_report_generator.py`, `app/design_report_deep_calc.py`, `app/survey_intake.py`
- **Untouched Protected Master:** `assets/Design Line Smart Bridge.html` (`809,216 B`)
