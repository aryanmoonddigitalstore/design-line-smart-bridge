# PSC I-Girder Bridge — Complete 5-Component, 15 Named Native AutoCAD Sheets, 124/124 Bar Marks & Dual Check Reference (v6.66)
Code_Ref: IRC:112-2020 | IRC:78-2014 | IRC:83 Part-IV | IS:2502 | SP:34 | IRC:SP:114-2018

## 1. Strict Specific Component Shape ↔ 3D ↔ 2D Compatibility Matrix
Every 3D Rebar Cage and every Native 2D AutoCAD R2018 Sheet is shape-locked so steel bars NEVER mismatch concrete geometry:

| Component ID | Supported Specific Shape & Template IDs | Native 2D Named Sheets | 2D↔3D Bar Marks | Incompatible Shapes ("Coming Soon") |
|---|---|---:|---:|---|
| `psci_girder` | 3-Zone Bulb-I Precast PSC Longitudinal Girder (`PI-01..PI-04`, `psc_girder_profile="3zone"`) | **4 Sheets** | **29 + `PT1`** | Non-`psci` bridge types, non-3-zone profiles |
| `cross_girder` | Cast-in-Situ PSC End (`CG-01`) & Intermediate (`CG-03`) Cross Girders | **3 Sheets** | **26** (`13` End + `13` Int) | Non-`psci` bridge types |
| `solid_slab` | PSC Composite Cast-in-Situ Deck Slab + M40 Crash Barrier (`SL-06`) | **2 Sheets** | **14 + `CB1, CB2`** | Solid Slab Bridge (`type="slab"`, `SL-01..05`) |
| `abutment` | Solid Wall Abutment + Parallel Tapered Return Walls + Sloped Open/Raft Footing (`AB-01 + OF-01`, `foundAbut="open"/"raft"`, `wing_wall_type="return_parallel"`, `footing_profile="sloped"`) | **3 Sheets** | **55** | Pile/Well Abutments, Spill-Through (`AB-04`), Splayed 30°/45° Wings, Flat/Stepped Footings |
| `psc_gad_bearings` | PSC I-Girder Full-Bridge GAD & Spherical/Elastomeric Bearings (`PSC_GAD_SPHERICAL`) | **3 Sheets** | Bearing Force Matrix (`FX/TG/LG/FR`) | Non-`psci` bridge types |
| **TOTAL** | **Complete PSC I-Girder Bridge (Wall Abutment + Open Raft)** | **15 Named Sheets** | **124/124 Bar Marks** | All other bridge/component shapes cleanly show `"Coming Soon"` |

## 2. All 15 Named AutoCAD R2018 Sheets (Exact `sheet_id` Directory)
1. **Component #1 — PSC Longitudinal Girder (`psci_girder`, 4 Named Sheets):**
   - `01_L_Girder_Concrete_Dimensions`: Longitudinal Elevation, Half Top/Bottom Plans, End/Taper/Mid Cross-Sections, 3-Zone Concrete Dimensions.
   - `02_L_Girder_Reinforcement_Details`: Full Longitudinal Rebar Elevation, Section A-A..E-E, Web Half Plan, IS:2502 Schedule of all Girder Marks (`a1..m1`).
   - `03_L_Girder_Prestressing_Cable_Profile`: Symmetric Parabolic Cable Profiles (`C1..C6`), Exact Ordinates & Angles Table, Anchorage Pocket Geometry.
   - `04_L_Girder_End_Block_Anchorage_Zone`: End-Block Bursting & Spalling Reinforcement (`1, 1a, 2, 2a, 3, 4, 5, M1, SP20`) & Helical Spiral Details.
2. **Component #2 — Cross-Girder & Diaphragm (`cross_girder`, 3 Named Sheets):**
   - `01_Cross_Girder_Concrete_Dimensions`: End & Intermediate Cross-Girder Elevation, Sections 1-1/2-2, 100T Jacking Pad Detail "X".
   - `02_End_Cross_Girder_Reinforcement_Details`: End Cross-Girder Full Elevation, Sections, Jacking Pad Mesh `m2`, 13-Bar Schedule (`c1..c6, m2`).
   - `03_Intermediate_Diaphragm_Reinforcement_Details`: Intermediate Diaphragm Elevation, Precast Ear Stirrups `i4a`, Cross-Links `i5`, 13-Bar Schedule (`i1..i5`).
3. **Component #3 — Deck Slab & Crash Barrier (`solid_slab`, 2 Named Sheets):**
   - `01_Deck_Slab_and_Superstructure_Concrete_Dimensions`: Cambered Deck Cross-Section, Plan, Expansion Joint Recess & Thickened Overhang Lip, IRC:5 Crash Barrier.
   - `02_Deck_Slab_Reinforcement_Details`: Top & Bottom Half Plans, Sections A-A..E-E (Overhang Hairpins `d7/d7a`, Cranked `d4a`, Edge U-Hairpin `d8`), 14-Bar Schedule (`d1..d8`) + IRC:112 Lap Zone.
