"""Standalone Foot Over Bridge (FOB) 5-Sheet GFC CAD Drawing Engine & Live SVG Renderer (v6.32.0 — K-105).

Modeled directly on the 34 verified GFC drawing pages across the 4 GMDA Gurugram FOB Packages:
  - FOB-SUB-01: Foundation Plan (I-Plan / H-Plan / L-Skywalk), Footing Schedule, Typical Sections & Escalator Pit
  - FOB-SUB-02: Pedestal Layout Plan, Schedule of Pedestals (Tie Sets), Plinth Beam Plan & Typical 0.25L/0.15L Detail
  - FOB-SUP-01: Key Plan, Anchor Bolt / Column Plan, Longitudinal Elevation (Sec A-A), Cross-Section (Sec B-B) & BP1
  - FOB-SUP-02: Bottom Plan, Chequered Plate Plan, Top Chord Plan, Roof Purlin Plan, CP1..CP4 Details & Material Legend
  - FOB-SUP-03: Staircase Elevation (Sec D-D), Tread & Riser Detail, BP2 Schedule & Typical Escalator + RCC Pit Section

Generates 0-audit-error DXF + Vector PDF + PNG previews using ezdxf + matplotlib (100% isolated from Highway Bridge CAD).
"""

from __future__ import annotations

import io
import math
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FOB_SHEET_SPECS: list[dict[str, str]] = [
    {"id": "FOB-SUB-01", "drg_no": "AIC/FOB/SUB-01", "title": "FOUNDATION PLAN, FOOTING SCHEDULE, TYPICAL SECTIONS & ESCALATOR PIT", "group": "Substructure"},
    {"id": "FOB-SUB-02", "drg_no": "AIC/FOB/SUB-02", "title": "PEDESTAL LAYOUT PLAN, PEDESTAL SCHEDULE & PLINTH BEAM PLAN + DETAIL", "group": "Substructure"},
    {"id": "FOB-SUP-01", "drg_no": "AIC/FOB/SUP-01", "title": "KEY PLAN, ANCHOR BOLT LAYOUT, ELEVATION (SEC A-A), SEC B-B & BP1 DETAIL", "group": "Superstructure"},
    {"id": "FOB-SUP-02", "drg_no": "AIC/FOB/SUP-02", "title": "BOTTOM PLAN, CHEQUERED PLATE, TOP PLAN, ROOF PURLIN PLAN & CP1-CP4 DETAILS", "group": "Superstructure"},
    {"id": "FOB-SUP-03", "drg_no": "AIC/FOB/SUP-03", "title": "STAIRCASE ELEVATION (SEC D-D), TREAD/RISER, BP2 & ESCALATOR PIT DETAIL", "group": "Superstructure"},
]

FOB_FAB_SHEET_SPECS: list[dict[str, str]] = [
    {"id": "FOB-FAB-01", "drg_no": "AIC/FOB/FAB-01", "title": "SHOP FABRICATION: CHORD SPLICES (SP/SP1), NODE GUSSETS, WELDS & PIPE RAILING", "group": "Fabrication"},
    {"id": "FOB-FAB-02", "drg_no": "AIC/FOB/FAB-02", "title": "UNIVERSAL ACCESSIBILITY: 1:12-1:20 RAMP, GLASS LIFT SHAFT & IRC:103 DETAILS", "group": "Accessibility"},
    {"id": "FOB-SUB-03", "drg_no": "AIC/FOB/SUB-03", "title": "BORED PILE CAP (PC1-PC3) / RAFT DETAILING & IRC:6 CL.222 CRASH PROTECTION", "group": "Substructure"},
]

FOB_ALL_SHEET_SPECS: list[dict[str, str]] = FOB_SHEET_SPECS + FOB_FAB_SHEET_SPECS

# A1-proportion crisp A3/A2 paper coordinate canvas (420 x 297 mm sheet space)
SW, SH = 420.0, 297.0


def _new_fob_doc() -> tuple[Any, Any]:
    doc = ezdxf.new("R2010")
    doc.header["$LWDISPLAY"] = 0
    msp = doc.modelspace()
    layers = [
        ("BORDER", 7, 25),
        ("TITLEBLOCK", 7, 20),
        ("GRID", 8, 13),
        ("STEEL_MAIN", 4, 30),
        ("STEEL_SEC", 140, 20),
        ("STEEL_BRAC", 6, 18),
        ("CONC_OUTLINE", 7, 25),
        ("FOUNDATION", 3, 25),
        ("REBAR_MAIN", 1, 25),
        ("REBAR_SEC", 30, 15),
        ("DIM_LINE", 3, 15),
        ("TEXT_TITLE", 7, 20),
        ("TEXT_NOTE", 7, 15),
        ("HATCH_LIGHT", 9, 9),
        ("ROOF_ARCH", 30, 20),
        ("ESCALATOR", 140, 20),
    ]
    for nm, col, lw in layers:
        if nm not in doc.layers:
            doc.layers.add(nm, color=col, lineweight=lw)
    return doc, msp


def _rect(msp: Any, x1: float, y1: float, x2: float, y2: float, layer: str = "CONC_OUTLINE") -> None:
    msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)], dxfattribs={"layer": layer})


def _line(msp: Any, x1: float, y1: float, x2: float, y2: float, layer: str = "CONC_OUTLINE") -> None:
    msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": layer})


def _txt(msp: Any, x: float, y: float, s: str, h: float = 2.0, layer: str = "TEXT_NOTE", align: str = "LEFT") -> None:
    clean_s = (
        str(s)
        .replace("—", "-")
        .replace("–", "-")
        .replace("·", "|")
        .replace("×", "x")
        .replace("Ø", "DIA ")
        .replace("±", "+/-")
        .replace("≥", ">=")
        .replace("≤", "<=")
    )
    t = msp.add_text(clean_s, dxfattribs={"height": h, "layer": layer})
    if align == "CENTER":
        t.dxf.halign = 1
        t.dxf.align_point = (x, y)
    elif align == "RIGHT":
        t.dxf.halign = 2
        t.dxf.align_point = (x, y)
    else:
        t.dxf.insert = (x, y)


def _dim_h(msp: Any, x1: float, x2: float, y: float, label: str, tick: float = 1.4) -> None:
    _line(msp, x1, y, x2, y, "DIM_LINE")
    _line(msp, x1, y - tick, x1, y + tick, "DIM_LINE")
    _line(msp, x2, y - tick, x2, y + tick, "DIM_LINE")
    _txt(msp, 0.5 * (x1 + x2), y + 1.0, label, h=1.8, layer="TEXT_NOTE", align="CENTER")


def _dim_v(msp: Any, x: float, y1: float, y2: float, label: str, tick: float = 1.4) -> None:
    _line(msp, x, y1, x, y2, "DIM_LINE")
    _line(msp, x - tick, y1, x + tick, y1, "DIM_LINE")
    _line(msp, x - tick, y2, x + tick, y2, "DIM_LINE")
    _txt(msp, x - 1.5, 0.5 * (y1 + y2), label, h=1.7, layer="TEXT_NOTE", align="RIGHT")


def _draw_table(msp: Any, x0: float, y_top: float, title: str, col_ws: list[float], rows: list[list[str]], row_h: float = 4.6) -> float:
    tot_w = sum(col_ws)
    _txt(msp, x0, y_top + 1.2, title, h=2.3, layer="TEXT_TITLE")
    y = y_top
    for r_i, row in enumerate(rows):
        _rect(msp, x0, y - row_h, x0 + tot_w, y, "TITLEBLOCK")
        cx = x0
        for c_i, w in enumerate(col_ws):
            if c_i > 0:
                _line(msp, cx, y - row_h, cx, y, "TITLEBLOCK")
            val = str(row[c_i]) if c_i < len(row) else ""
            max_ch = max(4, int(w / 1.45))
            if len(val) > max_ch:
                val = val[: max_ch - 1] + "."
            _txt(msp, cx + 1.0, y - row_h + 1.3, val, h=1.65 if r_i == 0 else 1.55, layer="TEXT_TITLE" if r_i == 0 else "TEXT_NOTE")
            cx += w
        y -= row_h
    return y


def _draw_fob_border_and_titleblock(msp: Any, analysis: dict[str, Any], spec: dict[str, str], sheet_idx: int) -> None:
    cfg = analysis["config"]
    _rect(msp, 6.0, 6.0, SW - 6.0, SH - 6.0, "BORDER")
    _rect(msp, 9.0, 9.0, SW - 9.0, SH - 9.0, "TITLEBLOCK")
    # Right GMDA-style consultant strip [342 .. 411]
    sx = 342.0
    _line(msp, sx, 9.0, sx, SH - 9.0, "TITLEBLOCK")

    # General Notes & Cover/Mix Table (Upper Right Strip)
    _txt(msp, sx + 2.0, SH - 14.0, "GENERAL NOTES (GMDA FOB STD):-", h=2.1, layer="TEXT_TITLE")
    notes = [
        "1. ALL DIMS IN MM; LEVELS IN M. DO NOT SCALE.",
        "2. DESIGN PER IS:800:2007, IS:875 PT-3, IS:1893,",
        "   IRC:6 (PEDESTRIAN LL 5 kN/m2) & IS:456.",
        f"3. STEEL: {cfg['steel_grade']} | BOLTS GR.8.8 / 4.6.",
        f"4. CONCRETE: M{cfg['fck_fnd_mpa']} FND, M{cfg['fck_ped_mpa']} PED, M15 PCC.",
        f"5. REBAR: {cfg['rebar_grade']} (IS:1786) | SP:34 DET.",
        f"6. SBC = {cfg['sbc_kpa']:.0f} kPa AT {cfg['df_main_m']:.2f}m DEPTH.",
        "7. CLEAR COVER: FTG 50mm | PED 40mm |",
        "   BEAM 25mm | SLAB/STAIR 20mm | PIT 40mm.",
        "8. 50mm NON-SHRINK GROUT BELOW BASE PLATES.",
    ]
    ny = SH - 19.0
    for ln in notes:
        _txt(msp, sx + 2.0, ny, ln, h=1.45, layer="TEXT_NOTE")
        ny -= 3.8

    # Cover & Concrete Mix Box
    _draw_table(
        msp, sx + 1.5, ny - 3.0, "COVER & MIX SCHEDULE:", [28.0, 17.0, 21.0],
        [
            ["ELEMENT", "MIX", "COVER"],
            ["FOOTING/RAFT", f"M{cfg['fck_fnd_mpa']}", "50 mm"],
            ["PEDESTAL", f"M{cfg['fck_ped_mpa']}", "40 mm"],
            ["PLINTH BEAM", f"M{cfg['fck_ped_mpa']}", "25 mm"],
            ["ESC/LIFT PIT", f"M{cfg['fck_fnd_mpa']}", "40 mm"],
            ["PCC BED", "M15", "100mm"],
        ],
        row_h=4.1,
    )

    # Bottom-Right Consultant Titleblock [9 .. 94]
    tb_top = 92.0
    _line(msp, sx, tb_top, SW - 9.0, tb_top, "TITLEBLOCK")
    _txt(msp, sx + 2.0, tb_top - 4.5, "PURPOSE: GOOD FOR CONSTRUCTION (GFC)", h=1.7, layer="TEXT_TITLE")
    _line(msp, sx, tb_top - 8.0, SW - 9.0, tb_top - 8.0, "TITLEBLOCK")
    _txt(msp, sx + 2.0, tb_top - 12.5, "CLIENT / AUTHORITY:", h=1.5, layer="DIM_LINE")
    _txt(msp, sx + 2.0, tb_top - 16.5, str(cfg.get("client_name") or "CLIENT")[:38], h=1.75, layer="TEXT_TITLE")
    _line(msp, sx, tb_top - 20.0, SW - 9.0, tb_top - 20.0, "TITLEBLOCK")
    _txt(msp, sx + 2.0, tb_top - 24.0, "PROJECT:", h=1.5, layer="DIM_LINE")
    proj = str(cfg.get("project_name") or "FOOT OVER BRIDGE")
    _txt(msp, sx + 2.0, tb_top - 28.0, proj[:38], h=1.7, layer="TEXT_TITLE")
    if len(proj) > 38:
        _txt(msp, sx + 2.0, tb_top - 31.5, proj[38:76], h=1.6, layer="TEXT_NOTE")
    _line(msp, sx, tb_top - 36.0, SW - 9.0, tb_top - 36.0, "TITLEBLOCK")
    _txt(msp, sx + 2.0, tb_top - 40.5, "STRUCTURAL CONSULTANT:", h=1.5, layer="DIM_LINE")
    _txt(msp, sx + 2.0, tb_top - 45.0, "AAKLAN INFRA CONSULTANCY", h=2.1, layer="TEXT_TITLE")
    _txt(msp, sx + 2.0, tb_top - 49.0, "Civil & Structural Engineering (aakalaninfra.com)", h=1.45, layer="TEXT_NOTE")
    _line(msp, sx, tb_top - 52.5, SW - 9.0, tb_top - 52.5, "TITLEBLOCK")
    _txt(msp, sx + 2.0, tb_top - 56.5, "DRAWING TITLE:", h=1.5, layer="DIM_LINE")
    _txt(msp, sx + 2.0, tb_top - 60.5, spec["title"][:38], h=1.65, layer="TEXT_TITLE")
    _txt(msp, sx + 2.0, tb_top - 64.0, spec["title"][38:76], h=1.55, layer="TEXT_NOTE")
    _line(msp, sx, tb_top - 68.0, SW - 9.0, tb_top - 68.0, "TITLEBLOCK")
    _txt(msp, sx + 2.0, tb_top - 73.0, f"DRG NO: {spec['drg_no']}", h=1.75, layer="TEXT_TITLE")
    tot_sh = 8 if sheet_idx > 5 else 8
    _txt(msp, sx + 2.0, tb_top - 78.0, f"SHEET: {sheet_idx:02d} OF {tot_sh:02d} | REV: R0 | {datetime.now().strftime('%d.%m.%Y')}", h=1.45, layer="TEXT_NOTE")


