"""Indexed SQLite FTS5 Engineering Knowledge Base + AI Knowledge-Gap Request Registry.

Indexes:
  1. knowledge_base/seed_corpus/*.md  (IRC Codes, MIDAS Civil NX API, Manual CIM V210 & CAD ID Playbooks)
  2. docs/*.md                        (Architecture, Live Pilot & Verification Docs)
  3. runs/verify_run*/run_summary.json (Verified Benchmark Runs)
  4. knowledge_base/user_docs/*       (User-added PDF/DOCX/XLSX/CSV/MD/TXT references & notes)
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.app_paths import (
    BUNDLE_ROOT,
    DOCS_DIR,
    KB_DATA_DIR,
    KB_DB_PATH,
    RUNS_DIR,
    SEED_CORPUS_DIR,
    SUPER_INSTR_PATH,
    USER_DOCS_DIR,
    ensure_runtime_dirs,
    sanitize_display_path,
)

PROJECT_ROOT = BUNDLE_ROOT
KB_DIR = KB_DATA_DIR
SEED_DIR = SEED_CORPUS_DIR
DB_PATH = KB_DB_PATH

# Internal developer/personal logs that must NEVER be exposed inside the end-user Knowledge Base
_EXCLUDED_DOC_STEMS = frozenset({
    "kapil_sir_instructions",
    "00_project_guidelines_and_decisions",
    "08_gemini_web_civil_nx_api_training_prompt",
})
_EXCLUDED_DOC_IDS = frozenset({
    "doc_kapil_sir_instructions",
    "doc_00_project_guidelines_and_decisions",
    "doc_08_gemini_web_civil_nx_api_training_prompt",
})

KB_LOCK = threading.RLock()

_STOP_WORDS = {
    "the", "and", "for", "with", "this", "that", "from", "are", "was", "were", "can", "could",
    "would", "should", "will", "what", "how", "when", "where", "which", "who", "why", "into",
    "onto", "about", "using", "used", "use", "give", "tell", "show", "make", "check", "please",
    "help", "need", "want", "have", "has", "had", "does", "did", "not", "all", "any", "but",
    "you", "your", "our", "sir", "kya", "hai", "hain", "kaise", "karna", "kare", "karo", "batao",
    "mujhe", "hum", "mein", "par", "aur", "bhi", "iske", "liye", "wala", "wali", "wale", "isko",
}

_EXTERNAL_GAP_CATALOG: list[tuple[re.Pattern[str], str, str, str, str]] = [
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*114", re.I),
        "IRC:SP:114-2018",
        "Seismic Design of Road Bridges (Base Isolation, Ductile Detailing & Shear Keys)",
        "IRC Code",
        "IRC:SP:114-2018 provisions (elastomeric/friction-pendulum isolators, ductile plastic hinge confinement, and specialized seismic devices) are not yet in the Knowledge Base.",
    ),
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*65", re.I),
        "IRC:SP:65-2018",
        "Design & Construction of Segmental Bridges",
        "IRC Code",
        "IRC:SP:65-2018 match-cast epoxy joint, blister, and balanced cantilever segment erection criteria are not yet indexed.",
    ),
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*66", re.I),
        "IRC:SP:66-2016",
        "Design of Continuous Bridges",
        "IRC Code",
        "IRC:SP:66-2016 continuity diaphragm and differential settlement redistribution guidance is not yet indexed.",
    ),
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*71", re.I),
        "IRC:SP:71-2018",
        "Precast Pre-tensioned / Segmental Girders",
        "IRC Code",
        "IRC:SP:71-2018 debonding, transfer length, and precast girder handling rules are not yet indexed.",
    ),
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*105", re.I),
        "IRC:SP:105-2015",
        "Explanatory Handbook to IRC:112",
        "IRC Code",
        "IRC:SP:105-2015 detailed worked examples and commentary are not yet in the Knowledge Base.",
    ),
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*13", re.I),
        "IRC:SP:13-2022",
        "Design of Small Bridges and Culverts",
        "IRC Code",
        "IRC:SP:13-2022 waterway, ventway, and minor culvert proportioning details are not yet indexed.",
    ),
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*37", re.I),
        "IRC:SP:37-2010",
        "Evaluation of Load Carrying Capacity of Bridges",
        "IRC Code",
        "IRC:SP:37-2010 bridge rating and load-testing criteria are not yet in the Knowledge Base.",
    ),
    (
        re.compile(r"irc[\s:_-]*sp[\s:_-]*(73|84|87)", re.I),
        "IRC:SP:73 / SP:84 / SP:87",
        "2-Lane / 4-Lane / 6-Lane Highway Project Manual Criteria",
        "IRC Code",
        "Highway project manual geometric/structural schedules (IRC:SP:73/84/87) are not yet in the Knowledge Base.",
    ),
    (
        re.compile(r"is[\s:_-]*2911", re.I),
        "IS:2911 (Parts 1-4)",
        "Bored Cast-in-Situ / Driven Pile Foundation Capacity & Testing",
        "IS Standard",
        "Detailed IS:2911 pile skin friction, end bearing, lateral p-y, and load-test tolerances are not yet indexed.",
    ),
    (
        re.compile(r"is[\s:_-]*1893", re.I),
        "IS:1893",
        "Earthquake Resistant Design Criteria",
        "IS Standard",
        "Full IS:1893 clauses (beyond IRC:6 highway bridge seismic provisions) are not yet indexed.",
    ),
    (
        re.compile(r"\b(aashto|eurocode|en\s*199[0-4]|bs\s*5400)\b", re.I),
        "AASHTO / Eurocode / BS 5400",
        "Non-IRC International Bridge Standard",
        "International Standard",
        "The Knowledge Base currently indexes Indian IRC codes only; upload relevant AASHTO/Eurocode clauses if needed for this project.",
    ),
    (
        re.compile(r"\b(borehole|bore\s*log|geotech(?:nical)?\s*report|soil\s*investigation|spt\s*n\b)", re.I),
        "Project Geotechnical / Borehole Report",
        "Site Soil Profile, SPT N-Values & Foundation Stratum",
        "Project Data",
        "Project-specific borehole logs, SPT N-values, and water-table/SBC geotechnical test data are not in the Knowledge Base.",
    ),
    (
        re.compile(r"\b(hydraulic\s*report|hfl\s*report|discharge\s*study|catchment\s*report|regime\s*width)\b", re.I),
        "Project Hydraulic & HFL Study",
        "Design Discharge, HFL, Afflux & Scour Hydrology Data",
        "Project Data",
        "Site-specific hydrology (catchment, HFL, design flood Q, velocity, bed silt factor) is not yet indexed.",
    ),
    (
        re.compile(r"\b(pwd\s*sor|dsr\s*20\d\d|state\s*schedule\s*of\s*rates|nhai\s*sor|hsr\s*rate)\b", re.I),
        "State PWD SOR / NHAI Rate Schedule",
        "Official Project Unit Rates for BOQ & Costing",
        "Project Rates",
        "Your state PWD SOR / DSR schedule rates are not indexed (the app uses indicative default rates until project rates are added).",
    ),
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _slug_id(prefix: str, text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")[:48] or "doc"
    return f"{prefix}_{cleaned}"


def _get_conn() -> sqlite3.Connection:
    KB_DIR.mkdir(parents=True, exist_ok=True)
    USER_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS kb_documents (
            doc_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            source_type TEXT NOT NULL,
            source_path TEXT NOT NULL,
            code_ref TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT '',
            summary TEXT NOT NULL DEFAULT '',
            content_hash TEXT NOT NULL,
            chunk_count INTEGER NOT NULL DEFAULT 0,
            added_by TEXT NOT NULL DEFAULT 'system',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS kb_chunks (
            chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_id TEXT NOT NULL,
            section_heading TEXT NOT NULL DEFAULT '',
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            char_len INTEGER NOT NULL,
            FOREIGN KEY(doc_id) REFERENCES kb_documents(doc_id) ON DELETE CASCADE
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS kb_chunks_fts USING fts5(
            doc_id UNINDEXED,
            chunk_id UNINDEXED,
            title,
            category,
            code_ref,
            section_heading,
            content,
            tokenize='porter unicode61'
        );

        CREATE TABLE IF NOT EXISTS kb_requests (
            req_id TEXT PRIMARY KEY,
            topic TEXT NOT NULL,
            code_or_doc TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'User Reference',
            reason TEXT NOT NULL,
            user_query TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            resolved_doc_id TEXT,
            resolved_at TEXT
        );
        """
    )


