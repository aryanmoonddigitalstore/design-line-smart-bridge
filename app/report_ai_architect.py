"""Dedicated Final Design Report & Estimate AI System (v6.33.0 — K-102 / K-107).

Key Architectural Guarantees:
  1. Strict Post-MIDAS Activation Gate:
     Final Design Report generation & chat operate strictly AFTER Stage-2 MIDAS Civil NX 3D FEA
     verification is completed and geometry-matched (`bridge_type`, `spans`, `total_length`, `deck_width`)
     for the active bridge (`require_midas_complete=True`).
  2. Sample-Faithful 14-Chapter PW(R&B) / NHAI D&D Output:
     All numerical equations, Annex B-3 `bef`, SLS `gamma_sup/gamma_inf`, PSC cable elongation/emergence,
     `FX/LG/TG/FR` bearings, Abutment CG/Lever-Arm, Per-Pier Founding Schedule, RCDC Shear/Bearing Transfer,
     Master IS:2502 BBS, and Active KB SOR Chapter 13 come from deterministic Python + verified MIDAS FEA.
  3. Economical Scoped Knowledge Base & Byte-Frozen Prefix-Cached Instructions:
     - System prompt is compact (~520 tokens) and 100% byte-frozen (`00_permanent_report_ai_core_kb.md` +
       `report_ai` Super Instruction) for >90% KV Prefix-Cache hits.
     - `search_kb` is strictly scoped (`scope="report_ai"`, filtered by active `bridge_type`, max 3x520 chars),
       excluding internal dev docs, MIDAS JSON API manuals, and unrelated bridge codes.
     - Verified MIDAS results are injected as a ~240-token digest rather than raw 25k-token JSON dumps.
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
from app.app_paths import GENERATED_GFC_DIR, RUNS_DIR, ensure_runtime_dirs
from app.bridge_schema import ReportAIChatRequest
from app.parametric_gfc_context import extract_unified_gfc_context


_REPORT_AI_SYS_CACHE: tuple[str, str] | None = None


REPORT_AI_CORE_RULES = """You are the **Dedicated Final Bridge Design Report & SOR Estimate AI Architect** (`Design Line Consultancy Services Pvt Ltd`).
Your sole mission is to produce **100% consistent, proof-check-ready Indian Bridge Final Design Reports (PW(R&B) / NHAI / MoRTH D&D sample standard) and Detailed KB SOR Cost Estimates** grounded in verified **MIDAS Civil NX 3D FEA** results.

## NON-NEGOTIABLE RULES
1. **VERIFIED MIDAS FEA + DETERMINISTIC TEMPLATES:**
   - For any **Final Bridge Design Report** (`complete`, `superstructure`, or `substructure`), ALWAYS call `generate_consistent_report` (compiles locked 14-chapter `.pdf`, `.docx`, `.xlsx`, `.zip` embedding real verified MIDAS Civil NX FEA forces, Annex B-3 `bef`, Precast/Composite SLS `γ_sup=1.1/γ_inf=0.9`, PSC Cable Elongation, `FX/LG/TG/FR` Bearings, Abutment CG/Lever Arm, Section 10.1A Per-Support Founding Schedule, RCDC Shear/Bearing Transfer, Master BBS, and Chapter 13 SOR Abstract).
   - Call `inspect_verified_midas_results` or `get_live_bridge_and_estimate_summary` when you need exact numbers to write grounded `executive_summary`, `sor_estimate_notes`, and `recommendations`.
   - For standalone **Detailed Bridge Cost Estimate**, call `generate_detailed_estimate` (7-sheet live-formula `.xlsx` + `.pdf` + `.docx`).
   - For specialized notes (Proof-Check Reply, DPR Cover Letter, Rate Analysis), call `create_custom_engineering_doc`.
2. **ZERO INVENTED RATES:** Never guess any unit rate. Always call `lookup_sor_rate` or `list_sor_schedules` (default `jk_jammu_sor_2022_24`; user-uploaded official SORs take priority).
3. **TOKEN ECONOMY & CONCISE FORMAT:** Never print multi-page manual arithmetic in chat — Python writes all tables into the downloadable dossier. Structure every reply crisply:
   - **1. Verified MIDAS Civil NX & SOR Basis**
   - **2. Key Governing FEA Checks & Cost Summary**
   - **3. Deliverables & QA Observations**
   Reply in the user's language (English or Hindi/Hinglish) with exact IRC clauses and SOR item codes.
