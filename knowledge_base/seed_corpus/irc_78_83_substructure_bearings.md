# IRC:78-2014 Foundations & Substructure + IRC:83 Bridge Bearings

**Code References:** IRC:78-2014 (Standard Specifications — Section VII Foundations & Substructure), IS:6403 (Bearing Capacity), IRC:83 Parts I, II & III (Bearings)

## 1. Scour Depth & Foundation Type Selection (IRC:78 Clause 703)
- **Lacey's Normal Scour Depth (`d_sm`):** `d_sm = 1.34 * (D_b^2 / f)^(1/3)`, where `D_b` = design flood discharge intensity per metre width (`Q_design / L_waterway`), `f = 1.76 * sqrt(d_50_mm)` silt factor.
- **Design Maximum Scour:**
  - Around Piers: `2.0 * d_sm` below HFL.
  - Around Abutments: `1.27 * d_sm` below HFL (assuming proper pitching/apron protection).
- **Foundation Depth & Grip Length:** Min `2.0 m` below scour bed for open foundations in non-erodible strata; for pile/well foundations, ensure adequate grip (`>= 1/3 * max scour` or pile socket in rock / stiff strata).
- **Auto Foundation Choice (SETU Screening Rule):**
  - Rock / Stiff dry or non-scouring hard soil: Open / Raft foundation (`SBC` via IS:6403 with `FoS = 2.5`).
  - Moderate/Deep Scour + Soft/Medium alluvial soil: Bored cast-in-situ RCC Piles (`750–1200 mm dia`, min 4 piles per group under pier/abutment) or Brick/RCC Well Foundation where heavy scour > `10 m` exists.
- **Open Raft Base Pressure Check:** `sigma_max = P/A + M/Z <= q_safe` (`1.25 * q_safe` allowed in Seismic combinations), **zero uplift (`sigma_min >= 0` -> eccentricity `e <= B/6`)**. Concentric alignment (`e = 0.000` under dead load where possible, e.g. Baramullah 26m open-raft abutment).

## 2. Substructure: Abutments, Piers, Dirt Wall & Seismic Stoppers
- **Piers:** Circular columns (`D = 1.0–1.8 m`) for multi-column bents, Hammerhead stems, or Wall piers (`t >= 0.8–1.2 m` oriented parallel to river skew flow). Check P–M interaction under Normal + Seismic combinations (`max rho <= 4%`).
- **Abutment Stem, Dirt Wall & Return Walls:** Active Earth Pressure via Coulomb/Rankine + Mononobe-Okabe dynamic increment `(alpha_h, alpha_v)` under Seismic; check overturning (`FoS >= 2.0` DL / `1.5` EQ) and sliding (`FoS >= 1.5` DL / `1.25` EQ) plus min `300 mm` thick dirt wall above bearing seat.

## 3. Bearings (IRC:83) & Articulation Modeling in Civil NX
- **Elastomeric Bearings (IRC:83 Part II):** Used for moderate vertical loads (`R_b <= 1200 kN` per bearing), simple spans up to ~`25–30 m` (cost-effective, shares horizontal braking/seismic across supports).
- **POT / POT-PTFE Bearings (IRC:83 Part III):** Used for high reactions (`R_b > 1200 kN`), wider decks, or Zone IV–V seismic restraint:
  - **Abutment A1 (Expansion End):** Guided Sliding POT-PTFE (Transverse restrained, Longitudinal free/sliding via PTFE) + Fixed at one inner/A2 end.
  - **Abutment A2 (Fixed End):** Fixed POT Bearing (`Dx, Dy, Dz` fixed; rotations `Rx, Ry, Rz` free).
