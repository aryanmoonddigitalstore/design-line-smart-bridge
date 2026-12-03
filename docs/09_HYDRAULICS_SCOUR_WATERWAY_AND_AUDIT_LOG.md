# 09 — Hydraulics, Waterway, Scour, Geometry & Input Dependency Audit Log (Permanent Engineering Record)

**Project:** Design Line Smart Bridge v4.0 (Private Highway Bridge Consultancy Studio)  
**Purpose:** Permanent, compaction-proof engineering record of all IRC code research, mathematical derivations, bugs discovered and fixed in Stage 1, independent-vs-dependent variable architecture, and the remaining interactive roadmap.  
**Last Updated:** 2026-11-24

---

## 1. Strict Project & Structural Engineering Guardrails
1. **Zero Shortcuts in Structural / Hydraulic Formulas:** Never use placeholder, synthetic, or ground-parallel approximations in a structural bridge design app. Every hydraulic, geotechnical, and structural rule must trace directly to its governing IRC clause and pass extreme-geometry sanity tests (raised HFL, compound berms, wide spans, narrow constrictions, deep scour, skew).
2. **Single Source of Truth:** Hydraulic parameters (`Q`, `A`, `V`, `W_HFL`, `W_conv`, `L_min`, `pierObsWidth`, `Afflux`, `scourProfile`) MUST be computed once in `frontend/stage1_upgrade.js` (`computeSectionHydraulics`, `pierObstructionWidth`, `computeMinWaterway`, `computeSiteContext`) and read identically by:
   - Elevation SVG (`frontend/diagrams_pro.js`),
   - Tab 1 `Checks`, Tab 2 `Loads`, Tab 3 `Foundation`, Tab 4 `Fix it`, Tab 5 `Design summary`, Tab 8 `Compare A–D`,
   - AI Research (`runExpertResearch`) & `frontend/midas_plugin.js`.
3. **Read-Only Base Files:**
   - `C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html` (`809,216 B`) — NEVER edit.
   - `C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\AutoLISP_StepByStep\BRIDGE_26M_COMP01_02.lsp` (`102,503 B`) — NEVER edit.
4. **Policy Compliance:** Strictly private highway consultancy lane (zero unrelated government-office branding), zero `.pdf` files inside `runs/`.

---

## 2. Verified IRC Hydraulic & Scour Engineering Equations (Implemented)

### 2.1 Survey Cross-Section Integration (`computeSectionHydraulics`)
- Exact linear interpolation of HFL crossings (`findHflCrossings(pts, hfl)`) yields `[waterLeftCh, waterRightCh]` and exact natural surface wetted width $W_{\text{HFL}}$.
- Fine strip integration ($N \in [60, 400]$) across `[lo, hi]` (full natural channel OR clipped to bridge opening `[x0, x0 + L_total]`) yields:
  - Unobstructed wetted area: $A = \int y\,dx$ ($\text{m}^2$)
  - Manning conveyance integral: $K = \int y^{5/3}\,dx$ and $\int y^{10/3}\,dx$
  - **Conveyance-weighted effective active channel width (IRC:78 Cl. 703.2.3):**
    $$W_{\text{conv}} = \min\!\left(W_{\text{HFL}},\; \frac{(\int y^{5/3}\,dx)^2}{\int y^{10/3}\,dx}\right)$$
    - Rectangular channel: $W_{\text{conv}} = W_{\text{HFL}}$ (exact).
    - Compound channel with shallow flood berms + deep central channel: automatically ignores shallow berms (which convey `<10%` of discharge) so unit discharge $D_b$ and scour depth $d_{sm}$ are NOT artificially diluted.

### 2.2 Hydraulic Continuity Link (`Q = A × V`, `hydMode`)
- Eliminates conflicting independent `Q`, `HFL`, and `Flood Velocity V` inputs in Survey + River mode:
  - **`from_q` (default):** Engineer enters $Q$ ($\text{m}^3/\text{s}$); `Flood Velocity V` hides and auto-calculates as $V = Q / A_{\text{HFL}}$ (propagated into base pier current forces `Panalyze.floodV`).
  - **`from_v`:** Engineer enters $V$ ($\text{m}^3/\text{s}$); `Design Discharge Q` hides and auto-calculates as $Q = A_{\text{HFL}} \times V$ (so raising HFL automatically scales $Q$, waterway, span, and scour!).
