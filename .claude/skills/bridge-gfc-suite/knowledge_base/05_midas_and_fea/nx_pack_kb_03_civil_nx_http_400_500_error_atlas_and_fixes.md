# KB-03: MIDAS Civil NX Open REST API HTTP 400/500 Error Atlas & Fixes

## 1. Geometry, Mesh & Property Validation Errors (E01–E09)

### E01: HTTP 400 on `/db/NODE` or `/db/ELEM` — Non-String Top-Level Keys or Zero IDs
- **Root Cause**: JSON dictionary keys under `"Assign"` must be positive integer strings (`"1"`, `"2"`). ID `"0"` or negative IDs fail validation.
- **Fix**: Always cast `str(int(id))` with `id >= 1` and sort keys ascending.

### E02: HTTP 400 on `/db/ELNK` — Zero-Length Elastic Link
- **Root Cause**: `NODE: [i, j]` point to identical `(X, Y, Z)` coordinates, causing undefined local x-axis vector and singular stiffness matrix.
- **Fix**: Offset bearing top and bottom nodes vertically by actual bearing + pedestal thickness (`dz = 0.10 to 0.25 m`).

### E03: HTTP 400 on `/db/ELNK` — Wrong Local Axis for Bearing Stiffness
- **Root Cause**: Putting vertical stiffness `Kv` in `SDR[2]` (SDz) instead of `SDR[0]` (SDx). For a vertical ELNK (`i` -> `j` along +Z), local x is vertical!
- **Fix**: Put `Kv` in `SDR[0]`, `Kh_long` in `SDR[1]`, `Kh_trans` in `SDR[2]`. Verify orientation via `/view/DISPLAY` local axes.

### E04: HTTP 400 on `/db/SECT` — Composite `SLAB` or `SHAPE` Case Mismatch
- **Root Cause**: Passing `SHAPE: "TUB"` instead of `"Tub"`, or omitting `SECT_AFTER.SLAB = [Bc, tc, Hh]`.
- **Fix**: Use exact official shape strings: `"CI"`, `"CT"`, `"I"`, `"B"`, `"Tub"`, `"GI"`, `"GB"`, `"GT"`.

### E05: HTTP 400 on `/db/ELEM` — Cable Element Rejected (`TYPE: "CABL"`)
- **Root Cause**: Civil NX REST API does not accept `"CABL"` as `TYPE`.
- **Fix**: Use `"TYPE": "TENSTR"`, `"STYPE": 3`, `"CABLE": 1` (Pretension) with `"TENS": force_kN`.

### E06: HTTP 404 on `/db/TMLK`, `/db/SSPR`, `/db/BGTMP`, `/db/PRET`, `/db/ULFT`
- **Root Cause**: Wrong endpoint acronyms copied from legacy docs or MCT guesses.
- **Fix**: Replace with `/db/TMAT`, `/db/SSPS`, `/db/BTMP`/`/db/GTMP`, `/db/PTNS`, `/db/ULFC`.

### E07: HTTP 400 on `/db/MATL` — Indian DB Material Not Found
- **Root Cause**: Standard DB string mismatch (e.g., `"M45"` vs `"M40"` in older DB tables) or missing `STANDARD` key.
- **Fix**: Use `"TYPE": "CONC"` / `"STEEL"` with `"STANDARD": "INDIA(RC)"` / `"INDIA(S)"` and implement automatic fallback to `"STANDARD": "USER"` with exact `ELAST`, `POISN`, `THERMAL`, `DEN` per IRC:112 Table 6.5 / IRC:24.

### E08: HTTP 400 on `/db/FRLS` — Invalid `FLAG_I` Length
- **Root Cause**: Passing 6-character release string `"000011"` instead of 7-character string (7th char is warping `Mb`).
- **Fix**: Always send 7-char string `"0000110"` and 7-element `VALUE_I`/`VALUE_J` arrays.

### E09: HTTP 400 on `/db/GRUP` / `/db/BNGR` / `/db/LDGR` — Duplicate Group Names
- **Root Cause**: Sending two different IDs with the same `"NAME"` string.
- **Fix**: Deduplicate group names in a Python `GroupRegistry` before emitting `PUT`.

## 2. Prestress, Construction Stage & Moving Load Errors (E10–E18)

### E10: HTTP 400 on `/db/TDNA` — Discontinuous Element List
- **Root Cause**: `ELEM` array in `/db/TDNA` has gaps or reversed order relative to `INS_ELEM` and `AXIS_IJ`.
- **Fix**: Order `ELEM` continuously from start node to end node along the girder; set `INS_ELEM = ELEM[0]`, `INS_PT = "END-I"`.

### E11: HTTP 400 on `/db/TDMT` — `STR` Entered in MPa Instead of kN/m²
- **Root Cause**: Entering `STR: 50` instead of `50000` when `/db/UNIT` is `KN, M`.
- **Fix**: Always multiply MPa by `1000.0` (e.g., M50 = `50000`).

### E12: HTTP 400 on `/db/CSCS` — Stage Name Mismatch
- **Root Cause**: `ASTAGE` or `vPARTINFO[].CSTAGE` does not exactly match a stage `"NAME"` previously created in `/db/STAG`.
- **Fix**: Always push `/db/STAG` before `/db/CSCS` and reference exact stage name strings.

### E13: HTTP 400 on `/db/LLANid` — Unordered Elements or Missing `GROUP_NAME`
- **Root Cause**: `LOAD_DIST: "CROSS"` without a valid `GROUP_NAME` containing transverse cross-beam elements.
- **Fix**: Create `GRP_CROSS_BEAMS` in `/db/GRUP` first, or use `LOAD_DIST: "LANE"` for single-spine models.