- **Civil NX FE Articulation Rule:** Connect Girder End Nodes -> Bearing Top Node via rigid offsets (`RIGD`), and Bearing Top -> Pedestal Node via Elastic Links (`ELNK`, vertical axial stiffness `~1e6–1e7 kN/m`, longitudinal/transverse springs matching Fixed / Free-Guided / Elastomeric shear stiffness).
- **Seismic Stoppers / Shear Keys & Pedestals:**
  - Reinforced concrete or structural steel cantilever stoppers (`300 x 400 x 16 mm` steel or RC block `M35/M40`) flanking bearings on pier/abutment cap (`40 mm` horizontal seismic gap + `25 mm` elastomeric buffer pad), designed with **`R = 1.0`** to catch `1.5 * EQ` reaction if bearings disengage.
  - **Pedestals:** Minimum `400 mm` high reinforced concrete pedestals (`M35`/`M40`) providing bearing maintenance jacking clearance (`>= 150 mm` under girder soffit).

## 4. Bored Cast-in-Situ Pile Arrangement & Pile Cap Rules (IRC:78-2014 Cl. 709 & IS:2911 Part 1 / Sec 2)
- **Minimum Pile Centre-to-Centre Spacing (`IRC:78 Cl. 709.3.3` & `IS:2911 Pt 1/Sec 2 Cl. 6.6.2`):**
  - **Soil / Friction & Combined End-Bearing Piles:** Minimum **`3.0 × D`** centre-to-centre (`3.00 m` for `Ø1000 mm`, **`3.60 m` for `Ø1200 mm`**, `4.50 m` for `Ø1500 mm`, `6.00 m` for `Ø2000 mm`). Never compress pile pitch below `3.0D` in alluvial/cohesive/sandy soils (including under solid wall piers).
  - **Hard Rock Socketed End-Bearing Piles Only:** Minimum **`2.5 × D`** centre-to-centre (`3.00 m` for `Ø1200 mm`) is permitted strictly when piles transfer load primarily by end bearing / rock socketing into non-erodible hard rock.
  - **Group Capacity & Scour:** Ignore all skin friction and lateral subgrade resistance above Maximum Scour Level (`MSL`).
- **Pile Reinforcement & Clear Cover (`IRC:78 Cl. 709.4`, `IS:2911 Pt 1/Sec 2 Cl. 6.12.5–6.12.6`, `IRC:112 Table 14.2`):**
  - **Minimum Longitudinal Reinforcement:** `0.4%` of cross-sectional area (`Ac`) for piles carrying compression, increasing to `0.8%–2.0%` in seismic Zones III–V / bending-governed shafts (minimum `6` bars of `>= 12 mm`, typically `16–25 mm` HYSD Fe500D).
  - **Lateral Ties / Helical Spirals:** Minimum `8 mm` (typically `10–12 mm`) spiral/links at `<= 150 mm` pitch (`<= 100 mm` in seismic plastic hinge zone near pile cap junction).
  - **Clear Concrete Cover:** Minimum **`75 mm`** nominal clear cover to all reinforcement in bored cast-in-situ piles and earth-contact faces of pile caps (`IRC:78 Cl. 709.4` & `IRC:112 Table 14.2`).
- **Pile Cap Plan Size, Clear Edge Overhang, Embedment & Depth (`IRC:78 Cl. 709.5.1 – 709.5.4` & `IS:2911 Cl. 6.12.7`):**
  - **Clear Edge Overhang (`IRC:78 Cl. 709.5.1`):** Pile cap shall project by **at least `150 mm` clear beyond the outer face of the outer piles** (`edge c/c >= ceil50(max(0.5D + ovh_min, 0.625D))`: **`650 mm`** for `Ø1000`, **`750 mm`** for `Ø1200` at `150 mm` ovh, **`900 mm`** for `Ø1200` at `300 mm` ovh, **`950 mm`** for `Ø1500`, **`1250 mm`** for `Ø2000`). Minimum plan dimensions: `B_cap = (n_long - 1)·s_long + 2·edge`, `L_cap = (n_trans - 1)·s_trans + 2·edge` (e.g., `2×3` `Ø1200` at `3.60 m` -> **`5.10 m × 8.70 m`**; `2×4` -> **`5.10 m × 12.30 m`**). Avoid arbitrary `+2.0D` / `+2.2D` plan inflation or `3.2D/3.4D` pitch distortion.
  - **Pile Head Embedment & Cut-Off Level (`IRC:78 Cl. 709.5.2` & `IS:2911 Cl. 6.12.7`):** Cast concrete at least `600 mm` above Cut-Off Level (`COL`) to flush tremie laitance, chip back to sound concrete, embed the **sound pile concrete `75 mm` cleanly into the pile cap**, and project main pile cage bars full tension development length (`Ld`, min `600–900 mm` / `45φ–50φ` with standard 90° L-hooks) into the top mat of the pile cap.
  - **Levelling Course (`IRC:78 Cl. 709.5.3`):** Provide `150 mm` thick `M15` PCC levelling bed below the pile cap soffit.
  - **Minimum Pile Cap Depth (`IRC:78 Cl. 709.5.4`):** Overall thickness **`tc >= max(1500 mm, 1.5 × D)`** (e.g., `1500 mm` for `Ø1000`, `1800 mm` for `Ø1200`, `2250 mm` for `Ø1500`), verified for rigid pile-cap action, one-way beam shear (`IRC:112 Cl. 10.3.2`), two-way punching shear around column & outer piles (`IRC:112 Cl. 10.4`), and strut-and-tie bending tension.

