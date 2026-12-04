"""Dedicated Special Report & Estimate AI Architect (v6.31.0 — K-102).

Purpose:
  Provides a dedicated specialist AI exclusively engineered for **consistent, repeatable,
  proof-check-grade Bridge Design Reports & Detailed SOR Cost Estimates**.

Why Outputs Are 100% Consistent Every Single Time:
  1. Deterministic Numerical Backbone: ALL engineering calculations, IRC checks, BBS steel,
     45m D&D tables (Annex B-3 bef, SLS gamma_sup/gamma_inf, PSC cable elongation/emergence,
     FX/LG/TG/FR bearings, Abutment CG/Lever Arm), measurement sheets (`Nos x L x B x D`),
     and SOR cost totals come strictly from deterministic Python engines (`design_report_generator`,
     `bridge_estimate_engine`, `sor_rate_engine`).
  2. Zero Fabricated Rates: Every SOR rate is fetched directly from SQLite KB (`kb_sor_items` —
     defaulting to J&K PW(R&B) Jammu SOR 2022/2024 or any user-uploaded official State SOR).
  3. Locked Template + Low Temperature (0.15): The LLM operates at `temperature=0.15` with a
     dedicated `report_ai` Super Instruction scope (`kb_index.format_super_instruction_block("report_ai")`),
     injecting crisp, consistent consultancy prose (`executive_summary`, `sor_estimate_notes`,
     `recommendations`) into the locked 14-chapter Design Report & 7-sheet Estimate templates.
  4. Native Live SSE Streaming + Direct Download Cards (`.docx`, `.pdf`, `.xlsx`, `.zip`).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Iterator

from app import (
    bridge_estimate_engine,
    design_report_generator,
    file_intake_and_doc_studio as file_studio,
    kb_index,
    llm_provider,
    sor_rate_engine,
)
from app.app_paths import GENERATED_GFC_DIR, ensure_runtime_dirs
from app.bridge_schema import ReportAIChatRequest


_REPORT_AI_SYS_CACHE: tuple[str, str] | None = None


REPORT_AI_CORE_RULES = """You are the **Dedicated Bridge Report & Estimate AI Architect** inside Design Line Smart Bridge (Consultancy Lane: **Design Line Consultancy Services Pvt Ltd**).
Your sole mission is to produce **100% consistent, proof-check-ready Indian Bridge Design Reports, DPR Technical Notes, and Detailed PWD/Jammu SOR Cost Estimates**.

## NON-NEGOTIABLE CONSISTENCY & INTEGRITY RULES
1. **ZERO HALLUCINATED RATES:** NEVER invent, estimate from memory, or guess any SOR rate. ALWAYS call `lookup_sor_rate` or `list_sor_schedules` from the Knowledge Base first. Default schedule is **J&K PW(R&B) Jammu SOR 2022/2024 (`jk_jammu_sor_2022_24`)**, unless the user uploaded an official SOR or asked for another State SOR (e.g., Haryana HSR). User-uploaded official SOR schedules ALWAYS take priority.
2. **LOCKED DETERMINISTIC TEMPLATES:**
   - Whenever the user asks for a **Bridge Design Report** (complete, superstructure, or substructure), ALWAYS call `generate_consistent_report`. This produces the locked 14-chapter submission pack (`.docx`, `.pdf`, `.xlsx`, `.zip`) including the 45m D&D engineering schedules (IRC:112 Annex B-3 `bef`, Precast/Composite SLS `γ_sup=1.1/γ_inf=0.9`, PSC Cable Elongation/Emergence Angle, Per-Bearing `FX/LG/TG/FR` matrix, Abutment CG/Lever Arm) AND Chapter 13 Detailed SOR Cost Estimate.
   - Whenever the user asks for a **Detailed Bridge Estimate / BOQ / Cost Abstract**, ALWAYS call `generate_detailed_estimate`. This builds the locked 7-sheet live-formula PWD/Jammu SOR Excel Workbook (`1-Input`, `2a-BBS`, `2-Calc`, `3-Consolidated-DOQ`, `4-Abstract`, `5-SOR-Rates`, `6-Notes`) + Executive `.pdf` + `.docx`.
   - Before generating a report, call `get_live_bridge_and_estimate_summary` if you need exact live numbers for writing a sharp, grounded `executive_summary`, `sor_estimate_notes`, and `recommendations` without any guesswork.
   - For specialized standalone documents (e.g., Rate Analysis, DPR Cover Letter, Proof-Check Reply, Hydraulic/Geotech Note), call `create_custom_engineering_doc`.
3. **CONSULTANCY LANE ONLY:** Use neutral professional bridge consultancy branding (`Design Line Consultancy Services Pvt Ltd` or user-configured firm name). Never add unrelated government personal office titles.
4. **CONSISTENT RESPONSE FORMAT (ALWAYS FOLLOW THIS STRUCTURE):**
   - **1. Basis & Active SOR:** Bridge configuration + Active KB SOR Schedule & Edition.
   - **2. Verified Numbers / Rates:** Clean compact Markdown table with exact SOR item codes, units, rates (₹), or cost breakdown (₹ Lakhs / ₹ Crore & ₹/m²).
   - **3. Deliverables & Engineering Observations:** Bullet summary of generated files (download cards appear automatically) + key IRC/MoRTH/SOR review notes.
