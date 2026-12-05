# Complete 12-Bridge `.LSP` GFC Engine & Clean 4-Stage UI Blueprint (`v6.38.0` — K-125)

## 1. Executive Architecture — Clean 4-Stage Engineering Workflow (Zero AI Bloat)

All post-Stage-1 UI clutter, giant AI sidebars (`Template AI`, `5 Final Report AI`), duplicate export ribbons, and competing CAD drawers are consolidated into **4 clean, deterministic engineering tabs**:

1. **`1 Bridge Design & 3D` (Stage 1 — Concept, Hydraulics & 1:1 3D BIM):**
   - Geometry, IRC:6 Loads, IRC:78 Scour & Waterway, Preliminary Sizing, Cost & Carbon, and 1:1 Parametric 3D Bridge Model.
2. **`2 Rebar & .LSP Studio` (Stage 2 — Pure 3D + Multi-Depth 2D + Bidirectional `.LSP` Templates):**
   - **Removed:** 35%-width `Template AI` chat sidebar, browser Mouse Polyline/Arc CAD drawer, manual coordinate input cards, and 11-button duplicate export ribbon.
   - **Kept (Spacious 2-Column Layout):**
     - **Slim Left Rail (`310 px`):** Active Bridge Components (`psci_girder`, `solid_slab`, `cross_girder`, `tbeam_3g`, `psc_box_1cell`, `box_2cell`, `pier_cap`, `pier_circ`, `pier_rect`, `pile_cap`, `open_footing`, `well_caisson`, `abutment`), Template Selector (`Auto` + Built-in + Custom `.LSP` + `★ Set Default`), **`📥 Upload Custom .LSP`**, and compact **`Dia / Spacing / Count` Bar Schedule Editor**.
     - **Full-Width Main Canvas:**
       - **`[ 🧊 3D Rebar Cage | ◫ 3D + 2D Split | 📐 Multi-Depth 2D Cut | 📜 21-Layer AutoLISP SD ]`**
       - **Interactive Multi-Depth / Station Cut Slider (`0.00 → 1.00` in `mm` + Zone Presets: `End-Block 0.03L`, `Taper 0.08L`, `Quarter 0.25L`, `Mid-Span 0.50L`)** slicing the live 3D component at *any* depth/station in Cross-Section, Longitudinal Elevation, or Horizontal Plan!
       - **Live `IS:2502 BBS` + `IRC:112 PASS/CHECK` Summary Bar** (`HYSD kg` + `PT Strand kg` + `kg/m³` + `Worst D/C`) + **1 Clean `📤 Export (.LSP / .DXF / .PDF)` Menu**.
3. **`3 MIDAS Civil NX` (Stage 3 — 3D Staged FEA Verification & Auto-Tuning):**
   - 1-click 3D FEA Run -> Forces Extraction -> Auto-Optimization of active `.LSP` / Built-in Template `Dia` & `Spacing` -> `Apply`.
4. **`4 Final Outputs` (Stage 4 — Unified GFC Drawings, BOQ & Design Calculation Report):**
   - Replaces old `4 Drawings & Estimates`, `5 Final Report AI`, and `6 Sheet Studio` top tabs with **3 clean sub-tabs**:
     1. **`📐 GFC Drawings (.LSP · .DXF · .PDF)`:** Component-wise 21-Layer AutoLISP `.LSP` Shop Drawings + Complete 15-Sheet Formal GAD/GFC Pack (`SH01..SH15`) + Pure 3D Bridge `.DXF` + optional `Custom Sheet Studio` button.
     2. **`📊 Detailed BOQ & SOR Estimate`:** Direct deterministic 7-Sheet Excel + PDF + DOCX estimate.
     3. **`📘 Complete Design Report`:** Direct deterministic 250+ page Clause-by-Clause Proof Calculation Report (`DOCX + PDF + XLSX`), zero blocking AI gate.

---

## 2. Universal 21-Layer Colored Parametric AutoLISP (`DL-SD-LSP-1.0`) Coverage

Every structural component across all 12 bridge families (`tbeam`, `psci`, `box`, `slab`, `boxb`, `splate`, `sbox`, `truss`, `arch`, `extra`, `cs`, `susp`) generates and imports valid AutoCAD `DL-SD-LSP-1.0` programs (`entmake` + associative `_.DIMLINEAR` on 21 semantic ACI-colored layers, `0` `ezdxf` audit errors):

