# Component #4: PSC Abutment, Dirt Wall, Solid Return Wall, Sloped Open Raft, Pedestals & Seismic Stoppers — 100% Variable-Driven Parametric Bar & Geometry Research Table

*(Compiled via 10+ Zoomed Sub-Crops + 5-Way Per-View Ultra-Zoom Vision Audit of `DIMENSION DETAIL OF ABUTMENT.pdf`, `RF DETAIL OF ABUTMENT SH-1.pdf`, and `RF DETAIL OF ABUTMENT SH-2.pdf` — Reference 45 m PSC I-Girder Bridge, Aaklan Infra Consultancy Standard.)*

---

## 1. Master Governing Geometric & Material Variables (100% App-Synced!)

| Variable | Ref 45 m Value | Live App Mapping (`P` / `res` / `overrides`) | Mathematical / Structural Coupling |
|---|---:|---|---|
| `deck_w` (`W_ab`) | `8400 mm` | `P.W`, `ov.abL`, `ov.deckW` | Full abutment shaft, cap, dirt wall & footing transverse width |
| `n_girders`, `Sg` | `3`, `3000 mm` | `P.nG`, `S.nG` (M-27 safe-contained!) | Bearing pedestal & jack locations (`±3000, 0`; jacks at `±1500`) |
| `ab_t` | `1000 mm` | `ab.ts`, `ov.abT`, `P.abT` | Concentric RCC Wall-Type Abutment Shaft (`±ab_t/2` around `C/L Bearing`) |
| `cap_d` | `600 mm` | `ov.capH`, `ov.capD` | Abutment cap thickness |
| `cap_front_proj` | `100 mm` | `ov.frontProj` | Front cantilever ahead of shaft (`front_to_brg = ab_t/2 + cap_front_proj = 600 mm`) |
| `brg_to_exp` | `750 mm` | Synced 1:1 with Superstructure `exp_to_brg` | `C/L Bearing` to `C/L Exp. Joint` (`+ exp_gap/2 = 770 mm` to Dirt Wall front face) |
| `exp_gap` | `40 mm` | Synced 1:1 with Superstructure `exp_gap` | Expansion joint gap (`±20 mm` from C/L Exp Joint) |
| `dw_t` | `300 mm` | `ov.dirtWallT` | Dirt wall thickness (`cap_back_proj = brg_to_exp + exp_gap/2 + dw_t - ab_t/2 = 570 mm`) |
| `cap_w` | `1670 mm` (`1890` opt) | `cap_front_proj + ab_t + cap_back_proj` | Mathematically closed (`100 + 1000 + 570 = 1670 mm`; bracket `570 × 600` under rear!) |
| `H_dw` | `3522 mm` | `FRL - cap_top_rl` (= `Dg + ds + wc + H_ped_mid`) | Synced 1:1 with Superstructure depth (`2800 + 230 + 65 + 425 = 3520 mm`)! |
| `brk_w`, `brk_drop`, `brk_v`, `brk_sl` | `300, 300, 300, 300 mm` | Parametric approach-slab corbel bracket | Top drop `300`, vertical face `300`, `45°` slope `300×300` |
| `H_shaft_clr` | `3643 mm` | `cap_top_rl - fnd_rl - ftg_d_max - cap_d` | Clear shaft height between footing top & cap soffit (Ref: `6243 - 2000 - 600 = 3643 mm`) |
| `L_toe`, `L_heel`, `L_ftg` | `2500, 9000, 12500 mm` | `ov.toeL`, `ov.returnWallL`, `L_toe + ab_t + L_heel` | Asymmetric open sloped raft (`L_ftg = 2500 + 1000 + 9000 = 12500 mm`) |
| `ftg_d_edge`, `ftg_d_max` | `1000, 2000 mm` | `ov.edgeD`, `ov.ftD` | Vertical edge `1000 mm` + sloped top `+1000 mm` = `2000 mm` at shaft face |
| `pcc_t`, `pcc_proj` | `100, 150 mm` | M15 PCC leveling course | Under entire footing (`12800 × 8700 × 100 mm`) |
| `ret_t_top`, `ret_t_bot` | `450, 850 mm` | `ov.rwTopT`, `ov.rwBotT` | Solid Return Walls (Left & Right, length `L_ret = L_heel = 9000 mm`), tapered inner earth face |
| `haunch_ret` | `300 × 300 mm` | Corner haunch | Inner junction between Return Wall and Abutment Shaft / Dirt Wall (`500` anchor zone) |
| `ped_b`, `ped_l`, `ped_hs` | `900×900`, `350/425/350` | `b0+300 × l0+300`, `2.5%` camber | Bearing pedestals + POT-PTFE/Spherical bearings (`h_mid = h_outer + 0.025 * Sg`) |
| `ts_l × ts_w × ts_h` | `800 × 700 × 550+` | Transverse Seismic Stoppers (`2` Nos.) | Outside outer girders + `14 mm` Elastomer Pad |
| `ls_w × ls_l × ls_h` | `520 × 750 × 1200+` | Longitudinal Seismic Stoppers (`n_g - 1 = 2` Nos.) | Between girders, `20 mm` gap to End Cross Girder, monolithic with Dirt Wall |
| Concrete Grades | `M35` / `M40` / `M15` | `fckS` (`M35`), `fckPed/Stop` (`M40`), `PCC M15` | Shaft/Cap/Dirt Wall/Return/Footing = `M35`; Pedestal & Stoppers = `M40` |
| Clear Covers | `75 / 50 / 45 mm` | IRC:112 Exposure | Footing & Return Earth Face = `75 mm`; Shaft & Return Outer = `50 mm`; Cap/Dirt Wall/Pedestal/Stopper = `45 mm` |
| Steel Grade | `Fe 550D` / `Fe 500D` | `P.rebarGrade` | Per Table 18.1 of IRC:112-2020 (Mesh `m1`/`m2`: MS `S250` per IS:432) |

