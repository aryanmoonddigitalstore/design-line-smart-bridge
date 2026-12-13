# FOB Common Engineering, CAD, 3D & MIDAS Mistakes — Permanent Pre-Flight Checklist

**Document ID:** `AAKLAN-FOB-CHK-001`  
**Rule Basis:** `K-238` (Permanent Mistake & Research Ledger — read before editing any FOB engine, CAD sheet, 3D model, MIDAS builder, or UI).

---

## 1. Real-World FOB Engineering Mistakes Caught in Reference Files & Prior Versions
1. **FM-01 — Forgetting Pedestrian Dynamic Vibration (`f_v < 5.0 Hz` or `f_h < 2.5 Hz`):**
   - *Trap:* Legacy STAAD `.STD` models only checked static IS:800 stress & `L/400` deflection, ignoring lateral lock-in (`< 2.5 Hz`) and vertical walking resonance (`< 5.0 Hz`) on slender `>28 m` spans.
   - *Rule:* Always compute both `f_v` and `f_h` analytically AND extract live 3D modal frequencies from MIDAS Civil NX `EIGV`; flag `EN 1990 / SETRA / HIVOSS` peak acceleration comfort class (`I / II / III / IV`) whenever `f_v < 5.0 Hz` or `f_h < 2.5 Hz`.
2. **FM-02 — Missing `IRC:6 Cl. 222` Vehicle Collision Check on Median / Roadside Piers:**
   - *Trap:* Designing a slender median steel column (`SHS 180×180×8`) purely for gravity + wind without checking `1000 kN` longitudinal / `500 kN` transverse vehicular impact when offset `< 4.5 m`.
   - *Rule:* Always evaluate `IRC:6 Cl. 222` for median/roadside piers when `pier_road_offset_m < 4.5` and warn/require rigid crash barrier / protective RCC jacket up to `1.8 m` above road level.
3. **FM-03 — Ignoring Advertisement Hoarding / Side Cladding Wind Area (`IS:875 Pt.3`):**
   - *Trap:* Treating an FOB with `1.8 m` solid advertisement boards or louvers as an open tubular truss (`φ = 0.25`) underestimates wind overturning moment by `2.5–3.5×`!
   - *Rule:* Explicitly add hoarding/cladding projected area (`C_f = 1.3`) to lateral wind load `W_wind` in both analytical checks and MIDAS Civil NX `WIND_TRANS`.
4. **FM-04 — Non-Compliant Staircase & Universal Accessibility Geometry (`IRC:103` & `HG 2021`):**
   - *Trap:* Providing steep stairs (`R > 150 mm`, `T < 300 mm`, `> 12` risers without landing), omitting lifts/ramps, or placing a `1:12` ramp without intermediate resting landings every `5.0 m`.
   - *Rule:* Run explicit `IRC:103` & `Harmonised Guidelines 2021` compliance checks for every FOB (walkway width, road/OHE headroom, stair riser/tread/flight count, ramp slope & developed length, lift car/door/pit).
5. **FM-05 — Broken Excel `#REF!` Formulas in BOQ (`Sector-14` reference bug!):**
   - *Trap:* Real reference workbook `SECTOR-14-BOQ 24-07-2024.xlsx` had `#REF!` in `Cost Summary` because a linked sheet name had a trailing space (`"STAIRS "`).
   - *Rule:* Always validate every Excel formula target sheet/cell reference and assert zero `#REF!` / `#NAME?` strings in pytest!
6. **FM-06 — Mixing Foundation Types or Ignoring Escalator / Lift Pits:**
   - *Trap:* Hardcoding isolated open footings even on soft soils (`SBC < 100 kPa`) or forgetting the `1100 mm` Escalator RCC Pit (`200mm` slab / `230mm` wall) and `1500 mm` Lift RCC Pit.
   - *Rule:* Support `open_footing`, `combined_footing`, `raft`, and `bored_piles` (`IS:2911` pile capacity + pile cap) with automatic soil-SBC warning and full escalator/lift pit detailing.

