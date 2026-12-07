# Bridge Type Guide: PSC Box Girder (`box`)
**Code Reference:** IRC:112-2020 | IRC:SP:65-2018 (Segmental) | IRC:SP:66-2016 | Bridge Code: `box`

## 1. Applicability & Span Domain
- **Usual Span Range:** `35.0 m` to `100.0 m` per span (`eco = 55.0 m`).
- **Best Use Cases:** Wide highway viaducts (`3–4 lanes` / twin carriageways), horizontally curved bridges (`curveRadius > 0`), torsional eccentric loads, deep valley crossings (`H > 15 m`), balanced cantilever (`>60 m`) or continuous post-tensioned box bridges.
- **When to Switch Away:** Spans `< 30 m` (`psci` or `tbeam` is far cheaper due to simpler formwork); Zone IV/V with soft soil and tight erection where dead weight of concrete box overloads foundations (compare `sbox` / `splate`); main span `> 100 m` (switch to `extra` or `cs`).

## 2. Geometry & Proportioning Rules
- **Span-to-Depth Ratios (`L/D`):** `18` simply supported (constant depth); `22` continuous / haunched (`35–100 m`). `Dmin = 1.50 m`.
- **Trapezoidal Multi-Cell Box Profile:**
  - Single-cell trapezoidal box for 2-lane (`8.5–12.0 m` wide, soffit width `Wb ~ 4.2–5.5 m` with cantilevered side wings `1.8–2.4 m`); multi-cell (2–3 cells) for wider 3–4+ lane decks (`>= 13 m`).
  - Top Slab `250–300 mm` (haunched near web tops `350–450 mm` for transverse negative bending under overhanging cantilevers + IRC 70R axle).
  - Webs `350–450 mm` thick (sloped 1H:4V..6V for sleek aesthetics and reduced soffit width, saving pier cap width!).
  - Bottom Soffit Slab `220–300 mm` (`300 mm` when total depth `> 3.0 m` or at continuous intermediate supports under negative compression).
  - Transverse Diaphragms over supports (`600–1000 mm` thick) with manhole access openings, plus deviators if external tendons are used.

## 3. IRC Governing Clauses & Design Checks
- **Torsional Warping & Shear-Lag (`IRC:112`):** Closed hollow cell box resists massive eccentric traffic torsion (`V_t` combined with `V_Ed`) and curved centrifugal force with tiny torsional rotation compared to open I-girders.
- **Prestress + Continuous Redistribution:** Continuity (`cont: true`) reduces mid-span hogging/sagging swings; check both support hogging tendons and mid-span sagging tendons, shear+torsion interaction on inclined webs, and thermal gradient `+/- deltaT` across deck-to-soffit (`IRC:6 cl. 215`).

## 4. Substructure, Bearings & Foundation Pairing
- **Pier Economy:** Because bottom soffit `Wb` is narrower than full deck `W`, `box` pairs cleanly with compact **Single Circular / Hammerhead Piers (`single` or `hammer`)** — reducing pier cap cantilever moments and saving major substructure & river blockage!
- **Bearings (`IRC:83`):** Twin high-capacity **POT-PTFE (`pot_ptfe`)** or **Spherical (`spherical`)** bearings per pier (widely spaced transversely under box webs to resist uplift from torsion/curvature!).
- **Foundations:** `pile12` / `pile15` / `well` on river/deep scour crossings; `raft`/`open` on stiff rock strata.

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Linear waterway `L < ReqW`:** A 2–3 span `box` (`2 × 45 m = 90 m` or `3 × 35 m = 105 m`) clears wide river waterways with only 1–2 piers inside the stream!
2. **Continuous Haunched Alternative:** Always set `cont: true` on multi-span `box` bridges above `35 m` per span to maximize `L/D = 22`, reduce depth, and pass Vertical Clearance cleanly!
3. **Curved / Heavy Traffic (`curveRadius > 0` or `lanes >= 3`):** Prefer `box` or `sbox` over `psci`/`tbeam` for torsional stability.

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Model:** Single spine tapered/uniform `PSC Value / PSC Box` beam element OR multi-web spine/plate-shell model with `ELASTIC LINK` twin-bearing eccentricity, torsion properties (`J`), construction stages, creep/shrinkage, and IRC:6 thermal gradient.
- **Stage 3 Manual CIM & CAD ID:** Import `*_3D.ifc` -> Top-Left Blue `CIM` icon -> `Import` -> `IFC` -> editable hollow trapezoidal box + diaphragms + hammerhead pier -> `By Plane` midspan & pier-support sections -> `CAD ID` -> DWG sheets.