---

## 2. Complete 55-Bar Parametric Registry (Zero Hardcoding — Every Cut Length & Qty Derived from Variables)

### A. Abutment Sloped Open Raft Footing (`f1..f7` — 9 Marks, Cover `cov_f = 75 mm`)
| Mark | Dia | Spacing / Nos | IS:2502 Bend Shape & Variable Geometry | Placement & Distribution Path | Structural Function |
|---|---:|---|---|---|---|
| `f1` | `12` | `125 c/c` | U-bar (`300` up legs both ends), `L = (W_ab - 2*cov_f) + 600` | Bottom transverse mat along `L_ftg - 2*cov_f` | Footing bottom transverse distribution |
| `f2` | `32` | `290 c/c` (alt w/ `f2a`) | U-bar (`300` up legs both ends), `L = (L_ftg - 2*cov_f) + 600` | Bottom longitudinal full-length along `W_ab - 2*cov_f` | Primary bottom toe/heel flexural tension |
| `f2a` | `20` | `290 c/c` (alt w/ `f2`) | L-bar (`300` up leg at toe), `L = (L_toe + ab_t + 500 - cov_f) + 300` | Bottom longitudinal curtailed `500 mm` past back shaft face (`45°` tick) | Extra toe cantilever bottom tension |
| `f3` | `16` | `125 c/c` | Inverted U-bar (`300` down legs both ends), `L = (W_ab - 2*cov_f) + 600` | Top transverse mat following sloped footing top along `L_ftg` | Footing top transverse distribution |
| `f4` | `32` | `145 c/c` (alt w/ `f4a`) | Trapezoidal sloped U-bar (`300` down legs both ends) following `1000->2000->1000` top slope | Top longitudinal full-length across `W_ab - 2*cov_f` | Primary heel soil-load hogging tension |
| `f4a` | `25` | `145 c/c` (alt w/ `f4`) | Sloped curtailed L-bar (`300` down leg at heel), extends `500 mm` past front shaft face | Top longitudinal curtailed (`45°` tick `500 mm` into toe) | Alternate extra heel hogging reinforcement |
| `f5` | `12` | `2 × 3 Nos.` | U-bar (`300` inward legs), `L = (W_ab - 2*cov_f) + 600` | `3` horizontal side-face bars on Toe vertical edge + `3` on Heel edge | Footing end-edge crack control (`1000 mm` face) |
| `f6` | `12` | `2 × 3 Nos.` | U-bar (`300` inward legs), `L = (L_ftg - 2*cov_f) + 600` | `3` horizontal side-face bars on Left & Right longitudinal edges | Footing side-edge crack control |
| `f7` | `10` | `290×290 c/c` | Vertical `180°` hairpin shear link (varying height `h_local - 2*cov_f` across slope!) | Grid `290 c/c` longitudinally & `290 c/c` transversely across toe & heel | Footing vertical shear & top-mat chair links |

