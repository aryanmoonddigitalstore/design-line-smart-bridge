"""Universal File Staging, Deep Excel Extractor, Bridge Input Builder & Any-Document Studio (v6.30.0, K-101).

Core capabilities:
  1. Zero-Auto-Run File Staging (`stage_uploaded_file`):
     Accepts any engineering file (.xlsx, .xlsm, .csv, .tsv, .docx, .pdf, .dxf, .json, .mct, .txt, .md, images),
     saves it safely in `AI_UPLOADS_DIR`, and performs fast deterministic inspection WITHOUT calling any AI/LLM.
  2. Deep Excel & Tabular Data Extractor (`extract_excel_data`):
     Proper multi-sheet openpyxl reader resolving merged cells, preserving BOTH evaluated values AND formulas,
     detecting structured engineering tables (Project Basic, River Survey, Hydraulics, Borehole Log, BOQ/SOR),
     computing column statistics, and supporting full-workbook search.
  3. Universal Multi-Format Inspector & Bridge Input Extractor (`inspect_uploaded_file`, `extract_bridge_inputs_from_files`):
     Extracts structured parameters from Excel, CSV/TSV, Word (.docx paragraphs + tables), PDF (PyMuPDF text +
     optional Vision OCR on scanned pages), AutoCAD DXF (TEXT/MTEXT/DIMENSION/layers/extents), MIDAS .mct,
     JSON, plain text, and images — merging multi-file inputs with clear source provenance.
  4. Downloadable Bridge Input File Generator (`generate_bridge_input_file`):
     Generates clean, standardized, re-uploadable Bridge Input files (.xlsx multi-sheet workbook compatible 1:1
     with `survey_intake.py`, .json Smart Bridge project, .csv, or .docx Input Data Sheet).
  5. Universal Any-Document Creator (`create_any_document`):
     Generates submission-ready .docx, .pdf, .xlsx (with live formulas), .csv, .md, .txt, .json, .html, or .dxf
     documents branded cleanly for Design Line Consultancy Services Pvt Ltd and downloadable directly from the AI Panel.
"""

from __future__ import annotations

import base64
import csv
import datetime as _dt
import io
import json
import math
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app import llm_provider, survey_intake
from app.app_paths import AI_DOCS_DIR, AI_UPLOADS_DIR, ensure_runtime_dirs
from app.branding import branding_for

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,48}$")
_SAFE_FILE_RE = re.compile(r"[^A-Za-z0-9_.\-]+")
_MAX_UPLOAD_BYTES = 35 * 1024 * 1024

_NAVY_FILL = PatternFill("solid", fgColor="1E3A5F")
_SUB_FILL = PatternFill("solid", fgColor="E2E8F0")
_ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
_ACCENT_FILL = PatternFill("solid", fgColor="FEF3C7")
_SUM_FILL = PatternFill("solid", fgColor="ECFDF5")
_HDR_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
_TITLE_FONT = Font(name="Calibri", size=13, bold=True, color="0F172A")
_SUB_FONT = Font(name="Calibri", size=10, bold=True, color="1E293B")
_BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
_BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
_THIN_SIDE = Side(border_style="thin", color="CBD5E1")
_CELL_BORDER = Border(left=_THIN_SIDE, right=_THIN_SIDE, top=_THIN_SIDE, bottom=_THIN_SIDE)

_ALLOWED_DOC_FORMATS = ("docx", "pdf", "xlsx", "csv", "md", "txt", "json", "html", "dxf")
_ALLOWED_INPUT_FORMATS = ("xlsx", "json", "csv", "docx")

_MIME_BY_EXT: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".dxf": "application/dxf",
}


def _sanitize_filename(name: str, default_stem: str = "document", ext: str = "") -> str:
    raw = Path(str(name or "").strip() or default_stem).name
    stem = Path(raw).stem or default_stem
    stem = _SAFE_FILE_RE.sub("_", stem).strip("._-")[:70] or default_stem
    use_ext = ext if ext else Path(raw).suffix.lower()
    if use_ext and not use_ext.startswith("."):
        use_ext = "." + use_ext
    return f"{stem}{use_ext}"


def _file_kind_from_ext(ext: str) -> str:
    e = (ext or "").lower()
    if e in (".xlsx", ".xlsm", ".xls"):
        return "excel"
    if e in (".csv", ".tsv"):
        return "csv"
    if e == ".docx":
        return "word"
    if e == ".pdf":
        return "pdf"
    if e == ".dxf":
        return "dxf"
    if e in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        return "image"
    if e == ".json":
        return "json"
    if e == ".mct":
        return "midas_mct"
    return "text"


def _to_float(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if (math.isnan(v) or math.isinf(v)) else float(v)
    s = str(v).strip().replace(",", "")
    if not s:
        return None
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except Exception:
        return None


def _cell_display(v: Any) -> Any:
    if v is None:
        return ""
    if isinstance(v, (_dt.datetime, _dt.date)):
        return v.isoformat()[:19]
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return ""
        return round(v, 4) if abs(v - round(v)) > 1e-6 else int(round(v))
    if isinstance(v, (int, bool)):
        return v
    return str(v).strip()


def _detect_sheet_kind(sheet_name: str, headers: list[str], sample_rows: list[list[Any]]) -> str:
    sn = survey_intake._norm_key(sheet_name)
    hj = " ".join(survey_intake._norm_key(h) for h in headers)
    if "instruction" in sn or "readme" in sn or "guide" in sn:
        return "instructions"
    if any(k in sn for k in ("survey", "cross", "profile", "xsec", "lsec", "level")) or (
        "chainage" in hj and any(k in hj for k in ("gl", "bed", "rl", "ngl", "ground", "elev"))
    ):
        return "river_survey"
    if any(k in sn for k in ("bore", "soil", "geotech", "strata", "spt")) or (
        "spt" in hj or ("from" in hj and "to" in hj and any(k in hj for k in ("soil", "strata", "sbc", "phi")))
    ):
        return "borehole"
    if any(k in sn for k in ("hydraul", "hydro", "flood")):
        return "hydraulics"
    if any(k in sn for k in ("rate", "sor", "boq", "estimate", "cost", "abstract")) or (
        any(k in hj for k in ("qty", "quantity", "amount")) and any(k in hj for k in ("rate", "unit"))
    ):
        return "boq_rates"
    if any(k in sn for k in ("basic", "project", "input", "param", "summary")):
        return "project_basic"
    # Check if 2-column key-value block
    non_empty_cols = [sum(1 for c in r if str(c).strip()) for r in sample_rows[:12] if any(str(c).strip() for c in r)]
    if non_empty_cols and max(non_empty_cols) <= 3:
        text_join = " ".join(str(r[0]).lower() for r in sample_rows[:15] if r and str(r[0]).strip())
        if any(k in text_join for k in ("hfl", "discharge", "silt", "afflux", "velocity")):
            return "hydraulics"
        if any(k in text_join for k in ("span", "bridge", "lanes", "zone", "concrete", "frl", "skew", "sbc")):
            return "project_basic"
    return "general_table"


def _build_merged_map(ws: Any) -> dict[tuple[int, int], Any]:
    """Expand merged cells so every cell in a merged range returns its top-left master value."""
    merged_vals: dict[tuple[int, int], Any] = {}
    try:
        for rng in ws.merged_cells.ranges:
            top_val = ws.cell(rng.min_row, rng.min_col).value
            if top_val is None:
                continue
            for r in range(rng.min_row, rng.max_row + 1):
                for c in range(rng.min_col, rng.max_col + 1):
                    if (r, c) != (rng.min_row, rng.min_col):
                        merged_vals[(r, c)] = top_val
    except Exception:
        pass
    return merged_vals


def _read_excel_sheet_matrix(
    raw: bytes,
    sheet_name: str,
    *,
    max_rows_scan: int = 1200,
    max_cols_scan: int = 50,
    include_formulas: bool = True,
) -> dict[str, Any]:
    """Load one Excel worksheet resolving merged cells AND both evaluated values + raw formulas."""
    wb_val = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=False)
    wb_frm = openpyxl.load_workbook(io.BytesIO(raw), data_only=False, read_only=False) if include_formulas else None
    try:
        if sheet_name not in wb_val.sheetnames:
            raise ValueError(f"Sheet '{sheet_name}' not found. Available sheets: {wb_val.sheetnames}")
        ws_v = wb_val[sheet_name]
        ws_f = wb_frm[sheet_name] if wb_frm is not None and sheet_name in wb_frm.sheetnames else None

        n_rows = min(ws_v.max_row or 0, max_rows_scan)
        n_cols = min(ws_v.max_column or 0, max_cols_scan)
        merged_v = _build_merged_map(ws_v)
        merged_count = len(list(ws_v.merged_cells.ranges)) if hasattr(ws_v, "merged_cells") else 0

        rows_data: list[dict[str, Any]] = []
        formulas: list[dict[str, Any]] = []

        for r in range(1, n_rows + 1):
            vals: list[Any] = []
            row_has_data = False
            for c in range(1, n_cols + 1):
                v = ws_v.cell(r, c).value
                if v is None and (r, c) in merged_v:
                    v = merged_v[(r, c)]
                f_raw = ws_f.cell(r, c).value if ws_f is not None else None
                if isinstance(f_raw, str) and f_raw.startswith("="):
                    formulas.append({
                        "cell": f"{get_column_letter(c)}{r}",
                        "formula": f_raw,
                        "value": _cell_display(v),
                    })
                    if v is None:
                        v = f_raw
                disp = _cell_display(v)
                if disp != "":
                    row_has_data = True
                vals.append(disp)
            # Trim trailing empty cells
            while vals and vals[-1] == "":
                vals.pop()
            if row_has_data:
                rows_data.append({"row": r, "values": vals})

        return {
            "sheet_name": sheet_name,
            "total_rows": ws_v.max_row or 0,
            "total_cols": ws_v.max_column or 0,
            "non_empty_rows": len(rows_data),
            "merged_ranges": merged_count,
            "formula_count": len(formulas),
            "formulas": formulas[:120],
            "rows": rows_data,
        }
    finally:
        wb_val.close()
        if wb_frm is not None:
            wb_frm.close()


def _detect_header_row_index(rows_data: list[dict[str, Any]]) -> int:
    """Find best header row index inside `rows_data` (handles title banners above table!)."""
    if not rows_data:
        return 0
    best_idx = 0
    best_score = -1.0
    for idx, item in enumerate(rows_data[:18]):
        vals = item["values"]
        non_empty = [v for v in vals if str(v).strip()]
        if len(non_empty) < 2:
            continue
        str_cnt = sum(1 for v in non_empty if isinstance(v, str) and _to_float(v) is None)
        num_cnt = len(non_empty) - str_cnt
        # Header rows typically have multiple text labels and very few numbers
        score = len(non_empty) * 1.5 + str_cnt * 1.2 - num_cnt * 1.0
        # Slight bonus if next row has numeric values (data row)
        if idx + 1 < len(rows_data):
            nxt = rows_data[idx + 1]["values"]
            nxt_nums = sum(1 for v in nxt if _to_float(v) is not None)
            if nxt_nums >= 1:
                score += 2.0
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def _compute_column_stats(headers: list[str], data_rows: list[list[Any]]) -> list[dict[str, Any]]:
    stats: list[dict[str, Any]] = []
    for ci, h in enumerate(headers):
        nums = []
        for r in data_rows:
            if ci < len(r):
                fv = _to_float(r[ci])
                if fv is not None:
                    nums.append(fv)
        if nums:
            stats.append({
                "col_index": ci + 1,
                "header": h or f"Col_{ci + 1}",
                "numeric_count": len(nums),
                "min": round(min(nums), 4),
                "max": round(max(nums), 4),
                "sum": round(sum(nums), 4),
                "avg": round(sum(nums) / len(nums), 4),
            })
    return stats


def _extract_kv_pairs_from_rows(rows_data: list[dict[str, Any]]) -> dict[str, Any]:
    """Extract Key-Value pairs from structured OR freeform sheets (supports multi-pair rows too!)."""
    kv: dict[str, Any] = {}
    for item in rows_data:
        vals = item["values"]
        if not vals:
            continue
        # Handle 2-col or 4-col key-value rows: [Key, Val] or [Key1, Val1, Key2, Val2]
        if len(vals) >= 2 and isinstance(vals[0], str) and _to_float(vals[0]) is None:
            k0 = vals[0].strip().rstrip(":")
            if k0 and len(k0) <= 70 and vals[1] != "":
                kv[k0] = vals[1]
        if len(vals) >= 4 and isinstance(vals[2], str) and _to_float(vals[2]) is None:
            k2 = vals[2].strip().rstrip(":")
            if k2 and len(k2) <= 70 and vals[3] != "":
                kv[k2] = vals[3]
        # Also catch single-cell "Key: Value" strings
        for v in vals:
            if isinstance(v, str) and ":" in v and len(v) <= 120:
                left, right = v.split(":", 1)
                lk = left.strip()
                rv = right.strip()
                if lk and rv and len(lk) <= 45 and _to_float(lk) is None:
                    kv.setdefault(lk, rv)
    return kv


