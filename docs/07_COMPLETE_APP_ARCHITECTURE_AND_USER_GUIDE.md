# Design Line Smart Bridge — Automated MIDAS Civil NX & CIM V210 Suite: Architecture & User Guide

**Project Root:** `C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\Design_Line_Smart_Bridge_MIDAS\`  
**Consultancy Brand (`G-08`):** Design Line Consultancy Services Pvt. Ltd. / Aaklan Infra Consultancy  
**Native Software Stack (`G-04`, `G-11`):**
- **Stage 1 (Deterministic Zero-AI Concept & Detailed PSC):** `Design Line Smart Bridge.html` (`SETU` + `PSC_APP` engines preserved intact)
- **Stage 2 (Closed-Loop Autonomous FEM):** **MIDAS CIVIL NX 2026 (v2.3 / v9.7.5)** via silent HKCU Registry Open REST API (`backend/midas_connector.py`)
- **Stage 3 (Native 3D BrIM & Production Drawings):** **MIDAS CIM V210** (`CIM.exe`) + **MIDAS CAD INFRA-DESIGN V210** (`midasInfraDesign.exe`)

---

## 1. Quick Launch Guide (Double-Click Windows Desktop App)

1. Ensure **MIDAS CIVIL NX 2026** is open with **API Connected** (`[Apps] > [API] > [API Settings] > Connect`). *(Optional: open **MIDAS CIM V210** for instant drag/import of generated packs.)*
2. Double-click:
   - `Launch_Design_Line_Smart_Bridge.bat` *(opens native `pywebview` Desktop Window at `127.0.0.1:8765`)*
   - Or run from terminal:
     - Native Window: `python launch_smart_bridge_app.py`
     - System Browser: `python launch_smart_bridge_app.py --browser`
     - Headless API Server Only: `python launch_smart_bridge_app.py --server-only`

---

## 2. Architecture & File Inventory

| Module | Responsibility |
|---|---|
| `app/html_wrapper.py` | Non-destructively reads `C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html` and injects `/static/midas_plugin.css` (before `</head>`) and `/static/midas_plugin.js` via `rpartition('</body>')` so the literal `'</body>'` inside line 6269 JS `pdf()` stays untouched. |
| `app/bridge_schema.py` | Pydantic v2 schemas (`Stage1Payload`, `Stage2Options`) with `exclude=True` on session-only credentials (`gemini_api_key`, `base_url_override`, `mapi_key_override`), plus 6 ready-to-run Indian IRC highway bridge presets (`baramullah_26m_splate`, `katra_32m_psci`, `hisar_18m_tbeam`, `narwana_2x4m_boxb`, `expressway_45m_sbox`, `river_60m_truss`). |
| `app/civil_nx_builders/common.py` | Serialized `CIVIL_NX_LOCK`, `parse_stage1_to_spec()` (maps SETU, PSC_APP, or Presets to `BridgeSpec`), `IRC(RC)` / E350 / Strand material setup, `RIGD` + vertical `GEN` `ELNK` bearings (`SDx` = Global `+Z` vertical), `INDIA` IRC:6 `LLANid`/`MVHL`/`MVLDid`, `IRC:SP:114-2018` CQC Response Spectrum + 12-mode Eigenvalue, `STCT.bCALC_CSP=True`, `/post/TABLE` parser, and `/view/CAPTURE` JPG exporter. |
| `app/civil_nx_builders/steel_composite.py` | Live Civil NX 3D composite steel plate girder (`COMPOSITE` `SHAPE="I"`) and steel tub/box girder (`SHAPE="Tub"`) grillage builders with 4-stage `CS1..CS4` unshored construction staging and zero-density `DECK_NODEN` `CSCS` Part 2 to prevent wet-concrete double counting. |
| `app/civil_nx_builders/psc_bridges.py` | Live Civil NX 3D PSC I-Girder composite (`SHAPE="CI"`) and PSC Box Girder (`SHAPE="1CEL"`) builders with `IRC:112` `TDNT` (`RM=7`), 3D parabolic spline `TDNA` profiles, and `TDPL` jacking stress. |
| `app/civil_nx_builders/rcc_bridges.py` | Live Civil NX 3D RCC T-Beam (`DBUSER` `T`), RCC Solid Slab (`DBUSER` `SB`), and Multi-Cell RCC Closed Box Bridge (`boxb`) builders with vertical Winkler soil `ELNK` springs, earth cushion `BMLD`, triangular lateral earth pressure (`K0 = 0.5`), and `1.2 m` live-load surcharge. |
| `app/civil_nx_builders/steel_truss_longspan.py` | Live Civil NX 3D Warren / Pratt / Howe Steel Truss (`truss` + `/post/STEELCODECHECK`) and global 3D Spine + Pylon/Arch + Cable (`cs`, `extra`, `susp`, `arch`) builders. |
| `app/ai_closed_loop.py` | Orchestrates multi-iteration closed-loop FE optimization (auto-deepening webs/flanges/slabs or adding cables on failed IRC checks), Stage-1 vs Stage-2 BOQ reconciliation, optional `gemini-2.5-flash` commentary, Stage-3 pack invocation, and `runs/<run_id>/run_summary.json` persistence. |
| `app/cim_pack_generator.py` | Enforces Guidelines `G-11` & `G-12` (no custom Python 2D CAD drawing sheets; clean manual CIM import pack with no desktop auto-click scripts). Produces `IFC4` 3D solid models verified via `ifcopenshell.geom` (`bad_geo=0`), official-schema UTF-8 CIM CSVs (`cim_text_sections/*.csv` with `*SECTION_SHAPE, <Name>` on one row, `cim_curve_library/*.csv`, `cim_assembly/*.csv`, `alignment/*_CIM_Layout.csv`), 1:1 true-mm `CIMUSERSECTION` `.dxf`, `LandXML 1.2`, `.mct` with official CIM compatibility notice, 5-sheet `.xlsx` Params/BOQ/Manual Guide, printable `IRC_Verification_Report.html`, and optional manual CAD ID helper `cad_id_helpers/CAD_ID_Bridge_Helper.lsp`. |
| `app/cim_connector.py` | Inspects local MIDAS Civil NX / CIM V210 / CAD INFRA-DESIGN V210 install & process status via `psutil` + non-secret Registry keys (`ConnectAPIServer`), and handles explicit user-triggered Explorer folder opening / desktop app launch. |
| `app/kb_index.py` | **Indexed SQLite FTS5 Knowledge Base (`knowledge_base/kb_index.sqlite`)** + Knowledge-Gap Request Registry (`kb_requests`). Indexes `seed_corpus/*.md` (IRC:6, IRC:112, IRC:22/24, IRC:78/83, IRC:5, Civil NX API, Manual CIM/CAD ID), `docs/*.md`, verified benchmark runs, and user uploads (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.md`, `.txt`) + pasted notes. |
| `app/ai_copilot.py` | **Unified Stage 1-to-3 AI Bridge Copilot** driving Stage-1 `SETU` & `PSC_APP` parameter edits, presets, tab navigation, Stage-1 exports, Stage-2 MIDAS Civil NX launches, Stage-3 manual CIM guidance, KB FTS5 retrieval with citations, and automatic Knowledge-Gap Requests (offline deterministic engine + optional `gemini-2.5-flash` grounded synthesis). |
| `app/server.py` | FastAPI v3.0 HTTP + static API server powering the Web UI, Stage 2 jobs, `/api/copilot/chat`, and `/api/kb/*` endpoints (`stats`, `documents`, `search`, `add-note`, `upload`, `reindex`, `requests`). |
| `frontend/midas_plugin.css`, `.js`, `kb_panel.js`, `ai_copilot.js` | Professional split-pane Engineering Studio UI: 3-Stage Journey Stepper, live MIDAS + KB header badges, docked collapsible **AI Bridge Copilot** chatbox active from Stage 1, **`Knowledge Base & Guides`** tab with upload/paste/search/pending-requests UI, **`MIDAS Civil NX & CIM (Stage 2–3)`** tab with Interactive 7-Step Manual Production Checklist, JPG lightbox gallery, BOQ diff, and Run Archive. |

---

## 3. Unified Studio Workflow (Stage 1 AI Copilot -> Stage 2 Civil NX -> Stage 3 Manual CIM & CAD ID)

1. **Stage 1 + AI Bridge Copilot:** Configure bridge spans, type, seismic zone, soil, or rates directly in the left panel **or type natural-language commands into the right-hand AI Copilot chatbox** (`"Design a 28m 2-lane steel plate girder in Zone V with M40 deck"`, `"Load Baramullah 26m Pilot preset"`, `"Show Cost tab"`). Ask IRC or MIDAS questions anytime — if a specialized standard (e.g. `IRC:SP:114`) or borehole/SOR report is missing, click **Upload File Here** or **Paste Note Here** inside the inline AI request card.
2. **Stage 2 — Live MIDAS Civil NX Verification:** Click **`Run Live MIDAS Civil NX Stage 2`** (or tell the Copilot *"Run Stage 2"*). The app builds and solves the live 3D FE model in Civil NX, verifies `0.0%` equilibrium, captures 3D/BMD/Displacement JPGs, reconciles BOQ, and generates `cim_v210_pack/`.
3. **Stage 3 — Manual MIDAS CIM V210 & CAD INFRA-DESIGN V210 Production:** Follow the **Interactive 2-Part Manual Checklist** right inside the Stage-3 Delivery Hub:
   - Press **`Ctrl + N`** in MIDAS CIM V210 -> click the **Top-Left Blue `CIM` Icon → `Import` → `IFC`** *(never `Base > File` Reference File)* -> select `*_3D.ifc` -> save `.cimz` (`Ctrl + S`).
   - Slice sections (`Application → Drawing → Drawing View → By Plane`), click **`Application → CAD ID → Run`**, verify **`[Connected]`**, auto-dimension (`VD`), set sheet (`SS`), and export final `.dwg` (`Export sheet as DWG file`) and print-ready PDF (`Ctrl + P`).
