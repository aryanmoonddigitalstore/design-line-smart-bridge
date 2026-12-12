"""Composite Steel Plate Girder Bridge — 100% Variable-Driven 3D BIM + 3 Named 2D Native AutoCAD R2018 Engine (K-218).

Built from 100% Vector DXF + Zoomed 4-Part / Ultra-Zoom Vision Research of:
  - 01 ASTRA_IRC_GENERAL ARRANGEMENT OF COMPOSITE BRIDGE.dxf (3x36m & 25m+36m Elevations, Stiffeners, Splices, Approach Slab)
  - 02 ASTRA_IRC_GENERAL ARRANGEMENT AT SECTION1.dxf (3G/4G Transverse Cross-Sections, Bolted End Jacking XG, CL JACK=700, Shear Studs, Footpath Ducts)
  - 04 ASTRA_IRC_TOP PLAN OF PROPOSED BRIDGE.dxf (Top Roadway & Structural Framing Plan, 50mm Strip Seal Exp. Joint)
  - 05 ASTRA_IRC_FOUNDATION PLAN OF COMPOSITE BRIDGE.dxf (13 Master Design Notes: Fe410WB/E350 IS:2062, M35, Fe500, IRC:83-III POT/PTFE)
  - 01 Deck Slab.dxf (18-Mark Composite RCC Deck Slab & M40 Crash Barrier Schedule 1..15 + Thickened End Slab + Staggered 600mm Lap)
  - Shared Substructure (`AB-02+PF-01` Pile Wall Abutment, `PR-01+PF-02` Cutwater Wall Pier, `AB-01+OF-01` Open Raft Abutment)

Enforces ALL Consultant CAD & 3D Parity Rules (M-01..M-27, K-185..K-218):
  - 100% Variable-Driven from live app_P (incl. Dual Check Steel Plate fields `stWebThkMm`, `stTopFlgWMm`, `stTopFlgThkMm`,
    `stBotFlgWMm`, `stBotFlgThkMm`, `steelGrade`, `Dman`, `ds`, `W`, `nG`, `total`, `spans`) & Rebar Studio layers!
  - Native AutoCAD R2018 DIMENSIONs (`AIC_ARCH_DIM`/`AIC_DIM_SM`), unbroken bulged LWPOLYLINE rebars (zero `const_width` clipping!)
  - Pure Aaklan Infra Consultancy branding, 0 DXF audit errors, 0 text OOB, 0 3D concrete protrusions!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from ezdxf.enums import TextEntityAlignment

from app.components.cad_native_primitives import (
    SHEET_H,
    SHEET_W,
    cad_callout_bubble,
    cad_circle,
    cad_dim_h,
    cad_dim_v,
    cad_dot,
    cad_jagged_break_line,
    cad_k185_dist_callout,
    cad_k185_dist_track,
    cad_k185_dist_track_v,
    cad_k185_thick_rep_bar,
    cad_leader_arrow,
    cad_line,
    cad_pl,
    cad_rect,
    cad_text,
    cad_title_underlined,
    new_consultant_dxf,
)
from app.components.psc_abutment_parametric import draw_a1_border_and_titleblock
from app.components.tbeam_girder_parametric import _audit_sheet_stats, _unit_wt_kg_m


def _draw_schedule_table(
    msp,
    x0: float,
    y_top: float,
    col_ws: list[float],
    title: str,
    rows: list[tuple[str, str, str, str]],
    row_h: float = 9.0,
) -> float:
    """Consultant BBS Schedule Table with view-synced IS:2502 vector bar-shape glyphs (incl. L-hooked cb_loop)."""
    tot_w = sum(col_ws)
    hdr_h = 8.5
    cad_rect(msp, x0, y_top - hdr_h, tot_w, hdr_h, layer="TABLE_GRID")
    cad_text(msp, title, x0 + tot_w * 0.5, y_top - hdr_h * 0.5, h=2.0, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)

    y = y_top - hdr_h
    sub_h = 8.5
    cad_rect(msp, x0, y - sub_h, tot_w, sub_h, layer="TABLE_GRID")
    headers = ["MARK", "DIA", "SPACING / NOS.", "BAR SHAPE"]
    cx = x0
    for i, cw in enumerate(col_ws):
        if i > 0:
            cad_line(msp, cx, y, cx, y - sub_h - len(rows) * row_h, layer="TABLE_GRID")
        cad_text(msp, headers[i], cx + cw * 0.5, y - sub_h * 0.5, h=1.60, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cx += cw
    y -= sub_h

    for mk, dia, spc, shp in rows:
        cad_rect(msp, x0, y - row_h, tot_w, row_h, layer="TABLE_GRID")
        ym = y - row_h * 0.5
        cad_circle(msp, x0 + col_ws[0] * 0.5, ym, r=min(3.1, row_h * 0.36), layer="CALLOUT_BUBBLE")
        cad_text(msp, mk, x0 + col_ws[0] * 0.5, ym, h=(1.35 if len(str(mk)) >= 3 else 1.52), layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cad_text(msp, dia, x0 + col_ws[0] + col_ws[1] * 0.5, ym, h=1.55, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
        cad_text(msp, spc, x0 + col_ws[0] + col_ws[1] + col_ws[2] * 0.5, ym, h=1.42, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)

        sx0 = x0 + col_ws[0] + col_ws[1] + col_ws[2] + 3.0
        sw = col_ws[3] - 6.0
        sh = row_h * 0.60
        sy0 = ym - sh * 0.5
        sy1 = ym + sh * 0.5
        xm = sx0 + sw * 0.5
        if shp == "u_up":
            cad_pl(msp, [(sx0 + 10.0, sy1), (sx0 + 10.0, sy0), (sx0 + sw - 10.0, sy0), (sx0 + sw - 10.0, sy1)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "u_down":
            cad_pl(msp, [(sx0 + 10.0, sy0), (sx0 + 10.0, sy1), (sx0 + sw - 10.0, sy1), (sx0 + sw - 10.0, sy0)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "l_down":
            cad_pl(msp, [(sx0 + 10.0, sy0), (sx0 + 10.0, sy1), (sx0 + sw - 10.0, sy1)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "l_up":
            cad_pl(msp, [(sx0 + 10.0, sy1), (sx0 + 10.0, sy0), (sx0 + sw - 10.0, sy0)], layer="REBAR_MAIN", fillet_r=0.65)
        elif shp == "v_haunch":
            cad_pl(msp, [(sx0 + 10.0, sy1), (xm, sy0), (sx0 + sw - 10.0, sy1)], layer="REBAR_STIRRUP", fillet_r=0.55)
        elif shp == "cranked":
            cad_pl(msp, [(sx0 + 8.0, sy1), (sx0 + 8.0, sy0), (sx0 + sw * 0.52, sy0), (sx0 + sw * 0.72, sy1), (sx0 + sw - 8.0, sy1)], layer="REBAR_MAIN", fillet_r=0.55)
        elif shp == "cb_loop":
            # M40 Crash Barrier stirrup with inward 90-deg L-hook on left anchorage leg + right deck anchor tail (matches View 4 1:1!)
            cad_pl(
                msp,
                [
                    (xm - 2.5, sy0), (xm - 6.5, sy0), (xm - 5.5, sy1), (xm - 1.5, sy1),
                    (xm + 1.0, sy0 + sh * 0.42), (xm + 4.5, sy0 + sh * 0.22), (xm + 4.5, sy0), (xm + 10.5, sy0),
                ],
                layer="REBAR_STIRRUP",
                fillet_r=0.40,
            )
        else:
            cad_pl(msp, [(sx0 + 10.0, ym), (sx0 + sw - 10.0, ym)], layer="REBAR_MAIN", fillet_r=0.0)
        y -= row_h
    return y


COMPOSITE_STEEL_NAMED_SHEETS: list[dict[str, Any]] = [
    {
        "sheet_id": "01_Composite_Bridge_GAD_Elevation_Plan_and_Sections",
        "sheet_role": "composite_gad_sections",
        "sheet_title": "Composite Steel Plate Girder Bridge — GAD Elevation, Framing Plan, Support/Midspan Sections & POT-PTFE Bearings",
        "show_rebar": False,
        "scale_hint": "1:200 / 1:100 / 1:50",
        "scale": "1:200 / 1:100 / 1:50",
        "ref_dxf": "01 GAD + 02 SEC1 + 04 Top Plan + 05 Found Plan",
    },
    {
        "sheet_id": "02_Composite_Steel_Girder_Elevation_Splices_and_Bracing",
        "sheet_role": "steel_girder_fabrication",
        "sheet_title": "Composite Steel Plate Girder — Fabrication Elevation, HSFG Field Splices, End XG, K-Bracing, Shear Studs & Camber",
        "show_rebar": False,
        "scale_hint": "1:50 / 1:20 / 1:10",
        "scale": "1:50 / 1:20 / 1:10",
        "ref_dxf": "01 GAD + 02 SEC1 + IS:2062 / IRC:22 / IRC:24 Fabrication",
    },
    {
        "sheet_id": "03_Composite_Deck_Slab_and_Crash_Barrier_Rebar",
        "sheet_role": "composite_deck_rebar",
        "sheet_title": "Composite RCC Deck Slab & M40 Crash Barrier — 18-Mark Reinforcement Plan, Sections A-E, Laps & Schedule",
        "show_rebar": True,
        "scale_hint": "1:75 / 1:50 / 1:25",
        "scale": "1:75 / 1:50 / 1:25",
        "ref_dxf": "01 Deck Slab.dxf",
    },
]


def _to_mm(val: Any, default_mm: float, threshold_m: float = 100.0) -> float:
    if val is None or val == "":
        return float(default_mm)
    v = float(val)
    if v <= 0.0:
        return float(default_mm)
    return v * 1000.0 if v < threshold_m else v


def _extract_layer_override(layers: list[dict[str, Any]] | None, roles: tuple[str, ...]) -> dict[str, Any] | None:
    if not isinstance(layers, list):
        return None
    for ly in layers:
        if not isinstance(ly, dict):
            continue
        r = str(ly.get("role") or ly.get("id") or "").lower()
        n = str(ly.get("name") or ly.get("desc") or "").lower()
        if any(k in r or k in n for k in roles):
            return ly
    return None


def build_composite_steel_spec(
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 100% variable-driven Composite Steel Plate Girder + Composite RCC Deck Slab specification."""
    P = app_P if isinstance(app_P, dict) else {}
    ov = overrides if isinstance(overrides, dict) else {}

    from app.component_shape_settings import resolve_bridge_3d_to_2d_state
    s_cfg_in = ov.get("component_shapes") if isinstance(ov.get("component_shapes"), dict) else None
    resolved_csg = resolve_bridge_3d_to_2d_state(
        app_P=P, app_res=app_res, component_shapes=s_cfg_in,
        default_pier="wall", default_found="pile",
    )

    n_spans = max(1, min(6, int(ov.get("n_spans") or P.get("spans") or P.get("num_spans") or 3)))
    raw_span = ov.get("span_m") or ov.get("span") or P.get("span") or P.get("span_m")
    if raw_span is None and P.get("total"):
        raw_span = float(P["total"]) / float(n_spans)
    span_m = float(raw_span or 36.0)
    if span_m > 200.0:
        span_m /= 1000.0
    span_m = max(12.0, min(60.0, span_m))

    L_cc_exp = round(span_m * 1000.0)
    exp_gap = round(float(ov.get("exp_gap") or 50.0))
    brg_to_exp = round(float(ov.get("brg_to_exp") or 500.0))
    L_cc_brg = round(max(10000.0, L_cc_exp - 2.0 * brg_to_exp))
    L_steel = round(L_cc_exp - exp_gap)
    L_slab = round(L_cc_exp - exp_gap)
    L_total_bridge = round(n_spans * L_cc_exp + exp_gap)

    n_girders = max(2, min(6, int(ov.get("n_girders") or ov.get("nGirders") or P.get("nG") or P.get("nGirders") or 4)))
    deck_w = round(max(6500.0, min(20000.0, _to_mm(ov.get("deck_w") or ov.get("deckW") or P.get("deckW") or P.get("W") or P.get("w"), 11850.0, 100.0))))
    cb_w = round(_to_mm(ov.get("cb_w") or P.get("cbW"), 500.0, 10.0))
    # Honor live Stage-1 foot_count (0 / 1 LEFT / 2 BOTH) strictly; fallback only when neither P.foot nor ov specifies
    if ov.get("foot_count") is not None:
        foot_count = max(0, min(2, int(ov["foot_count"])))
    elif "foot" in P and P.get("foot") is not None:
        foot_count = resolved_csg["foot_count"]
    else:
        foot_count = 1 if deck_w >= 11200.0 else 0
    if foot_count == 0:
        fp_w = 0.0
    else:
        fp_w = round(_to_mm(ov.get("fp_w") or P.get("fpW") or resolved_csg["foot_w_mm"], 1350.0, 10.0))
    cw_w = round(max(5500.0, deck_w - 2.0 * cb_w - foot_count * fp_w))

    # Transverse Girder Spacing (M-27 safe containment across 2..6 girders!)
    girder_spacing = _to_mm(ov.get("girder_spacing") or P.get("gSpace"), 0.0, 20.0)
    if girder_spacing <= 100.0:
        if n_girders == 4 and abs(deck_w - 11850.0) < 100.0:
            girder_spacing = 2850.0
        elif n_girders == 3 and abs(deck_w - 9000.0) < 100.0:
            girder_spacing = 3000.0
        else:
            girder_spacing = round((deck_w / n_girders) / 25.0) * 25.0
    cant_ovh = round(0.5 * (deck_w - (n_girders - 1) * girder_spacing))
    if cant_ovh < 750.0:
        cant_ovh = 950.0
        girder_spacing = round((deck_w - 2.0 * cant_ovh) / max(1, n_girders - 1))
    girder_xs = [round(-0.5 * (n_girders - 1) * girder_spacing + i * girder_spacing, 1) for i in range(n_girders)]

    # Deck Slab & Wearing Coat
    deck_t = round(max(200.0, min(320.0, _to_mm(ov.get("deck_t") or ov.get("slabT") or ov.get("slD") or P.get("ds") or P.get("slabT"), 250.0, 10.0))))
    wc_t = round(float(ov.get("wc_t") or 65.0))
    cross_slope_pct = float(ov.get("cross_slope_pct") or resolved_csg["deck_camber_pct"] or P.get("camber") or 2.5)
    deck_camber_type = str(ov.get("deck_camber_type") or resolved_csg["deck_camber_type"] or "two_way").lower()
    pier_type = str(ov.get("pier_type") or resolved_csg["pier_type"] or "wall").lower()
    pier_n_cols = int(ov.get("pier_n_cols") or resolved_csg["pier_n_cols"] or 2)
    pier_wall_cutwater = str(ov.get("pier_wall_cutwater") or resolved_csg["pier_wall_cutwater"] or "semicircular").lower()
    pier_cap_profile = str(ov.get("pier_cap_profile") or resolved_csg["pier_cap_profile"] or "curved").lower()
    found_pier = str(ov.get("found_pier") or resolved_csg["found_pier"] or "pile").lower()
    found_abut = str(ov.get("found_abut") or resolved_csg["found_abut"] or "pile").lower()
    abut_type = str(ov.get("abut_type") or resolved_csg["abut_type"] or "wall").lower()
    footing_profile = str(ov.get("footing_profile") or resolved_csg["footing_profile"] or "sloped").lower()
    approach_L = round(float(ov.get("approach_L") or 3500.0))
    approach_t = round(float(ov.get("approach_t") or 300.0))

    # Steel Plate Girder Cross-Section (Live synced with Dual Check `stWebThkMm`, `stTopFlgWMm`, etc.!)
    raw_D = ov.get("D_steel") or ov.get("girderD") or P.get("Dman") or P.get("girderD")
    if raw_D is not None and float(raw_D) > 0:
        d_mm = _to_mm(raw_D, 2100.0, 10.0)
        # Dman in Stage-1 is overall composite depth if > 1.0m, subtract deck_t if needed
        D_steel = round(max(1000.0, min(3200.0, d_mm - deck_t if (P.get("Dman") and not ov.get("D_steel") and d_mm > 1300.0) else d_mm)))
    else:
        if abs(span_m - 36.0) < 0.5:
            D_steel = 2100.0
        elif abs(span_m - 25.0) < 0.5:
            D_steel = 1600.0
        else:
            D_steel = round(max(1100.0, min(2800.0, round((L_cc_brg / 16.5) / 50.0) * 50.0)))
    D_total = round(D_steel + deck_t)

    steel_grade = str(ov.get("steel_grade") or P.get("steelGrade") or "E350 (IS:2062 Fe490)")
    bf_top = round(max(320.0, min(750.0, float(ov.get("bf_top") or P.get("stTopFlgWMm") or (500.0 if D_steel >= 1800 else 420.0)))))
    tf_top = round(max(14.0, min(50.0, float(ov.get("tf_top") or P.get("stTopFlgThkMm") or (25.0 if D_steel >= 1800 else 20.0)))))
    bf_bot = round(max(360.0, min(850.0, float(ov.get("bf_bot") or P.get("stBotFlgWMm") or (600.0 if D_steel >= 1800 else 480.0)))))
    tf_bot = round(max(16.0, min(60.0, float(ov.get("tf_bot") or P.get("stBotFlgThkMm") or (32.0 if D_steel >= 1800 else 25.0)))))
    tw = round(max(10.0, min(28.0, float(ov.get("tw") or P.get("stWebThkMm") or (16.0 if D_steel >= 1800 else 14.0)))))
    h_web = round(max(600.0, D_steel - tf_top - tf_bot))

    # Stiffeners, Panels, Bolted Field Splices, End Jacking Cross-Girder & K-Frames
    n_panels = max(8, min(28, int(round(L_cc_brg / max(1200.0, 0.92 * D_steel)))))
    if n_panels % 2 == 1:
        n_panels += 1
    panel_L = round(L_cc_brg / n_panels, 1)
    stiff_int_w = round(max(100.0, min(220.0, round((bf_top - tw) * 0.42 / 10.0) * 10.0)))
    stiff_int_t = 14 if D_steel >= 1800 else 12
    stiff_brg_w = round(max(140.0, min(260.0, round((bf_bot - tw) * 0.44 / 10.0) * 10.0)))
    stiff_brg_t = 20 if D_steel >= 1800 else 16

    # Place bolted field splices strictly at mid-bay panel centers (ZERO stiffener collision!)
    n_half_panels = max(4, n_panels // 2)
    splice_bay_idx = max(1, min(n_half_panels - 2, int(round(0.22 * n_panels)) - 1))
    x_sp_bay = round((splice_bay_idx + 0.5) * panel_L)
    n_splices = 3 if span_m >= 33.0 else (2 if span_m >= 20.0 else 1)
    if n_splices == 3:
        splice_xs = [x_sp_bay, round(0.5 * L_cc_brg), round(L_cc_brg - x_sp_bay)]
    elif n_splices == 2:
        splice_xs = [x_sp_bay, round(L_cc_brg - x_sp_bay)]
    else:
        splice_xs = [round(0.5 * L_cc_brg)]
    web_splice_w = 540
    web_splice_h = round(h_web - 80.0)
    web_splice_t = max(12, int(math.ceil(tw * 0.75 / 2.0) * 2))
    web_bolt_rows = max(8, min(22, int((web_splice_h - 100) // 85) + 1))
    flg_splice_L = 680 if bf_bot >= 550 else 580

    # End Jacking Cross-Girder (Bolted to webs, CL JACK = 700mm from CL BRG!) & Intermediate K-Frames
    jack_off_mm = 700.0
    end_xg_D = round(max(750.0, min(1450.0, round(0.54 * D_steel / 50.0) * 50.0)))
    end_xg_bf = 300.0
    end_xg_tf = 16.0
    end_xg_tw = 12.0
    kframe_section = str(ov.get("kframe_section") or "ISA 150x150x12")
    kframe_unit_wt = 26.6 if "150" in kframe_section else 14.9
    n_kframes = max(3, min(7, int(round(L_cc_brg / 5800.0)) - 1))
    if n_kframes % 2 == 0:
        n_kframes += 1

    # Shear Connectors (IRC:22 — 22 DIA x 150 Headed Studs, 3/row, Zoned Pitch!)
    stud_dia = 22
    stud_h = 150
    studs_per_row = 3 if bf_top >= 440 else 2
    stud_pitch_end = 150
    stud_pitch_mid = 300
    n_stud_rows_per_girder = int(round((0.5 * L_cc_brg) / stud_pitch_end + (0.5 * L_cc_brg) / stud_pitch_mid)) + 1
    total_studs_span = n_stud_rows_per_girder * studs_per_row * n_girders

    # Shop Pre-Camber Table (Parabolic Dead-Load Camber)
    camber_mid_mm = max(14, int(round(L_cc_brg / 880.0)))
    camber_table = [
        ("Brg (0)", 0, 0.0),
        ("L/8", round(L_cc_brg * 0.125), round(camber_mid_mm * 0.4375, 1)),
        ("L/4", round(L_cc_brg * 0.250), round(camber_mid_mm * 0.7500, 1)),
        ("3L/8", round(L_cc_brg * 0.375), round(camber_mid_mm * 0.9375, 1)),
        ("L/2 (Mid)", round(L_cc_brg * 0.500), float(camber_mid_mm)),
    ]

    # Structural Steel Weight Breakdown (kg/span — rho = 7850 kg/m3!)
    rho = 7850.0
    L_m = L_steel / 1000.0
    wt_tf = round(n_girders * (bf_top / 1e3) * (tf_top / 1e3) * L_m * rho, 1)
    wt_bf = round(n_girders * (bf_bot / 1e3) * (tf_bot / 1e3) * L_m * rho, 1)
    wt_web = round(n_girders * (h_web / 1e3) * (tw / 1e3) * L_m * rho, 1)
    wt_stiff = round(n_girders * (
        (n_panels - 1) * 2 * (stiff_int_w / 1e3) * (stiff_int_t / 1e3) * (h_web / 1e3)
        + 2 * 4 * (stiff_brg_w / 1e3) * (stiff_brg_t / 1e3) * (h_web / 1e3)
    ) * rho, 1)
    bay_clr_m = max(1.0, (girder_spacing - tw) / 1000.0)
    wt_end_xg = round(2 * (n_girders - 1) * ((2 * end_xg_bf * end_xg_tf + (end_xg_D - 2 * end_xg_tf) * end_xg_tw) / 1e6) * bay_clr_m * rho, 1)
    # K-Frame bracing (shared spec['kframe_section']: top+bot chords + 2 diagonals + 12mm gussets)
    diag_m = math.hypot(bay_clr_m * 0.5, (D_steel - 350.0) / 1000.0)
    wt_kframes = round(n_kframes * (n_girders - 1) * (2.0 * bay_clr_m + 2.0 * diag_m) * kframe_unit_wt * 1.15, 1)
    wt_splices = round(n_girders * n_splices * (
        2 * (web_splice_w / 1e3) * (web_splice_h / 1e3) * (web_splice_t / 1e3)
        + 2 * (bf_top / 1e3) * (flg_splice_L / 1e3) * (tf_top * 0.65 / 1e3)
        + 2 * (bf_bot / 1e3) * (flg_splice_L / 1e3) * (tf_bot * 0.65 / 1e3)
    ) * rho, 1)
    wt_studs = round(total_studs_span * 0.52, 1)
    total_steel_fab_kg = round(wt_tf + wt_bf + wt_web + wt_stiff + wt_end_xg + wt_kframes + wt_splices + wt_studs, 1)

    # Grades, Cover & Live Rebar Overrides for Composite Deck Slab (18 Marks 1..15!)
    fck_deck = int(round(float(ov.get("fck_deck") or P.get("fckD") or 35)))
    fck_cb = int(round(float(ov.get("fck_cb") or 40)))
    fck_sub = int(round(float(ov.get("fck_sub") or P.get("fckS") or 35)))
    grade_rebar = str(ov.get("grade_rebar") or P.get("rebarGrade") or (f"Fe {int(round(float(P['fy'])))}D" if P.get("fy") else "Fe 500"))
    cover = round(float(ov.get("cover_mm") or ov.get("cover") or P.get("clearCover") or 40.0))

    live_layers = ov.get("layers") if isinstance(ov.get("layers"), list) else None
    ly_tr_top = _extract_layer_override(live_layers, ("deck_tr_top", "deck_tr", "main", "top"))
    ly_tr_bot = _extract_layer_override(live_layers, ("deck_tr_bot", "bot"))
    ly_dist = _extract_layer_override(live_layers, ("dist", "link"))

    d1_dia = int(round(float((ov.get("bars") or {}).get("1", {}).get("dia") or (ly_tr_top.get("dia") if ly_tr_top else 12) or 12)))
    d1_sp = int(round(float((ov.get("bars") or {}).get("1", {}).get("spacing") or (ly_tr_top.get("qty") if ly_tr_top and str(ly_tr_top.get("mode", "")).lower() != "count" else 110) or 110)))
    d2_dia = int(round(float((ov.get("bars") or {}).get("2", {}).get("dia") or (ly_tr_bot.get("dia") if ly_tr_bot else d1_dia) or d1_dia)))
    d2_sp = int(round(float((ov.get("bars") or {}).get("2", {}).get("spacing") or (ly_tr_bot.get("qty") if ly_tr_bot and str(ly_tr_bot.get("mode", "")).lower() != "count" else d1_sp) or d1_sp)))
    d4_dia = int(round(float((ov.get("bars") or {}).get("4", {}).get("dia") or (ly_dist.get("dia") if ly_dist else 10) or 10)))
    d4_sp = int(round(float((ov.get("bars") or {}).get("4", {}).get("spacing") or (ly_dist.get("qty") if ly_dist and str(ly_dist.get("mode", "")).lower() != "count" else 200) or 200)))

    deck_bars: dict[str, dict[str, Any]] = {
        "1": {"dia": d1_dia, "spacing": d1_sp, "count": int(L_slab // d1_sp) + 1, "spec": f"{d1_dia} DIA @ {d1_sp} C/C", "shape": "u_down", "cut_len": round(deck_w - 2 * cover + 200), "desc": "Transverse Top Main Bar (100mm hooks, 675mm staggered lap)"},
        "1a": {"dia": d1_dia, "spacing": d1_sp, "count": int(L_slab // (2 * d1_sp)) + 1, "spec": f"{d1_dia} DIA @ {d1_sp} C/C", "shape": "u_down", "cut_len": round(cant_ovh + 1000 + 200), "desc": "Cantilever Overhang Extra Top Bar (+1000mm past outer girder)"},
        "2": {"dia": d2_dia, "spacing": d2_sp, "count": int(L_slab // d2_sp) + 1, "spec": f"{d2_dia} DIA @ {d2_sp} C/C", "shape": "u_up", "cut_len": round(deck_w - 2 * cover + 200), "desc": "Transverse Bottom Main Bar (100mm hooks, 675mm staggered lap)"},
        "3": {"dia": 10, "count": 2 * 4 * n_girders, "spec": "2x4 - 10 DIA / GIRDER", "shape": "straight", "cut_len": round(L_slab - 2 * cover), "desc": "Longitudinal Deck Haunch Bars over Steel Girder Flanges"},
        "4": {"dia": d4_dia, "spacing": d4_sp, "count": int(deck_w // d4_sp) + 1, "spec": f"{d4_dia} DIA @ {d4_sp} C/C", "shape": "u_down", "cut_len": round(L_slab - 2 * cover + 400), "desc": "Longitudinal Top Distribution Bars (200mm end hooks)"},
        "5": {"dia": d4_dia, "spacing": d4_sp, "count": int(deck_w // d4_sp) + 1, "spec": f"{d4_dia} DIA @ {d4_sp} C/C", "shape": "straight", "cut_len": round(L_slab - 2 * cover), "desc": "Longitudinal Bottom Distribution Bars"},
        "6": {"dia": 8, "spacing": 200, "count": n_girders * int(L_slab // 200), "spec": "8 DIA @ 200 C/C", "shape": "v_haunch", "cut_len": 1400, "desc": "Transverse Steel-Girder Haunch V-Bars (700+700)"},
        "6a": {"dia": 8, "spacing": 200, "count": n_girders * 24, "spec": "8 DIA @ 200 C/C (VARIES)", "shape": "v_haunch", "cut_len": 1200, "desc": "End-Zone Tapered Girder Haunch V-Bars"},
        "7": {"dia": 16, "count": 6, "spec": "3-16 DIA BOTH SIDES", "shape": "u_down", "cut_len": round(L_slab - 2 * cover + 400), "desc": "Cantilever Fascia Edge Top Longitudinal Bars (<=150 c/c)"},
        "7a": {"dia": 16, "count": 6, "spec": "3-16 DIA BOTH SIDES", "shape": "straight", "cut_len": round(L_slab - 2 * cover), "desc": "Cantilever Fascia Edge Bottom Longitudinal Bars"},
        "7b": {"dia": 16, "count": 6, "spec": "3-16 DIA BOTH SIDES", "shape": "cranked", "cut_len": round(cant_ovh + 800), "desc": "Fascia Edge Haunch Cranked Bottom Bar (200+600)"},
        "8": {"dia": 10, "spacing": 200, "count": 2 * int(deck_w // 200), "spec": "10 DIA @ 200 C/C", "shape": "l_down", "cut_len": 3200, "desc": "End-Zone Top Continuity / Hogging Bar (200 hook + 3000)"},
        "9": {"dia": 10, "spacing": 200, "count": int(deck_w // 200), "spec": "10 DIA @ 200 C/C", "shape": "straight", "cut_len": 4000, "desc": "Mid-Span / Continuity Extra Longitudinal Bar (4000mm)"},
        "10": {"dia": 16, "count": 4, "spec": "2-16 DIA BOTH ENDS", "shape": "straight", "cut_len": round(deck_w - 2 * cover), "desc": "Strip-Seal Exp. Joint Pocket Top Transverse Edge Bars"},
        "11": {"dia": 16, "count": 4, "spec": "2-16 DIA BOTH ENDS", "shape": "straight", "cut_len": round(deck_w - 2 * cover), "desc": "Strip-Seal Exp. Joint Pocket Bottom Transverse Edge Bars"},
        "12": {"dia": 12, "spacing": 200, "count": 2 * int(deck_w // 200), "spec": "12 DIA @ 200 C/C", "shape": "cranked", "cut_len": 2000, "desc": "End Thickened-Slab Haunch Cranked Bar (Sec D-D/E-E)"},
        "13": {"dia": 12, "count": 22, "spec": "11-12 DIA / END", "shape": "u_up", "cut_len": round(deck_w - 2 * cover + 200), "desc": "End Thickened-Slab Bottom Transverse Bars (100mm hooks)"},
        "14": {"dia": 12, "count": 26, "spec": "13-12 DIA / SIDE", "shape": "straight", "cut_len": round(L_slab - 2 * cover), "desc": "M40 RCC Crash Barrier Longitudinal Bars (Both Sides)"},
        "15": {"dia": 12, "spacing": 150, "count": 2 * (int(L_slab // 150) + 1), "spec": "12 DIA @ 150 C/C", "shape": "cb_loop", "cut_len": 2550, "desc": "M40 RCC Crash Barrier Closed Loop (L-Hooked Deck Anchor)"},
    }

    # POT-PTFE Bearing Schedule (IRC:83 Part-III)
    tot_brg_span = 2 * n_girders
    tot_brg_bridge = tot_brg_span * n_spans
    pot_counts = {
        "FX": 1,
        "TG": max(1, n_girders - 1),
        "LG": 1,
        "FR": max(1, n_girders - 1),
    }

    return {
        "component_id": "composite_steel_girder",
        "shape_code": "CSG-01",
        "span_m": round(span_m, 3),
        "n_spans": n_spans,
        "L_cc_exp": L_cc_exp,
        "L_cc_brg": L_cc_brg,
        "L_steel": L_steel,
        "L_slab": L_slab,
        "L_total_bridge": L_total_bridge,
        "exp_gap": exp_gap,
        "brg_to_exp": brg_to_exp,
        "n_girders": n_girders,
        "deck_w": deck_w,
        "cw_w": cw_w,
        "cb_w": cb_w,
        "foot_count": foot_count,
        "fp_w": fp_w,
        "girder_spacing": girder_spacing,
        "cant_ovh": cant_ovh,
        "girder_xs": girder_xs,
        "deck_t": deck_t,
        "wc_t": wc_t,
        "cross_slope_pct": cross_slope_pct,
        "deck_camber_type": deck_camber_type,
        "pier_type": pier_type,
        "pier_n_cols": pier_n_cols,
        "pier_wall_cutwater": pier_wall_cutwater,
        "pier_cap_profile": pier_cap_profile,
        "found_pier": found_pier,
        "found_abut": found_abut,
        "abut_type": abut_type,
        "footing_profile": footing_profile,
        "approach_L": approach_L,
        "approach_t": approach_t,
        "D_steel": D_steel,
        "D_total": D_total,
        "steel_grade": steel_grade,
        "bf_top": bf_top,
        "tf_top": tf_top,
        "bf_bot": bf_bot,
        "tf_bot": tf_bot,
        "tw": tw,
        "h_web": h_web,
        "n_panels": n_panels,
        "panel_L": panel_L,
        "stiff_int_w": stiff_int_w,
        "stiff_int_t": stiff_int_t,
        "stiff_brg_w": stiff_brg_w,
        "stiff_brg_t": stiff_brg_t,
        "n_splices": n_splices,
        "splice_xs": splice_xs,
        "web_splice_w": web_splice_w,
        "web_splice_h": web_splice_h,
        "web_splice_t": web_splice_t,
        "web_bolt_rows": web_bolt_rows,
        "flg_splice_L": flg_splice_L,
        "jack_off_mm": jack_off_mm,
        "end_xg_D": end_xg_D,
        "end_xg_bf": end_xg_bf,
        "end_xg_tf": end_xg_tf,
        "end_xg_tw": end_xg_tw,
        "kframe_section": kframe_section,
        "n_kframes": n_kframes,
        "stud_dia": stud_dia,
        "stud_h": stud_h,
        "studs_per_row": studs_per_row,
        "stud_pitch_end": stud_pitch_end,
        "stud_pitch_mid": stud_pitch_mid,
        "total_studs_span": total_studs_span,
        "camber_mid_mm": camber_mid_mm,
        "camber_table": camber_table,
        "steel_weights_kg": {
            "top_flanges": wt_tf,
            "bottom_flanges": wt_bf,
            "webs": wt_web,
            "stiffeners": wt_stiff,
            "end_jacking_xg": wt_end_xg,
            "int_k_frames": wt_kframes,
            "field_splices": wt_splices,
            "shear_studs": wt_studs,
            "total_span_kg": total_steel_fab_kg,
            "total_span_mt": round(total_steel_fab_kg / 1000.0, 2),
        },
        "pot_counts": pot_counts,
        "total_bearings_bridge": tot_brg_bridge,
        "fck_deck": fck_deck,
        "fck_cb": fck_cb,
        "fck_sub": fck_sub,
        "grade_rebar": grade_rebar,
        "cover": cover,
        "deck_bars": deck_bars,
    }


def build_composite_steel_registry(spec: dict[str, Any]) -> dict[str, Any]:
    """Build Unified Structural Steel Fabrication + 18-Mark Composite Deck Slab Rebar Registry."""
    bars = []
    tot_rebar_kg = 0.0
    for mk, b in spec["deck_bars"].items():
        wt = round(int(b["count"]) * (float(b["cut_len"]) / 1000.0) * _unit_wt_kg_m(b["dia"]), 2)
        tot_rebar_kg += wt
        bars.append({
            "mark": f"DS-{mk}", "raw_mark": mk,
            "dia_mm": int(b["dia"]), "legs": 1, "spacing_mm": b.get("spacing"), "spec": b["spec"],
            "nos": int(b["count"]), "count_per_girder": int(b["count"]), "qty_per_span": int(b["count"]),
            "cut_len_mm": int(b["cut_len"]), "cut_length_mm": int(b["cut_len"]),
            "total_wt_kg": wt, "total_weight_kg": wt,
            "shape_code_is2502": b["shape"], "desc": b["desc"], "structural_function": b["desc"],
        })
    return {
        "component_id": "composite_steel_girder",
        "shape_code": "CSG-01",
        "total_marks": len(bars),
        "total_deck_rebar_kg_per_span": round(tot_rebar_kg, 2),
        "total_structural_steel_kg_per_span": spec["steel_weights_kg"]["total_span_kg"],
        "total_structural_steel_mt_per_span": spec["steel_weights_kg"]["total_span_mt"],
        "steel_weights_kg": spec["steel_weights_kg"],
        "total_bearings_bridge": spec["total_bearings_bridge"],
        "bars": bars,
        "deck_schedule": bars,
    }


# =============================================================================
# 100% 2D <-> 3D CONNECTED COMPOSITE DECK REBAR + STEEL GIRDER CAGE (0 PROTRUSIONS!)
# =============================================================================

def build_composite_steel_3d_rebar_cage(spec: dict[str, Any]) -> dict[str, Any]:
    """Build 100% 2D-synced 3D Composite Deck Slab + Crash Barrier Rebar Cage + Steel Girder Frame (`0` protrusions!).

    Canonical Studio coords (mm):
      X = transverse across deck width (-deck_w/2 .. +deck_w/2)
      Y = longitudinal along span (0 .. L_slab)
      Z = vertical (0 = steel girder soffit; D_steel = deck soffit; D_total = deck top)
    """
    L_s = float(spec["L_slab"])
    W = float(spec["deck_w"])
    ds = float(spec["deck_t"])
    Ds = float(spec["D_steel"])
    Dt = float(spec["D_total"])
    cb_w = float(spec["cb_w"])
    cov = float(spec["cover"])
    gxs = [float(x) for x in spec["girder_xs"]]
    db = spec["deck_bars"]

    groups: dict[str, dict[str, Any]] = {}

    def _add(mk: str, pts: list[tuple[float, float, float]], dia: int, color: str, layer: str = "REBAR_MAIN"):
        if mk not in groups:
            groups[mk] = {"mark": mk, "layer": layer, "dia_mm": dia, "color": color, "polylines_raw_mm": []}
        groups[mk]["polylines_raw_mm"].append([(round(p[0], 1), round(p[1], 1), round(p[2], 1)) for p in pts])

    xL, xR = -W * 0.5 + cov, W * 0.5 - cov
    y0, y1 = cov, L_s - cov
    z_bot = Ds + cov + 12.0
    z_top = Dt - cov - 12.0

    # 1. Transverse Main Deck Bars 1 (Top U-Down), 1a (Cantilever Extra), 2 (Bot U-Up)
    n_tr = max(12, min(28, int(L_s // 1200)))
    for i in range(n_tr):
        yy = y0 + i * (y1 - y0) / max(1, n_tr - 1)
        _add("DS-1", [(xL, yy, z_bot + 10.0), (xL, yy, z_top), (xR, yy, z_top), (xR, yy, z_bot + 10.0)], int(db["1"]["dia"]), "#dc2626")
        _add("DS-2", [(xL, yy, z_top - 10.0), (xL, yy, z_bot), (xR, yy, z_bot), (xR, yy, z_top - 10.0)], int(db["2"]["dia"]), "#2563eb")
        if i % 2 == 0:
            _add("DS-1a", [(xL, yy, z_bot + 15.0), (xL, yy, z_top - 8.0), (min(xR, gxs[0] + 950.0), yy, z_top - 8.0)], int(db["1a"]["dia"]), "#f97316")

    # 2. Longitudinal Distribution Bars 4 (Top), 5 (Bot), 3 (Girder Haunch), 7/7a/7b (Fascia Edge), 8/9 (End/Mid Continuity)
    n_lg = max(10, min(20, int(W // 650)))
    for i in range(n_lg):
        xx = xL + i * (xR - xL) / max(1, n_lg - 1)
        _add("DS-4", [(xx, y0, z_bot + 15.0), (xx, y0, z_top - 12.0), (xx, y1, z_top - 12.0), (xx, y1, z_bot + 15.0)], int(db["4"]["dia"]), "#16a34a")
        _add("DS-5", [(xx, y0, z_bot + 12.0), (xx, y1, z_bot + 12.0)], int(db["5"]["dia"]), "#0284c7")
        _add("DS-8", [(xx, y0, z_bot + 18.0), (xx, y0, z_top - 18.0), (xx, min(y1, y0 + 2900.0), z_top - 18.0)], 10, "#9333ea")
        _add("DS-9", [(xx, max(y0, L_s * 0.5 - 1950.0), z_top - 18.0), (xx, min(y1, L_s * 0.5 + 1950.0), z_top - 18.0)], 10, "#7e22ce")

    # Girder Haunch Bars 3 & 6/6a over every Steel Plate Girder Top Flange
    for gx in gxs:
        for dx in (-150.0, -50.0, 50.0, 150.0):
            xx = max(xL + 20.0, min(xR - 20.0, gx + dx))
            _add("DS-3", [(xx, y0, z_bot + 6.0), (xx, y1, z_bot + 6.0)], 10, "#0d9488")
        for j in range(10):
            yy = y0 + (j + 0.5) * (y1 - y0) / 10.0
            _add("DS-6", [(max(xL, gx - 260.0), yy, z_top - 16.0), (gx, yy, z_bot + 4.0), (min(xR, gx + 260.0), yy, z_top - 16.0)], 8, "#14b8a6", "REBAR_STIRRUP")

    # Fascia Edge Bars 7, 7a, 7b & Exp. Joint Edge Bars 10, 11, 12, 13
    for sgn in (-1.0, 1.0):
        for k in range(3):
            xx = sgn * (W * 0.5 - cov - 60.0 - k * 110.0)
            _add("DS-7", [(xx, y0, z_top - 6.0), (xx, y1, z_top - 6.0)], 16, "#ea580c")
            _add("DS-7a", [(xx, y0, z_bot + 6.0), (xx, y1, z_bot + 6.0)], 16, "#c2410c")
    for ye in (y0 + 35.0, y1 - 35.0):
        _add("DS-10", [(xL, ye, z_top - 8.0), (xR, ye, z_top - 8.0)], 16, "#b91c1c")
        _add("DS-11", [(xL, ye, z_bot + 8.0), (xR, ye, z_bot + 8.0)], 16, "#1d4ed8")
        _add("DS-13", [(xL, ye + (240.0 if ye < L_s * 0.5 else -240.0), z_bot + 4.0), (xR, ye + (240.0 if ye < L_s * 0.5 else -240.0), z_bot + 4.0)], 12, "#0369a1")
    for sgn_end, ys_e, yd_e in ((1, y0 + 20.0, 1400.0), (-1, y1 - 20.0, -1400.0)):
        for i in range(6):
            xx = xL + (i + 0.5) * (xR - xL) / 6.0
            _add("DS-12", [(xx, ys_e, z_bot + 6.0), (xx, ys_e + yd_e * 0.5, z_bot + 6.0), (xx, ys_e + yd_e, z_top - 16.0)], 12, "#be185d")

    # M40 Crash Barrier Bars 14 & 15 on BOTH edges (EXACT IRC:5 NJ sloped front face containment!)
    cb_H = 900.0

    def _nj_w_at_csg(dz_a: float) -> float:
        if dz_a <= 75.0:
            return cb_w
        if dz_a <= 330.0:
            t_b = (dz_a - 75.0) / (330.0 - 75.0)
            return cb_w * (1.0 - t_b * (1.0 - 0.52))
        t_u = min(1.0, (dz_a - 330.0) / max(1.0, cb_H - 330.0))
        return cb_w * (0.52 - t_u * (0.52 - 0.38))

    for sgn in (-1.0, 1.0):
        x_out = sgn * (W * 0.5 - cov)
        x_in_toe = sgn * (W * 0.5 - cb_w + cov)
        x_in_knee = sgn * (W * 0.5 - _nj_w_at_csg(330.0) + cov)
        x_in_top = sgn * (W * 0.5 - _nj_w_at_csg(cb_H - cov) + cov)
        for k in range(5):
            dz_k = min(cb_H - cov - 12.0, 80.0 + k * 190.0)
            zz = Dt + dz_k
            x_in_k = sgn * (W * 0.5 - _nj_w_at_csg(dz_k) + cov + 12.0)
            _add("DS-14", [(x_out - sgn * 12.0, y0, zz), (x_out - sgn * 12.0, y1, zz)], 12, "#db2777", "REBAR_CB")
            _add("DS-14", [(x_in_k, y0, zz), (x_in_k, y1, zz)], 12, "#db2777", "REBAR_CB")
        for j in range(12):
            yy = y0 + (j + 0.5) * (y1 - y0) / 12.0
            _add("DS-15", [
                (x_in_toe, yy, z_bot + 10.0), (x_in_toe, yy, Dt + 75.0),
                (x_in_knee, yy, Dt + 330.0), (x_in_top, yy, Dt + cb_H - cov),
                (x_out, yy, Dt + cb_H - cov), (x_out, yy, z_bot + 10.0), (x_in_toe, yy, z_bot + 10.0),
            ], 12, "#ec4899", "REBAR_CB")

    # 3. Structural Steel Girder + Shear Studs + End XG + K-Frames Skeleton (layer="STEEL_FRAME")
    y_brg0 = float(spec["brg_to_exp"]) - float(spec["exp_gap"]) * 0.5
    y_brg1 = L_s - y_brg0
    for gx in gxs:
        _add("SG-MAIN", [(gx, y_brg0, 0.0), (gx, y_brg1, 0.0)], 32, "#334155", "STEEL_FRAME")
        _add("SG-MAIN", [(gx, y_brg0, Ds), (gx, y_brg1, Ds)], 25, "#475569", "STEEL_FRAME")
        for j in range(12):
            yy = y_brg0 + j * (y_brg1 - y_brg0) / 11.0
            _add("SG-STUD", [(gx, yy, Ds), (gx, yy, Ds + float(spec["stud_h"]))], 22, "#f59e0b", "STEEL_FRAME")
    for ye in (y_brg0, y_brg1):
        _add("SG-XG", [(gxs[0], ye, Ds - float(spec["end_xg_D"])), (gxs[-1], ye, Ds - float(spec["end_xg_D"]))], 20, "#64748b", "STEEL_FRAME")
    for ki in range(int(spec["n_kframes"])):
        yk = y_brg0 + (ki + 1) * (y_brg1 - y_brg0) / (int(spec["n_kframes"]) + 1)
        for bi in range(len(gxs) - 1):
            xm = 0.5 * (gxs[bi] + gxs[bi + 1])
            _add("SG-KF", [(gxs[bi], yk, 160.0), (gxs[bi + 1], yk, 160.0)], 16, "#94a3b8", "STEEL_FRAME")
            _add("SG-KF", [(gxs[bi], yk, 160.0), (xm, yk, Ds - 160.0), (gxs[bi + 1], yk, 160.0)], 16, "#94a3b8", "STEEL_FRAME")

    # Strict 0-Protrusion Containment Audit on BOTH Deck Slab AND NJ Crash Barrier Rebar Marks!
    protrusions = 0
    for mk, g in groups.items():
        if g["layer"] == "STEEL_FRAME":
            continue
        for pl in g["polylines_raw_mm"]:
            for (x, y, z) in pl:
                if y < -1.0 or y > L_s + 1.0 or abs(x) > W * 0.5 + 1.0 or z < Ds - 1.0:
                    protrusions += 1
                elif g["layer"] == "REBAR_CB":
                    if z > Dt + 1.0:
                        dz_v = z - Dt
                        x_in_min = W * 0.5 - _nj_w_at_csg(dz_v)
                        if dz_v > cb_H + 1.0 or abs(x) < x_in_min - 1.0:
                            protrusions += 1
                elif z > Dt + 1.0:
                    protrusions += 1

    # Emit standard Studio-canonical centered `polylines_3d_mm` (Y in [-L_s/2 .. +L_s/2]) alongside `polylines_raw_mm`!
    studio_groups: list[dict[str, Any]] = []
    for mk, g in groups.items():
        s_polys = [[(p[0], round(p[1] - L_s * 0.5, 1), p[2]) for p in poly] for poly in g["polylines_raw_mm"]]
        studio_groups.append({
            "mark": mk,
            "layer": g["layer"],
            "dia_mm": g["dia_mm"],
            "color": g["color"],
            "count": len(s_polys),
            "polylines_3d_mm": s_polys,
            "polylines_raw_mm": g["polylines_raw_mm"],
        })

    return {
        "component_id": "composite_steel_girder",
        "marks_present": list(groups.keys()),
        "total_marks": len(groups),
        "rebar_marks_count": len([k for k in groups if k.startswith("DS-")]),
        "protrusions": protrusions,
        "studio_groups": studio_groups,
    }


# =============================================================================
# SHEET 01: COMPOSITE BRIDGE GAD — ELEVATION, FRAMING PLAN, SUPPORT/MID SECTIONS & BEARINGS
# =============================================================================

def generate_sheet_01_composite_gad(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    n_sp = int(spec["n_spans"])
    n_g = int(spec["n_girders"])
    L_exp = float(spec["L_cc_exp"])
    L_brg = float(spec["L_cc_brg"])
    Ds = float(spec["D_steel"])
    ds = float(spec["deck_t"])
    W = float(spec["deck_w"])

    draw_a1_border_and_titleblock(
        msp,
        title=f"COMPOSITE STEEL PLATE GIRDER BRIDGE — GAD ({n_sp}x{spec['span_m']:g}m · {n_g} GIRDERS)",
        subtitle="ELEVATION (SEC 1-1), TOP FRAMING PLAN, SUPPORT/MIDSPAN SECTIONS (SEC 4-4/5-5) & POT-PTFE BEARINGS",
        dwg_no="AIC/CSG/SH-01",
        scale_txt="1:200 / 1:100 / 1:50",
        sheet_meta=f"M{spec['fck_deck']} DECK · {spec['steel_grade']} · {spec['grade_rebar']} · IRC:22 / IRC:24 / IRC:83-III",
        project_title="COMPOSITE STEEL PLATE GIRDER BRIDGE",
    )

    # --- VIEW 1 (TOP-LEFT): LONGITUDINAL SECTIONAL ELEVATION (SEC 1-1) ---
    ex0, ey0 = 42.0, 442.0
    vis_spans = min(3, n_sp)
    L_vis_tot = vis_spans * L_exp + 2.0 * float(spec["approach_L"])
    sc_e = min(465.0 / L_vis_tot, 34.0 / (Ds + ds + 5500.0))
    app_s = float(spec["approach_L"]) * sc_e
    sp_s = L_exp * sc_e
    ds_s = max(2.8, ds * sc_e)
    d_st_s = max(9.0, Ds * sc_e)
    y_frl = ey0 + 78.0
    y_ds_bot = y_frl - ds_s
    y_st_bot = y_ds_bot - d_st_s

    # Approach slabs left & right
    x_brg_start = ex0 + app_s
    cad_rect(msp, ex0, y_frl - 3.2, app_s, 3.2, layer="CONC_OUTLINE")
    cad_rect(msp, x_brg_start + vis_spans * sp_s, y_frl - 3.2, app_s, 3.2, layer="CONC_OUTLINE")
    # Spans: Deck + Wearing Coat + Crash Barrier + Steel Plate Girder + Vertical Stiffeners + Splice Marks + Substructure
    for si in range(vis_spans):
        sx0 = x_brg_start + si * sp_s
        sx1 = sx0 + sp_s - 0.8
        # Deck + Crash barrier top line
        cad_rect(msp, sx0, y_ds_bot, sx1 - sx0, ds_s, layer="CONC_OUTLINE")
        cad_line(msp, sx0, y_frl + 3.2, sx1, y_frl + 3.2, layer="CONC_OUTLINE")
        # Steel Plate Girder top/bot flanges + web + stiffeners + splices
        cad_rect(msp, sx0 + 1.5, y_st_bot, sx1 - sx0 - 3.0, d_st_s, layer="STEEL_MAIN")
        cad_line(msp, sx0 + 1.5, y_st_bot + 1.2, sx1 - 1.5, y_st_bot + 1.2, layer="STEEL_MAIN")
        cad_line(msp, sx0 + 1.5, y_ds_bot - 1.0, sx1 - 1.5, y_ds_bot - 1.0, layer="STEEL_MAIN")
        n_st_vis = min(14, int(spec["n_panels"]))
        for k in range(1, n_st_vis):
            xx = sx0 + 1.5 + k * (sx1 - sx0 - 3.0) / n_st_vis
            cad_line(msp, xx, y_st_bot + 1.2, xx, y_ds_bot - 1.0, layer="STEEL_STIFF")
        for spx in spec["splice_xs"]:
            xs_m = sx0 + 1.5 + (spx / L_brg) * (sx1 - sx0 - 3.0)
            cad_rect(msp, xs_m - 1.4, y_st_bot + 1.6, 2.8, d_st_s - 2.8, layer="REBAR_MAIN")
        # FIXED / FREE end labels
        cad_text(msp, "FIXED", sx0 + 9.0, y_st_bot - 4.5, h=1.3, layer="TEXT_NOTE")
        cad_text(msp, "FREE", sx1 - 14.0, y_st_bot - 4.5, h=1.3, layer="TEXT_NOTE")
        # Span dim
        cad_dim_h(msp, sx0, sx0 + sp_s, y_frl + 14.0, y_frl + 3.2, f"{int(L_exp)} C/C EXP. JT ({int(L_brg)} C/C BRG)")

    # Substructure supports (Left Abutment, Intermediate Piers, Right Abutment) + Bearing Blocks + Datum Lines (FRL / HFL / Bed Level)
    x_right_end = x_brg_start + vis_spans * sp_s
    # Datum Lines: FRL, HFL, Bed Level across river channel
    cad_line(msp, ex0 - 6.0, y_frl, x_right_end + app_s + 6.0, y_frl, layer="CENTERLINE")
    cad_text(msp, "FRL", ex0 - 8.0, y_frl + 2.2, h=1.40, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_RIGHT)
    y_hfl = y_st_bot - 12.5
    y_bed = y_st_bot - 26.0
    x_lvl_lbl = x_brg_start + sp_s * (1.5 if vis_spans >= 2 else 0.75)
    cad_line(msp, x_brg_start + 5.0, y_hfl, x_right_end - 5.0, y_hfl, layer="CONC_HIDDEN")
    cad_text(msp, "HFL", x_lvl_lbl, y_hfl + 2.2, h=1.35, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_line(msp, x_brg_start - 14.0, y_bed, x_right_end + 14.0, y_bed, layer="CONC_HIDDEN")
    cad_text(msp, "BED LEVEL", x_lvl_lbl, y_bed + 2.2, h=1.35, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)

    p_type_c = str(spec.get("pier_type") or "wall").lower()
    p_cw_c = str(spec.get("pier_wall_cutwater") or "semicircular").lower()
    fp_c = str(spec.get("found_pier") or "pile").lower()
    fa_c = str(spec.get("found_abut") or "pile").lower()
    ftg_prof_c = str(spec.get("footing_profile") or "sloped").lower()
    for idx in range(vis_spans + 1):
        xs_c = x_brg_start + idx * sp_s
        is_abut = idx == 0 or idx == vis_spans
        fk_loc = fa_c if is_abut else fp_c
        lbl_sup = f"A1" if idx == 0 else (f"A2" if idx == vis_spans else f"P{idx}")
        cad_circle(msp, xs_c, y_frl + 24.0, 4.2, layer="TEXT_TITLE")
        cad_text(msp, lbl_sup, xs_c, y_frl + 24.0, h=1.8, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cad_line(msp, xs_c, y_frl + 19.8, xs_c, y_st_bot - (52.0 if fk_loc in ("pile", "well") else 38.0), layer="CENTERLINE")
        # POT-PTFE Bearing Blocks cleanly seated between girder soffit and cap top!
        if idx > 0:
            cad_rect(msp, xs_c - 4.2, y_st_bot - 2.2, 2.8, 2.2, layer="REBAR_MAIN")
        if idx < vis_spans:
            cad_rect(msp, xs_c + 1.4, y_st_bot - 2.2, 2.8, 2.2, layer="REBAR_MAIN")
        # Cap + 3D-Synced Stem + 3D-Synced Foundation (Pile / Well / Open / Raft!)
        cap_w = 10.0 if is_abut else (14.5 if p_type_c == "hammer" else 12.0)
        cad_rect(msp, xs_c - cap_w * 0.5, y_st_bot - 6.7, cap_w, 4.5, layer="CONC_OUTLINE")
        cad_rect(msp, xs_c - 3.6, y_st_bot - 26.0, 7.2, 19.3, layer="CONC_OUTLINE")
        if not is_abut:
            if p_type_c == "wall":
                if p_cw_c != "square":
                    cad_line(msp, xs_c - 1.8, y_st_bot - 26.0, xs_c - 1.8, y_st_bot - 6.7, layer="CONC_HIDDEN")
                    cad_line(msp, xs_c + 1.8, y_st_bot - 26.0, xs_c + 1.8, y_st_bot - 6.7, layer="CONC_HIDDEN")
                cad_text(msp, "WALL", xs_c + 4.4, y_st_bot - 16.5, h=1.15, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT, rot=90.0)
            elif p_type_c == "multi":
                cad_line(msp, xs_c + 4.3, y_st_bot - 26.0, xs_c + 4.3, y_st_bot - 6.7, layer="CONC_HIDDEN")
                cad_text(msp, f"{int(spec.get('pier_n_cols') or 2)}xCOL", xs_c + 5.2, y_st_bot - 16.5, h=1.15, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT, rot=90.0)
            elif p_type_c == "hammer":
                cad_text(msp, "HAMMER", xs_c + 4.4, y_st_bot - 16.5, h=1.15, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT, rot=90.0)
            else:
                cad_text(msp, "1xCOL", xs_c + 4.4, y_st_bot - 16.5, h=1.15, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT, rot=90.0)
        pc_w = 24.0 if is_abut else 16.0
        if fk_loc == "well":
            cad_rect(msp, xs_c - pc_w * 0.55, y_st_bot - 34.0, pc_w * 1.1, 8.0, layer="CONC_OUTLINE")
            cad_rect(msp, xs_c - pc_w * 0.48, y_st_bot - 52.0, pc_w * 0.96, 18.0, layer="CONC_OUTLINE")
            cad_rect(msp, xs_c - pc_w * 0.30, y_st_bot - 50.0, pc_w * 0.60, 16.0, layer="CONC_HIDDEN")
        elif fk_loc in ("open", "raft"):
            if ftg_prof_c == "flat":
                cad_rect(msp, xs_c - pc_w * 0.5, y_st_bot - 34.0, pc_w, 8.0, layer="CONC_OUTLINE")
            else:
                cad_pl(msp, [
                    (xs_c - pc_w * 0.5, y_st_bot - 34.0), (xs_c + pc_w * 0.5, y_st_bot - 34.0),
                    (xs_c + pc_w * 0.5, y_st_bot - 30.0), (xs_c + 4.5, y_st_bot - 26.0),
                    (xs_c - 4.5, y_st_bot - 26.0), (xs_c - pc_w * 0.5, y_st_bot - 30.0),
                ], layer="CONC_OUTLINE", close=True)
            cad_rect(msp, xs_c - pc_w * 0.54, y_st_bot - 35.4, pc_w * 1.08, 1.4, layer="CONC_HIDDEN")
        else:
            cad_rect(msp, xs_c - pc_w * 0.5, y_st_bot - 34.0, pc_w, 8.0, layer="CONC_OUTLINE")
            n_pr = 3 if is_abut else 2
            for pi in range(n_pr):
                px = xs_c - pc_w * 0.36 + pi * (pc_w * 0.72 / max(1, n_pr - 1))
                cad_rect(msp, px - 1.8, y_st_bot - 52.0, 3.6, 18.0, layer="CONC_OUTLINE")

    # Compact girder depth dim ("2100") cleanly shifted above extension line so it NEVER slashes extension lines!
    cad_dim_v(
        msp, y_st_bot, y_ds_bot, x_right_end + app_s + 12.0, x_right_end, f"{int(Ds)}",
        h=1.80, left=False, style="AIC_DIM_SM", outside_shift=(3.6 if d_st_s < 12.0 else 0.0),
    )
    cad_leader_arrow(msp, x_brg_start + sp_s * 0.45, y_st_bot + d_st_s * 0.5, x_brg_start + sp_s * 0.45 + 10.0, y_st_bot - 14.0, x_brg_start + sp_s * 0.45 + 16.0,
                     [f"WELDED STEEL PLATE GIRDER (D = {int(Ds)} mm)", f"{spec['steel_grade']} · VERTICAL STIFFENERS & HSFG SPLICES"], h=1.45)
    cad_title_underlined(msp, f"SECTION 1-1 — LONGITUDINAL ELEVATION ({n_sp}x{spec['span_m']:g}m COMPOSITE BRIDGE)", f"(DECK {int(ds)}mm M{spec['fck_deck']} + {int(spec['wc_t'])}mm WC · 1:200)", ex0 + (vis_spans * sp_s + 2 * app_s) * 0.5, y_st_bot - 60.0, h=1.85)

    # --- VIEW 2 (MID-LEFT): TOP ROADWAY (TOP HALF) & STRUCTURAL STEEL FRAMING PLAN (BOTTOM HALF) ---
    px0, py0 = 42.0, 265.0
    pl_w = min(465.0, vis_spans * sp_s)
    pl_h = min(90.0, W * (pl_w / (vis_spans * L_exp)) * 2.1)
    y_mid = py0 + pl_h * 0.5
    cad_rect(msp, px0, py0, pl_w, pl_h, layer="CONC_OUTLINE")
    cad_line(msp, px0 - 6.0, y_mid, px0 + pl_w + 6.0, y_mid, layer="CENTERLINE")
    # TOP HALF ONLY: True Roadway Plan (Crash barrier kerb, raised footpath edge, lane marking, 50mm strip-seal exp. joints!)
    cb_plan = max(3.5, float(spec["cb_w"]) / W * pl_h)
    cad_line(msp, px0, py0 + pl_h - cb_plan, px0 + pl_w, py0 + pl_h - cb_plan, layer="CONC_OUTLINE")
    if float(spec["fp_w"]) > 100.0:
        fp_plan = max(5.0, float(spec["fp_w"]) / W * pl_h)
        cad_line(msp, px0, py0 + pl_h - cb_plan - fp_plan, px0 + pl_w, py0 + pl_h - cb_plan - fp_plan, layer="CONC_OUTLINE")
        y_lane = y_mid + 0.5 * ((py0 + pl_h - cb_plan - fp_plan) - y_mid)
    else:
        y_lane = y_mid + 0.5 * ((py0 + pl_h - cb_plan) - y_mid)
    cad_line(msp, px0 + 4.0, y_lane, px0 + pl_w - 4.0, y_lane, layer="CENTERLINE")
    # 50mm Strip-Seal Expansion Joints at A1, P1, P2, A2 in top Roadway half!
    for si in range(vis_spans + 1):
        xj = px0 + si * (pl_w / vis_spans)
        if 0 < si < vis_spans:
            cad_line(msp, xj - 0.7, y_mid, xj - 0.7, py0 + pl_h, layer="REBAR_MAIN")
            cad_line(msp, xj + 0.7, y_mid, xj + 0.7, py0 + pl_h, layer="REBAR_MAIN")
        else:
            cad_line(msp, xj + (0.8 if si == 0 else -0.8), y_mid, xj + (0.8 if si == 0 else -0.8), py0 + pl_h, layer="REBAR_MAIN")
    # BOTTOM HALF ONLY: Steel Plate Girders + Cross-Frames strictly bounded BETWEEN outer girder and CL (ZERO overhang into cantilever!)
    bot_gys = [py0 + (0.5 + gx / W) * pl_h for gx in spec["girder_xs"] if gx <= 1.0]
    y_outer_bot = min(bot_gys) if bot_gys else (py0 + 10.0)
    for gy in bot_gys:
        cad_line(msp, px0 + 2.0, gy - 0.5, px0 + pl_w - 2.0, gy - 0.5, layer="STEEL_MAIN")
        cad_line(msp, px0 + 2.0, gy + 0.7, px0 + pl_w - 2.0, gy + 0.7, layer="STEEL_MAIN")
    for si in range(vis_spans):
        sx0 = px0 + si * (pl_w / vis_spans)
        sx1 = sx0 + (pl_w / vis_spans)
        n_cf = int(spec["n_kframes"]) + 2
        for ci in range(n_cf):
            cx = sx0 + 2.5 + ci * (sx1 - sx0 - 5.0) / max(1, n_cf - 1)
            cad_line(msp, cx, y_outer_bot, cx, y_mid, layer="STEEL_STIFF")
    cad_dim_v(msp, py0, py0 + pl_h, px0 - 11.0, px0, f"W = {int(W)}", left=True)
    # Place BOTH half-plan labels in completely open whitespace bands (ZERO cross-frame line strikes!)
    fp_hdr_txt = f"{int(spec.get('foot_count') or 0)}x FOOTPATH + " if int(spec.get("foot_count") or 0) > 0 else ""
    cad_text(msp, f"HALF ROADWAY PLAN (CRASH BARRIERS + {fp_hdr_txt}{int(spec['exp_gap'])}mm STRIP SEAL EXP. JOINT)", px0 + pl_w * 0.5, py0 + pl_h + 4.8, h=1.48, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, f"HALF STEEL FRAMING PLAN ({n_g} GIRDERS @ {int(spec['girder_spacing'])} C/C + 2 END XG + {int(spec['n_kframes'])} K-FRAMES/SPAN)", px0 + pl_w * 0.5, py0 - 4.8, h=1.48, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_title_underlined(msp, "TOP ROADWAY & STRUCTURAL STEEL FRAMING PLAN", "(04 TOP PLAN · SCALE 1:200)", px0 + pl_w * 0.5, py0 - 16.5, h=1.85)

    # --- VIEW 3 (BOTTOM-LEFT): TRANSVERSE CROSS-SECTION AT SUPPORT (SEC 4-4) — STEPPED GIRDERS + HAUNCHES + CL JACK ---
    cx0, cy0 = 46.0, 92.0
    sc_x = min(215.0 / W, 42.0 / (Ds + ds + 1100.0))
    xw = W * sc_x
    xc = cx0 + xw * 0.5
    yd_b = cy0 + 44.0
    yd_t = yd_b + max(4.2, ds * sc_x)
    d_girder_s = max(21.0, Ds * sc_x)
    ys_b_ref = yd_b - d_girder_s
    drop = xw * (float(spec["cross_slope_pct"]) / 100.0)
    dct_c = str(spec.get("deck_camber_type") or "two_way").lower()
    fp_cnt_c = int(spec.get("foot_count") if spec.get("foot_count") is not None else (1 if float(spec["fp_w"]) > 100.0 else 0))
    cb_s = max(5.5, float(spec["cb_w"]) * sc_x)
    xg_d_s = max(11.0, float(spec["end_xg_D"]) * sc_x)

    def _deck_dy_csg(u_frac: float) -> float:
        # u_frac in [0.0 (left edge) .. 1.0 (right edge)]
        if dct_c == "one_way_left":
            return u_frac * drop
        if dct_c == "one_way_right":
            return (1.0 - u_frac) * drop
        # Two-way crowned at u_frac=0.5 (height +0.5*drop at center, 0 at both edges)
        return (0.5 - abs(u_frac - 0.5)) * drop

    def _draw_deck_cb_fp(x0_s: float):
        # 3D-Synced 2-Way OR 1-Way Cambered Deck Slab + Crash Barriers + Footpaths (0 / 1 LEFT / 2 BOTH)!
        if dct_c in ("one_way_left", "one_way_right"):
            cad_pl(msp, [
                (x0_s, yd_b + _deck_dy_csg(0.0)), (x0_s + xw, yd_b + _deck_dy_csg(1.0)),
                (x0_s + xw, yd_t + _deck_dy_csg(1.0)), (x0_s, yd_t + _deck_dy_csg(0.0)),
            ], layer="CONC_OUTLINE", close=True)
        else:
            cad_pl(msp, [
                (x0_s, yd_b), (x0_s + 0.5 * xw, yd_b + 0.5 * drop), (x0_s + xw, yd_b),
                (x0_s + xw, yd_t), (x0_s + 0.5 * xw, yd_t + 0.5 * drop), (x0_s, yd_t),
            ], layer="CONC_OUTLINE", close=True)
        # Left Crash Barrier
        y_l0 = yd_t + _deck_dy_csg(0.0)
        y_l_cb = yd_t + _deck_dy_csg(cb_s / xw)
        cad_pl(msp, [(x0_s, y_l0), (x0_s + cb_s, y_l_cb), (x0_s + cb_s * 0.45, y_l0 + 14.0), (x0_s, y_l0 + 14.0)], layer="CONC_OUTLINE", close=True)
        # Right Crash Barrier
        y_r0 = yd_t + _deck_dy_csg(1.0)
        y_r_cb = yd_t + _deck_dy_csg((xw - cb_s) / xw)
        cad_pl(msp, [(x0_s + xw, y_r0), (x0_s + xw - cb_s, y_r_cb), (x0_s + xw - cb_s * 0.45, y_r0 + 14.0), (x0_s + xw, y_r0 + 14.0)], layer="CONC_OUTLINE", close=True)
        # Canonical Raised Footpath(s): 1 FP = LEFT ONLY, 2 FP = BOTH SIDES, 0 = NONE!
        if fp_cnt_c >= 1 and float(spec["fp_w"]) > 100.0:
            fp_s = float(spec["fp_w"]) * sc_x
            # Left Footpath (always present when fp_cnt_c >= 1)
            xl0, xl1 = x0_s + cb_s, x0_s + cb_s + fp_s
            yl0, yl1 = yd_t + _deck_dy_csg((xl0 - x0_s) / xw), yd_t + _deck_dy_csg((xl1 - x0_s) / xw)
            cad_pl(msp, [(xl0, yl0), (xl1, yl1), (xl1, yl1 + 5.2), (xl0, yl0 + 5.2)], layer="CONC_OUTLINE", close=True)
            for di in range(3):
                xd = xl0 + fp_s * (0.25 + di * 0.25)
                cad_circle(msp, xd, yd_t + _deck_dy_csg((xd - x0_s) / xw) + 2.6, 1.1, layer="CONC_HIDDEN")
            # Right Footpath (ONLY when fp_cnt_c >= 2!)
            if fp_cnt_c >= 2:
                xr0, xr1 = x0_s + xw - cb_s - fp_s, x0_s + xw - cb_s
                yr0, yr1 = yd_t + _deck_dy_csg((xr0 - x0_s) / xw), yd_t + _deck_dy_csg((xr1 - x0_s) / xw)
                cad_pl(msp, [(xr0, yr0), (xr1, yr1), (xr1, yr1 + 5.2), (xr0, yr0 + 5.2)], layer="CONC_OUTLINE", close=True)
                for di in range(3):
                    xd = xr0 + fp_s * (0.25 + di * 0.25)
                    cad_circle(msp, xd, yd_t + _deck_dy_csg((xd - x0_s) / xw) + 2.6, 1.1, layer="CONC_HIDDEN")

    _draw_deck_cb_fp(cx0)
    bf_s = max(7.0, float(spec["bf_bot"]) * sc_x)
    y_cap_top = ys_b_ref - 9.0
    # Compute girder elevations matching exact 2-way or 1-way cross-slope + solid concrete haunches (ZERO air gap!)
    g_elevs_44 = []
    for gx in spec["girder_xs"]:
        xg_x = xc + gx * sc_x
        y_soff = yd_b + _deck_dy_csg((xg_x - cx0) / xw)
        y_tf_top = y_soff - 1.0  # 1.0mm concrete haunch cleanly bridges top flange to sloped soffit!
        y_bf_bot = y_tf_top - d_girder_s
        g_elevs_44.append((xg_x, y_soff, y_tf_top, y_bf_bot))

    jack_arrow_ref = None
    for gi, (xg_x, y_soff, y_tf_top, y_bf_bot) in enumerate(g_elevs_44):
        # Solid Concrete Haunch bridging steel top flange to sloped deck soffit!
        y_soff_l = yd_b + _deck_dy_csg((xg_x - bf_s * 0.50 - cx0) / xw)
        y_soff_r = yd_b + _deck_dy_csg((xg_x + bf_s * 0.50 - cx0) / xw)
        cad_pl(msp, [(xg_x - bf_s * 0.45, y_tf_top), (xg_x + bf_s * 0.45, y_tf_top), (xg_x + bf_s * 0.52, y_soff_r), (xg_x - bf_s * 0.52, y_soff_l)], layer="CONC_OUTLINE", close=True)
        # Stepped I-Girder section
        cad_rect(msp, xg_x - bf_s * 0.5, y_bf_bot, bf_s, 1.8, layer="STEEL_MAIN")
        cad_rect(msp, xg_x - bf_s * 0.45, y_tf_top - 1.6, bf_s * 0.9, 1.6, layer="STEEL_MAIN")
        cad_rect(msp, xg_x - 1.1, y_bf_bot + 1.8, 2.2, (y_tf_top - y_bf_bot) - 3.4, layer="STEEL_MAIN")
        # Headed Shear Studs projecting from top flange into composite deck slab
        for dsx in (-bf_s * 0.28, 0.0, bf_s * 0.28):
            cad_line(msp, xg_x + dsx, y_tf_top, xg_x + dsx, y_soff + 2.8, layer="REBAR_STIRRUP")
        # POT-PTFE Bearing + Stepped Bearing Pedestal seated solidly on flat cap seat!
        cad_rect(msp, xg_x - bf_s * 0.45, y_bf_bot - 4.0, bf_s * 0.9, 4.0, layer="REBAR_MAIN")
        ped_h_cur = max(3.5, (y_bf_bot - 4.0) - y_cap_top)
        cad_rect(msp, xg_x - bf_s * 0.65, y_cap_top, bf_s * 1.3, ped_h_cur, layer="CONC_OUTLINE")
        # End Jacking Cross-Girder to next girder + bolted web connection plates + CL JACK arrows!
        if gi < n_g - 1:
            xg_next, _, y_tf_n, _ = g_elevs_44[gi + 1]
            y_xg_top = min(y_tf_top, y_tf_n) - 2.0
            y_xg_bot = y_xg_top - (xg_d_s - 2.0)
            cad_rect(msp, xg_x + 1.1, y_xg_bot, xg_next - xg_x - 2.2, y_xg_top - y_xg_bot, layer="STEEL_STIFF")
            for bx in (xg_x + 2.6, xg_x + 4.4, xg_next - 4.4, xg_next - 2.6):
                for br in range(5):
                    cad_dot(msp, bx, y_xg_top - 1.4 - br * (y_xg_top - y_xg_bot - 2.8) / 4.0, r=0.4, layer="REBAR_MAIN")
            joff = max(7.5, float(spec["jack_off_mm"]) * sc_x)
            for jx in (xg_x + joff, xg_next - joff):
                cad_line(msp, jx, y_cap_top, jx, y_xg_bot, layer="CENTERLINE")
                cad_pl(msp, [(jx - 1.4, y_xg_bot - 2.8), (jx, y_xg_bot), (jx + 1.4, y_xg_bot - 2.8)], layer="REBAR_MAIN")
                if jack_arrow_ref is None:
                    jack_arrow_ref = (jx, y_xg_bot - 3.2)
    # Abutment/Pier Cap top seat slab
    cad_rect(msp, cx0, y_cap_top - 9.0, xw, 9.0, layer="CONC_OUTLINE")
    if jack_arrow_ref is not None:
        cad_text(msp, f"CL JACK @ {int(spec['jack_off_mm'])}", jack_arrow_ref[0] + 2.0, y_cap_top + 2.2, h=1.35, layer="REBAR_MAIN", align=TextEntityAlignment.MIDDLE_LEFT)
    cad_dim_h(msp, cx0, cx0 + xw, yd_t + drop + 22.0, yd_t + drop + 14.0, f"OVERALL DECK WIDTH = {int(W)} ({n_g} GIRDERS @ {int(spec['girder_spacing'])} C/C)")
    cad_dim_v(msp, ys_b_ref, yd_b, cx0 - 11.0, cx0, f"{int(Ds)}", left=True, style="AIC_DIM_SM")
    cad_title_underlined(msp, f"SECTION 4-4 — TRANSVERSE SECTION AT SUPPORT (BOLTED END XG & CL JACK @ {int(spec['jack_off_mm'])})", "(02 SEC1 · POT-PTFE BEARINGS · 1:100)", xc, cy0 - 8.0, h=1.7)

    # --- VIEW 4 (BOTTOM-MID): TRANSVERSE CROSS-SECTION AT MIDSPAN (STEPPED GIRDERS + HAUNCHES + SHEAR STUDS + FOOTPATH + K-FRAMES!) ---
    mx0, my0 = 296.0, 92.0
    mxc = mx0 + xw * 0.5
    _draw_deck_cb_fp(mx0)
    g_elevs_55 = []
    for gx in spec["girder_xs"]:
        xg_x = mxc + gx * sc_x
        y_soff = yd_b + _deck_dy_csg((xg_x - mx0) / xw)
        y_tf_top = y_soff - 1.0
        y_bf_bot = y_tf_top - d_girder_s
        g_elevs_55.append((xg_x, y_soff, y_tf_top, y_bf_bot))

    for gi, (xg_x, y_soff, y_tf_top, y_bf_bot) in enumerate(g_elevs_55):
        # Solid Concrete Haunch + Stepped I-Girder + Headed Shear Studs (matching Section 4-4!)
        y_soff_l = yd_b + _deck_dy_csg((xg_x - bf_s * 0.50 - mx0) / xw)
        y_soff_r = yd_b + _deck_dy_csg((xg_x + bf_s * 0.50 - mx0) / xw)
        cad_pl(msp, [(xg_x - bf_s * 0.45, y_tf_top), (xg_x + bf_s * 0.45, y_tf_top), (xg_x + bf_s * 0.52, y_soff_r), (xg_x - bf_s * 0.52, y_soff_l)], layer="CONC_OUTLINE", close=True)
        cad_rect(msp, xg_x - bf_s * 0.5, y_bf_bot, bf_s, 1.8, layer="STEEL_MAIN")
        cad_rect(msp, xg_x - bf_s * 0.45, y_tf_top - 1.6, bf_s * 0.9, 1.6, layer="STEEL_MAIN")
        cad_rect(msp, xg_x - 1.1, y_bf_bot + 1.8, 2.2, (y_tf_top - y_bf_bot) - 3.4, layer="STEEL_MAIN")
        for dsx in (-bf_s * 0.28, 0.0, bf_s * 0.28):
            cad_line(msp, xg_x + dsx, y_tf_top, xg_x + dsx, y_soff + 2.8, layer="REBAR_STIRRUP")
        if gi < n_g - 1:
            xg_next, _, y_tf_n, y_bf_n = g_elevs_55[gi + 1]
            xmid = 0.5 * (xg_x + xg_next)
            yt_l, yt_r = y_tf_top - 4.0, y_tf_n - 4.0
            yb_l, yb_r = y_bf_bot + 4.5, y_bf_n + 4.5
            yt_m = 0.5 * (yt_l + yt_r)
            # Intermediate K-Frame Bracing (Top chord + Bottom chord + 2 Diagonals following stepped girders!)
            cad_line(msp, xg_x + 1.1, yt_l, xg_next - 1.1, yt_r, layer="STEEL_STIFF")
            cad_line(msp, xg_x + 1.1, yb_l, xg_next - 1.1, yb_r, layer="STEEL_STIFF")
            cad_line(msp, xg_x + 1.1, yb_l, xmid, yt_m, layer="STEEL_STIFF")
            cad_line(msp, xmid, yt_m, xg_next - 1.1, yb_r, layer="STEEL_STIFF")
    cad_dim_h(msp, g_elevs_55[0][0], g_elevs_55[1][0], ys_b_ref - 10.0, g_elevs_55[0][3], f"{int(spec['girder_spacing'])} C/C")
    cad_title_underlined(msp, "SECTION 5-5 — TRANSVERSE SECTION AT MIDSPAN (K-FRAME BRACING)", f"({spec['kframe_section']} K-FRAMES · {spec['cross_slope_pct']:g}% CROSS-SLOPE · 1:100)", mxc, my0 - 8.0, h=1.7)

    # --- RIGHT COLUMN: POT-PTFE BEARING SCHEDULE (IRC:83 PART-III) + 13 MASTER NOTES (05 FOUND PLAN) ---
    tx0, ty0 = 556.0, 574.0
    col_ws = [46.0, 42.0, 42.0, 128.0]
    tw_t = sum(col_ws)
    cad_rect(msp, tx0, ty0 - 11.0, tw_t, 11.0, layer="TABLE_GRID")
    cad_text(msp, f"POT / POT-PTFE BEARING SCHEDULE (IRC:83 PART-III · {spec['total_bearings_bridge']} NOS)", tx0 + tw_t * 0.5, ty0 - 5.5, h=1.7, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    pc = spec["pot_counts"]
    b_rows = [
        ("TYPE", "QTY/SPAN", "TOTAL", "ARTICULATION FUNCTION"),
        ("POT FIXED (FX)", str(pc["FX"]), str(pc["FX"] * n_sp), "Restrains Long. & Trans. @ Fixed End"),
        ("GUIDED TRANS (TG)", str(pc["TG"]), str(pc["TG"] * n_sp), "Free Trans., Fixed Long. @ Fixed End"),
        ("GUIDED LONG (LG)", str(pc["LG"]), str(pc["LG"] * n_sp), "Free Long., Fixed Trans. @ Free End"),
        ("FREE SLIDING (FR)", str(pc["FR"]), str(pc["FR"] * n_sp), "Free Long. & Trans. @ Free End"),
    ]
    ry = ty0 - 11.0
    for ri, row in enumerate(b_rows):
        rh = 11.0
        cad_rect(msp, tx0, ry - rh, tw_t, rh, layer="TABLE_GRID")
        cx_t = tx0
        for ci, val in enumerate(row):
            if ci > 0:
                cad_line(msp, cx_t, ry, cx_t, ry - rh, layer="TABLE_GRID")
            cad_text(msp, val, cx_t + (3.0 if ci == 3 else col_ws[ci] * 0.5), ry - rh * 0.5, h=1.45, layer="TEXT_TITLE" if ri == 0 else "TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT if ci == 3 else TextEntityAlignment.MIDDLE_CENTER)
            cx_t += col_ws[ci]
        ry -= rh

    # 13 Master Notes from 05 ASTRA FOUNDATION PLAN
    notes = [
        "GENERAL NOTES (IRC:5 / IRC:6 / IRC:22 / IRC:24 / IRC:78 / IRC:83-III):",
        "1. ALL DIMENSIONS IN MM & LEVELS IN METRES. DO NOT SCALE DRAWING.",
        "2. LIVE LOAD: 1 LANE IRC CLASS 70R + 1 LANE CLASS A OR 3 LANES CLASS A.",
        f"3. CONCRETE: DECK SLAB M{spec['fck_deck']}, CRASH BARRIER M{spec['fck_cb']}, SUB/FOUND M{spec['fck_sub']}.",
        f"4. STRUCTURAL STEEL: GRADE {spec['steel_grade']} CONFORMING TO IS:2062.",
        f"5. CLEAR COVER: SUPER {int(spec['cover'])}mm, SUB 50mm, PILE 50mm, PILE CAP 75mm.",
        "6. FOOTPATH DESIGNED FOR 5 kN/sqm LIVE LOAD; 3 UTILITY DUCTS PROVIDED.",
        f"7. TMT REINFORCEMENT: {spec['grade_rebar']} CONFORMING TO IS:1786.",
        f"8. JACKING: CL JACK AT {int(spec['jack_off_mm'])}mm FROM CL BRG BELOW END CROSS-GIRDER.",
        "9. BACKFILL BEHIND ABUTMENTS: SELECTED GRANULAR (C=0, PHI>30 DEG).",
        "10. WEEP HOLES: 100mm DIA @ 1000 C/C STAGGERED (1:20 SLOPE, LWL TO HFL).",
        f"11. {int(spec['wc_t'])}mm WEARING COAT: 15mm MASTIC ASPHALT + 2x25mm AC (MoRTH SEC 500).",
        f"12. EXPANSION JOINT: {int(spec['exp_gap'])}mm STRIP SEAL TYPE (MoRTH CIRCULAR).",
        "13. BEARINGS: POT/PTFE BEARINGS CONFORMING TO IRC:83 (PART-III)-2002.",
        f"14. APPROACH SLAB: {int(spec['approach_L'])}mm LONG x {int(spec['approach_t'])}mm THK M30 OVER 100mm M15 PCC.",
    ]
    ny = ry - 14.0
    for i, ln in enumerate(notes):
        cad_text(msp, ln, tx0, ny - i * 11.2, h=1.6 if i == 0 else 1.38, layer="TEXT_TITLE" if i == 0 else "TEXT_NOTE")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


# =============================================================================
# SHEET 02: COMPOSITE STEEL PLATE GIRDER FABRICATION — ELEVATION, SPLICES, BRACING, STUDS & CAMBER
# =============================================================================

def generate_sheet_02_steel_fabrication(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    L_brg = float(spec["L_cc_brg"])
    Ds = float(spec["D_steel"])
    bf_t, tf_t = float(spec["bf_top"]), float(spec["tf_top"])
    bf_b, tf_b = float(spec["bf_bot"]), float(spec["tf_bot"])
    tw, hw = float(spec["tw"]), float(spec["h_web"])

    draw_a1_border_and_titleblock(
        msp,
        title=f"STEEL PLATE GIRDER FABRICATION — {int(Ds)} DEEP · {spec['steel_grade']} ({spec['span_m']:g}m SPAN)",
        subtitle="HALF-SPAN ELEVATION, I-SECTION, M24 HSFG FIELD SPLICES, END XG, K-BRACING, SHEAR STUDS & PRE-CAMBER",
        dwg_no="AIC/CSG/SH-02",
        scale_txt="1:50 / 1:20 / 1:10",
        sheet_meta=f"STEEL {spec['steel_grade']} ({spec['steel_weights_kg']['total_span_mt']:.2f} MT/SPAN) · M24 HSFG GR.8.8 · IS:2062 / IRC:24",
        project_title="COMPOSITE STEEL PLATE GIRDER BRIDGE",
    )

    # --- VIEW 1 (TOP-LEFT): HALF-SPAN STEEL PLATE GIRDER ELEVATION ---
    ex0, ey0 = 46.0, 446.0
    half_L = L_brg * 0.5
    sc_e = min(465.0 / half_L, 54.0 / Ds)
    ew = half_L * sc_e
    eh = Ds * sc_e
    tf_s = max(2.2, tf_t * sc_e)
    bf_s = max(2.8, tf_b * sc_e)

    # Flanges + Web
    cad_rect(msp, ex0, ey0, ew, bf_s, layer="STEEL_MAIN")
    cad_rect(msp, ex0, ey0 + eh - tf_s, ew, tf_s, layer="STEEL_MAIN")
    cad_rect(msp, ex0, ey0 + bf_s, ew, eh - tf_s - bf_s, layer="STEEL_MAIN")
    # Centerline of Bearing (left) & Centerline of Span (right)
    cad_line(msp, ex0 + 12.0, ey0 - 10.0, ex0 + 12.0, ey0 + eh + 14.0, layer="CENTERLINE")
    cad_line(msp, ex0 + ew, ey0 - 10.0, ex0 + ew, ey0 + eh + 14.0, layer="CENTERLINE")
    cad_text(msp, "CL BEARING", ex0 + 12.0, ey0 + eh + 18.0, h=1.6, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "CL SPAN (SYM.)", ex0 + ew, ey0 + eh + 18.0, h=1.6, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    # Bearing Stiffeners (4 Nos at Bearing)
    for bdx in (-3.0, 3.0):
        cad_rect(msp, ex0 + 12.0 + bdx - 0.9, ey0 + bf_s, 1.8, eh - tf_s - bf_s, layer="REBAR_MAIN")
    # Intermediate Vertical Stiffeners @ panel_L
    n_half_p = max(4, int(spec["n_panels"]) // 2)
    panel_w_sc = (ew - 12.0) / float(n_half_p)
    for pi in range(1, n_half_p):
        px = ex0 + 12.0 + pi * panel_w_sc
        cad_line(msp, px, ey0 + bf_s, px, ey0 + eh - tf_s, layer="STEEL_STIFF")
        cad_line(msp, px + 1.2, ey0 + bf_s, px + 1.2, ey0 + eh - tf_s, layer="STEEL_STIFF")
    # Bolted Field Splice placed STRICTLY at mid-bay panel center (ZERO stiffener clash!)
    spx_h = ex0 + 12.0 + (float(spec["splice_xs"][0]) / half_L) * (ew - 12.0)
    sp_web_hw = min(8.0, panel_w_sc * 0.28)
    sp_flg_hw = min(9.5, panel_w_sc * 0.34)
    has_splice = spx_h < ex0 + ew - 14.0
    if has_splice:
        cad_rect(msp, spx_h - sp_web_hw, ey0 + bf_s + 2.0, 2.0 * sp_web_hw, eh - tf_s - bf_s - 4.0, layer="REBAR_MAIN")
        cad_rect(msp, spx_h - sp_flg_hw, ey0 - 2.0, 2.0 * sp_flg_hw, 2.0, layer="REBAR_MAIN")
        cad_rect(msp, spx_h - sp_flg_hw, ey0 + eh, 2.0 * sp_flg_hw, 2.0, layer="REBAR_MAIN")
        cad_leader_arrow(msp, spx_h, ey0 + eh + 2.0, spx_h + 14.0, ey0 + eh + 14.0, spx_h + 22.0,
                         [f"HSFG BOLTED FIELD SPLICE @ {int(spec['splice_xs'][0])}mm (MID-BAY)", f"M24 GR. 8.8 ({int(spec['web_bolt_rows'])} ROWS WEB)"], h=1.45)
    # Zoned Headed Shear Studs along Top Flange — SKIP inside flange splice cover plate zone!
    for si in range(36):
        sx = ex0 + 14.0 + si * (ew - 18.0) / 35.0
        if has_splice and abs(sx - spx_h) <= (sp_flg_hw + 2.0):
            continue
        if si < 18 or si % 2 == 0:
            cad_line(msp, sx, ey0 + eh, sx, ey0 + eh + 3.6, layer="REBAR_STIRRUP")
            cad_dot(msp, sx, ey0 + eh + 3.6, r=0.55, layer="REBAR_STIRRUP")

    cad_dim_h(msp, ex0 + 12.0, ex0 + ew, ey0 - 15.0, ey0, f"HALF EFF. SPAN = {int(half_L)} ({n_half_p} PANELS @ {int(round(spec['panel_L']))})", h=2.3)
    cad_dim_v(msp, ey0, ey0 + eh, ex0 - 12.0, ex0, f"D_STEEL = {int(Ds)}", h=2.3, left=True)
    cad_title_underlined(msp, "HALF-SPAN ELEVATION OF WELDED STEEL PLATE GIRDER", f"(END STUDS @ {spec['stud_pitch_end']} · MID @ {spec['stud_pitch_mid']} C/C · 1:50)", ex0 + ew * 0.5, ey0 - 29.0, h=1.85)

    # --- VIEW 2 (MID-LEFT): ENLARGED GIRDER CROSS-SECTION (1:15 — TRUE SCALED WEB & 200x14 STIFFENERS!) ---
    gx0, gy0 = 96.0, 240.0
    sc_g = min(56.0 / bf_b, 128.0 / Ds)
    gh = Ds * sc_g
    gtw = max(1.0, tw * sc_g)  # True scaled web thickness (16mm -> ~1.0mm, not inflated!)
    gbt = bf_t * sc_g
    gbb = bf_b * sc_g
    gtft = max(2.2, tf_t * sc_g)
    gtfb = max(2.6, tf_b * sc_g)
    cad_rect(msp, gx0 - gbb * 0.5, gy0, gbb, gtfb, layer="STEEL_MAIN")
    cad_rect(msp, gx0 - gbt * 0.5, gy0 + gh - gtft, gbt, gtft, layer="STEEL_MAIN")
    cad_rect(msp, gx0 - gtw * 0.5, gy0 + gtfb, gtw, gh - gtft - gtfb, layer="STEEL_MAIN")
    # Accurately scaled 200x14 web stiffeners each side of 16mm web (total 416mm inside 500mm top flange!)
    sw_s = min(float(spec["stiff_int_w"]) * sc_g, (gbt - gtw) * 0.5 - 1.2)
    cad_rect(msp, gx0 - gtw * 0.5 - sw_s, gy0 + gtfb, sw_s, gh - gtft - gtfb, layer="STEEL_STIFF")
    cad_rect(msp, gx0 + gtw * 0.5, gy0 + gtfb, sw_s, gh - gtft - gtfb, layer="STEEL_STIFF")
    # 3 Headed Shear Studs on top flange
    for si in range(int(spec["studs_per_row"])):
        sx = gx0 - gbt * 0.32 + si * (gbt * 0.64 / max(1, int(spec["studs_per_row"]) - 1))
        cad_line(msp, sx, gy0 + gh, sx, gy0 + gh + 9.0, layer="REBAR_MAIN")
        cad_rect(msp, sx - 1.3, gy0 + gh + 8.5, 2.6, 1.4, layer="REBAR_MAIN")
    cad_dim_h(msp, gx0 - gbt * 0.5, gx0 + gbt * 0.5, gy0 + gh + 20.0, gy0 + gh, f"TF {int(bf_t)}x{int(tf_t)}")
    cad_dim_h(msp, gx0 - gbb * 0.5, gx0 + gbb * 0.5, gy0 - 12.0, gy0, f"BF {int(bf_b)}x{int(tf_b)}")
    cad_dim_v(msp, gy0, gy0 + gh, gx0 - gbb * 0.5 - 15.0, gx0 - gbb * 0.5, f"{int(Ds)}", h=2.25, left=True)
    cad_leader_arrow(msp, gx0 + gtw * 0.5 + sw_s, gy0 + gh * 0.55, gx0 + gbb * 0.5 + 14.0, gy0 + gh * 0.55 + 6.0, gx0 + gbb * 0.5 + 20.0,
                     [f"WEB PLATE {int(hw)}x{int(tw)}", "8mm CONT. SAW FILLET WELD", f"STIFF. 2 NOS {int(spec['stiff_int_w'])}x{spec['stiff_int_t']} (OUTSTAND)"], h=1.45)
    cad_title_underlined(msp, "ENLARGED I-GIRDER SECTION", "(SCALE 1:15)", gx0, gy0 - 25.0, h=1.75)

    # --- VIEW 3 (MID-CENTER): ENLARGED BOLTED FIELD SPLICE (ALL 22 BOLT ROWS + WEB/FLANGE EXTENSIONS + PITCH/GAUGE/EDGE DIMS!) ---
    sx0, sy0 = 278.0, 238.0
    sw_sp = 54.0
    sh_sp = 116.0
    ext_w = 16.0
    # Girder flanges & web extending left/right behind splice plates with jagged cut ends (no floating flanges!)
    cad_rect(msp, sx0 - sw_sp * 0.5 - ext_w, sy0 + sh_sp + 1.5, sw_sp + 2.0 * ext_w, 4.5, layer="STEEL_MAIN")
    cad_rect(msp, sx0 - sw_sp * 0.5 - ext_w, sy0 - 6.0, sw_sp + 2.0 * ext_w, 4.5, layer="STEEL_MAIN")
    cad_line(msp, sx0 - sw_sp * 0.5 - ext_w, sy0 - 1.5, sx0 + sw_sp * 0.5 + ext_w, sy0 - 1.5, layer="STEEL_MAIN")
    cad_line(msp, sx0 - sw_sp * 0.5 - ext_w, sy0 + sh_sp + 1.5, sx0 + sw_sp * 0.5 + ext_w, sy0 + sh_sp + 1.5, layer="STEEL_MAIN")
    cad_jagged_break_line(msp, sx0 - sw_sp * 0.5 - ext_w, sy0 - 6.0, sx0 - sw_sp * 0.5 - ext_w, sy0 + sh_sp + 6.0, layer="STEEL_MAIN")
    cad_jagged_break_line(msp, sx0 + sw_sp * 0.5 + ext_w, sy0 - 6.0, sx0 + sw_sp * 0.5 + ext_w, sy0 + sh_sp + 6.0, layer="STEEL_MAIN")
    # Outer Flange Cover Splice Plates (top & bottom) + Web Splice Plates (2 Nos)
    cad_rect(msp, sx0 - sw_sp * 0.5 - 5.0, sy0 + sh_sp + 6.0, sw_sp + 10.0, 2.8, layer="REBAR_MAIN")
    cad_rect(msp, sx0 - sw_sp * 0.5 - 5.0, sy0 - 8.8, sw_sp + 10.0, 2.8, layer="REBAR_MAIN")
    cad_rect(msp, sx0 - sw_sp * 0.5, sy0, sw_sp, sh_sp, layer="REBAR_MAIN")
    cad_line(msp, sx0, sy0 - 11.0, sx0, sy0 + sh_sp + 11.0, layer="CENTERLINE")
    # Draw ALL dynamic web_bolt_rows (e.g. 22 rows!) x 6 columns (3 each side)
    n_br_vis = int(spec["web_bolt_rows"])
    pitch_vis = (sh_sp - 8.0) / max(1, n_br_vis - 1)
    r_bolt = max(0.85, min(1.30, pitch_vis * 0.32))
    col_offs = (-20.0, -13.0, -6.0, 6.0, 13.0, 20.0)
    for c_off in col_offs:
        for r_i in range(n_br_vis):
            by = sy0 + 4.0 + r_i * pitch_vis
            cad_circle(msp, sx0 + c_off, by, r_bolt, layer="REBAR_MAIN")
    cad_dim_h(msp, sx0 - sw_sp * 0.5, sx0 + sw_sp * 0.5, sy0 - 17.0, sy0 - 8.8, f"WEB SPLICE = {spec['web_splice_w']}")
    cad_dim_v(msp, sy0, sy0 + sh_sp, sx0 + sw_sp * 0.5 + ext_w + 9.0, sx0 + sw_sp * 0.5, f"{int(spec['web_splice_h'])}", left=False, style="AIC_DIM_SM")
    cad_text(msp, f"{n_br_vis} ROWS @ 85 PITCH · 70 GAUGE · 50 EDGE (M24 HSFG)", sx0, sy0 + sh_sp + 14.5, h=1.35, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_title_underlined(msp, "BOLTED FIELD SPLICE (M24 HSFG GR. 8.8)", f"(2 WEB PL {spec['web_splice_w']}x{int(spec['web_splice_h'])}x{spec['web_splice_t']} · {n_br_vis}x6 BOLTS · SA 2.5)", sx0, sy0 - 29.0, h=1.7)

    # Flange Splice Plan (to the right of Splice Elevation)
    fpx, fpy = 398.0, 276.0
    cad_rect(msp, fpx, fpy, 68.0, 44.0, layer="REBAR_MAIN")
    cad_line(msp, fpx + 34.0, fpy - 5.0, fpx + 34.0, fpy + 49.0, layer="CENTERLINE")
    for c_off in (7.0, 15.0, 23.0, 45.0, 53.0, 61.0):
        for r_off in (7.0, 15.0, 29.0, 37.0):
            cad_circle(msp, fpx + c_off, fpy + r_off, 1.4, layer="REBAR_MAIN")
    cad_dim_h(msp, fpx, fpx + 68.0, fpy + 54.0, fpy + 44.0, f"FLG SPLICE L = {spec['flg_splice_L']}")
    cad_dim_v(msp, fpy, fpy + 44.0, fpx + 78.0, fpx + 68.0, f"{int(bf_b)}", left=False, style="AIC_DIM_SM")
    cad_title_underlined(msp, "FLANGE SPLICE PLAN (4x6 M24 HSFG)", "(OUTER + INNER COVER PLATES)", fpx + 34.0, fpy - 12.0, h=1.6)

    # --- VIEW 4 (BOTTOM-LEFT): HEADED SHEAR STUD DETAIL (IRC:22) ---
    stx, sty = 58.0, 96.0
    cad_rect(msp, stx, sty, 74.0, 10.0, layer="STEEL_MAIN")
    for k in range(int(spec["studs_per_row"])):
        xx = stx + 15.0 + k * (44.0 / max(1, int(spec["studs_per_row"]) - 1))
        cad_rect(msp, xx - 2.6, sty + 10.0, 5.2, 34.0, layer="REBAR_MAIN")
        cad_rect(msp, xx - 5.0, sty + 44.0, 10.0, 4.0, layer="REBAR_MAIN")
    cad_dim_v(msp, sty + 10.0, sty + 48.0, stx - 10.0, stx, f"H={spec['stud_h']}", left=True, style="AIC_DIM_SM")
    cad_dim_h(msp, stx, stx + 74.0, sty - 11.0, sty, f"TF = {int(bf_t)} ({spec['studs_per_row']}x{spec['stud_dia']} DIA STUDS)")
    cad_title_underlined(msp, "HEADED SHEAR CONNECTOR (IRC:22)", f"({spec['stud_dia']} DIA x {spec['stud_h']} STUDS · {spec['total_studs_span']} NOS/SPAN)", stx + 37.0, sty - 23.0, h=1.65)

    # --- VIEW 5 (BOTTOM-MID): SHOP PRE-CAMBER PARABOLIC DIAGRAM & TABLE ---
    cmx, cmy = 216.0, 132.0
    cm_w = 185.0
    cad_line(msp, cmx, cmy, cmx + cm_w, cmy, layer="CENTERLINE")
    pts_cam = [(cmx + i * cm_w / 20.0, cmy + 26.0 * (1.0 - ((i - 10.0) / 10.0) ** 2)) for i in range(21)]
    cad_pl(msp, pts_cam, layer="REBAR_MAIN")
    cad_text(msp, f"MAX CAMBER = {spec['camber_mid_mm']} mm AT MIDSPAN", cmx + cm_w * 0.5, cmy + 32.0, h=1.65, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    ty_c = cmy - 6.0
    c_ws = [44.0, 62.0, 79.0]
    for ri, row in enumerate([("STATION", "DIST (mm)", "CAMBER (mm)")] + [(s, str(int(d)), f"{c:.1f}") for s, d, c in spec["camber_table"]]):
        rh = 8.2
        cad_rect(msp, cmx, ty_c - rh, sum(c_ws), rh, layer="TABLE_GRID")
        cx_c = cmx
        for ci, v in enumerate(row):
            if ci > 0:
                cad_line(msp, cx_c, ty_c, cx_c, ty_c - rh, layer="TABLE_GRID")
            cad_text(msp, v, cx_c + c_ws[ci] * 0.5, ty_c - rh * 0.5, h=1.35, layer="TEXT_TITLE" if ri == 0 else "TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
            cx_c += c_ws[ci]
        ty_c -= rh
    cad_title_underlined(msp, "PARABOLIC SHOP PRE-CAMBER DIAGRAM & TABLE", "(DEAD LOAD + SIDL CAMBER · NTS)", cmx + cm_w * 0.5, ty_c - 9.0, h=1.65)

    # --- VIEW 6 (BOTTOM-RIGHT): END JACKING CROSS-GIRDER & K-FRAME GUSSET DETAILS ---
    # 6A: End Jacking Cross-Girder Bolted Web Connection
    xga_x, xga_y = 448.0, 100.0
    cad_rect(msp, xga_x, xga_y, 16.0, 96.0, layer="STEEL_MAIN")  # Main girder web/stiffener
    cad_rect(msp, xga_x + 16.0, xga_y + 28.0, 112.0, 62.0, layer="STEEL_STIFF")  # End XG I-section
    cad_line(msp, xga_x + 16.0, xga_y + 34.0, xga_x + 128.0, xga_y + 34.0, layer="STEEL_MAIN")
    cad_line(msp, xga_x + 16.0, xga_y + 84.0, xga_x + 128.0, xga_y + 84.0, layer="STEEL_MAIN")
    cad_rect(msp, xga_x + 16.0, xga_y + 30.0, 14.0, 58.0, layer="REBAR_MAIN")  # Bolted double-angle / end plate
    for br in range(6):
        by_xg = xga_y + 36.0 + br * 9.2
        cad_circle(msp, xga_x + 20.5, by_xg, 1.15, layer="REBAR_MAIN")
        cad_circle(msp, xga_x + 26.5, by_xg, 1.15, layer="REBAR_MAIN")
    # CL JACK upward arrow below End XG bottom flange!
    jx_det = xga_x + 56.0
    cad_line(msp, jx_det, xga_y + 4.0, jx_det, xga_y + 28.0, layer="CENTERLINE")
    cad_pl(msp, [(jx_det - 2.6, xga_y + 22.0), (jx_det, xga_y + 28.0), (jx_det + 2.6, xga_y + 22.0)], layer="REBAR_MAIN")
    cad_text(msp, f"CL JACK @ {int(spec['jack_off_mm'])}mm", jx_det + 4.0, xga_y + 12.0, h=1.40, layer="REBAR_MAIN")
    cad_dim_v(msp, xga_y + 28.0, xga_y + 90.0, xga_x + 138.0, xga_x + 128.0, f"D={int(spec['end_xg_D'])}", h=1.85, left=False, style="AIC_DIM_SM")
    cad_title_underlined(msp, "END JACKING CROSS-GIRDER DETAIL", "(M24 HSFG DOUBLE ANGLE · 1:20)", xga_x + 68.0, xga_y - 12.0, h=1.55)

    # 6B: Intermediate K-Frame Gusset & Bracing Detail (synced to spec['kframe_section'] = ISA 150x150x12!)
    kfx, kfy = 626.0, 100.0
    kf_w, kf_h = 162.0, 96.0
    cad_rect(msp, kfx, kfy, 8.0, kf_h, layer="STEEL_MAIN")
    cad_rect(msp, kfx + kf_w - 8.0, kfy, 8.0, kf_h, layer="STEEL_MAIN")
    # 12mm Gusset plates at top-mid, bottom-left, bottom-right
    cad_pl(msp, [(kfx + 8.0, kfy + 10.0), (kfx + 28.0, kfy + 10.0), (kfx + 28.0, kfy + 26.0), (kfx + 8.0, kfy + 32.0)], layer="REBAR_MAIN", close=True)
    cad_pl(msp, [(kfx + kf_w - 8.0, kfy + 10.0), (kfx + kf_w - 28.0, kfy + 10.0), (kfx + kf_w - 28.0, kfy + 26.0), (kfx + kf_w - 8.0, kfy + 32.0)], layer="REBAR_MAIN", close=True)
    cad_pl(msp, [(kfx + kf_w * 0.5 - 16.0, kfy + kf_h - 10.0), (kfx + kf_w * 0.5 + 16.0, kfy + kf_h - 10.0), (kfx + kf_w * 0.5 + 10.0, kfy + kf_h - 28.0), (kfx + kf_w * 0.5 - 10.0, kfy + kf_h - 28.0)], layer="REBAR_MAIN", close=True)
    # Top chord, Bottom chord, and 2 K-Frame diagonals (double lines!)
    for dy_c in (-1.5, 1.5):
        cad_line(msp, kfx + 8.0, kfy + kf_h - 16.0 + dy_c, kfx + kf_w - 8.0, kfy + kf_h - 16.0 + dy_c, layer="STEEL_STIFF")
        cad_line(msp, kfx + 8.0, kfy + 18.0 + dy_c, kfx + kf_w - 8.0, kfy + 18.0 + dy_c, layer="STEEL_STIFF")
    cad_line(msp, kfx + 14.0, kfy + 18.0, kfx + kf_w * 0.5, kfy + kf_h - 16.0, layer="STEEL_STIFF")
    cad_line(msp, kfx + 18.0, kfy + 18.0, kfx + kf_w * 0.5 + 4.0, kfy + kf_h - 16.0, layer="STEEL_STIFF")
    cad_line(msp, kfx + kf_w - 14.0, kfy + 18.0, kfx + kf_w * 0.5, kfy + kf_h - 16.0, layer="STEEL_STIFF")
    cad_line(msp, kfx + kf_w - 18.0, kfy + 18.0, kfx + kf_w * 0.5 - 4.0, kfy + kf_h - 16.0, layer="STEEL_STIFF")
    # M20 HSFG bolt dots on gussets
    for bx_g in (kfx + 15.0, kfx + 21.0, kfx + kf_w - 21.0, kfx + kf_w - 15.0):
        cad_circle(msp, bx_g, kfy + 18.0, 1.0, layer="REBAR_MAIN")
        cad_circle(msp, bx_g, kfy + 23.0, 1.0, layer="REBAR_MAIN")
    cad_text(msp, f"{spec['kframe_section']} + 12mm GUSSET (M20 HSFG)", kfx + kf_w * 0.5, kfy + kf_h + 6.0, h=1.40, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_title_underlined(msp, "K-FRAME BRACING & GUSSET DETAIL", f"({spec['kframe_section']} · BAY {int(spec['girder_spacing'])} C/C · 1:25)", kfx + kf_w * 0.5, kfy - 12.0, h=1.55)

    # --- RIGHT SIDE: STRUCTURAL STEEL FABRICATION SCHEDULE & WEIGHT SUMMARY ---
    sw = spec["steel_weights_kg"]
    fab_rows = [
        ("COMPONENT / PLATE", "SECTION / SPEC", "QTY/SPAN", "WT (kg)"),
        ("1. Main Top Flanges", f"{int(bf_t)} x {int(tf_t)} mm ({spec['steel_grade']})", f"{int(spec['n_girders'])} Nos", f"{sw['top_flanges']:,.1f}"),
        ("2. Main Bottom Flanges", f"{int(bf_b)} x {int(tf_b)} mm ({spec['steel_grade']})", f"{int(spec['n_girders'])} Nos", f"{sw['bottom_flanges']:,.1f}"),
        ("3. Main Web Plates", f"{int(hw)} x {int(tw)} mm (SAW 8mm)", f"{int(spec['n_girders'])} Nos", f"{sw['webs']:,.1f}"),
        ("4. Brg & Int Stiffeners", f"{int(spec['stiff_brg_w'])}x{spec['stiff_brg_t']} / {int(spec['stiff_int_w'])}x{spec['stiff_int_t']}", f"{int(spec['n_panels'])} Panels", f"{sw['stiffeners']:,.1f}"),
        ("5. End Jacking X-Girders", f"D={int(spec['end_xg_D'])}, TF/BF {int(spec['end_xg_bf'])}x{int(spec['end_xg_tf'])}", f"2x{int(spec['n_girders'])-1} Bays", f"{sw['end_jacking_xg']:,.1f}"),
        ("6. Int. K-Frame Bracing", f"{spec['kframe_section']} + 12mm Gusset", f"{int(spec['n_kframes'])}x{int(spec['n_girders'])-1} Frames", f"{sw['int_k_frames']:,.1f}"),
        ("7. HSFG Field Splices", f"M24 Gr.8.8, Pl {spec['web_splice_w']}x{int(spec['web_splice_h'])}x{spec['web_splice_t']}", f"{int(spec['n_splices'])*int(spec['n_girders'])} Jts", f"{sw['field_splices']:,.1f}"),
        ("8. Shear Studs (IRC:22)", f"{spec['stud_dia']} DIA x {spec['stud_h']}mm ({spec['studs_per_row']}/row)", f"{spec['total_studs_span']} Nos", f"{sw['shear_studs']:,.1f}"),
        ("TOTAL STRUCTURAL STEEL", f"1 SPAN ({spec['span_m']:g}m · {int(spec['n_girders'])} GIRDERS)", f"{sw['total_span_mt']:.2f} MT", f"{sw['total_span_kg']:,.1f}"),
    ]
    fx0, fy0 = 540.0, 574.0
    f_ws = [78.0, 106.0, 44.0, 48.0]
    ftw = sum(f_ws)
    cad_rect(msp, fx0, fy0 - 11.0, ftw, 11.0, layer="TABLE_GRID")
    cad_text(msp, "STRUCTURAL STEEL FABRICATION & WEIGHT SCHEDULE (PER SPAN)", fx0 + ftw * 0.5, fy0 - 5.5, h=1.7, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    ry = fy0 - 11.0
    for ri, row in enumerate(fab_rows):
        rh = 13.5 if ri > 0 else 11.0
        cad_rect(msp, fx0, ry - rh, ftw, rh, layer="TABLE_GRID")
        cx_f = fx0
        for ci, val in enumerate(row):
            if ci > 0:
                cad_line(msp, cx_f, ry, cx_f, ry - rh, layer="TABLE_GRID")
            cad_text(msp, val, cx_f + (3.0 if ci < 2 else f_ws[ci] * 0.5), ry - rh * 0.5, h=1.42 if ri in (0, len(fab_rows) - 1) else 1.35,
                     layer="TEXT_TITLE" if ri in (0, len(fab_rows) - 1) else "TEXT_NOTE",
                     align=TextEntityAlignment.MIDDLE_LEFT if ci < 2 else TextEntityAlignment.MIDDLE_CENTER)
            cx_f += f_ws[ci]
        ry -= rh

    fab_notes = [
        "STEEL FABRICATION & ERECTION NOTES (IRC:24 / IS:2062 / IS:4000):",
        "1. ALL FLANGE-TO-WEB WELDS: 8mm CONTINUOUS SUBMERGED ARC WELD (SAW).",
        "2. 100% RADIOGRAPHIC / ULTRASONIC TESTING ON FLANGE BUTT WELDS.",
        "3. SPLICE FAYING SURFACES: GRIT-BLASTED TO SA 2.5 (SLIP FACTOR >= 0.50).",
        "4. TIGHTEN M24 HSFG GR. 8.8 BOLTS IN 26mm HOLES BY PART-TURN / DTI (IS:4000).",
        "5. PROTECTIVE COATING: ZINC-RICH EPOXY PRIMER + MIO + POLYURETHANE TOP COAT.",
        "6. SHOP TRIAL ASSEMBLY MANDATORY BEFORE DISPATCH TO BRIDGE SITE.",
        "7. DECK CONCRETING SEQUENCE: CAST MID-SPAN SEGMENTS BEFORE SUPPORT ZONES.",
    ]
    for i, ln in enumerate(fab_notes):
        cad_text(msp, ln, fx0, ry - 14.0 - i * 11.5, h=1.55 if i == 0 else 1.35, layer="TEXT_TITLE" if i == 0 else "TEXT_NOTE")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


# =============================================================================
# SHEET 03: COMPOSITE RCC DECK SLAB & M40 CRASH BARRIER REINFORCEMENT (18 MARKS 1..15)
# =============================================================================

def generate_sheet_03_composite_deck_rebar(spec: dict[str, Any], out_path: Path) -> dict[str, Any]:
    doc, msp = new_consultant_dxf()
    W = float(spec["deck_w"])
    ds = float(spec["deck_t"])
    L_s = float(spec["L_slab"])
    n_g = int(spec["n_girders"])
    db = spec["deck_bars"]

    draw_a1_border_and_titleblock(
        msp,
        title=f"COMPOSITE RCC DECK SLAB & M40 CRASH BARRIER REINF. ({int(W)} W x {int(ds)} THK)",
        subtitle="SEC B-B OVER STEEL GIRDERS, HALF TOP/BOTTOM PLAN, SEC D-D, M40 CRASH BARRIER & 18-MARK SCHEDULE",
        dwg_no="AIC/CSG/SH-03",
        scale_txt="1:75 / 1:50 / 1:25",
        sheet_meta=f"M{spec['fck_deck']} DECK / M{spec['fck_cb']} CB · {spec['grade_rebar']} · COVER {int(spec['cover'])}mm · IS:2502 / IRC:112",
        project_title="COMPOSITE STEEL PLATE GIRDER BRIDGE",
    )

    # --- VIEW 1 (TOP-LEFT): SECTION B-B — TRANSVERSE COMPOSITE DECK SLAB ON STEEL GIRDERS (3D-SYNCED 2-WAY / 1-WAY CAMBER!) ---
    bx0, by0 = 46.0, 488.0
    sc_b = min(350.0 / W, 24.0 / ds)
    bw = W * sc_b
    bh = max(14.0, ds * sc_b)
    bxc = bx0 + bw * 0.5
    dct_b = str(spec.get("deck_camber_type") or "two_way").lower()
    slope_b = float(spec["cross_slope_pct"]) / 100.0
    drop_b = bw * slope_b

    def _y_soff_b(x_p: float) -> float:
        if dct_b == "one_way_left":
            return by0 + ((x_p - bx0) / max(1.0, bw)) * drop_b
        if dct_b == "one_way_right":
            return by0 + ((bx0 + bw - x_p) / max(1.0, bw)) * drop_b
        # Two-way symmetric crown peaking at center bxc
        return by0 + (0.5 * bw - abs(x_p - bxc)) * slope_b

    y_top_max_b = max(_y_soff_b(bx0), _y_soff_b(bxc), _y_soff_b(bx0 + bw)) + bh
    if dct_b == "two_way":
        cad_pl(msp, [
            (bx0, _y_soff_b(bx0)), (bxc, _y_soff_b(bxc)), (bx0 + bw, _y_soff_b(bx0 + bw)),
            (bx0 + bw, _y_soff_b(bx0 + bw) + bh), (bxc, _y_soff_b(bxc) + bh), (bx0, _y_soff_b(bx0) + bh),
        ], layer="CONC_OUTLINE", close=True)
    else:
        cad_pl(msp, [
            (bx0, _y_soff_b(bx0)), (bx0 + bw, _y_soff_b(bx0 + bw)),
            (bx0 + bw, _y_soff_b(bx0 + bw) + bh), (bx0, _y_soff_b(bx0) + bh),
        ], layer="CONC_OUTLINE", close=True)
    # Steel Girder Top Flange & Web stubs seated FLUSH below sloped slab soffit via concrete haunch (ZERO flange cutting slab, ZERO air gap!)
    g_b_coords = []
    for gx in spec["girder_xs"]:
        xx = bxc + gx * sc_b
        y_l = _y_soff_b(xx)
        y_fl_top = min(_y_soff_b(xx - 8.0), _y_soff_b(xx + 8.0)) - 0.6
        g_b_coords.append((xx, y_l))
        # Mortar/concrete haunch cushion connecting horizontal steel flange top flush to sloped slab soffit
        cad_pl(msp, [
            (xx - 8.0, y_fl_top), (xx + 8.0, y_fl_top),
            (xx + 8.0, _y_soff_b(xx + 8.0)), (xx - 8.0, _y_soff_b(xx - 8.0)),
        ], layer="CONC_OUTLINE", close=True)
        cad_rect(msp, xx - 8.0, y_fl_top - 2.2, 16.0, 2.2, layer="STEEL_MAIN")
        cad_rect(msp, xx - 1.4, y_fl_top - 18.0, 2.8, 15.8, layer="STEEL_MAIN")
        # Headed Shear Studs over every steel top flange projecting cleanly into deck concrete!
        for dsx in (-4.8, 0.0, 4.8):
            cad_line(msp, xx + dsx, y_fl_top, xx + dsx, y_l + 6.5, layer="STEEL_STIFF")
            cad_dot(msp, xx + dsx, y_l + 6.5, r=0.50, layer="STEEL_STIFF")
        # V-Haunch tie bar (6) over girder flange
        cad_pl(msp, [(xx - 14.0, _y_soff_b(xx - 14.0) + bh - 3.5), (xx, y_l + 2.5), (xx + 14.0, _y_soff_b(xx + 14.0) + bh - 3.5)], layer="REBAR_STIRRUP")
        for d3x in (-5.0, -1.8, 1.8, 5.0):
            cad_dot(msp, xx + d3x, _y_soff_b(xx + d3x) + 3.2, r=0.70, layer="REBAR_MAIN")
    # Main Transverse Top Bar (1: U-Down), Extra Cantilever Top Bar (1a), & Bottom Bar (2: U-Up) following exact 2-way or 1-way camber!
    if dct_b == "two_way":
        cad_pl(msp, [
            (bx0 + 3.0, _y_soff_b(bx0 + 3.0) + 3.0), (bx0 + 3.0, _y_soff_b(bx0 + 3.0) + bh - 2.6),
            (bxc, _y_soff_b(bxc) + bh - 2.6),
            (bx0 + bw - 3.0, _y_soff_b(bx0 + bw - 3.0) + bh - 2.6), (bx0 + bw - 3.0, _y_soff_b(bx0 + bw - 3.0) + 3.0),
        ], layer="REBAR_MAIN")
        cad_pl(msp, [
            (bx0 + 4.5, _y_soff_b(bx0 + 4.5) + bh - 4.0), (bx0 + 4.5, _y_soff_b(bx0 + 4.5) + 2.6),
            (bxc, _y_soff_b(bxc) + 2.6),
            (bx0 + bw - 4.5, _y_soff_b(bx0 + bw - 4.5) + 2.6), (bx0 + bw - 4.5, _y_soff_b(bx0 + bw - 4.5) + bh - 4.0),
        ], layer="REBAR_MAIN")
    else:
        cad_pl(msp, [
            (bx0 + 3.0, _y_soff_b(bx0 + 3.0) + 3.0), (bx0 + 3.0, _y_soff_b(bx0 + 3.0) + bh - 2.6),
            (bx0 + bw - 3.0, _y_soff_b(bx0 + bw - 3.0) + bh - 2.6), (bx0 + bw - 3.0, _y_soff_b(bx0 + bw - 3.0) + 3.0),
        ], layer="REBAR_MAIN")
        cad_pl(msp, [
            (bx0 + 4.5, _y_soff_b(bx0 + 4.5) + bh - 4.0), (bx0 + 4.5, _y_soff_b(bx0 + 4.5) + 2.6),
            (bx0 + bw - 4.5, _y_soff_b(bx0 + bw - 4.5) + 2.6), (bx0 + bw - 4.5, _y_soff_b(bx0 + bw - 4.5) + bh - 4.0),
        ], layer="REBAR_MAIN")
    x1a_end = min(bx0 + bw * 0.32, g_b_coords[0][0] + 22.0)
    cad_pl(msp, [(bx0 + 4.2, _y_soff_b(bx0 + 4.2) + 4.5), (bx0 + 4.2, _y_soff_b(bx0 + 4.2) + bh - 3.8), (x1a_end, _y_soff_b(x1a_end) + bh - 3.8)], layer="REBAR_MAIN")
    # Longitudinal Dist Dots (4: Top) & (5: Bot) — store exact coords so leaders snap DEAD-ON actual dots!
    dot_top_4, dot_bot_5 = [], []
    for k in range(18):
        xx = bx0 + 10.0 + k * (bw - 20.0) / 17.0
        yl = _y_soff_b(xx)
        cad_dot(msp, xx, yl + bh - 4.4, r=0.70, layer="REBAR_STIRRUP")
        cad_dot(msp, xx, yl + 4.4, r=0.70, layer="REBAR_STIRRUP")
        dot_top_4.append((xx, yl + bh - 4.4))
        dot_bot_5.append((xx, yl + 4.4))
    # Exact snapped callout bubbles: (1), (1a), (3), (4), (2), (5), (6)!
    y_bub_top_b = y_top_max_b + 16.0
    cad_callout_bubble(msp, "1a", bx0 + 16.0, y_bub_top_b, bx0 + 16.0, _y_soff_b(bx0 + 16.0) + bh - 3.8, r=2.7)
    cad_callout_bubble(msp, "1", bx0 + bw * 0.28, y_bub_top_b, bx0 + bw * 0.28, _y_soff_b(bx0 + bw * 0.28) + bh - 2.6, r=2.7)
    # Bubble (3) snapped directly onto girder-haunch red dot over Girder 2 (or Girder 1)
    g_idx_3 = 1 if len(g_b_coords) > 1 else 0
    gx3, gy3 = g_b_coords[g_idx_3]
    cad_callout_bubble(msp, "3", gx3 + 10.0, y_bub_top_b, gx3 + 1.8, _y_soff_b(gx3 + 1.8) + 3.2, r=2.7)
    # Bubble (4) snapped directly onto actual top cyan longitudinal dot!
    d4_x, d4_y = dot_top_4[11]
    cad_callout_bubble(msp, "4", d4_x, y_bub_top_b, d4_x, d4_y, r=2.7)
    # Bubble (6) snapped cleanly onto exact midpoint of right sloped cyan leg of V-bar over Girder 0!
    gx0_v, gy0_v = g_b_coords[0]
    xv6, yv6 = gx0_v + 7.0, 0.5 * ((gy0_v + 2.5) + (_y_soff_b(gx0_v + 14.0) + bh - 3.5))
    cad_callout_bubble(msp, "6", gx0_v + 22.0, by0 - 14.0, xv6, yv6, r=2.7)
    cad_callout_bubble(msp, "2", bx0 + bw * 0.50, by0 - 14.0, bx0 + bw * 0.50, _y_soff_b(bx0 + bw * 0.50) + 2.6, r=2.7)
    # Bubble (5) snapped directly onto actual bottom cyan longitudinal dot!
    d5_x, d5_y = dot_bot_5[13]
    cad_callout_bubble(msp, "5", d5_x, by0 - 14.0, d5_x, d5_y, r=2.7)
    # Girder spacing dim (2850 C/C) cleanly below steel girder webs!
    if len(g_b_coords) >= 2:
        cad_dim_h(msp, g_b_coords[0][0], g_b_coords[1][0], by0 - 25.0, g_b_coords[0][1] - 18.0, f"{int(spec['girder_spacing'])} C/C", h=1.95, style="AIC_DIM_SM")
    cad_dim_h(msp, bx0, bx0 + bw, y_top_max_b + 25.0, _y_soff_b(bx0 + bw) + bh, f"COMPOSITE DECK WIDTH = {int(W)} ({n_g} STEEL GIRDERS)")
    cad_dim_v(msp, _y_soff_b(bx0), _y_soff_b(bx0) + bh, bx0 - 12.0, bx0, f"{int(ds)}", left=True, style="AIC_DIM_SM")
    cam_tag = "1-WAY LHS" if dct_b == "one_way_left" else ("1-WAY RHS" if dct_b == "one_way_right" else "2-WAY CROWN")
    cad_title_underlined(msp, "SECTION B-B — COMPOSITE DECK SLAB OVER STEEL PLATE GIRDERS", f"({spec['cross_slope_pct']:g}% {cam_tag} · SHEAR STUDS · 1:50)", bxc, by0 - 38.0, h=1.85)

    # --- VIEW 2 (MID-LEFT): HALF TOP / HALF BOTTOM REINFORCEMENT PLAN (100% SNAPPED K-185 TRACKS & REP BARS!) ---
    px0, py0 = 46.0, 256.0
    pw, ph = 350.0, 142.0
    cad_rect(msp, px0, py0, pw, ph, layer="CONC_OUTLINE")
    cad_line(msp, px0 + pw * 0.5, py0 - 8.0, px0 + pw * 0.5, py0 + ph + 8.0, layer="CENTERLINE")
    # Dashed girder flange centrelines
    for gx in spec["girder_xs"]:
        gy = py0 + (0.5 + gx / W) * ph
        cad_line(msp, px0, gy, px0 + pw, gy, layer="CONC_HIDDEN")
    # LEFT HALF (TOP): Rep red bar (1) + K-185 track (1), Rep red bar (4) + K-185 track (4), End continuity bar (8), Mid continuity bar (9)!
    x_rep1 = px0 + 48.0
    cad_pl(msp, [(x_rep1, py0 + 4.0), (x_rep1, py0 + ph - 4.0)], layer="REBAR_MAIN")
    cad_k185_dist_track(msp, py0 + ph * 0.66, [px0 + 4.0, px0 + pw * 0.5], end_arrow=True)
    cad_k185_dist_callout(msp, "1", x_rep1, py0 + ph * 0.66, x_rep1 + 1.85, py0 + ph + 16.0, r=2.7)
    y_rep4 = py0 + ph * 0.36
    x_tr4 = px0 + 112.0
    cad_pl(msp, [(px0 + 4.0, y_rep4), (px0 + pw * 0.5, y_rep4)], layer="REBAR_MAIN")
    cad_k185_dist_track_v(msp, x_tr4, py0 + 4.0, py0 + ph - 4.0)
    cad_k185_dist_callout(msp, "4", x_tr4, y_rep4, x_tr4 + 1.85, py0 + ph + 16.0, r=2.7)
    # Actual visible end-zone continuity red bar (8) & mid-span extra continuity red bar (9) at exact leader targets!
    y_bar8 = py0 + ph * 0.16
    cad_pl(msp, [(px0 + 4.0, y_bar8 + 3.0), (px0 + 4.0, y_bar8), (px0 + 44.0, y_bar8)], layer="REBAR_MAIN")
    cad_callout_bubble(msp, "8", px0 + 22.0, py0 - 15.0, px0 + 22.0, y_bar8, r=2.7)
    y_bar9 = py0 + ph * 0.16
    cad_pl(msp, [(px0 + pw * 0.5 - 48.0, y_bar9), (px0 + pw * 0.5, y_bar9)], layer="REBAR_MAIN")
    cad_callout_bubble(msp, "9", px0 + pw * 0.5 - 24.0, py0 - 15.0, px0 + pw * 0.5 - 24.0, y_bar9, r=2.7)
    # RIGHT HALF (BOTTOM): Rep red bar (2) + K-185 track (2), Rep red bar (5) + K-185 track (5), Thickened end-zone bar (13)!
    x_rep2 = px0 + pw - 52.0
    cad_pl(msp, [(x_rep2, py0 + 4.0), (x_rep2, py0 + ph - 4.0)], layer="REBAR_MAIN")
    cad_k185_dist_track(msp, py0 + ph * 0.66, [px0 + pw * 0.5, px0 + pw - 4.0], end_arrow=True)
    cad_k185_dist_callout(msp, "2", x_rep2, py0 + ph * 0.66, x_rep2 + 1.85, py0 + ph + 16.0, r=2.7)
    y_rep5 = py0 + ph * 0.36
    x_tr5 = px0 + pw - 110.0
    cad_pl(msp, [(px0 + pw * 0.5, y_rep5), (px0 + pw - 4.0, y_rep5)], layer="REBAR_MAIN")
    cad_k185_dist_track_v(msp, x_tr5, py0 + 4.0, py0 + ph - 4.0)
    cad_k185_dist_callout(msp, "5", x_tr5, y_rep5, x_tr5 + 1.85, py0 + ph + 16.0, r=2.7)
    # Actual visible end thickened-slab transverse bar (13) + short end-zone distribution track!
    x_bar13 = px0 + pw - 16.0
    cad_pl(msp, [(x_bar13, py0 + 4.0), (x_bar13, py0 + ph - 4.0)], layer="REBAR_MAIN")
    cad_k185_dist_track(msp, py0 + ph * 0.22, [px0 + pw - 28.0, px0 + pw - 4.0], end_arrow=True)
    cad_callout_bubble(msp, "13", x_bar13, py0 - 15.0, x_bar13, py0 + ph * 0.16, r=2.7)
    cad_dim_h(msp, px0, px0 + pw, py0 + ph + 28.0, py0 + ph, f"L_SLAB = {int(L_s)} ({int(spec['exp_gap'])}mm STRIP SEAL EXP. JOINT)")
    cad_text(msp, "HALF TOP REINFORCEMENT", px0 + pw * 0.25, py0 - 6.0, h=1.55, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "HALF BOTTOM REINFORCEMENT", px0 + pw * 0.75, py0 - 6.0, h=1.55, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_title_underlined(msp, "COMPOSITE DECK SLAB REINFORCEMENT PLAN (HALF TOP / HALF BOTTOM)", "(01 DECK SLAB · SCALE 1:75)", px0 + pw * 0.5, py0 - 27.0, h=1.85)

    # --- VIEW 3 (BOTTOM-LEFT): SECTION D-D AT STRIP-SEAL EXPANSION JOINT THICKENED END SLAB ---
    dx0, dy0 = 56.0, 114.0
    ds_thick = int(ds + 180)
    cad_pl(msp, [(dx0, dy0 + 18.0), (dx0 + 178.0, dy0 + 18.0), (dx0 + 178.0, dy0 + 4.0), (dx0 + 84.0, dy0 + 4.0), (dx0 + 56.0, dy0 - 6.0), (dx0, dy0 - 6.0)], layer="CONC_OUTLINE", close=True)
    # Strip-seal expansion joint blockout pocket (300 x 150)
    cad_rect(msp, dx0, dy0 + 9.0, 14.0, 9.0, layer="CONC_HIDDEN")
    # Top continuity bar (8)
    cad_pl(msp, [(dx0 + 16.0, dy0 + 15.5), (dx0 + 174.0, dy0 + 15.5)], layer="REBAR_MAIN")
    # 2-16 DIA red dots (10) adjacent to strip-seal blockout + 2-16 DIA bottom edge dots (11)
    cad_dot(msp, dx0 + 17.5, dy0 + 13.8, r=0.80, layer="REBAR_MAIN")
    cad_dot(msp, dx0 + 21.5, dy0 + 13.8, r=0.80, layer="REBAR_MAIN")
    cad_dot(msp, dx0 + 7.5, dy0 - 1.8, r=0.80, layer="REBAR_MAIN")
    cad_dot(msp, dx0 + 11.5, dy0 - 1.8, r=0.80, layer="REBAR_MAIN")
    # Cranked thickened-slab longitudinal bar (12)
    cad_pl(msp, [(dx0 + 3.0, dy0 + 7.5), (dx0 + 3.0, dy0 - 3.6), (dx0 + 56.0, dy0 - 3.6), (dx0 + 84.0, dy0 + 13.6), (dx0 + 118.0, dy0 + 13.6)], layer="REBAR_MAIN")
    # Distinct transverse thickened-slab end bar dots (13) sitting inside cranked bar (12)!
    for k13 in range(5):
        cad_dot(msp, dx0 + 20.0 + k13 * 8.0, dy0 - 1.8, r=0.75, layer="REBAR_MAIN")
    # Bottom longitudinal bar (9) in normal-thickness right slab zone!
    cad_pl(msp, [(dx0 + 82.0, dy0 + 6.4), (dx0 + 174.0, dy0 + 6.4)], layer="REBAR_MAIN")
    # Snapped callouts (10), (8), (13), (12), (9)
    cad_callout_bubble(msp, "10", dx0 + 26.0, dy0 + 29.0, dx0 + 17.5, dy0 + 13.8, r=2.6)
    cad_callout_bubble(msp, "8", dx0 + 56.0, dy0 + 29.0, dx0 + 56.0, dy0 + 15.5, r=2.6)
    cad_callout_bubble(msp, "13", dx0 + 36.0, dy0 - 16.0, dx0 + 36.0, dy0 - 1.8, r=2.6)
    cad_callout_bubble(msp, "12", dx0 + 76.0, dy0 - 16.0, dx0 + 70.0, dy0 + 5.0, r=2.6)
    cad_callout_bubble(msp, "9", dx0 + 144.0, dy0 - 16.0, dx0 + 144.0, dy0 + 6.4, r=2.6)
    # Dimensions: Thickened end depth (left), Normal slab depth 250 (right), Strip-Seal Blockout 300 (top-left)
    cad_dim_v(msp, dy0 - 6.0, dy0 + 18.0, dx0 - 11.0, dx0, f"{ds_thick}", h=1.85, left=True, style="AIC_DIM_SM")
    cad_dim_v(msp, dy0 + 4.0, dy0 + 18.0, dx0 + 190.0, dx0 + 178.0, f"{int(ds)}", h=1.85, left=False, style="AIC_DIM_SM")
    cad_dim_h(msp, dx0, dx0 + 14.0, dy0 + 24.5, dy0 + 18.0, "300", h=1.70, style="AIC_DIM_SM")
    cad_title_underlined(msp, "SECTION D-D (THICKENED END SLAB & STRIP SEAL)", "(SCALE 1:25)", dx0 + 89.0, dy0 - 28.0, h=1.75)

    # --- VIEW 4 (BOTTOM-MID): M40 CRASH BARRIER (13 STRICTLY-CONTAINED DOTS + L-HOOKED STIRRUP 15!) ---
    cbx, cby = 458.0, 265.0
    cb_poly = [(cbx, cby), (cbx + 48.0, cby), (cbx + 48.0, cby + 16.0), (cbx + 32.0, cby + 36.0), (cbx + 22.0, cby + 92.0), (cbx + 4.0, cby + 92.0), (cbx, cby)]
    cad_pl(msp, cb_poly, layer="CONC_OUTLINE", close=True)
    cad_rect(msp, cbx, cby - 20.0, 68.0, 20.0, layer="CONC_OUTLINE")
    # Cyan stirrup (15) with INWARD 90-deg L-hook on left anchorage leg inside deck slab + right deck anchor tail!
    cad_pl(
        msp,
        [
            (cbx + 16.0, cby - 15.5), (cbx + 4.0, cby - 15.5), (cbx + 6.5, cby + 88.0),
            (cbx + 19.5, cby + 88.0), (cbx + 29.0, cby + 35.0), (cbx + 44.0, cby + 15.0),
            (cbx + 44.0, cby - 15.5), (cbx + 64.0, cby - 15.5),
        ],
        layer="REBAR_STIRRUP",
    )

    def _x_cb_left(yy_val: float) -> float:
        return cbx + 4.0 + (6.5 - 4.0) * (yy_val - (cby - 15.5)) / 103.5

    def _x_cb_right(yy_val: float) -> float:
        if yy_val <= cby + 15.0:
            return cbx + 44.0
        if yy_val <= cby + 35.0:
            return cbx + 44.0 - (44.0 - 29.0) * (yy_val - (cby + 15.0)) / 20.0
        return cbx + 29.0 - (29.0 - 19.5) * (yy_val - (cby + 35.0)) / 53.0

    # Place 13 red longitudinal dots (6 left + 6 right + 1 top = EXACT BBS Row 14 count "13-12 DIA / SIDE"!), STRICTLY INSIDE cyan stirrup (15)!
    cb_right_dots = []
    for yy_off in (8.0, 22.0, 36.0, 52.0, 68.0, 84.0):
        yy_d = cby + yy_off
        cad_dot(msp, _x_cb_left(yy_d) + 1.5, yy_d, r=0.80, layer="REBAR_MAIN")
        xr_d = _x_cb_right(yy_d) - 1.6
        cad_dot(msp, xr_d, yy_d, r=0.80, layer="REBAR_MAIN")
        cb_right_dots.append((xr_d, yy_d))
    # 13th dot at top-center strictly inside stirrup top bar!
    cad_dot(msp, cbx + 13.0, cby + 86.2, r=0.80, layer="REBAR_MAIN")
    # Snap leader (14) DIRECTLY onto actual right-face red dot & leader (15) onto cyan stirrup leg (both on open right side, ZERO clash with 900 dim!)
    cad_callout_bubble(msp, "14", cbx + 62.0, cb_right_dots[4][1], cb_right_dots[4][0], cb_right_dots[4][1], r=2.6)
    y_st_ref = cby + 48.0
    cad_callout_bubble(msp, "15", cbx + 62.0, y_st_ref, _x_cb_right(y_st_ref), y_st_ref, r=2.6)
    cad_dim_v(msp, cby, cby + 92.0, cbx - 11.0, cbx, "900", left=True, style="AIC_DIM_SM")
    cad_dim_h(msp, cbx, cbx + 48.0, cby - 28.0, cby - 20.0, f"{int(spec['cb_w'])}")
    cad_title_underlined(msp, "M40 CRASH BARRIER REINF.", "(13 LONG. BARS 14 · SCALE 1:20)", cbx + 26.0, cby - 38.0, h=1.7)

    # Staggered Lap Detail — 100% ASCII & mathematically consistent (1.40 x 40 x d)!
    d1_d = int(db["1"]["dia"])
    lap_50 = int(math.ceil(1.40 * 40 * d1_d / 25.0) * 25)
    lx, ly = 446.0, 128.0
    cad_pl(msp, [(lx, ly + 12.0), (lx + 78.0, ly + 12.0)], layer="REBAR_MAIN")
    cad_pl(msp, [(lx + 34.0, ly + 15.5), (lx + 114.0, ly + 15.5)], layer="REBAR_MAIN")
    cad_dim_h(msp, lx + 34.0, lx + 78.0, ly + 25.0, ly + 15.5, f"{lap_50} (LAP = K x 40d)", h=1.80, style="AIC_DIM_SM")
    cad_text(msp, f"K=1.0(<25%) | 1.15(33%) | 1.40(50% MAX = {lap_50}mm FOR {d1_d} DIA)", lx + 57.0, ly + 2.0, h=1.30, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_title_underlined(msp, "STAGGERED LAP DETAIL (BAR 1 & 2)", "(MAX 50% AT ONE SECTION)", lx + 57.0, ly - 10.0, h=1.65)

    # --- RIGHT SIDE: COMPLETE 18-MARK COMPOSITE DECK SLAB & CRASH BARRIER SCHEDULE ---
    d_rows = [(mk, str(b["dia"]), str(b["spec"]), str(b["shape"])) for mk, b in db.items()]
    _draw_schedule_table(msp, 608.0, 574.0, [18.0, 16.0, 68.0, 110.0], "SCHEDULE OF COMPOSITE DECK SLAB REINF.", d_rows, row_h=24.2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return _audit_sheet_stats(doc, out_path)


def generate_single_composite_steel_sheet(spec: dict[str, Any], sheet_id: str, out_path: Path) -> dict[str, Any]:
    if sheet_id == "02_Composite_Steel_Girder_Elevation_Splices_and_Bracing":
        return generate_sheet_02_steel_fabrication(spec, out_path)
    if sheet_id == "03_Composite_Deck_Slab_and_Crash_Barrier_Rebar":
        return generate_sheet_03_composite_deck_rebar(spec, out_path)
    return generate_sheet_01_composite_gad(spec, out_path)


def build_complete_composite_steel_pack(
    out_dir: Path,
    app_P: dict[str, Any] | None = None,
    app_res: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
    render_previews: bool = False,
) -> dict[str, Any]:
    """Build complete Composite Steel Plate Girder Superstructure Pack (3 Named 2D DXFs + 3D Cage + Registry)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = build_composite_steel_spec(app_P=app_P, app_res=app_res, overrides=overrides)
    reg = build_composite_steel_registry(spec)
    cage = build_composite_steel_3d_rebar_cage(spec)
    reg_p = out_dir / "00_Composite_Steel_Master_Registry.json"
    reg_p.write_text(json.dumps(reg, indent=2), encoding="utf-8")

    from app.components.psc_l_girder_parametric import render_dxf_white_png_and_pdf
    sheets_out = []
    for sdef in COMPOSITE_STEEL_NAMED_SHEETS:
        sid = sdef["sheet_id"]
        dxf_p = out_dir / f"{sid}.dxf"
        st = generate_single_composite_steel_sheet(spec, sid, dxf_p)
        row = {**sdef, **st}
        if render_previews:
            png_p = out_dir / f"{sid}.png"
            pdf_p = out_dir / f"{sid}.pdf"
            render_dxf_white_png_and_pdf(dxf_p, png_p, pdf_p)
            row["png"] = str(png_p)
            row["pdf"] = str(pdf_p)
        sheets_out.append(row)

    return {
        "ok": all(s["dxf_audit_errors"] == 0 and s["text_oob"] == 0 for s in sheets_out) and cage["protrusions"] == 0,
        "component_id": "composite_steel_girder",
        "master_bar_registry": str(reg_p),
        "span_m": spec["span_m"],
        "n_spans": spec["n_spans"],
        "n_girders": spec["n_girders"],
        "deck_w_mm": spec["deck_w"],
        "D_steel_mm": spec["D_steel"],
        "total_marks": reg["total_marks"],
        "total_structural_steel_mt_per_span": reg["total_structural_steel_mt_per_span"],
        "total_deck_rebar_kg_per_span": reg["total_deck_rebar_kg_per_span"],
        "3d_cage_marks": cage["total_marks"],
        "3d_protrusions": cage["protrusions"],
        "sheets": sheets_out,
    }