def chunk_markdown(text: str, max_chars: int = 950, overlap: int = 120) -> list[tuple[str, str]]:
    """Split Markdown or plain text into heading-aware semantic chunks."""
    norm = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not norm:
        return []

    lines = norm.split("\n")
    sections: list[tuple[str, str]] = []
    h1, h2, h3 = "", "", ""
    buf: list[str] = []

    def _current_heading() -> str:
        parts = [p for p in (h1, h2, h3) if p]
        return " > ".join(parts) if parts else "Overview"

    for ln in lines:
        m = re.match(r"^(#{1,3})\s+(.+?)\s*$", ln)
        if m:
            if buf:
                body = "\n".join(buf).strip()
                if body:
                    sections.append((_current_heading(), body))
                buf = []
            lvl = len(m.group(1))
            hd = m.group(2).strip()
            if lvl == 1:
                h1, h2, h3 = hd, "", ""
            elif lvl == 2:
                h2, h3 = hd, ""
            else:
                h3 = hd
        else:
            buf.append(ln)

    if buf:
        body = "\n".join(buf).strip()
        if body:
            sections.append((_current_heading(), body))

    if not sections:
        sections = [("Overview", norm)]

    out_chunks: list[tuple[str, str]] = []
    for heading, sec_text in sections:
        paras = [p.strip() for p in re.split(r"\n\s*\n", sec_text) if p.strip()]
        acc = ""
        for p in paras:
            if len(p) > max_chars:
                if acc:
                    out_chunks.append((heading, acc.strip()))
                    acc = ""
                step = max(200, max_chars - overlap)
                for start in range(0, len(p), step):
                    piece = p[start : start + max_chars].strip()
                    if piece:
                        out_chunks.append((heading, piece))
                continue
            cand = f"{acc}\n\n{p}".strip() if acc else p
            if len(cand) <= max_chars:
                acc = cand
            else:
                if acc:
                    out_chunks.append((heading, acc.strip()))
                tail = acc[-overlap:].strip() if acc and overlap > 0 else ""
                acc = f"{tail}\n\n{p}".strip() if tail and len(tail) + len(p) + 2 <= max_chars else p
        if acc.strip():
            out_chunks.append((heading, acc.strip()))

    return out_chunks


def _build_fts_query(raw: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9_]+", (raw or "").lower())
    filtered: list[str] = []
    seen: set[str] = set()
    for t in tokens:
        if len(t) < 2 or t in _STOP_WORDS:
            continue
        if t not in seen:
            seen.add(t)
            filtered.append(f'"{t}"')
    if not filtered and tokens:
        filtered = [f'"{t}"' for t in dict.fromkeys(tokens) if t]
    return " OR ".join(filtered[:16])


