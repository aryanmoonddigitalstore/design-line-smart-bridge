"""Survey, Hydraulics, Borehole & SOR Multi-Format Intake Engine + IRC Site Engineering Deriver.

Works BOTH ways cleanly:
  1. Without AI (100% deterministic): full or partial Excel (.xlsx/.xlsm), CSV, or JSON uploads + Sample Template Downloads.
  2. With AI (DeepSeek): PDF, DOCX, TXT/MD, image-text/CAD notes -> normalized Stage-1 schema with deterministic regex guardrails.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app import llm_provider

# Header / cell styles modeled cleanly after Road_Estimate_Builder.html template convention
_HDR_FILL = PatternFill("solid", fgColor="0A6B48")
_HDR_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_SUB_FILL = PatternFill("solid", fgColor="E8F4EE")
_SUB_FONT = Font(name="Calibri", size=11, bold=True, color="0A4A32")
_INP_FILL = PatternFill("solid", fgColor="FFFDF0")
_INP_FONT = Font(name="Calibri", size=11, color="003380")
_TXT_FONT = Font(name="Calibri", size=11, color="1E293B")
_NOTE_FONT = Font(name="Calibri", size=10, italic=True, color="475569")
_THIN = Side(border_style="thin", color="CBD5E1")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if math.isfinite(float(val)) else None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in ("na", "n/a", "null", "none", "-", "nil", "auto"):
        return None
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        v = float(m.group(0))
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def _norm_key(s: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s or "").strip().lower()).strip("_")


def build_sample_survey_rows() -> list[dict[str, Any]]:
    """Realistic 120 m valley & river channel cross-section centered on a 60 m 2-span bridge (Ch 0 to 60 m)."""
    return [
        {"ch": -30.0, "gl": 107.40, "frl": 109.50, "remark": "Left approach embankment"},
        {"ch": -15.0, "gl": 107.00, "frl": 109.50, "remark": "Left approach"},
        {"ch": 0.0, "gl": 106.50, "frl": 109.50, "remark": "A1 Left Bank / Abutment"},
        {"ch": 10.0, "gl": 103.80, "frl": 109.50, "remark": "Left sloping bank"},
        {"ch": 20.0, "gl": 101.20, "frl": 109.50, "remark": "Main channel left"},
        {"ch": 30.0, "gl": 99.80, "frl": 109.50, "remark": "Deepest bed / P1 Pier"},
        {"ch": 40.0, "gl": 101.00, "frl": 109.50, "remark": "Main channel right"},
        {"ch": 50.0, "gl": 103.90, "frl": 109.50, "remark": "Right sloping bank"},
        {"ch": 60.0, "gl": 106.80, "frl": 109.50, "remark": "A2 Right Bank / Abutment"},
        {"ch": 75.0, "gl": 107.20, "frl": 109.50, "remark": "Right approach"},
        {"ch": 90.0, "gl": 107.60, "frl": 109.50, "remark": "Right approach embankment"},
    ]


def build_sample_borehole_rows() -> list[dict[str, Any]]:
    return [
        {"support": "All", "from_m": 0.0, "to_m": 4.0, "type": "Loose to Medium Silty Sand", "spt_n": 14, "gam": 17.5, "phi": 27.0, "c": 5.0, "sbc": 140.0, "rqd": None, "gwt": 3.5},
        {"support": "All", "from_m": 4.0, "to_m": 10.0, "type": "Medium Dense Sand with Silt", "spt_n": 28, "gam": 18.8, "phi": 32.0, "c": 0.0, "sbc": 250.0, "rqd": None, "gwt": 3.5},
        {"support": "All", "from_m": 10.0, "to_m": 18.0, "type": "Dense Sand / Gravel", "spt_n": 46, "gam": 19.8, "phi": 36.0, "c": 0.0, "sbc": 420.0, "rqd": None, "gwt": 3.5},
        {"support": "All", "from_m": 18.0, "to_m": 28.0, "type": "Weathered to Hard Rock", "spt_n": 65, "gam": 23.5, "phi": 40.0, "c": 180.0, "sbc": 850.0, "rqd": 65.0, "gwt": 3.5},
    ]


def build_sample_csv_bytes() -> bytes:
    """Return clean CSV template containing only Chainage vs RL + FRL so users can test minimal survey uploads."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Chainage_m", "Natural_GL_or_Bed_RL_m", "Proposed_FRL_m", "Remark"])
    for r in build_sample_survey_rows():
        writer.writerow([r["ch"], r["gl"], r["frl"], r["remark"]])
    return buf.getvalue().encode("utf-8-sig")


def _style_table(ws: openpyxl.worksheet.worksheet.Worksheet, headers: list[str], rows: list[list[Any]], widths: list[int], note: str = "") -> None:
    start_row = 1
    if note:
        ws.cell(1, 1, note).font = _NOTE_FONT
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(2, len(headers)))
        start_row = 2
    for c_idx, h in enumerate(headers, 1):
        cell = ws.cell(start_row, c_idx, h)
        cell.fill = _HDR_FILL
        cell.font = _HDR_FONT
        cell.alignment = Alignment(horizontal="center" if c_idx > 1 else "left", vertical="center", wrap_text=True)
        cell.border = _BORDER
    ws.row_dimensions[start_row].height = 24
    for r_off, row in enumerate(rows, 1):
        r_idx = start_row + r_off
        for c_idx, val in enumerate(row, 1):
            cell = ws.cell(r_idx, c_idx, val)
            cell.border = _BORDER
            if c_idx == 1 and len(headers) <= 3:
                cell.font = _TXT_FONT
            else:
                cell.fill = _INP_FILL
                cell.font = _INP_FONT
            cell.alignment = Alignment(horizontal="right" if isinstance(val, (int, float)) else "left", vertical="center")
    for c_idx, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(c_idx)].width = w
    ws.freeze_panes = f"A{start_row + 1}"


