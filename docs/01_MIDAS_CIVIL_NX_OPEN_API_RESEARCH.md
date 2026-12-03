# MIDAS Civil NX Open REST API & Official Python SDK Research

**Research Date:** `2026-11-23`  
**Verified Against Primary Sources:**
- Official MIDAS Support Zendesk Help Center (`https://support.midasuser.com`, API Manual section `30087500371097` — `651` articles, plus FAQ section `36642352016665` & KB articles)
- Official MIDAS GitHub Python Library (`https://github.com/MIDASIT-Co-Ltd/midas-civil-python`, `main` branch, updated `2026-11-10`, PyPI package `midas-civil`)

> **Important Scope Note:** Exact endpoint URIs, JSON wrappers, enum strings, and code tables documented below come directly from the official MIDAS API Manual articles and official `midas-civil` SDK source modules inspected on `2026-11-23`. Anything not yet tested against our live Civil NX v9751 instance is marked as *Pending Live Verification*.

---

## 1. Architecture, Authentication & Connection Setup

MIDAS Civil NX uses a **cloud-hybrid REST + WebSocket relay** bridging external Python/Web clients to the live Civil NX desktop session running on Windows (Zendesk Articles `30130748041369`, `38951694510105`, `32835654744345`):

1. **In Civil NX Desktop GUI:** Go to `[Apps] > [API] > API Settings` (or `Midas Settings`), click **Connect**, wait until Status = `Connected`, and copy **Base URL** + **MAPI-Key** (note: `MAPI-Key` stays in memory/settings file only — **never hardcode, log, or commit**).
2. **India Server Base URL (Verified in `midas_civil/_mapi.py`):**
   - **India:** `https://moa-engineers-in.midasit.com:443/civil`
   - Other regional relays in `MAPI_BASEURL.autoURL()`: Korea (`moa-engineers-kr.midasit.com`), Europe (`moa-engineers-gb.midasit.com`), USA (`moa-engineers-us.midasit.com`), Global (`moa-engineers.midasit.com`).
3. **HTTP Request Headers:**
   ```http
   Content-Type: application/json
   MAPI-Key: <user-runtime-mapi-key>
   ```
4. **Connection Health Check Endpoints:**
   - `GET /config/ver` — used by `MAPI_BASEURL.autoURL()` in `_mapi.py` (`200 OK` confirms valid server + key).
   - `GET /ope/PROJECTSTATUS` — returns entity counts & last IDs (`HEAD: ["Name","Count","LastNo."]`, `DATA: [...]` for `Node`, `Element`, `Material`, `Section`, `Support`, `BoundaryGroup`, `LoadGroup`, etc.) (Article `35994678976281`).
5. **Windows Registry Shortcut (Official SDK):** `midas_civil/_mapi.py` (`MAPI_BASEURL.setURLfromRegistry()` & `MAPI_KEY.get_key()`) can also read active connection parameters from `HKCU\Software\MIDAS\CVLwNX_<COUNTRY>\CONNECTION` (`URI`, `PORT`, `Key`) — in our app, use strictly in-memory / encrypted or user-provided runtime config and never echo/log `Key`.

---

## 2. Document, Solver, MCT/JSON I/O & Viewport Capture Endpoints

All `/doc/*` and `/view/*` endpoints use **`POST`** with body `{ "Argument": ... }` (empty `{}` or omitted when no args needed):

