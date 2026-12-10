# Bridge Type Guide: RCC Multi-Cell Box Culvert / Underpass (`boxb`)
**Code Reference:** IRC:112-2020 | IRC:6-2017 | IRC:SP:13-2022 | Bridge Code: `boxb`

## 1. Applicability & Span Domain
- **Configuration:** 1 to 8 closed rigid RCC box cells (`spans` = number of cells, `total` along road outer `3.0 m` to `60.0 m`, clear cell width ~`1.5–12.0 m` each, clear cell height `boxH = 1.5–8.0 m`, earth cushion fill `cover = 0.0–5.0 m`).
- **Best Use Cases:** Shallow drains/canals (`H <= 5.5 m`), Pedestrian/Vehicular Underpasses (`VUP` / `PUP` / `LVUP`), sites with **soft soil / low SBC (`100–160 kPa`)** where distributing uniform bearing pressure across the bottom raft slab avoids expensive piles!
- **When NOT to Use `boxb`:** Never use on major high-scour rivers (`scour >= 3 m`, deep channel `H > 6.5 m`) — closed bottom floor risks undermining unless protected by deep curtain/cut-off walls, and `Fix it` rightly blocks `boxb` on `river` when `H > 5.5 m` or `total > 35 m`.

## 2. Geometry & Proportioning Rules
- **Monolithic Rigid Frame:** Top slab (`ts`), Outer/Internal vertical walls (`tw`), Bottom base raft (`tb`) poured monolithically with **45° corner splay haunches** (`150×150` or `300×300 mm`) at all internal frame junctions to cut peak corner moments and congestion!
- **Earth Cushion vs Direct Wheel Load (`cover`):**
  - When `cover < 0.50 m`: Wheel loads act directly on top slab (app prices wearing coat + crash barriers directly on top).
  - When `cover >= 0.50 m`: Cushion fill spreads Class 70R/A loads (`45°` / `IRC:6` dispersion pyramid through earth cover) and damps live impact!
- **Cut-Off / Scour Curtain Walls & Aprons (`IRC:SP:13`):** Hydraulic box culverts over streams require extended heel/toe apron slabs + vertical RCC cut-off / curtain walls (`1.5–2.5 m` deep on downstream/upstream edges) + stone pitching against piping & scour.

## 3. IRC Governing Clauses & Design Checks
- **IRC:6 Critical Frame Combinations:** Closed rigid frame MUST check 3 governing envelope states:
  1. Max Vertical Load (Dead + Cushion + Max Live Load) + Min Active Earth Pressure (`K_a = 1/3`) -> governs **mid-span sagging** of top/bottom slabs!
  2. Empty Box (Min Vertical + Max At-Rest/Passive Side Earth Pressure `K_0 = 0.5` + Surcharge + Water Table buoyancy outside) -> governs **wall hogging & corner negative moment**!
  3. Empty/Dry Inside with Flood Surcharge / Uplift on empty cell (`safety against floatation`).
- **Base Bearing Pressure (`<= SBC`):** Base slab acts directly as foundation (`foundGroups` notes "Box base slab acts as the raft"); no bearings or separate piers exist!

## 4. Stage-1 Failures & Exact AI Decisions
1. **Bearing Pressure (`q_max > SBC`):** Reduce `cover` slightly if excessive, widen `box` projection/cut-off, or improve SBC via stone-column/compacted boulder bed replacement.
2. **Slab Flexure / Corner Shear Fail:** Increase `fckS` (`M30 -> M35 -> M40`), add a cell (`spans + 1` while keeping `total` same — cuts clear span per cell dramatically!), or deepen member thickness (`ts`/`tb`/`tw`).
3. **Linear Waterway (`total < Req W`) on Stream Culvert:** Extend cell count / outer length `total >= Req W` OR if scour `>= 3.0 m` / `H > 5.5 m` upgrade to open piered `slab` or `tbeam`!

## 5. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Frame/Shell (`narwana_2x4m_boxb`):** Closed 2D/3D frame or plate mesh supported at base nodes by compression-only **Winkler Soil Springs (`NSPR` / General Surface Spring `k_s`)**, lateral earth + hydrostatic pressure (`Ka` / `K0`) + live load surcharge + IRC:6 dispersion patches on top slab.
- **Stage 3 Manual CIM & CAD ID:** Import `*_3D.ifc` -> Blue `CIM` icon -> `Import` -> `IFC` -> verify closed multi-cell box + 45° splays + aprons/wing walls -> `CAD ID` -> DWG sheets.
