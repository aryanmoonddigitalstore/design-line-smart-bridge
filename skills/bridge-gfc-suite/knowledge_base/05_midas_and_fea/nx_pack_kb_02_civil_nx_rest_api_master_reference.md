# KB-02: MIDAS Civil NX v9.7.5+ Open REST API Master Reference

## 1. Mandatory Dependency Order (Zero-Error Build Sequence)

Execute REST calls strictly in this topological order against `{base_url}` (`MAPI-Key` header, units `KN, M, KJ, C`):

1. **Document & Project Setup**: `POST /doc/NEW` -> `PUT /db/UNIT` (`KN, M, KJ, C`) -> `PUT /db/STYP` (3D) -> `PUT /db/PJCF`
2. **Materials & Time-Dependent Links**: `PUT /db/MATL` -> `PUT /db/TDMT` (Creep/Shrinkage, `CODE: "INDIA_IRC_112_2011"`) -> `PUT /db/TDME` (optional) -> `PUT /db/TMAT` (links TDMT to MATL; NOTE: `/db/TMAT`, NOT `/db/TMLK`)
3. **Sections & Thicknesses**: `PUT /db/SECT` (`SB`, `H`, `1CEL`, `COMPOSITE` `CI`/`I`/`B`/`Tub`, `TAPERED`) -> `PUT /db/TSGR` (tapered groups) -> `PUT /db/THIK` (plate thickness)
4. **Geometry & Mesh**: `PUT /db/NODE` (sorted IDs, 1..N) -> `PUT /db/ELEM` (`BEAM`, `TRUSS`, `TENSTR` for cables, `PLATE`) -> `PUT /db/SKEW` (rotated support local axes)
5. **Groups**: `PUT /db/GRUP` (Structure Groups) -> `PUT /db/BNGR` (Boundary Groups) -> `PUT /db/LDGR` (Load Groups) -> `PUT /db/TDGR` (Tendon Groups)
6. **Boundaries, Bearings & Soil Springs**: `PUT /db/CONS` -> `PUT /db/RIGD` -> `PUT /db/ELNK` (non-zero length!) -> `PUT /db/NSPR` (p-y, t-z, q-z below MSL) -> `PUT /db/SSPS` (NOT `/db/SSPR`) -> `PUT /db/FRLS` / `PUT /db/OFFS`
7. **Static, Hydraulic, Wind & Thermal Loads**: `PUT /db/STLD` -> `PUT /db/BODF` (self-weight Z=-1) -> `PUT /db/BMLD` / `PUT /db/CNLD` / `PUT /db/PRES` -> `PUT /db/STMP` -> `PUT /db/GTMP` / `PUT /db/BTMP` (NOT `/db/BGTMP`)
8. **Prestress & Cables**: `PUT /db/TDNT` -> `PUT /db/TDNA` -> `PUT /db/TDPL` (PSC) OR `PUT /db/PTNS` (NOT `/db/PRET`) + `PUT /db/ULFC` (NOT `/db/ULFT`) for cable-stayed/arch hangers
9. **Moving Loads (India)**: `PUT /db/MVCD` (`{"CODE": "INDIA"}`) -> `PUT /db/LLANid` -> `PUT /db/MVHL` (`MVLD_CODE: 7`) -> `PUT /db/MVLDid` -> `PUT /db/MVCTid`
10. **Construction Stages**: `PUT /db/STAG` -> `PUT /db/CSCS` -> `PUT /db/STCT`
11. **Modal & Seismic**: `PUT /db/LTOM` -> `PUT /db/EIGV` -> `PUT /db/SPFC` (`SPEC_CODE: "IRC:SP:114-2018"`) -> `PUT /db/SPLC`
12. **Design Codes & Load Combinations**: `PUT /db/DCON` / `PUT /db/DSTL` -> `PUT /db/LCOM-GEN` / `/db/LCOM-CONC` / `/db/LCOM-STLCOMP`
13. **Solve, Extract & Save**: `POST /doc/ANAL` -> `POST /post/TABLE` -> `POST /view/CAPTURE` -> `POST /doc/SAVEAS` -> `POST /doc/EXPORTMXT`

## 2. Official Endpoint Corrections Caught Against v9.7.5 Manual

| Commonly Guessed (WRONG) | Official Civil NX Endpoint (VERIFIED) | Function |
|---|---|---|
| `/db/TMLK` | `/db/TMAT` | Time-Dependent Material Link |
| `/db/SSPR` | `/db/SSPS` (and `/ope/SSPS`) | Surface Spring Supports |
| `/db/BGTMP` | `/db/BTMP` (nonlinear) & `/db/GTMP` (linear) | Beam Section / Gradient Temperature |
| `/db/PRET` | `/db/PTNS` | Cable / Hanger Pretension Loads |
| `/db/ULFT` | `/db/ULFC` | Unknown Load Factor Constraints |
| `/db/ELEM` `TYPE: "CABL"` | `/db/ELEM` `TYPE: "TENSTR"`, `STYPE: 3` | Cable Element (Pretension/Horiz/Lu) |
| `/db/LCOM-PSC` | `/db/LCOM-CONC` or `/db/LCOM-GEN` | PSC Design Load Combinations |

## 3. POST/TABLE Load Case Suffix Convention (VERIFIED)

Every entry in `LOAD_CASE_NAMES` inside `POST /post/TABLE` MUST append its analysis-type suffix (source: [MIDAS POST/TABLE Guide](https://support.midasuser.com/hc/en-us/articles/45171987915929-Designing-with-Intent-The-Vision-Behind-POST-TABLE)):
- Static: `DL(ST)` | Response Spectrum: `RS_X(RS)` | Construction Stage: `Summation(CS)` (requires `OPT_CS: true`)
- Moving Load: `MV_ALL(MV:max)`, `MV_ALL(MV:min)`, `MV_ALL(MV:all)`
- Load Combos: `LC1(CB)` if `bCB=false`, or `LC1(CB:max)` / `LC1(CB:min)` if `bCB=true` (contains MV/RS/envelope). Concrete combos use `(CBC)`, Composite Steel combos use `(CBSC)`.
