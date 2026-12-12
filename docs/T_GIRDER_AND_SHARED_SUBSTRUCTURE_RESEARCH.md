# RCC T-Girder Superstructure & Shared Pile/Wall Substructure — Complete DXF & Visual Zoomed Research (`K-217`)

**Date:** 2026-12-12 | **Consultancy:** Aaklan Infra Consultancy (`Design Line Smart Bridge MIDAS`)  
**Methodology:** 100% Vector DXF parsing (`ezdxf`) + High-Contrast Dark-Ink Separate View Rendering + `2×2` / `4×2` / `1×4` Zoomed Vector Sub-Crops visually verified via Vision (`read_file`) across **all 3 Batches (22 reference DXFs, 57 separate views, 236+ zoomed sub-crops)**.  
**Reference Sources:**
- Batch 1 (`RCC T-Girder\001–004`): Precast Composite RCC Bulb-T / I-Girder GA, Dimensions, Longitudinal Girder Reinforcement, Lifting Lugs
- Batch 2 (`RCC T-Girder\005–007` + `GAD 3G/4G/5G` + `GAD MultiSpan`): End Cross Girder / Diaphragm, Deck Slab + Crash Barrier, Elastomeric Bearing & Pedestal (`IRC:83 Part II`), MoRTH 3/4/5-Girder T-Beam GADs
- Batch 3 (`Composite Steel Grider\05, 06, 08, 09, 10, 11, 12, 13, 14, 15, 16`): **NEW Shared Substructure & Foundation Shapes** — (S1) Bored Pile + Pile Cap + Wall-Type Abutment + Solid Return Wall + Dirt Wall + Flared Abutment Cap + Approach Corbel, and (S2) Bored Pile + Pile Cap + Wall-Type Pier (with Semicircular Cutwaters) + Flared Pier Cap + Pedestal — **plugged into BOTH `tbeam` (RCC T-Girder) AND `psci` (PSC I-Girder)!**

---

## 1. Specific Component Shapes Matrix (Shape-Bound 2D ↔ 3D Coupling `K-213`/`K-214`)

| Component | Shape Code | Description | Bridge Types Enabled | 2D Native DXF/PDF | 100% 3D Rebar Cage |
|---|---|---|---|---|---|
| **Superstructure Longitudinal Girder** | `TB-01` | Precast/Cast-in-Situ RCC Bulb-T Girder (3-Zone: End Block + Taper + Mid-Span Bulb-I, `0` PT cables, multi-tier bottom flexural steel + hourglass bulb/flange links + deck shear connectors + lifting hooks) | `tbeam_3g` (3/4/5/6 Girders) | `T01_Girder_Dim`, `T02_Girder_Reinf`, `T03_Lifting_Lugs` | **YES (1:1)** |
| **Cross Girder & End Diaphragm** | `TB-02` | Precast + Cast-in-Situ End Diaphragm & Intermediate Cross Girder with `100t` Jack Pockets & 2-Layer `8Ø` Jack Mesh | `tbeam_3g` | `T04_Cross_Girder_Diaphragm` | **YES (1:1)** |
| **RCC Deck Slab & Crash Barrier** | `TB-03` | Cast-in-Situ Composite Deck Slab (`2.5%` cross-slope, haunches over girders, thickened end slab) + New Jersey RCC Crash Barrier (`M40`) + Staggered Laps | `tbeam_3g` | `T05_Deck_Slab_Crash_Barrier` | **YES (1:1)** |
| **Elastomeric Bearing & Pedestal** | `BR-02` | Laminated Chloroprene Elastomeric Bearing (`IRC:83 Part II`, `H = 2*t_cov + n_p*t_p + (n_p-1)*t_e`) + RCC Pedestal + Bearing & Jack `8Ø@75` Meshes | **`tbeam_3g` AND `psci`** (SHARED!) | `T06_Elastomeric_Bearing_Pedestal` | **YES (1:1)** |
| **Abutment + Pile Cap + Bored Piles** | `AB-02 + PF-01` | Wall-Type Abutment (`B_stem`) + Solid Return Walls (`T_ret`) + Dirt Wall (`T_dirt`) + Flared Abutment Cap + Approach Slab Corbel (`DETAIL Y`) on Rectangular Pile Cap (`N_px × N_py` Bored Piles) | **`tbeam_3g` AND `psci`** (SHARED!) | `S11_Pile_Cap_Abutment`, `S12_Wall_Abutment_Return_Dirt` | **YES (1:1)** |
| **Wall-Type Pier + Flared Pier Cap + Pile Cap** | `PR-01 + PF-02` | Wall-Type Pier with Semicircular Cutwaters (`R = T_pier/2`) + Flared Pier Cap (6-legged trapezoidal stirrups) + Pedestals on Rectangular Pile Cap (`N_px × N_py` Bored Piles) | **`tbeam_3g` AND `psci`** (SHARED!) | `S13_Pile_Cap_Pier`, `S14_Wall_Pier_PierCap` | **YES (1:1)** |
| **Parametric Multi-Girder GAD** | `GAD-TB` | 3/4/5-Girder RCC T-Beam GAD (Elevation, Top Plan, Cross-Sections B-B & C-C, Camber Table 1, Multi-Span Pier/Abutment Integration) | `tbeam_3g` | `T00_TBeam_GAD` | **Full Bridge 3D** |