def _build_sheet_sub01(analysis: dict[str, Any]) -> Any:
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_SHEET_SPECS[0], 1)
    cfg = analysis["config"]
    geo = analysis["geometry"]
    spans = geo["spans_m"]
    L_land = geo["landing_len_m"]
    L_main = geo["main_spans_sum_m"] + 2.0 * L_land
    B = geo["walkway_width_m"]
    layout = cfg.get("layout_plan", "I_plan")

    # 1. Foundation Plan [x: 20..325, y: 155..278]
    _txt(msp, 172.0, 276.0, f"FOUNDATION LAYOUT PLAN ({layout.replace('_', ' ').upper()})", h=3.0, layer="TEXT_TITLE", align="CENTER")
    sc = min(230.0 / max(20.0, L_main), 4.2)
    x_orig = 50.0
    y_mid = 215.0
    bw_p = max(12.0, B * sc)

    # Support X coordinates (Left outer, Left inner, Mid pier(s), Right inner, Right outer)
    sup_xs_m = [0.0, L_land]
    acc = L_land
    for s in spans[:-1]:
        acc += s
        sup_xs_m.append(acc)
    acc += spans[-1]
    sup_xs_m.extend([acc, acc + L_land])

    # Bridge main corridor dashed outline + grid lines
    _rect(msp, x_orig, y_mid - bw_p / 2, x_orig + L_main * sc, y_mid + bw_p / 2, "GRID")
    for idx, xm in enumerate(sup_xs_m):
        px = x_orig + xm * sc
        _line(msp, px, y_mid - bw_p / 2 - 14.0, px, y_mid + bw_p / 2 + 14.0, "GRID")
        is_mid = 1 < idx < len(sup_xs_m) - 2
        ft_sz = 9.0 if is_mid else 8.0
        mk = "F3" if is_mid else ("F1" if idx in (0, len(sup_xs_m) - 1) else "F2")
        for sy in (y_mid - bw_p / 2, y_mid + bw_p / 2):
            _rect(msp, px - ft_sz / 2, sy - ft_sz / 2, px + ft_sz / 2, sy + ft_sz / 2, "FOUNDATION")
            _rect(msp, px - 2.0, sy - 2.0, px + 2.0, sy + 2.0, "CONC_OUTLINE")
        _txt(msp, px + 4.8, y_mid + bw_p / 2 + 3.0, mk, h=1.8, layer="TEXT_TITLE")

    # Staircase / Escalator / Ramp / Lift wings matching all 6 layouts (H/I/inline_split/U/Z/L_skywalk)
    ends_plan = [(x_orig + 0.5 * L_land * sc, -1), (x_orig + (L_main - 0.5 * L_land) * sc, 1)]
    is_pile_sub = cfg.get("foundation_type") == "bored_piles"
    if is_pile_sub:
        for idx, xm in enumerate(sup_xs_m):
            px = x_orig + xm * sc
            for sy in (y_mid - bw_p / 2, y_mid + bw_p / 2):
                for ox in (-2.5, 2.5):
                    for oy in (-2.5, 2.5):
                        msp.add_circle((px + ox, sy + oy), 1.0, dxfattribs={"layer": "REBAR_MAIN"})
    for end_x, e_sgn in ends_plan:
        if layout in ("H_plan", "inline_split"):
            wing_dirs = [-1, 1]
        elif layout == "Z_plan":
            wing_dirs = [-1] if e_sgn < 0 else [1]
        else:
            wing_dirs = [-1]
        for wdir in wing_dirs:
            want_st = cfg["n_stairs"] > 0 and (layout != "inline_split" or wdir < 0)
            want_es = cfg["n_escalators"] > 0 and (layout != "inline_split" or wdir > 0)
            if want_st:
                for k in range(1, 4):
                    wy = y_mid + wdir * (bw_p / 2 + k * 14.0)
                    for ox in (-7.0, 7.0):
                        _rect(msp, end_x + ox - 3.2, wy - 3.2, end_x + ox + 3.2, wy + 3.2, "FOUNDATION")
                        _rect(msp, end_x + ox - 1.2, wy - 1.2, end_x + ox + 1.2, wy + 1.2, "CONC_OUTLINE")
                    if k == 2:
                        _txt(msp, end_x + 11.5, wy - 1.0, "F4/F5", h=1.6, layer="TEXT_NOTE")
            if want_es:
                py_pit = y_mid + wdir * (bw_p / 2 + 24.0)
                _rect(msp, end_x - 3.5, py_pit - 8.0, end_x + 3.5, py_pit + 8.0, "ESCALATOR")
                _txt(msp, end_x, py_pit - 0.8, "ESC PIT", h=1.4, layer="ESCALATOR", align="CENTER")
        if cfg.get("n_lifts", 0) > 0:
            lx_p = end_x + e_sgn * 14.0
            _rect(msp, lx_p - 4.5, y_mid - 4.5, lx_p + 4.5, y_mid + 4.5, "ESCALATOR")
            _txt(msp, lx_p, y_mid - 0.8, "LIFT", h=1.35, layer="TEXT_TITLE", align="CENTER")

    if layout == "L_skywalk" and cfg.get("skywalk_arm_m", 0) > 2.0:
        arm_h = min(50.0, cfg["skywalk_arm_m"] * sc * 0.65)
        _rect(msp, x_orig, y_mid + bw_p / 2, x_orig + bw_p, y_mid + bw_p / 2 + arm_h, "GRID")
        _txt(msp, x_orig + bw_p + 2.0, y_mid + bw_p / 2 + arm_h * 0.5, f"SKYWALK ARM ({cfg['skywalk_arm_m']:.1f}m)", h=1.8, layer="TEXT_TITLE")

    _dim_h(msp, x_orig, x_orig + L_main * sc, y_mid - bw_p / 2 - 48.0, f"TOTAL MAIN LENGTH = {L_main:.2f} m")

    # 2. Footing Schedule Table [x: 16..196, y: 144 down]
    ft_rows = [["MARK", "NOS", "L (mm)", "B (mm)", "D (mm)", "Df (m)", "R1 (LONG)", "R2 (SHORT)", "R3/R4 TOP"]]
    for ft in analysis["footings"]:
        ft_rows.append([ft["mark"], str(ft["nos"]), str(ft["L_mm"]), str(ft["B_mm"]), str(ft["D_mm"]), f"{ft['df_m']:.2f}", ft["r1"], ft["r2"], ft["r3"]])
    _draw_table(msp, 16.0, 140.0, "FOOTING SCHEDULE (RCDC VERIFIED):-", [14, 11, 16, 16, 15, 15, 27, 27, 26], ft_rows, row_h=5.2)

    # 3. Typical Isolated Footing Section A-A [x: 200..265, y: 20..120]
    fx, fy = 232.0, 42.0
    _txt(msp, fx, 134.0, "TYP. ISOLATED FOOTING SEC A-A", h=2.1, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, fx - 24.0, fy - 4.0, fx + 24.0, fy, "HATCH_LIGHT")  # 100mm PCC
    _rect(msp, fx - 22.0, fy, fx + 22.0, fy + 10.0, "FOUNDATION")  # Footing pad
    _rect(msp, fx - 7.0, fy + 10.0, fx + 7.0, fy + 58.0, "CONC_OUTLINE")  # Pedestal to +300/+600
    _rect(msp, fx - 5.0, fy + 58.0, fx + 5.0, fy + 78.0, "STEEL_MAIN")  # Steel column
    _line(msp, fx - 28.0, fy + 50.0, fx + 28.0, fy + 50.0, "GRID")  # NGL +-0.00
    _txt(msp, fx + 27.0, fy + 51.0, "N.G.L (±0.00)", h=1.6, layer="TEXT_NOTE")
    _txt(msp, fx + 9.0, fy + 59.0, "T.O.P PED (+300)", h=1.5, layer="TEXT_NOTE")
    _line(msp, fx - 20.0, fy + 2.0, fx + 20.0, fy + 2.0, "REBAR_MAIN")
    _line(msp, fx - 5.5, fy + 2.0, fx - 5.5, fy + 56.0, "REBAR_MAIN")
    _line(msp, fx + 5.5, fy + 2.0, fx + 5.5, fy + 56.0, "REBAR_MAIN")
    _dim_v(msp, fx - 27.0, fy, fy + 50.0, f"Df={cfg['df_main_m']:.2f}m")
    _txt(msp, fx, fy - 8.0, "100mm M15 PCC OVER COMPACTED EARTH", h=1.5, layer="TEXT_NOTE", align="CENTER")

    # 4. Typical Escalator Pit Section 1-1 [x: 274..335, y: 20..120]
    ex, ey = 305.0, 42.0
    _txt(msp, ex, 134.0, "TYP. ESCALATOR PIT SEC 1-1", h=2.1, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, ex - 24.0, ey - 3.5, ex + 24.0, ey, "HATCH_LIGHT")  # PCC
    _rect(msp, ex - 22.0, ey, ex + 22.0, ey + 6.0, "FOUNDATION")  # 200mm base slab
    _rect(msp, ex - 22.0, ey + 6.0, ex - 16.0, ey + 34.0, "FOUNDATION")  # Left 230mm wall
    _rect(msp, ex + 16.0, ey + 6.0, ex + 22.0, ey + 34.0, "FOUNDATION")  # Right 230mm wall
    _line(msp, ex - 26.0, ey + 34.0, ex + 26.0, ey + 34.0, "GRID")
    _txt(msp, ex, ey + 20.0, "ESCALATOR PIT", h=1.9, layer="ESCALATOR", align="CENTER")
    _txt(msp, ex, ey + 15.0, "CLEAR DEPTH = 1100 mm", h=1.5, layer="TEXT_NOTE", align="CENTER")
    _txt(msp, ex, ey + 10.5, "T10@150 c/c BOTH WAYS", h=1.5, layer="REBAR_MAIN", align="CENTER")
    _dim_v(msp, ex - 25.0, ey, ey + 34.0, "1300mm")
    return doc


def _build_sheet_sub02(analysis: dict[str, Any]) -> Any:
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_SHEET_SPECS[1], 2)
    cfg = analysis["config"]
    geo = analysis["geometry"]

    # 1. Schedule of Pedestals (P1, P2) with Tie-Set Cross-Section Diagrams [x: 16..330, y: 175..275]
    _txt(msp, 175.0, 276.0, "PEDESTAL SCHEDULE (P1, P2) & TIE-SET DETAILING", h=3.0, layer="TEXT_TITLE", align="CENTER")
    ped_rows = [["MARK", "SIZE (mm)", "NOS", "HEIGHT (m)", "MAIN REBAR", "TIES SET", "CONC MIX"]]
    for pd in analysis["pedestals"]:
        ped_rows.append([pd["mark"], pd["size_mm"], str(pd["nos"]), f"{pd['H_m']:.2f}", pd["main_rebar"], pd["ties"], pd["mix"]])
    _draw_table(msp, 18.0, 265.0, "SCHEDULE OF RCC PEDESTALS (FOUNDATION LVL TO PLINTH LVL):-", [16, 28, 12, 22, 28, 48, 20], ped_rows, row_h=6.0)

    # Pedestal Cross-Section Diagrams P1 & P2 [x: 205..330]
    for idx, (lbl, sz, nbars) in enumerate([("P1 MAIN PEDESTAL", f"{cfg['ped_main_mm']}x{cfg['ped_main_mm']}", 5), ("P2 STAIR PEDESTAL", f"{cfg['ped_stair_mm']}x{cfg['ped_stair_mm']}", 4)]):
        cx = 232.0 + idx * 64.0
        cy = 236.0
        s = 28.0 if idx == 0 else 23.0
        _rect(msp, cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2, "CONC_OUTLINE")
        _rect(msp, cx - s / 2 + 2.5, cy - s / 2 + 2.5, cx + s / 2 - 2.5, cy + s / 2 - 2.5, "REBAR_SEC")
        # Inner cross-ties
        _line(msp, cx - s / 2 + 2.5, cy, cx + s / 2 - 2.5, cy, "REBAR_SEC")
        _line(msp, cx, cy - s / 2 + 2.5, cx, cy + s / 2 - 2.5, "REBAR_SEC")
        for bi in range(nbars):
            u = -s / 2 + 3.0 + bi * ((s - 6.0) / max(1, nbars - 1))
            for v in (-s / 2 + 3.0, s / 2 - 3.0):
                msp.add_circle((cx + u, cy + v), 0.75, dxfattribs={"layer": "REBAR_MAIN"})
                msp.add_circle((cx + v, cy + u), 0.75, dxfattribs={"layer": "REBAR_MAIN"})
        _txt(msp, cx, cy - s / 2 - 5.5, f"{lbl} ({sz})", h=1.8, layer="TEXT_TITLE", align="CENTER")

    # 2. Plinth Beam Schedule + Typical Beam Reinforcement Detailing (0.25L / 0.15L) [x: 18..330, y: 20..165]
    pb_rows = [["MARK", "SIZE (mm)", "TOT LEN (m)", "TOP R/F", "BOT R/F", "STIRRUPS (S1/S2)"]]
    for pb in analysis["plinth_beams"]:
        pb_rows.append([pb["mark"], pb["size_mm"], f"{pb['total_len_m']:.1f}", pb["top_rf"], pb["bot_rf"], pb["stirrups"]])
    _draw_table(msp, 18.0, 152.0, "PLINTH BEAM SCHEDULE (PB1, PB2):-", [18, 28, 26, 24, 24, 52], pb_rows, row_h=6.0)

    # Stirrups Schedule Box
    _draw_table(
        msp, 204.0, 152.0, "STIRRUPS SCHEDULE:", [20, 48],
        [["MARK", "DESCRIPTION"], ["S1", "T8-(2L) @ 100 c/c (0.15L END)"], ["S2", "T8-(2L) @ 150 c/c (MID SPAN)"]],
        row_h=6.0,
    )

    # Typical Longitudinal Elevation of Plinth Beam (GMDA 0.25L Top Extra / 0.15L S1 Zones!)
    bx0, by0, bL, bH = 24.0, 56.0, 210.0, 26.0
    _txt(msp, bx0 + bL / 2, by0 + bH + 14.0, "TYPICAL REINFORCEMENT DETAILING IN PLINTH BEAM (0.25L / 0.15L)", h=2.3, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, bx0, by0, bx0 + bL, by0 + bH, "CONC_OUTLINE")
    # Support columns
    for sx in (bx0, bx0 + bL / 2, bx0 + bL):
        _rect(msp, sx - 5.0, by0 - 12.0, sx + 5.0, by0 + bH + 10.0, "GRID")
    # Top & Bottom main bars + 0.25L extra
    _line(msp, bx0 - 3.0, by0 + bH - 3.0, bx0 + bL + 3.0, by0 + bH - 3.0, "REBAR_MAIN")
    _line(msp, bx0 - 3.0, by0 + 3.0, bx0 + bL + 3.0, by0 + 3.0, "REBAR_MAIN")
    _line(msp, bx0, by0 + bH - 6.0, bx0 + 0.25 * (bL / 2), by0 + bH - 6.0, "REBAR_MAIN")
    _line(msp, bx0 + bL / 2 - 0.25 * (bL / 2), by0 + bH - 6.0, bx0 + bL / 2 + 0.25 * (bL / 2), by0 + bH - 6.0, "REBAR_MAIN")
    _line(msp, bx0 + bL - 0.25 * (bL / 2), by0 + bH - 6.0, bx0 + bL, by0 + bH - 6.0, "REBAR_MAIN")
    _dim_h(msp, bx0, bx0 + 0.25 * (bL / 2), by0 + bH + 4.0, "0.25L")
    _dim_h(msp, bx0 + 0.15 * (bL / 2), bx0 + 0.85 * (bL / 2), by0 - 8.0, "S2 (MID ZONE)")
    _txt(msp, bx0 + 8.0, by0 - 8.0, "S1 (0.15L)", h=1.6, layer="DIM_LINE")

    # Plinth Beam Cross-Section PB1 (230x450)
    cx_pb, cy_pb = 286.0, 68.0
    _rect(msp, cx_pb - 10.0, cy_pb - 18.0, cx_pb + 10.0, cy_pb + 18.0, "CONC_OUTLINE")
    _rect(msp, cx_pb - 7.5, cy_pb - 15.5, cx_pb + 7.5, cy_pb + 15.5, "REBAR_SEC")
    for rx in (-6.5, 6.5):
        for ry in (-14.5, 14.5):
            msp.add_circle((cx_pb + rx, cy_pb + ry), 0.9, dxfattribs={"layer": "REBAR_MAIN"})
    _txt(msp, cx_pb, cy_pb - 24.0, f"PB1 ({cfg['plinth_b_mm']}x{cfg['plinth_d_mm']})", h=2.0, layer="TEXT_TITLE", align="CENTER")
    _txt(msp, cx_pb + 12.0, cy_pb + 14.0, "2-T16 TOP", h=1.6, layer="REBAR_MAIN")
    _txt(msp, cx_pb + 12.0, cy_pb - 14.0, "2-T16 BOT", h=1.6, layer="REBAR_MAIN")
    _txt(msp, cx_pb + 12.0, cy_pb, "S1/S2 T8-2L", h=1.6, layer="REBAR_SEC")
    return doc


