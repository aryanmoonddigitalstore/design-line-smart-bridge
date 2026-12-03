# Bridge Type Guide: PSC I-Girder Composite (`psci`)
**Code Reference:** IRC:112-2020 | IRC:6-2017 | IRC:SP:71 / IRC:SP:66 | Bridge Code: `psci`

## 1. Applicability & Span Domain
- **Usual Span Range:** `24.0 m` to `45.0 m` per span (`eco = 32.0 m`).
- **Best Use Cases:** Standard Indian NHAI / PWD expressways, major river bridges (`80–400 m` multi-span), flyovers over busy roads/railways where precast launching without river/traffic staging is crucial.
- **When to Prefer `psci` over `tbeam`/`splate`:** Whenever individual spans are `24–45 m` and precasting yards can launch girders via launching girder or cranes (`Katra 32m` / `40m` detailed benchmark).
- **When to Switch Away:** Individual span `< 22 m` (use `tbeam`/`slab`); individual span `> 45 m` (use `box` or `splate`/`sbox`); tight headroom over HFL/ROB needing thin depth (`splate`/`sbox`); extreme seismic zone on soft soil (`splate` cuts dead load inertia ~35%).

## 2. Geometry & Proportioning Rules
- **Span-to-Depth Ratios (`L/D`):** `16` simply supported; `18` continuous (with cast-in-situ continuity diaphragm); `Dmin = 1.20 m`.
- **I-Girder Cross-Section Profile:**
  - `3–5` precast post-tensioned I-girders (`nG`, typically 4 for 8.5–10.5 m deck @ `2.2–2.8 m c/c`, e.g., Katra `4 × 1.85m` + `220mm` deck = `2.07m` total depth).
  - Precast bulb/bottom flange `650–750 mm` wide to house parabolic `12T15.2` / `19T15.2` high-tensile strand ducts (`fpu = 1860 MPa`, low relaxation), web `300 mm` thickened to `550–600 mm` near end-blocks for bursting zone & anchor cones, top flange `750–850 mm` for casting stability & deck formwork support.
  - Cast-in-situ Deck Slab `ds = 220–250 mm` (`M35–M40`) poured after girders sit on temporary/permanent bearings.
  - Note: Detailed PSC reference solver is also available in Tab 9 (**PSC detailed**) and can receive Stage-1 geometry via **Send Geometry & Levels to PSC Detailed Tab** (Tab 5).

## 3. IRC Governing Clauses & Design Checks
- **IRC:112 Section 7 & 8 Prestressing Checks:**
  - **Stage Checks:** Transfer/release compression `<= 0.5 fck(t)` and zero crack tension; Service Rare/Quasi-Permanent top & bottom fiber stresses (Class 1 / Zero Tension under Quasi-Permanent `<= 0`, Compression `<= 0.48 fck` Rare / `<= 0.36 fck` QP); ULS Ultimate Moment capacity with parabolic tendon bonded strain compatibility + Web/Zone-anchor Bursting Reinforcement (`IRC:112 cl. 13.5`).
  - **Prestress Losses:** Elastic shortening + Friction/Wobble (`mu, k`) + Anchorage Slip (`6 mm`) + Time-dependent Creep, Shrinkage & Relaxation (total ~16–22%).
  - **Grade Rule:** IRC:112 requires minimum **`M35` (moderate)** / **`M40` (severe)** for prestressed elements (`fckG >= 35..50`).

## 4. Substructure, Bearings & Foundation Pairing
- **Bearings (`IRC:83`):** `pot_ptfe` (Pot-cum-PTFE fixed + sliding) for spans `>= 30 m`, heavy reactions, skew `> 10°`, or continuous viaducts; `elastomeric` viable on moderate `24–30 m` straight simply-supported spans. Ensure `550 mm` pedestal + bearing height + `150 mm` minimum edge clearance on pier cap!
- **Piers:** Circular column multi-pier bent (`multi`) or streamlined circular/wall pier (`hammer` / `wall` in major flyovers).
- **Continuous Deck (`cont: true`):** Uses continuity slab / diaphragm over intermediate piers with twin lines of bearings or central fixed pier to eliminate expansion joints & improve riding quality (`IRC:SP:66`).

## 5. Common Stage-1 Failures & Exact AI Decisions
1. **Linear waterway `L_total < Req W`:** Use `psci` with `spans = ceil(ReqW / 32)` and `total >= ReqW` (e.g., `3 × 28–30 m = 84–90 m`) — typically cheapest & cleanest river crossing!
2. **Prestress Tension / Concrete Compression Fail:** Increase `fckG` (`40 -> 45 -> 50`), raise `dAuto` depth or add a span to cut span length below 35–38 m.
3. **Exposure Fail:** Raise `fckG >= 40` and `fckD >= 35/40`.
4. **PSC Detailed Handoff (`Tab 9`):** Keep `carriageway <= overall - 0.5` and `spacing` synced cleanly before switching to `psc` tab.

## 6. Stage-2 MIDAS Civil NX & Stage-3 Manual CIM V210
- **Stage 2 FE Construction Stage Model:** 3-Stage Construction Sequence (`CS1: Girder Self Weight + Prestress` -> `CS2: Wet Deck + Diaphragm Cast` -> `CS3: Composite Section + SIDL + Wearing Coat + 100-yr Creep/Shrinkage` + Moving IRC:6 Loads), tendon profiles, time-dependent IRC:112 properties.
- **Stage 3 Manual CIM & CAD ID:** Import `*_3D.ifc` via Top-Left Blue `CIM` icon -> `Import` -> `IFC` -> verify bulb-I profile, end blocks, cross diaphragms, pedestals, bearings & caps -> `CAD ID` `VD` -> DWG sheets.
