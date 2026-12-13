"""Interactive Senior Bridge Consultant & Full-Automation AI Engine (v4.16, K-38 & K-39).

Architecture:
  1. Permanent Top-of-KB Master Instructions (`00_permanent_expert_core_kb.md`) stay byte-frozen at
     `messages[0]` (`role: "system"`) alongside static `COPILOT_TOOLS` — maximizing DeepSeek KV Prefix
     Cache hits (~90% token discount across repetitive turns and multi-step tool hops).
  2. Immutable Append-Only `llm_history`: Earlier conversation turns are never mutated or stuffed with
     changing state dumps; compact `[CURRENT LIVE BRIDGE STATE]` is appended ONLY to the latest user tail.
  3. On-Demand Detailed IRC / IS / MIDAS Code Reading: Instead of blind KB dumps on greetings (`"hi"`),
     the AI chooses when to call `search_kb`, `read_kb_doc`, `get_bridge_type_kb`, or `list_kb_docs`.
  4. Native Function/Tool Calling + Live SSE Streaming (`POST /api/copilot/stream` & `/api/copilot/chat`):
     Spoken prose is 100% pure Markdown (zero raw JSON leakage forever), while instant UI edits run in
     foreground and heavy tasks (`run_complete_autopilot`, `run_expert_research`, `configure_rebar_templates`,
     `run_stage2_midas`) dispatch to the non-blocking Background Task Queue so discussion continues live.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from collections import OrderedDict
from pathlib import Path
from typing import Any, Generator

from app import file_intake_and_doc_studio as file_studio
from app import kb_index, llm_provider
from app.app_paths import BUNDLE_ROOT, RUNS_DIR
from app.bridge_schema import PRESETS, CopilotChatRequest

PROJECT_ROOT = BUNDLE_ROOT

_RESPONSE_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
_MAX_CACHE_ENTRIES = 64
_FROZEN_SYS_PROMPT_CACHE: tuple[str, str] | None = None

_BACKGROUND_ACTION_TYPES = frozenset({
    "run_complete_autopilot",
    "run_expert_research",
    "configure_rebar_templates",
    "run_stage2_midas",
    "inspect_diagram",
})

_VALID_BRIDGE_TYPES: list[tuple[str, str]] = [
    ("steel plate", "splate"),
    ("plate girder", "splate"),
    ("steel composite", "splate"),
    ("splate", "splate"),
    ("स्टील प्लेट", "splate"),
    ("steel box", "sbox"),
    ("tub girder", "sbox"),
    ("sbox", "sbox"),
    ("स्टील बॉक्स", "sbox"),
    ("psc i", "psci"),
    ("psc girder", "psci"),
    ("i-girder", "psci"),
    ("i girder", "psci"),
    ("psci", "psci"),
    ("पीएससी", "psci"),
    ("psc box", "box"),
    ("box girder", "box"),
    ("box culvert", "boxb"),
    ("culvert", "boxb"),
    ("underpass", "boxb"),
    ("पुलिया", "boxb"),
    ("puliya", "boxb"),
    ("boxb", "boxb"),
    ("t-beam", "tbeam"),
    ("t beam", "tbeam"),
    ("tbeam", "tbeam"),
    ("टी-बीम", "tbeam"),
    ("टी बीम", "tbeam"),
    ("solid slab", "slab"),
    ("rcc slab", "slab"),
    ("slab bridge", "slab"),
    ("slab", "slab"),
    ("स्लैब", "slab"),
    ("extradosed", "extra"),
    ("extra", "extra"),
    ("cable-stayed", "cs"),
    ("cable stayed", "cs"),
    ("केबल स्टे", "cs"),
    ("suspension", "susp"),
    ("सस्पेंशन", "susp"),
    ("झूला पुल", "susp"),
    ("truss", "truss"),
    ("ट्रस", "truss"),
    ("bowstring", "arch"),
    ("tied arch", "arch"),
    ("arch", "arch"),
    ("आर्च", "arch"),
]

_BRIDGE_LABELS: dict[str, str] = {
    "slab": "RCC Solid Slab",
    "tbeam": "RCC T-Beam & Slab",
    "psci": "PSC I-Girder Composite",
    "box": "PSC Box Girder",
    "splate": "Steel Plate I-Girder Composite",
    "sbox": "Steel Box Composite",
    "truss": "Steel Truss",
    "boxb": "RCC Box Culvert / Underpass",
    "cs": "Cable-Stayed Bridge",
    "extra": "Extradosed Bridge",
    "susp": "Suspension Bridge",
    "arch": "Bowstring / Tied Arch Bridge",
}

_HINDI_HINT_RE = re.compile(
    r"[\u0900-\u097F]|\b(kya|kaise|kyon|kyu|karo|kar\s+do|banao|banaye|dikhao|batao|पुल|पुलिया|नदी|नाला|सरिया|डिज़ाइन|चेक|सही|सस्ता|गर्डर|स्लैब|चौड़ाई|लंबाई|पूरा\s+काम|सब\s+कुछ|bhai|sir|mera|mujhe|hume|chahiye|namaste)\b",
    re.IGNORECASE,
)

_GREETING_OR_SHORT_CHAT_RE = re.compile(
    r"^\s*(?:hi+|hello+|hey+|hlo+|namaste|namaskar|ram\s*ram|sat\s*sri\s*akal|good\s*(?:morning|afternoon|evening)|"
    r"नमस्ते|नमस्कार|प्रणाम|हाय|हेलो|ok|okay|thanks|thank\s*you|shukriya|dhanyawad|धन्यवाद|ठीक\s*है|जी|हाँ|yes|no)"
    r"[\s!.?।,]*$",
    re.IGNORECASE,
)

# Byte-frozen native tool definitions (static prefix for KV caching!)
COPILOT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_kb",
            "description": "Search the indexed Indian IRC / IS / MIDAS Knowledge Base on demand when detailed code clauses, formulas, limits, or modeling guidance are needed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Specific technical search terms, e.g. 'IRC 78 bored pile skin friction scour' or 'IRC 5 vertical clearance'."},
                    "category": {"type": "string", "description": "Optional category filter: 'IRC Code', 'Bridge Type Guide', 'MIDAS Manual', 'User Reference'."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_kb_doc",
            "description": "Read detailed clauses and tables from a specific indexed Knowledge Base document (e.g. 'seed_irc_05_morth_geometry_boq', 'seed_irc_06_2017_loads_seismic', 'seed_irc_112_2020_concrete_psc', 'seed_irc_22_24_steel_composite', 'seed_irc_78_83_substructure_bearings', 'seed_irc_sp114_is2502_sp34_rebar_detailing').",
            "parameters": {
                "type": "object",
                "properties": {
                    "doc_id": {"type": "string", "description": "Exact doc_id from the Master Directory or search_kb results."},
                    "section_query": {"type": "string", "description": "Optional topic/clause filter inside the document, e.g. 'vertical clearance' or 'Table 14.2'."},
                },
                "required": ["doc_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_bridge_type_kb",
            "description": "Read the full engineering & proportioning guide for one of the 12 bridge types ('slab','tbeam','psci','box','splate','sbox','truss','boxb','arch','extra','cs','susp').",
            "parameters": {
                "type": "object",
                "properties": {
                    "bridge_type": {"type": "string", "enum": ["slab", "tbeam", "psci", "box", "splate", "sbox", "truss", "boxb", "arch", "extra", "cs", "susp"]},
                },
                "required": ["bridge_type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_kb_docs",
            "description": "List available documents in the app's Knowledge Base.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "Optional category filter."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_verified_run",
            "description": "Inspect a saved MIDAS Civil NX verification run summary.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string", "description": "Run ID to inspect, or empty string to list recent runs."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_kb_gap",
            "description": "Request an external unindexed standard or site-specific report (borehole/hydrology/SOR) from the user only when genuinely absent from KB.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code_or_doc": {"type": "string"},
                    "topic": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["code_or_doc", "topic", "reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_bridge_parameters",
            "description": (
                "Immediately update live Stage-1 bridge parameters (`P` keys: type, total, spans, lanes, foot, skewDeg, "
                "river, dischargeQ, hfl, frl, scour, H, soil, sbcOv, zone, pier, abutType, abutRiverAware, abutPosL, abutPosR, "
                "foundPier, foundAbut, pierCapTopMode, pfShaftH, pfCapBelow, pfCapRl, pierCapTops, pierDepthMode, pfRl, pierDepths, pfN, pfLen, pfB, pfL, pfT, pfNW, pfD, pfDf, "
                "afN, afLen, afB, afL, afT, afNW, afD, afDf, afRlL, afRlR, abutDepthMode, dAuto, Dman, midasDsOv, midasNgOv, fckG, fckD, fckS, fciRatio, exposure, rebarGrade, steelGrade, "
                "steelSecAuto, stWebThkMm, stTopFlgWMm, stTopFlgThkMm, stBotFlgWMm, stBotFlgThkMm) and inspect updated checks & cost. "
                "Pier Height & Pile Cap Top guide (WITHOUT changing Road FRL): `pierCapTopMode` = 'auto' | 'uniform' | 'individual'; "
                "`pfShaftH` sets uniform clear Pier Shaft Height (m) from Pier Cap bottom to Pile Cap/Footing top (keeping FRL unchanged); "
                "`pfCapBelow` sets Pile Cap Top depth below GL/bed (m); `pfCapRl` sets Pile Cap Top RL (m); "
                "`pierCapTops` sets independent per-pier height/cap level e.g. `{\"P1\": {\"shaftH\": 7.5}, \"P2\": {\"capRl\": 94.0}}` (with `pierCapTopMode: 'individual'`). "
                "Foundation Depth guide: `pierDepthMode` = 'auto' | 'uniform' | 'individual'; "
                "`pfDf` sets uniform manual pier founding depth below GL/bed (m) for ALL foundation types (incl. Auto, Open, Raft, Well & Pile); "
                "`pfRl` sets uniform manual Pier Founding RL (m); "
                "`pierDepths` sets independent per-pier depths/RLs e.g. `{\"P1\": {\"df\": 6.0}, \"P2\": {\"rl\": 91.5}}` (use with `pierDepthMode: 'individual'`); "
                "`afDf` sets abutment founding depth; `afRlL`/`afRlR` sets independent Founding RL (m) on Left A1 and Right A2 sides; "
                "`abutRiverAware` (default true) checks Left A1 (`abutPosL`: auto/inside/outside) & Right A2 (`abutPosR`: auto/inside/outside) "
                "separately — Inside river requires founding below scour + IRC:78 grip, while Outside river uses dry-bank min depth + 2H:1V safe slope prism (disable for legacy uniform scour). "
                "`pfB`/`pfL`/`pfT` & `afB`/`afL`/`afT` set Open/Raft plan dims; `pfN`/`pfLen` & `afN`/`afLen` are for Piles only."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "label": {"type": "string", "description": "Concise human description, e.g. 'Upgrade Pier Piles Ø1.0m → Ø1.2m'."},
                    "patch": {"type": "object", "description": "Key-value Stage-1 `P` updates."},
                },
                "required": ["patch"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "auto_correct_stage1",
            "description": "Automatically resolve all failing or warning Stage-1 structural, hydraulic, scour, and foundation checks to 0 fails.",
            "parameters": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "control_3d_view",
            "description": "Switch between 2D GAD and 1:1 3D WebGL model, toggle X-Ray concrete or 3D Line Rebar, or set camera angle.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["3d", "2d"]},
                    "rebar": {"type": "boolean"},
                    "xray": {"type": "boolean"},
                    "camera": {"type": "string", "enum": ["iso", "front", "plan", "xsect", "pier", "abut", "soffit"]},
                    "export_json": {"type": "boolean"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "switch_tab",
            "description": "Open a specific workspace tab ('checks','loads','found','fix','summary','cost','rates','compare','rebar_tpl','midas','kb').",
            "parameters": {
                "type": "object",
                "properties": {
                    "tab": {"type": "string", "enum": ["checks", "loads", "found", "fix", "summary", "cost", "rates", "compare", "rebar_tpl", "midas", "kb"]},
                },
                "required": ["tab"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "pin_compare_options",
            "description": "Pin the current bridge design or top research options into DPR Compare slots A–D.",
            "parameters": {
                "type": "object",
                "properties": {
                    "slot": {"type": "string", "enum": ["A", "B", "C", "D"]},
                    "from_research": {"type": "boolean"},
                    "count": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "export_deliverable",
            "description": (
                "Export live bridge deliverables directly from the app: "
                "'psc_15sheet_zip' (Complete 15-Sheet Native AutoCAD R2018 2D DXFs + 5x3D BIM DXFs + 124-Bar Master BBS CSV + Bearing Force Schedule ZIP for shape-compatible PSC I-Girder bridges), "
                "'psc_component_zip' (Single PSC component Native 3D + Named 2D DXF ZIP; pass comp_id), "
                "'psc_sheet_pdf' (Crisp White A1 Vector PDF of one Named PSC 2D Sheet; pass comp_id & optional sheet_id), "
                "'psc_sheet_dxf' (Single Named 2D AutoCAD R2018 DXF; pass comp_id & optional sheet_id), "
                "'handover_pack' (Complete 3D BIM .dxf + bridge_3d_handover.json + Live MIDAS Civil NX Analysis .zip), "
                "Stage-1 summary ('xlsx', 'csv', 'save'), Sample Input ('sample_xlsx'), or CIM ZIP ('cim_zip')."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {
                        "type": "string",
                        "enum": [
                            "psc_15sheet_zip",
                            "psc_component_zip",
                            "psc_sheet_pdf",
                            "psc_sheet_dxf",
                            "handover_pack",
                            "xlsx",
                            "csv",
                            "save",
                            "sample_xlsx",
                            "cim_zip",
                        ],
                    },
                    "comp_id": {
                        "type": "string",
                        "enum": ["psci_girder", "cross_girder", "solid_slab", "abutment", "psc_gad_bearings"],
                        "description": "Required for psc_component_zip, psc_sheet_pdf, and psc_sheet_dxf.",
                    },
                    "sheet_id": {
                        "type": "string",
                        "description": "Optional Named 2D sheet_id (e.g. '02_L_Girder_Reinforcement_Details', '02_Deck_Slab_Reinforcement_Details', '02_Abutment_Footing_Shaft_Cap_Reinforcement').",
                    },
                },
                "required": ["kind"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_dual_concrete_steel_check",
            "description": (
                "Run the app's Dual Concrete & Steel Check Board (Preliminary Design OR Post-MIDAS Civil NX) on the live bridge. "
                "Returns exact transparent concrete checks (Dman, bw, ds, abT, fckG/fckD/fckS) AND per-bar steel decisions "
                "(mark, dia, spacing/count, Ast_req vs Ast_prov, status, auto-recommended fix) across all active bridge components."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "phase": {"type": "string", "enum": ["preliminary", "post_midas"], "description": "Check phase (default 'preliminary', or 'post_midas' after MIDAS Civil NX run)."},
                    "comp_id": {"type": "string", "description": "Optional component filter (e.g. 'psci_girder', 'cross_girder', 'solid_slab', 'abutment', 'open_footing')."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "apply_dual_check_fix",
            "description": (
                "Apply transparent Steel Bar Decisions (dia, spacing/qty, or apply_all_failing=true) AND/OR Concrete upgrades "
                "(Dman, midasDsOv, fckG, fckD, fckS) from the Dual Check Board, cascading changes 1:1 to Stage-1 BOQ, "
                "3D Rebar Studio, Main Full-Bridge 3D Viewer, and all 15 Named 2D AutoCAD Sheets."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "phase": {"type": "string", "enum": ["preliminary", "post_midas"]},
                    "apply_all_failing": {"type": "boolean", "description": "If true, automatically applies recommended fixes to all currently insufficient ('less') bars from the Dual Check Board."},
                    "decisions": {
                        "type": "array",
                        "description": "Explicit bar decisions [{component, bridge_component, mark, target_dia, target_qty, mode, template_id}].",
                        "items": {"type": "object"},
                    },
                    "concrete_patch": {"type": "object", "description": "Optional Stage-1 P concrete dimension/grade patch (e.g. {'Dman': 3.1, 'dAuto': false, 'fckG': 50})."},
                    "label": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_psc_shapes_and_124_bars",
            "description": (
                "Check Specific Component Shape <-> 3D <-> 2D compatibility across all 5 PSC I-Girder components "
                "('psci_girder', 'cross_girder', 'solid_slab', 'abutment', 'psc_gad_bearings'), report which shapes have "
                "Native 2D AutoCAD Sheets vs 'Coming Soon', and optionally inspect the live 124/124 Master Bar Registry & 3D Cage counts."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "comp_id": {
                        "type": "string",
                        "enum": ["psci_girder", "cross_girder", "solid_slab", "abutment", "psc_gad_bearings", "all"],
                        "description": "Component to inspect (default 'all' for full 5-component compatibility summary).",
                    },
                    "include_bars": {"type": "boolean", "description": "If true and comp_id is a specific component, return all individual bar marks (dia, spacing/count, cut length, steel kg)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_component_shapes",
            "description": (
                "Update 3D & 2D Concrete Component Shape Settings (window.DLComponentShapes): "
                "psc_girder_profile ('3zone'|'uniform'), footing_profile ('sloped'|'stepped'|'flat'), "
                "wing_wall_type ('return_parallel'|'splayed_30'|'splayed_45'|'none'), abut_cap_profile ('curved'|'flat'), "
                "pier_cap_profile ('curved'|'hammer'|'flat'), abut_seismic_stoppers (bool), or apply a preset_id."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "patch": {"type": "object", "description": "Component shape key-value overrides."},
                    "preset_id": {"type": "string", "description": "Optional preset ID to apply instead of partial patch."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "apply_midas_verified_sizes",
            "description": "Apply verified member sizes from the completed MIDAS Civil NX Stage-2 run back onto Stage-1.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "start_background_task",
            "description": "Start a heavy or multi-step engineering automation task asynchronously in the non-blocking Background Task Queue so the user can keep discussing with you while it runs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_type": {
                        "type": "string",
                        "enum": [
                            "run_complete_autopilot",
                            "run_expert_research",
                            "configure_rebar_templates",
                            "run_stage2_midas",
                            "inspect_diagram",
                        ],
                    },
                    "label": {"type": "string", "description": "Clear status label shown in the Background Tasks banner."},
                    "params": {
                        "type": "object",
                        "description": "Task options: e.g. {'site_patch':{...},'run_midas_if_connected':false} for run_complete_autopilot; {'goal':'cost'|'depth','apply_best':true} for run_expert_research; {'op':'auto_all'|'add_custom',...} for configure_rebar_templates; {'max_iters':4,'auto_optimize':true} for run_stage2_midas.",
                    },
                },
                "required": ["task_type", "label"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_uploaded_files",
            "description": "List files currently attached/staged by the user in the AI Panel (Excel, CSV, Word, PDF, DXF, JSON, MCT, Images, Text) with their file_id, sheets/pages, and summary.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "extract_excel_data",
            "description": (
                "Dedicated multi-sheet Excel (.xlsx/.xlsm) and CSV/TSV extraction tool. Properly resolves merged cells, "
                "reads BOTH calculated values AND raw Excel formulas, auto-detects engineering tables (Project Basic, "
                "River Survey Profile, Hydraulics, Borehole Log, BOQ/SOR), computes numeric column stats, and searches across all sheets."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "string", "description": "Staged file_id of the Excel/CSV file (defaults to latest attached Excel file if omitted)."},
                    "sheet_name": {"type": "string", "description": "Specific worksheet name to read. Omit to get overview + previews of ALL sheets."},
                    "start_row": {"type": "integer", "description": "1-based starting row index (default 1)."},
                    "max_rows": {"type": "integer", "description": "Max non-empty rows to return (default 100, max 250)."},
                    "search_query": {"type": "string", "description": "Optional text to search across one sheet or all sheets."},
                    "include_formulas": {"type": "boolean", "description": "Return raw Excel formulas alongside evaluated values (default true)."},
                    "detect_tables": {"type": "boolean", "description": "Auto-detect headers, key-value pairs & numeric stats (default true)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_uploaded_file",
            "description": (
                "Inspect and read structured content from ANY uploaded file: Word (.docx paragraphs + all tables), "
                "PDF (page-wise text + optional Vision OCR on scanned pages), AutoCAD DXF (TEXT, MTEXT, DIMENSION, layers, extents), "
                "MIDAS .mct, JSON, Images (Vision OCR), Text/Markdown, or Excel."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "string", "description": "Staged file_id to inspect."},
                    "section_or_page": {"type": "string", "description": "Optional PDF page number (e.g. '2') or Excel sheet name."},
                    "search_query": {"type": "string", "description": "Optional keyword filter."},
                    "use_vision_ocr": {"type": "boolean", "description": "Enable Gemini Vision OCR for scanned PDFs or images."},
                },
                "required": ["file_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "extract_bridge_inputs_from_files",
            "description": (
                "Extract and consolidate complete Stage-1 bridge engineering inputs (geometry, spans, type, lanes, "
                "hydraulics HFL/LWL/Q/scour, river survey Chainage-GL-FRL profile, borehole SPT/SBC strata, and SOR rates) "
                "from ANY combination of attached files (.xlsx, .csv, .docx, .pdf, .dxf, .json, .mct, .txt, images). "
                "Set apply_to_design=true to load the extracted inputs directly into the live Stage-1 bridge workspace."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file_ids": {"type": "array", "items": {"type": "string"}, "description": "List of staged file_ids to extract from (defaults to all attached files)."},
                    "apply_to_design": {"type": "boolean", "description": "If true, immediately loads the extracted bridge inputs into Stage-1 workspace (default false)."},
                    "extra_overrides": {"type": "object", "description": "Optional explicit bridge parameter overrides to merge on top."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_bridge_input_file",
            "description": (
                "Generate a standardized, clean, re-uploadable Bridge Input File from extracted uploaded file data and/or "
                "active Stage-1 bridge parameters, downloadable directly as a card in the AI Panel. "
                "Supports 'xlsx' (recommended 7-sheet Design Line Smart Bridge workbook with formulas), 'json' (direct project import), 'csv', and 'docx'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "format": {"type": "string", "enum": ["xlsx", "json", "csv", "docx"], "description": "Output format (default 'xlsx')."},
                    "filename": {"type": "string", "description": "Clean output filename without path."},
                    "project_name": {"type": "string", "description": "Project title for the input file."},
                    "source_file_ids": {"type": "array", "items": {"type": "string"}, "description": "Optional staged file_ids to extract & package into the input file."},
                    "include_current_design": {"type": "boolean", "description": "Include active Stage-1 bridge parameters as base (default true)."},
                    "bridge_params": {"type": "object", "description": "Optional explicit Stage-1 P parameter values to write into the input file."},
                    "hydraulics": {"type": "object", "description": "Optional hydraulics dict (hfl, lwl, dischargeQ, siltF, floodV, afflux, scourOv)."},
                    "survey_pts": {"type": "array", "items": {"type": "object"}, "description": "Optional survey profile points [{ch, gl, frl, remark}]."},
                    "borehole_layers": {"type": "array", "items": {"type": "object"}, "description": "Optional borehole layers [{support, from_m, to_m, type, spt_n, sbc, phi}]."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_sor_schedules",
            "description": "List all Schedule of Rates (SOR) schedules indexed in the Knowledge Base (default J&K PW(R&B) Jammu SOR 2022/2024, Haryana HSR, and any user-uploaded official State SORs).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_sor_rate",
            "description": "Fetch exact verified Schedule of Rates (SOR) item codes, units, and ₹ rates directly from the Knowledge Base SQLite SOR index (`kb_sor_items`) without guessing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Item search text, e.g., 'M45 PSC girder', 'bored pile 1200mm', 'Fe500D rebar', 'POT PTFE bearing'."},
                    "sor_id": {"type": "string", "description": "Optional SOR ID (default 'jk_jammu_sor_2022_24'; pass '' to search all KB SORs)."},
                    "bridge_key": {"type": "string", "description": "Optional canonical bridge key (e.g., 'psc_m45', 'rebar_hysd', 'pile_1200')."},
                    "top_k": {"type": "integer", "description": "Max rows (default 8)."},
                },
            },
        },
    },
]

_SERVER_TOOL_NAMES = frozenset({
    "search_kb",
    "read_kb_doc",
    "get_bridge_type_kb",
    "list_kb_docs",
    "inspect_verified_run",
    "record_kb_gap",
    "list_uploaded_files",
    "extract_excel_data",
    "inspect_uploaded_file",
    "extract_bridge_inputs_from_files",
    "generate_bridge_input_file",
    "list_sor_schedules",
    "lookup_sor_rate",
    "run_dual_concrete_steel_check",
    "apply_dual_check_fix",
    "inspect_psc_shapes_and_124_bars",
})


def _is_hindi_or_hinglish(text: str) -> bool:
    return bool(_HINDI_HINT_RE.search(text or ""))


def _is_conversational_or_greeting(text: str) -> bool:
    clean = (text or "").strip()
    if not clean:
        return True
    if _GREETING_OR_SHORT_CHAT_RE.match(clean):
        return True
    toks = re.findall(r"[\w\u0900-\u097F]+", clean.lower())
    if len(toks) <= 2 and all(t in {"hi", "hello", "hey", "sir", "ji", "kaise", "ho", "namaste", "ok", "thanks", "नमस्ते", "सर", "जी", "हेलो"} for t in toks):
        return True
    return False


def _is_conceptual_question(low: str) -> bool:
    if low.rstrip().endswith("?"):
        return True
    q_starts = ("how ", "what ", "why ", "when ", "which is better", "explain", "describe", "difference between", "kya ", "kaise ", "kyon ", "kyu ")
    if any(low.startswith(p) for p in q_starts):
        return True
    q_phrases = (
        "kaise check", "kaise hota", "kyon fail", "kyu fail", "why is it failing", "why did",
        "explain ", "formula", "clause", "short me batao", "samjhao", "समझाओ", "कैसे होता", "क्यों फेल",
        "क्या मतलब", "क्या होता", "क्या है", "बताओ कि", "चर्चा", "discuss", "suggest", "options",
    )
    return any(p in low for p in q_phrases)


def _find_best_run_id(query_lower: str) -> str | None:
    if not RUNS_DIR.exists():
        return None
    runs = sorted(
        [d for d in RUNS_DIR.iterdir() if d.is_dir() and (d / "run_summary.json").exists()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not runs:
        return None
    if any(k in query_lower for k in ("latest", "last run", "recent run", "pichla run")):
        return runs[0].name
    for d in runs:
        name_l = d.name.lower()
        for kw in ("baramullah", "katra", "hisar", "narwana", "closed_loop", "40m", "26m", "32m", "18m"):
            if kw in query_lower and kw in name_l:
                return d.name
    for d in runs:
        if d.name.lower() in query_lower:
            return d.name
    return None


def _extract_site_and_structural_patch(msg: str, low: str, cur_p: dict[str, Any]) -> dict[str, Any]:
    """Extract Stage-1 parameters from natural English, Hindi, or Hinglish."""
    patch: dict[str, Any] = {}

    for kw, bcode in _VALID_BRIDGE_TYPES:
        if kw in low:
            patch["type"] = bcode
            break

    m_mul = re.search(r"(\d+)\s*(?:spans?\s*(?:of|@|x|\*)|x|\*|स्पैन\s*(?:@|x)?)\s*(\d+(?:\.\d+)?)\s*(?:m|meter|meters|metre|मीटर)?\b", low)
    if m_mul:
        n_sp = max(1, min(20, int(m_mul.group(1))))
        l_each = float(m_mul.group(2))
        patch["spans"] = n_sp
        patch["total"] = round(n_sp * l_each, 2)
        patch["spanAuto"] = False
    else:
        m_sp = re.search(r"\b(\d+)\s*(?:spans?|स्पैन)\b", low)
        if m_sp:
            patch["spans"] = max(1, min(20, int(m_sp.group(1))))
            patch["spanAuto"] = False
        m_tot = re.search(r"(?<![.\d])(\d+(?:\.\d+)?)\s*(?:m|meter|meters|metre|metres|मीटर)(?!\s*m)\s*(?:total|long|length|span|bridge|composite|girder|slab|culvert|लंबा|लम्बा|का\s+पुल)?\b", low)
        if m_tot:
            val = float(m_tot.group(1))
            span_start = max(0, m_tot.start() - 22)
            prefix_w = low[span_start:m_tot.start()]
            if 3.0 <= val <= 1500.0 and not any(x in prefix_w for x in ("thickness", "depth", "clearance", "scour", "hfl", "frl", "lwl", "height", "pile", "मोटाई", "गहराई", "पाइल")):
                if patch.get("type") in ("cs", "extra", "susp", "arch") and val >= 60:
                    patch["main"] = val
                else:
                    patch["total"] = val

    m_lanes = re.search(r"\b([1-6])\s*[-]?\s*(?:lanes?|लेन)\b", low)
    if m_lanes:
        patch["lanes"] = min(4, max(1, int(m_lanes.group(1))))
    elif any(k in low for k in ("village road", "rural road", "single lane", "गाँव", "गांव", "ग्रामीण")):
        patch["lanes"] = 1
        patch["llClass"] = "rural"
    elif any(k in low for k in ("4 lane", "four lane", "expressway", "nh ", "national highway", "नेशनल हाईवे")):
        if "lanes" not in patch and "four" in low:
            patch["lanes"] = 4
        if any(k in low for k in ("heavy", "industrial", "sv load", "भारी वाहन", "ट्रक", "ट्रेलर")):
            patch["llClass"] = "heavy"

    m_foot = re.search(r"\b(no|without|0|1|2|one|two|both|बिना|दोनों)\s*(?:footpaths?|sidewalks?|फुटपाथ)\b", low)
    if m_foot:
        tk = m_foot.group(1)
        patch["foot"] = 0 if tk in ("no", "without", "0", "बिना") else (2 if tk in ("2", "two", "both", "दोनों") else 1)
    elif any(k in low for k in ("with footpath", "footpath ke sath", "फुटपाथ सहित")):
        patch["foot"] = 2

    m_skew = re.search(r"(?:skew\s*(?:angle)?\s*(?:of|=)?\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:deg|degree|°)\s*skew|(\d+(?:\.\d+)?)\s*(?:डिग्री|deg|°)?\s*तिरछा)", low)
    if m_skew:
        sv = float(m_skew.group(1) or m_skew.group(2) or m_skew.group(3))
        if 0.0 <= sv <= 45.0:
            patch["skewDeg"] = sv

    m_zone = re.search(r"(?:zone|ज़ोन|जोन)\s*[-]?\s*(iv|iii|ii|v|[2-5])\b", low)
    if m_zone:
        zmap = {"ii": 2, "2": 2, "iii": 3, "3": 3, "iv": 4, "4": 4, "v": 5, "5": 5}
        patch["zone"] = zmap[m_zone.group(1)]

    m_ds_mm = re.search(r"(?:deck\s*slab|slab\s*thickness|स्लैब\s*(?:की\s*)?मोटाई)\s*(?:=|of|to)?\s*(\d{3})\s*mm\b", low)
    if m_ds_mm:
        patch["midasDsOv"] = round(max(180, min(500, int(m_ds_mm.group(1)))) / 1000.0, 3)
    else:
        m_ds_m = re.search(r"(?:deck\s*slab|slab\s*thickness)\s*(?:=|of|to)?\s*(0\.\d{2,3})\s*m\b", low)
        if m_ds_m:
            patch["midasDsOv"] = round(max(0.18, min(0.50, float(m_ds_m.group(1)))), 3)

    m_ng = re.search(r"\b([2-9]|1[0-2])\s*(?:girders?|गर्डर)\b", low)
    if m_ng:
        patch["midasNgOv"] = int(m_ng.group(1))

    m_dep = re.search(r"(?:girder\s*depth|beam\s*depth|overall\s*depth|गर्डर\s*(?:की\s*)?गहराई)\s*(?:=|of|to)?\s*(\d+(?:\.\d+)?)\s*(?:m|मीटर)?\b", low)
    if m_dep:
        dv = float(m_dep.group(1))
        if 0.40 <= dv <= 15.0:
            patch["dAuto"] = False
            patch["Dman"] = round(dv, 2)

    m_deck_g = re.search(r"(?:m\s*(\d{2})\s*deck|deck\s*(?:slab)?\s*(?:concrete\s*)?m\s*(\d{2}))", low)
    if m_deck_g:
        g = int(m_deck_g.group(1) or m_deck_g.group(2))
        if 25 <= g <= 80:
            patch["fckD"] = g
    m_gir_g = re.search(r"(?:girder\s*(?:concrete\s*)?m\s*(\d{2})|m\s*(\d{2})\s*girder)", low)
    if m_gir_g:
        g = int(m_gir_g.group(1) or m_gir_g.group(2))
        if 25 <= g <= 80:
            patch["fckG"] = g
    if "fckD" not in patch and "fckG" not in patch:
        m_gen_g = re.search(r"\bm\s*(25|30|35|40|45|50|55|60)\b", low)
        if m_gen_g:
            g = int(m_gen_g.group(1))
            eff_tp = patch.get("type") or cur_p.get("type") or "tbeam"
            if eff_tp not in ("splate", "sbox", "truss", "arch", "susp"):
                patch["fckG"] = g
            patch["fckD"] = g
            patch["fckS"] = min(g, 45)

    if "fe550" in low or "fe 550" in low:
        patch["rebarGrade"] = "Fe550D"
    elif "fe500" in low or "fe 500" in low:
        patch["rebarGrade"] = "Fe500D"

    m_st_gr = re.search(r"\b(e250|e350|e410|e450)\b", low)
    if m_st_gr:
        patch["steelGrade"] = m_st_gr.group(1).upper()

    m_web_t = re.search(r"web\s*(?:plate|thickness|thk)?\s*(?:=|to)?\s*(\d{2})\s*mm\b", low)
    if m_web_t:
        patch["steelSecAuto"] = False
        patch["stWebThkMm"] = max(10, min(50, int(m_web_t.group(1))))
    m_bf = re.search(r"bottom\s*flange\s*(\d{3,4})\s*[x×*]\s*(\d{2})\b", low)
    if m_bf:
        patch["steelSecAuto"] = False
        patch["stBotFlgWMm"] = int(m_bf.group(1))
        patch["stBotFlgThkMm"] = int(m_bf.group(2))
    m_tf = re.search(r"top\s*flange\s*(\d{3,4})\s*[x×*]\s*(\d{2})\b", low)
    if m_tf:
        patch["steelSecAuto"] = False
        patch["stTopFlgWMm"] = int(m_tf.group(1))
        patch["stTopFlgThkMm"] = int(m_tf.group(2))

    if any(k in low for k in ("soft soil", "soil soft", "loose sand", "soft clay", "रेतीली", "ढीली मिट्टी", "दलदली", "कमज़ोर मिट्टी")):
        patch["soil"] = "soft"
    elif any(k in low for k in ("rocky", "hard rock", "rock soil", "चट्टान", "पत्थर")):
        patch["soil"] = "rock"
    elif any(k in low for k in ("dense soil", "stiff soil", "hard soil", "सख्त मिट्टी")):
        patch["soil"] = "dense"
    elif "medium soil" in low or "सामान्य मिट्टी" in low:
        patch["soil"] = "medium"

    if any(k in low for k in ("pile15", "1.5m pile", "1500mm pile", "1.5 m pile")):
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "pile15"
    elif any(k in low for k in ("pile12", "1.2m pile", "1200mm pile", "1.2 m pile")):
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "pile12"
    elif any(k in low for k in ("pile10", "1.0m pile", "1000mm pile")):
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "pile10"
    elif any(k in low for k in ("pile", "bored pile", "पाइल")):
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "pile12"
    elif any(k in low for k in ("well found", "caisson", "कुआं फाउंडेशन", "वेल फाउंडेशन")):
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "well"
    elif any(k in low for k in ("open found", "open footing", "shallow footing", "ओपन फाउंडेशन")):
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "open"
    elif "raft" in low:
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "raft"

    if "continuous" in low:
        patch["cont"] = True
    elif "simply supported" in low:
        patch["cont"] = False

    if any(k in low for k in ("dry gap", "flyover", "grade separator", "overpass", "no river", "फ्लाइओवर", "सूखा", "सड़क के ऊपर")):
        patch["river"] = False
    elif any(k in low for k in ("river", "canal", "nallah", "drain", "stream", "नदी", "नहर", "नाला", "नाले")):
        patch["river"] = True
        if "type" not in patch and patch.get("total", 99) <= 15 and any(k in low for k in ("नाला", "नाले", "nallah", "drain", "छोटा")):
            patch["type"] = "boxb"

    m_pier_h = re.search(r"(?:pier\s*(?:shaft\s*)?height|पियर\s*(?:की\s*)?(?:ऊँचाई|ऊंचाई|हाइट))\s*(?:of|=|to)?\s*(\d+(?:\.\d+)?)\s*(?:m|मीटर)?\b", low)
    if m_pier_h:
        patch["pierCapTopMode"] = "uniform"
        patch["pfShaftH"] = float(m_pier_h.group(1))
    else:
        m_h = re.search(r"(?:clearance|deck\s*height|bridge\s*height|ऊँचाई|ऊंचाई)\s*(?:of|=)?\s*(\d+(?:\.\d+)?)\s*(?:m|मीटर)?\b", low)
        if m_h:
            patch["H"] = float(m_h.group(1))
    m_sbc = re.search(r"sbc\s*(?:=|of)?\s*(\d+(?:\.\d+)?)\s*k?pa?", low)
    if m_sbc:
        patch["sbcOv"] = float(m_sbc.group(1))
    m_q = re.search(r"(?:discharge|q)\s*(?:=|of)?\s*(\d+(?:\.\d+)?)\s*(?:cumecs?|m3/s|क्यूमेक)?\b", low)
    if m_q and ("discharge" in low or "cumec" in low or "m3/s" in low or "क्यूमेक" in low):
        patch["dischargeQ"] = float(m_q.group(1))
        patch["scourMode"] = "auto"
    m_scour = re.search(r"scour\s*(?:depth)?\s*(?:=|of)?\s*(\d+(?:\.\d+)?)\s*m\b", low)
    if m_scour:
        patch["scour"] = float(m_scour.group(1))
        patch["scourMode"] = "manual"
    for hyd_k in ("hfl", "frl", "lwl"):
        m_hy = re.search(rf"\b{hyd_k}\s*(?:=|of)?\s*(\d+(?:\.\d+)?)\b", low)
        if m_hy:
            patch[hyd_k] = float(m_hy.group(1))

    if "total" in patch and "spans" not in patch and "type" in patch and patch["type"] != "boxb" and float(patch["total"]) <= 55.0:
        patch["spans"] = 1
    if patch.get("soil") == "soft" and "foundPier" not in patch:
        patch["found"] = patch["foundPier"] = patch["foundAbut"] = "pile12"

    return patch


def _plan_deterministic_actions(req: CopilotChatRequest) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Parse unambiguous explicit execution requests into structured actions (marking heavy ones `background=True`)."""
    msg = (req.message or "").strip()
    low = msg.lower()
    actions: list[dict[str, Any]] = []
    meta: dict[str, Any] = {"explicit_ui_request": False}
    snap = req.stage1_snapshot or {}
    cur_p = snap.get("P") or {}
    is_q = _is_conceptual_question(low)

    if _is_conversational_or_greeting(msg):
        return actions, meta

    autopilot_phrases = (
        "complete work", "complete bridge", "do everything", "start to finish", "end to end",
        "full autopilot", "auto design everything", "build complete bridge",
        "पूरा काम", "पूरा ब्रिज", "सारा काम", "सब कुछ खुद", "पूरा डिज़ाइन", "शुरू से अंत तक", "pura kam", "pura bridge", "sab kuch",
    )
    if not is_q and any(k in low for k in autopilot_phrases):
        site_patch = _extract_site_and_structural_patch(msg, low, cur_p)
        actions.append({
            "type": "run_complete_autopilot",
            "label": "Complete Bridge Design Workflow (Optimal Bridge + IRC Checks + Rebar + 3D + Compare)",
            "params": {
                "site_patch": site_patch,
                "run_midas_if_connected": bool(any(k in low for k in ("midas", "civil nx", "stage 2", "सिविल एनएक्स"))),
            },
            "background": True,
        })
        meta["explicit_ui_request"] = True
        return actions, meta

    preset_id: str | None = None
    if "preset" in low or any(k in low for k in ("load ", "open ", "set ", "apply ", "use ", "लगाओ", "खोलो")):
        for pid, kw_list in [
            ("baramullah_26m_splate", ("baramullah", "26m pilot", "pilot benchmark")),
            ("katra_32m_psci", ("katra", "32m psc")),
            ("hisar_18m_tbeam", ("hisar", "18m t-beam", "18m tbeam")),
            ("narwana_2x4m_boxb", ("narwana", "2x4m", "box culvert preset")),
        ]:
            if any(k in low for k in kw_list):
                preset_id = pid
                break

    if preset_id and "inspect" not in low:
        pr = PRESETS.get(preset_id, {})
        actions.append({
            "type": "load_preset",
            "label": f"Load Preset: {pr.get('title', preset_id)}",
            "params": {"preset_id": preset_id},
        })
        meta["explicit_ui_request"] = True
    elif not is_q and any(
        k in low
        for k in (
            "design ", "set ", "change ", "make ", "update ", "switch ", "configure ",
            "create a ", "build a ", "बनाओ", "करो", "रखो", "बदलो",
        )
    ):
        s1_det_patch = _extract_site_and_structural_patch(msg, low, cur_p)
        if s1_det_patch:
            actions.append({
                "type": "update_stage1_setu",
                "label": "Update Stage-1 Bridge Parameters",
                "params": {"patch": s1_det_patch},
                "background": False,
            })
            meta["explicit_ui_request"] = True

    if any(k in low for k in ("inspect run", "open run", "load run", "show run")):
        rid = _find_best_run_id(low)
        if rid:
            actions.append({
                "type": "inspect_run",
                "label": f"Inspect MIDAS Run: {rid}",
                "params": {"run_id": rid},
            })
            meta["explicit_ui_request"] = True

    if any(k in low for k in ("best bridge", "best dimensions", "compare all", "find best", "sabse achha", "best option", "research best", "optimal bridge", "सबसे अच्छा ब्रिज", "सबसे सस्ता पुल")):
        goal = "depth" if any(k in low for k in ("shallow", "clearance", "kam depth", "कम गहराई")) else "cost"
        actions.append({
            "type": "run_expert_research",
            "label": "Multi-Bridge Autonomous Optimization Sweep",
            "params": {"goal": goal, "apply_best": True},
            "background": True,
        })
        meta["explicit_ui_request"] = True
    elif not is_q and any(k in low for k in ("auto fix", "auto-fix", "auto correct", "auto-correct", "fix failing", "fix checks", "pass all checks", "सारे चेक पास", "फेल ठीक करो", "गलतियाँ ठीक करो", "डिज़ाइन सही करो")):
        actions.append({
            "type": "auto_correct_stage1",
            "label": "Auto-Correct Stage-1 Checks",
            "params": {},
        })
        meta["explicit_ui_request"] = True

    if not is_q and any(k in low for k in ("optimize rebar", "economical rebar", "economical steel", "सस्ता सरिया", "कम सरिया", "रिबार ऑप्टिमाइज़")):
        actions.append({
            "type": "configure_rebar_templates",
            "label": "Optimize All RCC Rebar Templates",
            "params": {"op": "auto_all", "open_tab": False},
            "background": True,
        })
        meta["explicit_ui_request"] = True

    if (
        not is_q
        and not any(k in low for k in ("manual", "guide", "steps"))
        and re.search(r"\b(run|start|execute|verify|analyze|test|chalao|karo|चलाओ|टेस्ट)\b.*\b(midas|civil\s*nx|stage[\s-]*2|fe\s*analysis)\b", low)
    ):
        actions.append({
            "type": "run_stage2_midas",
            "label": "Live MIDAS Civil NX 3D Verification",
            "params": {"max_iters": 2, "auto_optimize": True, "auto_cim_pack": True, "capture_views": True},
            "background": True,
        })
        meta["explicit_ui_request"] = True

    if any(k in low for k in ("sample excel", "sample input", "template excel", "download sample", "सैंपल एक्सेल")):
        actions.append({"type": "download_sample_input", "label": "Download Sample Excel Input", "params": {"kind": "xlsx"}})
        meta["explicit_ui_request"] = True
    elif any(k in low for k in ("export excel", "download excel", "excel boq", "एक्सेल डाउनलोड")):
        actions.append({"type": "export_stage1", "label": "Export Stage-1 Excel BOQ", "params": {"kind": "xlsx"}})
        meta["explicit_ui_request"] = True
    elif not is_q and any(k in low for k in ("handover pack", "handover zip", "3d dxf", "3d json", "हैंडओवर", "3d आउटपुट")):
        actions.append({
            "type": "export_handover_pack",
            "label": "Export Complete 3D BIM + MIDAS Handover Pack (.zip)",
            "params": {},
        })
        meta["explicit_ui_request"] = True

    return actions, meta


