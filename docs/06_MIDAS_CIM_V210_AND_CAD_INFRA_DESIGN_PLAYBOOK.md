# MIDAS CIM V210 & CAD INFRA-DESIGN V210 — Import & Drawing Production Playbook

**Applies To:** `Baramullah 26m Steel Composite Plate Girder Bridge` (and Stage 3 of `Design Line Smart Bridge MIDAS`)  
**Policy (`G-11`):** All final 3D BrIM models and 2D structural/fabrication drawings are generated **natively inside MIDAS CIM V210 + CAD INFRA-DESIGN V210**. This pack prepares exact machine-validated import files so **MIDAS** generates every view, dimension, rebar/bolt callout, `.mdwg`, `.dwg`, and PDF.

---

## 1. Installed / Target MIDAS Software Stack

- **Analysis Engine:** `MIDAS CIVIL NX 2026 (v2.3 / v9.7.5)` — `C:\Program Files\MIDAS\MIDAS CIVIL NX\MIDAS CIVIL NX\CVLw.exe`
- **3D BrIM Modeler:** `MIDAS CIM (2.1.0)` — `C:\Users\LAPTOP PC\AppData\Roaming\MIDAS\MIDAS CIM\CIM.exe` (installed)
- **2D BIM-CAD Drafting Engine:** `MIDAS CAD INFRA-DESIGN (2.1.0.0)` — `C:\Users\LAPTOP PC\AppData\Roaming\MIDAS\midas InfraDesign\midasInfraDesign.exe` (installed)
- *(Reference note: MDesk installer `Logon Information` asks for Windows `User Name: LAPTOP PC`, `Domain: LAPTOP`; actual MIDAS web license activates after launch via `[Help] > [Manage License]` -> Web Auth.)*

---

## 2. Import Pack Contents (`pilot_26m_baramullah/cim_v210_import_pack/`)

| Folder / File | Purpose in MIDAS CIM V210 / CAD INFRA-DESIGN V210 | Verified Schema |
|---|---|---|
| `Baramullah_26m_Steel_Composite_3D.ifc` | Immediate full 3D bridge solid import (3 Plate Girders + Stiffeners + Splices + End Cross Girders + Bracings + 2.5% Cambered M35 Deck + Wearing Coat + Crash Barriers + 6 POT-PTFE Bearings/Sole Plates/Pedestals + 4 Seismic Stoppers + 2 Open-Raft Abutments) | `IFC4`, SI meters (`IfcProject -> IfcSite -> IfcBuilding -> 4 Storeys`) |
| `cim_text_sections/*.csv` | Parametric native CIM User Sections imported directly without CAD redrawing (`01_Main_Plate_Girder`, `02_End_Cross_Girder`, `03_Deck_Slab_Camber`, `04_Abutment_Pedestal`) | UTF-8 CSV (`*SETTING_USER_SECTION`, `*SECTION_SHAPE`, `*PLATE_LINE`, `*REFERENCE_LINE`, mm) |
| `user_sections_dxf/*.dxf` | Clean 1:1 true-mm closed polylines for CAD INFRA-DESIGN `CIMUSERSECTION` workflow (`MAIN_EXT`, `END_XG`, `DECK_SLAB_BARRIERS`, `FULL_COMPOSITE_SECTION`) | AutoCAD DXF R2010, closed `LWPOLYLINE` |
| `alignment/Baramullah_26m_CIM_Layout.csv` | Centerline 26m layout stations (`0.000` to `26.000 m`) | UTF-8 CSV (`Station, X, Y, Z, Radius, Transition`) |
| `alignment/Baramullah_26m_Alignment.xml` | Parametric bridge centerline & vertical FRL profile | `LandXML 1.2` |
| `Baramullah_26m_CIM_Params_BOQ.xlsx` | 5-sheet engineering pack: Civil NX passing results, Fabrication schedules, Bearings/Substructure dims, computed Steel/Concrete BOQ, Import steps | Excel `.xlsx` |

---

## 3. Exact Step-by-Step Workflow in MIDAS CIM V210 & CAD INFRA-DESIGN V210

### Option A — Fastest 3D + Drawing Check (`File > Import > IFC`)
1. Open **MIDAS CIM V210** -> start a **New Project** (Unit: `m` or `mm` as prompted; IFC carries `METRE` metadata).
2. Menu: **`File` > `Import` > `IFC`** -> browse and select:  
   `pilot_26m_baramullah\cim_v210_import_pack\Baramullah_26m_Steel_Composite_3D.ifc`
3. Verify all 4 structural storeys appear cleanly (`01_Superstructure_Steel`, `02_Superstructure_Deck`, `03_Bearings_Stoppers`, `04_Substructure_Abutments`).
4. Cut Named Drawing Views (`GAD_Elevation`, `GAD_Plan`, `Deck_Cross_Section`, `Girder_Splice_Detail`, `Bearing_Stopper_Detail`, `Abutment_Section`) via **`View` > `Named View` / `By Plane`**.
5. Launch **`Application` > `CAD ID` > `Run`** -> in **CAD INFRA-DESIGN V210**, place views onto A1/A3 titleblock templates, add associative dimensions & labels, save `.mdwg`, and export `.dwg` / `.pdf`.

### Option B — Full Parametric CIM BrIM Mode (For Multi-Bridge Reuse & InfoX BOQ)
1. **Import Alignment / Layout:**
   - `[Base] > [Layout] > [Text File : Layout]` -> load `alignment\Baramullah_26m_CIM_Layout.csv` (or `File > Import > LandXML` -> `Baramullah_26m_Alignment.xml`).