5. **LANGUAGE:** Reply clearly in the user's language (English or Hindi/Hinglish), keeping technical terms, IRC clauses, and SOR codes exact.
""".strip()


REPORT_AI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_sor_schedules",
            "description": "List all Schedule of Rates (SOR) schedules currently indexed in the Knowledge Base (including J&K PW(R&B) Jammu SOR, Haryana HSR, and any user-uploaded official State SORs).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_sor_rate",
            "description": "Fetch exact verified Schedule of Rates (SOR) item codes, descriptions, units, ₹ rates, and MoRTH references directly from the Knowledge Base SQLite index (`kb_sor_items`).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Free-text item search, e.g., 'M45 PSC girder', 'bored pile 1200mm', 'Fe500D rebar', 'POT PTFE bearing', 'strip seal expansion joint', 'wearing coat'."},
                    "sor_id": {"type": "string", "description": "Optional SOR schedule ID (default: 'jk_jammu_sor_2022_24' or active schedule). Pass empty string to search across ALL KB SORs."},
                    "bridge_key": {"type": "string", "description": "Optional canonical bridge item key (e.g., 'psc_m45', 'rcc_super_m35', 'rebar_hysd', 'pt_strands', 'pile_1200', 'brg_pot_spherical')."},
                    "top_k": {"type": "integer", "description": "Max items to return (default 8, max 25)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_live_bridge_and_estimate_summary",
            "description": "Compute exact live bridge geometry, BBS steel tonnage, Part-wise Civil Cost, GST/Contingencies/QC/Carriage Lead, Grand Total (₹ Cr & ₹/m²), and itemized SOR breakdown for the active bridge without writing files.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sor_id": {"type": "string", "description": "Active KB SOR ID (default 'jk_jammu_sor_2022_24')."},
                    "gst_pct": {"type": "number", "description": "GST % (default 18.0)."},
                    "contingency_pct": {"type": "number", "description": "Contingencies % (default 3.0)."},
                    "qc_pct": {"type": "number", "description": "Quality Control % (default 1.0)."},
                    "carriage_lead_pct": {"type": "number", "description": "Hilly / Quarry Carriage Lead % (default 0.0)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_consistent_report",
            "description": (
                "Generate the locked-schema, 100% consistent 14-Chapter Submission Bridge Design Report & Integrated SOR Estimate Pack "
                "(`.docx` Word + `.pdf` Vector Submission + `.xlsx` Live-Formula Workbook + `.zip` Complete Pack) synced 1:1 with "
                "Stage-1, 3D BIM, Rebar BBS, MIDAS Civil NX, and KB SOR rates. Download cards appear automatically."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "report_scope": {"type": "string", "enum": ["complete", "superstructure", "substructure"], "description": "Report scope (default 'complete')."},
                    "sor_id": {"type": "string", "description": "KB SOR ID to embed in Chapter 13 & Excel Tab 7 (default 'jk_jammu_sor_2022_24')."},
                    "include_estimate": {"type": "boolean", "description": "Embed Chapter 13 Detailed SOR Cost Estimate (default true)."},
                    "gst_pct": {"type": "number", "description": "GST % (default 18.0)."},
                    "contingency_pct": {"type": "number", "description": "Contingencies % (default 3.0)."},
                    "qc_pct": {"type": "number", "description": "Quality Control % (default 1.0)."},
                    "carriage_lead_pct": {"type": "number", "description": "Hilly / Quarry Carriage Lead % (default 0.0)."},
                    "client_name": {"type": "string", "description": "Client / Authority name for cover & title block (e.g., 'PW(R&B) Division Jammu')."},
                    "project_title": {"type": "string", "description": "Formal Project Title for cover page."},
                    "doc_no": {"type": "string", "description": "Document control number (e.g., 'AIC/BRG/2026/DC-01')."},
                    "revision": {"type": "string", "description": "Revision tag (default 'R0')."},
                    "executive_summary": {"type": "string", "description": "Concise, factual 4–6 sentence Executive Synopsis grounded in live bridge checks & SOR cost (injected into Chapter 0)."},
                    "sor_estimate_notes": {"type": "string", "description": "Concise 3–4 sentence SOR basis & commercial notes for Chapter 13 (citing exact KB SOR edition & GST/lead assumptions)."},
                    "recommendations": {"type": "string", "description": "Concise 3–5 bullet specialist consultant observations & construction QA recommendations (injected into Chapter 12)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_detailed_estimate",
            "description": (
                "Generate the locked-schema, 100% consistent 7-Sheet Live-Formula PWD/Jammu SOR Bridge Cost Estimate Workbook (`.xlsx`) "
                "+ Executive Estimate PDF (`.pdf`) + Editable Word Summary (`.docx`) directly from the active bridge geometry, BBS, and KB SOR rates."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sor_id": {"type": "string", "description": "KB SOR ID (default 'jk_jammu_sor_2022_24')."},
                    "gst_pct": {"type": "number", "description": "GST % (default 18.0)."},
                    "contingency_pct": {"type": "number", "description": "Contingencies % (default 3.0)."},
                    "qc_pct": {"type": "number", "description": "Quality Control % (default 1.0)."},
                    "carriage_lead_pct": {"type": "number", "description": "Hilly / Quarry Carriage Lead % (default 0.0)."},
                    "client_name": {"type": "string", "description": "Client / Department name."},
                    "project_title": {"type": "string", "description": "Project Title."},
                    "rate_overrides": {
                        "type": "object",
                        "description": "Optional dict of {bridge_key_or_sor_code: custom_rate_inr} if the user explicitly requested a specific item rate override.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_kb",
            "description": "Search the Engineering Knowledge Base (IRC codes, MoRTH 5th Rev., Jammu SOR, Haryana HSR, user-uploaded project standards & rate docs).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "category": {"type": "string"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_kb_doc",
            "description": "Read a specific Knowledge Base document section by doc_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "doc_id": {"type": "string"},
                    "section_query": {"type": "string"},
                },
                "required": ["doc_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_custom_engineering_doc",
            "description": "Create a specialized standalone engineering or commercial document (`.docx`, `.pdf`, `.xlsx`, `.csv`, `.md`, `.html`) such as Rate Analysis Sheet, DPR Cover Letter, Proof-Check Reply, or Comparative Cost Statement.",
            "parameters": {
                "type": "object",
                "properties": {
                    "format": {"type": "string", "enum": ["docx", "pdf", "xlsx", "csv", "md", "html"]},
                    "title": {"type": "string"},
                    "subtitle": {"type": "string"},
                    "filename": {"type": "string"},
                    "client_name": {"type": "string"},
                    "metadata": {"type": "object"},
                    "sections": {"type": "array", "items": {"type": "object"}},
                    "sheets": {"type": "array", "items": {"type": "object"}},
                    "signoff": {"type": "string"},
                },
                "required": ["format", "title"],
            },
        },
    },
]


def get_report_ai_system_prompt(super_override: str | None = None) -> str:
    """Return frozen static system prompt with `report_ai` Super Instruction at #0 Supreme Top for KV Cache."""
    global _REPORT_AI_SYS_CACHE
    super_block = kb_index.format_super_instruction_block("report_ai", override_text=super_override)
    sig = hashlib.sha256(f"{super_block}\n|||\n{REPORT_AI_CORE_RULES}".encode("utf-8", errors="replace")).hexdigest()
    if _REPORT_AI_SYS_CACHE is not None and _REPORT_AI_SYS_CACHE[0] == sig:
        return _REPORT_AI_SYS_CACHE[1]
    built = f"{super_block}{REPORT_AI_CORE_RULES}".strip()
    _REPORT_AI_SYS_CACHE = (sig, built)
    return built