def build_sample_workbook_bytes() -> bytes:
    """Build multi-sheet styled Excel sample/template workbook (complete or partial upload compatible)."""
    wb = openpyxl.Workbook()
    ws0 = wb.active
    ws0.title = "Instructions"
    ws0.column_dimensions["A"].width = 28
    ws0.column_dimensions["B"].width = 86
    inst_rows = [
        ("Design Line Smart Bridge", "Multi-Sheet Engineering Survey, Hydraulics, Geotech & SOR Input Template (v4.0)"),
        ("Full OR Partial Upload", "You can upload this COMPLETE workbook OR fill ONLY 1 sheet (e.g., River_Survey_Profile or Borehole_Log). Missing fields automatically take IRC safe defaults without AI."),
        ("Cream Input Cells", "Edit the cream-highlighted cells on any sheet. Leave optional cells blank where Auto (IRC / Lacey) calculation is desired."),
        ("Sheet: Project_Basic", "General bridge geometry, Skew Angle (deg), IRC Live Load Class (std/heavy/rural), Exposure, Abutment Type, Bearing Type, Grades & MIDAS defaults."),
        ("Sheet: River_Survey_Profile", "Chainage (m) vs Natural GL / Bed RL (m) and Proposed FRL (m). Include approach chainages (before A1 & after A2) for Approach Retaining Wall auto-suggestion."),
        ("Sheet: Hydraulics", "Obstacle (River/Dry gap), HFL (m), LWL (m), Design Discharge Q (m3/s), Silt Factor f, Flood Velocity (m/s), Afflux (m), Vertical Clearance Override (optional)."),
        ("Sheet: Borehole_Log", "Soil/Rock strata from Borehole logs: Depth From/To, SPT N-value, Unit Weight, Phi, Cohesion c, SBC (kPa), RQD %, and GWT Depth below GL."),
        ("Sheet: Custom_Rates", "Optional State PWD SOR / HSR / market rates overriding component rate analysis."),
    ]
    ws0.cell(1, 1, "Topic").fill = _HDR_FILL
    ws0.cell(1, 1).font = _HDR_FONT
    ws0.cell(1, 2, "Guidance & Usage Rules").fill = _HDR_FILL
    ws0.cell(1, 2).font = _HDR_FONT
    for idx, (k, v) in enumerate(inst_rows, 2):
        c1, c2 = ws0.cell(idx, 1, k), ws0.cell(idx, 2, v)
        c1.font = _SUB_FONT
        c1.fill = _SUB_FILL
        c2.font = _TXT_FONT
        c1.border = _BORDER
        c2.border = _BORDER
        c2.alignment = Alignment(wrap_text=True, vertical="center")
        ws0.row_dimensions[idx].height = 28

    ws1 = wb.create_sheet("Project_Basic")
    basic_rows = [
        ["Project_Name", "Sample 60m 2-Lane River Bridge (Survey Driven)", "Bridge title for reports and MIDAS models"],
        ["Bridge_Type", "psci", "slab | tbeam | psci | box | splate | sbox | truss | boxb | cs | extra | susp | arch"],
        ["Total_Length_m", 60.0, "Bridge length A1 to A2 (m); leave blank to derive from HFL wetted width if river survey supplied"],
        ["Spans", 2, "Number of spans (1..12)"],
        ["Span_Mode", "equal", "equal | custom"],
        ["Lanes", 2, "1 | 2 | 3 | 4"],
        ["Carriageway_Width_m", 7.5, "m (e.g., 7.5 for 2-lane, 10.5 with paved shoulders)"],
        ["Footpaths", 1, "0 | 1 | 2"],
        ["Skew_Deg", 10.0, "Skew angle in degrees (0 to 45)"],
        ["Live_Load_Class", "std", "std (Class A + 70R) | heavy (+ Special Vehicle SV) | rural (Class A only)"],
        ["Seismic_Zone", 4, "2 | 3 | 4 | 5 (IS 1893 / IRC:6)"],
        ["Importance_Factor", 1.2, "1.0 | 1.2"],
        ["Exposure", "severe", "moderate | severe | very_severe | extreme (IRC:112)"],
        ["Abutment_Type", "wall", "wall | spill | counterfort"],
        ["Pier_Type", "multi", "multi | single | hammer | wall"],
        ["Pier_Foundation", "auto", "auto | open | raft | pile10 | pile12 | pile15 | pile20 | well"],
        ["Abutment_Foundation", "auto", "auto | open | raft | pile10 | pile12 | pile15 | pile20 | well"],
        ["Bearing_Type", "auto", "auto | elastomeric | pot_ptfe | spherical"],
        ["Girder_Grade", 45, "M25..M60"],
        ["Deck_Grade", 40, "M25..M40"],
        ["Substructure_Grade", 35, "M25..M50"],
        ["Rebar_Grade", "Fe500D", "Fe500D | Fe550D"],
        ["Steel_Grade", "E350", "E250 | E350"],
        ["Proposed_FRL_m", 109.5, "Default road FRL (m) if River_Survey_Profile FRL column is blank"],
        ["Basic_Wind_Speed_mps", 39, "33 | 39 | 44 | 47 | 50 (m/s, IRC:6)"],
        ["Approach_Slab", "yes", "yes | no (3.5 m RCC approach slab at both abutments)"],
        ["Curve_Radius_m", 0.0, "0 for straight bridge, or curve radius in m"],
        ["End_Overhang_m", 0.6, "c/c EJ to c/c bearing distance at span end (m) for MIDAS Civil NX"],
        ["Deck_Slab_mm", 220, "Deck slab thickness (mm) default for MIDAS model"],
        ["Wearing_Coat_mm", 65, "Wearing coat thickness (mm)"],
        ["Thermal_DeltaT_C", 20.0, "Uniform thermal range +-Delta T (deg C, IRC:6)"],
    ]
    _style_table(ws1, ["Parameter", "Value", "Options / Engineering Note"], basic_rows, [26, 42, 62], "Fill only what you know; blank parameters retain safe IRC defaults.")

    ws2 = wb.create_sheet("River_Survey_Profile")
    survey_rows = [[r["ch"], r["gl"], r["frl"], r["remark"]] for r in build_sample_survey_rows()]
    _style_table(ws2, ["Chainage_m", "Natural_GL_or_Bed_RL_m", "Proposed_FRL_m", "Remark"], survey_rows, [16, 26, 18, 36], "Cross-section along bridge alignment. Negative chainages = Left Approach, >Total Length = Right Approach.")

    ws3 = wb.create_sheet("Hydraulics")
    hyd_rows = [
        ["Obstacle_Type", "River", "River | Dry gap"],
        ["HFL_m", 105.20, "High Flood Level (m)"],
        ["LWL_m", 101.00, "Low Water Level (m)"],
        ["Design_Discharge_Q_cumec", 420.0, "Design flood discharge Q (m3/s); used for IRC:5 clearance & Lacey scour"],
        ["Silt_Factor_f", 1.10, "Lacey silt factor f (0.5..2.0; ~1.0 medium sand, ~1.25 coarse)"],
        ["Flood_Velocity_mps", 2.80, "Mean design flood velocity (m/s) for pier water current force"],
        ["Afflux_m", 0.25, "Design afflux above HFL (m)"],
        ["Required_Vertical_Clearance_m", None, "Leave blank to auto-compute per IRC:5 from Discharge Q"],
        ["Scour_Depth_Override_m", None, "Leave blank to auto-compute Lacey max scour below HFL/bed"],
    ]
    _style_table(ws3, ["Parameter", "Value", "Description"], hyd_rows, [32, 18, 56], "Leave optional rows blank for automatic IRC:5 / Lacey computation.")

    ws4 = wb.create_sheet("Borehole_Log")
    bh_rows = [[r["support"], r["from_m"], r["to_m"], r["type"], r["spt_n"], r["gam"], r["phi"], r["c"], r["sbc"], r["rqd"], r["gwt"]] for r in build_sample_borehole_rows()]
    _style_table(ws4, ["Support_or_All", "Depth_From_m", "Depth_To_m", "Soil_or_Rock_Type", "SPT_N", "Unit_Weight_kNm3", "Phi_Deg", "Cohesion_kPa", "SBC_kPa", "RQD_Pct", "GWT_Depth_m"], bh_rows, [16, 14, 14, 28, 10, 18, 12, 14, 12, 12, 14], "Enter borehole strata from ground/bed level downwards. Leave RQD blank for soil strata.")

    ws5 = wb.create_sheet("Custom_Rates")
    rate_rows = [
        ["SOR_Reference", "Illustrative Haryana / MoRTH Concept Reference Rates", "", "", ""],
        ["c35", "Structural Concrete M35", "m3", "", "Leave blank to use built-up Rate Analysis"],
        ["c40", "Structural Concrete M40", "m3", "", "Leave blank to use built-up Rate Analysis"],
        ["c45", "Structural Concrete M45", "m3", "", "Leave blank to use built-up Rate Analysis"],
        ["rebar", "Reinforcement Fe 500D / Fe 550D", "MT", "", "Leave blank to use built-up Rate Analysis"],
        ["sst", "Structural Steel E350 / E250 Fabricated & Erected", "MT", "", "Leave blank to use built-up Rate Analysis"],
    ]
    _style_table(ws5, ["Item_Code", "Description", "Unit", "Rate_INR", "SOR_Source"], rate_rows, [18, 44, 10, 16, 42], "Optional: enter finished rates only where you want to override Rate Analysis.")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _map_basic_kv(raw_map: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    p: dict[str, Any] = {}
    doc_fields: list[str] = []
    aliases = {
        "project_name": ("project_name", str),
        "bridge_name": ("project_name", str),
        "bridge_type": ("type", str),
        "type": ("type", str),
        "total_length_m": ("total", float),
        "total_length": ("total", float),
        "total_bridge_length_m": ("total", float),
        "total_bridge_length": ("total", float),
        "bridge_length_m": ("total", float),
        "bridge_length": ("total", float),
        "overall_length_m": ("total", float),
        "length_m": ("total", float),
        "spans": ("spans", int),
        "number_of_spans": ("spans", int),
        "no_of_spans": ("spans", int),
        "span_mode": ("spanMode", str),
        "lanes": ("lanes", int),
        "traffic_lanes": ("lanes", int),
        "carriageway_width_m": ("wcOv", float),
        "carriageway_m": ("wcOv", float),
        "footpaths": ("foot", int),
        "footpaths_0_1_2": ("foot", int),
        "skew_deg": ("skewDeg", float),
        "skew_angle": ("skewDeg", float),
        "skew_angle_deg": ("skewDeg", float),
        "live_load_class": ("llClass", str),
        "seismic_zone": ("zone", int),
        "zone": ("zone", int),
        "importance_factor": ("imp", float),
        "exposure": ("exposure", str),
        "exposure_condition": ("exposure", str),
        "abutment_type": ("abutType", str),
        "pier_type": ("pier", str),
        "pier_foundation": ("foundPier", str),
        "abutment_foundation": ("foundAbut", str),
        "foundation": ("found", str),
        "bearing_type": ("brgType", str),
        "girder_grade": ("fckG", int),
        "girder_concrete_grade_mpa": ("fckG", int),
        "deck_grade": ("fckD", int),
        "deck_concrete_grade_mpa": ("fckD", int),
        "substructure_grade": ("fckS", int),
        "substructure_concrete_grade_mpa": ("fckS", int),
        "rebar_grade": ("rebarGrade", str),
        "steel_grade": ("steelGrade", str),
        "proposed_frl_m": ("frl", float),
        "frl_m": ("frl", float),
        "frl": ("frl", float),
        "proposed_frl": ("frl", float),
        "frl_rl": ("frl", float),
        "frl_rl_m": ("frl", float),
        "road_level": ("frl", float),
        "road_level_m": ("frl", float),
        "proposed_road_level": ("frl", float),
        "proposed_road_level_m": ("frl", float),
        "finished_road_level": ("frl", float),
        "finished_road_level_m": ("frl", float),
        "formation_level": ("frl", float),
        "formation_level_m": ("frl", float),
        "road_rl": ("frl", float),
        "road_rl_m": ("frl", float),
        "deck_level": ("frl", float),
        "deck_level_m": ("frl", float),
        "basic_wind_speed_mps": ("wind", int),
        "basic_wind_speed_m_s": ("wind", int),
        "wind_speed": ("wind", int),
        "approach_slab": ("approachSlab", bool),
        "curve_radius_m": ("curveRadius", float),
        "end_overhang_m": ("midasOverhang", float),
        "deck_slab_mm": ("midasDsOv", float),
        "wearing_coat_mm": ("midasWcMm", float),
        "thermal_deltat_c": ("midasDeltaT", float),
        "deck_top_above_ground_m": ("H", float),
        "pier_height_h_m": ("H", float),
        "h_m": ("H", float),
        "design_scour_depth_m": ("scour", float),
        "soil_type": ("soil", str),
        "safe_bearing_capacity_kpa": ("sbcOv", float),
        "sbc_override_kpa": ("sbcOv", float),
        "sbc_kpa": ("sbcOv", float),
    }
    type_norm = {
        "psc i girder": "psci", "psc_i": "psci", "psci": "psci", "psc-i": "psci",
        "steel plate": "splate", "plate girder": "splate", "splate": "splate",
        "steel box": "sbox", "sbox": "sbox", "psc box": "box", "box": "box",
        "t beam": "tbeam", "tbeam": "tbeam", "t-beam": "tbeam",
        "rcc slab": "slab", "slab": "slab", "box culvert": "boxb", "box bridge": "boxb", "boxb": "boxb",
        "truss": "truss", "cable stayed": "cs", "cs": "cs", "extradosed": "extra", "extra": "extra",
        "suspension": "susp", "susp": "susp", "arch": "arch",
    }

    for rk, rv in raw_map.items():
        if rv is None or (isinstance(rv, str) and not rv.strip()):
            continue
        nk = _norm_key(rk)
        spec = aliases.get(nk)
        if not spec:
            continue
        dst, typ = spec
        if typ is float:
            val = _to_float(rv)
            if val is None:
                continue
            if dst == "midasDsOv" and val > 5:
                val = round(val / 1000.0, 4)
            p[dst] = val
            doc_fields.append(dst)
        elif typ is int:
            val = _to_float(rv)
            if val is None:
                continue
            p[dst] = int(round(val))
            doc_fields.append(dst)
        elif typ is bool:
            s = str(rv).strip().lower()
            p[dst] = s in ("yes", "true", "1", "y", "on")
            doc_fields.append(dst)
        else:
            s = str(rv).strip()
            low = s.lower()
            if dst == "type":
                s = type_norm.get(low.replace("-", " ").replace("_", " "), low)
            elif dst in ("spanMode", "llClass", "exposure", "abutType", "pier", "foundPier", "foundAbut", "found", "brgType"):
                s = low.replace(" ", "_").replace("-", "_")
                if dst == "llClass":
                    if "heavy" in s or "sv" in s:
                        s = "heavy"
                    elif "rural" in s or "class_a" in s:
                        s = "rural"
                    else:
                        s = "std"
                elif dst == "abutType":
                    s = "spill" if "spill" in s else ("counterfort" if "counter" in s else "wall")
                elif dst == "brgType":
                    if "elast" in s:
                        s = "elastomeric"
                    elif "spher" in s:
                        s = "spherical"
                    elif "pot" in s or "ptfe" in s:
                        s = "pot_ptfe"
                    else:
                        s = "auto"
            elif dst == "rebarGrade":
                s = "Fe550D" if "550" in s else "Fe500D"
            elif dst == "steelGrade":
                s = "E250" if "250" in s else "E350"
            p[dst] = s
            doc_fields.append(dst)

    if "foundPier" in p and "found" not in p:
        p["found"] = p["foundPier"]
    return p, sorted(set(doc_fields))


def _parse_survey_rows(headers: list[str], rows: list[list[Any]]) -> list[dict[str, Any]]:
    norm_h = [_norm_key(h) for h in headers]
    ch_i = next((i for i, h in enumerate(norm_h) if any(k in h for k in ("chainage", "ch", "dist", "station", "offset"))), 0 if len(norm_h) >= 2 else -1)
    def _is_frl_header(h: str) -> bool:
        # Proposed road / formation / deck level columns are the FRL, never the ground level.
        return ("frl" in h or "deck_rl" in h or "road_rl" in h or "road_level" in h or "formation" in h
                or "finished" in h or "deck_level" in h or "proposed" in h)
    gl_i = next((i for i, h in enumerate(norm_h) if any(k in h for k in ("bed", "ngl", "natural", "gl", "ground", "rl", "elev", "level")) and not _is_frl_header(h)), 1 if len(norm_h) >= 2 else -1)
    frl_i = next((i for i, h in enumerate(norm_h) if _is_frl_header(h)), -1)
    rem_i = next((i for i, h in enumerate(norm_h) if any(k in h for k in ("rem", "desc", "note", "point", "label"))), -1)
    if ch_i < 0 or gl_i < 0:
        return []
    pts: list[dict[str, Any]] = []
    for row in rows:
        if len(row) <= max(ch_i, gl_i):
            continue
        ch = _to_float(row[ch_i])
        gl = _to_float(row[gl_i])
        if ch is None or gl is None:
            continue
        frl = _to_float(row[frl_i]) if frl_i >= 0 and frl_i < len(row) else None
        rem = str(row[rem_i] or "").strip() if rem_i >= 0 and rem_i < len(row) else ""
        pts.append({"ch": round(ch, 3), "gl": round(gl, 3), "frl": round(frl, 3) if frl is not None else None, "remark": rem})
    pts.sort(key=lambda x: x["ch"])
    return pts


def _parse_borehole_rows(headers: list[str], rows: list[list[Any]]) -> list[dict[str, Any]]:
    norm_h = [_norm_key(h) for h in headers]
    idx = lambda *keys: next((i for i, h in enumerate(norm_h) if any(k in h for k in keys)), -1)
    i_sup = idx("support", "bh", "bore")
    i_fr = idx("from", "top")
    i_to = idx("to", "bot", "end")
    i_tp = idx("soil", "type", "strata", "litho", "desc")
    i_n = idx("spt", "n_val", "_n")
    if i_n < 0:
        i_n = next((i for i, h in enumerate(norm_h) if h == "n"), -1)
    i_gam = idx("gam", "unit_weight", "density")
    i_phi = idx("phi", "friction")
    i_c = next((i for i, h in enumerate(norm_h) if "cohes" in h or h in ("c", "c_kpa") or h.endswith("_c_kpa")), -1)
    i_sbc = idx("sbc", "bearing")
    i_rqd = idx("rqd")
    i_gwt = idx("gwt", "water_table")

    layers: list[dict[str, Any]] = []
    for row in rows:
        f_m = _to_float(row[i_fr]) if i_fr >= 0 and i_fr < len(row) else None
        t_m = _to_float(row[i_to]) if i_to >= 0 and i_to < len(row) else None
        if f_m is None or t_m is None or t_m <= f_m:
            continue
        layers.append({
            "support": str(row[i_sup] or "All").strip() if i_sup >= 0 and i_sup < len(row) else "All",
            "from_m": round(f_m, 2),
            "to_m": round(t_m, 2),
            "type": str(row[i_tp] or "Medium soil").strip() if i_tp >= 0 and i_tp < len(row) else "Medium soil",
            "spt_n": _to_float(row[i_n]) if i_n >= 0 and i_n < len(row) else None,
            "gam": _to_float(row[i_gam]) if i_gam >= 0 and i_gam < len(row) else None,
            "phi": _to_float(row[i_phi]) if i_phi >= 0 and i_phi < len(row) else None,
            "c": _to_float(row[i_c]) if i_c >= 0 and i_c < len(row) else None,
            "sbc": _to_float(row[i_sbc]) if i_sbc >= 0 and i_sbc < len(row) else None,
            "rqd": _to_float(row[i_rqd]) if i_rqd >= 0 and i_rqd < len(row) else None,
            "gwt": _to_float(row[i_gwt]) if i_gwt >= 0 and i_gwt < len(row) else None,
        })
    layers.sort(key=lambda x: x["from_m"])
    return layers


def _extract_tables_from_sheet(ws: openpyxl.worksheet.worksheet.Worksheet) -> tuple[list[str], list[list[Any]]]:
    all_rows = [[cell for cell in row] for row in ws.iter_rows(values_only=True)]
    header_idx = 0
    for idx, r in enumerate(all_rows[:6]):
        non_empty = [c for c in r if c is not None and str(c).strip()]
        if len(non_empty) >= 2:
            header_idx = idx
            break
    if header_idx >= len(all_rows):
        return [], []
    headers = [str(c or "").strip() for c in all_rows[header_idx]]
    data = all_rows[header_idx + 1 :]
    return headers, data


def parse_structured_file(filename: str, raw: bytes) -> dict[str, Any]:
    """Deterministic parser for .xlsx / .xlsm / .csv / .json (supports complete OR partial workbooks)."""
    ext = Path(filename or "upload.xlsx").suffix.lower()
    intake: dict[str, Any] = {
        "source_file": filename,
        "parse_mode": "deterministic_structured",
        "basic": {},
        "survey_profile": [],
        "hydraulics": {},
        "borehole_layers": [],
        "custom_rates": {"ov": {}, "rates": {}, "sor_source": ""},
        "doc_fields": [],
        "notes": [],
        "missing_items": [],
    }

    if ext == ".json":
        obj = json.loads(raw.decode("utf-8", errors="replace"))
        if isinstance(obj, dict):
            if "P" in obj and isinstance(obj["P"], dict):
                intake["basic"] = dict(obj["P"])
                if isinstance(obj.get("P", {}).get("surveyPts"), list):
                    intake["survey_profile"] = obj["P"]["surveyPts"]
                if isinstance(obj.get("P", {}).get("boreholeLayers"), list):
                    intake["borehole_layers"] = obj["P"]["boreholeLayers"]
                intake["doc_fields"] = list(intake["basic"].keys())
                intake["notes"].append("Loaded Smart Bridge JSON project directly.")
            else:
                p_map, df = _map_basic_kv(obj)
                intake["basic"].update(p_map)
                intake["doc_fields"].extend(df)
                if isinstance(obj.get("survey_profile"), list):
                    intake["survey_profile"] = obj["survey_profile"]
                if isinstance(obj.get("hydraulics"), dict):
                    intake["hydraulics"] = obj["hydraulics"]
                if isinstance(obj.get("borehole_layers"), list):
                    intake["borehole_layers"] = obj["borehole_layers"]
        return intake

    if ext == ".csv":
        txt = raw.decode("utf-8-sig", errors="replace")
        rows = list(csv.reader(io.StringIO(txt)))
        if len(rows) >= 2:
            # Find first row with >=2 non-empty cells
            h_i = next((i for i, r in enumerate(rows[:6]) if sum(1 for c in r if str(c).strip()) >= 2), 0)
            headers = rows[h_i]
            data = rows[h_i + 1 :]
            joined = " ".join(_norm_key(h) for h in headers)
            if any(k in joined for k in ("spt", "from", "strata", "bore")):
                intake["borehole_layers"] = _parse_borehole_rows(headers, data)
                intake["notes"].append(f"Parsed {len(intake['borehole_layers'])} borehole strata from CSV.")
            elif any(k in joined for k in ("rate", "sor", "item_code")):
                for r in data:
                    if len(r) >= 4:
                        code = str(r[0] or "").strip()
                        val = _to_float(r[3])
                        if code and val and val > 0:
                            intake["custom_rates"]["ov"][code] = val
            else:
                pts = _parse_survey_rows(headers, data)
                intake["survey_profile"] = pts
                intake["notes"].append(f"Parsed {len(pts)} survey cross-section points from CSV.")
                if not pts:
                    # Two-column "Parameter, Value" CSV (e.g. FRL, HFL, Total Length): map it like a Project_Basic sheet.
                    kv = {str(r[0] or "").strip(): (r[1] if len(r) > 1 else None) for r in [headers] + data if r and str(r[0] or "").strip()}
                    p_map, df = _map_basic_kv(kv)
                    intake["basic"].update(p_map)
                    intake["doc_fields"].extend(df)
                    for k, v in kv.items():
                        nk = _norm_key(k)
                        if nk in ("hfl", "hfl_m", "hfl_rl", "hfl_rl_m", "high_flood_level", "high_flood_level_m"):
                            intake["hydraulics"]["hfl"] = _to_float(v)
                        elif nk in ("lwl", "lwl_m", "low_water_level", "low_water_level_m"):
                            intake["hydraulics"]["lwl"] = _to_float(v)
                        elif "discharge" in nk:
                            intake["hydraulics"]["dischargeQ"] = _to_float(v)
                    intake["hydraulics"] = {k: v for k, v in intake["hydraulics"].items() if v is not None}
                    if p_map:
                        intake["notes"].append(f"Parsed {len(p_map)} parameter/value rows from CSV.")
        return intake

    if ext in (".xlsx", ".xlsm"):
        wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
        try:
            for name in wb.sheetnames:
                low = _norm_key(name)
                if low == "instructions":
                    continue
                ws = wb[name]
                headers, data = _extract_tables_from_sheet(ws)
                if not headers:
                    continue
                if "survey" in low or "cross" in low or "profile" in low or "level" in low:
                    pts = _parse_survey_rows(headers, data)
                    if pts:
                        intake["survey_profile"] = pts
                        intake["notes"].append(f"Sheet '{name}': loaded {len(pts)} Chainage–RL survey points.")
                elif "hydraul" in low or "hydro" in low or "flood" in low:
                    kv = {str(r[0] or "").strip(): (r[1] if len(r) > 1 else None) for r in data if r and r[0] is not None}
                    hyd = {}
                    for k, v in kv.items():
                        nk = _norm_key(k)
                        if "obstacle" in nk:
                            hyd["river"] = "dry" not in str(v or "").lower()
                        elif "hfl" in nk:
                            hyd["hfl"] = _to_float(v)
                        elif "lwl" in nk:
                            hyd["lwl"] = _to_float(v)
                        elif "discharge" in nk or nk.endswith("_q") or "_q_" in nk:
                            hyd["dischargeQ"] = _to_float(v)
                        elif "catchment" in nk:
                            hyd["catchmentKm2"] = _to_float(v)
                        elif "silt" in nk:
                            hyd["siltF"] = _to_float(v)
                        elif "velocity" in nk:
                            hyd["floodV"] = _to_float(v)
                        elif "afflux" in nk:
                            hyd["afflux"] = _to_float(v)
                        elif "clearance" in nk:
                            hyd["vcReqOv"] = _to_float(v)
                        elif "scour" in nk:
                            hyd["scourOv"] = _to_float(v)
                    intake["hydraulics"].update({k: v for k, v in hyd.items() if v is not None})
                    intake["notes"].append(f"Sheet '{name}': loaded hydraulics parameters.")
                elif "bore" in low or "soil" in low or "geotech" in low or "strata" in low:
                    bh = _parse_borehole_rows(headers, data)
                    if bh:
                        intake["borehole_layers"] = bh
                        intake["notes"].append(f"Sheet '{name}': loaded {len(bh)} borehole layers.")
                elif "rate" in low or "sor" in low or "boq" in low:
                    for r in data:
                        if not r or not r[0]:
                            continue
                        code = str(r[0]).strip()
                        if _norm_key(code) == "sor_reference":
                            src_txt = str(r[1] or "").strip()
                            if src_txt:
                                intake["custom_rates"]["sor_source"] = src_txt
                            continue
                        val = _to_float(r[3] if len(r) > 3 else (r[2] if len(r) > 2 else None))
                        if val and val > 0:
                            intake["custom_rates"]["ov"][code] = val
                            if len(r) > 4 and r[4] and not intake["custom_rates"]["sor_source"]:
                                intake["custom_rates"]["sor_source"] = str(r[4]).strip()
                elif "basic" in low or "project" in low or "input" in low or len(headers) <= 3:
                    kv = {str(r[0] or "").strip(): (r[1] if len(r) > 1 else None) for r in data if r and r[0] is not None}
                    p_map, df = _map_basic_kv(kv)
                    intake["basic"].update(p_map)
                    intake["doc_fields"].extend(df)
                    if df:
                        intake["notes"].append(f"Sheet '{name}': loaded {len(df)} project inputs.")
                else:
                    # Fallback fuzzy detection by header names
                    joined = " ".join(_norm_key(h) for h in headers)
                    if "chainage" in joined or ("rl" in joined and ("gl" in joined or "bed" in joined)):
                        pts = _parse_survey_rows(headers, data)
                        if pts:
                            intake["survey_profile"] = pts
                    elif "spt" in joined or ("from" in joined and "to" in joined):
                        bh = _parse_borehole_rows(headers, data)
                        if bh:
                            intake["borehole_layers"] = bh
        finally:
            wb.close()
        return intake

    raise ValueError(f"Unsupported structured file format: {ext}")


def _extract_raw_text_from_file(filename: str, raw: bytes) -> tuple[str, list[str]]:
    ext = Path(filename or "doc.txt").suffix.lower()
    warnings: list[str] = []
    text = ""
    if ext == ".pdf":
        try:
            try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
                import pymupdf as fitz  # PyMuPDF
            except ImportError:
                import fitz  # PyMuPDF
            doc = fitz.open(stream=raw, filetype="pdf")
            pages = []
            for idx, page in enumerate(doc[:25], 1):
                pages.append(f"--- Page {idx} ---\n{page.get_text('text') or ''}")
            text = "\n".join(pages).strip()
        except Exception:
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(raw))
                text = "\n".join(f"--- Page {i} ---\n{p.extract_text() or ''}" for i, p in enumerate(reader.pages[:25], 1)).strip()
            except Exception as exc:
                warnings.append(f"PDF text extraction error: {exc}")
        if len(text) < 80:
            warnings.append("PDF appears to have very little selectable text (possibly scanned drawing/image). Verify extracted fields carefully.")
    elif ext == ".docx":
        import docx
        doc = docx.Document(io.BytesIO(raw))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for tb in doc.tables[:20]:
            for row in tb.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        text = "\n".join(parts)
    elif ext in (".xlsx", ".xlsm", ".csv"):
        # Turn workbook/CSV into readable text for AI fallback when non-standard layout is used
        if ext == ".csv":
            text = raw.decode("utf-8-sig", errors="replace")[:35000]
        else:
            wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
            lines = []
            for sname in wb.sheetnames[:10]:
                lines.append(f"=== Sheet: {sname} ===")
                for row in wb[sname].iter_rows(values_only=True):
                    vals = [str(c) if c is not None else "" for c in row]
                    if any(v.strip() for v in vals):
                        lines.append(" | ".join(vals))
                    if len(lines) > 600:
                        break
            wb.close()
            text = "\n".join(lines)
    else:
        text = raw.decode("utf-8", errors="replace")
    return text[:40000], warnings