| Endpoint | Purpose | Request Body Example | Source |
|---|---|---|---|
| `/doc/new` (or `/doc/NEW`) | New blank model | `{}` | `_mapi.py` / `35994078198681` |
| `/doc/open` | Open `.mcb` file | `{"Argument": "C:\\path\\model.mcb"}` | `_mapi.py` |
| `/doc/save` | Save active model | `{}` | `_mapi.py` |
| `/doc/saveas` | Save as `.mcb` | `{"Argument": "C:\\path\\out.mcb"}` | `_mapi.py` |
| `/doc/stagas` | Save current stage as model | `{"Argument": ...}` | `_mapi.py` / `50707525717401` |
| `/doc/import` / `/doc/export` | Import / export JSON model | `{"Argument": "C:\\path\\model.json"}` | `_mapi.py` |
| `/doc/importmxt` (`doc/IMPORTMXT`) | Import `.mct`/`.mgt` file | `{"Argument": "C:\\MIDAS\\FSM.mct"}` | `_mapi.py` / `35994365225113` |
| `/doc/exportmxt` (`doc/EXPORTMXT`) | Export `.mct`/`.mgt` file | `{"Argument": "C:\\MIDAS\\FSM.mct"}` | `_mapi.py` / `35994462805017` |
| `/doc/anal` (`doc/ANAL`) | **Run FEM Solver** | `{}` (or `{"Argument": {"TYPE": "Pushover"}}`) | `_mapi.py` / `35685160815897` |
| `/view/CAPTURE` | **High-Res 3D / Contour Capture** | See Section 5 below | Article `35996023805337` |

*(Note: Official Zendesk articles display uppercase suffixes like `doc/IMPORTMXT`, while `midas_civil/_mapi.py` maps lowercase `/doc/importmxt` and `MVCD`/`LLAN`/`MVLDid` are mixed-case in SDK helpers. Test exact route casing once connected to live Civil NX v9751.)*

---

## 3. Core Database (`/db/*`) Workflow & IRC Bridge Schemas

All `/db/*` endpoints support `GET`, `POST`, `PUT`, `DELETE` (except `UNIT` / `STYP`, typically `GET` + `PUT`).  
**Wrapper rule:** Every `POST` / `PUT` body wraps items under `"Assign"` keyed by integer-string IDs: `{ "Assign": { "1": { ... }, "2": { ... } } }`.

### 3.1 Mandatory Creation Order (Avoid Orphan/Dependency Errors)
Verified across `Tut6 PSCI Composite bridge.py` and MIDAS `M-Connector` FAQ (`53570272355481`):
1. `UNIT` → `STYP` → `MATL` (+ `TDMT` / `TDME` / `TMAT` if time-dependent)
2. `SECT` (+ Tapered `SECT` if needed) & `THIK` (for plate elements)
3. `NODE` → `ELEM`
4. `GRUP` (Structure Groups), `BNGR` (Boundary Groups), `LDGR` (Load Groups), `TDGR` (Tendon Groups)
5. Supports & Links: `CONS`, `NSPR` / `SSPS`, `ELNK` (bearings), `RIGD` (eccentricity rigid links), `FRLS`, `OFFS`
6. Static Loads: `STLD`, `BODF` (self-weight), `BMLD`, `PRES`, `EPST` / `EPSE` (earth pressure)
7. Prestress (if PSC): `TDNT` → `TDNA` → `TDPL`
8. Moving Loads (India): `MVCD` → `LLANid` → `MVHL` → `MVLDid` (+ optional `MVCTid`)
9. Seismic (India): `EIGV` / masses `LTOM` → `SPFC` → `SPLC`
10. Construction Stages: `STAG` → `CSCS` (Composite Section for C.S.)
11. Design Codes & Combinations: `LCOM-GEN` / `LCOM-STLCOMP` / `LCOM-STEEL` / `LCOM-CONC`, `DSTL`, `DCON`
12. Solve & Verify: `POST /doc/ANAL` → `POST /post/TABLE` + `POST /post/STEELCODECHECK` + `POST /view/CAPTURE`.

