# -*- coding: utf-8 -*-
"""K-142 Learnable & Reusable Bridge Drawing Style Library Manager (`style_profile_manager.py`).

Allows the `bridge-gfc-suite` skill (in Antigravity, Claude Code, or any agentic runtime) to:
  1. `learn` a Named Drawing Style Profile directly from user-provided sample bridge drawings
     (`.pdf`, `.dxf`, `.lsp`, `.png`/`.jpg`, or a folder of sample sheets) and permanently save it
     under `<SKILL_DIR>/styles/<style_id>/style_profile.json` + `reference_sheet.png` + `STYLE_INDEX.json`.
  2. `list`, `show`, and `set-default` saved styles.
  3. Provide `load_style_profile(style_id)` to `compose_bridge_lsp_sheet.py` and `build_psc_gfc_pack.py`
     so the user can request ANY bridge drawing in ANY saved style on command!
"""
from __future__ import annotations

import argparse
import collections
import copy
import json
import math
import re
import shutil
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
STYLES_DIR = SKILL_DIR / "styles"
INDEX_PATH = STYLES_DIR / "STYLE_INDEX.json"

ISO_PAPERS = [
    ("A0", 1189.0, 841.0),
    ("A1", 841.0, 594.0),
    ("A2", 594.0, 420.0),
    ("A3", 420.0, 297.0),
    ("A4", 297.0, 210.0),
]


def _slugify(raw: str) -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", (raw or "").strip().lower()).strip("_")
    return s or "custom_bridge_style"


def _snap_paper(w_mm: float, h_mm: float) -> tuple[str, float, float]:
    wl, hl = (w_mm, h_mm) if w_mm >= h_mm else (h_mm, w_mm)
    for name, pw, ph in ISO_PAPERS:
        if abs(wl - pw) <= 22.0 and abs(hl - ph) <= 22.0:
            return name, pw, ph
    return "CUSTOM", round(wl, 1), round(hl, 1)


def load_index() -> dict[str, Any]:
    if INDEX_PATH.is_file():
        return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    return {"schema_version": "1.0", "active_default_style": "design_line_consultant_a1", "styles": {}}


def save_index(idx: dict[str, Any]) -> None:
    STYLES_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(idx, indent=2), encoding="utf-8")


def load_style_profile(style_id: str | None = None) -> dict[str, Any]:
    """Load requested saved style profile (or `active_default_style` when omitted)."""
    idx = load_index()
    sid = (style_id or "").strip() or str(idx.get("active_default_style") or "design_line_consultant_a1")
    meta = (idx.get("styles") or {}).get(sid)
    if meta:
        p = STYLES_DIR / str(meta.get("profile_path") or f"{sid}/style_profile.json")
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    direct = STYLES_DIR / sid / "style_profile.json"
    if direct.is_file():
        return json.loads(direct.read_text(encoding="utf-8"))
    available = ", ".join(sorted((idx.get("styles") or {}).keys()))
    raise FileNotFoundError(f"Saved drawing style '{sid}' not found. Available styles: [{available}]")


def _base_template_profile(layout_type: str = "bottom_strip") -> dict[str, Any]:
    """Start from a clean canonical template matching the detected titleblock topology."""
    ref_id = "irc_morth_right_strip_a1" if layout_type == "right_strip" else "design_line_consultant_a1"
    ref_p = STYLES_DIR / ref_id / "style_profile.json"
    if ref_p.is_file():
        return copy.deepcopy(json.loads(ref_p.read_text(encoding="utf-8")))
    return {
        "sheet": {"paper_name": "A1", "width_mm": 841.0, "height_mm": 594.0},
        "titleblock": {"layout_type": layout_type},
        "layers": {},
        "typography": {"style_name": "DL_ROMANS", "font_file": "romans.shx", "dim_txt_h_mm": 2.3},
        "dimensions": {"arrow_type": "closed_filled", "dimasz_mm": 2.4},
        "bar_callouts": {"bubble_shape": "circle", "bubble_radius_mm": 3.4, "leader_style": "comb_orthogonal"},
        "bbs_schedule": {"title": "BAR BENDING SCHEDULE (IS:2502)", "draw_vector_shape": True},
    }


