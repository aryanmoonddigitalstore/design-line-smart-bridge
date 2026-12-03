# Architecture Blueprint: Design Line Smart Bridge + MIDAS Civil NX / CIM / Drafter App

**Date:** `2026-11-23`  
**Base File:** `C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html` (`809,216` bytes, `6,479` lines)  
**Target Platform:** Windows 10/11 Desktop Application with Web UI (`FastAPI` + `pywebview`)  
**Phase-1 Pilot:** Option A — **26m Baramullah Steel Composite Plate Girder Bridge (Zone V)**

---

## 1. Anatomy of `Design Line Smart Bridge.html` (Verified Code Inspection)

Inspecting `Design Line Smart Bridge.html` reveals two clean deterministic JavaScript engines embedded in a single self-contained HTML file:

1. **SETU IRC Concept Design Engine (Lines `183–3386`):**
   - **Global State Variables:**
     - `P` (`DEFAULT_P`, line `1239`): Complete bridge configuration (`total`, `spans`, `H`, `river`, `scour`, `type`, `cont`, `lanes`, `foot`, `dAuto`, `Dman`, `soil`, `zone`, `imp`, `pier`, `found`, `fckG`, `fckD`, `fckS`, `tsub`, `tdeck`, `rwType`, `rwLen`, `rwH`, `spanMode`, `typeMode`, `profileMode`, overrides, etc.).
     - `R`: Rate analysis defaults & user rate overrides.
     - `A`: Add-ons (`general`, `cont`, `agency`, `gst`).
     - `res`: Latest result object returned by `analyzeAny(P, R, A)` (`S` superstructure design/checks/reactions/sections, `pier`, `ab`, `checks`, `cost`, `totals`, `E` IRC:6 load envelopes, `notes`).
     - `TABS` (line `2994`): `checks`, `loads`, `found`, `fix`, `summary`, `cost`, `rates`, `compare` (plus `psc` pushed at line `6331`).
   - **Clean Export Hook (`projectJSON()`, line `3136`):**
     Returns `{ app: "Design Line Smart Bridge", version: 1, saved, P, R, A }` cleanly — and we can read `res` simultaneously from `window` in the thin Web-UI adapter without modifying any SETU calculation logic!
   - **HTML Bridge Types Supported (`TYPES` lines `219–227`, `1635–1640`, `2037`):**
     1. `splate` — Composite Steel Plate Girder (`20–70 m`) — `designSteelGirder()`
     2. `sbox` — Composite Steel Box Girder (`40–150 m`) — `designSteelGirder()`
     3. `psci` — PSC I-Girder & Deck Slab (`24–45 m`)
     4. `box` — PSC Box Girder (`35–100 m`)
     5. `tbeam` — RCC T-Beam & Deck Slab (`10–25 m`)
     6. `slab` — RCC Solid Slab (`4–12 m`)
     7. `boxb` — RCC Box Bridge (`2–12 m/cell`) — `analyzeBox()`
     8. `truss` — Steel Truss (`30–150 m`, Warren/Pratt/Howe/K) — `designTruss()`
     9. `cs` — Cable-Stayed (`150–800 m`)
     10. `extra` — Extradosed (`90–250 m`)
     11. `susp` — Suspension (`300–1500 m`)
     12. `arch` — Steel Tied Arch (`80–250 m`)
2. **PSC Detailed & Substructure Engine (`window.PSCE` & `window.PSC_APP`, Lines `3389–6475`):**
   - Multi-span PSC I-girder detailed analysis, prestress losses, IRC:112 section checks, substructure/bearing checks, BBS, XLSX/CSV/DXF/PDF outputs.

---

## 2. Three-Stage Pipeline Architecture (Strictly Enforcing Guideline `G-03`)