def _load_run_context(run_id: str | None) -> dict[str, Any] | None:
    if not run_id:
        return None
    p = RUNS_DIR / run_id / "run_summary.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _extract_sanitized_bridge_directives() -> str:
    """Include Kapil Sir's bridge engineering standards in the frozen prompt while stripping IDE file/meta notes."""
    rules_path = PROJECT_ROOT / "docs" / "KAPIL_SIR_INSTRUCTIONS.md"
    if not rules_path.exists():
        return ""
    try:
        raw = rules_path.read_text(encoding="utf-8")
        cut_idx = raw.find("## भाग 5")
        bridge_part = raw[:cut_idx].strip() if cut_idx > 0 else raw.strip()
        # Strip भाग 1 IDE-level meta rules (K-01..K-04 mentioning KAPIL_SIR_INSTRUCTIONS.md) so the in-app AI never echoes file names!
        b2_idx = bridge_part.find("## भाग 2")
        if b2_idx > 0:
            bridge_part = bridge_part[b2_idx:].strip()
        bridge_part = re.sub(r"KAPIL_SIR_INSTRUCTIONS\.md", "Project Engineering Standards", bridge_part)
        return "\n\n## ADDITIONAL MANDATORY BRIDGE & DETAILING STANDARDS\n" + bridge_part[:6500]
    except Exception:
        return ""


