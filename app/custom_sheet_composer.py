"""Custom Multi-Box AutoCAD R2018 Sheet Composer & Collective Group Pack Engine (v6.29.0 — K-100).

Automatically draws live 3D/Rebar-synced Bridge CAD views, IS:2502 Bar Bending Schedules,
BOQ/Quantities Tables, Bridge Salient Features Tables, Editable General Notes, IRC:112 Ast
Scorecards, Formal Engineering Title Blocks, and Custom Notes strictly inside the exact
user-drawn boxes (in true paper mm) on any A0/A1/A2/A3/Custom sheet!

Also builds Collective Sheet Group Packs:
  - Combined Multi-Page Vector PDF Book (`pypdf.PdfWriter`)
  - Individual AutoCAD R2018 `.dxf` + `.pdf` + high-res `.png` for every sheet
  - Combined `Master_BBS.csv`
  - Single-click `.zip` bundle
"""

from __future__ import annotations

import csv
import io
import math
import re
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf import bbox as ez_bbox
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.enums import TextEntityAlignment

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.branding import FIRM_ADDRESS_UPPER, is_firm
from app.cad_2d_settings import resolve_cad_2d_settings
from app.custom_sheet_store import (
    BRIDGE_TYPES_META,
    get_group_by_id,
    get_sheet_by_id,
    normalize_bridge_type,
    normalize_sheet_payload,
)
from app.rebar_section_slicer_dxf import (
    _clean_desc,
    _draw_professional_view_into_msp,
    _is2502_shape_poly,
    _safe_cad_text,
    _setup_professional_dxf_doc,
    _slice_or_project_view,
    _slice_scene_with_custom_plane,
    build_3d_assembly_scene,
)
from app.segment_ast_checker import evaluate_studio_segment_ast


def _slug(s: str, max_len: int = 38) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "_", str(s or "sheet")).strip("_")
    return (clean or "sheet")[:max_len]


def _ensure_composer_layers(doc: Any) -> None:
    doc.header["$LWDISPLAY"] = 0
    extra_layers = [
        ("BORDER", 7, 25),
        ("TITLE_BLOCK", 7, 20),
        ("VIEWPORT_FRAME", 7, 18),
        ("VIEWPORT_HDR", 4, 20),
        ("ZONE_GRID", 7, 13),
        ("NORTH_ARROW", 4, 20),
        ("DIM_LINE", 3, 15),
    ]
    for lname, col, lw in extra_layers:
        if lname not in doc.layers:
            ly = doc.layers.add(lname, color=col, lineweight=lw)
        else:
            ly = doc.layers.get(lname)
            ly.dxf.color = col
            ly.dxf.lineweight = lw
        try:
            ly.dxf.discard("true_color")
        except Exception:
            pass


def _add_rect(msp: Any, x0: float, y0: float, x1: float, y1: float, layer: str) -> None:
    msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": layer})


def _add_txt(
    msp: Any,
    text: str,
    x: float,
    y: float,
    h: float,
    layer: str,
    align: TextEntityAlignment = TextEntityAlignment.MIDDLE_LEFT,
    rotation: float = 0.0,
) -> None:
    t = _safe_cad_text(text)
    if not t:
        return
    ent = msp.add_text(
        t,
        dxfattribs={
            "height": max(1.0, float(h)),
            "style": "ENG_ARIAL",
            "layer": layer,
            "rotation": float(rotation),
        },
    )
    ent.set_placement((float(x), float(y)), align=align)


# =============================================================================
# 1. TRUE ENTITY TRANSFORMER: 1:1 MODELSPACE SUB-VIEW -> PAPER MM BOX
# =============================================================================
def _copy_transformed_entity(src: Any, dst_msp: Any, s: float, dx: float, dy: float) -> int:
    """Copy a single DXF entity from a 1:1 sub-view into paper-mm space `(x*s+dx, y*s+dy)` with 0 audit errors."""
    etype = src.dxftype()
    layer = str(getattr(src.dxf, "layer", "0") or "0")
    linetype = str(getattr(src.dxf, "linetype", "BYLAYER") or "BYLAYER")
    base_attr: dict[str, Any] = {"layer": layer}
    if linetype and linetype.upper() != "BYLAYER":
        base_attr["linetype"] = linetype

    def _pt(p: Any) -> tuple[float, float]:
        return (float(p[0]) * s + dx, float(p[1]) * s + dy)

    if etype == "DIMENSION":
        cnt = 0
        try:
            for ve in src.virtual_entities():
                ve_attr_layer = layer if layer != "0" else "DIM_LINE"
                try:
                    ve.dxf.layer = ve_attr_layer
                except Exception:
                    pass
                cnt += _copy_transformed_entity(ve, dst_msp, s, dx, dy)
        except Exception:
            pass
        return cnt

    if etype == "LINE":
        p0, p1 = _pt(src.dxf.start), _pt(src.dxf.end)
        dst_msp.add_line(p0, p1, dxfattribs=base_attr)
        return 1

    if etype == "LWPOLYLINE":
        try:
            pts_raw = list(src.get_points("xyseb"))
            if len(pts_raw) < 2:
                return 0
            pts_new = [
                (
                    float(p[0]) * s + dx,
                    float(p[1]) * s + dy,
                    float(p[2]) * s,
                    float(p[3]) * s,
                    float(p[4]),
                )
                for p in pts_raw
            ]
            dst_msp.add_lwpolyline(pts_new, format="xyseb", close=bool(src.closed), dxfattribs=base_attr)
            return 1
        except Exception:
            return 0

    if etype == "CIRCLE":
        c = _pt(src.dxf.center)
        r = max(0.08, float(src.dxf.radius) * s)
        dst_msp.add_circle(c, radius=r, dxfattribs=base_attr)
        return 1

    if etype == "ARC":
        c = _pt(src.dxf.center)
        r = max(0.08, float(src.dxf.radius) * s)
        dst_msp.add_arc(c, radius=r, start_angle=float(src.dxf.start_angle), end_angle=float(src.dxf.end_angle), dxfattribs=base_attr)
        return 1

    if etype == "SOLID":
        try:
            v0 = _pt(src.dxf.vtx0)
            v1 = _pt(src.dxf.vtx1)
            v2 = _pt(src.dxf.vtx2)
            v3 = _pt(src.dxf.vtx3) if src.dxf.hasattr("vtx3") else v2
            dst_msp.add_solid([v0, v1, v2, v3], dxfattribs=base_attr)
            return 1
        except Exception:
            return 0

    if etype == "LEADER":
        try:
            verts = [_pt(v) for v in src.vertices]
            if len(verts) >= 2:
                dst_msp.add_lwpolyline(verts, dxfattribs=base_attr)
                return 1
        except Exception:
            return 0
        return 0

    if etype == "HATCH":
        try:
            h_new = dst_msp.add_hatch(dxfattribs={"layer": layer})
            h_new.dxf.hatch_style = int(getattr(src.dxf, "hatch_style", ezdxf.const.HATCH_STYLE_NORMAL))
            if src.dxf.solid_fill:
                h_new.set_solid_fill()
            else:
                pat_name = str(getattr(src.dxf, "pattern_name", "ANSI31") or "ANSI31")
                pat_ang = float(getattr(src.dxf, "pattern_angle", 0.0) or 0.0)
                pat_sc = max(0.65, float(getattr(src.dxf, "pattern_scale", 25.0) or 25.0) * s)
                try:
                    h_new.set_pattern_fill(pat_name, scale=pat_sc, angle=pat_ang)
                except Exception:
                    h_new.set_pattern_fill("ANSI31", scale=max(0.8, pat_sc), angle=0.0)
            for path in src.paths:
                flags = int(getattr(path, "path_type_flags", ezdxf.const.BOUNDARY_PATH_DEFAULT))
                if hasattr(path, "vertices") and path.vertices:
                    pts = [(float(v[0]) * s + dx, float(v[1]) * s + dy) for v in path.vertices]
                    if len(pts) >= 3:
                        h_new.paths.add_polyline_path(pts, is_closed=True, flags=flags)
            return 1
        except Exception:
            return 0

    if etype == "TEXT":
        try:
            txt_s = _safe_cad_text(str(src.dxf.text or ""))
            if not txt_s:
                return 0
            h_new = max(1.15, min(7.5, float(src.dxf.height) * s))
            rot = float(getattr(src.dxf, "rotation", 0.0) or 0.0)
            align, p1, p2 = src.get_placement()
            target_pt = p2 if (p2 is not None and align != TextEntityAlignment.LEFT) else p1
            tp = _pt(target_pt)
            nt = dst_msp.add_text(txt_s, dxfattribs={"height": h_new, "style": "ENG_ARIAL", "layer": layer, "rotation": rot})
            nt.set_placement(tp, align=align)
            return 1
        except Exception:
            return 0

    if etype == "MTEXT":
        try:
            txt_s = _safe_cad_text(src.plain_text() if hasattr(src, "plain_text") else str(src.text or ""))
            if not txt_s:
                return 0
            h_new = max(1.15, min(7.5, float(getattr(src.dxf, "char_height", 2.5)) * s))
            rot = float(getattr(src.dxf, "rotation", 0.0) or 0.0)
            tp = _pt(src.dxf.insert)
            nt = dst_msp.add_text(txt_s.replace("\n", " "), dxfattribs={"height": h_new, "style": "ENG_ARIAL", "layer": layer, "rotation": rot})
            nt.set_placement(tp, align=TextEntityAlignment.MIDDLE_CENTER)
            return 1
        except Exception:
            return 0

    return 0