def _apply_sheet_geometry(prof: dict[str, Any], w_mm: float, h_mm: float, layout_type: str, border_in_mm: list[float] | None = None) -> None:
    pname, pw, ph = _snap_paper(w_mm, h_mm)
    sx = pw / 841.0
    sy = ph / 594.0
    x0, y0, x1, y1 = border_in_mm if border_in_mm else [round(8.0 * sx, 1), round(10.0 * sy, 1), round(pw - 8.0 * sx, 1), round(ph - 9.0 * sy, 1)]
    prof["sheet"] = {
        "paper_name": pname,
        "width_mm": pw,
        "height_mm": ph,
        "outer_border_rect_mm": [round(max(1.5, x0 - 5.0 * sx), 1), round(max(2.0, y0 - 4.0 * sy), 1), round(min(pw - 1.5, x1 + 5.0 * sx), 1), round(min(ph - 2.0, y1 + 4.0 * sy), 1)],
        "inner_border_rect_mm": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
    }
    if layout_type == "right_strip":
        split_x = round(x1 - 235.0 * sx, 1)
        tb_h = round(108.0 * sy, 1)
        prof["sheet"]["working_views_rect_mm"] = [round(x0 + 6.0 * sx, 1), round(y0 + 6.0 * sy, 1), round(split_x - 8.0 * sx, 1), round(y1 - 6.0 * sy, 1)]
        prof["sheet"]["schedule_and_notes_rect_mm"] = [split_x, round(y0 + tb_h, 1), round(x1, 1), round(y1, 1)]
        prof["titleblock"] = {"layout_type": "right_strip", "bbox_mm": [split_x, round(y0, 1), round(x1, 1), round(y0 + tb_h, 1)], "tower_x_split_mm": split_x}
    elif layout_type == "corner_box":
        box_w = round(250.0 * sx, 1)
        box_h = round(82.0 * sy, 1)
        split_x = round(x1 - box_w, 1)
        prof["sheet"]["working_views_rect_mm"] = [round(x0 + 6.0 * sx, 1), round(y0 + 6.0 * sy, 1), round(split_x - 8.0 * sx, 1), round(y1 - 6.0 * sy, 1)]
        prof["sheet"]["schedule_and_notes_rect_mm"] = [split_x, round(y0 + box_h + 4.0 * sy, 1), round(x1, 1), round(y1 - 6.0 * sy, 1)]
        prof["titleblock"] = {"layout_type": "corner_box", "bbox_mm": [split_x, round(y0, 1), round(x1, 1), round(y0 + box_h, 1)]}
    else:
        tb_top = round(y0 + 42.0 * sy, 1)
        sched_x = round(x1 - 265.0 * sx, 1)
        prof["sheet"]["working_views_rect_mm"] = [round(x0 + 6.0 * sx, 1), round(tb_top + 6.0 * sy, 1), round(sched_x - 8.0 * sx, 1), round(y1 - 6.0 * sy, 1)]
        prof["sheet"]["schedule_and_notes_rect_mm"] = [sched_x, round(tb_top + 6.0 * sy, 1), round(x1 - 5.0 * sx, 1), round(y1 - 6.0 * sy, 1)]
        cols = [round(x0 + f * (x1 - x0), 1) for f in (0.0, 0.20, 0.42, 0.64, 0.83, 1.0)]
        prof["titleblock"] = {
            "layout_type": "bottom_strip",
            "bbox_mm": [round(x0, 1), round(y0, 1), round(x1, 1), tb_top],
            "columns_x_mm": cols,
            "cell_roles": ["revisions_table", "project_and_client", "consultant_brand", "signoff_drawn_checked_approved", "drawing_title_scale_and_number"],
        }