---

## 2. Batch 1 — RCC Bulb-T Longitudinal Girder (`001–004`)

### 2.1 Concrete Geometry Variables (All Parametric — Zero Hardcoding)
| Variable | Reference Value (`001–004`) | Formula / Coupling to Stage-1 `P` |
|---|---|---|
| `L_eff` (`c/c bearing`) | `18,024 mm` (26° skew; square `16.2 m`) | `P.span_m * 1000` (or `L_clear` adjusted for bearing setback) |
| `a_brg` (girder overhang past bearing) | `500 mm` | `max(400, round(0.025*L_eff, -1))` (default `500 mm`) |
| `L_girder` (overall girder length) | `19,024 mm` (`L_eff + 2*a_brg`) | `L_eff + 2 * a_brg` |
| `L_end` (rectangular end block length) | `1,778 mm` (`500 + 1278`) | `a_brg + max(1000, round(0.07*L_eff))` |
| `L_taper` (web taper transition) | `975 mm` | `max(750, round(0.055*L_eff))` |
| `L_mid_half` (mid-span half-length) | `6,759 mm` (`(L_girder - 2*L_end - 2*L_taper)/2`) | `(L_girder - 2*(L_end + L_taper)) / 2` |
| `H_total` (composite depth) | `1,800 mm` (`210 + 1590`) | `P.deck_thk_mm + P.girder_depth_mm` (`≈ L_eff/10` to `L_eff/12`) |
| `t_slab` (deck slab thickness) | `210 mm` (`250 mm` in MoRTH GAD) | `P.deck_thk_mm` |
| `H_g` (precast girder depth) | `1,590 mm` | `P.girder_depth_mm` |
| `B_top` (top flange width) | `800 mm` | `P.top_flange_w_mm` (default `800 mm`) |
| `t_top_avg` (top flange edge thk) | `150 mm` (`140` low / `160` high @ `2.5%`) | `150 mm` ± `0.5 * B_top * cross_slope` |
| `h_top_haunch` (top haunch drop) | `100 mm` mid / `35 mm` end | `100 mm` mid, `35 mm` end block |
| `B_web` (mid-span web width) | `300 mm` (`325 mm` in MoRTH GAD) | `P.web_thk_mm` |
| `B_bulb` (bottom bulb / end-block width) | `625 mm` | `P.bot_flange_w_mm` (default `625 mm`) |
| `h_bulb_vert` + `h_bulb_splay` | `250 mm` + `150 mm` = `400 mm` | `h_bulb_vert = 250`, `h_bulb_splay = 150` |
| `N_g` / `S_g` / `L_cant` | `4` / `3,000 mm` / `1,500 mm` (`12,000` deck) | `P.n_girders`, `P.girder_spacing_mm`, `(P.deck_w_mm - (N_g-1)*S_g)/2` |
| `t_diaph_end` / `t_diaph_int` | `300 mm` / `300 mm` | `P.diaph_thk_mm` |
| `cover` / `f_ck` / `f_y` | `40 mm` / `M35` / `Fe 500D` | `P.cover_mm`, `P.fck_girder`, `P.fy_mpa` |
| `L_dev` (anchorage / curtailment ext.) | `36 * d` (`1,200 mm` for `32Ø`) | `round_up_50(36 * dia)` (`Cl. 15.2.3 IRC:112`) |