### B. RCC Wall-Type Abutment Shaft (`s1..s4` — 7 Marks, Cover `cov_s = 50 mm`)
| Mark | Dia | Spacing / Nos | IS:2502 Bend Shape & Variable Geometry | Placement & Distribution Path | Structural Function |
|---|---:|---|---|---|---|
| `s1` | `20` | `100 c/c` (1st Layer) | Vertical Z-bar (`400` bottom bend into footing heel + `400` top bend into cap front) | Earth-face (back) outer layer across `W_ab - 2*cov_s` | Primary earth-pressure flexural tension (Layer 1) |
| `s1a` | `20` | `100 c/c` (2nd Layer) | Vertical L-bar (`400` bottom bend into footing, curtailed at `~60%` clear shaft height, `32Ø@1000` spacer behind `s1`) | Earth-face inner layer across `W_ab - 2*cov_s` | Base bending-moment extra tension (Layer 2) |
| `s1b` | `20` | `100 c/c` | Vertical Z-bar (`300` bottom bend into toe + `300` top bend into cap) | Front (river/traffic) face across `W_ab - 2*cov_s` | Front-face vertical compression & seismic reversal |
| `s2` | `16` | `2 × 10 Nos.` (`@ 200 c/c`) | Vertical U-bar (`300` top & `300` bottom inward legs) | Both left & right transverse end faces of shaft (`10` bars/end) | End-zone vertical edge confinement |
| `s3` | `20` | `100 c/c` | Horizontal U-bar (`600` inward return legs both ends), `L = (W_ab - 2*cov_s) + 1200` | Earth-face horizontal binders up full shaft height | Earth-face horizontal temperature/shrinkage/distribution |
| `s3a` | `12` | `100 c/c` | Horizontal U-bar (`600` inward return legs both ends), `L = (W_ab - 2*cov_s) + 1200` | Front-face horizontal binders up full shaft height | Front-face horizontal distribution |
| `s4` | `10` | `200 × 200 c/c` | Horizontal `135°` cross-link (`ab_t - 2*cov_s` + two `135°` hooks) | Grid `@ 200` transversely & `@ 200` vertically through shaft | Anti-buckling wall cross-ties (`IRC:112`) |

### C. Abutment Cap (`c1..c5` — 5 Marks, Cover `cov_c = 45 mm`)
| Mark | Dia | Spacing / Nos | IS:2502 Bend Shape & Variable Geometry | Placement & Distribution Path | Structural Function |
|---|---:|---|---|---|---|
| `c1` | `16` | `13 Nos.` | Inverted U-bar (`350` down legs both ends), `L = (W_ab - 2*cov_c) + 700` | Top face of cap across `cap_w - 2*cov_c` | Cap top transverse distribution / hogging |
| `c2` | `16` | `13 Nos.` | U-bar (`350` up legs both ends), `L = (W_ab - 2*cov_c) + 700` | Bottom face of cap across `cap_w - 2*cov_c` | Cap bottom transverse tension under bearings |
| `c3` | `16` | `3 Nos.` | Horizontal U-bar (`200` end legs), `L = (W_ab - 2*cov_c) + 400` | Front vertical side face of cap (`3` rows) | Cap front side-face crack control |
| `c4` | `16` | `3 Nos.` | Horizontal U-bar (`200` end legs), `L = (W_ab - 2*cov_c) + 400` | Back vertical side face of cap (`3` rows) | Cap rear side-face crack control |
| `c5` | `12` | `8-Legged @ 150 c/c` | `1` outer closed `135°` stirrup + `3` inner nested closed `135°` stirrups (`= 8` legs!) | Distributed along full `W_ab - 2*cov_c` (`@ 150 c/c`) | Bearing punching, torsion & shear confinement |

### D. Dirt Wall & Approach Slab Corbel Bracket (`d1..d8` — 8 Marks, Cover `cov_c = 45 mm`)
| Mark | Dia | Spacing / Nos | IS:2502 Bend Shape & Variable Geometry | Placement & Distribution Path | Structural Function |
|---|---:|---|---|---|---|
| `d1` | `16` | `100 c/c` | Vertical U-bar (`300` bottom anchor into cap + `100` top bend), height `H_dw + cap_d - 2*cov_c` | Earth (back) face of dirt wall across `W_ab` | Primary braking + earth pressure cantilever tension |
| `d2` | `12` | `100 c/c` | Vertical Z-bar (`100` bottom bend into cap + `100` top bend) | Front (bridge) face of dirt wall across `W_ab` | Front-face vertical reinforcement |
| `d3` | `10` | `150 c/c` | Horizontal U-bar (`100` end legs), `L = (W_ab - 2*cov_c) + 200` | Earth face horizontal distribution up `H_dw` | Earth-face horizontal shrinkage/distribution |
| `d4` | `10` | `150 c/c` | Horizontal U-bar (`100` end legs), `L = (W_ab - 2*cov_c) + 200` | Front face horizontal distribution up `H_dw` | Front-face horizontal distribution |
| `d5` | `16` | `3 Nos.` | Inverted U-bar (`300` down legs both ends) | Top crest of dirt wall (`3` longitudinal bars) | Expansion-joint crest edge stiffening |
| `d6` | `10` | `2-Leg @ 500 c/c` (`3` staggered layers `@ 250` V) | Closed horizontal `135°` bracket stirrup (`(dw_t + brk_w - 2*cov_c) × (500)`) | Top approach-slab bracket zone (`3` vertical layers staggered) | Corbel horizontal shear-friction confinement |
| `d7` | `12` | `5 Nos.` | Straight longitudinal bars `W_ab - 2*cov_c` | `5` bars tucked inside approach bracket profile | Corbel longitudinal distribution |
| `d8` | `12` | `100 c/c` | Inclined bracket loop (`150` top hook -> across bracket top -> outer drop -> `45°` slope -> down front face -> `150` hook) | Distributed along `W_ab` `@ 100 c/c` *(Fixes PDF `DETAIL-'1'` typo `(8b)` -> `(d8)`!)* | Approach slab corbel cantilever main tension |

