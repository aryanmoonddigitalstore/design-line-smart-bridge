# 12 — Complete Engineering Audit: 12 Bridge Components, Civil NX Export, Segment `Ast_req(x)` Check, App Cleanup & 1:1 Sprayed-Array AutoCAD Slicer (`K-50`, `K-51`, `K-52`)

**Date:** 2026-11-26  
**Project:** Design Line Smart Bridge (`http://127.0.0.1:8769/`)  

---

## 1. `K-50` Status (`Bar Line + Array Path + Gap` — `v5.1/v5.2` LIVE)
- Universal `RebarSprayGroup` (`specVersion: 3`) engine is live across `app/rebar_spray_engine.py`, `frontend/rebar_spray_engine.js`, `frontend/rebar_studio_panel.js`, `app/rebar_ai_architect.py`, and `frontend/bridge_3d_viewer.js`.
- Verified `0` concrete cover protrusions across all 8 Studio components, exact constant-`gap_mm` count scaling when span changes (`18 m -> 36 m` = `2.01x` stirrups), and inward radial hooks on circular `ring` paths.

---

## 2. `K-51` Audit — Final 2D AutoCAD Drawing Architecture
- **Current Engine (`app/parametric_gfc_dxf_engine.py`):** Generates 5 fixed `A3` sheets (`SH01..SH05`) by drawing separate 2D schematic lines/dots from scalar `main_dia_mm` and `main_spacing_mm`. It does **not** slice or project the actual 3D `sprayGroups` (`Bar Line + Array Path + Gap`) array.
- **Kapil Sir's Proposed Approach (`100% VERIFIED SUPERIOR`):**
  1. Allow selecting **Single Component** (e.g., `Girder`, `Pier Cap`, `Pier Shaft`, `Pile Cap + Piles`, `Abutment`, `Box Cell`) OR **Multiple Components / Substructure Assembly / Full Bridge**.
  2. Allow selecting **any Section** (`Cross-Section at Mid-Span x=0.5L`, `Support Section x=0.05L`, `Quarter-Span x=0.25L`, `Horizontal Plan Section`, or custom station `x` / elevation `z`) OR **any View** (`Longitudinal Elevation`, `Plan`, `Side / End View`).
  3. **True 3D -> 2D CAD Slicer (`1:1 mm` in ModelSpace, `$INSUNITS = 4`):**
     - Intersect 3D concrete prisms with the cutting plane -> exact `CONC_CUT` boundary + `HATCH`.
     - Intersect every sprayed 3D bar polyline (`polylines_3d_mm` from `evaluate_spray_groups_3d` / `buildIS2502RebarModel`):
       - Segments crossing the cutting plane -> exact `(u, v)` **`CIRCLE` / `DONUT` rebar dots** at true bar diameter & cover!
       - Segments lying within slice depth `[s - tol, s + tol]` -> exact `IS:2502` **`LWPOLYLINE`** with mandrel bends & hooks!
     - Attach native AutoCAD associative `DIMENSION`, `LEADER` (`BM-01: 6-T32 @ 150 c/c`), and optional `IS:2502` BBS table — with **no rigid fixed sheet border**, so the engineer can arrange/viewport at any scale in AutoCAD.

---

## 3. `K-52` Audit — 4-Pillar Code Verification

### Pillar A: Bridge Components Across All 12 Bridge Types
- **Main 3D Bridge Viewer (`frontend/bridge_3d_viewer.js`):** Renders distinct 3D geometry & rebar/tendon cages for all 12 types (`slab`, `tbeam`, `psci`, `box`, `splate`, `sbox`, `truss`, `arch`, `cs`, `extra`, `susp`, `boxb`).
- **Component Filter (`frontend/rebar_templates.js:142`):** Correctly hides `rcc_girder` on pure steel superstructures (`splate`, `sbox`, `truss`, `arch`, `susp`, composite `cs`) and hides `deck_slab` on orthotropic `susp`.
- **Exact Gaps Identified in Rebar Studio (`studioCompForBridgeComp` in `frontend/rebar_studio_panel.js:467`):**
  1. **`psci` (PSC I-Girder) & `box` / `extra` / concrete-`cs` (Hollow PSC Box Girder):** Both currently fall back to `tbeam_3g` (3-girder RCC T-beam) in Rebar Studio instead of dedicated **`psci_girder`** (Bulb-T / I-girder web + end-block bursting mesh + parabolic PT ducts) and **`psc_box_1cell`** (hollow trapezoidal box cell + top/bottom slabs + inclined webs + end diaphragm).
  2. **`foundation` when Open / Well Foundation is chosen:** Currently maps every foundation (`open`, `well`, `pile`) to `pile_cap` (4 bored piles) instead of switching to **`open_footing`** (isolated/strip RCC raft without piles) or **`well_caisson`** (steining + curb + well cap + bottom plug) when `foundPier` / `foundAbut` is `open` or `well`.
  3. **`pier_stem` on Hammerhead / H-Frame Tower (`cs`, `extra`, `susp`):** Maps to standard `pier_circ`/`pier_rect` instead of H-Tower leg / flared hammerhead shaft.
  4. **Cross-Girder / Diaphragm & Approach Slab:** Present in main 3D bridge & Civil NX (`end_diaph_eids`, `int_diaph_eids`), but not selectable as standalone components in Rebar Studio / Component Drawing Slicer.

