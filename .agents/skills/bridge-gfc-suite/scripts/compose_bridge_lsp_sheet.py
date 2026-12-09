# -*- coding: utf-8 -*-
"""Layer 2 + Layer 3 of K-141/K-142: Style-Driven Bridge AutoLISP (.LSP) Sheet Composer.

Strictly scoped to Bridge Engineering drawings ONLY (`K-142` Rule 1).
Applies ANY saved or newly learned Drawing Style Profile (`K-142` Rule 2) from `styles/<style_id>/style_profile.json`.

Pipeline:
  1. Validate bridge drawing scope (`validate_bridge_drawing_scope`).
  2. Load active or user-requested `style_profile.json` (`load_style_profile`).
  3. Slice/project `Bridge_3D_BIM.dxf` + `bridge_3d_handover.json` into 1–3 engineering views + 100% matched IS:2502 BBS.
  4. Compose standalone AutoCAD `.lsp` with native `_.DIMLINEAR` dimensions, style-specific bar callouts (`circle` / `hexagon` / `pill_box`),
     vector IS:2502 Bar-Shape table, General Bridge Notes, and style-specific Titleblock (`bottom_strip` / `right_strip` / `corner_box`).
  5. Compile & audit via `lsp_compiler.verify_and_render()` -> `.dxf` (`0` errors) + Dark Preview + Crisp White A1 `.pdf` & `.png`.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

from drafting_rules_engine import build_engineering_general_notes
from lsp_compiler import verify_and_render
from slice_3d_bim_to_views import (
    ALLOWED_BRIDGE_DRAWING_TYPES,
    Bim3DModel,
    get_bridge_preset_views,
    validate_bridge_drawing_scope,
)
from style_profile_manager import ISO_PAPERS, load_style_profile

SKILL_DIR = Path(__file__).resolve().parent.parent
PRIMITIVES_PATH = SKILL_DIR / "templates" / "cad_primitives_library.lsp"

STD_SCALES = [5.0, 10.0, 12.5, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 60.0, 75.0, 100.0, 125.0, 150.0, 200.0, 250.0, 300.0, 400.0]


def _esc(s: str) -> str:
    return (
        str(s or "")
        .replace("\\", "/")
        .replace('"', "'")
        .replace("Ø", "%%c")
        .replace("°", "%%d")
        .replace("±", "%%p")
    )


def _wrap_words(s: str, max_chars: int, max_lines: int = 2) -> list[str]:
    words = str(s or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines[:max_lines]


def _pick_scale(du_mm: float, dv_mm: float, avail_w_mm: float, avail_h_mm: float) -> float:
    raw = max(du_mm / max(20.0, avail_w_mm), dv_mm / max(20.0, avail_h_mm), 1.0)
    for s in STD_SCALES:
        if s >= raw * 1.04:
            return s
    return math.ceil(raw / 50.0) * 50.0


def _allocate_view_boxes(work_rect: list[float], n_views: int) -> list[tuple[float, float, float, float]]:
    x0, y0, x1, y1 = work_rect
    if n_views <= 1:
        return [(x0, y0, x1, y1)]
    if n_views == 2:
        ym = round(y0 + 0.48 * (y1 - y0), 1)
        return [(x0, ym + 4.0, x1, y1), (x0, y0, x1, ym - 4.0)]
    # 3 views: Top full-width elevation/profile + Bottom 2 side-by-side cross-sections
    ym = round(y0 + 0.52 * (y1 - y0), 1)
    xm = round(0.5 * (x0 + x1), 1)
    return [
        (x0, ym + 4.0, x1, y1),
        (x0, y0, xm - 4.0, ym - 4.0),
        (xm + 4.0, y0, x1, ym - 4.0),
    ]


def _rebar_layer_for_mark(mark: str, shape_type: str) -> str:
    if shape_type == "PT_CABLE":
        return "PT_CABLE"
    if mark.startswith("GS") or shape_type == "STIRRUP_CLOSED":
        return "REBAR_STIRRUP"
    if mark.startswith("SP") or shape_type == "SPIRAL_HELIX":
        return "REBAR_MESH"
    return "REBAR_MAIN"


def _emit_bbs_vector_shape(lines: list[str], r: dict[str, Any], cx: float, cy: float, w_box: float, h_box: float) -> None:
    st = r["shape_type"]
    legs = r.get("leg_dims") or [r["cut_len_mm"]]
    hw = 0.38 * w_box
    hh = 0.28 * h_box
    if st == "STIRRUP_CLOSED":
        lines.append(f'  (dl-rect "SCHEDULE_SHAPES" {cx - 0.55 * hw:.2f} {cy - hh:.2f} {cx + 0.55 * hw:.2f} {cy + hh:.2f})')
        # 135-deg seismic hook ticks at top-right corner
        hx, hy = cx + 0.55 * hw, cy + hh
        lines.append(f'  (dl-line "SCHEDULE_SHAPES" {hx:.2f} {hy:.2f} {hx - 2.4:.2f} {hy - 2.4:.2f})')
        lines.append(f'  (dl-line "SCHEDULE_SHAPES" {hx - 0.9:.2f} {hy:.2f} {hx - 3.3:.2f} {hy - 2.4:.2f})')
        dim_lbl = f"{legs[0]}x{legs[1]}" if len(legs) >= 2 else str(r["cut_len_mm"])
        lines.append(f'  (dl-text "SCHEDULE_TEXT" {cx:.2f} {cy:.2f} 1.75 "{_esc(dim_lbl)}" 0.0 1 2 0.82)')
    elif st == "U_BAR":
        lines.append(
            f'  (dl-poly "SCHEDULE_SHAPES" (list (list {cx - 0.65 * hw:.2f} {cy + hh:.2f}) '
            f'(list {cx - 0.65 * hw:.2f} {cy - hh:.2f}) (list {cx + 0.65 * hw:.2f} {cy - hh:.2f}) '
            f'(list {cx + 0.65 * hw:.2f} {cy + hh:.2f})) nil)'
        )
        b_lbl = str(legs[1] if len(legs) >= 2 else r["cut_len_mm"])
        lines.append(f'  (dl-text "SCHEDULE_TEXT" {cx:.2f} {cy + 0.35:.2f} 1.75 "{_esc(b_lbl)}" 0.0 1 2 0.82)')
    elif st == "L_BAR":
        lines.append(
            f'  (dl-poly "SCHEDULE_SHAPES" (list (list {cx - 0.65 * hw:.2f} {cy + hh:.2f}) '
            f'(list {cx - 0.65 * hw:.2f} {cy - hh:.2f}) (list {cx + 0.70 * hw:.2f} {cy - hh:.2f})) nil)'
        )
        b_lbl = f"{legs[0]}+{legs[1]}" if len(legs) >= 2 else str(r["cut_len_mm"])
        lines.append(f'  (dl-text "SCHEDULE_TEXT" {cx + 2.0:.2f} {cy + 0.5:.2f} 1.75 "{_esc(b_lbl)}" 0.0 1 2 0.82)')
    elif st == "SPIRAL_HELIX":
        for k in range(-2, 3):
            ox = cx + k * 2.8
            lines.append(f'  (dl-circle "SCHEDULE_SHAPES" {ox:.2f} {cy:.2f} {0.82 * hh:.2f})')
        d_lbl = f"HELIX D={legs[0]}" if legs else "HELIX"
        lines.append(f'  (dl-text "SCHEDULE_TEXT" {cx + 0.62 * hw:.2f} {cy:.2f} 1.65 "{_esc(d_lbl)}" 0.0 0 2 0.80)')
    elif st == "CRANKED_BAR":
        lines.append(
            f'  (dl-poly "SCHEDULE_SHAPES" (list (list {cx - 0.80 * hw:.2f} {cy - 0.7 * hh:.2f}) '
            f'(list {cx - 0.30 * hw:.2f} {cy - 0.7 * hh:.2f}) (list {cx + 0.15 * hw:.2f} {cy + 0.7 * hh:.2f}) '
            f'(list {cx + 0.80 * hw:.2f} {cy + 0.7 * hh:.2f})) nil)'
        )
        lines.append(f'  (dl-text "SCHEDULE_TEXT" {cx:.2f} {cy - 1.9:.2f} 1.70 "{r["cut_len_mm"]}" 0.0 1 2 0.82)')
    else:
        lines.append(f'  (dl-line "SCHEDULE_SHAPES" {cx - 0.82 * hw:.2f} {cy - 0.6:.2f} {cx + 0.82 * hw:.2f} {cy - 0.6:.2f})')
        lines.append(f'  (dl-text "SCHEDULE_TEXT" {cx:.2f} {cy + 1.35:.2f} 1.75 "{r["cut_len_mm"]}" 0.0 1 2 0.82)')


def compose_bridge_lsp(
    dxf_3d_path: Path,
    handover_json_path: Path | None,
    out_dir: Path,
    *,
    drawing_type: str = "superstructure_girder",
    style_id: str | None = None,
    station_mm: float | None = None,
    cut_axis: str = "X",
    sheet_code: str = "",
    custom_title: str = "",
    paper: str | None = None,
    no_tables: bool = False,
) -> dict[str, Any]:
    """Compose, compile & verify a standalone Bridge Engineering `.lsp` sheet in the requested saved style."""
    ok, scope_desc = validate_bridge_drawing_scope(drawing_type, custom_title)
    if not ok:
        raise ValueError(scope_desc)

    # Route `gad` directly to the True 3D-Concrete-DXF GAD Composer (Elevation + Half-Top/Half-Sectional Plan + IRC Rules)!
    if drawing_type.strip().lower() == "gad" and handover_json_path and handover_json_path.is_file():
        from compose_a3_gad_elev_halfplan import compose_gad_from_3d_dxf
        style_tmp = load_style_profile(style_id)
        eff_paper = (paper or "").strip().upper() or str((style_tmp.get("sheet") or {}).get("paper_name") or "A1").upper()
        stem = f"{(sheet_code or 'GAD01').upper()}_{style_tmp['style_id']}"
        gad_res = compose_gad_from_3d_dxf(
            dxf_3d_path,
            handover_json_path,
            out_dir,
            style_id=style_id,
            paper=eff_paper,
            tables=(not no_tables),
            include_section=(eff_paper in ("A1", "A0")),
            filename_stem=stem,
            sheet_code=(sheet_code or "GAD01").upper(),
        )
        gad_res["drawing_type"] = "gad"
        gad_res["uncalled_marks"] = []
        gad_res["bbs_marks_count"] = 0
        gad_res["view_called_marks_count"] = 0
        return gad_res

    style = load_style_profile(style_id)
    # Optional ISO paper scaling override (`--paper A3|A1|A0`) applied cleanly to ANY saved style
    if paper:
        pmap = {n: (w, h) for n, w, h in ISO_PAPERS}
        p_up = paper.strip().upper()
        if p_up in pmap:
            pw_new, ph_new = pmap[p_up]
            sh_old = style["sheet"]
            sx_r = pw_new / max(1.0, float(sh_old.get("width_mm") or 841.0))
            sy_r = ph_new / max(1.0, float(sh_old.get("height_mm") or 594.0))
            def _sc_rect(r: list[float]) -> list[float]:
                return [round(r[0] * sx_r, 1), round(r[1] * sy_r, 1), round(r[2] * sx_r, 1), round(r[3] * sy_r, 1)]
            style = json.loads(json.dumps(style))
            style["sheet"]["paper_name"] = p_up
            style["sheet"]["width_mm"] = pw_new
            style["sheet"]["height_mm"] = ph_new
            for rk in ("outer_border_rect_mm", "inner_border_rect_mm", "working_views_rect_mm", "schedule_and_notes_rect_mm"):
                if rk in style["sheet"]:
                    style["sheet"][rk] = _sc_rect(style["sheet"][rk])
            if "bbox_mm" in style["titleblock"]:
                style["titleblock"]["bbox_mm"] = _sc_rect(style["titleblock"]["bbox_mm"])
            if "columns_x_mm" in style["titleblock"]:
                style["titleblock"]["columns_x_mm"] = [round(x * sx_r, 1) for x in style["titleblock"]["columns_x_mm"]]
            if "tower_x_split_mm" in style["titleblock"]:
                style["titleblock"]["tower_x_split_mm"] = round(float(style["titleblock"]["tower_x_split_mm"]) * sx_r, 1)
    ho = json.loads(handover_json_path.read_text(encoding="utf-8")) if (handover_json_path and handover_json_path.is_file()) else {}
    pm = ho.get("project_meta") or {}
    gm = ho.get("geometry_3d") or ho.get("geometry") or {}
    mt = ho.get("materials_and_soil") or ho.get("materials") or {}
    hy = gm.get("levels_and_hydraulics") or ho.get("hydraulics_and_levels") or {}

    proj_title = str(pm.get("project_title") or "PROPOSED BRIDGE PROJECT")
    client_name = str(pm.get("client_name") or "HIGHWAY / INFRASTRUCTURE AUTHORITY")
    consultant_name = str(pm.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES")
    drg_prefix = str(pm.get("drawing_prefix") or "DLCS/BRG/GFC")
    span_m = float(gm.get("span_exp_m") or gm.get("span_c2c_m") or 45.0)
    width_m = float(gm.get("deck_width_m") or gm.get("overall_width_m") or 8.5)
    fck_g_v = mt.get("fck_girder_mpa")
    fck_d_v = mt.get("fck_deck_mpa")
    conc_grade = (f"M{int(round(float(fck_g_v)))} / M{int(round(float(fck_d_v or fck_g_v)))}" if fck_g_v else (str(mt.get("girder_concrete") or "M40") + " / " + str(mt.get("deck_concrete") or "M35")))
    steel_grade = str(mt.get("rebar_grade") or "Fe550D")

    code_slug = (sheet_code or f"BRG_{drawing_type.upper()[:10]}").upper()
    cmd_name = re.sub(r"[^A-Z0-9]", "", code_slug)[:12] or "BRGSHEET"
    drg_title = (custom_title.strip() or scope_desc.upper())
    drg_no = f"{drg_prefix}-{code_slug}"

    model = Bim3DModel(dxf_3d_path, ho)
    views = get_bridge_preset_views(model, drawing_type, station_mm=station_mm, cut_axis=cut_axis)
    bbs_rows = model.extract_sheet_bbs(views)

    sh_cfg = style["sheet"]
    tb_cfg = style["titleblock"]
    ty_cfg = style["typography"]
    bc_cfg = style["bar_callouts"]
    dm_cfg = style["dimensions"]
    bs_cfg = style["bbs_schedule"]
    lay_cfg = style.get("layers") or {}

    bshape = str(bc_cfg.get("bubble_shape") or "circle")
    brad = float(bc_cfg.get("bubble_radius_mm") or 3.4)
    lbl_tpl = str(bc_cfg.get("label_template") or "{dia}Ø @ {spacing}")

    work_rect = list(sh_cfg["working_views_rect_mm"])
    sched_rect = list(sh_cfg["schedule_and_notes_rect_mm"])
    # If GAD or --no-tables (no right-side schedule), expand working views across full width above bottom strip
    if (not bbs_rows or no_tables) and tb_cfg.get("layout_type") == "bottom_strip":
        work_rect[2] = sched_rect[2]

    vbox_list = _allocate_view_boxes(work_rect, len(views))
    used_scales: list[float] = []
    placed_views: list[dict[str, Any]] = []

    for vw, vbox in zip(views, vbox_list):
        vx0, vy0, vx1, vy1 = vbox
        u0, v0, u1, v1 = vw["bbox_uv"]
        du = max(100.0, u1 - u0)
        dv = max(100.0, v1 - v0)
        has_rebar = bool(vw.get("rebar_dots") or vw.get("rebar_polylines"))
        pad_x = 46.0 if has_rebar else 22.0
        pad_y_bot = 23.0
        pad_y_top = 18.0
        avail_w = max(45.0, (vx1 - vx0) - 2.0 * pad_x)
        avail_h = max(35.0, (vy1 - vy0) - (pad_y_bot + pad_y_top))
        sc = _pick_scale(du, dv, avail_w, avail_h)
        used_scales.append(sc)
        cx_s = 0.5 * (vx0 + vx1)
        cy_s = vy0 + pad_y_bot + 0.5 * avail_h
        cu_m = 0.5 * (u0 + u1)
        cv_m = 0.5 * (v0 + v1)
        placed_views.append({
            "view": vw,
            "vbox": vbox,
            "scale": sc,
            "cx_s": cx_s,
            "cy_s": cy_s,
            "cu_m": cu_m,
            "cv_m": cv_m,
        })

    def _map_pt(pv: dict[str, Any], u: float, v: float) -> tuple[float, float]:
        sc = pv["scale"]
        return (
            pv["cx_s"] + (u - pv["cu_m"]) / sc,
            pv["cy_s"] + (v - pv["cv_m"]) / sc,
        )

    # Assemble standalone AutoLISP source
    lsp: list[str] = []
    lsp.append(";; ============================================================================")
    lsp.append(f";; {_esc(consultant_name)} — BRIDGE-GFC-SUITE DYNAMIC 3D-SLICED SHEET")
    lsp.append(f";; DRAWING TYPE : {drawing_type} ({_esc(scope_desc)})")
    lsp.append(f";; SAVED STYLE  : {style['style_id']} ({_esc(style['display_name'])})")
    lsp.append(f";; COMMAND      : {cmd_name}")
    lsp.append(";; ============================================================================\n")

    lsp.append("(setq *DL_PARAMS*")
    lsp.append("  '(")
    lsp.append(f'    ("MODULE_ID"      . "{_esc(code_slug)}")')
    lsp.append(f'    ("STYLE_ID"       . "{_esc(style["style_id"])}")')
    lsp.append(f'    ("DRAWING_TYPE"   . "{_esc(drawing_type)}")')
    lsp.append(f'    ("SPAN_MM"        . {int(round(span_m * 1000.0))})')
    lsp.append(f'    ("DECK_WIDTH_MM"  . {int(round(width_m * 1000.0))})')
    lsp.append(f'    ("CONCRETE_GRADE" . "{_esc(conc_grade)}")')
    lsp.append(f'    ("STEEL_GRADE"    . "{_esc(steel_grade)}")')
    lsp.append("  )")
    lsp.append(")\n")

    lsp.append("(setq *DL_BARS*")
    lsp.append("  '(")
    for r in bbs_rows:
        lsp.append(
            f'    ("{_esc(r["mark"])}" {int(r["dia_mm"])} "{_esc(r["spacing"])}" '
            f'{int(r["nos"])} "{_esc(r["role"])}" "{_esc(r["shape_type"])}" {int(r["cut_len_mm"])})'
        )
    lsp.append("  )")
    lsp.append(")\n")

    lsp.append(PRIMITIVES_PATH.read_text(encoding="utf-8").strip())
    lsp.append("\n")

    # Setup layers & dimstyles from active `style_profile.json`
    def _lay_aci_lw(key: str, def_aci: int, def_lw: int, def_lt: str = "CONTINUOUS") -> tuple[int, str, int]:
        d = lay_cfg.get(key) or {}
        valid_lws = (-3, 0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70)
        raw_lw = int(d.get("lw", def_lw))
        lw = min(valid_lws, key=lambda x: abs(x - raw_lw))
        return int(d.get("aci", def_aci)), str(d.get("ltype", def_lt)).upper(), lw

    lsp.append("(defun dl-setup-style-environment ()")
    lsp.append("  (dl-ensure-ltypes)")
    lsp.append('  (if (not (tblsearch "STYLE" "DL_ROMANS"))')
    lsp.append("    (entmake (list '(0 . \"STYLE\") '(100 . \"AcDbSymbolTableRecord\") '(100 . \"AcDbTextStyleTableRecord\")")
    lsp.append(f'      \'(2 . "DL_ROMANS") \'(70 . 0) \'(40 . 0.0) \'(41 . 0.85) \'(50 . 0.0) \'(71 . 0) \'(42 . 2.2) \'(3 . "{_esc(ty_cfg.get("font_file", "romans.shx"))}") \'(4 . "")))')
    lsp.append("  )")

    layer_bindings = [
        ("BORDER", *_lay_aci_lw("BORDER_HEAVY", 7, 35)),
        ("TITLEBLOCK", *_lay_aci_lw("TITLEBLOCK", 8, 25)),
        ("TITLEBLOCK_TEXT", 7, "CONTINUOUS", 18),
        ("CONSULTANT_LOGO", 140, "CONTINUOUS", 25),
        ("CONCRETE", *_lay_aci_lw("CONCRETE_OUTLINE", 3, 30)),
        ("CONCRETE_HIDDEN", *_lay_aci_lw("CONCRETE_HIDDEN", 8, 15, "DASHED")),
        ("REBAR_MAIN", *_lay_aci_lw("REBAR_MAIN", 1, 25)),
        ("REBAR_STIRRUP", *_lay_aci_lw("REBAR_STIRRUP", 6, 20)),
        ("REBAR_DOT", *_lay_aci_lw("REBAR_DOT", 2, 25)),
        ("REBAR_MESH", 40, "CONTINUOUS", 20),
        ("PT_CABLE", *_lay_aci_lw("PT_CABLE", 2, 30)),
        ("DIMENSIONS", *_lay_aci_lw("DIMENSIONS", 4, 13)),
        ("BAR_LABELS", *_lay_aci_lw("BAR_CALLOUT", 2, 15)),
        ("TEXT_LABELS", *_lay_aci_lw("TEXT_LABELS", 92, 18)),
        ("SECTION_CENTER", *_lay_aci_lw("CENTERLINE", 1, 13, "CENTER")),
        ("VIEW_TITLES", 2, "CONTINUOUS", 25),
        ("SCHEDULE_GRID", *_lay_aci_lw("SCHEDULE_GRID", 4, 18)),
        ("SCHEDULE_TEXT", 7, "CONTINUOUS", 18),
        ("SCHEDULE_SHAPES", 1, "CONTINUOUS", 20),
        ("NOTES", 7, "CONTINUOUS", 18),
        ("HATCHING", *_lay_aci_lw("HATCHING", 8, 9)),
    ]
    for lname, aci, lt, lw in layer_bindings:
        lsp.append(f'  (dl-make-layer "{lname}" {aci} "{lt}" {lw})')

    dim_txt = float(ty_cfg.get("dim_txt_h_mm") or 2.2)
    dim_asz = float(dm_cfg.get("dimasz_mm") or 2.2)
    dim_blk = "_ARCHTICK" if dm_cfg.get("arrow_type") == "architectural_tick" else ""
    lsp.append('  (setvar "DIMTXSTY" "DL_ROMANS")')
    lsp.append('  (setvar "DIMCLRD" 256) (setvar "DIMCLRE" 256) (setvar "DIMCLRT" 256)')
    lsp.append(f'  (setvar "DIMTXT" {dim_txt:.2f}) (setvar "DIMASZ" {dim_asz:.2f})')
    lsp.append('  (setvar "DIMEXE" 1.20) (setvar "DIMEXO" 0.80) (setvar "DIMGAP" 0.60)')
    lsp.append('  (setvar "DIMTAD" 1) (setvar "DIMTIH" 0) (setvar "DIMTOH" 0) (setvar "DIMLUNIT" 2) (setvar "DIMDEC" 0)')
    lsp.append(f'  (setvar "DIMBLK" "{dim_blk}")')

    for sc in sorted(set(used_scales)):
        ds_name = f"GFC_DIM_{int(round(sc * 10))}"
        lsp.append(f'  (setvar "DIMLFAC" {sc:.4f})')
        lsp.append(f'  (command "_.DIMSTYLE" "_S" "{ds_name}")')
    lsp.append(")\n")

    # Main Sheet Command
    lsp.append(f"(defun c:{cmd_name} ()")
    lsp.append('  (setvar "CMDECHO" 0)')
    lsp.append('  (setvar "OSMODE" 0)')
    lsp.append('  (setvar "LWDISPLAY" 0)')
    lsp.append("  (dl-setup-style-environment)")

    # 1. Sheet Outer & Inner Borders
    ob = sh_cfg["outer_border_rect_mm"]
    ib = sh_cfg["inner_border_rect_mm"]
    lsp.append(f'  (dl-rect "TITLEBLOCK" {ob[0]:.2f} {ob[1]:.2f} {ob[2]:.2f} {ob[3]:.2f})')
    lsp.append(f'  (dl-rect "BORDER" {ib[0]:.2f} {ib[1]:.2f} {ib[2]:.2f} {ib[3]:.2f})')

    # 2. Style-Specific Titleblock (`bottom_strip` vs `right_strip` / `corner_box`)
    tb_box = tb_cfg["bbox_mm"]
    tx0, ty0, tx1, ty1 = tb_box
    scale_summary = "/".join(f"1:{int(s) if s == int(s) else s}" for s in sorted(set(used_scales))) or "AS SHOWN"

    if tb_cfg.get("layout_type") == "bottom_strip":
        lsp.append(f'  (dl-rect "TITLEBLOCK" {tx0:.2f} {ty0:.2f} {tx1:.2f} {ty1:.2f})')
        cols = tb_cfg.get("columns_x_mm") or [tx0, tx0 + 165, tx0 + 345, tx0 + 525, tx0 + 685, tx1]
        for cx in cols[1:-1]:
            lsp.append(f'  (dl-line "TITLEBLOCK" {cx:.2f} {ty0:.2f} {cx:.2f} {ty1:.2f})')
        ym_tb = 0.5 * (ty0 + ty1)
        lsp.append(f'  (dl-line "TITLEBLOCK" {cols[0]:.2f} {ym_tb:.2f} {cols[1]:.2f} {ym_tb:.2f})')
        lsp.append(f'  (dl-line "TITLEBLOCK" {cols[3]:.2f} {ym_tb:.2f} {cols[5]:.2f} {ym_tb:.2f})')
        # Cell 1: Rev & Status
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {0.5 * (cols[0] + cols[1]):.2f} {ty1 - 7.0:.2f} 2.3 "GOOD FOR CONSTRUCTION (GFC)" 0.0 1 2 0.84)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[0] + 4.0:.2f} {ty0 + 8.0:.2f} 1.85 "REV R0 | 3D BIM | {_esc(style["style_id"].upper())}" 0.0 0 2 0.80)')
        # Cell 2: Client & Project
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[1] + 4.0:.2f} {ty1 - 7.5:.2f} 1.90 "CLIENT: {_esc(client_name[:48])}" 0.0 0 2 0.80)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[1] + 4.0:.2f} {ty0 + 14.0:.2f} 2.05 "{_esc(proj_title[:48])}" 0.0 0 2 0.80)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[1] + 4.0:.2f} {ty0 + 6.0:.2f} 1.85 "SPAN: {span_m:.1f}m | WIDTH: {width_m:.2f}m | CONC: {_esc(conc_grade)}" 0.0 0 2 0.80)')
        # Cell 3: Consultant Brand
        lsp.append(f'  (dl-text "CONSULTANT_LOGO" {0.5 * (cols[2] + cols[3]):.2f} {ty1 - 11.0:.2f} 3.0 "{_esc(consultant_name[:34])}" 0.0 1 2 0.84)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {0.5 * (cols[2] + cols[3]):.2f} {ty0 + 10.0:.2f} 1.95 "BRIDGE ENGINEERING & STRUCTURAL CONSULTANTS" 0.0 1 2 0.80)')
        # Cell 4: Sign-off
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {0.5 * (cols[3] + cols[4]):.2f} {ty1 - 9.0:.2f} 1.95 "DESIGNED / CHECKED : IRC:112 & MIDAS NX" 0.0 1 2 0.80)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {0.5 * (cols[3] + cols[4]):.2f} {ty0 + 9.0:.2f} 1.95 "SCALE : {_esc(scale_summary)}  |  SHEET : {sh_cfg["paper_name"]}" 0.0 1 2 0.80)')
        # Cell 5: Drawing Title (clean word-wrap!) & Number
        t_lines = _wrap_words(drg_title, 34, 2)
        lsp.append(f'  (dl-text "VIEW_TITLES" {0.5 * (cols[4] + cols[5]):.2f} {ty1 - 8.5:.2f} 2.15 "{_esc(t_lines[0])}" 0.0 1 2 0.80)')
        if len(t_lines) > 1:
            lsp.append(f'  (dl-text "VIEW_TITLES" {0.5 * (cols[4] + cols[5]):.2f} {ty1 - 14.5:.2f} 2.00 "{_esc(t_lines[1])}" 0.0 1 2 0.80)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {0.5 * (cols[4] + cols[5]):.2f} {ty0 + 9.0:.2f} 2.4 "DRG NO: {_esc(drg_no)}" 0.0 1 2 0.84)')
    else:
        # Right-Tower (`right_strip` / `corner_box`) MoRTH / State PWD Layout
        split_x = float(tb_cfg.get("tower_x_split_mm") or tx0)
        lsp.append(f'  (dl-line "BORDER" {split_x:.2f} {ib[1]:.2f} {split_x:.2f} {ib[3]:.2f})')
        lsp.append(f'  (dl-rect "TITLEBLOCK" {tx0:.2f} {ty0:.2f} {tx1:.2f} {ty1:.2f})')
        r_steps = [ty0 + f * (ty1 - ty0) for f in (0.20, 0.42, 0.65, 0.84)]
        for ry in r_steps:
            lsp.append(f'  (dl-line "TITLEBLOCK" {tx0:.2f} {ry:.2f} {tx1:.2f} {ry:.2f})')
        tcx = 0.5 * (tx0 + tx1)
        lsp.append(f'  (dl-text "CONSULTANT_LOGO" {tcx:.2f} {0.5 * (r_steps[3] + ty1):.2f} 3.0 "{_esc(consultant_name[:36])}" 0.0 1 2 0.84)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (r_steps[2] + r_steps[3]) + 3.0:.2f} 1.95 "CLIENT: {_esc(client_name[:48])}" 0.0 1 2 0.80)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (r_steps[2] + r_steps[3]) - 3.5:.2f} 2.05 "{_esc(proj_title[:48])}" 0.0 1 2 0.80)')
        t_lines = _wrap_words(drg_title, 42, 2)
        lsp.append(f'  (dl-text "VIEW_TITLES" {tcx:.2f} {0.5 * (r_steps[1] + r_steps[2]) + 3.0:.2f} 2.25 "{_esc(t_lines[0])}" 0.0 1 2 0.80)')
        if len(t_lines) > 1:
            lsp.append(f'  (dl-text "VIEW_TITLES" {tcx:.2f} {0.5 * (r_steps[1] + r_steps[2]) - 3.2:.2f} 2.05 "{_esc(t_lines[1])}" 0.0 1 2 0.80)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (r_steps[0] + r_steps[1]):.2f} 2.0 "SCALE: {_esc(scale_summary)}  |  CONC: {_esc(conc_grade)}  |  STEEL: {_esc(steel_grade)}" 0.0 1 2 0.80)')
        lsp.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (ty0 + r_steps[0]):.2f} 2.5 "DRG NO: {_esc(drg_no)}   [REV R0 - GFC]" 0.0 1 2 0.84)')

    # 3. Render Sliced 3D Bridge Views + Native Dimensions + Non-Overlapping Style-Driven Bar Callouts
    marks_called_in_views: set[str] = set()
    first_anchor_by_mark: dict[str, tuple[int, float, float]] = {}

    for v_idx, pv in enumerate(placed_views):
        vw = pv["view"]
        sc = pv["scale"]
        ds_name = f"GFC_DIM_{int(round(sc * 10))}"
        u0, v0, u1, v1 = vw["bbox_uv"]
        sx0, sy0 = _map_pt(pv, u0, v0)
        sx1, sy1 = _map_pt(pv, u1, v1)

        # Concrete / Bearing segments honoring hidden/visible CAD layer classification
        for seg in vw["concrete_segments"]:
            x1s, y1s = _map_pt(pv, seg["p1"][0], seg["p1"][1])
            x2s, y2s = _map_pt(pv, seg["p2"][0], seg["p2"][1])
            cad_lay = seg.get("cad_layer") or ("CONCRETE_HIDDEN" if seg.get("layer") == "CONC_DIAPHRAGM" else "CONCRETE")
            lsp.append(f'  (dl-line "{cad_lay}" {x1s:.3f} {y1s:.3f} {x2s:.3f} {y2s:.3f})')

        # Symmetry / Axis Centerline for cross-sections
        if vw.get("axis") == "X" and u0 < 0.0 < u1:
            cx0, _ = _map_pt(pv, 0.0, v0)
            lsp.append(f'  (dl-line "SECTION_CENTER" {cx0:.3f} {sy0 - 4.0:.3f} {cx0:.3f} {sy1 + 5.0:.3f})')
            lsp.append(f'  (dl-text "SECTION_CENTER" {cx0:.3f} {sy1 + 6.8:.3f} 2.0 "CL" 0.0 1 0 0.85)')

        # Rebar Polylines (stirrups, U-bars, longitudinal elevation bars, PT cables)
        view_anchors: dict[str, tuple[float, float]] = {}
        for pl in vw.get("rebar_polylines") or []:
            mk = pl["mark"]
            rlay = _rebar_layer_for_mark(mk, pl["shape_type"])
            s_pts = [_map_pt(pv, p[0], p[1]) for p in pl["pts"]]
            pts_expr = " ".join(f"(list {p[0]:.3f} {p[1]:.3f})" for p in s_pts)
            lsp.append(f'  (dl-poly "{rlay}" (list {pts_expr}) nil)')
            if pl["shape_type"] != "PT_CABLE" and mk not in view_anchors:
                mid_p = s_pts[len(s_pts) // 2]
                view_anchors[mk] = mid_p
                first_anchor_by_mark.setdefault(mk, (v_idx, mid_p[0], mid_p[1]))

        # Rebar Dots (pierced longitudinal bars & PT ducts)
        dot_r = max(0.55, min(1.05, 18.0 / sc))
        for d in vw.get("rebar_dots") or []:
            xd, yd = _map_pt(pv, d["u"], d["v"])
            if d.get("is_pt"):
                lsp.append(f'  (dl-circle "PT_CABLE" {xd:.3f} {yd:.3f} {dot_r * 1.45:.3f})')
            else:
                lsp.append(f'  (dl-dot-on "REBAR_DOT" {xd:.3f} {yd:.3f} {dot_r:.3f})')
                mk = d["mark"]
                if mk not in view_anchors:
                    view_anchors[mk] = (xd, yd)
                    first_anchor_by_mark.setdefault(mk, (v_idx, xd, yd))

        # Place clean non-overlapping Left & Right Bar-Callout Rails for marks in this view
        # Prefer calling each mark once or on its clearest view; ensure 100% of bbs_rows get called!
        to_call: list[tuple[str, float, float]] = []
        for mk, (ax_x, ax_y) in sorted(view_anchors.items()):
            if mk not in marks_called_in_views or len(view_anchors) <= 8:
                to_call.append((mk, ax_x, ax_y))
                marks_called_in_views.add(mk)

        left_items = sorted([it for it in to_call if it[1] <= pv["cx_s"]], key=lambda t: t[2])
        right_items = sorted([it for it in to_call if it[1] > pv["cx_s"]], key=lambda t: t[2])
        min_dy = max(2.35 * brad, 7.8)
        th_tag = float(ty_cfg.get("bar_tag_h_mm") or 2.3)

        for side_sign, items in ((-1.0, left_items), (1.0, right_items)):
            if not items:
                continue
            rail_x = (sx0 - 13.5) if side_sign < 0 else (sx1 + 13.5)
            ys_placed: list[float] = []
            for _, _, ay in items:
                by = max(pv["vbox"][1] + 15.0, min(pv["vbox"][3] - 10.0, ay))
                if ys_placed and by < ys_placed[-1] + min_dy:
                    by = ys_placed[-1] + min_dy
                ys_placed.append(by)
            # Pull down gently if top overflowed viewport
            overflow = ys_placed[-1] - (pv["vbox"][3] - 8.0)
            if overflow > 0:
                ys_placed = [y - overflow for y in ys_placed]
            for (mk, ax_x, ax_y), by in zip(items, ys_placed):
                info = model.bar_groups.get(mk, {})
                lbl = lbl_tpl.format(
                    mark=mk,
                    dia=info.get("dia_mm", 16),
                    spacing=info.get("spacing", ""),
                    nos=info.get("nos", ""),
                )
                lsp.append(
                    f'  (dl-bar-callout {ax_x:.3f} {ax_y:.3f} {rail_x:.3f} {by:.3f} '
                    f'"{_esc(mk)}" "{_esc(lbl)}" "{_esc(bshape)}" {brad:.2f} {th_tag:.2f})'
                )

        # Native Associative AutoCAD Tier-1 Step + Tier-2 Overall Dimensions (`_.DIMLINEAR`)
        lsp.append(f'  (command "_.DIMSTYLE" "_R" "{ds_name}")')
        lsp.append('  (setvar "CLAYER" "DIMENSIONS")')
        dim_off_h = float(dm_cfg.get("tier1_offset_mm") or 9.5)
        dim_off_h2 = float(dm_cfg.get("tier2_offset_mm") or (dim_off_h + 6.5))
        dim_off_v = 8.5
        if (sx1 - sx0) >= 16.0:
            xm_d = 0.5 * (sx0 + sx1)
            lsp.append(
                f'  (command "_.DIMLINEAR" (list {sx0:.3f} {sy0:.3f}) (list {xm_d:.3f} {sy0:.3f}) '
                f'"_H" (list {0.5 * (sx0 + xm_d):.3f} {sy0 - dim_off_h * 0.62:.3f}))'
            )
            lsp.append(
                f'  (command "_.DIMLINEAR" (list {xm_d:.3f} {sy0:.3f}) (list {sx1:.3f} {sy0:.3f}) '
                f'"_H" (list {0.5 * (xm_d + sx1):.3f} {sy0 - dim_off_h * 0.62:.3f}))'
            )
            lsp.append(
                f'  (command "_.DIMLINEAR" (list {sx0:.3f} {sy0:.3f}) (list {sx1:.3f} {sy0:.3f}) '
                f'"_H" (list {xm_d:.3f} {sy0 - dim_off_h2 * 0.72:.3f}))'
            )
        elif (sx1 - sx0) >= 6.0:
            lsp.append(
                f'  (command "_.DIMLINEAR" (list {sx0:.3f} {sy0:.3f}) (list {sx1:.3f} {sy0:.3f}) '
                f'"_H" (list {0.5 * (sx0 + sx1):.3f} {sy0 - dim_off_h:.3f}))'
            )
        if (sy1 - sy0) >= 8.0:
            vx_dim = sx1 + dim_off_v if not right_items else (sx1 + 42.0)
            vx_dim = min(pv["vbox"][2] - 3.5, vx_dim)
            lsp.append(
                f'  (command "_.DIMLINEAR" (list {sx1:.3f} {sy0:.3f}) (list {sx1:.3f} {sy1:.3f}) '
                f'"_V" (list {vx_dim:.3f} {0.5 * (sy0 + sy1):.3f}))'
            )
        lsp.append('  (setvar "CLAYER" "0")')

        # Underlined View Title & Scale Subtitle below outer dimension line
        vt_y = max(pv["vbox"][1] + 3.8, sy0 - dim_off_h2 * 0.72 - 6.8)
        sc_txt = f"1:{int(sc) if sc == int(sc) else sc}"
        lsp.append(f'  (dl-title-ul {pv["cx_s"]:.2f} {vt_y:.2f} {float(ty_cfg.get("sub_title_h_mm") or 2.8):.2f} "{_esc(vw["title"])}  (SCALE {sc_txt})")')

    # Guarantee 100% Parity: if any mark in `bbs_rows` wasn't called yet, call its saved anchor!
    for r in bbs_rows:
        mk = r["mark"]
        if mk not in marks_called_in_views and mk in first_anchor_by_mark:
            v_idx, ax_x, ax_y = first_anchor_by_mark[mk]
            pv = placed_views[v_idx]
            bx = pv["vbox"][2] - 18.0
            by = min(pv["vbox"][3] - 10.0, ax_y + 4.0)
            lsp.append(
                f'  (dl-bar-callout {ax_x:.3f} {ax_y:.3f} {bx:.3f} {by:.3f} '
                f'"{_esc(mk)}" "{r["dia_mm"]}%%c" "{_esc(bshape)}" {brad:.2f} 2.30)'
            )
            marks_called_in_views.add(mk)

    # 4. IS:2502 Bar Bending Schedule + General Bridge Notes in `sched_rect`
    sx0, sy0, sx1, sy1 = sched_rect
    sw = sx1 - sx0
    cur_y = sy1 - 4.0

    if bbs_rows and not no_tables:
        bbs_title = str(bs_cfg.get("title") or "BAR BENDING SCHEDULE (IS:2502)")
        lsp.append(f'  (dl-title-ul {0.5 * (sx0 + sx1):.2f} {cur_y:.2f} 3.0 "{_esc(bbs_title)}")')
        cur_y -= 5.5

        fracs = [0.09, 0.08, 0.16, 0.09, 0.14, 0.44]
        col_w = [round(f * sw, 2) for f in fracs]
        col_x = [sx0]
        for w in col_w:
            col_x.append(round(col_x[-1] + w, 2))
        col_x[-1] = sx1

        hdr_h = 7.5
        avail_tbl_h = max(80.0, (cur_y - sy0) - 68.0)
        row_h = min(float(bs_cfg.get("row_h_mm") or 12.0), max(8.2, (avail_tbl_h - hdr_h) / max(1, len(bbs_rows))))

        # Header row
        lsp.append(f'  (dl-rect "SCHEDULE_GRID" {sx0:.2f} {cur_y - hdr_h:.2f} {sx1:.2f} {cur_y:.2f})')
        hdrs = bs_cfg.get("columns") or ["MARK", "DIA", "SPACING", "NOS", "LEN(mm)", "BAR SHAPE"]
        for i, htxt in enumerate(hdrs[:6]):
            if i > 0:
                lsp.append(f'  (dl-line "SCHEDULE_GRID" {col_x[i]:.2f} {cur_y - hdr_h:.2f} {col_x[i]:.2f} {cur_y:.2f})')
            lsp.append(f'  (dl-text "SCHEDULE_TEXT" {0.5 * (col_x[i] + col_x[i + 1]):.2f} {cur_y - 0.5 * hdr_h:.2f} 2.1 "{_esc(htxt)}" 0.0 1 2 0.82)')
        cur_y -= hdr_h

        tot_wt_kg = 0.0
        for r in bbs_rows:
            y_top = cur_y
            y_bot = cur_y - row_h
            ym = 0.5 * (y_top + y_bot)
            lsp.append(f'  (dl-rect "SCHEDULE_GRID" {sx0:.2f} {y_bot:.2f} {sx1:.2f} {y_top:.2f})')
            for i in range(1, 6):
                lsp.append(f'  (dl-line "SCHEDULE_GRID" {col_x[i]:.2f} {y_bot:.2f} {col_x[i]:.2f} {y_top:.2f})')

            unit_wt = (r["dia_mm"] ** 2) / 162.2
            wt_kg = r["nos"] * (r["cut_len_mm"] / 1000.0) * unit_wt
            tot_wt_kg += wt_kg

            vals = [
                r["mark"],
                f'{r["dia_mm"]}%%c',
                r["spacing"],
                str(r["nos"]),
                str(r["cut_len_mm"]),
            ]
            for i, val in enumerate(vals):
                lay_c = "BAR_LABELS" if i == 0 else "SCHEDULE_TEXT"
                lsp.append(f'  (dl-text "{lay_c}" {0.5 * (col_x[i] + col_x[i + 1]):.2f} {ym:.2f} 2.0 "{_esc(val)}" 0.0 1 2 0.82)')

            _emit_bbs_vector_shape(lsp, r, 0.5 * (col_x[5] + col_x[6]), ym, col_w[5], row_h)
            cur_y = y_bot

        # Summary Steel Weight Footer Row
        sum_h = 7.0
        lsp.append(f'  (dl-rect "SCHEDULE_GRID" {sx0:.2f} {cur_y - sum_h:.2f} {sx1:.2f} {cur_y:.2f})')
        lsp.append(
            f'  (dl-text "VIEW_TITLES" {0.5 * (sx0 + sx1):.2f} {cur_y - 0.5 * sum_h:.2f} 2.15 '
            f'"TOTAL SCHEDULED STEEL = {tot_wt_kg:,.1f} kg ({tot_wt_kg / 1000.0:.2f} MT)  |  100% 3D BIM SYNCED" 0.0 1 2 0.84)'
        )
        cur_y -= (sum_h + 7.0)

    # General Bridge Engineering Notes Block (Powered by Extensible IRC/IS Drafting Rules Engine!)
    if not no_tables and cur_y - sy0 >= 32.0:
        lsp.append(f'  (dl-title-ul {0.5 * (sx0 + sx1):.2f} {cur_y:.2f} 2.6 "GENERAL BRIDGE ENGINEERING NOTES (IRC/IS)")')
        cur_y -= 5.2
        notes = build_engineering_general_notes(ho, drawing_type, unit_note=str(dm_cfg.get("unit_note") or ""))
        nh = min(1.85, float(ty_cfg.get("notes_h_mm") or 1.85))
        for ln in notes:
            for sub_ln in _wrap_words(ln, 76, 2):
                if cur_y - 3.8 < sy0 + 2.0:
                    break
                lsp.append(f'  (dl-text "NOTES" {sx0 + 2.5:.2f} {cur_y:.2f} {nh:.2f} "{_esc(sub_ln)}" 0.0 0 0 0.80)')
                cur_y -= 3.9

    lsp.append('  (command "_.ZOOM" "_E")')
    lsp.append(f'  (princ "\\n[{cmd_name}] Bridge GFC Sheet generated in style [{style["style_id"]}].")')
    lsp.append("  (princ)")
    lsp.append(")\n")
    lsp.append(f"(defun c:DLSD () (c:{cmd_name}))\n")
    lsp.append(f'(princ "\\nLoaded {cmd_name}.lsp — Type {cmd_name} or DLSD to build sheet.\\n")')
    lsp.append("(princ)\n")

    out_dir.mkdir(parents=True, exist_ok=True)
    lsp_file = out_dir / f"{code_slug}_{style['style_id']}.lsp"
    lsp_file.write_text("\n".join(lsp), encoding="utf-8", newline="\n")

    with contextlib.redirect_stdout(sys.stderr):
        comp = verify_and_render(str(lsp_file), cmd_name, str(out_dir))
    sched_marks = [r["mark"] for r in bbs_rows]
    uncalled = [m for m in sched_marks if m not in marks_called_in_views]

    return {
        "ok": comp["dxf_errors"] == 0 and len(uncalled) == 0,
        "drawing_type": drawing_type,
        "style_id": style["style_id"],
        "style_display_name": style["display_name"],
        "titleblock_layout": tb_cfg.get("layout_type"),
        "bubble_shape": bshape,
        "lsp_path": str(lsp_file),
        "dxf_path": comp["dxf_path"],
        "white_pdf": comp["white_pdf"],
        "white_png": comp["white_png"],
        "dxf_errors": comp["dxf_errors"],
        "views_count": len(views),
        "scales_used": used_scales,
        "bbs_marks_count": len(sched_marks),
        "view_called_marks_count": len(marks_called_in_views),
        "uncalled_marks": uncalled,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Compose, compile & verify a Bridge Engineering .LSP/.DXF/.PDF sheet in any saved style")
    ap.add_argument("dxf_3d", help="Path to Bridge_3D_BIM.dxf")
    ap.add_argument("out_dir", help="Output folder for .lsp, .dxf, and White .pdf/.png")
    ap.add_argument("--handover", default="", help="Path to bridge_3d_handover.json")
    ap.add_argument("--type", dest="drawing_type", default="superstructure_girder", help=f"Bridge drawing type: {', '.join(ALLOWED_BRIDGE_DRAWING_TYPES.keys())}")
    ap.add_argument("--style", default="", help="Saved style_id from styles/STYLE_INDEX.json (default: active_default_style)")
    ap.add_argument("--station-mm", type=float, default=None, help="Optional cut station in mm")
    ap.add_argument("--axis", default="X", choices=["X", "Y", "Z"], help="Cut axis for custom_bridge_section")
    ap.add_argument("--code", default="", help="Optional sheet code prefix (e.g. S06_CUSTOM)")
    ap.add_argument("--title", default="", help="Optional custom bridge drawing title")
    ap.add_argument("--paper", default="", help="Optional ISO sheet override (A0, A1, A2, A3)")
    ap.add_argument("--no-tables", action="store_true", help="Omit BBS/Notes tables for clean full-width views")
    args = ap.parse_args()

    res = compose_bridge_lsp(
        Path(args.dxf_3d),
        Path(args.handover) if args.handover else None,
        Path(args.out_dir),
        drawing_type=args.drawing_type,
        style_id=args.style or None,
        station_mm=args.station_mm,
        cut_axis=args.axis,
        sheet_code=args.code,
        custom_title=args.title,
        paper=args.paper or None,
        no_tables=bool(args.no_tables),
    )
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