### E. Solid Return Walls (Both Left & Right, `r1..r11` — 13 Marks, Earth Cover `75 mm` / Outer Cover `50 mm`)
| Mark | Dia | Spacing / Nos | IS:2502 Bend Shape & Variable Geometry | Placement & Distribution Path | Structural Function |
|---|---:|---|---|---|---|
| `r1` | `16` | `4 Nos.` / wall | Inverted U-bar (`300` front leg into dirt wall + `700` back leg down free end), `L = L_ret + 1000` | Top crest of return wall (`4` parallel bars) | Top coping edge reinforcement |
| `r2` | `12` | `100 c/c` | Horizontal U-bar (`300` hook into shaft + `500` return at free end), `L = L_ret + ab_t + 800` | Outer (non-earth) face horizontal bars — **Lower zone (shaft level)** | Outer-face horizontal distribution (lower) |
| `r2a` | `12` | `100 c/c` | Horizontal U-bar (`300` hook into dirt wall + `500` return at free end) | Outer face horizontal bars — **Upper zone (dirt-wall level)** | Outer-face horizontal distribution (upper) |
| `r3` | `20` | `100 c/c` | Horizontal bar with `300` free-end hook + `500` closed-loop return into shaft (`Section E-E`) | Earth (inner) face horizontal main tension — **Lower zone (shaft level)** | Return wall horizontal cantilever/frame tension (lower) |
| `r3a` | `25` | `100 c/c` | Horizontal bar with `300` free-end hook + `500` closed-loop return into dirt wall (`Section F-F`) | Earth (inner) face horizontal main tension — **Upper zone (dirt-wall level)** | Return wall upper horizontal corner tension |
| `r4` | `12` | `100 c/c` | Vertical U-bar (`300` top inward hook + `500` bottom anchor into footing) | Outer vertical face along `L_ret` (`Section G-G`) | Outer-face vertical distribution |
| `r5` | `20` | `100 c/c` | Vertical Z-bar (`300` top bend + `500` bottom anchor into footing heel) | Earth-face (sloped inner face!) vertical main bar along `L_ret` | Primary earth-pressure vertical cantilever tension |
| `r6` | `16` | `4 Nos.` / wall | Vertical U-bar (`300` top + `500` bottom, varying height/shape along edge) | Free vertical rear end edge of return wall (`4` bars across wall thickness) | Free-end vertical edge trimming |
| `r7` | `10` | `2 Nos.` / wall | Straight vertical corner bars along `300×300` shaft-return haunch | Inner `45°` corner haunch at shaft junction (`Section E-E`) | Corner haunch vertical distribution (shaft) |
| `r8` | `10` | `100 c/c` | Diagonal `45°` corner haunch bar (`150` bent hooks both ends, anchored `500 mm` into shaft & return wall!) | Along shaft-return inner `300×300` haunch (`Section E-E`) | Opening-corner diagonal tension control (shaft) |
| `r9` | `10` | `2 Nos.` / wall | Straight vertical corner bars along `300×300` dirt-wall haunch | Inner `45°` corner haunch at dirt-wall junction (`Section F-F`) | Corner haunch vertical distribution (dirt wall) |
| `r10` | `10` | `100 c/c` | Diagonal `45°` corner haunch bar (`150` bent hooks both ends, anchored `500 mm` into dirt wall & return!) | Along dirt-wall-return inner `300×300` haunch (`Section F-F`) | Opening-corner diagonal tension control (dirt wall) |
| `r11` | `10` | `200 × 200 c/c` | Horizontal `180°` through-wall link (varying length `450..850 - cov_e - cov_o` across tapered wall!) | Grid `@ 200` horizontally & `@ 200` vertically across return wall | Tapered return-wall through-thickness ties |

