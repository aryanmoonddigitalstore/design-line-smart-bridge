---
name: bridge-gfc-suite
description: Complete Self-Contained Indian Bridge Engineering GFC, GAD, Report & BOQ Production Suite (All 12+ Bridge Types, Bridge-Domain Only). Takes a Design Line Smart Bridge Handover Pack (3D Concrete & Rebar BIM .dxf + bridge_3d_handover.json + optional MIDAS Civil NX analysis), converses interactively with the engineer like a Senior Bridge Consultant, applies bundled IRC/IS:2502/SP:34/MoRTH drafting rules & Knowledge Base, learns & saves any new drawing template style on request, generates True 3D-Concrete-DXF GADs & Style-Driven 2D GFC AutoLISP Drawings (.lsp + .dxf + White .pdf + 100% view-synced IS:2502 BBS), 4-Volume Consultant Design Calculation Reports (.docx + .pdf), and 3D/BBS-Synced BOQ Estimates (.xlsx + .pdf). 100% standalone & portable for any AI agent.
---

# Bridge GFC Suite (`bridge-gfc-suite` — All 12+ Bridge Types, Standalone Edition)

This skill is a **100% self-contained, deterministic Indian Bridge Engineering production suite** packaged with all Python engines, drawing style profiles, extensible IRC/IS drafting rules, and the complete Indian Bridge Engineering Knowledge Base (`IRC:5`, `IRC:6-2017`, `IRC:22/24`, `IRC:78/83`, `IRC:112-2020`, `IRC:SP:114`, `IS:2502`, `SP:34`, `MoRTH`, `Haryana HSR Ch.27`, `J&K JKSOR`, all 12 bridge-type manuals, and MIDAS Civil NX references).

> **Strict Bridge-Domain Scope:** Exclusively for Bridge Engineering drawings, reports, and estimates (`gad`, `superstructure_girder`, `pt_cable_profile`, `deck_slab`, `cross_girder_diaphragm`, `bearings_and_pedestals`, `substructure_abutment`, `substructure_pier`, `foundation`, `bridge_appurtenances`, `custom_bridge_section`). Reject non-bridge requests (houses, buildings, mechanical parts, logos).

---

## 0A. PRIMARY ARCHITECTURE — Template-Fill-First Mode (`K-154`, HIGHEST PRIORITY!)

**Raw 3D-to-2D slicing NEVER replaces a verified consultant 2D AutoLISP drawing template!**
1. **Check `selected_drawing_template_pack` in `bridge_3d_handover.json` AND `05_Ready_Made_LSP_Templates/` FIRST:**
   - For **PSC I-Girder (`psci`)** bridges, the Design Line Smart Bridge App **default-selects** the unified **`PSC_CONSULTANT_15SHEET_STD`** pack (**16 Ready-Made Consultant `.lsp` Templates**: `GAD01`, `GAD02`, `S01..S10`, `SUB01..SUB03`, `FDN01` + `TEMPLATE_PACK_MANIFEST.json`, linked 1:1 with Rebar Studio defaults **`PI-01`, `SL-06`, `CG-01`, `CG-03`, `AB-01`, `OF-01`** using identical bar mark names!) and bundles them directly inside `Bridge_Handover_Pack/05_Ready_Made_LSP_Templates/`.
   - **1:1 Template-Name & Bar-Mark Routing (`K-155`):** Always inspect `active_component_templates`, `complete_bar_schedule_by_sheet`, and `gad_lsp_patch_inputs` in `bridge_3d_handover.json`. Every default App 3D template carries its exact `template_id`, `template_name`, `linked_lsp_templates`, and 1:1 identical LSP bar marks (`PI-01` → `S06` `a1..k1a, m1`; `SL-06` → `S07` `d1..d8`; `CG-01` → `S08` `c1..c6, m2`; `CG-03` → `S09` `i1..i5`; `AB-01` → `SUB02/03` `s1..s4, c1..c5, d1..d8, p1..p3`; `OF-01` → `FDN01` `f1..f7, s1`). If the user ever changes a default template (`user_overridden == true`), `TEMPLATE_PATCH_REPORT.json` flags `template_changed_by_user: true` so the Skill never silently mismatches!
   - **Rule (`layout_immutable: true`):** NEVER redraw, overwrite, or replace those ready-made `.lsp` templates by slicing 3D geometry! **Fill/patch ONLY the pre-known project specifications** via `scripts/build_psc_gfc_pack.py`:
     - Titleblock (`project_title`, `client_name`, `consultant_name`, `chainage_km`, `drawing_prefix`, `issue_date`, `drg_no`),
     - GAD & Structural `*DL_PARAMS*` (`gad_lsp_patch_inputs`: spans, deck/carriageway width, girder count/spacing/depth/flange/web, footing toe/heel/width/depth, levels `FRL/GL/HFL/SCOUR/FDN`, SBC, grades, seismic zone),
     - Bar Schedules `*DL_BARS*` (`complete_bar_schedule_by_sheet`: 1:1 exact bar marks `dia`, `spacing`, `nos`, `cut_length_mm`),
     - Live MIDAS/Stage-1 Bearing Forces (`S10`) & `S06` Reference Drawing Numbers.
   - Run `build_psc_gfc_pack.py` directly on the handover pack — it reads `05_Ready_Made_LSP_Templates/`, applies the exact surgical patches, compiles all 16 sheets (`0` DXF errors), and outputs **`TEMPLATE_PATCH_REPORT.json`** + `MASTER_BBS.json/csv`!