def _regex_extract_unstructured(text: str) -> dict[str, Any]:
    """Deterministic fallback extractor from freeform survey/geotech/hydraulics reports."""
    low = text.lower()
    basic: dict[str, Any] = {}
    hyd: dict[str, Any] = {}
    bh: list[dict[str, Any]] = []
    pts: list[dict[str, Any]] = []

    m_hfl = re.search(r"\bhfl\b[^0-9\n-]{0,18}([-+]?\d+(?:\.\d+)?)", low)
    if m_hfl:
        hyd["hfl"] = float(m_hfl.group(1))
    m_lwl = re.search(r"\blwl\b[^0-9\n-]{0,18}([-+]?\d+(?:\.\d+)?)", low)
    if m_lwl:
        hyd["lwl"] = float(m_lwl.group(1))
    m_frl = re.search(r"\b(?:proposed\s*)?frl\b[^0-9\n-]{0,18}([-+]?\d+(?:\.\d+)?)", low)
    if m_frl:
        basic["frl"] = float(m_frl.group(1))
    m_q = re.search(r"(?:discharge|flood\s*q|\bq\s*=)[^0-9\n]{0,18}(\d+(?:\.\d+)?)\s*(?:cumec|m3/s|m\^3/s)", low)
    if m_q:
        hyd["dischargeQ"] = float(m_q.group(1))
    m_ca = re.search(r"catchment(?:\s*area)?[^0-9\n]{0,18}(\d+(?:\.\d+)?)\s*(?:sq\.?\s*km|km2|km\^2|km²)", low)
    if m_ca:
        hyd["catchmentKm2"] = float(m_ca.group(1))
    m_f = re.search(r"silt\s*factor[^0-9\n]{0,12}(\d+(?:\.\d+)?)", low)
    if m_f:
        hyd["siltF"] = float(m_f.group(1))
    m_v = re.search(r"(?:flood\s*velocity|mean\s*velocity)[^0-9\n]{0,12}(\d+(?:\.\d+)?)", low)
    if m_v:
        hyd["floodV"] = float(m_v.group(1))
    m_sbc = re.search(r"\bsbc\b[^0-9\n]{0,15}(\d+(?:\.\d+)?)\s*(?:kpa|kn/m2)", low)
    if m_sbc:
        basic["sbcOv"] = float(m_sbc.group(1))
    m_phi = re.search(r"(?:phi|friction\s*angle)[^0-9\n]{0,12}(\d+(?:\.\d+)?)", low)
    if m_phi:
        basic["phiOv"] = float(m_phi.group(1))
    m_gwt = re.search(r"(?:gwt|water\s*table)[^0-9\n]{0,18}(\d+(?:\.\d+)?)\s*m", low)
    if m_gwt:
        basic["gwtDepth"] = float(m_gwt.group(1))
    m_skew = re.search(r"skew(?:\s*angle)?[^0-9\n]{0,12}(\d+(?:\.\d+)?)\s*(?:deg|°)?", low)
    if m_skew:
        basic["skewDeg"] = min(45.0, float(m_skew.group(1)))
    m_zone = re.search(r"seismic\s*zone[^a-z0-9\n]{0,8}(iv|iii|ii|v|[2-5])\b", low)
    if m_zone:
        zmap = {"ii": 2, "2": 2, "iii": 3, "3": 3, "iv": 4, "4": 4, "v": 5, "5": 5}
        basic["zone"] = zmap[m_zone.group(1)]

    # Scan table lines for borehole depth ranges "0.0 - 4.0 m ... N=14 ... SBC=150"
    for line in text.splitlines():
        m_dep = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*m?\b.*?(?:n\s*[=:]\s*(\d+))?", line, re.I)
        if m_dep and any(k in line.lower() for k in ("sand", "clay", "silt", "rock", "gravel", "kankar", "spt")):
            f_m, t_m = float(m_dep.group(1)), float(m_dep.group(2))
            if t_m > f_m and t_m <= 120.0:
                spt = float(m_dep.group(3)) if m_dep.group(3) else None
                m_sb = re.search(r"sbc\s*[=:]?\s*(\d+(?:\.\d+)?)", line, re.I)
                bh.append({
                    "support": "All",
                    "from_m": f_m,
                    "to_m": t_m,
                    "type": line[:60].strip(),
                    "spt_n": spt,
                    "gam": None,
                    "phi": None,
                    "c": None,
                    "sbc": float(m_sb.group(1)) if m_sb else None,
                    "rqd": None,
                    "gwt": basic.get("gwtDepth"),
                })

    return {"basic": basic, "survey_profile": pts, "hydraulics": hyd, "borehole_layers": bh}


