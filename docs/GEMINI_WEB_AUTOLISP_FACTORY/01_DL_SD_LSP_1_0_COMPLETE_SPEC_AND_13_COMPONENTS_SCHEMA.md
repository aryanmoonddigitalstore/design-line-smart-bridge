# 01 — `DL-SD-LSP-1.0` COMPLETE TECHNICAL SPECIFICATION & 13-COMPONENT SCHEMA (FOR GOOGLE WEB GEMINI & ANTIGRAVITY)

This specification defines the **exact bidirectional contract** between:
1. **Google Web Gemini** (authoring consultant-grade 21-layer parametric AutoCAD `.lsp` files from Kapil Sir's reference PDF bridge drawings),
2. **AutoCAD 2018–2026** (where Kapil Sir visually inspects every sheet via `APPLOAD` -> `<CMD>` or `DLSD`), and
3. **Design Line Smart Bridge (`v6.38+` — Antigravity / Ded Sayani)**, whose built-in `LispRuntime` interpreter and `parse_imported_lsp_to_template()` parser execute and import `.lsp` files directly into the **3D Rebar Studio**, **MIDAS Civil NX `Auto` Optimizer**, and **Stage-4 Final GFC Deliverables**.

---

## 1. Mandatory Top Declarative Header (`*DL_META*`, `*DL_PARAMS*`, `*DL_BARS*`)

Every `.lsp` file **MUST** begin with these three exact `(setq ...)` global association lists so Smart Bridge can losslessly import, parameterize, optimize, and re-export the template:

```lisp
(setq *DL_META*
  '(("FORMAT" . "DL-SD-LSP-1.0")
    ("COMPONENT" . "solid_slab")
    ("BRIDGE_KEY" . "deck_slab")
    ("NAME" . "Consultant Deck Slab & M40 Crash Barrier (45 deg Cranked + Haunch)")
    ("CODE_REF" . "IRC:112-2020 / IRC:5-2015 / MoRTH Std Plans / IS:2502")
    ("CONCRETE_GRADE" . "M35")
    ("STEEL_GRADE" . "Fe500D")
    ("COVER_MM" . 45)
    ("PATTERN" . "alternate_curtailed")
    ("CUT_RATIO" . 0.180)
    ("STIRRUP_ZONE" . "zoned_3")))

(setq *DL_PARAMS*
  '(("slW" . 8500)
    ("slD" . 220)
    ("slL" . 16000)))

(setq *DL_BARS*
  (list
    '(("MARK" . "SL1") ("ROLE" . "main") ("DIA" . 12) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 150) ("END_PITCH" . 150) ("MID_PITCH" . 200) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "41 (Cranked)") ("COLOR" . "#ef4444") ("DESC" . "Bottom Transverse Main Bars (Alt. 45 deg Cranked)"))
    '(("MARK" . "SL2") ("ROLE" . "top_bar") ("DIA" . 12) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 150) ("END_PITCH" . 150) ("MID_PITCH" . 150) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "21 (U-Bar)") ("COLOR" . "#f59e0b") ("DESC" . "Top Hogging Over Girders & Cantilever Mat"))
  ))
```

### Critical Parametric Rule (NEVER Violate!)
Inside the drawing functions (`dl-draw-elevation`, `dl-draw-plan`, `dl-draw-sec-aa`, etc.), **ALWAYS read live numbers from `*DL_PARAMS*` and `*DL_BARS*` at runtime** using helper getters:
```lisp
(defun dl-param (key defval / p)
  (setq p (assoc key *DL_PARAMS*))
  (if p (float (cdr p)) (float defval))
)
(defun dl-bar-field (mark field defval / res b f)
  (setq res defval)
  (foreach b *DL_BARS*
    (if (= (cdr (assoc "MARK" b)) mark)
      (progn (setq f (assoc field b)) (if f (setq res (cdr f))))))
  res
)
```
Why? Because when Smart Bridge's Stage-1 Bridge Design or Stage-3 MIDAS Optimizer updates `*DL_PARAMS*` (e.g., `span`, `girderD`, `slW`, `slD`, `abH`) or updates `*DL_BARS*` (`DIA`, `QTY`, `END_PITCH`, `MID_PITCH`), the `.lsp` automatically redraws every view, bar count, schedule row, and native `_.DIMLINEAR` dimension to exact new values!

---

## 2. Exact 13 Component IDs, AutoCAD Commands & `*DL_PARAMS*` Keys (All in `mm`)

Use **ONLY** these exact `COMPONENT`, `BRIDGE_KEY`, AutoCAD Command names, and `*DL_PARAMS*` parameter keys:

| # | `COMPONENT` | `BRIDGE_KEY` | Primary Command (+ alias `c:DLSD`) | Exact `*DL_PARAMS*` Keys (Units: `mm`, counts unitless) |
|---:|---|---|---|---|
| 1 | `psci_girder` | `rcc_girder` | `c:LGIRDER` | `span` (44500), `girderD` (3020), `slabT` (220), `webB` (300), `bulbW` (900), `topFlangeW` (1000), `endBlockL` (2300), `taperL` (2000), `deckW` (8400), `nGirders` (3) |
| 2 | `solid_slab` | `deck_slab` | `c:DECKSLAB` | `slW` (8500), `slD` (220 or 750), `slL` (16000) *(optional extra keys allowed: `cbW` 500, `cbH` 950, `wcT` 65)* |
| 3 | `cross_girder` | `cross_girder` | `c:CROSSGIRDER` | `cgL` (6200), `cgD` (1350), `cgW` (350) |
| 4 | `tbeam_3g` | `rcc_girder` | `c:TBEAM` | `span` (18000), `deckW` (8500), `girderD` (1600), `webB` (400), `slabT` (225), `nGirders` (3) |
| 5 | `psc_box_1cell` | `rcc_girder` | `c:PSCBOX` | `span` (35000), `deckW` (10500), `boxD` (2100), `botW` (5200), `webT` (420), `topT` (260), `botT` (260) |
| 6 | `box_2cell` | `box_culvert` | `c:BOXCULVERT` | `cellW` (4000), `cellH` (3500), `wallT` (450), `barrel` (12000), `nCells` (2), `haunch` (300) |
| 7 | `abutment` | `abutment` | `c:ABUTMENT` | `abL` (8500), `abH` (5000), `abT` (1000) *(optional: `capH` 900, `dwH` 1800, `dwT` 350)* |
| 8 | `pier_cap` | `pier_cap` | `c:PIERCAP` | `capL` (8500), `capW` (2100), `capD` (1600) *(optional: `tipD` 850, `pedH` 250)* |
| 9 | `pier_circ` | `pier_stem` | `c:PIERCIRC` | `dia` (1400), `hz` (6500) |
| 10 | `pier_rect` | `pier_stem` | `c:PIERRECT` | `bx` (1400), `by` (1000), `hz` (6000) |
| 11 | `pile_cap` | `foundation` | `c:PILECAP` | `pcX` (5400), `pcY` (5400), `pcD` (1600), `pileDia` (1200), `pileLen` (12000) *(optional: `nPiles` 4)* |
| 12 | `open_footing` | `foundation` | `c:FOOTING` | `ftX` (4800), `ftY` (8200), `ftD` (1200), `pedW` (1600) |
| 13 | `well_caisson` | `foundation` | `c:WELLCAISSON` | `wellDia` (7000), `steinT` (1100), `wellH` (14000), `capD` (1800) |

### Valid `*DL_BARS*` `ROLE` & `SHAPE` Values
- **`ROLE`:** `"main"`, `"curtailed"`, `"cranked"`, `"top_bar"`, `"tie"`, `"diamond_tie"`, `"spiral"`, `"skin"`, `"dist"`, `"deck_tr"`, `"deck_long"`, `"shear_loop"`, `"bulb_link"`, `"haunch"`, `"cb_long"`, `"dowel"`, `"bearing_mesh"`, `"pt_tendon"`.
- **`SHAPE` (`IS:2502`):** `"00 (Straight)"`, `"11 (L-Bend)"`, `"21 (U-Bar)"`, `"41 (Cranked)"`, `"51 (135° Tie)"`, `"67 (Circular Hoop)"`, `"77 (Helical)"`, `"PT (Parabolic)"`.
- **`MODE`:** `"spacing"` (`QTY` = pitch in `mm`, e.g. `150`) or `"count"` (`QTY` = number of bars/cables, e.g. `6`).

---

## 3. Exact 21 Semantic ACI-Colored AutoCAD Layers & Valid ISO Lineweights

Every entity MUST use `'(62 . 256)` (`ByLayer` color) and sit on its true semantic layer — **NEVER** put dimension numbers, bar marks, schedule text, or notes onto a generic `TEXT` layer!

| Layer Name | ACI Color | Linetype | DXF Group `370` Lineweight (1/100 mm) | What Goes Here |
|---|---:|---|---:|---|
| `BORDER` | `7` (White) | `CONTINUOUS` | `35` (0.35 mm) | Outer A1 sheet frame (`841 x 594 mm`) |
| `TITLEBLOCK` | `8` (Grey) | `CONTINUOUS` | `20` (0.20 mm) | Title block & revision grid lines |
| `TITLEBLOCK_TEXT` | `7` (White) | `CONTINUOUS` | `18` (0.18 mm) | Client, project, drawing no., rev text |
| `CONSULTANT_LOGO` | `140` (Blue) | `CONTINUOUS` | `25` (0.25 mm) | Design Line vector emblem & brand text |
| `CONCRETE` | `3` (Green) | `CONTINUOUS` | `30` (0.30 mm) | Visible cut/projected concrete outlines |
| `CONCRETE_HIDDEN` | `8` (Grey) | `DASHED` | `15` (0.15 mm) | Hidden voids, PCC bed, soffit steps, wearing coat |
| `REBAR_MAIN` | `1` (Red) | `CONTINUOUS` | `25` (0.25 mm) | Primary flexural main/top/cranked bars |
| `REBAR_WEB_SKIN` | `30` (Orange) | `CONTINUOUS` | `20` (0.20 mm) | Side-face skin / distribution / temperature bars |
| `REBAR_HIDDEN` | `30` (Orange) | `DASHED` | `18` (0.18 mm) | Starter dowels, spliced hidden legs |
| `REBAR_STIRRUP` | `6` (Magenta) | `CONTINUOUS` | `20` (0.20 mm) | Closed 135-deg stirrups, links, haunch/barrier loops |
| `REBAR_DOT` | `2` (Yellow) | `CONTINUOUS` | `25` (0.25 mm) | Cut cross-sectional bar dots (`dl-dot` donuts) |
| `REBAR_MESH` | `40` (Gold) | `CONTINUOUS` | `20` (0.20 mm) | Pedestal bursting mesh (`m1/m2`), PT ducts/strands |
| `DIMENSIONS` | `4` (Cyan) | `CONTINUOUS` | `13` (0.13 mm) | Native associative `_.DIMLINEAR` dimensions ONLY |
| `BAR_LABELS` | `2` (Yellow) | `CONTINUOUS` | `15` (0.15 mm) | Circled bar-mark bubbles (`dl-bm`) & cranked leaders |
| `TEXT_LABELS` | `92` (Lt Green)| `CONTINUOUS` | `15` (0.15 mm) | Spacing callouts (`T12 @ 150 c/c`), `EF`, `B/F` notes |
| `SECTION_CENTER` | `1` (Red) | `CENTER`/`CONT`| `18` (0.18 mm) | Centerlines (`CL`) & Section Cut `A-A` / `B-B` arrows |
| `VIEW_TITLES` | `2` (Yellow) | `CONTINUOUS` | `25` (0.25 mm) | Underlined view headings & `(SCALE 1:XX)` |
| `SCHEDULE_GRID` | `4` (Cyan) | `CONTINUOUS` | `20` (0.20 mm) | Reinforcement schedule & BBS summary table borders |
| `SCHEDULE_TEXT` | `7` (White) | `CONTINUOUS` | `18` (0.18 mm) | Bar schedule quantities, dia, spacing, cut length |
| `SCHEDULE_SHAPES` | `1` (Red) | `CONTINUOUS` | `20` (0.20 mm) | Vector `IS:2502` bent-bar diagrams inside schedule |
| `NOTES` | `7` (White) | `CONTINUOUS` | `18` (0.18 mm) | Numbered General & Construction Notes |

> **HARD DXF LINEWEIGHT RULE:** AutoCAD/ezdxf ONLY accepts standard ISO integers for Group `370`:
> `0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100`. **NEVER use `22` or `16` or `28`!**

---

## 4. Multi-Scale Sheet Layout & Associative Metric `_.DIMLINEAR` Rules

1. **Sheet Coordinates:** Draw on an **A1 Landscape sheet (`X = 0..841`, `Y = 0..594` paper mm)**:
   - Left/Center Workspace (`X = 12..665`, `Y = 55..582`): Coordinated structural views (`Elevation`, `Plan / Half-Plan`, `Section A-A`, `Section B-B`, and `1:10` / `1:15` `Special Detail`).
   - Right Engineering Column (`X = 672..834`, `Y = 55..582`): `SCHEDULE OF REINFORCEMENT` (with vector `IS:2502` shape sketches) + `IS:2502 BBS & QUANTITY SUMMARY` + `NOTES:-`.
   - Bottom Strip (`X = 0.55..839.13`, `Y = 5.21..49.23`): Revision table + Client + Project + `DESIGN LINE CONSULTANCY SERVICES PVT LTD` vector logo & title block.
2. **True Metric `DIMSTYLE` per Scale (`DIMLFAC = S`):**
   - If Elevation is drawn at `1:50` (`1000 mm` real = `20.0 mm` paper), create `DIMSTYLE` `"GFC_DIM_50"` with `(setvar "DIMLFAC" 50.0)`.
   - Use `(dl-dim-h "GFC_DIM_50" x1 x2 yext1 yext2 ydim "")` and `(dl-dim-v "GFC_DIM_50" y1 y2 xext1 xext2 xdim "")` with `txt-ovr = ""` so AutoCAD measures `20.0 * 50.0 = 1000` natively as a live associative `DIMENSION`!

---

## 5. Smart Bridge `LispRuntime` Sandbox Compatibility (Allowed AutoLISP Primitives)

To ensure Smart Bridge's instant in-app `.LSP` importer/SVG renderer executes your `.lsp` in `< 50 ms` without needing headless AutoCAD:
- **USE FREELY:** `defun`, `lambda`, `setq`, `quote` (`'`), `if`, `cond`, `progn`, `while`, `repeat`, `foreach`, `mapcar`, `and`, `or`, `not`, `+`, `-`, `*`, `/`, `1+`, `1-`, `rem`, `abs`, `min`, `max`, `sqrt`, `sin`, `cos`, `tan`, `atan`, `expt`, `exp`, `log`, `float`, `fix`, `atoi`, `atof`, `itoa`, `rtos`, `strcase`, `strlen`, `strcat`, `substr`, `=`, `/=`, `<`, `<=`, `>`, `>=`, `equal`, `eq`, `null`, `zerop`, `minusp`, `plusp`, `list`, `cons`, `append`, `reverse`, `last`, `member`, `assoc`, `car`, `cdr`, `cadr`, `caddr`, `cadddr`, `nth`, `length`, `polar`, `distance`, `angle`, `getvar`, `setvar`, `tblsearch`, `entmake`, `command` (`_.LAYER`, `_.DIMSTYLE`, `_.DIMLINEAR`, `_.REGEN`, `_.ZOOM`), `princ`, `prin1`, `print`, `prompt`, `terpri`.
- **DO NOT USE:** Interactive user prompts (`getpoint`, `getreal`, `getint`, `entsel`, `ssget`), ActiveX (`vlax-*`, `vla-*`), or `command "_.PLINE"` / `command "_.HATCH"` — always create geometry cleanly via `entmake` (`dl-line`, `dl-poly`, `dl-rect`, `dl-circle`, `dl-arc`, `dl-dot`, `dl-solid3`, `dl-text`) and dimensions via `command "_.DIMLINEAR"` (`dl-dim-h`, `dl-dim-v`) exactly as shown in `02_GOLD_REFERENCE_45m_PSC_L_GIRDER_CODE.txt`!

---

## 6. Mandatory Visual Quality Checklist Before Giving Code to Kapil Sir

1. **Command Banner Printed on `APPLOAD`:** End the file with:
   ```lisp
   (defun c:DLSD () (c:<CMD>))
   (princ "\n[Design Line Smart Bridge] Loaded <Component Title>. Type <CMD> or DLSD to draw.\n")
   (princ)
   ```
2. **Zero Diagonal Crossing Leaders:** Left-margin callout bubbles MUST connect ONLY to bars on the left side (`x <= cx`), and right-margin bubbles ONLY to bars on the right side (`x >= cx`), using clean horizontal shelves into the bubble edge (`bx +/- r`).
3. **Readable Section Thickness:** Never draw a `200–300 mm` slab at `1:75` (`< 4 mm` tall) without an enlarged `1:15` or `1:20` cross-section where top & bottom reinforcement mats, crank bends, chairs, and slab thickness dimension (`220` / `250` mm) are unmistakably legible!
4. **SP:34 Plan Detailing:** In Plan views of slabs, footings, box culverts, and pile caps, draw **1 bold representative bar + 1 perpendicular distribution extent line with end ticks/arrows + label** per bar mark (e.g. `SL1 T12 @ 150 c/c B1`), NOT 50 overlapping parallel red lines!
5. **Zero Word Truncation:** Wrap long titles cleanly at word spaces — never cut `"BARRIER"` into `"BARRIE"` or `"AUTHORITY"` into `"AUTHORI"`.