def _build_sheet_sup01(analysis: dict[str, Any]) -> Any:
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_SHEET_SPECS[2], 3)
    cfg = analysis["config"]
    geo = analysis["geometry"]
    spans = geo["spans_m"]
    L_land = geo["landing_len_m"]
    L_main = geo["main_spans_sum_m"] + 2.0 * L_land
    H_clr = geo["clear_headroom_m"]
    H_tr = geo["truss_depth_m"]
    H_rf = geo["roof_apex_level_m"]

    # 1. Longitudinal Elevation (SECTION A-A) — Type-Aware across all 9 FOB Systems [x: 18..272, y: 120..255]
    ftype = str(cfg.get("fob_type") or "warren_truss")
    sup_t = str(cfg.get("support_type") or "twin_braced_portal")
    _txt(msp, 145.0, 274.0, f"LONGITUDINAL ELEVATION (SEC A-A) - {ftype.replace('_', ' ').upper()} FOB", h=2.8, layer="TEXT_TITLE", align="CENTER")
    sc_x = min(230.0 / max(20.0, L_main), 4.2)
    sc_y = min(78.0 / max(8.0, H_rf), 7.2)
    x0, y0 = 28.0, 142.0
    y_deck = y0 + H_clr * sc_y
    y_top = y0 + (H_clr + H_tr) * sc_y
    y_roof = y0 + H_rf * sc_y

    # Ground line
    _line(msp, x0 - 8.0, y0, x0 + L_main * sc_x + 8.0, y0, "GRID")
    _txt(msp, x0 - 9.0, y0 - 0.5, "0.00 (NGL)", h=1.5, layer="DIM_LINE", align="RIGHT")
    _txt(msp, x0 - 9.0, y_deck - 0.5, f"+{H_clr:.2f}m", h=1.6, layer="TEXT_TITLE", align="RIGHT")
    _txt(msp, x0 - 9.0, y_top - 0.5, f"+{H_clr+H_tr:.2f}m", h=1.6, layer="TEXT_TITLE", align="RIGHT")
    if cfg["roof_type"] != "open":
        _txt(msp, x0 - 9.0, y_roof - 0.5, f"+{H_rf:.2f}m", h=1.5, layer="ROOF_ARCH", align="RIGHT")

    # Support columns + portal bracing
    sup_xs_m = [0.0, L_land]
    acc = L_land
    for s in spans[:-1]:
        acc += s
        sup_xs_m.append(acc)
    acc += spans[-1]
    sup_xs_m.extend([acc, acc + L_land])
    is_truss_cad = ftype in ("warren_truss", "pratt_truss", "howe_truss")
    col_top_cad = y_top if is_truss_cad else y_deck
    for idx, xm in enumerate(sup_xs_m):
        px = x0 + xm * sc_x
        w_col = 2.0 if (sup_t in ("rcc_pier", "single_median_pier") and 1 < idx < len(sup_xs_m) - 2) else 1.1
        _rect(msp, px - w_col, y0, px + w_col, col_top_cad, "CONC_OUTLINE" if sup_t == "rcc_pier" else "STEEL_MAIN")
        _txt(msp, px, y0 - 5.5, str(idx + 1), h=1.8, layer="TEXT_TITLE", align="CENTER")
    # Portal bay horizontal bracing between end pairs (0-1 and n-2..n-1)
    if sup_t != "rcc_pier":
        for pair in ((sup_xs_m[0], sup_xs_m[1]), (sup_xs_m[-2], sup_xs_m[-1])):
            pa, pb = x0 + pair[0] * sc_x, x0 + pair[1] * sc_x
            for frac in (0.33, 0.67):
                yb = y0 + frac * (y_deck - y0)
                _line(msp, pa, yb, pb, yb, "STEEL_BRAC")
            _line(msp, pa, y0, pb, y0 + 0.33 * (y_deck - y0), "STEEL_BRAC")
            _line(msp, pa, y0 + 0.33 * (y_deck - y0), pb, y0 + 0.67 * (y_deck - y0), "STEEL_BRAC")

    # Superstructure Type-Specific Elevation Geometry
    if ftype == "bowstring_arch":
        _rect(msp, x0, y_deck - 1.5, x0 + L_main * sc_x, y_deck + 1.5, "STEEL_MAIN")
        arch_h_cad = min(46.0, max(26.0, float(cfg.get("arch_rise_m", 6.2)) * sc_y * 0.72))
        for si in range(1, len(sup_xs_m) - 2):
            xa_c, xb_c = x0 + sup_xs_m[si] * sc_x, x0 + sup_xs_m[si + 1] * sc_x
            pts_a = []
            for hk in range(17):
                u = hk / 16.0
                hx = xa_c + u * (xb_c - xa_c)
                hy = y_deck + 4.0 * arch_h_cad * u * (1.0 - u)
                pts_a.append((hx, hy))
                if 0 < hk < 16 and hk % 2 == 0:
                    _line(msp, hx, y_deck, hx, hy, "STEEL_SEC")
            msp.add_lwpolyline(pts_a, dxfattribs={"layer": "STEEL_MAIN"})
    elif ftype == "cable_stayed":
        _rect(msp, x0, y_deck - 2.0, x0 + L_main * sc_x, y_deck + 1.5, "STEEL_MAIN")
        pyl_idxs = list(range(2, len(sup_xs_m) - 2)) if len(sup_xs_m) > 4 else [1, len(sup_xs_m) - 2]
        for pi in pyl_idxs:
            px = x0 + sup_xs_m[pi] * sc_x
            y_pyl = y_deck + 48.0
            _rect(msp, px - 1.8, y0, px + 1.8, y_pyl, "STEEL_MAIN")
            for st_k in range(1, 6):
                for sgn in (-1, 1):
                    tx = px + sgn * st_k * min(22.0, (L_main * sc_x) / 11.0)
                    if x0 <= tx <= x0 + L_main * sc_x:
                        _line(msp, px, y_pyl - st_k * 5.0, tx, y_deck + 1.5, "REBAR_MAIN")
    elif ftype in ("plate_girder", "steel_box", "composite_deck", "psc_rcc_girder"):
        g_h_c = max(7.0, (y_top - y_deck) * 0.44)
        _rect(msp, x0, y_deck - 1.0, x0 + L_main * sc_x, y_deck + g_h_c, "CONC_OUTLINE" if ftype == "psc_rcc_girder" else "STEEL_MAIN")
        if cfg["roof_type"] != "open":
            _line(msp, x0, y_roof, x0 + L_main * sc_x, y_roof, "ROOF_ARCH")
            for k in range(0, 11):
                xk = x0 + k * (L_main * sc_x) / 10.0
                _line(msp, xk, y_deck + g_h_c, xk, y_roof, "STEEL_SEC")
    else:
        _line(msp, x0, y_deck, x0 + L_main * sc_x, y_deck, "STEEL_MAIN")
        _line(msp, x0, y_top, x0 + L_main * sc_x, y_top, "STEEL_MAIN")
        if cfg["roof_type"] != "open":
            _line(msp, x0, y_roof, x0 + L_main * sc_x, y_roof, "ROOF_ARCH")
        n_pan = max(8, int(round(L_main / max(1.8, cfg["panel_spacing_m"]))))
        dx_p = (L_main * sc_x) / n_pan
        for k in range(n_pan + 1):
            xk = x0 + k * dx_p
            _line(msp, xk, y_deck, xk, y_top, "STEEL_SEC")
            if 0 < k < n_pan - 1:
                xnx = x0 + (k + 1) * dx_p
                go_up = (k >= n_pan / 2) if ftype == "pratt_truss" else ((k < n_pan / 2) if ftype == "howe_truss" else (k % 2 == 0))
                if go_up:
                    _line(msp, xk, y_deck, xnx, y_top, "STEEL_SEC")
                else:
                    _line(msp, xk, y_top, xnx, y_deck, "STEEL_SEC")
    # Handrail line (+1.2m above deck)
    _line(msp, x0, y_deck + 1.2 * sc_y, x0 + L_main * sc_x, y_deck + 1.2 * sc_y, "STEEL_BRAC")

    # Span dimensions
    for i in range(len(sup_xs_m) - 1):
        xa, xb = x0 + sup_xs_m[i] * sc_x, x0 + sup_xs_m[i + 1] * sc_x
        _dim_h(msp, xa, xb, y0 - 12.0, f"{sup_xs_m[i+1]-sup_xs_m[i]:.2f}m")
    _dim_h(msp, x0, x0 + L_main * sc_x, y0 - 20.0, f"OVERALL C/C = {L_main:.2f} m")

    # 2. Cross-Section (SECTION B-B) — Support & Superstructure Aware! [x: 284..336, y: 142..245]
    cx_b = 310.0
    bw_b = max(20.0, geo["walkway_width_m"] * sc_y)
    _txt(msp, cx_b, 256.0, "SECTION B-B (PORTAL)", h=2.0, layer="TEXT_TITLE", align="CENTER")
    _line(msp, cx_b - bw_b / 2 - 5.0, y0, cx_b + bw_b / 2 + 5.0, y0, "GRID")
    if sup_t == "single_median_pier":
        _rect(msp, cx_b - 2.6, y0, cx_b + 2.6, y_deck - 3.0, "STEEL_MAIN")
        _rect(msp, cx_b - bw_b / 2 - 1.5, y_deck - 3.5, cx_b + bw_b / 2 + 1.5, y_deck, "STEEL_MAIN")
        _line(msp, cx_b - 2.6, y_deck - 12.0, cx_b - bw_b / 2, y_deck - 3.5, "STEEL_BRAC")
        _line(msp, cx_b + 2.6, y_deck - 12.0, cx_b + bw_b / 2, y_deck - 3.5, "STEEL_BRAC")
    else:
        col_lay = "CONC_OUTLINE" if sup_t == "rcc_pier" else "STEEL_MAIN"
        _rect(msp, cx_b - bw_b / 2 - 1.2, y0, cx_b - bw_b / 2 + 1.2, col_top_cad, col_lay)
        _rect(msp, cx_b + bw_b / 2 - 1.2, y0, cx_b + bw_b / 2 + 1.2, col_top_cad, col_lay)
        if sup_t == "rcc_pier":
            _rect(msp, cx_b - bw_b / 2 - 2.5, y_deck - 4.0, cx_b + bw_b / 2 + 2.5, y_deck, "CONC_OUTLINE")
        else:
            for k in range(3):
                ya = y0 + k * (y_deck - y0) / 3.0
                yb = y0 + (k + 1) * (y_deck - y0) / 3.0
                _line(msp, cx_b - bw_b / 2, ya, cx_b + bw_b / 2, yb, "STEEL_BRAC")
                _line(msp, cx_b + bw_b / 2, ya, cx_b - bw_b / 2, yb, "STEEL_BRAC")
    _line(msp, cx_b - bw_b / 2, y_deck, cx_b + bw_b / 2, y_deck, "STEEL_MAIN")
    if is_truss_cad:
        _line(msp, cx_b - bw_b / 2, y_top, cx_b + bw_b / 2, y_top, "STEEL_MAIN")
    elif ftype == "steel_box":
        msp.add_lwpolyline([(cx_b - bw_b * 0.4, y_deck), (cx_b - bw_b * 0.28, y_deck - 6.0), (cx_b + bw_b * 0.28, y_deck - 6.0), (cx_b + bw_b * 0.4, y_deck)], dxfattribs={"layer": "STEEL_MAIN"})
    if cfg["roof_type"] != "open" and ftype not in ("bowstring_arch", "cable_stayed"):
        pts_arch = [(cx_b - bw_b / 2 + (bw_b * i / 10.0), y_top + (y_roof - y_top) * 4.0 * (i / 10.0) * (1.0 - i / 10.0)) for i in range(11)]
        msp.add_lwpolyline(pts_arch, dxfattribs={"layer": "ROOF_ARCH"})
    _dim_h(msp, cx_b - bw_b / 2, cx_b + bw_b / 2, y0 - 8.0, f"B={geo['walkway_width_m']:.2f}m")

    # 3. Detail of BP1 (Base Plate Plan & Section 1-1) + Anchor Bolt Schedule [x: 18..335, y: 18..110]
    bp1 = analysis["base_plates"][0]
    bx, by = 52.0, 68.0
    _txt(msp, bx, 102.0, f"DETAIL OF BP1 ({bp1['plate_mm']})", h=2.0, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, bx - 22.0, by - 22.0, bx + 22.0, by + 22.0, "STEEL_MAIN")
    _rect(msp, bx - 10.0, by - 10.0, bx + 10.0, by + 10.0, "STEEL_SEC")
    for ox in (-16.0, -5.5, 5.5, 16.0):
        for oy in (-16.0, 16.0):
            msp.add_circle((bx + ox, by + oy), 1.3, dxfattribs={"layer": "REBAR_MAIN"})
    for oy in (-5.5, 5.5):
        for ox in (-16.0, 16.0):
            msp.add_circle((bx + ox, by + oy), 1.3, dxfattribs={"layer": "REBAR_MAIN"})
    _txt(msp, bx, by - 27.5, f"{bp1['bolts']} | {bp1['stiffener']}", h=1.5, layer="TEXT_NOTE", align="CENTER")

    # Section 1-1 (Base Plate + Grout + Anchor Bolt on Pedestal)
    sx1, sy1 = 116.0, 56.0
    _txt(msp, sx1, 102.0, "SECTION 1-1 (BASE PLATE)", h=1.9, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, sx1 - 20.0, sy1 - 16.0, sx1 + 20.0, sy1, "CONC_OUTLINE")
    _rect(msp, sx1 - 17.0, sy1, sx1 + 17.0, sy1 + 3.0, "HATCH_LIGHT")  # 50mm grout
    _rect(msp, sx1 - 16.0, sy1 + 3.0, sx1 + 16.0, sy1 + 6.0, "STEEL_MAIN")  # Base plate
    _rect(msp, sx1 - 7.0, sy1 + 6.0, sx1 + 7.0, sy1 + 32.0, "STEEL_MAIN")  # Col
    _line(msp, sx1 - 15.0, sy1 + 6.0, sx1 - 7.0, sy1 + 18.0, "STEEL_SEC")  # Stiffener
    _line(msp, sx1 + 15.0, sy1 + 6.0, sx1 + 7.0, sy1 + 18.0, "STEEL_SEC")
    for abx in (sx1 - 12.0, sx1 + 12.0):
        _line(msp, abx, sy1 - 13.0, abx, sy1 + 9.0, "REBAR_MAIN")
    _txt(msp, sx1, sy1 - 21.0, "50mm NON-SHRINK GROUT + ANCHOR BOLTS", h=1.45, layer="TEXT_NOTE", align="CENTER")

    # Anchor Bolt Schedule Table
    ab_rows = [["MARK", "BASE PLATE", "BOLTS", "HOLE", "EMBED", "LEN", "GROUT"]]
    for bp in analysis["base_plates"]:
        ab_rows.append([bp["mark"], bp["plate_mm"], bp["bolts"], f"Ø{bp['hole_mm']}", f"{bp['embed_mm']}", f"{bp['anc_len_mm']}", f"{bp['grout_mm']}mm"])
    _draw_table(msp, 152.0, 96.0, "SCHEDULE FOR ANCHOR BOLT & BASE PLATES:-", [15, 30, 44, 15, 18, 16, 18], ab_rows, row_h=6.0)
    return doc


