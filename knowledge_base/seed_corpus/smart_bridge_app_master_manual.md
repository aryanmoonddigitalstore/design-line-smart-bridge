# Design Line Smart Bridge Studio v6.69 — Complete Master App & Operations Manual
Code_Ref: IRC:5 | IRC:6 | IRC:78 | IRC:83 | IRC:112 | IRC:22 | IRC:24 | IRC:SP:13 | IRC:SP:114 | IS:2502 | SP:34 | MoRTH

## 1. Complete 4-Stage Studio Overview (Pure Consultancy Workflow — Aaklan Infra Consultancy)
Design Line Smart Bridge Studio (`v6.69`) runs an integrated end-to-end civil bridge engineering workflow:
1. **Stage 1 — Survey-Driven Preliminary Design & Dual Check (Preliminary Concrete + Structural Steel + Rebar):**
   - Evaluates **12 IRC Highway Bridge Types** (`slab`, `tbeam`, `psci`, `box`, `splate`, `sbox`, `truss`, `boxb`, `arch`, `extra`, `cs`, `susp`) across Crossing/Survey Profile, Hydraulics & Scour, Approaches, Deck Geometry & Skew, Borehole Logs, Substructure/Foundations/Bearings, Materials/Exposure, and MIDAS Smart Defaults.
   - Includes **Preliminary Concrete, Structural Steel & Bar-by-Bar Rebar Check Panel (`Dual Check`)**: transparently checks concrete dimensions/grades (`Dman, bw, ds, fckG/fckD/fckS, fciRatio, pierD, abT, pfD, pfN, afDf, afT`), structural steel grades/plates (`steelGrade E250-E450, CS2 LTB, Web Shear Buckling, IRC:22 Shear Studs, Fatigue, Truss Member P-M` with editable `stWebThkMm/stTopFlgWMm/stTopFlgThkMm/stBotFlgWMm/stBotFlgThkMm`), PSC Prestress Transfer (`0.50·fci`) & SLS Rare (`0.48·fck`), AND every bar mark (`dia`, `spacing/count`, BOTH end-zone & mid-zone stirrup pitch, IRC:112 / IRC:78 compliance warnings) with instant 3D/2D/BOQ cascade!
2. **Stage 2 — Live MIDAS Civil NX 3D FEA & Post-MIDAS Dual Check:**
   - Builds 1:1 full-3D hybrid FEA models (`PLATE` deck + eccentric girders + 3D `SOLID` substructure + twin simply-supported pier bearings + `NSPR` springs strictly below IRC:78 Scour MSL + `STYP bSELFWEIGHT=True, SMASS=1`, 1-pass default / max 2 smart passes).
   - **Post-MIDAS Concrete, Structural Steel & Rebar Check Panel (`Dual Check`):** Strictly reads live verified MIDAS Civil NX per-component checks (`girder_stress`, `psc_transfer_stress`, `slab_stress`, `pier_strength`, `pier_foundation`, `abut_foundation`, `steel_verification`) & `BEAMFORCE` `segment_ast_audit` / uploaded `MIDAS IRC:112 Ast_req` (cleanly isolated from Stage-1 Preliminary), checks every bar mark (unit-exact `mm²` vs `mm²/m`, end & mid-zone stirrups, PT + untensioned rebar dual check, `SL-06` `d1/d3`, `OF-01` `f4` heel top mat, `PL-01` `PP1 >= 0.4% Ag`, `CR-01` `0.8%-4.0% Ag`), and cascades fixes directly to Stage-1 BOQ, 3D Rebar Studio, Full-Bridge 3D Viewer, and all 15 Named 2D Sheets!