def _extract_from_pdf(pdf_path: Path, out_dir: Path) -> dict[str, Any]:
    try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
        import pymupdf as fitz
    except ImportError:
        import fitz

    doc = fitz.open(str(pdf_path))
    page = doc[0]
    pt_to_mm = 25.4 / 72.0
    w_mm = page.rect.width * pt_to_mm
    h_mm = page.rect.height * pt_to_mm
    if w_mm < h_mm:
        w_mm, h_mm = h_mm, w_mm

    drawings = page.get_drawings()
    bottom_segs = 0
    right_segs = 0
    corner_segs = 0
    circle_radii: list[float] = []
    stroke_colors: collections.Counter[str] = collections.Counter()
    widths_mm: list[float] = []
    large_rects: list[tuple[float, float, float, float]] = []

    for d in drawings:
        col = d.get("color")
        if col and len(col) >= 3:
            hx = "#{:02x}{:02x}{:02x}".format(int(col[0] * 255), int(col[1] * 255), int(col[2] * 255))
            stroke_colors[hx] += 1
        lw = float(d.get("width") or 0.0) * pt_to_mm
        if 0.02 <= lw <= 1.5:
            widths_mm.append(lw)
        r = d.get("rect")
        if r:
            rw = r.width * pt_to_mm
            rh = r.height * pt_to_mm
            cx = r.x0 * pt_to_mm
            cy_cad = (page.rect.height - r.y1) * pt_to_mm
            if rw > 0.85 * w_mm and rh > 0.85 * h_mm:
                large_rects.append((round(cx, 1), round(cy_cad, 1), round(r.x1 * pt_to_mm, 1), round((page.rect.height - r.y0) * pt_to_mm, 1)))
            # Detect small circular bar-mark bubbles (diameter ~4.2 to 10.5 mm, aspect ~1:1)
            if 4.0 <= rw <= 11.0 and 4.0 <= rh <= 11.0 and abs(rw - rh) <= 1.2:
                circle_radii.append(0.25 * (rw + rh))
            # Classify titleblock density zones
            if cy_cad < 0.14 * h_mm and cx < 0.55 * w_mm and (rw > 18.0 or rh > 8.0):
                bottom_segs += 1
            if cx > 0.70 * w_mm and cy_cad > 0.25 * h_mm and (rw > 18.0 or rh > 8.0):
                right_segs += 1
            if cx > 0.65 * w_mm and cy_cad < 0.22 * h_mm and (rw > 18.0 or rh > 8.0):
                corner_segs += 1

    # Heuristic layout classification
    if bottom_segs >= 8:
        layout_type = "bottom_strip"
    elif right_segs >= 12 and bottom_segs < 5:
        layout_type = "right_strip"
    elif corner_segs >= 6:
        layout_type = "corner_box"
    else:
        layout_type = "bottom_strip"

    ocg_names = [v.get("name", "") for v in (doc.get_ocgs() or {}).values() if v.get("name")]

    # Render visual reference PNGs so AI Vision can inspect the exact sample anytime
    out_dir.mkdir(parents=True, exist_ok=True)
    pix = page.get_pixmap(dpi=140, alpha=False)
    pix.save(str(out_dir / "reference_sheet.png"))

    # Crop titleblock region for crisp inspection
    if layout_type == "bottom_strip":
        clip = fitz.Rect(0, page.rect.height * 0.84, page.rect.width, page.rect.height)
    else:
        clip = fitz.Rect(page.rect.width * 0.66, page.rect.height * 0.65, page.rect.width, page.rect.height)
    tb_pix = page.get_pixmap(dpi=200, clip=clip, alpha=False)
    tb_pix.save(str(out_dir / "reference_titleblock.png"))
    doc.close()

    inner_b = sorted(large_rects, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))[0] if large_rects else None
    hex_cnt = sum(1 for d in drawings if len(d.get("items") or []) in (6, 7) and d.get("rect") and 4.0 <= d["rect"].width * pt_to_mm <= 11.5)
    bub_shape = "hexagon" if hex_cnt > max(3, len(circle_radii)) else "circle"
    return {
        "w_mm": w_mm,
        "h_mm": h_mm,
        "layout_type": layout_type,
        "inner_border": list(inner_b) if inner_b else None,
        "bubble_shape": bub_shape,
        "bubble_radius_mm": round(statistics.median(circle_radii), 2) if circle_radii else 3.4,
        "circle_count": len(circle_radii),
        "hex_count": hex_cnt,
        "dominant_colors": [c for c, _ in stroke_colors.most_common(6)],
        "median_lw_mm": round(statistics.median(widths_mm), 3) if widths_mm else 0.18,
        "ocg_layers": ocg_names[:30],
    }