### 2.2 Complete Longitudinal Girder Bar Research Table (`003 Reinforcement Details.dxf` — 19 Marks + Mesh + Spacer + Hook)
| Mark | Dia (mm) | Spacing / Nos. | Exact Bend Shape & Formula | Variable Dependency | Concrete Placement | Distribution Path | Structural Function |
|---|---|---|---|---|---|---|---|
| **`01`** | `32` (`d_bot`) | `6 NOS.` (`n_bot_r1`) | U-bar: straight `L_girder - 2*cov` + `400 mm` 90° vertical turn-up at both ends | `L_girder`, `cov`, `h_hook=400`, `B_bulb` | Bottom Row 1 (`y = cov + d_st + d/2 = 72 mm`), symmetric across `B_bulb` (`72,80,83,155,83,80,72` for 625) | Transverse across `B_bulb` | Primary full-length flexural tension steel |
| **`02`** | `32` (`d_bot`) | `2 NOS.` (`n_bot_r2_full`) | U-bar: straight `L_girder - 2*cov - 2*d` + `400 mm` 90° turn-up both ends | `L_girder`, `cov`, `d_bot`, `B_bulb` | Bottom Row 2 (`y = 72 + 64 = 136 mm`), outermost pair (`x = ±(B_bulb/2 - 72)`) | Transverse outer pair | Full-length Row 2 flexural & anchorage steel |
| **`2a`** | `32` (`d_bot`) | `2 NOS.` (`n_bot_r2_c1`) | Straight bar, `L = L_mid_full + 2*L_dev` (`13518 + 2*1200 = 15918 mm`) | `L_mid_half`, `L_dev=36d` | Bottom Row 2 (`y = 136 mm`), inner pair (`x = ±77.5 mm` around CL) | Mid + Taper (`1200` past taper end) | Curtailed Row 2 positive moment flexural steel (Sec A-A, B-B) |
| **`2b`** | `32` (`d_bot`) | `2 NOS.` (`n_bot_r2_c2`) | Straight bar, `L = 2*(2/3*L_mid_half) + 2*L_dev` (`9012 + 2400 = 11412 mm`) | `L_mid_half`, `L_dev=36d` | Bottom Row 2 (`y = 136 mm`), middle pair (`x = ±160.5 mm`) | Central `2/3` mid-span + `1200` ext. | Peak mid-span flexural tension steel (Sec A-A only!) |
| **`05`** | `10` | `200 c/c` | **Hourglass Cross-Over Bulb Confinement Link**: flat along soffit `(B_bulb-2*cov)`, vertical `h_bulb_vert`, 45° splay, crosses X in web neck, vertical legs `(B_web-2*cov)` | `B_bulb`, `B_web`, `h_bulb_vert`, `h_bulb_splay`, `cov` | Mid-span bulb zone (Sec A-A, B-B) | Longitudinal over `L_mid_full` @ `200 c/c` | Confines heavy bottom bulb rebar against splitting & shear-tension |
| **`5a`** | `10` | `100 c/c` | Same Hourglass Bulb Link (`B_bulb` tapering to end block) | `B_bulb`, `B_web`, `L_taper` | Taper zone (Sec C-C) | Longitudinal over `L_taper` @ `100 c/c` | High-shear taper zone bulb confinement |
| **`06`** | `10` | `6 NOS.` | Straight bar, `L = L_mid_full + 2*L_lap_top` (`L_lap = 1000 mm`) | `L_mid_half`, `B_top` | Top flange upper row (`y = H_g - cov - d/2`), 6 bars across `B_top` | Transverse across `B_top` | Mid-span top flange compression & lifting steel |
| **`6a`** | `12` | `6 NOS.` | L-bar: straight `L_end + L_taper + L_lap/2` + `400 mm` 90° down leg at girder end | `L_end`, `L_taper`, `L_lap=1000` | End/taper top flange upper row (laps `1000 mm` with `06`) | Transverse across `B_top` | End-zone hogging/handling & anchorage top bars |
| **`07`** | `10` | `2+2 NOS.` | Straight bar, `L = L_mid_full + 2*L_lap_top` | `L_mid_half`, `B_top`, `h_top_haunch` | Top flange bottom corners + mid-haunch slopes (`2` left + `2` right) | Mid-span top haunch | Top flange underside & haunch crack control |
| **`7a`** | `10` | `2+2 NOS.` | L-bar: `400 mm` 90° down leg at girder end, laps `1000 mm` with `07` | `L_end`, `L_taper`, `L_lap=1000` | End/taper top flange underside & haunch | End + Taper zone | End-zone top flange corner longitudinal bars |
| **`08`** | `10` | `200 c/c` (vert) | Straight longitudinal bar with short inward hook at taper face | `L_mid_half`, `H_web`, `cov` | Both faces of `B_web` (`300 mm`), from bulb splay to top haunch | Vertical along web height @ `200 c/c` | Web side-face shrinkage, crack-width & torsion steel (`IRC:112`) |
| **`09`** | `10` | `200 c/c` (vert) | Straight along end-block outer face → angles along `L_taper` → **crosses X inside web over `1500 mm` lap** | `L_end`, `L_taper`, `B_bulb`, `B_web` | Both outer faces of End Block (`625`), overlapping `08` by `1500 mm` | Vertical along end-block height @ `200 c/c` | End-block bursting/side-face steel anchored past taper |
| **`10`** | `2L-10` | `200 c/c` | Closed rectangular vertical stirrup (`B_web - 2*cov` wide, projects **+130 mm into deck slab**, `135°` hooks top-left) | `B_web`, `H_g`, `t_slab`, `cov` | Mid-span `B_web` core (Sec A-A, B-B) | Longitudinal over `L_mid_full` @ `200 c/c` | Mid-span vertical shear + composite deck-girder interface shear! |
| **`10a`** | `2L-16` | `100 c/c` | Closed rectangular vertical stirrup (`B_web - 2*cov` wide, projects into deck slab, `135°` hooks) | `B_web`, `H_g`, `t_slab`, `L_taper` | Inner core of Taper Zone (Sec C-C) | Longitudinal over `L_taper` @ `100 c/c` | High-shear taper core vertical shear & deck interface tie |
| **`11`** | `2L-16` | `100 c/c` | Wide closed vertical stirrup (`B_bulb - 2*cov` in end block, **varies width linearly** across `L_taper`, projects into deck) | `B_bulb`, `B_web`, `H_g`, `t_slab`, `L_end`, `L_taper` | Full End Block (Sec D-D) + outer envelope of Taper (Sec C-C) | Longitudinal over `L_end + L_taper` @ `100 c/c` | End-zone high shear + bearing bursting + deck interface tie |
| **`12`** | `10` | `200 c/c` | **Inverted Hourglass Top Flange Link**: flat across top flange, drops edges, angles along haunch, crosses X in web neck | `B_top`, `B_web`, `t_top_avg`, `h_top_haunch` | Mid-span top flange (Sec A-A, B-B) | Longitudinal over `L_mid_full` @ `200 c/c` | Top flange cantilever & transverse bending confinement |
| **`12a`** | `10` | `100 c/c` | Same Inverted Hourglass Top Flange Link (closer spacing) | `B_top`, `B_web`, `L_end`, `L_taper` | End + Taper zones (Sec C-C, D-D) | Longitudinal over `L_end + L_taper` @ `100 c/c` | High-shear end/taper top flange confinement |
| **`13`** | `10` | `200 c/c` | **Top Flange 180° Closed Hairpin U-Link**: spans `B_top - 2*cov` horizontally with 180° return loops both edges | `B_top`, `t_top_avg`, `cov` | Mid-span top flange horizontal plane (Sec A-A, B-B) | Longitudinal over `L_mid_full` @ `200 c/c` | Top flange transverse shear & edge spalling control |
| **`13a`** | `10` | `100 c/c` | Same Top Flange 180° Hairpin U-Link | `B_top`, `L_end`, `L_taper` | End + Taper top flange (Sec C-C, D-D) | Longitudinal over `L_end + L_taper` @ `100 c/c` | End/taper top flange edge confinement |
| **Mesh-A** | `8` | `5@75 = 375` (`450×450`, 2 layers) | Continuous serpentine grid `37.5 + 5@75 + 37.5 = 450 mm` both ways | `B_bulb`, `a_brg` | Centered over `CL Bearing`, 2 layers just above `01/02` | 2 horizontal layers above bearing | Concentrates bearing compression & prevents soffit bursting |
| **Spacer** | `32` | `@ 1000 c/c` | Straight transverse bar (`B_bulb - 2*cov - 2*d_st`) | `B_bulb`, `L_girder` | Between Bottom Row 1 (`01`) and Row 2 (`02/2a/2b`) | Longitudinal @ `1000 c/c` | Maintains exact `32 mm` clear gap (`64 mm c/c`) for concrete compaction |
| **Hook** | `4×12.7` strand | `2 NOS.` (1 each end) | Crossed Figure-8 loop: `180 mm` top projection with Rigid Metal Saddle → crosses in web → `250+250 mm` bottom anchors at `200 mm` above soffit | `H_g`, `a_brg` | Centered directly on `CL Bearing` at both ends | 1 assembly per end | Safe precast girder crane lifting & erection |