def extract_file_with_ai(filename: str, raw: bytes, *, user_hint: str = "", use_ai: bool = True) -> dict[str, Any]:
    """Universal bridge data extractor: deterministic for Excel/CSV/JSON, DeepSeek+Regex for PDF/Word/Text."""
    ext = Path(filename or "doc.txt").suffix.lower()
    if ext in (".xlsx", ".xlsm", ".csv", ".json"):
        structured = parse_structured_file(filename, raw)
        has_useful = bool(structured["basic"] or structured["survey_profile"] or structured["hydraulics"] or structured["borehole_layers"] or structured["custom_rates"]["ov"])
        if has_useful or not use_ai:
            return derive_site_engineering(structured)

    raw_text, warnings = _extract_raw_text_from_file(filename, raw)
    rx_data = _regex_extract_unstructured(raw_text)

    intake: dict[str, Any] = {
        "source_file": filename,
        "parse_mode": "regex_fallback",
        "basic": rx_data["basic"],
        "survey_profile": rx_data["survey_profile"],
        "hydraulics": rx_data["hydraulics"],
        "borehole_layers": rx_data["borehole_layers"],
        "custom_rates": {"ov": {}, "rates": {}, "sor_source": ""},
        "doc_fields": list(rx_data["basic"].keys()),
        "notes": warnings,
        "missing_items": [],
        "raw_excerpt": raw_text[:4000],
    }

    if use_ai and raw_text.strip():
        sys_p = (
            "You are a Senior Highway Bridge & Geotechnical Data Engineer. "
            "Extract ONLY facts explicitly stated in the document (NEVER invent numbers). "
            "Return strict JSON with keys:\n"
            "{\n"
            "  \"basic\": {\"project_name\": str|null, \"type\": \"slab|tbeam|psci|box|splate|sbox|truss|boxb|cs|extra|susp|arch\"|null, \"total\": num|null, \"spans\": int|null, \"lanes\": int|null, \"foot\": int|null, \"skewDeg\": num|null, \"llClass\": \"std|heavy|rural\"|null, \"zone\": 2|3|4|5|null, \"exposure\": \"moderate|severe|very_severe|extreme\"|null, \"abutType\": \"wall|spill|counterfort\"|null, \"brgType\": \"auto|elastomeric|pot_ptfe|spherical\"|null, \"fckG\": int|null, \"fckD\": int|null, \"fckS\": int|null, \"frl\": num|null, \"sbcOv\": num|null, \"phiOv\": num|null, \"cOv\": num|null, \"gwtDepth\": num|null, \"wind\": int|null},\n"
            "  \"survey_profile\": [{\"ch\": num, \"gl\": num, \"frl\": num|null, \"remark\": str}],\n"
            "  \"hydraulics\": {\"river\": bool|null, \"hfl\": num|null, \"lwl\": num|null, \"dischargeQ\": num|null, \"siltF\": num|null, \"floodV\": num|null, \"afflux\": num|null, \"vcReqOv\": num|null, \"scourOv\": num|null},\n"
            "  \"borehole_layers\": [{\"support\": str, \"from_m\": num, \"to_m\": num, \"type\": str, \"spt_n\": num|null, \"gam\": num|null, \"phi\": num|null, \"c\": num|null, \"sbc\": num|null, \"rqd\": num|null, \"gwt\": num|null}],\n"
            "  \"custom_rates\": {\"sor_source\": str, \"ov\": {}},\n"
            "  \"notes\": [str],\n"
            "  \"missing_items\": [str]\n"
            "}"
        )
        usr = f"Filename: {filename}\nEngineer Hint: {user_hint or 'Extract all bridge, survey, hydraulic, soil and rate inputs.'}\n\nDOCUMENT TEXT:\n{raw_text[:28000]}"
        parsed, mode = llm_provider.call_deepseek_json(sys_p, [{"role": "user", "content": usr}], max_tokens=16384, reasoning_effort="low", timeout_s=75.0)
        if isinstance(parsed, dict) and any(k in parsed for k in ("basic", "survey_profile", "hydraulics", "borehole_layers")):
            intake["parse_mode"] = mode
            ai_basic = {k: v for k, v in (parsed.get("basic") or {}).items() if v is not None}
            intake["basic"].update(ai_basic)
            if parsed.get("survey_profile"):
                intake["survey_profile"] = parsed["survey_profile"]
            if parsed.get("hydraulics"):
                intake["hydraulics"].update({k: v for k, v in parsed["hydraulics"].items() if v is not None})
            if parsed.get("borehole_layers"):
                intake["borehole_layers"] = parsed["borehole_layers"]
            if parsed.get("custom_rates"):
                cr = parsed["custom_rates"]
                if cr.get("sor_source"):
                    intake["custom_rates"]["sor_source"] = cr["sor_source"]
                if isinstance(cr.get("ov"), dict):
                    intake["custom_rates"]["ov"].update(cr["ov"])
            intake["notes"].extend(parsed.get("notes") or [])
            intake["missing_items"].extend(parsed.get("missing_items") or [])
            intake["doc_fields"] = sorted(set(intake["doc_fields"]) | set(ai_basic.keys()))

    return derive_site_engineering(intake)