## 2. Software, Launcher, 3D & CAD Safety Mistakes to Prevent
7. **FM-07 — Breaking Existing Road Bridge Tests When Adding Start-Screen Launcher:**
   - *Trap:* Showing a blocking modal launcher that hides `#inputs` / `#tabs` on raw page load could break legacy Road Bridge Playwright tests or direct `#road` links if not architected carefully.
   - *Rule:*
     - Support clean URL hash routing (`#road`, `#fob`, `#launcher`).
     - On clean initial visit (`/` with no hash and no saved choice), show the sleek full-screen **Bridge Suite Launcher** (`#dl-suite-launcher`) with crisp 1-click cards for **National & Highway Road Bridges** and **Foot Over Bridges (FOB) & Skywalks** (plus future module slots); clicking Road Bridges hides the launcher cleanly with zero DOM mutation of the protected Road Bridge workspace (`809,216 B` base HTML untouched!); clicking FOB opens the full-screen dedicated FOB workspace; and expose `window.DL_SWITCH_MODULE("road" | "fob" | "launcher")` + top-bar switcher pills!
     - Keep `#dl-btn-fob-studio` present & working so all existing `test_v6_32` and `test_v6_41` assertions pass `100%`!
8. **FM-08 — Breaking Legacy `test_v6_32` FOB Assertions:**
   - *Trap:* Changing `BOQ` sheet count from `10` or default ZIP sheet count from `5` without preserving backward-compatible API defaults would break `test_v6_32`.
   - *Rule:* Keep default `build_fob_boq_excel()` at exact **10 GMDA HSR sheets** (enriched internally with Ramp/Pile/Lift/MIDAS rows) and keep `/api/fob/drawings/zip` returning default 5 core GFC sheets unless `include_fabrication=True` (or dedicated `/api/fob/drawings/fabrication-zip` & sheet list) is requested — so BOTH legacy `5`-sheet tests AND new **8-Sheet Complete GFC + Shop Fabrication Pack** work seamlessly!
9. **FM-09 — MIDAS Civil NX FOB Model Connectivity & Units:**
   - *Trap:* Disconnected nodes (e.g., roof arch or staircase nodes not sharing joint IDs with truss nodes), missing `LTOM` mass for `EIGV`, or `KN/M` vs `N/MM` unit mismatch causes Civil NX singular matrix (`FATAL` error) or zero modal frequencies!
   - *Rule:* Verify 100% node connectivity, non-zero element lengths (`> 0.05 m`), valid `CONS` supports at every column base, `STYP (bSELFWEIGHT=True, SMASS=1)` + `LTOM` on `SIDL_DECK + 0.5*LL_PED`, and verify generated `.mct` & REST JSON payloads rigorously in unit tests!
10. **FM-10 — Vision-Audit Every Rendered FOB 3D View, 2D SVG, and DXF Sheet:**
    - *Rule:* Never assume FOB drawings or 3D meshes look right from code alone — render PNGs + Playwright Chrome screenshots of the Launcher, FOB 2D/3D views, MIDAS Checks tab, and Fabrication CAD sheets and audit them via Vision (`read_file`) before deploying!


## 3. Session Mistakes Caught & Permanently Fixed (`v6.85.0` — Logged per Rule K-238)
11. **FM-11 — Unescaped Backticks Inside JS Template Literal (`frontend/fob_studio.js`):**
    - *Mistake:* Wrote `` (`EIGV`) `` inside a backtick-delimited HTML template literal, causing `SyntaxError: Missing } in template expression`.
    - *Caught By:* Mandatory `node --check frontend\*.js` pre-flight gate.
    - *Permanent Rule:* Always use `<code>...</code>` (never raw backticks) inside JS template literals and ALWAYS run `node --check` on every edited `.js` file before browser testing.
12. **FM-12 — Stale Async Response Race in Preset Switch & CAD Sheet Tabs (`frontend/fob_studio.js`):**
    - *Mistake:* Switching presets (`runAnalyze`) or clicking a second CAD sheet (`loadSheetPreview`) while an earlier request (`FOB-SUP-01` or prior preset) was in flight allowed the slower earlier response to overwrite the newer view!
    - *Caught By:* Live Vision inspection of `03_fob_cd_chowk_2d.png` (showing `27.47m` Raheja Mall briefly under `CD Chowk` sidebar) and Playwright E2E `FOB-FAB-01` selector timeout.
    - *Permanent Rule:* Every async render/fetch handler in FOB & Bridge frontends MUST use a monotonic sequence guard (`const seq = ++F.reqSeq; ... if (seq !== F.reqSeq) return;`) so stale responses are discarded unconditionally.