---

## 3. Batch 2 — End Cross Girder (`005`), Deck Slab (`006`), Elastomeric Bearing (`007`) & MoRTH GADs

### 3.1 End Cross Girder / Diaphragm (`005 Cross Girder.dxf` — 12 Marks + Jack Mesh)
- Concrete: `M35`, width `300 mm`, height `H_g - 75 mm` (soffit `75 mm` above girder soffit for jack clearance!), `100t` min jack capacity, precast coupler bars project `1,900 mm` for cast-in-situ bay splice.
- **Bar Marks:**
  - `1` (`32Ø`, 3 nos): Full-width top inverted-U (`150 mm` vertical end legs)
  - `2` (`32Ø`, 2 nos, outer bay) & `3` (`32Ø`, 2 nos, inner bay): 2nd top layer (`150 mm` below top)
  - `5` (`20Ø`, 3 nos, outer bay, `400 mm` end vertical leg) & `6` (`20Ø`, 3 nos, inner bay): Bottom Row 1 main bars
  - `7` (`20Ø`, 2 nos, outer bay) & `8` (`20Ø`, 2 nos, inner bay): Bottom Row 2 (`230 mm` above Row 1)
  - `9` (`2L-16 @ 125 c/c`, outer bay) & `10` (`2L-16 @ 125 c/c`, inner bay): Closed vertical shear stirrups (`135°` hooks)
  - `9a` (`2L-12`, 4 nos @ `100 c/c` in `400 mm` high-shear zone beside each girder & above jack pad)
  - `9b` (`2L-12`, 4 nos both faces, U-hairpin `400 mm` legs tying precast girder end block to diaphragm)
  - `11` (`12Ø`, 4 nos each face outer bay) & `11a` (`12Ø`, 4 nos each face inner bay): Side-face horizontal bars
  - **Jack Mesh:** `8Ø @ 75 c/c` in 2 layers (`450×450 mm` & `300×225 mm`) centered over `CL JACK`!

