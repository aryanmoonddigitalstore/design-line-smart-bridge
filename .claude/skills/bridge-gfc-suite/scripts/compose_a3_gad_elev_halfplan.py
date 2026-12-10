# -*- coding: utf-8 -*-
"""Universal Style-Aware, Rule-Driven 3D-Concrete-DXF Bridge GAD Composer.

Projects 100% of structural concrete/steel/bearing geometry DIRECTLY from
`Bridge_3D_Concrete_Only.dxf` / `Bridge_3D_BIM.dxf` (preserving exact sloped footings,
curved OT abutment/pier caps, wall pier cutwaters, cantilever/Box-U/splayed wing walls,
multi-span piers, piles/wells, 3-zone PSC/T-beam/Slab/Box/Steel/Truss/Arch/Box-Culvert
shapes) and overlays IRC:5 / IRC:6 / IRC:78 / IRC:83 / MoRTH professional drafting rules:
  1. Complete Bridge Elevation (from 3D Concrete DXF) with RL Datum Ticks, Earth/HFL & Grid Bubbles
  2. Split Half Top Plan (Y >= 0) & Half Sectional Plan Below Soffit (Y <= 0) (from 3D Concrete DXF)
  3. Optional Typical Cross-Section at Mid-Span (3D slice)
  4. Honors ANY Saved or Newly Learned Drawing Style (`--style`), ANY ISO Paper (`--paper A3|A1|A0`),
     and `--tables on|off` (Salient Features + IRC General Notes from `drafting_rules_engine.py`).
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

from drafting_rules_engine import build_engineering_general_notes, get_rules_for
from lsp_compiler import verify_and_render
from slice_3d_bim_to_views import ALL_CONCRETE_AND_STEEL_LAYERS, Bim3DModel
from style_profile_manager import ISO_PAPERS, load_style_profile
from validate_handover import canonical_bridge_family

SKILL_DIR = Path(__file__).resolve().parent.parent
PRIMITIVES_PATH = SKILL_DIR / "templates" / "cad_primitives_library.lsp"

PAPER_DIMS: dict[str, tuple[float, float]] = {name: (w, h) for name, w, h in ISO_PAPERS}
STD_GAD_SCALES = [25.0, 40.0, 50.0, 75.0, 100.0, 125.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 600.0, 750.0, 1000.0]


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


def _pick_scale(world_span: float, avail_mm: float, world_h: float = 0.0, avail_h_mm: float = 9999.0) -> float:
    raw = max(world_span / max(30.0, avail_mm), world_h / max(20.0, avail_h_mm), 25.0)
    for sc in STD_GAD_SCALES:
        if sc >= raw * 1.06:
            return sc
    return math.ceil(raw / 50.0) * 50.0


def _scale_style_to_paper(style: dict[str, Any], paper: str | None) -> tuple[float, float, str, float]:
    """Return (SW, SH, paper_name, scale_factor_vs_A1) honoring paper override or style default."""
    sh_cfg = style.get("sheet") or {}
    if paper and paper.strip().upper() in PAPER_DIMS:
        pname = paper.strip().upper()
        sw, sh = PAPER_DIMS[pname]
    else:
        pname = str(sh_cfg.get("paper_name") or "A1").upper()
        sw = float(sh_cfg.get("width_mm") or 841.0)
        sh = float(sh_cfg.get("height_mm") or 594.0)
    sf = min(sw / 841.0, sh / 594.0)
    return sw, sh, pname, sf


def _layer_cfg(style: dict[str, Any], key: str, def_aci: int, def_lw: int, def_lt: str = "CONTINUOUS") -> tuple[int, str, int]:
    d = (style.get("layers") or {}).get(key) or {}
    valid_lws = (-3, 0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70)
    raw_lw = int(d.get("lw", def_lw))
    lw = min(valid_lws, key=lambda x: abs(x - raw_lw))
    return int(d.get("aci", def_aci)), str(d.get("ltype", def_lt)).upper(), lw


def _emit_rl_datum_tick(lines: list[str], x_tick: float, y_tick: float, label: str, rl_m: float, sf: float, color_layer: str = "TEXT_LABELS") -> None:
    """Draw IRC-standard inverted triangle RL datum marker + horizontal leader tick + right-aligned RL label (zero overlap)."""
    tri = max(1.3, 2.2 * sf)
    th = max(1.45, 2.05 * sf)
    lines.append(f'  (dl-poly "{color_layer}" (list (list {x_tick:.2f} {y_tick:.2f}) (list {x_tick - 0.65 * tri:.2f} {y_tick + tri:.2f}) (list {x_tick + 0.65 * tri:.2f} {y_tick + tri:.2f})) T)')
    lines.append(f'  (dl-line "{color_layer}" {x_tick - 24.5 * sf:.2f} {y_tick:.2f} {x_tick + 2.5 * sf:.2f} {y_tick:.2f})')
    lines.append(f'  (dl-text "{color_layer}" {x_tick - tri - 1.4 * sf:.2f} {y_tick + 0.75 * sf:.2f} {th:.2f} "{_esc(label)} {rl_m:.3f}" 0.0 2 0 0.80)')


def _emit_grid_bubble(lines: list[str], x_s: float, y_s: float, tag: str, bubble_shape: str, r_mm: float) -> None:
    """Draw Support Grid Bubble (A1, P1, A2) honoring saved style bubble shape (circle / hexagon / pill_box)."""
    th = max(1.7, r_mm * 0.72)
    if bubble_shape == "hexagon":
        pts = " ".join(
            f"(list {x_s + r_mm * math.cos(math.radians(60 * k)):.2f} {y_s + r_mm * math.sin(math.radians(60 * k)):.2f})"
            for k in range(6)
        )
        lines.append(f'  (dl-poly "SECTION_CENTER" (list {pts}) T)')
    elif bubble_shape == "pill_box":
        lines.append(f'  (dl-rect "SECTION_CENTER" {x_s - r_mm * 1.25:.2f} {y_s - r_mm * 0.85:.2f} {x_s + r_mm * 1.25:.2f} {y_s + r_mm * 0.85:.2f})')
    else:
        lines.append(f'  (dl-circle "SECTION_CENTER" {x_s:.2f} {y_s:.2f} {r_mm:.2f})')
    lines.append(f'  (dl-text "VIEW_TITLES" {x_s:.2f} {y_s:.2f} {th:.2f} "{_esc(tag)}" 0.0 1 2 0.85)')


def compose_gad_from_3d_dxf(
    dxf_3d_path: Path,
    handover_json_path: Path,
    out_dir: Path,
    *,
    style_id: str | None = None,
    paper: str | None = "A3",
    tables: bool = False,
    include_section: bool | None = None,
    filename_stem: str = "GAD_3D_ELEVATION_AND_HALF_PLAN",
    sheet_code: str = "GAD01",
) -> dict[str, Any]:
    """Compose a complete 2D Bridge GAD directly from 3D Concrete DXF meshes + IRC Drafting Rules + Saved Style."""
    out_dir.mkdir(parents=True, exist_ok=True)
    style = load_style_profile(style_id)
    ho = json.loads(handover_json_path.read_text(encoding="utf-8"))
    pm = ho.get("project_meta") or {}
    gm = ho.get("geometry_3d") or ho.get("geometry") or {}
    ms = ho.get("materials_and_soil") or {}
    hy = gm.get("levels_and_hydraulics") or ho.get("hydraulics_and_levels") or {}
    cs = ho.get("component_shapes") or gm.get("component_shapes") or {}
    _code_use = str(ho.get("bridge_type_code") or ho.get("bridge_family") or "")
    fam = canonical_bridge_family(_code_use, _code_use)
    rule_bundle = get_rules_for(fam, "gad")

    # Prefer `Bridge_3D_Concrete_Only.dxf` if caller passed full `Bridge_3D_BIM.dxf` and concrete-only sits alongside it
    dxf_use = Path(dxf_3d_path)
    if dxf_use.name == "Bridge_3D_BIM.dxf":
        conc_sib = dxf_use.parent / "Bridge_3D_Concrete_Only.dxf"
        if conc_sib.is_file() and conc_sib.stat().st_size > 500:
            dxf_use = conc_sib

    model = Bim3DModel(dxf_use, ho)
    v_elev = model.project_gad_elevation("1. COMPLETE BRIDGE ELEVATION (3D CONCRETE DXF)")
    v_plan = model.project_gad_half_plan("2. HALF TOP PLAN (ABOVE CL) / HALF SECTIONAL PLAN BELOW SOFFIT (BELOW CL)")

    n_spans = max(1, int(gm.get("n_spans") or 1))
    span_exp_mm = float(gm.get("span_exp_m") or 45.0) * 1000.0
    total_len_mm = span_exp_mm * n_spans
    W_mm = float(gm.get("deck_width_m") or 8.5) * 1000.0
    cw_raw = float(gm.get("carriageway_m") or max(4.25, W_mm / 1000.0 - 1.0))
    cw_mm = cw_raw * 1000.0 if cw_raw < 100.0 else cw_raw
    if cw_mm < 3000.0 or cw_mm > W_mm:
        cw_mm = max(3500.0, W_mm - 1000.0)
    D_tot_mm = float(gm.get("total_depth_m") or 2.2) * 1000.0
    wc_mm = float(gm.get("wc_thk_mm") or 65.0)

    # Exact 3D bounds directly from real 3D concrete meshes
    all_bb = model.layer_bbox(ALL_CONCRETE_AND_STEEL_LAYERS) or (-4000.0, -W_mm / 2, -4000.0, total_len_mm + 4000.0, W_mm / 2, 7500.0)
    deck_bb = model.layer_bbox(["CONC_DECK", "CONC_GIRDER", "STEEL_GIRDER"]) or (0.0, -W_mm / 2, 4000.0, total_len_mm, W_mm / 2, 6500.0)
    girder_bb = model.layer_bbox(["CONC_GIRDER", "STEEL_GIRDER", "STEEL_TRUSS", "STEEL_ARCH", "CONC_BARRIER"]) or deck_bb
    fnd_bb = model.layer_bbox(["CONC_FOUNDATION", "CONC_PILES", "CONC_PCC"]) or all_bb
    # CONC_DECK includes approach slabs extending beyond A1/A2; lock support centerlines A1/A2 to true span length centered on girders/barriers!
    mid_span_x = 0.5 * (girder_bb[0] + girder_bb[3])
    x_deck_0 = mid_span_x - 0.5 * total_len_mm
    x_deck_1 = mid_span_x + 0.5 * total_len_mm
    z_deck_top = deck_bb[5]
    z_soffit = girder_bb[2] if model.layer_bbox(["CONC_GIRDER", "STEEL_GIRDER"]) else deck_bb[2]
    z_fdn_bot = fnd_bb[2]
    z_gl = 0.0  # Bridge_3D_BIM.dxf sets GL / lowest_bed_rl = 0.0 mm
    mid_x_1 = x_deck_0 + 0.5 * span_exp_mm

    # Optional Typical Cross-Section at Mid-Span (default ON for A1/A0 sheets, OFF for compact A3 unless requested)
    SW, SH, paper_name, sf = _scale_style_to_paper(style, paper)
    show_xs = include_section if include_section is not None else (paper_name in ("A1", "A0"))
    v_xs = None
    if show_xs:
        v_xs = model.slice_plane(
            "X",
            mid_x_1,
            title=f"3. TYPICAL CROSS-SECTION AT MID-SPAN",
            conc_layers=["CONC_GIRDER", "CONC_DECK", "CONC_BARRIER", "STEEL_GIRDER", "STEEL_TRUSS", "STEEL_ARCH"],
            rebar_layers=[],
        )
        if not v_xs["concrete_segments"]:
            v_xs = None

    # Levels (m) & River/Dry classification
    frl_m = float(hy.get("frl_m") or 109.500)
    gl_m = float(hy.get("gl_m") or (frl_m - max(4.0, (z_deck_top - z_gl) / 1000.0)))
    soffit_m = float(hy.get("soffit_rl_m") or (frl_m - (D_tot_mm + wc_mm) / 1000.0))
    fdn_m = float(hy.get("founding_rl_m") or (gl_m + z_fdn_bot / 1000.0))
    hfl_raw = hy.get("hfl_m")
    is_river = hfl_raw is not None and str(hy.get("crossing_mode") or "").lower().find("dry") < 0
    hfl_m = float(hfl_raw) if is_river else None
    scour_m = float(hy["scour_rl_m"]) if (is_river and hy.get("scour_rl_m") is not None) else None
    if scour_m is not None and scour_m < gl_m - 25.0 and 0.1 <= scour_m <= 25.0:
        # Guard: if handover stored scour depth (e.g. 1.51 m) instead of Scour RL, convert cleanly relative to GL!
        scour_m = round(gl_m - scour_m, 3)
    # Convert RLs to exact DXF Z-mm coordinates relative to GL = 0.0
    z_hfl = (hfl_m - gl_m) * 1000.0 if hfl_m is not None else None
    z_scour = (scour_m - gl_m) * 1000.0 if scour_m is not None else None

    # Layout regions strictly respecting the saved style's `titleblock.layout_type` scaled to `paper`
    tb_cfg = style.get("titleblock") or {}
    layout_type = str(tb_cfg.get("layout_type") or "bottom_strip")
    bc_cfg = style.get("bar_callouts") or {}
    dm_cfg = style.get("dimensions") or {}
    ty_cfg = style.get("typography") or {}
    bshape = str(bc_cfg.get("bubble_shape") or "circle")
    arrow_type = str(dm_cfg.get("arrow_type") or "closed_filled")
    font_file = str(ty_cfg.get("font_file") or "romans.shx")

    ob_m = max(4.0, 5.0 * sf)
    ib_m = max(8.0, 10.0 * sf)
    ib_x0, ib_y0, ib_x1, ib_y1 = ib_m, ib_m, SW - ib_m, SH - ib_m

    if layout_type in ("right_strip", "corner_box"):
        tower_w = round((230.0 if tables else 135.0) * sf, 1)
        tb_h = round(102.0 * sf, 1)
        if not tables and layout_type == "corner_box":
            tb_box = (ib_x1 - round(190.0 * sf, 1), ib_y0, ib_x1, ib_y0 + round(58.0 * sf, 1))
            work_rect = (ib_x0 + 4.0 * sf, ib_y0 + round(62.0 * sf, 1), ib_x1 - 4.0 * sf, ib_y1 - 4.0 * sf)
            sched_rect = None
        else:
            split_x = ib_x1 - tower_w
            tb_box = (split_x, ib_y0, ib_x1, ib_y0 + tb_h)
            work_rect = (ib_x0 + 4.0 * sf, ib_y0 + 4.0 * sf, split_x - 5.0 * sf, ib_y1 - 4.0 * sf)
            sched_rect = (split_x + 2.0 * sf, ib_y0 + tb_h + 3.0 * sf, ib_x1 - 2.0 * sf, ib_y1 - 3.0 * sf) if tables else None
    else:
        tb_h = round((40.0 if paper_name in ("A1", "A0") else 24.0) * (1.0 if paper_name == "A1" else max(0.50, sf)), 1)
        if paper_name == "A3":
            tb_h = 15.0
        tb_box = (ib_x0, ib_y0, ib_x1, ib_y0 + tb_h)
        if tables:
            sched_w = round(235.0 * sf, 1)
            work_rect = (ib_x0 + 4.0 * sf, ib_y0 + tb_h + 4.0 * sf, ib_x1 - sched_w - 6.0 * sf, ib_y1 - 4.0 * sf)
            sched_rect = (ib_x1 - sched_w, ib_y0 + tb_h + 4.0 * sf, ib_x1 - 3.0 * sf, ib_y1 - 4.0 * sf)
        else:
            work_rect = (ib_x0 + 4.0 * sf, ib_y0 + tb_h + 4.0 * sf, ib_x1 - 4.0 * sf, ib_y1 - 4.0 * sf)
            sched_rect = None

    wx0, wy0, wx1, wy1 = work_rect
    # If showing Typical Cross-Section AND not tables on bottom_strip, put Cross-Section neatly on right side of work_rect!
    xs_rect: tuple[float, float, float, float] | None = None
    if v_xs is not None:
        xs_w = round(0.27 * (wx1 - wx0), 1)
        xs_rect = (wx1 - xs_w, wy0, wx1, wy1)
        wx1 = wx1 - xs_w - 5.0 * sf

    # Compute uniform horizontal scale for BOTH Elevation & Half-Plan so A1 / Piers / A2 align vertically 1:1!
    has_qcone_plan = str(cs.get("wing_wall_type") or "return_parallel") == "return_parallel" and bool(cs.get("wing_stone_pitching"))
    h_cone_plan_mm = max(1500.0, z_deck_top - z_gl)
    r_trans_plan_mm = min(2.0 * h_cone_plan_mm, 8500.0) if has_qcone_plan else 0.0
    ap_w_plan_mm = 1150.0 if has_qcone_plan else 0.0
    x_min_w = min(v_elev["bbox_uv"][0], v_plan["bbox_uv"][0]) - (3400.0 if has_qcone_plan else 2200.0)
    x_max_w = max(v_elev["bbox_uv"][2], v_plan["bbox_uv"][2]) + (3400.0 if has_qcone_plan else 2200.0)
    z_min_w = min(v_elev["bbox_uv"][1], z_fdn_bot) - 1000.0
    z_max_w = max(v_elev["bbox_uv"][3], z_deck_top + 1100.0)
    y_min_w = v_plan["bbox_uv"][1]
    y_max_w = max(v_plan["bbox_uv"][3], (0.5 * W_mm + r_trans_plan_mm + ap_w_plan_mm + 1600.0) if has_qcone_plan else v_plan["bbox_uv"][3])

    left_rail_pad = max(28.0, 50.0 * sf)
    right_pad = max(18.0, 32.0 * sf)
    avail_w = max(80.0, (wx1 - wx0) - left_rail_pad - right_pad)
    avail_h_total = max(60.0, (wy1 - wy0) - 38.0 * sf)
    avail_h_elev = 0.48 * avail_h_total
    avail_h_plan = 0.44 * avail_h_total

    scale = max(
        _pick_scale(x_max_w - x_min_w, avail_w),
        _pick_scale(z_max_w - z_min_w, avail_h_elev),
        _pick_scale(y_max_w - y_min_w, avail_h_plan),
    )
    k = 1.0 / scale

    x_mid_w = 0.5 * (x_min_w + x_max_w)
    cx_sheet = wx0 + left_rail_pad + 0.5 * avail_w

    # Vertical split inside work_rect: Top 53% Elevation, Bottom 47% Half-Plan
    y_split = wy0 + 0.46 * (wy1 - wy0)
    z_mid_w = 0.5 * (z_min_w + z_max_w)
    cy_elev = y_split + 0.50 * (wy1 - y_split)
    y_mid_w = 0.5 * (y_min_w + y_max_w)
    cy_plan = wy0 + 0.50 * (y_split - wy0)

    def sx(wx: float) -> float:
        return cx_sheet + (wx - x_mid_w) * k

    def sz(wz: float) -> float:
        return cy_elev + (wz - z_mid_w) * k

    def sy(wy: float) -> float:
        return cy_plan + (wy - y_mid_w) * k

    # Support X centers (A1, P1..Pn, A2) directly from 3D concrete DXF meshes!
    pier_xs_raw = [px for px in model.detect_pier_x_centers() if (x_deck_0 + 2000.0) < px < (x_deck_1 - 2000.0)]
    if len(pier_xs_raw) != max(0, n_spans - 1):
        pier_xs_raw = [x_deck_0 + i * span_exp_mm for i in range(1, n_spans)]
    a1_x = x_deck_0
    a2_x = x_deck_1
    support_pts: list[tuple[str, float]] = [("A1", a1_x)]
    for pi, px in enumerate(pier_xs_raw, start=1):
        support_pts.append((f"P{pi}", px))
    support_pts.append(("A2", a2_x))

    # Metadata
    proj_title = str(pm.get("project_title") or f"{n_spans}x{span_exp_mm / 1000.0:g}m {fam.replace('_', ' ').upper()} BRIDGE")
    client_name = str(pm.get("client_name") or "EXECUTIVE ENGINEER, PWD (B&R) DIVISION")
    consultant = str(pm.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES")
    drg_prefix = str(pm.get("drawing_prefix") or "DLCS/BRG/2026")
    drg_no = f"{drg_prefix}/{sheet_code}"
    cmd_name = re.sub(r"[^A-Z0-9_]", "", f"DL_{sheet_code}_{paper_name}".upper())[:18] or "DL_GAD3D"

    # Build Standalone AutoLISP (.lsp)
    prim_src = PRIMITIVES_PATH.read_text(encoding="utf-8").strip()
    dim_txt = max(1.65, float(ty_cfg.get("dim_txt_h_mm") or 2.2) * max(0.76, sf))
    dim_asz = max(1.45, float(dm_cfg.get("dimasz_mm") or 2.2) * max(0.75, sf))
    dim_blk = "_ARCHTICK" if arrow_type == "architectural_tick" else ""

    lines: list[str] = [
        ";; ============================================================================",
        f";; {_esc(consultant)} — TRUE 3D-CONCRETE-DXF BRIDGE GAD ({paper_name})",
        f";; BRIDGE FAMILY : {fam.upper()} ({n_spans} x {span_exp_mm / 1000.0:g} m) | STYLE : {style['style_id']}",
        f";; SOURCE 3D DXF : {_esc(dxf_use.name)} ({len(model.meshes)} concrete/steel 3D meshes)",
        f";; TABLES MODE   : {'ON (Salient Features + IRC General Notes)' if tables else 'OFF (Clean Full-Width Views)'}",
        ";; ============================================================================",
        prim_src,
        "",
        f"(setq *DL_SHEET_W* {SW:.1f} *DL_SHEET_H* {SH:.1f})",
        f'(setq *DL_STYLE_ID* "{_esc(style["style_id"])}")',
        "",
        f"(defun c:{cmd_name} (/ old_cm old_os)",
        '  (setq old_cm (getvar "CMDECHO") old_os (getvar "OSMODE"))',
        '  (setvar "CMDECHO" 0) (setvar "OSMODE" 0) (setvar "LWDISPLAY" 0)',
        f'  (setvar "LTSCALE" {max(0.45, 0.85 * sf):.2f})',
        "  (dl-ensure-ltypes)",
    ]

    layer_defs = [
        ("BORDER", *_layer_cfg(style, "BORDER_HEAVY", 7, 35)),
        ("TITLEBLOCK", *_layer_cfg(style, "TITLEBLOCK", 8, 20)),
        ("TITLEBLOCK_TEXT", 7, "CONTINUOUS", 18),
        ("CONSULTANT_LOGO", 140, "CONTINUOUS", 25),
        ("VIEW_TITLES", 2, "CONTINUOUS", 25),
        ("CONCRETE", *_layer_cfg(style, "CONCRETE_OUTLINE", 3, 25)),
        ("CONCRETE_HIDDEN", *_layer_cfg(style, "CONCRETE_HIDDEN", 8, 13, "DASHED")),
        ("SECTION_CENTER", *_layer_cfg(style, "CENTERLINE", 1, 13, "CENTER")),
        ("BEARING", 40, "CONTINUOUS", 18),
        ("EARTH", 30, "CONTINUOUS", 18),
        ("WATER", 5, "DASHED", 18),
        ("DIMENSIONS", *_layer_cfg(style, "DIMENSIONS", 4, 13)),
        ("TEXT_LABELS", *_layer_cfg(style, "TEXT_LABELS", 92, 15)),
        ("SCHEDULE_GRID", *_layer_cfg(style, "SCHEDULE_GRID", 4, 15)),
        ("SCHEDULE_TEXT", 7, "CONTINUOUS", 15),
        ("NOTES", 7, "CONTINUOUS", 15),
        ("HATCHING", *_layer_cfg(style, "HATCHING", 8, 9)),
    ]
    for lname, aci, lt, lw in layer_defs:
        lines.append(f'  (dl-make-layer "{lname}" {aci} "{lt}" {lw})')

    lines.extend([
        '  (if (not (tblsearch "STYLE" "DL_ROMANS"))',
        f'    (entmake (list \'(0 . "STYLE") \'(100 . "AcDbSymbolTableRecord") \'(100 . "AcDbTextStyleTableRecord") \'(2 . "DL_ROMANS") \'(70 . 0) \'(40 . 0.0) \'(41 . 0.85) \'(3 . "{_esc(font_file)}")))',
        "  )",
        '  (setvar "DIMTXSTY" "DL_ROMANS")',
        '  (setvar "DIMCLRD" 256) (setvar "DIMCLRE" 256) (setvar "DIMCLRT" 256)',
        f'  (setvar "DIMLFAC" 1.0) (setvar "DIMTXT" {dim_txt:.2f}) (setvar "DIMASZ" {dim_asz:.2f})',
        f'  (setvar "DIMBLK" "{dim_blk}")',
        '  (setvar "DIMTAD" 1) (setvar "DIMTIH" 0) (setvar "DIMTOH" 0)',
        '  (command "_.DIMSTYLE" "_S" "DL_DIM_GAD")',
        "",
        "  ;; --- SHEET BORDERS ---",
        f'  (dl-rect "TITLEBLOCK" {ob_m:.2f} {ob_m:.2f} {SW - ob_m:.2f} {SH - ob_m:.2f})',
        f'  (dl-rect "BORDER" {ib_x0:.2f} {ib_y0:.2f} {ib_x1:.2f} {ib_y1:.2f})',
    ])

    # Style-Matched Titleblock
    tx0, ty0, tx1, ty1 = tb_box
    cross_str = f"RIVER / HFL {hfl_m:.3f}m" if (is_river and hfl_m is not None) else f"DRY / HIGHWAY (FRL {frl_m:.3f}m)"
    if layout_type in ("right_strip", "corner_box"):
        if layout_type == "right_strip":
            lines.append(f'  (dl-line "BORDER" {tx0:.2f} {ib_y0:.2f} {tx0:.2f} {ib_y1:.2f})')
        lines.append(f'  (dl-rect "TITLEBLOCK" {tx0:.2f} {ty0:.2f} {tx1:.2f} {ty1:.2f})')
        r_steps = [ty0 + f * (ty1 - ty0) for f in (0.20, 0.42, 0.65, 0.84)]
        for ry in r_steps:
            lines.append(f'  (dl-line "TITLEBLOCK" {tx0:.2f} {ry:.2f} {tx1:.2f} {ry:.2f})')
        tcx = 0.5 * (tx0 + tx1)
        lines.append(f'  (dl-text "CONSULTANT_LOGO" {tcx:.2f} {0.5 * (r_steps[3] + ty1):.2f} {max(2.0, 2.9 * sf):.2f} "{_esc(consultant[:34])}" 0.0 1 2 0.84)')
        lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (r_steps[2] + r_steps[3]) + 2.2 * sf:.2f} {max(1.5, 1.9 * sf):.2f} "CLIENT: {_esc(client_name[:42])}" 0.0 1 2 0.80)')
        lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (r_steps[2] + r_steps[3]) - 2.5 * sf:.2f} {max(1.5, 2.0 * sf):.2f} "{_esc(proj_title[:44])}" 0.0 1 2 0.80)')
        lines.append(f'  (dl-text "VIEW_TITLES" {tcx:.2f} {0.5 * (r_steps[1] + r_steps[2]):.2f} {max(1.7, 2.2 * sf):.2f} "GENERAL ARRANGEMENT DRAWING (3D DXF)" 0.0 1 2 0.80)')
        lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (r_steps[0] + r_steps[1]):.2f} {max(1.4, 1.85 * sf):.2f} "SCALE 1:{int(round(scale))} ({paper_name}) | {_esc(cross_str)}" 0.0 1 2 0.80)')
        lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {tcx:.2f} {0.5 * (ty0 + r_steps[0]):.2f} {max(1.7, 2.3 * sf):.2f} "DRG NO: {_esc(drg_no)} | STYLE: {_esc(style["style_id"].upper())}" 0.0 1 2 0.82)')
    else:
        lines.append(f'  (dl-rect "TITLEBLOCK" {tx0:.2f} {ty0:.2f} {tx1:.2f} {ty1:.2f})')
        cols = [tx0 + f * (tx1 - tx0) for f in (0.0, 0.50, 0.76, 1.0)]
        for cx in cols[1:-1]:
            lines.append(f'  (dl-line "TITLEBLOCK" {cx:.2f} {ty0:.2f} {cx:.2f} {ty1:.2f})')
        th_tb = max(1.55, 2.05 * sf)
        prj_w = _wrap_words(f"PROJECT: {proj_title}", 92, 2)
        for pi_idx, pln_s in enumerate(prj_w):
            yp_s = (ty0 + (0.76 - 0.16 * pi_idx) * (ty1 - ty0)) if len(prj_w) > 1 else (ty0 + 0.68 * (ty1 - ty0))
            lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[0] + 3.0:.2f} {yp_s:.2f} {th_tb:.2f} "{_esc(pln_s)}" 0.0 0 2 0.78)')
        lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[0] + 3.0:.2f} {ty0 + 0.24 * (ty1 - ty0):.2f} {max(1.45, 1.90 * sf):.2f} "DRG: GENERAL ARRANGEMENT — COMPLETE ELEVATION & HALF-FULL / HALF-SECTIONAL PLAN (3D DXF)" 0.0 0 2 0.82)')
        lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[1] + 3.0:.2f} {ty0 + 0.68 * (ty1 - ty0):.2f} {max(1.5, 2.0 * sf):.2f} "SCALE: 1:{int(round(scale))} ({paper_name}) | DRG: {_esc(drg_no)}" 0.0 0 2 0.82)')
        lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {cols[1] + 3.0:.2f} {ty0 + 0.28 * (ty1 - ty0):.2f} {max(1.4, 1.85 * sf):.2f} "{_esc(cross_str)} | STYLE: {_esc(style["style_id"])}" 0.0 0 2 0.82)')
        lines.append(f'  (dl-text "CONSULTANT_LOGO" {0.5 * (cols[2] + cols[3]):.2f} {ty0 + 0.70 * (ty1 - ty0):.2f} {max(1.75, 2.35 * sf):.2f} "{_esc(consultant)}" 0.0 1 2 0.82)')
        cli_w = _wrap_words(f"CLIENT: {client_name}", 46, 2)
        for ci_idx, cln_s in enumerate(cli_w):
            yc_s = (ty0 + (0.38 - 0.15 * ci_idx) * (ty1 - ty0)) if len(cli_w) > 1 else (ty0 + 0.24 * (ty1 - ty0))
            lines.append(f'  (dl-text "TITLEBLOCK_TEXT" {0.5 * (cols[2] + cols[3]):.2f} {yc_s:.2f} {max(1.25, 1.65 * sf):.2f} "{_esc(cln_s)}" 0.0 1 2 0.76)')

    def add_hdim(x1_w: float, y1_s: float, x2_w: float, y2_s: float, dim_y_s: float, txt: str) -> None:
        if abs(sx(x2_w) - sx(x1_w)) < 5.0:
            return
        lines.extend([
            '  (setvar "CLAYER" "DIMENSIONS")',
            f'  (command "_.DIMLINEAR" (list {sx(x1_w):.2f} {y1_s:.2f} 0.0) (list {sx(x2_w):.2f} {y2_s:.2f} 0.0) "_H" "_T" "{_esc(txt)}" (list {0.5 * (sx(x1_w) + sx(x2_w)):.2f} {dim_y_s:.2f} 0.0))',
        ])

    def add_vdim(x_s: float, y1_s: float, y2_s: float, dim_x_s: float, txt: str) -> None:
        if abs(y2_s - y1_s) < 4.5:
            return
        lines.extend([
            '  (setvar "CLAYER" "DIMENSIONS")',
            f'  (command "_.DIMLINEAR" (list {x_s:.2f} {y1_s:.2f} 0.0) (list {x_s:.2f} {y2_s:.2f} 0.0) "_V" "_T" "{_esc(txt)}" (list {dim_x_s:.2f} {0.5 * (y1_s + y2_s):.2f} 0.0))',
        ])

    # =========================================================================
    # VIEW 1: COMPLETE BRIDGE ELEVATION (PROJECTED 1:1 FROM 3D CONCRETE DXF!)
    # =========================================================================
    y_elev_title = wy1 - max(4.5, 6.5 * sf)
    vt_h = max(2.4, 3.6 * sf)
    lines.append("  ;; --- VIEW 1: COMPLETE BRIDGE ELEVATION (3D CONCRETE DXF PROJECTION) ---")
    lines.append(f'  (dl-title-ul {cx_sheet:.2f} {y_elev_title:.2f} {vt_h:.2f} "1. COMPLETE BRIDGE ELEVATION (SCALE 1:{int(round(scale))})")')

    # Earth / Ground Line + Embankment 1:1.5 slope & hatch ticks (IRC GAD-ABUT-04)
    y_gl_s = sz(z_gl)
    lines.append(f'  (dl-line "EARTH" {sx(x_min_w):.2f} {y_gl_s:.2f} {sx(x_max_w):.2f} {y_gl_s:.2f})')
    gx = x_min_w + 1000.0
    step_g = max(1500.0, (x_max_w - x_min_w) / 36.0)
    while gx < x_max_w - 600.0:
        px = sx(gx)
        lines.append(f'  (dl-line "EARTH" {px:.2f} {y_gl_s:.2f} {px - 1.5 * max(0.7, sf):.2f} {y_gl_s - 2.0 * max(0.7, sf):.2f})')
        gx += step_g

    # Embankment 1:1.5 toe slopes behind A1 and A2
    h_emb = max(2000.0, z_deck_top - z_gl)
    lines.append(f'  (dl-line "EARTH" {sx(x_min_w):.2f} {sz(z_deck_top):.2f} {sx(x_deck_0):.2f} {sz(z_deck_top):.2f})')
    lines.append(f'  (dl-line "EARTH" {sx(x_deck_1):.2f} {sz(z_deck_top):.2f} {sx(x_max_w):.2f} {sz(z_deck_top):.2f})')

    # HFL Water Line + Flow Direction (IRC GAD-HYD-03, River Crossing ONLY)
    if is_river and z_hfl is not None and hfl_m is not None:
        y_hfl_s = sz(z_hfl)
        lines.append(f'  (dl-line "WATER" {sx(x_deck_0):.2f} {y_hfl_s:.2f} {sx(x_deck_1):.2f} {y_hfl_s:.2f})')
        lines.append(f'  (dl-text "WATER" {sx(mid_x_1):.2f} {y_hfl_s + 1.4 * max(0.75, sf):.2f} {max(1.5, 2.0 * sf):.2f} "HFL {hfl_m:.3f}m (FLOW --->)" 0.0 1 0 0.85)')
    if is_river and z_scour is not None and scour_m is not None:
        y_sc_s = sz(z_scour)
        lines.append(f'  (dl-line "CONCRETE_HIDDEN" {sx(x_deck_0):.2f} {y_sc_s:.2f} {sx(x_deck_1):.2f} {y_sc_s:.2f})')

    # ALL Projected 3D Concrete/Steel/Bearing Segments in Elevation!
    for seg in v_elev["concrete_segments"]:
        cad_lay = seg.get("cad_layer") or "CONCRETE"
        p1, p2 = seg["p1"], seg["p2"]
        lines.append(f'  (dl-line "{cad_lay}" {sx(p1[0]):.2f} {sz(p1[1]):.2f} {sx(p2[0]):.2f} {sz(p2[1]):.2f})')

    # Support Gridlines & Style Bubbles (A1, P1..Pn, A2) spanning Elevation cleanly
    y_bub_s = min(y_elev_title - max(6.0, 9.5 * sf), sz(z_max_w) + max(7.5, 11.0 * sf))
    bub_r = max(2.6, 3.8 * sf)
    for stag, wx_sup in support_pts:
        xs_sup = sx(wx_sup)
        lines.append(f'  (dl-line "SECTION_CENTER" {xs_sup:.2f} {sz(z_fdn_bot) - 3.0 * sf:.2f} {xs_sup:.2f} {y_bub_s - bub_r:.2f})')
        _emit_grid_bubble(lines, xs_sup, y_bub_s, stag, bshape, bub_r)

    # Left RL Datum Rail (IRC GAD-RL-01) — auto-deconflict vertical spacing so labels NEVER collide!
    x_datum_rail = max(wx0 + 26.0 * sf, sx(x_min_w) - 3.0 * sf)
    datum_entries: list[tuple[float, str, float, str]] = [
        (sz(z_deck_top + wc_mm), "FRL", frl_m, "TEXT_LABELS"),
        (sz(z_soffit), "SOFFIT", soffit_m, "TEXT_LABELS"),
        (sz(z_gl), "GL/BED", gl_m, "EARTH"),
        (sz(z_fdn_bot), "FDN RL", fdn_m, "TEXT_LABELS"),
    ]
    if is_river and z_hfl is not None and hfl_m is not None:
        datum_entries.append((sz(z_hfl), "HFL", hfl_m, "WATER"))
    if is_river and z_scour is not None and scour_m is not None:
        datum_entries.append((sz(z_scour), "SCOUR", scour_m, "CONCRETE_HIDDEN"))
    datum_entries.sort(key=lambda t: t[2])
    min_rl_gap = max(3.6, 4.8 * sf)
    last_y = -9999.0
    for ry_s, lbl, rl_v, d_lay in datum_entries:
        ry_use = max(ry_s, last_y + min_rl_gap)
        _emit_rl_datum_tick(lines, x_datum_rail, ry_use, lbl, rl_v, max(0.70, sf), d_lay)
        last_y = ry_use

    # Elevation Dimensions (Span-by-Span Tier-1 + Overall Length Tier-2 + Total Height)
    y_dim_e1 = sz(z_fdn_bot) - max(5.5, 8.0 * sf)
    y_dim_e2 = y_dim_e1 - max(4.8, 7.2 * sf)
    for i in range(len(support_pts) - 1):
        xa, xb = support_pts[i][1], support_pts[i + 1][1]
        add_hdim(xa, sz(z_fdn_bot), xb, sz(z_fdn_bot), y_dim_e1, f"SPAN = {int(round(abs(xb - xa)))} mm")
    add_hdim(a1_x, sz(z_fdn_bot), a2_x, sz(z_fdn_bot), y_dim_e2, f"TOTAL EXPANSION LENGTH = {int(round(abs(a2_x - a1_x)))} mm")
    add_vdim(sx(a2_x), sz(z_fdn_bot), sz(z_deck_top), sx(x_max_w) + max(5.0, 8.5 * sf), f"H={int(round(z_deck_top - z_fdn_bot))}mm")

    # IRC Abutment Filter Media & Weep Holes Note — placed cleanly BELOW Elevation dims (never overlapping A1 concrete!)
    th_lbl = max(1.45, 2.0 * sf)
    if not tables:
        lines.append(
            f'  (dl-text "TEXT_LABELS" {cx_sheet:.2f} {y_dim_e2 - max(4.2, 6.2 * sf):.2f} {th_lbl * 0.90:.2f} '
            f'"NOTE: PROVIDE 600mm GRADED FILTER MEDIA + 100%%c PVC WEEP HOLES @ 1000mm C/C STAGGERED BEHIND ABUTMENTS | 1:1.5 STONE PITCHING" 0.0 1 0 0.78)'
        )

    # =========================================================================
    # VIEW 2: HALF TOP PLAN (Y >= 0) / HALF SECTIONAL PLAN BELOW SOFFIT (Y <= 0)
    # =========================================================================
    y_plan_title = y_split - max(4.2, 6.2 * sf)
    lines.append("  ;; --- VIEW 2: HALF TOP PLAN & HALF SECTIONAL PLAN (3D CONCRETE DXF) ---")
    lines.append(f'  (dl-title-ul {cx_sheet:.2f} {y_plan_title:.2f} {vt_h:.2f} "2. HALF TOP PLAN (ABOVE CL) / HALF SECTIONAL PLAN BELOW SOFFIT (SCALE 1:{int(round(scale))})")')

    # Bridge Longitudinal Centerline (Y = 0) — C/L label kept cleanly to the RIGHT of W-dimension rail (zero overlap!)
    y_cl_s = sy(0.0)
    x_wdim_s = sx(x_max_w) + max(5.5, 9.0 * sf)
    lines.append(f'  (dl-line "SECTION_CENTER" {sx(x_min_w) - 5.0 * sf:.2f} {y_cl_s:.2f} {x_wdim_s + 2.5 * sf:.2f} {y_cl_s:.2f})')
    lines.append(f'  (dl-text "SECTION_CENTER" {x_wdim_s + 3.5 * sf:.2f} {y_cl_s:.2f} {th_lbl:.2f} "C/L BRIDGE" 0.0 0 2 0.82)')

    # ALL Projected 3D Half-Plan Segments!
    for seg in v_plan["concrete_segments"]:
        cad_lay = seg.get("cad_layer") or "CONCRETE"
        p1, p2 = seg["p1"], seg["p2"]
        lines.append(f'  (dl-line "{cad_lay}" {sx(p1[0]):.2f} {sy(p1[1]):.2f} {sx(p2[0]):.2f} {sy(p2[1]):.2f})')

    # K-152: Consultant-Standard Quarter-Cone Stone Pitching (1:1.5 / 1:2) + Curved Toe Wall & Boulder Apron in Half-Top Plan!
    if str(cs.get("wing_wall_type") or "return_parallel") == "return_parallel" and bool(cs.get("wing_stone_pitching")):
        h_cone_mm = max(1500.0, z_deck_top - z_gl)
        rw_l_mm = max(3500.0, float(gm.get("approach_slab_len_m") or 3.5) * 1000.0 + 400.0)
        r_long_mm = min(1.5 * h_cone_mm, rw_l_mm + 450.0)
        r_trans_mm = min(2.0 * h_cone_mm, 8500.0)
        ap_w_mm = 1150.0
        for ab_x_w, sgn_b in ((a1_x, -1.0), (a2_x, 1.0)):
            x_piv_w = ab_x_w + sgn_b * rw_l_mm
            y_piv_w = 0.5 * W_mm  # Half Top Plan (Y >= 0)
            # Approach slab label in Half Top Plan
            lines.append(f'  (dl-text "TEXT_LABELS" {sx(ab_x_w + sgn_b * 0.52 * rw_l_mm):.2f} {sy(0.24 * W_mm):.2f} {max(1.2, 1.55 * sf):.2f} "RCC APPROACH SLAB" 0.0 1 2 0.78)')
            # Radial 1:1.5 stone pitching slope rays + Curved Toe Wall + Outer Boulder Apron Arc
            toe_pts, apr_pts = [], []
            n_q = 16
            for kq in range(n_q + 1):
                th = (kq / n_q) * (0.5 * math.pi)
                xt = x_piv_w - sgn_b * r_long_mm * math.sin(th)
                yt = y_piv_w + r_trans_mm * math.cos(th)
                xa_o = x_piv_w - sgn_b * (r_long_mm + ap_w_mm) * math.sin(th)
                ya_o = y_piv_w + (r_trans_mm + ap_w_mm) * math.cos(th)
                toe_pts.append((sx(xt), sy(yt)))
                apr_pts.append((sx(xa_o), sy(ya_o)))
                if 0 < kq < n_q:
                    lines.append(f'  (dl-line "EARTH" {sx(x_piv_w):.2f} {sy(y_piv_w):.2f} {sx(xt):.2f} {sy(yt):.2f})')
                if kq < n_q:
                    # Stone cobble hatching ticks inside outer boulder apron band
                    lines.append(f'  (dl-line "HATCHING" {sx(xt):.2f} {sy(yt):.2f} {sx(xa_o):.2f} {sy(ya_o):.2f})')
            toe_str = " ".join(f"(list {px:.2f} {py:.2f})" for px, py in toe_pts)
            apr_str = " ".join(f"(list {px:.2f} {py:.2f})" for px, py in apr_pts)
            lines.append(f'  (dl-poly "CONCRETE" (list {toe_str}) nil)')
            lines.append(f'  (dl-poly "EARTH" (list {apr_str}) nil)')
            # Parallel 1:2 approach embankment slope lines extending outward behind x_piv_w (matching Consultant Half Top Plan!)
            x_emb_ext = x_piv_w + sgn_b * 2600.0
            lines.append(f'  (dl-line "EARTH" {sx(x_piv_w):.2f} {sy(y_piv_w):.2f} {sx(x_emb_ext):.2f} {sy(y_piv_w):.2f})')
            lines.append(f'  (dl-line "EARTH" {sx(x_piv_w):.2f} {sy(y_piv_w + r_trans_mm):.2f} {sx(x_emb_ext):.2f} {sy(y_piv_w + r_trans_mm):.2f})')
            for ke in range(1, 5):
                xe_l = x_piv_w + sgn_b * (ke / 5.0) * 2600.0
                lines.append(f'  (dl-line "HATCHING" {sx(xe_l):.2f} {sy(y_piv_w):.2f} {sx(xe_l):.2f} {sy(y_piv_w + r_trans_mm):.2f})')
            lines.append(f'  (dl-text "EARTH" {sx(x_piv_w - sgn_b * 0.42 * r_long_mm):.2f} {sy(y_piv_w + 0.56 * r_trans_mm):.2f} {max(1.2, 1.55 * sf):.2f} "1:1.5 STONE PITCHING" 0.0 1 2 0.78)')
            lines.append(f'  (dl-text "EARTH" {sx(x_piv_w + sgn_b * 1300.0):.2f} {sy(y_piv_w + 0.50 * r_trans_mm):.2f} {max(1.15, 1.45 * sf):.2f} "1:2" 0.0 1 2 0.78)')

    # Half-Plan Zone Labels & Bearing Articulation Tags (IRC GAD-PLAN-02 & GAD-BRG-05)
    lines.append(f'  (dl-text "TEXT_LABELS" {cx_sheet:.2f} {sy(0.5 * W_mm) + max(2.2, 3.5 * sf):.2f} {th_lbl:.2f} "HALF TOP PLAN (CARRIAGEWAY {cw_mm / 1000.0:.2f}m | 2.5% CAMBER | IRC:5 CRASH BARRIER)" 0.0 1 0 0.84)')
    lines.append(f'  (dl-text "TEXT_LABELS" {cx_sheet:.2f} {sy(-0.5 * W_mm) - max(3.5, 5.2 * sf):.2f} {th_lbl:.2f} "HALF SECTIONAL PLAN BELOW SOFFIT (GIRDERS, DIAPHRAGMS, BEARINGS, SUBSTRUCTURE & FOOTINGS)" 0.0 1 0 0.84)')

    if rule_bundle["bridge_profile"].get("has_bearings", True):
        for s_idx, (stag, wx_sup) in enumerate(support_pts):
            art_lbl = "FX/TG" if s_idx == 0 else "LG/FR"
            lines.append(f'  (dl-text "BEARING" {sx(wx_sup):.2f} {sy(-0.32 * W_mm):.2f} {max(1.35, 1.85 * sf):.2f} "{stag}:{art_lbl}" 0.0 1 2 0.80)')

    # Plan Width Dimensions
    add_vdim(sx(a2_x), sy(-0.5 * W_mm), sy(0.5 * W_mm), x_wdim_s, f"W={int(round(W_mm))}mm")
    add_vdim(sx(a1_x), sy(0.0), sy(0.5 * cw_mm), sx(x_min_w) - max(4.5, 7.5 * sf), f"CW/2={int(round(0.5 * cw_mm))}")

    # =========================================================================
    # VIEW 3 (OPTIONAL): TYPICAL CROSS-SECTION AT MID-SPAN (3D DXF SLICE)
    # =========================================================================
    if v_xs is not None and xs_rect is not None:
        xx0, xy0, xx1, xy1 = xs_rect
        u0, v0, u1, v1 = v_xs["bbox_uv"]
        sc_xs = _pick_scale(max(500.0, u1 - u0), (xx1 - xx0) - 24.0 * sf, max(500.0, v1 - v0), (xy1 - xy0) - 42.0 * sf)
        k_xs = 1.0 / sc_xs
        cx_xs = 0.5 * (xx0 + xx1)
        cy_xs = 0.5 * (xy0 + xy1)
        cu_xs = 0.5 * (u0 + u1)
        cv_xs = 0.5 * (v0 + v1)

        def mxs(u: float, v: float) -> tuple[float, float]:
            return cx_xs + (u - cu_xs) * k_xs, cy_xs + (v - cv_xs) * k_xs

        lines.append("  ;; --- VIEW 3: TYPICAL CROSS-SECTION AT MID-SPAN (3D DXF SLICE) ---")
        lines.append(f'  (dl-title-ul {cx_xs:.2f} {xy1 - max(4.5, 6.5 * sf):.2f} {vt_h * 0.92:.2f} "3. TYPICAL CROSS-SECTION (1:{int(round(sc_xs))})")')
        for seg in v_xs["concrete_segments"]:
            x1p, y1p = mxs(seg["p1"][0], seg["p1"][1])
            x2p, y2p = mxs(seg["p2"][0], seg["p2"][1])
            lines.append(f'  (dl-line "CONCRETE" {x1p:.2f} {y1p:.2f} {x2p:.2f} {y2p:.2f})')
        clx, cly0 = mxs(0.0, v0)
        _, cly1 = mxs(0.0, v1)
        lines.append(f'  (dl-line "SECTION_CENTER" {clx:.2f} {cly0 - 4.0 * sf:.2f} {clx:.2f} {cly1 + 5.0 * sf:.2f})')
        p_l, p_r = mxs(u0, v0), mxs(u1, v0)
        _, p_t = mxs(u1, v1)
        lines.extend([
            '  (setvar "CLAYER" "DIMENSIONS")',
            f'  (command "_.DIMLINEAR" (list {p_l[0]:.2f} {p_l[1]:.2f} 0.0) (list {p_r[0]:.2f} {p_r[1]:.2f} 0.0) "_H" "_T" "OVERALL WIDTH = {int(round(u1 - u0))} mm" (list {cx_xs:.2f} {p_l[1] - 7.5 * sf:.2f} 0.0))',
            f'  (command "_.DIMLINEAR" (list {p_r[0]:.2f} {p_r[1]:.2f} 0.0) (list {p_r[0]:.2f} {p_t:.2f} 0.0) "_V" "_T" "D={int(round(v1 - v0))}" (list {p_r[0] + 7.5 * sf:.2f} {0.5 * (p_r[1] + p_t):.2f} 0.0))',
        ])

    # =========================================================================
    # OPTIONAL SALIENT FEATURES TABLE & IRC GENERAL NOTES (`--tables on`)
    # =========================================================================
    if tables and sched_rect is not None:
        sx0, sy0, sx1, sy1 = sched_rect
        cur_y = sy1 - 4.0 * sf
        sw_s = sx1 - sx0
        lines.append("  ;; --- SALIENT FEATURES & IRC GENERAL NOTES ---")
        lines.append(f'  (dl-title-ul {0.5 * (sx0 + sx1):.2f} {cur_y:.2f} {max(2.0, 2.7 * sf):.2f} "SALIENT BRIDGE FEATURES")')
        cur_y -= 5.0 * sf

        f_prof = str(cs.get("footing_profile") or (cs.get("footing") or {}).get("profile") or "sloped").replace("_", " ").upper()
        w_type = str(cs.get("wing_wall_type") or (cs.get("wing_wall") or {}).get("type") or "return_parallel").replace("_", " ").upper()
        w_slope = cs.get("wing_slope_ratio")
        if w_slope and "SPLAY" in w_type:
            w_type = f"{w_type} (1:{w_slope:g})"
        p_prof = str(cs.get("pier_cap_profile") or (cs.get("pier_cap") or {}).get("profile") or "curved_cantilever").replace("_", " ").upper()
        a_prof = str(cs.get("abut_cap_profile") or p_prof).replace("_", " ").upper()
        salient_rows = [
            ("BRIDGE TYPE", rule_bundle["bridge_profile"].get("display_name", fam.upper())),
            ("SPAN ARRANGEMENT", f"{n_spans} x {span_exp_mm / 1000.0:g} m (Total {total_len_mm / 1000.0:g} m)"),
            ("DECK / CARRIAGEWAY", f"{W_mm / 1000.0:.2f} m / {cw_mm / 1000.0:.2f} m"),
            ("CONCRETE / STEEL", f"M{int(round(float(ms.get('fck_girder_mpa') or 35)))} / {ms.get('rebar_grade', 'Fe500D')}"),
            ("SEISMIC / EXPOSURE", f"{(ms.get('seismic') or {}).get('zone', 'Zone IV')} / {ms.get('exposure_class', 'Moderate')}"),
            ("CROSSING / FRL", cross_str),
            ("GL / FOUNDING RL", f"{gl_m:.3f} m / {fdn_m:.3f} m"),
            ("3D FOOTING / WING", f"{f_prof} / {w_type}"),
            ("3D PIER / ABUT CAP", f"{p_prof} / {a_prof}"),
        ]
        row_h = max(4.6, 6.2 * sf)
        split_c = sx0 + 0.42 * sw_s
        th_t = max(1.35, 1.85 * sf)
        for k_s, v_s in salient_rows:
            if cur_y - row_h < sy0 + 45.0 * sf:
                break
            lines.append(f'  (dl-rect "SCHEDULE_GRID" {sx0:.2f} {cur_y - row_h:.2f} {sx1:.2f} {cur_y:.2f})')
            lines.append(f'  (dl-line "SCHEDULE_GRID" {split_c:.2f} {cur_y - row_h:.2f} {split_c:.2f} {cur_y:.2f})')
            ym_r = cur_y - 0.5 * row_h
            lines.append(f'  (dl-text "SCHEDULE_TEXT" {sx0 + 2.0:.2f} {ym_r:.2f} {th_t:.2f} "{_esc(k_s)}" 0.0 0 2 0.80)')
            v_clean = " ".join(_wrap_words(v_s, 42, 1))
            lines.append(f'  (dl-text "SCHEDULE_TEXT" {split_c + 2.0:.2f} {ym_r:.2f} {th_t:.2f} "{_esc(v_clean)}" 0.0 0 2 0.76)')
            cur_y -= row_h

        cur_y -= 6.0 * sf
        if cur_y > sy0 + 24.0 * sf:
            lines.append(f'  (dl-title-ul {0.5 * (sx0 + sx1):.2f} {cur_y:.2f} {max(1.9, 2.5 * sf):.2f} "GENERAL ENGINEERING NOTES (IRC/MoRTH)")')
            cur_y -= 4.8 * sf
            irc_notes = build_engineering_general_notes(ho, "gad", unit_note=str(dm_cfg.get("unit_note") or ""))
            nh = max(1.3, 1.80 * sf)
            wrap_c = max(38, int(round(sw_s / (nh * 0.62))))
            for ln in irc_notes:
                for sub_ln in _wrap_words(ln, wrap_c, 2):
                    if cur_y - 3.2 * sf < sy0 + 2.0:
                        break
                    lines.append(f'  (dl-text "NOTES" {sx0 + 2.0:.2f} {cur_y:.2f} {nh:.2f} "{_esc(sub_ln)}" 0.0 0 0 0.78)')
                    cur_y -= max(2.8, 3.6 * sf)

    lines.extend([
        '  (setvar "CMDECHO" old_cm) (setvar "OSMODE" old_os)',
        '  (command "_.ZOOM" "_E")',
        f'  (princ "\\n[{cmd_name}] True 3D-Concrete-DXF Bridge GAD generated ({paper_name}, style={style["style_id"]}).\\n")',
        "  (princ)",
        ")",
        f"(defun c:DLSD () (c:{cmd_name}))",
        "(princ)",
    ])

    lsp_path = out_dir / f"{filename_stem}.lsp"
    lsp_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    with contextlib.redirect_stdout(sys.stderr):
        comp = verify_and_render(str(lsp_path), cmd_name, str(out_dir))
    return {
        "ok": comp["dxf_errors"] == 0,
        "bridge_family": fam,
        "style_id": style["style_id"],
        "style_display_name": style["display_name"],
        "paper": paper_name,
        "tables": tables,
        "include_section": v_xs is not None,
        "scale": int(round(scale)),
        "source_3d_dxf": str(dxf_use),
        "source_3d_meshes": len(model.meshes),
        "elev_segments": len(v_elev["concrete_segments"]),
        "half_plan_segments": len(v_plan["concrete_segments"]),
        "lsp_path": str(lsp_path),
        "dxf_path": comp["dxf_path"],
        "white_pdf": comp["white_pdf"],
        "white_png": comp["white_png"],
        "dxf_errors": comp["dxf_errors"],
        "entities": comp["entities"],
        "dims": comp["dims"],
    }


def compose_a3_gad(
    dxf_3d_path: Path,
    handover_json_path: Path,
    out_dir: Path,
    *,
    filename_stem: str = "A3_GAD_ELEVATION_AND_HALF_PLAN",
    style_id: str | None = None,
    paper: str = "A3",
    tables: bool = False,
    include_section: bool | None = None,
) -> dict[str, Any]:
    """Backward-compatible wrapper calling the Universal 3D-Concrete-DXF GAD engine."""
    return compose_gad_from_3d_dxf(
        dxf_3d_path,
        handover_json_path,
        out_dir,
        style_id=style_id,
        paper=paper,
        tables=tables,
        include_section=include_section,
        filename_stem=filename_stem,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Compose 3D-Concrete-DXF Bridge GAD (Elevation + Half-Top/Half-Sectional Plan + Optional Section) in ANY Saved Style & Paper")
    ap.add_argument("dxf_3d", help="Path to Bridge_3D_Concrete_Only.dxf or Bridge_3D_BIM.dxf")
    ap.add_argument("handover_json", help="Path to bridge_3d_handover.json")
    ap.add_argument("out_dir", help="Output folder")
    ap.add_argument("--style", default="", help="Saved style_id from styles/STYLE_INDEX.json (default: active_default_style)")
    ap.add_argument("--paper", default="A3", choices=["A0", "A1", "A2", "A3"], help="ISO output sheet size (default: A3)")
    ap.add_argument("--tables", default="off", choices=["on", "off"], help="Include Salient Features & IRC General Notes tables (default: off for A3)")
    ap.add_argument("--include-section", action="store_true", help="Force inclusion of Typical Cross-Section view")
    ap.add_argument("--no-section", action="store_true", help="Omit Typical Cross-Section view")
    ap.add_argument("--stem", default="GAD_3D_ELEVATION_AND_HALF_PLAN", help="Output filename stem")
    args = ap.parse_args()

    inc_sec = True if args.include_section else (False if args.no_section else None)
    res = compose_gad_from_3d_dxf(
        Path(args.dxf_3d).resolve(),
        Path(args.handover_json).resolve(),
        Path(args.out_dir).resolve(),
        style_id=args.style or None,
        paper=args.paper,
        tables=(args.tables == "on"),
        include_section=inc_sec,
        filename_stem=args.stem,
    )
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