3. **3D Rebar Template Studio & Paired 3D+2D Bundle Manager (`Rebar Templates` Tab):**
   - Interactive Three.js WebGL 3D cage viewer + **55+ Verified Builtin Templates** (`PI-01..04`, `CG-01..04`, `SL-01..06`, `AB-01..04`, `OF-01..04`, `TB-01..05`, `PB-01..04`, `BX-01..04`, `PC-01..04`, `PR-01..04`, `CR-01..04`, `PL-01..04`, `WL-01..04`).
   - **100% 2D ↔ 3D Native Rebar Cages (`124/124` Bar Marks):** On shape-compatible PSC I-Girder components, renders the EXACT 100% 2D-matched 3D rebar cage (`29+PT1` L-Girder, `26` Cross-Girder, `14+CB1/CB2` Deck Slab, `55` Abutment + Open Raft) with `✓ 100% 2D↔3D Native Cage` badge and `0` protrusions!
   - **`📊 Segment Ast` Tab:** Verifies BOTH bottom tension steel (`Ast_req` vs `Ast_prov`) AND top mat / Open Footing sloped depth envelope steel (`Ast_req Top` vs `Ast_prov Top`) station-by-station!
   - **Dedicated `✦ Template AI`:** Edits/creates bar arrangements via `Bar Line + Array Path + Gap` (`define_rebar_spray_template`) with live 3D visual feedback.
4. **Stage 3 — Final Native AutoCAD R2018 2D Drawings, White A1 PDFs, 15-Sheet Master ZIP & Handover Pack:**
   - **5 Shape-Locked Native PSC Bridge Components -> 15 Named 2D AutoCAD R2018 `.dxf` Sheets + 5×3D BIM `.dxf` + Crisp White A1 Vector `.pdf` + 124-Bar Master IS:2502 BBS `.csv` + Spherical Bearing Force Schedule** (`15-Sheet Master Pack .zip`).
   - **Strict Specific Component Shape Binding:** Only renders Native 2D sheets when the active concrete & rebar shape matches 1:1 (`PI-01..04`, `CG-01/CG-03`, `SL-06`, `AB-01 + OF-01`, `PSC_GAD_SPHERICAL`); non-matching shapes cleanly show `"Native 2D AutoCAD Drawing for this Specific Component Shape — Coming Soon"`.
   - **Complete Bridge Handover Pack (.zip):** Exports `3D Concrete & Rebar BIM .dxf` + `bridge_3d_handover.json` + live MIDAS Civil NX analysis + CIM V210 IFC/CSV files.

## 2. Component Shape Settings (`⚙ Settings -> Component Shapes`)
Controls concrete 3D/2D shapes globally via `window.DLComponentShapes`:
- `psc_girder_profile`: `"3zone"` (3-Zone Bulb-I End Block + Taper + Mid I — Native 2D supported!) vs uniform/other profiles.
- `footing_profile`: `"sloped"` (Sloped Open/Raft Footing — Native 2D `AB-01 + OF-01` supported!) vs `"stepped"` / `"flat"` (Coming Soon).
- `wing_wall_type`: `"return_parallel"` (Parallel Tapered Return Walls — Native 2D `AB-01` Sheet 3 supported!) vs `"splayed_30"` / `"splayed_45"` / `"none"` (Coming Soon).
- `abut_cap_profile`: `"curved"` / `"flat"`; `abut_seismic_stoppers`: `true` / `false`.
- `pier_cap_profile`: `"curved"` / `"hammer"` / `"flat"`.

## 3. Workspace Tabs & Navigation Keys (`switch_tab`)
- `checks` (Stage-1 IRC Checks + Preliminary Dual Check + Pro P-M Plot)
- `loads` (IRC:6 Loads, Footpath LL, Buoyancy, Seismic)
- `found` (Pier vs Abutment Foundations, Founding RL Schedule, Plan/Section)
- `fix` (Auto-Correct & Multi-Option Optimizer)
- `summary` (Design Summary & Support Levels Schedule)
- `cost` (BOQ, Approach Slab, Rate Analysis)
- `rates` (SOR Rates Reference — J&K PW(R&B) Jammu SOR / Haryana HSR)
- `compare` (Compare Design Options A–D)
- `rebar_tpl` (Full-Width 3D Rebar Template Studio + Paired 2D Sheets + `📊 Segment Ast` + `✦ Template AI`)
- `midas` (Stage-2 Live MIDAS Civil NX + Post-MIDAS Dual Check + Stage-3 Native 15-Sheet Drawings & Handover Pack)
- `kb` (Indexed SQLite FTS5 Knowledge Base & Upload Custom Codes/SORs)

