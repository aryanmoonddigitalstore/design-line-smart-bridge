"""Shared Elastomeric Bearing (IRC:83 Part II) & Pedestal Parametric 2D + 3D Engine (K-217).

Shared across BOTH RCC T-Girder (`tbeam`) AND PSC I-Girder (`psci`) bridges!
Built from 100% Vector DXF + Zoomed Vision Research of `007 Bearing Pedestal Details.dxf`:
  - Exact mathematical lamination height: `H_brg = 2*t_cov + n_plates*t_plate + (n_plates - 1)*t_elasto`
  - Chloroprene elastomer specification table (IRC:83 Part II-2018, G = 0.8..1.2 MPa, Hardness 60+/-5 IRHD)
  - Epoxy Resin Mortar bedding (6..25mm) + Pedestal (B_brg + 300 x L_brg + 300)
  - 8 DIA @ 75 c/c Bearing Mesh & Jack Mesh (2 Layers) + 100% 3D Rebar Cage (`studio_groups`)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

from app.cad_style_ssot import enforce_cad_dxf_standards
from app.components.cad_native_primitives import (
    SHEET_H,
    SHEET_W,
    cad_bar_range,
    cad_callout_bubble,
    cad_cut_marker_horiz,
    cad_dim_h,
    cad_dim_v,
    cad_dot,
    cad_leader_arrow,
    cad_line,
    cad_pl,
    cad_rect,
    cad_text,
    cad_title_underlined,
    new_consultant_dxf,
)
from app.components.psc_abutment_parametric import draw_a1_border_and_titleblock
from app.components.tbeam_girder_parametric import _draw_serpentine_mesh


ELASTOMERIC_BEARING_NAMED_SHEETS: list[dict[str, Any]] = [
    {
        "sheet_id": "01_Elastomeric_Bearing_Pedestal_and_Meshes",
        "sheet_role": "bearing_pedestal_detail",
        "sheet_title": "Elastomeric Bearing (IRC:83-II), Pedestal, Bearing/Jack Meshes & Specs",
        "show_rebar": True,
        "scale_hint": "1:10 / 1:5 / 1:20",
        "scale": "1:10 / 1:5 / 1:20",
        "ref_dxf": "007 Bearing Pedestal Details.dxf",
    },
]


def build_elastomeric_bearing_spec(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 100% parametric IRC:83 Part II Elastomeric Bearing + Pedestal specification."""
    P = app_P if isinstance(app_P, dict) else {}
    ov = overrides if isinstance(overrides, dict) else {}

    n_spans = max(1, int(ov.get("n_spans") or P.get("spans") or 1))
    raw_span = ov.get("span_m") or P.get("span") or P.get("span_m")
    if raw_span is None and P.get("total"):
        raw_span = float(P["total"]) / float(n_spans)
    span_m = float(raw_span or 18.024)
    if span_m > 200.0:
        span_m /= 1000.0
    n_girders = max(2, min(6, int(ov.get("n_girders") or P.get("nG") or P.get("nGirders") or 4)))
    btype = str(ov.get("bridge_type") or P.get("type") or "tbeam").lower()

    # Bearing plan dimensions scale cleanly with span/reaction (350x500 for ~18m, 400x600 for 25-35m, 500x650 for 40m+)
    if ov.get("B_brg"):
        B_brg = int(round(float(ov["B_brg"])))
    elif span_m <= 21.0:
        B_brg = 350
    elif span_m <= 32.0:
        B_brg = 400
    else:
        B_brg = 500

    if ov.get("L_brg"):
        L_brg = int(round(float(ov["L_brg"])))
    elif span_m <= 21.0:
        L_brg = 500
    elif span_m <= 32.0:
        L_brg = 600
    else:
        L_brg = 650

    side_cov = int(round(float(ov.get("side_cov") or 6)))
    t_cov = int(round(float(ov.get("t_cov") or 6)))
    t_plate = int(round(float(ov.get("t_plate") or 5)))
    t_elasto = int(round(float(ov.get("t_elasto") or 12)))
    n_plates = max(2, int(round(float(ov.get("n_plates") or (4 if span_m <= 22.0 else 5)))))
    # Exact mathematical thickness — ZERO mismatch!
    H_brg = 2 * t_cov + n_plates * t_plate + (n_plates - 1) * t_elasto
    plate_B = B_brg - 2 * side_cov
    plate_L = L_brg - 2 * side_cov

    collar = int(round(float(ov.get("ped_collar") or 150)))
    ped_B = B_brg + 2 * collar
    ped_L = L_brg + 2 * collar
    ped_H = int(round(float(ov.get("ped_H") or 300)))

    # Rectangular Bearing Mesh strictly honoring 40mm clear cover on ALL 4 sides of pedestal (ped_B x ped_L)!
    cov_ped = int(round(float(ov.get("cover_ped") or 40)))
    mesh_pitch = 75
    mesh_b_B = max(300, int(ped_B - 2 * cov_ped))  # e.g. 650 - 80 = 570mm (>=40mm cover!)
    mesh_b_L = max(300, int(ped_L - 2 * cov_ped))  # e.g. 800 - 80 = 720mm (>=40mm cover!)
    mesh_b_size = mesh_b_B
    mesh_j_size = 425      # Exact 007 match: 25 + 5@75 + 25 = 425mm

    return {
        "component_id": "elastomeric_bearing",
        "shape_code": "BR-02",
        "bridge_type": btype,
        "span_m": round(span_m, 3),
        "n_spans": n_spans,
        "n_girders": n_girders,
        "total_bearings_bridge": 2 * n_girders * n_spans,
        "B_brg": B_brg,
        "L_brg": L_brg,
        "H_brg": H_brg,
        "side_cov": side_cov,
        "t_cov": t_cov,
        "t_plate": t_plate,
        "t_elasto": t_elasto,
        "n_plates": n_plates,
        "n_inner_elasto": n_plates - 1,
        "plate_B": plate_B,
        "plate_L": plate_L,
        "ped_B": ped_B,
        "ped_L": ped_L,
        "ped_H": ped_H,
        "ped_collar": collar,
        "cover_ped": cov_ped,
        "mesh_dia": 8,
        "mesh_pitch": mesh_pitch,
        "mesh_b_size": mesh_b_size,
        "mesh_b_B": mesh_b_B,
        "mesh_b_L": mesh_b_L,
        "mesh_j_size": mesh_j_size,
        "fck_ped": int(round(float(ov.get("fck_ped") or P.get("fckS") or 35))),
        "grade_steel": str(ov.get("grade_steel") or P.get("rebarGrade") or "Fe 500D"),
    }


