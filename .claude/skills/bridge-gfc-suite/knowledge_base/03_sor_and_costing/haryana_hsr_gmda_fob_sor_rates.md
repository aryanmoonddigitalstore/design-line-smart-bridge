# Haryana PWD HSR & GMDA Gurugram Foot Over Bridge (FOB) Reference Corpus (Verified July 2024 Packages)

This Knowledge Base reference consolidates verified Haryana Schedule of Rates (HSR) bridge/foundation items, GMDA FOB non-schedule rates, structural design basis parameters, RCDC foundation verification checks, and GFC drawing standards extracted from the 4 GMDA Gurugram FOB Packages (Millennium City / HUDA City Center, Raheja Mall, Sector-14, and Sheetla Mata Mandir).

## 1. Verified Haryana HSR & GMDA 2024 SOR Rates (`haryana_hsr_gmda_2024`)

| SOR / Item Code | Item Description | Unit | Verified Rate (INR) | Reference |
|---|---|---|---|---|
| `HSR-15.1(i)` | Earthwork in foundation excavation up to 3.0 m depth incl. setting out & dressing | cum | 79.00 | MoRTH Cl. 304 / HSR |
| `HSR-15.8.1` | PCC Grade M15 in Open Foundation complete (100–150 mm levelling course) | cum | 3,785.00 | MoRTH Cl. 1500/1700/2100 |
| `HSR-15.8.8.2` | RCC Grade M35 in Open Foundation (Footings, Pedestals, Plinth Beams, Pits) | cum | 4,042.00 | MoRTH Cl. 1500/1700/2100 |
| `HSR-15.45` | HYSD Bar Reinforcement Fe500/Fe500D in Foundation complete | MT | 64,781.00 | MoRTH Cl. 1600 |
| `HSR-27.28` | RCC Grade M35 in Superstructure (Batching Plant, Transit Mixer, Concrete Pump) | cum | 4,910.00 | MoRTH Cl. 1500/1700/2200 |
| `HSR-27.38` | HYSD Bar Reinforcement in Superstructure complete | MT | 62,283.00 | MoRTH Cl. 1600 |
| `HSR-27.43` | Mild Steel Railing complete as per drawing | rm | 2,971.00 | MoRTH Cl. 2703 |
| `GMDA-FOB-SS350CR` | Stainless Steel IRS 350CR Fabricated SHS/CHS Trusses, Columns & Base Plates | kg / MT | 313.00 / kg (3,13,000 / MT) | IRS 350CR / IS:800 |
| `GMDA-FOB-CHEQ6` | 6 mm thick SS Grade 409M Chequered Plate Flooring (IS:6911:2017) | kg | 215.00 | IS:6911:2017 |
| `GMDA-FOB-ROOF` | Self-supported arch Galvalume/Zincalume Sheet Roofing 1.00 mm BMT (1.075 mm TCT) | sqm | 1,276.00 | GMDA FOB Spec |
| `GMDA-FOB-SS304` | SS Grade 304 Tubular Railing (polished hollow tubes & plates) | rm / kg | 15,823.96 / rm (395.60 / kg) | GMDA FOB Spec |
| `GMDA-FOB-KOTA` | Kota Stone Slab Flooring over 20 mm thick base incl. polishing | sqm | 790.00 | HSR / DSR |
| `GMDA-FOB-BRICK` | Brick Masonry Class 7.5 in CM 1:4 above plinth level | cum | 3,642.94 | HSR / DSR |
| `GMDA-FOB-ESC` | Heavy-Duty 1000 mm Step-Width Escalator (Supply, Installation, Testing & Commissioning) | Nos | 25,00,000.00 | GMDA MEP Spec |

## 2. GMDA Departmental Cost Summary Overhead Structure
Applied sequentially on Total Civil Cost `"A"`:
- **GST:** `18.0%` on Civil Cost A
- **Utility Shifting:** `5.0%` on Civil Cost A
- **Contingency:** `2.8%` on Civil Cost A
- **Price Escalation:** `10.0%` on Civil Cost A
- **Consultancy Charges:** `1.0%` on Civil Cost A
- **Electrical Connection:** `2.0%` on Civil Cost A
- *(Total multiplicative factor on Civil Cost A = `1.388` → e.g. Millennium City FOB ₹ 5.00 Cr civil → ₹ 6.94 Cr total; Sheetla Mata Mandir FOB ₹ 3.91 Cr civil → ₹ 5.43 Cr total).*

## 3. Structural Design Basis (GMDA FOB Reference)
- **Typical Span Arrangements:** Single/2-span tubular steel Warren trusses spanning `28.45 m` to `62.26 m` C/C (`3.0 m` O/O walkway width, `6.6 m` clear headroom, `3.0 m` truss depth, `1:10` arched roof slope).
- **Floor & Pedestrian Loads:** Chequered Plate Dead Load = `1.0 kN/m²`; Pedestrian Live Load = `5.0 kN/m²` (IRC:6 / FOB standard).
- **Wind Load (IS:875 Part 3-2015, Gurugram/NCR):** Basic wind speed `Vb = 47 m/s`, Terrain Category 2, `k1 = 1.0`, `k2 = 1.0`, `k3 = 1.0`, `k4 = 1.0`, `kd = 0.90`, `ka = 1.0`, `kc = 0.90`, `Pz = 1.074 kN/m²`, `Pd >= 0.7·Pz`.
- **Typical Tubular Steel Sections:** Columns `SHS 275×275×10` / `SHS 250×250×10`; Truss Chords `SHS 180×180×8` & `SHS 180×180×6`; Diagonals/Webs `SHS 150×150×6`; Roof Purlins `SHS 100×100×6` & `SHS 80×80×5`; Bracing `CHS 139.7×4.8` & `CHS 114.3×4.5`; Bolts Grade `8.8` (`M36` anchor bolts on `600×600×25` base plate `BP1` with `8 mm` stiffeners + `50 mm` non-shrink grout).
- **Foundation & RCDC Verification Standards:**
  - Soil SBC = `12 t/m²` (`120 kPa`) at `2.0 m` depth below NGL; isolated (`F1–F6`) & combined (`CF1–CF2`) footings + `700×700` (`P1`) & `550×550` (`P2`) RCC pedestals + plinth beams (`230×450`) + `100 mm` PCC bed.
  - Mandatory RCDC checks: One-Way Beam Shear at `d` from column face (`tv < tc`), Two-Way Punching Shear at `d/2` perimeter (`tv < tc`), Tension/Uplift Shear check, and **Column-to-Footing Load Transfer Bearing Check**: `Concrete Bearing Capacity = 0.45 · fck · min(2.0, sqrt(A1 / A2)) · A_col >= Pu` (IS:456 Cl. 34.4 / IRC:112).
  - Clear Covers: Footing/Raft `50–75 mm`, Column/Pedestal `40–50 mm`, Retaining Wall soil face `40–75 mm`, Beams `25 mm`, Slab/Stair `20 mm`.
