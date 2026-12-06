# CAD, AutoLISP & 1:1 Bar-Mark Parity Standards (`K-133` to `K-140`)

1. **AutoCAD Modelspace Hygiene:**
   - Every `.lsp` MUST set `(setvar "LWDISPLAY" 0)` so zoomed linework in AutoCAD Modelspace never blooms.
   - Always append `C:PDFNOW` (monochrome Black & White A1 PDF) and `C:PDFCOLOR` (colored A1 PDF) for zero-click AutoCAD plotting.
   - Use pure `entmake` geometry + native associative `_.DIMLINEAR` / `_.DIMALIGNED` with calibrated `DIMLFAC` so dimensions measure true millimeters.
2. **Renderer Cap-Height Calibration:**
   - AutoCAD `TEXT` height (`DXF group 40`) is **cap height**, NOT typography em-size. All SVG/PDF renderers MUST scale font size by `h / 0.72` (never `h * 0.88`).
   - White-Paper Consultant Plot (`theme="white"`) uses pure monochrome black ink on `#ffffff` paper with ISO millimeter pen lineweights (`lw_hundredths * 72 / 2540`).
3. **A2→A1 Consultant Sheet Scale (`1.47847x`):**
   - Superstructure views (`S01..S10`, `GAD01..02`) use calibrated sheet fill (`*DL_K* = 1.47847` with `DIMLFAC` divided by `1.47847`).
   - Substructure/Foundation sheets (`SUB01..03`, `FDN01`) use `*DL_TXT_K* = 1.6` on `SCHEDULE_TEXT`, `NOTES`, and `TEXT_LABELS` (preserving circle bubbles and view titles).
   - Never use AutoLISP `member` inside standalone portable `.lsp` files — use `(or (= ...))` for 100% compatibility with lightweight Python AutoLISP compilers.
4. **100% View Bar-Mark ↔ Bar-Shape Table ↔ `*DL_BARS*` Parity (`K-139`):**
   - Every bar mark bubble (`BAR_LABELS` outside `SCHEDULE_GRID` bounding boxes) MUST appear inside the sheet's `SCHEDULE_GRID` table with exact `DIA`, `SPACING/NOS.`, and vector `IS:2502` bar shape.
   - Dedicated detail items (bursting meshes `M1/m1/m2`, spirals `SP1`, tendon support `SUP-1`) are verified against their dedicated detail titles/notes.
   - `S06` explicitly documents `f1` as reserved/omitted (cross-girder dowels detailed on `S08`).
5. **Titleblock Cleanliness:**
   - Active project `client_name`, `project_title`, `chainage_km`, `drawing_prefix`, `issue_date`, `drawn_by/designed_by/checked_by/approved_by`, and `location_status` MUST replace 100% of reference strings (`KOTLI`, `KATRA`, `REASI J&K`, `ALI`, `HT`, `AK`) in both titleblock entities and header comments.