def _inspect_dxf_bytes(raw: bytes) -> dict[str, Any]:
    """Deterministic AutoCAD DXF reader via ezdxf: layers, extents, texts, dimensions."""
    import ezdxf

    try:
        doc = ezdxf.read(io.StringIO(raw.decode("utf-8", errors="replace")))
    except Exception:
        doc = ezdxf.read(io.StringIO(raw.decode("latin-1", errors="replace")))

    msp = doc.modelspace()
    layers = sorted({e.dxf.layer for e in msp if hasattr(e, "dxf") and hasattr(e.dxf, "layer")})
    texts: list[dict[str, Any]] = []
    dims: list[dict[str, Any]] = []
    entity_counts: dict[str, int] = {}
    xs: list[float] = []
    ys: list[float] = []

    def _add_pt(pt: Any) -> None:
        try:
            x, y = float(pt[0]), float(pt[1])
            if math.isfinite(x) and math.isfinite(y):
                xs.append(x)
                ys.append(y)
        except Exception:
            pass

    for ent in msp:
        et = ent.dxftype()
        entity_counts[et] = entity_counts.get(et, 0) + 1
        try:
            if et == "TEXT":
                txt = str(ent.dxf.text or "").strip()
                pos = ent.dxf.insert
                _add_pt(pos)
                if txt:
                    texts.append({"text": txt, "layer": ent.dxf.layer, "x": round(float(pos[0]), 2), "y": round(float(pos[1]), 2)})
            elif et == "MTEXT":
                txt = str(ent.plain_text() or "").strip()
                pos = ent.dxf.insert
                _add_pt(pos)
                if txt:
                    texts.append({"text": txt, "layer": ent.dxf.layer, "x": round(float(pos[0]), 2), "y": round(float(pos[1]), 2)})
            elif et == "DIMENSION":
                val = getattr(ent.dxf, "actual_measurement", None)
                ov = str(getattr(ent.dxf, "text", "") or "").strip()
                dims.append({"text": ov, "value": round(float(val), 3) if val is not None else None, "layer": ent.dxf.layer})
            elif et == "LINE":
                _add_pt(ent.dxf.start)
                _add_pt(ent.dxf.end)
            elif et == "LWPOLYLINE":
                for p in ent.get_points("xy"):
                    _add_pt(p)
            elif et == "CIRCLE":
                _add_pt(ent.dxf.center)
            elif et == "INSERT":
                _add_pt(ent.dxf.insert)
                for att in getattr(ent, "attribs", []):
                    t = str(att.dxf.text or "").strip()
                    if t:
                        texts.append({"text": f"{att.dxf.tag}: {t}", "layer": ent.dxf.layer, "x": 0.0, "y": 0.0})
        except Exception:
            continue

    extents = None
    if xs and ys:
        extents = {
            "xmin": round(min(xs), 3),
            "xmax": round(max(xs), 3),
            "ymin": round(min(ys), 3),
            "ymax": round(max(ys), 3),
            "width": round(max(xs) - min(xs), 3),
            "height": round(max(ys) - min(ys), 3),
        }

    return {
        "dxf_version": getattr(doc, "dxfversion", ""),
        "layers": layers[:80],
        "entity_counts": entity_counts,
        "extents": extents,
        "texts": texts[:500],
        "dimensions": dims[:200],
        "joined_text": "\n".join(t["text"] for t in texts[:500]),
    }


def _inspect_docx_bytes(raw: bytes) -> dict[str, Any]:
    """Deterministic Word (.docx) extractor reading ALL paragraphs + ALL tables cleanly."""
    import docx

    doc = docx.Document(io.BytesIO(raw))
    paragraphs: list[dict[str, Any]] = []
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt:
            style_name = str(getattr(getattr(p, "style", None), "name", "") or "")
            paragraphs.append({"style": style_name, "text": txt})

    tables: list[dict[str, Any]] = []
    for ti, tb in enumerate(doc.tables[:40], 1):
        rows: list[list[str]] = []
        for row in tb.rows:
            vals = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(vals):
                rows.append(vals)
        if rows:
            tables.append({
                "table_index": ti,
                "row_count": len(rows),
                "col_count": max(len(r) for r in rows),
                "headers": rows[0],
                "rows": rows[1:],
            })

    lines = [p["text"] for p in paragraphs]
    for tb in tables:
        lines.append(f"\n[Table {tb['table_index']}]")
        lines.append(" | ".join(tb["headers"]))
        for r in tb["rows"][:120]:
            lines.append(" | ".join(r))

    return {
        "paragraph_count": len(paragraphs),
        "table_count": len(tables),
        "paragraphs": paragraphs[:400],
        "tables": tables,
        "joined_text": "\n".join(lines),
    }


def _inspect_pdf_bytes(raw: bytes, max_pages: int = 30) -> dict[str, Any]:
    """Deterministic PDF extractor via PyMuPDF (fitz) with scanned-page detection."""
    pages: list[dict[str, Any]] = []
    total_pages = 0
    try:
        try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
            import pymupdf as fitz
        except ImportError:
            import fitz

        doc = fitz.open(stream=raw, filetype="pdf")
        try:
            total_pages = len(doc)
            for idx in range(min(total_pages, max_pages)):
                page = doc[idx]
                txt = (page.get_text("text") or "").strip()
                img_cnt = len(page.get_images(full=False))
                pages.append({
                    "page": idx + 1,
                    "char_count": len(txt),
                    "image_count": img_cnt,
                    "is_likely_scanned": len(txt) < 40 and img_cnt > 0,
                    "text": txt,
                })
        finally:
            doc.close()
    except Exception:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        total_pages = len(reader.pages)
        for idx, p in enumerate(reader.pages[:max_pages], 1):
            txt = (p.extract_text() or "").strip()
            pages.append({
                "page": idx,
                "char_count": len(txt),
                "image_count": 0,
                "is_likely_scanned": len(txt) < 40,
                "text": txt,
            })

    total_chars = sum(p["char_count"] for p in pages)
    needs_vision = total_pages > 0 and (total_chars < 80 or any(p["is_likely_scanned"] for p in pages[:5]))
    return {
        "page_count": total_pages,
        "extracted_pages": len(pages),
        "total_chars": total_chars,
        "needs_vision": needs_vision,
        "pages": pages,
        "joined_text": "\n\n".join(f"--- Page {p['page']} ---\n{p['text']}" for p in pages if p["text"]),
    }


def _inspect_mct_text(txt: str) -> dict[str, Any]:
    """Summarize a MIDAS Civil .mct file deterministically."""
    sections: dict[str, int] = {}
    cur = None
    for line in txt.splitlines():
        s = line.strip()
        if not s or s.startswith(";"):
            continue
        if s.startswith("*"):
            cur = s.split()[0].upper()
            sections.setdefault(cur, 0)
        elif cur:
            sections[cur] = sections.get(cur, 0) + 1
    return {
        "sections": sections,
        "summary": f"MIDAS MCT with {len(sections)} blocks (NODE={sections.get('*NODE', 0)}, ELEM={sections.get('*ELEMENT', 0)}, MAT={sections.get('*MATERIAL', 0)}, SECT={sections.get('*SECTION', 0)})",
    }


# ==============================================================================
# 1. ZERO-AI DETERMINISTIC FILE STAGING
# ==============================================================================


def _staged_dir(file_id: str) -> Path:
    fid = str(file_id or "").strip()
    if not _SAFE_ID_RE.match(fid):
        raise ValueError(f"Invalid file_id '{file_id}'.")
    return AI_UPLOADS_DIR / fid


