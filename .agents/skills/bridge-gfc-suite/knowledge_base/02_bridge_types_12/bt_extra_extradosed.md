# Bridge Type Guide: Extradosed Bridge (`extra`)
**Code Reference:** IRC:112-2020 | IRC:6-2017 | fib / SETRA Extradosed Guidelines | Bridge Code: `extra`

## 1. Applicability & Span Domain
- **Usual Span Range:** Main span **`90.0 m` to `250.0 m`** (`eco = 150.0 m`), balanced 3-span arrangement `Side Span + Main Span + Side Span` with default `sideR = 0.55` (`Lt = Lm * (1 + 2 * 0.55)` ~`189–525 m` total!).
- **Best Use Cases:** Wide navigable rivers or deep gorges in **`90–220 m` main-span window**, where balanced cantilever PSC box (`max ~100 m`) becomes too heavy/deep and full cable-stayed (`>=150–200 m`) is slightly overkill or pylon height is restricted by airport funnels/cost!
- **Key Engineering Distinction from Cable-Stayed (`cs`):** Extradosed stay cables have **lower stress range under live load** (allowing higher fatigue design stress `~0.60 fpu` instead of `0.45 fpu`), **much shorter towers (`hp ~ Lm / 10` = `0.10*Lm`)**, and stiffer **PSC box girder (`L/D ~ 30–35` -> `Dd ~ Lm / 30`–`Lm / 35`)** carrying large bending stiffness together with external stays!

## 2. Geometry & Proportioning Rules
- **Pylon Height (`hp`):** `~0.09–0.12 * Lm` above deck (~`15 m` for `150 m` span — half the height of `cs`!), typically central spine plane or twin outer stub pylons monolithically framed into piers.
- **Stay Arrangement (`csArr`):** **`semi` (Semi-Fan)** or **`fan`** default (Stage-1 blocks `harp` on `extra` because flat low stays lose vertical efficiency). Saddle pass-through anchors at stub pylons!
- **Deck Box:** Stiff multi-cell / trapezoidal **`PSC Box` (`M45–M60`)**, `Dd ~ 3.2–4.5 m` (haunched near piers or constant ~`L/32`), concrete cover & precompression from both internal cantilever tendons AND exterior extradosed stay cables!

## 3. IRC Governing Clauses & Design Checks
- **Cable Stay Fatigue & Saddle Friction:** Live load stress fluctuation `delta_sigma_LL` stays much smaller (`<= 80–120 MPa`) due to stiff deck + long `sideR = 0.55` back-spans; check slip over continuous pylon saddle (`mu` + grouted shear keys).
- **Deck Combined Axial + Moment Interaction:** External stays introduce large axial compression into concrete box near towers — check compression `<= 0.48 fck` and zero tension in main span!
- **Uplift at End Abutments:** Side span ratio `0.55` naturally keeps positive end reactions even under main-span loaded / side-span empty cases.

## 4. Substructure, Bearings & Foundation Pairing
- **Pylon-Pier Connections:** Either monolithic tower-to-pier + **well / large-diameter pile groups (`pile15`/`pile18`/`well`)** OR twin `pot_ptfe`/`spherical` bearings on tower pier cap.
- **Wind & Seismic (`Zone II–V`):** Shorter towers dramatically cut overturning moment on river well/pile foundations in `Zone IV/V` vs tall cable-stayed pylons!

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Crossing `90–250 m` Main Span with Airport Height Restriction OR Tight Budget vs `cs`:** Recommend `extra` (`hp ~ 0.10*Lm` saves massive tower formwork & well diameter).
2. **Deck / Pylon Strength Fail:** Upgrade concrete grade `fckG`/`fckS` (`45 -> 50 -> 55/60`), check wind speed zone (`33–50 m/s`).
3. **Side Span Uplift:** Keep `sideR ~ 0.50–0.58` (not `< 0.45`).

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Balanced Cantilever Model:** Segment-by-segment Forward Construction Stage (`FCM`), cable prestress force tuning (`Unknown Load Factor` optimization in Civil NX to flatten dead-load bending moments!), time-dependent IRC:112 creep/shrinkage, seismic response spectrum.
- **Stage 3 Manual CIM & CAD ID:** Import `*_3D.ifc` via Blue `CIM` icon -> verify trapezoidal box deck, stub towers, stay fan planes, well/pile foundations -> `CAD ID` -> DWG sheets.
