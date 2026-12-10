# App ↔ Skill Handover Contract (`schema_version = "1.0"`)

This document is the **single source of truth** shared between:
1. **`Design Line Smart Bridge` (App)** — exports `Bridge_Handover_Pack.zip` containing `01_3D_BIM/Bridge_3D_BIM.dxf` + `02_Master_Handover/bridge_3d_handover.json` + `03_MIDAS_Raw/` + `04_Imported_3D_LSP/`.
2. **`bridge-gfc-suite` (Portable Skill for Antigravity, Claude Code & future In-App Agent)** — consumes the pack and produces verified 2D GFC Drawings (`.LSP`/`.DXF`/White `.PDF`/BBS), 4-Volume Consultant Design Reports (`.DOCX`/`.PDF`), and 3D/BBS-Synced Detailed Estimates (`.XLSX`/`.PDF`).

---

## 1. Units & Sign Conventions (Mandatory — Never Mix)
- **3D DXF Coordinates:** `mm` (`$INSUNITS = 4`), Bridge longitudinal axis along `+X`, transverse width along `Y` (`0` = deck centerline), vertical elevation along `+Z`.
- **JSON Geometry:** Explicit unit suffixes on every key (`_m`, `_mm`, `_deg`, `_pct`, `_cum`, `_sqm`, `_rm`).
- **Forces & Moments:** `kN`, `kN·m`, `kPa`, `MPa`, `MT` (Metric Tonne = `1000 kg`), `mm²`. *(When consultant tables display tonnes `T`, convert explicitly via `1 T = 9.81 kN` or `10 kN` as stated in table header.)*
- **Stresses:** Compression negative (`-MPa`) in MIDAS fiber stress tables; positive magnitude (`MPa`) when comparing against allowable `0.48·fck` / `0.50·fci`.

---

## 2. Mandatory Directory Layout of `Bridge_Handover_Pack.zip`

```text
Bridge_Handover_Pack/
├── 01_3D_BIM/
│   ├── Bridge_3D_BIM.dxf              # 1:1 mm Pure 3D Concrete + Active/Imported Rebar BIM
│   └── Bridge_3D_Concrete_Only.dxf    # Lightweight 1:1 mm Pure 3D Concrete Model (Primary source for True 3D-DXF GAD!)
├── 02_Master_Handover/
│   └── bridge_3d_handover.json        # Strict schema v1.0 (this contract)
├── 03_MIDAS_Raw/
│   ├── run_summary.json               # Exact live MIDAS Civil NX run snapshot
│   ├── model.mct                      # Optional MIDAS MCT text deck
│   └── eigenvalue.out                 # Optional Lanczos modal summary
└── 04_Imported_3D_LSP/                # Optional user-imported 3D component .lsp templates
    └── *.lsp
```

---

## 3. Required Top-Level Keys of `bridge_3d_handover.json`

| Key | Required | Purpose | Consumed By |
|---|:---:|---|---|
| `schema_version` | Yes (`"1.0"`) | Contract version lock | `validate_handover.py` |
| `bridge_family` | Yes (all 12+ types: `psc_igirder`, `rcc_tbeam`, `rcc_solid_slab`, `psc_box_girder`, `rcc_box_culvert`, `steel_plate_girder`, `steel_box_girder`, `steel_truss`, `bowstring_arch`, `extradosed`, `cable_stayed`, `suspension`, or custom) | Selects template / dynamic 3D-BIM drawing pipeline & IRC drafting rules | All Skill engines |
| `component_shapes` | Recommended | Active 3D component shapes (footings, curved/chamfered caps, splayed/cantilever/Box-U wing walls, slope ratio, cutwaters) synced 1:1 with `Bridge_3D_Concrete_Only.dxf` | 3D-Concrete GAD + Report + BOQ |
| `project_meta` | Yes | Title block, Cover pages, Headers, Drg Prefix | Drawings + Report + BOQ |
| `geometry_3d` | Yes | Exact spans, cross-section, girder, abutment, pier, foundation, hydraulics/levels | Drawings + Report + BOQ |
| `materials_and_soil` | Yes | `fck`, `fyk`, LRPC `fpu`, exposure, covers, soil `φ/δ/μ/SBC`, seismic `Z/I/R` | Drawings + Report + BOQ |
| `pt_tendons` | Yes (PSC) | Cable count, strands, profile ordinates `(x,y,z)`, jacking/losses/elongation | `S04/S05` + Vol 1 Report + BOQ |
| `rebar_3d` | Yes | Active component rebar schedules, bar marks, imported `.lsp` overrides | `S05–S09, SUB02–03, FDN01` + BBS + BOQ |
| `midas_analysis` | Yes | Complete live MIDAS Civil NX forces, CS1–CS5 stresses, Outer/Inner girder stations, `B1..Bn` bearing schedule, modal/seismic, substructure envelopes, `segment_ast_audit`, checks | `S10` + All 4 Report Volumes |
| `estimate_inputs` | Yes | 3D BIM concrete volumes, shuttering, HYSD/PT weights, ancillary items, SOR schedule & rates | Detailed Estimate & BOQ |
| `artifacts` | Yes | Relative paths to `Bridge_3D_BIM.dxf`, MIDAS raw files, imported `.lsp`s | `validate_handover.py` + Report Appendices |

---

## 4. Non-Negotiable Cross-Document Sync Rules (QA Gates)

1. **Gate 0 (Schema & Data Integrity):** `validate_handover.py` must return `ok = true` before any deliverable is generated. Zero silent fallback to fake/placeholder project names (`KOTLI`, `KATRA`, `REASI J&K`, `ALI/HT/AK` must NEVER leak into another project!).
2. **Gate 1 (CAD Integrity):** Every generated `.lsp` must compile to R2018 `.dxf` with **`audit_errors == 0`**, `(setvar "LWDISPLAY" 0)`, and valid White A1 `.pdf`.
3. **Gate 2 (100% Bar-Mark ↔ Bar-Shape Table Parity — `K-139`):** On every reinforcement sheet, `set(view_callout_bar_marks) == set(schedule_bar_marks)` (no orphan bubble marks, no unscheduled bars) and every bar mark shows matching `DIA`, `SPACING/NOS.`, and vector `IS:2502` shape.
4. **Gate 3 (Cross-Document Quantity Sync):**
   - `Total Concrete Volume` in **3D BIM** == **Design Report Summary** == **Detailed Estimate BOQ** (within `≤ 0.5%`).
   - `Total HYSD Steel & PT Strand Tonnage` in **Master BBS (Drawings)** == **Design Report** == **Detailed Estimate BOQ** (exact `1:1` match!).
   - `Bearing Schedule (B1..Bn SLS/ULS)` in **Drawing `S10`** == **Vol 3 Bearing Report** == **MIDAS `midas_analysis.bearing_schedule`**.
5. **Gate 4 (Visual Zoom Gate):** Render high-DPI PNG previews of key sheets (`S01`, `S06`, `S10`, `SUB02`, `GAD01`, `FDN01`) and report pages for visual inspection before sign-off.