def _build_sheet_sup02(analysis: dict[str, Any]) -> Any:
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_SHEET_SPECS[3], 4)
    cfg = analysis["config"]
    geo = analysis["geometry"]
    L_main = geo["main_spans_sum_m"] + 2.0 * geo["landing_len_m"]
    sc_x = min(295.0 / max(20.0, L_main), 4.8)
    plan_w = L_main * sc_x
    plan_h = 22.0
    x0 = 22.0
    n_pan = max(8, int(round(L_main / max(1.8, cfg["panel_spacing_m"]))))
    dx = plan_w / n_pan

    plans = [
        (246.0, f"BOTTOM FRAMING PLAN AT +{geo['deck_level_m']:.2f}m ({cfg['chord_section']} / {cfg['web_section']})", "truss"),
        (202.0, f"CHEQUERED PLATE DECK PLAN AT +{geo['deck_level_m']+0.10:.2f}m ({cfg['deck_type'].upper()})", "cheq"),
        (158.0, f"TOP CHORD PLAN AT +{geo['top_chord_level_m']:.2f}m ({cfg['chord_section']} / {cfg['web_section']})", "truss"),
        (114.0, f"ROOF PURLIN PLAN AT +{geo['roof_apex_level_m']:.2f}m ({cfg['purlin_section']} & SHS 80x80x5)", "purlin"),
    ]
    for y_base, ttl, kind in plans:
        _rect(msp, x0, y_base, x0 + plan_w, y_base + plan_h, "STEEL_MAIN")
        for k in range(n_pan + 1):
            xk = x0 + k * dx
            _line(msp, xk, y_base, xk, y_base + plan_h, "STEEL_SEC")
            if k < n_pan and kind == "truss":
                if k % 2 == 0:
                    _line(msp, xk, y_base, xk + dx, y_base + plan_h, "STEEL_BRAC")
                else:
                    _line(msp, xk, y_base + plan_h, xk + dx, y_base, "STEEL_BRAC")
        if kind == "cheq":
            for r_i in range(1, 3):
                _line(msp, x0, y_base + r_i * (plan_h / 3.0), x0 + plan_w, y_base + r_i * (plan_h / 3.0), "HATCH_LIGHT")
        elif kind == "purlin":
            for r_i in range(1, 4):
                _line(msp, x0, y_base + r_i * (plan_h / 4.0), x0 + plan_w, y_base + r_i * (plan_h / 4.0), "ROOF_ARCH")
        _txt(msp, x0 + plan_w / 2, y_base - 4.5, ttl, h=1.85, layer="TEXT_TITLE", align="CENTER")

    # Connection Plates CP1..CP4 Details & Schedule [x: 20..330, y: 20..92]
    for idx, cp in enumerate(analysis.get("connection_plates", [])[:4]):
        cx = 52.0 + idx * 76.0
        cy = 58.0
        _rect(msp, cx - 18.0, cy - 18.0, cx + 18.0, cy + 18.0, "STEEL_MAIN")
        _rect(msp, cx - 8.5, cy - 8.5, cx + 8.5, cy + 8.5, "STEEL_SEC")
        for bx in (-13.0, -4.5, 4.5, 13.0):
            for by in (-13.0, 13.0):
                msp.add_circle((cx + bx, cy + by), 1.1, dxfattribs={"layer": "REBAR_MAIN"})
        _txt(msp, cx, cy - 22.5, f"DETAIL OF {cp['mark']}", h=1.9, layer="TEXT_TITLE", align="CENTER")
        _txt(msp, cx, cy - 26.5, f"{cp['plate_mm']} | {cp['bolts'][:18]}", h=1.45, layer="TEXT_NOTE", align="CENTER")
    return doc


def _build_sheet_sup03(analysis: dict[str, Any]) -> Any:
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_SHEET_SPECS[4], 5)
    cfg = analysis["config"]
    geo = analysis["geometry"]
    H_clr = geo["clear_headroom_m"]
    is_h = cfg.get("layout_plan") == "H_plan"

    # 1. Staircase Elevation (SECTION D-D — Double Butterfly if H-Plan, Single Wing if I/L-Plan!) [x: 22..330, y: 155..272]
    _txt(msp, 175.0, 274.0, f"STAIRCASE SIDE ELEVATION (SECTION D-D) — {'H-PLAN DOUBLE BUTTERFLY' if is_h else 'SINGLE ACCESS FLIGHT'}", h=2.6, layer="TEXT_TITLE", align="CENTER")
    cx_m = 175.0
    y0 = 172.0
    y_dk = y0 + 52.0
    y_rf = y_dk + 24.0
    _line(msp, 24.0, y0, 330.0, y0, "GRID")
    # Center bridge landing portal
    _rect(msp, cx_m - 12.0, y0, cx_m + 12.0, y_rf, "STEEL_MAIN")
    _line(msp, cx_m - 12.0, y_dk, cx_m + 12.0, y_dk, "STEEL_MAIN")
    _line(msp, cx_m - 12.0, y0, cx_m + 12.0, y_dk * 0.5 + y0 * 0.5, "STEEL_BRAC")
    _line(msp, cx_m + 12.0, y0, cx_m - 12.0, y_dk * 0.5 + y0 * 0.5, "STEEL_BRAC")
    _txt(msp, cx_m, y_dk + 3.0, f"+{H_clr:.2f}m", h=1.7, layer="TEXT_TITLE", align="CENTER")

    dirs = (-1, 1) if is_h else (-1,)
    for d in dirs:
        x_s0 = cx_m + d * 12.0
        x_mid1 = cx_m + d * 55.0
        x_mid2 = cx_m + d * 68.0
        x_bot = cx_m + d * 120.0
        y_mid = y0 + 26.0
        # Stringer flights + mid landing
        _line(msp, x_s0, y_dk, x_mid1, y_mid, "STEEL_MAIN")
        _line(msp, x_s0, y_dk - 3.5, x_mid1, y_mid - 3.5, "STEEL_MAIN")
        _line(msp, x_mid1, y_mid, x_mid2, y_mid, "STEEL_MAIN")
        _line(msp, x_mid2, y_mid, x_bot, y0 + 2.0, "STEEL_MAIN")
        _line(msp, x_mid2, y_mid - 3.5, x_bot, y0 - 1.5, "STEEL_MAIN")
        # Canopy roof parallel to stairs
        if cfg["roof_type"] != "open":
            _line(msp, x_s0, y_rf, x_mid1, y_mid + 24.0, "ROOF_ARCH")
            _line(msp, x_mid1, y_mid + 24.0, x_mid2, y_mid + 24.0, "ROOF_ARCH")
            _line(msp, x_mid2, y_mid + 24.0, x_bot, y0 + 24.0, "ROOF_ARCH")
        # Stepped stair columns (Type 1..4)
        for sx, sy in ((x_mid1, y_mid), (x_mid2, y_mid), (x_bot, y0 + 2.0)):
            _line(msp, sx, y0, sx, sy + 24.0, "STEEL_SEC")
            _txt(msp, sx, y0 - 4.5, "BP2", h=1.4, layer="TEXT_NOTE", align="CENTER")

    # 2. Typical Tread & Riser Detail (300x150, SHS 80x80x5, 10mm Cheq Plate) [x: 20..145, y: 30..140]
    tx, ty = 32.0, 56.0
    _txt(msp, 82.0, 134.0, "TYP. DETAIL OF TREAD & RISER (300x150)", h=2.0, layer="TEXT_TITLE", align="CENTER")
    for s_i in range(3):
        sx = tx + s_i * 26.0
        sy = ty + s_i * 15.0
        _line(msp, sx, sy, sx, sy + 15.0, "STEEL_MAIN")
        _line(msp, sx, sy + 15.0, sx + 26.0, sy + 15.0, "STEEL_MAIN")
        _rect(msp, sx + 6.0, sy + 9.0, sx + 16.0, sy + 14.5, "STEEL_SEC")
    _txt(msp, tx + 38.0, ty + 62.0, "10mm CHEQ. PLATE OVER SHS 80x80x5", h=1.55, layer="TEXT_NOTE", align="CENTER")
    _txt(msp, tx + 38.0, ty + 56.0, "TOE GUARD FLAT 100x5 | HANDRAIL CHS 42.4x3.2", h=1.5, layer="STEEL_BRAC", align="CENTER")
    _dim_h(msp, tx, tx + 26.0, ty - 6.0, "300 TREAD")
    _dim_v(msp, tx - 3.0, ty, ty + 15.0, "150 RISER")

    # 3. Typical Detail of Escalator & Pit [x: 162..330, y: 24..140]
    ex0, ey0 = 182.0, 48.0
    _txt(msp, 246.0, 134.0, "TYP. DETAIL OF 30° ESCALATOR & RCC PIT", h=2.0, layer="TEXT_TITLE", align="CENTER")
    # Pit
    _rect(msp, ex0, ey0 - 16.0, ex0 + 46.0, ey0, "FOUNDATION")
    _rect(msp, ex0 + 4.0, ey0 - 12.0, ex0 + 42.0, ey0, "CONC_OUTLINE")
    _line(msp, ex0 - 6.0, ey0, ex0 + 135.0, ey0, "GRID")
    # Inclined escalator truss up to +H_clr steel beam
    _line(msp, ex0 + 18.0, ey0, ex0 + 108.0, ey0 + 62.0, "ESCALATOR")
    _line(msp, ex0 + 38.0, ey0 - 8.0, ex0 + 124.0, ey0 + 52.0, "ESCALATOR")
    _line(msp, ex0 + 108.0, ey0 + 62.0, ex0 + 134.0, ey0 + 62.0, "STEEL_MAIN")
    _txt(msp, ex0 + 124.0, ey0 + 65.0, f"+{H_clr:.2f}m STEEL BEAM", h=1.55, layer="TEXT_TITLE", align="CENTER")
    _txt(msp, ex0 + 23.0, ey0 - 7.5, "PIT 1100 DEEP", h=1.45, layer="ESCALATOR", align="CENTER")
    _txt(msp, ex0 + 23.0, ey0 - 21.5, "230mm WALL | T10@150 c/c BOTH WAYS | 100mm PCC", h=1.45, layer="TEXT_NOTE", align="CENTER")
    return doc