### E14: HTTP 400 on `/db/MVHL` — Missing `MVLD_CODE: 7`
- **Root Cause**: Calling `/db/MVHL` before setting `/db/MVCD` to `{"CODE": "INDIA"}` or omitting `MVLD_CODE: 7`.
- **Fix**: Always `PUT /db/MVCD` (`INDIA`) first, then include `"MVLD_CODE": 7` in every India vehicle.

### E15: HTTP 400 on `/db/SPFC` — `iSEISZONE: 4` Missing `USERDEFSEISZONE`
- **Root Cause**: Selecting User-Defined zone (`4`) in `IRC:SP:114-2018` without providing `VAL.USERDEFSEISZONE`.
- **Fix**: Use `iSEISZONE: 0/1/2/3` for Zones II/III/IV/V, or explicitly supply `USERDEFSEISZONE`.

### E16: HTTP 400 on `/db/SPLC` — `aFUNCNAME` Spectrum Not Found
- **Root Cause**: Function name in `aFUNCNAME` does not match `NAME` in `/db/SPFC`.
- **Fix**: Pass exact `SPFC.NAME` string inside array `["IRC_SP114_Z4_S2"]`.

### E17: HTTP 400 on `/db/LCOM-GEN` — Invalid `ANAL` Code or Missing Load Case
- **Root Cause**: Referencing a load case not yet created in `/db/STLD`, `/db/MVLDid`, or `/db/SPLC`, or passing `"STATIC"` instead of `"ST"`.
- **Fix**: Use exact `ANAL` enums: `"ST"`, `"CS"`, `"MV"`, `"SM"`, `"RS"`, `"TH"`, `"CB"`.

### E18: HTTP 500 on `/doc/ANAL` — Singular Matrix / Rigid Body Mechanism
- **Root Cause**: Unrestrained torsion (`Rx`) on spine girder, missing rotational restraint on single-line bearings, or compression-only springs with no lateral restraint.
- **Fix**: Ensure at least one pier/abutment has `Dx, Dy, Dz, Rx` restrained (or twin bearings spaced transversely >= 1.5 m), and add weak stabilizing springs (`1.0 kN/m`) only if needed during nonlinear startup.

## 3. Post-Processing & Extraction Pitfalls (E19–E26)

### E19: Empty `DATA: []` from `/post/TABLE` — Missing Load Case Suffix
- **Root Cause**: Requesting `"DL"` instead of `"DL(ST)"`, or `"ULS_1(CB)"` when `bCB=true` (envelope combo requires `(CB:max)` / `(CB:min)`).
- **Fix**: Query `GET /db/LCOM-GEN` to read `bCB` boolean; append `(CB:max)`/`(CB:min)` whenever `bCB` is `true`.

### E20: Empty `DATA: []` from Construction Stage `/post/TABLE`
- **Root Cause**: `OPT_CS` defaulted to `false` (Post-CS state) while querying `"Summation(CS)"`.
- **Fix**: Explicitly pass `"OPT_CS": true` and `"STAGE_STEP": ["CS5:001(last)"]`.

### E21: Wrong Bearing Reactions on Skewed Bridge
- **Root Cause**: Extracting `TABLE_TYPE: "REACTIONG"` (Global) instead of `"REACTIONL"` (Local) after assigning `/db/SKEW`.
- **Fix**: Always use `REACTIONL` whenever `skew_deg > 0`.

### E22: Missing `ADDITIONAL` Block on Tendon Loss Tables
- **Root Cause**: Calling Tendon Loss `/post/TABLE` without `"ADDITIONAL": {"SET_TENDON_PARAMS": {"TENDON_GROUP": "...", "STAGE": "..."}}`.
- **Fix**: Always populate `ADDITIONAL.SET_TENDON_PARAMS` for tendon loss/arrangement tables.

### E23: HTTP 500 Timeout on Large Grillage Moving Load Analysis
- **Root Cause**: Excessive `Influence Generating Point No.` or too many successive vehicles in `/db/MVCTid` on a fine mesh.
- **Fix**: Keep longitudinal beam element length 1.5–3.0 m, set `Max Successive Vehicles = 2` for IRC Class A, and filter reaction/force output to `GRP_SUPERSTRUCTURE` and `GRP_SUPPORTS`.

### E24: Nonlinear Convergence Failure in `STCT` / `NLCT`
- **Root Cause**: Tension-only/compression-only soil springs (`NSPR TYPE='COMP'`) combined with single load step (`iLSTEP=1`).
- **Fix**: Use `iLSTEP=5..10`, `iMAXITER=30`, `CF=true`, `BSSTEP=5`, `ADSTEP=3`, `bDISP=true`, `DV=0.005`.

### E25: Equilibrium Check Failure (`sum(FZ) != Total Gravity Load`)
- **Root Cause**: Double-counting wet deck slab weight (both in `/db/CSCS` Part 2 self-weight AND in manual `/db/BMLD` without deactivating wet-slab load when Part 2 activates).
- **Fix**: Verify `SUB_TABLES[0].SUMMATIONOFREACTIONFORCESPRINTOUT` for `DL(ST)` matches analytical dead weight within `±0.5%`.

### E26: `/view/CAPTURE` Blank Image
- **Root Cause**: Calling `/view/CAPTURE` before `/doc/ANAL` or without setting `/view/ANGLE` and `/view/ACTIVE`.
- **Fix**: Sequence `PUT /view/ANGLE` -> `PUT /view/ACTIVE` -> `POST /view/CAPTURE` with valid absolute Windows output path.
