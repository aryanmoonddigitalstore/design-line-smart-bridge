# IRC:5-2015 Geometric Design, Preliminary Sizing & MoRTH Rate Structure

**Code Reference:** IRC:5-2015 (General Features of Design), MoRTH Pocketbook / Specifications for Road & Bridge Works

## 1. Carriageway Widths, Crash Barriers & Crossfall
- **Clear Carriageway Width (`CW`):**
  - 1-Lane: `4.25 m` (Minor / Rural Road)
  - 2-Lane Highway: `7.50 m` (Standard NH / SH; `+ 2 x 0.50 m` IRC:5 Crash Barriers = `8.50 m` overall deck without footpaths)
  - 3-Lane: `10.50 m` (`+ 1.00 m` barriers = `11.50 m` overall)
  - 4-Lane Undivided/Divided Single Deck: `15.00 m` (`16.00 m` without median/footpath)
- **Footpaths:** Minimum `1.50 m` clear width each side (`1.50 + 0.50` crash barrier / railing outer edge = `+2.0 m` per side when provided).
- **Cross Slope / Camber:** **`2.5%`** bidirectional or unidirectional transverse slope on carriageway.
- **Wearing Coat:** **`65 mm`** Asphaltic Concrete (`AC`) wearing coat (or `50 mm BC + 25 mm Mastic Asphalt` with `gamma = 22 kN/m^3`).
- **Clear Vertical & Navigational Freeboard:** Over river/canal HFL maintain freeboard per IRC:5 Clause 106 (`600 mm` to `1500 mm` depending on discharge/debris).

## 2. Preliminary Economical Span-to-Depth (`L/D`) Ratios & Selection Guide
The Stage-1 SETU deterministic engine covers all 12 highway bridge structural systems:
1. **`slab` — RCC Solid Slab:** Economical `4 – 12 m` spans (`L/D ~ 14 – 18`).
2. **`tbeam` — RCC T-Beam & Slab:** Economical `10 – 25 m` spans (`L/D ~ 11 – 14`; e.g., Hisar 18m Canal Bridge).
3. **`psci` — Precast PSC I-Girder Composite:** Economical `20 – 45 m` spans (`L/D ~ 16 – 19`; e.g., Katra 32m & 40m spans).
4. **`box` — Prestressed Concrete Box Girder:** Economical `35 – 75 m` spans, balanced cantilever or continuous (`L/D ~ 18 – 22`).
5. **`splate` — Steel Plate I-Girder Composite:** Ideal `20 – 45 m` spans where shallow depth, fast erection, or Seismic Zone V lightweight superstructure is needed (`L/D ~ 14 – 17`; e.g., Baramullah 26m Pilot `D_total = 1.92 m`).
6. **`sbox` — Steel Box Composite Girder:** Ideal `35 – 80 m` curved or high-torsion spans (`L/D ~ 20 – 26`).
7. **`truss` — Steel Open-Web Through/Deck Truss:** Economical `40 – 120 m` railway/highway river crossings (`L/D ~ 7 – 10`).
8. **`boxb` — Cast-in-Situ RCC Box Culvert / Underpass (1–4 Cells):** Ideal `2 – 12 m` per cell (`boxH` clear height, earth `cover`, zero bearings, Winkler elastic foundation).
9. **`extra` — Extradosed Bridge:** Economical `80 – 200 m` spans (`L/D ~ 30 – 45`).
10. **`cs` — Cable-Stayed Bridge:** Economical `150 – 500 m` main spans (`L/D ~ 45 – 70`).
11. **`arch` — Bowstring / Tied-Arch Bridge:** Economical `40 – 140 m` spans (`rise ~ L/6`).
12. **`susp` — Suspension Bridge:** Very long valley crossings (`> 300 m`).

## 3. Expansion Joints & Parapets (IRC:5 & IRC:6)
- **Movement Range `<= 50 mm` (Spans <= 30 m):** Strip Seal elastomeric-steel expansion joint (`40–80 mm` gap).
- **Movement Range `80 – 320 mm`:** Modular Multi-Gap Strip Seal or Finger-Plate joint.
- **Expansion Length Definition (`L_exp` vs `L_eff`):** `L_exp` = total deck length c/c Expansion Joints (typically `L_eff + 1.2 m` overhang = `0.6 m` each end beyond bearing centerline `c/c`). Always verify `L_eff = L_exp - 2 * end_overhang` for bending moment!

## 4. BOQ & Stage-1 vs Stage-2 Cost Reconciliation Guidelines
- Stage-1 provides parametric concept quantities (`Concrete M25..M50 m^3`, `Fe500D Rebar MT`, `Prestress Strand MT`, `Structural Steel E350 MT`, `Bearings Nos`, `Piles/Excavation`, plus Rate Analysis with Contractor OH & Profit and GST).
- Stage-2 reconciles superstructure Steel (`MT`), Deck/Girder Concrete (`m^3`), Strand (`MT`), and Bearings (`Nos`) directly from the live MIDAS Civil NX finite-element cross-sections.
- Always overwrite indicative Stage-1 Rates in the **Rates** tab with your project's current state PWD SOR / NHAI DSR before preparing formal tenders.