def _build_sheet_fab01(analysis: dict[str, Any]) -> Any:
    """Shop Fabrication Sheet modeled on CD Chowk 50.75m R1 & Sector-14 29m R1 (Splices, Welds, Bent Cheq Plate, Pipe Railing)."""
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_FAB_SHEET_SPECS[0], 6)
    cfg = analysis["config"]

    _txt(msp, 175.0, 274.0, f"SHOP FABRICATION DETAILS — {cfg['fob_type'].upper()} ({cfg['steel_grade']})", h=2.8, layer="TEXT_TITLE", align="CENTER")

    # 1. Chord Field Splice Detail (SP1 / SP) [x: 22..168, y: 172..258]
    _txt(msp, 95.0, 258.0, "DETAIL-X: CHORD FIELD SPLICE (MKD-SP / SP1)", h=2.1, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, 24.0, 206.0, 88.0, 224.0, "STEEL_MAIN")
    _rect(msp, 96.0, 206.0, 164.0, 224.0, "STEEL_MAIN")
    _rect(msp, 88.0, 196.0, 92.0, 234.0, "STEEL_SEC")  # End flange plate 25mm
    _rect(msp, 92.0, 196.0, 96.0, 234.0, "STEEL_SEC")
    for by in (200.0, 210.0, 220.0, 230.0):
        _line(msp, 83.0, by, 101.0, by, "REBAR_MAIN")
    _line(msp, 76.0, 224.0, 88.0, 234.0, "STEEL_BRAC")
    _line(msp, 108.0, 224.0, 96.0, 234.0, "STEEL_BRAC")
    _line(msp, 76.0, 206.0, 88.0, 196.0, "STEEL_BRAC")
    _line(msp, 108.0, 206.0, 96.0, 196.0, "STEEL_BRAC")
    _txt(msp, 92.0, 186.0, f"{cfg['chord_section']} | 25mm END PLATES + 12-M20 GR.8.8 HSFG", h=1.6, layer="TEXT_NOTE", align="CENTER")
    _txt(msp, 92.0, 180.0, "8mm FILLET WELD ALL AROUND | 8mm TRIANGULAR STIFFENERS", h=1.5, layer="DIM_LINE", align="CENTER")

    # 2. Tube-to-Tube Truss Node Gusset & Weld Detail [x: 185..335, y: 172..258]
    _txt(msp, 260.0, 258.0, "DETAIL-A: TUBE-TO-TUBE NODE & WELDING SPEC", h=2.1, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, 196.0, 198.0, 326.0, 212.0, "STEEL_MAIN")
    _line(msp, 255.0, 212.0, 255.0, 248.0, "STEEL_SEC")
    _line(msp, 265.0, 212.0, 265.0, 248.0, "STEEL_SEC")
    _line(msp, 244.0, 212.0, 210.0, 248.0, "STEEL_SEC")
    _line(msp, 252.0, 212.0, 218.0, 248.0, "STEEL_SEC")
    _line(msp, 268.0, 212.0, 302.0, 248.0, "STEEL_SEC")
    _line(msp, 276.0, 212.0, 310.0, 248.0, "STEEL_SEC")
    _txt(msp, 260.0, 186.0, "6mm FILLET WELD (TYP.) | 4mm GROOVE WELD PIPE-TO-PIPE", h=1.55, layer="TEXT_NOTE", align="CENTER")
    _txt(msp, 260.0, 180.0, "ELECTRODE E7018 (IS:814) | 100% DPT & 10% UT ON SPLICES", h=1.5, layer="DIM_LINE", align="CENTER")

    # 3. Pipe Railing Panel (40NB / 25NB) & RBP Base Plate [x: 22..168, y: 36..158]
    _txt(msp, 95.0, 152.0, "PIPE RAILING ELEVATION (MKD-RP1..RP7 & RBP)", h=2.0, layer="TEXT_TITLE", align="CENTER")
    _line(msp, 28.0, 62.0, 162.0, 62.0, "STEEL_MAIN")  # Deck
    _line(msp, 28.0, 114.0, 162.0, 114.0, "STEEL_SEC")  # Top rail 1200mm
    _line(msp, 28.0, 99.0, 162.0, 99.0, "STEEL_BRAC")   # Dual handrail 900mm
    _line(msp, 28.0, 92.0, 162.0, 92.0, "STEEL_BRAC")   # Dual handrail 760mm
    for px in (34.0, 66.0, 98.0, 130.0, 156.0):
        _line(msp, px, 62.0, px, 114.0, "STEEL_MAIN")
        _rect(msp, px - 3.0, 60.0, px + 3.0, 62.0, "REBAR_MAIN")
    for bx in range(42, 154, 8):
        _line(msp, float(bx), 66.0, float(bx), 114.0, "HATCH_LIGHT")
    _dim_v(msp, 26.0, 62.0, 114.0, "1200mm")
    _txt(msp, 95.0, 50.0, "40NB TOP/POST + 25NB VERTICALS @120 c/c + 100x5 TOE GUARD", h=1.45, layer="TEXT_NOTE", align="CENTER")
    _txt(msp, 95.0, 44.0, "IRC:103 DUAL HANDRAILS @ +760 & +900mm (CHS 42.4x3.2)", h=1.45, layer="DIM_LINE", align="CENTER")

    # 4. Shop Fabrication Piece-Mark & Material Schedule [x: 180..340, y: 36..158]
    fab_rows = [
        ["MARK", "MEMBER DESCRIPTION", "SECTION / SPEC", "WELD / BOLT"],
        ["C1", "Main Portal Column", cfg["col_section"], "8mm Fillet / BP1"],
        ["BC / TC", "Bottom & Top Chords", cfg["chord_section"], "SP1 12-M20 Gr.8.8"],
        ["SD / SV", "Side Diagonals & Verticals", cfg["web_section"], "6mm Fillet / 4mm Grv"],
        ["DB / HB", "Portal Diagonal & Horz Brace", cfg["bracing_section"], "6mm Fillet All Round"],
        ["R1 / P1", "Canopy Rafter & Purlin", cfg["purlin_section"], "6mm Fillet Weld"],
        ["CQ-1/2", "Anti-Skid Deck & Bent Tread", cfg["deck_type"], "5mm Stitch @ 150 c/c"],
        ["RP / RBP", "Pedestrian Pipe Railing", "40NB / 25NB + 10mm RBP", "4-M12 Anchor / 4mm"],
    ]
    _draw_table(msp, 178.0, 148.0, "SHOP FABRICATION PIECE-MARK SCHEDULE (IS:4923 / IS:2062):-", [18, 48, 46, 46], fab_rows, row_h=6.2)
    return doc


def _build_sheet_fab02(analysis: dict[str, Any]) -> Any:
    """Universal Accessibility Sheet: 1:12-1:20 Ramp + Panoramic Glass Lift Shaft & Pit + IRC:103 Audit."""
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_FAB_SHEET_SPECS[1], 7)
    cfg = analysis["config"]
    geo = analysis["geometry"]
    H_clr = geo["clear_headroom_m"]
    r_grad = cfg["ramp_gradient"]
    r_len = geo.get("ramp_developed_len_m") or round(H_clr * r_grad + 6.0, 1)

    _txt(msp, 175.0, 274.0, "UNIVERSAL ACCESSIBILITY DETAILS — RAMP (HG 2021), GLASS LIFT SHAFT & IRC:103", h=2.6, layer="TEXT_TITLE", align="CENTER")

    # 1. Accessible Multi-Flight Ramp Elevation [x: 22..210, y: 155..256]
    _txt(msp, 116.0, 256.0, f"ACCESSIBLE RAMP ELEVATION (SLOPE 1:{r_grad} · WIDTH {cfg['ramp_width_m']:.2f}m · TOT L={r_len:.1f}m)", h=1.9, layer="TEXT_TITLE", align="CENTER")
    _line(msp, 24.0, 174.0, 206.0, 174.0, "GRID")
    # 3 gentle ramp runs with 2 level rest landings
    pts_r = [(28.0, 174.0), (76.0, 192.0), (92.0, 192.0), (140.0, 210.0), (156.0, 210.0), (196.0, 228.0)]
    msp.add_lwpolyline(pts_r, dxfattribs={"layer": "STEEL_MAIN"})
    msp.add_lwpolyline([(x, y + 6.5) for x, y in pts_r], dxfattribs={"layer": "STEEL_BRAC"})
    for sx, sy in pts_r[1:]:
        _line(msp, sx, 174.0, sx, sy, "STEEL_SEC")
    _txt(msp, 84.0, 196.0, "REST LANDING (>=1.5m)", h=1.4, layer="DIM_LINE", align="CENTER")
    _txt(msp, 148.0, 214.0, "REST LANDING (>=1.5m)", h=1.4, layer="DIM_LINE", align="CENTER")
    _txt(msp, 196.0, 238.0, f"+{H_clr:.2f}m DECK", h=1.5, layer="TEXT_TITLE", align="CENTER")
    _txt(msp, 116.0, 164.0, "300mm TACTILE WARNING TILES AT START/END | NON-SLIP FINISH | DUAL HANDRAILS (760 & 900mm)", h=1.45, layer="TEXT_NOTE", align="CENTER")

    # 2. Panoramic Glass Passenger Lift Shaft & 1500mm RCC Pit [x: 226..336, y: 155..256]
    lx, ly = 280.0, 174.0
    _txt(msp, lx, 256.0, f"GLASS LIFT SHAFT ({cfg['lift_capacity_persons']}P · HG 2021)", h=1.9, layer="TEXT_TITLE", align="CENTER")
    _line(msp, lx - 32.0, ly, lx + 32.0, ly, "GRID")
    _rect(msp, lx - 18.0, ly - 15.0, lx + 18.0, ly, "FOUNDATION")  # 1500mm pit
    _rect(msp, lx - 14.0, ly, lx + 14.0, ly + 72.0, "STEEL_MAIN")  # Shaft frame to +H_clr+4.2m
    _rect(msp, lx - 10.0, ly + 42.0, lx + 10.0, ly + 58.0, "ESCALATOR")  # Cabin at deck
    _txt(msp, lx, ly - 9.0, "PIT 1500mm", h=1.4, layer="TEXT_NOTE", align="CENTER")
    _txt(msp, lx, ly + 64.0, "OH >=4200mm", h=1.4, layer="DIM_LINE", align="CENTER")
    _txt(msp, lx, ly + 49.0, "CAR >=1500x1500", h=1.35, layer="TEXT_TITLE", align="CENTER")

    # 3. IRC:103-2022 & Harmonised Guidelines 2021 Compliance Matrix Table [x: 20..336, y: 36..140]
    rows_c = [["CODE CLAUSE", "ACCESSIBILITY PARAMETER", "PROVIDED", "REQUIRED MINIMUM", "STATUS"]]
    for ck in analysis.get("irc103_checks", []):
        rows_c.append([ck["clause"], ck["parameter"], ck["provided"], ck["required"], ck["status"]])
    _draw_table(msp, 20.0, 134.0, "IRC:103-2022 & HARMONISED GUIDELINES 2021 COMPLIANCE AUDIT:-", [34, 62, 82, 82, 22], rows_c, row_h=6.8)
    return doc


def _build_sheet_sub03(analysis: dict[str, Any]) -> Any:
    """Bored Cast-in-Situ Pile Cap (PC1-PC3) / Raft & IRC:6 Cl.222 Pier Collision Protection Sheet."""
    doc, msp = _new_fob_doc()
    _draw_fob_border_and_titleblock(msp, analysis, FOB_FAB_SHEET_SPECS[2], 8)
    cfg = analysis["config"]
    p_dia = cfg["pile_dia_mm"]
    p_len = cfg["pile_len_m"]

    _txt(msp, 175.0, 274.0, f"DEEP FOUNDATION ({cfg['foundation_type'].upper()}) & IRC:6 CL.222 PIER PROTECTION", h=2.7, layer="TEXT_TITLE", align="CENTER")

    # 1. Typical 4-Pile Cap Plan & Elevation (IS:2911) [x: 22..180, y: 145..256]
    px, py = 68.0, 206.0
    _txt(msp, px, 254.0, f"TYP. PILE CAP PLAN (Ø{p_dia}mm, L={p_len:.1f}m)", h=1.9, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, px - 28.0, py - 28.0, px + 28.0, py + 28.0, "FOUNDATION")
    _rect(msp, px - 8.0, py - 8.0, px + 8.0, py + 8.0, "CONC_OUTLINE")
    for ox in (-16.0, 16.0):
        for oy in (-16.0, 16.0):
            msp.add_circle((px + ox, py + oy), 6.0, dxfattribs={"layer": "REBAR_MAIN"})
    _dim_h(msp, px - 16.0, px + 16.0, py - 35.0, f"PITCH >= 2.5D ({int(2.5*p_dia)}mm)")

    ex, ey = 148.0, 198.0
    _txt(msp, ex, 254.0, "PILE CAP & BORED PILE SECTION", h=1.9, layer="TEXT_TITLE", align="CENTER")
    _rect(msp, ex - 26.0, ey, ex + 26.0, ey + 14.0, "FOUNDATION")
    _rect(msp, ex - 7.0, ey + 14.0, ex + 7.0, ey + 38.0, "CONC_OUTLINE")
    _rect(msp, ex - 20.0, ey - 38.0, ex - 10.0, ey, "STEEL_SEC")
    _rect(msp, ex + 10.0, ey - 38.0, ex + 20.0, ey, "STEEL_SEC")
    _line(msp, ex - 30.0, ey + 28.0, ex + 30.0, ey + 28.0, "GRID")
    _txt(msp, ex, ey - 44.0, f"IS:2911 BORED CAST-IN-SITU PILES (M{cfg['fck_fnd_mpa']})", h=1.5, layer="TEXT_NOTE", align="CENTER")

    # 2. IRC:6 Cl. 222 Median Pier Crash Barrier Protection Detail [x: 200..336, y: 145..256]
    cx, cy = 268.0, 196.0
    _txt(msp, cx, 254.0, "IRC:6 CL.222 PIER CRASH BARRIER JACKET", h=1.9, layer="TEXT_TITLE", align="CENTER")
    _line(msp, cx - 44.0, cy - 10.0, cx + 44.0, cy - 10.0, "GRID")
    _rect(msp, cx - 10.0, cy - 10.0, cx + 10.0, cy + 44.0, "STEEL_MAIN")
    _rect(msp, cx - 18.0, cy - 10.0, cx + 18.0, cy + 20.0, "CONC_OUTLINE")  # 1.8m RCC crash jacket
    _line(msp, cx - 42.0, cy + 8.0, cx - 18.0, cy + 8.0, "REBAR_MAIN")
    _txt(msp, cx - 32.0, cy + 11.0, "1000kN @1.2m", h=1.45, layer="REBAR_MAIN", align="CENTER")
    _txt(msp, cx, cy - 20.0, f"OFFSET={cfg['pier_road_offset_m']:.1f}m | PROTECTED={'YES' if cfg['pier_crash_protected'] else 'NO'}", h=1.5, layer="TEXT_NOTE", align="CENTER")

    # 3. Foundation & Vibration Summary Table [x: 20..336, y: 36..132]
    rows_f = [["MARK", "TYPE", "NOS", "SIZE (mm)", "Df (m)", "LOAD / CAP", "REBAR", "STATUS"]]
    for ft in analysis["footings"]:
        rows_f.append([ft["mark"], ft.get("kind", "isolated").upper(), str(ft["nos"]), f"{ft['L_mm']}x{ft['B_mm']}x{ft['D_mm']}", f"{ft['df_m']:.2f}", f"{ft['p_max_kpa']:.0f}/{ft['sbc_kpa']:.0f}", ft["r1"], ft["status"]])
    _draw_table(msp, 20.0, 126.0, "FOUNDATION / PILE CAP VERIFICATION SCHEDULE:-", [16, 26, 12, 36, 18, 34, 34, 22], rows_f, row_h=6.0)
    return doc


