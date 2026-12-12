# Component #2 — PSC End Cross Girder & Intermediate Cross Girder / Diaphragm
## 100% Variable-Driven Parametric Bar Research Table (`K-200` · 5-Way Ultra-Zoom Verified)

- **Reference PDFs Audited (5 Crops per View: 1 Full + 4 Overlapping 480-DPI Quadrants):**
  1. `RF DETAILS OF END CROSS GIRDER.pdf` (6 Views × 5 = 30 ultra-zoom crops)
  2. `RF DETAILS OF INTERMEDIATE CROSS GIRDER.pdf` (5 Views × 5 = 25 ultra-zoom crops)
  3. `DIMENSION DETAIL OF SUPERSTRUCTURE SH-1.pdf` & `SH-2.pdf` (`SECTION 1-1`, `SECTION 2-2`, `DETAIL "X"`, `DETAIL "E"`)
- **Single-Source Code Engine:** `app/components/psc_cross_girder_parametric.py`
- **Consultancy Lane:** `AAKLAN INFRA CONSULTANCY` (IRC:112-2020 · IS:2502 · SP:34 · IS:432)

---

## 1. Governing Concrete & Bridge Geometry Variables (Single Source of Truth)

| Variable | Ref 45m Value | Source Key (App `P` / `res.S` / 3D Studio) | Formula / Role |
|---|---:|---|---|
| `deck_w` (`W`) | `8400 mm` | `P.W` / `params.deckW` | Total bridge deck width (`carriageway + 2 × cb_w`) |
| `cb_w` | `450 mm` | `P.cbW` / default `450` | RCC crash barrier base width each side |
| `n_girders` | `3` | `P.midasNgOv` / `S.nG` / `params.nGirders` | Number of precast PSC L-girders (`2..6`) |
| `girder_spacing` (`S_g`) | `3000 mm` | Derived `(W - 2*overhang)/(n_g - 1)` or `P.girderSpacing` | C/C transverse spacing between L-girders |
| `cantilever_w` | `1200 mm` | `0.5 * (deck_w - (n_girders - 1) * girder_spacing)` | Deck overhang outside outer girder C/L |
| `D` (`Dg`) | `2800 mm` | `girderDepth` / `D_overall - deck_t` | Precast PSC L-girder concrete depth |
| `deck_t` | `225 mm` (220/230) | `P.midasDsOv` / `P.ds` / `params.slabT` | Cast-in-situ RCC deck slab thickness |
| `wc_t` | `65 mm` | `P.wc_t` / default `65` | RCC wearing coat thickness |
| `camber_pct` | `2.5 %` | `P.camber` / default `2.5` | Bi-directional carriageway crown slope (`0.025`) |
| `bf_top` | `1000 mm` | `params.topFlangeW` | L-girder top flange width |
| `bw_end` | `900 mm` | `params.bulbW` / `P.bw_end` | L-girder solid End-Block width at support |
| `bw_mid` | `300 mm` | `S.bw` / `params.webB` | L-girder mid-span web thickness |
| `bf_bot` | `900 mm` | `params.bulbW` | L-girder bottom bulb width |
| `end_xg_w` | `400 mm` | `params.cgW` / `P.end_xg_w` | Cast-in-situ End Cross Girder width (at `C/L BRG`) |
| `int_xg_w` | `300 mm` | `params.intCgW` / `P.int_xg_w` | Cast-in-situ Intermediate Diaphragm width |
| `xg_end_bot_clr` | `260 mm` | `P.xg_bot_clr` / `max(220, tb_edge + 10)` | End-XG soffit clearance above L-girder soffit (for spherical bearing & hydraulic jacks!) |
| `xg_int_bot_clr` | `250 mm` | `tb_edge` | Intermediate-XG soffit clearance above L-girder soffit (flush with bottom bulb shoulder!) |
| `nib_w` | `50 mm` | `50` | Precast End-Block vertical shear-key cheek nib width (houses `c5a`!) |
| `cover_mm` | `45 mm` | `P.clearCover` / default `45` (Cast-in-situ Superstructure Note 4a!) | Clear concrete cover to outermost stirrup (`45 mm` cast-in-situ, `40 mm` precast) |
| `fck_cast` / `fck_pre` | `M40` / `M50` | `P.fckD` / `P.fckG` | Concrete grade (Cast-in-situ Cross Girder `M40`, Precast Girder `M50`) |
| `fy` | `500 MPa` (`Fe 500D`) | `P.rebarGrade` | HYSD TMT steel per IRC:112-2020 Table 18.1 (`S250` MS for Mesh `m2`) |
| `L_end_bay` | `2100 mm` | `girder_spacing - bw_end` | Clear bay between precast L-girder End-Blocks |
| `L_int_bay` | `2000 mm` | `girder_spacing - bf_top` | Clear bay between precast L-girder diaphragm ear outer tips (`3000 - 1000 = 2000 mm`) |