def stage_uploaded_file(filename: str, raw: bytes) -> dict[str, Any]:
    """Save and deterministically inspect an uploaded file with ZERO AI/LLM calls."""
    ensure_runtime_dirs()
    if not raw:
        raise ValueError("Uploaded file is empty.")
    if len(raw) > _MAX_UPLOAD_BYTES:
        raise ValueError("File exceeds 35 MB limit.")

    clean_name = _sanitize_filename(filename or "upload.bin", default_stem="upload")
    ext = Path(clean_name).suffix.lower() or ".txt"
    kind = _file_kind_from_ext(ext)
    file_id = f"f_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    fdir = AI_UPLOADS_DIR / file_id
    fdir.mkdir(parents=True, exist_ok=True)
    raw_path = fdir / clean_name
    raw_path.write_bytes(raw)

    size_kb = round(len(raw) / 1024.0, 1)
    sheet_names: list[str] = []
    sheet_dims: list[dict[str, Any]] = []
    page_count = 0
    table_count = 0
    needs_vision = False
    summary = f"{kind.upper()} file ({size_kb} KB)"

    try:
        if ext in (".xlsx", ".xlsm"):
            wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
            try:
                sheet_names = list(wb.sheetnames)
                for sn in sheet_names[:20]:
                    ws = wb[sn]
                    sheet_dims.append({
                        "sheet": sn,
                        "rows": ws.max_row or 0,
                        "cols": ws.max_column or 0,
                    })
            finally:
                wb.close()
            summary = f"Excel workbook · {len(sheet_names)} sheet(s): {', '.join(sheet_names[:5])}" + ("..." if len(sheet_names) > 5 else "")
        elif ext == ".xls":
            summary = f"Legacy .xls spreadsheet ({size_kb} KB) — recommend saving as .xlsx for full multi-sheet formula extraction"
        elif ext in (".csv", ".tsv"):
            txt = raw.decode("utf-8-sig", errors="replace")
            delim = "\t" if ext == ".tsv" else ","
            rows = list(csv.reader(io.StringIO(txt), delimiter=delim))
            non_empty = [r for r in rows if any(str(c).strip() for c in r)]
            cols = max((len(r) for r in non_empty[:20]), default=0)
            sheet_names = [Path(clean_name).stem]
            sheet_dims = [{"sheet": sheet_names[0], "rows": len(non_empty), "cols": cols}]
            summary = f"Tabular {ext.upper().lstrip('.')} · {len(non_empty)} rows × {cols} cols"
        elif ext == ".docx":
            dx = _inspect_docx_bytes(raw)
            table_count = dx["table_count"]
            summary = f"Word doc · {dx['paragraph_count']} paragraphs, {table_count} table(s)"
        elif ext == ".pdf":
            pd = _inspect_pdf_bytes(raw, max_pages=12)
            page_count = pd["page_count"]
            needs_vision = bool(pd["needs_vision"])
            summary = f"PDF · {page_count} page(s)" + (" (scanned/image — Vision OCR available)" if needs_vision else f" · {pd['total_chars']} chars")
        elif ext == ".dxf":
            df = _inspect_dxf_bytes(raw)
            summary = f"AutoCAD DXF ({df['dxf_version']}) · {len(df['layers'])} layers, {len(df['texts'])} texts, {len(df['dimensions'])} dims"
        elif ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            needs_vision = True
            try:
                from PIL import Image

                im = Image.open(io.BytesIO(raw))
                summary = f"Image · {im.width}×{im.height}px ({im.format or ext.upper().lstrip('.')})"
            except Exception:
                summary = f"Image file ({size_kb} KB)"
        elif ext == ".json":
            obj = json.loads(raw.decode("utf-8", errors="replace"))
            keys = list(obj.keys())[:8] if isinstance(obj, dict) else [f"list[{len(obj)}]"]
            summary = f"JSON · keys: {', '.join(str(k) for k in keys)}"
        elif ext == ".mct":
            mc = _inspect_mct_text(raw.decode("utf-8", errors="replace"))
            summary = mc["summary"]
        else:
            txt = raw.decode("utf-8", errors="replace")
            n_lines = len(txt.splitlines())
            summary = f"Text file · {n_lines} lines ({size_kb} KB)"
    except Exception as exc:
        summary = f"{kind.upper()} ({size_kb} KB) — preview warning: {str(exc)[:80]}"

    meta = {
        "file_id": file_id,
        "filename": clean_name,
        "ext": ext,
        "kind": kind,
        "size_bytes": len(raw),
        "size_kb": size_kb,
        "sheet_names": sheet_names,
        "sheet_dims": sheet_dims,
        "page_count": page_count,
        "table_count": table_count,
        "needs_vision": needs_vision,
        "summary": summary,
        "uploaded_at": time.time(),
        "ai_auto_ran": False,
    }
    (fdir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def get_staged_file(file_id: str) -> tuple[dict[str, Any], bytes]:
    fdir = _staged_dir(file_id)
    meta_path = fdir / "meta.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"Staged file '{file_id}' not found.")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    raw_path = fdir / meta["filename"]
    if not raw_path.is_file():
        raise FileNotFoundError(f"Raw payload for '{file_id}' missing.")
    return meta, raw_path.read_bytes()


def list_staged_files(file_ids: list[str] | None = None, limit: int = 30) -> list[dict[str, Any]]:
    ensure_runtime_dirs()
    out: list[dict[str, Any]] = []
    wanted = set(file_ids) if file_ids is not None else None
    if not AI_UPLOADS_DIR.exists():
        return out
    for sub in AI_UPLOADS_DIR.iterdir():
        if not sub.is_dir():
            continue
        if wanted is not None and sub.name not in wanted:
            continue
        mp = sub / "meta.json"
        if mp.is_file():
            try:
                out.append(json.loads(mp.read_text(encoding="utf-8")))
            except Exception:
                continue
    out.sort(key=lambda x: float(x.get("uploaded_at") or 0), reverse=True)
    return out[:limit]


def delete_staged_file(file_id: str) -> bool:
    fdir = _staged_dir(file_id)
    if fdir.exists():
        shutil.rmtree(fdir, ignore_errors=True)
        return True
    return False


# ==============================================================================
# 2. DEDICATED DEEP EXCEL / CSV DATA EXTRACTOR TOOL
# ==============================================================================


def extract_excel_data(
    file_id: str,
    *,
    sheet_name: str = "",
    start_row: int = 1,
    max_rows: int = 100,
    search_query: str = "",
    include_formulas: bool = True,
    detect_tables: bool = True,
) -> dict[str, Any]:
    """Proper multi-sheet Excel & CSV extraction tool with merged-cell unmerging, formulas, table detection & search."""
    meta, raw = get_staged_file(file_id)
    ext = meta["ext"].lower()
    if ext not in (".xlsx", ".xlsm", ".csv", ".tsv"):
        return {
            "ok": False,
            "error": f"File '{meta['filename']}' ({ext}) is not an Excel/CSV file. Use inspect_uploaded_file instead.",
        }

    max_rows = max(5, min(250, int(max_rows or 100)))
    start_row = max(1, int(start_row or 1))
    sq_low = str(search_query or "").strip().lower()

    if ext in (".csv", ".tsv"):
        txt = raw.decode("utf-8-sig", errors="replace")
        delim = "\t" if ext == ".tsv" else ","
        if ext == ".csv":
            try:
                dialect = csv.Sniffer().sniff(txt[:2048], delimiters=",;\t|")
                delim = dialect.delimiter
            except Exception:
                delim = ","
        raw_rows = list(csv.reader(io.StringIO(txt), delimiter=delim))
        rows_data = [
            {"row": i + 1, "values": [_cell_display(c) for c in r]}
            for i, r in enumerate(raw_rows)
            if any(str(c).strip() for c in r)
        ]
        h_idx = _detect_header_row_index(rows_data)
        headers = [str(c) for c in rows_data[h_idx]["values"]] if rows_data else []
        body_vals = [x["values"] for x in rows_data[h_idx + 1 :]]
        sliced = [x for x in rows_data if x["row"] >= start_row][:max_rows]
        if sq_low:
            sliced = [x for x in rows_data if sq_low in " ".join(str(v).lower() for v in x["values"])][:max_rows]
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "sheet_names": [Path(meta["filename"]).stem],
            "active_sheet": Path(meta["filename"]).stem,
            "detected_kind": _detect_sheet_kind(meta["filename"], headers, body_vals[:12]),
            "total_rows": len(raw_rows),
            "non_empty_rows": len(rows_data),
            "headers": headers,
            "column_stats": _compute_column_stats(headers, body_vals) if detect_tables else [],
            "key_value_pairs": _extract_kv_pairs_from_rows(rows_data[:80]) if detect_tables else {},
            "rows": sliced,
            "truncated": len(rows_data) > len(sliced),
        }

    # Excel .xlsx / .xlsm workbook
    wb_peek = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
    try:
        all_sheets = list(wb_peek.sheetnames)
    finally:
        wb_peek.close()

    # Search across ALL sheets if search_query given and no sheet_name specified
    if sq_low and not sheet_name:
        matches: list[dict[str, Any]] = []
        for sn in all_sheets[:20]:
            mat = _read_excel_sheet_matrix(raw, sn, max_rows_scan=800, include_formulas=include_formulas)
            for r_obj in mat["rows"]:
                joined = " ".join(str(v).lower() for v in r_obj["values"])
                if sq_low in joined:
                    matches.append({"sheet": sn, "row": r_obj["row"], "values": r_obj["values"]})
                    if len(matches) >= max_rows:
                        break
            if len(matches) >= max_rows:
                break
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "sheet_names": all_sheets,
            "search_query": search_query,
            "match_count": len(matches),
            "matches": matches,
        }

    # Workbook Overview + Multi-sheet smart preview if sheet_name is omitted
    if not sheet_name:
        sheets_overview: list[dict[str, Any]] = []
        for sn in all_sheets[:15]:
            mat = _read_excel_sheet_matrix(raw, sn, max_rows_scan=250, include_formulas=include_formulas)
            rows_d = mat["rows"]
            h_idx = _detect_header_row_index(rows_d)
            headers = [str(c) for c in rows_d[h_idx]["values"]] if rows_d else []
            body_vals = [x["values"] for x in rows_d[h_idx + 1 :]]
            skind = _detect_sheet_kind(sn, headers, body_vals[:12])
            preview_rows = rows_d[: min(18, max_rows)]
            sheets_overview.append({
                "sheet_name": sn,
                "detected_kind": skind,
                "total_rows": mat["total_rows"],
                "total_cols": mat["total_cols"],
                "non_empty_rows": mat["non_empty_rows"],
                "merged_ranges": mat["merged_ranges"],
                "formula_count": mat["formula_count"],
                "headers": headers[:25],
                "column_stats": _compute_column_stats(headers, body_vals)[:12] if detect_tables else [],
                "key_value_pairs": _extract_kv_pairs_from_rows(rows_d[:60]) if (detect_tables and skind in ("project_basic", "hydraulics", "general_table")) else {},
                "preview_rows": preview_rows,
                "sample_formulas": mat["formulas"][:15] if include_formulas else [],
            })
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "sheet_count": len(all_sheets),
            "sheet_names": all_sheets,
            "sheets": sheets_overview,
            "tip": "Pass sheet_name and start_row/max_rows to read additional rows of any specific sheet.",
        }

    # Exact sheet extraction (case-insensitive fallback match)
    resolved_sheet = sheet_name
    if resolved_sheet not in all_sheets:
        low_map = {s.lower(): s for s in all_sheets}
        if resolved_sheet.lower() in low_map:
            resolved_sheet = low_map[resolved_sheet.lower()]
        else:
            part = next((s for s in all_sheets if resolved_sheet.lower() in s.lower()), None)
            if part:
                resolved_sheet = part
            else:
                return {"ok": False, "error": f"Sheet '{sheet_name}' not found. Available: {all_sheets}"}

    mat = _read_excel_sheet_matrix(raw, resolved_sheet, max_rows_scan=1500, include_formulas=include_formulas)
    rows_d = mat["rows"]
    h_idx = _detect_header_row_index(rows_d)
    headers = [str(c) for c in rows_d[h_idx]["values"]] if rows_d else []
    body_vals = [x["values"] for x in rows_d[h_idx + 1 :]]
    skind = _detect_sheet_kind(resolved_sheet, headers, body_vals[:12])

    if sq_low:
        sliced = [x for x in rows_d if sq_low in " ".join(str(v).lower() for v in x["values"])][:max_rows]
    else:
        sliced = [x for x in rows_d if x["row"] >= start_row][:max_rows]

    return {
        "ok": True,
        "file_id": file_id,
        "filename": meta["filename"],
        "sheet_names": all_sheets,
        "active_sheet": resolved_sheet,
        "detected_kind": skind,
        "total_rows": mat["total_rows"],
        "total_cols": mat["total_cols"],
        "non_empty_rows": mat["non_empty_rows"],
        "merged_ranges": mat["merged_ranges"],
        "formula_count": mat["formula_count"],
        "headers": headers,
        "column_stats": _compute_column_stats(headers, body_vals) if detect_tables else [],
        "key_value_pairs": _extract_kv_pairs_from_rows(rows_d[:100]) if detect_tables else {},
        "rows": sliced,
        "formulas": mat["formulas"][:40] if include_formulas else [],
        "truncated": len(rows_d) > len(sliced),
    }


# ==============================================================================
# 3. UNIVERSAL NON-EXCEL / ANY-FILE INSPECTOR
# ==============================================================================


def inspect_uploaded_file(
    file_id: str,
    *,
    section_or_page: str = "",
    search_query: str = "",
    use_vision_ocr: bool = False,
    gemini_api_key: str | None = None,
    max_chars: int = 9000,
) -> dict[str, Any]:
    """Deep deterministic reader for Word, PDF, DXF, JSON, MCT, Images, Text, or Excel."""
    meta, raw = get_staged_file(file_id)
    ext = meta["ext"].lower()
    sq = str(search_query or "").strip().lower()

    if ext in (".xlsx", ".xlsm", ".csv", ".tsv"):
        return extract_excel_data(
            file_id,
            sheet_name=section_or_page,
            search_query=search_query,
            max_rows=80,
            include_formulas=True,
            detect_tables=True,
        )

    if ext == ".docx":
        dx = _inspect_docx_bytes(raw)
        txt = dx["joined_text"]
        if sq:
            matched_lines = [ln for ln in txt.splitlines() if sq in ln.lower()][:120]
            txt = "\n".join(matched_lines)
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "kind": "word",
            "paragraph_count": dx["paragraph_count"],
            "table_count": dx["table_count"],
            "tables": dx["tables"][:12],
            "content": txt[:max_chars],
            "truncated": len(txt) > max_chars,
        }

    if ext == ".pdf":
        pd = _inspect_pdf_bytes(raw, max_pages=30)
        target_pages = pd["pages"]
        if section_or_page and section_or_page.strip().isdigit():
            pnum = int(section_or_page.strip())
            target_pages = [p for p in target_pages if p["page"] == pnum] or target_pages

        vision_notes: list[dict[str, Any]] = []
        if (use_vision_ocr or pd["needs_vision"]) and (gemini_api_key or llm_provider.get_gemini_api_key(gemini_api_key)):
            try:
                try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
                    import pymupdf as fitz
                except ImportError:
                    import fitz

                doc = fitz.open(stream=raw, filetype="pdf")
                try:
                    scan_idxs = [p["page"] - 1 for p in target_pages if p["is_likely_scanned"]][:3]
                    if use_vision_ocr and not scan_idxs:
                        scan_idxs = [p["page"] - 1 for p in target_pages[:2]]
                    for pi in scan_idxs:
                        pix = doc[pi].get_pixmap(dpi=150)
                        b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
                        v_txt = llm_provider.analyze_diagram_vision(
                            b64,
                            "Read all engineering text, bridge dimensions, levels (FRL, HFL, LWL, GL, scour), borehole SPT/SBC tables, and notes accurately from this scanned page.",
                            gemini_api_key,
                        )
                        if v_txt:
                            vision_notes.append({"page": pi + 1, "ocr_text": v_txt})
                finally:
                    doc.close()
            except Exception as exc:
                vision_notes.append({"page": 0, "error": str(exc)})

        txt = "\n\n".join(f"--- Page {p['page']} ---\n{p['text']}" for p in target_pages)
        if sq:
            txt = "\n".join(ln for ln in txt.splitlines() if sq in ln.lower())
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "kind": "pdf",
            "page_count": pd["page_count"],
            "needs_vision": pd["needs_vision"],
            "vision_ocr": vision_notes,
            "content": txt[:max_chars],
            "truncated": len(txt) > max_chars,
        }

    if ext == ".dxf":
        df = _inspect_dxf_bytes(raw)
        texts = df["texts"]
        if sq:
            texts = [t for t in texts if sq in t["text"].lower() or sq in t["layer"].lower()]
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "kind": "dxf",
            "dxf_version": df["dxf_version"],
            "layers": df["layers"],
            "entity_counts": df["entity_counts"],
            "extents": df["extents"],
            "texts": texts[:200],
            "dimensions": df["dimensions"][:80],
        }

    if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        b64 = base64.b64encode(raw).decode("ascii")
        v_txt = llm_provider.analyze_diagram_vision(
            b64,
            "Read all bridge engineering parameters, dimensions, levels (FRL, HFL, LWL, GL), spans, survey tables, or borehole data visible in this image.",
            gemini_api_key,
        )
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "kind": "image",
            "summary": meta["summary"],
            "vision_extracted_text": v_txt or "Gemini Vision API key not configured; ask user for numeric values or configure Gemini key for image OCR.",
        }

    if ext == ".mct":
        txt = raw.decode("utf-8", errors="replace")
        mc = _inspect_mct_text(txt)
        if sq:
            txt = "\n".join(ln for ln in txt.splitlines() if sq in ln.lower())
        return {
            "ok": True,
            "file_id": file_id,
            "filename": meta["filename"],
            "kind": "midas_mct",
            "sections": mc["sections"],
            "summary": mc["summary"],
            "content": txt[:max_chars],
            "truncated": len(txt) > max_chars,
        }

    txt = raw.decode("utf-8", errors="replace")
    if sq:
        txt = "\n".join(ln for ln in txt.splitlines() if sq in ln.lower())
    return {
        "ok": True,
        "file_id": file_id,
        "filename": meta["filename"],
        "kind": meta["kind"],
        "content": txt[:max_chars],
        "truncated": len(txt) > max_chars,
    }


# ==============================================================================
# 4. MAKE BRIDGE INPUT FROM ANY FILE(S) (UNIFIED MULTI-FILE EXTRACTOR)
# ==============================================================================


def _extract_survey_points_from_text(text: str) -> list[dict[str, Any]]:
    """Detect Chainage - GL (- FRL) rows inside unstructured Word/PDF/TXT tables."""
    pts: list[dict[str, Any]] = []
    for line in text.splitlines():
        if not any(sep in line for sep in ("|", "\t", ",")):
            continue
        parts = [p.strip() for p in re.split(r"[|\t,]", line) if p.strip()]
        if len(parts) < 2:
            continue
        ch = _to_float(parts[0])
        gl = _to_float(parts[1])
        if ch is None or gl is None:
            continue
        # Sanity bounds for river cross-section chainage & RL
        if -500.0 <= ch <= 50000.0 and 10.0 <= gl <= 6000.0:
            frl = _to_float(parts[2]) if len(parts) >= 3 else None
            if frl is not None and not (10.0 <= frl <= 6000.0):
                frl = None
            rem = parts[3] if len(parts) >= 4 else (parts[2] if frl is None and len(parts) >= 3 else "")
            pts.append({"ch": round(ch, 3), "gl": round(gl, 3), "frl": round(frl, 3) if frl is not None else None, "remark": str(rem)[:60]})
    if len(pts) >= 3:
        pts.sort(key=lambda x: x["ch"])
        return pts
    return []