## 4. Multi-Provider AI, Voice & Cloud Multi-User Mode
- **AI Providers (`⚙ Settings`):** Supports **Anthropic Claude (`claude-opus-5-5` / configured model)**, **DeepSeek**, and **Gemini** (automatic fallback chain with zero API key exposure).
- **Voice Controls:** Both Main Bridge AI and Rebar Template AI support `🎙 Speak` (Hindi/English voice input), `🔊 Listen`, and `🔊 Auto` read-aloud.
- **Super Instructions (`⚡ Rules`):** Unlimited highest-priority custom user instructions per AI scope (`main_ai`, `template_ai`, `report_ai`).
- **Cloud Mode (`https://bridge.aakalaninfra.com`):** Full authentication gate + per-user isolated storage (`/data/user_stores/<user_id>/`) for rebar templates, MIDAS forces, and component template bundles.

## 5. RCC T-Girder Superstructure & Shared Pile/Wall Substructure Engines (`v6.68.0 — K-217`)
Four 100% variable-driven Native AutoCAD R2018 2D + Connected 3D Rebar Cage engines built from vector DXF & zoomed 4-part/8-part vision research:
1. **RCC Bulb-T / Precast Composite T-Girder Superstructure (`tbeam_3g`, `TB-01..TB-05` — 4 Named 2D Sheets + 22-Mark 3D Cage):**
   - `01_TGirder_GAD_and_Concrete_Dimensions`: 3-Zone Bulb-T profile (Solid End Block + Taper + Mid Bulb-T), Multi-Girder GAD (3/4/5 girders), Table-1 Parabolic Camber, and 4×12.7mm Figure-8 Lifting Hooks at bearings.
   - `02_TGirder_Longitudinal_Rebar_and_Sections`: 19 Longitudinal Girder Bar Marks (`01..13a`), Row-1 + Curtailed Row-2 (`02/2a/2b`) with IRC:112 Cl.15.2.3 development length, Hourglass bottom links (`05/5a`), Inverted-Hourglass top links (`12/12a`), 180° hairpins (`13/13a`), Web X-Cross `1500 mm` lap (`09`), `8Ø` Mesh Type-A & `32Ø` spacers.
   - `03_TGirder_CrossGirder_and_EndDiaphragm`: 13 End Diaphragm / Cross Girder marks (`1..11a`), 2-layer `8Ø` Jack Meshes, and `100t` jacking pockets.
   - `04_TGirder_DeckSlab_and_CrashBarrier`: 18 Deck Slab + M40 New Jersey Crash Barrier marks (`1..15`) with staggered `600 mm` laps and thickened expansion-joint end slab (`Section D-D`).
   - APIs: `/api/components/tbeam_3g/bar-registry`, `/export-sheet-dxf`, `/export-sheet-pdf`, `/export-native-zip`, `/rebar-3d-cage`, and `/api/components/tbeam_complete_bridge/export-master-pack-zip`.
2. **Shared Chloroprene Elastomeric Bearing & Pedestal (`elastomeric_bearing`, `BR-02` — Shared for BOTH `tbeam` & `psci`):**
   - `01_Elastomeric_Bearing_Pedestal_and_Meshes`: Exact IRC:83 Part-II lamination height `H = 2*t_cov + n_p*t_p + (n_p-1)*t_e`, Chloroprene properties table, Epoxy Resin Mortar bedding (`6–25 mm`), pedestal concrete & `8Ø@75` Bearing/Jack Meshes (4-mark 3D cage, `0` protrusions).
3. **Shared Bored Pile + Pile Cap + Wall-Type Abutment + Solid Return Wall + Dirt Wall + Flared Cap + Approach Corbel (`pile_abutment` / `abutment` with `foundAbut="pile"`, `AB-02 + PF-01` — Shared for BOTH `tbeam` & `psci`):**
   - `01_Abutment_Pile_and_PileCap_Rebar`: `3×N` bored pile group (`PG1/PG3`), 8-mark pile & pile-cap schedule, spiral links & master rings.
   - `02_Wall_Abutment_ReturnWall_DirtWall_Rebar`: 30-mark Wall Abutment + Solid Return Wall + Flared Cap (`6-leg trapezoidal stirrups`) + Dirt Wall + `Detail Y` Approach Corbel + `300×300` corner haunch diagonal bars (`29/30`) + staggered `Lvl G/H` cross-links (19-mark 3D cage, `0` protrusions).
   - **Shared PSC Integration:** Setting `foundAbut="pile"` on a **PSC I-Girder** bridge (with `AB-02` or default) automatically unlocks `AB-02 + PF-01` in 2D live sync, 3D Rebar Studio, and Complete Bridge Master ZIP export while keeping `AB-01 + OF-01` strictly shape-locked for Open/Raft Footings!
