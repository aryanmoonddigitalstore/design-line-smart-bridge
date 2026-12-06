# Bridge Drawing Scope, 3D-BIM Slicing & Saved Style Library Playbook (`K-141` & `K-142`)

## 1. Strict Bridge-Engineering Scope Only (`K-142` Rule 1)

`bridge-gfc-suite` is **exclusively** for **Bridge Engineering GFC / GAD / Component / Reinforcement / Shop Drawings**.
Never generate residential house plans, building floor layouts, mechanical parts, logos, or unrelated civil/architectural drawings with this skill.

### Allowed Bridge Drawing Families (`ALLOWED_BRIDGE_DRAWING_TYPES`)
| `drawing_type` | Engineering Scope |
|---|---|
| `gad` | Bridge General Arrangement Drawing (Plan, Longitudinal Elevation, Typical Cross-Section) |
| `superstructure_girder` | Precast / Cast-in-Situ Girder Dimension & Reinforcement (Elevation + Mid-Span & End-Block Cross-Sections + BBS) |
| `pt_cable_profile` | Post-Tensioned Tendon Profile, Anchorage End-Block, Bursting Helices & Duct Ordinates |
| `deck_slab` | RCC Deck Slab & Crash Barrier Reinforcement Plan + Transverse Cross-Section + BBS |
| `cross_girder_diaphragm` | End / Intermediate Cross-Girder (Diaphragm) & 100T Jacking Pad Details + BBS |
| `bearings_and_pedestals` | POT-PTFE / Elastomeric Bearing Layout, Pedestal Mesh & Seismic Stopper Details |
| `substructure_abutment` | Wall / Cantilever / Counterfort Abutment, Dirt-Wall, Return-Wall & Cap Details + BBS |
| `substructure_pier` | Pier Cap, Pier Shaft / Column, Cutwater & Seismic Plastic-Hinge Confinement + BBS |
| `foundation` | Open Footing / Raft / Pile-Cap & Bored Piles / Well Caisson Plan & Section + BBS |
| `bridge_appurtenances` | Crash Barrier, Approach Slab, Strip-Seal Expansion Joint, Drainage Spout & Wearing Coat |
| `custom_bridge_section` | Any user-specified plane cut (`--axis X|Y|Z --station-mm <val>`) through `Bridge_3D_BIM.dxf` |

---

## 2. Learnable & Switchable Drawing Style Library (`K-142` Rule 2)

Whenever the user shares **sample bridge drawings** (`.pdf`, `.dxf`, `.lsp`, `.png`/`.jpg`, or a folder of sheets) and says *"save this style"* or *"use this sample's style"*, permanently learn and store the style inside `<SKILL_DIR>/styles/<style_id>/`:

### A. Learn & Save a New Style from User Sample Drawings
```bash
python "<SKILL_DIR>/scripts/style_profile_manager.py" learn "<PATH_TO_SAMPLE_FILE_OR_FOLDER>" \
  --id "<style_id>" \
  --name "<Human Readable Style Name>"
```
- Automatically extracts:
  - Physical ISO sheet size (`A0` / `A1` / `A2` / `A3`) & inner/outer border margins (`mm`)
  - Titleblock topology (`bottom_strip` full-width consultant strip vs `right_strip` MoRTH/PWD vertical tower vs `corner_box`)
  - Bar-mark callout shape (`circle` vs `hexagon` vs `pill_box`) and median bubble radius (`mm`)
  - Layer ACI color & ISO lineweight hierarchy, `DIMTXT`, `DIMASZ`, and arrow style (`closed_filled` vs `architectural_tick`)
  - Saves `styles/<style_id>/style_profile.json`, `reference_sheet.png`, `reference_titleblock.png`, and registers `<style_id>` in `styles/STYLE_INDEX.json`.
- **AI Vision Refinement Tip:** After running `learn`, inspect `styles/<style_id>/reference_sheet.png` and `reference_titleblock.png` with your vision tool. If the sample is a raster scan or uses special hexagonal bubbles / architectural ticks, pass `--layout right_strip`, `--bubble hexagon`, or `--arrow architectural_tick` (or refine `style_profile.json`) so the saved profile matches 100%!

### B. List, Inspect, or Switch Default Saved Style
```bash
python "<SKILL_DIR>/scripts/style_profile_manager.py" list
python "<SKILL_DIR>/scripts/style_profile_manager.py" show "<style_id>"
python "<SKILL_DIR>/scripts/style_profile_manager.py" set-default "<style_id>"
```

### C. Pre-Seeded Styles Included Out-of-the-Box
1. **`design_line_consultant_a1`** *(Default)* — Full-width 5-cell bottom consultant titleblock (`[8, 10, 833, 52] mm`), circled bar marks (`R=3.4 mm`), closed-filled arrows, right-column `IS:2502` vector `BAR SHAPE` schedule.
2. **`irc_morth_right_strip_a1`** — Classic IRC / MoRTH / State PWD right-hand vertical tower (`X = 596..831 mm`) stacking BBS + Notes + Bottom-Right Sign-off box, hexagonal bar-mark tags, architectural tick dimensions, royal-blue/crimson palette.

---

## 3. 3-Layer Dynamic 3D-BIM Slice → `.LSP` Sheet Composer (`K-141`)

To generate any bridge component sheet or custom bridge cut directly from `Bridge_3D_BIM.dxf` + `bridge_3d_handover.json` (zero hardcoded coordinates — works for any span, width, or imported 3D `.lsp` rebar cage!) in **any saved style**:

```bash
python "<SKILL_DIR>/scripts/compose_bridge_lsp_sheet.py" \
  "<PACK>/01_3D_BIM/Bridge_3D_BIM.dxf" \
  "<OUT>/Custom_Bridge_Sheets" \
  --handover "<PACK>/02_Master_Handover/bridge_3d_handover.json" \
  --type superstructure_girder \
  --style "<style_id>" \
  --code "S06_GIRDER"
```

### Mandatory Post-Compose Verification
1. Check JSON stdout: `"ok": true`, `"dxf_errors": 0`, and `"uncalled_marks": []` (proving `100%` View Bar-Mark ↔ IS:2502 Bar-Shape Schedule parity).
2. Visually inspect the generated `*_WHITE_PLOT.png` with your image-reading/vision tool before delivering `.lsp` + `.dxf` + `.pdf` to the user!
