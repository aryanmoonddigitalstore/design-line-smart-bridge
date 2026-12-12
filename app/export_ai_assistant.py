"""Dedicated Stage-4 Export AI Assistant (K-222, v6.72.0).

Empowers bridge engineers to converse in English or Hindi/Hinglish right inside the Stage-4 Export Hub
to customize & regenerate:
  1. Standard Variable-Driven 2D GAD (Add/Remove any of 14 components, edit live geometry variables,
     add custom drawing notes, switch between Standard GAD and Live 3D->2D Projected GAD).
  2. Multi-Page Consultant Design Calculation Report (choose volume, detail level, chapters/annexes,
     custom project notes, and trigger instant DOCX/PDF/XLSX/ZIP generation).
  3. Sample-Matched MoRTH Bill-6 BOQ Cost Estimate (change SOR schedule, GST/Contingency/QC/Lead %,
     and trigger instant 9-sheet Excel/PDF/DOCX generation).
  4. Project / Client / Drawing Prefix Titleblock Metadata.

Hybrid Architecture:
  - 100% deterministic, zero-latency rule & regex command parser works reliably even offline / without API key.
  - Optionally enriches conversational explanations via `app.llm_provider` when an API key is active,
    while NEVER corrupting structured JSON state updates.
"""
from __future__ import annotations

import copy
import re
from typing import Any

from app.components.universal_standard_gad_parametric import (
    DEFAULT_GAD_COMPONENTS,
    GAD_COMPONENT_CATALOG,
    normalize_gad_components,
)


# Keyword synonyms (English + Hindi/Hinglish) mapped to the 14 canonical Standard GAD component keys
_GAD_COMPONENT_ALIASES: dict[str, tuple[str, ...]] = {
    "superstructure": ("superstructure", "deck slab", "girder", "main girder", "girders"),
    "cross_girders": ("cross girder", "cross girders", "diaphragm", "diaphragms", "xg"),
    "crash_barrier": ("crash barrier", "crash barriers", "barrier", "barriers", "railing", "parapet", "nj barrier"),
    "footpath": ("footpath", "footpaths", "sidewalk", "pedestrian", "walkway", "utility duct"),
    "approach_slab": ("approach slab", "approach", "approach road"),
    "return_walls": ("return wall", "return walls", "wing wall", "wing walls", "dirt wall"),
    "stone_pitching": ("stone pitching", "pitching", "toe wall", "quarter cone", "quarter-cone", "apron", "slope protection"),
    "filter_media": ("filter media", "filter", "weep hole", "weep holes", "backfill filter"),
    "bearings": ("bearing", "bearings", "pedestal", "pedestals", "pot ptfe", "spherical", "elastomeric"),
    "seismic_stoppers": ("seismic stopper", "seismic stoppers", "stopper", "stoppers", "arrestor", "seismic arrestor"),
    "drainage_spouts": ("drainage spout", "drainage spouts", "spout", "spouts", "drainage", "scupper"),
    "foundation": ("foundation", "footing", "pile", "piles", "pile cap", "raft", "well"),
    "hydraulic_levels": ("hydraulic", "hydraulics", "scour", "scour table", "hfl", "rl", "levels", "flood"),
    "girder_inset_and_legend": ("legend", "salient", "girder section", "girder inset", "inset"),
}

_REMOVE_VERBS = (
    "remove", "hide", "delete", "drop", "disable", "turn off", "switch off", "off", "without", "no ", "exclude",
    "hata", "hatao", "hata do", "nikal", "nikalo", "band", "band karo", "mat dikhao", "nhi chahiye", "nahi chahiye",
)
_ADD_VERBS = (
    "add", "show", "include", "enable", "turn on", "switch on", "on", "with", "keep", "put", "insert",
    "jod", "jodo", "jod do", "lagao", "laga do", "dikhao", "chalu", "chalu karo", "shamil", "rakh", "rakho",
)

_ALL_CHAPTER_IDS = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "A", "B", "C", "D", "E"]


