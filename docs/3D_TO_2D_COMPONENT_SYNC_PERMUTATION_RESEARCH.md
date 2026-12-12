# 3D-to-2D Component Synchronization & Full Permutation Research (`K-231` / `v6.79.0`)

> **Owner:** Kapil Dev — Design Line Smart Bridge (`Aaklan Infra Consultancy` neutral lane)  
> **Directive (`K-231`):** Deep forensic audit of 1:1 synchronization between Live 3D Bridge Viewer and **ALL 6 2D Drawing Engines** across every permutation & combination for the **3 primary bridge types** (`psci` PSC I-Girder, `tbeam` RCC Bulb-T Girder, `splate` Composite Steel Plate Girder), specifically resolving why a **3D Wall Pier** appeared as a **pole/column in 2D**, plus every other substructure, foundation, wing-wall, footpath, camber, and payload mismatch.

---

## 1. Exact Inventory of ALL 6 2D Drawing Engines + 3D Source of Truth

| # | Engine / Module | Role in App | Previously Synced with Live 3D? |
|---|---|---|---|
| **0 (3D Source)** | `frontend/bridge_3d_viewer.js` (`extractCanonicalGeometry` + `renderBridge3D`) | Live Interactive 3D Bridge (Stage-1 / Stage-3) | **MASTER 3D TRUTH** |
| **1** | `frontend/diagrams_pro.js` (`proSketch`, `drawCrossSectionPanel`, `proFoundSVG`) | Stage-1 Live 2D SVG Elevation, Cross-Section & Foundation Preview | **PARTIAL** (wall pier looks like pole, camber always 2-way, foundation plan lacks pier shape) |
| **2** | `app/components/universal_standard_gad_parametric.py` (`SH-01` & `SH-02`) | Stage-4 **Standard 2D GAD** (`/api/export/standard-gad/render`) | **BROKEN LIVE PAYLOAD** (`component_shapes=null` from browser!), NO `SECTION 2-2 (AT PIER)` on `SH-02`, `hammer` drawn as circular pole in plan, 2-span center pier half-clipped |
| **3** | `app/bridge_3d_raw_views_exporter.py` + `app/bridge_3d_pure_dxf_exporter.py` | Stage-4 **3D → 2D Projected GAD** (`/api/export/3d-to-2d-gad`) & Raw Ortho DXF & Pure 3D DXF | **PARTIAL** (`single` corrupted to `multi`, `hammer` drawn full deck width, `abut_type` `spill`/`counterfort` ignored, `foot_count` & `deck_camber_type` ignored, `End Elevation` occluded by A1 with NO pier transverse slice!) |
| **4** | `app/parametric_gfc_dxf_engine.py` + `app/parametric_gfc_context.py` | Stage-4 **3D-Synced Formal GFC Pack** (`SH01`..`SH05`) | **PARTIAL** (`single` corrupted to `multi`, `SH01` plan omits pier shaft, `SH02` puts 1 footpath on wrong side + ignores 1-way camber + draws `hammer` as circular pole, `SH04` ignores `pointed`/`square` cutwater & `hammer` stem) |
| **5** | `app/components/pile_pier_parametric.py`, `psc_abutment_parametric.py`, `pile_abutment_parametric.py`, `psc_gad_bearing_parametric.py`, `composite_steel_girder_parametric.py` | Stage-3 **Component 2D Drawings** (Pier, Abutment, PSC GAD & Bearings, Composite Steel GAD) & 3D Cages | **MAJOR GAPS** (`psc_gad_bearing` & `composite_steel_girder` hardcoded circular poles + pile/open mismatch + fixed camber/footpaths; `pile_pier` drew `hammer` as circle & 3D cage ignored `circ`/`multi`/`open`/`well`; `pile_abutment` & `psc_abutment` ignored `spill`/`counterfort`/`splayed` wings; `component_template_bundle.py` omitted `pier_circ`) |
| **6** | `app/rebar_section_slicer_dxf.py` + `app/bar_steel_decision_engine.py` | Stage-3 **1:1 Section Slicer** & **Dual Steel Check Decision Board** | **PARTIAL** (`bar_steel_decision_engine.py` defaulted `pier_type="circ"` ignoring `res.pier.ptype` & `geometry_3d`, and failed to resolve `"auto"` foundations) |

---

## 2. All 15 Forensic Root-Cause Bugs Found

