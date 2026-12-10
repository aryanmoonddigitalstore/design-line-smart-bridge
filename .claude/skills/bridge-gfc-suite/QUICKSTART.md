# `bridge-gfc-suite` — 60-Second Quickstart for Any AI Agent

This ZIP package (`bridge-gfc-suite.zip`) is **100% self-contained**. Any AI coding/engineering agent (**Google Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor**, **Gemini CLI**, etc.) can unpack this folder and immediately produce Indian IRC/IS/MoRTH bridge drawings, 4-Volume design calculation reports, and 3D/BBS-synced BOQ estimates with **zero external repository dependencies**.

---

## 1. Install Python Dependencies (One-Time)
```bash
pip install -r "<SKILL_DIR>/requirements.txt"
```

## 2. Package Layout (Everything You Need Is Inside)
```text
bridge-gfc-suite/
├── SKILL.md                          # Master instructions & interactive consultant conversation workflow
├── QUICKSTART.md                     # This file
├── HANDOVER_CONTRACT_v1.md           # App <-> Skill handover JSON & 3D DXF contract
├── requirements.txt                  # Exact Python dependencies
├── scripts/                          # ALL 13 standalone Python engines (zero external imports)
│   ├── validate_handover.py          # Gate 0 multi-bridge validator (all 12+ bridge types)
│   ├── drafting_rules_engine.py      # Extensible IRC/IS/MoRTH 2D drafting & annotation rules
│   ├── style_profile_manager.py      # Learn, save, clone, list & switch drawing styles
│   ├── slice_3d_bim_to_views.py      # Clean 3D concrete feature/silhouette projector & rebar slicer
│   ├── compose_a3_gad_elev_halfplan.py # True 3D-Concrete-DXF GAD engine (A3/A1/A0, any style, tables on/off)
│   ├── compose_bridge_lsp_sheet.py   # Dynamic 3D-BIM sliced bridge sheet composer (any saved style)
│   ├── build_psc_gfc_pack.py         # Full multi-bridge GFC drawing pack builder (PSC 16-sh + Dynamic 3D)
│   ├── build_consultant_report.py    # 4-Volume + Merged Consultant Design Report (.docx + .pdf)
│   ├── build_boq_estimate.py         # 3D & BBS-Synced Detailed Estimate & BOQ (.xlsx + .pdf)
│   ├── build_handover_from_midas_run.py # Build handover pack from a raw MIDAS Civil NX run
│   ├── lsp_compiler.py               # Pure-Python AutoLISP -> R2018 DXF -> White PDF/PNG compiler
│   ├── qa_gate_verify.py             # Mandatory 4-Gate QA verifier + visual PNG audit plates
│   └── run_complete_suite.py         # One-command full pipeline orchestrator
├── knowledge_base/                   # Complete Indian Bridge Codes, 12 Bridge Types, SORs & FEA Guides
│   ├── KB_INDEX.json                 # Searchable catalog of all 30 engineering docs
│   ├── 01_indian_bridge_codes/       # IRC:5, IRC:6, IRC:22/24, IRC:78/83, IRC:112, IRC:SP:114, IS:2502, SP:34
│   ├── 02_bridge_types_12/           # Sizing & design manuals for all 12 bridge types
│   ├── 03_sor_and_costing/           # Haryana HSR Ch.27 & Jammu/Kashmir JKSOR rates
│   ├── 04_drafting_and_rebar_rules/  # 3D-to-2D GFC & rebar detailing blueprints
│   └── 05_midas_and_fea/             # MIDAS Civil NX API, Error Atlas, SSI & CIM V210 guides
├── rules/
│   └── DRAFTING_RULES_INDEX.json     # Extensible GAD/Rebar rules (add new rules/bridge types via CLI!)
├── styles/
│   └── STYLE_INDEX.json              # Saved & user-learned drawing template styles
├── templates/                        # Modular AutoCAD .LSP primitives & PSC GFC sheet templates
├── references/                       # Playbooks & 4-Volume report blueprint
└── examples/                         # Ready-to-run sample 45m PSC Handover Pack for self-testing
```

## 3. Fast Command Reference
```bash
# 1. Inspect handover pack & run Gate-0 validation (supports all 12+ bridge types)
python "<SKILL_DIR>/scripts/validate_handover.py" "<PACK>/02_Master_Handover/bridge_3d_handover.json"

# 2. List saved drawing styles (or learn a brand-new style from user sample PDF/DXF/LSP/PNG)
python "<SKILL_DIR>/scripts/style_profile_manager.py" list
python "<SKILL_DIR>/scripts/style_profile_manager.py" learn "<SAMPLE_FILE>" --id "<new_style_id>" --name "<Name>"

# 3. Query or add IRC 2D drafting rules (never rely on raw 3D slicing alone!)
python "<SKILL_DIR>/scripts/drafting_rules_engine.py" rules-for psc_igirder gad
python "<SKILL_DIR>/scripts/drafting_rules_engine.py" add-rule --category gad --id GAD-USER-01 --code "IRC:5" --title "..." --rule "..."

# 4. Generate True 3D-Concrete-DXF GAD (any saved style, A3/A1/A0, tables on/off)
python "<SKILL_DIR>/scripts/compose_a3_gad_elev_halfplan.py" \
  "<PACK>/01_3D_BIM/Bridge_3D_Concrete_Only.dxf" \
  "<PACK>/02_Master_Handover/bridge_3d_handover.json" \
  "<OUT>/01_GFC_Drawings" --style design_line_consultant_a1 --paper A1 --tables on

# 5. Generate any dynamic 3D-BIM sliced component sheet (Girder, Deck, Abutment, Pier, Foundation)
python "<SKILL_DIR>/scripts/compose_bridge_lsp_sheet.py" \
  "<PACK>/01_3D_BIM/Bridge_3D_BIM.dxf" "<OUT>/Custom_Sheets" \
  --handover "<PACK>/02_Master_Handover/bridge_3d_handover.json" \
  --type substructure_abutment --style irc_morth_right_strip_a1

# 6. Run Complete 4-Stage Suite (GFC Drawings + 4-Vol Report + BOQ + 4-Gate QA)
python "<SKILL_DIR>/scripts/run_complete_suite.py" \
  "<PACK>/02_Master_Handover/bridge_3d_handover.json" "<OUT>" --style design_line_consultant_a1
```