### 3.2 Cast-in-Situ Deck Slab & RCC Crash Barrier (`006 Deck Slab.dxf` — 18 Marks)
- Concrete: `M35` Deck Slab (`t_slab = 210–250 mm`, `2.5%` cross-slope), `M40` Crash Barrier (`450–500 mm` base × `900–1000 mm` height), `Fe 500`, `40 mm` clear cover, staggered `600 mm` laps (`K × 40d`).
- **Bar Marks:**
  - `1` & `1a` (`12Ø @ 110 c/c`): Transverse Top main bars (`100` down hooks both ends, `1a` staggered cantilever)
  - `2` (`12Ø @ 110 c/c`): Transverse Bottom main bars (`100` up hooks both ends)
  - `3` (`2×4-10Ø`): Longitudinal girder-top haunch bars
  - `4` (`10Ø @ 200 c/c`, `200` down hooks) & `5` (`10Ø @ 200 c/c`, straight): Longitudinal Top & Bottom distribution bars
  - `6` (`8Ø @ 200 c/c`, `700+700` V-bar) & `6a` (variable skewed): Transverse girder haunch V-bars
  - `7`, `7a`, `7b` (`3-16Ø` both sides, spacing `≤ 150 mm`): Cantilever fascia edge longitudinal bars
  - `8` (`10Ø @ 200 c/c`, `200` hook + `3000 mm` top end hogging) & `9` (`10Ø @ 200 c/c`, `4000 mm` continuity)
  - `10` & `11` (`2-16Ø` both sides): Expansion-joint pocket top & bottom edge bars
  - `12` (`12Ø @ 200 c/c`, `200` + inclined haunch + `600` top leg) & `13` (`11-12Ø`, `100` hooks): End thickened-slab bars (`Sec D-D, E-E`)
  - `14` (`13-12Ø` longitudinal) & `15` (`12Ø @ 150 c/c` closed New Jersey loop stirrup, `500/800` anchorage into deck): **RCC Crash Barrier**!