def _interp_pts(pts: list[dict[str, Any]], ch: float, key: str = "gl") -> float | None:
    valid = [(p["ch"], p[key]) for p in pts if p.get("ch") is not None and p.get(key) is not None]
    if not valid:
        return None
    valid.sort(key=lambda x: x[0])
    if ch <= valid[0][0]:
        return float(valid[0][1])
    if ch >= valid[-1][0]:
        return float(valid[-1][1])
    for i in range(len(valid) - 1):
        x0, y0 = valid[i]
        x1, y1 = valid[i + 1]
        if x0 <= ch <= x1:
            if abs(x1 - x0) < 1e-9:
                return float(y0)
            t = (ch - x0) / (x1 - x0)
            return float(y0 + t * (y1 - y0))
    return float(valid[-1][1])


def irc5_vertical_clearance(discharge_q: float | None, is_river: bool) -> float:
    if not is_river:
        return 5.50
    if discharge_q is None or discharge_q <= 0:
        return 1.20
    if discharge_q <= 30.0:
        return 0.60
    if discharge_q <= 300.0:
        return 0.90
    if discharge_q <= 3000.0:
        return 1.20
    return 1.50


# =============================================================================
# CANONICAL IRC:78-2014 SCOUR ENGINE (K-252 Unified SSOT across all backend modules)
# =============================================================================

def is_rock_soil(soil: Any) -> bool:
    """Return True strictly when soil/stratum is rock (IRC:78-2014 Cl. 703.2.2.2 & Cl. 705.2.2)."""
    return "rock" in str(soil or "").strip().lower()


def irc78_abut_scour_mult(abut_type: Any) -> float:
    """IRC:78-2014 Cl. 703.3.1 abutment scour multiplier: 2.0 for spill-through (scour all around), else 1.27."""
    return 2.0 if "spill" in str(abut_type or "").strip().lower() else 1.27


def irc78_q_aug_factor(q_hfl: float | None, catchment_km2: float | None = None) -> float:
    """IRC:78-2014 Cl. 703.1.1 foundation design discharge augmentation factor (matches Stage-1 100%).

    Uses Catchment Area (km^2) when provided; otherwise uses smooth linear Q-proxy matching Stage-1.
    """
    if catchment_km2 is not None:
        try:
            a_val = float(catchment_km2)
        except (TypeError, ValueError):
            a_val = 0.0
        if math.isfinite(a_val) and a_val > 0.0:
            if a_val <= 3000.0:
                fac = 1.30
            elif a_val <= 10000.0:
                fac = 1.30 - 0.10 * (a_val - 3000.0) / 7000.0
            elif a_val <= 40000.0:
                fac = 1.20 - 0.10 * (a_val - 10000.0) / 30000.0
            else:
                fac = 1.10
            return round(fac, 3)

    try:
        q_val = max(0.0, float(q_hfl or 0.0))
    except (TypeError, ValueError):
        q_val = 0.0
    if not math.isfinite(q_val) or q_val <= 500.0:
        fac = 1.30
    elif q_val <= 3000.0:
        fac = 1.30 - 0.10 * (q_val - 500.0) / 2500.0
    elif q_val <= 10000.0:
        fac = 1.20 - 0.10 * (q_val - 3000.0) / 7000.0
    else:
        fac = 1.10
    return round(fac, 3)


def irc78_well_grip_req(
    hfl_rl_m: float | None,
    msl_rl_m: float | None,
    *,
    soil_key: Any = "medium",
    is_river: bool = True,
    scour_below_hfl_m: float | None = None,
    scour_below_bed_m: float | None = None,
) -> float:
    """IRC:78-2014 Cl. 705.3.1 & Cl. 705.2.2 minimum well grip / rock socketing below MSL.

    - In soil: max(2.0, (HFL - MSL) / 3.0) for river crossings; 2.0 m minimum for dry/bank.
    - In rock: 0.6 m hard rock / 1.0 m general rock sump + dowels (Cl. 705.2.2).
    """
    sk = str(soil_key or "medium").strip().lower()
    if "rock" in sk:
        if "hard" in sk and "soft" not in sk:
            return 0.60
        return 1.00
    if not is_river:
        return 2.00
    d_hfl: float | None = None
    if scour_below_hfl_m is not None:
        try:
            v = float(scour_below_hfl_m)
            if math.isfinite(v) and v > 0.0:
                d_hfl = v
        except (TypeError, ValueError):
            d_hfl = None
    if d_hfl is None and hfl_rl_m is not None and msl_rl_m is not None:
        try:
            h_v, m_v = float(hfl_rl_m), float(msl_rl_m)
            if math.isfinite(h_v) and math.isfinite(m_v) and h_v > m_v:
                d_hfl = h_v - m_v
        except (TypeError, ValueError):
            d_hfl = None
    if d_hfl is None and scour_below_bed_m is not None:
        try:
            sb = float(scour_below_bed_m)
            if math.isfinite(sb) and sb > 0.0:
                d_hfl = sb
        except (TypeError, ValueError):
            d_hfl = None
    return round(max(2.0, (d_hfl or 0.0) / 3.0), 2)