2. **Import Native Steel & Concrete User Sections:**
   - `[Base] > [Property] > [User Section] > [Text File]` -> import all 4 CSVs in `cim_text_sections\`:
     - `01_Main_Plate_Girder_1700x400_Steel.csv` (`steel`)
     - `02_End_Cross_Girder_1400x300_Steel.csv` (`steel`)
     - `03_Deck_Slab_8500mm_Camber_Concrete.csv` (`concrete`)
     - `04_Abutment_Pedestal_1000x1000_Concrete.csv` (`concrete`)
   - *Alternative via CAD ID:* Open any `user_sections_dxf\*.dxf` inside **CAD INFRA-DESIGN V210**, verify `1:1 mm` units, and run **`CIMUSERSECTION`** to push directly into CIM.
3. **Assign Steel Assembly Members & Stiffeners:**
   - Place **3 Line-Type Steel Main Girders** at `y = -2.80, 0.00, +2.80 m` (`L = 25.80 m`).
   - Add **End Cross Girders** (`1400×300`), **Bearing Stiffeners** (`190×12`), **Intermediate Stiffeners** (`100×12` @ `1.55 m`), **Field Splices** (`5.80 m`, `20.20 m`), **ISMC 100 Shear Connectors**, **220 mm M35 Deck Slab**, **POT-PTFE Bearings**, **Seismic Stoppers**, and **Open-Raft Abutments** per `Baramullah_26m_CIM_Params_BOQ.xlsx`.
4. **Live Drawing & BOQ Sync (`Application > CAD ID > Run`):**
   - Generate live **Named Views** -> dimension & annotate in **CAD INFRA-DESIGN V210** (`.mdwg`).
   - Any design update synced back through CIM auto-updates every CAD ID drawing sheet via **`Update View All`**, while **InfoX-Sheet** updates `BOQ_Quantities` live in Excel.

---

## 4. Clean Manual Stage-3 Workflow (`MIDAS CIM V210` & `CAD INFRA-DESIGN V210`)

> [!IMPORTANT]
> **`Base > File` (`Reference File`) vs True `Import > IFC`:** All Stage-3 CIM & CAD ID actions are performed manually by the engineer (`G-12` — zero desktop auto-click automation). In MIDAS CIM V210, clicking **`Base` -> `File`** opens the **`Reference File`** panel (for graphics overlays, point clouds, and satellite imagery — *not* 3D structural/IFC import). Always open a New Project (`Ctrl + N`) and use the **Top-Left Blue `CIM` Application Icon -> `Import` -> `IFC`**.

### Complete 7-Step Manual Production Checklist (Available Interactively in the Web UI)
**Part 1 — MIDAS CIM V210 (3D Import & Section Slicing):**
1. **New Project (`Ctrl + N`):** Launch **MIDAS CIM V210** and press `Ctrl + N` so `Base`, `Model`, and `Application` tabs are active.
2. **Import 3D IFC & Save `.cimz` (`Ctrl + S`):** Click the **Top-Left Blue `CIM` Icon -> `Import` -> `IFC`**, select `*_3D.ifc`, enable *Attempt Editable Object Conversion*, click `Apply`, and save `.cimz` (`Ctrl + S`).
   - *Optional Parametric CSVs:* `Base > Property > User Section > Text File` (`cim_text_sections/*.csv`), `Base > Library > Curve > Text File` (`cim_curve_library/*_Main_Curve.csv`), `Base > Library > Assembly > Text File` (`cim_assembly/*_Assembly_Unit.csv`), and `Base > Layout > Text File` (`alignment/*_CIM_Layout.csv`).
3. **Cut Views & Run CAD ID:** Open **`Application` -> `Drawing` -> `Drawing View` -> `By Plane`** to cut `01_GAD_Plan`, `02_Longitudinal_Elevation`, `03_Midspan_Cross_Section`, and `04_End_Support_Section`, then click **`Application` -> `CAD ID` -> `Run`**.

**Part 2 — MIDAS CAD INFRA-DESIGN V210 (Dimensions, Sheets & Export):**
4. **Confirm `[Connected]` & Load Views:** Verify green `[Connected]` badge in CAD ID, then double-click each view inside **Work Tree (`CIM View Mode`)**.
5. **Auto-Dimension & Scale:** Run **`View Auto Dimension` (`VD`)**, `DIMENSIONALIGN`, and `ANNOTATIONALIGN`; configure View Box scales (`1:100` GAD / `1:25–1:50` Sections). *(Optional manual `APPLOAD`: load `cad_id_helpers\CAD_ID_Bridge_Helper.lsp` for `DL_SECTIONS`, `DL_SYNC`, `DL_AUTODIM`, `DL_EXPORT_ALL`.)*
6. **Switch to `CAD View Mode` & Sheet Setup:** Double-click drawing item (`cDrawing1`) -> **`[INFRA-DESIGN]` -> `Sheet` -> `Sheet Setting` (`SS`)** (or drag your company Titleblock `.dwg` and type `sheet`) -> arrange views and engineering notes.
7. **Save & Export Deliverables:** Save `.mdwg` (`Ctrl + S`) -> **`File` -> `Export` -> `Export sheet as DWG file`** (or `EXPORTSHEETS`) + **`Ctrl + P`** for print-ready A1/A3 PDFs. Whenever 3D CIM geometry changes, sync sheets via **`Application` -> `CAD ID` -> `Update`** (or `UPDATEVIEW`).