### 3.3 Elastomeric Bearing & Pedestal (`007 Bearing Pedestal Details.dxf` — SHARED FOR `tbeam` & `psci`!)
- Conforms to **`IRC:83 (Part II)-1987`**, Chloroprene elastomer (`60±5 IRHD`, Shear Modulus `0.8–1.2 MPa`, Min tensile `17 MPa`, Elongation `400%`, Adhesion `≥ 7 kN/m`), fixed on `6–25 mm` Epoxy Resin Mortar.
- **Exact Lamination Thickness Formula (Zero Mismatch!):**
  $$H_{\text{brg}} = 2\,t_{\text{cov}} + n_p\,t_p + (n_p - 1)\,t_e$$
  - Reference `007`: `B_brg × L_brg = 350 × 500 mm`, side elastomer cover `6 mm` → steel plates `338 × 488 mm`, `t_cov = 6`, `n_p = 4` plates × `5 mm` + `3` inner layers × `12 mm` = **`68 mm` exact!**
- **Pedestal:** `(B_brg + 300) × (L_brg + 300) = 650 × 800 mm` (`150 mm` clear collar all around), height `H_ped` (min `250–450 mm` adjusted for cross-slope), reinforced with `12Ø @ 75 c/c` inverted-U bars both ways + `10Ø @ 125` perimeter ties + **`8Ø @ 75 c/c` Bearing Mesh (`575×575`)** + **Jack Mesh (`425×425`)**!

---

## 4. Batch 3 — NEW Shared Substructure & Foundation Shapes (`05–16` — FOR BOTH `tbeam` AND `psci`!)