def _enhanced_regex_bridge_extract(text: str) -> dict[str, Any]:
    """Extended deterministic bridge parameter extractor for PDF/DOCX/DXF/TXT/MCT/messy Excel."""
    base = survey_intake._regex_extract_unstructured(text)
    basic = dict(base.get("basic") or {})
    hyd = dict(base.get("hydraulics") or {})
    pts = list(base.get("survey_profile") or [])
    bh = list(base.get("borehole_layers") or [])

    low = text.lower()

    # Span / total length patterns: "3 x 25 m", "2 spans of 30m", "total length = 75 m"
    m_mul = re.search(r"\b(\d{1,2})\s*(?:spans?\s*(?:of|@|x|\*)|x|×)\s*(\d+(?:\.\d+)?)\s*(?:m|meter|metre)\b", low)
    if m_mul:
        n_sp = max(1, min(25, int(m_mul.group(1))))
        l_each = float(m_mul.group(2))
        if 4.0 <= l_each <= 300.0:
            basic.setdefault("spans", n_sp)
            basic.setdefault("total", round(n_sp * l_each, 2))
    else:
        m_tot = re.search(r"(?:total\s*(?:bridge\s*)?length|overall\s*length|bridge\s*length|effective\s*span|span\s*length)[^0-9\n]{0,20}(\d+(?:\.\d+)?)\s*m\b", low)
        if m_tot:
            val = float(m_tot.group(1))
            if 4.0 <= val <= 1500.0:
                basic.setdefault("total", round(val, 2))
        m_sp = re.search(r"(?:no\.?\s*of\s*spans?|number\s*of\s*spans?|spans?)[^0-9\n]{0,12}(\d{1,2})\b", low)
        if m_sp:
            ns = int(m_sp.group(1))
            if 1 <= ns <= 25:
                basic.setdefault("spans", ns)

    # Lanes
    m_lanes = re.search(r"\b([1-6])\s*[-]?\s*lane\b", low)
    if m_lanes:
        basic.setdefault("lanes", min(4, max(1, int(m_lanes.group(1)))))

    # Bridge superstructure type
    type_hints = [
        ("psc i", "psci"), ("psc girder", "psci"), ("i-girder", "psci"), ("psc box", "box"),
        ("steel plate", "splate"), ("plate girder", "splate"), ("steel box", "sbox"),
        ("t-beam", "tbeam"), ("t beam", "tbeam"), ("box culvert", "boxb"),
        ("solid slab", "slab"), ("rcc slab", "slab"), ("truss", "truss"),
        ("bowstring", "arch"), ("arch bridge", "arch"), ("extradosed", "extra"), ("cable-stayed", "cs"),
    ]
    for kw, code in type_hints:
        if kw in low:
            basic.setdefault("type", code)
            break

    # Concrete grades M25..M65
    m_fck = re.search(r"\bm\s*[-]?\s*(25|30|35|40|45|50|55|60)\b", low)
    if m_fck:
        g = int(m_fck.group(1))
        basic.setdefault("fckG", g)
        basic.setdefault("fckD", min(g, 45))
        basic.setdefault("fckS", min(g, 40))

    # Scour depth & vertical clearance
    m_sc = re.search(r"(?:design\s*)?scour(?:\s*depth)?[^0-9\n]{0,16}(\d+(?:\.\d+)?)\s*m\b", low)
    if m_sc:
        hyd.setdefault("scourOv", float(m_sc.group(1)))
    m_vc = re.search(r"(?:vertical\s*clearance|clearance\s*above\s*hfl)[^0-9\n]{0,16}(\d+(?:\.\d+)?)\s*m\b", low)
    if m_vc:
        hyd.setdefault("vcReqOv", float(m_vc.group(1)))

    # Project name
    m_proj = re.search(r"(?:project\s*name|name\s*of\s*work|bridge\s*name)\s*[:\-]\s*([^\n|]{4,90})", text, re.I)
    if m_proj:
        basic.setdefault("project_name", m_proj.group(1).strip())

    if not pts:
        pts = _extract_survey_points_from_text(text)

    return {"basic": basic, "hydraulics": hyd, "survey_profile": pts, "borehole_layers": bh}


def extract_bridge_inputs_from_files(
    file_ids: list[str],
    *,
    current_bridge_params: dict[str, Any] | None = None,
    extra_overrides: dict[str, Any] | None = None,
    gemini_api_key: str | None = None,
) -> dict[str, Any]:
    """Consolidate bridge engineering inputs deterministically from ANY combination of staged files."""
    if not file_ids:
        raise ValueError("No staged file_ids provided.")

    merged: dict[str, Any] = {
        "source_file": "",
        "parse_mode": "universal_multi_file",
        "basic": {},
        "survey_profile": [],
        "hydraulics": {},
        "borehole_layers": [],
        "custom_rates": {"ov": {}, "rates": {}, "sor_source": ""},
        "doc_fields": [],
        "notes": [],
        "missing_items": [],
    }
    file_provenance: dict[str, str] = {}
    source_files: list[str] = []
    extra_tables: list[dict[str, Any]] = []

    for fid in file_ids:
        meta, raw = get_staged_file(fid)
        fname = meta["filename"]
        ext = meta["ext"].lower()
        source_files.append(fname)

        if ext in (".xlsx", ".xlsm", ".csv", ".tsv", ".json"):
            # 1) Standard structured parser
            if ext != ".tsv":
                try:
                    st = survey_intake.parse_structured_file(fname, raw)
                    for k, v in (st.get("basic") or {}).items():
                        if v is not None:
                            merged["basic"][k] = v
                            file_provenance[k] = f"{fname}"
                    for k, v in (st.get("hydraulics") or {}).items():
                        if v is not None:
                            merged["hydraulics"][k] = v
                            file_provenance[k] = f"{fname}"
                    if st.get("survey_profile"):
                        merged["survey_profile"] = st["survey_profile"]
                        file_provenance["surveyPts"] = f"{fname}"
                    if st.get("borehole_layers"):
                        merged["borehole_layers"] = st["borehole_layers"]
                        file_provenance["boreholeLayers"] = f"{fname}"
                    cr = st.get("custom_rates") or {}
                    if cr.get("ov"):
                        merged["custom_rates"]["ov"].update(cr["ov"])
                    if cr.get("sor_source"):
                        merged["custom_rates"]["sor_source"] = cr["sor_source"]
                    merged["notes"].extend(st.get("notes") or [])
                except Exception as exc:
                    merged["notes"].append(f"{fname}: standard structured parse note ({exc})")

            # 2) Deep Excel/CSV/TSV scan for non-standard sheet names, merged cells & KV tables!
            if ext in (".xlsx", ".xlsm", ".csv", ".tsv"):
                ex = extract_excel_data(fid, max_rows=120, include_formulas=True, detect_tables=True)
                sheets_list = ex.get("sheets") if isinstance(ex.get("sheets"), list) else [ex]
                for sh in sheets_list:
                    sname = sh.get("sheet_name") or sh.get("active_sheet") or "Sheet1"
                    kv = sh.get("key_value_pairs") or {}
                    if kv:
                        p_map, df = survey_intake._map_basic_kv(kv)
                        for k, v in p_map.items():
                            if k not in merged["basic"] and v is not None:
                                merged["basic"][k] = v
                                file_provenance[k] = f"{fname}:{sname}"
                        # Also check hydraulic keys in KV
                        for rk, rv in kv.items():
                            nk = survey_intake._norm_key(rk)
                            fv = _to_float(rv)
                            if fv is None:
                                continue
                            if "hfl" in nk:
                                merged["hydraulics"].setdefault("hfl", fv)
                            elif "lwl" in nk:
                                merged["hydraulics"].setdefault("lwl", fv)
                            elif "discharge" in nk or nk in ("q", "design_q", "flood_q"):
                                merged["hydraulics"].setdefault("dischargeQ", fv)
                            elif "silt" in nk:
                                merged["hydraulics"].setdefault("siltF", fv)
                            elif "velocity" in nk:
                                merged["hydraulics"].setdefault("floodV", fv)
                            elif "afflux" in nk:
                                merged["hydraulics"].setdefault("afflux", fv)
                            elif "scour" in nk:
                                merged["hydraulics"].setdefault("scourOv", fv)
                    # Check rows for survey or borehole tables if still missing
                    headers = sh.get("headers") or []
                    p_rows = [r["values"] for r in (sh.get("preview_rows") or sh.get("rows") or [])]
                    if headers and p_rows:
                        h_idx = 0
                        for idx_r, rv in enumerate(p_rows):
                            if [str(x) for x in rv] == headers:
                                h_idx = idx_r
                                break
                        body = p_rows[h_idx + 1 :]
                        skind = sh.get("detected_kind") or ""
                        if skind == "river_survey" and not merged["survey_profile"]:
                            pts = survey_intake._parse_survey_rows(headers, body)
                            if pts:
                                merged["survey_profile"] = pts
                                file_provenance["surveyPts"] = f"{fname}:{sname}"
                        elif skind == "borehole" and not merged["borehole_layers"]:
                            bhs = survey_intake._parse_borehole_rows(headers, body)
                            if bhs:
                                merged["borehole_layers"] = bhs
                                file_provenance["boreholeLayers"] = f"{fname}:{sname}"
                        extra_tables.append({
                            "source": f"{fname} ({sname})",
                            "headers": headers[:14],
                            "rows": body[:40],
                        })
        else:
            # Word, PDF, DXF, MCT, Image, Text
            insp = inspect_uploaded_file(fid, use_vision_ocr=(ext in (".png", ".jpg", ".jpeg", ".webp")), gemini_api_key=gemini_api_key, max_chars=24000)
            chunks: list[str] = []
            if insp.get("content"):
                chunks.append(str(insp["content"]))
            if insp.get("vision_extracted_text"):
                chunks.append(str(insp["vision_extracted_text"]))
            for vo in insp.get("vision_ocr") or []:
                if vo.get("ocr_text"):
                    chunks.append(str(vo["ocr_text"]))
            if ext == ".dxf":
                chunks.append("\n".join(t["text"] for t in (insp.get("texts") or [])))
                for d in insp.get("dimensions") or []:
                    if d.get("text") or d.get("value") is not None:
                        chunks.append(f"DIM {d.get('text') or ''} = {d.get('value')}")

            # Also inspect DOCX tables natively!
            if ext == ".docx":
                for tb in insp.get("tables") or []:
                    hdrs = tb.get("headers") or []
                    trows = tb.get("rows") or []
                    if not hdrs:
                        continue
                    joined_h = " ".join(survey_intake._norm_key(h) for h in hdrs)
                    if ("chainage" in joined_h or "gl" in joined_h or "bed" in joined_h) and not merged["survey_profile"]:
                        pts = survey_intake._parse_survey_rows(hdrs, trows)
                        if pts:
                            merged["survey_profile"] = pts
                            file_provenance["surveyPts"] = f"{fname}:Table{tb['table_index']}"
                    elif ("spt" in joined_h or ("from" in joined_h and "to" in joined_h)) and not merged["borehole_layers"]:
                        bhs = survey_intake._parse_borehole_rows(hdrs, trows)
                        if bhs:
                            merged["borehole_layers"] = bhs
                            file_provenance["boreholeLayers"] = f"{fname}:Table{tb['table_index']}"
                    elif len(hdrs) <= 3:
                        kv_t = {str(r[0]).strip(): (r[1] if len(r) > 1 else "") for r in trows if r and r[0]}
                        p_map, _ = survey_intake._map_basic_kv(kv_t)
                        for k, v in p_map.items():
                            merged["basic"].setdefault(k, v)
                            file_provenance.setdefault(k, f"{fname}:Table{tb['table_index']}")
                    extra_tables.append({
                        "source": f"{fname} (Table {tb['table_index']})",
                        "headers": hdrs[:14],
                        "rows": trows[:40],
                    })

            full_txt = "\n".join(c for c in chunks if c)
            rx = _enhanced_regex_bridge_extract(full_txt)
            for k, v in (rx.get("basic") or {}).items():
                if v is not None:
                    merged["basic"].setdefault(k, v)
                    file_provenance.setdefault(k, fname)
            for k, v in (rx.get("hydraulics") or {}).items():
                if v is not None:
                    merged["hydraulics"].setdefault(k, v)
                    file_provenance.setdefault(k, fname)
            if rx.get("survey_profile") and not merged["survey_profile"]:
                merged["survey_profile"] = rx["survey_profile"]
                file_provenance["surveyPts"] = fname
            if rx.get("borehole_layers") and not merged["borehole_layers"]:
                merged["borehole_layers"] = rx["borehole_layers"]
                file_provenance["boreholeLayers"] = fname
            merged["notes"].append(f"Extracted inputs from {fname} ({meta['kind']}).")

    if isinstance(extra_overrides, dict):
        for k, v in extra_overrides.items():
            if v is not None:
                merged["basic"][k] = v
                file_provenance[k] = "user_override"

    merged["source_file"] = ", ".join(source_files)
    merged["doc_fields"] = sorted(set(merged["basic"].keys()))

    derived_intake = survey_intake.derive_site_engineering(merged)
    return {
        "ok": True,
        "source_files": source_files,
        "file_ids": list(file_ids),
        "P_patch": derived_intake.get("P_patch") or {},
        "survey_pts": derived_intake.get("survey_pts") or [],
        "borehole_layers": derived_intake.get("borehole_layers") or [],
        "hydraulics": merged["hydraulics"],
        "custom_rates": derived_intake.get("custom_rates") or {},
        "derived": derived_intake.get("derived") or {},
        "provenance": derived_intake.get("provenance") or {},
        "file_provenance": file_provenance,
        "missing_items": derived_intake.get("missing_items") or [],
        "notes": derived_intake.get("notes") or [],
        "extra_tables": extra_tables[:6],
        "intake": derived_intake,
    }