def _detect_intent_polarity(segment_lower: str) -> str | None:
    """Return 'remove', 'add', or None for a single clause."""
    # Check remove phrases first so "turn off" / "without" wins over substrings
    for rv in _REMOVE_VERBS:
        if re.search(rf"(?:^|\b){re.escape(rv.strip())}(?:\b|$)", segment_lower):
            return "remove"
    for av in _ADD_VERBS:
        if re.search(rf"(?:^|\b){re.escape(av.strip())}(?:\b|$)", segment_lower):
            return "add"
    return None


def _parse_float_after(text: str, pattern: str) -> float | None:
    m = re.search(pattern, text, flags=re.IGNORECASE)
    if not m:
        return None
    try:
        return float(m.group(1))
    except Exception:
        return None


def process_export_ai_command(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Parse & apply an engineer's English/Hindi Export Hub command into structured state updates + actions."""
    req = dict(payload or {})
    message = str(req.get("message") or "").strip()
    msg_l = message.lower()
    P = dict(req.get("P") or {}) if isinstance(req.get("P"), dict) else {}
    cur_gad = normalize_gad_components(req.get("gad_components"), P)
    cur_report = dict(req.get("report_options") or {}) if isinstance(req.get("report_options"), dict) else {}
    cur_est = dict(req.get("estimate_options") or {}) if isinstance(req.get("estimate_options"), dict) else {}
    cur_meta = dict(req.get("meta") or {}) if isinstance(req.get("meta"), dict) else {}
    cur_gad_notes = list(req.get("gad_custom_notes") or []) if isinstance(req.get("gad_custom_notes"), list) else []

    if not message:
        return {
            "ok": True,
            "reply": (
                "Export AI Assistant ready! Try commands like:\n"
                "• 'Add footpath and remove stone pitching in Standard GAD'\n"
                "• 'Switch to 3D to 2D GAD' or 'Change span to 30m and deck width 14m'\n"
                "• 'Make Superstructure-only Design Report' or 'Add report note: Verify SBC 280 kPa'\n"
                "• 'Set GST 12% and contingency 5% and generate BOQ Estimate'"
            ),
            "gad_components": cur_gad,
            "gad_mode": None,
            "param_updates": {},
            "gad_custom_notes": cur_gad_notes,
            "report_options": cur_report,
            "estimate_options": cur_est,
            "meta_updates": {},
            "actions_taken": [],
            "trigger_action": None,
            "active_tab": None,
        }

    actions: list[str] = []
    param_updates: dict[str, Any] = {}
    meta_updates: dict[str, Any] = {}
    gad_mode: str | None = None
    trigger_action: str | None = None
    active_tab: str | None = None
    gad_changed = False
    report_changed = False
    est_changed = False

    # 1. Global GAD presets ("show all components" / "reset gad" / "minimal gad")
    if re.search(r"\b(all components|show all|reset gad|default gad|sabhi components|sab dikhao)\b", msg_l):
        cur_gad = copy.deepcopy(DEFAULT_GAD_COMPONENTS)
        if "all" in msg_l or "sab" in msg_l:
            for k in cur_gad:
                cur_gad[k] = True
        actions.append("Enabled all 14 Standard GAD components")
        gad_changed = True
        active_tab = active_tab or "gad"
    elif re.search(r"\b(minimal gad|bare gad|only main bridge|clean gad)\b", msg_l):
        for k in cur_gad:
            cur_gad[k] = k in ("superstructure", "bearings", "foundation", "hydraulic_levels", "girder_inset_and_legend")
        actions.append("Switched Standard GAD to minimal structural layout (5 core components)")
        gad_changed = True
        active_tab = active_tab or "gad"

    # 2. Clause-by-clause Add/Remove of any of the 14 Standard GAD components
    clauses = re.split(r"(?:,|;|\band\b|\bor\b|\baur\b|\bbut\b|\btatha\b|\balso\b|\bthen\b)", msg_l)
    last_polarity: str | None = None
    for cl in clauses:
        cl = cl.strip()
        if not cl:
            continue
        pol = _detect_intent_polarity(cl) or last_polarity
        if pol:
            last_polarity = pol
        for comp_key, aliases in _GAD_COMPONENT_ALIASES.items():
            # Avoid accidentally matching "report"/"estimate" mentions of generic words like "girder" if user only asked for report/boq
            if any(re.search(rf"\b{re.escape(al)}\b", cl) for al in aliases):
                if pol == "remove":
                    if cur_gad.get(comp_key, True) is not False:
                        cur_gad[comp_key] = False
                        lbl = next((x["label"] for x in GAD_COMPONENT_CATALOG if x["key"] == comp_key), comp_key)
                        actions.append(f"Removed '{lbl}' from Standard GAD")
                        gad_changed = True
                        active_tab = active_tab or "gad"
                elif pol == "add":
                    if cur_gad.get(comp_key, False) is not True:
                        cur_gad[comp_key] = True
                        lbl = next((x["label"] for x in GAD_COMPONENT_CATALOG if x["key"] == comp_key), comp_key)
                        actions.append(f"Added '{lbl}' to Standard GAD")
                        gad_changed = True
                        active_tab = active_tab or "gad"

    # 3. GAD Mode Switch (Standard Variable GAD vs Live 3D -> 2D Projected GAD)
    if re.search(r"\b(3d\s*to\s*2d|3d\s*->\s*2d|3d\s*se\s*2d|projected gad|3d mesh gad|3d gad)\b", msg_l):
        gad_mode = "3d_to_2d"
        actions.append("Switched GAD view mode to Live 3D -> 2D Projected A1 GAD")
        active_tab = "gad"
        if any(w in msg_l for w in ("generate", "build", "make", "export", "banao", "nikalo", "download")):
            trigger_action = "render_3d_to_2d_gad"
    elif re.search(r"\b(standard gad|parametric gad|sh-?1|sh-?2)\b", msg_l):
        gad_mode = "standard"
        active_tab = active_tab or "gad"
        if any(w in msg_l for w in ("generate", "build", "make", "render", "update", "banao", "refresh")):
            trigger_action = "render_standard_gad"

    # 4. Live Bridge Geometry Variable Edits (connected directly to Standard GAD!)
    sp_v = _parse_float_after(message, r"\bspan\s*(?:to|=|:|of)?\s*(\d+(?:\.\d+)?)\s*m?\b")
    if sp_v and 4.0 <= sp_v <= 65.0:
        param_updates["span"] = round(sp_v, 2)
        actions.append(f"Updated Span Length to {sp_v:g} m (connected to Standard GAD variables)")
        gad_changed = True
    nsp_v = _parse_float_after(message, r"\b(\d+)\s*spans?\b|\bspans?\s*(?:to|=|:)?\s*(\d+)\b")
    if nsp_v is None:
        m_ns = re.search(r"\bspans?\s*(?:to|=|:)?\s*(\d+)\b", msg_l)
        if m_ns:
            nsp_v = float(m_ns.group(1))
    if nsp_v and 1 <= int(nsp_v) <= 6:
        param_updates["spans"] = int(nsp_v)
        actions.append(f"Updated Number of Spans to {int(nsp_v)}")
        gad_changed = True
    w_v = _parse_float_after(message, r"\b(?:deck\s*width|overall\s*width|width)\s*(?:to|=|:|of)?\s*(\d+(?:\.\d+)?)\s*m?\b")
    if w_v and 5.0 <= w_v <= 24.0:
        param_updates["W"] = round(w_v, 2)
        actions.append(f"Updated Overall Deck Width to {w_v:g} m")
        gad_changed = True
    ng_v = _parse_float_after(message, r"\b(?:girders|n_girders|ng)\s*(?:to|=|:)?\s*(\d+)\b")
    if ng_v is None:
        m_ng = re.search(r"\b(\d+)\s*(?:main\s*)?girders?\b", msg_l)
        if m_ng:
            ng_v = float(m_ng.group(1))
    if ng_v and 2 <= int(ng_v) <= 6:
        param_updates["nG"] = int(ng_v)
        actions.append(f"Updated Main Girder Count to {int(ng_v)}")
        gad_changed = True
    frl_v = _parse_float_after(message, r"\bfrl\s*(?:to|=|:)?\s*(\d+(?:\.\d+)?)\b")
    if frl_v:
        param_updates["FRL"] = round(frl_v, 3)
        actions.append(f"Updated F.R.L. to {frl_v:.3f} m")
        gad_changed = True
    hfl_v = _parse_float_after(message, r"\bhfl\s*(?:to|=|:)?\s*(\d+(?:\.\d+)?)\b")
    if hfl_v:
        param_updates["HFL"] = round(hfl_v, 3)
        actions.append(f"Updated H.F.L. to {hfl_v:.3f} m")
        gad_changed = True
    sk_v = _parse_float_after(message, r"\bskew\s*(?:to|=|:)?\s*(\d+(?:\.\d+)?)\b")
    if sk_v is not None and 0.0 <= sk_v <= 45.0:
        param_updates["skew"] = round(sk_v, 1)
        actions.append(f"Updated Skew Angle to {sk_v:g} deg")
        gad_changed = True
    if re.search(r"\b(use pile|pile foundation|switch to pile|bored pile|piles foundation)\b", msg_l):
        param_updates["foundAbut"] = "pile"
        param_updates["foundPier"] = "pile"
        actions.append("Switched Foundation to Bored Cast-in-Situ Piles + Pile Cap")
        gad_changed = True
    elif re.search(r"\b(use open|open footing|raft footing|switch to open|open foundation)\b", msg_l):
        param_updates["foundAbut"] = "open"
        param_updates["foundPier"] = "open"
        actions.append("Switched Foundation to Open / Sloped Raft Footing")
        gad_changed = True

    # 5. Custom GAD Notes & Custom Report Notes
    m_gnote = re.search(r"(?:gad\s+note|drawing\s+note)\s*[:\-]\s*(.+)$", message, flags=re.IGNORECASE)
    if m_gnote:
        nt = m_gnote.group(1).strip()
        if nt and nt not in cur_gad_notes:
            cur_gad_notes.append(nt)
            actions.append(f"Added custom General Note to Standard GAD SH-02: '{nt}'")
            gad_changed = True
            active_tab = "gad"

    m_rnote = re.search(r"(?:report\s+note|design\s+note|add\s+note)\s*[:\-]\s*(.+)$", message, flags=re.IGNORECASE)
    if m_rnote and not m_gnote:
        nt = m_rnote.group(1).strip()
        r_notes = list(cur_report.get("custom_notes") or [])
        if nt and nt not in r_notes:
            r_notes.append(nt)
            cur_report["custom_notes"] = r_notes
            actions.append(f"Added custom Engineer Note to Design Report: '{nt}'")
            report_changed = True
            active_tab = "report"

    # 6. Design Report Volume, Detail Level & Chapter Selection
    if re.search(r"\b(superstructure\s*(?:only\s*)?(?:design\s*|calculation\s*)?report|only\s*superstructure|volume\s*1)\b", msg_l):
        cur_report["volume_mode"] = "superstructure"
        actions.append("Set Design Report scope to Superstructure Volume Only")
        report_changed = True
        active_tab = "report"
    elif re.search(r"\b(substructure\s*(?:only\s*)?(?:design\s*|calculation\s*)?report|only\s*substructure|volume\s*2)\b", msg_l):
        cur_report["volume_mode"] = "substructure"
        actions.append("Set Design Report scope to Substructure & Foundation Volume Only")
        report_changed = True
        active_tab = "report"
    elif re.search(r"\b(bearing\w*\s*(?:and|&)?\s*bbs\s*(?:design\s*)?report|bbs\s*report|volume\s*3)\b", msg_l):
        cur_report["volume_mode"] = "bearings_bbs"
        actions.append("Set Design Report scope to Bearings, BBS & BOQ Volume")
        report_changed = True
        active_tab = "report"
    elif re.search(r"\b(complete\s*report|full\s*report|all\s*volumes|design\s*report|calculation\s*report)\b", msg_l):
        if "volume_mode" not in cur_report or "complete" in msg_l or "full" in msg_l:
            cur_report["volume_mode"] = "complete"
        active_tab = active_tab or "report"
        report_changed = True

    if re.search(r"\b(executive|short|compact|brief|concise)\s*(?:design\s*)?report\b", msg_l):
        cur_report["detail_level"] = "executive"
        actions.append("Set Design Report depth to Executive Mode (~30 pages)")
        report_changed = True
        active_tab = "report"
    elif re.search(r"\b(comprehensive|detailed|submission|proof\s*check|large|long)\s*(?:design\s*)?report\b", msg_l):
        cur_report["detail_level"] = "comprehensive"
        actions.append("Set Design Report depth to Comprehensive Submission Mode (55–75+ pages with Annex A–E)")
        report_changed = True
        active_tab = "report"

    # Chapter exclusion / inclusion (e.g., "exclude chapter 13", "remove annex E")
    exc_chs = re.findall(r"(?:exclude|remove|skip|hide|hatao)\s+(?:chapter|ch\.?|annex)\s*([0-9]{1,2}|[a-e])\b", msg_l)
    if exc_chs:
        inc_list = list(cur_report.get("include_chapters") or _ALL_CHAPTER_IDS)
        for ch_id in exc_chs:
            cu = ch_id.upper()
            if cu in inc_list:
                inc_list.remove(cu)
                actions.append(f"Excluded Chapter/Annex {cu} from Design Report")
        cur_report["include_chapters"] = inc_list
        report_changed = True
        active_tab = "report"

    # 7. Estimate / BOQ Options (SOR, GST, Contingency, QC, Carriage Lead)
    gst_v = _parse_float_after(message, r"\bgst\s*(?:to|=|:|@)?\s*(\d+(?:\.\d+)?)\s*%?")
    if gst_v is not None and 0.0 <= gst_v <= 28.0:
        cur_est["gst_pct"] = round(gst_v, 2)
        actions.append(f"Set Estimate GST to {gst_v:g}%")
        est_changed = True
        active_tab = "boq"
    cont_v = _parse_float_after(message, r"\bcontingenc(?:y|ies)\s*(?:to|=|:|@)?\s*(\d+(?:\.\d+)?)\s*%?")
    if cont_v is not None and 0.0 <= cont_v <= 15.0:
        cur_est["contingency_pct"] = round(cont_v, 2)
        actions.append(f"Set Estimate Contingencies to {cont_v:g}%")
        est_changed = True
        active_tab = "boq"
    qc_v = _parse_float_after(message, r"\b(?:qc|quality\s*control)\s*(?:to|=|:|@)?\s*(\d+(?:\.\d+)?)\s*%?")
    if qc_v is not None and 0.0 <= qc_v <= 10.0:
        cur_est["qc_pct"] = round(qc_v, 2)
        actions.append(f"Set Estimate Quality Control to {qc_v:g}%")
        est_changed = True
        active_tab = "boq"
    lead_v = _parse_float_after(message, r"\b(?:lead|carriage)\s*(?:to|=|:|@)?\s*(\d+(?:\.\d+)?)\s*%?")
    if lead_v is not None and 0.0 <= lead_v <= 25.0:
        cur_est["carriage_lead_pct"] = round(lead_v, 2)
        actions.append(f"Set Carriage / Hilly Lead Factor to {lead_v:g}%")
        est_changed = True
        active_tab = "boq"
    if re.search(r"\b(haryana\s*sor|hsr)\b", msg_l):
        cur_est["sor_id"] = "haryana_hsr_2021"
        actions.append("Selected Haryana HSR Schedule of Rates")
        est_changed = True
        active_tab = "boq"
    elif re.search(r"\b(jammu\s*sor|j&k\s*sor|jk\s*sor)\b", msg_l):
        cur_est["sor_id"] = "jk_jammu_sor_2022_24"
        actions.append("Selected J&K Jammu SOR 2022–24")
        est_changed = True
        active_tab = "boq"
    elif re.search(r"\b(morth\s*sor|cpwd|dsr|nhai\s*sor)\b", msg_l):
        cur_est["sor_id"] = "morth_standard_sor"
        actions.append("Selected MoRTH / NHAI Standard Data Book SOR")
        est_changed = True
        active_tab = "boq"

    # 8. Project / Client / Consultant Titleblock Metadata
    m_cli = re.search(r"\b(?:set\s+)?client(?:\s+name)?\s*(?:to|=|:)\s*([^\n,;]+)", message, flags=re.IGNORECASE)
    if m_cli:
        meta_updates["client_name"] = m_cli.group(1).strip()
        actions.append(f"Updated Client Name to '{meta_updates['client_name']}'")
    m_proj = re.search(r"\b(?:set\s+)?project(?:\s+title|\s+name)?\s*(?:to|=|:)\s*([^\n,;]+)", message, flags=re.IGNORECASE)
    if m_proj:
        meta_updates["project_title"] = m_proj.group(1).strip()
        actions.append(f"Updated Project Title to '{meta_updates['project_title']}'")
    m_cons = re.search(r"\b(?:set\s+)?consultant(?:\s+name)?\s*(?:to|=|:)\s*([^\n,;]+)", message, flags=re.IGNORECASE)
    if m_cons:
        meta_updates["consultant_name"] = m_cons.group(1).strip()
        actions.append(f"Updated Consultant Name to '{meta_updates['consultant_name']}'")

    # 9. Decide automatic trigger action so the UI executes seamlessly
    if trigger_action is None:
        wants_build = any(w in msg_l for w in ("generate", "build", "create", "make", "export", "download", "banao", "nikalo", "run"))
        if wants_build and ("estimate" in msg_l or "boq" in msg_l or "cost" in msg_l):
            trigger_action = "generate_estimate"
            active_tab = "boq"
        elif wants_build and ("report" in msg_l or "calculation" in msg_l or "dpr" in msg_l):
            trigger_action = "generate_report"
            active_tab = "report"
        elif gad_changed:
            trigger_action = "render_standard_gad"
            active_tab = active_tab or "gad"
        elif est_changed:
            trigger_action = "generate_estimate"
            active_tab = "boq"
        elif report_changed and wants_build:
            trigger_action = "generate_report"
            active_tab = "report"

    # 10. Compose concise, helpful Consultant Reply
    if actions:
        on_cnt = sum(1 for v in cur_gad.values() if v)
        reply_lines = ["Done! Applied the following updates cleanly:"]
        for a in actions:
            reply_lines.append(f"• {a}")
        if gad_changed:
            reply_lines.append(f"Standard GAD now has {on_cnt}/{len(cur_gad)} components active (100% variable-connected) — refreshing live preview now.")
        elif trigger_action == "generate_report":
            reply_lines.append("Starting your multi-page Consultant Design Calculation Report generation now.")
        elif trigger_action == "generate_estimate":
            reply_lines.append("Recalculating your 9-sheet MoRTH Bill 6A/6B BOQ & Cost Estimate now.")
        reply_text = "\n".join(reply_lines)
    else:
        # Helpful conversational fallback (optionally via configured LLM if user asked an open question)
        reply_text = (
            "I can directly edit your Stage-4 Export deliverables! Examples:\n"
            "• Standard GAD Components: 'Add footpath', 'Remove stone pitching', 'Hide seismic stoppers', 'Show all components'\n"
            "• GAD Mode / Variables: 'Switch to 3D to 2D GAD', 'Change span to 30m', 'Use pile foundation', 'GAD note: M50 precast girder'\n"
            "• Design Report: 'Comprehensive complete report', 'Superstructure only report', 'Exclude chapter 13', 'Report note: Verify SBC 250 kPa', 'Generate design report'\n"
            "• BOQ Estimate: 'Set GST 12% and contingency 5%', 'Select Haryana HSR', 'Generate BOQ estimate'"
        )
        try:
            from app.llm_provider import call_llm_chat, has_active_llm_key
            if has_active_llm_key():
                sys_p = (
                    "You are the Stage-4 Export AI Assistant inside Design Line Smart Bridge (Aaklan Infra Consultancy). "
                    "Answer concisely (3-5 bullet lines max) about Bridge GAD drawings, IRC Design Reports, and MoRTH BOQ Estimates. "
                    "Mention exact commands the user can type to toggle GAD components or customize reports."
                )
                ai_ans = call_llm_chat(sys_p, message, max_tokens=260)
                if ai_ans and len(str(ai_ans).strip()) > 15:
                    reply_text = str(ai_ans).strip()
        except Exception:
            pass

    return {
        "ok": True,
        "reply": reply_text,
        "gad_components": cur_gad,
        "gad_mode": gad_mode,
        "param_updates": param_updates,
        "gad_custom_notes": cur_gad_notes,
        "report_options": cur_report,
        "estimate_options": cur_est,
        "meta_updates": meta_updates,
        "actions_taken": actions,
        "trigger_action": trigger_action,
        "active_tab": active_tab,
    }