def irc78_lacey_scour(
    *,
    q_hfl: float,
    silt_f: float,
    l_bridge_m: float,
    w_hfl_m: float | None = None,
    pier_obs_width_m: float = 0.0,
    hfl_rl_m: float | None = None,
    deepest_bed_rl_m: float | None = None,
    n_spans: int = 2,
    abut_type: Any = "wall",
    catchment_km2: float | None = None,
    soil: Any = "medium",
    is_river: bool = True,
) -> dict[str, Any]:
    """Canonical IRC:78-2014 Cl. 703 Lacey normal & maximum scour calculation."""
    rock = is_rock_soil(soil)
    abut_mult = irc78_abut_scour_mult(abut_type)
    has_piers = int(n_spans or 1) > 1
    pier_mult = 2.0 if has_piers else abut_mult
    k_sf = round(max(0.4, float(silt_f if silt_f is not None else 1.0)), 3)
    q_in = max(0.0, float(q_hfl or 0.0)) if is_river else 0.0
    q_fac = irc78_q_aug_factor(q_in, catchment_km2=catchment_km2) if (is_river and q_in > 0.0) else 1.0
    q_design = round(q_in * q_fac, 2) if (is_river and q_in > 0.0) else 0.0
    p_w_q = round(4.8 * math.sqrt(q_in), 2) if q_in > 0.0 else 0.0
    p_w_qf = round(4.8 * math.sqrt(q_design), 2) if q_design > 0.0 else 0.0
    l_br = max(4.0, float(l_bridge_m or 20.0))
    w_base = min(float(w_hfl_m), l_br) if (w_hfl_m is not None and float(w_hfl_m) > 0.0) else l_br
    p_obs = max(0.0, float(pier_obs_width_m or 0.0)) if has_piers else 0.0
    l_clear = max(4.0, w_base - p_obs)
    l_eff = round(min(l_clear, max(1.0, p_w_qf)) if p_w_qf > 0.0 else l_clear, 2)

    if (not is_river) or rock or q_design <= 0.0:
        bed_v = round(float(deepest_bed_rl_m), 3) if deepest_bed_rl_m is not None else None
        return {
            "mode": "none" if not is_river else ("rock" if rock else "auto"),
            "is_rock": rock,
            "q_hfl_m3s": round(q_in, 2),
            "catchment_km2": float(catchment_km2) if (catchment_km2 is not None and float(catchment_km2) > 0) else None,
            "q_fac": q_fac,
            "q_design_m3s": q_design,
            "p_w_q_m": p_w_q,
            "p_w_qf_m": p_w_qf,
            "pier_obs_width_m": round(p_obs, 2),
            "l_eff_m": l_eff,
            "db_m3s_per_m": round(q_design / max(1.0, l_eff), 3) if q_design > 0 else 0.0,
            "k_sf": k_sf,
            "d_sm_m": 0.0,
            "pier_mult": pier_mult,
            "abut_mult": abut_mult,
            "d_pier_hfl_m": 0.0,
            "d_abut_hfl_m": 0.0,
            "pier_msl_m": bed_v,
            "abut_msl_m": bed_v,
            "scour_below_bed_pier_m": 0.0,
            "scour_below_bed_abut_m": 0.0,
            "grip_req_pier_m": irc78_well_grip_req(hfl_rl_m, bed_v, soil_key=soil, is_river=is_river),
            "grip_req_abut_m": irc78_well_grip_req(hfl_rl_m, bed_v, soil_key=soil, is_river=is_river),
        }

    db = q_design / max(1.0, l_eff)
    d_sm = 1.34 * ((db ** 2) / k_sf) ** (1.0 / 3.0)
    d_pier_hfl = pier_mult * d_sm
    d_abut_hfl = abut_mult * d_sm

    pier_msl: float | None = None
    abut_msl: float | None = None
    if hfl_rl_m is not None:
        h_v = float(hfl_rl_m)
        pier_msl_raw = h_v - d_pier_hfl
        abut_msl_raw = h_v - d_abut_hfl
        if deepest_bed_rl_m is not None:
            b_v = float(deepest_bed_rl_m)
            pier_msl_raw = min(b_v, pier_msl_raw)
            abut_msl_raw = max(pier_msl_raw, min(b_v, abut_msl_raw))
            sc_bed_pier = max(0.0, b_v - pier_msl_raw)
            sc_bed_abut = max(0.0, b_v - abut_msl_raw)
        else:
            sc_bed_pier = max(0.0, d_pier_hfl)
            sc_bed_abut = max(0.0, d_abut_hfl)
        pier_msl = round(pier_msl_raw, 3)
        abut_msl = round(abut_msl_raw, 3)
        d_pier_hfl_eff = max(0.0, h_v - pier_msl_raw)
        d_abut_hfl_eff = max(0.0, h_v - abut_msl_raw)
    else:
        sc_bed_pier = max(1.5, min(14.0, 0.45 * d_pier_hfl))
        sc_bed_abut = max(1.0, min(14.0, 0.45 * d_abut_hfl))
        d_pier_hfl_eff = d_pier_hfl
        d_abut_hfl_eff = d_abut_hfl

    return {
        "mode": "auto",
        "is_rock": False,
        "q_hfl_m3s": round(q_in, 2),
        "catchment_km2": float(catchment_km2) if (catchment_km2 is not None and float(catchment_km2) > 0) else None,
        "q_fac": q_fac,
        "q_design_m3s": q_design,
        "p_w_q_m": p_w_q,
        "p_w_qf_m": p_w_qf,
        "pier_obs_width_m": round(p_obs, 2),
        "l_eff_m": l_eff,
        "db_m3s_per_m": round(db, 3),
        "k_sf": k_sf,
        "d_sm_m": round(d_sm, 3),
        "pier_mult": pier_mult,
        "abut_mult": abut_mult,
        "d_pier_hfl_m": round(d_pier_hfl_eff, 3),
        "d_abut_hfl_m": round(d_abut_hfl_eff, 3),
        "pier_msl_m": pier_msl,
        "abut_msl_m": abut_msl,
        "scour_below_bed_pier_m": round(sc_bed_pier, 2),
        "scour_below_bed_abut_m": round(sc_bed_abut, 2),
        "grip_req_pier_m": irc78_well_grip_req(hfl_rl_m, pier_msl, soil_key=soil, is_river=True, scour_below_hfl_m=d_pier_hfl_eff),
        "grip_req_abut_m": irc78_well_grip_req(hfl_rl_m, abut_msl, soil_key=soil, is_river=True, scour_below_hfl_m=d_abut_hfl_eff),
    }


def irc78_manual_scour(
    scour_bed_m: float,
    bed_rl_m: float,
    hfl_rl_m: float | None,
    *,
    n_spans: int = 2,
    abut_type: Any = "wall",
    soil: Any = "medium",
    is_river: bool = True,
) -> dict[str, Any]:
    """Canonical IRC:78-2014 Manual/Simple Mode Scour from HFL Datum (FIX BUG 1).

    Given manual pier scour below bed `scour_bed_m` and `hfl_rl_m`:
      - Rock or dry crossing: scour = 0, MSL = bed_rl_m.
      - 1-span bridge (zero piers): manual scour applies directly to abutment (NO 1.27/2.0 factor!).
      - Multi-span bridge:
          pier_msl = bed - scour_bed
          d_pier_hfl = max(scour_bed, HFL - pier_msl)
          d_sm_eq = d_pier_hfl / 2.0
          abut_msl = max(pier_msl, min(bed, HFL - abut_mult * d_sm_eq))
    """
    rock = is_rock_soil(soil)
    b_v = float(bed_rl_m)
    abut_mult = irc78_abut_scour_mult(abut_type)
    has_piers = int(n_spans or 1) > 1
    pier_mult = 2.0 if has_piers else abut_mult

    if (not is_river) or rock:
        b_r = round(b_v, 3)
        return {
            "mode": "none" if not is_river else "rock",
            "is_rock": rock,
            "pier_mult": pier_mult,
            "abut_mult": abut_mult,
            "d_sm_m": 0.0,
            "d_sm_eq_m": 0.0,
            "d_pier_hfl_m": 0.0,
            "d_abut_hfl_m": 0.0,
            "pier_msl_m": b_r,
            "abut_msl_m": b_r,
            "scour_below_bed_pier_m": 0.0,
            "scour_below_bed_abut_m": 0.0,
            "grip_req_pier_m": irc78_well_grip_req(hfl_rl_m, b_r, soil_key=soil, is_river=is_river),
            "grip_req_abut_m": irc78_well_grip_req(hfl_rl_m, b_r, soil_key=soil, is_river=is_river),
        }

    sc = max(0.0, float(scour_bed_m or 0.0))
    if not has_piers:
        # 1-span bridge (zero piers): manual scour applies directly to abutment!
        abut_msl_raw = b_v - sc
        pier_msl_raw = abut_msl_raw
        if hfl_rl_m is not None:
            h_v = float(hfl_rl_m)
            d_abut_hfl = max(sc, h_v - abut_msl_raw)
        else:
            d_abut_hfl = sc
        d_pier_hfl = d_abut_hfl
        d_sm_eq = d_abut_hfl / max(0.1, abut_mult)
    else:
        pier_msl_raw = b_v - sc
        if hfl_rl_m is not None:
            h_v = float(hfl_rl_m)
            d_pier_hfl = max(sc, h_v - pier_msl_raw)
            d_sm_eq = d_pier_hfl / 2.0
            abut_msl_raw = max(pier_msl_raw, min(b_v, h_v - abut_mult * d_sm_eq))
            d_abut_hfl = max(0.0, h_v - abut_msl_raw)
        else:
            d_pier_hfl = sc
            d_sm_eq = sc / 2.0
            d_abut_hfl = sc * (abut_mult / 2.0)
            abut_msl_raw = max(pier_msl_raw, b_v - d_abut_hfl)

    pier_msl = round(pier_msl_raw, 3)
    abut_msl = round(abut_msl_raw, 3)
    return {
        "mode": "manual",
        "is_rock": False,
        "pier_mult": pier_mult,
        "abut_mult": abut_mult,
        "d_sm_m": round(d_sm_eq, 3),
        "d_sm_eq_m": round(d_sm_eq, 3),
        "d_pier_hfl_m": round(d_pier_hfl, 3),
        "d_abut_hfl_m": round(d_abut_hfl, 3),
        "pier_msl_m": pier_msl,
        "abut_msl_m": abut_msl,
        "scour_below_bed_pier_m": round(max(0.0, b_v - pier_msl_raw), 3),
        "scour_below_bed_abut_m": round(max(0.0, b_v - abut_msl_raw), 3),
        "grip_req_pier_m": irc78_well_grip_req(hfl_rl_m, pier_msl, soil_key=soil, is_river=True, scour_below_hfl_m=d_pier_hfl),
        "grip_req_abut_m": irc78_well_grip_req(hfl_rl_m, abut_msl, soil_key=soil, is_river=True, scour_below_hfl_m=d_abut_hfl),
    }