# ==============================================================================
# 5. GENERATE DOWNLOADABLE BRIDGE INPUT FILE (.XLSX / .JSON / .CSV / .DOCX)
# ==============================================================================


def _auto_fit_openpyxl_ws(ws: Any, min_w: int = 10, max_w: int = 44) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        best = min_w
        for cell in col:
            val = str(cell.value or "")
            if val.startswith("="):
                best = max(best, 14)
            else:
                lines = val.splitlines() or [""]
                best = max(best, min(max_w, max(len(ln) for ln in lines) + 3))
        ws.column_dimensions[col_letter].width = best


def _style_openpyxl_table(ws: Any, start_row: int, end_row: int, n_cols: int, freeze_cell: str | None = None) -> None:
    for c in range(1, n_cols + 1):
        cell = ws.cell(start_row, c)
        cell.fill = _NAVY_FILL
        cell.font = _HDR_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = _CELL_BORDER
    ws.row_dimensions[start_row].height = 24
    for r in range(start_row + 1, end_row + 1):
        fill = _ZEBRA_FILL if (r - start_row) % 2 == 0 else None
        for c in range(1, n_cols + 1):
            cell = ws.cell(r, c)
            if not cell.font or cell.font.name == "Calibri" and not cell.font.bold:
                cell.font = _BODY_FONT
            if fill and (not cell.fill or cell.fill.fill_type is None):
                cell.fill = fill
            cell.border = _CELL_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    if freeze_cell:
        ws.freeze_panes = freeze_cell


def _build_artifact_descriptor(
    out_path: Path,
    *,
    fmt: str,
    title: str,
    description: str,
    kind: str = "document",
    can_apply_to_design: bool = False,
) -> dict[str, Any]:
    size_bytes = out_path.stat().st_size if out_path.is_file() else 0
    return {
        "artifact_id": out_path.stem,
        "filename": out_path.name,
        "format": fmt.lower(),
        "kind": kind,
        "title": title,
        "description": description,
        "size_bytes": size_bytes,
        "size_kb": round(size_bytes / 1024.0, 1),
        "download_url": f"/api/copilot/artifacts/{out_path.name}",
        "static_url": f"/gfc-sheets/ai_docs/{out_path.name}",
        "can_apply_to_design": bool(can_apply_to_design),
        "created_at": time.time(),
    }