def _extract_from_dxf(dxf_path: Path, out_dir: Path) -> dict[str, Any]:
    import ezdxf

    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()
    xs: list[float] = []
    ys: list[float] = []
    circle_radii: list[float] = []
    hex_count = 0
    pill_count = 0
    bottom_segs = 0
    right_segs = 0
    seg_mids: list[tuple[float, float]] = []

    for e in msp:
        tp = e.dxftype()
        if tp == "LINE":
            s, t = e.dxf.start, e.dxf.end
            xs.extend([float(s.x), float(t.x)])
            ys.extend([float(s.y), float(t.y)])
            seg_mids.append((0.5 * (float(s.x) + float(t.x)), 0.5 * (float(s.y) + float(t.y))))
        elif tp == "LWPOLYLINE":
            pts = [(float(p[0]), float(p[1])) for p in e.get_points("xy")]
            if pts:
                px = [p[0] for p in pts]
                py = [p[1] for p in pts]
                xs.extend(px)
                ys.extend(py)
                pw, ph = max(px) - min(px), max(py) - min(py)
                seg_mids.append((0.5 * (min(px) + max(px)), 0.5 * (min(py) + max(py))))
                if e.closed and len(pts) == 6 and 4.0 <= pw <= 12.0 and 4.0 <= ph <= 12.0:
                    hex_count += 1
                elif e.closed and len(pts) == 4 and 6.0 <= pw <= 14.0 and 3.5 <= ph <= 9.0:
                    pill_count += 1
        elif tp == "CIRCLE":
            r = float(e.dxf.radius)
            if 1.8 <= r <= 6.0:
                circle_radii.append(r)

    w_mm = (max(xs) - min(xs)) if xs else 841.0
    h_mm = (max(ys) - min(ys)) if ys else 594.0
    x0 = min(xs) if xs else 0.0
    y0 = min(ys) if ys else 0.0

    for mx_raw, my_raw in seg_mids:
        mx = mx_raw - x0
        my = my_raw - y0
        if my < 0.14 * h_mm and mx < 0.55 * w_mm:
            bottom_segs += 1
        if mx > 0.70 * w_mm and my > 0.25 * h_mm:
            right_segs += 1

    layout_type = "right_strip" if (right_segs > bottom_segs * 1.5 and right_segs >= 12) else "bottom_strip"
    dxf_layers: dict[str, Any] = {}
    for lay in doc.layers:
        nm = str(lay.dxf.name)
        if nm in ("0", "Defpoints"):
            continue
        dxf_layers[nm] = {
            "aci": abs(int(lay.dxf.color)),
            "lw": max(9, int(lay.dxf.lineweight)) if int(lay.dxf.lineweight) > 0 else 18,
            "ltype": str(lay.dxf.linetype),
        }

    dim_txt = 2.3
    dim_asz = 2.4
    arrow_det = "closed_filled"
    for ds in doc.dimstyles:
        if float(ds.dxf.get("dimtxt", 0.0)) > 0:
            dim_txt = round(float(ds.dxf.dimtxt), 2)
        if float(ds.dxf.get("dimasz", 0.0)) > 0:
            dim_asz = round(float(ds.dxf.dimasz), 2)
        if "ARCHTICK" in str(ds.dxf.get("dimblk", "")).upper():
            arrow_det = "architectural_tick"

    bub_shape = "hexagon" if hex_count > max(2, len(circle_radii)) else ("pill_box" if pill_count > max(3, len(circle_radii)) else "circle")
    out_dir.mkdir(parents=True, exist_ok=True)
    return {
        "w_mm": w_mm,
        "h_mm": h_mm,
        "layout_type": layout_type,
        "inner_border": None,
        "bubble_shape": bub_shape,
        "bubble_radius_mm": round(statistics.median(circle_radii), 2) if circle_radii else 3.4,
        "arrow_type": arrow_det,
        "dxf_layers": dxf_layers,
        "dim_txt_h_mm": dim_txt,
        "dimasz_mm": dim_asz,
    }


