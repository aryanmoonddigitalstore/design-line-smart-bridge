# MIDAS CIM (v2101) & MIDAS Drafter / CAD INFRA-DESIGN (v2001) Workflow Research

**Research Date:** `2026-11-23`  
**Verified Against Official MIDAS Support Sources (`support.midasuser.com`):**
- `[CIM] Online Manual` (`42410964397337`), `V200 Release Note` (`56187331393689`), `V210 Hotfix 1.0 Release Note` (`56516460206617`)
- `[CIM] MIDAS CIVIL Import Compatibility` (`36382149070233`), `[CIM] Export to CIVIL NX` (`53497216533017`, `53497395940121`)
- `[CIM] IFC / DWG / InfoX-Sheet / XLS / User Section` (`46867092630937`, `46994994495897`, `15654220711961`, `51476480057241`, `55949812888985`, `56697370860185`, `53395020289689`)
- `[CAD INFRA-DESIGN / Drafter] Workflow & V200 Release Note` (`32732184854809`, `49917571028889`, `44098122404761`, `44598274628761`, `48314559697561`, `49701260808601`, `53367320955801`, `53645199267481`)

---

## 1. Does Composite Girder Bridge Work in MIDAS CIM + Drafter?
**YES — 100% natively in MIDAS CIM v200 / v210 and CAD INFRA-DESIGN v200.**

Confirmed features in CIM Online Manual (`42410964397337`) & Release Notes (`56187331393689`, `56516460206617`):
- **Steel Bridge 3D Modeling Tools (v200/v210):**
  - `1D Steel Member`, **Line Type Member creation** in User Section Mode (specifically built in v200 for thin steel plates like plate girders!),
  - `Composite` & `Haunch`,
  - `Draw Diaphragm` + **Diaphragm Stiffener & Manhole**, `Transverse Stiffener`, `Longitudinal Stiffener`, `Closed Stiffener`,
  - `Bolt` & `Rebar` (shear studs/connectors via Curve/Point/Assembly libraries, deck rebar arrays with end hooks fixed in CAD ID v200 HF7).
- **Sub-Property & BOQ (v210):** Assign face/edge properties (Formwork area, Structural Steel Painting area, Concrete volume, Bolt/Stiffener weights) and export hierarchical WBS/CBS **Bill of Quantities (Excel `.xlsx`)**.

---

## 2. CRITICAL INTEROPERABILITY FINDING: Civil NX `.mct` → CIM Limitation

Per official MIDAS Article **`36382149070233` (`MIDAS CIVIL` — Import MCT into CIM)**:
When running `[Base Mode] > File > Import > MIDAS CIVIL (*.mct)` in CIM:

| Civil NX Section Type in `.mct` | Imported into CIM? | Status (Verified) |
|---|---|---|
| `DB/USER` (except 6 shapes*) | **YES** | Compatible (*excludes Cold-Formed Channel, Upright, U-RIB, Box/Pipe w/ Stiffener, etc.*) |
| `Value` | **YES** | Compatible (except General Section `Line` type) |
| `PSC` (`1 Cell`, `2 Cell`, `3 Cell`, `PSC Value oPoly/iPoly`) | **YES** | Compatible |
| `Steel Girder Box` | **YES** | Compatible |
| `Tapered` (of compatible base types) | **YES** | Compatible |
| **`Composite` Type (Steel or PSC Composite)** | **NO** | **Not Compatible (`Not Compatible`)** |
| **`Steel Girder I`** | **NO** | **Not Compatible (`Not Compatible`)** |
| `SRC` & `Combined` | **NO** | **Not Compatible** |

### Why This Matters for Our Architecture
- Unlike `Civil NX` and `Gen NX`, **MIDAS CIM has NO public HTTP/REST Open API**.
- Relying naively on `Civil NX -> Export .mct -> CIM Import .mct` **would fail** on our Phase-1 pilot (**26m Baramullah Steel Composite I-Girder**) and on PSC Composite I-Girder bridges!
- Knowing this upfront allows us to design the **exact official MIDAS-supported bridge transfer routes** cleanly.

---

## 3. Verified Automation & Transfer Routes into MIDAS CIM (Zero Guesswork)

Because CIM supports **IFC, DWG/DXF, Parasolid, LandXML, Text Layout/Assembly files, and InfoX-Sheet Excel**, our app generates the right native CIM hand-off bundle based on bridge type:

