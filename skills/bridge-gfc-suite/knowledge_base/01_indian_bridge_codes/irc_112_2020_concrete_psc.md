# IRC:112-2020 Code of Practice for Concrete Road Bridges (RCC & PSC)

**Code Reference:** IRC:112-2020 (Limit State Design for Reinforced & Prestressed Concrete Road Bridges)

## 1. Material Grades, Modular Ratio & Exposure (Section 6 & 14)
- **Recommended Structural Concrete:** RCC Bridges min `M30` (`M35` in moderate/severe exposure); PSC Girders min `M40–M50` (`M45` standard precast highway girder); Deck Slabs over girders min `M35–M40`; Substructure piles/piers min `M35`.
- **Modulus of Elasticity:** `E_cm = 5000 * sqrt(f_ck)` (IRC short-term secant `E_c = 22 * ((f_ck + 10)/10)^0.3` GPa; `M35 -> 32.3 GPa`, `M45 -> 34.8 GPa`, `M50 -> 36.0 GPa`).
- **Clear Cover (Table 14.2):** Mild `30–40 mm`, Moderate `40–45 mm`, Severe `50 mm`, Very Severe/Marine `65–75 mm` (`75 mm` for cast-in-situ bored piles).

## 2. Prestressed Concrete (PSC) Stress & Loss Criteria (Section 7 & 12)
- **Allowable Compressive Stress in Concrete (Cl. 7.9.2 & Cl. 12.2.1):**
  - **Stage-1 Yard Prestress Transfer (`CS1`, `t = t_0`, concrete strength `f_ci = fciRatio * f_ck`, typically `0.80–0.85 * f_ck`):** max **`0.50 * f_ci`** (`IRC:112 Cl. 7.9.2` short-term transfer/jacking); check extreme tensile fiber limit `<= f_ctm(t)`.
  - **Stage-2 Post-Deck Stressing (`CS3`, `t >= 28` days mature precast girder after wet deck slab pour on `L >= 25 m` 2-stage post-tensioned `psci` girders) & SLS Rare Combination (`Cl. 12.2.1`):** max **`0.48 * f_ck`**; under quasi-permanent combination `<= 0.36 * f_ck` (linear creep limit).
  - **Post-Tensioned vs Pretensioned End-Zone Control:** Highway `psci` I/L-girders and `box` girders use **Post-Tensioned** parabolic multi-strand cables (`12T15.2` / `19T15.2` inside corrugated ducts anchored at End-Block cones). End-zone and end-of-taper (`x ~ 0.10 L`) compression is controlled by **2-Stage Post-Tensioning (`CS1` + `CS3`), Parabolic Cable Draping (raising end anchors toward centroid), and Solid End-Block Web Widening (`850–900 mm`)** — **never** by Pretensioned PVC strand debonding (which applies only to factory pretensioned beds).
- **Prestressing Steel (Low Relaxation 15.2 mm 7-Ply Strand):** `f_pk = 1860 MPa`, jacking force limit `<= 0.76 * f_pk` (`1414 MPa` max lock-in stress before losses).
- **Prestress Losses (Section 7.9):**
  1. **Immediate Losses:** Friction (`mu * alpha + k * x`, `mu ~ 0.17–0.20`, `k ~ 0.002/m`), Anchorage slip (`delta_s ~ 6 mm`), Elastic shortening (`alpha_p * sigma_c,p * 0.5 * (n-1)/n` across sequential jacking).
  2. **Time-Dependent Losses (`t = infinity`):** Concrete creep (`phi ~ 1.6–2.2`), concrete shrinkage (`eps_cs`), steel relaxation (`rho_1000 <= 2.5%`). Total long-term loss typically ranges from `18%` to `24%` for post-tensioned highway girders.
- **No Tension Check:** Zero net tensile stress (`sigma_bottom >= 0.0 MPa`) under **SLS Rare** for Class 1 / Post-Tensioned highway girders (IRC:112 Exposure Severe/Coastal/Highway standard) or within `f_ctm` only when crack-control bonded reinforcement is checked.

## 3. Ultimate Flexure, Shear & Torsion (Section 8, 9 & 10)
- **Flexural ULS Capacity (`M_Rd`):** Parabolic-rectangular concrete stress block (`eta = 1.0` up to `M50`, `alpha_cc = 0.67`, `gamma_c = 1.50`), rebar `Fe500D` (`gamma_s = 1.15`).
- **Shear Design (`V_Rd,c` / `V_Rd,s` / `V_Rd,max`):** Variable strut inclination method (`cot(theta)` bounded between `1.0` and `2.5`, typically `1.0` to `1.5` with `sigma_cp` prestress compression beneficial factor `alpha_cw`).
- **Minimum Shear Reinforcement Ratio:** `rho_w,min = 0.072 * sqrt(f_ck) / f_yk`.
- **Minimum Longitudinal Tensile Reinforcement:** `A_s,min = max(0.26 * (f_ctm / f_yk) * b_t * d, 0.0013 * b_t * d)`.

## 4. Serviceability Limits (Section 12)
- **Live Load Deflection Limit (IRC:112 / IRC:21):** For concrete / PSC highway superstructures, maximum characteristic live load deflection (including impact) `delta_LL <= L_eff / 800` (with cantilevered portions checked against `L_c / 300`).
- **Crack Width (`w_k`):** Limit `w_k <= 0.30 mm` under quasi-permanent (RCC) and `<= 0.20 mm` under frequent combination (PSC / Severe exposure).
- **Web Thickness Minimum (PSC I-Girder):** Must clear duct OD (`85–100 mm` for `12T15`/`19T15`) plus `2 * cover` + `2 * stirrup dia` (`min 250–300 mm` at midspan widening to `450–600 mm` at end anchorage blocks).