def _extract_from_lsp(lsp_path: Path, out_dir: Path) -> dict[str, Any]:
    txt = lsp_path.read_text(encoding="utf-8", errors="replace")
    m_txt = re.search(r'"DIMTXT"\s+([0-9.]+)', txt, flags=re.IGNORECASE)
    m_asz = re.search(r'"DIMASZ"\s+([0-9.]+)', txt, flags=re.IGNORECASE)
    has_hex = bool(re.search(r"hexagon|dl-hex", txt, flags=re.IGNORECASE))
    layout_type = "right_strip" if "right_strip" in txt.lower() else "bottom_strip"
    out_dir.mkdir(parents=True, exist_ok=True)
    return {
        "w_mm": 841.0,
        "h_mm": 594.0,
        "layout_type": layout_type,
        "inner_border": None,
        "bubble_shape": "hexagon" if has_hex else "circle",
        "bubble_radius_mm": 3.4,
        "dim_txt_h_mm": float(m_txt.group(1)) if m_txt else 2.3,
        "dimasz_mm": float(m_asz.group(1)) if m_asz else 2.4,
    }


def learn_style_from_sample(
    sample_path: Path,
    style_id: str,
    display_name: str = "",
    *,
    layout_override: str = "auto",
    bubble_override: str = "auto",
    arrow_override: str = "auto",
    paper_override: str = "auto",
    set_default: bool = False,
) -> Path:
    """Inspect a sample bridge drawing (`.pdf`, `.dxf`, `.lsp`, `.png`/`.jpg`, or folder) and save a style profile."""
    sid = _slugify(style_id)
    out_dir = STYLES_DIR / sid
    out_dir.mkdir(parents=True, exist_ok=True)

    sources: list[Path] = []
    if sample_path.is_dir():
        for ext in ("*.pdf", "*.dxf", "*.lsp", "*.png", "*.jpg", "*.jpeg"):
            sources.extend(sorted(sample_path.glob(ext)))
        if not sources:
            raise FileNotFoundError(f"No supported sample drawings found inside folder: {sample_path}")
        primary = sources[0]
    else:
        if not sample_path.is_file():
            raise FileNotFoundError(f"Sample file not found: {sample_path}")
        primary = sample_path
        sources = [primary]

    ext = primary.suffix.lower()
    if ext == ".pdf":
        info = _extract_from_pdf(primary, out_dir)
    elif ext == ".dxf":
        info = _extract_from_dxf(primary, out_dir)
    elif ext == ".lsp":
        info = _extract_from_lsp(primary, out_dir)
    elif ext in (".png", ".jpg", ".jpeg"):
        shutil.copy2(primary, out_dir / "reference_sheet.png")
        w_img, h_img = 841.0, 594.0
        try:
            try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
                import pymupdf as fitz
            except ImportError:
                import fitz
            pix = fitz.Pixmap(str(primary))
            if pix.width > 0 and pix.height > 0:
                ratio = max(pix.width, pix.height) / min(pix.width, pix.height)
                if 1.35 <= ratio <= 1.50:
                    w_img, h_img = 841.0, 594.0
        except Exception:
            pass
        info = {"w_mm": w_img, "h_mm": h_img, "layout_type": "bottom_strip", "inner_border": None, "bubble_shape": "circle", "bubble_radius_mm": 3.4}
    else:
        raise ValueError(f"Unsupported sample drawing format '{ext}'. Provide .pdf, .dxf, .lsp, .png, or .jpg.")

    layout_type = info["layout_type"] if layout_override == "auto" else layout_override
    prof = _base_template_profile(layout_type)
    w_eff, h_eff = float(info["w_mm"]), float(info["h_mm"])
    if paper_override != "auto":
        pmap = {n: (w, h) for n, w, h in ISO_PAPERS}
        if paper_override.upper() in pmap:
            w_eff, h_eff = pmap[paper_override.upper()]
    _apply_sheet_geometry(prof, w_eff, h_eff, layout_type, info.get("inner_border") if paper_override == "auto" else None)

    prof["style_id"] = sid
    prof["display_name"] = display_name.strip() or f"Learned Bridge Style ({primary.stem})"
    prof["description"] = f"Learned from user sample '{primary.name}' ({prof['sheet']['paper_name']} {layout_type} layout)."
    prof["created_at"] = datetime.now(timezone.utc).isoformat()
    prof["source_samples"] = [p.name for p in sources[:10]]
    prof["extracted_diagnostics"] = {k: v for k, v in info.items() if k not in ("dxf_layers",)}

    prof["bar_callouts"]["bubble_shape"] = info.get("bubble_shape", "circle") if bubble_override == "auto" else bubble_override
    prof["bar_callouts"]["bubble_radius_mm"] = float(info.get("bubble_radius_mm") or 3.4)
    if arrow_override != "auto":
        prof["dimensions"]["arrow_type"] = arrow_override
    elif "arrow_type" in info:
        prof["dimensions"]["arrow_type"] = info["arrow_type"]
    if "dim_txt_h_mm" in info:
        prof["typography"]["dim_txt_h_mm"] = float(info["dim_txt_h_mm"])
    if "dimasz_mm" in info:
        prof["dimensions"]["dimasz_mm"] = float(info["dimasz_mm"])

    prof_path = out_dir / "style_profile.json"
    prof_path.write_text(json.dumps(prof, indent=2), encoding="utf-8")

    idx = load_index()
    idx.setdefault("styles", {})[sid] = {
        "style_id": sid,
        "display_name": prof["display_name"],
        "profile_path": f"{sid}/style_profile.json",
        "paper_name": prof["sheet"]["paper_name"],
        "titleblock_layout": layout_type,
        "bubble_shape": prof["bar_callouts"]["bubble_shape"],
        "created_at": prof["created_at"],
    }
    if set_default:
        idx["active_default_style"] = sid
    save_index(idx)
    return prof_path


