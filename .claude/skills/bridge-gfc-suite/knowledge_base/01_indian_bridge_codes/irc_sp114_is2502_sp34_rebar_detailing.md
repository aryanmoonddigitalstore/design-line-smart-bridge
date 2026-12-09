# IRC:SP:114-2018, IS:2502, SP:34 & IRC:112-2020 — Detailed Bridge Rebar & Seismic Detailing Reference
**Code References:** IRC:112-2020 / IS:2502-1963 / SP:34-1987 / IRC:SP:114-2018 / IS:13920-2016 / IRC:78-2014

## 1. IS:2502 Bar Bending Schedule Formulas, Mandrel Radii & Hook Allowances
- **Unit Mass of Reinforcing Steel (`kg/m`):** `w = d^2 / 162.2` (`T10=0.617`, `T12=0.888`, `T16=1.578`, `T20=2.466`, `T25=3.853`, `T28=4.834`, `T32=6.313`, `T36=7.990`).
- **Minimum Internal Mandrel Diameter (`D_m`, IRC:112 Table 15.2):**
  - `dia <= 16 mm`: `D_m = 4 * dia` (inner bend radius `r = 2 * dia`).
  - `dia > 16 mm` (`T20..T36`): `D_m = 7 * dia` (inner bend radius `r = 3.5 * dia`).
- **Standard Hook & Bend Deductions / Allowances (`IS:2502` & `IRC:112` Fe500D/Fe550D):**
  - **Shape `00 (Straight)`**: `L_cut = L_clear` (rounded UP to nearest `25 mm`).
  - **Shape `11 (L-Hook, 90° Standard Bend)`**: Straight tail beyond bend `>= 8 * dia` (`IS:2502` total hook allowance `= 12 * dia` beyond outer corner line, minus `2 * dia` `90°` bend deduction when summing outer leg lengths `A + B - 2d`).
  - **Shape `21 (U-Bar / Hairpin, Double 90° Bend)`**: `L_cut = A + B + C - 4 * dia`; leg height strictly bounded by `member_depth - top_cover - bot_cover - bar_dia` so U-legs never pierce top/bottom cover!
  - **Shape `41 (45° Double Cranked Slab/Beam Bar)`**:
    - Crank height `h_c = D_slab - cover_top - cover_bot - dia`.
    - Inclined `45°` travel `= 1.414 * h_c` over horizontal run `h_c`; net extra bar length `= 0.414 * h_c` per single crank (`0.828 * h_c` for symmetric double crank at both ends), plus end anchorage hooks if required.
    - Standard `SP:34` crank inflection location: `0.15 * L_eff` to `0.20 * L_eff` from face of support/web for continuous slab panels, or `0.10 * L_eff` for end supports.
  - **Shape `51 (135° Closed Seismic Stirrup / Rectangular Hoop)`**:
    - `L_cut = 2 * (B_core + D_core) + 2 * max(10 * dia, 75 mm)` (commonly `2*(B_c + D_c) + 20*dia` to `24*dia`).
    - True `135°` geometry wraps tangentially around the corner longitudinal bar (`-45°` to `+90°` and `0°` to `+135°` circular mandrel arc) with both straight tails pointing diagonally **inward** (`45°`) into the confined concrete core.
  - **Shape `77 (Continuous Helical Spiral)`**:
    - Number of pitched turns `N_turns = (H_confined / pitch)` plus `1.5` flat anchor turns at top and `1.5` flat anchor turns at bottom, terminating in `135°` inward core hooks (`>= max(10 * dia, 75 mm)`).
    - `L_cut = N_turns * sqrt((pi * D_core)^2 + pitch^2) + 3.0 * (pi * D_core) + 24 * dia`.

## 2. IRC:112-2020 Design & Detailing Clauses (Cl. 12, 14, 15, 16)
- **Design Bond Stress & Basic Anchorage Length (`Cl. 15.2.2`):**
  - Design ultimate bond strength `f_bd = 2.25 * eta_1 * eta_2 * f_ctd` (`eta_1 = 1.0` good bond, `0.7` top bars in `>250 mm` pour; `eta_2 = 1.0` for `dia <= 32 mm`, `(132 - dia)/100` for `dia > 32 mm`).
  - Typical full tension anchorage/lap `l_bd` for `Fe500D`: `M30 -> ~45*dia`, `M35 -> ~41*dia`, `M40 -> ~38*dia`, `M45 -> ~35*dia` (in poor bond top zones multiply by `1.43`; for `100%` tension lap multiply by `alpha_6 = 1.4` to `1.5`, stagger laps so `<= 50%` bars lap at one section!).
