# KB-04: Closed-Loop Failure-to-Fix Automated Design Playbook

## 1. Superstructure Deflection & Serviceability Failures

### F01: Live Load Deflection Exceeds IRC Limit (`delta_LL > L/800` for PSC/Steel or `L/600` for RCC, IRC:112 Cl. 12.4 / IRC:24)
- **Trigger**: `abs(dz_LL_max) > L / 800` (or `L / 600` for RCC slab/T-beam; `L / 1000` with pedestrian comfort).
- **Minimal Fix Sequence**:
  1. Increase girder web depth `D` by `+100 mm` (increases `I_yy` by ~15–20% per step; check IRC:5 vertical clearance above HFL first!).
  2. If soffit clearance is locked: thicken bottom flange (`+50 mm` concrete or `+6 mm` steel plate) or add `+1` longitudinal girder line.
  3. For steel composite: upgrade concrete deck grade M35->M40 (minor gain) or add bottom flange cover plate in mid `0.6*L`.

### F02: Fundamental Vertical Frequency Too Low (`f_1 < 2.0 Hz` for Highway or `< 3.0 Hz` with Footpath)
- **Trigger**: Mode 1 vertical frequency from Eigenvalue `/post/TABLE` falls in pedestrian resonance band (1.6–2.4 Hz).
- **Minimal Fix Sequence**:
  1. Increase girder depth `D` by `+150 mm` or convert simply-supported spans to 2/3-span continuous over interior piers.
  2. For long-span cable-stayed/arch (`L > 100 m`): tune stay cable stiffness/area `+15%` or install tuned mass damper (TMD) flag.

## 2. Ultimate Strength (ULS) & Prestress Failures

### F03: ULS Flexural Capacity Fail (`M_Ed > M_Rd`, IRC:112 Cl. 8.2 / IRC:22 Cl. 603)
- **Trigger**: Demand/Capacity ratio `DCR_M > 0.98`.
- **Minimal Fix Sequence**:
  1. **RCC (`slab`, `tbeam`, `boxb`)**: Increase tension rebar ratio up to `rho_max = 0.025` (IRC:112 Cl. 16.5.1.1); if `x/d > x_u,max/d`, increase depth `D` by `+100 mm` or upgrade concrete grade (`M35 -> M40`).
  2. **PSC (`psci`, `box`)**: Add `+1` tendon (e.g., 12T15 or 19T15) or increase strands/cable (`12 -> 15 -> 19`), keeping eccentricity `e` within cover limits (`>= 100 mm` to duct CL).
  3. **Steel Composite (`splate`, `sbox`)**: Increase bottom flange thickness `+4 mm` (sagging) or top flange thickness `+4 mm` (hogging over pier), or upgrade `E250 -> E350`.

### F04: ULS Shear / Web Buckling Fail (`V_Ed > V_Rd,max`, IRC:112 Cl. 10.3 / IRC:24 Cl. 506)
- **Trigger**: Concrete strut crushing `V_Ed > V_Rd,max` or steel web shear buckling `V_Ed > V_b`.
- **Minimal Fix Sequence**:
  1. **RCC / PSC**: Flare web thickness at end blocks (`b_w`: `300 -> 450 mm` over `0.10*L` using `TAPERED` section) and reduce stirrup spacing (`150 -> 100 mm`).
  2. **Steel**: Add intermediate transverse web stiffeners (`c/d <= 1.0` near supports) or increase web plate thickness `t_w` by `+2 mm` (`12 -> 14 -> 16 -> 20 mm`).

### F05: PSC Tension at Transfer or Quasi-Permanent Decompression Fail (IRC:112 Cl. 12.2 / Table 12.1)
- **Trigger**: Top fiber tension at transfer (`CS1`) `> f_ctm(t)` OR bottom fiber tension under SLS Quasi-Permanent (`CS5 + QP`) `> 0.0 MPa` (severe/very severe exposure) or `> f_ctm` (rare).
- **Minimal Fix Sequence**:
  1. **Transfer top tension fail**: Split stressing into 2 stages (60% Stage 1 on bare girder, 40% Stage 2 after deck slab hardens) or raise cable anchorages at girder ends (reduce end eccentricity).
  2. **Service bottom tension fail**: Increase total prestress force by `+10%` (add strands/tendon) and lower midspan cable CG by `25–50 mm` within clear cover.
  3. **Compression > 0.48 f_ck(t) at transfer**: Increase transfer age `7d -> 14d` or upgrade girder concrete `M45 -> M50 -> M55`.

## 3. Substructure, Bearing & Geotechnical Failures

### F06: Pier Column P–M–M Seismic Interaction Fail (IRC:112 Cl. 8.3 & IRC:SP:114-2018)
- **Trigger**: Pier base biaxial P–M utilization `> 1.0` under `ULS_SEISMIC`.
- **Minimal Fix Sequence**:
  1. Increase longitudinal rebar ratio up to `2.5%` (limit `<= 4.0%`, IRC:112 Cl. 16.2.2; preferred `<= 2.5%` for constructability).
  2. Increase circular pier diameter `+150 mm` (or wall pier thickness `+150 mm`).
  3. Switch fixed bearings to elastomeric/seismic isolation bearings to lengthen period `T` and reduce spectral acceleration `S_a/g`.

### F07: Pile Lateral Deflection (> 12 mm SLS) or Pile Uplift / Geotechnical Capacity Fail (IS:2911 & IRC:78)
- **Trigger**: Pile head lateral displacement `> 12 mm` (or `1% D`), max axial compression `> Q_allow`, or tension uplift under seismic/wind.
- **Minimal Fix Sequence**:
  1. **Axial / Uplift fail**: Increase pile length by `+3.0 m` (deeper into dense stratum/rock socket) or increase pile count (`4 -> 6 -> 8`) and widen pile cap (`spacing >= 3.0*D`).
  2. **Lateral deflection fail**: Upgrade pile diameter (`1.0 m -> 1.2 m -> 1.5 m`), which increases `E*I` by `2.07x` and `2.44x` respectively!

### F08: Bearing Uplift, Shear Strain > 0.70, or Excessive Rotation (IRC:83 Pt-II / Pt-III)
- **Trigger**: Minimum vertical reaction `R_z,min < 0` (uplift), elastomeric shear strain `gamma_q > 0.70` (or total strain > 5.0), or shape factor fail.
- **Minimal Fix Sequence**:
  1. **Elastomeric shear strain fail**: Increase total elastomer thickness `T_e` (`+12 mm` layer) or switch to POT-PTFE / Spherical bearings if horizontal movement `> 40 mm` or vertical load `> 2500 kN`.
  2. **Skew obtuse/acute corner uplift**: Shift bearing centerline inward, add hold-down prestressed tie-down bars, or switch from multi-bearing to single central spherical bearing on narrow box girders.