| Studio Component | Governing IRC / MoRTH / Consultant Standard | Views Drawn on A1 Sheet (`841×594 mm`) |
|---|---|---|
| `psci_girder` | Consultant 45m PSC L-Girder + IRC:112 Cl. 10.3/13.5 | Parametric Depth/Span Elevation, Top/Bottom Plans, Mesh `m1` (`1:10`), Dimensioned Sections `A-A..D-D`, 19-Row Schedule & BBS |
| `solid_slab` | Consultant Deck Slab GFC + MoRTH Solid/PSC Slab + IRC:5 | Transverse & Longitudinal Sections, Overhang/Crash-Barrier Detail (`1:25`), Top & Bottom Half Plans, Staggered Lap Diagram, Schedule & BBS |
| `cross_girder` | Consultant End/Int Cross-Girder GFC + IRC:112 | Full-Width Multi-Girder Elevation + Jack-Up Pads, Section `A-A` (`1:25`), Dowel Details `1 & 2`, `8Ø` Jacking Mesh `m2` (`1:10`), Schedule & BBS |
| `tbeam_3g` | MoRTH Standard Plans + ASTRA/PWD T-Beam + IRC:112 | Half-Symmetry Elevation (2-Layer Curtailed + Cranked/4L Stirrups), Bottom/Deck Plan, Support `Sec A-A` & Mid `Sec B-B`, Schedule & BBS |
| `psc_box_1cell` | NHAI / MoRTH PSC Box + IRC:112 + IRC:SP:137 | Half-Symmetry Draped Web PT Elevation, Top/Bottom Slab Plan, Diaphragm `Sec A-A` & Mid-Cell Haunched `Sec B-B`, Schedule & BBS |
| `box_2cell` | SP:34 Fig. 12.6 + HRRDA Multi-Cell Box Culvert + IRC:112 | Multi-Cell Barrel Cross-Section (`300×300` 45° Haunches + Inward Hooks), Longitudinal Wall/Slab Section, Top/Base Plan, Schedule & BBS |
| `abutment` | Consultant Abutment GFC (`SH-1/SH-2`) + IRC:78 | `Sec A-A` (Tapered Footing + Stem + Cap + Dirt Wall + Corbel), Footing Plan, Stem `Sec B-B`, Pedestal Mesh `m1` (`1:25`), 4-Part Schedule & BBS |
| `pier_cap` | IRC:78 + IRC:112 Hammerhead Transom + Pedestal Grid | Full Hammerhead Elevation (`1:25`), Plan with Twin Bearing Pedestal Rows, `Sec A-A` (Support) & `Sec B-B` (Cantilever) + Bed-Block Mesh, Schedule & BBS |
| `pier_circ` | IRC:78 + IRC:SP:114 Ductile Circular Pier | Full Shaft Elevation (`H/6` Top/Bottom Plastic-Hinge Confinement Zones + Staggered Laps), Hinge `Sec A-A` & Mid `Sec B-B` + Starter Anchorage, Schedule & BBS |
| `pier_rect` | IRC:78 + IRC:SP:114 Wall / Hammerhead / Pylon Pier | Elevation + Horizontal Cross-Section (`Sec A-A` with Multi-Cell Crossties / Boundary Elements) + Cap/Footing Embedment, Schedule & BBS |
| `pile_cap` | IRC:78 Cl. 709 + IS:2911 Bored Pile Group | Pile Cap & Full-Depth Bored Pile Elevation (`Ld` Embedment Past Top Mat + Cutoff), 2-Way Mat Plan, Pile Shaft `Sec B-B`, Schedule & BBS |
| `open_footing` | IRC:78 Tapered Open / Raft Foundation | Tapered Footing Elevation + Pedestal/Stem Starter Bars, 2-Way Orthogonal Bottom/Top Mat Plan, Cross-Section `A-A`, Schedule & BBS |
| `well_caisson` | IRC:78 Twin/Circular Well Caisson Foundation | Full Well Elevation (Well Cap + Double-Face Steining + Bottom/Top Plug + Armored Cutting Edge & Curb), Plan & Steining/Curb Sections, Schedule & BBS |