13. **FM-13 — White-on-White `ACI=7` Text/Borders in `fob_dxf_engine.py` Preview:**
    - *Mistake:* `Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.COLOR_SWAP_BW)` inverted `ACI=7` (black on white) to white on white, making titleblocks, borders, and `TEXT_TITLE`/`TEXT_NOTE` invisible in rendered PNG/PDF previews.
    - *Caught By:* Mandatory Vision audit of `07_fob_fab01_sheet.png` and `08_fob_fab02_sheet.png`.
    - *Permanent Rule:* Always use `Configuration().with_changes(background_policy=BackgroundPolicy.WHITE)` (never `COLOR_SWAP_BW` on white background) and visually verify rendered PNG/PDF sheets with Vision!

## 4. Deep Multi-Angle 3D Visual Audit Mistakes Caught (`v6.86.0` — Rule K-238 & K-239)
14. **FM-14 — Stick-Figure Stairs & Escalators With Zero Steps, Zero Mid-Landing, Zero Handrails & Truss-Blocked Entries:**
    - *Mistake:* Initial `fob_3d_viewer.js` drew staircases as 2 bare inclined sticks and escalators as 1 orange rod — NO actual `300×150mm` stepped treads/risers, NO mid-height resting landing with 4-column braced tower, NO dual `760/900mm` pipe handrails + balusters, NO sloped stair canopy, and NO truss-web opening at the landing entry (truss diagonal blocked pedestrians entering the stairs!).
    - *Permanent Rule:* Every 3D FOB staircase MUST render true multi-flight geometry: Upper Landing portal opening (unobstructed!) → Upper Flight with real `300×150` treads/risers + side stringers → Mid-Landing (`H/2`) on 4 braced columns + pedestals + footings → Lower Flight (straight OR 180° folded for `U_plan`!) → Dual handrails + toe-guard + sloped arched/pitched stair canopy. Every escalator MUST render full steel truss chassis + stepped moving treads + glass/SS side balustrades + black curved moving handrail loop + upper landing seat + lower 1100mm concrete pit!
15. **FM-15 — Detached Floating Green Accessible Ramps With Zero Columns & Narrow Chopstick Width:**
    - *Mistake:* Accessible ramp was placed `2.8 m` horizontally detached from the FOB landing with zero connecting deck, zero support columns under the mid-landing or slope, and `0.36 m` narrow rods instead of a `1.5–1.8 m` wheelchair walkway!
    - *Permanent Rule:* Every accessible ramp MUST connect flush to the FOB end landing with a real entry deck, render full `ramp_width_m` (`1.5–1.8 m`) non-slip ramp deck + twin side stringer beams + `100mm` wheel-kerb + dual handrails (`760/900mm`) + balusters, fold cleanly with intermediate `>=1.5 m` resting landings (`1:12` / `1:15` / `1:20`), and stand on full steel columns + concrete pedestals + footings/piles down to foundation depth!
16. **FM-16 — Flat Floating Orange Board for Canopy Roof (Hovering Unconnected Above Skywalk / Steel Box / Truss):**
    - *Mistake:* `addBox(root, 0, H_rf, 0, ...)` drew a flat disconnected orange slab hovering in thin air above the truss, L-Skywalk arm, and Steel Box/Plate Girder with zero curved arch rafters, zero purlins, and zero supporting canopy stanchions!
    - *Permanent Rule:* Render true curved cylindrical/parabolic arched canopy sheets (`arch_galvalume` / `polycarbonate_skylight`) or pitched gable roofs (`pitched_sheet`) resting directly on curved SHS arch rafters (`SHS 100×100×6`), 5 longitudinal purlins (`SHS 80×80×5`), and vertical canopy stanchions rising cleanly from the top chord / girder / skywalk deck!
17. **FM-17 — Glass Lift Shaft Colliding With Escalator & Missing Cabin / Mullions / Doors / Roof / Lobby:**
    - *Mistake:* In `inline_split` and `H_plan`, the glass lift shaft was hardcoded at `lz = -(hB + 2.0)` right in the path of the North escalator, causing a direct 3D collision, and rendered as an empty blue box with zero horizontal framing mullions, no lift cabin, no doors, no machine-room cap, and no landing walkway bridge!
    - *Permanent Rule:* Coordinate all 4 access elements (`Stairs`, `Escalators`, `Ramps`, `Lifts`) via a deterministic clash-free end-landing layout allocator per `layout_plan` (`H_plan`, `I_plan`, `inline_split`, `U_plan`, `Z_plan`, `L_skywalk`); render lift shafts with full steel mullion frame, glazed panels, internal illuminated lift car, sliding doors at Ground & Deck levels, canopy cap, 1500mm RCC pit, and flush lobby bridge to the FOB deck!
