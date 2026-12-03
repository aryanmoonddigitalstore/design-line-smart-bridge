# Bridge Type Guide: RCC Solid Slab (`slab`)
**Code Reference:** IRC:112-2020 | IRC:6-2017 | IRC:SP:13-2022 | Bridge Code: `slab`

## 1. Applicability & Span Domain
- **Economical Span Range:** `4.0 m` to `12.0 m` clear/effective per span (can go multi-span up to 12 spans if highway drains/canal streams demand moderate waterway, though >12 m individual span becomes heavy and cracks).
- **Optimal Span:** `8.0 m` simply supported; `10–12 m` continuous or portalized.
- **When to Prefer `slab`:** Canal/minor stream crossings with headroom restrictions, short urban flyovers/underpasses, low construction complexity (simple shuttering, flat soffit).
- **When to Switch Away:** Individual span `> 12 m` (switch to `tbeam`); total river waterway > 40–50 m on deep scour rivers where multiple in-stream piers create excess obstruction/cost (switch to `tbeam` or `psci`); fill > 0.6 m & span <= 6 m per cell (switch to `boxb`).

## 2. Geometry & Proportioning Rules
- **Span-to-Depth Ratios (`L/D`):** `13` simply supported; `16` continuous; `Dmin = 0.40 m`.
- **Stage-1 Cross-Section Rule:** Solid monolithic concrete deck (`Overall W = CW + 2×0.50m Crash Barriers + Footpaths`). NO separate thin `ts` over girders — total structural thickness `D` IS the slab thickness (shown cleanly as `D` on the right of Typical Cross-Section).
- **Slab Sizing Guide:** ~`0.50–0.55 m` for 6–7 m span, `0.60–0.68 m` for 8–9 m span, `0.75–0.90 m` for 10–12 m span.
- **Deck Accessories:** 65 mm bituminous wearing coat + IRC crash barriers + 2.5% camber + 2 × 3.5 m approach slabs (`M30`, `300 mm` thick over `150 mm M15 PCC`).

## 3. IRC Governing Clauses & Design Checks
- **IRC:6-2017 Live Loads:** Effective dispersion width (`b_eff = k*x*(1 - x/l0) + b_w` method for concentrated Class A / 70R bogie & tracked wheel loads) governs both longitudinal and transverse bending (`IRC:21` historical / `IRC:112` ULS & SLS crack width <= `0.3 mm` moderate, `0.2 mm` severe).
- **Two-Way Shear & One-Way Shear:** Critical at `d` / `2d` from concentrated wheel pads; Solid Slabs rarely need shear links except at obtuse corners under skew >15°.
- **Live Load Deflection:** Checked at SLS Rare (`<= L/600`–`L/800`).

## 4. Substructure, Bearings & Foundation Pairing
- **Bearings:** Elastomeric laminated bearings (`IRC:83 Part II`, e.g., `elastomeric` or tar-paper/neoprene pad on <10 m rural spans).
- **Abutments:** Cantilever wall abutment (`wall`) up to `6.5–7.0 m`; above `7.0 m` prefer `counterfort` or `spill` abutment + approach `rcc`/`re` walls.
- **Foundations:** Open/raft on stiff clay/rock or sandy banks if scour <=2 m; for rivers with deep Lacey scour (`>=3–4 m`) or loose saturated sand (`SPT N < 15`), use `pile12` / `well`.

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Linear waterway `L_total < Req W` (IRC:SP:13):** E.g., `64 m` slab failing `>= 83.6 m`. Do NOT alter slab thickness or FRL. Either increase `total >= 84 m` (adding spans up to `7 × 12 m`, or better: switch to 3×28m `psci` / 4×21m `tbeam` to cut piers in active river!) OR confirm site `dischargeQ`.
2. **Span `> 12 m` warning / Flexure fail:** Immediately add spans (`spans + 1`) to bring span `<= 12 m`, OR upgrade to `tbeam` (`10–25 m`) or `psci` (`24–45 m`).
3. **Vertical Clearance fails:** Raise `frl` / `H`, enable `goal: "depth"`, or increase spans slightly so slab thickness `D` shrinks.

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Model:** Solid slab modeled as longitudinal plate strip or multi-ribbed grillage (`PLATE` mesh elements along width & span) with `ELASTIC LINK` elastomeric bearing springs and IRC:6 Class 70R/A moving-load surface/lane patches.
- **Stage 3 Manual CIM & CAD ID:** Export `*_3D.ifc` -> Blue `CIM` icon -> `Import` -> `IFC` -> editable solid deck, crash barriers, pier/abutment stems & caps -> `By Plane` GAD sections -> `CAD ID` -> Auto dimension `VD` + DWG export.