2. **When to Use 3D-Concrete-DXF GAD / 3D-BIM Composer (`compose_a3_gad_elev_halfplan.py` / `compose_tbeam_lgirder_rf.py` / `compose_bridge_lsp_sheet.py`):**
   - Use ONLY when `selected_drawing_template_pack.mode != "template_fill_first"` (e.g., bridge families that do not yet have a ready-made 15-sheet `.lsp` pack, or when the user explicitly requests a custom 3D-projected GAD or new template style).

---

## 0B. Zero-Rebar Demand-Driven 2-Stage GFC, Report & Estimate Architecture (`Schema v1.2` — `K-168..K-171`)

When `bridge_3d_handover.json` uses **`schema_version: "1.2"`** (with `rebar_3d: {}` empty, **`00_CLIENT_AI_MASTER_INSTRUCTIONS.md`**, **`01_3D_BIM/Bridge_3D_Concrete_Only.dxf`**, **`component_registry_mm`**, **`segment_steel_demand`**, and **`05_Report_and_Estimate_Material/`**):
0. **Read `00_CLIENT_AI_MASTER_INSTRUCTIONS.md` FIRST & Brief the Client Clearly:**
   - Act as the Client's Senior Bridge Consultant: first summarize the bridge configuration, active (`present: true`) vs skipped (`present: false`) components, RLs, MIDAS/IRC structural safety (`Mu`, `Vu`, deflection, `D/C`, bearing loads), and the **strict 2-Stage plan** in plain English / Hindi / Hinglish.
1. **Zero 3D Rebar Required from the App:** The App + MIDAS Civil NX supply ONLY:
   - `Bridge_3D_Concrete_Only.dxf` (`1:1 mm` 3D concrete & bearing solids),
   - `component_registry_mm` (`present: true/false`, exact `variant`, and `1:1 mm` dimensions/profiles/covers for every bridge component — superstructure girders, deck slab, wall/box-U abutment + bearings + stoppers, open sloped raft, circular/wall pier, tapered cantilever pier cap, multi-pile bored pile cap, etc.), and
   - `segment_steel_demand` (per-component, per-segment **`ast_safe_...`** from MIDAS Civil NX `BEAMFORCE` / IRC:6 load combinations AND **`ast_min_...`** from IRC:112-2020 / IRC:78 minimum code clauses).