def clone_style(source_id: str, new_id: str, display_name: str = "", *, paper_override: str = "auto", layout_override: str = "auto", bubble_override: str = "auto", arrow_override: str = "auto", set_default: bool = False) -> Path:
    """Create a new saved style by cloning & customizing an existing style profile."""
    src_prof = copy.deepcopy(load_style_profile(source_id))
    sid = _slugify(new_id)
    out_dir = STYLES_DIR / sid
    out_dir.mkdir(parents=True, exist_ok=True)
    layout_type = str(src_prof["titleblock"]["layout_type"]) if layout_override == "auto" else layout_override
    w_eff, h_eff = float(src_prof["sheet"]["width_mm"]), float(src_prof["sheet"]["height_mm"])
    if paper_override != "auto":
        pmap = {n: (w, h) for n, w, h in ISO_PAPERS}
        if paper_override.upper() in pmap:
            w_eff, h_eff = pmap[paper_override.upper()]
    if paper_override != "auto" or layout_override != "auto":
        _apply_sheet_geometry(src_prof, w_eff, h_eff, layout_type, None)
    src_prof["style_id"] = sid
    src_prof["display_name"] = display_name.strip() or f"{src_prof.get('display_name', source_id)} ({sid})"
    src_prof["created_at"] = datetime.now(timezone.utc).isoformat()
    if bubble_override != "auto":
        src_prof["bar_callouts"]["bubble_shape"] = bubble_override
    if arrow_override != "auto":
        src_prof["dimensions"]["arrow_type"] = arrow_override
    prof_path = out_dir / "style_profile.json"
    prof_path.write_text(json.dumps(src_prof, indent=2), encoding="utf-8")
    idx = load_index()
    idx.setdefault("styles", {})[sid] = {
        "style_id": sid,
        "display_name": src_prof["display_name"],
        "profile_path": f"{sid}/style_profile.json",
        "paper_name": src_prof["sheet"]["paper_name"],
        "titleblock_layout": layout_type,
        "bubble_shape": src_prof["bar_callouts"]["bubble_shape"],
        "created_at": src_prof["created_at"],
    }
    if set_default:
        idx["active_default_style"] = sid
    save_index(idx)
    return prof_path


