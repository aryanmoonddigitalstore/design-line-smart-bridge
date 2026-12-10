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