### 3.2 Units, Materials & IRC Time-Dependent Concrete (`Tut6`)
Using `midas-civil` SDK (`Model.units`, `Material`, `CreepShrinkage`, `CompStrength`, `TDMatLink`):
```python
Model.units("KN", "M")
Material.CONC("M50", "IRC(RC)", "M50")   # Concrete DB = "IRC(RC)"
Material.CONC("M40", "IRC(RC)", "M40")
Material.CONC("M35", "IRC(RC)", "M35")
# Steel: IS:2062 E350 / structural steel via Material.STEEL(...) or Material.STEEL.User(...)
# IRC:112-2020 Time-Dependent Creep/Shrinkage & Compressive Strength:
CreepShrinkage.IRC("M50", code_year=2020, fck=50000, notional_size=1, relative_humidity=70, age_shrinkage=3, type_cement="NR", id=1)
CompStrength.IRC("M50", code_year=2020, fck_delta=60000, cement_type=2)
TDMatLink(1, "M50", "M50")
```

### 3.3 Composite Sections (`/db/sect`) — Steel I, Steel Tub & PSC I
From verified source `midas_civil/_section/_compositeSS_Steel.py`:

#### A. Composite Steel I-Girder (`SECTTYPE="COMPOSITE"`, `SHAPE="I"`)
- `vSIZE` array order (6 numbers, exact): **`[Hw, tw, B1, tf1, B2, tf2]`**
  - `Hw` = web depth, `tw` = web thickness
  - `B1`, `tf1` = **top** steel flange width & thickness (verify bottom vs top convention in live GUI on first run; in SDK class params: `Hw, B1, tf1, tw, B2, tf2` maps to `vSIZE=[Hw, tw, B1, tf1, B2, tf2]`)
- `SECT_AFTER.SLAB` array (3 numbers, exact): **`[Bc, tc, Hh]`**
  - `Bc` = effective deck slab width (girder tributary width), `tc` = deck slab thickness, `Hh` = haunch height above top flange
```json
{
  "Assign": {
    "1": {
      "SECTTYPE": "COMPOSITE",
      "SECT_NAME": "Comp_Steel_I_26m",
      "SECT_BEFORE": {
        "SHAPE": "I",
        "SECT_I": { "vSIZE": [1.668, 0.016, 0.400, 0.016, 0.400, 0.016] },
        "MATL_ELAST": 6.27,
        "MATL_DENS": 3.14,
        "MATL_POIS_S": 0.3,
        "MATL_POIS_C": 0.2,
        "MATL_THERMAL": 1.0,
        "USE_MULTI_ELAST": false,
        "LONGTERM_ESEC": 0,
        "SHRINK_ESEC": 0,
        "OFFSET_PT": "CT",
        "USE_SHEAR_DEFORM": true,
        "USE_WARPING_EFFECT": false
      },
      "SECT_AFTER": {
        "SLAB": [2.800, 0.220, 0.0]
      }
    }
  }
}
```
*(Note: Exact `MATL_ELAST` ratio `Es/Ec`, `MATL_DENS` `Ds/Dc`, `Offset` keys will be confirmed by `GET /db/sect` after our first live creation.)*

#### B. Composite Steel Box / Tub (`SECTTYPE="COMPOSITE"`, `SHAPE="Tub"`)
- `vSIZE` array (10 numbers, exact): `[Hw, tw, B1, Bf1, tf1, B2, Bf2, tf2, Bf3, tfp]`
- `SECT_AFTER.SLAB`: `[Bc, tc, Hh]`

#### C. Composite PSC I-Girder & Tapered Sections (`Section.Composite.PSCI`, `Section.Tapered.bySHAPE`)
- Verified in `Tut6 PSCI Composite bridge.py`:
  `Section.Composite.PSCI(Name=..., Symm=True, Bc=..., tc=..., Hh=..., HL1..HL5=..., BL1, BL2, BL4=..., EgdEsb=..., ...)`
- Tapered end-to-mid transitions supported natively via `Section.Tapered.bySHAPE(name, sect_i, sect_j, ...)`.
- Diaphragms & Dummy Transverse Cross-Beams: `Section.DBUSER("Diaphragm", "SB", [H, B], Offset=Offset("CT", VOffOpt=1, VOffset=-tc, UsrOffOpt=1))`.