_BUILDERS = {
    "FOB-SUB-01": _build_sheet_sub01,
    "FOB-SUB-02": _build_sheet_sub02,
    "FOB-SUP-01": _build_sheet_sup01,
    "FOB-SUP-02": _build_sheet_sup02,
    "FOB-SUP-03": _build_sheet_sup03,
    "FOB-FAB-01": _build_sheet_fab01,
    "FOB-FAB-02": _build_sheet_fab02,
    "FOB-SUB-03": _build_sheet_sub03,
}


def render_fob_dxf_sheet(analysis: dict[str, Any], sheet_id: str) -> tuple[bytes, bytes, bytes]:
    """Generate (dxf_bytes, pdf_bytes, png_bytes) for one FOB GFC/Fabrication CAD sheet with 0 DXF audit errors."""
    sid = sheet_id if sheet_id in _BUILDERS else "FOB-SUB-01"
    doc = _BUILDERS[sid](analysis)
    s_buf = io.StringIO()
    doc.write(s_buf)
    dxf_bytes = s_buf.getvalue().encode("utf-8")

    fig = plt.figure(figsize=(11.69, 8.27), dpi=150)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ctx = RenderContext(doc)
    out = MatplotlibBackend(ax)
    from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
    cfg_r = Configuration().with_changes(background_policy=BackgroundPolicy.WHITE)
    Frontend(ctx, out, config=cfg_r).draw_layout(doc.modelspace(), finalize=True)
    ax.set_xlim(0.0, SW)
    ax.set_ylim(0.0, SH)
    ax.set_aspect("equal")
    ax.axis("off")

    pdf_buf = io.BytesIO()
    fig.savefig(pdf_buf, format="pdf", facecolor="white")
    png_buf = io.BytesIO()
    fig.savefig(png_buf, format="png", dpi=135, facecolor="white")
    plt.close(fig)
    return dxf_bytes, pdf_buf.getvalue(), png_buf.getvalue()


def build_fob_drawings_zip(analysis: dict[str, Any], include_fabrication: bool = False) -> bytes:
    """Bundle core 5-sheet GMDA GFC CAD pack (default) OR complete 8-sheet GFC + Shop Fabrication + Accessibility ZIP."""
    specs = FOB_ALL_SHEET_SPECS if include_fabrication else FOB_SHEET_SPECS
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for spec in specs:
            sid = spec["id"]
            dxf_b, pdf_b, _ = render_fob_dxf_sheet(analysis, sid)
            zf.writestr(f"DXF/{sid}_{spec['group']}.dxf", dxf_b)
            zf.writestr(f"PDF/{sid}_{spec['group']}.pdf", pdf_b)
    return buf.getvalue()


def build_fob_pure_3d_dxf(analysis: dict[str, Any]) -> bytes:
    """Export a complete 1:1 mm Pure 3D AutoCAD R2010 DXF of the FOB (Superstructure, Canopy, Railings, Stairs/Esc/Ramps/Lifts, Plinths & Foundations/Piles)."""
    from app.fob_civil_nx_builder import build_fob_3d_fea_mesh

    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    layer_defs = [
        ("FOB_3D_COLUMNS", 5),
        ("FOB_3D_CHORDS", 4),
        ("FOB_3D_WEBS", 3),
        ("FOB_3D_BRACING", 6),
        ("FOB_3D_CROSSBEAMS", 2),
        ("FOB_3D_STAYS", 1),
        ("FOB_3D_DECK", 8),
        ("FOB_3D_CANOPY", 30),
        ("FOB_3D_RAILINGS", 9),
        ("FOB_3D_STAIRS", 140),
        ("FOB_3D_ESCALATOR", 40),
        ("FOB_3D_RAMP", 94),
        ("FOB_3D_LIFT", 150),
        ("FOB_3D_FOUNDATION", 32),
    ]
    for nm, col in layer_defs:
        doc.layers.add(nm, color=col)

    grp_to_layer = {
        "columns": "FOB_3D_COLUMNS",
        "portal_bracing": "FOB_3D_BRACING",
        "bot_chords": "FOB_3D_CHORDS",
        "top_chords": "FOB_3D_CHORDS",
        "webs": "FOB_3D_WEBS",
        "cross_beams": "FOB_3D_CROSSBEAMS",
        "plan_bracing": "FOB_3D_BRACING",
        "stays": "FOB_3D_STAYS",
    }
    mesh = build_fob_3d_fea_mesh(analysis)
    nodes = mesh["nodes"]
    for el in mesh["elems"]:
        p1 = tuple(round(v * 1000.0, 2) for v in nodes[el["n1"]])
        p2 = tuple(round(v * 1000.0, 2) for v in nodes[el["n2"]])
        msp.add_line(p1, p2, dxfattribs={"layer": grp_to_layer.get(el["group"], "FOB_3D_CHORDS")})

    cfg = analysis["config"]
    geo = analysis["geometry"]
    L_land = float(geo["landing_len_m"]) * 1000.0
    L_main = (float(geo["main_spans_sum_m"]) + 2.0 * float(geo["landing_len_m"])) * 1000.0
    B_mm = float(geo["walkway_width_m"]) * 1000.0
    hB_mm = B_mm * 0.5
    H_clr_mm = float(geo["clear_headroom_m"]) * 1000.0
    H_tr_mm = float(geo["truss_depth_m"]) * 1000.0
    rise_mm = float(cfg.get("roof_rise_m", 0.55)) * 1000.0
    tan_sk = math.tan(math.radians(float(cfg.get("skew_deg", 0.0))))

    # 1. Curved Canopy Arch Rafters + 5 Longitudinal Purlins (1:1 mm)
    if cfg.get("roof_type", "arch_galvalume") != "open" and cfg.get("fob_type") not in ("bowstring_arch", "cable_stayed"):
        y_sp = H_clr_mm + H_tr_mm
        hW = hB_mm + 350.0
        n_rf = max(8, int(round(L_main / 3000.0)))
        for k in range(n_rf + 1):
            xk = (L_main * k) / n_rf
            pts_a = []
            for iz in range(9):
                u = -1.0 + 2.0 * (iz / 8.0)
                yy = u * hW
                zz = y_sp + rise_mm * (1.0 - u * u)
                pts_a.append((xk + yy * tan_sk, yy, zz))
            for iz in range(len(pts_a) - 1):
                msp.add_line(pts_a[iz], pts_a[iz + 1], dxfattribs={"layer": "FOB_3D_CANOPY"})
        for u in (-0.9, -0.45, 0.0, 0.45, 0.9):
            yy = u * hW
            zz = y_sp + rise_mm * (1.0 - u * u)
            msp.add_line((yy * tan_sk, yy, zz), (L_main + yy * tan_sk, yy, zz), dxfattribs={"layer": "FOB_3D_CANOPY"})

    # 2. Continuous 1.2m Pedestrian Handrails along Main Spans
    for y_s in (-hB_mm, hB_mm):
        dx_s = y_s * tan_sk
        for rh in (760.0, 900.0, 1200.0):
            msp.add_line((L_land + dx_s, y_s, H_clr_mm + rh), (L_main - L_land + dx_s, y_s, H_clr_mm + rh), dxfattribs={"layer": "FOB_3D_RAILINGS"})

    # 3. 3D Staircases (Upper Flight + Mid-Landing + Lower Flight + 4 Columns), Escalators, Ramps & Glass Lifts!
    layout = str(cfg.get("layout_plan") or "I_plan")
    st_w = float(cfg.get("stair_width_m", 2.2)) * 1000.0
    st_run1 = float(geo.get("stair_total_run_m", 14.0)) * 500.0
    for e_i, (ex, e_sgn) in enumerate([(L_land * 0.5, -1), (L_main - L_land * 0.5, 1)]):
        wdirs = [-1, 1] if layout in ("H_plan", "inline_split") else ([e_sgn] if layout == "Z_plan" else [1])
        for wd in wdirs:
            y0 = wd * hB_mm
            if cfg.get("n_stairs", 0) > 0 and (layout != "inline_split" or wd > 0):
                y_mid1 = y0 + wd * st_run1
                y_mid2 = y_mid1 + wd * 1650.0
                y_bot = y_mid2 + wd * st_run1
                z_mid = H_clr_mm * 0.5
                for ox in (-st_w * 0.5, st_w * 0.5):
                    sx = ex + ox + y0 * tan_sk
                    msp.add_line((sx, y0, H_clr_mm), (sx, y_mid1, z_mid), dxfattribs={"layer": "FOB_3D_STAIRS"})
                    msp.add_line((sx, y_mid1, z_mid), (sx, y_mid2, z_mid), dxfattribs={"layer": "FOB_3D_STAIRS"})
                    msp.add_line((sx, y_mid2, z_mid), (sx, y_bot, 0.0), dxfattribs={"layer": "FOB_3D_STAIRS"})
                    msp.add_line((sx, y_mid1, 0.0), (sx, y_mid1, z_mid), dxfattribs={"layer": "FOB_3D_COLUMNS"})
                    msp.add_line((sx, y_mid2, 0.0), (sx, y_mid2, z_mid), dxfattribs={"layer": "FOB_3D_COLUMNS"})
            if cfg.get("n_escalators", 0) > 0 and (layout != "inline_split" or wd < 0):
                esc_run = float(geo.get("escalator_run_m", 14.0)) * 1000.0
                ex_c = ex + e_sgn * 1400.0 + y0 * tan_sk
                for ox in (-750.0, 750.0):
                    msp.add_line((ex_c + ox, y0, H_clr_mm), (ex_c + ox, y0 + wd * esc_run, 0.0), dxfattribs={"layer": "FOB_3D_ESCALATOR"})
        if cfg.get("n_ramps", 0) > 0:
            rx0 = (0.0 if e_i == 0 else L_main) + e_sgn * 900.0
            r_run = 18000.0
            msp.add_line((rx0, hB_mm, H_clr_mm), (rx0, hB_mm + r_run, H_clr_mm * 0.5), dxfattribs={"layer": "FOB_3D_RAMP"})
            msp.add_line((rx0 + e_sgn * 2000.0, hB_mm + r_run, H_clr_mm * 0.5), (rx0 + e_sgn * 2000.0, hB_mm, 0.0), dxfattribs={"layer": "FOB_3D_RAMP"})
        if cfg.get("n_lifts", 0) > 0:
            lx_c = (0.0 if e_i == 0 else L_main) + e_sgn * 1950.0
            lh = H_clr_mm + 4100.0
            for ox in (-1250.0, 1250.0):
                for oy in (-1250.0, 1250.0):
                    msp.add_line((lx_c + ox, oy, -1500.0), (lx_c + ox, oy, lh), dxfattribs={"layer": "FOB_3D_LIFT"})

    # 4. 3D Footing / Pile Cap wireframe boxes + Bored Piles at every base support node
    fnd_s = 950.0
    fnd_d = float(cfg["df_main_m"]) * 1000.0
    is_pile = cfg["foundation_type"] == "bored_piles"
    for sn in mesh["support_base_nodes"]:
        x, y, z = (v * 1000.0 for v in nodes[sn])
        z_bot = z - fnd_d
        for zs in (z, z_bot):
            pts = [(x - fnd_s, y - fnd_s, zs), (x + fnd_s, y - fnd_s, zs), (x + fnd_s, y + fnd_s, zs), (x - fnd_s, y + fnd_s, zs)]
            for k in range(4):
                msp.add_line(pts[k], pts[(k + 1) % 4], dxfattribs={"layer": "FOB_3D_FOUNDATION"})
        for ox in (-fnd_s, fnd_s):
            for oy in (-fnd_s, fnd_s):
                msp.add_line((x + ox, y + oy, z), (x + ox, y + oy, z_bot), dxfattribs={"layer": "FOB_3D_FOUNDATION"})
                if is_pile:
                    p_bot = z_bot - float(cfg["pile_len_m"]) * 1000.0
                    msp.add_line((x + ox * 0.6, y + oy * 0.6, z_bot), (x + ox * 0.6, y + oy * 0.6, p_bot), dxfattribs={"layer": "FOB_3D_FOUNDATION"})

    s_buf = io.StringIO()
    doc.write(s_buf)
    return s_buf.getvalue().encode("utf-8")