18. **FM-18 — Opaque Ground Plane Burying All Footings, Piles, Plinth Beams & Pits + Median Pier Directly on Asphalt Markings:**
    - *Mistake:* A tiny solid opaque gray ground box clipped the stairs/ramps at its edge, completely hid all footings/bored piles/pile caps/pits underground, had zero footpaths/kerbs/median island, and had no X-Ray ground transparency or underground inspection view!
    - *Permanent Rule:* Size the ground/highway context dynamically to enclose all stairs/ramps/skywalk with generous margin; add raised highway kerbs, pedestrian footpaths, dual-carriageway asphalt lanes, a concrete median island + `1.8m` `IRC:6 Cl. 222` RCC crash-barrier jacket around median piers, and provide an interactive **X-Ray Ground / Subsurface Mode** + **Underground Foundation Camera** revealing true-scale footings, pedestals, plinth beams, bored piles, pile caps, escalator pits, and lift pits!
19. **FM-19 — Missing Pedestrian Safety Railings, OHE 25kV Protective Screen, Base Plates & True Section Profiles:**
    - *Mistake:* Bowstring Arch, Cable-Stayed, Steel Box, Plate Girder, and L-Skywalk arms had ZERO pedestrian safety railings along the walkway; railway 25kV OHE crossings had no `2.1 m` protective solid/mesh screen; column bases had no steel base plates (`BP1/BP2`) + stiffeners + anchor bolts; `CHS` pipes rendered as square boxes; and `Plate Girder` / `Steel Box` rendered as featureless black blocks!
    - *Permanent Rule:* Render continuous `1.2 m` tubular handrails (`760/900/1200mm` + balusters + `100mm` toe-guard) along every open deck edge (upgraded to `2.1 m` OHE screen on `railway_25kv_ohe`), true cylindrical meshes for `CHS` sections, true I-beam flange/web/stiffener geometry for `plate_girder` / `composite_deck`, true trapezoidal box geometry for `steel_box`, true precast U/I concrete girders for `psc_rcc_girder`, base plates + gusset stiffeners + anchor bolts on pedestals, and real parsed section dimensions (`b_mm × h_mm`)!
20. **FM-20 — Unskewed Deck / Roof / Hoarding / Access Wings on Skewed FOBs (`skew_deg > 0`):**
    - *Mistake:* Only truss nodes shifted by `z * tan(skew)` while the deck slab, roof, hoarding, and access wings stayed unskewed (`0°`), causing jagged overhanging corners.
    - *Permanent Rule:* Build skewed deck slabs, roof panels, and transverse framing as true parallelogram/extruded meshes matching exact `x_skew(z) = x + z * tan(skew)` and anchor every end-access element to the true skewed landing edge!
21. **FM-21 — Unexposed `support_type` (`single_median_pier` / `rcc_pier`) & Missing 3D↔2D↔CAD↔MIDAS Sync:**
    - *Mistake:* `support_type` was missing from the FOB sidebar UI, ignored in 3D/2D/MIDAS (`single_median_pier` hammerhead T-pier & `rcc_pier` rendered as twin steel X-braced columns), `U_plan` was not differentiated from `I_plan`, L-Skywalk had zero truss/railings/intermediate piers, `FOB-SUP-01` & `Sec B-B` ignored non-truss structural types, and Pure 3D DXF omitted stairs/ramps/lifts/canopy/railings/plinth beams!
    - *Permanent Rule:* Expose `support_type` in the FOB sidebar and synchronize ALL 9 structural types, 6 plan layouts (`H/I/inline_split/U/Z/L_skywalk`), 3 support types (`twin_braced_portal` / `single_median_pier` / `rcc_pier`), and 3 foundation systems (`open_footing` / `raft` / `bored_piles`) 1:1 across 3D WebGL, Live 2D SVGs, 8-Sheet CAD, Pure 3D DXF, and MIDAS Civil NX!
22. **FM-22 — Checking Only 1 Isometric 3D Screenshot Instead of Multi-View & Close-Up Audit:**
    - *Mistake:* In `v6.85.0`, only a single zoomed-out Bowstring Arch 3D screenshot was visually inspected, missing stick-figure stairs, floating ramps, flat hovering canopy, lift-escalator collision, and featureless steel box girders!
    - *Permanent Rule:* Before shipping ANY FOB 3D or CAD update, ALWAYS capture and Vision-audit a full multi-angle gallery (Isometric, Elevation, Top Plan, Portal End, Access Close-Up, Subsurface X-Ray Foundations, plus multiple FOB types & layouts) — ZERO floating parts, ZERO clashes, ZERO missing railings/landings/columns!
