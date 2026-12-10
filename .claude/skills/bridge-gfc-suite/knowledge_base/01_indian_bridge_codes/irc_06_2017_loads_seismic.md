# IRC:6-2017 Highway Bridge Loads, Impact, Wind & Seismic Criteria

**Code Reference:** IRC:6-2017 (Standard Specifications and Code of Practice for Road Bridges — Section II: Loads and Load Combinations)

## 1. Live Load Vehicles (Clause 204)
- **IRC Class A Train:** Standard wheel train (`27+27+114+114+68+68+68+68 kN` over `18.8 m` train + `1.2 m` spacing); 1-lane occupies `2.3 m` + `0.5 m` clearance (`c_w <= 4.25 m`: 1 lane Class A; `5.3 to <9.6 m`: 2 lanes Class A or 1 lane 70R; `9.6 to <13.1 m`: 1 lane 70R + 1 lane Class A or 3 lanes Class A).
- **IRC Class 70R Tracked:** `700 kN` total load uniformly distributed over two tracks of `4.57 m` contact length (`0.84 m` track width, `2.06 m` c/c). Governs shear and shorter-to-medium bending on 2-lane bridges.
- **IRC Class 70R Wheeled (Bogie / 7-Axle):** `1000 kN` total (`80 + 120 + 120 + 170 + 170 + 170 + 170 kN`). Controls local slab punching and short-to-medium axle effects.
- **IRC Class AA:** `700 kN` tracked (`3.6 m` track length) or `400 kN` wheeled bogie. Checked where Class AA governs over 70R.
- **Lane Reduction Factor (Table 6):** 2 lanes `1.00`, 3 lanes `0.90`, 4+ lanes `0.75` (applied when multiple lanes combine).
- **Live Load Congestion Factor (Clause 204.5):** Additional factor up to `1.15`–`1.40` where bridge approaches urban / industrial bottlenecks (where specified by authority).

## 2. Dynamic Impact Factor (Clause 208)
- **IRC Class A (Reinforced Concrete):** `I_f = 4.5 / (6 + L)` (`L` in metres).
- **IRC Class A (Steel Bridges):** `I_f = 9 / (13.5 + L)`.
- **IRC Class 70R Tracked:** `25%` up to `L = 5 m`, linearly decreasing to `10%` at `L = 9 m`, and constant `10%` beyond `L = 9 m` (and `10%` for steel/composite spans > `9 m`).
- **IRC Class 70R Wheeled / Class AA:** `25%` up to `L = 12 m`; beyond `12 m`, follows Class A curve capped appropriately (`10%` minimum for tracked).
- **Soil/Box Culverts under Cushion:** Impact decays linearly with earth fill depth `h_fill` (`I_f = 0` for `h >= 3.0 m`).

## 3. Braking, Centrifugal & Thermal Loads
- **Braking Force (Clause 211):** `F_br = 0.20 * (First 70R / Class A train)` + `0.10 * (subsequent trains in other lanes)`, acting at `1.2 m` above carriageway level (`50%`–`70%` transferred through fixed bearings to substructure, remainder shared across guided/elastomeric bearings per stiffness).
- **Thermal Gradient (Clause 215):** Temperature variation + vertical differential gradient across deck slab & steel/concrete webs (`+17.8 C / -10.6 C` typical for steel-concrete composite; `+17.8 C` positive & `-8.0 C` negative nonlinear gradient for PSC/RCC box/I-girders).

## 4. Seismic Action & Zone Factors (Clause 219)
- **Zone Factors (`Z`):** Zone II = `0.10`, Zone III = `0.16`, Zone IV = `0.24`, Zone V = `0.36`.
- **Importance Factor (`I`):** Normal bridges = `1.0`, Important arterial/NH/SH bridges = `1.2`, Critical lifeline bridges = `1.5`.
- **Response Reduction Factor (`R`):**
  - Elastomeric / POT-PTFE superstructure transfer with ductile RC multi-column piers: `R = 3.0` to `4.0`.
  - Integral/framed RC substructure: `R = 3.0` (`2.5` for low ductility / wall piers).
  - Bearings, seismic stoppers & shear keys: **`R = 1.0`** (elastic design force with no ductility reduction!).
- **Design Horizontal Seismic Coefficient:** `A_h = (Z / 2) * (I / R) * (S_a / g)`, where `S_a / g` depends on fundamental period `T_1` and soil type (Type I Hard/Rock, Type II Medium, Type III Soft).
- **Vertical Seismic (`A_v`):** Taken as `(2/3) * A_h` when vertical ground motion combines (`1.0 EQ_x + 0.3 EQ_y + 0.3 EQ_z`).

## 5. Partial Safety Factors (ULS & SLS Combinations — Table B.2 / B.3)
- **ULS Basic:** `1.35 DL + 1.75 SIDL(WC) + 1.50 LL(incl. Impact) + 0.90 Wind/Temp`.
- **ULS Seismic:** `1.35 DL + 1.75 SIDL(WC) + 0.20 LL + 1.50 EQ` (live load accompanies seismic at `0.20` on deck; `0.0` in vertical pier uplift check).
- **SLS Rare:** `1.0 DL + 1.0 SIDL + 1.0 LL + 0.60 Temp` (stress limits, decompression in PSC).
- **SLS Quasi-Permanent:** `1.0 DL + 1.0 SIDL + 0.0/0.2 LL` (long-term creep camber, crack width control `0.2–0.3 mm`).
