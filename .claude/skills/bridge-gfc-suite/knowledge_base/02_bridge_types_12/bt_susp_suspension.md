# Bridge Type Guide: Suspension Bridge (`susp`)
**Code Reference:** IRC:6-2017 | IRC:24-2010 | IS:800 / BS / PTI Cable Guidelines | Bridge Code: `susp`

## 1. Applicability & Span Domain
- **Usual Span Range:** Main span **`300.0 m` to `1500.0 m`** (`eco = 600.0 m`), default `sideR = 0.35` (`Lt ~ 1020 m` at `600 m` main span!).
- **Best Use Cases:** Deep mountain gorges, wide tidal estuaries, major marine straits, deep navigable waterways above `300–400 m` where intermediate piers or stay anchors are impractical (`sideR = 0.35`, vertical/inclined hangers along parabolic catenary main cables!).
- **When NOT to Use `susp`:** Any span `< 300 m` (`cs`, `extra`, or `arch` is far stiffer, avoids costly gravity anchorages, and handles asymmetric highway braking/70R better!).

## 2. Geometry & Proportioning Rules
- **Cable Sag-to-Span Ratio (`sag`):** Stage-1 provides `1 in 9`, `1 in 10` (default), `1 in 11` -> Sag `f = Lm / sag` (~`60 m` sag above deck on `600 m` span, Tower Height Above Deck `Ht ~ f + 4 m`). Lower sag ratio (`1 in 9`, deeper sag) cuts horizontal cable tension & huge gravity anchorage concrete volume; higher `sag` (`1 in 11`) increases stiffness!
- **Aerodynamic Orthotropic Steel Box Deck (`Dd ~ 2.5–3.6 m`):** Streamlined closed steel box with **wind nose fairings**, internal diaphragm ring frames, longitudinal U-ribs on orthotropic top deck, and asphalt `65 mm` surfacing (`3–4%` dead weight vs concrete!).
- **Main Cables & Vertical Suspenders (`nH`):** Aerial-spun / PWS galvanized steel wire bundles (`1770–1960 MPa`, safety factor `~2.2–2.5` against breaking), clamped every `12–20 m` with vertical high-strength wire-rope hangers up to main catenary cables!
- **Gravity Anchorages (A1 & A2):** Massive cyclopean/RCC gravity blocks behind A1 & A2 (or rock-socketed prestressed tunnel anchors in sound gorge rock) resisting enormous horizontal cable pull (`H = w*L^2 / (8*f)`) via weight * friction (`0.50`) + passive embedment!

## 3. IRC Governing Clauses & Design Checks
- **Geometric Non-Linearity & Large Displacements:** Gravity stiffness of catenary tension carries live load; checked with nonlinear static large-deflection + dynamic modal & flutter wind checks (`wind = 33–50 m/s`).
- **Wind Flutter & Divergence (`V_flutter >= 1.2 * V_design`):** Closed aerodynamic trapezoidal fairing keeps torsional frequency `f_T / f_V >= 2.0` to prevent Tacoma-style coupled torsional-vertical flutter!
- **Main Tower Buckling (`Ht = f + 4m`):** Very tall hollow RCC / steel portal towers (`Ht ~ 60–150 m` above deck) checked for P-Delta compression buckling + longitudinal deflection caused by loaded main-span pulling saddles inward!

## 4. Substructure, Anchorages & Foundations
- **Towers (`P1, P2`):** Large caissons (`well`) in deep rivers or heavy rock-socketed pile caps (`pile15`/`pile18`); top tower saddles slide or deflect flexibly with cables.
- **Anchorages (`A1, A2`):** Soil type (`rock` vs `soft`/`medium`) drives Anchorage Concrete Mass dramatically — on `rock`, rock-bolts/keyed anchor block slashes cost by >40% compared to `soft` alluvial gravity caissons!

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Crossing `< 300 m` Main Span:** Warn user and recommend **`cs`** (`150–300 m`) or **`extra`** (`90–250 m`) — self-anchored cable-stayed bridges avoid enormous external cable anchorages!
2. **Main Cable Factor of Safety / Gravity Anchorage Failure:** Switch `sag` from `11` or `10` down to **`9`** (deeper sag cuts horizontal pull `H` & anchorage volume by ~10–18%), or verify founding soil/rock (`soil: "rock"` or SBC override).
3. **Wind Stability Tight:** Prefer streamlined aerodynamic box (`susp` default) and verify `wind` speed against site IRC:6 zone.

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Suspension Cable Model:** Exact Initial Equilibrium Geometric Non-linear Catenary form-finding (`Suspension Bridge Wizard` / Newton-Raphson `TC` Equilibrium), aerodynamic deck shell/spine, vertical hangers, non-linear moving-load 70R+A + coupled wind-flutter modal extraction.
- **Stage 3 Manual CIM & CAD ID:** Import `*_3D.ifc` via Blue `CIM` icon -> inspect tall towers, parabolic main cables, vertical hangers, wind-fairing steel deck box & end anchorages -> `CAD ID` -> DWG sheets.