2. **STAGE 1 (ALWAYS FIRST) — Resolve Cover-Locked Rebar, Match Sample Drawing & Output `00_MASTER_DRAWING_BBS.json`:**
   ```bash
   python "<SKILL_DIR>/scripts/compose_consultant_gad_sh1.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/01_GFC_Drawings"
   python "<SKILL_DIR>/scripts/demand_driven_gfc_engine.py" \
     "<PACK>" "<OUT>/01_GFC_Drawings" --style "<style_id>"
   ```
   - Automatically skips absent components (`"present": false`, e.g., Pier sheets on single-span bridges) and generates sheets for every active component (`"present": true`).
   - Solves optimal `(dia_mm, spacing_mm / count)` in every segment so `Ast_provided >= max(Ast_safe_load, Ast_code_min)` (`D/C <= 1.0`) with `cut_length_mm` strictly locked inside `concrete_dim - 2*cover + IS:2502 hooks` (`0.0 mm` concrete protrusion!).
   - Prints BOTH the **`IS:2502` Vector Bar Bending Schedule** AND the **`SEGMENT STEEL CHECK (SAFE LOAD vs IRC MIN vs PROVIDED & D/C)`** table on every GFC rebar sheet, plus **`00_MASTER_DRAWING_BBS.json`**, `DEMAND_DRIVEN_GFC_AUDIT.json`, & `MASTER_DEMAND_SIZED_BBS.csv`.
3. **STAGE 2 (STRICTLY AFTER STAGE-1 DRAWINGS & `00_MASTER_DRAWING_BBS.json` EXIST) — Generate Complete Design Report & Complete Cost Estimate Matching Client's Sample Report & Sample Estimate:**
   - Read `05_Report_and_Estimate_Material/REPORT_CALCULATION_MATERIAL_EXPLAINED.md` + `ESTIMATE_MEASUREMENT_AND_SOR_MATERIAL.md` + `00_MASTER_DRAWING_BBS.json` (`--bbs`), and run/adapt `scripts/build_consultant_report.py` and `scripts/build_boq_estimate.py` so Concrete (`m³`) and Drawing HYSD Steel (`MT`) match 100.00% across Drawings, Report, and BOQ!

---

## 0. Mandatory Interactive Consultant Conversation Protocol (DO NOT SKIP!)

**Never blindly batch-dump 16 drawings + 4 reports without first talking to the user like a Senior Indian Bridge Consultant!** Follow this crisp 3-phase conversation workflow:

### Phase A — Inspect the Handover Pack & Present a Concise Technical Intake Summary
1. Run **Gate 0 Validation** first:
   ```bash
   python "<SKILL_DIR>/scripts/validate_handover.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json"
   ```
2. Run **Style & Rules Check**:
   ```bash
   python "<SKILL_DIR>/scripts/style_profile_manager.py" list
   python "<SKILL_DIR>/scripts/drafting_rules_engine.py" rules-for <bridge_family> gad
   ```
3. Briefly report back to the user in plain engineering language:
   - Detected Bridge Family, Span Arrangement, Deck Width, Component Shapes (footing profile, cap profile, wing/return wall layout), Crossing Mode (River/HFL vs Dry), and MIDAS Live FEA status (`verified` vs `Stage-1 analytical`).
   - Highlight any `warnings` (e.g., component combination warnings or missing live MIDAS run).