- **Flexural Curtailment (`Cl. 15.2.3`):**
  - At least `1/3` of positive mid-span `A_st` in simply-supported members (`1/4` in continuous members) MUST continue unbroken into the support and anchor `>= 10 * dia` past centerline of bearing.
  - Curtailed bars (`<= 50%` staggered) extend beyond theoretical bending-moment cut-off point by `a_l + l_bd`, where shift `a_l = z * cot(theta) / 2 ≈ d` (effective depth).
- **Shear & Torsion Links (`Cl. 10.3 & 16.5.2`):**
  - Minimum shear reinforcement ratio `rho_w,min = (0.08 * sqrt(f_ck)) / f_yk`.
  - Maximum longitudinal link spacing `s_l,max = min(0.75 * d, 300 mm)`; transverse leg spacing `s_t,max = min(0.75 * d, 600 mm)`.
  - Support high-shear zones (`0` to `0.25 * L` from bearing): tighten stirrup spacing to `90–125 mm c/c`; mid-span low-shear zone (`0.25 * L` to `0.75 * L`): `175–225 mm c/c` (`zoned_3` pattern saves `12–18%` stirrup steel!).

## 3. IRC:SP:114-2018 & IS:13920-2016 Seismic Ductile Detailing of Bridge Piers & Caps
- **Plastic Hinge Confinement Zone (`L_o`):**
  - Provide closely spaced ductile confinement at the bottom of cantilever piers and at both top & bottom of framed multi-column piers over length `L_o = max(D_pier, H_clear / 6.0, 450 mm)`, extending at least `max(0.5 * D_pier, 450 mm)` into the footing/pile-cap and pier-cap!
- **Maximum Transverse Pitch (`s_max`) in `L_o`:**
  - `s_max = min(6 * dia_long_min, D_least / 5.0, 150 mm)` — typically `90 mm` to `110 mm c/c` using `T12` or `T16` spirals/hoops in Seismic Zones IV & V.
- **Volumetric Confinement Ratio (`Circular Pier Spiral`, IRC:SP:114 Cl. 7.4):**
  - `rho_s >= max(0.12 * (f_ck / f_y), 0.45 * ((A_g / A_c) - 1) * (f_ck / f_y))`.
- **Rectangular Pier Confining Hoop Area (`A_sh`):**
  - `A_sh >= max(0.09 * s * h_c * (f_ck / f_y), 0.18 * s * h_c * ((A_g / A_k) - 1) * (f_ck / f_y))`, where `h_c` is cross-sectional dimension of confined core or max horizontal spacing between crossties/diamond ties (`<= 200 mm`).
- **Lap Splices in Piers:** Never place lap splices inside the plastic hinge zone `L_o`! Place staggered(`<= 50%`) lap splices exclusively in the mid-height region outside `L_o`, enclosed by transverse hoops `@ <= 100–125 mm`.

## 4. SP:34 & IRC:78 Component-Specific Detailing Standards
- **RCC Box Culvert / Underpass (`SP:34 Fig. 12.6`):**
  - Inner & outer meshes in top slab, bottom raft, and vertical side/central walls; `300x300 mm` (or `450x450 mm`) `45°` concrete haunches reinforced with `T12/T16 @ 150 mm` diagonal corner haunch bars on all corners.
  - Outer wall vertical bars bend `90°` **strictly inward** into top slab and bottom raft (`0` protrusion into backfill).
- **Hammerhead Pier Cap (`Corbel / Deep Beam`, `IRC:112 Cl. 16.6`):**
  - Primary tension steel concentrated at the **TOP** of cantilever overhangs (`T25/T32` with `90°` downward end hooks inside end cover), plus horizontal side-face crack-control U-loops (`A_sh >= 0.25 * A_st,top`) distributed over upper `2/3` of depth, and dense vertical multi-legged stirrups (`4-legged / 6-legged T12/T16 @ 100–125 mm`).
- **Pile Cap & Bored Piles (`IRC:78 Cl. 709`):**
  - Heavy orthogonal bottom flexural tension mat (`T20/T25 @ 110–150 mm` U-bars upturned at edges), top shrinkage/reverse-bending mat (`T16 @ 150–175 mm`), horizontal peripheral side lacer band (`3–4` rows `T16`), and bored pile longitudinal bars (`>= 0.4% A_g`, `75 mm` cover) extending full `l_bd (~45 * dia)` into the pile cap up to just below the top mat with perimeter `90°` hooks turned **radially inward**.
- **Cantilever Wall Abutment & Dirt Wall:**
  - Earth-face vertical cantilever bars (`T20/T25 @ 110–125 mm` in lower `0.55 H`, `50%` curtailed above `0.55 H + l_bd`), front-face shrinkage/seismic vertical mesh (`T16 @ 150–175 mm`), horizontal distribution bars (`T12/T16 @ 150–175 mm`), and Dirt-Wall vertical `U`-hairpins anchored inside the bearing seat cap strictly **above** the rear tapered corbel soffit.
