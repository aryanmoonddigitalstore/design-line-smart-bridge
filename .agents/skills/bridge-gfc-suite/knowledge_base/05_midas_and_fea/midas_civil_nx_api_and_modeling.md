# MIDAS Civil NX v9.7.5 Open REST API & Live Closed-Loop Verification

**Software Scope:** MIDAS Civil NX v9.7.5 (or compatible v9.5+) Open REST API + Closed-Loop Structural Optimizer (`app/ai_closed_loop.py`, `app/civil_nx_builders/`)

## 1. Enabling & Verifying MIDAS Civil NX API Connection
1. Launch **MIDAS Civil NX** on your desktop and open or create an empty `.mcb` session.
2. In Civil NX, click **`Apps` tab -> `API` -> `Connect`** (ensure active `Base URL` & `MAPI-Key` are configured inside Civil NX; the Web UI displays **`Civil NX v9.7.5 Connected`** automatically via `/api/midas/status`).
3. Keep Civil NX open during Stage-2 runs — this app connects silently over REST (`/ver`, `/db/*`, `/doc/ANAL`, `/post/TABLE`, `/view/CAPTURE`) without overriding your desktop focus.

## 2. Finite Element Modeling Standards Verified in Live Runs
- **Equilibrium Validation Gate (`0.0%` Diff):** Every model compares total applied Self-Weight + Superimposed Dead Load against total support vertical reactions `SUM(Fz)` across all support elastic links (`<= 0.5%` tolerance; verified benchmarks achieved `0.00%` error).
- **Composite Girders (`splate`, `sbox`, `psci`):** Built with Civil NX Staged Construction (`bCALC_CSP = True`), Composite `CSCT` / `PSCI` sections, downward web/girder offsets from deck slab top centroid (`CS` Stage 1 bare girder + wet deck -> Stage 2 composite deck + SIDL -> Final Moving Load + Seismic), transverse cross girders (`END_XG`, `INT_BRACE`) properly offset downward.
- **Bearing Articulation (`RIGD` + `ELNK`):** Rigid links connect girder centroids down to bearing seats; Elastic Links represent Fixed POT vs Sliding/Guided POT-PTFE vs Elastomeric spring stiffnesses cleanly without over-constraining thermal expansion.
- **Moving Load & Seismic Combinations:** Generates IRC:6 Class A, Class 70R Tracked, Class 70R Wheeled lanes + Response Spectrum / Static Seismic + ULS/SLS envelopes.
- **RCC Box Culverts (`boxb`):** Modeled as closed 2D rigid frame with earth cushion fill, surcharge, earth pressure, and **Winkler Soil Spring (`ELNK` compression-only)** bottom bed reaction (`k_s = 40 * SBC` to `100 * SBC` kN/m^3).

## 3. Closed-Loop Optimizer & Outputs
- **Autonomous Auto-Refinement Loop:** When any IRC utilization check (`girder_stress`, `slab_stress`, `deflection`, etc.) reports `FAIL` (`D/C > 1.0`), the optimizer adjusts section geometry cleanly:
  - Steel composite (`splate`/`sbox`): increases web height `hw_m` (`+0.25 m` for deflection `L/600`) or thickens bottom/top flanges (`tfb_m`, `bft_m`).
  - Concrete / PSC (`psci`/`box`/`tbeam`): increases girder depth `D_girder_m` (`+0.15–0.20 m`), concrete grade `fckG`, or adds `n_cables`.
  - Box culvert (`boxb`): thickens top/bottom/side walls (`+0.10 m`).
- **Generated Stage-2 Artifacts (saved in `runs/<run_id>/`):**
  - Native Civil NX model `.mcb` and `.mct` files.
  - 3 Live Civil NX Viewport Captures (`01_model_3d_iso.jpg`, `02_bmd_uls_My.jpg`, `03_disp_ll.jpg`).
  - Printable `IRC_Verification_Report.html` Calculation Dossier (`G-11` compliant — calculation dossier, never a fake 2D drawing sheet).
  - Full Stage-3 native **MIDAS CIM V210 + CAD INFRA-DESIGN V210 Import Pack** inside `runs/<run_id>/cim_v210_pack/`.