4. **Component #4 — Abutment, Open Raft, Return Walls, Dirt Wall & Stoppers (`abutment`, 3 Named Sheets):**
   - `01_Abutment_Concrete_Dimensions_and_Stoppers`: Section A-A, Plan, Pedestals, Transverse & Longitudinal Seismic Stoppers, Approach Corbel, Tapered Return Walls.
   - `02_Abutment_Footing_Shaft_Cap_Reinforcement`: Sloped Open Raft Footing (`f1..f7`), Shaft (`s1..s4`), Abutment Cap (`c1..c5`), Dirt Wall & Approach Bracket (`d1..d8`) + Schedules.
   - `03_Return_Wall_Stoppers_Pedestals_Reinforcement`: Tapered Return Walls + 45° Corner Haunches (`r1..r11`), Transverse Stoppers (`Ts1..Ts4`), Longitudinal Stoppers (`Ls1..Ls4`), Pedestals (`P1..P3`), Serpentine Meshes (`m1, m2`) + Schedules.
5. **Component #5 — Full-Bridge GAD & Spherical Bearings (`psc_gad_bearings`, 3 Named Sheets):**
   - `01_Bridge_GAD_Elevation_Plan_and_Girder_Sections`: Full Elevation, Half Top/Bottom Plan, Support & Mid-Span Superstructure Cross-Sections.
   - `02_Bridge_Geometry_Levels_and_Foundation_Layout`: Pier/Abutment Foundation Layout, Hydraulics/Scour/FRL/HFL/Bed RL Schedule, Approach Slabs.
   - `03_Spherical_Bearing_Layout_and_Force_Schedule`: IRC:83 Part-IV Bearing Articulation Plan (`1 FX, TG, 1 LG, FR`), Vertical/Horizontal ULS & SLS Forces, Longitudinal/Transverse Movements & Rotations.

## 3. Complete 124/124 Bar Marks Registry (100% Synced in 2D Sheets, 3D BIM DXFs & Live WebGL 3D)
- **PSC L-Girder (29 marks + `PT1`):** `a1, a2, a3` (zoned web stirrups), `b1, c1` (deck shear connectors), `d1, d2, d3` (top flange bars & stirrups), `e1, e2, e3` (end/taper/mid top bars), `g1, h1, i1` (web horizontal/side-face bars), `j1, j2, j3` (bottom bulb longitudinal & confinement), `k1, k1a` (web cross-links), `m1` (bearing serpentine mesh), `1, 1a, 2, 2a, 3, 4, 5` (end-block anchorage zone), `M1` (bursting mesh), `SP20` (helical anchorage spirals), `PT1` (parabolic post-tensioning cables).
- **Cross-Girder & Diaphragm (26 marks):**
  - End-XG (13): `c1, c1a, c2` (top), `c3, c3a` (bottom main), `c4, c4a, c4b, c4c` (web side-face), `c5, c5a` (bay & jacking stirrups), `c6` (staggered 180° horizontal web cross-links), `m2` (100T jacking pad serpentine mesh).
  - Int-XG (13): `i1, i1a` (top), `i2, i2a, i2b, i2c` (bottom main), `i3, i3a, i3b, i3c` (web side-face), `i4` (bay stirrups), `i4a` (precast ear stirrups), `i5` (staggered 180° horizontal web cross-links).
- **Deck Slab & Crash Barrier (14 marks + `CB1, CB2`):** `d1` (top trans.), `d2, d2a, d2b` (top long. full/end/mid), `d3` (bot trans.), `d4` (bot long.), `d4a` (cantilever end overhang cranked), `d5, d5a` (crash barrier edge top/bot), `d6, d6a` (expansion-joint thickened lip full/inner), `d7, d7a` (expansion-joint C-hairpins in bays & over girders), `d8` (cantilever edge U-hairpin), plus `CB1` (profiled crash barrier stirrups) & `CB2` (8 longitudinal bars/side).
- **Abutment, Open Raft, Return Walls, Dirt Wall & Stoppers (55 marks):**
  - Open Raft Footing (9): `f1, f2, f2a, f3, f4, f4a, f5, f6, f7`.
  - Abutment Shaft (7): `s1, s1a, s1b, s2, s3, s3a, s4`.
  - Abutment Cap (5): `c1, c2, c3, c4, c5` (8-leg closed stirrups).
  - Dirt Wall & Approach Corbel (8): `d1, d2, d3, d4, d5, d6, d7, d8`.
  - Tapered Return Walls × 2 (13): `r1, r2, r2a, r3, r3a, r4, r5, r6, r7, r8, r9, r10, r11` (incl. 45° inner corner haunches & through-thickness ties).
  - Seismic Stoppers, Bearing Pedestals & Meshes (13): `Ts1..Ts4` (transverse stoppers), `Ls1..Ls4` (longitudinal stoppers), `P1..P3` (pedestals), `m1` (550×550 pedestal mesh), `m2` (450×450 jacking mesh).

## 4. Dual Concrete & Steel Verification Workflow (Preliminary & Post-MIDAS)
- **Step 1 (Preliminary Check):** Run `run_dual_concrete_steel_check(phase="preliminary")` to audit concrete dimensions/grades (`Dman, bw, ds, abT, fckG/fckD/fckS`) and every bar's `Ast_prov` vs `Ast_req` before MIDAS.
- **Step 2 (Post-MIDAS Check):** After Stage-2 Civil NX FEA completes, run `run_dual_concrete_steel_check(phase="post_midas")` to verify concrete & steel against exact 3D FEA forces.
- **Step 3 (Transparent User-Editable Fix & Full App Cascade):** Apply either auto-recommended fixes or user-chosen bar dia/spacing/count via `apply_dual_check_fix(...)` — every change propagates 1:1 into Stage-1 BOQ, Rebar Studio 3D, Full-Bridge 3D Viewer, all 15 Named 2D AutoCAD DXFs/PDFs, and Master BBS CSV!