_FILE_DOC_TOOLS_GUIDE = (
    "\n\n## UPLOADED FILES, DUAL CHECKS, 15-SHEET NATIVE AUTOCAD DRAWINGS & HANDOVER ARCHITECTURE (v6.66)\n"
    "- Uploaded files are staged quietly (NEVER auto-run). Check `[ATTACHED UPLOADED FILES]` or call `list_uploaded_files`.\n"
    "- For Excel (`.xlsx`/`.xlsm`) or CSV/TSV files, ALWAYS call `extract_excel_data` to inspect sheets, merged cells, formulas, tables, and numbers accurately — NEVER guess cell values.\n"
    "- For Word (`.docx`), PDF, AutoCAD `.dxf`, MIDAS `.mct`, JSON, images, or text, call `inspect_uploaded_file`.\n"
    "- When the user wants to prepare or apply bridge inputs from ANY uploaded file(s), call `extract_bridge_inputs_from_files` (set `apply_to_design=true` if they want it loaded into the app).\n"
    "- When the user asks for a standardized Bridge Input File (Excel/JSON/CSV) from extracted data or active design, call `generate_bridge_input_file`.\n"
    "- **DUAL CONCRETE & STEEL CHECKS (Preliminary + Post-MIDAS):** Call `run_dual_concrete_steel_check` to inspect exact live concrete dimension/grade checks (`Dman, bw, ds, abT, fck`) and per-bar steel decisions (`dia, spacing/count, Ast_req vs Ast_prov`), and call `apply_dual_check_fix` to apply bar or concrete fixes with instant 3D + 2D + BOQ cascade!\n"
    "- **NATIVE 15-SHEET PSC AUTOCAD R2018 DRAWINGS + 124/124 2D↔3D REBAR CAGES (BUILT DIRECTLY INSIDE THE APP):** Call `inspect_psc_shapes_and_124_bars` to verify Specific Component Shape compatibility (`PI-01..04`, `CG-01/CG-03`, `SL-06`, `AB-01 + OF-01`, `PSC_GAD_SPHERICAL`) or list exact live bars (`29+PT1 / 26 / 14+CB / 55 = 124/124`). Use `update_component_shapes` to adjust concrete shapes (`footing_profile`, `wing_wall_type`, `psc_girder_profile`), and use `export_deliverable` (`psc_15sheet_zip`, `psc_component_zip`, `psc_sheet_pdf`, `psc_sheet_dxf`, or `handover_pack`) to download live AutoCAD R2018 `.dxf` / White A1 `.pdf` / `.zip` deliverables directly! For shapes not yet having a dedicated Native 2D engine (e.g., Solid Slab `SL-01`, Pile/Well Abutment, Splayed Wing, Flat Footing, T-Beam, PSC Box, Pier, Pile Cap), state clearly that Native 2D sheets for that specific shape are 'Coming Soon' and offer the 3D BIM Handover Pack.\n"
    "- For Schedule of Rates (SOR) lookups (J&K PW(R&B) Jammu SOR, Haryana HSR, or uploaded State SORs), call `list_sor_schedules` or `lookup_sor_rate`."
)


