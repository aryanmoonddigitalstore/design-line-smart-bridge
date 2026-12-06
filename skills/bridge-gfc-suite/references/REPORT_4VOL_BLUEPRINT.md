# 4-Volume Consultant Design Report Blueprint (PSC I-Girder — IRC:6 / IRC:112 / IRC:78 / IRC:83)

Derived directly from the 498-page reference consultant dossier (`Superstructure 270p`, `Deck Slab 15p`, `Bearing 17p`, `Substructure A1 & A2 196p`).

## Volume 1: Superstructure — Precast Post-Tensioned PSC I-Girder & Diaphragms
1. **Document Control & Design Basis:** Salient features (`Span c/c Exp`, `Span c/c Brg`, `Girder Length`, `Deck Width`, `Carriageway`, `Depth`, `Grades M50/M40/Fe500D/1860 MPa`, IRC codes, Exposure, RH).
2. **Precast & Composite Section Properties:** Mid-span & End-block precast `A, yb, yt, I, Zb, Zt`; `IRC:112 Cl. 7.6.1.2` Effective Flange Width (`b_eff` Outer vs Inner); Modular ratio `Ecm_deck / Ecm_girder`; Transformed composite `A_c, yb_c, I_c, Zb_c, Zt_g, Zt_d`.
3. **Permanent, SIDL, Wind & Live Load Summary:** Girder self-weight, Cast-in-situ deck + diaphragms, Crash barrier + 65mm Wearing coat, Wind (`IRC:6 Cl. 209`), 3-Lane Live Load (`Class 2A`, `70R`, `SV`).
4. **Prestressing System & Cable Profiles:** Cable geometry `(x, y, z)`, emergence angles, arc lengths, Stage-I (`Day 14`) & Stage-II (`Day 28`) stressing sequence, jacking forces & elongations (`mm/end`).
5. **Prestress Losses (IRC:112 Cl. 7.9):** Friction & Wobble (`μ, k`), Anchorage Slip (`6 mm`), Elastic Shortening (Stage-I & Stage-II), Steel Relaxation (Class 2 low-rel), Concrete Creep & Shrinkage, Final Effective Prestressing Force.
6. **Station-by-Station Force Envelopes (Outer & Inner Girders):** `c/L Brg`, `Face`, `d_eff`, `L/8`, `L/4`, `3L/8`, `L/2` — `M_girder`, `M_deck`, `M_sidl`, `M_ll`, `M_sls_rare`, `M_sls_freq`, `M_sls_qsp`, `M_uls`, `V_perm`, `V_ll`, `V_uls` (calibrated 100% to live MIDAS Civil NX!).
7. **SLS Concrete & Steel Fiber Stress Verification (`IRC:112 Cl. 12.2`):** Construction Stages `CS1..CS5` (`0.50·fci` transfer, `0.48·fck` Rare, `0.36·fck` QSP, `γ_sup = 1.1` & `γ_inf = 0.9`), Deflection & Camber (`Δ_LL ≤ L/800`), Temperature Gradient & Differential Shrinkage.
8. **ULS Flexure, Shear, Interface Shear & Anchorage Zone (`IRC:112 Cl. 8–10, IRC:SP:105`):** ULS Moment Capacity (`M_Rd ≥ M_Ed`), Shear Capacity (`V_Rd,s`, `V_Rd,max`), Cast-in-situ Deck Interface Shear (`e1/e2/e3` loops), Bursting/Spalling reinforcement (`M1` mesh + `20Ø` spirals), End Diaphragm (Service + Jack-Up) & Intermediate Diaphragm checks.
9. **MIDAS Civil NX Verification Proof & Segment-by-Segment `Ast` Audit:** Equilibrium check, 42-mode Eigenvalue participation, 31-segment `Ast_req` vs `Ast_prov` D/C summary, plus high-DPI Engineering Plots.

## Volume 2: Cast-in-Situ RCC Deck Slab Design (`IRC:112 Annex B-3`)
1. Transverse geometry (`Overhang | Interior Span | Overhang`, slab thickness & haunch).
2. Effective width (`b_eff = α·a(1 - a/l0) + b1` for interior; `1.2a + b1` for cantilever) under `Class A` & `Class 70R` wheel dispersion.
3. Governing Hogging/Sagging/Distribution moments (synced with live MIDAS `deck_slab_forces`).
4. ULS Flexural Reinforcement (`d1..d8` bars matching `S07`), Distribution Steel, SLS Crack Width (`w_k ≤ 0.30 mm`), and Punching Shear Check (`v_Ed ≤ v_Rd,c`).

## Volume 3: Bearing Loads, Movements & Articulation (`IRC:83`)
1. Articulation Layout (`FX`, `LG`, `TG`, `FR`) across supports `A1..An`.
2. Permanent Load Reactions (`DL + SIDL + WC`), Live Load Reactions (`NV` with impact + `SV`), Braking, Thermal/Shrinkage & Seismic Horizontal Forces.
3. **Complete SLS & ULS Bearing Force Summary Tables** (`Vmax, Vmin, HL, HT, Δx, Δy, Rotation`) — **100% identical to Drawing `S10`**.

## Volume 4: Substructure (Abutment A1 & A2) & Foundation (`IRC:78 / IRC:6 / IRC:112`)
1. Salient Features, Soil/Backfill Parameters (`φ, δ, μ, γ, SBC`), Seismic Parameters (`Zone, Z, I, R`), Hydraulics & Founding Levels.
2. Self-weight, Backfill, Superstructure Reactions, Static Coulomb (`Ka`) & Dynamic Mononobe-Okabe (`Ka_dyn`) Earth Pressure.
3. **Verification of Equilibrium (Overturning & Sliding)** & **Gross/Net Base Pressure Check** (Normal & Seismic cases).
4. **Component Structural Design:** Foundation Toe & Heel Slabs (`f1..f7` matching `SUB02`/`FDN01`), Abutment Shaft (`s1..s4`), Abutment Cap (`c1..c5`), Dirt Wall (`d1..d8`), Return Wall (`r1..r11`), Longitudinal & Transverse Seismic Stoppers (`Ls1..Ls4`, `Ts1..Ts4`), Bearing Pedestals (`p1..p3`, `m1/m2`).