- **Sanity Check (Tab 1):** Flags `"Flood hydraulics continuity (Q = A × V) & scour sanity"` whenever $V < 0.8\text{ m/s}$, $V > 6.0\text{ m/s}$, or auto bed scour $< 1.0\text{ m}$ in a deep ($y_{\max} > 3\text{ m}$) channel.

### 2.3 Auto Minimum Clear Waterway & Pier Obstruction (`IRC:5 Cl. 104`, `IRC:SP:13`)
- **Effective Pier Obstruction Width (`pierObstructionWidth`):**
  $$b_{\text{pier,eff}} = \frac{b_{\text{nom}}}{\max(0.70, \cos\theta_{\text{skew}})}$$
  (`wall: 1.2 m`, `multi: 1.5 m`, `single/hammer: 1.8 m`).
- **Clear Linear Waterway Provided:**
  $$L_{\text{clear}} = L_{\text{total}} - \sum_{p \in \text{water}} b_{\text{pier,eff}}$$
- **Auto Minimum Clear Waterway (`computeMinWaterway`):**
  - **Confined / Defined-Bank (`scourZone = "confined"`):** $L_{\min} = \max(8.0,\; W_{\text{HFL}})$ (rigid/defined banks — does NOT over-force wide alluvial Lacey width onto a confined canal/valley).
  - **Alluvial / Meandering (`scourZone = "khadir"`):** $L_{\min} = \max(W_{\text{HFL}},\; 4.8\sqrt{Q},\; 12.0)$ (Lacey regime width $W_L = 4.8\sqrt{Q}$).
  - Optional manual override `waterwayMinOv` (blank = Auto).

### 2.4 Auto Molesworth Afflux (`IRC:SP:13`, `afflux = null` default)
- Obstructed effective opening area under bridge:
  $$a = \max\!\left(1.0,\; A_{\text{opening}} - \sum_{p \in \text{water}} b_{\text{pier,eff}}\,y_p\right)$$
- **Molesworth Formula:**
  $$h = \left(\frac{V^2}{17.88} + 0.015\right)\left[\left(\frac{A}{a}\right)^2 - 1\right]$$
  - Used automatically when `P.afflux` is blank (`affluxMode = "auto"`), or accepts manual override (`affluxMode = "manual"`).
  - Feeds directly into `Available Vertical Clearance = Min Soffit RL − (HFL + h)` (IRC:5) and Tab 1 check `"Afflux under bridge (Molesworth, IRC:SP:13)"` vs permissible `≤ 0.30 m`.

### 2.5 IRC:78-2014 Horizontal Maximum Scour Levels & Safe Embedment
- **Cl. 703.1.1 — Foundation Design Discharge ($Q_f$):**
  - $Q \le 500\text{ m}^3/\text{s} \implies Q_f = 1.30\,Q$; $500 < Q \le 3000 \implies 1.20\,Q$; $Q > 3000 \implies 1.10\,Q$.
- **Cl. 703.2.2 & 703.2.3 — Mean Scour Depth ($d_{sm}$):**
  $$d_{sm} = 1.34\left(\frac{(Q_f / L_e)^2}{\max(0.4, f)}\right)^{1/3}$$
  - Confined mode: $L_e = \max(4, \min(L_{\text{clear,all}}, \max(0.45\,W_{\text{conv}}, W_{\text{conv}} - \sum b_{\text{pier,water}})))$.
  - Full Khadir mode: $L_e = \max(4, \min(L_{\text{clear,all}}, 4.8\sqrt{Q_f}))$.
- **Cl. 703.2 & 703.3 — Maximum Scour Levels (Strictly Horizontal, Measured Below HFL):**
  - **Pier Max Scour RL** $= \min(\text{Deepest Bed},\; \text{HFL} - 2.0\,d_{sm})$.
  - **Abutment / Bank Max Scour RL** $= \max(\text{Pier Scour RL},\; \min(\text{Bank GL},\; \text{HFL} - 1.27\,d_{sm}))$.
  - **Waterline-Aligned Stepped Envelope (`scourProfile`):** Horizontal `ABUT SCOUR RL` on outer banks $\rightarrow$ `2H:1V` safe transition slope starting from HFL waterlines (`[chBankL, chToeL]` and `[chToeR, chBankR]`) $\rightarrow$ horizontal `PIER SCOUR RL` enclosing every in-water pier. Dry-bank outer piers in Confined mode take shallow bank scour instead of deep mid-river `2.0 d_sm`.