4. **Shared Bored Pile + Pile Cap + Semicircular-Cutwater Wall Pier + Flared Pier Cap (`pile_pier` / `pier_rect` / `pier_cap` / `pile_cap`, `PR-01 + PF-02` — Shared for BOTH `tbeam` & `psci` Multi-Span Bridges):**
   - `01_Pier_Pile_and_PileCap_Rebar`: `2×N` bored pile group (`PG2/PG4`), 8-mark pile & pile-cap schedule.
   - `02_Wall_Pier_Cutwater_and_Flared_PierCap_Rebar`: Semicircular-cutwater stadium Wall Pier (`4` shaft marks + stadium hoops + staggered cross-links) + Flared Pier Cap (`8` cap marks + 6-leg trapezoidal stirrups) + dual bearing pedestals (14-mark 3D cage, `0` protrusions).

## 6. Composite Steel Plate Girder Bridge Engine (`v6.69.0 — K-218`)
100% variable-driven Native AutoCAD R2018 2D + Connected 3D Rebar & Steel Frame Engine for **Composite Steel Plate Girder Bridges (`splate` / `sbox`, `CSG-01`)**, synced live with Dual Check Steel Plate variables (`steelGrade`, `Dman`, `stWebThkMm`, `stTopFlgWMm`, `stTopFlgThkMm`, `stBotFlgWMm`, `stBotFlgThkMm`) & Shared Pile/Open Substructure:
1. **`01_Composite_Bridge_GAD_Elevation_Plan_and_Sections`:** Multi-span Longitudinal Elevation (`SEC 1-1` with vertical stiffeners, field splices, `3500×300 M30` approach slabs, `100Ø` weep holes `@1.0m`), Top Roadway & Structural Framing Plan, Transverse Support Section (`SEC 4-4` with bolted End Jacking Cross-Girder, `CL JACK = 700 mm`, POT-PTFE bearings, shear studs, footpath utility ducts) & Midspan K-Frame Section (`SEC 5-5`), POT-PTFE Bearing Schedule (`IRC:83-III`), & 14 General Notes.
2. **`02_Composite_Steel_Girder_Elevation_Splices_and_Bracing`:** Half-Span Steel Plate Girder Fabrication Elevation, Enlarged I-Girder Cross-Section (`8 mm` SAW fillet welds), Enlarged **M24 HSFG Gr. 8.8 Bolted Field Splice** (Web 2-plate grid + Flange Outer/Inner Cover Plates, SA 2.5 faying), **Headed Shear Stud (`22Ø×150`, `IRC:22`)** zoned pitch detail, **Parabolic Shop Pre-Camber Diagram & Table**, and Full Structural Steel Weight Schedule (`MT/span`).
3. **`03_Composite_Deck_Slab_and_Crash_Barrier_Rebar`:** Complete **18-Mark Composite RCC Deck Slab & M40 Crash Barrier Reinforcement (`1..15`)** (`SEC B-B` over steel girders with `2.5%` cross-slope & V-haunch ties `6`, Half Top/Bottom Plan with K-185 tracks, `SEC D-D` Strip-Seal thickened end slab, M40 Crash Barrier, and Staggered `600 mm` Lap `K×40Ø`).
4. **APIs & 1-Click Complete Bridge Master Pack:** `/api/components/composite_steel_girder/bar-registry`, `/export-sheet-dxf`, `/export-sheet-pdf`, `/export-native-zip`, `/rebar-3d-cage`, and `/api/components/composite_steel_complete_bridge/export-master-pack-zip` (auto-bundles Shared Pile/Open Abutment + Shared Cutwater Wall Pier + Unified Steel & Rebar Master BBS CSV!).
