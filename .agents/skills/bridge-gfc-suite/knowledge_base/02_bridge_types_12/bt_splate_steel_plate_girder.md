# Bridge Type Guide: Composite Steel Plate I-Girder (`splate`)
**Code Reference:** IRC:22-2015 | IRC:24-2010 | IS:800-2007 | IRC:6-2017 | Bridge Code: `splate`

## 1. Applicability & Span Domain
- **Usual Span Range:** `20.0 m` to `70.0 m` per span (`eco = 40.0 m`).
- **Best Use Cases:** High seismic zones (`Zone IV/V`) where ~35–40% lighter superstructure cuts seismic base shear & foundation piles/raft size; hilly/remote terrain (modular bolted splices); ROBs and live-traffic flyovers launched cleanly without centering; skewed crossings (`Baramullah 26m Zone V` Pilot Benchmark).
- **When to Switch Away:** Individual span `> 70 m` or high torsional/curved geometry (`curveRadius < 250 m` -> switch to `sbox`); very small spans `< 18 m` (RCC `tbeam` / `slab` is cheaper).

## 2. Geometry & Proportioning Rules
- **Span-to-Depth Ratios (`L/D`):** `20` simply supported; `25` continuous; `Dmin = 1.20 m`.
- **Plate Girder & Composite Deck Details:**
  - `3–4` welded built-up steel I-girders (`E350` or `E250` per `IS:2062`), spaced `2.6–3.4 m c/c` (Baramullah benchmark: `3 × E350 @ 2.80m c/c`, `hw=1668×16`, `400×16` TF & BF, `220mm M35` deck slab).
  - Compact/Plastic top & bottom flanges (top flange narrower prior to deck hardening — check lateral-torsional buckling under wet concrete unbraced length!), slender web (`tw = 12–18 mm`) stiffened by bearing stiffeners directly aligned over support centerlines + intermediate vertical web stiffeners (`IRC:22` / `IRC:24`).
  - Shear Stud Connectors: Headed stud anchors welded on top flange (`ds = 220–250 mm` `M35–M40` deck slab, haunch ~50–60 mm over top flange).
  - Cross-Bracing / Cross-Frames: End cross-girders + intermediate K/X-frames (`ISMC` / angles) every ~3.5–5.0 m for lateral stability & live-load distribution.

## 3. IRC Governing Clauses & Design Checks
- **Constructability Stage (Unshored Deck Casting):** Steel I-girders alone must carry Self Weight + Wet Deck Slab + Formwork (`D/C <= 1.0`, check LTB compression flange buckling before concrete sets!).
- **Composite Service & ULS Stage (`IRC:22`):** Composite neutral axis, plastic/compact moment resistance `M_Rd`, web shear buckling with tension-field action (`IS:800` / `IRC:24`), shear connector longitudinal pitch (`IRC:22 cl. 606`), differential shrinkage/temperature (`±deltaT = 20°C` steel vs concrete), fatigue stress range, and `L/600` live-load deflection.

## 4. Substructure, Bearings & Foundation Pairing
- **Bearings (`IRC:83`):** `pot_ptfe` (Fixed A1 / Guided Longitudinal + Free at A2) or `spherical` for heavy/skew crossings; `elastomeric` optional for straight `20–28 m` spans.
- **Substructure Economy:** Light steel superstructure lowers seismic inertia (`Ah * W`), often enabling smaller `raft` or fewer `pile12` piles in Zone IV/V compared to heavy concrete girders!
- **Maintenance Note:** Specify weathering steel or 3-coat epoxy/PU marine painting system in `severe`/`very_severe`/`extreme` exposure.

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Baramullah Zone V / Skew Benchmark Failures:** Check `Dman`, steel grade (`E350`), bearing type (`pot_ptfe` when skew >15°), and exposure concrete grade (`M35/M40`).
2. **Wet-Concrete Buckling / Shear Buckling Fail:** Increase depth via `dAuto: true`, switch steelGrade to `E350`, or add a span to reduce moment/shear.
3. **Vertical Clearance tight & span ~25–60 m:** Set `goal: "depth"` or use `cont: true` (`L/D = 25`), which yields the shallowest beam bridge up to 70 m!

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Construction Stage Grillage:** `Composite Steel-I` section (`CS1`: bare steel girders + wet slab UDL + cross-frames -> `CS2`: hardened composite deck slab `n = Es/Ec_short & Ec_long` + SIDL + 70R/A live loads + seismic Zone IV/V + thermal gradient).
- **Stage 3 Manual CIM & CAD ID:** `*_3D.ifc` contains true multi-plate TF/Web/BF girders, vertical stiffeners, K-bracings, shear haunch/deck slab & POT bearings -> Import via Blue `CIM` icon -> `Import` -> `IFC` -> slice `By Plane` -> `CAD ID` -> `VD` -> DWG sheets.
