# 12 — Civil NX Design-Verification Approach + Multi-Template Rebar Detailing Library (APPROVED PLAN)

> **Status:** Approved by Kapil Sir on 2026-11-25 ("apne bilkul thik plan kiya hai isko save kar lo").
> **Instruction refs:** `K-28 (Bridge)`, `K-29 (Bridge)` in `docs/KAPIL_SIR_INSTRUCTIONS.md`.
> **Coding status:** Plan locked. Implementation starts only phase by phase, after Kapil Sir says go.

---

## Part A — How the app confirms a design is correct (4-stage approach)

### A1. Which steel is designed before vs after the Civil NX test

| Steel type | Before or after the Civil NX test | Reason |
|---|---|---|
| RCC passive rebar (`Fe500D`): slab, T-beam, deck, cross-girder, pier cap, pier shaft, abutment, pile cap, piles | **After the test.** Stage-1 only shows a preliminary estimate. | FEM forces depend on the concrete section stiffness (`Ec·Ig`), not on the rebar inside it. Rebar is sized from the real Civil NX `Mu, Vu, Pu, Tu` envelopes. |
| Prestressing tendons / stay cables (PSC I, PSC box, extradosed, cable-stayed) | **Before the test (input), then refined and re-tested.** | PT applies active forces (jacking, camber, secondary moments). Civil NX cannot solve without cable count and profile. |
| Structural steel plates / chords (E350/E450): steel plate, tub, truss, arch | **Before the test (input), then resized and re-tested if they fail.** | Plate sizes are the member stiffness and self-weight. Deck and substructure rebar is still sized after the test. |

### A2. Four stages

1. **Stage 1, preliminary sizing (before the test).** Outer concrete sizes (`D, bw, ds`, pier, abutment, piles), first PSC cables and first steel plates. Any RCC rebar shown is labelled `Preliminary Estimate (Pre-Civil NX)`.
2. **Stage 2, live Civil NX section/cable/pile loop.** Full 3D bridge solved. Checks: equilibrium, deflection (`L/800` RCC/PSC, `L/600` steel), concrete `MRd,max` and `VRd,max`, PSC SLS tension/compression (decompression), steel bending + web shear buckling + slenderness, pier P-M, abutment stability, pile capacity below scour MSL, bearing uplift, modal mass. Failed members are resized and Civil NX is run again until every section passes.
3. **Stage 3, post-test IRC:112 rebar design + fit and crack checks (after the test).** Every RCC member is sized from the real Civil NX force envelope; no hard-coded bars. Then:
   - Bar congestion: minimum clear spacing per IRC:112 and `ρ ≤ ρmax`.
   - SLS crack width `wk ≤ 0.2 / 0.3 mm`.
   - If bars do not fit, the concrete section is increased by 50–100 mm and Civil NX is run once more.
4. **Stage 4, sync.** The verified rebar goes straight into `3D Rebar (Lines)`, BOQ steel weight, and later the formal GFC CAD drawings + BBS.

### A3. Known gaps to close (honest current state)

- PSC: full SLS decompression / bottom-fibre tension check is missing.
- Steel girders: web shear buckling and slenderness checks are limited to basic stress.
- `substructure_3d.py`: abutment stem, dirt wall and pile-cap punching use some fixed bar callouts instead of force-based design.

---

## Part B — Multi-Template Rebar Detailing Library

### B1. Three-layer control

1. **Auto mode (default).** The app picks the most economical standard template from span, height `H`, continuity and seismic zone.
2. **Template select.** One dropdown per member (slab, girder, abutment, pier, pile cap, pile).
3. **Custom rule builder.** The user sets and saves:
   - Alternate pattern: `1 full + 1 short (50%)` or `2 full + 1 short (33%)`.
   - Cut-off / crank distance: e.g. `0.15 L` from support or `0.50 H` from base, plus IRC:112 `Ld` added automatically.
   - Crank angle: `45°` / `30°` / off.
   - End hook: `90° L-bend` / `180° hook` / `135° seismic hook` / `U-bar`.
   - Allowed bar diameters per member.
   - "Save as Custom Template".

### B2. Template library (to be built by the agent)

| Member | Templates | Pattern |
|---|---|---|
| Solid slab / deck slab | T1 alternate 45° cranked; T2 straight + alternate curtailed extra; T3 continuous support top-extra; T4 heavy-skew fan / orthogonal mesh | 50% straight + every other bar cranked up at `0.15–0.20 L`; or full bars + alternate extra bars only in mid-span. |
| RCC T-girder / box web | T1 multi-layer tiered curtailment; T2 45° bent-up shear bars + through bars; T3 continuous pier-hogging top bundle | Layer 1 full length with 90° L-bend past bearing; layer 2 cut at `0.10 L + Ld`; layer 3 cut at `0.22 L` or cranked up. Three stirrup zones (100 / 150 / 200 c/c). |
| Abutment stem / counterfort | T1 50% alternate half-height cut-off; T2 three-tier tall stem (`H > 8 m`); T3 uniform full height | 50% earth-face bars full height, alternate 50% stop at `0.50 H + Ld`. |
| Box culvert / minor box | T1 closed U-loop + alternate mid/corner extra + 45° haunch; T2 `> 6 m` MNB shear links + corbel | Base mat + alternate short extras in high-moment zones, corner haunch bars, 1.2 m shear zone links. |
| Pier cap / pier shaft | T1 top-cantilever curtailed + seismic plastic hinge; T2 staggered lap-splice shaft | Extra top bars over columns; dense 135° ties in `Lp` zones (100 c/c), normal in middle (175 c/c); alternate lap levels. |
| Pile cap / footing / piles | T1 pile-line banded strip + U-mat; T2 pile lower-half 50% cage cut-off | Dense bands over pile lines; 50% alternate bars stop below the bending zone under scour. |

### B3. Safety rule (Civil NX BMD/SFD envelope check)

A cut-off or crank point is never applied blindly. At every proposed cut-off the remaining bars' capacity is checked against the Civil NX moment/shear envelope. If capacity is short, the cut-off moves to `x_safe + Ld` automatically. The resulting bar marks (`B1` full, `B2` alternate curtailed/cranked) go straight into the 3D view, 2D reinforcement drawing and BBS.

---

## Part C — Proposed implementation order (after go-ahead)

1. Data model: `rebar_templates.json` (member → template → rules) + per-project overrides.
2. Python engine: template expander driven by Civil NX envelopes (cut-off / crank / `Ld` / zone stirrups) + congestion and crack-width checks.
3. Frontend: per-member template dropdown + custom rule builder panel + save custom template.
4. 3D Line-Rebar renderer reads the expanded bar marks (no separate geometry logic).
5. BBS + BOQ sync, then formal CAD (Stage 3) consumes the same bar marks.