### 3.4 Construction Stages (`/db/stag`) & Composite Section for C.S. (`/db/cscs`)
Verified from Zendesk `35987625234201`, `44190959049753`, `midas_civil/_construction.py`, and `Tut6`:
```json
{
  "Assign": {
    "1": {
      "SEC": 1,
      "ASTAGE": "CS1",
      "TYPE": "NORMAL",
      "bTAP": false,
      "vPARTINFO": [
        { "PART": 1, "MTYPE": "ELEM", "MAT": "", "CSTAGE": "CS1", "AGE": 0, "PARTINFO_H": 0, "AREA": 1, "ASY": 1, "ASZ": 1, "IXX": 1, "IYY": 1, "IZZ": 1, "WAREA": 1, "IW": 1 },
        { "PART": 2, "MTYPE": "MATL", "MAT": "2", "CSTAGE": "CS3", "AGE": 14, "PARTINFO_H": 0.22, "AREA": 1, "ASY": 1, "ASZ": 1, "IXX": 1, "IYY": 1, "IZZ": 1, "WAREA": 1, "IW": 1 }
      ]
    }
  }
}
```
- **Standard Unpropped Steel Composite 4-Stage Sequence:**
  1. `CS1` (Steel Erection): Activate Girders + Diaphragms/Cross-Frames + Supports/Rigid-Links/Elastic-Links + Self Weight (only `Part 1` steel active).
  2. `CS2` (Deck Casting): Activate `Wet Concrete` deck slab beam/UDL load (`Part 1` steel carries full wet slab weight!).
  3. `CS3` (Deck Composite Activation): Deactivate `Wet Concrete` (`l_type="D"`), activate hardened `Part 2` concrete slab in `CSCS` (`CSTAGE="CS3"`), activate Dummy Transverse Deck Beams.
  4. `CS4` (Finishing & Long-Term): Activate `SIDL` (Crash Barrier, Wearing Coat, Footpath/Railing) on full composite section, long duration (e.g., `1000+` days) for creep/shrinkage redistribution.
- **MCT Batch Shortcut (Article `44190959049753`):** Define 1 section's `CSCS`, inspect `*CPOSECT4CS` in MCT / API, replicate across multiple tapered sections, and verify notional size `PARTINFO_H` / `LONGTERM_ESEC`.

### 3.5 IRC Moving Loads — India (`/db/mvcd`, `/db/llanid`, `/db/mvhl`, `/db/mvldid`, `/db/mvctid`)
Verified directly from Zendesk `35955251576089`, `35958578983065`, `35961164029593`, `midas_civil/_movingload.py`, and `Tut6`:
1. **Set Code:** `PUT /db/MVCD` → `{"Assign": {"1": {"CODE": "INDIA"}}}`
2. **Traffic Line Lanes (`/db/LLANid`):** `MovingLoad.LineLane.India(Lane_name, Ecc, Wheel_space, elem_list, IF=0, Span=L, Group_Name="Cross Beams", Moving_Direction="BOTH", Skew_start=0, Skew_end=0)`
   - Notice `SCHEMA` fields inside `LLANID`: `COMMON` (`LL_NAME`, `LOAD_DIST`, `GROUP_NAME`, `SKEW_START`, `SKEW_END`, `MOVING`, `WHEEL_SPACE`, `WIDTH`, `OPT_AUTO_LANE`, `ALLOW_WIDTH`) + `LANE_ITEMS` (`[{ELEM, ECC, ...}]`).
3. **Standard IRC Vehicles (`/db/MVHL`, `MVLD_CODE: 7`):**
   - `STANDARD_CODE`: `"IRC"` or `"IRS"`
   - Valid Indian vehicle types (`_in_veh_type`): `"Class A"`, `"Class B"`, `"Class 70R"`, `"Class 40R"`, `"Class AA"`, `"Footway"`, `"BG-1676"`, `"MG-1000"`, `"NG-762"`, `"HML"`, `"FTB"`, `"Fatigue"`.