### A. Critical Frontend-to-Backend Payload & Enum Bugs
1. **`frontend/midas_plugin.js:3045` — `_getLiveCompShapes()` ALWAYS returned `null`:**
   - Code checked `window.DL_COMP_SHAPES`, whereas `frontend/component_shape_settings.js` exports **`window.DLComponentShapes`**!
   - Combined with **`app/server.py:3000`** trying `from app.user_settings import load_component_shapes` (actual name is **`load_component_shape_settings`**!), every live browser call to `/api/export/standard-gad/render` silently dropped `component_shapes` and reverted to defaults (losing cutwater, cap profile, footing profile, wing wall type, and one-way deck camber!).
2. **`frontend/midas_plugin.js:3803, 3903, 3922, 3943` — `snapNow.R` (Rates Object) sent instead of `snapNow.res` (Bridge Design Result)!**
   - `snapshotStage1()` returns `{ P, R: rObj, A: aObj, res: resObj, geometry_3d, component_shapes }`.
   - Sending `res: snapNow.R` / `R: snapNow.R` stripped `res.pier`, `res.piers`, `res.ab`, `res.abL`, and `res.S` from Master Pack ZIP, Legacy GFC Pack, Raw 3D→2D Views, and Full 3D Bridge DXF!
   - Furthermore, `frontend/template_bundle_manager.js:359, 374, 388` omitted `component_shapes: shapeCfg` on all 3 Complete Bridge ZIP download buttons.
3. **`app/parametric_gfc_context.py:952, 964` + `midas_plugin.js:2995` — Stage-1 Enum `"single"` Corrupted to `"multi"`!**
   - `Design Line Smart Bridge.html` stores `P.pier` in `{"multi", "single", "hammer", "wall"}` and `P.abutType` in `{"wall", "spill", "counterfort"}`.
   - `parametric_gfc_context.py` only accepted `("circ", "multi", "wall", "hammer", "pylon")` and silently remapped `"single"` → `"multi"` (drawing 2 circular poles instead of 1!).
   - `midas_plugin.js:2995` checked `rawPT.includes("circ")` but NOT `"single"`, labeling Single Circular Pier as `"Cutwater Wall Pier"`!

### B. Exact Root Causes of "Pier Wall Shown as Pole in 2D"
4. **Standard GAD (`universal_standard_gad_parametric.py` `SH-01` & `SH-02`):**
   - `SH-01` Longitudinal Elevation shows a Wall Pier edge-on (thickness `1.2 m`), visually indistinguishable from a thin pole, with no pier-type callout/cutwater elevation indicator.
   - `SH-02` ONLY drew `SECTION 1-1 (ABUTMENT)` — **ZERO Transverse Section at Pier (`SECTION 2-2`)** on multi-span bridges (`n_spans >= 2`), and its Foundation Plan defaulted to Abutment Plan whenever abutment was open/pile.
   - `_draw_pier_shaft_plan` drew `hammer` pier as a tiny circular pole instead of its true 3D elongated hammerhead stem (`2.7 m + T_pier` with active cutwater).
   - On 2-span bridges, `P1` sits on the `pl_xm` split line (`is_half_only=True`), clipping half of the pier shaft in Plan.
5. **PSC Stage-3 Bearing & GAD (`app/components/psc_gad_bearing_parametric.py`):**
   - Intermediate piers hardcoded as a single thin circular `pier_dia` pole in Elevation (`L976-981`) and raw rectangle in Plan (`L1212`), ignoring `pier_type`, `pier_wall_cutwater`, `pier_cap_profile`, `found_pier`, `found_abut`, `abut_type`, `wing_wall_type`, `n_footpaths`, and `deck_camber_type`!
6. **Composite Steel Stage-3 GAD (`app/components/composite_steel_girder_parametric.py`):**
   - Intermediate piers hardcoded as a narrow `7.2 mm` pole on a 2-pile cap (`L756-764`) regardless of `pier_type` (`wall`/`multi`/`single`/`hammer`) or `found_pier` (`open`/`raft`/`pile`/`well`); Sections 4-4 / 5-5 hardcoded 1-way upward-right camber + 1 right footpath regardless of `deck_camber_type` & `n_footpaths`!
7. **3D → 2D Projected GAD (`app/bridge_3d_raw_views_exporter.py` + `app/bridge_3d_pure_dxf_exporter.py`):**
   - `End Elevation` looks from `X = min` behind A1 so A1 & wing walls completely occlude intermediate piers; there is NO **Pier Transverse Concrete Section (`X = x_pier`)** on multi-span bridges.
   - In `bridge_3d_pure_dxf_exporter.py`: `hammer` pier shaft erroneously used full `pier_wall_w_mm` instead of hammerhead `2.7 m + T_pier`; `single` became `multi`; `abut_type` (`spill`/`counterfort`), `foot_count` (`0/1/2`), `deck_camber_type`, and `pier_col_collar` were ignored!
