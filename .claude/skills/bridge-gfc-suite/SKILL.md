---
name: bridge-gfc-suite
description: >-
  Complete Indian Bridge Engineering GFC Production Suite (Phase 1: PSC I-Girder, Bridge-Domain Only).
  Takes a Design Line Smart Bridge Handover Pack (3D BIM .dxf + bridge_3d_handover.json +
  complete live MIDAS Civil NX analysis) and deterministically generates, verifies, and visually
  audits: (1) Bridge 2D GFC AutoLISP Drawings (.lsp + .dxf + White A1 .pdf + IS:2502 BBS with
  100% View Bar-Mark <-> Bar-Shape Table parity, both full 16-sheet pack and dynamic 3D-BIM sliced
  bridge sheets), (2) Learnable & Reusable Sample Drawing Style Profiles (styles/STYLE_INDEX.json),
  (3) 4-Volume + Merged Consultant Design Calculation Report (.docx + .pdf per IRC:6/IRC:112/IRC:78/IRC:83),
  and (4) 3D/BBS-Synced Detailed Estimate & BOQ (.xlsx + .pdf). Works identically in Antigravity and Claude Code.
---

# Bridge GFC Suite (`bridge-gfc-suite`) — Cross-Agent Bridge Engineering Skill

> **Compatible Runtimes:** Google Antigravity (`agy`), Claude Code, and any future in-app agentic runner.
> **Strict Bridge Scope Only (`K-142`):** Dedicated **exclusively** to Bridge Engineering drawings, design reports, and bridge BOQ estimates. Never use for non-bridge architectural/mechanical drawings.
> **Learnable Drawing Style Library (`K-142`):** Extracts, saves, and reuses Named Drawing Style Profiles (`<SKILL_DIR>/styles/<style_id>/`) from user-provided sample bridge drawings (`.pdf`, `.dxf`, `.lsp`, `.png`/`.jpg`) and applies any saved style on request (`--style <style_id>`).
> **Consultancy Identity Only:** Outputs carry `project_meta.consultant_name` (default: `DESIGN LINE CONSULTANCY SERVICES`). Never leak reference strings (`KOTLI`, `KATRA`, `REASI J&K`, `ALI/HT/AK`) or any unrelated government office identity.

---

## Inputs Expected From User (Exported by `Design Line Smart Bridge` App)

Locate or extract a `Bridge_Handover_Pack` conforming to [HANDOVER_CONTRACT_v1.md](./HANDOVER_CONTRACT_v1.md):
- `01_3D_BIM/Bridge_3D_BIM.dxf` — 1:1 mm Pure 3D Concrete `MESH` + Active/Imported 3D `POLYLINE` Rebar BIM
- `02_Master_Handover/bridge_3d_handover.json` — Strict `schema_version = "1.0"` JSON (Geometry, Hydraulics, Soil, PT Tendons, Active Rebar, Complete Live MIDAS Civil NX Results, Quantities, SOR Schedule)
- `03_MIDAS_Raw/` — `run_summary.json`, `model.mct`, `eigenvalue.out`
- `04_Imported_3D_LSP/` — Optional user-imported 3D component `.lsp` files

*(If only a raw MIDAS run folder is provided, run `scripts/build_handover_from_midas_run.py` first.)*

---

## Saving & Using Sample Bridge Drawing Styles (`K-142`)

Read [references/BRIDGE_DRAWING_AND_STYLE_PLAYBOOK.md](./references/BRIDGE_DRAWING_AND_STYLE_PLAYBOOK.md) whenever the user provides sample drawings or requests a specific drawing style or custom bridge view.

1. **Learn & permanently save a style from user sample drawing(s):**
   ```bash
   python "<SKILL_DIR>/scripts/style_profile_manager.py" learn "<SAMPLE_PDF_DXF_LSP_OR_FOLDER>" --id "<style_id>" --name "<Style Name>"
   ```
   *(Inspect saved `styles/<style_id>/reference_sheet.png` & `reference_titleblock.png` with your vision tool to verify layout, bubble shape, and titleblock geometry.)*