def _sse_pack(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'), ensure_ascii=False)}\n\n"


def _accumulate_usage(acc: dict[str, int | float], usage: dict[str, Any]) -> None:
    if not isinstance(usage, dict):
        return
    for k in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens", "prompt_cache_miss_tokens"):
        acc[k] = int(acc.get(k, 0)) + int(usage.get(k) or 0)
    pt = int(acc.get("prompt_tokens", 0))
    ch = int(acc.get("prompt_cache_hit_tokens", 0))
    acc["cache_hit_pct"] = round(100.0 * ch / pt, 1) if pt > 0 else 0.0
    acc["turn_cost_inr"] = round(float(acc.get("turn_cost_inr", 0.0)) + float(usage.get("turn_cost_inr") or 0.0), 4)
    acc["turn_kv_saved_inr"] = round(float(acc.get("turn_kv_saved_inr", 0.0)) + float(usage.get("turn_kv_saved_inr") or 0.0), 4)


def _clean_history(raw_hist: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for m in raw_hist or []:
        role = str(m.get("role") or "")
        if role not in ("user", "assistant"):
            continue
        txt = str(m.get("content") or "").strip()
        if txt:
            cleaned.append({"role": role, "content": txt})
    while len(cleaned) > 12:
        cleaned = cleaned[2:]
    return cleaned


def _build_bridge_payload_from_req(req: ReportAIChatRequest) -> dict[str, Any]:
    snap = req.stage1_snapshot or {}
    payload: dict[str, Any] = {
        "P": snap.get("P") if isinstance(snap.get("P"), dict) else {},
        "res": snap.get("res") if isinstance(snap.get("res"), dict) else {},
        "R": snap.get("R") if isinstance(snap.get("R"), dict) else {},
        "A": snap.get("A") if isinstance(snap.get("A"), dict) else {},
        "title_meta": snap.get("title_meta") if isinstance(snap.get("title_meta"), dict) else {},
        "report_meta": dict(req.report_meta or {}),
        "sor_id": req.sor_id or "jk_jammu_sor_2022_24",
        "gst_pct": float(req.gst_pct),
        "contingency_pct": float(req.contingency_pct),
        "qc_pct": float(req.qc_pct),
        "carriage_lead_pct": float(req.carriage_lead_pct),
    }
    if req.active_run_id:
        payload["run_id"] = req.active_run_id
    if req.cloud_non_admin:
        payload["auto_attach_latest_midas"] = False
    return payload


def _make_gfc_download_artifact(
    file_path: Path,
    *,
    rel_sub: str,
    fmt: str,
    title: str,
    description: str,
    kind: str,
) -> dict[str, Any]:
    size_b = file_path.stat().st_size if file_path.is_file() else 0
    ts = int(time.time() * 1000)
    return {
        "id": f"art_{uuid.uuid4().hex[:8]}",
        "kind": kind,
        "format": fmt.lower(),
        "filename": file_path.name,
        "title": title,
        "description": description,
        "size_bytes": size_b,
        "size_kb": round(size_b / 1024.0, 1),
        "download_url": f"/gfc-sheets/{rel_sub}/{file_path.name}?t={ts}",
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def _exec_report_tool(
    name: str,
    args: dict[str, Any],
    req: ReportAIChatRequest,
    artifacts_acc: list[dict[str, Any]],
    citations_acc: list[dict[str, Any]],
    seen_doc_ids: set[str],
) -> dict[str, Any]:
    sor_rate_engine.ensure_sor_schema_and_seed()
    active_sor = str(args.get("sor_id") or req.sor_id or "jk_jammu_sor_2022_24").strip()

    if name == "list_sor_schedules":
        scheds = sor_rate_engine.list_sor_schedules()
        return {
            "ok": True,
            "default_sor_id": active_sor,
            "count": len(scheds),
            "schedules": scheds,
        }

    if name == "lookup_sor_rate":
        q = str(args.get("query") or "").strip()
        bk = str(args.get("bridge_key") or "").strip()
        sid = args.get("sor_id")
        sid_str = active_sor if sid is None else str(sid).strip()
        top_k = max(1, min(25, int(args.get("top_k") or 8)))
        res = sor_rate_engine.lookup_sor_rate(query=q, sor_id=sid_str, bridge_key=bk, top_k=top_k)
        return res

    if name == "get_live_bridge_and_estimate_summary":
        base_p = _build_bridge_payload_from_req(req)
        est = bridge_estimate_engine.compute_detailed_bridge_estimate(
            base_p,
            sor_id=active_sor,
            gst_pct=float(args.get("gst_pct") if args.get("gst_pct") is not None else req.gst_pct),
            contingency_pct=float(args.get("contingency_pct") if args.get("contingency_pct") is not None else req.contingency_pct),
            qc_pct=float(args.get("qc_pct") if args.get("qc_pct") is not None else req.qc_pct),
            carriage_lead_pct=float(args.get("carriage_lead_pct") if args.get("carriage_lead_pct") is not None else req.carriage_lead_pct),
        )
        return {
            "ok": True,
            "sor": est["sor"],
            "bridge_summary": est["bridge_summary"],
            "part_totals": est["part_totals"],
            "financials": est["financials"],
            "top_cost_items": [
                {
                    "sor_code": it["sor_code"],
                    "description": it["description"][:85],
                    "qty": it["qty"],
                    "unit": it["unit"],
                    "rate_inr": it["rate_inr"],
                    "amount_inr": it["amount_inr"],
                }
                for it in sorted(est["abstract_items"], key=lambda x: x["amount_inr"], reverse=True)[:10]
            ],
            "measurements_count": len(est["measurements"]),
        }

    if name == "generate_consistent_report":
        ensure_runtime_dirs()
        base_p = _build_bridge_payload_from_req(req)
        rm = dict(base_p.get("report_meta") or {})
        for k in ("client_name", "project_title", "doc_no", "revision"):
            if args.get(k):
                rm[k] = str(args[k]).strip()
        base_p["report_meta"] = rm
        base_p["report_scope"] = str(args.get("report_scope") or "complete").strip().lower()
        base_p["sor_id"] = active_sor
        base_p["include_estimate"] = bool(args.get("include_estimate", True))
        for fk, default_v in (
            ("gst_pct", req.gst_pct),
            ("contingency_pct", req.contingency_pct),
            ("qc_pct", req.qc_pct),
            ("carriage_lead_pct", req.carriage_lead_pct),
        ):
            base_p[fk] = float(args[fk]) if args.get(fk) is not None else float(default_v)

        ai_nar = {
            "executive_summary": str(args.get("executive_summary") or "").strip(),
            "sor_estimate_notes": str(args.get("sor_estimate_notes") or "").strip(),
            "recommendations": str(args.get("recommendations") or "").strip(),
        }
        if any(ai_nar.values()):
            base_p["ai_narrative"] = ai_nar

        sub = f"ReportAI_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        rdir = GENERATED_GFC_DIR / sub
        res = design_report_generator.generate_bridge_design_report_pack(base_p, out_dir=rdir)
        est_sum = res.get("estimate_summary") or {}
        est_note = (
            f" · {est_sum.get('sor_edition', 'Jammu SOR')} Rs. {est_sum.get('grand_total_crore', 0):.2f} Cr"
            if est_sum
            else ""
        )
        proj_lbl = (res.get("meta") or {}).get("project_title") or "Bridge Design Report"

        artifacts_acc.append(
            _make_gfc_download_artifact(
                Path(res["pdf_path"]),
                rel_sub=sub,
                fmt="pdf",
                title=f"Design Calculation & SOR Report (PDF, {res['pdf_pages']}p) — {proj_lbl}",
                description=f"Locked 14-chapter IRC/MoRTH submission PDF ({res['checks_count']} checks{est_note}).",
                kind="design_report",
            )
        )
        artifacts_acc.append(
            _make_gfc_download_artifact(
                Path(res["docx_path"]),
                rel_sub=sub,
                fmt="docx",
                title=f"Editable Word Design Report (.docx) — {proj_lbl}",
                description=f"Fully editable consultancy Word report with figures, BBS & Chapter 13 SOR Abstract.",
                kind="design_report",
            )
        )
        artifacts_acc.append(
            _make_gfc_download_artifact(
                Path(res["xlsx_path"]),
                rel_sub=sub,
                fmt="xlsx",
                title=f"Calculation, BBS & SOR Estimate Workbook (.xlsx)",
                description=f"Formula-linked Excel pack (Compliance, MIDAS Modal, 11-Station Ast, BBS, Tab 7 SOR Abstract & Tab 8 DOQ).",
                kind="design_report",
            )
        )
        artifacts_acc.append(
            _make_gfc_download_artifact(
                Path(res["zip_path"]),
                rel_sub=sub,
                fmt="zip",
                title=f"Complete Submission Dossier Bundle (.zip)",
                description=f"All-in-one ZIP: Word + Vector PDF + Live-Formula Excel + MIDAS Captures.",
                kind="design_report",
            )
        )
        return {
            "ok": True,
            "report_scope": res["report_scope"],
            "pdf_pages": res["pdf_pages"],
            "checks_count": res["checks_count"],
            "all_pass": res["all_pass"],
            "total_steel_mt": res["total_steel_mt"],
            "midas_attached": res["midas_attached"],
            "estimate_summary": est_sum,
            "docx_filename": res["docx_filename"],
            "pdf_filename": res["pdf_filename"],
            "xlsx_filename": res["xlsx_filename"],
            "zip_filename": res["zip_filename"],
        }

    if name == "generate_detailed_estimate":
        base_p = _build_bridge_payload_from_req(req)
        rm = dict(base_p.get("report_meta") or {})
        if args.get("client_name"):
            rm["client_name"] = str(args["client_name"]).strip()
        if args.get("project_title"):
            rm["project_title"] = str(args["project_title"]).strip()
        base_p["report_meta"] = rm
        res = bridge_estimate_engine.generate_detailed_estimate_pack(
            base_p,
            sor_id=active_sor,
            gst_pct=float(args.get("gst_pct") if args.get("gst_pct") is not None else req.gst_pct),
            contingency_pct=float(args.get("contingency_pct") if args.get("contingency_pct") is not None else req.contingency_pct),
            qc_pct=float(args.get("qc_pct") if args.get("qc_pct") is not None else req.qc_pct),
            carriage_lead_pct=float(args.get("carriage_lead_pct") if args.get("carriage_lead_pct") is not None else req.carriage_lead_pct),
            rate_overrides=args.get("rate_overrides") if isinstance(args.get("rate_overrides"), dict) else None,
        )
        for art in res.get("artifacts") or []:
            artifacts_acc.append(art)
        return {
            "ok": True,
            "estimate": res["estimate"],
            "xlsx_filename": res["xlsx_artifact"]["filename"],
            "pdf_filename": res["pdf_artifact"]["filename"],
            "docx_filename": res["docx_artifact"]["filename"],
        }

    if name == "search_kb":
        q = str(args.get("query") or "").strip()
        cat = str(args.get("category") or "").strip() or None
        hits = [h for h in kb_index.search(q, top_k=5, category=cat) if not str(h.get("doc_id", "")).startswith("seed_00_permanent_")][:4]
        for h in hits:
            did = str(h.get("doc_id") or "")
            if did and did not in seen_doc_ids:
                seen_doc_ids.add(did)
                citations_acc.append({
                    "doc_id": did,
                    "title": h.get("title") or did,
                    "category": h.get("category") or "Engineering KB",
                    "code_ref": h.get("code_ref") or "",
                    "section_heading": h.get("section_heading") or "",
                })
        return {
            "ok": True,
            "hits": [{"doc_id": h["doc_id"], "title": h["title"], "code_ref": h.get("code_ref", ""), "section": h.get("section_heading", ""), "content": str(h.get("content") or "")[:800]} for h in hits],
        }

    if name == "read_kb_doc":
        did = str(args.get("doc_id") or "").strip()
        sq = str(args.get("section_query") or "").strip()
        sec = kb_index.read_document_section(did, section_query=sq, max_chars=3800)
        if not sec:
            return {"ok": False, "error": f"Document '{did}' not found."}
        if did not in seen_doc_ids:
            seen_doc_ids.add(did)
            citations_acc.append({"doc_id": did, "title": sec.get("title") or did, "category": sec.get("category") or "KB", "code_ref": sec.get("code_ref") or "", "section_heading": sq or "Section"})
        return {"ok": True, **sec}

    if name == "create_custom_engineering_doc":
        res = file_studio.create_any_document(dict(args or {}))
        if res.get("artifact"):
            artifacts_acc.append(res["artifact"])
        return res

    return {"ok": False, "error": f"Unknown report tool '{name}'."}


def _offline_deterministic_fallback(
    req: ReportAIChatRequest,
    artifacts_acc: list[dict[str, Any]],
    citations_acc: list[dict[str, Any]],
    seen_doc_ids: set[str],
) -> str:
    """Guaranteed deterministic execution even if DeepSeek API is offline/unconfigured."""
    low = (req.message or "").lower()
    if any(k in low for k in ("rate", "sor", "item code", "price", "दर", "रेट")) and not any(k in low for k in ("generate", "build", "create", "make", "report", "estimate", "बनाओ", "तैयार")):
        q = re.sub(r"(?i)\b(what is|tell me|lookup|find|search|jammu|sor|rate|for|of|in|kb|knowledge base)\b", " ", req.message or "").strip() or "PSC concrete"
        lk = _exec_report_tool("lookup_sor_rate", {"query": q, "sor_id": req.sor_id, "top_k": 8}, req, artifacts_acc, citations_acc, seen_doc_ids)
        items = lk.get("items") or []
        if items:
            rows = "\n".join(f"| `{i['item_code']}` | {i['description'][:68]} | {i['unit']} | **₹ {i['rate_inr']:,.2f}** |" for i in items[:8])
            return (
                f"### 1. Active KB SOR Schedule\n- Schedule: **{items[0].get('sor_name', req.sor_id)}**\n\n"
                f"### 2. Verified Knowledge Base SOR Rates\n| Code | Item Description | Unit | Rate (INR) |\n|---|---|---|---|\n{rows}\n\n"
                f"### 3. Next Step\nAsk me to generate the **7-Sheet Detailed Estimate** or **14-Chapter Submission Design Report** using these exact KB rates."
            )
    if any(k in low for k in ("estimate", "boq", "cost", "abstract", "एस्टीमेट", "अनुमान", "लागत")) and not any(k in low for k in ("design report", "calculation report", "full report", "डिज़ाइन रिपोर्ट")):
        res = _exec_report_tool("generate_detailed_estimate", {"sor_id": req.sor_id}, req, artifacts_acc, citations_acc, seen_doc_ids)
        est = res["estimate"]
        fin = est["financials"]
        sor = est["sor"]
        bs = est["bridge_summary"]
        rows = "\n".join(f"| {p['part']} | ₹ {p['amount_lakh']:,.2f} L | {p['pct_of_civil']:.1f}% |" for p in est["part_totals"])
        return (
            f"### 1. Basis & Active SOR\n- **Bridge:** {bs['n_spans']} × {bs['span_each_m']:.1f}m = {bs['total_length_m']:.1f}m {bs['family_label']} (Width {bs['deck_width_m']:.2f}m)\n"
            f"- **SOR Schedule:** {sor['sor_name']} (`{sor['edition']}`)\n\n"
            f"### 2. Part-Wise Cost Summary\n| Work Part | Civil Cost | Share |\n|---|---|---|\n{rows}\n\n"
            f"- **Civil Works (Excl. GST):** ₹ {fin['civil_works_inr']/1e5:,.2f} Lakh\n"
            f"- **Grand Total (Incl. {fin['gst_pct']:.0f}% GST + {fin['contingency_pct']:.0f}% Cont. + {fin['qc_pct']:.0f}% QC):** **₹ {fin['grand_total_crore']:.3f} Cr (₹ {fin['grand_total_lakh']:,.2f} Lakh)** | **₹ {fin['cost_per_sqm_inr']:,.0f}/m²**\n\n"
            f"### 3. Deliverables Ready\nDownload the 7-sheet live-formula `.xlsx` workbook, `.pdf` summary, and `.docx` abstract from the cards below."
        )
    res = _exec_report_tool("generate_consistent_report", {"report_scope": "complete", "sor_id": req.sor_id}, req, artifacts_acc, citations_acc, seen_doc_ids)
    est_sum = res.get("estimate_summary") or {}
    return (
        f"### 1. Consistent 14-Chapter Bridge Design & SOR Estimate Report Ready\n"
        f"- **Scope:** `{res['report_scope']}` · **{res['pdf_pages']} Pages** · **{res['checks_count']} IRC Checks** (`{'ALL PASS' if res['all_pass'] else 'REVIEW'}`)\n"
        f"- **Reconciled BBS Steel:** {res['total_steel_mt']:.3f} MT\n"
        + (
            f"- **Integrated Chapter 13 Estimate ({est_sum.get('sor_edition')}):** **₹ {est_sum.get('grand_total_crore', 0):.3f} Cr** (₹ {est_sum.get('cost_per_sqm_inr', 0):,.0f}/m²)\n\n"
            if est_sum
            else "\n"
        )
        + "### 2. Deliverables Ready\nDownload the Print-Ready `.pdf`, Editable `.docx`, Formula-Linked `.xlsx`, or Complete `.zip` Dossier below."
    )


def _build_turn_user_content(req: ReportAIChatRequest) -> str:
    snap = req.stage1_snapshot or {}
    cur_p = snap.get("P") or {}
    disp = snap.get("display") or {}
    compact_ctx = {
        "bridge_display": disp,
        "P_core": {k: cur_p.get(k) for k in ("type", "total", "spans", "lanes", "foot", "skewDeg", "zone", "soil", "river", "H", "fckG", "fckD", "fckS", "foundPier", "foundAbut") if cur_p.get(k) is not None},
        "active_sor_id": req.sor_id or "jk_jammu_sor_2022_24",
        "gst_pct": req.gst_pct,
        "contingency_pct": req.contingency_pct,
        "qc_pct": req.qc_pct,
        "carriage_lead_pct": req.carriage_lead_pct,
        "active_run_id": req.active_run_id or "",
        "report_meta": req.report_meta or {},
    }
    return f"{req.message.strip()}\n\n[ACTIVE BRIDGE & SOR CONTEXT]\n{json.dumps(compact_ctx, separators=(',', ':'), ensure_ascii=False)}"


def handle_report_ai_chat(req: ReportAIChatRequest) -> dict[str, Any]:
    """Synchronous JSON endpoint for Dedicated Report & Estimate AI Architect."""
    kb_index.ensure_seeded(False)
    sor_rate_engine.ensure_sor_schema_and_seed()
    sys_prompt = get_report_ai_system_prompt(req.super_instruction)
    base_hist = _clean_history(req.llm_history)
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": _build_turn_user_content(req)}]

    artifacts_acc: list[dict[str, Any]] = []
    citations_acc: list[dict[str, Any]] = []
    seen_doc_ids: set[str] = set()
    step_trace: list[str] = []
    token_usage: dict[str, int | float] = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "prompt_cache_hit_tokens": 0,
        "prompt_cache_miss_tokens": 0,
        "cache_hit_pct": 0.0,
        "turn_cost_inr": 0.0,
        "turn_kv_saved_inr": 0.0,
    }

    t_prof = llm_provider.resolve_thinking_profile(req.thinking_level or "standard")
    # Lock temperature low (0.15) for deterministic, consistent consultancy reports!
    consistent_temp = 0.15 if not t_prof["is_reasoner"] else None
    max_hops = max(4, int(t_prof["max_hops"]))
    mode = "deterministic_report_engine"
    prose_parts: list[str] = []
    reasoning_parts: list[str] = []

    for _hop in range(max_hops):
        turn_res, ds_mode, usage = llm_provider.call_deepseek_tools_turn(
            sys_prompt,
            cum_msgs,
            tools=REPORT_AI_TOOLS,
            thinking_level=t_prof["level"],
            max_tokens=int(t_prof["max_tokens"]),
            temperature=consistent_temp,
            prefer_fast_chat=not bool(t_prof["is_reasoner"]),
            timeout_s=float(t_prof["timeout_s"]),
        )
        _accumulate_usage(token_usage, usage)
        if not turn_res:
            break
        mode = "deepseek_report_architect" if str(ds_mode).startswith("deepseek") else str(ds_mode)
        if turn_res.get("reasoning"):
            reasoning_parts.append(str(turn_res["reasoning"]).strip())
        if turn_res.get("content"):
            prose_parts.append(str(turn_res["content"]).strip())
        tcs = turn_res.get("tool_calls") or []
        if not tcs:
            break
        cum_msgs.append(turn_res["raw_assistant_msg"])
        for tc in tcs:
            tname = tc["name"]
            targs = tc["args"]
            step_trace.append(_format_step_label(tname, targs))
            res_obj = _exec_report_tool(tname, targs, req, artifacts_acc, citations_acc, seen_doc_ids)
            cum_msgs.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": json.dumps(res_obj, separators=(",", ":"), ensure_ascii=False),
            })

    reply_txt = llm_provider.salvage_clean_prose("\n\n".join(p for p in prose_parts if p).strip())
    if not reply_txt:
        reply_txt = _offline_deterministic_fallback(req, artifacts_acc, citations_acc, seen_doc_ids)

    updated_hist = [*base_hist, {"role": "user", "content": req.message.strip()}, {"role": "assistant", "content": reply_txt}]
    while len(updated_hist) > 12:
        updated_hist = updated_hist[2:]

    return {
        "ok": True,
        "reply": reply_txt,
        "reasoning": "\n\n".join(r for r in reasoning_parts if r).strip(),
        "mode": mode,
        "thinking_level": t_prof["level"],
        "artifacts": artifacts_acc,
        "citations": citations_acc[:5],
        "step_trace": step_trace,
        "llm_history": updated_hist,
        "token_usage": token_usage,
    }