### 4.1 Shared Shape S1: Bored Pile + Pile Cap + Wall-Type Abutment + Solid Return Wall + Dirt Wall + Flared Cap (`AB-02 + PF-01`)
- **Concrete:** `M35` (Piles, Pile Cap, Abutment Stem, Cap, Dirt Wall, Return Wall), `M15` `100 mm` PCC levelling course; `Fe 500`; Covers: **Pile `50 mm`**, **Pile Cap `75 mm`**, **Abutment/Walls `40–50 mm`**; Bond `40d`, Lap `72d` (`50%` max staggered); Pile test per `IS:2911 (Part 1/Sec 2)`.
- **Parametric Pile Group & Pile Cap (`B3_08` `PG1`):**
  - `D_pile` = `1,200 mm` (parametric `1000–1500 mm`), `S_pile = 3.0 * D_pile = 3,600 mm`, `e_pile = 750 mm` (`≥ 0.625 * D_pile`, min `150 mm` clear past pile face).
  - `N_px × N_py` = `3 × 4 = 12 piles` (scales with bridge width `B_deck`: `N_py = max(3, ceil((B_deck - 1.5)/S_pile) + 1)`!).
  - `L_pcap_LL = (N_px - 1)*S_pile + 2*e_pile` (`8,700 mm`), `W_pcap_TT = (N_py - 1)*S_pile + 2*e_pile` (`12,300 mm`), `D_pcap = 1.5 * D_pile = 1,800 mm`.
  - Pile concrete embeds `50 mm` into cap; Pile vertical bars (`6`) project `1,000 mm` (`≥ 40d`) straight into cap with 90° inward bends!
  - **Pile & Pile Cap Bars (`1..8`):**
    - `1` (`25Ø @ 100` bot L-L U-up), `2` (`16Ø @ 100` bot T-T U-up), `3` (`16Ø @ 100` top L-L U-down), `4` (`16Ø @ 100` top T-T U-down), `5` (`16Ø`, `9 NOS.` all-around perimeter ties), `6` (`25Ø`, `25 NOS.` pile longitudinal bars), `7` (`12Ø @ 100` circular spirals top/bottom `1,000 mm`), `8` (`10Ø @ 150` mid-shaft spirals).
- **Wall-Type Abutment + Solid Return Wall + Dirt Wall + Flared Cap (`B3_10`, `B3_11` — 30 Bar Marks `1..30`):**
  - Wall Stem: `T_stem = 1,200 mm`, width `W_abut` (`11,850 mm` or `B_deck`), height `H_stem`; Abutment Cap: `W_cap = T_stem + 2*225 = 1,650 mm`, depth `600 mm` (`300` vert + `300` flare); Dirt Wall: `T_dirt = 300 mm` + Approach Slab Corbel `DETAIL Y` (`200 × 300 mm`); Solid Return Walls: `T_ret = 500 mm`, length `L_ret = 3,500–4,500 mm` with `300 × 300 mm` corner haunches!
  - **Complete Bar Schedule (`1..30`):**
    - `1/1a` (`25Ø`, earth face main vertical, full + curtailed), `2/2a` (`16Ø`, outer face vertical), `3/4` (`16Ø @ 120` earth/outer horizontal), `5` (`10Ø` staggered horizontal cross-links `LVL. G & H`), `6` (`20Ø`, 10 nos. end-face verticals).
    - `7/8` (`16Ø @ 150` vert / `10Ø @ 150` horiz dirt wall earth face), `9/10` (`12Ø @ 150` / `10Ø @ 150` dirt wall outer face), `11/12` (`12Ø`, 3 nos. dirt wall top).
    - `13/14/15` (`12Ø` top 12 nos. / bot 13 nos. / taper face 2+2 nos. abutment cap), `16` (`12Ø @ 150` 6-legged trapezoidal closed cap stirrups!).
    - `17/18/19` (`12Ø @ 100` corbel triangular stirrup / `2-12Ø` main / `10Ø @ 300` tie — `DETAIL Y`).
    - `20/21/21a` (`12Ø @ 75` pedestal U-bars / `8Ø @ 75` bearing mesh / `10Ø @ 125` pedestal closed ties).
    - `22..28` (Solid Return Wall: `24/25` `12Ø @ 100` vert, `26/27` `16Ø @ 150` horiz, `22/23/28` end/edge bars) + `29/30` (`12Ø @ 150` **diagonal corner haunch bars** at Abutment-Return & Return-Dirt junctions!).

