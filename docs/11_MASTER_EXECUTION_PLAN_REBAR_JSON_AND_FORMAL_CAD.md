# Master Execution Plan — Python `IRC:112 / IRC:22` Rebar Engine, Single Source of Truth JSON & Reference-Locked Formal GFC CAD Engine

- **Date:** `2026-11-25`
- **Project:** `Design_Line_Smart_Bridge_MIDAS` (`C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\Design_Line_Smart_Bridge_MIDAS\`)
- **Governed By:** `KAPIL_SIR_INSTRUCTIONS.md` (`K-01` to `K-12`)
- **Status:** Detailed Plan Prepared for Kapil Sir's Approval Before Coding (`K-12`)

---

## 1. End-to-End 4-Stage Production Architecture (Zero Redundancy, Zero Confusion)

- **Skipped / Deferred Items (Per `K-12`):**
  - ❌ **No duplicate `PyNite` / `OpenSeesPy` FEA solver** (Stage-1 HTML Concept Engine + Stage-2 Licensed Live **MIDAS Civil NX 2026 REST API** already handle fast sizing + official `.mcb/.mct` proof-check analysis in ~12–15 seconds).
  - ⏸ **Browser `Three.js` 3D Viewer deferred** until core engineering JSON and formal 2D GFC drawings are complete.

```text
[Stage 1: Design Line Smart Bridge Web App]
  • Preliminary Hydraulics, IRC:78 Scour, Minimum Waterway, Span, Geotech & Member Sizing
          │
          ▼
[Stage 2A: Live MIDAS Civil NX 2026 (Open REST API)]
  • Full 3D Bridge FEA (Deck + Girders + Cross-Girders + Bearings + Piers + Concentric Abutments + Pile Caps + Piles + Scour-Cut-Off Springs)
  • Saves official proof-check `.mcb` / `.mct` + extracts station-wise governing ULS/SLS/Seismic forces
          │
          ▼
[Stage 2B: Python IRC:112 / IRC:22 Design, Rebar & BBS Engine  ──►  Bridge_GFC_Master.json]
  • Deterministic IRC:112-2020 & IRC:22-2015 code checks + automatic practical bar selection (single / alternate dia, spacing, curtailment, shear zones, P-M interaction, SLS crack width wk)
  • Complete IS:2502 / IRC:112 Bar Bending Schedule (Mark, Shape Code, Leg Dimensions, Cut Length, Weight, Vector Shape Polyline)
  • Outputs ONE canonical `Bridge_GFC_Master.json` (Single Source of Truth)
          │
          ▼
[Stage 3: Reference-Locked Formal Parametric GFC CAD Engine]
  • Matched 1-to-1 against authentic consultant `.dxf` / `.dwg` / `.pdf` reference sheets on this PC + Kapil Sir's step-by-step rules
  • Emits Native Editable AutoCAD `.dxf` (R2018) + AutoLISP `.lsp` (for AutoCAD / midas iCAD -> `.dwg`) + Vector `.pdf`
```

---

## 2. Pillar A (Point 2): Python `IRC:112 / IRC:22` Rebar & BBS Engine (`app/gfc_engine/`)

*(Built and verified standalone first per `K-06` before touching live `app/server.py` or `frontend/`.)*

### Module Breakdown
1. **`master_schema.py` (`BridgeGFCMaster` — Single Source of Truth JSON):**
   - `project_meta`: Titleblock metadata (Consultancy lane only), bridge title, chainage, seismic zone (`IRC:SP:114`), exposure condition, concrete/steel/strand grades, clear covers (`IRC:112 Table 14.2`).
   - `levels_and_hydraulics`: `FRL`, `RTL`, `Soffit`, `HFL`, `Freeboard`, `Cap Top/Bot`, `Bed Profile`, `Pier/Abutment Max Scour Level (MSL)`, `Founding RL`, `Expansion Joint Gaps`.
   - `geometry_mm`: Complete 1:1 mm dimensions of Superstructure, Bearings/Pedestals/Stoppers, Piers, Concentric (`e=0`) Abutments/Dirt Wall/Approach Bracket/Return Walls, and Foundations (Open Raft / Pile Cap + Bored Piles / Wells).
   - `civil_nx_summary`: `.mcb/.mct` path, equilibrium check, deflection check, and station-by-station governing `ULS`, `SLS (Rare/Freq/QP)`, and `Seismic` force envelopes.
   - `member_designs`: Verified rebar & steel design per structural member with exact `DCR` utilization ratios, `P-M` safety ratios, and `SLS` crack widths (`wk`).
   - `bbs_tables`: Sheet-wise Bar Bending Schedule rows (`bar_mark`, `member`, `shape_code`, `dia_mm`, `spacing_mm`, `nos`, `leg_dims_mm`, `cut_length_mm`, `total_wt_kg`, `shape_poly_norm`).

2. **`irc112_rcc.py` (`IRC:112-2020` + `IRC:SP:114` Complete RCC & Rebar Designer):**
   - **ULS Flexure (`Cl. 10.3`):** Parabolic-rectangular concrete block, `xu/d` ductility check, doubly reinforced check, `Ast,min` & `Ast,max`.
   - **Contractor-Practical Automatic Bar Picker:**
     - *Slabs / Walls / Rafts / Pile Caps:* Selects optimal single bar spacing (`100..200 mm`) **OR** standard **Alternate Bar Arrangement** (e.g., `20Ø + 16Ø alt. @ 150 eff.`) with zero wastage while respecting max crack-control bar spacing.
     - *Girders / Cross-Girders / Pier & Abutment Caps:* Multi-layer bar packing inside web width `bw` (`Cl. 15.4` clear aggregate spacing), exact station-wise **Curtailment Points** (`al` tension shift + `lb,net` anchorage per `Cl. 15.2`), and web side-face skin reinforcement (`As,surf`).
   - **ULS Shear & Torsion (`Cl. 10.3.2 / 10.3.3 / 10.5`):** Variable-angle truss (`cot θ = 1.0..2.5`), `VRd,max` web crushing, automatic `2L / 4L / 6L` stirrups split into **End High-Shear Zone** and **Midspan Zone**, plus T-flange longitudinal shear (`vEdi`).
   - **Biaxial Compression + Bending (`Cl. 10.4` Pier Shafts & Bored Piles):** Full `36`-point axial-moment `P–M` interaction curve (`εcu = 0.0035`), Bresler biaxial check `(Mux/Mux1)^αn + (Muy/Muy1)^αn <= 1.0`, and `IRC:SP:114` plastic-hinge confinement spiral/hoop design.
   - **SLS Stress & Direct Crack Width (`Cl. 12.2 / 12.3.4`):** Concrete `< 0.48 fck`, steel `< 0.80 fyk`, and direct `wk = sr,max * (εsm - εcm)` check (`<= 0.3 mm` / `0.2 mm`), auto-tightening bar spacing whenever `wk` governs over ULS!

3. **`irc22_24_steel_psc.py` (`IRC:22-2015` Steel Composite & `IRC:112` PSC Girder Designer):**
   - **Steel Composite:** Wet-concrete construction stage (`Part 1` stresses & LTB), composite ULS plastic/compact capacity, web shear buckling + transverse/bearing stiffeners, bolted double-shear `M24 HSFG` field splices, `ISMC` / Stud shear connector pitch, `L/600` & `L/800` deflection, and parabolic camber ordinates.
   - **PSC I-Girder:** Multi-cable parabolic tendon geometry, immediate + time-dependent prestress losses, Transfer & Service fiber stresses, ULS flexure/shear, and End-Block bursting reinforcement (`Cl. 13.5`).

4. **`bbs_calculator.py` (`IS:2502` / `IRC:112` BBS & Vector Shape Engine):**
   - Computes exact cut lengths (with `45°/90°/135°` bend deductions, `52d` staggered laps, `150 mm` pile-in-cap anchorage), weights, and normalized 2D bent-bar polyline coordinates for every shape code (`Straight`, `L-Bar`, `Cranked`, `U-Pin`, `Closed Stirrup 135°`, `Chair`, `Circular Hoop/Spiral`).

---

## 3. Pillar B (Point 3): Reference-Locked Formal Parametric GFC CAD Engine

### Verified Consultant Reference Drawings Already Available on This PC
1. **Family 1 — `RCC T-Girder Bridge`:**
   - `Work_Done\reference_inputs\steel_composite_girder\drawings\RCC T-Girder\`: `001 General Arrangements.dxf`, `002 Dimension Details.dxf`, `003 Reinforcement Details.dxf`, `004 Girder with Lifting Lugs.dxf`, `005 Cross Girder.dxf`, `006 Deck Slab.dxf`, `007 Bearing Pedestal Details.dxf`, `GAD Plan and Elevation Sections for 3/4/5-Girder.dxf`
   - Plus `Work_Done\reference_inputs\mnb_210_012\` (`MNB-GAD-100`, `MNB-RC-200..504` formal DLC Substructure/Abutment/Foundation sheets).
2. **Family 2 — `Steel Composite Plate Girder Bridge`:**
   - `01_ASTRA..16_ASTRA.dxf` + `26m Baramullah / 30m Jammu / 35m Johma` + Kapil Sir's already-locked formal CAD rules `D-01..D-25` (`step1..step5` & `aaklan-bridge-autolisp v4.0`).
3. **Family 3 — `PSC I-Girder Bridge`:**
   - `Work_Done\reference_inputs\steel_composite_girder\drawings\PSC Girder\`: `01..02 GAD.dxf`, `03..04 Reinforcement.dxf`, `05 Cable Profiles.dxf`, `06 Cable Coordinates.dxf`, `07 Anchorage Block.dxf`, `08 Pedestal Bearing Layout.dxf`, `09 Deck Slab.dxf`, `GAD 3/4-Girder.dxf`.
4. **Family 4 — `RCC Solid Slab Minor Bridge`:**
   - `Work_Done\reference_inputs\mnb_210_012\` (`16.6m` Span `MNB-GAD-210+012-100` & `MNB-RC-210+012-200..504`).
5. **Family 5 — `RCC Box Culvert / Minor Box Bridge (1-Cell & 2-Cell)`:**
   - `Work_Done\reference_inputs\hrrda_box_set2\drawings\01..20` + `Learning_Pack\02_amit_original_MNB\DLC-MNB-RC-241+300-300.dwg`.

### Mandatory Formal Drafting Quality Protocol (`Zero Non-Formal Sheets`)
- **Step 3.1 (Reference Sheet Anatomy Audit First):** Before coding any sheet of a bridge family, render & inspect the exact `.dxf`/`.pdf` reference sheets on disk and confirm the sheet list, view scales, titleblock, multi-tier dimension chains, circled bar marks, and vector BBS table format with Kapil Sir.
- **Step 3.2 (Shared Formal CAD Primitives — `43` Standard Layers & `11` Associative `DIMSTYLE`s):** Reuse the proven `01_ASTRA` + `IS:2502` 43-layer system (`D-01..D-25`), real member thicknesses (`D-03`), genuine `POT-PTFE` / Elastomeric bearing blocks (`D-14`), concentric `e=0` double-corbel caps & approach brackets (`D-18`), circled bar marks (`①`), and vector bent-bar shape diagrams inside every BBS table (`D-23`).
- **Step 3.3 (Standalone Approval Before App Integration — `K-06`):** Generate standalone `.dxf` + `.lsp` + vector `.pdf`, pass automated `ezdxf` audit (`0` errors, `0` text/dimension overlaps, `100%` border compliance) + `220 DPI` Vision inspection, and present to Kapil Sir for review in AutoCAD / `midas iCAD`. Integrate into the web app **ONLY** after Kapil Sir's explicit sign-off.

---

## 4. Phased Execution Order

1. **Phase 1 (Immediate Start Upon Approval):** Build & standalone-verify **Pillar A (`Python IRC:112 / IRC:22 Rebar & BBS Engine + Bridge_GFC_Master.json`)** against live Civil NX solved forces for both `2 × 18m RCC T-Beam` and `26m Steel Composite`, and show the complete verified `Bridge_GFC_Master.json` + Engineering Calculation & BBS Summary to Kapil Sir.
2. **Phase 2 (First Formal CAD Family — Step-by-Step With Reference `.dxf`s):** Open and inspect the official reference `.dxf` drawings on disk for the chosen first family (`RCC T-Girder` `001..007.dxf` **or** `Steel Composite` `D-01..D-25`), lock each sheet (`GAD-1`, `GAD-2`, `Superstructure R/F`, `Deck Slab R/F`, `Substructure & Foundation R/F`) step-by-step with Kapil Sir until 100% consultant-grade.
3. **Phase 3 (Remaining 4 Core Bridge Families):** Complete the locked formal CAD templates for the remaining 4 families (`PSC I-Girder`, `RCC Solid Slab`, `RCC Box 1-Cell/2-Cell`, and the second girder family).
4. **Phase 4 (Clean App Integration):** Wire the approved Stage-2 Civil NX extractor + Stage-2B `Bridge_GFC_Master.json` Rebar Engine + Stage-3 Formal GFC CAD Exporter cleanly into `Design_Line_Smart_Bridge_MIDAS`.