def generate_bridge_input_file(
    payload: dict[str, Any],
    *,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate a standardized, clean, re-uploadable Bridge Input File (.xlsx / .json / .csv / .docx)."""
    ensure_runtime_dirs()
    target_dir = out_dir or AI_DOCS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    fmt = str(payload.get("format") or "xlsx").strip().lower().lstrip(".")
    if fmt not in _ALLOWED_INPUT_FORMATS:
        fmt = "xlsx"

    # Merge sources: 1) active Stage-1 state (base), 2) staged source_file_ids, 3) explicit payload overrides
    base_p: dict[str, Any] = dict(payload.get("current_bridge_params") or {})
    survey_pts: list[dict[str, Any]] = list(base_p.get("surveyPts") or [])
    bh_layers: list[dict[str, Any]] = list(base_p.get("boreholeLayers") or [])
    hyd: dict[str, Any] = {}
    custom_rates: dict[str, Any] = {"ov": {}, "sor_source": str(base_p.get("sorSource") or "")}
    provenance: dict[str, str] = {}
    extra_tables: list[dict[str, Any]] = []
    source_files: list[str] = []

    src_ids = payload.get("source_file_ids") or []
    if isinstance(src_ids, list) and src_ids:
        ex = extract_bridge_inputs_from_files(src_ids, current_bridge_params=base_p)
        base_p.update(ex.get("P_patch") or {})
        if ex.get("survey_pts"):
            survey_pts = ex["survey_pts"]
        if ex.get("borehole_layers"):
            bh_layers = ex["borehole_layers"]
        hyd.update(ex.get("hydraulics") or {})
        if ex.get("custom_rates"):
            custom_rates["ov"].update((ex["custom_rates"] or {}).get("ov") or {})
            if (ex["custom_rates"] or {}).get("sor_source"):
                custom_rates["sor_source"] = ex["custom_rates"]["sor_source"]
        provenance.update(ex.get("file_provenance") or {})
        extra_tables.extend(ex.get("extra_tables") or [])
        source_files.extend(ex.get("source_files") or [])

    # Explicit overrides from AI or user
    if isinstance(payload.get("bridge_params"), dict):
        for k, v in payload["bridge_params"].items():
            if v is not None:
                base_p[k] = v
                provenance[k] = "ai_verified_input"
    if isinstance(payload.get("hydraulics"), dict):
        for k, v in payload["hydraulics"].items():
            if v is not None:
                hyd[k] = v
                base_p[k] = v
    if isinstance(payload.get("survey_pts"), list) and payload["survey_pts"]:
        survey_pts = payload["survey_pts"]
    if isinstance(payload.get("borehole_layers"), list) and payload["borehole_layers"]:
        bh_layers = payload["borehole_layers"]
    if isinstance(payload.get("custom_rates"), dict):
        if payload["custom_rates"].get("ov"):
            custom_rates["ov"].update(payload["custom_rates"]["ov"])
        if payload["custom_rates"].get("sor_source"):
            custom_rates["sor_source"] = payload["custom_rates"]["sor_source"]

    # Sync key hydraulic defaults from base_p if absent
    for hk in ("river", "hfl", "lwl", "dischargeQ", "siltF", "floodV", "afflux", "vcReqOv", "scour"):
        if hk not in hyd and base_p.get(hk) is not None:
            hyd[hk] = base_p[hk]

    proj_name = str(payload.get("project_name") or base_p.get("project_name") or "Smart Bridge Design Input").strip()
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_fname = str(payload.get("filename") or f"Bridge_Input_{proj_name}_{stamp}")
    out_name = _sanitize_filename(raw_fname, default_stem=f"Bridge_Input_{stamp}", ext=f".{fmt}")
    # Ensure uniqueness
    if (target_dir / out_name).exists():
        out_name = f"{Path(out_name).stem}_{uuid.uuid4().hex[:5]}.{fmt}"
    out_path = target_dir / out_name

    if fmt == "json":
        p_out = dict(base_p)
        p_out["project_name"] = proj_name
        if survey_pts:
            p_out["surveyPts"] = survey_pts
        if bh_layers:
            p_out["boreholeLayers"] = bh_layers
        doc_obj = {
            "schema": "DesignLineSmartBridge_Input_v1",
            "generated_by": "Design Line Consultancy Services Pvt Ltd — Design Line Smart Bridge AI",
            "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "project_name": proj_name,
            "source_files": source_files,
            "P": p_out,
            "hydraulics": hyd,
            "survey_profile": survey_pts,
            "borehole_layers": bh_layers,
            "custom_rates": custom_rates,
            "provenance": provenance,
        }
        out_path.write_text(json.dumps(doc_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        art = _build_artifact_descriptor(
            out_path,
            fmt="json",
            title=f"{proj_name} — Bridge Input (JSON)",
            description=f"Standardized Smart Bridge JSON input ({len(p_out)} params, {len(survey_pts)} survey pts, {len(bh_layers)} strata).",
            kind="bridge_input",
            can_apply_to_design=True,
        )
        return {"ok": True, "artifact": art, "summary": art["description"]}

    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        if survey_pts:
            w.writerow(["Chainage_m", "Ground_Bed_RL_m", "Proposed_FRL_m", "Remark"])
            for pt in survey_pts:
                w.writerow([pt.get("ch", ""), pt.get("gl", ""), pt.get("frl", ""), pt.get("remark", "")])
        else:
            w.writerow(["Parameter", "Value", "Source"])
            for k, v in base_p.items():
                if not isinstance(v, (list, dict)):
                    w.writerow([k, v, provenance.get(k, "active_design")])
        out_path.write_bytes(("\ufeff" + buf.getvalue()).encode("utf-8"))
        art = _build_artifact_descriptor(
            out_path,
            fmt="csv",
            title=f"{proj_name} — Bridge Input (CSV)",
            description=f"Clean UTF-8 CSV input ({len(survey_pts) or len(base_p)} rows).",
            kind="bridge_input",
            can_apply_to_design=True,
        )
        return {"ok": True, "artifact": art, "summary": art["description"]}

    if fmt == "docx":
        # Delegate to universal Word document creator with full structured tables
        sections = [
            {
                "heading": "1. Project & Structural Basic Inputs",
                "table": {
                    "headers": ["Parameter", "Value", "Source / Provenance"],
                    "rows": [
                        [str(k), str(v), str(provenance.get(k, "design_input"))]
                        for k, v in base_p.items()
                        if v is not None and not isinstance(v, (list, dict))
                    ][:45],
                },
            },
            {
                "heading": "2. Hydraulic & Crossing Data",
                "table": {
                    "headers": ["Hydraulic Parameter", "Value"],
                    "rows": [[str(k), str(v)] for k, v in hyd.items() if v is not None] or [["Status", "Not specified (IRC defaults apply)"]],
                },
            },
        ]
        if survey_pts:
            sections.append({
                "heading": f"3. River / Crossing Survey Profile ({len(survey_pts)} Points)",
                "table": {
                    "headers": ["Chainage (m)", "Bed / GL RL (m)", "Proposed FRL (m)", "Remark"],
                    "rows": [[pt.get("ch", ""), pt.get("gl", ""), pt.get("frl", ""), pt.get("remark", "")] for pt in survey_pts[:60]],
                },
            })
        if bh_layers:
            sections.append({
                "heading": f"4. Geotechnical Borehole Strata ({len(bh_layers)} Layers)",
                "table": {
                    "headers": ["Support", "From (m)", "To (m)", "Soil / Rock Description", "SPT N", "SBC (kPa)", "Phi (deg)"],
                    "rows": [
                        [b.get("support", "All"), b.get("from_m", ""), b.get("to_m", ""), b.get("type", ""), b.get("spt_n", ""), b.get("sbc", ""), b.get("phi", "")]
                        for b in bh_layers[:40]
                    ],
                },
            })
        doc_res = create_any_document(
            {
                "format": "docx",
                "filename": out_name,
                "title": f"Bridge Design Input Data Sheet — {proj_name}",
                "subtitle": "Standardized Input Compilation for Design Line Smart Bridge & MIDAS Civil NX",
                "doc_type": "design_basis",
                "consultant_name": "DESIGN LINE CONSULTANCY SERVICES PVT LTD",
                "metadata": {
                    "Project": proj_name,
                    "Source Files": ", ".join(source_files) or "Active Design State",
                    "Date": _dt.date.today().isoformat(),
                },
                "sections": sections,
            },
            out_dir=target_dir,
        )
        doc_res["artifact"]["kind"] = "bridge_input"
        return doc_res

    # DEFAULT: Standardized Multi-Sheet Excel Workbook (.xlsx) — 100% compatible with survey_intake.py!
    wb = openpyxl.Workbook()

    # Sheet 1: Instructions
    ws_inst = wb.active
    ws_inst.title = "Instructions"
    ws_inst["A1"] = "DESIGN LINE SMART BRIDGE — STANDARDIZED BRIDGE INPUT WORKBOOK"
    ws_inst["A1"].font = _TITLE_FONT
    ws_inst["A2"] = f"Prepared by: Design Line Consultancy Services Pvt Ltd | Project: {proj_name} | Generated: {_dt.datetime.now().strftime('%Y-%m-%d %H:%M')}"
    ws_inst["A2"].font = _SUB_FONT
    inst_rows = [
        ["Sheet Name", "Purpose", "Re-Upload Compatible?"],
        ["Project_Basic", "Core bridge geometry, type, spans, lanes, seismic zone, concrete/steel grades", "YES — Direct 1:1 Load"],
        ["River_Survey_Profile", "Chainage vs Natural Ground/Bed RL vs Proposed FRL cross-section", "YES — Direct 1:1 Load"],
        ["Hydraulics", "HFL, LWL, Design Discharge Q, Lacey Silt Factor, Velocity, Afflux, Scour", "YES — Direct 1:1 Load"],
        ["Borehole_Log", "Depth-wise soil/rock strata, SPT N, Unit Weight, Phi, Cohesion, SBC, RQD", "YES — Direct 1:1 Load"],
        ["Custom_Rates", "Optional State SOR / DSR / PWD item rates for BOQ estimation", "YES — Direct 1:1 Load"],
        ["Source_Provenance", "Audit trail showing which uploaded file supplied each input field", "Reference Only"],
    ]
    for r_i, row in enumerate(inst_rows, 4):
        for c_i, val in enumerate(row, 1):
            ws_inst.cell(r_i, c_i, val)
    _style_openpyxl_table(ws_inst, 4, 4 + len(inst_rows) - 1, 3, freeze_cell="A5")
    _auto_fit_openpyxl_ws(ws_inst, max_w=64)

    # Sheet 2: Project_Basic (100% parseable by survey_intake._map_basic_kv!)
    ws_basic = wb.create_sheet("Project_Basic")
    basic_spec = [
        ("Project Name", proj_name, "-", "project_name"),
        ("Bridge Type", base_p.get("type", "psci"), "code (slab/tbeam/psci/box/splate/sbox/truss/boxb/arch/extra/cs/susp)", "type"),
        ("Total Bridge Length (m)", base_p.get("total", 60.0), "m", "total"),
        ("Number of Spans", base_p.get("spans", 2), "nos", "spans"),
        ("Traffic Lanes", base_p.get("lanes", 2), "lanes", "lanes"),
        ("Footpaths (0/1/2)", base_p.get("foot", 0), "nos", "foot"),
        ("Skew Angle (deg)", base_p.get("skewDeg", 0), "deg", "skewDeg"),
        ("Live Load Class", base_p.get("llClass", "std"), "std / heavy / rural", "llClass"),
        ("Seismic Zone", base_p.get("zone", 4), "2 / 3 / 4 / 5", "zone"),
        ("Exposure Condition", base_p.get("exposure", "severe"), "moderate / severe / very_severe / extreme", "exposure"),
        ("Girder Concrete Grade (MPa)", base_p.get("fckG", 40), "MPa", "fckG"),
        ("Deck Concrete Grade (MPa)", base_p.get("fckD", 35), "MPa", "fckD"),
        ("Substructure Concrete Grade (MPa)", base_p.get("fckS", 35), "MPa", "fckS"),
        ("Pier Height H (m)", base_p.get("H", 8.0), "m", "H"),
        ("Proposed FRL (m)", base_p.get("frl", ""), "m", "frl"),
        ("Design Scour Depth (m)", base_p.get("scour", 4.0), "m", "scour"),
        ("Soil Type", base_p.get("soil", "medium"), "soft / medium / dense / rock", "soil"),
        ("SBC Override (kPa)", base_p.get("sbcOv", ""), "kPa", "sbcOv"),
        ("Pier Type", base_p.get("pier", "multi"), "wall / hammer / multi / circular", "pier"),
        ("Abutment Type", base_p.get("abutType", "wall"), "wall / spill / counterfort", "abutType"),
        ("Pier Foundation", base_p.get("foundPier", base_p.get("found", "auto")), "auto / open / raft / pile10 / pile12 / pile15 / well", "foundPier"),
        ("Abutment Foundation", base_p.get("foundAbut", base_p.get("found", "auto")), "auto / open / raft / pile10 / pile12 / pile15 / well", "foundAbut"),
        ("Bearing Type", base_p.get("brgType", "auto"), "auto / elastomeric / pot_ptfe / spherical", "brgType"),
        ("Basic Wind Speed (m/s)", base_p.get("wind", 39), "m/s", "wind"),
    ]
    ws_basic.append(["Parameter", "Value", "Unit / Allowed Values", "Provenance"])
    for lbl, val, unit, key in basic_spec:
        ws_basic.append([lbl, val if val is not None else "", unit, provenance.get(key, "active_design")])
    # Add derived average span length formula row
    r_tot = 4  # Total Bridge Length row
    r_sp = 5   # Number of Spans row
    avg_row = ws_basic.max_row + 1
    ws_basic.append(["Average Span Length (Auto)", f"=IF(B{r_sp}>0, ROUND(B{r_tot}/B{r_sp}, 2), 0)", "m", "excel_formula"])
    ws_basic.cell(avg_row, 1).font = _BOLD_FONT
    ws_basic.cell(avg_row, 2).font = _BOLD_FONT
    ws_basic.cell(avg_row, 2).fill = _SUM_FILL
    _style_openpyxl_table(ws_basic, 1, ws_basic.max_row, 4, freeze_cell="A2")
    _auto_fit_openpyxl_ws(ws_basic)

    # Sheet 3: River_Survey_Profile
    ws_srv = wb.create_sheet("River_Survey_Profile")
    ws_srv.append(["Chainage_m", "Bed_GL_RL_m", "Proposed_FRL_m", "Remark"])
    if survey_pts:
        for pt in survey_pts:
            ws_srv.append([pt.get("ch"), pt.get("gl"), pt.get("frl"), pt.get("remark", "")])
        n_end = ws_srv.max_row
        # Add clean formula summary block off to the right (cols F-G) so survey_intake row parser stays 100% clean!
        ws_srv["F1"] = "Survey Summary"
        ws_srv["G1"] = "Formula Value"
        ws_srv["F2"] = "Point Count"
        ws_srv["G2"] = f"=COUNT(A2:A{n_end})"
        ws_srv["F3"] = "Total Survey Span (m)"
        ws_srv["G3"] = f"=MAX(A2:A{n_end})-MIN(A2:A{n_end})"
        ws_srv["F4"] = "Lowest Bed RL (m)"
        ws_srv["G4"] = f"=MIN(B2:B{n_end})"
        ws_srv["F5"] = "Highest Bank RL (m)"
        ws_srv["G5"] = f"=MAX(B2:B{n_end})"
        _style_openpyxl_table(ws_srv, 1, 5, 7, freeze_cell="A2")
    else:
        ws_srv.append([0.0, 100.0, base_p.get("frl") or 108.0, "Left Abutment A1 (placeholder — update with site survey)"])
        ws_srv.append([float(base_p.get("total") or 60.0), 100.0, base_p.get("frl") or 108.0, "Right Abutment A2 (placeholder)"])
    _style_openpyxl_table(ws_srv, 1, ws_srv.max_row, 4, freeze_cell="A2")
    _auto_fit_openpyxl_ws(ws_srv)

    # Sheet 4: Hydraulics
    ws_hyd = wb.create_sheet("Hydraulics")
    ws_hyd.append(["Parameter", "Value", "Unit / Notes"])
    hyd_rows = [
        ("Obstacle Type", "River / Water Crossing" if hyd.get("river", True) else "Dry Valley / Road / ROB", "River or Dry"),
        ("HFL (m)", hyd.get("hfl", ""), "Highest Flood Level (RL m)"),
        ("LWL (m)", hyd.get("lwl", ""), "Low Water Level (RL m)"),
        ("Design Discharge Q (cumecs)", hyd.get("dischargeQ", ""), "m3/s (IRC:5)"),
        ("Lacey Silt Factor f", hyd.get("siltF", 1.0), "1.76 * sqrt(d50_mm)"),
        ("Mean Flood Velocity (m/s)", hyd.get("floodV", 3.0), "m/s"),
        ("Afflux (m)", hyd.get("afflux", 0.3), "m"),
        ("Required Vertical Clearance (m)", hyd.get("vcReqOv", ""), "Blank = Auto IRC:5 Cl. 106.2"),
        ("Design Scour Depth (m)", hyd.get("scourOv", hyd.get("scour", "")), "Blank = Auto Lacey IRC:78"),
    ]
    for r in hyd_rows:
        ws_hyd.append(list(r))
    _style_openpyxl_table(ws_hyd, 1, ws_hyd.max_row, 3, freeze_cell="A2")
    _auto_fit_openpyxl_ws(ws_hyd)

    # Sheet 5: Borehole_Log
    ws_bh = wb.create_sheet("Borehole_Log")
    ws_bh.append(["Support", "From_m", "To_m", "Soil_Rock_Type", "SPT_N", "Unit_Weight_kN_m3", "Phi_deg", "Cohesion_kPa", "SBC_kPa", "RQD_pct", "GWT_m"])
    for b in bh_layers:
        ws_bh.append([
            b.get("support", "All"),
            b.get("from_m"),
            b.get("to_m"),
            b.get("type", ""),
            b.get("spt_n"),
            b.get("gam"),
            b.get("phi"),
            b.get("c"),
            b.get("sbc"),
            b.get("rqd"),
            b.get("gwt"),
        ])
    _style_openpyxl_table(ws_bh, 1, max(2, ws_bh.max_row), 11, freeze_cell="A2")
    _auto_fit_openpyxl_ws(ws_bh)

    # Sheet 6: Custom_Rates
    ws_rt = wb.create_sheet("Custom_Rates")
    ws_rt.append(["Item_Code", "Description", "Unit", "Rate_INR", "SOR_Source"])
    if custom_rates.get("sor_source"):
        ws_rt.append(["SOR_REFERENCE", custom_rates["sor_source"], "-", "", custom_rates["sor_source"]])
    for code, rate in (custom_rates.get("ov") or {}).items():
        ws_rt.append([code, code, "-", rate, custom_rates.get("sor_source", "")])
    _style_openpyxl_table(ws_rt, 1, max(2, ws_rt.max_row), 5, freeze_cell="A2")
    _auto_fit_openpyxl_ws(ws_rt)

    # Sheet 7: Source_Provenance (if files were used or extra tables captured)
    ws_pr = wb.create_sheet("Source_Provenance")
    ws_pr.append(["Field / Item", "Extracted Source", "Notes"])
    if source_files:
        ws_pr.append(["Source Uploaded Files", ", ".join(source_files), "Merged deterministically into standardized workbook"])
    for k, src in sorted(provenance.items()):
        ws_pr.append([k, src, ""])
    if extra_tables:
        ws_pr.append(["", "", ""])
        ws_pr.append(["Captured Source Tables", f"{len(extra_tables)} table(s)", "First preview rows archived in workbook"])
    _style_openpyxl_table(ws_pr, 1, max(2, ws_pr.max_row), 3, freeze_cell="A2")
    _auto_fit_openpyxl_ws(ws_pr)

    wb.save(out_path)
    wb.close()

    art = _build_artifact_descriptor(
        out_path,
        fmt="xlsx",
        title=f"{proj_name} — Standardized Bridge Input (.xlsx)",
        description=f"Multi-sheet re-uploadable Bridge Input Workbook (7 sheets · {len(survey_pts)} survey pts · {len(bh_layers)} borehole strata).",
        kind="bridge_input",
        can_apply_to_design=True,
    )
    return {"ok": True, "artifact": art, "summary": art["description"]}


# ==============================================================================
# 6. UNIVERSAL ANY-DOCUMENT CREATOR (.DOCX, .PDF, .XLSX, .CSV, .MD, .TXT, .JSON, .HTML, .DXF)
# ==============================================================================


def _render_docx_document(out_path: Path, spec: dict[str, Any]) -> None:
    import docx
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    doc = docx.Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.8)
        sec.right_margin = Inches(0.8)

    consultant = str(spec.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD").strip()
    title = str(spec.get("title") or "Engineering Document").strip()
    subtitle = str(spec.get("subtitle") or "").strip()
    client = str(spec.get("client_name") or "").strip()
    meta = dict(spec.get("metadata") or {})
    if client and "Client" not in meta:
        meta["Client"] = client
    meta.setdefault("Date", _dt.date.today().strftime("%d-%b-%Y"))
    meta.setdefault("Prepared By", consultant)

    def _shade_cell(cell: Any, fill_hex: str) -> None:
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), fill_hex)
        tcPr.append(shd)

    # Top Firm Banner
    firm_logo, firm_addr = branding_for(consultant)
    if firm_logo:
        try:
            doc.add_paragraph().add_run().add_picture(str(firm_logo), height=Inches(0.75))
        except Exception:
            pass
    p_firm = doc.add_paragraph()
    p_firm.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_firm.paragraph_format.space_after = Pt(2)
    r_firm = p_firm.add_run(consultant.upper())
    r_firm.bold = True
    r_firm.font.size = Pt(13)
    r_firm.font.color.rgb = RGBColor(0x1E, 0x3A, 0x5F)

    p_tag = doc.add_paragraph()
    p_tag.paragraph_format.space_after = Pt(8)
    r_tag = p_tag.add_run(firm_addr or "Civil & Bridge Engineering Consultancy")
    r_tag.font.size = Pt(8.5)
    r_tag.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    # Document Title
    p_t = doc.add_paragraph()
    p_t.paragraph_format.space_before = Pt(4)
    p_t.paragraph_format.space_after = Pt(3)
    r_t = p_t.add_run(title)
    r_t.bold = True
    r_t.font.size = Pt(16)
    r_t.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    if subtitle:
        p_s = doc.add_paragraph()
        p_s.paragraph_format.space_after = Pt(8)
        r_s = p_s.add_run(subtitle)
        r_s.italic = True
        r_s.font.size = Pt(10.5)
        r_s.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    # Metadata box
    if meta:
        mt = doc.add_table(rows=len(meta), cols=2)
        mt.style = "Table Grid"
        mt.alignment = WD_TABLE_ALIGNMENT.CENTER
        for ri, (mk, mv) in enumerate(meta.items()):
            c0, c1 = mt.rows[ri].cells[0], mt.rows[ri].cells[1]
            c0.text = str(mk)
            c1.text = str(mv)
            _shade_cell(c0, "EEF2F6")
            if c0.paragraphs and c0.paragraphs[0].runs:
                c0.paragraphs[0].runs[0].bold = True
                c0.paragraphs[0].runs[0].font.size = Pt(9.5)
            if c1.paragraphs and c1.paragraphs[0].runs:
                c1.paragraphs[0].runs[0].font.size = Pt(9.5)
        doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # Structured Sections
    sections = spec.get("sections") or []
    if not sections and spec.get("raw_content"):
        sections = [{"heading": "", "paragraphs": str(spec["raw_content"]).splitlines()}]

    for sec_obj in sections:
        if not isinstance(sec_obj, dict):
            continue
        hd = str(sec_obj.get("heading") or "").strip()
        if hd:
            p_h = doc.add_paragraph()
            p_h.paragraph_format.space_before = Pt(10)
            p_h.paragraph_format.space_after = Pt(4)
            r_h = p_h.add_run(hd)
            r_h.bold = True
            r_h.font.size = Pt(12)
            r_h.font.color.rgb = RGBColor(0x1E, 0x3A, 0x5F)

        for para in sec_obj.get("paragraphs") or []:
            ptxt = str(para or "").strip()
            if ptxt:
                p = doc.add_paragraph(ptxt)
                p.paragraph_format.space_after = Pt(4)
                for r in p.runs:
                    r.font.size = Pt(10)

        for bul in sec_obj.get("bullets") or []:
            btxt = str(bul or "").strip()
            if btxt:
                p = doc.add_paragraph(btxt, style="List Bullet")
                p.paragraph_format.space_after = Pt(2)
                for r in p.runs:
                    r.font.size = Pt(9.8)

        callout = str(sec_obj.get("callout") or "").strip()
        if callout:
            ct = doc.add_table(rows=1, cols=1)
            ct.style = "Table Grid"
            cc = ct.rows[0].cells[0]
            cc.text = callout
            _shade_cell(cc, "FEF3C7")
            for r in cc.paragraphs[0].runs:
                r.font.size = Pt(9.5)
                r.bold = True
            doc.add_paragraph().paragraph_format.space_after = Pt(3)

        tbl = sec_obj.get("table")
        if isinstance(tbl, dict) and tbl.get("headers"):
            hdrs = [str(x) for x in tbl["headers"]]
            rows = tbl.get("rows") or []
            dt = doc.add_table(rows=1 + len(rows), cols=len(hdrs))
            dt.style = "Table Grid"
            dt.alignment = WD_TABLE_ALIGNMENT.CENTER
            for ci, htxt in enumerate(hdrs):
                cell = dt.rows[0].cells[ci]
                cell.text = htxt
                _shade_cell(cell, "1E3A5F")
                for r in cell.paragraphs[0].runs:
                    r.bold = True
                    r.font.size = Pt(9)
                    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            for ri, rdata in enumerate(rows, 1):
                for ci in range(len(hdrs)):
                    cell = dt.rows[ri].cells[ci]
                    cell.text = str(rdata[ci] if ci < len(rdata) and rdata[ci] is not None else "")
                    if ri % 2 == 0:
                        _shade_cell(cell, "F8FAFC")
                    for r in cell.paragraphs[0].runs:
                        r.font.size = Pt(8.8)
            doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # Sign-off footer
    signoff = str(spec.get("signoff") or f"Prepared by {consultant}").strip()
    if signoff:
        p_sf = doc.add_paragraph()
        p_sf.paragraph_format.space_before = Pt(14)
        r_sf = p_sf.add_run(signoff)
        r_sf.bold = True
        r_sf.font.size = Pt(9.5)
        r_sf.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

    for sec in doc.sections:
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        fr = fp.add_run(f"{consultant} · {title}")
        fr.font.size = Pt(8)
        fr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    doc.save(out_path)


def _render_pdf_document(out_path: Path, spec: dict[str, Any]) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    consultant = str(spec.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD").strip()
    title = str(spec.get("title") or "Engineering Document").strip()
    subtitle = str(spec.get("subtitle") or "").strip()
    meta = dict(spec.get("metadata") or {})
    if spec.get("client_name") and "Client" not in meta:
        meta["Client"] = str(spec["client_name"])
    meta.setdefault("Date", _dt.date.today().strftime("%d-%b-%Y"))
    meta.setdefault("Prepared By", consultant)

    def _xml_esc(s: Any) -> str:
        return (
            str(s if s is not None else "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    styles = getSampleStyleSheet()
    st_firm = ParagraphStyle("FirmHdr", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11, textColor=colors.HexColor("#1E3A5F"), spaceAfter=2)
    st_tag = ParagraphStyle("FirmTag", parent=styles["Normal"], fontName="Helvetica", fontSize=8, textColor=colors.HexColor("#64748B"), spaceAfter=8)
    st_title = ParagraphStyle("DocTitle", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=colors.HexColor("#0F172A"), spaceAfter=4)
    st_sub = ParagraphStyle("DocSub", parent=styles["Normal"], fontName="Helvetica-Oblique", fontSize=10, textColor=colors.HexColor("#334155"), spaceAfter=8)
    st_h2 = ParagraphStyle("SecH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=colors.HexColor("#1E3A5F"), spaceBefore=10, spaceAfter=4)
    st_body = ParagraphStyle("BodyTxt", parent=styles["Normal"], fontName="Helvetica", fontSize=9.3, leading=13, textColor=colors.HexColor("#0F172A"), spaceAfter=4)
    st_bul = ParagraphStyle("BulTxt", parent=styles["Normal"], fontName="Helvetica", fontSize=9.2, leading=12.8, leftIndent=12, bulletIndent=4, textColor=colors.HexColor("#0F172A"), spaceAfter=2.5)
    st_th = ParagraphStyle("TblHdr", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.3, leading=10.5, textColor=colors.white)
    st_td = ParagraphStyle("TblCell", parent=styles["Normal"], fontName="Helvetica", fontSize=8.2, leading=10.5, textColor=colors.HexColor("#0F172A"))
    st_call = ParagraphStyle("Callout", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=9.0, leading=12.5, textColor=colors.HexColor("#78350F"))

    firm_logo, firm_addr = branding_for(consultant)
    story: list[Any] = []
    if firm_logo:
        try:
            from PIL import Image as _PILImage
            from reportlab.platypus import Image as _RLImage
            with _PILImage.open(firm_logo) as _im:
                _lw, _lh = _im.size
            _lg = _RLImage(str(firm_logo), width=18 * mm * _lw / _lh, height=18 * mm)
            _lg.hAlign = "LEFT"
            story += [_lg, Spacer(1, 2 * mm)]
        except Exception:
            pass
    story += [
        Paragraph(_xml_esc(consultant.upper()), st_firm),
        Paragraph(_xml_esc(firm_addr or "Civil & Bridge Engineering Consultancy"), st_tag),
        Paragraph(_xml_esc(title), st_title),
    ]
    if subtitle:
        story.append(Paragraph(_xml_esc(subtitle), st_sub))

    avail_w = A4[0] - 32 * mm

    if meta:
        m_rows = [[Paragraph(f"<b>{_xml_esc(k)}</b>", st_td), Paragraph(_xml_esc(v), st_td)] for k, v in meta.items()]
        mt = Table(m_rows, colWidths=[avail_w * 0.28, avail_w * 0.72])
        mt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF2F6")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.extend([mt, Spacer(1, 6)])

    sections = spec.get("sections") or []
    if not sections and spec.get("raw_content"):
        sections = [{"heading": "", "paragraphs": str(spec["raw_content"]).splitlines()}]

    for sec_obj in sections:
        if not isinstance(sec_obj, dict):
            continue
        hd = str(sec_obj.get("heading") or "").strip()
        if hd:
            story.append(Paragraph(_xml_esc(hd), st_h2))
        for para in sec_obj.get("paragraphs") or []:
            ptxt = str(para or "").strip()
            if ptxt:
                story.append(Paragraph(_xml_esc(ptxt), st_body))
        for bul in sec_obj.get("bullets") or []:
            btxt = str(bul or "").strip()
            if btxt:
                story.append(Paragraph(f"&bull;&nbsp;{_xml_esc(btxt)}", st_bul))
        callout = str(sec_obj.get("callout") or "").strip()
        if callout:
            ct = Table([[Paragraph(_xml_esc(callout), st_call)]], colWidths=[avail_w])
            ct.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#D97706")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.extend([Spacer(1, 3), ct, Spacer(1, 5)])

        tbl = sec_obj.get("table")
        if isinstance(tbl, dict) and tbl.get("headers"):
            hdrs = [str(x) for x in tbl["headers"]]
            rows = tbl.get("rows") or []
            n_c = max(1, len(hdrs))
            t_data = [[Paragraph(_xml_esc(h), st_th) for h in hdrs]]
            for rdata in rows:
                t_data.append([Paragraph(_xml_esc(rdata[ci] if ci < len(rdata) else ""), st_td) for ci in range(n_c)])
            col_w = [avail_w / n_c] * n_c
            t = Table(t_data, colWidths=col_w, repeatRows=1)
            t_style = [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
            for ri in range(2, len(t_data), 2):
                t_style.append(("BACKGROUND", (0, ri), (-1, ri), colors.HexColor("#F8FAFC")))
            t.setStyle(TableStyle(t_style))
            story.extend([Spacer(1, 3), t, Spacer(1, 6)])

    signoff = str(spec.get("signoff") or f"Prepared by {consultant}").strip()
    if signoff:
        story.extend([Spacer(1, 10), Paragraph(f"<b>{_xml_esc(signoff)}</b>", st_body)])

    def _on_page(canvas_obj: Any, doc_obj: Any) -> None:
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica", 7.8)
        canvas_obj.setFillColor(colors.HexColor("#64748B"))
        canvas_obj.drawString(16 * mm, 10 * mm, f"{consultant} · {title[:70]}")
        canvas_obj.drawRightString(A4[0] - 16 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas_obj.restoreState()

    pdf = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=title,
        author=consultant,
    )
    pdf.build(story, onFirstPage=_on_page, onLaterPages=_on_page)


def _render_xlsx_document(out_path: Path, spec: dict[str, Any]) -> None:
    wb = openpyxl.Workbook()
    sheets = spec.get("sheets") or []
    # Also convert sections with tables into sheets if `sheets` wasn't passed explicitly
    if not sheets:
        sec_sheets = []
        for idx, sec in enumerate(spec.get("sections") or [], 1):
            if isinstance(sec, dict) and isinstance(sec.get("table"), dict) and sec["table"].get("headers"):
                sname = re.sub(r"[:\\/?*\[\]]", "_", str(sec.get("heading") or f"Sheet_{idx}"))[:28].strip() or f"Sheet_{idx}"
                sec_sheets.append({
                    "name": sname,
                    "title": str(sec.get("heading") or spec.get("title") or ""),
                    "headers": sec["table"]["headers"],
                    "rows": sec["table"].get("rows") or [],
                })
        if sec_sheets:
            sheets = sec_sheets
        else:
            rows = [[str(p)] for sec in (spec.get("sections") or []) if isinstance(sec, dict) for p in (sec.get("paragraphs") or [])]
            if not rows and spec.get("raw_content"):
                rows = [[ln] for ln in str(spec["raw_content"]).splitlines()]
            sheets = [{"name": "Document", "title": str(spec.get("title") or "Report"), "headers": ["Content"], "rows": rows}]

    first = True
    used_names: set[str] = set()
    for si, sh in enumerate(sheets, 1):
        raw_sn = re.sub(r"[:\\/?*\[\]]", "_", str(sh.get("name") or f"Sheet_{si}")).strip()[:28] or f"Sheet_{si}"
        sn = raw_sn
        suf = 2
        while sn.lower() in used_names:
            sn = f"{raw_sn[:24]}_{suf}"
            suf += 1
        used_names.add(sn.lower())

        ws = wb.active if first else wb.create_sheet(sn)
        ws.title = sn
        first = False

        start_r = 1
        stitle = str(sh.get("title") or "").strip()
        if stitle:
            ws.cell(1, 1, stitle).font = _TITLE_FONT
            ws.cell(2, 1, f"{spec.get('consultant_name') or 'DESIGN LINE CONSULTANCY SERVICES PVT LTD'} · Generated {_dt.date.today().isoformat()}").font = _SUB_FONT
            start_r = 4

        hdrs = [str(h) for h in (sh.get("headers") or [])]
        rows = sh.get("rows") or []
        if hdrs:
            for ci, h in enumerate(hdrs, 1):
                ws.cell(start_r, ci, h)
            cur_r = start_r + 1
        else:
            cur_r = start_r

        for rdata in rows:
            if not isinstance(rdata, (list, tuple)):
                rdata = [rdata]
            for ci, val in enumerate(rdata, 1):
                ws.cell(cur_r, ci, val)
            cur_r += 1

        # Optional summary row with formulas
        sum_row = sh.get("summary_row")
        if isinstance(sum_row, list) and sum_row:
            for ci, val in enumerate(sum_row, 1):
                cell = ws.cell(cur_r, ci, val)
                cell.font = _BOLD_FONT
                cell.fill = _SUM_FILL
            cur_r += 1

        n_cols = max(len(hdrs), max((len(r) for r in rows if isinstance(r, (list, tuple))), default=1))
        if hdrs:
            _style_openpyxl_table(ws, start_r, max(start_r, cur_r - 1), n_cols, freeze_cell=f"A{start_r + 1}")
        _auto_fit_openpyxl_ws(ws)
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True

    wb.save(out_path)
    wb.close()


def _render_dxf_document(out_path: Path, spec: dict[str, Any]) -> None:
    import ezdxf

    doc = ezdxf.new("R2018")
    doc.header["$LWDISPLAY"] = 0
    msp = doc.modelspace()
    doc.layers.add("BORDER", color=7)
    doc.layers.add("TITLE_TEXT", color=7)
    doc.layers.add("GEOMETRY", color=3)
    doc.layers.add("NOTES", color=7)

    # A3 landscape frame in mm (420 x 297)
    msp.add_lwpolyline([(0, 0), (420, 0), (420, 297), (0, 297), (0, 0)], dxfattribs={"layer": "BORDER"})
    msp.add_lwpolyline([(10, 10), (410, 10), (410, 287), (10, 287), (10, 10)], dxfattribs={"layer": "BORDER"})
    # Title block bottom-right
    msp.add_lwpolyline([(290, 10), (410, 10), (410, 52), (290, 52), (290, 10)], dxfattribs={"layer": "BORDER"})

    consultant = str(spec.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD").strip()
    title = str(spec.get("title") or "ENGINEERING SKETCH / NOTE").strip()
    msp.add_text(consultant[:45], dxfattribs={"layer": "TITLE_TEXT", "height": 4.2 if len(consultant) <= 28 else 3.0, "insert": (294, 42)})
    _firm_addr = branding_for(consultant)[1]
    if _firm_addr:
        msp.add_text(_firm_addr.upper()[:60], dxfattribs={"layer": "NOTES", "height": 2.2, "insert": (294, 37)})
    msp.add_text(title[:48], dxfattribs={"layer": "TITLE_TEXT", "height": 3.2, "insert": (294, 30)})
    msp.add_text(f"DATE: {_dt.date.today().isoformat()}", dxfattribs={"layer": "NOTES", "height": 2.6, "insert": (294, 18)})

    # Draw custom DXF elements if supplied
    elems = spec.get("dxf_elements") or []
    for el in elems:
        if not isinstance(el, dict):
            continue
        tp = str(el.get("type") or "").lower()
        lyr = str(el.get("layer") or "GEOMETRY")
        if lyr not in doc.layers:
            doc.layers.add(lyr, color=3)
        if tp == "line" and len(el.get("start") or []) >= 2 and len(el.get("end") or []) >= 2:
            msp.add_line(tuple(el["start"][:2]), tuple(el["end"][:2]), dxfattribs={"layer": lyr})
        elif tp == "rect" and all(k in el for k in ("x", "y", "w", "h")):
            x, y, w, h = float(el["x"]), float(el["y"]), float(el["w"]), float(el["h"])
            msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)], dxfattribs={"layer": lyr})
        elif tp == "circle" and len(el.get("center") or []) >= 2 and el.get("r"):
            msp.add_circle(tuple(el["center"][:2]), float(el["r"]), dxfattribs={"layer": lyr})
        elif tp == "polyline" and isinstance(el.get("points"), list) and len(el["points"]) >= 2:
            pts = [(float(p[0]), float(p[1])) for p in el["points"] if isinstance(p, (list, tuple)) and len(p) >= 2]
            if len(pts) >= 2:
                msp.add_lwpolyline(pts, dxfattribs={"layer": lyr})
        elif tp == "text" and el.get("text"):
            pos = el.get("pos") or [20, 260]
            msp.add_text(str(el["text"])[:140], dxfattribs={"layer": lyr, "height": float(el.get("height") or 3.5), "insert": (float(pos[0]), float(pos[1]))})

    # Also print section notes cleanly on the sheet if provided
    y_cur = 272.0
    for sec in (spec.get("sections") or [])[:8]:
        if not isinstance(sec, dict) or y_cur < 65:
            break
        hd = str(sec.get("heading") or "").strip()
        if hd:
            msp.add_text(hd[:90], dxfattribs={"layer": "TITLE_TEXT", "height": 4.0, "insert": (20, y_cur)})
            y_cur -= 8.0
        for ln in list(sec.get("paragraphs") or []) + [f"- {b}" for b in (sec.get("bullets") or [])]:
            if y_cur < 62:
                break
            msp.add_text(str(ln)[:110], dxfattribs={"layer": "NOTES", "height": 2.8, "insert": (22, y_cur)})
            y_cur -= 5.8

    doc.saveas(out_path)


def create_any_document(
    payload: dict[str, Any],
    *,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Universal Document Creator for AI Copilot — generates downloadable Word/PDF/Excel/CSV/MD/TXT/JSON/HTML/DXF."""
    ensure_runtime_dirs()
    target_dir = out_dir or AI_DOCS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    fmt = str(payload.get("format") or "docx").strip().lower().lstrip(".")
    if fmt not in _ALLOWED_DOC_FORMATS:
        raise ValueError(f"Unsupported document format '{fmt}'. Allowed: {', '.join(_ALLOWED_DOC_FORMATS)}")

    title = str(payload.get("title") or "Engineering Document").strip()
    consultant = str(payload.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD").strip()
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_fname = str(payload.get("filename") or f"{title}_{stamp}")
    out_name = _sanitize_filename(raw_fname, default_stem=f"Document_{stamp}", ext=f".{fmt}")
    if (target_dir / out_name).exists():
        out_name = f"{Path(out_name).stem}_{uuid.uuid4().hex[:5]}.{fmt}"
    out_path = target_dir / out_name

    if fmt == "docx":
        _render_docx_document(out_path, payload)
    elif fmt == "pdf":
        _render_pdf_document(out_path, payload)
    elif fmt == "xlsx":
        _render_xlsx_document(out_path, payload)
    elif fmt == "dxf":
        _render_dxf_document(out_path, payload)
    elif fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        sheets = payload.get("sheets") or []
        if sheets and isinstance(sheets[0], dict):
            if sheets[0].get("headers"):
                w.writerow(sheets[0]["headers"])
            for r in sheets[0].get("rows") or []:
                w.writerow(r)
        else:
            first_tbl = next((s.get("table") for s in (payload.get("sections") or []) if isinstance(s, dict) and s.get("table")), None)
            if first_tbl:
                if first_tbl.get("headers"):
                    w.writerow(first_tbl["headers"])
                for r in first_tbl.get("rows") or []:
                    w.writerow(r)
            else:
                w.writerow(["Line"])
                for ln in str(payload.get("raw_content") or title).splitlines():
                    w.writerow([ln])
        out_path.write_bytes(("\ufeff" + buf.getvalue()).encode("utf-8"))
    elif fmt == "json":
        obj = payload.get("json_data")
        if obj is None:
            raw_c = payload.get("raw_content")
            if isinstance(raw_c, str) and raw_c.strip().startswith(("{", "[")):
                obj = json.loads(raw_c)
            else:
                obj = {
                    "title": title,
                    "consultant": consultant,
                    "date": _dt.date.today().isoformat(),
                    "sections": payload.get("sections") or [],
                }
        out_path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    elif fmt == "md":
        if payload.get("raw_content") and not payload.get("sections"):
            md_txt = str(payload["raw_content"])
        else:
            parts = [f"# {title}", f"*{consultant} · {_dt.date.today().isoformat()}*", ""]
            if payload.get("subtitle"):
                parts.append(f"> {payload['subtitle']}\n")
            for sec in payload.get("sections") or []:
                if not isinstance(sec, dict):
                    continue
                if sec.get("heading"):
                    parts.append(f"## {sec['heading']}\n")
                for p in sec.get("paragraphs") or []:
                    parts.append(f"{p}\n")
                for b in sec.get("bullets") or []:
                    parts.append(f"- {b}")
                if sec.get("bullets"):
                    parts.append("")
                if sec.get("callout"):
                    parts.append(f"> **Note:** {sec['callout']}\n")
                tb = sec.get("table")
                if isinstance(tb, dict) and tb.get("headers"):
                    hdrs = [str(h) for h in tb["headers"]]
                    parts.append("| " + " | ".join(hdrs) + " |")
                    parts.append("| " + " | ".join(["---"] * len(hdrs)) + " |")
                    for r in tb.get("rows") or []:
                        parts.append("| " + " | ".join(str(r[i] if i < len(r) else "") for i in range(len(hdrs))) + " |")
                    parts.append("")
            md_txt = "\n".join(parts)
        out_path.write_text(md_txt, encoding="utf-8")
    elif fmt == "txt":
        if payload.get("raw_content") and not payload.get("sections"):
            txt = str(payload["raw_content"])
        else:
            parts = [consultant.upper(), "=" * len(consultant), title, "-" * len(title), ""]
            for sec in payload.get("sections") or []:
                if not isinstance(sec, dict):
                    continue
                if sec.get("heading"):
                    parts.append(f"\n{sec['heading']}\n{'-' * len(str(sec['heading']))}")
                for p in sec.get("paragraphs") or []:
                    parts.append(str(p))
                for b in sec.get("bullets") or []:
                    parts.append(f"  * {b}")
                tb = sec.get("table")
                if isinstance(tb, dict) and tb.get("headers"):
                    parts.append(" | ".join(str(h) for h in tb["headers"]))
                    for r in tb.get("rows") or []:
                        parts.append(" | ".join(str(c) for c in r))
            txt = "\n".join(parts)
        out_path.write_text(txt, encoding="utf-8")
    elif fmt == "html":
        if payload.get("raw_content") and "<html" in str(payload["raw_content"]).lower():
            html_out = str(payload["raw_content"])
        else:
            import html as _h

            sec_html = []
            for sec in payload.get("sections") or []:
                if not isinstance(sec, dict):
                    continue
                if sec.get("heading"):
                    sec_html.append(f"<h2>{_h.escape(str(sec['heading']))}</h2>")
                for p in sec.get("paragraphs") or []:
                    sec_html.append(f"<p>{_h.escape(str(p))}</p>")
                if sec.get("bullets"):
                    sec_html.append("<ul>" + "".join(f"<li>{_h.escape(str(b))}</li>" for b in sec["bullets"]) + "</ul>")
                if sec.get("callout"):
                    sec_html.append(f"<div class='callout'>{_h.escape(str(sec['callout']))}</div>")
                tb = sec.get("table")
                if isinstance(tb, dict) and tb.get("headers"):
                    ths = "".join(f"<th>{_h.escape(str(h))}</th>" for h in tb["headers"])
                    trs = "".join(
                        "<tr>" + "".join(f"<td>{_h.escape(str(r[i] if i < len(r) else ''))}</td>" for i in range(len(tb["headers"]))) + "</tr>"
                        for r in (tb.get("rows") or [])
                    )
                    sec_html.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>")
            if not sec_html and payload.get("raw_content"):
                sec_html.append(f"<pre>{_h.escape(str(payload['raw_content']))}</pre>")
            html_out = (
                "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
                f"<title>{_h.escape(title)}</title>"
                "<style>body{font-family:Segoe UI,Arial,sans-serif;max-width:920px;margin:28px auto;padding:0 24px;color:#0f172a;line-height:1.55}"
                ".hdr{border-bottom:2px solid #1e3a5f;padding-bottom:10px;margin-bottom:18px}.firm{font-weight:800;color:#1e3a5f;font-size:15px}"
                "h1{margin:6px 0 4px;font-size:22px}h2{color:#1e3a5f;font-size:15px;margin-top:20px;border-bottom:1px solid #e2e8f0;padding-bottom:4px}"
                "table{width:100%;border-collapse:collapse;margin:10px 0;font-size:13px}th{background:#1e3a5f;color:#fff;text-align:left;padding:7px 9px}"
                "td{border:1px solid #cbd5e1;padding:6px 9px}tr:nth-child(even) td{background:#f8fafc}"
                ".callout{background:#fef3c7;border-left:4px solid #d97706;padding:10px 12px;margin:10px 0;font-weight:600}"
                "@media print{body{margin:0;max-width:none}}</style></head><body>"
                f"<div class='hdr'><div class='firm'>{_h.escape(consultant.upper())}</div>"
                f"{'<div>' + _h.escape(branding_for(consultant)[1]) + '</div>' if branding_for(consultant)[1] else ''}<h1>{_h.escape(title)}</h1>"
                f"<div>{_h.escape(str(payload.get('subtitle') or ''))}</div></div>"
                f"{''.join(sec_html)}</body></html>"
            )
        out_path.write_text(html_out, encoding="utf-8")

    art = _build_artifact_descriptor(
        out_path,
        fmt=fmt,
        title=title,
        description=f"{fmt.upper()} document generated ({round(out_path.stat().st_size / 1024.0, 1)} KB).",
        kind="document",
        can_apply_to_design=False,
    )
    return {"ok": True, "artifact": art, "summary": f"Created {out_name} ({art['size_kb']} KB)."}


def resolve_artifact_path(filename: str) -> tuple[Path, str]:
    """Safely resolve a downloadable file inside AI_DOCS_DIR (prevents path traversal)."""
    clean = Path(str(filename or "")).name
    if not clean or clean in (".", "..") or "/" in filename or "\\" in filename:
        raise FileNotFoundError("Invalid artifact filename.")
    p = (AI_DOCS_DIR / clean).resolve()
    if AI_DOCS_DIR.resolve() not in p.parents or not p.is_file():
        raise FileNotFoundError(f"Artifact '{clean}' not found.")
    mime = _MIME_BY_EXT.get(p.suffix.lower(), "application/octet-stream")
    return p, mime


def list_generated_artifacts(limit: int = 30) -> list[dict[str, Any]]:
    ensure_runtime_dirs()
    if not AI_DOCS_DIR.exists():
        return []
    files = sorted([p for p in AI_DOCS_DIR.iterdir() if p.is_file()], key=lambda x: x.stat().st_mtime, reverse=True)
    out = []
    for p in files[:limit]:
        ext = p.suffix.lower().lstrip(".")
        out.append({
            "artifact_id": p.stem,
            "filename": p.name,
            "format": ext,
            "size_kb": round(p.stat().st_size / 1024.0, 1),
            "download_url": f"/api/copilot/artifacts/{p.name}",
            "static_url": f"/gfc-sheets/ai_docs/{p.name}",
            "created_at": p.stat().st_mtime,
        })
    return out