4. **India Moving Load Cases (`/db/MVLDid`):**
   - Schema fields (`35961164029593`): `LCNAME`, `DESC`, `OPT_AUTO_LL`, `SCALE_FACTOR`, `NUM_LOADED_LANES`, `OPT_LC_FOR_PERMIT_LOAD`, `SUB_LOAD_ITEMS` (`[{VEHICLE_CLASS_1, VEHICLE_CLASS_2, FOOTWAY, SCALE_FACTOR, MIN_NUM_LOADED_LANES, MAX_NUM_LOADED_LANES, CARRIAGE_WAY_WIDTH, SELECTED_LANES, SELECTED_FOOTWAY_LANES}]`).
   - SDK (`Tut6`) checks both multi-lane `Class A` combinations and `Class 70R` cases per IRC:6 carriageway combinations.

### 3.6 Indian Seismic Spectrum (`/db/spfc`, `/db/splc`) & Design Codes (`/db/dstl`, `/db/dcon`, `/db/lcom-stlcomp`)
- **Indian Seismic Codes Verified in `_responseSpectrum.py`:**
  - `'IRC:SP114(2018)'`, `'IS1893(2016)'`, `'IS1893(2002)'`
  - Zones: `'II'`, `'III'`, `'IV'`, `'V'` (Baramullah Zone V uses `'V'`)
  - Soil types: `'Hard'`, `'Medium'`, `'Soft'`
  - Modal Combination: `'CQC'`, `'SRSS'`, `'ABS'`, `'Linear'`; Damping default `0.05` (or `0.02` for bare steel / composite checks per IRC:SP:114).
- **Steel Design Codes (`/db/DSTL`, Article `52149417728665`):**
  - Verified exact enums: **`"IRC:24-2010"`**, **`"IS:800-2007"`**, `"IS:800-1984"`, `"IRS SBC"`, plus Eurocode/AASHTO.
- **Concrete Design Codes (`/db/DCON`, Article `35993633394969`):**
  - Verified exact enums: **`"IRC:112-2020"`**, `"IRC:112-2011"`, `"IRC:21-2000"`, **`"IS456:2000"`**.
- **Composite Steel Girder Load Combinations:** `/db/LCOM-STLCOMP` (`ACTIVE`: `"STRENGTH"` / `"SERVICE"`, `vCOMB`: `[{"ANAL": "CS"|"ST"|"MV"|"RS", "LCNAME": ..., "FACTOR": ...}]`) (Article `35991080923033`).

---

## 4. Result Extraction (`POST /post/TABLE`), Code Check & Critical Composite Rule

### 4.1 `POST /post/TABLE` (147 Post-Process Tables, Article `45171987915929`)
```json
{
  "TABLE": {
    "Argument": {
      "TABLE_NAME": "CompStress",
      "TABLE_TYPE": "COMPSECTBEAMSTRESS",
      "UNIT": { "FORCE": "KN", "DIST": "M", "HEAT": "J", "TEMP": "C" },
      "STYLES": { "FORMAT": "Fixed", "PLACE": 4 },
      "COMPONENTS": ["..."],
      "NODE_ELEMS": { "KEYS": [1, 2, 3], "TO": "", "STRUCTURE_GROUP_NAME": "" },
      "LOAD_CASE_NAMES": ["Dead(CS)", "SIDL(CS)", "MV_Case1(MV)"],
      "OPT_CS": true,
      "STAGE_STEP": ["CS4:001(last)"]
    }
  }
}
```
Verified `TABLE_TYPE` strings from Zendesk Manual & `_result_table.py`:
- **Composite Section C.S. (Article `36018521410457`):**
  - `"COMPSECTBEAMFORCE"` — Forces & Moments in composite section
  - `"COMPSECTBEAMSTRESS"` — Normal & Shear Stresses in composite section