```
+--------------------------------------------------------------------------+
| STAGE 1: DETERMINISTIC CONCEPT DESIGN  (ZERO AI — 100% Pure Engineering) |
| - Design Line Smart Bridge.html (SETU + PSCE engines untouched)          |
| - Outputs: P (inputs), res.S (preliminary sizes, nG, D, hw, tw, bf, tf,  |
|   ds, fckG/D/S, reactions), res.pier, res.ab, res.found, res.cost/BOQ    |
+--------------------------------------------------------------------------+
                                    |
                    [User clicks "Send to MIDAS AI"]
                                    v
+--------------------------------------------------------------------------+
| STAGE 2: AI CLOSED-LOOP MIDAS CIVIL NX CONTROLLER (Full Feedback Cycle)  |
| - Connects to live Civil NX (https://moa-engineers-in.midasit.com/civil) |
| - AI Engineer Planner + Deterministic Civil NX Builder (midas-civil API) |
| - Loop (up to N iterations):                                             |
|   1) Push full FE model (/db/* or /doc/IMPORTMXT):                       |
|      Materials (IRC), Sections (COMPOSITE/PSCI/DBUSER), Nodes/Elements,  |
|      Supports/ELNK Bearings/RIGD, Construction Stages (STAG + CSCS),     |
|      IRC Moving Loads (MVCD=INDIA, LLANid, MVHL Class A/70R, MVLDid),    |
|      Seismic (SPFC IRC:SP114(2018) Zone II-V), Combos (LCOM-STLCOMP)     |
|   2) Handle API validation feedback & retry cleanly if schema errs       |
|   3) Execute solver (POST /doc/ANAL)                                     |
|   4) Extract results:                                                    |
|      - /post/TABLE (COMPSECTBEAMFORCE [Total],                           |
|        COMPSECTBEAMSTRESS [Part 1 & Part 2], BEAMFORCE, REACTIONG,       |
|        DISPLACEMENTG, EIGENVALUEANALYSIS)                                |
|      - /post/STEELCODECHECK (RAT, SLN, DEF, DEFA)                        |
|      - /view/CAPTURE (3D + BMD/Stress images for visual AI + UI review)  |
|   5) IRC Verification & Closed-Loop Sizing Adjustments until 100% PASS   |
| - Outputs: Verified .mcb, .mct, IRC Calculation Report, Stage-2 BOQ sync |
+--------------------------------------------------------------------------+
                                    |
                   [Verified & Passing Model Approved]
                                    v
+--------------------------------------------------------------------------+
| STAGE 3: MIDAS CIM (v2101) + MIDAS DRAFTER (v2001) HAND-OFF GENERATOR    |
| - Respects CIM .mct limitation (Article 36382149070233)                  |
| - Generates project pack under Work_Done / named task folder:            |
|   1) 3D Parametric IFC4 (.ifc) for ALL types incl. Steel Composite I     |
|   2) Civil NX .mct (for direct CIM import on Box/PSC Cell/Steel Box)     |
|   3) User-Section & Alignment 2D DXFs (CIMUSERSECTION + CAD ID import)   |
|   4) Excel Parameters / InfoX-BOQ workbook (.xlsx)                       |
|   5) Step-by-step CIM Named View -> Drafter Update View All -> .dwg guide|
+--------------------------------------------------------------------------+
```

---

## 3. Stage 1 → Stage 2 → Stage 3 Bridge-Type Mapping