### Phase B — Focused Interactive Clarifying Questions (Ask ONLY What Is Not Already Specified!)
Before generating final deliverables, confirm the user's preferences concisely (in one clean message):
1. **Deliverables Scope:** Full Suite (GFC Drawings + 4-Vol Design Report + Detailed BOQ), OR specific drawings only (e.g., GAD only, Abutment/Pier/Girder GFC only, Report only, BOQ only)?
2. **Drawing Template Style:** Choose one of the **saved styles** from `styles/STYLE_INDEX.json` (e.g. `design_line_consultant_a1` full bottom-strip, `irc_morth_right_strip_a1` MoRTH/PWD right-tower with hex tags, `consultant_sample_learned_a1`), **OR** share any sample drawing (`.pdf`, `.dxf`, `.lsp`, `.png`/`.jpg`) so the skill can **learn & permanently save a brand-new template style** on the spot!
3. **Sheet Size & Tables Preference:** Sheet size (`A1` standard GFC, `A3` compact review GAD, `A0` long multi-span) and whether Salient Features / BBS / General Notes tables should be **ON** (`--tables on`) or **OFF** (`--tables off` / `--no-tables`)?
4. **Project Titleblock, SOR & Special Site Rules:** Confirm Client, Project Title, Chainage, Drawing Prefix, SOR (`haryana_hsr_ch27` / `jk_jammu_sor_2022_24` / custom rates), and any extra state/PWD drafting rules the user wants applied or permanently saved!

*(If the user explicitly says "run everything with defaults" or already gave all parameters, skip redundant questions and proceed directly to Phase C!)*

### Phase C — Stage-1 Preview Check-In Gate (Inspect Before Full Batch!)
1. Generate **Sheet 1 (True 3D-Concrete-DXF GAD)** first in the user's chosen style & paper size.
2. **Inspect the generated `*_WHITE_PLOT.png` with your Vision tool** to verify zero text overlaps, crisp 3D concrete shapes (sloped footings, curved caps, cutwaters, splayed/cantilever wing walls), RL datum ticks, Half-Top/Half-Sectional Plan alignment, and titleblock cleanliness.
3. Show the user a concise preview summary (scale, style, levels, component shapes verified) and proceed to full GFC Drawing Pack + 4-Volume Report + BOQ + 4-Gate QA once aligned!

---

## 1. True 3D-Concrete-DXF GAD Generation (Zero Hardcoded Flat Rectangles!)

Because the Smart Bridge app exports true 3D concrete meshes (`Bridge_3D_Concrete_Only.dxf` & `Bridge_3D_BIM.dxf`), **ALWAYS generate GAD drawings directly from the 3D Concrete DXF** using `compose_a3_gad_elev_halfplan.py` (which uses clean feature + silhouette 3D mesh projection AND overlays IRC:5 / IRC:78 / IRC:83 drafting rules from `drafting_rules_engine.py`):

```bash
python "<SKILL_DIR>/scripts/compose_a3_gad_elev_halfplan.py" \
  "<PACK>/01_3D_BIM/Bridge_3D_Concrete_Only.dxf" \
  "<PACK>/02_Master_Handover/bridge_3d_handover.json" \
  "<OUT>/01_GFC_Drawings" \
  --style "<style_id>" \
  --paper A1 \
  --tables on
```
- **A3 Clean Table-Free GAD (Elevation + Half-Top / Half-Sectional Plan):** `--paper A3 --tables off --no-section`
- **A1 Full Consultant GAD (Elevation + Half-Top/Half-Sectional Plan + Cross-Section + Salient Features + IRC Notes):** `--paper A1 --tables on --include-section`
- Works identically across **ALL 12+ bridge types** (`psc_igirder`, `rcc_tbeam`, `rcc_solid_slab`, `psc_box_girder`, `rcc_box_culvert`, `steel_plate_girder`, `steel_box_girder`, `steel_truss`, `bowstring_arch`, `extradosed`, `cable_stayed`, `suspension`) and **ANY saved or newly learned style**!

---

## 2. Beyond Raw 3D Slicing — Extensible IRC Drafting Rules & Knowledge Base