8. **Formal 9-Sheet GFC (`app/parametric_gfc_dxf_engine.py` `SH01`, `SH02`, `SH04`):**
   - `SH01` Plan drew foundations/piles but omitted the pier shaft outline completely.
   - `SH02` Section C-C drew `hammer` as a single narrow circular pole, ignored `pier_wall_cutwater` & `pier_cap_profile`, hardcoded 2-way camber, and placed 1 footpath on the right (`+hw`) instead of left (`-hw`, U/S) matching 3D Viewer & Standard GAD.
   - `SH04` Pier Rebar hardcoded semicircular cutwater for `wall` (ignoring `pointed`/`square`) and drew `hammer` as a single circular column.
9. **Stage-3 Pier Component Sheets & 3D Cage (`app/components/pile_pier_parametric.py` + `app/component_template_bundle.py`):**
   - `pile_pier_parametric.py` grouped `hammer` with `circ` (drawing a circular pole instead of hammerhead stem + cutwater + deep flared cap), defaulted `pier_cap_profile` to `"chamfered"` instead of 3D's `"curved"`, and its 3D rebar cage always built wall+piles regardless of `pier_type`/`found_pier`/`cutwater`.
   - `component_template_bundle.py` omitted `"pier_circ"` from its native Pier 2D/3D router!
10. **Stage-3 Abutment Component Sheets (`psc_abutment_parametric.py` & `pile_abutment_parametric.py`):**
    - Neither rendered `abut_type` (`spill` columns vs `counterfort` buttress ribs vs `wall`), and `pile_abutment_parametric.py` ignored `abut_cap_profile` (`curved`/`chamfered`/`flat`) and `wing_wall_type` (`splayed_30`/`splayed_45`/`straight_90`/`l_shaped`/`none`).
11. **Stage-1 Inline 2D SVG (`frontend/diagrams_pro.js`):**
    - `proSketch` drew Wall Pier as a plain narrow pole with no cutwater shading or Pier Type callout; `drawCrossSectionPanel` always drew 2.5% 2-way camber ignoring `deck_camber_type` & `deck_camber_pct`; `proFoundSVG` lacked 3D-synced pier shaft footprints on Pier foundation plans.
12. **Dual Steel Check (`app/bar_steel_decision_engine.py`):**
    - Defaulted `pier_type` to `"circ"` ignoring `geometry_3d` / `res.pier.ptype` and didn't resolve `"auto"` foundation from `res.ab.kind` / `res.pier.kind` / `geometry_3d`.

---

## 3. Single Canonical 3D-to-2D State Resolver (`resolve_bridge_3d_to_2d_state`)

Every single backend 2D engine and 3D DXF exporter will call ONE shared canonical resolver in `app/component_shape_settings.py`:

```python
resolve_bridge_3d_to_2d_state(
    app_P=...,
    app_res=...,
    geometry_3d=...,
    component_shapes=...,
) -> dict[str, Any]
```

### Resolution Precedence (100% Identical to `frontend/bridge_3d_viewer.js`!)
1. **Pier Type (`pier_type` ∈ `{"wall", "multi", "circ", "hammer", "pylon"}`):**
   - If `bridge_type in ("cs", "extra", "susp")` → `"pylon"`.
   - Else check **explicit non-empty `P.pier` / `P.pierType`**, else `geometry_3d.piers[0].pier_type`, else `res.pier.ptype` / `res.piers[0].ptype`, else `"multi"` (matching `bridge_3d_viewer.js` default!).
   - Canonical aliases: `"single" | "circ" | "circular" | "round" | "col"` → **`"circ"`** (`pier_n_cols = 1`); `"multi" | "twin" | "portal" | "2col" | "3col"` → **`"multi"`** (`pier_n_cols >= 2`); `"hammer" | "t-pier"` → **`"hammer"`** (elongated hammerhead stem `2700 + T_pier` with cutwater!); `"wall" | "solid" | "rect" | "cutwater"` → **`"wall"`** (full-width wall `W_pier` with cutwater!).
   - *Note:* When live `geometry_3d.piers[0].pier_type` is present AND `P.pier` is absent or agrees, `geometry_3d` locks 1:1 with the 3D scene; when `P.pier` explicitly specifies a type (e.g. direct API call or freshly edited `P`), normalize it with the exact same alias table!
2. **Abutment Type (`abut_type` ∈ `{"wall", "spill", "cfort"}`):**
   - Normalize `"counterfort" | "cfort"` → `"cfort"`, `"spill" | "open_spill"` → `"spill"`, else `"wall"` from `P.abutType` / `P.abut` / `geometry_3d.abutments[0].abutment_type`.