- **Cl. 705.2 — Minimum Founding Embedment (Grip Below Scour):**
  - Open/Raft footing: $\ge 2.0\text{ m}$ in soil ($\ge 0.6\text{ m}$ in rock) below respective horizontal scour level.
  - Well foundation: $\ge \max(2.0\text{ m},\; d_{\text{scour,HFL}}/3)$ grip below scour.
  - Pile foundation: minimum embedded grip below scour (`3.5–8.0 m`).
  - Verified by Tab 1 check `"Abutment scour embedment below 1.27×d_sm (IRC:78 Cl. 703.3 & 705.2)"`.

### 2.6 Editable Auto Bridge Span & Symmetrical Placement (`spanAuto`, `bridgeAlign`)
- `computeAutoSpanLayout(p)` computes `total` and `spans` from `reqClearWaterway + pierObstruction + bankSeatMargin` blended with economic span $L_{\text{ideal}} = 0.5(T_{\text{eco}} + \text{clamp}(1.8 H, T_{\text{lo}}, T_{\text{hi}}))$, then self-verifies `total - inWaterPiers × bPier >= reqClearWaterway`.
- Symmetrical centering (`bridgeAlign = "center"` default) anchors `x0 = channelMidCh - effTot / 2`, plus `"fix_a1"`, `"fix_a2"`, and `"custom"` (`bridgeStartCh`).
- Editing `total`, `spans`, `spanMode`, or `bridgeAlign` smoothly flips `spanAuto` to `Manual (Edit)` without breaking range-slider dragging; clicking `Auto (Survey & Q)` snaps cleanly back.

---

## 3. Bugs Discovered & Fixed in Stage 1 Audit (Complete Trace)
1. **Tab 8 Compare A/B → Compare A–D + Zero-Feature-Loss Parity:** Added 4-slot A–D DPR comparison with Pass/Fail pills, Max Util %, VC, Foundation, `★ Best Passing`, 1-click `Load / Restore`, `localStorage` (`dlsb.compare.v4`), JSON save/open (`compareV4`), Report HTML, 8th Excel `Comparison` sheet, and AI `Pin Top 3`. Fixed stale `r.P.total` (`Per m²` bug on Custom/Approach/Long-span). Restored all 16 original `remedyFor` rules, 7 `variantsFor` families, Borehole `boreS`/`boreR`, Tab 3 split Pier/Abutment foundation sizing, Tab 5 `S.type`/Spherical/Carbon.
2. **Backfill White Wedge & Inverted Dart Wing Wall (`diagrams_pro.js`):** Fixed self-intersecting bowtie ground polygon order (`botRev`), flush `bedFn(chToe)` spill-through cone, and ground-seated trapezoidal/stub return walls.
3. **One-Sided Span Expansion (`stage1_upgrade.js`):** Replaced `x0 = 0` pinning with symmetrical channel midpoint centering + alignment selector.
4. **Ground-Parallel Scour Line & Shallow Abutment Footings (`stage1_upgrade.js`, `diagrams_pro.js`):** Replaced `bed - scour` curve with IRC:78 horizontal stepped envelope (`2.0 d_sm` / `1.27 d_sm`), true Lacey `d_sm` calculation, waterline transition bounds, and foundations drawn below scour.
5. **Compound-Berm Scour Dilution (`HFL 108 m` Bug):** Replaced gross `wettedWidth` dilution with Manning conveyance effective width `W_conv` (IRC:78 Cl. 703.2.3) and linked `Q = A × V` (`hydMode`).
6. **Forced Alluvial Width on Confined Streams + Missing Pier Obstruction + Hardcoded `0.20 m` Afflux:** Fixed via single-source `computeMinWaterway`, `pierObstructionWidth`, and auto Molesworth `affluxAuto`.
7. **SVG Label Collisions (`diagrams_pro.js`):** Widest inter-pier bay placement for `PIER SCOUR RL`, wider bank shelf for `ABUT SCOUR RL`, and separated wetted-bay placement for `VC` and `HFL`.

---

