# Bridge Type Guide: RCC T-Beam & Deck Slab (`tbeam`)
**Code Reference:** IRC:112-2020 | IRC:6-2017 | IRC:78-2014 | Bridge Code: `tbeam`

## 1. Applicability & Span Domain
- **Usual Span Range:** `10.0 m` to `25.0 m` per span (economical `18.0 m`).
- **Best Use Cases:** Minor and medium highway bridges, canal bridges, ROB approach viaducts, multi-span minor river bridges where cast-in-situ centering/staging is feasible over shallow beds.
- **When to Switch Away:** Span `< 10 m` (use `slab` or `boxb`); span `> 25 m` or deep/fast rivers restricting falsework staging (switch to precast `psci` or `splate`); high seismic zones V where heavy RCC self-weight drives excessive pile cost (compare `splate`).

## 2. Geometry & Proportioning Rules
- **Span-to-Depth Ratios (`L/D`):** `12` simply supported; `14` continuous; `Dmin = 0.90 m`.
- **Cross-Section Layout:**
  - `3–5` longitudinal RCC web stems (`bw = 300–400 mm`, enlarged at ends to accommodate heavy shear/anchorages), spaced at `2.2–3.0 m c/c` with deck overhangs ~`0.7–1.1 m`.
  - Monolithic top Deck Slab thickness `ds = 200–250 mm` (IRC minimum >=200 mm under heavy carriageways).
  - Cross-Diaphragms: End diaphragms over bearings (to distribute torsion, jacking loads, and seismic transverse stoppers) + 2–3 intermediate diaphragms (span ~15–25 m).
  - Typical Cross-Section shows `ts` slab tick separately from overall `D` (slab + T-rib).

## 3. IRC Governing Clauses & Design Checks
- **Lateral Load Distribution:** Courbon's Method (when stiff intermediate diaphragms keep `b/L` rigid) or 2D Grillage (MIDAS Civil NX Stage 2) — outer girders govern bending/shear.
- **IRC:112 Flexure & Shear:** Singly/doubly reinforced tensile bottom bars in multiple layers (`Fe500D`/`Fe550D`), minimum stirrup spacing (`IRC:112 cl. 10.3`), SLS stress check (`<= 0.48 fck` concrete, `<= 0.8 fyk` steel) and crack width `<= 0.3 mm`.
- **Interface Shear:** Monolithic casting ensures full composite shear via vertical stirrups extending into deck slab.

## 4. Substructure, Bearings & Foundation Pairing
- **Bearings:** Elastomeric laminated bearings (`elastomeric`, IRC:83 Part II) standard for 10–25 m spans unless `skewDeg > 20°` or severe uplift -> then `pot_ptfe`.
- **Piers:** Multi-column circular pier bent (`multi`) or solid `wall` pier in boulder streams.
- **Foundations:** Raft/open for medium-stiff soils (`SBC >= 180 kPa` and low scour); `pile12` / `well` when scour is high (`>= 3.5 m`) or `borehole` shows soft/liquefiable upper sand (`SPT N < 15`).

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Linear waterway `64m vs >= 83.6m`:** Extending a 2–3 span T-beam to `4 × 21 m = 84 m` or `5 × 17 m = 85 m` cleanly passes IRC:SP:13 without deep piers/trusses, or compare `3 × 28 m psci`.
2. **Flexure / Rebar Congestion / Crack Width Fail:** Raise girder grade `fckG` (`30 -> 35 -> 40`), enable `dAuto: true` (`goal: "cost"`), or reduce span by adding 1 span.
3. **Vertical Clearance fails:** Switch `goal: "depth"` or move from `tbeam` (`L/D 12`) to shallower `splate` (`L/D 20`) or `box`.
4. **Exposure Fail (Severe / Coastal):** Ensure `fckG`, `fckD`, `fckS >= M35/M40`.

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Grillage:** Longitudinal `BEAM` elements modeled with T-section `(flange + web)` offsets, transverse crossbeam elements, rigid links down to bearing springs on pier caps; check moving-load 70R+A envelopes & crack width.
- **Stage 3 Manual CIM & CAD ID:** Import `*_3D.ifc` via Top-Left Blue `CIM` icon -> `Import` -> `IFC` -> verify monolithic deck slab + ribbed girders + cross diaphragms + piers -> `By Plane` slice -> `CAD ID` auto-dimension -> export DWG.