- **General Frame / Bearings / Global Outputs:**
  - `"BEAMFORCE"`, `"BEAMFORCEVBM"`, `"BEAMSTRESS"`
  - `"REACTIONG"`, `"REACTIONL"`
  - `"DISPLACEMENTG"`, `"DISPLACEMENTL"`
  - `"EIGENVALUEANALYSIS"`, `"MODALPARTICIPATIONMASSESPRINTOUT(1)"`
  - Elastic Link / General Link / Plate / Tendon result tables (`36017416195737`, `36012451576985`, `36018150905881`).

### 4.2 **MANDATORY Composite Section Post-Processing Rule (Article `26898977216921`)**
- Official MIDAS Engineering Rule for Composite Sections:
  - Forces of `Part 1` and `Part 2` are strain-compatibility fractions and do **NOT** sum simply to bending moments for design; therefore:
  - **ALWAYS read Force / Moment checks from `Total`**.
  - **ALWAYS read Stress checks from individual parts: `Part 1` (Steel Girder) and `Part 2` (Concrete Slab)**.
- Never mix up `Part 1 / Part 2 / Total` in Stage 2 AI feedback evaluators!

### 4.3 `POST /post/STEELCODECHECK` (Article `44662732910233`)
- Body: `{"Argument": {}}`
- Returns `vSECT` & `vELEM` arrays containing:
  - `RAT`: Combined Strength Utilization Ratio (`<= 1.0` PASS)
  - `SLN`: Slenderness Check
  - `DEF` vs `DEFA`: Actual vs Allowable Deflection

### 4.4 Design API Scope Reality Check
- Detailed `DESIGN/.../TABLE` and `DESIGN/.../CODE-ANAL` endpoints in the current Civil NX Open API manual primarily expose `KDS-41-20-2022` / `KDS-41-30-2022` / `AASHTO-LRFD24` / `AIK-SRC2K`.
- **`/db/DSTL` (`"IRC:24-2010"`, `"IS:800-2007"`) and `/db/DCON` (`"IRC:112-2020"`)** configure Indian codes directly in the model, and **`POST /post/STEELCODECHECK`** works directly; however, **for full IRC:22 (Plastic Moment, Ø22/ISMC shear connectors, Fatigue) + IRC:83 POT-PTFE bearing checks**, Stage 2 combines:
  1. Exact **Civil NX FEM forces, composite `Part 1`/`Part 2` stresses, deflections, reactions, eigenvalues** from `POST /post/TABLE` + `/post/STEELCODECHECK`, AND
  2. Deterministic **IRC:22 / IRC:24 / IRC:112 / IRC:83** evaluator in Python (verified against `Design Line Smart Bridge.html` and our Baramullah spreadsheets), plus
  3. Exporting the configured `.mcb` file so Civil NX GUI Composite Bridge Design / PSC Design reports can also be run/inspected interactively.

---

## 5. Visual Feedback Loop via `POST /view/CAPTURE` (Article `35996023805337`)

AI can inspect actual rendered 3D FE geometry and post-processing diagrams directly without screenshots:
```json
{
  "Argument": {
    "SET_MODE": "post",
    "SET_HIDDEN": true,
    "EXPORT_PATH": "C:\\path\\to\\capture_bmd.jpg",
    "WIDTH": 1280,
    "HEIGHT": 720,
    "STAGE_NAME": "CS4",
    "ACTIVE": { "ACTIVE_MODE": "All" },
    "ANGLE": { "HORIZONTAL": 35, "VERTICAL": 25 },
    "DISPLAY": { ... },
    "RESULT_GRAPHIC": { ... }
  }
}
```
Our Stage 2 Desktop UI can display these live Civil NX 3D renders and let Gemini Vision verify support alignment, girder spacing, deformed shape, and BMD/stress contours before finishing.
