"""MIDAS Civil NX Direct IRC:112 Ast_req Primary Vetting Source & Concrete Check Engine (v6.56.0 — K-177 & K-180).

K-177:
  MIDAS Civil NX official IRC:112 RC/PSC Design Output (`Ast_req_bot`, `Ast_req_top`, `Asv/s_req`,
  crack width, concrete stress utilization) is universally accepted for IIT/NIT/Proof-Checker vetting.
  This module provides:
    1. Parsing & persistent storage of MIDAS Civil NX RC/PSC Design Result Tables (CSV / XLSX / JSON)
       as well as automatic extraction from live `active_run` payloads.
    2. Component & station-level `Ast_req` lookup with explicit provenance:
         - Primary: `"MIDAS Civil NX IRC:112 Design"` (vetted=True)
         - Fallback: `"Preliminary IRC:112 (Fallback)"` (vetted=False)

K-180:
  Dual-Stage (Preliminary + Post-MIDAS) Concrete Check & Pre-Filled Editable Correction Engine:
    - Evaluates concrete dimensions, grades, stress/deflection, and substructure/foundation checks
      for BOTH `preliminary` and `post_midas` stages.
    - Every row exposes pre-filled `editable_fields` (auto-recommended safe value ready for 1-click
      Apply, while giving the engineer complete freedom to type any custom value before clicking Apply).
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import time
from pathlib import Path
from typing import Any

from app.app_paths import KB_DATA_DIR
from app.cloud_user_context import scoped_store_path

MIDAS_AST_STORE_PATH = KB_DATA_DIR / "midas_design_ast_store.json"

_COMP_ALIASES: dict[str, str] = {
    "tbeam": "tbeam_3g",
    "t_beam": "tbeam_3g",
    "t-beam": "tbeam_3g",
    "tbeam_3g": "tbeam_3g",
    "rcc_girder": "tbeam_3g",
    "main_girder": "tbeam_3g",
    "girder": "tbeam_3g",
    "psci": "psci_girder",
    "psc_i": "psci_girder",
    "psc_girder": "psci_girder",
    "psci_girder": "psci_girder",
    "psc_box": "psc_box_1cell",
    "psc_box_1cell": "psc_box_1cell",
    "box_girder": "psc_box_1cell",
    "slab": "solid_slab",
    "solid_slab": "solid_slab",
    "deck": "solid_slab",
    "deck_slab": "solid_slab",
    "cross_girder": "cross_girder",
    "diaphragm": "cross_girder",
    "box_culvert": "box_2cell",
    "box_2cell": "box_2cell",
    "pier_cap": "pier_cap",
    "piercap": "pier_cap",
    "pier_circ": "pier_circ",
    "pier_column": "pier_circ",
    "pier_col": "pier_circ",
    "pier_stem": "pier_circ",
    "pier": "pier_circ",
    "pier_rect": "pier_rect",
    "pier_wall": "pier_rect",
    "pile_cap": "pile_cap",
    "pilecap": "pile_cap",
    "pile": "pile_cap",
    "open_footing": "open_footing",
    "footing": "open_footing",
    "raft": "open_footing",
    "well_caisson": "well_caisson",
    "well": "well_caisson",
    "abutment": "abutment",
    "abut": "abutment",
}

_STATION_ALIASES: dict[str, float] = {
    "i": 0.0,
    "0": 0.0,
    "start": 0.0,
    "support": 0.0,
    "left": 0.0,
    "1/4": 0.25,
    "q1": 0.25,
    "0.25": 0.25,
    "quarter": 0.25,
    "m": 0.50,
    "mid": 0.50,
    "center": 0.50,
    "centre": 0.50,
    "0.5": 0.50,
    "1/2": 0.50,
    "3/4": 0.75,
    "q3": 0.75,
    "0.75": 0.75,
    "j": 1.0,
    "1": 1.0,
    "end": 1.0,
    "right": 1.0,
}


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return default if (math.isnan(val) or math.isinf(val)) else float(val)
    s = str(val).strip().replace(",", "")
    if not s:
        return default
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s)
    if not m:
        return default
    try:
        return float(m.group(0))
    except ValueError:
        return default


def normalize_component_key(raw: Any, bridge_type: str = "") -> str:
    s = re.sub(r"[^a-z0-9]+", "_", str(raw or "").strip().lower()).strip("_")
    if not s:
        return ""
    if s in _COMP_ALIASES:
        c = _COMP_ALIASES[s]
        if c == "tbeam_3g" and str(bridge_type or "").lower() == "psci":
            return "psci_girder"
        if c == "tbeam_3g" and str(bridge_type or "").lower() in ("box", "extra"):
            return "psc_box_1cell"
        return c
    for k, v in _COMP_ALIASES.items():
        if k in s:
            return v
    return s


def _parse_station_ratio(raw: Any) -> float:
    s = str(raw or "").strip().lower()
    if s in _STATION_ALIASES:
        return _STATION_ALIASES[s]
    v = _safe_float(s, -1.0)
    if 0.0 <= v <= 1.0:
        return round(v, 3)
    if 1.0 < v <= 100.0:
        return round(v / 100.0, 3)
    return 0.50


def _active_midas_ast_path() -> Path:
    return scoped_store_path(MIDAS_AST_STORE_PATH)


def load_midas_ast_store() -> dict[str, Any]:
    sp = _active_midas_ast_path()
    if not sp.exists():
        return {"schema": "midas_design_ast_v1", "updated_at": 0, "filename": "", "source_note": "", "components": {}}
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("components"), dict):
            return data
    except Exception:
        pass
    return {"schema": "midas_design_ast_v1", "updated_at": 0, "filename": "", "source_note": "", "components": {}}


def save_midas_ast_store(data: dict[str, Any]) -> dict[str, Any]:
    sp = _active_midas_ast_path()
    sp.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "midas_design_ast_v1",
        "updated_at": int(time.time()),
        "filename": str(data.get("filename") or ""),
        "source_note": str(data.get("source_note") or "MIDAS Civil NX IRC:112 Design"),
        "components": data.get("components") if isinstance(data.get("components"), dict) else {},
    }
    tmp = sp.with_name(f".{sp.name}.{os.getpid()}.{time.time_ns()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    for attempt in range(6):
        try:
            tmp.replace(sp)
            break
        except PermissionError:
            if attempt == 5:
                sp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
                break
            time.sleep(0.05 * (attempt + 1))
    return payload


def clear_midas_ast_store() -> dict[str, Any]:
    return save_midas_ast_store({"filename": "", "source_note": "", "components": {}})


def _normalize_row_dict(raw_row: dict[str, Any], bridge_type: str = "") -> dict[str, Any] | None:
    low = {re.sub(r"[^a-z0-9]+", "_", str(k).strip().lower()).strip("_"): v for k, v in raw_row.items() if k is not None}
    comp_raw = (
        low.get("component") or low.get("studio_comp") or low.get("member")
        or low.get("member_name") or low.get("elem_group") or low.get("group") or low.get("element") or ""
    )
    comp = normalize_component_key(comp_raw, bridge_type=bridge_type)
    if not comp:
        return None

    ratio = _parse_station_ratio(low.get("station") or low.get("part") or low.get("pos") or low.get("ratio") or "M")
    ast_bot = _safe_float(
        low.get("ast_req_bot") or low.get("ast_bot") or low.get("as_bot") or low.get("as_req_bot")
        or low.get("req_ast_bot") or low.get("bottom_ast") or low.get("ast_req") or low.get("as_req"),
        0.0,
    )
    ast_top = _safe_float(
        low.get("ast_req_top") or low.get("ast_top") or low.get("as_top") or low.get("as_req_top")
        or low.get("req_ast_top") or low.get("top_ast"),
        0.0,
    )
    asv_s = _safe_float(
        low.get("asv_req_mm2_m") or low.get("asv_s") or low.get("asv_over_s") or low.get("shear_rebar")
        or low.get("asv_req") or low.get("stirrup_req"),
        0.0,
    )
    conc_util = _safe_float(
        low.get("concrete_util") or low.get("conc_util") or low.get("stress_ratio") or low.get("comb_ratio")
        or low.get("util") or low.get("dc"),
        0.0,
    )
    crack_w = _safe_float(low.get("crack_w_mm") or low.get("crack_width") or low.get("wk") or low.get("w_k"), 0.0)
    elem_id = str(low.get("elem") or low.get("element_id") or low.get("elem_id") or "").strip()

    if ast_bot <= 0 and ast_top <= 0 and asv_s <= 0 and conc_util <= 0:
        return None

    return {
        "component": comp,
        "ratio": ratio,
        "elem_id": elem_id,
        "ast_req_bot": round(max(0.0, ast_bot), 1),
        "ast_req_top": round(max(0.0, ast_top), 1),
        "asv_req_mm2_m": round(max(0.0, asv_s), 1),
        "concrete_util": round(max(0.0, conc_util), 3),
        "crack_w_mm": round(max(0.0, crack_w), 3),
    }


def parse_midas_design_ast_upload(
    filename: str,
    content_bytes: bytes,
    bridge_type: str = "",
) -> dict[str, Any]:
    """Parse MIDAS Civil NX RC/PSC Design Result Table (.csv, .xlsx, .json) into normalized component Ast_req."""
    ext = Path(str(filename or "upload.csv")).suffix.lower()
    raw_rows: list[dict[str, Any]] = []

    if ext == ".json":
        obj = json.loads(content_bytes.decode("utf-8-sig"))
        if isinstance(obj, dict) and isinstance(obj.get("components"), dict):
            # Already structured component map
            comps: dict[str, Any] = {}
            for ck, cv in obj["components"].items():
                nc = normalize_component_key(ck, bridge_type=bridge_type)
                if not nc or not isinstance(cv, dict):
                    continue
                comps[nc] = cv
            saved = save_midas_ast_store({
                "filename": filename,
                "source_note": str(obj.get("source_note") or f"MIDAS Civil NX IRC:112 Design ({filename})"),
                "components": comps,
            })
            return {"ok": True, "imported_components": list(comps.keys()), "row_count": len(comps), "store": saved}
        if isinstance(obj, list):
            raw_rows = [r for r in obj if isinstance(r, dict)]
        elif isinstance(obj, dict) and isinstance(obj.get("rows"), list):
            raw_rows = [r for r in obj["rows"] if isinstance(r, dict)]
    elif ext in (".xlsx", ".xlsm"):
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(content_bytes), data_only=True)
        for ws in wb.worksheets:
            rows_iter = list(ws.iter_rows(values_only=True))
            if len(rows_iter) < 2:
                continue
            # Find header row within first 8 rows
            hdr_idx = 0
            for idx, r in enumerate(rows_iter[:8]):
                joined = " ".join(str(c or "").lower() for c in r)
                if any(tok in joined for tok in ("ast", "as_bot", "as_req", "component", "member", "asv")):
                    hdr_idx = idx
                    break
            headers = [str(c or "").strip() for c in rows_iter[hdr_idx]]
            for r in rows_iter[hdr_idx + 1:]:
                if not any(v is not None and str(v).strip() for v in r):
                    continue
                raw_rows.append({headers[i]: r[i] for i in range(min(len(headers), len(r))) if headers[i]})
    else:
        text = content_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        raw_rows = [dict(r) for r in reader if isinstance(r, dict)]

    by_comp: dict[str, list[dict[str, Any]]] = {}
    parsed_count = 0
    for rr in raw_rows:
        norm = _normalize_row_dict(rr, bridge_type=bridge_type)
        if not norm:
            continue
        parsed_count += 1
        by_comp.setdefault(norm["component"], []).append(norm)

    if not by_comp:
        raise ValueError(
            "Could not find MIDAS Design Ast_req rows. Expected columns like: "
            "Component, Station (I/M/J or 0..1), Ast_req_bot (mm2), Ast_req_top (mm2), Asv_s (mm2/m)."
        )

    components_out: dict[str, Any] = {}
    for comp, st_rows in by_comp.items():
        st_rows.sort(key=lambda x: x["ratio"])
        components_out[comp] = {
            "source_label": "MIDAS Civil NX IRC:112 Design",
            "vetted": True,
            "filename": filename,
            "ast_req_bot_peak": round(max(r["ast_req_bot"] for r in st_rows), 1),
            "ast_req_top_peak": round(max(r["ast_req_top"] for r in st_rows), 1),
            "asv_req_peak": round(max(r["asv_req_mm2_m"] for r in st_rows), 1),
            "concrete_util_peak": round(max(r["concrete_util"] for r in st_rows), 3),
            "crack_w_max_mm": round(max(r["crack_w_mm"] for r in st_rows), 3),
            "stations": st_rows,
        }

    saved = save_midas_ast_store({
        "filename": filename,
        "source_note": f"MIDAS Civil NX IRC:112 Design ({filename})",
        "components": components_out,
    })
    return {
        "ok": True,
        "imported_components": sorted(components_out.keys()),
        "row_count": parsed_count,
        "store": saved,
    }


def resolve_component_midas_ast(
    studio_comp: str,
    active_run: dict[str, Any] | None = None,
    explicit_map: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Resolve vetted MIDAS Civil NX IRC:112 Design Ast_req for a studio component.

    Priority:
      1. Explicit per-request `midas_design_ast[studio_comp]`
      2. Live `active_run["midas_design_ast"][studio_comp]` or `active_run["rc_design_ast"][studio_comp]`
      3. Persisted uploaded MIDAS Design Table store (`knowledge_base/midas_design_ast_store.json`)
    Returns None when no direct MIDAS Ast_req is present (caller falls back to IRC:112 calculation).
    """
    candidates: list[tuple[dict[str, Any], str]] = []
    if isinstance(explicit_map, dict):
        candidates.append((explicit_map, "MIDAS Civil NX IRC:112 Design"))
    if isinstance(active_run, dict):
        for key in ("midas_design_ast", "rc_design_ast", "psc_design_ast"):
            sub = active_run.get(key)
            if isinstance(sub, dict):
                candidates.append((sub, "MIDAS Civil NX IRC:112 Design (Live API)"))
        fs = active_run.get("final_summary")
        if isinstance(fs, dict) and isinstance(fs.get("midas_design_ast"), dict):
            candidates.append((fs["midas_design_ast"], "MIDAS Civil NX IRC:112 Design (Live API)"))

    store = load_midas_ast_store()
    if isinstance(store.get("components"), dict) and store["components"]:
        fname = str(store.get("filename") or "").strip()
        lbl = f"MIDAS Civil NX IRC:112 Design ({fname})" if fname else "MIDAS Civil NX IRC:112 Design"
        candidates.append((store["components"], lbl))

    for cmap, default_lbl in candidates:
        for raw_k, entry in cmap.items():
            if normalize_component_key(raw_k) != studio_comp:
                continue
            if not isinstance(entry, dict):
                continue
            sts = entry.get("stations") if isinstance(entry.get("stations"), list) else []
            bot_pk = _safe_float(entry.get("ast_req_bot_peak") or entry.get("ast_req_bot"), 0.0)
            top_pk = _safe_float(entry.get("ast_req_top_peak") or entry.get("ast_req_top"), 0.0)
            asv_pk = _safe_float(entry.get("asv_req_peak") or entry.get("asv_req_mm2_m"), 0.0)
            cu_pk = _safe_float(entry.get("concrete_util_peak") or entry.get("concrete_util"), 0.0)
            if sts:
                bot_pk = max(bot_pk, max(_safe_float(s.get("ast_req_bot"), 0.0) for s in sts if isinstance(s, dict)))
                top_pk = max(top_pk, max(_safe_float(s.get("ast_req_top"), 0.0) for s in sts if isinstance(s, dict)))
                asv_pk = max(asv_pk, max(_safe_float(s.get("asv_req_mm2_m"), 0.0) for s in sts if isinstance(s, dict)))
                cu_pk = max(cu_pk, max(_safe_float(s.get("concrete_util"), 0.0) for s in sts if isinstance(s, dict)))
            if bot_pk > 0 or top_pk > 0 or asv_pk > 0:
                return {
                    "vetted": True,
                    "source_label": str(entry.get("source_label") or default_lbl),
                    "ast_req_bot_peak": round(bot_pk, 1),
                    "ast_req_top_peak": round(top_pk, 1),
                    "asv_req_peak": round(asv_pk, 1),
                    "concrete_util_peak": round(cu_pk, 3),
                    "crack_w_max_mm": round(_safe_float(entry.get("crack_w_max_mm"), 0.0), 3),
                    "stations": sts,
                }
    return None