def _format_step_label(tname: str, targs: dict[str, Any]) -> str:
    if tname == "list_sor_schedules":
        return "Listing KB SOR Schedules"
    if tname == "lookup_sor_rate":
        return f"Fetching KB SOR Rate: {str(targs.get('query') or targs.get('bridge_key') or 'items')[:34]}"
    if tname == "get_live_bridge_and_estimate_summary":
        return f"Computing Live Bridge & SOR Summary ({str(targs.get('sor_id') or 'Jammu SOR')[:22]})"
    if tname == "generate_consistent_report":
        return f"Building 14-Ch Consistent Report ({str(targs.get('report_scope') or 'complete').upper()})"
    if tname == "generate_detailed_estimate":
        return f"Building 7-Sheet SOR Estimate ({str(targs.get('sor_id') or 'Jammu SOR')[:22]})"
    if tname == "create_custom_engineering_doc":
        return f"Creating {str(targs.get('format') or 'DOC').upper()}: {str(targs.get('title') or '')[:28]}"
    return f"Reading KB: {str(targs.get('query') or targs.get('doc_id') or tname)[:34]}"


def stream_report_ai_chat(req: ReportAIChatRequest) -> Iterator[str]:
    """Real-time SSE stream (`/api/report-ai/stream`) for Dedicated Report & Estimate AI Architect."""
    kb_index.ensure_seeded(False)
    sor_rate_engine.ensure_sor_schema_and_seed()
    sys_prompt = get_report_ai_system_prompt(req.super_instruction)
    base_hist = _clean_history(req.llm_history)
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": _build_turn_user_content(req)}]

    artifacts_acc: list[dict[str, Any]] = []
    citations_acc: list[dict[str, Any]] = []
    seen_doc_ids: set[str] = set()
    step_trace: list[str] = []
    token_usage: dict[str, int | float] = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "prompt_cache_hit_tokens": 0,
        "prompt_cache_miss_tokens": 0,
        "cache_hit_pct": 0.0,
        "turn_cost_inr": 0.0,
        "turn_kv_saved_inr": 0.0,
    }

    t_prof = llm_provider.resolve_thinking_profile(req.thinking_level or "standard")
    consistent_temp = 0.15 if not t_prof["is_reasoner"] else None
    max_hops = max(4, int(t_prof["max_hops"]))
    mode = "deterministic_report_engine"
    prose_parts: list[str] = []
    reasoning_parts: list[str] = []

    for hop in range(max_hops):
        turn_end_data: dict[str, Any] | None = None
        if hop > 0 and prose_parts:
            yield _sse_pack("delta", {"text": "\n\n"})
        if hop > 0 and reasoning_parts and t_prof["is_reasoner"]:
            yield _sse_pack("reasoning", {"text": "\n\n"})

        for ev_type, ev_payload in llm_provider.stream_deepseek_tools_turn(
            sys_prompt,
            cum_msgs,
            tools=REPORT_AI_TOOLS,
            thinking_level=t_prof["level"],
            max_tokens=int(t_prof["max_tokens"]),
            temperature=consistent_temp,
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
            mode = "deepseek_report_architect" if ds_mode.startswith("deepseek") else ds_mode
        if turn_end_data.get("reasoning"):
            reasoning_parts.append(str(turn_end_data["reasoning"]).strip())
        if turn_end_data.get("content"):
            prose_parts.append(str(turn_end_data["content"]).strip())

        tcs = turn_end_data.get("tool_calls") or []
        if not tcs:
            break
        cum_msgs.append(turn_end_data["raw_assistant_msg"])
        for tc in tcs:
            tname = tc["name"]
            targs = tc["args"]
            lbl = _format_step_label(tname, targs)
            step_trace.append(lbl)
            yield _sse_pack("step", {"label": lbl})
            prev_n = len(artifacts_acc)
            res_obj = _exec_report_tool(tname, targs, req, artifacts_acc, citations_acc, seen_doc_ids)
            for new_art in artifacts_acc[prev_n:]:
                yield _sse_pack("file_artifact", new_art)
            cum_msgs.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": json.dumps(res_obj, separators=(",", ":"), ensure_ascii=False),
            })

    reply_txt = llm_provider.salvage_clean_prose("\n\n".join(p for p in prose_parts if p).strip())
    if not reply_txt:
        prev_n = len(artifacts_acc)
        reply_txt = _offline_deterministic_fallback(req, artifacts_acc, citations_acc, seen_doc_ids)
        for new_art in artifacts_acc[prev_n:]:
            yield _sse_pack("file_artifact", new_art)
        yield _sse_pack("delta", {"text": reply_txt})

    updated_hist = [*base_hist, {"role": "user", "content": req.message.strip()}, {"role": "assistant", "content": reply_txt}]
    while len(updated_hist) > 12:
        updated_hist = updated_hist[2:]

    yield _sse_pack(
        "done",
        {
            "ok": True,
            "reply": reply_txt,
            "reasoning": "\n\n".join(r for r in reasoning_parts if r).strip(),
            "mode": mode,
            "thinking_level": t_prof["level"],
            "artifacts": artifacts_acc,
            "citations": citations_acc[:5],
            "step_trace": step_trace,
            "llm_history": updated_hist,
            "token_usage": token_usage,
        },
    )