def build_elastomeric_pedestal_3d_rebar_cage(spec: dict[str, Any]) -> dict[str, Any]:
    """Generate 100% 2D-synced 3D Pedestal + 2-Layer Bearing Mesh Rebar Cage (`studio_groups`, 0 protrusions)."""
    pB = float(spec["ped_B"])
    pL = float(spec["ped_L"])
    pH = float(spec["ped_H"])
    cov = float(spec.get("cover_ped") or 40.0)
    m_b = float(spec.get("mesh_b_B") or spec["mesh_b_size"])
    m_l = float(spec.get("mesh_b_L") or spec["mesh_b_size"])
    m_sp = float(spec["mesh_pitch"])
    groups: dict[str, dict[str, Any]] = {}

    def _add(mk: str, pts: list[tuple[float, float, float]], dia: int, color: str, layer: str = "REBAR_MAIN"):
        if mk not in groups:
            groups[mk] = {"mark": mk, "layer": layer, "dia_mm": dia, "color": color, "polylines_raw_mm": []}
        groups[mk]["polylines_raw_mm"].append([(round(p[0], 1), round(p[1], 1), round(p[2], 1)) for p in pts])

    # 20: Pedestal inverted-U bars (X & Y directions @ 75 c/c)
    x0, x1 = -pB * 0.5 + cov, pB * 0.5 - cov
    y0, y1 = -pL * 0.5 + cov, pL * 0.5 - cov
    zt = pH - cov
    ny = max(4, int((y1 - y0) // 75.0) + 1)
    for i in range(ny):
        yy = y0 + i * (y1 - y0) / max(1, ny - 1)
        _add("20", [(x0, yy, 20.0), (x0, yy, zt), (x1, yy, zt), (x1, yy, 20.0)], 12, "#dc2626")
    nx = max(4, int((x1 - x0) // 75.0) + 1)
    for i in range(nx):
        xx = x0 + i * (x1 - x0) / max(1, nx - 1)
        _add("20a", [(xx, y0, 20.0), (xx, y0, zt - 12.0), (xx, y1, zt - 12.0), (xx, y1, 20.0)], 12, "#ea580c")

    # 21a: Perimeter closed horizontal ties @ 125 c/c
    z_tie = 60.0
    while z_tie < zt - 20.0:
        _add("21a", [(x0, y0, z_tie), (x1, y0, z_tie), (x1, y1, z_tie), (x0, y1, z_tie), (x0, y0, z_tie)], 10, "#0284c7", "REBAR_STIRRUP")
        z_tie += 125.0

    # 21: 2-Layer 8 DIA @ 75 c/c Rectangular Bearing Mesh inside pedestal top (strict >= 40mm cover on ALL 4 sides!)
    hm_x = min(m_b * 0.5, pB * 0.5 - cov)
    hm_y = min(m_l * 0.5, pL * 0.5 - cov)
    n_bx = max(5, int(round((2.0 * hm_x) / m_sp)) + 1)
    n_by = max(5, int(round((2.0 * hm_y) / m_sp)) + 1)
    for zm in (zt - 25.0, zt - 75.0):
        for i in range(n_by):
            vy = -hm_y + i * (2.0 * hm_y) / max(1, n_by - 1)
            _add("21", [(-hm_x, vy, zm), (hm_x, vy, zm)], 8, "#059669", "REBAR_MESH")
        for i in range(n_bx):
            vx = -hm_x + i * (2.0 * hm_x) / max(1, n_bx - 1)
            _add("21", [(vx, -hm_y, zm - 8.0), (vx, hm_y, zm - 8.0)], 8, "#059669", "REBAR_MESH")

    protrusions = 0
    for g in groups.values():
        for poly in g["polylines_raw_mm"]:
            for x, y, z in poly:
                if abs(x) > pB * 0.5 or abs(y) > pL * 0.5 or z < 0.0 or z > pH:
                    protrusions += 1

    studio_groups = [
        {"mark": mk, "layer": g["layer"], "dia_mm": g["dia_mm"], "color": g["color"], "count": len(g["polylines_raw_mm"]), "polylines_3d_mm": g["polylines_raw_mm"]}
        for mk, g in groups.items()
    ]
    return {
        "component_id": "elastomeric_bearing",
        "marks_present": sorted(groups.keys()),
        "total_marks": len(groups),
        "protrusions": protrusions,
        "studio_groups": studio_groups,
        "bounds_mm": {"W": pB, "L": pL, "H": pH},
    }


def generate_sheet_01_elastomeric_bearing(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    reg = build_elastomeric_bearing_registry(spec)
    sc_x = min(1.0 / 8.0, 120.0 / max(1.0, float(spec["ped_L"])))
    sc_x_lbl = f"1:{int(round(1.0 / sc_x))}"
    draw_a1_border_and_titleblock(
        msp,
        title="ELASTOMERIC BEARING (IRC:83 PART-II), PEDESTAL & BEARING/JACK MESH DETAILS",
        subtitle=f"BEARING {spec['B_brg']}x{spec['L_brg']}x{spec['H_brg']}mm ({spec['n_plates']} MS PLATES {spec['plate_B']}x{spec['plate_L']}x{spec['t_plate']}mm) · PEDESTAL {spec['ped_B']}x{spec['ped_L']}mm",
        dwg_no="AIC/BR-02/SH-01",
        scale_txt=f"{sc_x_lbl} / 1:2 / 1:10",
        sheet_meta=f"TOTAL BEARINGS = {spec['total_bearings_bridge']} NOS. ({spec['n_spans']}x{spec['span_m']:g}m) · CHLOROPRENE G=0.8-1.2 MPa · M{spec['fck_ped']} PEDESTAL",
        project_title=f"{spec['bridge_type'].upper()} BRIDGE — BEARINGS & PEDESTALS",
    )

    # --- VIEW 1 (TOP-LEFT): SECTION X-X OF ELASTOMERIC BEARING ON FULL REINFORCED PEDESTAL! ---
    cx, y0 = 148.0, 422.0
    pw, ph = spec["ped_L"] * sc_x, spec["ped_H"] * sc_x
    bed_h = 2.4  # Thin epoxy resin mortar bedding layer (6..25mm)
    bw, bh = spec["L_brg"] * sc_x, spec["H_brg"] * sc_x * 2.0  # 2x vertical clarity boost clearly noted in subtitle!
    cov_px = max(3.6, float(spec.get("cover_ped") or 40.0) * sc_x)

    # Abutment / Pier Cap + RCC Pedestal + Epoxy Mortar Bedding + Elastomeric Bearing
    cad_rect(msp, cx - pw * 0.65, y0 - 22.0, pw * 1.30, 22.0, layer="CONC_OUTLINE")
    cad_text(msp, "ABUTMENT / PIER CAP", cx, y0 - 15.5, h=1.85, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_rect(msp, cx - pw * 0.5, y0, pw, ph, layer="CONC_OUTLINE")

    # Full Pedestal Reinforcement inside SECTION X-X!
    # 1. Outer & Inner Vertical Red U-Dowels (PED-V1 / PED-V2, 12 DIA) anchored deep into Cap!
    x_re_l = cx - pw * 0.5 + cov_px
    x_re_r = cx + pw * 0.5 - cov_px
    y_re_t = y0 + ph - cov_px
    y_re_anc = y0 - 10.5  # Anchored into Abutment/Pier Cap (above Cap label!)
    # Outer U-dowel loop + vertical intermediate dowel legs + top cross dots
    cad_pl(
        msp,
        [(x_re_l - 4.0, y_re_anc), (x_re_l, y_re_anc), (x_re_l, y_re_t), (x_re_r, y_re_t), (x_re_r, y_re_anc), (x_re_r + 4.0, y_re_anc)],
        layer="REBAR_MAIN",
        fillet_r=0.9,
    )
    n_dow = 6
    for di in range(n_dow):
        xd = x_re_l + di * (x_re_r - x_re_l) / (n_dow - 1)
        if 0 < di < n_dow - 1:
            cad_pl(msp, [(xd, y_re_anc + 1.5), (xd, y_re_t - 0.8)], layer="REBAR_MAIN")
        cad_dot(msp, xd, y_re_t - 1.2, r=0.44, layer="REBAR_MAIN")

    # 2. Horizontal Cyan Closed Confinement Stirrups (PED-H, 10 DIA @ 100 c/c, 3 layers)
    tie_ys = [y0 + 5.5, y0 + ph * 0.42, y0 + ph * 0.68]
    for ty in tie_ys:
        cad_pl(msp, [(x_re_l - 0.8, ty), (x_re_r + 0.8, ty)], layer="REBAR_STIRRUP")
        cad_dot(msp, x_re_l - 0.8, ty, r=0.42, layer="REBAR_STIRRUP")
        cad_dot(msp, x_re_r + 0.8, ty, r=0.42, layer="REBAR_STIRRUP")
    cad_bar_range(msp, (cx + pw * 0.5 + 4.5, tie_ys[0]), (cx + pw * 0.5 + 4.5, tie_ys[-1]), (cx + pw * 0.5 + 4.5, tie_ys[1]), label="", is_crossing=False)

    # 3. 2 Layers of Green 8 DIA @ 75 c/c Bearing Bursting Mesh (MESH-B) below top cover!
    xm_l = cx - (float(spec.get("mesh_b_L") or spec["mesh_b_size"]) * sc_x) * 0.5
    xm_r = cx + (float(spec.get("mesh_b_L") or spec["mesh_b_size"]) * sc_x) * 0.5
    ym1 = y_re_t - 3.2
    ym2 = y_re_t - 7.8
    for ym_l in (ym1, ym2):
        cad_pl(msp, [(xm_l, ym_l), (xm_r, ym_l)], layer="REBAR_MESH")
        for mi in range(8):
            xmd = xm_l + 1.2 + mi * (xm_r - xm_l - 2.4) / 7.0
            cad_dot(msp, xmd, ym_l + 0.9, r=0.40, layer="REBAR_MESH")
    cad_bar_range(msp, (xm_l + 1.2, ym2 - 3.6), (xm_r - 1.2, ym2 - 3.6), (cx, ym2 - 3.6), label="", is_crossing=True)

    # 4. Thin Epoxy Resin Mortar Bedding Layer between Pedestal Top and Bearing Soffit!
    cad_rect(msp, cx - bw * 0.5 - 2.0, y0 + ph, bw + 4.0, bed_h, layer="PT_ANCHOR")

    # 5. Elastomeric Bearing + Exact n_plates Steel Laminations with Symmetric Side Cover!
    by0 = y0 + ph + bed_h
    cad_rect(msp, cx - bw * 0.5, by0, bw, bh, layer="CONC_OUTLINE")
    n_p = int(spec["n_plates"])
    for pi in range(n_p):
        yp = by0 + (spec["t_cov"] + pi * (spec["t_plate"] + spec["t_elasto"])) * sc_x * 2.0
        tp = spec["t_plate"] * sc_x * 2.0
        cad_rect(msp, cx - (spec["plate_L"] * sc_x) * 0.5, yp, spec["plate_L"] * sc_x, tp, layer="REBAR_MAIN")
    cad_bar_range(
        msp,
        (cx - bw * 0.5 - 4.5, by0 + spec["t_cov"] * sc_x * 2.0),
        (cx - bw * 0.5 - 4.5, by0 + bh - spec["t_cov"] * sc_x * 2.0),
        (cx - bw * 0.5 - 4.5, by0 + bh * 0.5),
        label="",
        is_crossing=False,
    )

    # Outside Rebar Callouts & Clean Dimensions (ZERO text inside concrete pedestal!)
    cad_callout_bubble(msp, "V1", cx - pw * 0.5 - 16.0, y0 + 10.0, x_re_l, y0 + 10.0, r=2.6)
    cad_callout_bubble(msp, "H", cx - pw * 0.5 - 16.0, tie_ys[1], x_re_l - 0.8, tie_ys[1], r=2.6)
    cad_callout_bubble(msp, "MB", cx - pw * 0.5 - 16.0, ym1 + 2.0, xm_l, ym1, r=2.6)
    cad_leader_arrow(msp, cx - bw * 0.5 - 1.5, y0 + ph + bed_h * 0.5, cx - pw * 0.5 - 12.0, y0 + ph + 13.0, cx - pw * 0.5 - 16.0, ["EPOXY RESIN MORTAR", "BEDDING (6-25mm)"], h=1.40)
    cad_leader_arrow(msp, cx + 6.0, by0 + bh * 0.65, cx + bw * 0.5 + 18.0, by0 + bh + 18.0, cx + bw * 0.5 + 24.0, [f"M.S. PLATES {n_p} NOS. ({spec['plate_B']}x{spec['plate_L']}x{spec['t_plate']}thk)"], h=1.55)
    cad_dim_h(msp, cx - bw * 0.5, cx + bw * 0.5, by0 + bh + 11.0, by0 + bh, f"{spec['L_brg']}")
    cad_dim_h(msp, cx - pw * 0.5, cx + pw * 0.5, y0 - 29.0, y0 - 22.0, f"PEDESTAL = {spec['ped_L']}")
    cad_dim_v(msp, by0, by0 + bh, cx + bw * 0.5 + 14.0, cx + bw * 0.5, f"{spec['H_brg']}", left=False)
    cad_dim_v(msp, y0, y0 + ph, cx + pw * 0.5 + 14.0, cx + pw * 0.5, f"{spec['ped_H']}", left=False)
    cad_title_underlined(msp, "SECTION X-X (BEARING ON REINFORCED PEDESTAL)", f"(SCALE {sc_x_lbl} · BEARING THK. 2x EXAGGERATED FOR CLARITY)", cx, y0 - 41.0, h=1.95)

    # --- VIEW 2 (BOTTOM-LEFT): PLAN DETAIL 'A' OF ELASTOMERIC BEARING & PEDESTAL (WITH X-X CUT LINE!) ---
    sc_p = sc_x
    pcx, pcy = 148.0, 202.0
    p_w, p_h = spec["ped_B"] * sc_p, spec["ped_L"] * sc_p
    b_w, b_h = spec["B_brg"] * sc_p, spec["L_brg"] * sc_p
    pl_w, pl_h = spec["plate_B"] * sc_p, spec["plate_L"] * sc_p
    cad_rect(msp, pcx - p_w * 0.5, pcy - p_h * 0.5, p_w, p_h, layer="CONC_OUTLINE")
    cad_rect(msp, pcx - b_w * 0.5, pcy - b_h * 0.5, b_w, b_h, layer="CONC_OUTLINE")
    cad_rect(msp, pcx - pl_w * 0.5, pcy - pl_h * 0.5, pl_w, pl_h, layer="CONC_HIDDEN")
    # Centerlines stop cleanly short of outer dims so NEVER colliding with 350 or 500 text!
    cad_line(msp, pcx - p_w * 0.5 - 4.0, pcy, pcx + p_w * 0.5 + 4.0, pcy, layer="CENTERLINE")
    cad_line(msp, pcx, pcy - p_h * 0.5 - 4.0, pcx, pcy + p_h * 0.5 + 4.0, layer="CENTERLINE")
    # Section X-X Cut Line & Arrows across Pedestal/Bearing Plan (offset cleanly above horizontal CL!)
    y_cut_x = pcy + p_h * 0.16
    cad_line(msp, pcx - p_w * 0.5 - 8.0, y_cut_x, pcx + p_w * 0.5 + 8.0, y_cut_x, layer="CONC_HIDDEN")
    cad_cut_marker_horiz(msp, "X", pcx - p_w * 0.5 - 8.0, y_cut_x, up=True)
    cad_cut_marker_horiz(msp, "X", pcx + p_w * 0.5 + 8.0, y_cut_x, up=True)
    # Clean non-overlapping Plan Dimensions (350 clear of vertical CL, 500 cleanly outside left of pedestal!)
    cad_dim_h(msp, pcx - p_w * 0.5, pcx + p_w * 0.5, pcy + p_h * 0.5 + 14.0, pcy + p_h * 0.5, f"{spec['ped_B']}")
    cad_dim_h(msp, pcx - b_w * 0.5, pcx + b_w * 0.5, pcy - p_h * 0.5 - 13.0, pcy - p_h * 0.5, f"{spec['B_brg']}")
    cad_dim_v(msp, pcy - p_h * 0.5, pcy + p_h * 0.5, pcx + p_w * 0.5 + 16.0, pcx + p_w * 0.5, f"{spec['ped_L']}", left=False)
    cad_dim_v(msp, pcy - b_h * 0.5, pcy + b_h * 0.5, pcx - p_w * 0.5 - 17.0, pcx - p_w * 0.5, f"{spec['L_brg']}", left=True)
    cad_title_underlined(msp, "PLAN OF ELASTOMERIC BEARING — DETAIL 'A'", f"(SCALE {sc_x_lbl})", pcx, pcy - p_h * 0.5 - 27.0, h=1.95)

    # --- VIEW 3 (TOP-MID): ENLARGED LAMINATION DETAIL 'S' (EXACT STACK + SYMMETRIC 6mm LEFT & RIGHT SIDE COVER!) ---
    dx0, dy0 = 328.0, 415.0
    sc_s = 1.45
    dh_tot = spec["H_brg"] * sc_s
    dw_s = 86.0
    side_px = spec["side_cov"] * sc_s
    cad_rect(msp, dx0, dy0, dw_s, dh_tot, layer="CONC_OUTLINE")
    yc = dy0
    # Bottom cover
    cad_dim_v(msp, yc, yc + spec["t_cov"] * sc_s, dx0 - 11.0, dx0, f"{spec['t_cov']}", left=True, style="AIC_DIM_SM")
    yc += spec["t_cov"] * sc_s
    for pi in range(n_p):
        tp = spec["t_plate"] * sc_s
        # CRITICAL FIX: Symmetric side_cov on BOTH left AND right edges (w_plate = dw_s - 2*side_px)!
        cad_rect(msp, dx0 + side_px, yc, dw_s - 2.0 * side_px, tp, layer="REBAR_MAIN")
        cad_dim_v(msp, yc, yc + tp, dx0 - 11.0, dx0, f"{spec['t_plate']}", left=True, style="AIC_DIM_SM")
        yc += tp
        if pi < n_p - 1:
            te = spec["t_elasto"] * sc_s
            cad_dim_v(msp, yc, yc + te, dx0 - 11.0, dx0, f"{spec['t_elasto']}", left=True, style="AIC_DIM_SM")
            yc += te
    cad_dim_v(msp, yc, yc + spec["t_cov"] * sc_s, dx0 - 11.0, dx0, f"{spec['t_cov']}", left=True, style="AIC_DIM_SM")
    # Explicit symmetric Left & Right 6mm elastomer side-cover dimensions above DETAIL 'S'!
    cad_dim_h(msp, dx0, dx0 + side_px, dy0 + dh_tot + 9.0, dy0 + dh_tot, f"{spec['side_cov']}", style="AIC_DIM_SM")
    cad_dim_h(msp, dx0 + dw_s - side_px, dx0 + dw_s, dy0 + dh_tot + 9.0, dy0 + dh_tot, f"{spec['side_cov']}", style="AIC_DIM_SM")
    cad_dim_v(msp, dy0, dy0 + dh_tot, dx0 + dw_s + 13.0, dx0 + dw_s, f"TOTAL = {spec['H_brg']}mm", left=False)
    cad_title_underlined(msp, "DETAIL 'S' — STEEL LAMINATION STACK", "(EXACT H = 2*tc + n*tp + (n-1)*te · SYM. SIDE COVER · 1:2)", dx0 + dw_s * 0.5, dy0 - 14.0, h=1.80)

    # --- VIEW 4 (TOP-RIGHT): RECTANGULAR BEARING MESH (>=40mm COVER ON ALL 4 SIDES!) & JACK MESH ---
    mb_B = int(spec["mesh_b_B"])
    mb_L = int(spec["mesh_b_L"])
    n_bx_d = max(5, int((mb_B - 30) // spec["mesh_pitch"]) + 1)
    n_by_d = max(5, int((mb_L - 30) // spec["mesh_pitch"]) + 1)
    cov_b_rem = round(0.5 * (mb_B - (n_bx_d - 1) * spec["mesh_pitch"]), 1)
    cov_l_rem = round(0.5 * (mb_L - (n_by_d - 1) * spec["mesh_pitch"]), 1)
    # Draw Bearing Mesh with true rectangular proportion + continuous serpentine S-bend hairpin loops (007 exact match!)
    sc_m = min(74.0 / max(1.0, mb_B), 96.0 / max(1.0, mb_L))
    mb_w, mb_h = mb_B * sc_m, mb_L * sc_m
    mx0, my0 = 516.0, 418.0
    _draw_serpentine_mesh(msp, mx0, my0, mb_w, mb_h, n_bx_d, n_by_d, layer="REBAR_MESH", margin_frac=0.06)
    cad_dim_h(msp, mx0, mx0 + mb_w, my0 + mb_h + 10.0, my0 + mb_h, f"{mb_B} ({n_bx_d-1}@{spec['mesh_pitch']}+2x{cov_b_rem:g})", style="AIC_DIM_SM")
    cad_dim_v(msp, my0, my0 + mb_h, mx0 - 10.0, mx0, f"{mb_L} ({n_by_d-1}@{spec['mesh_pitch']}+2x{cov_l_rem:g})", left=True, style="AIC_DIM_SM")
    cad_title_underlined(msp, f"8 DIA BEARING MESH ({mb_B}x{mb_L})", f"(2 LAYERS · 8 DIA @ {spec['mesh_pitch']} C/C · COV {spec['cover_ped']}mm)", mx0 + mb_w * 0.5, my0 - 12.0, h=1.60)

    # Jack Mesh (425x425 square continuous serpentine S-bend hairpin loops — 007 exact match!)
    jx0, jy0, jsz = 672.0, 434.0, 64.0
    jval = int(spec["mesh_j_size"])
    n_gj = max(5, int((jval - 50) // spec["mesh_pitch"]) + 1)
    _draw_serpentine_mesh(msp, jx0, jy0, jsz, jsz, n_gj, n_gj, layer="REBAR_MESH", margin_frac=0.07)
    cad_dim_h(msp, jx0, jx0 + jsz, jy0 + jsz + 10.0, jy0 + jsz, f"{jval} (25+{n_gj-1}@{spec['mesh_pitch']}+25)", style="AIC_DIM_SM")
    cad_dim_v(msp, jy0, jy0 + jsz, jx0 - 10.0, jx0, f"{jval}", left=True, style="AIC_DIM_SM")
    cad_title_underlined(msp, "DETAILS OF 8 DIA MESH (BELOW JACK)", f"(2 LAYERS · 8 DIA @ {spec['mesh_pitch']} C/C · 1:10)", jx0 + jsz * 0.5, jy0 - 12.0, h=1.60)

    # --- MID-RIGHT: IRC:83 PART-II SPECIFICATION TABLE + EPOXY MORTAR NOTES ---
    tx0, ty0 = 310.0, 344.0
    col_ws = [110.0, 34.0, 74.0, 52.0]
    tw = sum(col_ws)
    cad_rect(msp, tx0, ty0 - 10.0, tw, 10.0, layer="TITLE_BLOCK")
    cad_text(msp, "SPECIFICATION FOR CHLOROPRENE ELASTOMERIC BEARING (IRC:83 PART-II)", tx0 + tw * 0.5, ty0 - 5.0, h=1.78, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    spec_rows = [
        ("PROPERTY", "UNIT", "TEST METHOD", "SPECIFIED"),
        ("1. Hardness (Chloroprene CR)", "IRHD", "IS:3400 (Part II)", "60 +/- 5"),
        ("2. Min. Tensile Strength", "MPa", "IS:3400 (Part I)", ">= 17"),
        ("3. Min. Elongation at Break", "%", "IS:3400 (Part I)", ">= 400"),
        ("4. Max. Compression Set (24h @ 100C)", "%", "IS:3400 (Part X)", "<= 35"),
        ("5. Shear Modulus (G)", "MPa", "IRC:83 (Part II)", "0.8 to 1.2"),
        ("6. Adhesion Elastomer-to-Steel", "kN/m", "IS:3400 (Part XIV)", ">= 7.0"),
        ("7. Accelerated Aging (70h @ 100C)", "IRHD/%", "IS:3400 (Part IV)", "+15 / -15% / -30%"),
        ("8. Plan / Thickness Tolerance", "mm/%", "IRC:83 (Part II)", "-0,+6mm / -0,+5%"),
    ]
    ry = ty0 - 10.0
    rh = 10.5
    for r_i, row in enumerate(spec_rows):
        cad_rect(msp, tx0, ry - rh, tw, rh, layer="TABLE_GRID")
        cx_t = tx0
        for c_i, val in enumerate(row):
            if c_i > 0:
                cad_line(msp, cx_t, ry, cx_t, ry - rh, layer="TABLE_GRID")
            cad_text(msp, val, cx_t + (3.0 if c_i == 0 else col_ws[c_i] * 0.5), ry - rh * 0.5, h=1.55 if r_i == 0 else 1.45, layer="TEXT_TITLE" if r_i == 0 else "TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT if c_i == 0 else TextEntityAlignment.MIDDLE_CENTER)
            cx_t += col_ws[c_i]
        ry -= rh

    # Epoxy Resin Mortar & General Notes (Far Mid-Right, framed panel, Note 1 updated to IRC:83 (Part II)-2018!)
    nx0, ny_top, nw_box, nh_box = 594.0, 344.0, 230.0, 104.5
    cad_rect(msp, nx0, ny_top - nh_box, nw_box, nh_box, layer="TITLE_BLOCK")
    cad_rect(msp, nx0, ny_top - 10.0, nw_box, 10.0, layer="TITLE_BLOCK")
    cad_text(msp, "EPOXY RESIN MORTAR & GENERAL NOTES", nx0 + nw_box * 0.5, ny_top - 5.0, h=1.65, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    notes = [
        "1. ALL DIMENSIONS IN MM. CONFORM TO IRC:83 (PART II)-2018.",
        "2. ONLY CHLOROPRENE (CR) ELASTOMER SHALL BE USED.",
        "3. M.S. LAMINATE PLATES CONFORM TO IS:2062 E250.",
        "4. EDGES OF STEEL PLATES ROUNDED OFF / CHAMFERED.",
        "5. BEDDING: ABRADE PEDESTAL TOP, CLEAN & LAY SOLVENT-",
        "   FREE EPOXY RESIN MORTAR (THICKNESS 6mm TO 25mm).",
        "6. PLACE BEARING AT TRUE HORIZONTAL LEVEL & VERIFY.",
        "7. FURNISH MANUFACTURER PERFORMANCE CERTIFICATE &",
        "   ROUTINE / ACCEPTANCE TEST REPORTS FROM APPROVED LAB.",
        f"8. PEDESTAL M{spec['fck_ped']}, STEEL {spec['grade_steel']}, CLEAR COVER {spec['cover_ped']}mm.",
    ]
    for i, ln in enumerate(notes):
        cad_text(msp, ln, nx0 + 4.5, ny_top - 16.5 - i * 8.6, h=1.38, layer="TEXT_NOTE")

    # --- BOTTOM-RIGHT OPEN ZONE: COMPACT PEDESTAL BBS + BEARING & PEDESTAL DESIGN SUMMARY TABLES! ---
    # Table A (Bottom-Center x=310..580, y=76..220): PEDESTAL BAR BENDING SCHEDULE (PER PEDESTAL)
    bx0, by_top = 310.0, 222.0
    b_ws = [30.0, 20.0, 32.0, 36.0, 26.0, 126.0]
    btw = sum(b_ws)
    cad_rect(msp, bx0, by_top - 10.0, btw, 10.0, layer="TITLE_BLOCK")
    cad_text(msp, "PEDESTAL BAR BENDING SCHEDULE (PER PEDESTAL — IS:2502)", bx0 + btw * 0.5, by_top - 5.0, h=1.75, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    bbs_hdr = ("MARK", "DIA", "NOS / C/C", "CUT LEN", "WT (kg)", "STRUCTURAL FUNCTION")
    bbs_rows = [bbs_hdr]
    for b in reg["bars"]:
        bbs_rows.append((
            str(b["mark"]),
            f"{b['dia_mm']} DIA",
            f"{b['count_per_girder']} @{b['spacing_mm']}",
            f"{b['cut_length_mm']}mm",
            f"{b['total_weight_kg']:.2f}",
            str(b["structural_function"]),
        ))
    bbs_rows.append(("TOTAL", "-", "-", f"{reg['total_bearings_bridge']} PEDS", f"{reg['steel_kg_per_pedestal']:.2f}", f"BRIDGE TOTAL = {reg['total_steel_kg_bridge_pedestals']:.2f} kg"))
    y_b = by_top - 10.0
    rh_b = 18.0
    for r_i, brow in enumerate(bbs_rows):
        h_cur = 11.0 if r_i == 0 else (13.0 if r_i == len(bbs_rows) - 1 else rh_b)
        cad_rect(msp, bx0, y_b - h_cur, btw, h_cur, layer="TITLE_BLOCK" if r_i in (0, len(bbs_rows) - 1) else "TABLE_GRID")
        cx_b = bx0
        for c_i, val in enumerate(brow):
            if c_i > 0:
                cad_line(msp, cx_b, y_b, cx_b, y_b - h_cur, layer="TABLE_GRID")
            is_bold = (r_i == 0 or r_i == len(bbs_rows) - 1 or c_i == 0)
            cad_text(
                msp,
                val,
                cx_b + (2.5 if c_i == 5 else b_ws[c_i] * 0.5),
                y_b - h_cur * 0.5,
                h=1.35 if c_i == 5 else 1.42,
                layer="TEXT_TITLE" if is_bold else "TEXT_NOTE",
                align=TextEntityAlignment.MIDDLE_LEFT if c_i == 5 else TextEntityAlignment.MIDDLE_CENTER,
            )
            cx_b += b_ws[c_i]
        y_b -= h_cur

    # Table B (Bottom-Far-Right x=594..824, y=76..222): BEARING & PEDESTAL DESIGN SUMMARY
    sx0, sy_top = 594.0, 222.0
    s_ws = [110.0, 120.0]
    stw = sum(s_ws)
    cad_rect(msp, sx0, sy_top - 10.0, stw, 10.0, layer="TITLE_BLOCK")
    cad_text(msp, "BEARING & PEDESTAL DESIGN SUMMARY", sx0 + stw * 0.5, sy_top - 5.0, h=1.70, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    sum_rows = [
        ("ELASTOMERIC BEARING", f"{spec['B_brg']} x {spec['L_brg']} x {spec['H_brg']} mm (IRC:83-II)"),
        ("M.S. LAMINATE PLATES", f"{spec['n_plates']} NOS. ({spec['plate_B']}x{spec['plate_L']}x{spec['t_plate']}mm)"),
        ("ELASTOMER LAYERS", f"{spec['n_inner_elasto']}x{spec['t_elasto']}mm + 2x{spec['t_cov']}mm COV (SIDE {spec['side_cov']}mm)"),
        ("RCC PEDESTAL SIZE", f"{spec['ped_B']} x {spec['ped_L']} x {spec['ped_H']} mm (M{spec['fck_ped']})"),
        ("BEARING MESH (2L)", f"{mb_B} x {mb_L} mm (8 DIA @ {spec['mesh_pitch']} C/C)"),
        ("JACK MESH (2L)", f"{jval} x {jval} mm (8 DIA @ {spec['mesh_pitch']} C/C)"),
        ("CLEAR COVER / STEEL", f"{spec['cover_ped']} mm ALL AROUND / {spec['grade_steel']}"),
        ("TOTAL IN BRIDGE", f"{spec['total_bearings_bridge']} BEARINGS ({spec['n_spans']} SPAN x {spec['n_girders']}G)"),
    ]
    y_s = sy_top - 10.0
    rh_s = 12.0
    for k_lbl, v_lbl in sum_rows:
        cad_rect(msp, sx0, y_s - rh_s, stw, rh_s, layer="TABLE_GRID")
        cad_line(msp, sx0 + s_ws[0], y_s, sx0 + s_ws[0], y_s - rh_s, layer="TABLE_GRID")
        cad_text(msp, k_lbl, sx0 + 3.5, y_s - rh_s * 0.5, h=1.38, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)
        cad_text(msp, v_lbl, sx0 + s_ws[0] + 3.5, y_s - rh_s * 0.5, h=1.38, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)
        y_s -= rh_s

    out_path.parent.mkdir(parents=True, exist_ok=True)
    enforce_cad_dxf_standards(doc)
    doc.saveas(str(out_path))
    msp_aud = doc.audit()
    n_dims = sum(1 for e in msp if e.dxftype() == "DIMENSION")
    n_pl = sum(1 for e in msp if e.dxftype() == "LWPOLYLINE" and e.dxf.layer in ("REBAR_MAIN", "REBAR_STIRRUP", "REBAR_MESH"))
    oob = 0
    for e in msp:
        if e.dxftype() in ("TEXT", "MTEXT"):
            try:
                p = e.dxf.insert
                if p.x < 10.0 or p.x > 834.0 or p.y < 10.0 or p.y > 586.0:
                    oob += 1
            except Exception:
                pass
    return {"dxf": str(out_path), "dxf_audit_errors": len(msp_aud.errors), "native_dimensions": n_dims, "rebar_polylines": n_pl, "text_oob": oob}


def build_elastomeric_bearing_registry(spec: dict[str, Any]) -> dict[str, Any]:
    """Return IRC:83 Part-II Elastomeric Bearing & Pedestal Mesh Schedule."""
    n_b = int(spec["total_bearings_bridge"])
    mb_B = int(spec.get("mesh_b_B") or spec["mesh_b_size"])
    mb_L = int(spec.get("mesh_b_L") or spec["mesh_b_size"])
    n_bx = max(5, int((mb_B - 30) // spec["mesh_pitch"]) + 1)
    n_by = max(5, int((mb_L - 30) // spec["mesh_pitch"]) + 1)
    mesh_tot_len_m = 2.0 * (n_bx * mb_L + n_by * mb_B) / 1000.0
    mesh_wt = round(mesh_tot_len_m * 0.395, 2)
    bars = [
        {"mark": "PED-V1", "dia_mm": 12, "legs": 2, "spacing_mm": 150, "count_per_girder": 8, "cut_length_mm": int(spec["ped_B"] + 2 * spec["ped_H"] + 300), "total_weight_kg": round(8 * (spec["ped_B"] + 2 * spec["ped_H"] + 300) / 1000.0 * 0.888, 2), "shape_code_is2502": "u_up", "structural_function": "Pedestal Longitudinal Orthogonal U-Bars"},
        {"mark": "PED-V2", "dia_mm": 12, "legs": 2, "spacing_mm": 150, "count_per_girder": 8, "cut_length_mm": int(spec["ped_L"] + 2 * spec["ped_H"] + 300), "total_weight_kg": round(8 * (spec["ped_L"] + 2 * spec["ped_H"] + 300) / 1000.0 * 0.888, 2), "shape_code_is2502": "u_up", "structural_function": "Pedestal Transverse Orthogonal U-Bars"},
        {"mark": "PED-H", "dia_mm": 10, "legs": 4, "spacing_mm": 100, "count_per_girder": 3, "cut_length_mm": int(2 * (spec["ped_B"] + spec["ped_L"])), "total_weight_kg": round(3 * 2 * (spec["ped_B"] + spec["ped_L"]) / 1000.0 * 0.617, 2), "shape_code_is2502": "closed", "structural_function": "Pedestal Horizontal Confinement Links"},
        {"mark": "MESH-B", "dia_mm": 8, "legs": 2, "spacing_mm": 75, "count_per_girder": 2 * (n_bx + n_by), "cut_length_mm": int(round(0.5 * (mb_B + mb_L))), "total_weight_kg": mesh_wt, "shape_code_is2502": "mesh_2L", "structural_function": f"2-Layer 8 DIA @ 75 Bearing Mesh ({mb_B}x{mb_L})"},
    ]
    tot_kg = round(sum(b["total_weight_kg"] for b in bars), 2)
    return {
        "component_id": "elastomeric_bearing",
        "shape_code": "BR-02",
        "bearing_size_mm": f"{spec['B_brg']}x{spec['L_brg']}x{spec['H_brg']}",
        "total_bearings_bridge": n_b,
        "steel_kg_per_pedestal": tot_kg,
        "total_steel_kg_bridge_pedestals": round(tot_kg * n_b, 2),
        "total_marks": len(bars),
        "bars": bars,
    }


def build_complete_elastomeric_bearing_pack(
    out_dir: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    render_previews: bool = False,
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = build_elastomeric_bearing_spec(app_P=app_P, app_res=app_res, overrides=overrides)
    reg = build_elastomeric_bearing_registry(spec)
    cage = build_elastomeric_pedestal_3d_rebar_cage(spec)
    reg_p = out_dir / "00_Elastomeric_Bearing_Schedule.json"
    reg_p.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    from app.components.psc_l_girder_parametric import render_dxf_white_png_and_pdf
    sdef = ELASTOMERIC_BEARING_NAMED_SHEETS[0]
    dxf_p = out_dir / f"{sdef['sheet_id']}.dxf"
    st = generate_sheet_01_elastomeric_bearing(spec, dxf_p)
    row = {**sdef, **st}
    if render_previews:
        png_p = out_dir / f"{sdef['sheet_id']}.png"
        pdf_p = out_dir / f"{sdef['sheet_id']}.pdf"
        render_dxf_white_png_and_pdf(dxf_p, png_p, pdf_p)
        row["png"] = str(png_p)
        row["pdf"] = str(pdf_p)
    return {
        "ok": st["dxf_audit_errors"] == 0 and cage["protrusions"] == 0,
        "component_id": "elastomeric_bearing",
        "master_bar_registry": str(reg_p),
        "bearing_size_mm": f"{spec['B_brg']}x{spec['L_brg']}x{spec['H_brg']}",
        "total_bearings_bridge": spec["total_bearings_bridge"],
        "3d_cage_marks": cage["total_marks"],
        "3d_protrusions": cage["protrusions"],
        "sheets": [row],
    }