### Route A — All Composite & Steel I-Girder Bridges (Recommended Dual Path)
1. **Master Parameterized CIM Assembly + Excel Parameter Update:**
   - One-time setup: Build parameterized Steel Composite I-Girder / PSC I-Girder Assembly Unit(s) inside CIM (`51476480057241` *Parameterize Steel I Girder User-Section*, `CIMUSERSECTION`).
   - CIM v210 **InfoX-Sheet (`55949812888985`)** & Excel Export (`56697370860185`) synchronize object names (`MEMBER`, `TENDON`, `STIFFENER`, `BOLT`, `LAYOUT`), properties, and BOQ sheets live with Excel.
   - Changing dimensions from Civil NX's passing Stage 2 design updates the 3D CIM model and automatically triggers Drafter `Update View All`!
2. **Automated 3D Geometry + User-Section Hand-Off Bundle (Every Bridge Project):**
   Our app generates a self-contained CIM Import Folder directly from Civil NX's passing Stage 2 parameters:
   - **`model.ifc` (IFC4 / IFC4.3):** True 3D parametric solids (flanges, webs, splices, stiffeners, cross-girders, POT-PTFE bearings, pedestals, stoppers, deck slab, crash barriers, abutment/pier, foundations) — imported via `File > Import > IFC` (`46867092630937`).
   - **`user_sections/*.dxf`:** True-mm 2D cross-section & alignment profiles — imported via `CIMUSERSECTION` / `Import DWG/DXF` (`15654220711961`, `46994994495897`; CAD ID v200 HF7 added explicit unit-system selection on `CIMUSERSECTION`).
   - **`alignment.xml` / `layout.txt`:** Horizontal/vertical alignment (`LandXML` / `Text File : Layout`).
   - **`params_boq.xlsx`:** Civil NX-verified dimensions, steel plate schedule, rebar/stud schedule, and CIM BOQ mapping sheet.

### Route B — Compatible Sections (`PSC Box`, `Steel Box`, `RCC Slab/T-Beam/Box` in `DB/USER`/`Value`)
- **Direct Bidirectional Choice:**
  - Export Civil NX model via `/doc/EXPORTMXT` → import `.mct` directly in CIM (`File > Import > MIDAS CIVIL`) **PLUS** supplement with Route A's `.ifc` / `.dxf` / `.xlsx` for non-beam components (bearings, stoppers, rebar cages, parapets).
  - Or build 3D BrIM first in CIM and push to Civil NX via `Application > MIDAS CIVIL > Run MIDAS CIVIL NX` (`53497216533017`).

---

## 4. MIDAS Drafter / CAD INFRA-DESIGN (v200) Drawing & BOQ Pipeline

Verified workflow across Articles `49917571028889`, `44098122404761`, `44598274628761`, `48314559697561`, `49701260808601`, `53367320955801`, `53645199267481`:

1. **Create Named Drawing Views in CIM:** Cut `Named View / By Plane / By Layout / By Curve / 3D View / Library Mode View` (e.g., GAD Elevation, Plan, Cross-Section, Girder Splice Detail, Bearing/Stopper Detail, Abutment/Pier Rebar Sections).
2. **Launch & Link CAD INFRA-DESIGN (Drafter):**
   - In CIM: `Application > CAD ID > Run` (`49917571028889`).
   - Native file format in Drafter is **`.mdwg`**.
3. **BIM-CAD Associative Synchronization:**
   - Whenever Stage 2 Civil NX iteration changes dimensions in the CIM model:
     - In CIM: `Application > CAD ID > Update`
     - In CAD ID (Drafter): Ensure **CIM Mode** (`CHANGEMODE` → `1`; `2` switches to CAD Mode — Article `44098122404761`), then click `Infra Design > Update View All (U)` (`44598274628761`).
   - Note Article `44107329057561`: Critical manually annotated views can also be locked individually if needed.
4. **Automated Schedules & Deliverables Exported from Drafter + CIM:**
   - **2D Production `.dwg`:** Save/convert `.mdwg` → standard AutoCAD `.dwg` (`48314559697561`).
   - **Bar Bending Schedule (BBS):** Export Rebar Schedule directly to Excel from CAD ID (`49701260808601`).
   - **Tendon Coordinate Tables:** Auto-generate in CAD ID for PSC bridges (`53367320955801`).
   - **Project BOQ (Excel `.xlsx`):** Extract via CIM `Construction Mode > Quantity Table > Template > Generate > Export` (`53395020289689`) or `File > Export > XLS > Bill of Quantities` (`56697370860185`).
   - *Common Troubleshoot (Article `47191964583449`):* Watch for `"Can not find the path to the template file"` in CAD ID settings and configure template path upfront during initial Drafter setup.