---

## 2. Part A — END CROSS GIRDER: Complete Parametric Bar Table (13 Bar Marks + `32Ø` Spacers)

| Mark | Dia | Qty / Spacing | Bending Shape (IS:2502) | Variable-Driven Geometry & Placement (X, Y, Z) | Distribution Path | Structural Function | Views |
|---|---:|---|---|---|---|---|---|
| **`c1`** | `32Ø` | `4 NOS` | Inverted U (`300` down legs both ends) | Full width `X ∈ [-W/2+cov, +W/2-cov]`, `Y_top = y_deck_top(x) - cov - d_c5 - d/2` following `2.5%` camber, `4` bars across `end_xg_w - 2*cov` | Across `end_xg_w` (Z-axis) | Top Layer-1 hogging flexural steel over girders & cantilever slab | Elev, Sec A-A, 3D |
| **`c1a`** | `25Ø` | `4 NOS` | Inverted U (`300` down legs both ends) | Directly beneath `c1` separated by **`32Ø` spacer bar `@ 1000 c/c`**, `4` bars across `end_xg_w - 2*cov` | Across `end_xg_w` (Z-axis) | Top Layer-2 hogging flexural steel | Elev, Sec A-A, 3D |
| **`c2`** | `25Ø` | `4 NOS` (each outer end) | L-bar (`300` upward leg at outer deck tip) | Starts at outer deck tip (`-W/2+cov`) with `300` upward leg, runs along cantilever soffit through outer L-girder top flange, projects **`L_c2_proj = 500 mm`** past inner face of outer L-girder | Across `end_xg_w` (Z-axis) | Cantilever bottom tie & outer-girder dowel anchorage | Elev, Detail "1", 3D |
| **`c3`** | `20Ø` | `2×3 NOS` (`6` per outer girder = 2 layers × 3) | L-bar (`500` upward vertical leg inside outer face of outer girder) | Pre-embedded in EACH outer L-girder: `500` upward leg at outer face, runs in 2 layers separated by **`32Ø` spacer `@ 1000 c/c`**, projects **`L_c3_proj = min(2000, L_end_bay - 100)` (`2000 mm`)** into adjacent bay along `2.5%` bottom camber | 2 layers × 3 bars across `end_xg_w` | Bottom main tension & hydraulic jacking flexure dowels (outer girders) | Elev, Sec A-A, Detail "1", 3D |
| **`c3a`** | `20Ø` | `2×3 NOS` (`6` per interior girder = 2 layers × 3) | Straight (with `2.5%` crown kink at central girder) | Pre-embedded through-dowel in EACH interior L-girder: passes through End-Block (`bw_end`) in 2 layers separated by `32Ø` spacer, projecting **`L_c3_proj = 2000 mm`** into BOTH adjacent bays (full-bay lap with `c3`) | 2 layers × 3 bars across `end_xg_w` | Continuous interior bottom main tension & jacking flexure dowels | Elev, Sec A-A, Detail "2", 3D |
| **`c4`** | `12Ø` | `200 c/c` (alt. `c4a`, `B/F`) | Horizontal U-bar in Plan (`leg_u = end_xg_w - 2*cov ≈ 300 mm`) | Pre-embedded side-face web dowel in outer L-girder (`B/F`): closed U-end inside outer face of outer girder, projects **`L_long = min(2000, L_end_bay - 100)` (`2000 mm`)** into bay | Vertical path `y_bot_c4 .. y_top_c4` @ `200 c/c` (both faces!) | Outer side-face web shear & crack control (long staggered splice) | Elev, Sec A-A, Detail "1", 3D |
| **`c4a`** | `12Ø` | `200 c/c` (alt. `c4`, `B/F`) | Horizontal U-bar in Plan (`300 mm` closed end) | Alternating vertically (`+100 mm` offset) with `c4` inside outer L-girder, projecting **`L_short = max(1000, round(0.48*L_end_bay/50)*50)` (`1000 mm`)** past inner face | Vertical path @ `200 c/c` alt. with `c4` (`100 mm` combined!) | Outer side-face web shear (short staggered splice — max 50% lap!) | Elev, Sec A-A, Detail "1", 3D |
| **`c4b`** | `12Ø` | `200 c/c` (alt. `c4c`, `B/F`) | Straight (`B/F`) | Pre-embedded through-dowel in interior L-girder, projecting **`L_long = 2000 mm`** into BOTH adjacent bays (laps **`1000 mm`** with `c4a` near outer girder) | Vertical path @ `200 c/c` (`B/F`) | Interior side-face web dowel (long staggered splice) | Elev, Sec A-A, Detail "2", 3D |
| **`c4c`** | `12Ø` | `200 c/c` (alt. `c4b`, `B/F`) | Straight (`B/F`) | Alternating with `c4b` in interior L-girder, projecting **`L_short = 1000 mm`** into BOTH adjacent bays (laps **`1000 mm`** with `c4` near interior girder) | Vertical path @ `200 c/c` alt. with `c4b` (`B/F`) | Interior side-face web dowel (short staggered splice) | Elev, Sec A-A, Detail "2", 3D |
| **`c5`** | `12Ø` | `2L @ 125 c/c` | Closed rectangular stirrup (`IS:2502-61`, `135°` hooks) | Full cast-in-situ bay width `L_end_bay - 2*nib_w`, height from `xg_end_bot + cov` to `D + deck_t - cov`, width = `end_xg_w - 2*cov` (`310 mm`) | Horizontal path along every bay @ `125 c/c` | Primary vertical shear & torsional confinement in End Cross Girder | Elev, Sec A-A, 3D |
| **`c5a`** | `12Ø` | `2L` (`2 Nos.` per L-girder) | Closed rectangular stirrup (`135°` hooks) | `1` stirrup centered inside EACH `50 mm` precast End-Block vertical cheek nib (left & right face of every L-girder), projecting into cast-in-situ deck slab | Fixed at girder cheek faces (`±(bw_end/2 + nib_w/2)`) | Precast-to-cast-in-situ vertical shear-key interface tie | Detail "1", Detail "2", 3D |
| **`c6`** | `10Ø` | `10Ø @ 300 c/c` horiz. staggered | Cross-tie (`180°` hooks both ends, length `end_xg_w - 2*cov`) | Tied to alternate `c4/c4a/c4b/c4c` horizontal side-face bars across `400 mm` thickness in staggered checkerboard grid | Horizontal @ `300 c/c` × alternate vertical rows | Anti-buckling lateral cross-ties confining deep web (`IRC:112`) | Sec A-A, 3D |
| **`m2`** | `8Ø` (MS S250) | `325×325 mm` (`65 c/c`, `32.5` edge, `2` layers) | 2-continuous serpentine `180°` bulge-`LWPOLYLINE` mat (`IS:432`) | At EVERY Jack Location (`n_girders - 1` bays, centered at `x = bay_center`), 2 horizontal layers at `20 mm` & `100 mm` above End-XG soffit (`m2_w = min(325, round((end_xg_w-75)/25)*25)`) | 2 vertical layers (`+20`, `+100 mm`) at each jack pad | Local bearing/bursting stress dispersion mat over hydraulic jacks | Elev, Detail `m2`, 3D |

