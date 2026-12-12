# Composite Steel Plate Girder Bridge — Complete DXF + Zoomed Vision Research & Parametric Variable Spec (`K-218` — `v6.69.0`)

**Prepared by:** Aaklan Infra Consultancy (Design Line Smart Bridge Parametric CAD Research)  
**Date:** 2026-12-12  
**Source Folder:** `C:\Users\LAPTOP PC\Downloads\Drawings\Drawings\Composite Steel Grider\` (15 Reference DXFs + Paired Vector PDFs) + Vetted Baramullah Fabrication Ref (`COMPOSITE_GAD1/2`)

---

## 1. Reference DXF Inventory & Vision Audit Coverage (15/15 DXFs Complete)

| # | Reference DXF File | Scope | Audit Status |
|---|---|---|---|
| 1 | `01 ASTRA_IRC_GENERAL ARRANGEMENT OF COMPOSITE BRIDGE.dxf` | 3×36m (`108,050 mm`) & 25m+36m (`61,050 mm`) Longitudinal Elevations (`SEC 1-1 / 2-2 / 3-3`), Steel Plate Girder Depths (`2100/1600 mm`), Vertical Stiffeners, Splices, Approach Slab (`3500×300 M30`), Ground Levels, Pile Caps & Piles | FULL + 4-Part + Ultra-Zoom Vision Verified |
| 2 | `02 ASTRA_IRC_GENERAL ARRANGEMENT AT  SECTION1.dxf` | Transverse Cross-Sections at Abutment (`SEC 4-4`) & Pier (`SEC 5-5`) for 3G (`9000 mm`) & 4G (`11050 / 11850 mm`), Bolted End Jacking Cross-Girders, `CL JACK` (`700 mm` from `CL BRG`), Top-Flange Shear Connectors, Raised Footpath (`3` Utility Ducts), `2.5%` Cross-Slope, POT-PTFE Bearings | FULL + 4-Part + 2 Ultra-Zoom Vision Verified |
| 3 | `04 ASTRA_IRC_TOP PLAN OF PROPOSED BRIDGE.dxf` | Top Roadway Plan & Structural Framing Plan (`36m` & `25m` spans, `50 mm` Strip Seal Exp. Joint, Cross-Girder Bays, Approach Slabs, Crash Barriers, Footpaths) | FULL + 4-Part Vision Verified |
| 4 | `05 ASTRA_IRC_FOUNDATION PLAN OF COMPOSITE BRIDGE.dxf` | Pile Group Plans (`PG1/PG3` `3×4` `8700×12300` Abutment, `PG2/PG4` `2×4` `5100×12300` Pier), `300×300` Corner Haunches & **13 Master Design Notes** (`Fe410WB IS:2062`, `M35`, `Fe500`, `IRC:83 Part-III POT/PTFE`, `MoRTH Strip Seal`, `15+2×25=65mm` WC, `100Ø` Weep Holes `@1000`) | FULL + 4-Part + Ultra-Zoom Notes Verified |
| 5 | `01 Deck Slab.dxf` | **18-Mark Composite RCC Deck Slab & M40 Crash Barrier Schedule (`1..15`)**, Half Top/Bottom Plan, `SEC A-A/B-B/C-C/D-D/E-E`, Thickened Expansion-Joint End Slab, Haunch Bars (`3, 6, 6a`), Staggered `600 mm` Lap (`K×40Ø`) | FULL + 4-Part Vision Verified |
| 6–15 | `06, 08..16 ASTRA_IRC_STR. DET. OF PILE, CAP & ABUTMENT / PIER*.dxf` | Shared Substructure & Bored Pile Foundations (`AB-02 + PF-01` & `PR-01 + PF-02`) — ALREADY researched in `K-217` and wired as shared parametric engines! | 100% Verified & Shared (`v6.68.0+`) |

---

## 2. Governing Parametric Variables & Formulas (`splate` — 100% Variable-Driven)

All dimensions react live from `app_P` (Stage-1 + Dual Check Concrete/Steel editable fields `stWebThkMm`, `stTopFlgWMm`, `stTopFlgThkMm`, `stBotFlgWMm`, `stBotFlgThkMm`, `steelGrade`, `Dman`, `ds`, `W`, `nG`, `total`, `spans`, `fckD`, `fckS`, `fy`):

| Parameter | Symbol | Reference Default (`36m 4G`) | Parametric Formula / Rule (`IRC:22 / IRC:24 / IS:2062`) |
|---|---|---|---|
| Effective Span (C/C Brg) | `L_cc_brg` | `35,000 mm` (`24,000` for `25m`) | `L_cc_exp - 2 * brg_to_exp` (`brg_to_exp = 500 mm`) |
| Overall Span (C/C Exp. Jt) | `L_cc_exp` | `36,000 mm` (`25,000`) | `(total / spans) * 1000` |
| Steel Girder Total Length | `L_steel` | `35,950 mm` | `L_cc_exp - 50` (`50 mm` Strip Seal Exp. Joint gap) |
| Steel Plate Girder Depth | `D_steel` | `2,100 mm` (`1,600` for `25m`) | `Dman*1000 - deck_t` or auto `round(L_cc_brg / 16.5 / 50)*50` (clamped `1100..3000 mm`) |
| RCC Deck Slab Thickness | `deck_t` | `250 mm` | `P.ds * 1000` (min `200 mm`, default `250 mm`) + `65 mm` Wearing Coat (`15` Mastic + `2×25` AC) |
| Number of Plate Girders | `n_girders` | `4` (`3` for `9m` deck) | `P.nG` (`2..6`), `girder_spacing = round(deck_w / n_girders)` (ref `2850 mm` for `4G`, `3000 mm` for `3G`) |
| Structural Steel Grade | `steel_grade` | `E350 (Fe490) / Fe410WB` | From `P.steelGrade` (`IS:2062 E250 / E350 / E410 / E450`) |
| Top Flange Plate (`b_tf × t_tf`) | `bf_top × tf_top` | `500 × 25 mm` | From `P.stTopFlgWMm / P.stTopFlgThkMm` or scaled with `D_steel` (`400..650 × 16..36 mm`) |
| Bottom Flange Plate (`b_bf × t_bf`) | `bf_bot × tf_bot` | `600 × 32 mm` | From `P.stBotFlgWMm / P.stBotFlgThkMm` or scaled (`450..750 × 20..45 mm`) |
| Web Plate (`h_w × t_w`) | `h_web × tw` | `2043 × 16 mm` | `h_web = D_steel - tf_top - tf_bot`, `tw = P.stWebThkMm` (`12..24 mm`, `h_w/tw <= 150`) |
| Bearing Stiffeners (Ends) | `stiff_brg` | `4 Nos × 220 × 20 mm` | Both sides of web at `CL BRG`, full web height, `8 mm` SAW fillet weld |
| Intermediate Vertical Stiffeners | `stiff_int` | `2 Nos × 160 × 14 mm @ panel_L` | `n_panels = max(8, round(L_cc_brg / (1.05 * D_steel)))`, `panel_L = L_cc_brg / n_panels` |
| Bolted Field Splices | `n_splices` | `2` (at `~0.28L & 0.72L`, `3` for `>=35m`) | `M24 HSFG Gr. 8.8 / 10.9` in `26 mm` holes, `2 × Web Splice Plates (t>=12)` + `Outer & Inner Flange Cover Plates`, SA 2.5 faying (`μ >= 0.50`) |
| End Jacking Cross-Girder | `end_xg` | Bolted I-Section (`~0.55·D_steel` deep) | Connects webs via `2`-col HSFG bolted end-plates; **`CL JACK` at `700 mm` from `CL BRG`** for bearing replacement |
| Intermediate Cross-Bracing | `k_frames` | `3–5` Intermediate K-Frames (`ISA 100×100×10` / `ISMC 250`) | Located at cross-frame panels along span (top chord + bottom chord + K-diagonals + `12 mm` gussets) |
| Shear Connectors (`IRC:22`) | `shear_studs` | `3 Nos × 22Ø × 150 mm` Headed Studs (or `ISMC 100×150`) | Zoned pitch: End zones (`0..0.25L`) `@ 150 mm c/c`, Mid zone (`0.25L..0.75L`) `@ 300 mm c/c` (plus studs on End Cross-Girder top flange!) |
| Shop Pre-Camber | `camber_mm` | Parabolic `~35–42 mm` at `L/2` (`36m`) | `max(15, round(L_cc_brg / 900.0))` mm at `L/2`, parabolic table at `Brg, L/8, L/4, 3L/8, L/2` |
| Bearings (`IRC:83 Part-III`) | `pot_ptfe` | `POT/PTFE` (`FX`, `TG`, `LG`, `FR`) | Fixed end (`A1`/`P` left) + Free end (`A2`/`P` right), `2 × n_girders × n_spans` bearings |

---

## 3. Complete 18-Mark Composite Deck Slab & M40 Crash Barrier Bar Registry (`01 Deck Slab.dxf`)

| Mark | Dia (mm) | Spacing / Nos. | Shape (`IS:2502`) | Location & Structural Function |
|---|---|---|---|---|
| `1` | `12` | `@ 110 c/c` | `U-Down (100 hooks)` | Transverse Top Main Bar across full deck width (staggered `600 mm` lap) |
| `1a` | `12` | `@ 110 c/c` | `U-Down (100 hooks)` | Cantilever Overhang Extra Top Bar (`+1000 mm` beyond outer steel girder CL) |
| `2` | `12` | `@ 110 c/c` | `U-Up (100 hooks)` | Transverse Bottom Main Bar across full deck width (staggered `600 mm` lap) |
| `3` | `10` | `2×4 / Girder` | `Straight` | Longitudinal Deck Haunch Bars over every Steel Plate Girder top flange |
| `4` | `10` | `@ 200 c/c` | `U-Down (200 hooks)` | Longitudinal Top Distribution Bars (`L_slab - 2*cov + 400`) |
| `5` | `10` | `@ 200 c/c` | `Straight` | Longitudinal Bottom Distribution Bars (`L_slab - 2*cov`) |
| `6` | `8` | `@ 200 c/c` | `V-Haunch (700+700)` | Transverse Girder Top-Flange Haunch V-Stirrup Ties |
| `6a` | `8` | `@ 200 c/c` | `V-Haunch (Varies)` | End-Zone Tapered Haunch Ties over Steel Girder Top Flange |
| `7` | `16` | `3 Nos Both Sides` | `U-Down (200 hooks)` | Cantilever Fascia Edge Top Longitudinal Bars (`<=150 mm c/c`) |
| `7a` | `16` | `3 Nos Both Sides` | `Straight` | Cantilever Fascia Edge Bottom Longitudinal Bars |
| `7b` | `16` | `3 Nos Both Sides` | `Cranked (200+600)` | Fascia Edge Haunch Cranked Bottom Bar |
| `8` | `10` | `@ 200 c/c` | `L-Down (200+3000)` | End-Zone Top Continuity / Edge Hogging Bars (`3000 mm` from Exp. Joint) |
| `9` | `10` | `@ 200 c/c` | `Straight (4000)` | Mid-Span / Continuity Top Extra Longitudinal Bars (`4000 mm`) |
| `10` | `16` | `2 Nos Both Ends` | `Straight` | Expansion Joint Pocket Top Transverse Edge Bars |
| `11` | `16` | `2 Nos Both Ends` | `Straight` | Expansion Joint Pocket Bottom Transverse Edge Bars |
| `12` | `12` | `@ 200 c/c` | `Cranked (200+600)` | End Thickened-Slab Haunch Cranked Bars (`SEC D-D / E-E`) |
| `13` | `12` | `11 Nos / End` | `U-Up (100 hooks)` | End Thickened-Slab Bottom Transverse Bars (`SEC C-C / D-D`) |
| `14` | `12` | `13 Nos / Side` | `Straight` | M40 RCC New Jersey Crash Barrier Longitudinal Bars (Both Sides) |
| `15` | `12` | `@ 150 c/c` | `Closed NJ Loop (500/800)` | M40 RCC Crash Barrier Closed Anchor Loops (Anchored into Deck Slab!) |

---

## 4. Named 2D AutoCAD R2018 Sheet Set & 100% Connected 3D Cage (`splate` — `v6.69.0`)

1. **`01_Composite_Bridge_GAD_Elevation_Plan_and_Sections`:** Full Bridge Elevation (`SEC 1-1` with steel girders, vertical stiffeners, bolted splices, approach slab, weep holes, shared pile/open substructure), Top Framing & Roadway Plan (`04 TOP PLAN`), Transverse Cross-Sections at Support (`SEC 4-4` with bolted end jacking cross-girder, `CL JACK = 700 mm`, POT-PTFE bearings, shear studs, footpath ducts, `2.5%` cross-slope) & Midspan (`SEC 5-5`), POT-PTFE Bearing Schedule (`IRC:83-III`), & 13 General Notes!
2. **`02_Composite_Steel_Girder_Elevation_Splices_and_Bracing`:** Half-Span Steel Plate Girder Fabrication Elevation (flanges, web, bearing/int stiffeners, splice stations, zoned shear studs), Enlarged Girder Cross-Section & SAW Weld Callouts, **Bolted Field Splice Detail (`M24 HSFG` Web + Flange Cover Plates)**, **End Jacking Cross-Girder & Intermediate K-Frame Bracing Details**, **Headed Stud / ISMC 100 Shear Connector Detail (`IRC:22`)**, **Parabolic Pre-Camber Diagram & Table**, and Complete **Structural Steel Fabrication Weight Schedule (`MT/span`)**!
3. **`03_Composite_Deck_Slab_and_Crash_Barrier_Rebar`:** `SEC A-A` Longitudinal Slab Section, Half-Top / Half-Bottom Plan (`1:75`), `SEC B-B` (Typical Composite Deck + Girder Haunch) & `SEC C-C` (End Support Section), `SEC D-D / E-E` (Thickened Exp. Joint Slab), M40 Crash Barrier Detail (`14, 15`), Staggered `600 mm` Lap (`K×40Ø` table), and Complete **18-Mark Deck Slab & Crash Barrier Reinforcement Schedule (`1..15`)**!
4. **Shared Substructure Packs Automatically Linked to Composite Steel Bridge (`splate`):**
   - When `foundAbut == "pile"` → **Shared Pile + Wall Abutment (`AB-02 + PF-01`, 2 sheets)**
   - When `foundAbut in ("open", "raft")` → **Shared Open/Raft Wall Abutment (`AB-01 + OF-01`, 3 sheets)**
   - When `n_spans > 1` → **Shared Pile + Cutwater Wall Pier & Flared Cap (`PR-01 + PF-02`, 2 sheets)**
   - **Result:** Complete 1-Click Master Pack for Composite Steel Plate Girder Bridge = **5 to 8 Named Native AutoCAD R2018 DXFs + White A1 PDFs + Unified Steel Fabrication & Rebar Master BBS CSV + 100% Connected 3D Composite Deck + Steel Girder Cage (`0` protrusions)!**