def get_frozen_system_prompt(super_override: str | None = None) -> str:
    """Return byte-identical static system prompt with User Super Instruction at #0 Supreme Top for KV Prefix Caching!"""
    global _FROZEN_SYS_PROMPT_CACHE
    super_block = kb_index.format_super_instruction_block("main_ai", override_text=super_override)
    core_kb = kb_index.get_permanent_core_kb_text()
    sig = hashlib.sha256(f"{super_block}\n|||\n{core_kb}\n|||\n{_FILE_DOC_TOOLS_GUIDE}".encode("utf-8", errors="replace")).hexdigest()
    if _FROZEN_SYS_PROMPT_CACHE is not None and _FROZEN_SYS_PROMPT_CACHE[0] == sig:
        return _FROZEN_SYS_PROMPT_CACHE[1]
    rules_txt = _extract_sanitized_bridge_directives()
    built = f"{super_block}{core_kb}{rules_txt}{_FILE_DOC_TOOLS_GUIDE}".strip()
    _FROZEN_SYS_PROMPT_CACHE = (sig, built)
    return built


def _save_diagram_snapshot(png_b64: str | None) -> str | None:
    if not png_b64:
        return None
    raw_b64 = png_b64.split(",", 1)[1] if "," in png_b64 else png_b64
    try:
        raw_bytes = base64.b64decode(raw_b64)
        if len(raw_bytes) < 100:
            return None
        out_dir = RUNS_DIR / "_copilot_snapshots"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "latest_diagram.png"
        out_file.write_bytes(raw_bytes)
        return "/runs/_copilot_snapshots/latest_diagram.png"
    except Exception:
        return None


def _build_compact_design_context(
    req: CopilotChatRequest,
    run_ctx: dict[str, Any] | None,
    vision_critique: str | None = None,
) -> dict[str, Any]:
    """Build compact live bridge state (~380 tokens) placed exclusively at the tail of the latest user turn."""
    snap = req.stage1_snapshot or {}
    cur_p = snap.get("P") or {}
    cur_res = snap.get("res") or {}
    rich_out = snap.get("design_output") or {}

    p_essential_keys = (
        "type", "total", "spans", "lanes", "foot", "skewDeg", "llClass", "dAuto", "Dman", "cont",
        "main", "zone", "soil", "sbcOv", "groundMode", "crossingMode", "river", "scour", "H",
        "frl", "hfl", "dischargeQ", "abutType", "abutRiverAware", "abutPosL", "abutPosR", "pier", "foundPier", "foundAbut",
        "pierCapTopMode", "pierCapTops", "pfShaftH", "pfCapBelow", "pfCapRl",
        "pierDepthMode", "pfRl", "pierDepths", "pfN", "pfLen", "pfB", "pfL", "pfT", "pfNW", "pfD", "pfDf",
        "afN", "afLen", "afB", "afL", "afT", "afNW", "afD", "afDf", "afRlL", "afRlR", "abutDepthMode",
        "brgType", "exposure", "fckG", "fckD", "fckS", "fciRatio", "rebarGrade", "steelGrade",
        "steelSecAuto", "midasDsOv", "midasNgOv",
    )
    p_clean = {k: cur_p.get(k) for k in p_essential_keys if cur_p.get(k) is not None and cur_p.get(k) != ""}
    try:
        n_sp_live = 1 if str(p_clean.get("type") or "").lower() == "boxb" else max(1, int(round(float(p_clean.get("spans") or 1))))
        n_piers_live = 0 if str(p_clean.get("type") or "").lower() == "boxb" else max(0, n_sp_live - 1)
        if n_piers_live == 0:
            for stale_k in ("pierDepthMode", "pierDepths", "pfRl", "pfDf", "pfLen", "pierCapTopMode", "pierCapTops", "pfShaftH", "pfCapBelow", "pfCapRl"):
                p_clean.pop(stale_k, None)
        else:
            for dict_k in ("pierDepths", "pierCapTops"):
                if isinstance(p_clean.get(dict_k), dict):
                    kept_d = {
                        pk: pv for pk, pv in p_clean[dict_k].items()
                        if re.match(r"^P\d+$", str(pk).upper()) and 1 <= int(str(pk)[1:]) <= n_piers_live
                    }
                    if kept_d:
                        p_clean[dict_k] = kept_d
                    else:
                        p_clean.pop(dict_k, None)
    except Exception:
        pass

    raw_checks = (rich_out.get("checks") if isinstance(rich_out, dict) else None) or cur_res.get("checks") or []
    flagged = [
        {
            "label": c.get("label"),
            "status": c.get("status"),
            "util_pct": round(float(c.get("util") or 0) * 100, 1),
            "demand": c.get("demand"),
            "cap": c.get("cap"),
        }
        for c in raw_checks
        if c.get("status") in ("fail", "warn")
    ]
    top_ok = sorted(
        [c for c in raw_checks if c.get("status") == "ok"],
        key=lambda x: float(x.get("util") or 0),
        reverse=True,
    )[:3]
    gov_ok = [
        {"label": c.get("label"), "util_pct": round(float(c.get("util") or 0) * 100, 1), "demand": c.get("demand"), "cap": c.get("cap")}
        for c in top_ok
    ]

    pass_sum = (rich_out.get("pass_summary") if isinstance(rich_out, dict) else None) or {
        "total_checks": len(raw_checks),
        "fails": sum(1 for c in raw_checks if c.get("status") == "fail"),
        "warns": sum(1 for c in raw_checks if c.get("status") == "warn"),
    }
    sup = (rich_out.get("superstructure") if isinstance(rich_out, dict) else None) or cur_res.get("S") or {}
    hyd = (rich_out.get("hydraulics_site") if isinstance(rich_out, dict) else None) or cur_res.get("siteCtx") or {}
    qcost = (rich_out.get("quantities_cost") if isinstance(rich_out, dict) else None) or {
        "total_inr": cur_res.get("total"),
        "totals": cur_res.get("totals"),
    }

    ctx: dict[str, Any] = {
        "active_tab": req.active_tab,
        "bridge": snap.get("display", {}),
        "P": p_clean,
        "checks_summary": pass_sum,
        "failing_and_warning_checks": flagged,
        "governing_ok_checks": gov_ok,
        "superstructure": {k: sup.get(k) for k in ("type", "D", "ds", "nG", "sp", "bw", "pass") if sup.get(k) is not None},
        "hydraulics": {k: hyd.get(k) for k in ("frlDef", "hfl", "reqVC", "availVC", "scour", "maxPierH") if hyd.get(k) is not None},
        "cost_cr": round(float(qcost.get("total_inr") or 0) / 1e7, 3) if qcost.get("total_inr") else None,
    }
    raw_sls = (cur_res.get("siteCtx") or {}).get("supportLevels") or (hyd.get("supportLevels") if isinstance(hyd, dict) else None) or []
    if isinstance(raw_sls, list) and raw_sls:
        ctx["support_levels"] = [
            {
                k: sl.get(k)
                for k in ("name", "abut_pos_label", "abut_outside_river", "pier_depth_source", "gl_m", "eff_df_m", "scour_rl_m", "founding_rl_m", "req_founding_rl_m")
                if sl.get(k) is not None
            }
            for sl in raw_sls[:12]
            if isinstance(sl, dict)
        ]
    if snap.get("rebar_economy"):
        ctx["rebar_templates"] = snap["rebar_economy"]
    comp_shapes = snap.get("component_shapes") if isinstance(snap.get("component_shapes"), dict) else None
    if comp_shapes:
        ctx["component_shapes"] = {
            k: comp_shapes.get(k)
            for k in ("psc_girder_profile", "footing_profile", "wing_wall_type", "abut_cap_profile", "pier_cap_profile", "abut_seismic_stoppers")
            if comp_shapes.get(k) is not None
        }
        try:
            from app.component_template_bundle import check_component_shape_2d_compatibility
            bt_live = str(cur_p.get("type") or "").strip().lower()
            if bt_live == "psci":
                compat_sum = {}
                for cid_c in ("psci_girder", "cross_girder", "solid_slab", "abutment", "psc_gad_bearings"):
                    ck = check_component_shape_2d_compatibility(cid_c, P=cur_p, shape_cfg=comp_shapes)
                    compat_sum[cid_c] = "native_2d_and_3d_ready" if ck.get("supported") else f"coming_soon ({'; '.join(ck.get('mismatch_reasons') or [])[:90]})"
                ctx["native_psc_2d_3d_status"] = compat_sum
        except Exception:
            pass

    # CRITICAL FIX (K-38): Only attach a Civil NX run if its bridge_type matches the active Stage-1 bridge!
    if run_ctx and run_ctx.get("final_summary"):
        nx_spec = run_ctx.get("final_spec") or {}
        nx_bt = str(nx_spec.get("bridge_type") or "").strip().lower()
        cur_bt = str(cur_p.get("type") or "").strip().lower()
        if not cur_bt or not nx_bt or nx_bt == cur_bt:
            sm = run_ctx["final_summary"]
            ctx["civil_nx_run"] = {
                "run_id": run_ctx.get("run_id"),
                "bridge_type": nx_bt,
                "L_eff_m": nx_spec.get("L_eff_m"),
                "all_pass": sm.get("all_pass"),
                "worst_dc": sm.get("worst_dc"),
                "flagged": [c for c in (sm.get("checks") or []) if c.get("status") != "PASS"],
            }

    if req.diagram_audit:
        ctx["diagram_audit"] = {"target": req.diagram_audit.get("target"), "overlap_count": req.diagram_audit.get("overlap_count", 0)}
    if vision_critique:
        ctx["diagram_vision_critique"] = vision_critique
    return ctx