---

## 3. Part B — INTERMEDIATE CROSS GIRDER / DIAPHRAGM: Complete Parametric Bar Table (13 Bar Marks + `32Ø` Spacers)

| Mark | Dia | Qty / Spacing | Bending Shape (IS:2502) | Variable-Driven Geometry & Placement (X, Y, Z) | Distribution Path | Structural Function | Views |
|---|---:|---|---|---|---|---|---|
| **`i1`** | `25Ø` | `3 NOS` | Inverted U (`100` down legs both ends) | Full width `W - 2*cov_edge`, top Layer-1 inside deck slab following `2.5%` camber, `3` bars across `int_xg_w - 2*cov` (`210 mm`) | Across `int_xg_w` (Z-axis) | Top Layer-1 transverse distribution hogging steel | Elev, Sec D-D, 3D |
| **`i1a`** | `25Ø` | `3 NOS` | Inverted U (`100` down legs both ends) | Directly beneath `i1` separated by **`32Ø` spacer bar `@ 1000 c/c`**, `3` bars across `int_xg_w - 2*cov` | Across `int_xg_w` (Z-axis) | Top Layer-2 transverse hogging steel | Elev, Sec D-D, 3D |
| **`i2`** | `32Ø` | `3 NOS` (each outer girder) | Horizontal L-bar in Plan (`200` return leg inside outer ear) | Pre-embedded bottom Layer-1 dowel in outer I-girder (`Detail "3"`): horizontal `90°` return bend at outer face of precast ear, runs along `2.5%` bottom camber, projects **`L_i2_proj = min(1700, L_int_bay - 200)` (`1700 mm`)** past inner precast ear face | 3 bars across `int_xg_w` (Layer 1) | Bottom Layer-1 primary sagging flexural dowel (outer girders) | Elev, Sec D-D, Detail "3", 3D |
| **`i2a`** | `20Ø` | `3 NOS` (each outer girder) | Horizontal L-bar in Plan (`200` return leg) | Pre-embedded bottom Layer-2 dowel directly ABOVE `i2` (separated by **`32Ø` spacer `@ 1000 c/c`**), projects **`1700 mm`** past inner precast ear face | 3 bars across `int_xg_w` (Layer 2) | Bottom Layer-2 sagging flexural dowel (outer girders) | Elev, Sec D-D, Detail "3", 3D |
| **`i2b`** | `20Ø` | `3 NOS` (each interior girder) | Straight (with `2.5%` crown kink) | Pre-embedded through-dowel Layer-1 in interior I-girder (`Detail "4"`), projecting **`L_int_long = min(2000, L_int_bay)` (`2000 mm`)** into BOTH adjacent bays (laps **`1700 mm`** with `i2`) | 3 bars across `int_xg_w` (Layer 1) | Continuous interior bottom Layer-1 sagging dowel | Elev, Sec D-D, Detail "4", 3D |
| **`i2c`** | `20Ø` | `3 NOS` (each interior girder) | Straight (with `2.5%` crown kink) | Pre-embedded through-dowel Layer-2 directly above `i2b` (separated by `32Ø` spacer), projecting **`2000 mm`** into BOTH adjacent bays (laps **`1700 mm`** with `i2a`) | 3 bars across `int_xg_w` (Layer 2) | Continuous interior bottom Layer-2 sagging dowel | Elev, Sec D-D, Detail "4", 3D |
| **`i3`** | `16Ø` | `250 c/c` (alt. `i3a`, `B/F`) | Horizontal U-bar in Plan (`leg_u = int_xg_w - 2*cov ≈ 200 mm`) | Pre-embedded side-face web dowel in outer I-girder (`Detail "3"`), projecting **`L_int_long = 2000 mm`** past inner precast ear face | Vertical path @ `250 c/c` (`B/F`) | Outer side-face horizontal web shear (long staggered splice) | Elev, Sec D-D, Detail "3", 3D |
| **`i3a`** | `16Ø` | `250 c/c` (alt. `i3`, `B/F`) | Horizontal U-bar in Plan (`200 mm` closed end) | Alternating vertically (`+125 mm` offset) with `i3`, projecting **`L_int_short = 1000 mm`** past inner precast ear face | Vertical path @ `250 c/c` alt. with `i3` (`125 mm` combined!) | Outer side-face horizontal web shear (short staggered splice) | Elev, Sec D-D, Detail "3", 3D |
| **`i3b`** | `16Ø` | `250 c/c` (alt. `i3c`, `B/F`) | Straight (`B/F`) | Pre-embedded through-dowel in interior I-girder (`Detail "4"`), projecting **`2000 mm`** into BOTH adjacent bays (laps **`1000 mm`** with `i3a`) | Vertical path @ `250 c/c` (`B/F`) | Interior side-face horizontal web dowel (long splice) | Elev, Sec D-D, Detail "4", 3D |
| **`i3c`** | `16Ø` | `250 c/c` (alt. `i3b`, `B/F`) | Straight (`B/F`) | Alternating with `i3b` in interior I-girder (`Detail "4"`), projecting **`1000 mm`** into BOTH adjacent bays (laps **`1000 mm`** with `i3`) | Vertical path @ `250 c/c` alt. with `i3b` (`B/F`) | Interior side-face horizontal web dowel (short splice) | Elev, Sec D-D, Detail "4", 3D |
| **`i4`** | `12Ø` | `2L @ 125 c/c` | Closed rectangular stirrup (`IS:2502-61`, `135°` hooks) | Full cast-in-situ bay between precast diaphragm ear faces (`L_int_bay`), height from `xg_int_bot(x) + cov` to `D + deck_t - cov`, width = `int_xg_w - 2*cov` (`210 mm`) | Horizontal path along every bay @ `125 c/c` | Primary vertical shear stirrup in Intermediate Cross Girder | Elev, Sec D-D, 3D |
| **`i4a`** | `12Ø` | `2 NOS. 2L` per precast ear (`4` per I-girder) | Closed rectangular stirrup (`135°` hooks, tilted along ear taper!) | `2` stirrups inside EACH tapered precast diaphragm ear (`bf_top` top → `bf_bot` bottom), projecting UP into cast-in-situ deck slab and stopping on bottom bulb haunch slope | `2` per ear (left & right of every I-girder web) | Precast diaphragm ear vertical shear & deck interface anchorage | Detail "3", Detail "4", 3D |
| **`i5`** | `10Ø` | `10Ø @ 300 c/c` horiz. staggered | Cross-tie (`180°` hooks both ends, length `int_xg_w - 2*cov`) | Tied to alternate `i3/i3a/i3b/i3c` bars across `300 mm` thickness @ `300 mm c/c` horizontally in staggered manner | Horizontal @ `300 c/c` × alternate vertical rows | Anti-buckling lateral cross-ties confining intermediate diaphragm web | Sec D-D, 3D |
