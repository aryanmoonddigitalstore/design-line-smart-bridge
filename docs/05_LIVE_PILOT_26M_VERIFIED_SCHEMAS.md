# Live Pilot 26m Verified Civil NX v9.7.5 Schemas & Verification Summary

**Target Verified:** **Baramullah 26m Steel Composite Plate Girder Bridge** (3-girder 3D grillage, $L_{\text{eff}} = 24.80\text{ m}$, Zone V)  
**Runtime Tested:** **MIDAS CIVIL NX 2026 (v2.3)** — Version `9.7.5`, Build `2026.10.28`, Release `3` (x64, US)  
**Runner Script:** `pilot_26m_baramullah/run_baramullah_26m_live.py`  
**Machine-Readable Report:** `pilot_26m_baramullah/pilot_26m_verification_report.json` (`30,439,299` bytes)

---

## 1. Live-Verified Civil NX v9.7.5 Open API Schemas & Quirk Fixes

Every API fix below was encountered and resolved live against Civil NX `9.7.5`:

| # | Endpoint / Operation | Quirk Discovered Live | Verified Working Payload / Fix |
|---|---|---|---|
| 1 | `PUT /db/MATL` | Native `IRC(RC)` DB (`"P_TYPE": 1, "STANDARD": "IRC(RC)", "CODE": "", "DB": "M35"`) accepted cleanly (`HTTP 200`); `M35_DECK_NODEN` (`"P_TYPE": 2, "DEN": 0.0, "MASS": 0.0`) synced to DB $E_c = 3.25\times 10^7\text{ kN/m}^2$ prevents wet-concrete double-counting. | Always read back `GET /db/MATL` to extract exact $E_c$ before computing $E_s/E_c = 6.461538$. |
| 2 | `PUT /db/SECT` (`DBUSER`) | `"OFFSET_PT": "CC"` or `"CT"` at $z=0.0$ causes cross-girders / bracings to protrude above top of concrete slab ($z = 0.0$). Also positive/negative sign of `USERDEF_OFFSET_ZI` must push cross-members **downward**. | Verified visually: set `"OFFSET_PT": "CT"`, `"USER_OFFSET_REF": 1`, `"VERT_OFFSET_OPT": 1`, `"USERDEF_OFFSET_ZI": -0.22` (`END_XG`) and `-0.35` (`INT_BRACE`). Flush top deck verified in `01_model_3d_iso.jpg`. |
| 3 | `PUT /db/ELNK` (Vertical POT-PTFE Bearings) | For a vertical `GEN` link (`50x -> 40x`, `+Z`, `ANGLE=0`), MIDAS element **local `x` (`SDx`)** points **Global `+Z` (vertical)**, **local `z` (`SDz`)** points **Global `+X` (longitudinal)**, and **local `y` (`SDy`)** points **Global `-Y` (transverse)**. | Set `SDx = 1e7` vertically on all 6 bearings; `A2` (`504..506`) FIXED `[1e7, 1e7, 1e7]`, `A1 G2` (`502`) GUIDED `[1e7, 1e7, 1e2]`, `A1 G1/G3` (`501, 503`) FREE `[1e7, 1e2, 1e2]`, `SR = [0, 0, 0]`. Proven by `RS_EQX` reactions (`0.094 kN` at A1 vs `154.558 kN` at A2). |
| 4 | `PUT /db/MVLDid` (India IRC:6) | Civil NX rejected `MV_1L_70R` with `NUM_LOADED_LANES: 1` (`[Error] Moving Load Case Data ... contains errors.(Item:Carriageway Width)`), because Class 70R requires a 2-lane carriageway per IRC:6 Table 2. | Pass `"NUM_LOADED_LANES": 2` (carriageway design lane count for $7.5\text{ m}$ width) with `"MIN_NUM_LOADED_LANES": 1, "MAX_NUM_LOADED_LANES": 1`. Accepted `HTTP 200 ok=True`. |
| 5 | `PUT /db/MVCT` / `/db/MVCTid` | Civil NX v9.7.5 returned `{'message': 'Wrong Field'}` on explicit `MVCT`/`MVCTid` fields; built-in IRC moving-load analysis control defaults remain active automatically once `MVCD=INDIA` is set. | Log `MVCT` non-fatally and rely on default `All Moving Load Batch Analysis` (`*PERFORM-ANAL-ENTRY`), which executed cleanly. |
| 6 | `PUT /db/CSCS` | `midas_civil` v1.8.0 used `"PARTINFO_H": "AUTO"`, which Civil NX v9.7.5 rejected (`Wrong Field`). Schema strictly requires `number`. | Set `"PARTINFO_H": 0.0` and `"CSTAGE": "CS1"` on Part 1 (`ELEM`); `"MAT": "3"`, `"CSTAGE": "CS3"`, `"AGE": 14`, `"PARTINFO_H": 0.22` on Part 2 (`MATL`). |
| 7 | `PUT /db/STCT` | Leaving `"bCALC_CSP": False` caused `COMPSECTBEAMFORCE` and `COMPSECTBEAMSTRESS` to output `0.00000` across all rows even after valid analysis! | **Mandatory:** Set **`"bCALC_CSP": True`** (`Calculate output of each part of composite section`) + `"bSAVE_OCS": True`. Populated Part 1 (Steel) & Part 2 (Slab) stresses in `CS` and `Post-CS`! |
| 8 | `POST /post/TABLE` (CS & Composite Tables) | Passing `STAGE_STEP: ["CS4:001(last)"]` or `PARTS: ["Total"]` / `["Part 1", "Part 2"]` caused empty `{'message': ''}` responses (Civil NX names last step `"002(last)"`, and puts `"Section Part"` = `'1'/'2'` while `PARTS` controls `I`/`1/4`/`2/4`/`3/4`/`J`). | For Construction Stage tables, pass `{"OPT_CS": True}` without `STAGE_STEP` or `LOAD_CASE_NAMES`; for `COMPSECTBEAMSTRESS`, filter returned rows by `"Section Part"` (`'1'` = Steel, `'2'` = Concrete Slab). |
| 9 | `POST /post/TABLE` (Eigenvalue / Modal) | Querying `TABLE_TYPE: "EIGENVALUEANALYSIS"` failed (`ex PostMode ...`). | Query `TABLE_TYPE: "EIGENVALUEMODE"` with `"MODES": ["Mode 1", ..., "Mode 12"]` and read embedded `"SUB_TABLES"` (`EIGENVALUE ANALYSIS`, `MODAL PARTICIPATION MASSES PRINTOUT (1)`). |
| 10 | `POST /post/STEELCODECHECK` | Returned `HTTP 200 {'message': ''}` for composite girder model without separate pure-steel frame design parameters. | Use `COMPSECTBEAMSTRESS` + `COMPSECTBEAMFORCE` + `LCOM-STLCOMP` (`IRC:22-2015` / `IRC:24-2010`) stresses/forces for composite girders, or add non-composite member parameters (`/db/MEMB`, `/db/SCTG`) for pure steel bracing checks. |