Slicing 3D concrete and rebar alone is **never enough** for a professional Indian GFC/GAD drawing. Before drafting or answering design questions, ALWAYS consult:
1. **Machine-Readable Extensible Drafting Rules Engine (`scripts/drafting_rules_engine.py` + `rules/DRAFTING_RULES_INDEX.json`):**
   - Automatically supplies exposure-class clear covers (IRC:112 Table 14.2), `Ld` lap/development factors by concrete & steel grade, seismic `135°` hook & confinement rules (IRC:SP:114), GAD datum/HFL/weep-hole/bearing-articulation rules, and bridge-type specific General Notes!
   - **Continuously Grow for New Rules & Future Bridge Types on User Request:**
     ```bash
     # Query active rules & auto-generated General Notes
     python "<SKILL_DIR>/scripts/drafting_rules_engine.py" rules-for <bridge_type> <gad|rebar>
     python "<SKILL_DIR>/scripts/drafting_rules_engine.py" general-notes "<PACK>/02_Master_Handover/bridge_3d_handover.json" --drawing-type gad

     # Permanently acquire & save a new drafting rule from the user or new code circular
     python "<SKILL_DIR>/scripts/drafting_rules_engine.py" add-rule \
       --category gad --id GAD-PWD-07 --code "IRC:5 / Haryana PWD" \
       --title "Approach Wearing Coat Taper" \
       --rule "Show 65mm composite wearing coat transitioning smoothly across strip-seal joint onto approach slab."

     # Permanently register a new future bridge type
     python "<SKILL_DIR>/scripts/drafting_rules_engine.py" add-bridge-type \
       --id balanced_cantilever --name "Balanced Cantilever PSC Box" \
       --min-span 60 --max-span 220 --prestressed \
       --codes "IRC:5,IRC:6-2017,IRC:112-2020,IRC:78-2014,IRC:83" \
       --note "SEGMENTAL CAST-IN-SITU CANTILEVER CONSTRUCTION WITH FORM TRAVELLER & CONTINUITY TENDONS."
     ```
2. **Complete Bundled Bridge Engineering Knowledge Base (`knowledge_base/` + `knowledge_base/KB_INDEX.json`):**
   - `knowledge_base/01_indian_bridge_codes/` — `IRC:5`, `IRC:6-2017`, `IRC:22/24`, `IRC:78/83`, `IRC:112-2020`, `IRC:SP:114 / IS:2502 / SP:34`
   - `knowledge_base/02_bridge_types_12/` — Complete sizing & design guides for all 12 bridge families
   - `knowledge_base/03_sor_and_costing/` — Haryana HSR Ch. 27 & Jammu/Kashmir JKSOR rates
   - `knowledge_base/04_drafting_and_rebar_rules/` — 3D-to-2D GFC, Rebar Detailing & Report standards
   - `knowledge_base/05_midas_and_fea/` — MIDAS Civil NX API, Error Atlas, Closed-Loop Playbook & Soil-Structure Interaction

---

## 3. Learnable & Reusable Template Style Library (Saved Styles + Learn New Styles on Request)

Any drawing — GAD or Rebar GFC — can be generated in **any saved style** OR a **brand-new style learned from user sample drawings**:
```bash
# List all saved styles
python "<SKILL_DIR>/scripts/style_profile_manager.py" list

# Learn & permanently save a new template style from user sample (.pdf, .dxf, .lsp, .png/.jpg, or folder)
python "<SKILL_DIR>/scripts/style_profile_manager.py" learn "<SAMPLE_PATH>" \
  --id "<new_style_id>" --name "<Display Name>" --paper auto --layout auto --bubble auto --arrow auto

# Clone & customize an existing style (e.g. create an A3 review variant of a saved A1 style)
python "<SKILL_DIR>/scripts/style_profile_manager.py" clone design_line_consultant_a1 \
  --id design_line_review_a3 --name "Design Line Review A3" --paper A3

# Switch default style
python "<SKILL_DIR>/scripts/style_profile_manager.py" set-default "<style_id>"
```
- After `learn`, inspect `styles/<new_style_id>/reference_sheet.png` and `reference_titleblock.png` with Vision and apply `--layout`, `--bubble`, or `--arrow` refinements if needed so the learned style matches the user's sample 100%.

---

## 4. Full Deterministic Production Pipeline (All 4 Stages)

### One-Command Full Run (Any Bridge Type & Any Saved Style)
```bash
python "<SKILL_DIR>/scripts/run_complete_suite.py" \
  "<PACK>/02_Master_Handover/bridge_3d_handover.json" \
  "<OUT>/Deliverables" \
  --style "<style_id>"
```