2. **List / switch saved styles:**
   ```bash
   python "<SKILL_DIR>/scripts/style_profile_manager.py" list
   python "<SKILL_DIR>/scripts/style_profile_manager.py" set-default "<style_id>"
   ```
3. **Compose any bridge drawing (`gad`, `superstructure_girder`, `pt_cable_profile`, `deck_slab`, `cross_girder_diaphragm`, `bearings_and_pedestals`, `substructure_abutment`, `substructure_pier`, `foundation`, `bridge_appurtenances`, `custom_bridge_section`) directly from 3D BIM in ANY saved style (`K-141` + `K-142`):**
   ```bash
   python "<SKILL_DIR>/scripts/compose_bridge_lsp_sheet.py" "<PACK>/01_3D_BIM/Bridge_3D_BIM.dxf" "<OUT>/Custom_Sheets" \
     --handover "<PACK>/02_Master_Handover/bridge_3d_handover.json" \
     --type superstructure_girder \
     --style "<style_id>"
   ```

---

## Mandatory 5-Stage Complete Deliverable Procedure (NEVER Skip a Gate!)

Let `<SKILL_DIR>` be this skill folder, `<PACK>` be the `Bridge_Handover_Pack` directory, and `<OUT>` be the project output folder.

### Stage 0 — Contract & Data Integrity Gate (`validate_handover.py`)
```bash
python "<SKILL_DIR>/scripts/validate_handover.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json"
```
- **Hard Stop:** Do NOT proceed if `"ok": false`.

### Stage 1 — 2D GFC Drawing Pack (`scripts/build_psc_gfc_pack.py`)
```bash
python "<SKILL_DIR>/scripts/build_psc_gfc_pack.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/01_GFC_Drawings" --theme white --style "<optional_style_id>"
```
- Produces `S01..S10`, `SUB01..SUB03`, `GAD01..GAD02`, swappable `FDN01` (`.lsp` + R2018 `.dxf` + White A1 `.pdf`), `AUTO_PLOT_PDF.lsp`, and `00_MASTER_BBS_SCHEDULE.json/.csv`.
- For non-45m spans, imported custom 3D `.lsp` rebar cages, or additional bridge section requests, also run `scripts/compose_bridge_lsp_sheet.py` with `--style "<style_id>"`.

### Stage 2 — 4-Volume + Merged Consultant Design Report (`scripts/build_consultant_report.py`)
```bash
python "<SKILL_DIR>/scripts/build_consultant_report.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/02_Design_Report" --bbs "<OUT>/01_GFC_Drawings/00_MASTER_BBS_SCHEDULE.json"
```

### Stage 3 — 3D & BBS-Synced Detailed Estimate & BOQ (`scripts/build_boq_estimate.py`)
```bash
python "<SKILL_DIR>/scripts/build_boq_estimate.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>/03_Estimate_BOQ" --bbs "<OUT>/01_GFC_Drawings/00_MASTER_BBS_SCHEDULE.json"
```

### Stage 4 — Mandatory 4-Gate Quality Audit + Vision Self-Inspection (`scripts/qa_gate_verify.py`)
```bash
python "<SKILL_DIR>/scripts/qa_gate_verify.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>"
```
- Verifies Gate 1 (`0` DXF errors, `LWDISPLAY=0`, clean titleblock), Gate 2 (`100%` View Bar-Mark ↔ Bar-Shape Table parity), Gate 3 (Drawings ↔ Report ↔ BOQ quantity/force sync), and Gate 4 (Visual PNG plates — **must inspect plates via Vision tool** before delivery!).

---

## Hard Engineering Rules (Never Violate)
1. **Bridge-Only Guard:** Reject non-bridge drawing requests immediately (`validate_bridge_drawing_scope`).
2. **Never fabricate MIDAS forces, bearing reactions, or SOR rates.**
3. **Read [references/BAR_PARITY_AND_CAD_STANDARDS.md](./references/BAR_PARITY_AND_CAD_STANDARDS.md)** and **[references/BRIDGE_DRAWING_AND_STYLE_PLAYBOOK.md](./references/BRIDGE_DRAWING_AND_STYLE_PLAYBOOK.md)** before customizing `.lsp` sheets or styles.