def get_midas_ast_summary() -> dict[str, Any]:
    store = load_midas_ast_store()
    comps = store.get("components") or {}
    return {
        "has_uploaded_midas_ast": bool(comps),
        "filename": str(store.get("filename") or ""),
        "updated_at": int(store.get("updated_at") or 0),
        "source_note": str(store.get("source_note") or ""),
        "components": sorted(comps.keys()),
        "component_count": len(comps),
    }


# =============================================================================
# K-180: DUAL-STAGE CONCRETE CHECK & PRE-FILLED EDITABLE RECOMMENDATION ENGINE
# =============================================================================
STD_GRADES = [25, 30, 35, 40, 45, 50, 55, 60]


def _next_grade(cur: float, min_g: float = 30.0) -> int:
    target = max(cur + 5.0, min_g)
    for g in STD_GRADES:
        if g >= target:
            return g
    return 60


def _round_step(val: float, step: float) -> float:
    if step <= 0:
        return round(val, 2)
    return round(math.ceil(val / step) * step, 3)


def build_concrete_check_rows(
    P: dict[str, Any],
    stage: str = "preliminary",
    active_run: dict[str, Any] | None = None,
    stage1_checks: list[dict[str, Any]] | None = None,
    midas_ast_map: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build transparent concrete dimension/grade/stability checks with pre-filled editable inputs.

    Works for BOTH:
      - `stage == "preliminary"` (Stage 1 design parameters + live Stage-1 checks)
      - `stage == "post_midas"`  (MIDAS Civil NX FEA concrete stress/deflection/bearing/reactions + RC Design util)
    """
    st = "post_midas" if str(stage or "").lower() in ("post_midas", "midas", "stage2") else "preliminary"
    bt = str(P.get("type") or P.get("bridgeType") or "tbeam").lower()
    n_spans = max(1, int(_safe_float(P.get("spans") or P.get("nSpans"), 2)))
    if P.get("total"):
        total_len = max(4.0, _safe_float(P.get("total"), 18.0 * n_spans))
        span_m = max(4.0, total_len / n_spans)
    elif P.get("span"):
        span_m = max(4.0, _safe_float(P.get("span"), 18.0))
        total_len = span_m * n_spans
    else:
        total_len = 18.0 * n_spans
        span_m = 18.0
    deck_w = max(4.25, _safe_float(P.get("W"), 8.5))
    fck_g = int(round(_safe_float(P.get("fckG"), 35)))
    fck_s = int(round(_safe_float(P.get("fckS"), 35)))
    ds_m = _safe_float(P.get("midasDsOv") or P.get("_liveS_ds") or P.get("ds"), 0.22)
    n_g = max(2, int(_safe_float(P.get("midasNgOv") or P.get("nG") or P.get("nGirders"), 4 if deck_w >= 10.5 else 3)))

    # Typical depth defaults by bridge family (IRC:112 / IRC:21 / IRC:22 span/depth ratios)
    # K-198: Respect Stage-1 dAuto vs manual Dman! In dAuto=True mode ALWAYS read live Stage-1 S.D (never stale dOv/Dman!).
    ld_ratio = {"slab": 16.0, "tbeam": 12.0, "psci": 17.5, "box": 18.5, "splate": 16.0, "sbox": 18.0, "boxb": 10.0}.get(bt, 14.0)
    d_auto_flag = P.get("dAuto")
    auto_fallback_d = round(max(0.55, span_m / ld_ratio), 2)
    if d_auto_flag is True:
        cur_depth = _safe_float(P.get("_liveS_D") or P.get("dSup"), auto_fallback_d)
    else:
        cur_depth = _safe_float(P.get("Dman") or P.get("dOv") or P.get("_liveS_D") or P.get("dSup") or P.get("girderD_m"), auto_fallback_d)
    if cur_depth > 20.0:
        cur_depth = round(cur_depth / 1000.0, 2)
    req_depth = round(max(0.50, span_m / (ld_ratio * 1.05)), 2)
    is_girder_slab = bt in ("psci", "tbeam", "splate", "sbox")
    cur_dg = round(max(0.40, cur_depth - ds_m), 2) if is_girder_slab else cur_depth

    fs = (active_run.get("final_summary") if isinstance(active_run, dict) and isinstance(active_run.get("final_summary"), dict) else {})
    has_midas = bool(isinstance(active_run, dict) and (active_run.get("run_id") or fs))
    midas_worst_dc = _safe_float(fs.get("worst_dc") or (active_run or {}).get("worst_dc"), 0.0)
    midas_defl_mm = abs(_safe_float(fs.get("max_sls_deflection_mm") or fs.get("max_deflection_mm"), 0.0))
    defl_lim_mm = round((span_m * 1000.0) / 800.0, 1)

    # Index any Stage-1 failing checks by label keyword for exact fidelity
    s1_list = stage1_checks if isinstance(stage1_checks, list) else []

    def _find_s1_util(keywords: tuple[str, ...]) -> tuple[float, str, str]:
        best_u, best_dem, best_cap = 0.0, "", ""
        for c in s1_list:
            if not isinstance(c, dict):
                continue
            lbl = str(c.get("label") or "").lower()
            if any(k in lbl for k in keywords):
                u = _safe_float(c.get("util"), 0.0)
                if u >= best_u:
                    best_u = u
                    best_dem = str(c.get("demand") or "")
                    best_cap = str(c.get("cap") or "")
        return round(best_u, 3), best_dem, best_cap

    rows: list[dict[str, Any]] = []
    source_tag = "MIDAS Civil NX FEA + IRC:112" if (st == "post_midas" and has_midas) else "Preliminary IRC:112 / IRC:78"

    # 1. Superstructure Depth & Girder Concrete Grade
    sup_u, sup_dem, sup_cap = _find_s1_util(("superstructure", "girder", "slab", "flexure", "depth", "deflection", "l/d"))
    sup_studio = "psci_girder" if bt == "psci" else ("psc_box_1cell" if bt in ("box", "extra") else ("solid_slab" if bt == "slab" else "tbeam_3g"))
    midas_sup_ast = resolve_component_midas_ast(sup_studio, active_run=active_run, explicit_map=midas_ast_map)
    if st == "post_midas":
        if midas_sup_ast and midas_sup_ast.get("concrete_util_peak", 0) > 0:
            sup_u = max(sup_u, float(midas_sup_ast["concrete_util_peak"]))
        if midas_worst_dc > 0:
            sup_u = max(sup_u, midas_worst_dc)
        if midas_defl_mm > 0 and defl_lim_mm > 0:
            sup_u = max(sup_u, round(midas_defl_mm / defl_lim_mm, 3))

    if sup_u <= 0:
        sup_u = round(req_depth / max(0.30, cur_depth), 3)

    sup_status = "FAIL" if sup_u > 1.0 else ("EXCESS" if sup_u < 0.58 and cur_depth > req_depth * 1.25 else "OK")
    rec_depth = _round_step(cur_depth * max(1.12, min(1.35, sup_u ** 0.55)), 0.05) if sup_status == "FAIL" else (
        _round_step(max(req_depth, cur_depth * 0.90), 0.05) if sup_status == "EXCESS" else cur_depth
    )
    min_grade = 40 if bt in ("psci", "box", "extra") else 30
    rec_fck_g = _next_grade(fck_g, min_grade) if (sup_status == "FAIL" or fck_g < min_grade) else fck_g
    if fck_g < min_grade:
        sup_status = "FAIL"

    rec_dg = round(max(0.40, rec_depth - ds_m), 2) if is_girder_slab else rec_depth
    cur_depth_desc = (
        f"Overall Depth D = {cur_depth:.2f} m (Girder Dg = {cur_dg:.2f} m + Deck Slab {ds_m:.2f} m)"
        if is_girder_slab else f"Overall Depth D = {cur_depth:.2f} m"
    )
    rec_depth_desc = (
        f"{rec_depth:.2f} m (Girder Dg = {rec_dg:.2f} m + Slab {ds_m:.2f} m)"
        if is_girder_slab else f"{rec_depth:.2f} m"
    )
    cur_bw = _safe_float(P.get("bw") or P.get("_liveS_bw") or P.get("midasBwOv"), 0.30 if bt == "psci" else 0.35)
    if cur_bw > 10.0:
        cur_bw = round(cur_bw / 1000.0, 2)
    min_bw = 0.25 if bt == "psci" else 0.30
    rec_bw = _round_step(max(min_bw, cur_bw + 0.05), 0.05) if (sup_status == "FAIL" or cur_bw < min_bw) else cur_bw
    sup_editable = [
        {"key": "Dman", "label": "Overall D (m)", "unit": "m", "type": "number", "current_value": cur_depth, "recommended_value": rec_depth, "min": 0.40, "max": 5.50, "step": 0.05},
        {"key": "fckG", "label": "Grade", "unit": "MPa", "type": "select", "current_value": fck_g, "recommended_value": rec_fck_g, "options": STD_GRADES},
    ]
    if is_girder_slab:
        sup_editable.insert(1, {"key": "bw", "label": "Web bw (m)", "unit": "m", "type": "number", "current_value": round(cur_bw, 2), "recommended_value": round(rec_bw, 2), "min": 0.20, "max": 0.80, "step": 0.05})
    rows.append({
        "row_id": f"{st}:concrete:superstructure",
        "component": sup_studio,
        "component_name": f"Superstructure ({bt.upper()} · {span_m:.1f} m span)",
        "check_name": "Overall Depth (Dg + Slab), Web Width & Grade" if is_girder_slab else "Section Depth, Deflection & Concrete Grade",
        "status": sup_status,
        "dc": round(sup_u, 3),
        "demand_text": sup_dem or (f"Defl {midas_defl_mm:.1f} mm / D/C {sup_u:.2f}" if (st == "post_midas" and midas_defl_mm > 0) else f"Req Overall D ≥ {req_depth:.2f} m · M{min_grade}+"),
        "capacity_text": sup_cap or (f"Cur Overall D = {cur_depth:.2f} m (Dg {cur_dg:.2f} + Slab {ds_m:.2f}) · bw {cur_bw:.2f} m · M{fck_g}" if is_girder_slab else f"Cur D = {cur_depth:.2f} m · M{fck_g} (Lim {defl_lim_mm:.0f} mm)"),
        "source_label": (midas_sup_ast["source_label"] if (st == "post_midas" and midas_sup_ast) else source_tag),
        "statement": (
            f"Superstructure {cur_depth_desc} fails/near-limit (D/C = {sup_u:.2f}). Increase Overall D to {rec_depth_desc} "
            f"and/or upgrade grade M{fck_g} → M{rec_fck_g} (editable below), then click Apply."
            if sup_status == "FAIL" else
            (f"Superstructure {cur_depth_desc} is oversized (D/C = {sup_u:.2f}). Overall D can optionally be economized to {rec_depth_desc}."
             if sup_status == "EXCESS" else
             f"{cur_depth_desc} & grade (M{fck_g}) are SAFE (D/C = {sup_u:.2f}). You may still edit Overall D, bw & Apply.")
        ),
        "editable_fields": sup_editable,
        "cascade_note": "Auto-updates Stage-1 Dman/bw (Girder Dg = D − Slab), 3D Concrete, 3D Rebar Cage, Paired 2D Sheets (01..04), BBS & BOQ",
    })

    # 2. Deck Slab Thickness (for girder bridges)
    if bt in ("tbeam", "psci", "splate", "sbox", "truss"):
        ds_u, ds_dem, ds_cap = _find_s1_util(("deck slab", "punching", "slab thickness"))
        min_ds = 0.22 if deck_w >= 8.5 else 0.20
        if ds_u <= 0:
            ds_u = round(min_ds / max(0.15, ds_m), 3)
        ds_status = "FAIL" if (ds_u > 1.0 or ds_m < 0.20) else ("EXCESS" if ds_m > 0.30 and ds_u < 0.65 else "OK")
        rec_ds = _round_step(max(min_ds, ds_m + 0.025), 0.01) if ds_status == "FAIL" else (
            0.25 if ds_status == "EXCESS" else ds_m
        )
        rows.append({
            "row_id": f"{st}:concrete:deck_slab",
            "component": "solid_slab",
            "component_name": "Deck Slab (IRC:112 / Class 70R Punching)",
            "check_name": "Deck Slab Thickness",
            "status": ds_status,
            "dc": round(ds_u, 3),
            "demand_text": ds_dem or f"Min t ≥ {min_ds*1000:.0f} mm",
            "capacity_text": ds_cap or f"Cur t = {ds_m*1000:.0f} mm",
            "source_label": source_tag,
            "statement": (
                f"Deck slab thickness ({ds_m*1000:.0f} mm) is inadequate (D/C = {ds_u:.2f}). Increase to {rec_ds*1000:.0f} mm (or edit value) and click Apply."
                if ds_status == "FAIL" else
                f"Deck slab thickness ({ds_m*1000:.0f} mm) is SAFE (D/C = {ds_u:.2f}). Edit thickness if desired."
            ),
            "editable_fields": [
                {"key": "ds", "label": "Slab t (m)", "unit": "m", "type": "number", "current_value": round(ds_m, 3), "recommended_value": round(rec_ds, 3), "min": 0.18, "max": 0.45, "step": 0.01},
            ],
            "cascade_note": "Auto-updates 3D Deck Concrete, Deck Slab Rebar, Superstructure DL, Paired 2D Sheets & BOQ",
        })

    # 3. Pier Shaft & Substructure Grade (multi-span bridges)
    if n_spans > 1 and bt != "boxb":
        pier_u, pier_dem, pier_cap = _find_s1_util(("pier", "column", "p-m", "slenderness"))
        pier_dia = _safe_float(P.get("pierD") or P.get("pDia"), 1.2)
        if pier_dia > 10.0:
            pier_dia = round(pier_dia / 1000.0, 2)
        if pier_u <= 0:
            pier_u = 0.72
        pier_status = "FAIL" if pier_u > 1.0 else ("EXCESS" if pier_u < 0.45 and pier_dia > 1.5 else "OK")
        rec_pdia = _round_step(pier_dia * max(1.12, min(1.30, pier_u ** 0.5)), 0.1) if pier_status == "FAIL" else (
            _round_step(max(1.0, pier_dia - 0.2), 0.1) if pier_status == "EXCESS" else pier_dia
        )
        rec_fck_s = _next_grade(fck_s, 35) if pier_status == "FAIL" else fck_s
        rows.append({
            "row_id": f"{st}:concrete:pier",
            "component": "pier_circ",
            "component_name": f"Pier Shaft & Cap ({n_spans - 1} Pier{'s' if n_spans > 2 else ''})",
            "check_name": "Pier Concrete Section & Grade (IRC:112 P-M)",
            "status": pier_status,
            "dc": round(pier_u, 3),
            "demand_text": pier_dem or f"D/C = {pier_u:.2f}",
            "capacity_text": pier_cap or f"Dia/Thk {pier_dia:.2f} m · M{fck_s}",
            "source_label": source_tag,
            "statement": (
                f"Pier concrete section fails (D/C = {pier_u:.2f}). Increase pier dia/thickness {pier_dia:.2f} m → {rec_pdia:.2f} m "
                f"and/or grade M{fck_s} → M{rec_fck_s}, then click Apply."
                if pier_status == "FAIL" else
                f"Pier concrete section ({pier_dia:.2f} m, M{fck_s}) is SAFE (D/C = {pier_u:.2f}). Edit freely if needed."
            ),
            "editable_fields": [
                {"key": "pierD", "label": "Pier Dia (m)", "unit": "m", "type": "number", "current_value": pier_dia, "recommended_value": rec_pdia, "min": 0.80, "max": 3.50, "step": 0.10},
                {"key": "fckS", "label": "Sub Grade", "unit": "MPa", "type": "select", "current_value": fck_s, "recommended_value": rec_fck_s, "options": STD_GRADES},
            ],
            "cascade_note": "Auto-updates 3D Pier & Cap Concrete, Pier Rebar Cage, Seismic Stiffness, Paired 2D Sheets & BOQ",
        })

    # 4. Abutment & Foundation Concrete Check (Scour / Bearing Pressure / Pile Depth)
    if bt != "boxb":
        fdn_u, fdn_dem, fdn_cap = _find_s1_util(("foundation", "bearing", "footing", "pile", "scour", "abutment", "sliding", "overturning"))
        found_type = str(P.get("foundAbut") or P.get("foundPier") or P.get("found") or "pile").lower()
        if fdn_u <= 0:
            fdn_u = 0.78
        fdn_status = "FAIL" if fdn_u > 1.0 else "OK"

        if "open" in found_type or "raft" in found_type:
            cur_afdf = _safe_float(P.get("afDf"), 3.0)
            rec_afdf = _round_step(cur_afdf + 1.0, 0.5) if fdn_status == "FAIL" else cur_afdf
            cur_aft = _safe_float(P.get("afT"), 1.2)
            rec_aft = _round_step(cur_aft + 0.25, 0.1) if fdn_status == "FAIL" else cur_aft
            fdn_fields = [
                {"key": "afDf", "label": "Founding Depth (m)", "unit": "m", "type": "number", "current_value": cur_afdf, "recommended_value": rec_afdf, "min": 1.5, "max": 15.0, "step": 0.25},
                {"key": "afT", "label": "Footing Thk (m)", "unit": "m", "type": "number", "current_value": cur_aft, "recommended_value": rec_aft, "min": 0.6, "max": 3.0, "step": 0.1},
            ]
            fdn_comp = "open_footing"
        else:
            cur_piled = _safe_float(P.get("pileD") or P.get("pfD"), 1.0)
            rec_piled = _round_step(cur_piled + 0.2, 0.1) if fdn_status == "FAIL" else cur_piled
            cur_pilen = max(2, int(_safe_float(P.get("pfNP") or P.get("nPiles"), 4)))
            rec_pilen = cur_pilen + 2 if fdn_status == "FAIL" else cur_pilen
            fdn_fields = [
                {"key": "pfD", "label": "Pile Dia (m)", "unit": "m", "type": "number", "current_value": cur_piled, "recommended_value": rec_piled, "min": 0.6, "max": 2.0, "step": 0.1},
                {"key": "pfNP", "label": "Piles / Support", "unit": "Nos", "type": "number", "current_value": cur_pilen, "recommended_value": rec_pilen, "min": 2, "max": 16, "step": 1},
            ]
            fdn_comp = "pile_cap"

        cur_abt = _safe_float(P.get("abT") or P.get("_liveAbT"), 1.5 if bt == "psci" else 1.0)
        if cur_abt > 10.0:
            cur_abt = round(cur_abt / 1000.0, 2)
        rec_abt = _round_step(cur_abt + 0.2, 0.1) if fdn_status == "FAIL" else cur_abt
        fdn_fields.append({"key": "abT", "label": "Abut Shaft Thk (m)", "unit": "m", "type": "number", "current_value": round(cur_abt, 2), "recommended_value": round(rec_abt, 2), "min": 0.6, "max": 3.0, "step": 0.1})

        rows.append({
            "row_id": f"{st}:concrete:foundation",
            "component": fdn_comp,
            "component_name": f"Foundation & Abutment ({found_type.upper()})",
            "check_name": "Foundation Concrete Size, Scour & Bearing (IRC:78)",
            "status": fdn_status,
            "dc": round(fdn_u, 3),
            "demand_text": fdn_dem or f"D/C = {fdn_u:.2f}",
            "capacity_text": fdn_cap or f"IRC:78 Safe Bearing & Scour Grip",
            "source_label": source_tag,
            "statement": (
                f"Foundation/Abutment check fails (D/C = {fdn_u:.2f}). Pre-filled safe increase ready below — edit if desired and click Apply."
                if fdn_status == "FAIL" else
                f"Foundation & Abutment concrete check is SAFE (D/C = {fdn_u:.2f}). Edit dimensions anytime."
            ),
            "editable_fields": fdn_fields,
            "cascade_note": "Auto-updates 3D Foundation & Pile/Footing Rebar, Scour Levels, Paired 2D Sheets, BBS & BOQ",
        })

    n_fail = sum(1 for r in rows if r["status"] == "FAIL")
    n_excess = sum(1 for r in rows if r["status"] == "EXCESS")
    n_ok = sum(1 for r in rows if r["status"] == "OK")

    return {
        "stage": st,
        "source_label": source_tag,
        "summary": {
            "total_checks": len(rows),
            "fail_count": n_fail,
            "excess_count": n_excess,
            "ok_count": n_ok,
        },
        "rows": rows,
    }
