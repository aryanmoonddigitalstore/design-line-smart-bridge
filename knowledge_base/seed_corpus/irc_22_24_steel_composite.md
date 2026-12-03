# IRC:22-2015 & IRC:24-2010 Steel & Steel-Concrete Composite Bridges

**Code Reference:** IRC:22-2015 (Limit State Method for Composite Bridges) & IRC:24-2010 (Standard Specifications for Steel Road Bridges)

## 1. Structural Steel Grades & Partial Factors
- **Primary Girder Steel (`IS 2062`):** Usually **`E350 B0/C`** (`f_y = 350 MPa` for thickness `<= 20 mm`; `330 MPa` for `20–40 mm`; `320 MPa` for `> 40 mm`) or `E250 B0`.
- **Partial Safety Factors (`gamma_m`):** Yielding & Shear `gamma_m0 = 1.10`, Ultimate Net Fracture `gamma_m1 = 1.25`, HSFG Slip-Resistant Bolts `gamma_mf = 1.25`, Shear Connectors `gamma_v = 1.25`.

## 2. Composite Cross-Section & Effective Flange Width (`b_eff`)
- **Modular Ratio:** Short-term (`LL`) `m_0 = E_s / E_cm` (`~ 6.2` for `M35` deck, `E_s = 200 GPa`); Long-term (`DL/SIDL`) `m_inf = 2 * m_0` (`~ 12.4`) + shrinkage & differential creep modular ratio (`~ 1.1 * m_0` / `2.0 * m_0`).
- **Effective Width of Deck Slab (`b_eff`, Clause 603.2):** `b_eff = b_0 + b_e1 + b_e2 <= actual_spacing`, where `b_ei = min(L_0 / 8, b_i)` (`L_0` = effective span between zero-moment points = `1.0 * L_eff` for simply supported spans).

## 3. Staged Construction & Stress Control (Unpropped vs Propped)
- **Stage 1 (Steel Girder Alone — Non-Composite):** Self-weight of steel girders + cross frames + wet concrete deck slab + formwork carried ONLY by the bare steel I-section (`bCALC_CSP = True` in MIDAS Civil NX!). Must check lateral-torsional buckling (`LTB`) of the unbraced top compression flange before the concrete slab hardens!
- **Stage 2 (Composite Section — Hardened Slab + Steel):** Wearing coat, crash barriers, utilities, IRC:6 Live Loads, impact, and seismic loads act on the transformed composite section (steel girder + effective concrete deck slab).
- **Allowable Stresses:**
  - Steel tension/compression fiber: `sigma <= f_y / gamma_m0` (`350 / 1.10 = 318.2 MPa` for E350).
  - Deck slab extreme compression fiber under ULS: `<= 0.446 * f_ck`; SLS <= `0.48 * f_ck`.

## 4. Web Slenderness, Stiffeners & Splice Detailing
- **Web Depth-to-Thickness (`d_w / t_w`):** Unstiffened web allowed up to `67 * epsilon`; with vertical transverse stiffeners spaced `c <= 1.5 * d_w`, up to `180 * epsilon` (`epsilon = sqrt(250 / f_y) = 0.845` for `E350`).
- **Bearing Stiffeners:** Full-depth double-sided plates over A1/A2 bearings transferring end reaction cleanly to bearing sole plate; must check local crushing + out-of-plane buckling.
- **Intermediate Stiffeners:** Minimum spacing `~ 1.2 m` to `1.8 m` (`16` panels @ `~1.55 m` on `26 m` span), minimum outstand `>= d_w/50` to satisfy IRC:24 inertia `I_s`.
- **HSFG Bolted Field Splices (IS 4000 / Class 8.8 or 10.9):** Placed near low-moment points (e.g., `5.8 m` and `20.2 m` from end for `25.8 m` girder so middle shipping length `<= 14.4 m` and end segments `<= 5.8 m`). Designed for combined bending + shear at splice location (`>= 100%` flange capacity).

## 5. Shear Connectors (IRC:22 Clause 606)
- **Channel (`ISMC 100`) or Headed Studs (`22 mm / 25 mm dia`):** Welded cleanly onto top steel flange to resist horizontal shear flow `V_L = V * A_slab * y_bar / I_comp`.
- **Spacing Limits:** Min spacing `<= 600 mm` and `<= 4 * t_deck` (or `<= 3 * slab_thickness` for composite plate girders); typically `150–300 mm` longitudinal pitch near supports relaxing toward midspan.

## 6. Deflection, Camber & Reference Pilot Benchmark
- **Live Load Deflection Limit (IRC:22 / IRC:24):** Maximum live load deflection `delta_LL <= L_eff / 600` (e.g., `24800 / 600 = 41.33 mm` for Baramullah 26m pilot; FE model gave `16.89 mm`, `D/C = 0.409` PASS).
- **Pre-camber:** Provide upward parabolic fabrication camber = `1.0 * (Dead Load Deflection + Wet Concrete Deflection)` so final deck profile stays true under permanent loads.