---

## 2. Verified Live FEM Engineering Results (Baramullah 26m Pilot)

### A. Construction Stage Equilibrium Check (Dead Load Only)
| Stage | Description | Live Civil NX $\sum F_Z$ (kN) | Hand Calculation (kN) | Diff |
|---|---|---|---|---|
| `CS1` | Erection of 3 Main Girders + End Cross Girders + Intermediate Bracings (`SW_STEEL`) | **262.21** | 262.22 | 0.00% |
| `CS2` | Pouring of 220 mm Wet Concrete Slab (`WET_CONC`) on Bare Steel (`CS1 + 1159.40 kN`) | **1,421.61** | 1,421.62 | 0.00% |
| `CS3` | Slab Hardening (`CSCS` Part 2 `M35_DECK_NODEN` @ Age 14d) + Transverse Deck Strips | **1,421.61** | 1,421.62 | **0.00% (Zero double-count)** |
| `CS4` | Wearing Coat (`265.98 kN`) + Crash Barriers (`396.80 kN`) on Composite Section | **2,084.39** | 2,084.40 | **0.00%** |

### B. Governing Member Forces, Live Deflection & Dynamics
- **Max ULS Bending Moment ($M_y$, `BEAMFORCE`):** **6,326.35 kNm** (`ULS_70R(max)`)
- **Max ULS Shear Force ($F_z$, `BEAMFORCE`):** **1,171.95 kN** (`ULS_70R(max)`)
- **Midspan CS4 Dead Load Deflection:** **16.74 mm**
- **Max Live Load Deflection (`MV_1L_70R` at Node `309`):** **16.55 mm** $\le$ IRC:24 Limit $L_{\text{eff}}/600 = \mathbf{41.33\text{ mm}}$ (**PASS — 40% of limit**)
- **Fundamental Natural Periods & Modal Participation (`EIGENVALUEMODE`):**
  - Mode 1 (Vertical Flexure, 74.87% $Z$ mass): $f_1 = 4.4615\text{ Hz}$, **$T_1 = 0.2241\text{ s}$**
  - Mode 2 (Torsion, 77.52% $R_X$ mass): $f_2 = 6.3689\text{ Hz}$, $T_2 = 0.1570\text{ s}$
  - Mode 3 (Transverse Sway, 89.25% $Y$ mass): $f_3 = 10.8426\text{ Hz}$, $T_3 = 0.0922\text{ s}$
  - Mode 4 (Longitudinal Sway, 42.47% $X$ mass): $f_4 = 14.3407\text{ Hz}$, $T_4 = 0.0697\text{ s}$
  - **12-Mode Cumulative Mass Participation:** **$97.53\%$ (X)**, **$98.59\%$ (Y)**, $87.12\%$ (Z) — satisfies IRC:SP:114 ($>90\%$).