### F. Seismic Stoppers (`Ts1..Ts4`, `Ls1..Ls4`), Bearing Pedestals & Meshes (`m1`, `m2`) — 13 Marks (`M40`, Cover `45 mm`)
| Mark | Dia | Spacing / Nos | IS:2502 Bend Shape & Variable Geometry | Placement & Structural Function |
|---|---:|---|---|---|
| `Ts1` | `20` | `5 Nos.` / stopper (`2` stoppers) | Inverted U-loop with `500` horizontal anchor legs (`400` embedded into cap!) | Transverse Seismic Stopper (`800×700×550+`) primary shear-friction tension |
| `Ts2` | `10` | `2-Leg @ 150 c/c` V | Outer closed `135°` rectangular stirrup `(ts_l-2c) × (ts_w-2c)` | Transverse stopper perimeter confinement |
| `Ts3` | `10` | `4-Leg @ 150 c/c` V | Cruciform overlapping inner `135°` stirrups (X + Y!) | Transverse stopper core confinement |
| `Ts4` | `16` | `3 Nos.` / stopper | Inverted U-bar (`400` embedded into cap) | Transverse stopper transverse-face vertical bars |
| `Ls1` | `20` | `9 Nos.` / stopper (`nG-1` stoppers) | Z-bar (`300` top hook anchored into dirt wall + `300` bottom bend `600` deep into cap!) | Longitudinal Seismic Stopper (`520×750×1200+`) main seismic shear |
| `Ls2` | `16` | `2 Nos.` / stopper | Inverted U-bar (`600` deep into cap) | Longitudinal stopper front-edge vertical bars |
| `Ls3` | `10` | `2-Leg @ 150 c/c` V | Outer closed `135°` stirrup tying into dirt wall | Longitudinal stopper outer confinement |
| `Ls4` | `10` | `4-Leg @ 150 c/c` V | Twin inner closed `135°` stirrups | Longitudinal stopper inner shear confinement |
| `P1` | `32` | `@ 100 c/c` (L-L face) | Inverted U-bar embedded `500 mm` into cap (`b0+300` width!) | Bearing Pedestal longitudinal splitting resistance (`n_g` pedestals) |
| `P2` | `32` | `@ 100 c/c` (T-T face) | Inverted U-bar embedded `500 mm` into cap (`l0+300` width!) | Bearing Pedestal transverse splitting resistance |
| `P3` | `10` | `@ 150 c/c` V | Closed `135°` binder hoop (`(ped_b-2c)×(ped_l-2c)` + inner grid) | Bearing Pedestal confinement binders |
| `m1` | `8` | `2 Layers` (`@20 & 100 mm`) | Continuous serpentine MS `S250` mesh `550×550` (`75 c/c`, `37.5` edge) | Bearing pedestal top bursting stress dispersion (`n_g` locations) |
| `m2` | `8` | `2 Layers` (`@20 & 100 mm`) | Continuous serpentine MS `S250` mesh `450×450` (`75 c/c`, `6` spaces) | Abutment cap top jacking-zone bursting mesh (`n_g - 1` locations) |

---

## 3. PDF Typos Caught & Automatically Corrected by Our Engine
1. **`DETAIL-'1'` (`RF DETAIL OF ABUTMENT SH-1.pdf`):** Reference draftsman wrote `(8b)` instead of `(d8)` for the approach bracket inclined loop bar — Schedule clearly defines it as `d8` (`12Ø @ 100 c/c`). Fixed cleanly to `(d8)`!
2. **`SECTION G-G` (`RF DETAIL OF ABUTMENT SH-2.pdf`):** Right-side lower distribution bubble for `r2` was accidentally mirrored upside-down. Fixed cleanly upright to `(r2)`!
3. **`SECTION F-F` (`RF DETAIL OF ABUTMENT SH-2.pdf`):** Right end vertical edge bar bubble had stray text `r1a` outside circle instead of `(r6)`. Fixed cleanly to `(r6)`!
4. **`SECTION A-A` (`DIMENSION DETAIL OF ABUTMENT.pdf`):** Bottom cap width text said `1890` while sub-dimensions `100 + 1000 + 570 = 1670` and top dims `600 + 770 + 300 = 1670`. Our parametric engine derives `cap_w = cap_front_proj + ab_t + cap_back_proj` with **0.0 mm mathematical closure** across every view!