## 5. Transition / Stepped-Seat Pier Caps (Varying Adjacent Spans — IRC:112 & IRC:78)
When an intermediate pier supports two adjacent spans of different structural depths (`D_left != D_right`, e.g., `18 m` RCC T-beam adjacent to `35 m` PSC I-girder or steel truss), the deeper girder governs the lower bearing seat elevation (`z_soffit_low = min(z_soffit_left, z_soffit_right)`):
- **Case A — Flat Cap (`|Δz_seat| < 25 mm`):** Uniform pier cap top (`z_cap_top_left == z_cap_top_right`) with equal standard pedestals (`300–400 mm`).
- **Case B — Tall Pedestal (`25 mm <= |Δz_seat| < 400 mm` default threshold, or `tall_pedestal` mode):** Pier cap top stays flat at the deeper-girder level (`z_cap_top_low = z_soffit_low - brg_h - ped_h_min`), and the shallower-girder side uses a taller reinforced pedestal (`ped_h_high = ped_h_min + |Δz_seat|`, typically kept `<= 700–800 mm` with horizontal shear ties & bursting mesh).
- **Case C — Stepped-Seat Pier Cap (`|Δz_seat| >= 400 mm` default threshold, or `stepped_cap` mode):**
  - Keep both bearing pedestals squat and uniform (`ped_h_left = ped_h_right = ped_h_min`, typically `300 mm`), and step the **concrete pier cap bench UP** on the shallower-girder side by exact `cap_step = |Δz_seat|` (`z_cap_top_high = z_cap_top_low + cap_step`), while keeping the pier cap soffit continuous at `z_cap_bot = z_cap_top_low - cap_h_low`.
  - **Lower-Bench Flexural & Shear Depth (`d_eff_low`):** Verify pier cap cantilever bending and corbel shear strictly on the lower-bench effective depth `d_eff_low = cap_h_low - cover - φ/2`.
  - **Step-Riser Vertical Hanger Reinforcement (`IRC:112` Strut-and-Tie):** Transfer the upper-bench bearing ULS reaction `V_Ed,step` down into the lower cap compression chord via closely spaced closed vertical hanger stirrups (`Ast,hanger = V_Ed,step / (0.87·f_y)`, e.g., `4L-T16 @ 100 c/c` across the step riser) plus horizontal U-lacing bars anchored `>= Ld` past the riser face.
  - **Unbalanced Dead-Load Moment:** Check the pier shaft and foundation for permanent unbalanced moment `M_unbal = (R_DL,deep - R_DL,shallow) × e_brg` induced by unequal adjacent span reactions acting at twin bearing eccentricity `e_brg`.
  - **3D FEA / Civil NX Modeling Rule:** Never anchor the pier cap top to `b_list[0][3]`; anchor the cap spine to `min(z_brg_top)` (`z_cap_top_low`) and link upper-bench bearing seats (`z_cap_top_high`) to the pier cap spine via rigid stepped-bench links (`RIGD`) with squat pedestals so deeper bearings never punch inside the pier cap.