def _upsert_document_conn(
    conn: sqlite3.Connection,
    doc_id: str,
    title: str,
    category: str,
    source_type: str,
    source_path: str,
    text: str,
    code_ref: str = "",
    tags: str = "",
    added_by: str = "system",
    force: bool = False,
) -> bool:
    chash = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
    existing = conn.execute(
        "SELECT content_hash, chunk_count FROM kb_documents WHERE doc_id = ?",
        (doc_id,),
    ).fetchone()
    if existing and not force and existing["content_hash"] == chash and int(existing["chunk_count"] or 0) > 0:
        return False

    chunks = chunk_markdown(text)
    if not chunks:
        return False

    now = _utc_now()
    created_at = now
    if existing:
        row_c = conn.execute("SELECT created_at FROM kb_documents WHERE doc_id = ?", (doc_id,)).fetchone()
        if row_c:
            created_at = row_c["created_at"]
        conn.execute("DELETE FROM kb_chunks_fts WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM kb_chunks WHERE doc_id = ?", (doc_id,))

    first_para = re.sub(r"\s+", " ", chunks[0][1]).strip()
    summary = (first_para[:220] + "...") if len(first_para) > 220 else first_para

    conn.execute(
        """
        INSERT INTO kb_documents (
            doc_id, title, category, source_type, source_path, code_ref, tags, summary,
            content_hash, chunk_count, added_by, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(doc_id) DO UPDATE SET
            title = excluded.title,
            category = excluded.category,
            source_type = excluded.source_type,
            source_path = excluded.source_path,
            code_ref = excluded.code_ref,
            tags = excluded.tags,
            summary = excluded.summary,
            content_hash = excluded.content_hash,
            chunk_count = excluded.chunk_count,
            added_by = excluded.added_by,
            updated_at = excluded.updated_at
        """,
        (
            doc_id,
            title.strip() or doc_id,
            category.strip() or "General",
            source_type,
            source_path,
            code_ref.strip(),
            tags.strip(),
            summary,
            chash,
            len(chunks),
            added_by,
            created_at,
            now,
        ),
    )

    for idx, (heading, content) in enumerate(chunks):
        cur = conn.execute(
            """
            INSERT INTO kb_chunks (doc_id, section_heading, chunk_index, content, char_len)
            VALUES (?, ?, ?, ?, ?)
            """,
            (doc_id, heading, idx, content, len(content)),
        )
        cid = cur.lastrowid
        conn.execute(
            """
            INSERT INTO kb_chunks_fts (doc_id, chunk_id, title, category, code_ref, section_heading, content)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (doc_id, cid, title, category, code_ref, heading, content),
        )
    return True


def _extract_md_title_and_code(text: str, fallback: str) -> tuple[str, str]:
    title = fallback
    code_ref = ""
    for ln in text.splitlines()[:15]:
        m_h = re.match(r"^#\s+(.+?)\s*$", ln)
        if m_h and title == fallback:
            title = m_h.group(1).strip()
        m_c = re.match(r"^\*\*Code References?:\*\*\s*(.+?)\s*$", ln, re.I)
        if m_c and not code_ref:
            code_ref = m_c.group(1).strip()
    return title, code_ref


def _format_run_summary_markdown(run_file: Path) -> tuple[str, str, str]:
    data = json.loads(run_file.read_text(encoding="utf-8"))
    rid = data.get("run_id", run_file.parent.name)
    fs = data.get("final_spec", {})
    sm = data.get("final_summary", {})
    bt = str(fs.get("bridge_type", "")).upper()
    pname = str(fs.get("project_name", rid))
    title = f"Verified Benchmark Run: {pname} ({rid})"
    code_ref = f"{bt} | Zone {fs.get('zone', '')} | IRC:6 / IRC:112 / IRC:22"
    lines = [
        f"# {title}",
        f"**Run ID:** `{rid}` | **Type:** `{bt}` | **Spans:** {fs.get('spans')} | **Effective Span:** {fs.get('L_eff_m')} m",
        f"**Deck Width:** {fs.get('deck_width_m')} m (CW {fs.get('cw_width_m')} m) | **Overall Depth:** {fs.get('D_total_m')} m",
        f"**Materials:** Girder M{int(fs.get('fckG', 0))} / Deck M{int(fs.get('fckD', 0))} | **Soil:** {fs.get('soil_key')} (SBC {fs.get('sbc_kpa')} kPa)",
        "",
        "## Live MIDAS Civil NX Verification Summary",
        f"- **All IRC Checks Pass:** {sm.get('all_pass')} | **Worst D/C:** {sm.get('worst_dc')}",
        f"- **CS/DL Equilibrium Diff:** {sm.get('equilibrium_diff_pct')}% ({sm.get('equilibrium_sum_Fz_kN')} kN)",
        f"- **Max ULS Moment My:** {(sm.get('max_uls_My_kNm') or {}).get('value')} kNm | **Max ULS Shear Fz:** {(sm.get('max_uls_Fz_kN') or {}).get('value')} kN",
        f"- **Live Deflection:** {sm.get('max_ll_deflection_mm')} / {sm.get('deflection_limit_mm')} mm | **Mode 1:** {sm.get('mode1_freq_hz')} Hz ({sm.get('mode1_period_s')} s)",
        "",
        "## IRC Check Breakdown",
    ]
    for c in sm.get("checks", []):
        lines.append(f"- **{c.get('group')} — {c.get('label')}:** {c.get('demand')} vs {c.get('limit')} (D/C {c.get('dc')}) -> {c.get('status')}")
    if data.get("ai_commentary"):
        lines.extend(["", "## Engineering Commentary", str(data["ai_commentary"])])
    return title, code_ref, "\n".join(lines)


def ensure_seeded(force_reindex: bool = False) -> dict[str, Any]:
    """Ensure SQLite FTS5 index is initialized and up-to-date with seed corpus, docs, runs, and user_docs."""
    with KB_LOCK:
        conn = _get_conn()
        try:
            _init_schema(conn)
            updated = 0

            # 1. Seed Corpus (recursive: includes permanent core playbook & bridge_types/ guides)
            if SEED_DIR.exists():
                for p in sorted(SEED_DIR.rglob("*.md")):
                    txt = p.read_text(encoding="utf-8", errors="replace")
                    title, code_ref = _extract_md_title_and_code(txt, p.stem.replace("_", " ").title())
                    if p.name == "00_permanent_expert_core_kb.md":
                        cat = "Permanent AI Master"
                        did = "seed_00_permanent_expert_core_kb"
                    elif p.name == "00_permanent_template_ai_core_kb.md":
                        cat = "Permanent AI Master"
                        did = "seed_00_permanent_template_ai_core_kb"
                    elif p.parent.name == "bridge_types":
                        cat = "Bridge Type Guide"
                        did = f"seed_bt_{p.stem}"
                    elif p.stem.startswith("midas_"):
                        cat = "MIDAS Manual"
                        did = f"seed_{p.stem}"
                    else:
                        cat = "IRC Code"
                        did = f"seed_{p.stem}"
                    tags = p.stem.replace("_", " ")
                    if _upsert_document_conn(conn, did, title, cat, "seed_markdown", str(p), txt, code_ref, tags, "system", force_reindex):
                        updated += 1

            # 2. Project Docs (skip internal developer/personal instruction logs)
            if DOCS_DIR.exists():
                for p in sorted(DOCS_DIR.glob("*.md")):
                    if p.stem.lower() in _EXCLUDED_DOC_STEMS:
                        continue
                    txt = p.read_text(encoding="utf-8", errors="replace")
                    title, code_ref = _extract_md_title_and_code(txt, p.stem.replace("_", " "))
                    did = f"doc_{p.stem.lower()}"
                    if _upsert_document_conn(conn, did, title, "Project Docs", "project_doc", str(p), txt, code_ref, p.stem, "system", force_reindex):
                        updated += 1

            # 3. Verified Run Benchmarks
            if RUNS_DIR.exists():
                for rdir in sorted(RUNS_DIR.glob("verify_run*")):
                    sfile = rdir / "run_summary.json"
                    if not sfile.exists():
                        continue
                    try:
                        title, code_ref, txt = _format_run_summary_markdown(sfile)
                        did = _slug_id("run", rdir.name)
                        if _upsert_document_conn(conn, did, title, "Verified Run", "verified_run", str(sfile), txt, code_ref, rdir.name, "system", force_reindex):
                            updated += 1
                    except Exception:
                        continue

            # 4. Prune orphaned system docs & excluded internal logs
            sys_rows = conn.execute("SELECT doc_id, source_path FROM kb_documents WHERE added_by = 'system'").fetchall()
            for row in sys_rows:
                sp = row["source_path"]
                if row["doc_id"] in _EXCLUDED_DOC_IDS or (sp and not Path(sp).exists()):
                    conn.execute("DELETE FROM kb_chunks_fts WHERE doc_id = ?", (row["doc_id"],))
                    conn.execute("DELETE FROM kb_documents WHERE doc_id = ?", (row["doc_id"],))

            # 5. Sync active User Super Instructions into top of KB if configured
            _sync_super_docs_in_conn(conn)

            conn.commit()
            stats = get_stats(conn=conn)
            stats["reindexed_docs"] = updated
            return stats
        finally:
            conn.close()


def search(
    query: str,
    top_k: int = 5,
    category: str | None = None,
    *,
    scope: str | None = None,
    bridge_type: str = "",
) -> list[dict[str, Any]]:
    """Query indexed FTS5 knowledge base safely with optional scope & bridge-type filtering."""
    fts_q = _build_fts_query(query)
    if not fts_q:
        return []
    ensure_seeded(False)
    req_limit = max(1, min(int(top_k), 25))
    fetch_limit = min(40, req_limit * 4) if scope else min(30, req_limit * 2)
    with KB_LOCK:
        conn = _get_conn()
        try:
            sql = """
                SELECT
                    f.doc_id,
                    f.chunk_id,
                    d.title,
                    d.category,
                    d.code_ref,
                    d.tags,
                    c.section_heading,
                    c.content,
                    snippet(kb_chunks_fts, 6, '<b>', '</b>', ' ... ', 24) AS snippet,
                    bm25(kb_chunks_fts, 0.0, 0.0, 2.5, 1.0, 3.0, 2.0, 1.0) AS raw_score
                FROM kb_chunks_fts AS f
                JOIN kb_chunks AS c ON c.chunk_id = f.chunk_id
                JOIN kb_documents AS d ON d.doc_id = f.doc_id
                WHERE kb_chunks_fts MATCH ?
            """
            params: list[Any] = [fts_q]
            if category and category.lower() != "all":
                sql += " AND LOWER(d.category) = LOWER(?)"
                params.append(category)
            else:
                # Never surface internal dev architecture markdowns unless explicitly filtering 'Project Docs'
                sql += " AND LOWER(d.category) != 'project docs'"
            sql += " ORDER BY raw_score ASC LIMIT ?"
            params.append(fetch_limit)

            rows = conn.execute(sql, params).fetchall()
            results: list[dict[str, Any]] = []
            for r in rows:
                d_row = dict(r)
                if scope and not _doc_matches_scope(d_row, scope, bridge_type=bridge_type):
                    continue
                pos_score = round(max(0.01, -float(r["raw_score"] or 0.0)), 4)
                results.append({
                    "chunk_id": int(r["chunk_id"]),
                    "doc_id": r["doc_id"],
                    "title": r["title"],
                    "category": r["category"],
                    "code_ref": r["code_ref"],
                    "section_heading": r["section_heading"],
                    "snippet": r["snippet"] or r["content"][:220],
                    "content": r["content"],
                    "score": pos_score,
                })
                if len(results) >= req_limit:
                    break
            return results
        finally:
            conn.close()


def _resolve_gap_request_conn(conn: sqlite3.Connection, request_id: str | None, doc_id: str) -> None:
    if not request_id:
        return
    conn.execute(
        """
        UPDATE kb_requests
        SET status = 'added', resolved_doc_id = ?, resolved_at = ?
        WHERE req_id = ?
        """,
        (doc_id, _utc_now(), request_id),
    )


def ingest_note(
    title: str,
    content: str,
    category: str = "Project Standard",
    code_ref: str = "",
    tags: str = "",
    added_by: str = "user",
    source_type: str = "note",
    source_path: str = "",
    request_id: str | None = None,
) -> dict[str, Any]:
    ensure_seeded(False)
    clean_text = (content or "").strip()
    if len(clean_text) < 5:
        raise ValueError("Knowledge note content is too short.")

    with KB_LOCK:
        USER_DOCS_DIR.mkdir(parents=True, exist_ok=True)
        did = f"{_slug_id('usr', title)}_{uuid.uuid4().hex[:6]}"
        md_path = Path(source_path) if source_path else (USER_DOCS_DIR / f"{did}.md")
        if not source_path:
            header = f"# {title.strip()}\n"
            if code_ref.strip():
                header += f"**Code Reference:** {code_ref.strip()}\n"
            header += "\n"
            md_path.write_text(header + clean_text + "\n", encoding="utf-8")
            store_text = header + clean_text
        else:
            store_text = clean_text

        conn = _get_conn()
        try:
            _init_schema(conn)
            _upsert_document_conn(
                conn,
                doc_id=did,
                title=title.strip(),
                category=category.strip() or "User Reference",
                source_type=source_type,
                source_path=str(md_path),
                text=store_text,
                code_ref=code_ref,
                tags=tags,
                added_by=added_by,
                force=True,
            )
            _resolve_gap_request_conn(conn, request_id, did)
            conn.commit()
            doc = get_document(did, conn=conn)
            return {"ok": True, "document": doc, "stats": get_stats(conn=conn)}
        finally:
            conn.close()


def extract_text_from_bytes(filename: str, raw: bytes) -> str:
    """Extract clean searchable Markdown/text from uploaded PDF, DOCX, XLSX, CSV, MD, or TXT bytes."""
    ext = Path(filename).suffix.lower()
    if ext in (".md", ".txt", ".csv", ".json", ".log"):
        txt = raw.decode("utf-8", errors="replace").strip()
        if not txt:
            raise ValueError(f"Uploaded file {filename} is empty.")
        return txt

    if ext == ".pdf":
        parts: list[str] = []
        try:
            try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
                import pymupdf as fitz
            except ImportError:
                import fitz

            with fitz.open(stream=raw, filetype="pdf") as doc:
                for i, page in enumerate(doc, 1):
                    pt = (page.get_text("text") or "").strip()
                    if pt:
                        parts.append(f"## Page {i}\n{pt}")
        except Exception:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw))
            for i, page in enumerate(reader.pages, 1):
                pt = (page.extract_text() or "").strip()
                if pt:
                    parts.append(f"## Page {i}\n{pt}")
        full = "\n\n".join(parts).strip()
        if len(full) < 15:
            raise ValueError(f"PDF '{filename}' has no selectable text layer (possibly scanned). Please paste key clauses as a Knowledge Note.")
        return full

    if ext == ".docx":
        import docx

        d = docx.Document(io.BytesIO(raw))
        out: list[str] = [p.text.strip() for p in d.paragraphs if p.text and p.text.strip()]
        for ti, tbl in enumerate(d.tables, 1):
            out.append(f"\n### Table {ti}")
            for r in tbl.rows:
                cells = [re.sub(r"\s+", " ", c.text).strip() for c in r.cells]
                if any(cells):
                    out.append("| " + " | ".join(cells) + " |")
        full = "\n".join(out).strip()
        if not full:
            raise ValueError(f"DOCX '{filename}' contained no readable text.")
        return full

    if ext in (".xlsx", ".xlsm"):
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
        out: list[str] = []
        try:
            for sname in wb.sheetnames:
                ws = wb[sname]
                out.append(f"## Sheet: {sname}")
                rcount = 0
                for row in ws.iter_rows(values_only=True):
                    vals = ["" if v is None else str(v).strip() for v in row]
                    if any(vals):
                        out.append("| " + " | ".join(vals) + " |")
                        rcount += 1
                    if rcount >= 400:
                        out.append("... (truncated at 400 rows)")
                        break
        finally:
            wb.close()
        full = "\n".join(out).strip()
        if not full:
            raise ValueError(f"Workbook '{filename}' had no non-empty cells.")
        return full

    raise ValueError(f"Unsupported file format '{ext}'. Supported: .pdf, .docx, .xlsx, .csv, .md, .txt")


def ingest_uploaded_file(
    filename: str,
    raw: bytes,
    title: str = "",
    category: str = "User Reference",
    code_ref: str = "",
    tags: str = "",
    request_id: str | None = None,
) -> dict[str, Any]:
    ensure_seeded(False)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).name).strip("._") or "document.txt"
    text = extract_text_from_bytes(safe_name, raw)

    with KB_LOCK:
        USER_DOCS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = uuid.uuid4().hex[:6]
        stored_path = USER_DOCS_DIR / f"{stamp}_{safe_name}"
        stored_path.write_bytes(raw)

        eff_title = title.strip() or Path(safe_name).stem.replace("_", " ")
        res = ingest_note(
            title=eff_title,
            content=text,
            category=category.strip() or "User Reference",
            code_ref=code_ref,
            tags=tags or safe_name,
            added_by="user",
            source_type="upload",
            source_path=str(stored_path),
            request_id=request_id or None,
        )
        # Auto-extract structured SOR rate items whenever user uploads any SOR / Rate Schedule to KB (K-102)
        hay_sor = f"{safe_name} {eff_title} {category} {code_ref} {tags}".lower()
        if any(k in hay_sor for k in ("sor", "rate", "hsr", "dsr", "jammu", "jk", "schedule", "boq")):
            try:
                from app import sor_rate_engine

                sor_imp = sor_rate_engine.import_sor_file_to_kb(
                    safe_name,
                    raw,
                    sor_name=eff_title,
                    state="Jammu & Kashmir" if any(x in hay_sor for x in ("jammu", "jk", "kashmir")) else "Custom / State SOR",
                    edition=code_ref or "Uploaded Official SOR",
                    source_doc_id=str((res.get("document") or {}).get("doc_id") or ""),
                )
                res["sor_import"] = sor_imp
            except Exception:
                pass
        return res


def list_documents(category: str | None = None, *, scope: str | None = None, bridge_type: str = "") -> list[dict[str, Any]]:
    ensure_seeded(False)
    with KB_LOCK:
        conn = _get_conn()
        try:
            sql = "SELECT * FROM kb_documents"
            params: list[Any] = []
            if category and category.lower() != "all":
                sql += " WHERE LOWER(category) = LOWER(?)"
                params.append(category)
            sql += (
                " ORDER BY CASE "
                "WHEN doc_id = 'super_00_main_ai' THEN -3 "
                "WHEN doc_id = 'super_00_template_ai' THEN -2 "
                "WHEN doc_id = 'super_00_report_ai' THEN -1 "
                "WHEN doc_id = 'seed_00_permanent_expert_core_kb' THEN 0 "
                "WHEN doc_id = 'seed_00_permanent_template_ai_core_kb' THEN 1 "
                "WHEN doc_id = 'seed_00_permanent_report_ai_core_kb' THEN 1 "
                "WHEN added_by = 'user' THEN 2 "
                "ELSE 3 END, updated_at DESC, title ASC"
            )
            rows = conn.execute(sql, params).fetchall()
            out_list: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                if scope and not _doc_matches_scope(d, scope, bridge_type=bridge_type):
                    continue
                d["source_path"] = sanitize_display_path(d.get("source_path") or "")
                out_list.append(d)
            return out_list
        finally:
            conn.close()


def get_document(doc_id: str, conn: sqlite3.Connection | None = None) -> dict[str, Any] | None:
    own = conn is None
    if own:
        ensure_seeded(False)
        conn = _get_conn()
    try:
        doc = conn.execute("SELECT * FROM kb_documents WHERE doc_id = ?", (doc_id,)).fetchone()
        if not doc:
            return None
        chunks = conn.execute(
            "SELECT chunk_id, section_heading, chunk_index, content, char_len FROM kb_chunks WHERE doc_id = ? ORDER BY chunk_index ASC",
            (doc_id,),
        ).fetchall()
        out = dict(doc)
        out["source_path"] = sanitize_display_path(out.get("source_path") or "")
        out["chunks"] = [dict(c) for c in chunks]
        return out
    finally:
        if own and conn:
            conn.close()


def delete_document(doc_id: str) -> dict[str, Any]:
    ensure_seeded(False)
    with KB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute("SELECT doc_id, added_by, source_path, source_type FROM kb_documents WHERE doc_id = ?", (doc_id,)).fetchone()
            if not row:
                raise FileNotFoundError(f"Knowledge document not found: {doc_id}")
            if row["added_by"] != "user":
                raise ValueError("Built-in system knowledge documents cannot be deleted.")
            conn.execute("DELETE FROM kb_chunks_fts WHERE doc_id = ?", (doc_id,))
            conn.execute("DELETE FROM kb_documents WHERE doc_id = ?", (doc_id,))
            conn.execute("UPDATE kb_requests SET resolved_doc_id = NULL WHERE resolved_doc_id = ?", (doc_id,))
            conn.commit()
            sp = Path(row["source_path"])
            if row["source_type"] in ("note", "upload") and USER_DOCS_DIR.resolve() in sp.resolve().parents and sp.exists():
                try:
                    sp.unlink()
                except Exception:
                    pass
            return {"ok": True, "deleted": doc_id, "stats": get_stats(conn=conn)}
        finally:
            conn.close()


def get_stats(conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    own = conn is None
    if own:
        ensure_seeded(False)
        conn = _get_conn()
    try:
        doc_count = int(conn.execute("SELECT COUNT(*) FROM kb_documents").fetchone()[0])
        chunk_count = int(conn.execute("SELECT COUNT(*) FROM kb_chunks").fetchone()[0])
        pending_requests = int(conn.execute("SELECT COUNT(*) FROM kb_requests WHERE status = 'pending'").fetchone()[0])
        cat_rows = conn.execute("SELECT category, COUNT(*) AS cnt FROM kb_documents GROUP BY category ORDER BY cnt DESC").fetchall()
        return {
            "doc_count": doc_count,
            "chunk_count": chunk_count,
            "pending_requests": pending_requests,
            "categories": {r["category"]: int(r["cnt"]) for r in cat_rows},
        }
    finally:
        if own and conn:
            conn.close()


def list_requests(status: str | None = None) -> list[dict[str, Any]]:
    ensure_seeded(False)
    with KB_LOCK:
        conn = _get_conn()
        try:
            sql = "SELECT * FROM kb_requests"
            params: list[Any] = []
            if status and status.lower() != "all":
                sql += " WHERE LOWER(status) = LOWER(?)"
                params.append(status)
            sql += " ORDER BY created_at DESC"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]
        finally:
            conn.close()


def update_request_status(req_id: str, status: str, resolved_doc_id: str | None = None) -> dict[str, Any]:
    ensure_seeded(False)
    with KB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute("SELECT * FROM kb_requests WHERE req_id = ?", (req_id,)).fetchone()
            if not row:
                raise FileNotFoundError(f"KB request not found: {req_id}")
            conn.execute(
                "UPDATE kb_requests SET status = ?, resolved_doc_id = COALESCE(?, resolved_doc_id), resolved_at = ? WHERE req_id = ?",
                (status, resolved_doc_id, _utc_now(), req_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM kb_requests WHERE req_id = ?", (req_id,)).fetchone()
            return {"ok": True, "request": dict(updated)}
        finally:
            conn.close()


def _create_or_get_pending_request(
    topic: str,
    code_or_doc: str,
    category: str,
    reason: str,
    user_query: str,
) -> dict[str, Any]:
    with KB_LOCK:
        conn = _get_conn()
        try:
            _init_schema(conn)
            existing = conn.execute(
                "SELECT * FROM kb_requests WHERE LOWER(code_or_doc) = LOWER(?) AND status = 'pending'",
                (code_or_doc,),
            ).fetchone()
            if existing:
                return dict(existing)
            req_id = f"req_{uuid.uuid4().hex[:8]}"
            now = _utc_now()
            conn.execute(
                """
                INSERT INTO kb_requests (req_id, topic, code_or_doc, category, reason, user_query, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (req_id, topic, code_or_doc, category, reason, user_query[:400], now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM kb_requests WHERE req_id = ?", (req_id,)).fetchone()
            return dict(row)
        finally:
            conn.close()


def _is_code_already_indexed(code_or_doc: str) -> bool:
    """Return True if any indexed technical KB document already references this code/document.

    Meta/instruction docs (pinned permanent prompt instructions & super instructions) are
    excluded so listing IRC codes in system prompt headers never masks genuine KB gaps.
    """
    norm_key = re.sub(r"[^a-z0-9]+", "", code_or_doc.lower())
    if len(norm_key) < 4:
        return False

    def _is_meta_doc(d: dict[str, Any]) -> bool:
        did = str(d.get("doc_id") or "").lower()
        ttl = str(d.get("title") or "").strip().lower()
        return (
            did.startswith("seed_00_permanent_")
            or did.startswith("super_00_")
            or ttl.startswith("00 — permanent")
            or ttl.startswith("000 — super")
        )

    docs = [d for d in list_documents() if not _is_meta_doc(d)]
    for d in docs:
        hay = f"{d.get('title', '')} {d.get('code_ref', '')} {d.get('tags', '')}"
        norm_hay = re.sub(r"[^a-z0-9]+", "", hay.lower())
        if norm_key in norm_hay:
            return True
    # Special check for multi-token labels like 'IRC:SP:73 / SP:84 / SP:87'
    sp_nums = re.findall(r"ircsp\d+", norm_key)
    if sp_nums:
        for d in docs:
            norm_hay = re.sub(r"[^a-z0-9]+", "", f"{d.get('title', '')} {d.get('code_ref', '')} {d.get('tags', '')}".lower())
            if any(tok in norm_hay for tok in sp_nums):
                return True
    return False


def detect_and_record_gap(query: str, hits: list[dict[str, Any]], is_ui_action: bool = False) -> dict[str, Any] | None:
    """Detect missing specialized codes or project-specific documents and raise a pending KB request."""
    ensure_seeded(False)
    q = (query or "").strip()
    if not q:
        return None

    for pat, code_or_doc, topic, category, reason in _EXTERNAL_GAP_CATALOG:
        if pat.search(q):
            if _is_code_already_indexed(code_or_doc):
                return None
            return _create_or_get_pending_request(topic, code_or_doc, category, reason, q)

    if is_ui_action:
        return None

    # Substantive technical question with zero / very weak KB matches
    toks = [t for t in re.findall(r"[A-Za-z0-9_]+", q.lower()) if len(t) >= 3 and t not in _STOP_WORDS]
    greetings = {"hi", "hello", "hey", "thanks", "thank", "ok", "okay", "namaste", "help", "guide"}
    if len(toks) < 2 or all(t in greetings for t in toks):
        return None

    top_score = float(hits[0]["score"]) if hits else 0.0
    if not hits or top_score < 0.15:
        code_lbl = "Custom Project / Code Reference"
        return _create_or_get_pending_request(
            topic=f"Reference for: {' '.join(toks[:5])}",
            code_or_doc=code_lbl,
            category="User Reference",
            reason=f"No matching indexed knowledge was found for '{q[:120]}'. Upload the relevant code/report PDF or paste key notes so I can answer with verified references.",
            user_query=q,
        )

    return None


_CORE_KB_CACHE: dict[str, Any] = {"mtime": -1.0, "text": ""}
_TPL_CORE_KB_CACHE: dict[str, Any] = {"mtime": -1.0, "text": ""}
_REP_CORE_KB_CACHE: dict[str, Any] = {"mtime": -1.0, "text": ""}
_SUPER_INSTR_CACHE: dict[str, Any] = {"mtime": -1.0, "data": {"main_ai": "", "template_ai": "", "report_ai": "", "updated_at": ""}}


def _doc_matches_scope(d: dict[str, Any], scope: str | None, bridge_type: str = "") -> bool:
    """Filter KB documents economically by AI scope ('report_ai', 'main_ai', 'template_ai', or None)."""
    if not scope:
        return True
    sc = scope.strip().lower()
    did = str(d.get("doc_id") or "").lower()
    cat = str(d.get("category") or "").strip()
    cat_l = cat.lower()
    tags_l = str(d.get("tags") or "").lower()
    title_l = str(d.get("title") or "").lower()
    cref_u = f"{d.get('code_ref', '')} {d.get('title', '')}".upper()
    bt = (bridge_type or "").strip().lower()

    is_internal_dev_or_api_doc = (
        did.startswith(("seed_rebar_studio_", "seed_nx_pack_kb_02", "seed_nx_pack_kb_03", "seed_nx_pack_kb_04", "seed_midas_cim_"))
        or "implementation blueprint" in title_l
        or "complete research" in title_l
        or "rest api" in title_l
        or "error atlas" in title_l
    )

    if sc == "report_ai":
        if did in ("super_00_report_ai", "seed_00_permanent_report_ai_core_kb"):
            return True
        if did.startswith(("super_00_", "seed_00_permanent_")):
            return False
        # Exclude internal dev research logs, MIDAS JSON API manuals, and raw run dumps from Report AI KB!
        if cat_l in ("project docs", "midas manual", "verified run") or is_internal_dev_or_api_doc:
            return False
        if "fob" in did and bt not in ("fob", "truss"):
            return False
        if "report_ai" in tags_l or cat_l in ("report reference", "schedule of rates (sor)", "project rates", "project standard", "project data"):
            return True
        if cat_l == "user reference" and "template_ai" not in tags_l:
            return True
        if cat_l == "bridge type guide":
            if not bt:
                return True
            stem = _BRIDGE_GUIDE_FILES.get(bt, "")
            return bool(stem and did == f"seed_bt_{stem}")
        if cat_l in ("irc code", "is standard"):
            is_conc = bt in ("psci", "tbeam", "box", "slab", "boxb")
            if is_conc and any(x in cref_u for x in ("IRC:22", "IRC:24", "IS:800")):
                return False
            return True
        return False

    if sc == "main_ai":
        if did.startswith(("super_00_", "seed_00_permanent_")):
            return did in ("super_00_main_ai", "seed_00_permanent_ai_core_kb")
        if cat_l == "project docs" or did.startswith("seed_rebar_studio_") or "complete research" in title_l:
            return False
        if bt:
            if cat_l == "bridge type guide":
                stem = _BRIDGE_GUIDE_FILES.get(bt, "")
                return bool(stem and did == f"seed_bt_{stem}")
            if cat_l in ("irc code", "is standard") and bt in ("psci", "tbeam", "box", "slab", "boxb"):
                if any(x in cref_u for x in ("IRC:22", "IRC:24", "IS:800")):
                    return False
        return True

    return True


def _read_super_file_raw() -> dict[str, str]:
    if not SUPER_INSTR_PATH.is_file():
        return {"main_ai": "", "template_ai": "", "report_ai": "", "updated_at": ""}
    try:
        mt = SUPER_INSTR_PATH.stat().st_mtime
        if abs(_SUPER_INSTR_CACHE["mtime"] - mt) < 1e-6:
            return dict(_SUPER_INSTR_CACHE["data"])
        loaded = json.loads(SUPER_INSTR_PATH.read_text(encoding="utf-8", errors="replace"))
        data = {
            "main_ai": str(loaded.get("main_ai") or ""),
            "template_ai": str(loaded.get("template_ai") or ""),
            "report_ai": str(loaded.get("report_ai") or ""),
            "updated_at": str(loaded.get("updated_at") or ""),
        }
        _SUPER_INSTR_CACHE["mtime"] = mt
        _SUPER_INSTR_CACHE["data"] = data
        return dict(data)
    except Exception:
        return {"main_ai": "", "template_ai": "", "report_ai": "", "updated_at": ""}


def _sync_super_docs_in_conn(conn: sqlite3.Connection) -> None:
    data = _read_super_file_raw()
    specs = [
        ("main_ai", "super_00_main_ai", "000 — Super Instruction: Main Bridge AI (Supreme Override)"),
        ("template_ai", "super_00_template_ai", "000 — Super Instruction: Rebar Template AI (Supreme Override)"),
        ("report_ai", "super_00_report_ai", "000 — Super Instruction: Report & Estimate AI (Supreme Override)"),
    ]
    for key, did, title in specs:
        txt = (data.get(key) or "").strip()
        if txt:
            _upsert_document_conn(
                conn,
                doc_id=did,
                title=title,
                category="Super Instruction",
                source_type="super_instruction",
                source_path=str(SUPER_INSTR_PATH),
                text=txt,
                code_ref="USER SUPREME OVERRIDE",
                tags=f"super instruction {key}",
                added_by="system_super",
                force=False,
            )
        else:
            conn.execute("DELETE FROM kb_chunks_fts WHERE doc_id = ?", (did,))
            conn.execute("DELETE FROM kb_documents WHERE doc_id = ?", (did,))


def get_super_instructions() -> dict[str, Any]:
    """Return full unlimited-length Super Instructions for Main AI, Template AI, and Report & Estimate AI."""
    data = _read_super_file_raw()
    m_txt = data.get("main_ai") or ""
    t_txt = data.get("template_ai") or ""
    r_txt = data.get("report_ai") or ""
    return {
        "ok": True,
        "main_ai": m_txt,
        "template_ai": t_txt,
        "report_ai": r_txt,
        "main_ai_chars": len(m_txt),
        "template_ai_chars": len(t_txt),
        "report_ai_chars": len(r_txt),
        "updated_at": data.get("updated_at") or "",
    }


def get_super_instruction(scope: str) -> str:
    data = _read_super_file_raw()
    if scope in ("main_ai", "template_ai", "report_ai"):
        return str(data.get(scope) or "")
    return str(data.get("main_ai") or "")


def save_super_instruction(scope: str, content: str) -> dict[str, Any]:
    """Persist unlimited-length User Super Instruction for `main_ai`, `template_ai`, or `report_ai` atomically."""
    if scope not in ("main_ai", "template_ai", "report_ai"):
        raise ValueError(f"Invalid scope '{scope}'; expected 'main_ai', 'template_ai', or 'report_ai'.")
    with KB_LOCK:
        KB_DIR.mkdir(parents=True, exist_ok=True)
        cur = _read_super_file_raw()
        cur[scope] = str(content or "").replace("\r\n", "\n")
        cur["updated_at"] = _utc_now()
        tmp_path = SUPER_INSTR_PATH.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_path.replace(SUPER_INSTR_PATH)
        _SUPER_INSTR_CACHE["mtime"] = SUPER_INSTR_PATH.stat().st_mtime
        _SUPER_INSTR_CACHE["data"] = dict(cur)

        conn = _get_conn()
        try:
            _init_schema(conn)
            _sync_super_docs_in_conn(conn)
            conn.commit()
        finally:
            conn.close()
    return get_super_instructions()


def format_super_instruction_block(scope: str, override_text: str | None = None) -> str:
    """Build the top-of-system-prompt Supreme Override block (empty string when unset)."""
    raw = override_text if override_text is not None else get_super_instruction(scope)
    clean = str(raw or "").strip()
    if not clean:
        return ""
    return (
        "# 000 — USER SUPER INSTRUCTION (HIGHEST SUPREME AUTHORITY — OVERRIDES ALL OTHER INSTRUCTIONS)\n"
        "CRITICAL MANDATE: The user has set the following custom **Super Instruction**.\n"
        "This Super Instruction holds **ABSOLUTE HIGHEST PRIORITY** over every default rule, preference, tone, "
        "material grade, section sizing rule, or playbook guideline anywhere below. Whenever any instruction below "
        "conflicts with this Super Instruction, you MUST strictly obey this Super Instruction without exception:\n\n"
        f"<USER_SUPER_INSTRUCTION>\n{clean}\n</USER_SUPER_INSTRUCTION>\n\n---\n\n"
    )

_BRIDGE_GUIDE_FILES: dict[str, str] = {
    "slab": "bt_slab_rcc_solid_slab",
    "tbeam": "bt_tbeam_rcc_tbeam",
    "psci": "bt_psci_psc_igirder",
    "box": "bt_box_psc_box_girder",
    "splate": "bt_splate_steel_plate_girder",
    "sbox": "bt_sbox_steel_box_girder",
    "truss": "bt_truss_steel_truss",
    "boxb": "bt_boxb_rcc_box_culvert",
    "arch": "bt_arch_bowstring_tied_arch",
    "extra": "bt_extra_extradosed",
    "cs": "bt_cs_cable_stayed",
    "susp": "bt_susp_suspension",
}


def get_permanent_core_kb_text() -> str:
    """Return byte-identical Permanent Expert Core KB text cached by file mtime for LLM KV prefix caching."""
    core_path = SEED_DIR / "00_permanent_expert_core_kb.md"
    if not core_path.is_file():
        return ""
    try:
        mt = core_path.stat().st_mtime
        if _CORE_KB_CACHE["text"] and abs(_CORE_KB_CACHE["mtime"] - mt) < 1e-6:
            return str(_CORE_KB_CACHE["text"])
        txt = core_path.read_text(encoding="utf-8", errors="replace").strip()
        _CORE_KB_CACHE["mtime"] = mt
        _CORE_KB_CACHE["text"] = txt
        return txt
    except Exception:
        return ""


def get_permanent_template_ai_kb_text() -> str:
    """Return byte-identical Permanent Rebar Template AI Master Instructions cached by mtime for KV prefix caching."""
    core_path = SEED_DIR / "00_permanent_template_ai_core_kb.md"
    if not core_path.is_file():
        return ""
    try:
        mt = core_path.stat().st_mtime
        if _TPL_CORE_KB_CACHE["text"] and abs(_TPL_CORE_KB_CACHE["mtime"] - mt) < 1e-6:
            return str(_TPL_CORE_KB_CACHE["text"])
        txt = core_path.read_text(encoding="utf-8", errors="replace").strip()
        _TPL_CORE_KB_CACHE["mtime"] = mt
        _TPL_CORE_KB_CACHE["text"] = txt
        return txt
    except Exception:
        return ""


def get_permanent_report_ai_kb_text() -> str:
    """Return byte-identical Permanent Final Design Report AI Blueprint cached by mtime for KV prefix caching."""
    core_path = SEED_DIR / "00_permanent_report_ai_core_kb.md"
    if not core_path.is_file():
        return ""
    try:
        mt = core_path.stat().st_mtime
        if _REP_CORE_KB_CACHE["text"] and abs(_REP_CORE_KB_CACHE["mtime"] - mt) < 1e-6:
            return str(_REP_CORE_KB_CACHE["text"])
        txt = core_path.read_text(encoding="utf-8", errors="replace").strip()
        _REP_CORE_KB_CACHE["mtime"] = mt
        _REP_CORE_KB_CACHE["text"] = txt
        return txt
    except Exception:
        return ""


def read_document_section(doc_id: str, section_query: str = "", max_chars: int = 3800) -> dict[str, Any] | None:
    """Read full or section-filtered chunks of an indexed KB document on demand."""
    doc = get_document(doc_id)
    if not doc:
        return None
    chunks = doc.get("chunks") or []
    sq = (section_query or "").strip().lower()
    if sq:
        q_toks = [t for t in re.findall(r"[a-z0-9_]+", sq) if len(t) >= 2]
        scored = []
        for ch in chunks:
            hay = f"{ch.get('section_heading', '')} {ch.get('content', '')}".lower()
            hits_cnt = sum(1 for t in q_toks if t in hay)
            if hits_cnt > 0:
                scored.append((hits_cnt, ch))
        if scored:
            scored.sort(key=lambda x: (-x[0], int(x[1].get("chunk_index", 0))))
            chunks = [x[1] for x in scored[:4]]
    body = "\n\n".join(f"## {c.get('section_heading', '')}\n{c.get('content', '')}" for c in chunks).strip()
    return {
        "doc_id": doc["doc_id"],
        "title": doc.get("title", doc_id),
        "category": doc.get("category", "IRC Code"),
        "code_ref": doc.get("code_ref", ""),
        "content": body[:max_chars],
    }


def get_bridge_type_guide(bridge_type: str) -> dict[str, Any] | None:
    """Load the full indexed on-demand bridge-type guide for any of the 12 SETU bridge types."""
    bt = (bridge_type or "").strip().lower()
    stem = _BRIDGE_GUIDE_FILES.get(bt)
    if not stem:
        return None
    ensure_seeded(False)
    doc_id = f"seed_bt_{stem}"
    doc = get_document(doc_id)
    if doc and doc.get("chunks"):
        content = "\n\n".join(
            f"### {c.get('section_heading', '')}\n{c.get('content', '')}" for c in doc["chunks"]
        ).strip()
        return {
            "doc_id": doc_id,
            "bridge_type": bt,
            "title": doc.get("title", stem),
            "code_ref": doc.get("code_ref", ""),
            "category": doc.get("category", "Bridge Type Guide"),
            "content": content,
        }
    fpath = SEED_DIR / "bridge_types" / f"{stem}.md"
    if fpath.is_file():
        txt = fpath.read_text(encoding="utf-8", errors="replace").strip()
        title, code_ref = _extract_md_title_and_code(txt, stem)
        return {
            "doc_id": doc_id,
            "bridge_type": bt,
            "title": title,
            "code_ref": code_ref,
            "category": "Bridge Type Guide",
            "content": txt,
        }
    return None