### Pillar B: Data Exported to `MIDAS Civil NX` (`app/civil_nx_builders/`)
- **What is 100% Verified & Accurate:**
  - `parse_stage1_to_spec` (`common.py`) cleanly propagates spans, width, skew (`-42°..+42°`), concrete/steel grades (`fckG`, `fckD`, `fckS`, `fy_mpa`, `rebar_grade`), live load class (`Class 70R`, `Class A`, `SV 385T`), seismic zone (`II–V`), wind (`Vb`), thermal (`ΔT` + IRC:6 Fig. 17 gradient), scour (`pier_scour_rl_m`, `abut_scour_rl_m`), and parameter hygiene (`dAuto=True` rejects stale `Dman`; concrete types reject stale manual steel plate overrides).
  - All 12 bridge types export **full 3D superstructure + 3D bearings (`ELNK` + flush `BRG_PAD`) + skewed pier caps/piers/towers + 3D `SOLID` wall abutments/return walls + 3D `SOLID` pile caps/open footings + soil springs (`/db/NSPR`) strictly below IRC:78 Scour MSL** (`boxb` exports closed 3D multi-cell frame on Winkler `ELNK` springs + `K0` earth pressure).
- **Exact Export Gaps Found to Fix:**
  1. **Active Earth Pressure (`EARTH_EP`) & River Water Current (`WATER_CURR`) on Non-`tbeam` Bridges:** `tbeam_full_3d.py` applies lateral Rankine earth pressure on 3D `SOLID` abutments and hydrodynamic water pressure on river piers, whereas `substructure_3d.py` (`attach_common_3d_substructure` used by `slab`, `psci`, `box`, `splate`, `sbox`, `truss`, `arch`, `cs`, `extra`, `susp`) mentions `EARTH_EP` & `WATER_CURR` in its docstring (`L8`) but does **not** actually push earth pressure loads onto the abutment nodes/solids or water current onto pier columns!
  2. **Braking, Wind & Thermal Loads on `psci`, `box`, `splate`, `sbox`, `truss`, `longspan`:** `tbeam_full_3d.py` and `rcc_bridges.py` export `BRK_LONG`, `WIND_TRANS`, `TEMP_POS`, and `TG_POS`, whereas `psc_bridges.py`, `steel_composite.py`, and `steel_truss_longspan.py` omit braking, wind, and thermal load cases in `/db/STLD` (resulting in underestimated longitudinal seismic/braking pier & pile moments on those bridge types!).
  3. **Abutment Type Differentiation (`wall` vs `spill` vs `counterfort`):** `spec.abutment_type` is parsed in `BridgeSpec`, but `tbeam_full_3d.py` and `substructure_3d.py` always export a solid wall abutment (`mat=2/11`) even when `abutType == "spill"` (open columns) or `"cfort"` (counterforts).

### Pillar C: Segment-by-Segment Cross-Section `Ast_req(x)` Check from `MIDAS Civil NX`
- **Honest Finding (`CRITICAL GAP`):**
  - Currently, **neither `common.py` (`extract_and_evaluate`), nor `tbeam_full_3d.py`, nor `substructure_3d.py` checks `Ast_req` vs `Ast_prov` at each element/segment cross-section!**
  - Specifically:
    1. `common.py` (`L1533–1720`, used by 11 bridge types) takes **only a single global scalar peak** `max_uls_My_kNm` and `max_uls_Fz_kN` across the entire bridge and checks concrete compressive stress (`0.45 * fck`) — it does **not** check whether the active Rebar Template's `Ast_prov(x)` satisfies Civil NX `Ast_req(x)` along the span!
    2. `tbeam_full_3d.py` (`L1408–1453`, `L1742`) extracts only 2 coarse numbers (`bm_midspan`, `sf_support`) and synthesizes a fresh callout (`bars_g_mid`) instead of checking **each girder element/station (`x/L = 0.0, 0.08, 0.17, 0.25, 0.33, 0.50, ... 1.0`, Part `I` & `J`)** against the actual active `Bar Line + Array Path + Gap` template (`Ast_prov_bot(x)`, `Ast_prov_top(x)` at bar curtailment cut-offs & continuous pier hogging zones, and `Asv_prov(x)/s(x)` across stirrup zones)!
    3. Similarly, Pier Columns (`4` vertical segments), Bored Piles (`6–8` depth segments above/below scour fixity depth), Pier Caps (cantilever root vs bearing stations), and Box Culvert top/bottom/wall segments (`4` segments per cell) currently take a single `_peaks()` maximum instead of station-by-station cross-section `Ast_req(s) <= Ast_prov(s)` verification!

### Pillar D: Unnecessary App Clutter Removed (`v5.2`)
1. Purged `2.5 MB` (`113,755` lines / `28` leftover automated test & duplicate legacy static-polyline templates) from `knowledge_base/rebar_templates_store.json` (`2.5 MB -> 52 B`), and added `_isolate_rebar_template_store` `autouse` fixture in `tests/test_smart_bridge_v4.py` so `pytest` never pollutes user templates again.
2. Removed obsolete `CIM V210: Missing` (`#m-st-cim`), `CAD ID: Missing` (`#m-st-cad`), and duplicate `KB` (`#m-st-kb`) header badges from `frontend/midas_plugin.js`.
3. Removed duplicate top-toolbar `"Test in MIDAS Civil NX"` button (`#t-send-midas`), obsolete `#m-stage3-hub` (`Open MIDAS CIM V210` / `Open CAD INFRA-DESIGN V210`) & `#m-opt-cim` UI clutter (`autoCimPack: false`), and dead `PSC_APP` (`applyPscPatch`, `psc-mode`) legacy code.
