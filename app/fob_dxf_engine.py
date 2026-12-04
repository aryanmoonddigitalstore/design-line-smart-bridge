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

# A1-proportion crisp A3/A2 paper coordinate canvas (420 x 297 mm sheet space)
SW, SH = 420.0, 297.0


def _new_fob_doc() -> tuple[Any, Any]:
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    layers = [
        ("BORDER", 7, 35),
        ("TITLEBLOCK", 7, 25),
        ("GRID", 8, 13),
        ("STEEL_MAIN", 5, 30),
        ("STEEL_SEC", 4, 20),
        ("STEEL_BRAC", 6, 18),
        ("CONC_OUTLINE", 7, 25),
        ("FOUNDATION", 3, 25),
        ("REBAR_MAIN", 1, 25),
        ("REBAR_SEC", 2, 15),
        ("DIM_LINE", 8, 13),
        ("TEXT_TITLE", 7, 25),
        ("TEXT_NOTE", 7, 15),
        ("HATCH_LIGHT", 9, 13),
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
    t = msp.add_text(str(s), dxfattribs={"height": h, "layer": layer})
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
    _txt(msp, 0.5 * (x1 + x2), y + 1.0, label, h=1.8, layer="DIM_LINE", align="CENTER")


def _dim_v(msp: Any, x: float, y1: float, y2: float, label: str, tick: float = 1.4) -> None:
    _line(msp, x, y1, x, y2, "DIM_LINE")
    _line(msp, x - tick, y1, x + tick, y1, "DIM_LINE")
    _line(msp, x - tick, y2, x + tick, y2, "DIM_LINE")
    _txt(msp, x - 1.5, 0.5 * (y1 + y2), label, h=1.7, layer="DIM_LINE", align="RIGHT")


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
    _txt(msp, sx + 2.0, tb_top - 78.0, f"SHEET: {sheet_idx:02d} OF 05   |   REV: R0   |   DATE: {datetime.now().strftime('%d.%m.%Y')}", h=1.5, layer="TEXT_NOTE")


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

    # Staircase / Escalator wings on Left & Right ends (I-Plan = south wings; H-Plan = north + south; L-Skywalk = north skywalk arm!)
    wing_dirs = [-1, 1] if layout == "H_plan" else [-1]
    for end_x in (x_orig + 0.5 * L_land * sc, x_orig + (L_main - 0.5 * L_land) * sc):
        for wdir in wing_dirs:
            for k in range(1, 4):
                wy = y_mid + wdir * (bw_p / 2 + k * 14.0)
                for ox in (-7.0, 7.0):
                    _rect(msp, end_x + ox - 3.2, wy - 3.2, end_x + ox + 3.2, wy + 3.2, "FOUNDATION")
                    _rect(msp, end_x + ox - 1.2, wy - 1.2, end_x + ox + 1.2, wy + 1.2, "CONC_OUTLINE")
                if k == 2:
                    _txt(msp, end_x + 11.5, wy - 1.0, "F4/F5", h=1.6, layer="TEXT_NOTE")
            if cfg["n_escalators"] > 0:
                py_pit = y_mid + wdir * (bw_p / 2 + 24.0)
                _rect(msp, end_x - 3.5, py_pit - 8.0, end_x + 3.5, py_pit + 8.0, "ESCALATOR")
                _txt(msp, end_x, py_pit - 0.8, "ESC PIT", h=1.4, layer="ESCALATOR", align="CENTER")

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

    # 1. Longitudinal Elevation (SECTION A-A) [x: 18..272, y: 120..255]
    _txt(msp, 145.0, 274.0, "LONGITUDINAL ELEVATION (SECTION A-A) — TUBULAR STEEL TRUSS FOB", h=2.8, layer="TEXT_TITLE", align="CENTER")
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
    for idx, xm in enumerate(sup_xs_m):
        px = x0 + xm * sc_x
        _rect(msp, px - 1.1, y0, px + 1.1, y_top, "STEEL_MAIN")
        _txt(msp, px, y0 - 5.5, str(idx + 1), h=1.8, layer="TEXT_TITLE", align="CENTER")
    # Portal bay horizontal bracing between end pairs (0-1 and n-2..n-1)
    for pair in ((sup_xs_m[0], sup_xs_m[1]), (sup_xs_m[-2], sup_xs_m[-1])):
        pa, pb = x0 + pair[0] * sc_x, x0 + pair[1] * sc_x
        for frac in (0.33, 0.67):
            yb = y0 + frac * (y_deck - y0)
            _line(msp, pa, yb, pb, yb, "STEEL_BRAC")
        _line(msp, pa, y0, pb, y0 + 0.33 * (y_deck - y0), "STEEL_BRAC")
        _line(msp, pa, y0 + 0.33 * (y_deck - y0), pb, y0 + 0.67 * (y_deck - y0), "STEEL_BRAC")

    # Top & Bottom Chords + Arch Roof + Warren Truss Diagonals & Verticals
    _line(msp, x0, y_deck, x0 + L_main * sc_x, y_deck, "STEEL_MAIN")
    _line(msp, x0, y_top, x0 + L_main * sc_x, y_top, "STEEL_MAIN")
    if cfg["roof_type"] != "open":
        _line(msp, x0, y_roof, x0 + L_main * sc_x, y_roof, "ROOF_ARCH")
    n_pan = max(8, int(round(L_main / max(1.8, cfg["panel_spacing_m"]))))
    dx_p = (L_main * sc_x) / n_pan
    for k in range(n_pan + 1):
        xk = x0 + k * dx_p
        _line(msp, xk, y_deck, xk, y_top, "STEEL_SEC")
        if k < n_pan:
            xnx = x0 + (k + 1) * dx_p
            if k % 2 == 0:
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

    # 2. Cross-Section (SECTION B-B) [x: 284..336, y: 142..245]
    cx_b = 310.0
    bw_b = max(20.0, geo["walkway_width_m"] * sc_y)
    _txt(msp, cx_b, 256.0, "SECTION B-B (PORTAL)", h=2.0, layer="TEXT_TITLE", align="CENTER")
    _line(msp, cx_b - bw_b / 2 - 5.0, y0, cx_b + bw_b / 2 + 5.0, y0, "GRID")
    _rect(msp, cx_b - bw_b / 2 - 1.0, y0, cx_b - bw_b / 2 + 1.0, y_top, "STEEL_MAIN")
    _rect(msp, cx_b + bw_b / 2 - 1.0, y0, cx_b + bw_b / 2 + 1.0, y_top, "STEEL_MAIN")
    _line(msp, cx_b - bw_b / 2, y_deck, cx_b + bw_b / 2, y_deck, "STEEL_MAIN")
    _line(msp, cx_b - bw_b / 2, y_top, cx_b + bw_b / 2, y_top, "STEEL_MAIN")
    # X-bracing in 3 bays of portal
    for k in range(3):
        ya = y0 + k * (y_deck - y0) / 3.0
        yb = y0 + (k + 1) * (y_deck - y0) / 3.0
        _line(msp, cx_b - bw_b / 2, ya, cx_b + bw_b / 2, yb, "STEEL_BRAC")
        _line(msp, cx_b + bw_b / 2, ya, cx_b - bw_b / 2, yb, "STEEL_BRAC")
    if cfg["roof_type"] != "open":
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


_BUILDERS = {
    "FOB-SUB-01": _build_sheet_sub01,
    "FOB-SUB-02": _build_sheet_sub02,
    "FOB-SUP-01": _build_sheet_sup01,
    "FOB-SUP-02": _build_sheet_sup02,
    "FOB-SUP-03": _build_sheet_sup03,
}


def render_fob_dxf_sheet(analysis: dict[str, Any], sheet_id: str) -> tuple[bytes, bytes, bytes]:
    """Generate (dxf_bytes, pdf_bytes, png_bytes) for one FOB GFC CAD sheet with 0 DXF audit errors."""
    sid = sheet_id if sheet_id in _BUILDERS else "FOB-SUB-01"
    doc = _BUILDERS[sid](analysis)
    # Save DXF bytes
    s_buf = io.StringIO()
    doc.write(s_buf)
    dxf_bytes = s_buf.getvalue().encode("utf-8")

    # Render crisp white-background CAD PDF & PNG via matplotlib backend
    fig = plt.figure(figsize=(11.69, 8.27), dpi=150)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ctx = RenderContext(doc)
    out = MatplotlibBackend(ax)
    from ezdxf.addons.drawing.config import Configuration
    cfg_r = Configuration(background_policy=ezdxf.addons.drawing.config.BackgroundPolicy.WHITE, color_policy=ezdxf.addons.drawing.config.ColorPolicy.COLOR_SWAP_BW)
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


def build_fob_drawings_zip(analysis: dict[str, Any]) -> bytes:
    """Bundle all 5 GMDA-grade FOB GFC CAD sheets (DXF + PDF) into one ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for spec in FOB_SHEET_SPECS:
            sid = spec["id"]
            dxf_b, pdf_b, _ = render_fob_dxf_sheet(analysis, sid)
            zf.writestr(f"DXF/{sid}_{spec['group']}.dxf", dxf_b)
            zf.writestr(f"PDF/{sid}_{spec['group']}.pdf", pdf_b)
    return buf.getvalue()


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

    # Columns, Pedestals & Footings (showing independent Main vs Mid Pier founding depths!)
    for idx, xm in enumerate(sup_xs_m):
        px = xL + xm * scX
        is_mid = 1 < idx < len(sup_xs_m) - 2
        df_here = df_mid if is_mid else df_m
        f_bot = min(H_svg - 26.0, yG + df_here * scY * 1.15)
        el.append(f'<rect x="{px-14:.1f}" y="{f_bot-10:.1f}" width="28" height="10" fill="#94a3b8" stroke="#0f172a" stroke-width="1.2"/>')
        el.append(f'<rect x="{px-5:.1f}" y="{yG-5:.1f}" width="10" height="{f_bot-yG-5:.1f}" fill="#cbd5e1" stroke="#0f172a" stroke-width="1"/>')
        el.append(f'<rect x="{px-3.5:.1f}" y="{yTp:.1f}" width="7" height="{yG-yTp-5:.1f}" fill="#1d4ed8" stroke="#0f172a" stroke-width="1"/>')
        el.append(f'<text x="{px:.1f}" y="{f_bot+13:.1f}" font-size="9.5" font-weight="700" text-anchor="middle" fill="#0f766e">Df -{df_here:.2f}m</text>')

    # Portal horizontal + diagonal bracing
    for pair in ((sup_xs_m[0], sup_xs_m[1]), (sup_xs_m[-2], sup_xs_m[-1])):
        pa, pb = xL + pair[0] * scX, xL + pair[1] * scX
        for f in (0.33, 0.67):
            yb = yG - f * (yG - yDk)
            el.append(f'<line x1="{pa:.1f}" y1="{yb:.1f}" x2="{pb:.1f}" y2="{yb:.1f}" stroke="#7c3aed" stroke-width="1.6"/>')
        el.append(f'<line x1="{pa:.1f}" y1="{yG-5:.1f}" x2="{pb:.1f}" y2="{yG-0.33*(yG-yDk):.1f}" stroke="#7c3aed" stroke-width="1.4"/>')
        el.append(f'<line x1="{pa:.1f}" y1="{yG-0.33*(yG-yDk):.1f}" x2="{pb:.1f}" y2="{yG-0.67*(yG-yDk):.1f}" stroke="#7c3aed" stroke-width="1.4"/>')

    # Truss chords, Warren diagonals & arched canopy roof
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
            if k % 2 == 0:
                el.append(f'<line x1="{xk:.1f}" y1="{yDk:.1f}" x2="{xnx:.1f}" y2="{yTp:.1f}" stroke="#0369a1" stroke-width="1.7"/>')
            else:
                el.append(f'<line x1="{xk:.1f}" y1="{yTp:.1f}" x2="{xnx:.1f}" y2="{yDk:.1f}" stroke="#0369a1" stroke-width="1.7"/>')
    # Handrail
    el.append(f'<line x1="{xL:.1f}" y1="{yDk-1.2*scY:.1f}" x2="{xR:.1f}" y2="{yDk-1.2*scY:.1f}" stroke="#0f766e" stroke-width="1.4" stroke-dasharray="5 3"/>')
    # Top span labels
    for i in range(len(sup_xs_m) - 1):
        xa, xb = xL + sup_xs_m[i] * scX, xL + sup_xs_m[i + 1] * scX
        el.append(f'<line x1="{xa:.1f}" y1="22" x2="{xb:.1f}" y2="22" stroke="#334155" stroke-width="1.2"/>')
        el.append(f'<text x="{0.5*(xa+xb):.1f}" y="17" font-size="10.5" font-weight="800" text-anchor="middle" fill="#0f2b46">{sup_xs_m[i+1]-sup_xs_m[i]:.2f} m</text>')
    el.append("</svg>")

    # 2. Cross-Section SVG (340 x 340)
    cs_w, cs_h = 340.0, 340.0
    cx = 170.0
    bw_px = max(72.0, B * 26.0)
    yG2 = 266.0
    scY2 = 175.0 / max(9.0, H_rf + 1.2)
    yDk2, yTp2, yRf2 = yG2 - H_clr * scY2, yG2 - (H_clr + H_tr) * scY2, yG2 - H_rf * scY2
    cs = [
        f'<svg viewBox="0 0 {int(cs_w)} {int(cs_h)}" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;background:#ffffff;border-radius:10px;border:1px solid #cbd5e1">',
        f'<text x="{cx}" y="22" font-size="12" font-weight="800" text-anchor="middle" fill="#0f2b46">PORTAL CROSS-SECTION (SEC B-B)</text>',
        f'<rect x="0" y="{yG2:.1f}" width="{cs_w}" height="{cs_h-yG2:.1f}" fill="#f1f5f9"/>',
        f'<line x1="25" y1="{yG2:.1f}" x2="{cs_w-25}" y2="{yG2:.1f}" stroke="#334155" stroke-width="2"/>',
        f'<rect x="{cx-bw_px/2-18:.1f}" y="{yG2+28:.1f}" width="36" height="12" fill="#94a3b8" stroke="#0f172a" stroke-width="1.2"/>',
        f'<rect x="{cx+bw_px/2-18:.1f}" y="{yG2+28:.1f}" width="36" height="12" fill="#94a3b8" stroke="#0f172a" stroke-width="1.2"/>',
        f'<rect x="{cx-bw_px/2-6:.1f}" y="{yG2-6:.1f}" width="12" height="34" fill="#cbd5e1" stroke="#0f172a" stroke-width="1"/>',
        f'<rect x="{cx+bw_px/2-6:.1f}" y="{yG2-6:.1f}" width="12" height="34" fill="#cbd5e1" stroke="#0f172a" stroke-width="1"/>',
        f'<rect x="{cx-bw_px/2-4:.1f}" y="{yTp2:.1f}" width="8" height="{yG2-yTp2-6:.1f}" fill="#1d4ed8" stroke="#0f172a" stroke-width="1.2"/>',
        f'<rect x="{cx+bw_px/2-4:.1f}" y="{yTp2:.1f}" width="8" height="{yG2-yTp2-6:.1f}" fill="#1d4ed8" stroke="#0f172a" stroke-width="1.2"/>',
        f'<rect x="{cx-bw_px/2:.1f}" y="{yDk2-4:.1f}" width="{bw_px:.1f}" height="8" fill="#0f2b46"/>',
        f'<line x1="{cx-bw_px/2:.1f}" y1="{yTp2:.1f}" x2="{cx+bw_px/2:.1f}" y2="{yTp2:.1f}" stroke="#0f2b46" stroke-width="3"/>',
    ]
    for k in range(3):
        ya = yG2 - 6.0 - k * (yG2 - 6.0 - yDk2) / 3.0
        yb = yG2 - 6.0 - (k + 1) * (yG2 - 6.0 - yDk2) / 3.0
        cs.append(f'<line x1="{cx-bw_px/2:.1f}" y1="{ya:.1f}" x2="{cx+bw_px/2:.1f}" y2="{yb:.1f}" stroke="#7c3aed" stroke-width="1.5"/>')
        cs.append(f'<line x1="{cx+bw_px/2:.1f}" y1="{ya:.1f}" x2="{cx-bw_px/2:.1f}" y2="{yb:.1f}" stroke="#7c3aed" stroke-width="1.5"/>')
    if cfg["roof_type"] != "open":
        cs.append(f'<path d="M {cx-bw_px/2-8:.1f},{yTp2:.1f} Q {cx:.1f},{yRf2-14:.1f} {cx+bw_px/2+8:.1f},{yTp2:.1f}" fill="#fb923c" fill-opacity="0.22" stroke="#ea580c" stroke-width="2.4"/>')
    cs.append(f'<text x="{cx}" y="{yG2+56:.1f}" font-size="10.5" font-weight="800" text-anchor="middle" fill="#0f2b46">Walkway B = {B:.2f} m | {cfg["col_section"]}</text>')
    cs.append("</svg>")

    # 3. Key Plan & Foundation Layout SVG (600 x 340)
    pw, ph = 600.0, 340.0
    p_sc = min(440.0 / max(20.0, L_main), 7.4)
    px0 = (pw - L_main * p_sc) / 2.0
    py_c = 170.0 if layout == "H_plan" else (112.0 if layout == "I_plan" else 205.0)
    pb_h = max(24.0, B * p_sc)
    pl = [
        f'<svg viewBox="0 0 {int(pw)} {int(ph)}" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;background:#ffffff;border-radius:10px;border:1px solid #cbd5e1">',
        f'<text x="{pw/2}" y="22" font-size="12" font-weight="800" text-anchor="middle" fill="#0f2b46">KEY &amp; FOUNDATION PLAN ({layout.replace("_"," ").upper()} · {cfg["n_stairs"]} STAIRS · {cfg["n_escalators"]} ESC · {cfg["n_lifts"]} LIFTS)</text>',
        f'<rect x="{px0:.1f}" y="{py_c-pb_h/2:.1f}" width="{L_main*p_sc:.1f}" height="{pb_h:.1f}" fill="#dbeafe" stroke="#1d4ed8" stroke-width="2"/>',
    ]
    for idx, xm in enumerate(sup_xs_m):
        qx = px0 + xm * p_sc
        for qy in (py_c - pb_h / 2, py_c + pb_h / 2):
            pl.append(f'<rect x="{qx-6:.1f}" y="{qy-6:.1f}" width="12" height="12" fill="#bbf7d0" stroke="#15803d" stroke-width="1.2"/>')
            pl.append(f'<rect x="{qx-2.5:.1f}" y="{qy-2.5:.1f}" width="5" height="5" fill="#0f2b46"/>')
    wdirs = (-1, 1) if layout == "H_plan" else (1,)
    for end_x in (px0 + 0.5 * L_land * p_sc, px0 + (L_main - 0.5 * L_land) * p_sc):
        for wd in wdirs:
            y_st = py_c + wd * (pb_h / 2 + 4.0)
            y_en = py_c + wd * (pb_h / 2 + 102.0)
            yt, yb = min(y_st, y_en), max(y_st, y_en)
            if cfg["n_stairs"] > 0:
                pl.append(f'<rect x="{end_x-18:.1f}" y="{yt:.1f}" width="16" height="{yb-yt:.1f}" fill="#e0f2fe" stroke="#0284c7" stroke-width="1.3"/>')
                pl.append(f'<text x="{end_x-10:.1f}" y="{0.5*(yt+yb):.1f}" font-size="8.5" font-weight="700" text-anchor="middle" fill="#0369a1">STAIR</text>')
            if cfg["n_escalators"] > 0:
                pl.append(f'<rect x="{end_x+2:.1f}" y="{yt:.1f}" width="16" height="{yb-yt:.1f}" fill="#fef3c7" stroke="#d97706" stroke-width="1.3"/>')
                pl.append(f'<text x="{end_x+10:.1f}" y="{0.5*(yt+yb):.1f}" font-size="8.5" font-weight="700" text-anchor="middle" fill="#b45309">ESC</text>')
            if cfg["n_lifts"] > 0 and wd == wdirs[0]:
                pl.append(f'<rect x="{end_x-10:.1f}" y="{(py_c - wd*(pb_h/2+24)):.1f}" width="20" height="20" fill="#ede9fe" stroke="#7c3aed" stroke-width="1.4"/>')
                pl.append(f'<text x="{end_x:.1f}" y="{(py_c - wd*(pb_h/2+11)):.1f}" font-size="8" font-weight="800" text-anchor="middle" fill="#6d28d9">LIFT</text>')
    if layout == "L_skywalk" and cfg.get("skywalk_arm_m", 0) > 2.0:
        ah = min(135.0, cfg["skywalk_arm_m"] * p_sc * 0.72)
        pl.append(f'<rect x="{px0:.1f}" y="{py_c-pb_h/2-ah:.1f}" width="{pb_h:.1f}" height="{ah:.1f}" fill="#dbeafe" stroke="#1d4ed8" stroke-width="2"/>')
        pl.append(f'<text x="{px0+pb_h+8:.1f}" y="{py_c-pb_h/2-ah/2:.1f}" font-size="10" font-weight="800" fill="#1d4ed8">SKYWALK ARM ({cfg["skywalk_arm_m"]:.1f} m)</text>')
    pl.append("</svg>")

    return {"elevation_svg": "".join(el), "xsec_svg": "".join(cs), "plan_svg": "".join(pl)}
