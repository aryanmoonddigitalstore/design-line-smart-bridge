# KB-05: Soil-Structure Interaction (p-y, t-z, q-z), Wells & Bearings (IRC:78, IS:2911, IRC:83)

## 1. Borehole SPT N Correlations for Civil NX Spring Generation

| Soil Type | SPT N (Corrected N60) | Unit Weight gamma (kN/m³) | Friction Angle phi (deg) | Undrained Cohesion c_u (kPa) | Elastic Modulus E_s (MPa) | Subgrade Modulus Coeff. eta_h (kN/m³) |
|---|---|---|---|---|---|---|
| Loose Sand / Silty Sand | 4 – 10 | 17.0 – 18.0 | 28 – 30 | 0 | 10 – 20 | 2,000 – 5,000 (submerged) |
| Medium Dense Sand | 10 – 30 | 18.5 – 19.5 | 31 – 36 | 0 | 20 – 50 | 5,000 – 12,000 (submerged) |
| Dense Sand / Gravel | 30 – 50 | 20.0 – 21.0 | 36 – 41 | 0 | 50 – 100 | 12,000 – 25,000 (submerged) |
| Soft to Medium Clay | 2 – 8 | 16.5 – 18.0 | 0 | 15 – 50 | 5 – 15 | k_h = 67 * c_u / D (constant) |
| Stiff to Very Stiff Clay | 8 – 30 | 18.5 – 20.0 | 0 | 50 – 150 | 15 – 45 | k_h = 67 * c_u / D (constant) |
| Weathered / Soft Rock (RQD 25–50%) | > 50 (Refusal) | 22.0 – 24.0 | 35 – 40 | 250 – 1000 | 150 – 500 | k_h = 200,000 – 500,000 kN/m³ |
| Sound Rock (RQD > 50%) | Refusal | 24.0 – 26.0 | 40 – 45 | > 1500 | 1000 – 5000 | Fixity at 1.5*D socket |

## 2. Pile Lateral (p-y), Skin Friction (t-z) & Tip (q-z) Springs (IS:2911 Pt-1 Sec-2)

### Lateral Winkler Springs (`/db/NSPR` below Maximum Scour Level)
- Depth `z` is measured **strictly below Maximum Scour Level (MSL)**, NOT below NGL!
- For sand/gravel: `k_h(z) = eta_h * z / D` (kN/m³). Nodal spring stiffness for tributary length `dz` (1.0–2.0 m): `K_x = K_y = k_h(z) * D * dz = eta_h * z * dz` (kN/m).
- **Group Reduction Factor (`p`-multiplier)**: For center-to-center pile spacing `s = 3.0*D`, apply group efficiency factor `0.70` (trailing rows) to `0.85` (average group) on `K_x, K_y`.
- **Liquefaction Reduction**: For loose saturated sand (`N60 < 15`, GWT near bed, Seismic Zone IV/V), reduce `eta_h` by `0.10` (90% degradation) in seismic load cases (`BNGR_SOIL_LIQ`).

### Vertical Axial Springs (`t-z` & `q-z`)
- Ultimate unit skin friction: `f_s = K_s * sigma'_v * tan(delta)` (sand, `K_s = 1.0`, `delta = 0.75*phi`) or `alpha * c_u` (clay, `alpha = 0.45–0.70`).
- Nodal `t-z` stiffness: `K_z_skin = (f_s * pi * D * dz) / 0.008` (mobilized at ~8 mm).
- Pile toe `q-z` spring (compression-only `NSPR TYPE='COMP', DIR=5`): `K_z_tip = (q_ult * A_tip) / (0.025 * D)`.

## 3. Well Foundation Modeling & IRC:78-2014 Grip Check

- Model well steining as hollow circular/double-D `BEAM` elements (`SECT` = `P` pipe) from well cap to cutting edge.
- Apply lateral passive soil springs below MSL using IRC:78 Appendix 3 elastic theory (`m_h = K_h` increasing linearly with depth below MSL).
- **IRC:78 Cl. 705.2 Grip Length**: Minimum embedment below MSL `>= 1/3` of max scour depth (measured from HFL) AND minimum `2.0 m` into non-scourable strata.
- Check base pressure at founding level: `sigma_max <= SBC_allow` (with 25% increase under seismic/wind per IRC:78 Cl. 706.1.3) and zero tension under SLS (`e <= D/8` for circular well).

## 4. Bridge Bearing Stiffness & Restraint Schemes (IRC:83 Parts I–IV)

### Elastomeric Bearings (IRC:83 Pt-II-2018)
- Applicable for vertical reaction `<= 2500 kN` and total horizontal translation `<= 40 mm` (spans 15–35 m).
- Shear modulus `G = 0.90 MPa` (900 kN/m²), bulk modulus `K_b = 2000 MPa`.
- Shape factor `S = (a * b) / (2 * h_i * (a + b))` where `a, b` = effective plan dimensions of steel laminate, `h_i` = single elastomer layer thickness (8–12 mm).
- Effective compression modulus: `E_c = 1 / (1 / (5 * G * S^2) + 1 / K_b)`.
- Civil NX `/db/ELNK` (`LINK: "GEN"`, vertical link `i -> j`):
  - `SDx = Kv = E_c * A_eff / T_e` (kN/m)
  - `SDy = SDz = Kh = G * A_plan / T_e` (kN/m)
  - `SRy = E_c * I_yy / T_e`, `SRz = E_c * I_zz / T_e` (kN·m/rad)

### POT-PTFE & Spherical Bearings (IRC:83 Pt-III / Pt-IV)
- Applicable for heavy reactions (`> 2500 kN`), long spans (`> 35 m`), continuous decks, or high skew/curvature.
- Standard 4-bearing scheme on a 2-girder/box pier:
  - **Fixed (`FIX`)**: `R_S = [True, True, True, False, False, False]` (transfers all `V, H_L, H_T`).
  - **Guided Longitudinal (`GL`)**: `R_S = [True, False, True, False, False, False]`, `SDR[1] = 10` (free along X, guides transverse Y).
  - **Guided Transverse (`GT`)**: `R_S = [True, True, False, False, False, False]`, `SDR[2] = 10` (guides longitudinal X, free along Y).
  - **Free (`FREE`)**: `R_S = [True, False, False, False, False, False]`, `SDR[1..2] = 10` (vertical support only; friction = `3–5%` of vertical reaction applied as static thermal/braking check).