## 4. Independent vs. Dependent Variable Matrix

### Resolved Pairs (All 12 Dependent Clashes Cleanly Eliminated)
1. `Q` / `HFL Area A` / `Flood Velocity V` → Linked via `hydMode` (`from_q` Auto V ↔ `from_v` Auto Q).
2. `Q & f` vs `Manual Scour` → Linked via `scourMode` (`auto` hides manual slider ↔ `manual` override).
3. `Survey + HFL + Q` vs `Total Length & Spans` → Linked via `spanAuto` (`Auto` ↔ seamless `Manual Edit`).
4. `HFL + A + a + V` vs `Afflux` → Linked via Auto Molesworth (`afflux = null` default + manual override).
5. `HFL + Q + Zone` vs `Min Clear Waterway` → Linked via Auto `computeMinWaterway` (`waterwayMinOv = null` default + override).
6. `Survey Bed/FRL` vs `Pier Height H` → Base `H` slider hidden in Survey mode; derived per support `FRL - GL`.
7. **Ground & Seismic (`Borehole Log` vs `soil` & `GWT`):** In `Borehole Log` mode, `Founding stratum (soil)` is hidden and `computeBoreholeSoil` derives its base stratum purely from Borehole `SPT N`/Rock (zero hidden dependency on `P.soil`); `gwtDepth` defaults to Auto (Borehole `gwt` → River `0.0 m` → Dry `6.0 m`) with blank = Auto override.
8. **Crossing (`Survey` vs `Approach inclined` & `Min Safe FRL`):** Flat-bed `Approach spans inclined` (`apprH0` referencing hidden `P.H`) is hidden in Survey mode (`Level` / `Constant grade` / Survey Table FRL only); `Proposed Road FRL (m)` displays live `Min Safe FRL = HFL + Afflux + Req VC + D + WC` with automatic warning highlight whenever `Proposed FRL < Min Safe FRL` (also listed in Tab 5 `Design summary`).
9. **Approach Retaining Walls (`rwAuto`):** Selecting `RCC` or `RE wall` in Survey mode auto-populates `rwH` & `rwLen` from Survey `FRL − GL` (`rwAuto = true`), flipping smoothly to `Manual (Edit)` on slider drag.
10. **Materials & Exposure (`Exposure` vs Grades & `Structural steel`):** Raising `Exposure` (or switching to PSC) auto-bumps concrete grades strictly below IRC:112 Table 14.2 minimum while preserving higher manual grades; `Structural steel (E250/E350)` hides on pure concrete bridges (`slab`, `tbeam`, `psci`, `box`, `boxb`, `extra`, `cs` PSC).
11. **Substructure (Single-Span `Spans = 1` / `Arch` / `Box`):** `Pier type`, `Pier foundation`, `fsel`, pier manual dimensions `pf*`, Tab 3 `"Use for Piers"` button, and Elevation footer `Pier` tag are hidden when there are 0 piers (`hasPiersNow() === false`).
12. **MIDAS Defaults (`Fixed Centre Pier`, `midasDsOv`, `superelevPct`):** `"Fixed Centre Pier / Guided Ends"` hides on single-span bridges (auto-resets to `auto`); `midasDsOv` clearly labeled `(Stage-2 override, blank = Auto)`; `superelevPct` dynamically clarifies Straight `2.5%` camber vs Curved IRC:73 superelevation.

### Remaining Roadmap (Deferred per User Order — AI Improvements Last)
1. **Option B — AI Copilot as Deterministic UI Button Operator (Last Phase):**
   - Give AI Copilot (`app/ai_copilot.py`, `frontend/ai_copilot.js`, `frontend/midas_plugin.js`) live visibility of Tab 4 `Fix it` cards and direct deterministic button-trigger actions (`click_fix_card`, `select_foundation`, `toggle_span_auto`, `toggle_scour_zone`, `pin_compare_slot`) so AI operates the app's own verified deterministic rules instead of guessing.
2. **Stage-2 Live Verification:** Pending user launching MIDAS Civil NX locally to run live Stage 2 FE analysis.
3. **Minor Test Note:** `tests/test_smart_bridge_v3.py` line 161 asserts literal `"Blue"` in live DeepSeek reply for CIM V210 import question (stochastic phrasing sensitivity; unrelated to Stage-1 JS engine).