def extract_scour_trace(hyd_ssot: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize optional Stage-1 `hydraulics_resolved.scour_trace` into canonical snake_case keys."""
    if not isinstance(hyd_ssot, dict):
        return {}
    raw = hyd_ssot.get("scour_trace")
    if not isinstance(raw, dict):
        return {}

    def _pick(*keys: str) -> Any:
        for k in keys:
            if k in raw and raw[k] is not None:
                return raw[k]
        return None

    out: dict[str, Any] = {}
    for dst, aliases in (
        ("mode", ("mode", "scour_mode", "scourMode")),
        ("is_rock", ("is_rock", "rock_non_scour", "isRock")),
        ("q_hfl_m3s", ("q_hfl_m3s", "q_hfl", "q_eff_m3s", "qHfl")),
        ("catchment_km2", ("catchment_km2", "catchmentKm2")),
        ("q_fac", ("q_fac", "q_aug_factor", "aug_factor", "qFac")),
        ("q_design_m3s", ("q_design_m3s", "q_design", "q_f", "qDesign")),
        ("p_w_qf_m", ("p_w_qf_m", "pw_qf_m", "regime_w_qf_m", "regimeWidthQf")),
        ("pier_obs_width_m", ("pier_obs_width_m", "pier_obs_m", "pierObsWidth")),
        ("l_eff_m", ("l_eff_m", "le_eff_m", "L_eff", "leEff")),
        ("db_m3s_per_m", ("db_m3s_per_m", "db", "d_b", "q_unit", "Db")),
        ("k_sf", ("k_sf", "silt_f", "K_sf", "siltF")),
        ("d_sm_m", ("d_sm_m", "d_sm", "lacey_dsm_m", "d_sm_eq_m", "laceyDsm")),
        ("pier_mult", ("pier_mult", "pier_scour_mult", "pierMult")),
        ("abut_mult", ("abut_mult", "abut_scour_mult", "abutMult")),
        ("d_pier_hfl_m", ("d_pier_hfl_m", "pier_scour_below_hfl_m", "dPierBelowHfl")),
        ("d_abut_hfl_m", ("d_abut_hfl_m", "abut_scour_below_hfl_m", "dAbutBelowHfl")),
        ("pier_msl_m", ("pier_msl_m", "pier_scour_rl_m", "pierScourRL")),
        ("abut_msl_m", ("abut_msl_m", "abut_scour_rl_m", "abutScourRL")),
        ("scour_below_bed_pier_m", ("scour_below_bed_pier_m", "eff_scour_below_bed_m", "effScour")),
        ("scour_below_bed_abut_m", ("scour_below_bed_abut_m", "abut_scour_below_bed_m")),
        ("grip_req_pier_m", ("grip_req_pier_m", "pier_grip_req_m")),
        ("grip_req_abut_m", ("grip_req_abut_m", "abut_grip_req_m")),
    ):
        v = _pick(*aliases)
        if v is not None:
            out[dst] = v
    return out


def derive_site_engineering(intake: dict[str, Any]) -> dict[str, Any]:
    """Compute IRC hydraulics, scour, support levels, approach suggestions & borehole soil parameters."""
    basic = dict(intake.get("basic") or {})
    pts = list(intake.get("survey_profile") or [])
    hyd = dict(intake.get("hydraulics") or {})
    bh = list(intake.get("borehole_layers") or [])

    provenance: dict[str, str] = {k: "document" for k in basic}
    missing = list(intake.get("missing_items") or [])
    notes = list(intake.get("notes") or [])

    is_river = bool(hyd.get("river", basic.get("river", True)))
    hfl = _to_float(hyd.get("hfl"))
    lwl = _to_float(hyd.get("lwl"))
    q_dis = _to_float(hyd.get("dischargeQ"))
    catchment_km2 = _to_float(hyd.get("catchmentKm2") or hyd.get("catchment_km2") or basic.get("catchmentKm2") or basic.get("catchment_km2"))
    silt_f = max(0.4, _to_float(hyd.get("siltF")) or 1.0)
    flood_v = _to_float(hyd.get("floodV")) or 3.0
    afflux = _to_float(hyd.get("afflux"))
    if afflux is None:
        afflux = 0.20 if is_river else 0.0
    vc_req = _to_float(hyd.get("vcReqOv")) or irc5_vertical_clearance(q_dis, is_river)

    # Borehole geotech aggregation (resolve soil_key BEFORE scour so rock beds get 0 scour per IRC:78 Cl. 703.2.2.2!)
    geotech_derived: dict[str, Any] = {}
    soil_key = str(basic.get("soil") or "medium").strip().lower()
    if bh:
        sbcs = [l["sbc"] for l in bh if l.get("sbc")]
        phis = [l["phi"] for l in bh if l.get("phi") is not None]
        cs = [l["c"] for l in bh if l.get("c") is not None]
        gams = [l["gam"] for l in bh if l.get("gam") is not None]
        gwts = [l["gwt"] for l in bh if l.get("gwt") is not None]
        rock_l = next((l for l in bh if l.get("rqd") is not None or "rock" in str(l.get("type", "")).lower()), None)
        mid_layers = [l for l in bh if l["to_m"] >= 3.0 and l["from_m"] <= 12.0] or bh
        sbc_eff = sum(l["sbc"] for l in mid_layers if l.get("sbc")) / max(1, sum(1 for l in mid_layers if l.get("sbc"))) if any(l.get("sbc") for l in mid_layers) else (sbcs[0] if sbcs else None)
        gwt_eff = gwts[0] if gwts else _to_float(basic.get("gwtDepth"))
        liq_risk = any(
            (l.get("spt_n") is not None and l["spt_n"] < 15)
            and any(k in str(l.get("type", "")).lower() for k in ("sand", "silt"))
            and (gwt_eff is None or l["to_m"] > gwt_eff)
            and l["from_m"] < 15.0
            for l in bh
        )
        avg_n = sum(l["spt_n"] for l in mid_layers if l.get("spt_n") is not None) / max(1, sum(1 for l in mid_layers if l.get("spt_n") is not None)) if any(l.get("spt_n") is not None for l in mid_layers) else 25.0
        soil_key = "rock" if (rock_l and rock_l["from_m"] <= 4.0) else ("dense" if avg_n >= 30 else ("soft" if avg_n < 12 else "medium"))
        seis_class = "I (Rock/Hard)" if soil_key == "rock" else ("II (Medium)" if soil_key == "dense" or avg_n >= 18 else "III (Soft)")
        geotech_derived = {
            "soil": soil_key,
            "sbc_kpa": round(sbc_eff, 1) if sbc_eff else None,
            "phi_deg": round(sum(phis) / len(phis), 1) if phis else None,
            "c_kpa": round(sum(cs) / len(cs), 1) if cs else None,
            "gam_kNm3": round(sum(gams) / len(gams), 2) if gams else None,
            "gwt_depth_m": round(gwt_eff, 2) if gwt_eff is not None else None,
            "rock_depth_m": rock_l["from_m"] if rock_l else None,
            "rock_rqd_pct": rock_l.get("rqd") if rock_l else None,
            "liquefaction_risk": liq_risk,
            "seis_soil_class": seis_class,
        }
        basic["groundMode"] = "borehole"
        basic["boreholeLayers"] = bh
        basic["soil"] = soil_key
        if gwt_eff is not None:
            basic["gwtDepth"] = gwt_eff
        provenance["boreholeLayers"] = "document"
        if sbc_eff and "sbcOv" not in basic:
            basic["sbcOv"] = round(sbc_eff, 1)
            provenance["sbcOv"] = "derived"

    # Waterway width & scour
    deepest_bed = min((p["gl"] for p in pts if p.get("gl") is not None), default=None)
    if deepest_bed is None:
        deepest_bed = _to_float(basic.get("bed") or basic.get("bedRL") or hyd.get("bed") or hyd.get("bedRL"))
    wetted_width = None
    wetted_span_start = None
    wetted_span_end = None
    if pts and hfl is not None:
        # HYD-21: Linearly interpolate HFL bank crossings (matching Stage-1 findHflCrossings!) instead of coarse discrete station bounds
        sorted_pts = sorted((p for p in pts if p.get("gl") is not None and p.get("ch") is not None), key=lambda x: x["ch"])
        crossings: list[float] = []
        for idx_p, pt_cur in enumerate(sorted_pts):
            if pt_cur["gl"] <= hfl:
                crossings.append(float(pt_cur["ch"]))
            if idx_p + 1 < len(sorted_pts):
                pt_nxt = sorted_pts[idx_p + 1]
                d1, d2 = float(pt_cur["gl"]) - hfl, float(pt_nxt["gl"]) - hfl
                if (d1 < 0 < d2) or (d2 < 0 < d1):
                    t_cr = abs(d1) / max(1e-9, abs(d1) + abs(d2))
                    crossings.append(float(pt_cur["ch"]) + t_cr * (float(pt_nxt["ch"]) - float(pt_cur["ch"])))
        if len(crossings) >= 2:
            wetted_span_start = round(min(crossings), 3)
            wetted_span_end = round(max(crossings), 3)
            wetted_width = round(wetted_span_end - wetted_span_start, 2)

    regime_width = round(4.8 * math.sqrt(q_dis), 2) if (is_river and q_dis and q_dis > 0) else None
    total_len = _to_float(basic.get("total"))
    if total_len is None and wetted_width and wetted_width > 6.0:
        total_len = round(max(wetted_width, (regime_width or 0) * 0.9), 1)
        basic["total"] = total_len
        provenance["total"] = "derived"
    elif total_len is None and regime_width:
        total_len = round(max(12.0, min(400.0, regime_width)), 1)
        basic["total"] = total_len
        provenance["total"] = "derived"
    elif total_len is None:
        total_len = 60.0
        basic["total"] = total_len
        provenance["total"] = "default"
        missing.append("Bridge total length (m) — using 60 m default")

    spans = int(_to_float(basic.get("spans")) or max(1, min(12, round(total_len / 30.0))))
    basic["spans"] = spans
    abut_type = str(basic.get("abutType") or "wall").strip().lower()

    # Support origin x0 (needed to count in-water piers accurately for pier obstruction width!)
    x0 = float(wetted_span_start) if wetted_span_start is not None else 0.0
    if pts:
        min_ch, max_ch = min(p["ch"] for p in pts), max(p["ch"] for p in pts)
        if min_ch <= 0.0 and max_ch >= total_len:
            x0 = 0.0
        elif wetted_span_start is None:
            x0 = min_ch
    span_each = total_len / max(1, spans)
    b_pier_est = _to_float(basic.get("pierT") or basic.get("pierDia") or basic.get("pierWidth")) or 1.2
    in_water_piers = 0
    if spans > 1:
        for idx_p in range(1, spans):
            ch_p = x0 + idx_p * span_each
            if wetted_span_start is not None and wetted_span_end is not None:
                if (wetted_span_start - 0.5) <= ch_p <= (wetted_span_end + 0.5):
                    in_water_piers += 1
            else:
                in_water_piers += 1
    pier_obs_width = round(in_water_piers * b_pier_est, 2)

    # K-252: Unified IRC:78-2014 Scour (Cl. 703.1.1 aug factor, Cl. 703.2 L_eff capped at Pw(Qf) minus pier obs,
    # Cl. 703.2.2.2 rock non-scourable, Cl. 703.3.1 1-span vs multi-span & spill vs wall, HFL datum manual fallback!)
    lacey_dsm: float | None = None
    pier_scour_below_hfl: float | None = None
    abut_scour_below_hfl: float | None = None
    pier_msl_rl: float | None = None
    abut_msl_rl: float | None = None
    q_aug_fac: float | None = None
    q_design_val: float | None = None
    l_eff_val: float | None = None
    scour_trace: dict[str, Any] = {}
    scour_below_bed = _to_float(hyd.get("scourOv"))

    if not is_river:
        scour_below_bed = 0.0
        provenance["scour"] = "derived"
        scour_trace = irc78_manual_scour(0.0, deepest_bed or 0.0, hfl, n_spans=spans, abut_type=abut_type, soil=soil_key, is_river=False)
    elif is_rock_soil(soil_key):
        scour_below_bed = 0.0
        lacey_dsm = 0.0
        pier_scour_below_hfl = 0.0
        abut_scour_below_hfl = 0.0
        pier_msl_rl = round(float(deepest_bed), 3) if deepest_bed is not None else None
        abut_msl_rl = pier_msl_rl
        if q_dis and q_dis > 0:
            q_aug_fac = irc78_q_aug_factor(q_dis, catchment_km2=catchment_km2)
            q_design_val = round(q_dis * q_aug_fac, 2)
        scour_trace = irc78_lacey_scour(
            q_hfl=q_dis or 0.0, silt_f=silt_f, l_bridge_m=total_len, w_hfl_m=wetted_width,
            pier_obs_width_m=pier_obs_width, hfl_rl_m=hfl, deepest_bed_rl_m=deepest_bed,
            n_spans=spans, abut_type=abut_type, catchment_km2=catchment_km2, soil=soil_key, is_river=True,
        )
        l_eff_val = scour_trace.get("l_eff_m")
        provenance["scour"] = "derived"
    elif scour_below_bed is not None:
        provenance["scour"] = "document"
        if deepest_bed is not None:
            scour_trace = irc78_manual_scour(
                scour_below_bed, deepest_bed, hfl, n_spans=spans, abut_type=abut_type, soil=soil_key, is_river=True,
            )
            lacey_dsm = scour_trace["d_sm_eq_m"]
            pier_scour_below_hfl = round(scour_trace["d_pier_hfl_m"], 2)
            abut_scour_below_hfl = round(scour_trace["d_abut_hfl_m"], 2)
            pier_msl_rl = scour_trace["pier_msl_m"]
            abut_msl_rl = scour_trace["abut_msl_m"]
    elif q_dis and q_dis > 0:
        scour_trace = irc78_lacey_scour(
            q_hfl=q_dis, silt_f=silt_f, l_bridge_m=total_len, w_hfl_m=wetted_width,
            pier_obs_width_m=pier_obs_width, hfl_rl_m=hfl, deepest_bed_rl_m=deepest_bed,
            n_spans=spans, abut_type=abut_type, catchment_km2=catchment_km2, soil=soil_key, is_river=True,
        )
        q_aug_fac = scour_trace["q_fac"]
        q_design_val = scour_trace["q_design_m3s"]
        l_eff_val = scour_trace["l_eff_m"]
        lacey_dsm = scour_trace["d_sm_m"]
        pier_scour_below_hfl = round(scour_trace["d_pier_hfl_m"], 2)
        abut_scour_below_hfl = round(scour_trace["d_abut_hfl_m"], 2)
        pier_msl_rl = scour_trace["pier_msl_m"]
        abut_msl_rl = scour_trace["abut_msl_m"]
        scour_below_bed = scour_trace["scour_below_bed_pier_m"] if spans > 1 else scour_trace["scour_below_bed_abut_m"]
        provenance["scour"] = "derived"
    else:
        scour_below_bed = 4.0
        provenance["scour"] = "default"
        if deepest_bed is not None:
            scour_trace = irc78_manual_scour(
                scour_below_bed, deepest_bed, hfl, n_spans=spans, abut_type=abut_type, soil=soil_key, is_river=True,
            )
            pier_scour_below_hfl = round(scour_trace["d_pier_hfl_m"], 2)
            abut_scour_below_hfl = round(scour_trace["d_abut_hfl_m"], 2)
            pier_msl_rl = scour_trace["pier_msl_m"]
            abut_msl_rl = scour_trace["abut_msl_m"]

    # Survey-profile FRL values govern; Project_Basic FRL is only the default "if the FRL column is blank"
    # (as the sample template states). Using the basic value first replaced a surveyed FRL (e.g. 1640.571) by a
    # template default (e.g. 100) at every station.
    frl_basic = _to_float(basic.get("frl"))
    frl_default = None
    survey_frls = [p["frl"] for p in pts if p.get("frl") is not None] if pts else []
    if survey_frls:
        frl_default = sum(survey_frls) / len(survey_frls)
        if frl_basic is not None and abs(frl_basic - frl_default) > 0.01:
            notes.append(
                f"Proposed FRL taken from the survey profile ({frl_default:.3f} m); Project_Basic FRL {frl_basic:.3f} m "
                "applies only where the survey FRL column is blank."
            )
            if pts:
                for p_ in pts:
                    if p_.get("frl") is None:
                        p_["frl"] = round(frl_basic, 3)
    elif frl_basic is not None:
        frl_default = frl_basic
    if frl_default is None and deepest_bed is not None:
        est_h = _to_float(basic.get("H")) or 8.0
        frl_default = deepest_bed + est_h
        if hfl is not None:
            frl_default = max(frl_default, hfl + afflux + vc_req + 1.9)

    support_levels: list[dict[str, Any]] = []
    max_pier_h = 0.0
    for idx in range(spans + 1):
        ch = round(x0 + idx * span_each, 3)
        name = "A1" if idx == 0 else ("A2" if idx == spans else f"P{idx}")
        gl = _interp_pts(pts, ch, "gl") if pts else deepest_bed
        frl_i = (_interp_pts(pts, ch, "frl") if pts else None) or frl_default
        h_local = round(frl_i - gl, 3) if (frl_i is not None and gl is not None) else (_to_float(basic.get("H")) or 8.0)
        is_abut_sup = idx in (0, spans)
        if not is_river or gl is None:
            scour_rl = None
        elif is_rock_soil(soil_key):
            scour_rl = round(gl, 3)
        elif is_abut_sup and hfl is not None and gl >= hfl:
            scour_rl = None  # HYD-21: Dry outside-river abutment bank above HFL
        elif is_abut_sup and abut_msl_rl is not None:
            scour_rl = round(min(gl, abut_msl_rl), 3)
        elif not is_abut_sup and pier_msl_rl is not None:
            scour_rl = round(min(gl, pier_msl_rl), 3)
        elif is_abut_sup and abut_scour_below_hfl is not None and hfl is not None:
            scour_rl = round(min(gl, hfl - abut_scour_below_hfl), 3)
        elif not is_abut_sup and pier_scour_below_hfl is not None and hfl is not None:
            scour_rl = round(min(gl, hfl - pier_scour_below_hfl), 3)
        else:
            _m_sup = irc78_manual_scour(
                scour_below_bed or 0.0, deepest_bed if deepest_bed is not None else gl, hfl,
                n_spans=spans, abut_type=abut_type, soil=soil_key, is_river=True,
            )
            scour_rl = round(min(gl, _m_sup["abut_msl_m"] if is_abut_sup else _m_sup["pier_msl_m"]), 3)
        if idx not in (0, spans):
            max_pier_h = max(max_pier_h, h_local)
        support_levels.append({
            "name": name,
            "chainage_m": ch,
            "frl_m": round(frl_i, 3) if frl_i is not None else None,
            "gl_m": round(gl, 3) if gl is not None else None,
            "height_H_m": round(max(2.5, h_local), 3),
            "scour_rl_m": scour_rl,
        })

    if "H" not in basic:
        if max_pier_h > 0:
            basic["H"] = round(max_pier_h, 2)
            provenance["H"] = "derived"
        elif support_levels:
            basic["H"] = round(max(s["height_H_m"] for s in support_levels), 2)
            provenance["H"] = "derived"

    # Approach fill analysis
    approach_suggestion = None
    if pts and frl_default is not None:
        left_pts = [p for p in pts if p["ch"] <= x0 and p.get("gl") is not None]
        right_pts = [p for p in pts if p["ch"] >= x0 + total_len and p.get("gl") is not None]
        l_fills = [max(0.0, (p.get("frl") or frl_default) - p["gl"]) for p in left_pts if ((p.get("frl") or frl_default) - p["gl"]) > 1.5]
        r_fills = [max(0.0, (p.get("frl") or frl_default) - p["gl"]) for p in right_pts if ((p.get("frl") or frl_default) - p["gl"]) > 1.5]
        if l_fills or r_fills:
            max_fill = max(l_fills + r_fills)
            avg_fill = sum(l_fills + r_fills) / len(l_fills + r_fills)
            l_len = max(0.0, x0 - min(p["ch"] for p in left_pts)) if l_fills else 0.0
            r_len = max(0.0, max(p["ch"] for p in right_pts) - (x0 + total_len)) if r_fills else 0.0
            approach_suggestion = {
                "rwType": "re" if max_fill > 6.5 else "rcc",
                "rwH": round(min(15.0, max(2.0, avg_fill)), 2),
                "rwLen": round(max(10.0, (l_len + r_len) * 2.0), 1),
                "left_max_fill_m": round(max(l_fills, default=0.0), 2),
                "right_max_fill_m": round(max(r_fills, default=0.0), 2),
            }

    # Build P_patch ready for SETU stage 1
    p_patch = dict(basic)
    p_patch["river"] = is_river
    # K-252: Do NOT emit default P_patch["scour"] = 4.0 when Survey CSV has no Q & no scourOv (avoids locking scourMode="manual"!)
    if (not is_river) or provenance.get("scour") in ("document", "derived"):
        p_patch["scour"] = scour_below_bed
    if pts:
        p_patch["crossingMode"] = "survey"
        p_patch["surveyPts"] = pts
    if hfl is not None:
        p_patch["hfl"] = hfl
    if lwl is not None:
        p_patch["lwl"] = lwl
    if q_dis is not None:
        p_patch["dischargeQ"] = q_dis
    if catchment_km2 is not None:
        p_patch["catchmentKm2"] = catchment_km2
    p_patch["siltF"] = silt_f
    p_patch["floodV"] = flood_v
    p_patch["afflux"] = afflux
    if frl_default is not None:
        p_patch["frl"] = round(frl_default, 3)

    derived = {
        "wetted_width_m": wetted_width,
        "regime_width_lacey_m": regime_width,
        "q_aug_factor": q_aug_fac,
        "q_design_m3s": q_design_val,
        "pier_obs_width_m": pier_obs_width,
        "l_eff_m": l_eff_val,
        "lacey_dsm_m": round(lacey_dsm, 2) if lacey_dsm is not None else None,
        "max_scour_below_hfl_m": pier_scour_below_hfl,
        "abut_scour_below_hfl_m": abut_scour_below_hfl,
        "pier_msl_m": pier_msl_rl,
        "abut_msl_m": abut_msl_rl,
        "scour_below_bed_m": scour_below_bed,
        "scour_trace": scour_trace,
        "vc_required_irc5_m": vc_req,
        "deepest_bed_rl_m": deepest_bed,
        "proposed_frl_m": round(frl_default, 3) if frl_default is not None else None,
        "support_levels": support_levels,
        "approach_suggestion": approach_suggestion,
        "geotech": geotech_derived,
    }

    return {
        "ok": True,
        "source_file": intake.get("source_file", ""),
        "parse_mode": intake.get("parse_mode", "deterministic"),
        "P_patch": p_patch,
        "survey_pts": pts,
        "hydraulics": {
            "river": is_river, "hfl": hfl, "lwl": lwl, "dischargeQ": q_dis, "catchmentKm2": catchment_km2,
            "siltF": silt_f, "floodV": flood_v, "afflux": afflux, "vcReqOv": hyd.get("vcReqOv"),
        },
        "borehole_layers": bh,
        "custom_rates": intake.get("custom_rates", {"ov": {}, "rates": {}, "sor_source": ""}),
        "derived": derived,
        "provenance": provenance,
        "notes": notes,
        "missing_items": missing,
    }