### Individual Stage Engines
1. **Stage 1A — Complete Multi-Bridge 2D GFC Pack (`.lsp` + `.dxf` + White `.pdf` + Master BBS):**
   ```bash
   python "<SKILL_DIR>/scripts/build_psc_gfc_pack.py" \
     "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/01_GFC_Drawings" --style "<style_id>"
   ```
   - For `psc_igirder`: generates True 3D-Concrete-DXF `GAD00` + full 16-sheet PSC pack (`S01..S10`, `SUB01..03`, `GAD01..02`, `FDN01`).
   - For ALL other bridge families (`rcc_tbeam`, `rcc_solid_slab`, `psc_box_girder`, `rcc_box_culvert`, `steel_plate_girder`, `steel_box_girder`, `steel_truss`, `bowstring_arch`, etc.): automatically builds the full Dynamic 3D-BIM sliced sheet set (`GAD01` + `SUP01` + `DCK01` + `SUB01` + `PIER01` + `FDN01`) in the chosen `--style`!
2. **Stage 1B — Any Custom Bridge Component / Plane-Cut Sheet in Any Saved Style & Paper:**
   ```bash
   python "<SKILL_DIR>/scripts/compose_bridge_lsp_sheet.py" \
     "<PACK>/01_3D_BIM/Bridge_3D_BIM.dxf" "<OUT>/Custom_Sheets" \
     --handover "<PACK>/02_Master_Handover/bridge_3d_handover.json" \
     --type <gad|superstructure_girder|pt_cable_profile|deck_slab|substructure_abutment|substructure_pier|foundation|custom_bridge_section> \
     --style "<style_id>" --paper A1
   ```
3. **Stage 2 — 4-Volume + Merged Consultant Design Calculation Report (`.docx` + `.pdf`):**
   ```bash
   python "<SKILL_DIR>/scripts/build_consultant_report.py" \
     "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/02_Design_Report" \
     --bbs "<OUT>/01_GFC_Drawings/00_MASTER_BBS_SCHEDULE.json"
   ```
4. **Stage 3 — 3D & Master-BBS-Synced Detailed Estimate & BOQ (`.xlsx` + `.pdf`):**
   ```bash
   python "<SKILL_DIR>/scripts/build_boq_estimate.py" \
     "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/03_Estimate_BOQ" \
     --bbs "<OUT>/01_GFC_Drawings/00_MASTER_BBS_SCHEDULE.json"
   ```
5. **Stage 4 — Mandatory 4-Gate QA Verifier & Visual Audit Plates:**
   ```bash
   python "<SKILL_DIR>/scripts/qa_gate_verify.py" \
     "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/Deliverables"
   ```

---

## 5. Non-Negotiable Quality Gates (Zero Compromises!)
1. **Zero Reference Leaks:** NEVER leak `KOTLI`, `KATRA`, `REASI J&K`, `Fe-415`, `DRAWING NO.------`, or `ALI/HT/AK` into any project.
2. **Zero DXF Audit Errors & Crisp Lineweights:** Every `.lsp` compiles with `dxf_errors == 0` and `(setvar "LWDISPLAY" 0)`.
3. **100% View Bar-Mark ↔ IS:2502 Bar-Shape Table Parity (`K-139`):** Every bar mark bubble in any view matches the sheet BBS schedule (`uncalled_marks == []`).
4. **Cross-Document Quantity Sync:** Concrete (`m³`), HYSD Steel (`MT`), PT Strands (`MT`), and Bearing Schedule (`B1..Bn`) match 1:1 across 3D BIM, Drawings, 4-Vol Report, and BOQ.
5. **Mandatory Vision Inspection:** ALWAYS inspect rendered `*_WHITE_PLOT.png` / `04_QA_Visual_Audit/QA_*.png` plates with your vision tool before handing deliverables to the user.