3. **Independent Foundations (`found_pier`, `found_abut` ∈ `{"open", "raft", "pile", "well"}`):**
   - Box culvert (`boxb`) → both `"raft"`.
   - Non-`"auto"` `P.foundPier` / `P.foundAbut` → honor directly; when `"auto"` or missing → resolve from `geometry_3d` → `res.pier.fnd.kind` / `res.pier.kind` / `res.ab.f.kind` / `res.ab.kind` → `P.found` → `"open"`.
4. **Component Shape Settings (`component_shapes`):**
   - Sanitize via `sanitize_component_shapes(component_shapes or geometry_3d.component_shapes or P.component_shapes or P.componentShapes or load_component_shape_settings())`.
   - Guarantees 1:1 sync of: `pier_wall_cutwater` (`semicircular`|`pointed`|`square`), `pier_cap_profile` (`curved`|`chamfered`|`flat`), `pier_col_collar` (`bool`), `abut_cap_profile` (`curved`|`chamfered`|`flat`), `footing_profile` (`sloped`|`stepped`|`flat`), `footing_abut_symmetry` (`asymmetric`|`symmetric`), `footing_edge_ratio`, `wing_wall_type` (`return_parallel`|`splayed_30`|`splayed_45`|`straight_90`|`l_shaped`|`none`), `return_wall_bottom` (`sloped`|`stepped`|`full_depth`), `wing_slope_ratio`, `bearing_style` (`auto`|`elastomeric`|`pot_ptfe`|`spherical`), **`deck_camber_type` (`two_way`|`one_way_left`|`one_way_right`)**, **`deck_camber_pct` (`1.5–4.0`)**.
5. **Footpaths (`n_footpaths` ∈ `{0, 1, 2}`):**
   - **Canonical 3D Side Convention (locked across ALL 6 engines!):**
     - `0`: Crash barriers flush at both outer edges (`-W/2` & `+W/2`).
     - `1`: **1 Footpath on LEFT / U/S (`-W/2`) side** + Crash barrier inside it; RIGHT / D/S (`+W/2`) has Crash barrier ONLY!
     - `2`: Symmetric Footpaths on BOTH outer edges (`-W/2` & `+W/2`).

---

## 4. Complete 3-Bridge Permutation & Combination Verification Matrix

All 3 primary bridge types (`psci`, `tbeam`, `splate`) will be tested across the full orthogonal covering array of permutations across ALL 6 2D engines:

| Axis | Values Tested Across `psci`, `tbeam`, `splate` |
|---|---|
| **Bridge Type** | `psci` (PSC I-Girder), `tbeam` (RCC Bulb-T Girder), `splate` (Composite Steel Plate Girder) |
| **Spans** | `1` span (no pier — verify 0 phantom piers), `2` spans (pier `P1` at midpoint!), `3` spans (piers `P1`, `P2`) |
| **Pier Type** | `wall` (full-width solid wall), `multi` (2/3 circular columns), `single` (`circ` — 1 circular column!), `hammer` (elongated cutwater hammerhead stem + deep tapered cap) |
| **Pier Cutwater** | `semicircular` (curved capsule), `pointed` (60° prow hexagon), `square` (rectangular) |
| **Pier Cap Profile** | `curved` (concave OT arch), `chamfered` (45° linear taper), `flat` (rectangular) |
| **Pier Foundation** | `open`, `raft`, `pile`, `well` (independently from Abutment!) |
| **Abutment Type** | `wall` (cantilever wall), `spill` (spill-through columns), `counterfort` (`cfort` buttress ribs) |
| **Abutment Cap & Footing** | Cap: `curved`/`chamfered`/`flat`; Footing: `open`/`raft`/`pile`/`well` × `sloped`/`stepped`/`flat` |
| **Wing / Return Walls** | `return_parallel`, `splayed_30`, `splayed_45`, `straight_90`, `l_shaped`, `none` |
| **Deck Footpaths & Camber** | Footpaths: `0`, `1` (LEFT/U/S only!), `2`; Camber: `two_way`, `one_way_left`, `one_way_right` |
| **Skew & Girders** | Skew: `0°`, `15°`, `25°`; Girders: `3`, `4`, `5` |

Every single rendered permutation must satisfy:
- **0 DXF audit errors**, **0 out-of-border text**, **0 rebar protrusions**
- **1:1 Geometric Shape Match** between 3D Viewer, Stage-1 2D SVG, Standard GAD (`SH-01` + `SH-02` with **new `SECTION 2-2 AT PIER`**!), 3D→2D Projected GAD (with **new Pier Transverse Concrete Slice**!), Formal GFC (`SH01..SH04`), and Stage-3 Component 2D Drawings (`pile_pier`, `psc_abutment`, `pile_abutment`, `psc_gad_bearing`, `composite_steel_girder`)!