def render_fob_live_svgs(analysis: dict[str, Any]) -> dict[str, str]:
    """Generate crisp interactive SVG previews (Elevation, Cross-Section, Foundation Plan) for FOB Studio UI."""
    cfg = analysis["config"]
    geo = analysis["geometry"]
    spans = geo["spans_m"]
    L_land = geo["landing_len_m"]
    L_main = geo["main_spans_sum_m"] + 2.0 * L_land
    H_clr = geo["clear_headroom_m"]
    H_tr = geo["truss_depth_m"]
    H_rf = geo["roof_apex_level_m"]
    B = geo["walkway_width_m"]
    df_m = cfg["df_main_m"]
    df_mid = cfg["df_mid_m"]
    layout = cfg.get("layout_plan", "I_plan")

    # 1. Elevation SVG (960 x 340)
    W_svg, H_svg = 960.0, 340.0
    xL, xR = 76.0, 916.0
    yG = 248.0
    scX = (xR - xL) / max(18.0, L_main)
    scY = 175.0 / max(9.0, H_rf + 1.5)
    yDk = yG - H_clr * scY
    yTp = yG - (H_clr + H_tr) * scY
    yRf = yG - H_rf * scY

    sup_xs_m = [0.0, L_land]
    acc = L_land
    for s in spans[:-1]:
        acc += s
        sup_xs_m.append(acc)
    acc += spans[-1]
    sup_xs_m.extend([acc, acc + L_land])

    el: list[str] = [
        f'<svg viewBox="0 0 {int(W_svg)} {int(H_svg)}" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;background:#ffffff;border-radius:10px;border:1px solid #cbd5e1">',
        f'<rect x="0" y="{yG:.1f}" width="{W_svg}" height="{H_svg-yG:.1f}" fill="#f1f5f9"/>',
        f'<line x1="20" y1="{yG:.1f}" x2="{W_svg-20}" y2="{yG:.1f}" stroke="#334155" stroke-width="2"/>',
        f'<text x="22" y="{yG-5:.1f}" font-size="10" font-weight="700" fill="#475569">NGL ±0.00</text>',
        f'<text x="22" y="{yDk+3:.1f}" font-size="10" font-weight="700" fill="#0369a1">+{H_clr:.2f}m</text>',
        f'<text x="22" y="{yTp+3:.1f}" font-size="10" font-weight="700" fill="#0f2b46">+{H_clr+H_tr:.2f}m</text>',
    ]
    # Roadway clearance band under main spans
    rx1, rx2 = xL + L_land * scX, xL + (L_main - L_land) * scX
    el.append(f'<rect x="{rx1:.1f}" y="{yG-3:.1f}" width="{rx2-rx1:.1f}" height="6" fill="#475569" opacity="0.65"/>')
    hdr_lbl_x = (xL + (L_land + 0.5 * spans[0]) * scX) if len(spans) >= 2 else (0.5 * (rx1 + rx2))
    el.append(f'<text x="{hdr_lbl_x:.1f}" y="{yG-12:.1f}" font-size="11" font-weight="700" text-anchor="middle" fill="#64748b">ROADWAY CLEAR HEADROOM = {H_clr:.2f} m</text>')

    # Columns, Pedestals & Footings / Bored Piles
    is_pile_fnd = cfg.get("foundation_type") == "bored_piles"
    for idx, xm in enumerate(sup_xs_m):
        px = xL + xm * scX
        is_mid = 1 < idx < len(sup_xs_m) - 2
        df_here = df_mid if is_mid else df_m
        f_bot = min(H_svg - 34.0, yG + df_here * scY * 1.1)
        el.append(f'<rect x="{px-14:.1f}" y="{f_bot-10:.1f}" width="28" height="10" fill="#94a3b8" stroke="#0f172a" stroke-width="1.2"/>')
        if is_pile_fnd:
            el.append(f'<rect x="{px-11:.1f}" y="{f_bot:.1f}" width="5" height="22" fill="#475569" stroke="#0f172a" stroke-width="0.9"/>')
            el.append(f'<rect x="{px+6:.1f}" y="{f_bot:.1f}" width="5" height="22" fill="#475569" stroke="#0f172a" stroke-width="0.9"/>')
        el.append(f'<rect x="{px-5:.1f}" y="{yG-5:.1f}" width="10" height="{f_bot-yG-5:.1f}" fill="#cbd5e1" stroke="#0f172a" stroke-width="1"/>')
        el.append(f'<rect x="{px-3.5:.1f}" y="{yTp:.1f}" width="7" height="{yG-yTp-5:.1f}" fill="#1d4ed8" stroke="#0f172a" stroke-width="1"/>')
        lbl_fnd = f"Piles Ø{cfg.get('pile_dia_mm',750)}" if is_pile_fnd else f"Df -{df_here:.2f}m"
        el.append(f'<text x="{px:.1f}" y="{f_bot + (31 if is_pile_fnd else 13):.1f}" font-size="9" font-weight="700" text-anchor="middle" fill="#0f766e">{lbl_fnd}</text>')

    # Portal horizontal + diagonal bracing
    for pair in ((sup_xs_m[0], sup_xs_m[1]), (sup_xs_m[-2], sup_xs_m[-1])):
        pa, pb = xL + pair[0] * scX, xL + pair[1] * scX
        for f in (0.33, 0.67):
            yb = yG - f * (yG - yDk)
            el.append(f'<line x1="{pa:.1f}" y1="{yb:.1f}" x2="{pb:.1f}" y2="{yb:.1f}" stroke="#7c3aed" stroke-width="1.6"/>')
        el.append(f'<line x1="{pa:.1f}" y1="{yG-5:.1f}" x2="{pb:.1f}" y2="{yG-0.33*(yG-yDk):.1f}" stroke="#7c3aed" stroke-width="1.4"/>')
        el.append(f'<line x1="{pa:.1f}" y1="{yG-0.33*(yG-yDk):.1f}" x2="{pb:.1f}" y2="{yG-0.67*(yG-yDk):.1f}" stroke="#7c3aed" stroke-width="1.4"/>')

    # Superstructure Type-Specific Elevation Rendering!
    ftype = str(cfg.get("fob_type") or "warren_truss")
    if ftype == "bowstring_arch":
        el.append(f'<line x1="{xL:.1f}" y1="{yDk:.1f}" x2="{xR:.1f}" y2="{yDk:.1f}" stroke="#0f2b46" stroke-width="4.0"/>')
        arch_h_px = min(yDk - 32.0, max(54.0, float(cfg.get("arch_rise_m", 6.2)) * scY * 0.72))
        for si in range(1, len(sup_xs_m) - 2):
            xa_p = xL + sup_xs_m[si] * scX
            xb_p = xL + sup_xs_m[si + 1] * scX
            xm_p = 0.5 * (xa_p + xb_p)
            el.append(f'<path d="M {xa_p:.1f},{yDk:.1f} Q {xm_p:.1f},{yDk - 2.0 * arch_h_px:.1f} {xb_p:.1f},{yDk:.1f}" fill="none" stroke="#0369a1" stroke-width="4.2"/>')
            for hk in range(1, 9):
                u = hk / 9.0
                hx = xa_p + u * (xb_p - xa_p)
                hy = yDk - 4.0 * arch_h_px * u * (1.0 - u)
                el.append(f'<line x1="{hx:.1f}" y1="{yDk:.1f}" x2="{hx:.1f}" y2="{hy:.1f}" stroke="#0284c7" stroke-width="1.5"/>')
    elif ftype == "cable_stayed":
        el.append(f'<rect x="{xL:.1f}" y="{yDk-6:.1f}" width="{xR-xL:.1f}" height="8" fill="#0f2b46"/>')
        pylon_idxs = list(range(2, len(sup_xs_m) - 2)) if len(sup_xs_m) > 4 else [1, len(sup_xs_m) - 2]
        for pi in pylon_idxs:
            px = xL + sup_xs_m[pi] * scX
            y_pyl = max(28.0, yDk - 115.0)
            el.append(f'<line x1="{px:.1f}" y1="{yG:.1f}" x2="{px:.1f}" y2="{y_pyl:.1f}" stroke="#1d4ed8" stroke-width="5.5"/>')
            for st_k in range(1, 5):
                for sgn in (-1, 1):
                    tx = px + sgn * st_k * min(58.0, (xR - xL) / 10.0)
                    if xL <= tx <= xR:
                        el.append(f'<line x1="{px:.1f}" y1="{y_pyl + st_k*11:.1f}" x2="{tx:.1f}" y2="{yDk-4:.1f}" stroke="#dc2626" stroke-width="1.35"/>')
    elif ftype in ("plate_girder", "steel_box", "composite_deck", "psc_rcc_girder"):
        g_col = "#64748b" if ftype == "psc_rcc_girder" else "#0f2b46"
        g_h = max(14.0, min(28.0, (yDk - yTp) * 0.48))
        el.append(f'<rect x="{xL:.1f}" y="{yDk-g_h:.1f}" width="{xR-xL:.1f}" height="{g_h:.1f}" fill="{g_col}" fill-opacity="0.82" stroke="#0f172a" stroke-width="1.6"/>')
        if cfg["roof_type"] != "open":
            el.append(f'<rect x="{xL:.1f}" y="{yRf:.1f}" width="{xR-xL:.1f}" height="{yTp-yRf:.1f}" fill="#fb923c" fill-opacity="0.22" stroke="#ea580c" stroke-width="1.6"/>')
            for k in range(0, 12):
                xk = xL + k * (xR - xL) / 11.0
                el.append(f'<line x1="{xk:.1f}" y1="{yDk-g_h:.1f}" x2="{xk:.1f}" y2="{yTp:.1f}" stroke="#0284c7" stroke-width="1.2"/>')
    else:
        if cfg["roof_type"] != "open":
            el.append(f'<rect x="{xL:.1f}" y="{yRf:.1f}" width="{xR-xL:.1f}" height="{yTp-yRf:.1f}" fill="#fb923c" fill-opacity="0.22" stroke="#ea580c" stroke-width="1.8"/>')
        el.append(f'<line x1="{xL:.1f}" y1="{yDk:.1f}" x2="{xR:.1f}" y2="{yDk:.1f}" stroke="#0f2b46" stroke-width="3.2"/>')
        el.append(f'<line x1="{xL:.1f}" y1="{yTp:.1f}" x2="{xR:.1f}" y2="{yTp:.1f}" stroke="#0f2b46" stroke-width="3.2"/>')
        n_pan = max(10, int(round(L_main / max(1.8, cfg["panel_spacing_m"]))))
        dx = (xR - xL) / n_pan
        for k in range(n_pan + 1):
            xk = xL + k * dx
            el.append(f'<line x1="{xk:.1f}" y1="{yDk:.1f}" x2="{xk:.1f}" y2="{yTp:.1f}" stroke="#0284c7" stroke-width="1.5"/>')
            if k < n_pan:
                xnx = xL + (k + 1) * dx
                go_up = (k >= n_pan / 2) if ftype == "pratt_truss" else ((k < n_pan / 2) if ftype == "howe_truss" else (k % 2 == 0))
                if go_up:
                    el.append(f'<line x1="{xk:.1f}" y1="{yDk:.1f}" x2="{xnx:.1f}" y2="{yTp:.1f}" stroke="#0369a1" stroke-width="1.7"/>')
                else:
                    el.append(f'<line x1="{xk:.1f}" y1="{yTp:.1f}" x2="{xnx:.1f}" y2="{yDk:.1f}" stroke="#0369a1" stroke-width="1.7"/>')
    if cfg.get("has_hoarding"):
        el.append(f'<rect x="{xL+40:.1f}" y="{yTp-4:.1f}" width="{max(40, (xR-xL)-80):.1f}" height="12" fill="#facc15" fill-opacity="0.45" stroke="#ca8a04" stroke-width="1.1"/>')
        el.append(f'<text x="{0.5*(xL+xR):.1f}" y="{yTp+5:.1f}" font-size="8" font-weight="800" text-anchor="middle" fill="#854d0e">ADVERTISEMENT HOARDING ({cfg.get("hoarding_height_m",1.6):.1f}m)</text>')
    # Handrail
    el.append(f'<line x1="{xL:.1f}" y1="{yDk-1.2*scY:.1f}" x2="{xR:.1f}" y2="{yDk-1.2*scY:.1f}" stroke="#0f766e" stroke-width="1.4" stroke-dasharray="5 3"/>')
    # Top span labels
    for i in range(len(sup_xs_m) - 1):
        xa, xb = xL + sup_xs_m[i] * scX, xL + sup_xs_m[i + 1] * scX
        el.append(f'<line x1="{xa:.1f}" y1="22" x2="{xb:.1f}" y2="22" stroke="#334155" stroke-width="1.2"/>')
        el.append(f'<text x="{0.5*(xa+xb):.1f}" y="17" font-size="10.5" font-weight="800" text-anchor="middle" fill="#0f2b46">{sup_xs_m[i+1]-sup_xs_m[i]:.2f} m</text>')
    el.append("</svg>")

    # 2. Cross-Section SVG (340 x 340) — Fully Type-Aware & Support-Aware!
    cs_w, cs_h = 340.0, 340.0
    cx = 170.0
    bw_px = max(72.0, B * 26.0)
    yG2 = 266.0
    scY2 = 175.0 / max(9.0, H_rf + 1.2)
    yDk2, yTp2, yRf2 = yG2 - H_clr * scY2, yG2 - (H_clr + H_tr) * scY2, yG2 - H_rf * scY2
    sup_t_svg = str(cfg.get("support_type") or "twin_braced_portal")
    is_truss_svg = ftype in ("warren_truss", "pratt_truss", "howe_truss")
    is_ohe_svg = cfg.get("crossing_type") == "railway_25kv_ohe"
    cs = [
        f'<svg viewBox="0 0 {int(cs_w)} {int(cs_h)}" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;background:#ffffff;border-radius:10px;border:1px solid #cbd5e1">',
        f'<text x="{cx}" y="22" font-size="11.5" font-weight="800" text-anchor="middle" fill="#0f2b46">CROSS-SECTION (SEC B-B · {sup_t_svg.replace("_"," ").upper()})</text>',
        f'<rect x="0" y="{yG2:.1f}" width="{cs_w}" height="{cs_h-yG2:.1f}" fill="#f1f5f9"/>',
        f'<line x1="25" y1="{yG2:.1f}" x2="{cs_w-25}" y2="{yG2:.1f}" stroke="#334155" stroke-width="2"/>',
    ]
    if sup_t_svg == "single_median_pier":
        # Single Median T-Pier Hammerhead + Crash Barrier Jacket
        cs.append(f'<rect x="{cx-26:.1f}" y="{yG2+28:.1f}" width="52" height="12" fill="#94a3b8" stroke="#0f172a" stroke-width="1.2"/>')
        if is_pile_fnd:
            cs.append(f'<rect x="{cx-18:.1f}" y="{yG2+40:.1f}" width="7" height="16" fill="#475569"/><rect x="{cx+11:.1f}" y="{yG2+40:.1f}" width="7" height="16" fill="#475569"/>')
        cs.append(f'<rect x="{cx-10:.1f}" y="{yG2-6:.1f}" width="20" height="34" fill="#cbd5e1" stroke="#0f172a" stroke-width="1"/>')
        cs.append(f'<rect x="{cx-8:.1f}" y="{yDk2+10:.1f}" width="16" height="{yG2-yDk2-16:.1f}" fill="#1d4ed8" stroke="#0f172a" stroke-width="1.2"/>')
        cs.append(f'<rect x="{cx-bw_px/2-8:.1f}" y="{yDk2+2:.1f}" width="{bw_px+16:.1f}" height="10" fill="#0f2b46"/>')
        cs.append(f'<line x1="{cx-8:.1f}" y1="{yDk2+34:.1f}" x2="{cx-bw_px/2:.1f}" y2="{yDk2+10:.1f}" stroke="#7c3aed" stroke-width="2.2"/>')
        cs.append(f'<line x1="{cx+8:.1f}" y1="{yDk2+34:.1f}" x2="{cx+bw_px/2:.1f}" y2="{yDk2+10:.1f}" stroke="#7c3aed" stroke-width="2.2"/>')
        if cfg.get("pier_crash_protected", True):
            cs.append(f'<rect x="{cx-16:.1f}" y="{yG2-28:.1f}" width="32" height="28" fill="#fef08a" fill-opacity="0.82" stroke="#ca8a04" stroke-width="1.2"/>')
    else:
        col_fill = "#cbd5e1" if sup_t_svg == "rcc_pier" else "#1d4ed8"
        col_top_y = yTp2 if is_truss_svg else yDk2
        cs.extend([
            f'<rect x="{cx-bw_px/2-18:.1f}" y="{yG2+28:.1f}" width="36" height="12" fill="#94a3b8" stroke="#0f172a" stroke-width="1.2"/>',
            f'<rect x="{cx+bw_px/2-18:.1f}" y="{yG2+28:.1f}" width="36" height="12" fill="#94a3b8" stroke="#0f172a" stroke-width="1.2"/>',
            f'<rect x="{cx-bw_px/2-6:.1f}" y="{yG2-6:.1f}" width="12" height="34" fill="#cbd5e1" stroke="#0f172a" stroke-width="1"/>',
            f'<rect x="{cx+bw_px/2-6:.1f}" y="{yG2-6:.1f}" width="12" height="34" fill="#cbd5e1" stroke="#0f172a" stroke-width="1"/>',
            f'<rect x="{cx-bw_px/2-4.5:.1f}" y="{col_top_y:.1f}" width="9" height="{yG2-col_top_y-6:.1f}" fill="{col_fill}" stroke="#0f172a" stroke-width="1.2"/>',
            f'<rect x="{cx+bw_px/2-4.5:.1f}" y="{col_top_y:.1f}" width="9" height="{yG2-col_top_y-6:.1f}" fill="{col_fill}" stroke="#0f172a" stroke-width="1.2"/>',
        ])
        if is_pile_fnd:
            for sx_p in (cx - bw_px / 2, cx + bw_px / 2):
                cs.append(f'<rect x="{sx_p-13:.1f}" y="{yG2+40:.1f}" width="6" height="15" fill="#475569"/><rect x="{sx_p+7:.1f}" y="{yG2+40:.1f}" width="6" height="15" fill="#475569"/>')
        if sup_t_svg == "rcc_pier":
            cs.append(f'<rect x="{cx-bw_px/2-10:.1f}" y="{yDk2+2:.1f}" width="{bw_px+20:.1f}" height="10" fill="#cbd5e1" stroke="#0f172a" stroke-width="1.2"/>')
        else:
            for k in range(3):
                ya = yG2 - 6.0 - k * (yG2 - 6.0 - yDk2) / 3.0
                yb = yG2 - 6.0 - (k + 1) * (yG2 - 6.0 - yDk2) / 3.0
                cs.append(f'<line x1="{cx-bw_px/2:.1f}" y1="{ya:.1f}" x2="{cx+bw_px/2:.1f}" y2="{yb:.1f}" stroke="#7c3aed" stroke-width="1.5"/>')
                cs.append(f'<line x1="{cx+bw_px/2:.1f}" y1="{ya:.1f}" x2="{cx-bw_px/2:.1f}" y2="{yb:.1f}" stroke="#7c3aed" stroke-width="1.5"/>')

    # Superstructure cross-section profile
    cs.append(f'<rect x="{cx-bw_px/2:.1f}" y="{yDk2-4:.1f}" width="{bw_px:.1f}" height="8" fill="#0f2b46"/>')
    if ftype == "steel_box":
        cs.append(f'<polygon points="{cx-bw_px*0.4:.1f},{yDk2+4:.1f} {cx+bw_px*0.4:.1f},{yDk2+4:.1f} {cx+bw_px*0.26:.1f},{yDk2+20:.1f} {cx-bw_px*0.26:.1f},{yDk2+20:.1f}" fill="#334155" stroke="#0f172a" stroke-width="1.4"/>')
    elif ftype in ("plate_girder", "composite_deck"):
        cs.append(f'<rect x="{cx-bw_px/2-4:.1f}" y="{yDk2-18:.1f}" width="8" height="22" fill="#0f2b46"/><rect x="{cx+bw_px/2-4:.1f}" y="{yDk2-18:.1f}" width="8" height="22" fill="#0f2b46"/>')
    elif is_truss_svg:
        cs.append(f'<line x1="{cx-bw_px/2:.1f}" y1="{yTp2:.1f}" x2="{cx+bw_px/2:.1f}" y2="{yTp2:.1f}" stroke="#0f2b46" stroke-width="3"/>')
    # Handrails / OHE Screen
    rh_px = (2.1 if is_ohe_svg else 1.2) * scY2
    cs.append(f'<line x1="{cx-bw_px/2+3:.1f}" y1="{yDk2-4:.1f}" x2="{cx-bw_px/2+3:.1f}" y2="{yDk2-4-rh_px:.1f}" stroke="#0f766e" stroke-width="2.2"/>')
    cs.append(f'<line x1="{cx+bw_px/2-3:.1f}" y1="{yDk2-4:.1f}" x2="{cx+bw_px/2-3:.1f}" y2="{yDk2-4-rh_px:.1f}" stroke="#0f766e" stroke-width="2.2"/>')
    if cfg.get("has_hoarding"):
        cs.append(f'<rect x="{cx-bw_px/2-10:.1f}" y="{yTp2+6:.1f}" width="5" height="24" fill="#facc15" stroke="#ca8a04"/><rect x="{cx+bw_px/2+5:.1f}" y="{yTp2+6:.1f}" width="5" height="24" fill="#facc15" stroke="#ca8a04"/>')
    if cfg["roof_type"] != "open" and ftype not in ("bowstring_arch", "cable_stayed"):
        if not is_truss_svg:
            cs.append(f'<line x1="{cx-bw_px/2:.1f}" y1="{yDk2-4:.1f}" x2="{cx-bw_px/2:.1f}" y2="{yTp2:.1f}" stroke="#0284c7" stroke-width="1.8"/>')
            cs.append(f'<line x1="{cx+bw_px/2:.1f}" y1="{yDk2-4:.1f}" x2="{cx+bw_px/2:.1f}" y2="{yTp2:.1f}" stroke="#0284c7" stroke-width="1.8"/>')
        cs.append(f'<path d="M {cx-bw_px/2-8:.1f},{yTp2:.1f} Q {cx:.1f},{yRf2-14:.1f} {cx+bw_px/2+8:.1f},{yTp2:.1f}" fill="#0d9488" fill-opacity="0.24" stroke="#0f766e" stroke-width="2.4"/>')
    cs.append(f'<text x="{cx}" y="{yG2+64:.1f}" font-size="10.2" font-weight="800" text-anchor="middle" fill="#0f2b46">Walkway B = {B:.2f} m | {cfg["col_section"]}{" | 25kV OHE" if is_ohe_svg else ""}</text>')
    cs.append("</svg>")

    # 3. Key Plan & Foundation Layout SVG (600 x 340)
    pw, ph = 600.0, 340.0
    p_sc = min(440.0 / max(20.0, L_main), 7.4)
    px0 = (pw - L_main * p_sc) / 2.0
    py_c = 170.0 if layout == "H_plan" else (112.0 if layout == "I_plan" else 205.0)
    pb_h = max(24.0, B * p_sc)
    pl = [
        f'<svg viewBox="0 0 {int(pw)} {int(ph)}" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;background:#ffffff;border-radius:10px;border:1px solid #cbd5e1">',
        f'<text x="{pw/2}" y="22" font-size="11.5" font-weight="800" text-anchor="middle" fill="#0f2b46">KEY &amp; FOUNDATION PLAN ({layout.replace("_"," ").upper()} · {cfg["n_stairs"]} STAIRS · {cfg.get("n_ramps",0)} RAMPS · {cfg["n_escalators"]} ESC · {cfg["n_lifts"]} LIFTS)</text>',
        f'<rect x="{px0:.1f}" y="{py_c-pb_h/2:.1f}" width="{L_main*p_sc:.1f}" height="{pb_h:.1f}" fill="#dbeafe" stroke="#1d4ed8" stroke-width="2"/>',
    ]
    for idx, xm in enumerate(sup_xs_m):
        qx = px0 + xm * p_sc
        for qy in (py_c - pb_h / 2, py_c + pb_h / 2):
            pl.append(f'<rect x="{qx-6:.1f}" y="{qy-6:.1f}" width="12" height="12" fill="#bbf7d0" stroke="#15803d" stroke-width="1.2"/>')
            pl.append(f'<rect x="{qx-2.5:.1f}" y="{qy-2.5:.1f}" width="5" height="5" fill="#0f2b46"/>')
    ends = [(px0 + 0.5 * L_land * p_sc, -1), (px0 + (L_main - 0.5 * L_land) * p_sc, 1)]
    for end_x, e_sgn in ends:
        if layout == "H_plan":
            wdirs = (-1, 1)
        elif layout == "Z_plan":
            wdirs = (-1,) if e_sgn < 0 else (1,)
        elif layout == "inline_split":
            wdirs = (-1, 1)
        else:
            wdirs = (1,)
        for wd in wdirs:
            y_st = py_c + wd * (pb_h / 2 + 4.0)
            y_en = py_c + wd * (pb_h / 2 + 96.0)
            yt, yb = min(y_st, y_en), max(y_st, y_en)
            if layout == "inline_split":
                if wd < 0 and cfg["n_escalators"] > 0:
                    pl.append(f'<rect x="{end_x-9:.1f}" y="{yt:.1f}" width="18" height="{yb-yt:.1f}" fill="#fef3c7" stroke="#d97706" stroke-width="1.4"/>')
                    pl.append(f'<text x="{end_x:.1f}" y="{0.5*(yt+yb):.1f}" font-size="8.5" font-weight="800" text-anchor="middle" fill="#b45309">ESC</text>')
                elif wd > 0 and cfg["n_stairs"] > 0:
                    pl.append(f'<rect x="{end_x-9:.1f}" y="{yt:.1f}" width="18" height="{yb-yt:.1f}" fill="#e0f2fe" stroke="#0284c7" stroke-width="1.4"/>')
                    pl.append(f'<text x="{end_x:.1f}" y="{0.5*(yt+yb):.1f}" font-size="8.5" font-weight="800" text-anchor="middle" fill="#0369a1">STAIR</text>')
            else:
                if cfg["n_stairs"] > 0:
                    pl.append(f'<rect x="{end_x-18:.1f}" y="{yt:.1f}" width="16" height="{yb-yt:.1f}" fill="#e0f2fe" stroke="#0284c7" stroke-width="1.3"/>')
                    pl.append(f'<text x="{end_x-10:.1f}" y="{0.5*(yt+yb):.1f}" font-size="8.5" font-weight="700" text-anchor="middle" fill="#0369a1">STAIR</text>')
                if cfg["n_escalators"] > 0:
                    pl.append(f'<rect x="{end_x+2:.1f}" y="{yt:.1f}" width="16" height="{yb-yt:.1f}" fill="#fef3c7" stroke="#d97706" stroke-width="1.3"/>')
                    pl.append(f'<text x="{end_x+10:.1f}" y="{0.5*(yt+yb):.1f}" font-size="8.5" font-weight="700" text-anchor="middle" fill="#b45309">ESC</text>')
            if cfg.get("n_ramps", 0) > 0 and wd == wdirs[-1]:
                rx_r = (px0 - 22.0) if e_sgn < 0 else (px0 + L_main * p_sc + 6.0)
                pl.append(f'<rect x="{rx_r:.1f}" y="{yt:.1f}" width="16" height="{yb-yt:.1f}" fill="#dcfce7" stroke="#15803d" stroke-width="1.3"/>')
                pl.append(f'<text x="{rx_r+8:.1f}" y="{0.5*(yt+yb):.1f}" font-size="8" font-weight="800" text-anchor="middle" fill="#166534">RAMP</text>')
            if cfg["n_lifts"] > 0 and wd == wdirs[0]:
                if len(wdirs) >= 2:
                    lx_svg = (px0 - 26.0) if e_sgn < 0 else (px0 + L_main * p_sc + 6.0)
                    ly_svg = py_c - 10.0
                else:
                    lx_svg = end_x - 10.0
                    ly_svg = py_c - wd * (pb_h / 2 + 14.0) - (10.0 if wd > 0 else 10.0)
                pl.append(f'<rect x="{lx_svg:.1f}" y="{ly_svg:.1f}" width="20" height="20" fill="#ede9fe" stroke="#7c3aed" stroke-width="1.4"/>')
                pl.append(f'<text x="{lx_svg+10:.1f}" y="{ly_svg+13:.1f}" font-size="8" font-weight="800" text-anchor="middle" fill="#6d28d9">LIFT</text>')
    if layout == "L_skywalk" and cfg.get("skywalk_arm_m", 0) > 2.0:
        ah = min(135.0, cfg["skywalk_arm_m"] * p_sc * 0.72)
        pl.append(f'<rect x="{px0:.1f}" y="{py_c-pb_h/2-ah:.1f}" width="{pb_h:.1f}" height="{ah:.1f}" fill="#dbeafe" stroke="#1d4ed8" stroke-width="2"/>')
        pl.append(f'<text x="{px0+pb_h+8:.1f}" y="{py_c-pb_h/2-ah/2:.1f}" font-size="10" font-weight="800" fill="#1d4ed8">SKYWALK ARM ({cfg["skywalk_arm_m"]:.1f} m)</text>')
    pl.append("</svg>")

    return {"elevation_svg": "".join(el), "xsec_svg": "".join(cs), "plan_svg": "".join(pl)}
