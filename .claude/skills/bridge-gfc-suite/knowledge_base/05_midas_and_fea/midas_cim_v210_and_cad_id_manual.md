# MIDAS CIM V210 & CAD INFRA-DESIGN V210 Complete Manual Production Guide

**Rule `G-11` & `G-12`:** All final 3D BrIM models and 2D production/fabrication drawings MUST be generated manually and natively inside **MIDAS CIM V210** and **MIDAS CAD INFRA-DESIGN V210** from the verified pack exported by Stage 2.

## Part 1 — MIDAS CIM V210 (Manual 3D Import & Section Slicing)

### Step 1: Create New Project & Import 3D Model (`.ifc`)
1. Open **MIDAS CIM V210** and press **`Ctrl + N`** (New Project) so **`Base`**, **`Model`**, and **`Application`** ribbon tabs become active.
2. **CRITICAL UI WARNING:** Do **NOT** click `Base > File` — that opens the **`Reference File`** panel (which is only for graphics images, point clouds, and satellite overlays, NOT 3D model import!).
3. Click the **Top-Left Blue `CIM` Application Icon -> `Import` -> `IFC`**.
4. Browse or paste the exported `*_3D.ifc` path from your run's `cim_v210_pack\` folder (verified `IFC4` solids with `bad_geo=0`).
5. **Compatibility Note (MIDAS Article `36382149070233`):** Direct `Import > MIDAS CIVIL (.mct)` works cleanly for concrete T-Beam, Box Girder, Solid Slab, Box Culvert, and Truss bridges, whereas **Steel Composite Plate/Box Girders and Composite PSC I-Girders are NOT supported via `.mct` import in CIM V210** — always use **`Import > IFC`** (`*_3D.ifc`) plus parametric UTF-8 CSVs!
6. Check **`Attempt Editable Object Conversion`** (when shown), click the green checkmark **`Apply`**, and press **`Ctrl + S`** to save as `.cimz` *(saving the `.cimz` file is required before linking CAD INFRA-DESIGN)*.

### Step 2: Optional Parametric User Sections, Curve, Assembly & Layout CSVs
All UTF-8 CSVs follow official MIDAS CIM V210 schemas (`36400563333401`, `36400571621017`, `36400543340057`, `36400587903129`, including `*SECTION_SHAPE, <ShapeName>` on a single row):
- **User Sections:** `Base -> Property -> User Section -> Text File` -> import `cim_text_sections/*.csv`.
- **Curve Library:** `Base -> Library -> Curve -> Text File` -> import `cim_curve_library/*_Main_Curve.csv`.
- **Assembly Unit:** `Base -> Library -> Assembly -> Text File` -> import `cim_assembly/*_Assembly_Unit.csv`.
- **Bridge Layout:** `Base -> Layout -> Text File` -> import `alignment/*_CIM_Layout.csv` (or `Top-Left CIM Icon -> Import -> LandXML` for `*_Alignment.xml`).

### Step 3: Cut Named 2D Drawing Views & Link CAD INFRA-DESIGN
1. In MIDAS CIM, go to **`Application` tab -> `Drawing` group -> `Drawing View` -> `By Plane`**.
2. Cut and name your core engineering views (click green checkmark after each):
   - **`01_GAD_Plan`** (Horizontal XY top plan)
   - **`02_Longitudinal_Elevation`** (Vertical XZ full span & substructure elevation)
   - **`03_Midspan_Cross_Section`** (Transverse YZ section at midspan: deck slab, girders, crash barriers, camber)
   - **`04_End_Support_Section`** (Transverse YZ section at A1/A2 end cross girder, POT-PTFE bearings, pedestals, seismic stoppers)
3. Verify views under **`Worktree > Data Tab > Drawing View > By Plane`**.
4. Click **`Application` tab -> `CAD ID` dropdown -> `Run`**.

---

## Part 2 — MIDAS CAD INFRA-DESIGN V210 (Sheets, Dimensions & Export)

### Step 4: Confirm `[Connected]` & Load CIM Views
1. Confirm the green **`[Connected]`** status badge at the top of CAD INFRA-DESIGN.
2. In **`CIM View Mode`**, locate each sliced view in the left **Work Tree** and **double-click** it to populate its 2D CAD **View Box** with scale and style properties.

### Step 5: Auto-Dimension, Align & Scale Views
1. Run **`View Auto Dimension`** (`VD` or `VIEWAUTODIMENSION`) on concrete and steel sections.
2. Clean up alignment using `DIMENSIONALIGN` and `ANNOTATIONALIGN`. Set View Box scales via Properties / Drawing Style Manager (typically `1:100` for GAD Plan/Elevation, `1:25` or `1:50` for Cross-Sections and Bearing Details).
3. *Optional Manual Helper:* Run `APPLOAD` in CAD ID and load `cad_id_helpers\CAD_ID_Bridge_Helper.lsp` to unlock convenience commands: `DL_SECTIONS` (inserts 1:1 mm `user_sections_dxf/*.dxf` outlines for `CIMUSERSECTION`), `DL_SYNC`, `DL_AUTODIM`, and `DL_EXPORT_ALL`.

### Step 6: Switch to `CAD View Mode` & Arrange Drawing Sheets
1. In **CAD View - Work Tree**, **double-click** the drawing item (e.g., `cDrawing1`) to switch from CIM View Mode into **`CAD View Mode`**.
2. Open **`[INFRA-DESIGN]` tab -> `Sheet` -> `Sheet Setting`** (`SS`) to configure paper size (A1/A3, `midas SHEET`), Sheet Number, and Titleblock — OR drag-and-drop your company A1/A3 Titleblock `.dwg` and type **`sheet`** in the command line (`Auto specify`).
3. Drag-and-drop your View Boxes onto the sheet frame and add general engineering notes, BBS notes, and IRC design data summary.

### Step 7: Save `.mdwg`, Export AutoCAD `.dwg` & Print PDF
1. Press **`Ctrl + S`** to save the linked `.mdwg` drawing project.
2. Go to **`File -> Export`** (or right-click Drawing in Work Tree -> `Export`) -> choose **`Export sheet as DWG file`** (or run `EXPORTSHEETS` / `DL_EXPORT_ALL`).
3. Press **`Ctrl + P`** (`Microsoft Print to PDF` / `DWG to PDF`) to publish print-ready A1/A3 engineering PDFs.
4. **Live Parametric Update:** Whenever you modify girder depth or slab thickness in CIM V210, click **`Application -> CAD ID -> Update`** (or run `UPDATEVIEW` / `DL_SYNC` inside CAD ID) so every drawing sheet updates automatically!
