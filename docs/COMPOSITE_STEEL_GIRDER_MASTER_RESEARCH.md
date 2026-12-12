# Composite Steel Plate Girder Bridge — Complete 15-DXF Deep Batch Research, Tangential Rebar Geometry & Parametric Variable Specification (`K-218` → `K-233` · `v6.81.0`)

**Prepared by:** Aaklan Infra Consultancy (Design Line Smart Bridge Parametric CAD Research)  
**Date:** 2026-12-12  
**Source Folder:** `C:\Users\LAPTOP PC\Downloads\Drawings\Drawings\Composite Steel Grider\` (**15/15 Reference DXFs** + **15/15 Paired Vector PDFs**)  
**Methodology:** Vector DXF Layer/Entity/Text/Dimension Census (`comp_15_dxf_inventory.json`) + 4200px Full-Sheet Rendering + Dedicated Per-View 8×–12× Vector-Clipped Ultra-Zoom Sub-Crops across all 3 Batches (GAD/Framing, Deck Slab, and 10 Pile-Cap/Abutment/Pier Substructure DXFs).

---

## 1. Complete 15/15 Reference DXF & Layer Census

| # | Reference DXF File | Size | Entities | Layers | Texts / Dims | Key Layers (Color ACI) | Views & Engineering Scope Audited |
|---|---|---|---|---|---|---|---|
| 01 | `01 ASTRA_IRC_GENERAL ARRANGEMENT OF COMPOSITE BRIDGE.dxf` | 4,284 KB | 2,046 | 16 | 397 / 180 | `STR(7)`, `HATCH(1)`, `DIM(1)`, `TEXT(7)`, `CEN(6)`, `HIDDEN(2)`, `CRASH(7)`, `PIER(7)`, `HEADED STUD CONNECTORS(1)`, `bolts(62)` | `SEC 1-1` (`3×36m = 108,050`, `USA1-USP1-USP2-USA2`), `SEC 2-2` & `SEC 3-3` (`25m+36m = 61,050`, `DSA1-DSP1-DSA2`), Ground Level & Chainage Band, `2100/1600 mm` Plate Girders, **4 Bolted Field Splices/span**, Bolted Cross-Girders, Shear Stud Clusters, `3500×300 M30` Approach Slabs, `100Ø` Weep Holes `@ 1.0m` 1:20 staggered, Boxed `FIXED END` / `FREE END` |
| 02 | `02 ASTRA_IRC_GENERAL ARRANGEMENT AT  SECTION1.dxf` | 4,307 KB | 1,919 | 16 | 360 / 213 | `STR(7)`, `DIM(1)`, `HATCH(1)`, `HACH(251)`, `TEXT(7)`, `CEN(6)`, `HIDDEN(2)`, `ROAD(252)` | `SEC 4-4` (At Abutment) & `SEC 5-5` (At Pier) for 3G (`9000`: `1500+3000+3000+1500`), 4G-0FP (`11050`: `1225+3×2850+1225`), & 4G-1FP (`11850`: `1500+3×2850+1800`); **One-Way `2.5%` Cross-Slope**, Constant-Depth Stepped Plate Girders (`2100 mm`), **Sloped Bolted End Jacking Cross-Girder w/ Top Shear Studs + Twin `3×9` HSFG Web Bolt Plates + Vertical Jack Stiffeners + `⇑ CL JACK @ 700`**, Stepped Bearing Pedestals (`300 mm` min), `300 mm` Raised Footpath (`3` Utility Ducts + Inward Slope) + NJ Crash Barrier, `300+450` Flared Pier Cap + `600|9350|600` Cutwater Shading, Broken `100 mm` M15 PCC around `1.2mØ` Piles |
| 03 | `04 ASTRA_IRC_TOP PLAN OF PROPOSED BRIDGE.dxf` | 3,614 KB | 768 | 18 | 126 / 66 | `PIER(7)`, `TEXT(7)`, `DIM(1)`, `ROAD(252)`, `Chainage(8)`, `CEN(6)`, `FOOT PATH(73)` | Top Roadway + Structural Steel Framing Plan: `35950` / `24950` steel spans (`50 mm` Strip Seal Exp. Joint), **4 Bolted Flange Splice Grids/girder**, **5 Intermediate Bolted I-Section Cross-Girders + 2 End Jacking Cross-Girders**, **`⊕` POT-PTFE Bearing Symbols & `⊗` Jack Locations** (`700 mm` from `CL BRG`), `3500` Approach Slabs |
| 04 | `05 ASTRA_IRC_FOUNDATION PLAN OF COMPOSITE BRIDGE.dxf` | 3,947 KB | 1,241 | 20 | 185 / 160 | `CEN(6)`, `DIM(1)`, `TEXT(7)`, `STRUCTURE(7)`, `HIDDEN(2)`, `BRG(7)` | `PG1/PG3` Abutment Pile Groups (`3×4 = 12` piles, `8700×12300`, `750+3600+3600+750 × 750+3×3600+750`), `PG2/PG4` Pier Pile Groups (`2×4 = 8` piles, `5100×12300`), **`300×300` Inner Corner Haunches**, `CL EXP. JOINT` vs `CL BRG.` (`500 mm`), **13 Master Design Notes** (`Fe410WB IS:2062`, `M35`, `Fe500`, `50/50/75` covers, `15+2×25=65mm` WC, `IRC:83-III POT/PTFE`, `Note 8: ⊗ Jack in Plan / ↑ Jack in Elev`) |
| 05 | `01 Deck Slab.dxf` | 936 KB | 2,201 | 19 | 232 / 69 | `Str_P_DIMENSIONS(6)`, `Struc_Out_Firm(6)`, `RCC(5)`, `TEXT(7)`, `Str_TEXT_5.0(3)`, `1CON(8)`, `WALL(3)`, `REINFORCEMENT(5)`, `CRASH BARRIER(3)` | **7 Complete Detailing Views + 19-Mark Schedule (`1..15`, `LAST BARMARK 15`):** `SECTION A-A` (Longitudinal), `HALF TOP / HALF BOTTOM PLAN (1:75)`, `SECTION B-B (1:50)` (One-way sloped deck + CB dowels + `1000` cantilever `1a` + `3`/`6` haunch + `7`/`7a` fascia), `SECTION C-C (1:50)` (End support deck), `SECTION AT D-D (1:25)` (Thickened end slab over End XG), `SECTION AT E-E (1:25)` (Thickened cantilever end slab), `CRASH BARRIER (1:25)` (Closed loop `15` w/ internal knee kicker + `13` tangent `14` dots + `25mm` drip notch), `LAP DETAILS FOR BAR MARK 1 & 2` (Double-row staggered `600` lap) |
| 06–10 | `06, 08, 09, 10, 11 ASTRA_IRC_STR. DET. OF PILE, CAP & ABUTMENT*.dxf` | 1,470–1,930 KB | 1,283–3,033 | 12–18 | 239–366 / 71–140 | `REINF(5)`, `STR(7)`, `DIM(1)`, `HATCH(1)`, `TEXT(7)`, `STEEL(5)`, `HIDDEN(2)`, `CEN(6)`, `pedestal(7)` | **38-Mark Complete Pile Abutment Suite (`PG1`/`PG3`):** Pile & Pile Cap (`8` marks: `25@100`, `16@100`, `9` side bars, `25` pile verticals, `12Ø` upper / `10Ø@150` lower spiral, `1000` projection, `250T` V / `30T` H capacity, `72Ø` lap); Wall Shaft, Return & Dirt Wall (`30` marks `1..30` incl. `1a/2a`, `268/290` staggered `10Ø` links at `LVL G/H`, **`300×300` Abut-Return & Return-Dirt Corner Junctions** w/ diagonal `29`/`30` & `600` U-lap `26`/`27`); Abutment Cap (`13/14/15/16`), **`DETAIL AT 'Y'` Approach Slab Corbel (`17/18/19`)**, **`CL BRG.` & `CL JACK` Cap Plan**, & **Pedestal `SECTION E-E` + `DETAILS OF MESH` (`21` Continuous Serpentine S-Bend `8Ø@75`)** |
| 11–15 | `12, 13, 14, 15, 16 ASTRA_IRC_STR. DET. OF PILE, CAP & PIER*.dxf` | 1,722–2,178 KB | 1,283–2,073 | 13–20 | 158–253 / 45–106 | `REINF(5)`, `STR(7)`, `DIM(1)`, `HATCH(1)`, `TEXT(7)`, `STEEL(5)`, `HIDDEN(2)`, `CEN(6)`, `BRG(7)` | **20-Mark Complete Pile Pier Suite (`PG2`/`PG4`):** Pile & Pile Cap (`8` marks: `20@100`, `16@100`, `9` side, `20` pile verticals, `12Ø`/`10Ø@150` spiral); Cutwater Wall Pier Shaft (`4` marks: `2×80` `20Ø`, `16@100` stadium hoop, `10` nose bars/end, `236/260` staggered `10Ø` `180°`-hook links at `LVL G/H` `@236×400`); Flared Pier Cap (`300+450=750`, `2200` wide, `4-Leg` `12@150` stirrup, `19` top / `11` bot / `5` each bevel `16Ø` tangent dots) + **`PLAN SHOWING PIER CAP` w/ `CL BRG.` & `CL JACK @ 700`** + **Twin-Bearing Pedestal (`A=2000×1000`, `H=VARIES`) `SECTION E-E`, `PLAN` & Continuous Serpentine S-Bend `DETAILS OF MESH` (`8Ø@75`, `37.5` overhang)** |

---

## 2. Governing Parametric Variables & Derived Engineering Relations (`splate` — 100% Variable-Driven)

Every dimension, plate thickness, splice count, stiffener bay, shear-stud row, jack pad offset, pedestal height, deck slab bar, and substructure rebar reacts live from `app_P` + `component_shapes` + `studioState.layers`:

| Parameter | Symbol | Ref Default (`36m 4G`) | Parametric Formula / Rule (`IRC:22 / IRC:24 / IS:2062 / IRC:112`) |
|---|---|---|---|
| Effective Span (C/C Brg) | `L_cc_brg` | `35,000 mm` (`24,000` on 25m) | `L_cc_exp - 2 * brg_to_exp` (`brg_to_exp = 500 mm`) |
| Overall Span (C/C Exp. Jt) | `L_cc_exp` | `36,000 mm` (`25,000`) | `(total / spans) * 1000` |
| Steel Girder Total Length | `L_steel` | `35,950 mm` | `L_cc_exp - exp_gap` (`exp_gap = 50 mm` Strip Seal) |
| Steel Plate Girder Depth | `D_steel` | `2,100 mm` (`1,600` on 25m) | `Dman*1000 - deck_t` or auto `round(L_cc_brg / 16.5 / 50)*50` (`1100..3000 mm`) |
| RCC Deck Slab Thickness | `deck_t` | `250 mm` | `P.ds * 1000` (`200..320 mm`) + `65 mm` Wearing Coat (`15` Mastic + `2×25` AC) |
| Deck Crossfall & Direction | `deck_camber_type` | `two_way` / `one_way_left` / `one_way_right` | From `component_shapes.deck_camber_type` & `deck_camber_pct` (`2.5%` default) — **stepped girders & stepped pedestals (`H_ped_i = H_min + Δz_i`)** follow exact deck slope! |
| Number of Plate Girders | `n_girders` | `4` (`3` on `9m`) | `P.nG` (`2..6`), `M-27` guaranteed containment `cant_ovh >= 750 mm`, `girder_spacing = (deck_w - 2*cant_ovh)/(n_girders-1)` |
| Structural Steel Grade | `steel_grade` | `E350 (Fe490) / Fe410WB` | From `P.steelGrade` (`IS:2062`) |
| Flanges & Web | `bf_t×tf_t`, `bf_b×tf_b`, `h_w×tw` | `500×25`, `600×32`, `2043×16` | Live-synced with `P.stTopFlgWMm/ThkMm`, `P.stBotFlgWMm/ThkMm`, `P.stWebThkMm` |
| Bolted Field Splices | `n_splices` | **`4`** on `>=32m` (`3` on `24..31m`, `2` on `16..23m`, `1` on `<16m`) | Placed strictly at **mid-bay panel centers** (`0` stiffener collision!) — matches `01 ASTRA` (`5` segments × `~7.0m` on `36m` span) |
| End Jacking Cross-Girder | `end_xg` | Sloped I-Section (`~0.54·D_steel`), `CL JACK = 700 mm` | Connected via twin `3×9` `M24 HSFG` web plates + vertical jack stiffeners directly above **`2*(nG-1)` `⇑ CL JACK @ 700 mm`** points + headed shear studs on top flange! |
| Intermediate Cross-Girders / K-Frames | `n_kframes` | `5` on `36m` (`3` on `25m`) | `max(3, min(7, round(L_cc_brg / 5800) - 1))` (odd count symmetric around `CL SPAN`), `ISA 150×150×12` + `12 mm` gussets + `M20 HSFG` |
| Shear Connectors (`IRC:22`) | `shear_studs` | `3 × 22Ø × 150 mm` Headed Studs | Zoned pitch: End `0..0.25L` `@150 c/c`, Mid `0.25..0.75L` `@300 c/c` (skipped inside flange splice cover plates; also provided on End Cross-Girder top flange!) |
| Shop Pre-Camber | `camber_mid_mm` | `40 mm` at `L/2` (`36m`) | Parabolic `max(14, round(L_cc_brg / 880))` mm at `0, L/8, L/4, 3L/8, L/2` |
| POT-PTFE Bearings (`IRC:83-III`) | `pot_counts` | `FX:1, TG:nG-1, LG:1, FR:nG-1` / span | Total `2 * n_girders * n_spans` bearings; `⊕` in Plan, boxed `FIXED END` / `FREE END` in Elevation |
| Footpath & Crash Barrier | `foot_count`, `fp_w`, `cb_w` | `0/1/2` footpaths (`1350×300` w/ `3` ducts), `500×900` NJ CB | Strictly follows `resolve_bridge_3d_to_2d_state` (`1 FP = LEFT`, `2 FP = BOTH`, `0 = NONE`) |

---

## 3. Complete 19-Mark Composite Deck Slab & M40 Crash Barrier Bar Table (`01 Deck Slab.dxf` — 100% Tangential Placement)

**Exact Tangential Placement Formula (`M-31` / `K-229` / `K-233`):**
- Every top longitudinal dot (`4`, `7`, `10`, upper `3`) sits at `y_dot = y_bar_1_cl - r_dot` (strictly tangent BENEATH transverse top bar `1` — `0.0 mm` air gap!).
- Every bottom longitudinal dot (`5`, `7a`, `11`, `13`, lower `3`) sits at `y_dot = y_bar_2_cl + r_dot` (strictly tangent ABOVE transverse bottom bar `2` or cranked bar `12`!).
- Every Crash Barrier longitudinal dot (`14` — `7` outer back face + `6` inner NJ front face = `13/side`) sits at `x_dot = x_loop_15 ± r_dot` strictly tangent INSIDE closed NJ loop `15`!

| Mark | Dia | Spacing / Nos. | IS:2502 Shape | Views Where Drawn | Exact Structural Placement & Variable Relation |
|---|---|---|---|---|---|
| `1` | `12` | `@ 110 c/c` | `U-Down (100 hooks)` | `SEC A-A`, `Plan (Top)`, `SEC B-B`, `SEC C-C`, `SEC D-D`, `SEC E-E`, `Lap Detail` | Full-width transverse top main bar following exact 1-way/2-way camber (`L = deck_w - 2c + 200`, staggered `K×40Ø` lap) |
| `1a` | `12` | `@ 110 c/c` | `U-Down (100 hooks)` | `SEC B-B` (BOTH overhangs) | Cantilever overhang extra top bar extending **`1000 mm` past outer girder CL** on BOTH sides (`45°` cut tick) |
| `2` | `12` | `@ 110 c/c` | `U-Up (100 hooks)` | `SEC A-A`, `Plan (Bot)`, `SEC B-B`, `SEC D-D`, `SEC E-E`, `Lap Detail` | Full-width transverse bottom main bar following exact camber (`L = deck_w - 2c + 200`, staggered lap) |
| `3` | `10` | `2×4 / Girder` | `Straight` | `SEC B-B` | Longitudinal deck haunch bars: **`4` dots flanking EVERY girder** (`2` upper under `1` + `2` lower at flange-soffit corner) |
| `4` | `10` | `@ 200 c/c` | `U-Down (200 hooks)` | `SEC A-A`, `Plan (Top)`, `SEC B-B`, `SEC C-C`, `SEC D-D`, `SEC E-E` | Longitudinal top distribution bars (`L_slab - 2c + 400`), tangent beneath `1` with bay-by-bay range arrows |
| `5` | `10` | `@ 200 c/c` | `Straight (L_slab-2c)` | `SEC A-A`, `Plan (Bot)`, `SEC B-B`, `SEC C-C` | Longitudinal bottom distribution bars, tangent above `2` with bay-by-bay range arrows |
| `6` | `8` | `@ 200 c/c` | `V-Haunch (700+700)` | `Plan`, `SEC B-B`, `SEC D-D`, `SEC E-E` | Wide inverted-V haunch tie over EVERY steel girder top flange (`top mat 1 -> girder CL bottom 2 -> top mat 1`) |
| `6a` | `8` | `@ 200 c/c` | `V-Haunch (Varies)` | `Plan` (End Zone) | End-zone tapered haunch V-bars flanking EVERY girder near supports |
| `7*` | `16` | `3 Nos Both Sides` | `U-Down (200 hooks)` | `Plan`, `SEC B-B`, `SEC C-C` | Cantilever fascia edge top longitudinal bars (`<= 150 c/c`), 3 tangent dots beneath `1` on BOTH outer edges |
| `7a*` | `16` | `3 Nos Both Sides` | `Straight` | `Plan`, `SEC B-B`, `SEC C-C` | Cantilever fascia edge bottom longitudinal bars (`<= 150 c/c`), 3 tangent dots above `2` on BOTH outer edges |
| `7b*` | `16` | `3 Nos Both Sides` | `Cranked (200+600)` | `SEC E-E` (Cantilever End) | Fascia edge thickened-end bottom cranked longitudinal bar (`<= 150 c/c`) |
| `8` | `10` | `@ 200 c/c` | `L-Down (200+3000)` | `SEC A-A`, `Plan (Top)`, `SEC D-D` | End-zone top hogging/continuity bar (`3000 mm` from Exp. Joint, `200` end hook) |
| `9` | `10` | `@ 200 c/c` | `Straight (4000)` | `SEC A-A`, `Plan (Top)` | Mid-span extra top longitudinal continuity bar (`2000 + 2000 = 4000 mm` centered on `CL SPAN`) |
| `10` | `16` | `2 Nos Both Ends` | `Straight` | `SEC A-A`, `Plan`, `SEC D-D`, `SEC E-E` | Strip-Seal Expansion Joint blockout pocket top transverse edge bars (`2` tangent dots) |
| `11` | `16` | `2 Nos Both Ends` | `Straight` | `SEC A-A`, `Plan`, `SEC D-D`, `SEC E-E` | Strip-Seal Expansion Joint blockout pocket bottom transverse edge bars (`2` tangent dots) |
| `12` | `12` | `@ 200 c/c` | `Cranked (200+600)` | `Plan`, `SEC D-D`, `SEC E-E` | End thickened-slab haunch cranked longitudinal bar (`200` end leg -> thickened soffit -> sloped ramp -> top anchorage) |
| `13` | `12` | `11 Nos / End` | `U-Up (100 hooks)` | `Plan`, `SEC C-C`, `SEC D-D`, `SEC E-E` | End thickened-slab bottom transverse bars (**`11` dots = `6` flat + `5` strictly tangent along sloped ramp of `12`!**) |
| `14` | `12` | `13 Nos / Side` | `Straight` | `Crash Barrier Detail` | M40 NJ Crash Barrier longitudinal bars (**`7` outer vertical back face + `6` inner sloped NJ face = `13/side`** tangent inside `15`) |
| `15` | `12` | `@ 150 c/c` | `Closed NJ Loop (500/800)` | `Crash Barrier Detail`, `SEC B-B/C-C` (dashed dowels) | M40 NJ Crash Barrier closed anchor loop **with internal diagonal knee kicker leg**, anchored into deck slab! |

*\*Note: BAR MARK `7`, `7a` & `7b` SPACING SHALL NOT EXCEED `150 mm`. `LAST BARMARK (15)`.*

---

## 4. Shared Pile Abutment & Pile Pier Substructure Upgrade Highlights (`06, 08–16` ASTRA DXFs)

1. **Continuous Serpentine S-Bend Pedestal Meshes (`BULGE_180_CCW`):** Both `pile_pier_parametric.py` (`C8`, `8Ø@75`) and `pile_abutment_parametric.py` (`21`, `8Ø@75`) now render the true **orthogonal 2-layer Continuous Serpentine S-Bend Mesh Plan (`DETAILS OF MESH`, `A-100 × B-100`, `37.5` overhang)** matching `PIER3_PED_MESH.png` and `ABUT6_DET_Y_MESH_PED.png`, plus `HEIGHT OF PEDESTAL (H) = VARIES`!
2. **`CL BRG.` + `CL JACK @ 700` on Cap Elevations:** When Composite Steel (`splate`/`sbox`) is active, Pier Cap and Abutment Cap T-T Elevations show both `CL BRG.` and `CL JACK @ 700` pad markers!
3. **100% 2D↔3D Parity (`build_composite_steel_3d_rebar_cage`):** All 19 deck/CB marks (`DS-1`..`DS-15` including `DS-1a` BOTH cantilevers, `DS-6a`, `DS-7b`, and `13/side` `DS-14`) + stepped steel girders (`SG-MAIN`, `SG-STUD`, `SG-XG`, `SG-KF`, `SG-SPLICE`) follow exact `deck_camber_type` (`two_way`/`one_way_left`/`one_way_right`) with **`0` protrusions**!
4. **Standard GAD (`universal_standard_gad_parametric.py` for `splate`):** Elevation renders `n_splices` (`4` on 36m) bolted splices + boxed `FIXED END`/`FREE END`, and `SECTION 1-1` renders sloped bolted End Jacking Cross-Girder + `⇑ CL JACK @ 700` upward arrows!