- **Zone V Response Spectrum Base Shears (`RS_EQX`, `RS_EQY`):**
  - Longitudinal (`RS_EQX`): A1 Free/Guided = **0.094 kN** (~0% as designed), A2 Fixed = **154.558 kN** (~100% taken by fixed bearings)
  - Transverse (`RS_EQY`): A1 Guided G2 = **138.518 kN**, A2 Fixed = **141.112 kN** (~50/50 split)

### C. Composite Section Stresses (`COMPSECTBEAMSTRESS`, `bCALC_CSP=True`)
| Stage / Load Case | Part 1 Steel Comp / Tens (MPa) | Part 2 Concrete Slab Comp / Tens (MPa) | Code Status |
|---|---|---|---|
| `CS2` (Wet Concrete on Bare Steel) | **-80.81 / +80.78 MPa** | **0.00 / 0.00 MPa** | Expected unshored bare-steel carry |
| `CS4` (Long-Term Summation DL+SIDL) | **-8.72 / +79.06 MPa** | **-3.14 / +0.02 MPa** | Safe locked-in stage state |
| `ULS_70R` / `CSG_ULS_70R` (Strength) | **-32.21 / +232.58 MPa** | **-10.37 / +0.55 MPa** | Steel $232.58 < 318\text{ MPa}$ (**D/C = 0.73**); M35 Conc $-10.37 < -15.75\text{ MPa}$ (**D/C = 0.66**) |
| `SLS_70R` (Serviceability Rare) | **-21.58 / +162.95 MPa** | **-7.22 / +0.37 MPa** | M35 Conc $-7.22 < -16.8\text{ MPa}$; uncracked |

---

## 3. Output Artifacts Verified

1. `pilot_26m_baramullah/run_baramullah_26m_live.py` (`54,703` B)
2. `pilot_26m_baramullah/Baramullah_26m_Steel_Composite.mcb` (`338,995` B)
3. `pilot_26m_baramullah/Baramullah_26m_Steel_Composite.mct` (`86,717` B)
4. `pilot_26m_baramullah/pilot_26m_verification_report.json` (`30,439,299` B)
5. `pilot_26m_baramullah/01_model_3d_iso.jpg` (`321,194` B — visually verified: cross girders tucked flush underneath slab)
6. `pilot_26m_baramullah/02_bmd_uls.jpg` (`239,501` B — visually verified: smooth `My` BMD max `6326.35 kNm`)
7. `pilot_26m_baramullah/03_disp_live.jpg` (`457,346` B — visually verified: `MV_1L_70R` `DZ` max `-16.55 mm` at Node `309`)