""".strip()


REPORT_AI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "inspect_verified_midas_results",
            "description": "Inspect the verified Stage-2 MIDAS Civil NX 3D FEA checks, governing forces, deflections, eigenvalue period, and iteration history locked for this bridge.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_sor_schedules",
            "description": "List all Schedule of Rates (SOR) schedules indexed in the Knowledge Base (Jammu SOR, Haryana HSR/GMDA, and user-uploaded official State SORs).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_sor_rate",
            "description": "Fetch exact verified SOR item codes, descriptions, units, and INR rates from `kb_sor_items`.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Item search, e.g. 'M45 PSC girder', 'bored pile 1200mm', 'Fe500D rebar', 'POT PTFE bearing'."},
                    "sor_id": {"type": "string", "description": "Optional SOR ID (default 'jk_jammu_sor_2022_24'). Empty string searches all SORs."},
                    "bridge_key": {"type": "string", "description": "Optional canonical key (e.g. 'psc_m45', 'rebar_hysd', 'pt_strands', 'pile_1200')."},
                    "top_k": {"type": "integer", "description": "Max items (default 8)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_live_bridge_and_estimate_summary",
            "description": "Compute exact live bridge geometry, BBS steel tonnage, Part-wise Civil Cost, GST/Contingencies/QC/Lead, and Grand Total (INR Cr & INR/sqm).",
            "parameters": {
                "type": "object",
                "properties": {
                    "sor_id": {"type": "string"},
                    "gst_pct": {"type": "number"},
                    "contingency_pct": {"type": "number"},
                    "qc_pct": {"type": "number"},
                    "carriage_lead_pct": {"type": "number"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_consistent_report",
            "description": (
                "Compile the locked 14-Chapter Sample-Grade Final Bridge Design Report & Integrated SOR Estimate Pack "
                "(`.pdf` + `.docx` + `.xlsx` + `.zip`) synced 1:1 with Verified MIDAS Civil NX FEA, 3D BIM, Rebar BBS, and KB SOR rates."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "report_scope": {"type": "string", "enum": ["complete", "superstructure", "substructure"]},
                    "sor_id": {"type": "string"},
                    "include_estimate": {"type": "boolean"},
                    "gst_pct": {"type": "number"},
                    "contingency_pct": {"type": "number"},
                    "qc_pct": {"type": "number"},
                    "carriage_lead_pct": {"type": "number"},
                    "client_name": {"type": "string"},
                    "project_title": {"type": "string"},
                    "doc_no": {"type": "string"},
                    "revision": {"type": "string"},
                    "executive_summary": {"type": "string", "description": "Concise 4-6 sentence Executive Synopsis grounded in verified MIDAS checks & SOR cost."},
                    "sor_estimate_notes": {"type": "string", "description": "Concise 3-4 sentence SOR basis & commercial notes for Chapter 13."},
                    "recommendations": {"type": "string", "description": "Concise 3-5 bullet specialist QA & construction recommendations for Chapter 12."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_detailed_estimate",
            "description": "Compile the locked 7-Sheet Live-Formula PWD/Jammu SOR Bridge Cost Estimate (`.xlsx` + `.pdf` + `.docx`).",
            "parameters": {
                "type": "object",
                "properties": {
                    "sor_id": {"type": "string"},
                    "gst_pct": {"type": "number"},
                    "contingency_pct": {"type": "number"},
                    "qc_pct": {"type": "number"},
                    "carriage_lead_pct": {"type": "number"},
                    "client_name": {"type": "string"},
                    "project_title": {"type": "string"},
                    "rate_overrides": {"type": "object"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_kb",
            "description": "Search the Scoped Report Engineering Knowledge Base (applicable IRC/IS clauses, SOR schedules, and Report References).",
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
            "description": "Read a specific section from a Scoped Report Knowledge Base document by doc_id.",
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
            "description": "Create a standalone consultancy document (`.docx`, `.pdf`, `.xlsx`, `.csv`, `.md`, `.html`) such as Proof-Check Reply or Rate Analysis.",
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


def _est_tokens(txt: str) -> int:
    return max(1, int(round(len(txt or "") / 3.8))) if txt else 0


def get_report_ai_system_prompt(super_override: str | None = None) -> str:
    """Return byte-frozen static system prompt (`report_ai` Super Instruction + Blueprint + Core Rules) for KV Prefix Cache."""
    global _REPORT_AI_SYS_CACHE
    super_block = kb_index.format_super_instruction_block("report_ai", override_text=super_override)
    core_kb = kb_index.get_permanent_report_ai_kb_text()
    kb_part = f"\n\n{core_kb}" if core_kb else ""
    sig = hashlib.sha256(f"{super_block}\n|||\n{REPORT_AI_CORE_RULES}\n|||\n{kb_part}".encode("utf-8", errors="replace")).hexdigest()
    if _REPORT_AI_SYS_CACHE is not None and _REPORT_AI_SYS_CACHE[0] == sig:
        return _REPORT_AI_SYS_CACHE[1]
    built = f"{super_block}{REPORT_AI_CORE_RULES}{kb_part}".strip()
    _REPORT_AI_SYS_CACHE = (sig, built)
    return built


def _build_compact_midas_digest(midas: dict[str, Any]) -> dict[str, Any]:
    """Extract an ultra-economical ~240-token verified MIDAS Civil NX FEA digest (never raw 25k-token JSON)."""
    if not midas or not midas.get("attached"):
        return {"midas_verified": False}
    sm = midas.get("summary") or {}
    checks = sm.get("checks") or []
    compact_checks = [
        {
            "id": c.get("id") or c.get("label", "")[:24],
            "dc": round(float(c.get("dc_ratio") or c.get("dc") or 0.0), 3),
            "ok": bool(c.get("pass", str(c.get("status", "")).upper() == "PASS")),
            "dem": str(c.get("demand") or "")[:36],
            "lim": str(c.get("limit") or "")[:36],
        }
        for c in checks[:12]
    ]
    eig = midas.get("eigen") or {}
    t1_s = None
    if eig.get("modes"):
        t1_s = eig["modes"][0].get("period_sec")
    return {
        "midas_verified": True,
        "run_id": midas.get("run_id") or "",
        "civil_nx": midas.get("civil_nx_version") or "MIDAS Civil NX",
        "all_pass": bool(sm.get("all_pass", True)),
        "worst_dc": round(float(sm.get("worst_dc") or 0.0), 3),
        "max_ll_defl_mm": sm.get("max_ll_deflection_mm"),
        "defl_limit_mm": sm.get("deflection_limit_mm"),
        "rounds_used": len(midas.get("iterations") or []) or 1,
        "period_T1_s": t1_s,
        "checks": compact_checks,
    }


def evaluate_midas_report_readiness(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate strict MIDAS Civil NX completion gate & economical KB/Instruction metrics for the active bridge."""
    ensure_runtime_dirs()
    kb_index.ensure_seeded(False)
    sor_rate_engine.ensure_sor_schema_and_seed()
    req_d = dict(payload or {})
    snap = req_d.get("stage1_snapshot") if isinstance(req_d.get("stage1_snapshot"), dict) else req_d
    explicit_run = req_d.get("midas_run") if isinstance(req_d.get("midas_run"), dict) else None
    explicit_run_id = str(req_d.get("active_run_id") or req_d.get("run_id") or "").strip()
    auto_attach = bool(req_d.get("auto_attach_latest_midas", False)) and explicit_run is None and not bool(req_d.get("cloud_non_admin", False))
    ctx_in = {
        "P": snap.get("P") if isinstance(snap.get("P"), dict) else (req_d.get("P") if isinstance(req_d.get("P"), dict) else {}),
        "res": snap.get("res") if isinstance(snap.get("res"), dict) else (req_d.get("res") if isinstance(req_d.get("res"), dict) else {}),
        "geometry_3d": snap.get("geometry_3d") if isinstance(snap.get("geometry_3d"), dict) else req_d.get("geometry_3d"),
        "run_id": explicit_run_id,
        "midas_run": explicit_run,
        "auto_attach_latest_midas": auto_attach,
    }
    raw_ctx = extract_unified_gfc_context(ctx_in)
    midas = design_report_generator._load_midas_run_bundle(ctx_in, raw_ctx)

    # Scan saved runs to provide crisp diagnostics (matching runs vs mismatched runs)
    matching_runs: list[dict[str, Any]] = []
    mismatch_notes: list[str] = []
    if RUNS_DIR.is_dir() and not bool(req_d.get("cloud_non_admin", False)):
        dirs = sorted(
            [d for d in RUNS_DIR.iterdir() if d.is_dir() and (d / "run_summary.json").is_file()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for d in dirs[:16]:
            try:
                j = json.loads((d / "run_summary.json").read_text(encoding="utf-8"))
                ok_m, reason = design_report_generator.verify_midas_run_matches_context(j, raw_ctx)
                fs = j.get("final_summary") or {}
                fsp = j.get("final_spec") or {}
                item = {
                    "run_id": str(j.get("run_id") or d.name),
                    "project_name": str(j.get("project_name") or d.name),
                    "bridge_type": str(fsp.get("bridge_type") or j.get("bridge_type") or "").upper(),
                    "L_eff_m": fsp.get("L_eff_m") or j.get("L_eff_m"),
                    "n_spans": fsp.get("n_spans") or 1,
                    "all_pass": bool(fs.get("all_pass", False)),
                    "worst_dc": fs.get("worst_dc"),
                    "timestamp": j.get("timestamp") or "",
                }
                if ok_m:
                    matching_runs.append(item)
                elif len(mismatch_notes) < 2:
                    mismatch_notes.append(f"{item['run_id']}: {reason}")
            except Exception:
                continue

    bt = str(raw_ctx.bridge_type or "psci").lower()
    tot_m = round(float(raw_ctx.total_len_mm or 0.0) / 1000.0, 2)
    w_m = round(float(raw_ctx.deck_w_mm or 0.0) / 1000.0, 2)
    n_sp = max(1, int(raw_ctx.n_spans or 1))
    digest = _build_compact_midas_digest(midas)

    # Compute KB & Instruction Token Economy metrics
    super_txt = kb_index.get_super_instruction("report_ai")
    sys_full = get_report_ai_system_prompt()
    scoped_docs = kb_index.list_documents(scope="report_ai", bridge_type=bt)
    all_docs = kb_index.list_documents()
    sor_scheds = sor_rate_engine.list_sor_schedules()

    midas_complete = bool(midas.get("attached"))
    gate_reason = (
        f"Verified MIDAS Civil NX 3D FEA run '{midas.get('run_id')}' is complete and geometry-locked for this {n_sp}×{tot_m/n_sp:.1f}m {bt.upper()} bridge."
        if midas_complete
        else (
            f"Final Design Report AI unlocks strictly after Stage-2 MIDAS Civil NX verification is completed for your active "
            f"{n_sp}-span {tot_m:.1f}m {bt.upper()} bridge (W={w_m:.2f}m)."
            + (f" Note on existing runs: {'; '.join(mismatch_notes)}" if mismatch_notes else "")
        )
    )

    return {
        "ok": True,
        "ready": midas_complete,
        "midas_complete": midas_complete,
        "midas_gate_locked": not midas_complete,
        "gate_reason": gate_reason,
        "active_bridge": {
            "bridge_type": bt,
            "n_spans": n_sp,
            "total_len_m": tot_m,
            "span_each_m": round(tot_m / n_sp, 2),
            "deck_width_m": w_m,
        },
        "matched_run_id": midas.get("run_id") or "",
        "midas_digest": digest if midas_complete else None,
        "matching_runs": matching_runs,
        "kb_economy": {
            "frozen_system_tokens": _est_tokens(sys_full),
            "super_instruction_chars": len(super_txt),
            "super_instruction_tokens": _est_tokens(super_txt) if super_txt else 0,
            "midas_digest_tokens": _est_tokens(json.dumps(digest, separators=(",", ":"))) if midas_complete else 0,
            "scoped_kb_docs_count": len(scoped_docs),
            "total_app_kb_docs": len(all_docs),
            "excluded_noise_docs": max(0, len(all_docs) - len(scoped_docs)),
            "sor_schedules_count": len(sor_scheds),
            "prefix_cache_enabled": True,
        },
    }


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
    c_inr, s_inr = llm_provider.compute_usage_cost_inr(acc)
    acc["turn_cost_inr"] = c_inr
    acc["turn_kv_saved_inr"] = s_inr


def _clean_history(raw_hist: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for m in raw_hist or []:
        role = str(m.get("role") or "")
        if role not in ("user", "assistant"):
            continue
        txt = str(m.get("content") or "").strip()
        if txt:
            cleaned.append({"role": role, "content": txt})
    while len(cleaned) > 10:
        cleaned = cleaned[2:]
    return cleaned


def _build_bridge_payload_from_req(req: ReportAIChatRequest) -> dict[str, Any]:
    snap = req.stage1_snapshot or {}
    payload: dict[str, Any] = {
        "P": snap.get("P") if isinstance(snap.get("P"), dict) else {},
        "res": snap.get("res") if isinstance(snap.get("res"), dict) else {},
        "R": snap.get("R") if isinstance(snap.get("R"), dict) else {},
        "A": snap.get("A") if isinstance(snap.get("A"), dict) else {},
        "geometry_3d": snap.get("geometry_3d") if isinstance(snap.get("geometry_3d"), dict) else None,
        "title_meta": snap.get("title_meta") if isinstance(snap.get("title_meta"), dict) else {},
        "report_meta": dict(req.report_meta or {}),
        "sor_id": req.sor_id or "jk_jammu_sor_2022_24",
        "gst_pct": float(req.gst_pct),
        "contingency_pct": float(req.contingency_pct),
        "qc_pct": float(req.qc_pct),
        "carriage_lead_pct": float(req.carriage_lead_pct),
        "require_midas_complete": bool(req.require_midas_complete),
    }
    if req.active_run_id:
        payload["run_id"] = req.active_run_id
    if isinstance(req.midas_run, dict):
        payload["midas_run"] = req.midas_run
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
    active_bt = str(((req.stage1_snapshot or {}).get("P") or {}).get("type") or "").strip().lower()

    if name == "inspect_verified_midas_results":
        rd = evaluate_midas_report_readiness(
            {
                "stage1_snapshot": req.stage1_snapshot,
                "active_run_id": req.active_run_id,
                "midas_run": req.midas_run,
                "cloud_non_admin": req.cloud_non_admin,
            }
        )
        return {
            "ok": rd["midas_complete"],
            "midas_complete": rd["midas_complete"],
            "matched_run_id": rd["matched_run_id"],
            "midas_digest": rd["midas_digest"],
            "gate_reason": rd["gate_reason"],
        }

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
        return sor_rate_engine.lookup_sor_rate(query=q, sor_id=sid_str, bridge_key=bk, top_k=top_k)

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
                title=f"Final Design Calculation & SOR Report (PDF, {res['pdf_pages']}p) — {proj_lbl}",
                description=f"MIDAS-verified 14-chapter IRC/MoRTH D&D submission PDF ({res['checks_count']} checks{est_note}).",
                kind="design_report",
            )
        )
        artifacts_acc.append(
            _make_gfc_download_artifact(
                Path(res["docx_path"]),
                rel_sub=sub,
                fmt="docx",
                title=f"Editable Word Final Design Report (.docx) — {proj_lbl}",
                description="Fully editable consultancy Word report with MIDAS FEA figures, BBS & Chapter 13 SOR Abstract.",
                kind="design_report",
            )
        )
        artifacts_acc.append(
            _make_gfc_download_artifact(
                Path(res["xlsx_path"]),
                rel_sub=sub,
                fmt="xlsx",
                title="Calculation, BBS & SOR Estimate Workbook (.xlsx)",
                description="Formula-linked Excel pack (Compliance, MIDAS Modal, 11-Station Ast, BBS, Tab 7 SOR Abstract & Tab 8 DOQ).",
                kind="design_report",
            )
        )
        artifacts_acc.append(
            _make_gfc_download_artifact(
                Path(res["zip_path"]),
                rel_sub=sub,
                fmt="zip",
                title="Complete Final Submission Dossier Bundle (.zip)",
                description="All-in-one ZIP: Word + Vector PDF + Live-Formula Excel + MIDAS Captures.",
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
        hits = [
            h
            for h in kb_index.search(q, top_k=3, category=cat, scope="report_ai", bridge_type=active_bt)
            if not str(h.get("doc_id", "")).startswith(("seed_00_permanent_", "super_00_"))
        ][:3]
        for h in hits:
            did = str(h.get("doc_id") or "")
            if did and did not in seen_doc_ids:
                seen_doc_ids.add(did)
                citations_acc.append({
                    "doc_id": did,
                    "title": h.get("title") or did,
                    "category": h.get("category") or "Report KB",
                    "code_ref": h.get("code_ref") or "",
                    "section_heading": h.get("section_heading") or "",
                })
        return {
            "ok": True,
            "hits": [
                {
                    "doc_id": h["doc_id"],
                    "title": h["title"],
                    "code_ref": h.get("code_ref", ""),
                    "section": h.get("section_heading", ""),
                    "content": str(h.get("content") or "")[:520],
                }
                for h in hits
            ],
        }

    if name == "read_kb_doc":
        did = str(args.get("doc_id") or "").strip()
        sq = str(args.get("section_query") or "").strip()
        sec = kb_index.read_document_section(did, section_query=sq, max_chars=2400)
        if not sec:
            return {"ok": False, "error": f"Document '{did}' not found."}
        if did not in seen_doc_ids:
            seen_doc_ids.add(did)
            citations_acc.append({
                "doc_id": did,
                "title": sec.get("title") or did,
                "category": sec.get("category") or "Report KB",
                "code_ref": sec.get("code_ref") or "",
                "section_heading": sq or "Section",
            })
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
    """Guaranteed deterministic execution even if cloud LLM APIs are unreachable."""
    low = (req.message or "").lower()
    if any(k in low for k in ("rate", "sor", "item code", "price", "दर", "रेट")) and not any(k in low for k in ("generate", "build", "create", "make", "report", "estimate", "बनाओ", "तैयार")):
        q = re.sub(r"(?i)\b(what is|tell me|lookup|find|search|jammu|sor|rate|for|of|in|kb|knowledge base)\b", " ", req.message or "").strip() or "PSC concrete"
        lk = _exec_report_tool("lookup_sor_rate", {"query": q, "sor_id": req.sor_id, "top_k": 8}, req, artifacts_acc, citations_acc, seen_doc_ids)
        items = lk.get("items") or []
        if items:
            rows = "\n".join(f"| `{i['item_code']}` | {i['description'][:68]} | {i['unit']} | **₹ {i['rate_inr']:,.2f}** |" for i in items[:8])
            return (
                f"### 1. Active KB SOR Schedule\n- Schedule: **{items[0].get('sor_name', req.sor_id)}**\n\n"
                f"### 2. Verified Knowledge Base SOR Rates\n| Code | Item Description | Unit | Rate (INR) |\n|---|---|---|---|\n{rows}"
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
            f"- **Grand Total:** **₹ {fin['grand_total_crore']:.3f} Cr** | **₹ {fin['cost_per_sqm_inr']:,.0f}/m²**"
        )
    res = _exec_report_tool("generate_consistent_report", {"report_scope": "complete", "sor_id": req.sor_id}, req, artifacts_acc, citations_acc, seen_doc_ids)
    est_sum = res.get("estimate_summary") or {}
    return (
        f"### 1. Final 14-Chapter MIDAS-Verified Design & SOR Report Ready\n"
        f"- **Scope:** `{res['report_scope']}` · **{res['pdf_pages']} Pages** · **{res['checks_count']} IRC Checks** (`{'ALL PASS' if res['all_pass'] else 'REVIEW'}`)\n"
        f"- **Reconciled BBS Steel:** {res['total_steel_mt']:.3f} MT\n"
        + (f"- **Chapter 13 Estimate ({est_sum.get('sor_edition')}):** **₹ {est_sum.get('grand_total_crore', 0):.3f} Cr**\n\n" if est_sum else "\n")
        + "### 2. Deliverables Ready\nDownload `.pdf`, `.docx`, `.xlsx`, or `.zip` from the cards below."
    )


def _build_midas_gate_reply(readiness: dict[str, Any], user_msg: str) -> str:
    ab = readiness.get("active_bridge") or {}
    hi = bool(re.search(r"[\u0900-\u097F]", user_msg or ""))
    if hi:
        return (
            f"🔒 **Final Design Report AI लॉक है — पहले MIDAS Civil NX कार्य पूर्ण करें**\n\n"
            f"- **सक्रिय ब्रिज:** `{ab.get('n_spans', 1)} × {ab.get('span_each_m', 30)}m = {ab.get('total_len_m', 60)}m {str(ab.get('bridge_type', 'PSCI')).upper()}` (डेक चौड़ाई `{ab.get('deck_width_m', 8.5)}m`)\n"
            f"- **कारण:** PW(R&B) / NHAI सैंपल मानक की **Final Design Report** केवल वास्तविक सॉल्व किए गए **Stage-2 MIDAS Civil NX 3D FEA** परिणामों (Bending Moment, Shear, Deflection, Eigenvalue व Foundation Reactions) के पूरा होने पर ही जनरेट होती है।\n"
            f"- **अगला कदम:** कृपया ऊपर **`3 MIDAS Civil NX`** टैब में जाकर 3D वेरिफ़िकेशन पूरा करें (या सत्यापित `run_summary.json` अटैच करें) — पूर्ण होते ही यह AI स्वतः अनलॉक हो जाएगा।"
        )
    return (
        f"🔒 **Final Design Report AI Locked — Complete Stage-2 MIDAS Civil NX First**\n\n"
        f"- **Active Bridge:** `{ab.get('n_spans', 1)} × {ab.get('span_each_m', 30)}m = {ab.get('total_len_m', 60)}m {str(ab.get('bridge_type', 'PSCI')).upper()}` (Deck `{ab.get('deck_width_m', 8.5)}m`)\n"
        f"- **Reason:** {readiness.get('gate_reason')}\n"
        f"- **Next Step:** Open **`3 MIDAS Civil NX`** in the top bar and complete the 1-pass 3D FEA verification (or attach a completed MIDAS `run_summary.json`) — this Final Report AI unlocks automatically as soon as MIDAS verification completes."
    )


def _build_turn_user_content(req: ReportAIChatRequest, readiness: dict[str, Any]) -> str:
    snap = req.stage1_snapshot or {}
    cur_p = snap.get("P") or {}
    compact_ctx = {
        "bridge": readiness.get("active_bridge") or {},
        "P_core": {k: cur_p.get(k) for k in ("type", "total", "spans", "lanes", "skewDeg", "zone", "soil", "river", "H", "fckG", "fckD", "fckS", "foundPier", "foundAbut", "pierDepthMode") if cur_p.get(k) is not None},
        "sor_id": req.sor_id or "jk_jammu_sor_2022_24",
        "gst_pct": req.gst_pct,
        "contingency_pct": req.contingency_pct,
        "qc_pct": req.qc_pct,
        "carriage_lead_pct": req.carriage_lead_pct,
        "report_meta": req.report_meta or {},
    }
    parts = [req.message.strip()]
    if readiness.get("midas_digest"):
        parts.append(f"[VERIFIED MIDAS CIVIL NX FEA DIGEST]\n{json.dumps(readiness['midas_digest'], separators=(',', ':'), ensure_ascii=False)}")
    parts.append(f"[ACTIVE BRIDGE & SOR CONTEXT]\n{json.dumps(compact_ctx, separators=(',', ':'), ensure_ascii=False)}")
    return "\n\n".join(parts)


def handle_report_ai_chat(req: ReportAIChatRequest) -> dict[str, Any]:
    """Synchronous JSON endpoint for Dedicated Final Design Report AI (`require_midas_complete` enforced)."""
    kb_index.ensure_seeded(False)
    sor_rate_engine.ensure_sor_schema_and_seed()
    readiness = evaluate_midas_report_readiness(
        {
            "stage1_snapshot": req.stage1_snapshot,
            "active_run_id": req.active_run_id,
            "midas_run": req.midas_run,
            "cloud_non_admin": req.cloud_non_admin,
        }
    )
    if req.require_midas_complete and not readiness["midas_complete"]:
        gate_msg = _build_midas_gate_reply(readiness, req.message)
        return {
            "ok": True,
            "midas_gate_locked": True,
            "readiness": readiness,
            "reply": gate_msg,
            "reasoning": "",
            "mode": "midas_gate_locked",
            "thinking_level": req.thinking_level or "standard",
            "artifacts": [],
            "citations": [],
            "step_trace": ["MIDAS Civil NX Gate: Pending Stage-2 Completion"],
            "llm_history": req.llm_history or [],
            "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0, "cache_hit_pct": 0.0, "turn_cost_inr": 0.0, "turn_kv_saved_inr": 0.0},
        }

    if readiness.get("matched_run_id") and not req.active_run_id:
        req.active_run_id = readiness["matched_run_id"]

    sys_prompt = get_report_ai_system_prompt(req.super_instruction)
    base_hist = _clean_history(req.llm_history)
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": _build_turn_user_content(req, readiness)}]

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
        mode = "deepseek_report_architect" if str(ds_mode).startswith(("deepseek", "gemini")) else str(ds_mode)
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
    while len(updated_hist) > 10:
        updated_hist = updated_hist[2:]

    return {
        "ok": True,
        "midas_gate_locked": False,
        "readiness": readiness,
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
    if tname == "inspect_verified_midas_results":
        return "Inspecting Verified MIDAS Civil NX FEA Digest"
    if tname == "list_sor_schedules":
        return "Listing KB SOR Schedules"
    if tname == "lookup_sor_rate":
        return f"Fetching KB SOR Rate: {str(targs.get('query') or targs.get('bridge_key') or 'items')[:34]}"
    if tname == "get_live_bridge_and_estimate_summary":
        return f"Computing Live Bridge & SOR Summary ({str(targs.get('sor_id') or 'Jammu SOR')[:22]})"
    if tname == "generate_consistent_report":
        return f"Compiling 14-Ch MIDAS Final D&D Report ({str(targs.get('report_scope') or 'complete').upper()})"
    if tname == "generate_detailed_estimate":
        return f"Building 7-Sheet SOR Estimate ({str(targs.get('sor_id') or 'Jammu SOR')[:22]})"
    if tname == "create_custom_engineering_doc":
        return f"Creating {str(targs.get('format') or 'DOC').upper()}: {str(targs.get('title') or '')[:28]}"
    return f"Reading Scoped Report KB: {str(targs.get('query') or targs.get('doc_id') or tname)[:34]}"


def stream_report_ai_chat(req: ReportAIChatRequest) -> Iterator[str]:
    """Real-time SSE stream (`/api/report-ai/stream`) for Dedicated Final Design Report AI (`require_midas_complete` enforced)."""
    kb_index.ensure_seeded(False)
    sor_rate_engine.ensure_sor_schema_and_seed()
    readiness = evaluate_midas_report_readiness(
        {
            "stage1_snapshot": req.stage1_snapshot,
            "active_run_id": req.active_run_id,
            "midas_run": req.midas_run,
            "cloud_non_admin": req.cloud_non_admin,
        }
    )
    if req.require_midas_complete and not readiness["midas_complete"]:
        gate_msg = _build_midas_gate_reply(readiness, req.message)
        yield _sse_pack("step", {"label": "MIDAS Civil NX Gate: Pending Stage-2 Completion"})
        yield _sse_pack("delta", {"text": gate_msg})
        yield _sse_pack(
            "done",
            {
                "ok": True,
                "midas_gate_locked": True,
                "readiness": readiness,
                "reply": gate_msg,
                "reasoning": "",
                "mode": "midas_gate_locked",
                "thinking_level": req.thinking_level or "standard",
                "artifacts": [],
                "citations": [],
                "step_trace": ["MIDAS Civil NX Gate: Pending Stage-2 Completion"],
                "llm_history": req.llm_history or [],
                "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0, "cache_hit_pct": 0.0, "turn_cost_inr": 0.0, "turn_kv_saved_inr": 0.0},
            },
        )
        return

    if readiness.get("matched_run_id") and not req.active_run_id:
        req.active_run_id = readiness["matched_run_id"]

    sys_prompt = get_report_ai_system_prompt(req.super_instruction)
    base_hist = _clean_history(req.llm_history)
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": _build_turn_user_content(req, readiness)}]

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
            mode = "deepseek_report_architect" if ds_mode.startswith(("deepseek", "gemini")) else ds_mode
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
    while len(updated_hist) > 10:
        updated_hist = updated_hist[2:]

    yield _sse_pack(
        "done",
        {
            "ok": True,
            "midas_gate_locked": False,
            "readiness": readiness,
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