def _preserve_immutable_history(raw_hist: list[dict[str, Any]], fallback_hist: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Keep prior user/assistant messages byte-stable & append-only so DeepSeek's 64-token KV Prefix Cache stays warm!"""
    src = raw_hist if raw_hist else fallback_hist
    cleaned: list[dict[str, Any]] = []
    for m in src or []:
        role = str(m.get("role") or "")
        if role not in ("user", "assistant"):
            continue
        txt = str(m.get("content") or "").strip()
        if not txt:
            continue
        # Strip any legacy state wrapper if migrating from an older session
        if "[USER MESSAGE]\n" in txt:
            txt = txt.split("[USER MESSAGE]\n", 1)[1].strip()
        cleaned.append({"role": role, "content": txt})
    # Slide in chunks of 4 turns ONLY when exceeding 16 messages, keeping prefix stable for 8+ turns in a row
    while len(cleaned) > 16:
        cleaned = cleaned[4:]
    return cleaned


def _add_citation(citations_acc: list[dict[str, Any]], seen_ids: set[str], doc: dict[str, Any], heading: str = "", score: float = 1.0) -> None:
    did = str(doc.get("doc_id") or "")
    if not did or did in seen_ids or did.startswith("seed_00_permanent_") or did.startswith("super_00_"):
        return
    seen_ids.add(did)
    citations_acc.append({
        "doc_id": did,
        "title": doc.get("title") or did,
        "category": doc.get("category") or "Engineering KB",
        "code_ref": doc.get("code_ref") or "",
        "section_heading": heading or doc.get("section_heading") or "Overview",
        "score": round(float(score), 4),
    })


def _exec_server_tool(
    name: str,
    args: dict[str, Any],
    citations_acc: list[dict[str, Any]],
    seen_ids: set[str],
    *,
    req: CopilotChatRequest | None = None,
    artifacts_acc: list[dict[str, Any]] | None = None,
    client_actions_acc: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if name == "get_bridge_type_kb":
        bt = str(args.get("bridge_type") or args.get("type") or "").strip().lower()
        guide = kb_index.get_bridge_type_guide(bt)
        if not guide:
            return {"ok": False, "error": f"Unknown bridge_type '{bt}'."}
        _add_citation(citations_acc, seen_ids, guide, "Complete Bridge Type Guide", 5.0)
        return {"ok": True, "bridge_type": bt, "doc_id": guide["doc_id"], "title": guide["title"], "code_ref": guide["code_ref"], "content": guide["content"][:3500]}

    if name == "search_kb":
        q = str(args.get("query") or "").strip()
        cat = str(args.get("category") or "").strip() or None
        snap_p = ((req.stage1_snapshot or {}) if req and isinstance(req.stage1_snapshot, dict) else {}).get("P") or {}
        active_bt = str(snap_p.get("type") or "").strip().lower()
        ql = q.lower()
        mentions_other_bt = any(
            w in ql
            for w in ("arch", "truss", "steel", "composite", "plate girder", "splate", "sbox", "cable", "suspension", "extradosed", "culvert", "boxb", "tbeam", "t-beam", "irc:22", "irc 22", "irc:24", "is:800")
        )
        bt_filter = "" if mentions_other_bt else active_bt
        hits = [
            h
            for h in kb_index.search(q, top_k=5, category=cat, scope="main_ai", bridge_type=bt_filter)
            if not str(h.get("doc_id", "")).startswith("seed_00_permanent_")
        ][:4]
        for h in hits:
            _add_citation(citations_acc, seen_ids, h, h.get("section_heading", ""), h.get("score", 1.0))
        return {
            "ok": True,
            "query": q,
            "hits": [{"doc_id": h["doc_id"], "title": h["title"], "code_ref": h.get("code_ref", ""), "section": h.get("section_heading", ""), "content": str(h.get("content") or "")[:750]} for h in hits],
        }

    if name == "read_kb_doc":
        did = str(args.get("doc_id") or "").strip()
        sq = str(args.get("section_query") or "").strip()
        sec = kb_index.read_document_section(did, section_query=sq, max_chars=3800)
        if not sec:
            return {"ok": False, "error": f"Document '{did}' not found."}
        _add_citation(citations_acc, seen_ids, sec, sq or "Clause Reference", 4.0)
        return {"ok": True, **sec}

    if name == "list_kb_docs":
        cat = str(args.get("category") or "").strip() or None
        docs = kb_index.list_documents(category=cat)
        return {"ok": True, "documents": [{"doc_id": d["doc_id"], "title": d["title"], "category": d["category"], "code_ref": d.get("code_ref", "")} for d in docs[:35]]}

    if name == "inspect_verified_run":
        rid = str(args.get("run_id") or "").strip()
        if not rid:
            runs = [d.name for d in sorted(RUNS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True) if d.is_dir() and (d / "run_summary.json").exists()][:8] if RUNS_DIR.exists() else []
            return {"ok": True, "available_runs": runs}
        rc = _load_run_context(rid)
        if not rc:
            return {"ok": False, "error": f"Run '{rid}' not found."}
        return {"ok": True, "run_id": rid, "final_spec": rc.get("final_spec"), "final_summary": rc.get("final_summary")}

    if name == "record_kb_gap":
        code_doc = str(args.get("code_or_doc") or "Custom Standard/Report").strip()
        topic = str(args.get("topic") or "Additional Engineering Reference").strip()
        reason = str(args.get("reason") or "Additional project/code standard requested.").strip()
        req_rec = kb_index._create_or_get_pending_request(topic, code_doc, "User Reference", reason, topic)
        return {"ok": True, "request": req_rec}

    attached_ids = list(req.attached_file_ids) if req and req.attached_file_ids else []
    cur_p = (req.stage1_snapshot or {}).get("P") if req and isinstance(req.stage1_snapshot, dict) else {}

    if name == "list_uploaded_files":
        files = file_studio.list_staged_files(file_ids=attached_ids if attached_ids else None, limit=25)
        return {
            "ok": True,
            "attached_count": len(attached_ids),
            "files": [
                {
                    "file_id": f["file_id"],
                    "filename": f["filename"],
                    "kind": f["kind"],
                    "size_kb": f["size_kb"],
                    "sheet_names": f.get("sheet_names") or [],
                    "page_count": f.get("page_count") or 0,
                    "summary": f.get("summary") or "",
                }
                for f in files
            ],
        }

    if name == "extract_excel_data":
        fid = str(args.get("file_id") or "").strip()
        if not fid:
            cand = file_studio.list_staged_files(file_ids=attached_ids if attached_ids else None, limit=10)
            excel_f = next((f for f in cand if f.get("kind") in ("excel", "csv")), None)
            if not excel_f:
                return {"ok": False, "error": "No Excel/CSV file is currently staged. Ask the user to attach an Excel/CSV file first."}
            fid = excel_f["file_id"]
        try:
            return file_studio.extract_excel_data(
                fid,
                sheet_name=str(args.get("sheet_name") or ""),
                start_row=int(args.get("start_row") or 1),
                max_rows=int(args.get("max_rows") or 100),
                search_query=str(args.get("search_query") or ""),
                include_formulas=bool(args.get("include_formulas", True)),
                detect_tables=bool(args.get("detect_tables", True)),
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "inspect_uploaded_file":
        fid = str(args.get("file_id") or "").strip() or (attached_ids[0] if attached_ids else "")
        if not fid:
            return {"ok": False, "error": "No file_id provided and no file attached."}
        try:
            return file_studio.inspect_uploaded_file(
                fid,
                section_or_page=str(args.get("section_or_page") or ""),
                search_query=str(args.get("search_query") or ""),
                use_vision_ocr=bool(args.get("use_vision_ocr", False)),
                gemini_api_key=req.gemini_api_key if req else None,
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "extract_bridge_inputs_from_files":
        fids = [str(x).strip() for x in (args.get("file_ids") or []) if str(x).strip()] or attached_ids
        if not fids:
            return {"ok": False, "error": "No uploaded files provided to extract bridge inputs from."}
        try:
            res = file_studio.extract_bridge_inputs_from_files(
                fids,
                current_bridge_params=cur_p if isinstance(cur_p, dict) else {},
                extra_overrides=args.get("extra_overrides") if isinstance(args.get("extra_overrides"), dict) else None,
                gemini_api_key=req.gemini_api_key if req else None,
            )
            applied = False
            if bool(args.get("apply_to_design", False)) and client_actions_acc is not None:
                client_actions_acc.append({
                    "type": "apply_parsed_intake",
                    "label": f"Load Bridge Inputs ({', '.join(res['source_files'][:2])})",
                    "params": {"intake": res["intake"]},
                    "background": False,
                })
                applied = True
            return {
                "ok": True,
                "applied_to_design": applied,
                "source_files": res["source_files"],
                "P_patch": res["P_patch"],
                "survey_pts_count": len(res["survey_pts"]),
                "borehole_layers_count": len(res["borehole_layers"]),
                "hydraulics": res["hydraulics"],
                "derived": res["derived"],
                "file_provenance": res["file_provenance"],
                "missing_items": res["missing_items"][:8],
                "notes": res["notes"][:8],
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "generate_bridge_input_file":
        try:
            gen_payload = dict(args or {})
            if not gen_payload.get("source_file_ids") and attached_ids:
                gen_payload["source_file_ids"] = attached_ids
            if bool(gen_payload.get("include_current_design", True)) and isinstance(cur_p, dict):
                gen_payload["current_bridge_params"] = cur_p
            res = file_studio.generate_bridge_input_file(gen_payload)
            if artifacts_acc is not None and res.get("artifact"):
                artifacts_acc.append(res["artifact"])
            return res
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "create_document":
        try:
            res = file_studio.create_any_document(dict(args or {}))
            if artifacts_acc is not None and res.get("artifact"):
                artifacts_acc.append(res["artifact"])
            return res
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "list_sor_schedules":
        from app import sor_rate_engine
        sor_rate_engine.ensure_sor_schema_and_seed()
        scheds = sor_rate_engine.list_sor_schedules()
        return {"ok": True, "default_sor_id": "jk_jammu_sor_2022_24", "count": len(scheds), "schedules": scheds}

    if name == "lookup_sor_rate":
        from app import sor_rate_engine
        sor_rate_engine.ensure_sor_schema_and_seed()
        sid = args.get("sor_id")
        return sor_rate_engine.lookup_sor_rate(
            query=str(args.get("query") or ""),
            sor_id="jk_jammu_sor_2022_24" if sid is None else str(sid).strip(),
            bridge_key=str(args.get("bridge_key") or ""),
            top_k=max(1, min(25, int(args.get("top_k") or 8))),
        )

    if name == "generate_detailed_bridge_estimate":
        try:
            from app import bridge_estimate_engine
            snap = req.stage1_snapshot if req and isinstance(req.stage1_snapshot, dict) else {}
            rm = {}
            if args.get("client_name"):
                rm["client_name"] = str(args["client_name"]).strip()
            if args.get("project_title"):
                rm["project_title"] = str(args["project_title"]).strip()
            est_payload = {
                "P": snap.get("P") if isinstance(snap.get("P"), dict) else {},
                "res": snap.get("res") if isinstance(snap.get("res"), dict) else {},
                "report_meta": rm,
            }
            res = bridge_estimate_engine.generate_detailed_estimate_pack(
                est_payload,
                sor_id=str(args.get("sor_id") or "jk_jammu_sor_2022_24").strip(),
                gst_pct=float(args.get("gst_pct") if args.get("gst_pct") is not None else 18.0),
                contingency_pct=float(args.get("contingency_pct") if args.get("contingency_pct") is not None else 3.0),
                qc_pct=float(args.get("qc_pct") if args.get("qc_pct") is not None else 1.0),
                carriage_lead_pct=float(args.get("carriage_lead_pct") if args.get("carriage_lead_pct") is not None else 0.0),
            )
            if artifacts_acc is not None:
                for art in res.get("artifacts") or []:
                    artifacts_acc.append(art)
            return {
                "ok": True,
                "estimate": res["estimate"],
                "xlsx_filename": res["xlsx_artifact"]["filename"],
                "pdf_filename": res["pdf_artifact"]["filename"],
                "docx_filename": res["docx_artifact"]["filename"],
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "run_dual_concrete_steel_check":
        try:
            from app.bar_steel_decision_engine import build_bridge_bar_decision_board
            snap = req.stage1_snapshot if req and isinstance(req.stage1_snapshot, dict) else {}
            phase = str(args.get("phase") or "preliminary").strip().lower()
            comp_filter = str(args.get("comp_id") or "").strip().lower()
            run_ctx = _load_run_context(req.active_run_id) if (req and req.active_run_id) else None
            board_payload: dict[str, Any] = {
                "P": snap.get("P") if isinstance(snap.get("P"), dict) else {},
                "res": snap.get("res") if isinstance(snap.get("res"), dict) else {},
                "stage": phase,
                "stage1_checks": ((snap.get("design_output") or {}).get("checks") or (snap.get("res") or {}).get("checks") or []),
            }
            if phase == "post_midas" and run_ctx:
                board_payload["active_run"] = run_ctx
            board = build_bridge_bar_decision_board(board_payload)
            rows = board.get("rows") or []
            if comp_filter:
                rows = [r for r in rows if comp_filter in str(r.get("component") or "").lower() or comp_filter in str(r.get("bridge_component") or "").lower()]
            compact_rows = []
            for r in rows[:45]:
                pa = r.get("proposed_action") if isinstance(r.get("proposed_action"), dict) else {}
                ed = r.get("editable_defaults") if isinstance(r.get("editable_defaults"), dict) else {}
                compact_rows.append({
                    "component": r.get("component"),
                    "bridge_component": r.get("bridge_component"),
                    "template_id": r.get("template_id"),
                    "layer_id": r.get("layer_id"),
                    "mark": r.get("mark"),
                    "role": r.get("role"),
                    "status": r.get("status"),
                    "dc": r.get("dc"),
                    "current": r.get("current_provision"),
                    "recommended": pa.get("new_provision_text"),
                    "target_dia": ed.get("rec_dia_mm"),
                    "target_qty": ed.get("rec_qty_or_spacing"),
                    "mode": ed.get("edit_kind") or r.get("current_mode"),
                    "ast_req": r.get("ast_req"),
                    "ast_prov": r.get("ast_prov"),
                    "unit": r.get("unit"),
                    "mid_zone_check": r.get("mid_zone_check"),
                    "delta_kg": pa.get("delta_kg"),
                    "force_source": r.get("force_source"),
                })
            return {
                "ok": True,
                "phase": board.get("stage", phase),
                "concrete_checks": board.get("concrete_checks") or {},
                "summary": board.get("summary") or {},
                "total_rows": len(rows),
                "rows": compact_rows,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "apply_dual_check_fix":
        try:
            from app.bar_steel_decision_engine import apply_bar_decisions, build_bridge_bar_decision_board
            snap = req.stage1_snapshot if req and isinstance(req.stage1_snapshot, dict) else {}
            phase = str(args.get("phase") or "preliminary").strip().lower()
            raw_decs = [d for d in (args.get("decisions") or []) if isinstance(d, dict)]
            decs: list[dict[str, Any]] = []
            if bool(args.get("apply_all_failing", False)) and not raw_decs:
                run_ctx = _load_run_context(req.active_run_id) if (req and req.active_run_id) else None
                b_pay: dict[str, Any] = {
                    "P": snap.get("P") if isinstance(snap.get("P"), dict) else {},
                    "res": snap.get("res") if isinstance(snap.get("res"), dict) else {},
                    "stage": phase,
                }
                if phase == "post_midas" and run_ctx:
                    b_pay["active_run"] = run_ctx
                board = build_bridge_bar_decision_board(b_pay)
                for r in (board.get("rows") or []):
                    pa = r.get("proposed_action") if isinstance(r.get("proposed_action"), dict) else None
                    if str(r.get("status") or "").lower() == "less" and pa:
                        decs.append({
                            "component": r.get("component"),
                            "bridge_component": r.get("bridge_component"),
                            "template_id": r.get("template_id"),
                            "layer_id": r.get("layer_id"),
                            "mark": r.get("mark"),
                            "params_used": r.get("params_used"),
                            "proposed_action": pa,
                        })
            else:
                for d in raw_decs:
                    if isinstance(d.get("proposed_action"), dict):
                        decs.append(d)
                    else:
                        pa: dict[str, Any] = {}
                        if d.get("target_dia") is not None or d.get("new_dia") is not None:
                            pa["new_dia"] = d.get("new_dia") if d.get("new_dia") is not None else d.get("target_dia")
                        m_d = str(d.get("mode") or "spacing").lower()
                        q_d = d.get("new_qty") if d.get("new_qty") is not None else d.get("target_qty")
                        if q_d is not None:
                            if m_d == "count":
                                pa["new_count"] = q_d
                            else:
                                pa["new_spacing"] = q_d
                        if d.get("new_midPitchMm") is not None:
                            pa["new_midPitchMm"] = d.get("new_midPitchMm")
                        decs.append({
                            "component": d.get("component"),
                            "bridge_component": d.get("bridge_component"),
                            "template_id": d.get("template_id"),
                            "layer_id": d.get("layer_id"),
                            "mark": d.get("mark"),
                            "proposed_action": pa,
                        })
            steel_out = None
            if decs:
                steel_out = apply_bar_decisions({"decisions": decs, "P": snap.get("P") or {}, "res": snap.get("res") or {}})
            conc_patch = _sanitize_stage1_patch(args.get("concrete_patch") if isinstance(args.get("concrete_patch"), dict) else {})
            if client_actions_acc is not None:
                if conc_patch:
                    client_actions_acc.append({
                        "type": "update_stage1_setu",
                        "label": str(args.get("label") or "Apply Concrete Dimension/Grade Upgrade"),
                        "params": {"patch": conc_patch},
                        "background": False,
                    })
                if steel_out or conc_patch:
                    client_actions_acc.append({
                        "type": "sync_dual_check_and_3d",
                        "label": str(args.get("label") or f"Cascade Dual-Check Fix ({len(decs)} bar(s)) to 3D & 2D"),
                        "params": {"applied_bars": len(decs), "has_concrete_patch": bool(conc_patch)},
                        "background": False,
                    })
            return {
                "ok": True,
                "applied_bars_count": len(decs),
                "steel_result": {
                    "applied_changes": (steel_out or {}).get("applied_changes") or [],
                    "applied_components": [c.get("component") for c in ((steel_out or {}).get("applied_components") or []) if isinstance(c, dict)],
                } if steel_out else None,
                "concrete_patch_queued": conc_patch,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    if name == "inspect_psc_shapes_and_124_bars":
        try:
            from app.component_template_bundle import (
                check_component_shape_2d_compatibility,
                get_abutment_live_registry,
                get_component_native_3d_rebar_cage,
                get_cross_girder_live_registry,
                get_deck_slab_live_registry,
                get_gad_bearing_live_registry,
                get_psc_lgirder_live_registry,
            )
            snap = req.stage1_snapshot if req and isinstance(req.stage1_snapshot, dict) else {}
            cur_p_s = snap.get("P") if isinstance(snap.get("P"), dict) else {}
            cur_res_s = snap.get("res") if isinstance(snap.get("res"), dict) else {}
            s_cfg = snap.get("component_shapes") if isinstance(snap.get("component_shapes"), dict) else None
            cid = str(args.get("comp_id") or "all").strip()
            inc_bars = bool(args.get("include_bars", False))
            all_cids = ("psci_girder", "cross_girder", "solid_slab", "abutment", "psc_gad_bearings")
            compat_map = {
                c: check_component_shape_2d_compatibility(c, P=cur_p_s, shape_cfg=s_cfg)
                for c in (all_cids if cid == "all" else (cid,))
            }
            out: dict[str, Any] = {"ok": True, "shape_compatibility": compat_map}
            if cid != "all" and cid in all_cids:
                reg_fn = {
                    "psci_girder": get_psc_lgirder_live_registry,
                    "cross_girder": get_cross_girder_live_registry,
                    "solid_slab": get_deck_slab_live_registry,
                    "abutment": get_abutment_live_registry,
                    "psc_gad_bearings": get_gad_bearing_live_registry,
                }[cid]
                reg_res = reg_fn(app_P=cur_p_s, app_res=cur_res_s)
                reg_inner = reg_res.get("registry") or {}
                out["named_sheets"] = [
                    {"sheet_id": s.get("sheet_id"), "sheet_title": s.get("sheet_title"), "scale": s.get("scale_hint") or s.get("scale")}
                    for s in (reg_res.get("named_sheets") or [])
                ]
                bars_list = reg_inner.get("bars") or []
                out["bar_count_2d"] = len(bars_list)
                if cid != "psc_gad_bearings":
                    c3d = get_component_native_3d_rebar_cage(cid, app_P=cur_p_s, app_res=cur_res_s, shape_cfg=s_cfg)
                    out["native_3d_cage"] = bool(c3d.get("native_3d_cage"))
                    out["bar_count_3d"] = int(c3d.get("mark_count") or 0)
                if inc_bars and bars_list:
                    out["bars"] = [
                        {
                            "mark": b.get("mark"),
                            "dia_mm": b.get("dia_mm") or b.get("dia"),
                            "spacing_spec": b.get("spacing_spec") or b.get("spacing_mm"),
                            "qty": b.get("count_per_girder") or b.get("qty_per_abutment") or b.get("qty_per_span"),
                            "cut_length_mm": b.get("cut_length_mm"),
                            "steel_kg": b.get("steel_kg") or b.get("total_weight_kg"),
                            "function": b.get("function") or b.get("structural_function"),
                        }
                        for b in bars_list[:60]
                    ]
            return out
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    return {"ok": False, "error": f"Unknown server tool '{name}'."}


def _sanitize_stage1_patch(raw_patch: dict[str, Any]) -> dict[str, Any]:
    """Coerce LLM Stage-1 parameter strings (`"M40" -> 40`, `"V" -> 5`, `"28" -> 28.0`) so JS math never sees NaN."""
    int_keys = {"spans", "lanes", "zone", "fckG", "fckD", "fckS", "pfN", "afN", "pfNW", "afNW", "midasNgOv", "wind"}
    float_keys = {
        "total", "W", "foot", "skewDeg", "dischargeQ", "hfl", "frl", "scour", "H", "sbcOv",
        "phiOv", "cOv", "gwtDepth", "pfLen", "afLen", "pfDf", "afDf", "pfRl", "afRlL", "afRlR",
        "pfShaftH", "pfCapBelow", "pfCapRl", "pfB", "pfL", "pfT",
        "afB", "afL", "afT", "pfD", "afD", "Dman", "midasDsOv", "fciRatio", "imp",
        "stWebThkMm", "stTopFlgWMm", "stTopFlgThkMm", "stBotFlgWMm", "stBotFlgThkMm",
    }
    bool_keys = {"river", "cont", "dAuto", "steelSecAuto", "abutRiverAware"}
    roman_zone = {"II": 2, "III": 3, "IV": 4, "V": 5, "2": 2, "3": 3, "4": 4, "5": 5}
    clearable_override_keys = {
        "afDf", "afLen", "afRlL", "afRlR", "afB", "afL", "afT", "afN", "afNW", "afD",
        "pfDf", "pfLen", "pfRl", "pfShaftH", "pfCapBelow", "pfCapRl", "pfB", "pfL", "pfT", "pfN", "pfNW", "pfD",
        "sbcOv", "phiOv", "cOv", "gwtDepth", "midasDsOv", "midasNgOv",
    }
    clean: dict[str, Any] = {}
    for k, v in (raw_patch or {}).items():
        if v is None:
            if k in clearable_override_keys:
                clean[k] = None
            continue
        if k in bool_keys:
            if isinstance(v, bool):
                clean[k] = v
            elif isinstance(v, str):
                clean[k] = v.strip().lower() in ("true", "1", "yes", "on")
            else:
                clean[k] = bool(v)
        elif k == "zone":
            s = re.sub(r"(?i)^zone\s*", "", str(v).strip()).upper()
            if s in roman_zone:
                clean[k] = roman_zone[s]
            else:
                m = re.search(r"[2-5]", s)
                if m:
                    clean[k] = int(m.group(0))
        elif k in ("fckG", "fckD", "fckS"):
            m = re.search(r"(\d+(?:\.\d+)?)", str(v))
            if m:
                clean[k] = max(20, min(80, int(round(float(m.group(1))))))
        elif k in int_keys:
            m = re.search(r"-?\d+(?:\.\d+)?", str(v))
            if m:
                clean[k] = int(round(float(m.group(0))))
        elif k in ("pierDepthMode", "pierCapTopMode", "abutDepthMode"):
            sv = str(v).strip().lower()
            if sv in ("auto", "uniform", "individual"):
                clean[k] = sv
        elif k == "pierCapTops" and isinstance(v, dict):
            pc_clean: dict[str, dict[str, Any]] = {}
            for p_key, p_val in v.items():
                pk_norm = str(p_key).strip().upper()
                if not re.match(r"^P\d+$", pk_norm) or not isinstance(p_val, dict):
                    continue
                ent_c: dict[str, Any] = {"shaftH": None, "capBelow": None, "capRl": None}
                if p_val.get("capRl") is not None:
                    m_cr = re.search(r"-?\d+(?:\.\d+)?", str(p_val["capRl"]))
                    if m_cr:
                        ent_c["capRl"] = float(m_cr.group(0))
                elif p_val.get("capBelow") is not None:
                    m_cb = re.search(r"-?\d+(?:\.\d+)?", str(p_val["capBelow"]))
                    if m_cb:
                        ent_c["capBelow"] = float(m_cb.group(0))
                elif p_val.get("shaftH") is not None:
                    m_sh = re.search(r"-?\d+(?:\.\d+)?", str(p_val["shaftH"]))
                    if m_sh and float(m_sh.group(0)) > 0:
                        ent_c["shaftH"] = float(m_sh.group(0))
                if ent_c["capRl"] is not None or ent_c["capBelow"] is not None or ent_c["shaftH"] is not None:
                    pc_clean[pk_norm] = ent_c
            if pc_clean:
                clean[k] = pc_clean
                clean.setdefault("pierCapTopMode", "individual")
        elif k == "pierDepths" and isinstance(v, dict):
            pd_clean: dict[str, dict[str, Any]] = {}
            for p_key, p_val in v.items():
                pk_norm = str(p_key).strip().upper()
                if not re.match(r"^P\d+$", pk_norm) or not isinstance(p_val, dict):
                    continue
                ent: dict[str, Any] = {"df": None, "rl": None}
                if p_val.get("rl") is not None:
                    m_rl = re.search(r"-?\d+(?:\.\d+)?", str(p_val["rl"]))
                    if m_rl:
                        ent["rl"] = float(m_rl.group(0))
                elif p_val.get("df") is not None:
                    m_df = re.search(r"-?\d+(?:\.\d+)?", str(p_val["df"]))
                    if m_df and float(m_df.group(0)) > 0:
                        ent["df"] = float(m_df.group(0))
                if ent["rl"] is not None or ent["df"] is not None:
                    pd_clean[pk_norm] = ent
            if pd_clean:
                clean[k] = pd_clean
                clean.setdefault("pierDepthMode", "individual")
        elif k in float_keys:
            m = re.search(r"-?\d+(?:\.\d+)?", str(v))
            if m:
                val = float(m.group(0))
                clean[k] = int(val) if val.is_integer() and k in ("total",) else val
        else:
            clean[k] = v
    if "spans" in clean:
        n_piers_patch = max(0, int(clean["spans"]) - 1)
        if n_piers_patch == 0:
            clean["pierDepthMode"] = "auto"
            clean["pierDepths"] = {}
            clean["pierCapTopMode"] = "auto"
            clean["pierCapTops"] = {}
        else:
            for dict_k in ("pierDepths", "pierCapTops"):
                if isinstance(clean.get(dict_k), dict):
                    clean[dict_k] = {
                        pk: pv for pk, pv in clean[dict_k].items()
                        if re.match(r"^P\d+$", str(pk).upper()) and 1 <= int(str(pk)[1:]) <= n_piers_patch
                    }
    return clean


def _translate_client_tool_call(name: str, args: dict[str, Any]) -> dict[str, Any] | None:
    """Map native LLM client tool_call to frontend DL_BRIDGE action schema."""
    if name == "update_bridge_parameters":
        patch = _sanitize_stage1_patch(args.get("patch") if isinstance(args.get("patch"), dict) else {})
        if not patch:
            return None
        return {
            "type": "update_stage1_setu",
            "label": str(args.get("label") or "Update Bridge Parameters"),
            "params": {"patch": patch},
            "background": False,
        }
    if name == "auto_correct_stage1":
        return {
            "type": "auto_correct_stage1",
            "label": str(args.get("label") or "Auto-Correct Stage-1 Checks"),
            "params": {},
            "background": False,
        }
    if name == "control_3d_view":
        return {
            "type": "control_3d_view",
            "label": str(args.get("label") or f"Switch Viewport ({args.get('mode', '3d')})"),
            "params": {k: v for k, v in args.items() if k in ("mode", "rebar", "xray", "camera", "export_json")},
            "background": False,
        }
    if name == "switch_tab":
        tb = str(args.get("tab") or "checks")
        return {
            "type": "switch_tab",
            "label": f"Open '{tb}' Tab",
            "params": {"tab": tb},
            "background": False,
        }
    if name == "pin_compare_options":
        return {
            "type": "pin_compare_options",
            "label": str(args.get("label") or "Pin Options to Compare A–D"),
            "params": {k: v for k, v in args.items() if k in ("slot", "from_research", "count")},
            "background": False,
        }
    if name == "update_component_shapes":
        patch = args.get("patch") if isinstance(args.get("patch"), dict) else {}
        preset_id = str(args.get("preset_id") or "").strip()
        if not patch and not preset_id:
            return None
        return {
            "type": "update_component_shapes",
            "label": str(args.get("label") or (f"Apply Shape Preset ({preset_id})" if preset_id else "Update 3D/2D Component Shapes")),
            "params": {"patch": patch, "preset_id": preset_id},
            "background": False,
        }
    if name == "export_deliverable":
        k = str(args.get("kind") or "handover_pack")
        if k in ("psc_15sheet_zip", "psc_component_zip", "psc_sheet_pdf", "psc_sheet_dxf"):
            cid = str(args.get("comp_id") or "psci_girder").strip()
            sid = str(args.get("sheet_id") or "").strip()
            lbl_map = {
                "psc_15sheet_zip": "Export Complete 15-Sheet PSC Native AutoCAD + 5×3D Master Pack (.zip)",
                "psc_component_zip": f"Export Native 3D + 2D AutoCAD Pack ({cid}) (.zip)",
                "psc_sheet_pdf": f"Export White A1 Vector PDF ({cid}{' · ' + sid if sid else ''})",
                "psc_sheet_dxf": f"Export Native AutoCAD R2018 DXF ({cid}{' · ' + sid if sid else ''})",
            }
            return {
                "type": "export_psc_native",
                "label": lbl_map[k],
                "params": {"kind": k, "comp_id": cid, "sheet_id": sid},
                "background": False,
            }
        if k == "handover_pack":
            return {
                "type": "export_handover_pack",
                "label": "Export Complete 3D BIM + MIDAS Handover Pack (.zip)",
                "params": {},
                "background": False,
            }
        if k == "sample_xlsx":
            return {"type": "download_sample_input", "label": "Download Sample Excel Input", "params": {"kind": "xlsx"}, "background": False}
        if k == "cim_zip":
            return {"type": "download_cim_zip", "label": "Download CIM V210 Pack (.zip)", "params": {}, "background": False}
        return {"type": "export_stage1", "label": f"Export Stage-1 ({k.upper()})", "params": {"kind": k}, "background": False}
    if name == "apply_midas_verified_sizes":
        return {"type": "apply_midas_verified_sizes", "label": "Apply Verified MIDAS Civil NX Sizes", "params": {}, "background": False}
    if name == "start_background_task":
        tp = str(args.get("task_type") or "").strip()
        if tp not in _BACKGROUND_ACTION_TYPES:
            return None
        pr = dict(args.get("params") or {}) if isinstance(args.get("params"), dict) else {}
        if tp == "run_stage2_midas" and not pr:
            pr = {"max_iters": 2, "auto_optimize": True, "auto_cim_pack": True, "capture_views": True}
        return {
            "type": tp,
            "label": str(args.get("label") or tp.replace("_", " ").title()),
            "params": pr,
            "background": True,
        }
    return None


def _accumulate_usage(acc: dict[str, int | float], u: dict[str, int]) -> None:
    for k in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens", "prompt_cache_miss_tokens"):
        acc[k] = int(acc.get(k, 0)) + int(u.get(k) or 0)
    tot_p = int(acc.get("prompt_tokens") or 0)
    acc["cache_hit_pct"] = round(100.0 * int(acc.get("prompt_cache_hit_tokens") or 0) / tot_p, 1) if tot_p > 0 else 0.0
    c_inr, s_inr = llm_provider.compute_usage_cost_inr(acc)
    acc["turn_cost_inr"] = c_inr
    acc["turn_kv_saved_inr"] = s_inr


def _build_offline_fallback_reply(
    req: CopilotChatRequest,
    actions: list[dict[str, Any]],
    compact_ctx: dict[str, Any],
) -> str:
    hi = _is_hindi_or_hinglish(req.message)
    br = compact_ctx.get("bridge") or {}
    title = br.get("type") or br.get("title") or "Bridge"
    span = br.get("span") or ""
    fails = int((compact_ctx.get("checks_summary") or {}).get("fails") or 0)
    if _is_conversational_or_greeting(req.message):
        if hi:
            st_txt = "सभी चेक्स पास हैं" if fails == 0 else f"{fails} चेक पर ध्यान देने की ज़रूरत है"
            return f"नमस्ते! अभी स्क्रीन पर **{title}** ({span}) खुला है, जिसमें {st_txt}। बताइए, इस ब्रिज में क्या डिस्कस या अपडेट करना चाहेंगे?"
        st_txt = "all checks pass" if fails == 0 else f"{fails} check(s) need attention"
        return f"Hello! Your active model is **{title}** ({span}), where {st_txt}. What would you like to discuss, optimize, or automate?"
    if actions:
        lbls = ", ".join(a["label"] for a in actions)
        return f"**{lbls}** शुरू कर दिया गया है। किसी भी बिंदु पर चर्चा करनी हो तो बेझिझक लिखें।" if hi else f"Started **{lbls}**. Let me know what you'd like to review or adjust next."

    low = (req.message or "").lower()
    if "midas" in low and ("round" in low or "iter" in low or "pass" in low):
        return (
            "**MIDAS Civil NX में कई राउंड (Iterations) की वास्तविक आवश्यकता:**\n"
            "- **1 राउंड ही 95% मामलों में पर्याप्त है:** यदि आपके Stage-1 डिज़ाइन के सभी IRC चेक्स पहले पास में सुरक्षित हैं, तो **केवल 1-Pass FEA Verification** पूरा काम कर देता है (5 राउंड की कोई ज़रूरत नहीं)।\n"
            "- **दूसरा राउंड कब काम आता है:** केवल तब जब पहले FEA पास में कोई चेक (जैसे deflection या stress) फेल हो — ऐप फेल मेंबर का साइज़ बढ़ाकर **Round 2** में बदले हुए self-weight व stiffness के साथ दोबारा FEA वेरिफ़ाई करता है। इसलिए स्मार्ट डिफ़ॉल्ट अब **1–2 Rounds (Early-Stop)** है।"
        )
    kb_hits = [h for h in kb_index.search(req.message, top_k=2) if not str(h.get("doc_id", "")).startswith("seed_00_permanent_")]
    if kb_hits and float(kb_hits[0].get("score") or 0) >= 0.40:
        h0 = kb_hits[0]
        snip = re.sub(r"\s+", " ", str(h0.get("content") or "")).strip()[:420]
        return (
            f"**{h0.get('title', 'Engineering Reference')} ({h0.get('section_heading', '')}):**\n"
            f"{snip}\n\n"
            f"*(नोट: क्लाउड AI सेवा इस क्षण ऑफ़लाइन/अनुपलब्ध थी, इसलिए यह उत्तर सीधे स्थानीय Knowledge Base से दिया गया है।)*"
        )
    return (
        f"⚠️ **AI मॉडल सेवा से इस क्षण संपर्क नहीं हो सका** (नेटवर्क या API कोटा सीमा)। "
        f"अभी सक्रिय ब्रिज **{title}** ({span}) है — कृपया `⚙ Settings` में API कनेक्शन जाँचें या सीधे कमांड लिखें।"
        if hi
        else f"⚠️ **Could not reach the live AI provider** (network or API quota). Active bridge is **{title}** ({span}) — please check API keys in `⚙ Settings` or try again."
    )


def _maybe_attach_implicit_code_citation(
    msg: str,
    citations_acc: list[dict[str, Any]],
    seen_ids: set[str],
    *,
    bridge_type: str = "",
    llm_grounded: bool = True,
) -> None:
    """If the user explicitly asked an IRC/IS code question and LLM answered directly, attach verified KB citation."""
    if not llm_grounded or citations_acc or _is_conversational_or_greeting(msg):
        return
    low = (msg or "").lower()
    if any(k in low for k in ("irc:", "irc ", "is:", "clearance", "scour", "waterway", "seismic", "deflection", "liquefaction", "bearing")):
        bt = (bridge_type or "").lower()
        is_conc_bridge = bt in ("psci", "tbeam", "box", "slab", "boxb")
        hits = [h for h in kb_index.search(msg, top_k=4) if not str(h.get("doc_id", "")).startswith("seed_00_permanent_")]
        for h in hits:
            cref = str(h.get("code_ref") or h.get("title") or "").upper()
            # Never attach steel-only codes (IRC:22 / IRC:24 / IS:800) onto pure concrete bridges unless explicitly asked!
            if is_conc_bridge and any(sc in cref for sc in ("IRC:22", "IRC:24", "IS:800")) and not any(sc.lower() in low for sc in ("irc:22", "irc 22", "irc:24", "irc 24", "is:800", "steel")):
                continue
            if float(h.get("score") or 0) >= 0.55:
                _add_citation(citations_acc, seen_ids, h, h.get("section_heading", ""), h.get("score", 1.0))
                if len(citations_acc) >= 2:
                    break


def _build_turn_tail_message(req: CopilotChatRequest, compact_ctx: dict[str, Any]) -> str:
    ctx_json = json.dumps(compact_ctx, separators=(",", ":"), ensure_ascii=False)
    parts = [req.message]
    if req.attached_file_ids:
        staged = file_studio.list_staged_files(file_ids=list(req.attached_file_ids), limit=20)
        if staged:
            compact_files = [
                {
                    "file_id": f["file_id"],
                    "filename": f["filename"],
                    "kind": f["kind"],
                    "size_kb": f["size_kb"],
                    "sheets": f.get("sheet_names") or [],
                    "summary": f.get("summary") or "",
                }
                for f in staged
            ]
            parts.append(f"[ATTACHED UPLOADED FILES]\n{json.dumps(compact_files, separators=(',', ':'), ensure_ascii=False)}")
    if req.tool_feedback:
        fb_json = json.dumps(req.tool_feedback, separators=(",", ":"), ensure_ascii=False)[:2400]
        parts.append(f"[COMPLETED ACTION / BACKGROUND TASK RESULTS]\n{fb_json}")
    parts.append(f"[CURRENT LIVE BRIDGE STATE]\n{ctx_json}")
    return "\n\n".join(parts)


def handle_copilot_chat(req: CopilotChatRequest) -> dict[str, Any]:
    """Synchronous JSON endpoint (`/api/copilot/chat`) powered by Native Tool Calling + Prefix Caching."""
    kb_index.ensure_seeded(False)
    det_actions, meta = _plan_deterministic_actions(req)
    run_ctx = _load_run_context(req.active_run_id)
    diagram_preview_url = _save_diagram_snapshot(req.diagram_image_b64)
    vision_critique = (
        llm_provider.analyze_diagram_vision(
            req.diagram_image_b64 or "",
            "Inspect this civil bridge GA elevation and deck cross-section for overlaps, bearing seating, HFL/VC clarity, and foundation connection.",
            req.gemini_api_key,
        )
        if req.diagram_image_b64
        else None
    )

    compact_ctx = _build_compact_design_context(req, run_ctx, vision_critique)
    base_hist = _preserve_immutable_history(req.llm_history, req.history)
    tail_user_msg = _build_turn_tail_message(req, compact_ctx)
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": tail_user_msg}]
    frozen_sys = get_frozen_system_prompt(req.super_instruction)

    citations_acc: list[dict[str, Any]] = []
    seen_doc_ids: set[str] = set()
    gap_req: dict[str, Any] | None = None
    step_trace: list[str] = []
    client_actions: list[dict[str, Any]] = []
    artifacts_acc: list[dict[str, Any]] = []
    token_usage: dict[str, int | float] = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "prompt_cache_hit_tokens": 0,
        "prompt_cache_miss_tokens": 0,
        "cache_hit_pct": 0.0,
        "turn_cost_inr": 0.0,
        "turn_kv_saved_inr": 0.0,
    }

    if not _is_conversational_or_greeting(req.message) and req.tool_feedback is None:
        # Only check for explicit external code gap (e.g., AASHTO/Eurocode) without polluting greetings
        for pat, code_or_doc, topic, category, reason in kb_index._EXTERNAL_GAP_CATALOG:
            if pat.search(req.message) and not kb_index._is_code_already_indexed(code_or_doc):
                gap_req = kb_index._create_or_get_pending_request(topic, code_or_doc, category, reason, req.message)
                break

    mode = "deterministic_kb"
    final_prose_parts: list[str] = []
    reasoning_parts: list[str] = []
    t_prof = llm_provider.resolve_thinking_profile(
        "high" if (req.thinking_level == "standard" and req.ai_budget_mode == "deep") else req.thinking_level
    )
    max_hops = int(t_prof["max_hops"])

    for hop in range(max_hops):
        turn_res, ds_mode, usage = llm_provider.call_deepseek_tools_turn(
            frozen_sys,
            cum_msgs,
            tools=COPILOT_TOOLS,
            thinking_level=t_prof["level"],
            max_tokens=int(t_prof["max_tokens"]),
            temperature=t_prof["temperature"],
            prefer_fast_chat=not bool(t_prof["is_reasoner"]),
            timeout_s=float(t_prof["timeout_s"]),
        )
        _accumulate_usage(token_usage, usage)
        if not turn_res:
            break

        mode = "deepseek_grounded" if str(ds_mode).startswith(("deepseek", "gemini")) else str(ds_mode)
        if turn_res.get("reasoning"):
            reasoning_parts.append(str(turn_res["reasoning"]).strip())
        if turn_res.get("content"):
            final_prose_parts.append(str(turn_res["content"]).strip())

        tcs = turn_res.get("tool_calls") or []
        if not tcs:
            break

        cum_msgs.append(turn_res["raw_assistant_msg"])
        has_server_tool = False
        for tc in tcs:
            tname = tc["name"]
            targs = tc["args"]
            if tname in _SERVER_TOOL_NAMES:
                has_server_tool = True
                res_obj = _exec_server_tool(
                    tname,
                    targs,
                    citations_acc,
                    seen_doc_ids,
                    req=req,
                    artifacts_acc=artifacts_acc,
                    client_actions_acc=client_actions,
                )
                if tname == "record_kb_gap" and res_obj.get("request"):
                    gap_req = res_obj["request"]
                arg_lbl = targs.get("filename") or targs.get("title") or targs.get("sheet_name") or targs.get("doc_id") or targs.get("bridge_type") or targs.get("query") or targs.get("file_id") or ""
                step_trace.append(f"{tname}({str(arg_lbl)[:32]})")
                cum_msgs.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(res_obj, separators=(",", ":"), ensure_ascii=False),
                })
            else:
                act = _translate_client_tool_call(tname, targs)
                if act:
                    client_actions.append(act)
                    step_trace.append(act["label"])
                cum_msgs.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(
                        {
                            "ok": True,
                            "dispatched": True,
                            "execution_mode": "background_async" if (act and act.get("background")) else "foreground_client",
                            "note": "Action queued for browser execution. Explain clearly to the user what you just triggered and invite further discussion.",
                        },
                        separators=(",", ":"),
                    ),
                })

        if not has_server_tool and final_prose_parts:
            # Already spoke AND emitted client/background actions; no extra hop needed unless silent!
            break

    # Merge explicit deterministic actions if LLM didn't emit that action type yet (and backfill omitted deterministic Stage-1 keys!)
    if req.tool_feedback is None and meta.get("explicit_ui_request") and not gap_req:
        seen_tp = {a["type"] for a in client_actions}
        for da in det_actions:
            if da["type"] not in seen_tp:
                client_actions.append(da)
                seen_tp.add(da["type"])
            elif da["type"] == "update_stage1_setu":
                da_patch = (da.get("params") or {}).get("patch") or {}
                for ca in client_actions:
                    if ca.get("type") == "update_stage1_setu":
                        ca_patch = ca.setdefault("params", {}).setdefault("patch", {})
                        for dk, dv in da_patch.items():
                            ca_patch.setdefault(dk, dv)

    reply_txt = "\n\n".join(p for p in final_prose_parts if p).strip()
    reply_txt = llm_provider.salvage_clean_prose(reply_txt)
    if not reply_txt:
        reply_txt = _build_offline_fallback_reply(req, client_actions, compact_ctx)

    bt_cur = str(((req.stage1_snapshot or {}).get("P") or {}).get("type") or "")
    _maybe_attach_implicit_code_citation(
        req.message,
        citations_acc,
        seen_doc_ids,
        bridge_type=bt_cur,
        llm_grounded=(mode != "deterministic_kb"),
    )

    fg_actions = [a for a in client_actions if not a.get("background")]
    bg_tasks = [a for a in client_actions if a.get("background")]
    needs_fg_followup = bool(
        req.allow_agent_loop
        and int(req.loop_depth or 0) < 2
        and req.tool_feedback is None
        and any(a["type"] in ("update_stage1_setu", "auto_correct_stage1", "load_preset", "apply_midas_verified_sizes") for a in fg_actions)
    )

    updated_hist = [*base_hist, {"role": "user", "content": req.message.strip()}, {"role": "assistant", "content": reply_txt}]
    while len(updated_hist) > 16:
        updated_hist = updated_hist[4:]

    return {
        "ok": True,
        "needs_followup": needs_fg_followup,
        "reply": reply_txt,
        "reasoning": "\n\n".join(r for r in reasoning_parts if r).strip(),
        "thinking_level": t_prof["level"],
        "mode": mode,
        "actions": client_actions,
        "foreground_actions": fg_actions,
        "background_tasks": bg_tasks,
        "artifacts": artifacts_acc,
        "citations": citations_acc[:5],
        "kb_gap_request": gap_req,
        "suggested_next_steps": [],
        "kb_stats": kb_index.get_stats(),
        "llm_history": updated_hist,
        "step_trace": step_trace,
        "token_usage": token_usage,
        "economy": llm_provider.get_economy_summary(),
        "diagram_preview_url": diagram_preview_url,
    }


def _sse_pack(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_copilot_chat(req: CopilotChatRequest) -> Generator[str, None, None]:
    """Live SSE Streaming endpoint (`POST /api/copilot/stream`) for real-time interactive Consultant Chat + Background Tasks."""
    kb_index.ensure_seeded(False)
    det_actions, meta = _plan_deterministic_actions(req)
    run_ctx = _load_run_context(req.active_run_id)
    diagram_preview_url = _save_diagram_snapshot(req.diagram_image_b64)
    vision_critique = (
        llm_provider.analyze_diagram_vision(
            req.diagram_image_b64 or "",
            "Inspect this civil bridge GA elevation and deck cross-section for overlaps, bearing seating, HFL/VC clarity, and foundation connection.",
            req.gemini_api_key,
        )
        if req.diagram_image_b64
        else None
    )

    compact_ctx = _build_compact_design_context(req, run_ctx, vision_critique)
    base_hist = _preserve_immutable_history(req.llm_history, req.history)
    tail_user_msg = _build_turn_tail_message(req, compact_ctx)
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": tail_user_msg}]
    frozen_sys = get_frozen_system_prompt(req.super_instruction)

    citations_acc: list[dict[str, Any]] = []
    seen_doc_ids: set[str] = set()
    gap_req: dict[str, Any] | None = None
    step_trace: list[str] = []
    client_actions: list[dict[str, Any]] = []
    artifacts_acc: list[dict[str, Any]] = []
    token_usage: dict[str, int | float] = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "prompt_cache_hit_tokens": 0,
        "prompt_cache_miss_tokens": 0,
        "cache_hit_pct": 0.0,
        "turn_cost_inr": 0.0,
        "turn_kv_saved_inr": 0.0,
    }

    if not _is_conversational_or_greeting(req.message) and req.tool_feedback is None:
        for pat, code_or_doc, topic, category, reason in kb_index._EXTERNAL_GAP_CATALOG:
            if pat.search(req.message) and not kb_index._is_code_already_indexed(code_or_doc):
                gap_req = kb_index._create_or_get_pending_request(topic, code_or_doc, category, reason, req.message)
                break

    mode = "deterministic_kb"
    all_prose_parts: list[str] = []
    all_reasoning_parts: list[str] = []
    t_prof = llm_provider.resolve_thinking_profile(
        "high" if (req.thinking_level == "standard" and req.ai_budget_mode == "deep") else req.thinking_level
    )
    max_hops = int(t_prof["max_hops"])

    for hop in range(max_hops):
        turn_end_data: dict[str, Any] | None = None
        if hop > 0 and all_prose_parts:
            yield _sse_pack("delta", {"text": "\n\n"})
        if hop > 0 and all_reasoning_parts and t_prof["is_reasoner"]:
            yield _sse_pack("reasoning", {"text": "\n\n"})

        for ev_type, ev_payload in llm_provider.stream_deepseek_tools_turn(
            frozen_sys,
            cum_msgs,
            tools=COPILOT_TOOLS,
            thinking_level=t_prof["level"],
            max_tokens=int(t_prof["max_tokens"]),
            temperature=t_prof["temperature"],
            timeout_s=float(t_prof["timeout_s"]),
        ):
            if ev_type == "reasoning":
                yield _sse_pack("reasoning", {"text": str(ev_payload)})
            elif ev_type == "delta":
                yield _sse_pack("delta", {"text": str(ev_payload)})
            elif ev_type == "turn_end":
                turn_end_data = ev_payload
            elif ev_type == "error":
                turn_end_data = None

        if not turn_end_data:
            break

        _accumulate_usage(token_usage, turn_end_data.get("usage") or {})
        ds_mode = str(turn_end_data.get("mode") or "")
        if ds_mode:
            mode = "deepseek_grounded" if ds_mode.startswith(("deepseek", "gemini")) else ds_mode

        hop_reason = str(turn_end_data.get("reasoning") or "").strip()
        if hop_reason:
            all_reasoning_parts.append(hop_reason)

        hop_txt = str(turn_end_data.get("content") or "").strip()
        if hop_txt:
            all_prose_parts.append(hop_txt)

        tcs = turn_end_data.get("tool_calls") or []
        if not tcs:
            break

        cum_msgs.append(turn_end_data["raw_assistant_msg"])
        has_server_tool = False

        for tc in tcs:
            tname = tc["name"]
            targs = tc["args"]
            if tname in _SERVER_TOOL_NAMES:
                has_server_tool = True
                arg_lbl = targs.get("filename") or targs.get("title") or targs.get("sheet_name") or targs.get("doc_id") or targs.get("bridge_type") or targs.get("query") or targs.get("file_id") or ""
                if tname == "extract_excel_data":
                    step_lbl = f"Extracting Excel: {str(arg_lbl or 'all sheets')[:34]}"
                elif tname == "inspect_uploaded_file":
                    step_lbl = f"Reading File: {str(arg_lbl)[:34]}"
                elif tname == "extract_bridge_inputs_from_files":
                    step_lbl = "Extracting Bridge Inputs from Files"
                elif tname == "generate_bridge_input_file":
                    step_lbl = f"Building Input File ({str(targs.get('format') or 'xlsx').upper()})"
                elif tname == "create_document":
                    step_lbl = f"Creating {str(targs.get('format') or 'doc').upper()}: {str(arg_lbl)[:28]}"
                elif tname == "list_uploaded_files":
                    step_lbl = "Listing Attached Files"
                elif tname == "list_sor_schedules":
                    step_lbl = "Listing KB SOR Schedules"
                elif tname == "lookup_sor_rate":
                    step_lbl = f"Fetching KB SOR Rate: {str(arg_lbl or targs.get('bridge_key') or 'SOR')[:30]}"
                elif tname == "generate_detailed_bridge_estimate":
                    step_lbl = f"Building 7-Sheet SOR Estimate ({str(targs.get('sor_id') or 'Jammu SOR')[:20]})"
                else:
                    step_lbl = f"Reading KB: {tname}({str(arg_lbl)[:34]})"
                step_trace.append(step_lbl)
                yield _sse_pack("step", {"label": step_lbl})
                prev_art_n = len(artifacts_acc)
                prev_act_n = len(client_actions)
                res_obj = _exec_server_tool(
                    tname,
                    targs,
                    citations_acc,
                    seen_doc_ids,
                    req=req,
                    artifacts_acc=artifacts_acc,
                    client_actions_acc=client_actions,
                )
                for new_art in artifacts_acc[prev_art_n:]:
                    yield _sse_pack("file_artifact", new_art)
                for new_act in client_actions[prev_act_n:]:
                    yield _sse_pack("bg_task" if new_act.get("background") else "client_action", new_act)
                if tname == "record_kb_gap" and res_obj.get("request"):
                    gap_req = res_obj["request"]
                cum_msgs.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(res_obj, separators=(",", ":"), ensure_ascii=False),
                })
            else:
                act = _translate_client_tool_call(tname, targs)
                if act:
                    client_actions.append(act)
                    step_trace.append(act["label"])
                    yield _sse_pack("bg_task" if act.get("background") else "client_action", act)
                cum_msgs.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(
                        {
                            "ok": True,
                            "dispatched": True,
                            "execution_mode": "background_async" if (act and act.get("background")) else "foreground_client",
                            "note": "Dispatched to live workspace. Summarize briefly for the user.",
                        },
                        separators=(",", ":"),
                    ),
                })

        if not has_server_tool and all_prose_parts:
            break

    if req.tool_feedback is None and meta.get("explicit_ui_request") and not gap_req:
        seen_tp = {a["type"] for a in client_actions}
        for da in det_actions:
            if da["type"] not in seen_tp:
                client_actions.append(da)
                seen_tp.add(da["type"])
                yield _sse_pack("bg_task" if da.get("background") else "client_action", da)
            elif da["type"] == "update_stage1_setu":
                da_patch = (da.get("params") or {}).get("patch") or {}
                for ca in client_actions:
                    if ca.get("type") == "update_stage1_setu":
                        ca_patch = ca.setdefault("params", {}).setdefault("patch", {})
                        added_any = False
                        for dk, dv in da_patch.items():
                            if dk not in ca_patch:
                                ca_patch[dk] = dv
                                added_any = True
                        if added_any:
                            yield _sse_pack("client_action", ca)

    reply_txt = llm_provider.salvage_clean_prose("\n\n".join(p for p in all_prose_parts if p).strip())
    if not reply_txt:
        reply_txt = _build_offline_fallback_reply(req, client_actions, compact_ctx)
        yield _sse_pack("delta", {"text": reply_txt})

    bt_cur = str(((req.stage1_snapshot or {}).get("P") or {}).get("type") or "")
    _maybe_attach_implicit_code_citation(
        req.message,
        citations_acc,
        seen_doc_ids,
        bridge_type=bt_cur,
        llm_grounded=(mode != "deterministic_kb"),
    )

    fg_actions = [a for a in client_actions if not a.get("background")]
    bg_tasks = [a for a in client_actions if a.get("background")]
    needs_fg_followup = bool(
        req.allow_agent_loop
        and int(req.loop_depth or 0) < 2
        and req.tool_feedback is None
        and any(a["type"] in ("update_stage1_setu", "auto_correct_stage1", "load_preset", "apply_midas_verified_sizes") for a in fg_actions)
    )

    updated_hist = [*base_hist, {"role": "user", "content": req.message.strip()}, {"role": "assistant", "content": reply_txt}]
    while len(updated_hist) > 16:
        updated_hist = updated_hist[4:]

    yield _sse_pack(
        "done",
        {
            "ok": True,
            "needs_followup": needs_fg_followup,
            "reply": reply_txt,
            "reasoning": "\n\n".join(r for r in all_reasoning_parts if r).strip(),
            "thinking_level": t_prof["level"],
            "mode": mode,
            "actions": client_actions,
            "foreground_actions": fg_actions,
            "background_tasks": bg_tasks,
            "artifacts": artifacts_acc,
            "citations": citations_acc[:5],
            "kb_gap_request": gap_req,
            "kb_stats": kb_index.get_stats(),
            "llm_history": updated_hist,
            "step_trace": step_trace,
            "token_usage": token_usage,
            "economy": llm_provider.get_economy_summary(),
            "diagram_preview_url": diagram_preview_url,
        },
    )