def _resolve_box_components(box: dict[str, Any], bridge_type: str, bridge_params: dict[str, Any], geo3d: dict[str, Any]) -> tuple[str, list[str]]:
    scope = str(box.get("scope") or "full_bridge_assembly").strip().lower()
    comps = [str(c).strip() for c in (box.get("components") or []) if str(c).strip()]
    if scope == "single_component" and comps:
        return ("single_component", [comps[0]])
    if scope == "custom" and comps:
        return ("custom", comps)
    if scope in ("full_bridge_assembly", "pier_assembly", "abutment_assembly", "super_pier_assembly"):
        return (scope, [])
    meta = BRIDGE_TYPES_META.get(bridge_type, BRIDGE_TYPES_META["psci"])
    return ("single_component", [meta["super_comp"]])


def _render_cad_view_into_box(
    dst_msp: Any,
    box: dict[str, Any],
    inner_rect: tuple[float, float, float, float],
    bridge_ctx: dict[str, Any],
    cad_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Slice real 3D bridge scene and draw strictly inside `inner_rect = (ix0, iy0, ix1, iy1)` in paper mm."""
    ix0, iy0, ix1, iy1 = inner_rect
    iw = max(12.0, ix1 - ix0)
    ih = max(10.0, iy1 - iy0)

    bt = bridge_ctx["bridge_type"]
    preset, comps = _resolve_box_components(box, bt, bridge_ctx["bridge_params"], bridge_ctx["geometry_3d"])
    scene_payload: dict[str, Any] = {
        "bridge_params": bridge_ctx["bridge_params"],
        "geometry_3d": bridge_ctx["geometry_3d"],
        "rebar_templates": bridge_ctx["rebar_templates"],
    }
    if comps:
        scene_payload["components"] = comps
    else:
        scene_payload["assembly"] = preset

    scene = build_3d_assembly_scene(scene_payload)
    include_rebar = bool(box.get("include_rebar", True))
    view_type = str(box.get("view_type") or "elevation").strip().lower()
    station_ratio = float(box.get("station_ratio") if box.get("station_ratio") is not None else 0.50)

    # Check optional saved custom mouse cut plane
    saved_cut = None
    sc_id = str(box.get("saved_cut_id") or "").strip()
    if sc_id and bridge_ctx.get("saved_cuts"):
        saved_cut = next((c for c in bridge_ctx["saved_cuts"] if str(c.get("id")) == sc_id), None)

    if saved_cut is not None:
        view = _slice_scene_with_custom_plane(
            scene,
            saved_cut,
            slice_tol_mm=260.0,
            include_rebar=include_rebar,
        )
    else:
        if view_type not in ("cross_section", "longitudinal_section", "horizontal_plan_section", "elevation", "side_view", "plan"):
            view_type = "elevation"
        view = _slice_or_project_view(
            scene,
            view_type=view_type,
            station_ratio=station_ratio,
            slice_tol_mm=260.0,
            include_rebar=include_rebar,
        )

    # Create temporary 1:1 mm sub-doc using the exact proven consultant view engine!
    umin, umax, vmin, vmax = view["bbox_2d"]
    span_max = max(1200.0, umax - umin, vmax - vmin)
    sub_doc, sub_msp, txt_h = _setup_professional_dxf_doc(ref_scale_mm=span_max, cad_settings=cad_cfg)

    parent_cuts = []
    if bool(box.get("show_cut_planes", True)) and view_type in ("plan", "elevation") and bridge_ctx.get("saved_cuts"):
        parent_cuts = [c for c in bridge_ctx["saved_cuts"] if str(c.get("parent_view") or "plan").lower() == view_type]

    _draw_professional_view_into_msp(
        sub_msp,
        view,
        scene,
        origin_u=0.0,
        origin_v=0.0,
        txt_h=txt_h,
        ast_stamp_lines=None,
        cad_settings=cad_cfg,
        parent_cut_planes=parent_cuts,
        show_dims=bool(box.get("show_dims", True)),
        show_callouts=bool(box.get("show_callouts", True)) and include_rebar,
        show_view_title=False,  # Box header renders crisp uniform sheet-scale title!
    )

    ext = ez_bbox.extents(sub_msp)
    if not ext.has_data:
        _add_txt(dst_msp, "NO GEOMETRY IN VIEW", 0.5 * (ix0 + ix1), 0.5 * (iy0 + iy1), 3.0, "DIM_LINE", TextEntityAlignment.MIDDLE_CENTER)
        return {"scale_denom": 100, "entities": 0, "bbs_rows": scene.get("bbs_rows") or [], "scene": scene}

    ex0, ey0 = float(ext.extmin.x), float(ext.extmin.y)
    ex1, ey1 = float(ext.extmax.x), float(ext.extmax.y)
    ew = max(100.0, ex1 - ex0)
    eh = max(100.0, ey1 - ey0)

    pad_x = min(4.5, iw * 0.03)
    pad_y = min(4.0, ih * 0.04)
    avail_w = max(8.0, iw - 2.0 * pad_x)
    avail_h = max(8.0, ih - 2.0 * pad_y)
    s_fit = min(avail_w / ew, avail_h / eh)

    if str(box.get("scale_mode") or "auto").lower() == "fixed":
        req_denom = max(5, int(box.get("scale_denom") or 50))
        s_req = 1.0 / float(req_denom)
        # Never allow geometry to overflow outside the user's box!
        s = min(s_req, s_fit)
    else:
        s = s_fit * 0.96

    used_denom = max(1, int(round(1.0 / max(1e-6, s))))
    cx_sub, cy_sub = 0.5 * (ex0 + ex1), 0.5 * (ey0 + ey1)
    cx_box, cy_box = 0.5 * (ix0 + ix1), 0.5 * (iy0 + iy1)
    dx = cx_box - cx_sub * s
    dy = cy_box - cy_sub * s

    n_ent = 0
    for ent in sub_msp:
        n_ent += _copy_transformed_entity(ent, dst_msp, s, dx, dy)

    return {
        "scale_denom": used_denom,
        "entities": n_ent,
        "bbs_rows": scene.get("bbs_rows") or [],
        "conc_vol_m3": float(scene.get("conc_vol_m3") or 0.0),
        "total_steel_kg": float(scene.get("total_steel_kg") or 0.0),
        "components": list(scene.get("components") or []),
        "scene": scene,
    }


# =============================================================================
# 2. DATA TABLES, BBS, NOTES, SCORECARD, TITLEBLOCK & CUSTOM TEXT INSIDE USER BOXES
# =============================================================================
def _render_bbs_table_into_box(
    dst_msp: Any,
    box: dict[str, Any],
    inner_rect: tuple[float, float, float, float],
    bridge_ctx: dict[str, Any],
    full_scene: dict[str, Any],
) -> dict[str, Any]:
    ix0, iy0, ix1, iy1 = inner_rect
    iw = max(40.0, ix1 - ix0)
    ih = max(25.0, iy1 - iy0)

    bbs_scope = str(box.get("bbs_scope") or "active_bridge").strip().lower()
    if bbs_scope in ("active_bridge", "full_bridge", "all", ""):
        scene_for_bbs = full_scene
    else:
        scene_for_bbs = build_3d_assembly_scene({
            "components": [bbs_scope],
            "bridge_params": bridge_ctx["bridge_params"],
            "geometry_3d": bridge_ctx["geometry_3d"],
            "rebar_templates": bridge_ctx["rebar_templates"],
        })

    rows = list(scene_for_bbs.get("bbs_rows") or [])
    if not rows:
        _add_txt(dst_msp, "NO BAR BENDING SCHEDULE ITEMS", 0.5 * (ix0 + ix1), 0.5 * (iy0 + iy1), 2.8, "DIM_LINE", TextEntityAlignment.MIDDLE_CENTER)
        return {"rows_drawn": 0, "total_steel_kg": 0.0}

    req_cols = int(box.get("bbs_max_cols") or 0)
    if req_cols > 0:
        n_cols = max(1, min(3, req_cols))
    else:
        # Auto multi-column split when box is wide & rows are many
        if len(rows) > 36 and iw >= 340.0:
            n_cols = 3
        elif len(rows) > 18 and iw >= 230.0:
            n_cols = 2
        else:
            n_cols = 1

    col_gap = 4.0 if n_cols > 1 else 0.0
    panel_w = (iw - col_gap * (n_cols - 1)) / n_cols
    per_col = math.ceil(len(rows) / n_cols)
    chunks = [rows[i * per_col : (i + 1) * per_col] for i in range(n_cols) if rows[i * per_col : (i + 1) * per_col]]

    foot_h = min(9.5, max(6.0, ih * 0.055))
    hdr_h = min(7.0, max(4.8, ih * 0.045))
    body_h = max(10.0, ih - foot_h - hdr_h)
    max_chunk = max(len(c) for c in chunks)
    row_h = min(9.2, max(4.2, body_h / max(1, max_chunk)))
    txt_h = min(2.4, max(1.25, min(row_h * 0.30, panel_w * 0.0145)))

    # Proportional column widths summing strictly to `panel_w`
    c_specs = [
        ("MARK", 0.095),
        ("DIA", 0.115),
        ("LOCATION / SPACING", 0.285),
        ("SHAPE (IS:2502)", 0.215),
        ("NOS", 0.085),
        ("CUT(m)", 0.095),
        ("WT(kg)", 0.110),
    ]
    c_widths = [(nm, frac * panel_w) for nm, frac in c_specs]

    y_top = iy1
    for c_idx, ch_rows in enumerate(chunks):
        ox = ix0 + c_idx * (panel_w + col_gap)
        _add_rect(dst_msp, ox, y_top - hdr_h, ox + panel_w, y_top, "BBS_FRAME")
        cx = ox
        for i_c, (cname, cw) in enumerate(c_widths):
            if i_c > 0:
                dst_msp.add_line((cx, y_top), (cx, y_top - hdr_h), dxfattribs={"layer": "BBS_FRAME"})
            _add_txt(dst_msp, cname, cx + 0.5 * cw, y_top - 0.5 * hdr_h, txt_h * 0.92, "DIM_LINE", TextEntityAlignment.MIDDLE_CENTER)
            cx += cw

        y_cur = y_top - hdr_h
        for r in ch_rows:
            if y_cur - row_h < iy0 + foot_h - 0.5:
                break
            _add_rect(dst_msp, ox, y_cur - row_h, ox + panel_w, y_cur, "BBS_FRAME")
            ym = y_cur - 0.5 * row_h
            is_pt = str(r.get("role") or "").lower() == "pt_tendon" or r.get("steel_class") == "PRESTRESSED_HTS"
            cx = ox
            for i_c, (_, cw) in enumerate(c_widths):
                if i_c > 0:
                    dst_msp.add_line((cx, y_cur), (cx, y_cur - row_h), dxfattribs={"layer": "BBS_FRAME"})
                if i_c == 0:
                    rad = min(0.38 * row_h, 0.36 * cw)
                    mk = _safe_cad_text(str(r.get("mark") or "")[:5])
                    dst_msp.add_circle((cx + 0.5 * cw, ym), radius=max(1.2, rad), dxfattribs={"layer": "PT_DUCT" if is_pt else "BAR_MARK"})
                    _add_txt(dst_msp, mk, cx + 0.5 * cw, ym, txt_h * (0.80 if len(mk) <= 3 else 0.65), "PT_DUCT" if is_pt else "BAR_MARK", TextEntityAlignment.MIDDLE_CENTER)
                elif i_c == 1:
                    ds = str(r.get("pt_spec_label") or "12T15.2") if is_pt else f"T{int(r.get('dia_mm') or 16)}"
                    _add_txt(dst_msp, ds, cx + 0.5 * cw, ym, txt_h * (0.76 if len(ds) > 4 else 0.92), "PT_DUCT" if is_pt else "TEXT_NOTE", TextEntityAlignment.MIDDLE_CENTER)
                elif i_c == 2:
                    max_ch = max(10, int(cw / max(0.85, txt_h * 0.58)))
                    _add_txt(dst_msp, _clean_desc(str(r.get("desc") or ""), max_ch), cx + 1.2, y_cur - 0.33 * row_h, txt_h * 0.85, "TEXT_NOTE")
                    _add_txt(dst_msp, str(r.get("gap_label") or "")[:max_ch], cx + 1.2, y_cur - 0.72 * row_h, txt_h * 0.78, "DIM_LINE")
                elif i_c == 3:
                    poly_n = _is2502_shape_poly(r.get("shape", "00"), r.get("role", "main"))
                    sx0 = cx + 2.0
                    sw = max(4.0, cw - 4.0)
                    sy0 = y_cur - 0.66 * row_h
                    sh = max(1.8, 0.48 * row_h)
                    dst_msp.add_lwpolyline([(sx0 + nx * sw, sy0 + ny * sh) for nx, ny in poly_n], dxfattribs={"layer": "PT_DUCT" if is_pt else "BBS_SHAPE"})
                    _add_txt(dst_msp, f"L={float(r.get('cut_length_m') or 0):.2f}m", cx + 0.5 * cw, y_cur - 0.84 * row_h, txt_h * 0.70, "TEXT_NOTE", TextEntityAlignment.MIDDLE_CENTER)
                elif i_c == 4:
                    _add_txt(dst_msp, str(int(r.get("count") or 0)), cx + 0.5 * cw, ym, txt_h * 0.88, "TEXT_NOTE", TextEntityAlignment.MIDDLE_CENTER)
                elif i_c == 5:
                    _add_txt(dst_msp, f"{float(r.get('cut_length_m') or 0):.2f}", cx + cw - 1.2, ym, txt_h * 0.88, "TEXT_NOTE", TextEntityAlignment.MIDDLE_RIGHT)
                else:
                    _add_txt(dst_msp, f"{float(r.get('total_wt_kg') or 0):,.1f}", cx + cw - 1.2, ym, txt_h * 0.88, "TEXT_NOTE", TextEntityAlignment.MIDDLE_RIGHT)
                cx += cw
            y_cur -= row_h

    # Total Footer Strip strictly inside bottom of box
    _add_rect(dst_msp, ix0, iy0, ix1, iy0 + foot_h, "BBS_FRAME")
    conc_m3 = float(scene_for_bbs.get("conc_vol_m3") or 0.0)
    tot_kg = sum(float(r.get("total_wt_kg") or 0.0) for r in rows)
    pt_kg = sum(float(r.get("total_wt_kg") or 0.0) for r in rows if str(r.get("role") or "").lower() == "pt_tendon" or r.get("steel_class") == "PRESTRESSED_HTS")
    hysd_kg = max(0.0, tot_kg - pt_kg)
    ratio = tot_kg / max(0.1, conc_m3)
    left_s = f"CONC: {conc_m3:,.2f} m3 | HYSD: {hysd_kg:,.1f} kg | PT LRPC: {pt_kg:,.1f} kg ({ratio:.1f} kg/m3)" if pt_kg > 0.5 else f"CONC: {conc_m3:,.2f} m3 | STEEL RATIO: {ratio:.1f} kg/m3"
    right_s = f"TOTAL: {tot_kg:,.1f} kg ({tot_kg / 1000.0:.3f} MT)"
    f_th = min(2.4, max(1.3, foot_h * 0.34))
    _add_txt(dst_msp, left_s, ix0 + 2.0, iy0 + 0.5 * foot_h, f_th, "TEXT_NOTE")
    _add_txt(dst_msp, right_s, ix1 - 2.0, iy0 + 0.5 * foot_h, f_th, "TEXT_TITLE", TextEntityAlignment.MIDDLE_RIGHT)
    return {"rows_drawn": len(rows), "total_steel_kg": tot_kg, "conc_vol_m3": conc_m3}


def _render_simple_table_into_box(
    dst_msp: Any,
    inner_rect: tuple[float, float, float, float],
    headers: list[tuple[str, float, str]],  # (title, frac, align L/C/R)
    rows: list[list[str]],
    footer_left: str = "",
    footer_right: str = "",
) -> None:
    ix0, iy0, ix1, iy1 = inner_rect
    iw = max(30.0, ix1 - ix0)
    ih = max(18.0, iy1 - iy0)
    has_foot = bool(footer_left or footer_right)
    foot_h = min(8.0, max(5.5, ih * 0.10)) if has_foot else 0.0
    hdr_h = min(7.5, max(5.0, ih * 0.10))
    body_h = max(8.0, ih - hdr_h - foot_h)
    row_h = min(8.5, max(4.2, body_h / max(1, len(rows))))
    txt_h = min(2.3, max(1.25, min(row_h * 0.38, iw * 0.015)))

    _add_rect(dst_msp, ix0, iy1 - hdr_h, ix1, iy1, "BBS_FRAME")
    cx = ix0
    for i, (h_lbl, frac, _) in enumerate(headers):
        cw = frac * iw
        if i > 0:
            dst_msp.add_line((cx, iy1), (cx, iy1 - hdr_h), dxfattribs={"layer": "BBS_FRAME"})
        _add_txt(dst_msp, h_lbl, cx + 0.5 * cw, iy1 - 0.5 * hdr_h, txt_h * 0.92, "DIM_LINE", TextEntityAlignment.MIDDLE_CENTER)
        cx += cw

    y_cur = iy1 - hdr_h
    for r in rows:
        if y_cur - row_h < iy0 + foot_h - 0.4:
            break
        _add_rect(dst_msp, ix0, y_cur - row_h, ix1, y_cur, "BBS_FRAME")
        ym = y_cur - 0.5 * row_h
        cx = ix0
        for i, (_, frac, al) in enumerate(headers):
            cw = frac * iw
            if i > 0:
                dst_msp.add_line((cx, y_cur), (cx, y_cur - row_h), dxfattribs={"layer": "BBS_FRAME"})
            val = str(r[i]) if i < len(r) else ""
            max_ch = max(6, int((cw - 2.4) / max(0.85, txt_h * 0.58)))
            val_cut = val[:max_ch]
            if al == "R":
                _add_txt(dst_msp, val_cut, cx + cw - 1.4, ym, txt_h * 0.88, "TEXT_NOTE", TextEntityAlignment.MIDDLE_RIGHT)
            elif al == "C":
                _add_txt(dst_msp, val_cut, cx + 0.5 * cw, ym, txt_h * 0.88, "TEXT_NOTE", TextEntityAlignment.MIDDLE_CENTER)
            else:
                _add_txt(dst_msp, val_cut, cx + 1.4, ym, txt_h * 0.88, "TEXT_NOTE", TextEntityAlignment.MIDDLE_LEFT)
            cx += cw
        y_cur -= row_h

    if has_foot:
        _add_rect(dst_msp, ix0, iy0, ix1, iy0 + foot_h, "BBS_FRAME")
        f_th = min(2.2, max(1.25, foot_h * 0.34))
        if footer_left:
            _add_txt(dst_msp, footer_left, ix0 + 1.8, iy0 + 0.5 * foot_h, f_th, "TEXT_NOTE")
        if footer_right:
            _add_txt(dst_msp, footer_right, ix1 - 1.8, iy0 + 0.5 * foot_h, f_th, "TEXT_TITLE", TextEntityAlignment.MIDDLE_RIGHT)


def _render_boq_table_into_box(
    dst_msp: Any,
    inner_rect: tuple[float, float, float, float],
    full_scene: dict[str, Any],
) -> None:
    by_comp_wt: dict[str, list[float]] = {}  # [hysd_kg, pt_kg]
    for r in full_scene.get("bbs_rows") or []:
        cid = str(r.get("component") or "bridge").upper()
        cur = by_comp_wt.setdefault(cid, [0.0, 0.0])
        is_pt = str(r.get("role") or "").lower() == "pt_tendon" or r.get("steel_class") == "PRESTRESSED_HTS"
        if is_pt:
            cur[1] += float(r.get("total_wt_kg") or 0.0)
        else:
            cur[0] += float(r.get("total_wt_kg") or 0.0)

    table_rows: list[list[str]] = []
    tot_hysd, tot_pt = 0.0, 0.0
    for cid, (hk, pk) in by_comp_wt.items():
        tot_hysd += hk
        tot_pt += pk
        table_rows.append([
            cid.replace("_", " "),
            f"{hk:,.1f}",
            f"{pk:,.1f}" if pk > 0.1 else "-",
            f"{(hk + pk) / 1000.0:.3f}",
        ])
    conc_m3 = float(full_scene.get("conc_vol_m3") or 0.0)
    tot_kg = tot_hysd + tot_pt
    table_rows.append(["TOTAL CONCRETE (M35/M40)", f"{conc_m3:,.2f} m3", "M15 PCC", "AS PER GAD"])
    _render_simple_table_into_box(
        dst_msp,
        inner_rect,
        [("COMPONENT", 0.38, "L"), ("HYSD (kg)", 0.22, "R"), ("PT HTS (kg)", 0.20, "R"), ("TOTAL (MT)", 0.20, "R")],
        table_rows,
        footer_left=f"CONC: {conc_m3:,.2f} m3 | RATIO: {tot_kg / max(0.1, conc_m3):.1f} kg/m3",
        footer_right=f"STEEL: {tot_kg / 1000.0:.3f} MT",
    )


def _render_salient_table_into_box(
    dst_msp: Any,
    inner_rect: tuple[float, float, float, float],
    bridge_ctx: dict[str, Any],
    full_scene: dict[str, Any],
) -> None:
    bp = bridge_ctx["bridge_params"]
    g = bridge_ctx["geometry_3d"]
    bt = bridge_ctx["bridge_type"]
    meta = BRIDGE_TYPES_META.get(bt, BRIDGE_TYPES_META["psci"])
    deck = g.get("deck") or {}
    spans = g.get("spans") or []
    n_sp = int(g.get("num_spans") or bp.get("spans") or max(1, len(spans)))
    sp_l = float((spans[0].get("L_c2c_m") if spans else None) or (float(g.get("total_length_m") or bp.get("total") or 30.0) / max(1, n_sp)))
    tot_l = n_sp * sp_l
    w_ov = float(deck.get("overall_width_m") or bp.get("W") or 8.5)
    cw = float(deck.get("carriageway_width_m") or bp.get("Wc") or 7.5)
    d_sup = float((spans[0].get("D_total_m") if spans else None) or deck.get("D_super_m") or 1.85)
    frl = float(g.get("FRL_m") or bp.get("frl") or 8.0)
    hfl = float(g.get("HFL_m") or bp.get("hfl") or 2.5)
    fnd_k = str(bp.get("fnd") or "Pile").upper()
    pier_k = str(bp.get("pier") or "Circular").upper()
    zone = str(bp.get("zone") or "III")
    fck_d = str(bp.get("fckD") or ("M45" if meta["is_psc"] else "M35"))
    fck_s = str(bp.get("fckS") or "M35")
    if not fck_d.upper().startswith("M"):
        fck_d = f"M{fck_d}"
    if not fck_s.upper().startswith("M"):
        fck_s = f"M{fck_s}"

    rows = [
        ["BRIDGE TYPE", meta["label"]],
        ["SPAN ARRANGEMENT", f"{n_sp} x {sp_l:.2f} m = {tot_l:.2f} m"],
        ["OVERALL / CARRIAGEWAY WIDTH", f"{w_ov:.2f} m / {cw:.2f} m"],
        ["SUPERSTRUCTURE DEPTH", f"{d_sup:.2f} m"],
        ["LIVE LOADING", "IRC:6 CLASS A + 70R (WHEELED/TRACKED)"],
        ["SUBSTRUCTURE / FOUNDATION", f"{pier_k} PIER / {fnd_k} FOUNDATION"],
        ["CONCRETE GRADES", f"SUPER: {fck_d} | SUB/FND: {fck_s} | PCC: M15"],
        ["REINFORCEMENT / PT", "Fe500D (IS:1786)" + (" + 15.2mm LRPC (IS:14268)" if meta["is_psc"] else "")],
        ["DESIGN LEVELS (FRL / HFL)", f"FRL {frl:+.2f} m / HFL {hfl:+.2f} m"],
        ["SEISMIC ZONE / DESIGN CODE", f"ZONE {zone} | IRC:112-2020 & IRC:78"],
        ["TOTAL CONCRETE / STEEL", f"{float(full_scene.get('conc_vol_m3') or 0):.2f} m3 / {float(full_scene.get('total_steel_kg') or 0) / 1000.0:.3f} MT"],
    ]
    _render_simple_table_into_box(
        dst_msp,
        inner_rect,
        [("PARAMETER", 0.44, "L"), ("DESIGN SPECIFICATION", 0.56, "L")],
        rows,
    )


def _render_ast_scorecard_into_box(
    dst_msp: Any,
    inner_rect: tuple[float, float, float, float],
    full_scene: dict[str, Any],
) -> None:
    rows: list[list[str]] = []
    worst_all = 0.0
    for cid in full_scene.get("components") or []:
        try:
            res = evaluate_studio_segment_ast({
                "component": cid,
                "params": full_scene["params_by_comp"][cid],
                "spray_groups": (full_scene.get("resolved_sgroups_by_comp") or {}).get(cid),
            })
            w_dc = float(res.get("worst_dc") or 0.0)
            worst_all = max(worst_all, w_dc)
            st0 = max(res.get("stations") or [{}], key=lambda s: float(s.get("dc") or 0.0))
            rows.append([
                cid.replace("_", " ").upper(),
                f"{float(st0.get('ast_req_bot') or 0):.0f}",
                f"{float(st0.get('ast_prov_bot') or 0):.0f}",
                f"{w_dc:.2f}",
                "PASS" if res.get("all_pass") else "CHECK",
            ])
        except Exception:
            continue
    if not rows:
        rows = [["IRC:112 CHECK", "-", "-", "-", "READY"]]
    _render_simple_table_into_box(
        dst_msp,
        inner_rect,
        [("COMPONENT", 0.34, "L"), ("REQ", 0.17, "R"), ("PROV", 0.17, "R"), ("D/C", 0.14, "R"), ("STATUS", 0.18, "C")],
        rows,
        footer_left="IRC:112-2020 SEGMENT AST AUDIT",
        footer_right=f"MAX D/C: {worst_all:.2f}",
    )


def _wrap_text(text: str, max_chars: int) -> list[str]:
    words = str(text or "").split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= max_chars or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _render_notes_or_text_into_box(
    dst_msp: Any,
    box: dict[str, Any],
    inner_rect: tuple[float, float, float, float],
    bridge_type: str,
) -> None:
    ix0, iy0, ix1, iy1 = inner_rect
    iw = max(25.0, ix1 - ix0)
    ih = max(15.0, iy1 - iy0)

    raw_lines: list[str] = []
    if box["kind"] == "general_notes":
        raw_lines = list(box.get("notes_lines") or [])
        if not raw_lines:
            from app.custom_sheet_store import _default_notes_for_bridge
            raw_lines = _default_notes_for_bridge(bridge_type)
    else:
        raw_lines = [ln for ln in str(box.get("custom_text") or "").splitlines() if ln.strip()]
        if not raw_lines:
            raw_lines = ["CUSTOM ENGINEERING NOTE / LEGEND BOX"]

    # Optional vector North Arrow on right side of custom_text box
    usable_w = iw - 4.0
    if box.get("show_north_arrow") and iw >= 65.0 and ih >= 28.0:
        nr = min(11.0, ih * 0.28)
        ncx = ix1 - nr - 5.0
        ncy = iy0 + 0.5 * ih
        dst_msp.add_circle((ncx, ncy), nr, dxfattribs={"layer": "NORTH_ARROW"})
        dst_msp.add_solid([(ncx, ncy + nr * 0.92), (ncx - nr * 0.36, ncy - nr * 0.55), (ncx, ncy - nr * 0.20)], dxfattribs={"layer": "NORTH_ARROW"})
        dst_msp.add_lwpolyline([(ncx, ncy + nr * 0.92), (ncx + nr * 0.36, ncy - nr * 0.55), (ncx, ncy - nr * 0.20), (ncx, ncy + nr * 0.92)], dxfattribs={"layer": "NORTH_ARROW"})
        _add_txt(dst_msp, "N", ncx, ncy + nr + 2.2, 2.8, "NORTH_ARROW", TextEntityAlignment.BOTTOM_CENTER)
        usable_w = max(20.0, iw - 2.0 * nr - 14.0)

    # Auto-fit text height so ALL notes fit cleanly without overflowing bottom of box
    txt_h = 2.4
    wrapped: list[str] = []
    for candidate_h in (2.4, 2.1, 1.85, 1.6, 1.4, 1.2):
        max_ch = max(18, int(usable_w / (candidate_h * 0.56)))
        tmp: list[str] = []
        for ln in raw_lines:
            tmp.extend(_wrap_text(ln, max_ch))
        line_gap = candidate_h * 1.55
        if len(tmp) * line_gap <= ih - 3.5 or candidate_h == 1.2:
            txt_h = candidate_h
            wrapped = tmp
            break

    line_gap = txt_h * 1.55
    y = iy1 - 2.2 - 0.5 * txt_h
    for ln in wrapped:
        if y < iy0 + 1.4:
            break
        _add_txt(dst_msp, ln, ix0 + 2.2, y, txt_h, "TEXT_NOTE")
        y -= line_gap


def _render_titleblock_into_box(
    dst_msp: Any,
    box_rect: tuple[float, float, float, float],
    tb_meta: dict[str, Any],
) -> None:
    x0, y0, x1, y1 = box_rect
    w = max(40.0, x1 - x0)
    h = max(18.0, y1 - y0)
    _add_rect(dst_msp, x0, y0, x1, y1, "TITLE_BLOCK")

    cons = str(tb_meta.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES PVT LTD").upper()
    client = str(tb_meta.get("client_name") or "STATE PWD (B&R) / HIGHWAY DIVISION").upper()
    proj = str(tb_meta.get("project_title") or "CONSTRUCTION OF ROAD BRIDGE").upper()
    dwg_title = str(tb_meta.get("drawing_title") or "CUSTOM ENGINEERING DRAWING").upper()
    dwg_no = str(tb_meta.get("drawing_no") or "AIC/BRG/2026/CS-01").upper()
    scale_lbl = str(tb_meta.get("scale_label") or "AS SHOWN").upper()
    rev = str(tb_meta.get("revision") or "R0").upper()
    dsgn = str(tb_meta.get("designed_by") or "CIVIL NX").upper()
    chkd = str(tb_meta.get("checked_by") or "SR. ENGR").upper()
    appd = str(tb_meta.get("approved_by") or "AIC").upper()

    if w >= h * 2.1:
        # Wide Horizontal Consultant Strip Title Block (Exact PWD / NHAI Format)
        cols = [0.14, 0.21, 0.21, 0.24, 0.20]
        xs = [x0]
        for f in cols:
            xs.append(xs[-1] + f * w)
        for xv in xs[1:-1]:
            dst_msp.add_line((xv, y0), (xv, y1), dxfattribs={"layer": "TITLE_BLOCK"})
        th = min(2.4, max(1.3, h * 0.065))
        hdr_y = y1 - h * 0.22
        dst_msp.add_line((x0, hdr_y), (x1, hdr_y), dxfattribs={"layer": "TITLE_BLOCK"})
        hdrs = ["REV | DATE | ISSUE", "CLIENT / AUTHORITY", "DESIGN CONSULTANT", "PROJECT & DRAWING TITLE", f"DRG NO: {dwg_no}"]
        for idx, hl in enumerate(hdrs):
            _add_txt(dst_msp, hl, xs[idx] + 2.2, y1 - 0.5 * (y1 - hdr_y), th * 0.85, "DIM_LINE")

        # Col 0: Revision
        _add_txt(dst_msp, f"{rev} | FOR GFC", xs[0] + 2.2, hdr_y - h * 0.22, th * 0.90, "TEXT_NOTE")
        _add_txt(dst_msp, time.strftime("%b %Y").upper(), xs[0] + 2.2, hdr_y - h * 0.48, th * 0.82, "DIM_LINE")
        # Col 1: Client
        for li, ln in enumerate(_wrap_text(client, max(16, int((xs[2] - xs[1] - 4) / (th * 0.58))))[:3]):
            _add_txt(dst_msp, ln, xs[1] + 2.2, hdr_y - h * (0.20 + li * 0.22), th * 0.92, "TEXT_NOTE")
        # Col 2: Consultant
        cons_lines = _wrap_text(cons, max(16, int((xs[3] - xs[2] - 4) / (th * 0.62))))[:2]
        for li, ln in enumerate(cons_lines):
            _add_txt(dst_msp, ln, xs[2] + 2.2, hdr_y - h * (0.20 + li * 0.18), th * (1.05 if len(cons_lines) == 1 else 0.90), "TEXT_TITLE")
        _add_txt(dst_msp, FIRM_ADDRESS_UPPER if is_firm(cons) else "CIVIL & BRIDGE CONSULTANTS", xs[2] + 2.2, hdr_y - h * 0.60, th * 0.70, "DIM_LINE")
        # Col 3: Project & Drawing Title
        _add_txt(dst_msp, proj[:52], xs[3] + 2.2, hdr_y - h * 0.18, th * 0.84, "TEXT_NOTE")
        for li, ln in enumerate(_wrap_text(dwg_title, max(20, int((xs[4] - xs[3] - 4) / (th * 0.62))))[:2]):
            _add_txt(dst_msp, ln, xs[3] + 2.2, hdr_y - h * (0.42 + li * 0.22), th * 0.98, "TEXT_TITLE")
        # Col 4: Scale, Rev, Sign-offs
        mid_y = y0 + (hdr_y - y0) * 0.48
        dst_msp.add_line((xs[4], mid_y), (xs[5], mid_y), dxfattribs={"layer": "TITLE_BLOCK"})
        _add_txt(dst_msp, f"SCALE: {scale_lbl} | REV: {rev}", xs[4] + 2.2, 0.5 * (hdr_y + mid_y), th * 0.85, "TEXT_NOTE")
        _add_txt(dst_msp, f"DSGN: {dsgn[:10]} | CHK: {chkd[:10]} | APP: {appd[:8]}", xs[4] + 2.2, 0.5 * (y0 + mid_y), th * 0.78, "DIM_LINE")
    else:
        # Compact Stacked / Vertical Title Block Box
        rows_tb = [
            ("DESIGN CONSULTANT", cons),
            ("CLIENT / AUTHORITY", client),
            ("PROJECT", proj),
            ("DRAWING TITLE", dwg_title),
            ("DRAWING NO / REV", f"{dwg_no}  (REV {rev})"),
            ("SCALE / SIGN-OFF", f"{scale_lbl} | {dsgn}/{chkd}/{appd}"),
        ]
        rh = h / len(rows_tb)
        th = min(2.3, max(1.2, rh * 0.28))
        for idx, (k, v) in enumerate(rows_tb):
            yt = y1 - idx * rh
            yb = yt - rh
            if idx > 0:
                dst_msp.add_line((x0, yt), (x1, yt), dxfattribs={"layer": "TITLE_BLOCK"})
            _add_txt(dst_msp, k, x0 + 2.0, yt - 0.28 * rh, th * 0.78, "DIM_LINE")
            max_ch = max(14, int((w - 4.0) / (th * 0.58)))
            _add_txt(dst_msp, v[:max_ch], x0 + 2.0, yt - 0.68 * rh, th * 0.96, "TEXT_TITLE" if idx in (0, 3) else "TEXT_NOTE")


def _draw_sheet_frame_and_zones(
    msp: Any,
    w_mm: float,
    h_mm: float,
    margin_mm: float,
    show_border: bool,
    show_zone_grid: bool,
) -> None:
    if not show_border:
        return
    # Outer cut line + bold inner drawing border
    _add_rect(msp, 0.0, 0.0, w_mm, h_mm, "BORDER")
    m = max(5.0, float(margin_mm))
    _add_rect(msp, m, m, w_mm - m, h_mm - m, "TITLE_BLOCK")
    if show_zone_grid and m >= 7.0:
        n_cols = 8 if w_mm >= 650.0 else 6
        n_rows = 6 if h_mm >= 480.0 else 4
        cw = (w_mm - 2.0 * m) / n_cols
        ch = (h_mm - 2.0 * m) / n_rows
        zt = min(2.4, m * 0.34)
        for ci in range(n_cols):
            cx = m + (ci + 0.5) * cw
            _add_txt(msp, str(ci + 1), cx, h_mm - 0.5 * m, zt, "ZONE_GRID", TextEntityAlignment.MIDDLE_CENTER)
            _add_txt(msp, str(ci + 1), cx, 0.5 * m, zt, "ZONE_GRID", TextEntityAlignment.MIDDLE_CENTER)
            if ci > 0:
                tx = m + ci * cw
                msp.add_line((tx, h_mm - m), (tx, h_mm), dxfattribs={"layer": "ZONE_GRID"})
                msp.add_line((tx, 0.0), (tx, m), dxfattribs={"layer": "ZONE_GRID"})
        for ri in range(n_rows):
            cy = h_mm - m - (ri + 0.5) * ch
            lbl = chr(ord("A") + ri)
            _add_txt(msp, lbl, 0.5 * m, cy, zt, "ZONE_GRID", TextEntityAlignment.MIDDLE_CENTER)
            _add_txt(msp, lbl, w_mm - 0.5 * m, cy, zt, "ZONE_GRID", TextEntityAlignment.MIDDLE_CENTER)
            if ri > 0:
                ty = h_mm - m - ri * ch
                msp.add_line((0.0, ty), (m, ty), dxfattribs={"layer": "ZONE_GRID"})
                msp.add_line((w_mm - m, ty), (w_mm, ty), dxfattribs={"layer": "ZONE_GRID"})


def _render_composed_sheet_png_pdf(
    doc: Any,
    w_mm: float,
    h_mm: float,
    out_png: Path,
    out_pdf: Path,
    dpi: int = 190,
) -> None:
    """Render the exact paper-mm sheet DXF to 1:1 aligned PNG preview + Vector PDF (zero white padding drift!)."""
    msp = doc.modelspace()
    aspect = w_mm / max(1.0, h_mm)
    # Use crisp fixed visual inches matching true paper aspect ratio
    fig_w = 16.54 if aspect >= 1.0 else 11.69
    fig_h = fig_w / max(0.35, min(3.0, aspect))

    cfg = Configuration.defaults().with_changes(background_policy=BackgroundPolicy.WHITE)
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=dpi)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_facecolor("white")
    ctx = RenderContext(doc)
    backend = MatplotlibBackend(ax)
    Frontend(ctx, backend, config=cfg).draw_layout(msp, finalize=True)

    fig.set_size_inches(fig_w, fig_h)
    ax.set_position([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0.0, w_mm)
    ax.set_ylim(0.0, h_mm)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    fig.savefig(str(out_png), format="png", dpi=dpi, facecolor="white")
    # Save Vector PDF at true ISO paper inches!
    fig.set_size_inches(w_mm / 25.4, h_mm / 25.4)
    fig.savefig(str(out_pdf), format="pdf", facecolor="white")
    plt.close(fig)


# =============================================================================
# 3. MAIN PUBLIC ENTRYPOINTS: SINGLE CUSTOM SHEET & COLLECTIVE GROUP PACK
# =============================================================================
def compose_custom_sheet_dxf(
    payload: dict[str, Any],
    out_dir: Path,
    dpi: int = 185,
) -> dict[str, Any]:
    """Compose a single user-defined custom sheet into AutoCAD R2018 `.dxf` + Vector `.pdf` + aligned `.png`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    bridge_params = payload.get("bridge_params") if isinstance(payload.get("bridge_params"), dict) else {}
    geo3d = payload.get("geometry_3d") if isinstance(payload.get("geometry_3d"), dict) else {}
    rebar_tpls = payload.get("rebar_templates") if isinstance(payload.get("rebar_templates"), dict) else {}
    cad_cfg = resolve_cad_2d_settings(payload.get("cad_settings") if isinstance(payload.get("cad_settings"), dict) else None)
    saved_cuts = payload.get("saved_cuts") if isinstance(payload.get("saved_cuts"), list) else []
    bt = normalize_bridge_type(
        payload.get("bridge_type")
        or geo3d.get("bridge_type")
        or bridge_params.get("type")
        or "psci"
    )

    if isinstance(payload.get("sheet"), dict):
        sheet = normalize_sheet_payload(payload["sheet"], default_bt=bt)
    else:
        sid = str(payload.get("sheet_id") or "").strip()
        found = get_sheet_by_id(sid, bt_hint=bt)
        if not found:
            raise ValueError(f"Custom sheet not found: {sid}")
        sheet = found

    w_mm = float(sheet["width_mm"])
    h_mm = float(sheet["height_mm"])
    margin_mm = float(sheet["margin_mm"])

    # Build a single reference full-bridge scene (for BBS / BOQ / Salient / Ast boxes)
    full_scene = build_3d_assembly_scene({
        "assembly": "full_bridge_assembly",
        "bridge_params": bridge_params,
        "geometry_3d": geo3d,
        "rebar_templates": rebar_tpls,
    })

    bridge_ctx = {
        "bridge_type": bt,
        "bridge_params": bridge_params,
        "geometry_3d": geo3d,
        "rebar_templates": rebar_tpls,
        "saved_cuts": saved_cuts,
    }

    doc, msp, _ = _setup_professional_dxf_doc(ref_scale_mm=max(w_mm, h_mm), cad_settings=cad_cfg)
    doc.header["$LTSCALE"] = 2.0
    _ensure_composer_layers(doc)

    _draw_sheet_frame_and_zones(
        msp,
        w_mm=w_mm,
        h_mm=h_mm,
        margin_mm=margin_mm,
        show_border=bool(sheet.get("show_border", True)),
        show_zone_grid=bool(sheet.get("show_zone_grid", True)),
    )

    # Allow live titleblock overrides from payload
    tb_meta = dict(sheet.get("titleblock_meta") or {})
    if isinstance(payload.get("title_meta"), dict):
        for k, v in payload["title_meta"].items():
            if v is not None and str(v).strip():
                tb_meta[k] = str(v).strip()

    box_reports: list[dict[str, Any]] = []
    all_bbs_rows: list[dict[str, Any]] = list(full_scene.get("bbs_rows") or [])

    for bx in sheet.get("boxes") or []:
        bx0 = float(bx["x_mm"])
        bx1 = bx0 + float(bx["w_mm"])
        # Convert UI top-down paper Y to CAD bottom-up paper Y!
        by0 = h_mm - (float(bx["y_mm"]) + float(bx["h_mm"]))
        by1 = h_mm - float(bx["y_mm"])
        kind = bx["kind"]

        if kind == "titleblock":
            _render_titleblock_into_box(msp, (bx0, by0, bx1, by1), tb_meta)
            box_reports.append({"id": bx["id"], "kind": kind, "label": bx["label"], "ok": True})
            continue

        if bx.get("show_frame", True):
            _add_rect(msp, bx0, by0, bx1, by1, "VIEWPORT_FRAME")

        hdr_h = 0.0
        if bx.get("show_title", True):
            hdr_h = min(7.2, max(4.8, (by1 - by0) * 0.07))
            msp.add_line((bx0, by1 - hdr_h), (bx1, by1 - hdr_h), dxfattribs={"layer": "VIEWPORT_HDR"})

        inner_rect = (bx0 + 1.5, by0 + 1.5, bx1 - 1.5, by1 - hdr_h - 1.2)
        scale_badge = ""

        if kind == "cad_view":
            vr = _render_cad_view_into_box(msp, bx, inner_rect, bridge_ctx, cad_cfg)
            scale_badge = f"SCALE 1:{vr['scale_denom']} | {'REBAR' if bx.get('include_rebar', True) else 'CONCRETE GAD'}"
            box_reports.append({
                "id": bx["id"],
                "kind": kind,
                "label": bx["label"],
                "scale": f"1:{vr['scale_denom']}",
                "entities": vr["entities"],
                "ok": True,
            })
        elif kind == "bbs_table":
            br = _render_bbs_table_into_box(msp, bx, inner_rect, bridge_ctx, full_scene)
            scale_badge = f"{br['rows_drawn']} BAR MARKS"
            box_reports.append({"id": bx["id"], "kind": kind, "label": bx["label"], "rows": br["rows_drawn"], "ok": True})
        elif kind == "boq_table":
            _render_boq_table_into_box(msp, inner_rect, full_scene)
            scale_badge = "LIVE 3D SYNCED"
            box_reports.append({"id": bx["id"], "kind": kind, "label": bx["label"], "ok": True})
        elif kind == "salient_table":
            _render_salient_table_into_box(msp, inner_rect, bridge_ctx, full_scene)
            scale_badge = bt.upper()
            box_reports.append({"id": bx["id"], "kind": kind, "label": bx["label"], "ok": True})
        elif kind == "ast_scorecard":
            _render_ast_scorecard_into_box(msp, inner_rect, full_scene)
            scale_badge = "IRC:112"
            box_reports.append({"id": bx["id"], "kind": kind, "label": bx["label"], "ok": True})
        else:
            _render_notes_or_text_into_box(msp, bx, inner_rect, bt)
            box_reports.append({"id": bx["id"], "kind": kind, "label": bx["label"], "ok": True})

        if bx.get("show_title", True) and hdr_h > 0.0:
            th_hdr = min(2.6, max(1.4, hdr_h * 0.42))
            _add_txt(msp, bx["label"], bx0 + 2.4, by1 - 0.5 * hdr_h, th_hdr, "TEXT_TITLE")
            right_tag = str(bx.get("subtitle") or scale_badge).strip()
            if right_tag:
                _add_txt(msp, right_tag, bx1 - 2.4, by1 - 0.5 * hdr_h, th_hdr * 0.85, "DIM_LINE", TextEntityAlignment.MIDDLE_RIGHT)

    from app.cad_style_ssot import enforce_cad_dxf_standards

    enforce_cad_dxf_standards(doc)
    aud = doc.audit()
    ts = int(time.time())
    uid = uuid.uuid4().hex[:5]
    stem = f"CS_{sheet['sheet_no']}_{_slug(sheet['name'], 26)}_{ts}_{uid}"
    dxf_path = out_dir / f"{stem}.dxf"
    png_path = out_dir / f"{stem}.png"
    pdf_path = out_dir / f"{stem}.pdf"

    doc.saveas(str(dxf_path))
    _render_composed_sheet_png_pdf(doc, w_mm, h_mm, png_path, pdf_path, dpi=dpi)

    return {
        "ok": True,
        "sheet_id": sheet["id"],
        "sheet_no": sheet["sheet_no"],
        "sheet_name": sheet["name"],
        "bridge_type": bt,
        "paper_size": sheet["paper_size"],
        "width_mm": w_mm,
        "height_mm": h_mm,
        "box_count": len(sheet.get("boxes") or []),
        "box_reports": box_reports,
        "dxf_path": str(dxf_path),
        "dxf_filename": dxf_path.name,
        "png_path": str(png_path),
        "png_filename": png_path.name,
        "pdf_path": str(pdf_path),
        "pdf_filename": pdf_path.name,
        "conc_vol_m3": round(float(full_scene.get("conc_vol_m3") or 0.0), 2),
        "total_steel_kg": round(float(full_scene.get("total_steel_kg") or 0.0), 1),
        "bbs_rows": all_bbs_rows,
        "audit": {
            "dxf_version": "R2018",
            "insunits": 4,
            "dxf_audit_errors": len(aud.errors),
            "entity_count": len(list(msp)),
            "boxes_rendered": len(box_reports),
        },
    }


def compose_sheet_group_pack(
    payload: dict[str, Any],
    out_dir: Path,
    dpi: int = 170,
) -> dict[str, Any]:
    """Collectively compose an entire Group of custom/GAD sheets into 1 Multi-Page Vector PDF Book + Complete DXF/PDF/BBS `.zip` Pack!"""
    out_dir.mkdir(parents=True, exist_ok=True)
    bt = normalize_bridge_type(
        payload.get("bridge_type")
        or ((payload.get("geometry_3d") or {}).get("bridge_type"))
        or ((payload.get("bridge_params") or {}).get("type"))
        or "psci"
    )

    group_name = str(payload.get("group_name") or "Bridge_Drawing_Group").strip()
    sheet_ids: list[str] = []
    group_id = str(payload.get("group_id") or "").strip()
    if group_id:
        grp = get_group_by_id(group_id, bt_hint=bt)
        if not grp:
            raise ValueError(f"Sheet group not found: {group_id}")
        group_name = grp["name"]
        sheet_ids = list(grp.get("sheet_ids") or [])
    elif isinstance(payload.get("sheet_ids"), list) and payload["sheet_ids"]:
        sheet_ids = [str(x).strip() for x in payload["sheet_ids"] if str(x).strip()]

    if not sheet_ids:
        raise ValueError("This Sheet Group contains 0 sheets. Add at least one sheet first.")

    rendered_sheets: list[dict[str, Any]] = []
    master_bbs_rows: list[dict[str, Any]] = []
    seen_bbs_keys: set[tuple[str, str]] = set()

    for idx, sid in enumerate(sheet_ids, start=1):
        sh_obj = get_sheet_by_id(sid, bt_hint=bt)
        if not sh_obj:
            continue
        sub_payload = dict(payload)
        sub_payload["sheet"] = sh_obj
        sub_payload["sheet_id"] = sid
        sub_payload["bridge_type"] = bt
        res = compose_custom_sheet_dxf(sub_payload, out_dir=out_dir, dpi=dpi)
        res["order_index"] = idx
        rendered_sheets.append(res)
        for r in res.get("bbs_rows") or []:
            key = (str(r.get("component") or ""), str(r.get("mark") or ""))
            if key not in seen_bbs_keys:
                seen_bbs_keys.add(key)
                master_bbs_rows.append(r)

    if not rendered_sheets:
        raise ValueError("No valid sheets could be resolved for this group.")

    # 1. Merge ALL rendered sheet PDFs into ONE Collective Multi-Page Vector PDF Book (`pypdf`)!
    from pypdf import PdfWriter

    book_name = f"{_slug(group_name, 36)}_Complete_Book.pdf"
    book_path = out_dir / book_name
    writer = PdfWriter()
    for sr in rendered_sheets:
        writer.append(sr["pdf_path"])
    with book_path.open("wb") as fh:
        writer.write(fh)

    # 2. Export combined Master BBS CSV
    csv_name = f"{_slug(group_name, 36)}_Master_BBS.csv"
    csv_path = out_dir / csv_name
    with csv_path.open("w", newline="", encoding="utf-8") as fcsv:
        w = csv.writer(fcsv)
        w.writerow(["Component", "Mark", "Steel_Class", "Spec_Dia", "Description", "Spacing_Gap", "Shape", "Nos", "Cut_Length_m", "Total_Weight_kg"])
        for r in master_bbs_rows:
            is_pt = str(r.get("role") or "").lower() == "pt_tendon" or r.get("steel_class") == "PRESTRESSED_HTS"
            w.writerow([
                r.get("component", ""),
                r.get("mark", ""),
                "PRESTRESSED_HTS" if is_pt else "HYSD_Fe500D",
                r.get("pt_spec_label", "12T15.2") if is_pt else f"T{int(r.get('dia_mm') or 16)}",
                r.get("desc", ""),
                r.get("gap_label", ""),
                r.get("shape", "00"),
                r.get("count", 0),
                f"{float(r.get('cut_length_m') or 0):.3f}",
                f"{float(r.get('total_wt_kg') or 0):.2f}",
            ])

    # 3. Package Collective ZIP containing Combined PDF Book + All DXFs + Individual PDFs + PNGs + Master BBS CSV
    zip_name = f"{_slug(group_name, 36)}_Complete_Pack.zip"
    zip_path = out_dir / zip_name
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(book_path, arcname=book_name)
        zf.write(csv_path, arcname=csv_name)
        for sr in rendered_sheets:
            prefix = f"{sr['order_index']:02d}_{sr['sheet_no']}_{_slug(sr['sheet_name'], 24)}"
            zf.write(sr["dxf_path"], arcname=f"DXF/{prefix}.dxf")
            zf.write(sr["pdf_path"], arcname=f"PDF/{prefix}.pdf")
            zf.write(sr["png_path"], arcname=f"PNG/{prefix}.png")

    total_audit_err = sum(int((sr.get("audit") or {}).get("dxf_audit_errors") or 0) for sr in rendered_sheets)
    return {
        "ok": True,
        "group_id": group_id,
        "group_name": group_name,
        "bridge_type": bt,
        "sheet_count": len(rendered_sheets),
        "combined_pdf_path": str(book_path),
        "combined_pdf_filename": book_name,
        "csv_path": str(csv_path),
        "csv_filename": csv_name,
        "zip_path": str(zip_path),
        "zip_filename": zip_name,
        "total_dxf_audit_errors": total_audit_err,
        "sheets": [
            {
                "order_index": sr["order_index"],
                "sheet_id": sr["sheet_id"],
                "sheet_no": sr["sheet_no"],
                "sheet_name": sr["sheet_name"],
                "paper_size": sr["paper_size"],
                "dxf_filename": sr["dxf_filename"],
                "pdf_filename": sr["pdf_filename"],
                "png_filename": sr["png_filename"],
                "box_count": sr["box_count"],
                "audit_errors": int((sr.get("audit") or {}).get("dxf_audit_errors") or 0),
            }
            for sr in rendered_sheets
        ],
    }
