# Bridge Type Guide: Cable-Stayed Bridge (`cs`)
**Code Reference:** IRC:112-2020 | IRC:6-2017 | IRC:22 / PTI DC45.1 / fib Bull. 89 | Bridge Code: `cs`

## 1. Applicability & Span Domain
- **Usual Span Range:** Main span **`150.0 m` to `800.0 m`** (`eco = 350.0 m`), symmetric 3-span cable-supported bridge (`sideR = 0.42`, default `Lt = 644 m` at `350 m` main span!).
- **Deck Type Options (`csDeck`):**
  - **`psc` (PSC Concrete Box Deck):** Economical up to ~`350–450 m`; heavy mass stabilizes aerodynamic flutter naturally; high axial compression capacity against horizontal cable thrust.
  - **`comp` (Composite Steel-Concrete I/Box Grid Deck):** Lighter dead load (cuts stay strand tonnage & pylon/pile cost by ~25–30%, ideal in **`Zone IV/V`** or soft deep river soils up to ~`500–650 m`). Also check `aerodynamic wind fairing` cross-section!
- **Stay Patterns (`csArr`):** **`semi` (Semi-Fan)** best structural & anchor congestion balance; **`fan`** (converging at tower apex — dense anchor congestion); **`harp`** (parallel stays — clean architectural look, high pylon compression & flexural demand).

## 2. Geometry & Proportioning Rules
- **Tower Height Above Deck (`hp`):** `~0.20–0.24 * Lm` (`~77 m` above deck on `350 m` span, total tower leg from pile cap ~`90–105 m` hollow RC concrete A-frame / H-frame / Diamond pylon `>= M40–M60`).
- **Deck Depth (`Dd`):** Very slender compared to beam bridges (`2.0–2.8 m` on `350 m` main span -> `L/D ~ 125–175` because closely spaced stays `@ 6–12 m` act as continuous elastic supports!).
- **Stay Strands (`STAY_SIZES` `19` to `301` strands):** `15.7 mm` low-relaxation multi-strand stays (`fpu = 1860 MPa`, HDPE ducted + wax/grout + damper against rain-wind vibration) sized conservatively at **`<= 0.45 * GUTS`** for fatigue + cable-loss scenario!

## 3. IRC Governing Clauses & Design Checks
- **Aeroelastic Wind Stability & Vortex Buffeting (`wind = 33..50 m/s` IRC:6):** Check deck flutter wind velocity (`V_cr > 1.2 * V_design`), transverse wind bending on tall pylons, and stay rain-wind cable dampers.
- **Accidental Stay Cable Loss + Replacement Check (PTI / IRC):** Must withstand sudden loss of any single stay or live traffic reduction under 1-cable-out maintenance!
- **Back-Span Tie-Down Uplift (`sideR <= 0.42`):** Short heavy side spans MUST either be anchored down with tension hold-down pendels / counterweights on abutments `A1/A2` or use stiffer concrete side spans (`earth/ballast infill`) to prevent end uplift under loaded center span!
- **Pylon Biaxial P-M + P-Delta Buckling:** Hollow RC tower legs (`bl`, `bt`) checked with strain compatibility in both longitudinal & transverse bending (`M40–M60`).

## 4. Substructure, Bearings & Foundation Pairing
- **Tower Foundations:** Massive **Pile Groups (`pile15` / `pile18`)** or **Deep Caissons / Wells (`well`)** anchored into dense gravel/rock below deep scour (`15–35+ m`).
- **Bearings:** High-capacity **`spherical` or `pot_ptfe`** bearings (`wind uplift` tie-downs at end abutments!).

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Main Span `> 250 m` -> Compare `cs` (`psc` vs `comp`)!** If Zone IV/V seismic or soft soil fails pylon piles under `csDeck: "psc"`, switch `csDeck` to **`comp` (Composite Steel)** to reduce dead mass ~30%!
2. **Cable Fatigue / Tension Fail:** Verify `csArr: "semi"` and check stay stress / tower height (`hp ~ 0.22 Lm`).
3. **Wind / Flutter Warning (`wind = 47–50 m/s`):** Ensure `comp` closed aerodynamic cross-section or deeper stiffening edge girders (`>= 2.2–2.5 m`).

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Non-Linear Cable Model:** `Truss / Cable (Equivalent Ernst Modulus)` elements, **`Unknown Load Factor`** optimization to tune initial stay jacking forces, P-Delta large-displacement + Eigenvector Modal Frequency/Flutter + Response Spectrum + Cable-Out Load Cases.
- **Stage 3 Manual CIM & CAD ID:** Import `*_3D.ifc` via Blue `CIM` icon -> verify hollow pylon legs, fan/semi-fan stay cables, deck anchors & pile caps -> `CAD ID` -> DWG sheets.