| HTML `P.type` | Bridge Family | Stage 2 Civil NX Model Strategy | Stage 3 CIM + Drafter Strategy |
|---|---|---|---|
| **`splate`** *(Phase-1 Pilot)* | Steel Composite Plate I-Girder | Multi-girder 3D Grillage (`COMPOSITE` `SHAPE="I"` + Dummy Transverse Deck Beams + End/Int Cross-Frames + `RIGD` + `ELNK` POT-PTFE Bearings) + **4-Stage `CSCS`** + `MVCD=INDIA` (`Class A`, `70R`) + `IRC:SP114(2018)` Seismic + `IRC:24-2010` | **3D `IFC4`** (complete solids w/ stiffeners, splices, ISMC/studs, stoppers, bearings, abutment) + **2D `DXF`** (`CIMUSERSECTION`) + Parameter `.xlsx` for Master CIM Assembly → Drafter `Update View All` `.dwg` |
| **`sbox`** | Steel Composite Box Girder | `COMPOSITE` `SHAPE="Tub"` + `CSCS` + Transverse Diaphragms/Cross-Beams + `MVCD=INDIA` + `IRC:SP114` | Direct `.mct` (`Steel Girder Box` compatible — except Composite wrapper; therefore dual **`.ifc` + Box `.dxf` + Parameter `.xlsx`**) |
| **`psci`** | PSC I-Girder & Deck | `Section.Composite.PSCI` + `Tapered.bySHAPE` + **Tendons (`TDNT`/`TDNA`/`TDPL`)** + IRC:112 `TDMT`/`TDME` + `CSCS` + `MVCD=INDIA` | **3D `IFC4` + Tendon CSV/XLSX + `CIMUSERSECTION` `.dxf`** + CIM Tendon Template → Drafter Tendon Coordinate Table & `.dwg` |
| **`box`** | PSC Box Girder | `PSC` `1/2/3 Cell` + Tapered + `TDNT/TDNA/TDPL` + `CSCS` + `MVCD=INDIA` | Direct `.mct` (`PSC 1/2/3 Cell` compatible in CIM!) + `IFC4` + Parameter `.xlsx` |
| **`tbeam` / `slab`** | RCC T-Beam / Solid Slab | Grillage or Plate-Deck (`THIK` + `T` girders in `DB/USER`) + `IRC:112-2020` (`DCON`) + `MVCD=INDIA` | Direct `.mct` (`DB/USER` compatible) + `IFC4` + Rebar `.xlsx` |
| **`boxb`** | RCC Box Bridge (1..N cells) | 2D/3D Closed Frame + Soil Springs (`NSPR` / `SSPS` Winkler) + Earth Pressure (`EPST`/`EPSE`) + `MVCD=INDIA` + `DCON` | Direct `.mct` (`DB/USER` compatible) + `IFC4` + Rebar Schedule |
| **`truss`** | Steel Truss Bridge | 3D Truss + Floor/Stringer System (`TRUSS` + `BEAM` elements) + `MVCD=INDIA` + `IS:800-2007`/`IRC:24-2010` + `/post/STEELCODECHECK` | Direct `.mct` (`DB/USER` compatible) + `IFC4` gussets/joints + `.xlsx` BOQ |
| `cs`/`extra`/`susp`/`arch` | Long-Span Concept Bridges | Dedicated `CABLE` / `BEAM` nonlinear/eigenvalue solver phase (Phase 3+ extension) | `IFC4` + CIM Cable-Stayed / Suspension Templates |

---

## 4. Technical Implementation Checklist (When Civil NX Becomes Connected)

1. **Live Handshake & API Probing First:**
   - Capture live `Base URL` & `MAPI-Key` inside the app (never print/log keys).
   - Verify `GET /config/ver`, `GET /ope/PROJECTSTATUS`, test minimal node + `COMPOSITE` `SHAPE="I"` section `PUT` → `GET /db/sect` round-trip so we inspect live Civil NX v9751 exact returned JSON defaults (`OFFSET`, `MATL_ELAST`, `CSCS`, `MVLDid`, `SPFC`, `/post/TABLE` columns).
2. **Non-Destructive Frontend Plugin Design:**
   - Copy `Design Line Smart Bridge.html` cleanly into `Design_Line_Smart_Bridge_MIDAS/frontend/index.html`.
   - Inject UI hook cleanly before final `</body>` using Python **`rpartition('</body>')`**.
   - Ensure CSS grid responsiveness (`min-width: 0; overflow-wrap: anywhere` on cards, `word-break: break-all` on file path codes).
   - Add a **"Send Stage-1 Design to MIDAS AI (Stage 2)"** drawer/tab without altering Stage 1 calculations or breaking any SETU/PSC export button (`t-xlsx`, `t-csv`, `t-print`).
3. **Standalone Phase-1 Pilot Test (`26m Baramullah`):**
   - Reproduce/feed 26m Baramullah inputs into Stage 1 → execute Stage 2 closed-loop AI + Civil NX Open API solver → verify Forces (`Total`), Stresses (`Part 1` steel top/bot, `Part 2` slab), LTB construction stage, Deflection (`L/800`), Reactions (`POT-PTFE`), and `CS1..CS4` checks against our verified `DESIGN_SUPER` baseline → export `.mcb`, `.mct`, `IFC4`, `DXF`, and Parameter `.xlsx`.