### 4.2 Shared Shape S2: Bored Pile + Pile Cap + Wall-Type Pier (Cutwaters) + Flared Pier Cap (`PR-01 + PF-02`)
- **Parametric Pier Pile Group & Pile Cap (`B3_12` `PG2`):**
  - `2 × 4 = 8 piles` (`N_px = 2`, `N_py = 4`, `D_pile = 1,200 mm`, `S_pile = 3,600 mm`, `e_pile = 750 mm`) → `5,100 mm (L-L) × 12,300 mm (T-T) × 1,800 mm` thick cap on `100 mm` M15 PCC!
  - **Bars (`1..8`):** `1` (`20Ø @ 100` bot L-L), `2` (`16Ø @ 100` bot T-T), `3` (`16Ø @ 100` top L-L), `4` (`16Ø @ 100` top T-T), `5` (`16Ø`, 9 nos. perimeter), `6` (`20Ø`, 20 nos. pile main bars), `7` (`12Ø @ 100` end spirals), `8` (`10Ø @ 150` mid spirals).
- **Wall-Type Pier with Semicircular Cutwaters (`B3_13`):**
  - Thickness `T_pier = 1,200 mm`, semicircular cutwater radius `R_cw = T_pier / 2 = 600 mm` at both ends, straight length `L_straight = W_pier - T_pier` (`9,350 mm` → total `10,550 mm`).
  - **Bars (`1..4`):** `1` (`20Ø`, `2×80 nos.` vertical perimeter bars anchored down to pile cap bottom mat!), `2` (`16Ø @ 100 c/c` full stadium-shaped horizontal perimeter binders wrapping both cutwaters!), `3` (`16Ø`, 10 nos. cutwater nose bars), `4` (`10Ø` staggered cross-links `LVL. G & H`).
- **Flared Pier Cap + Pedestals (`B3_14` — 8 Bar Marks `1..8`):**
  - Width `W_pcap_LL = T_pier + 2*500 = 2,200 mm`, Depth `H_pcap = 750 mm` (`300` vertical + `450` 45° bevel flare), Dual bearing lines at `±500 mm` from `CL Pier`, Jacking pads at `±700 mm` from `CL Bearing`.
  - **Bars (`1..8`):** `1` (`16Ø`, 19 nos. top U-down), `2` (`16Ø`, 11 nos. bot U-up), `3` (`16Ø`, 5 nos. taper/side-face), `4` (`12Ø @ 150 c/c` **6-legged trapezoidal closed flared stirrups**), `5/6` (`12Ø @ 75` pedestal inverted-U mats L-L & T-T), `7` (`10Ø @ 125` pedestal closed tie), `8` (`8Ø @ 75` bearing mesh `(A-100)×(B-100)`).

---

## 5. Drafting & 3D Parity Rules Enforced in Every Generated Drawing (`K-203`–`K-217`)
1. **Every single rebar** drawn as a single smooth `LWPOLYLINE` with rounded bend fillets (never exploded loose lines).
2. **Elevation/Plan Rebar Marking (`K-203`/`K-204`):** 1 thick polyline for bar elevation + thin distribution line with filled arrowhead + **ending perpendicular tick line** + **circle dot at exact bar crossing** + callout bubbles placed **cleanly OUTSIDE concrete** + **ZERO hatching** on rebar views + small `135°` visual flare when overlapping bars share a line.
3. **100% Parametric Variable Coupling:** Every single concrete dimension, bar length, bend leg, spacing, count, and weight computed directly from live Stage-1 `P` + Rebar Studio overrides + Dual Check (`v6.67.0`) provisions!
4. **100% 2D ↔ 3D Rebar Cage Parity (`K-214`/`K-215`):** Every bar mark in the 2D drawing schedule MUST exist 1:1 inside the exact same component's 3D rebar cage with **0 mm concrete protrusions** and **0 DXF audit errors**.