def delete_style(style_id: str) -> None:
    sid = _slugify(style_id)
    if sid in ("design_line_consultant_a1", "irc_morth_right_strip_a1"):
        raise ValueError(f"Cannot delete built-in base style '{sid}'.")
    idx = load_index()
    if sid in (idx.get("styles") or {}):
        del idx["styles"][sid]
    if idx.get("active_default_style") == sid:
        idx["active_default_style"] = "design_line_consultant_a1"
    save_index(idx)
    sdir = STYLES_DIR / sid
    if sdir.is_dir():
        shutil.rmtree(sdir, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Manage & Learn Bridge GFC Drawing Styles (K-142 / K-149)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List all saved bridge drawing styles")

    p_show = sub.add_parser("show", help="Inspect a saved bridge drawing style")
    p_show.add_argument("style_id", help="Saved style_id")

    p_def = sub.add_parser("set-default", help="Set the active default bridge drawing style")
    p_def.add_argument("style_id", help="Saved style_id to activate as default")

    p_learn = sub.add_parser("learn", help="Extract & save a reusable style profile from sample drawing(s)")
    p_learn.add_argument("sample_path", help="Path to sample .pdf, .dxf, .lsp, .png/.jpg, or folder")
    p_learn.add_argument("--id", required=True, help="Unique style_id to save (e.g. pwd_haryana_a1)")
    p_learn.add_argument("--name", default="", help="Human-readable display name")
    p_learn.add_argument("--paper", default="auto", choices=["auto", "A0", "A1", "A2", "A3"])
    p_learn.add_argument("--layout", default="auto", choices=["auto", "bottom_strip", "right_strip", "corner_box"])
    p_learn.add_argument("--bubble", default="auto", choices=["auto", "circle", "hexagon", "pill_box"])
    p_learn.add_argument("--arrow", default="auto", choices=["auto", "closed_filled", "architectural_tick"])
    p_learn.add_argument("--set-default", action="store_true", help="Make this learned style the active default")

    p_clone = sub.add_parser("clone", help="Clone & customize a saved drawing style into a new style_id")
    p_clone.add_argument("source_id", help="Existing source style_id")
    p_clone.add_argument("--id", required=True, help="New unique style_id")
    p_clone.add_argument("--name", default="", help="Display name")
    p_clone.add_argument("--paper", default="auto", choices=["auto", "A0", "A1", "A2", "A3"])
    p_clone.add_argument("--layout", default="auto", choices=["auto", "bottom_strip", "right_strip", "corner_box"])
    p_clone.add_argument("--bubble", default="auto", choices=["auto", "circle", "hexagon", "pill_box"])
    p_clone.add_argument("--arrow", default="auto", choices=["auto", "closed_filled", "architectural_tick"])
    p_clone.add_argument("--set-default", action="store_true")

    p_del = sub.add_parser("delete", help="Delete a user-learned style profile")
    p_del.add_argument("style_id", help="style_id to remove")

    args = ap.parse_args()

    if args.cmd == "list":
        idx = load_index()
        active = idx.get("active_default_style", "")
        print(f"Saved Bridge Drawing Styles ({len(idx.get('styles', {}))}) — Active Default: [{active}]")
        for sid, meta in sorted((idx.get("styles") or {}).items()):
            mark = "* DEFAULT" if sid == active else "         "
            print(
                f"  {mark} | {sid:28s} | {meta.get('paper_name', 'A1'):4s} | "
                f"layout={meta.get('titleblock_layout'):12s} | bubble={meta.get('bubble_shape'):8s} | {meta.get('display_name')}"
            )
        return 0

    if args.cmd == "show":
        prof = load_style_profile(args.style_id)
        print(json.dumps(prof, indent=2))
        return 0

    if args.cmd == "set-default":
        _ = load_style_profile(args.style_id)
        idx = load_index()
        idx["active_default_style"] = args.style_id
        save_index(idx)
        print(f"Active default bridge drawing style set to: {args.style_id}")
        return 0

    if args.cmd == "learn":
        out = learn_style_from_sample(
            Path(args.sample_path),
            args.id,
            args.name,
            layout_override=args.layout,
            bubble_override=args.bubble,
            arrow_override=args.arrow,
            paper_override=args.paper,
            set_default=args.set_default,
        )
        prof = json.loads(out.read_text(encoding="utf-8"))
        print(f"SAVED STYLE: {prof['style_id']} -> {out}")
        print(
            f"  Detected Paper: {prof['sheet']['paper_name']} ({prof['sheet']['width_mm']}x{prof['sheet']['height_mm']} mm) | "
            f"Layout: {prof['titleblock']['layout_type']} | Bubble: {prof['bar_callouts']['bubble_shape']} (R={prof['bar_callouts']['bubble_radius_mm']} mm)"
        )
        return 0

    if args.cmd == "clone":
        out = clone_style(
            args.source_id, args.id, args.name,
            paper_override=args.paper, layout_override=args.layout,
            bubble_override=args.bubble, arrow_override=args.arrow,
            set_default=args.set_default,
        )
        print(f"CLONED STYLE: {args.id} -> {out}")
        return 0

    if args.cmd == "delete":
        delete_style(args.style_id)
        print(f"DELETED STYLE: {args.style_id}")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
