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
    "cross_girder_int": "cross_girder_int",
    "int_cross_girder": "cross_girder_int",
    "intermediate_cross_girder": "cross_girder_int",
    "int_diaphragm": "cross_girder_int",
    "intermediate_diaphragm": "cross_girder_int",
    "cross_girder": "cross_girder",
    "end_cross_girder": "cross_girder",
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
    "foundation": "foundation",
    "pier_foundation": "foundation",
    "abut_foundation": "abut_foundation",
    "abutment_foundation": "abut_foundation",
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
    for k, v in sorted(_COMP_ALIASES.items(), key=lambda kv: -len(kv[0])):
        if k in s:
            if v == "tbeam_3g" and str(bridge_type or "").lower() == "psci":
                return "psci_girder"
            if v == "tbeam_3g" and str(bridge_type or "").lower() in ("box", "extra"):
                return "psc_box_1cell"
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
    bridge_comp: str | None = None,
    include_uploaded_store: bool = True,
) -> dict[str, Any] | None:
    """Resolve vetted MIDAS Civil NX IRC:112 Design Ast_req for a studio/bridge component.

    Priority:
      1. Explicit per-request `midas_design_ast[bridge_comp or studio_comp]`
      2. Live `active_run["midas_design_ast"]` / `active_run["rc_design_ast"]` / `final_summary["midas_design_ast"]`
      3. Persisted uploaded MIDAS Design Table store (`knowledge_base/midas_design_ast_store.json`)
         when `include_uploaded_store=True`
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

    if include_uploaded_store:
        store = load_midas_ast_store()
        if isinstance(store.get("components"), dict) and store["components"]:
            fname = str(store.get("filename") or "").strip()
            lbl = f"MIDAS Civil NX IRC:112 Design ({fname})" if fname else "MIDAS Civil NX IRC:112 Design"
            candidates.append((store["components"], lbl))

    target_keys: list[str] = []
    if bridge_comp:
        nk_b = normalize_component_key(bridge_comp)
        if nk_b:
            target_keys.append(nk_b)
    if studio_comp and studio_comp not in target_keys:
        target_keys.append(studio_comp)

    for target_k in target_keys:
        for cmap, default_lbl in candidates:
            for raw_k, entry in cmap.items():
                if normalize_component_key(raw_k) != target_k:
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
                if bot_pk > 0 or top_pk > 0 or asv_pk > 0 or cu_pk > 0:
                    return {
                        "vetted": True,
                        "source_label": str(entry.get("source_label") or default_lbl),
                        "ast_req_bot_peak": round(bot_pk, 1),
                        "ast_req_top_peak": round(top_pk, 1),
                        "asv_req_peak": round(asv_pk, 1),
                        "concrete_util_peak": round(cu_pk, 3),
                        "crack_w_max_mm": round(_safe_float(entry.get("crack_w_max_mm"), 0.0), 3),
                        "unit": str(entry.get("unit") or ""),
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
# K-258: PER-COMPONENT EXTRA FOS RESOLVER (STRICT ISOLATION, [1.00 .. 2.00])
# =============================================================================
_FOS_EXACT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "main_girder": ("main_girder", "rcc_girder"),
    "rcc_girder": ("rcc_girder", "main_girder"),
}


def resolve_component_extra_fos(
    extra_fos: dict[str, Any] | None,
    bridge_comp: str,
    kind: str = "conc",
) -> float:
    """Resolve user Check-Panel Extra FOS for `bridge_comp` & `kind` (`conc` | `steel`).

    Strict component isolation:
      - Exact key match only (case-insensitive) — NEVER uses prefix/substring fallback so
        `pier_cap` never bleeds into `pier_stem`, `foundation` never bleeds into
        `abut_foundation`, and `cross_girder` never bleeds into `cross_girder_int`.
      - Clamped strictly to `[1.00, 2.00]` (`round(val, 2)`), defaulting to `1.0` on
        missing, boolean, non-numeric, NaN, or infinite inputs.
    """
    if not isinstance(extra_fos, dict) or not extra_fos:
        return 1.0
    bc = str(bridge_comp or "").strip().lower()
    if not bc:
        return 1.0
    norm_map: dict[str, Any] = {}
    for k, v in extra_fos.items():
        if isinstance(k, str):
            norm_map[k.strip().lower()] = v
    entry = None
    for cand_k in _FOS_EXACT_SYNONYMS.get(bc, (bc,)):
        if cand_k in norm_map:
            entry = norm_map[cand_k]
            break
    if not isinstance(entry, dict):
        return 1.0
    k_norm = str(kind or "conc").strip().lower()
    if k_norm in ("steel", "rebar", "steel_fos", "rebar_fos"):
        sub_keys = ("steel", "rebar", "steel_fos", "rebar_fos")
    else:
        sub_keys = ("conc", "concrete", "conc_fos")
    entry_low = {str(ek).strip().lower(): ev for ek, ev in entry.items() if ek is not None}
    raw_val = None
    for sk in sub_keys:
        if sk in entry_low and entry_low[sk] is not None:
            raw_val = entry_low[sk]
            break
    if raw_val is None or isinstance(raw_val, bool):
        return 1.0
    try:
        v = float(raw_val)
    except (TypeError, ValueError):
        return 1.0
    if math.isnan(v) or math.isinf(v):
        return 1.0
    return round(max(1.0, min(2.0, v)), 2)


# =============================================================================
# K-180: DUAL-STAGE CONCRETE CHECK & PRE-FILLED EDITABLE RECOMMENDATION ENGINE
# =============================================================================
STD_GRADES = [25, 30, 35, 40, 45, 50, 55, 60]
STD_STEEL_GRADES = ["E250", "E350", "E410", "E450"]
STEEL_SUPER_TYPES = ("splate", "sbox", "truss", "arch", "susp", "cs")


def _next_steel_grade(cur_grade: str) -> str:
    g = str(cur_grade or "E350").strip().upper()
    if g not in STD_STEEL_GRADES:
        g = "E350"
    idx = STD_STEEL_GRADES.index(g)
    return STD_STEEL_GRADES[min(len(STD_STEEL_GRADES) - 1, idx + 1)]


def _steel_grade_fy(cur_grade: str) -> float:
    return {"E250": 250.0, "E350": 350.0, "E410": 410.0, "E450": 450.0}.get(str(cur_grade or "E350").strip().upper(), 350.0)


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


def _calc_irc78_pile_safe_kn(
    pile_d_m: float,
    pile_len_m: float,
    soil_str: str = "",
    sbc_kpa: float = 220.0,
    scour_m: float = 0.0,
    fck_s: float = 35.0,
) -> float:
    """IS:2911 Part 1 / IRC:78 soil-, scour- and length-aware single bored pile safe load (kN)."""
    d_p = max(0.60, min(2.50, float(pile_d_m or 1.0)))
    l_p = max(6.0, float(pile_len_m or 15.0))
    sbc = max(60.0, float(sbc_kpa or 220.0))
    sl = str(soil_str or "").strip().lower()

    if (
        "soft" in sl
        or ("clay" in sl and not any(k in sl for k in ("med", "stiff", "hard", "dense")))
        or (not sl and sbc <= 120.0)
    ):
        fs_kpa, qp_kpa = 22.0, 400.0
    elif "rock" in sl or "hard" in sl or (not sl and sbc >= 380.0):
        fs_kpa, qp_kpa = 110.0, 3800.0
    elif "dense" in sl or "stiff" in sl or "gravel" in sl or (not sl and sbc >= 240.0):
        fs_kpa, qp_kpa = 75.0, 2600.0
    else:
        # Medium sand/silt/clay — smoothly interpolate with SBC
        t_s = max(0.0, min(1.0, (sbc - 120.0) / 140.0))
        fs_kpa = 28.0 + 38.0 * t_s
        qp_kpa = 700.0 + 1400.0 * t_s

    l_grip = max(0.0, l_p - max(0.0, float(scour_m or 0.0)))
    a_p = math.pi * (d_p ** 2) / 4.0
    q_skin_ult = math.pi * d_p * l_grip * fs_kpa
    end_fac = 0.0 if l_grip < 1.0 else (min(1.0, (l_grip - 1.0) / 2.0))
    q_end_ult = a_p * qp_kpa * end_fac
    q_safe_geo = (q_skin_ult + q_end_ult) / 2.5
    q_struct_cap = 0.28 * max(25.0, float(fck_s or 35.0)) * a_p * 1000.0
    return round(max(220.0, min(q_safe_geo, q_struct_cap)), 0)


def build_concrete_check_rows(
    P: dict[str, Any],
    stage: str = "preliminary",
    active_run: dict[str, Any] | None = None,
    stage1_checks: list[dict[str, Any]] | None = None,
    midas_ast_map: dict[str, Any] | None = None,
    check_extra_fos: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build transparent Concrete & Structural Steel dimension/grade/stability checks with pre-filled editable inputs.

    Works accurately & completely for BOTH:
      - `stage == "preliminary"` (Stage 1 IRC:112 / IRC:78 / IRC:22 / IRC:24 / IS:800 checks + live P)
      - `stage == "post_midas"`  (Real MIDAS Civil NX 3D FEA checks: stress, LTB, web shear, studs, fatigue,
                                  PSC CS1/CS3/SLS, deflection, pier P-M, abutment & foundation bearing/piles)
    """
    st = "post_midas" if str(stage or "").lower() in ("post_midas", "midas", "stage2") else "preliminary"
    bt = str(P.get("type") or P.get("bridgeType") or "tbeam").lower()
    is_steel_super = bt in STEEL_SUPER_TYPES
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
    fck_d = int(round(_safe_float(P.get("fckD"), fck_g if bt not in ("splate", "sbox", "truss", "arch", "susp", "cs") else 35)))
    fck_s = int(round(_safe_float(P.get("fckS"), 35)))
    ds_m = _safe_float(P.get("midasDsOv") or P.get("_liveS_ds") or P.get("ds"), 0.22)
    n_g = max(2, int(_safe_float(P.get("midasNgOv") or P.get("_liveS_nG") or P.get("nG") or P.get("nGirders"), 4 if deck_w >= 10.5 else 3)))
    sp_m = max(1.5, deck_w / max(2, n_g))
    h_pier_m = max(3.5, _safe_float(P.get("_livePierH") or P.get("H"), 7.5))
    zone_i = max(2, min(5, int(_safe_float(P.get("zone"), 3))))
    sbc_kpa = max(100.0, _safe_float(P.get("sbc") or P.get("SBC"), 220.0))

    # Typical depth defaults by bridge family (IRC:112 / IRC:21 / IRC:22 / IRC:24 span/depth ratios)
    ld_ratio = {"slab": 16.0, "tbeam": 12.0, "psci": 17.5, "box": 18.5, "splate": 16.0, "sbox": 18.0, "truss": 8.5, "arch": 6.0, "boxb": 10.0}.get(bt, 14.0)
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
    fs_checks = [c for c in (fs.get("checks") or []) if isinstance(c, dict)]
    has_midas = bool(isinstance(active_run, dict) and (active_run.get("run_id") or fs))
    has_uploaded_ast = bool(midas_ast_map or get_midas_ast_summary().get("has_uploaded_midas_ast"))
    midas_worst_dc = _safe_float(fs.get("worst_dc") or (active_run or {}).get("worst_dc"), 0.0)
    midas_defl_mm = abs(_safe_float(fs.get("max_ll_deflection_mm") or fs.get("max_sls_deflection_mm") or fs.get("max_deflection_mm"), 0.0))
    defl_lim_mm = round(_safe_float(fs.get("deflection_limit_mm"), (span_m * 1000.0) / (600.0 if bt in ("splate", "sbox", "truss") else 800.0)), 1)

    s1_list = stage1_checks if isinstance(stage1_checks, list) else []

    def _find_s1_util(keywords: tuple[str, ...], exclude: tuple[str, ...] = ()) -> tuple[float, str, str]:
        best_u, best_dem, best_cap = 0.0, "", ""
        for c in s1_list:
            if not isinstance(c, dict):
                continue
            lbl = (str(c.get("group") or "") + " " + str(c.get("label") or "")).lower()
            if exclude and any(ex in lbl for ex in exclude):
                continue
            if any(k in lbl for k in keywords):
                u = _safe_float(c.get("util"), 0.0)
                if u >= best_u:
                    best_u = u
                    best_dem = str(c.get("demand") or "")
                    best_cap = str(c.get("cap") or "")
        return round(best_u, 3), best_dem, best_cap

    def _find_midas_check(ids: tuple[str, ...] = (), keywords: tuple[str, ...] = (), exclude: tuple[str, ...] = ()) -> tuple[float, str, str, str]:
        """Return `(worst_dc, demand, limit, label)` from real MIDAS Civil NX `final_summary['checks']`.

        Matches exact `ids` first; only falls back to `keywords` (respecting `exclude`) when no exact id matched,
        so e.g. `pier_foundation` NEVER pollutes `pier_strength`!
        """
        best_dc, best_dem, best_lim, best_lbl = 0.0, "", "", ""
        if not fs_checks:
            return 0.0, "", "", ""
        id_set = {x.lower() for x in ids}
        matched_by_id = False
        if id_set:
            for c in fs_checks:
                cid = str(c.get("id") or "").lower()
                if cid in id_set:
                    matched_by_id = True
                    dc_v = _safe_float(c.get("dc"), 0.0)
                    if dc_v >= best_dc:
                        best_dc = dc_v
                        best_dem = str(c.get("demand") or "")
                        best_lim = str(c.get("limit") or "")
                        best_lbl = str(c.get("label") or "")
        if not matched_by_id and keywords:
            for c in fs_checks:
                lbl_l = (str(c.get("group") or "") + " " + str(c.get("label") or "")).lower()
                if exclude and any(ex in lbl_l for ex in exclude):
                    continue
                if any(k in lbl_l for k in keywords):
                    dc_v = _safe_float(c.get("dc"), 0.0)
                    if dc_v >= best_dc:
                        best_dc = dc_v
                        best_dem = str(c.get("demand") or "")
                        best_lim = str(c.get("limit") or "")
                        best_lbl = str(c.get("label") or "")
        return round(best_dc, 3), best_dem, best_lim, best_lbl

    rows: list[dict[str, Any]] = []
    if st == "post_midas":
        if has_midas:
            source_tag = "MIDAS Civil NX 3D FEA"
        elif has_uploaded_ast:
            source_tag = "MIDAS Civil NX IRC:112 Design"
        else:
            source_tag = "Awaiting MIDAS Run (Preliminary IRC Est.)"
    else:
        source_tag = "Preliminary IRC:22 / IRC:24 / IS:800" if is_steel_super else "Preliminary IRC:112 / IRC:78"

    # =========================================================================
    # 1. SUPERSTRUCTURE CHECK: STRUCTURAL STEEL (splate/sbox/truss/arch/susp)
    #    OR CONCRETE / PSC (tbeam/psci/box/extra/slab/boxb)
    # =========================================================================
    if is_steel_super:
        steel_grade = str(P.get("steelGrade") or P.get("_liveS_steelGrade") or "E350").strip().upper()
        if steel_grade not in STD_STEEL_GRADES:
            steel_grade = "E350"
        fy_nom = _steel_grade_fy(steel_grade)
        hw_m = max(0.55, _safe_float(P.get("_liveS_hw"), max(0.60, cur_dg - 0.05)))
        tw_mm = int(round(_safe_float(P.get("stWebThkMm") or P.get("_liveS_tw_mm"), 16 if span_m <= 28 else 20)))
        bft_mm = int(round(_safe_float(P.get("stTopFlgWMm") or P.get("_liveS_bft_mm"), 420 if span_m <= 28 else 500)))
        tft_mm = int(round(_safe_float(P.get("stTopFlgThkMm") or P.get("_liveS_tft_mm"), 22 if span_m <= 28 else 28)))
        bfb_mm = int(round(_safe_float(P.get("stBotFlgWMm") or P.get("_liveS_bfb_mm"), 500 if span_m <= 28 else 600)))
        tfb_mm = int(round(_safe_float(P.get("stBotFlgThkMm") or P.get("_liveS_tfb_mm"), 28 if span_m <= 28 else 36)))
        if tw_mm < 8:
            tw_mm = int(round(tw_mm * 1000))
        if bft_mm < 100:
            bft_mm = int(round(bft_mm * 1000))
        if bfb_mm < 100:
            bfb_mm = int(round(bfb_mm * 1000))
        if tft_mm < 8:
            tft_mm = int(round(tft_mm * 1000))
        if tfb_mm < 8:
            tfb_mm = int(round(tfb_mm * 1000))

        # Run or read REAL IRC:22 / IRC:24 / IS:800 structural steel verification
        st_ver = (fs.get("steel_verification") if (st == "post_midas" and isinstance(fs.get("steel_verification"), dict)) else None)
        if st_ver is None and bt in ("splate", "sbox", "truss"):
            try:
                from app.steel_design_verifier import verify_steel_composite, verify_steel_truss
                spec_v = {
                    "bridge_type": bt,
                    "L_eff_m": span_m,
                    "deck_width_m": deck_w,
                    "nG": n_g,
                    "girder_spacing_m": sp_m,
                    "ds_m": ds_m,
                    "hw_m": hw_m,
                    "tw_m": tw_mm / 1000.0,
                    "bft_m": bft_mm / 1000.0,
                    "tft_m": tft_mm / 1000.0,
                    "bfb_m": bfb_mm / 1000.0,
                    "tfb_m": tfb_mm / 1000.0,
                    "fckD": fck_d,
                    "fckG": fck_g,
                    "fy_mpa": fy_nom,
                    "n_panels": max(6, int(round(span_m / 4.5))),
                    "truss_h_m": max(4.5, cur_depth if bt == "truss" else span_m / 8.5),
                    "truss_bt_m": deck_w + 0.8,
                    "st_shear_conn": str(P.get("stShearConn") or "stud22"),
                }
                if bt in ("splate", "sbox"):
                    vz_fs = _safe_float((fs.get("max_uls_Fz_kN") or {}).get("value") if isinstance(fs.get("max_uls_Fz_kN"), dict) else fs.get("max_uls_Fz_kN"), 0.0) if st == "post_midas" else 0.0
                    my_fs = _safe_float((fs.get("max_uls_My_kNm") or {}).get("value") if isinstance(fs.get("max_uls_My_kNm"), dict) else fs.get("max_uls_My_kNm"), 0.0) if st == "post_midas" else 0.0
                    st_ver = verify_steel_composite(spec_v, vu_kn=vz_fs, mu_knm=my_fs, source_tag=source_tag)
                else:
                    st_ver = verify_steel_truss(spec_v, source_tag=source_tag)
            except Exception:
                st_ver = None

        # Row 1A: Primary Structural Steel Flexure / Stress / Depth / Grade
        st_u_s1, st_dem_s1, st_cap_s1 = _find_s1_util(("steel", "flange", "girder", "chord", "truss", "arch", "deflection", "flexure"), exclude=("deck slab", "pier", "abutment", "foundation", "pile"))
        st_u_nx, st_dem_nx, st_cap_nx, _ = _find_midas_check(ids=("girder_stress", "deflection", "cable_tension"), keywords=("structural steel stress", "steel member", "deflection")) if st == "post_midas" else (0.0, "", "", "")

        st_cs4_dc = 0.0
        st_cs4_dem, st_cs4_cap = "", ""
        if isinstance(st_ver, dict):
            if st_ver.get("kind") == "steel_composite":
                cs4_info = st_ver.get("cs4_composite") or {}
                st_cs4_dc = _safe_float(cs4_info.get("steel_dc"), 0.0)
                if st_cs4_dc > 0:
                    st_cs4_dem = f"σ_steel = {_safe_float(cs4_info.get('sigma_steel_MPa'), 0.0):.1f} MPa"
                    st_cs4_cap = f"≤ f_yd = {_safe_float(cs4_info.get('fyd_MPa'), fy_nom / 1.10):.1f} MPa ({steel_grade})"
            elif st_ver.get("kind") == "steel_truss":
                sched = st_ver.get("member_schedule") or []
                if sched:
                    worst_m = max(sched, key=lambda m: _safe_float(m.get("dc_pm"), 0.0))
                    st_cs4_dc = _safe_float(worst_m.get("dc_pm"), 0.0)
                    st_cs4_dem = f"{worst_m.get('member', 'Chord')}: KL/r={_safe_float(worst_m.get('KL_r'), 0):.0f}, D/C={st_cs4_dc:.2f}"
                    st_cs4_cap = f"{worst_m.get('section', '')} ({steel_grade}, Cap {_safe_float(worst_m.get('Pd_comp_kN'), 0):.0f} kN)"

        if st == "post_midas" and has_midas:
            st_u = max(st_u_nx, st_cs4_dc)
            if midas_defl_mm > 0 and defl_lim_mm > 0:
                st_u = max(st_u, round(midas_defl_mm / defl_lim_mm, 3))
            if st_u <= 0 and midas_worst_dc > 0 and not fs_checks:
                st_u = midas_worst_dc
            st_dem = st_dem_nx or st_cs4_dem or (f"Defl {midas_defl_mm:.1f} mm / D/C {st_u:.2f}" if midas_defl_mm > 0 else f"D/C = {st_u:.2f}")
            st_cap = st_cap_nx or st_cs4_cap or f"IS:2062 {steel_grade} · Overall D={cur_depth:.2f} m"
        else:
            st_u = max(st_u_s1, st_cs4_dc, round(req_depth / max(0.40, cur_depth), 3))
            st_dem = st_dem_s1 or st_cs4_dem or f"Req D ≥ {req_depth:.2f} m · {steel_grade}"
            st_cap = st_cap_s1 or st_cs4_cap or f"Cur D={cur_depth:.2f} m · {steel_grade} (fyd={fy_nom/1.10:.0f} MPa)"

        st_fos_c = resolve_component_extra_fos(check_extra_fos, "main_girder", "conc")
        st_dc_base = round(st_u, 3)
        st_u_eff = round(st_dc_base * st_fos_c, 3)
        st_status = "FAIL" if st_u_eff > 1.0 else ("EXCESS" if st_u_eff < 0.55 and cur_depth > req_depth * 1.25 else "OK")
        rec_sgrade = _next_steel_grade(steel_grade) if st_status == "FAIL" else steel_grade
        if st_status == "FAIL":
            st_depth_fac = max(1.12, min(1.30, st_u_eff ** 0.5)) if st_fos_c <= 1.0 else max(1.12, min(1.65, st_u_eff ** 0.65))
            rec_sdepth = _round_step(min(12.0, cur_depth * st_depth_fac), 0.05)
        elif st_status == "EXCESS":
            rec_sdepth = _round_step(max(req_depth, cur_depth * 0.90), 0.05)
        else:
            rec_sdepth = cur_depth
        st_bump_scale = 1 if st_fos_c <= 1.0 else max(1, int(math.ceil((st_u_eff - 1.0) / 0.15)))
        rec_tfb = min(60, tfb_mm + (6 * st_bump_scale if st_status == "FAIL" else 0))
        rec_bfb = min(900, bfb_mm + (50 * st_bump_scale if st_status == "FAIL" else 0))
        rec_tw = min(40, tw_mm + (2 * st_bump_scale if st_status == "FAIL" else 0))

        st_fields: list[dict[str, Any]] = [
            {"key": "steelGrade", "label": "Steel Grade", "unit": "", "type": "select", "value_type": "string", "prefix": "", "current_value": steel_grade, "recommended_value": rec_sgrade, "options": STD_STEEL_GRADES},
            {"key": "Dman", "label": "Overall D (m)", "unit": "m", "type": "number", "current_value": cur_depth, "recommended_value": rec_sdepth, "min": 0.60, "max": 12.0, "step": 0.05},
        ]
        if bt in ("splate", "sbox"):
            st_fields.extend([
                {"key": "stBotFlgWMm", "label": "Bot Flg W (mm)", "unit": "mm", "type": "number", "current_value": bfb_mm, "recommended_value": rec_bfb, "min": 250, "max": 1000, "step": 25},
                {"key": "stBotFlgThkMm", "label": "Bot Flg t (mm)", "unit": "mm", "type": "number", "current_value": tfb_mm, "recommended_value": rec_tfb, "min": 12, "max": 60, "step": 2},
                {"key": "stWebThkMm", "label": "Web tw (mm)", "unit": "mm", "type": "number", "current_value": tw_mm, "recommended_value": rec_tw, "min": 10, "max": 40, "step": 2},
            ])

        rows.append({
            "row_id": f"{st}:steel:superstructure",
            "category": "structural_steel",
            "component": bt,
            "bridge_component": "main_girder",
            "component_name": f"Structural Steel Superstructure ({bt.upper()} · {span_m:.1f} m span)",
            "check_name": "IS:2062 / IRC:22 / IRC:24 Steel Grade, Bending Stress & Deflection",
            "status": st_status,
            "dc_base": st_dc_base,
            "fos_applied": st_fos_c,
            "dc": st_u_eff,
            "demand_text": st_dem,
            "capacity_text": st_cap,
            "source_label": source_tag,
            "statement": (
                f"Structural steel girder ({steel_grade}, D={cur_depth:.2f} m) FAILS/over-stressed (D/C = {st_u_eff:.2f}). "
                f"Upgrade to {rec_sgrade}, D={rec_sdepth:.2f} m" + (f", Bot Flg {rec_bfb}×{rec_tfb} mm, Web {rec_tw} mm" if bt in ("splate", "sbox") else "") + " and click Apply."
                if st_status == "FAIL" else
                f"Structural steel girder ({steel_grade}, D={cur_depth:.2f} m) is SAFE (D/C = {st_u_eff:.2f}). Edit steel grade or plate dims freely."
            ),
            "editable_fields": st_fields,
            "cascade_note": "Auto-updates Stage-1 Structural Steel Grade/Plates (steelSecAuto=false), 3D Steel Girder, Tonnage BOQ & Checks",
        })

        # Row 1B: Composite Plate/Box Detailed Steel Stability (CS2 LTB + Slender-Web Shear + Shear Studs + Fatigue)
        if bt in ("splate", "sbox") and isinstance(st_ver, dict) and st_ver.get("kind") == "steel_composite":
            cs2 = st_ver.get("cs2_ltb") or {}
            wsh = st_ver.get("web_shear") or {}
            sc_v = st_ver.get("shear_connectors") or {}
            fat = st_ver.get("fatigue") or {}
            stf = st_ver.get("stiffeners") or {}
            ws = st_ver.get("weld_and_splice") or {}
            sub_items_base = [
                ("CS2 Unshored LTB", _safe_float(cs2.get("dc"), 0.0), f"σ={_safe_float(cs2.get('sigma_cs2_MPa'),0):.1f}/{_safe_float(cs2.get('fbd_cs2_MPa'),0):.1f} MPa (χ={_safe_float(cs2.get('chi_LT'),1):.2f})"),
                ("Web Shear Buckling", _safe_float(wsh.get("dc"), 0.0), f"Vu={_safe_float(wsh.get('Vu_kN'),0):.0f}/Vd={_safe_float(wsh.get('Vd_kN'),0):.0f} kN (d/tw={_safe_float(wsh.get('d_over_tw'),0):.0f})"),
                ("IRC:22 Shear Studs", _safe_float(sc_v.get("dc"), 0.0), f"q={_safe_float(sc_v.get('q_uls_kN_m'),0):.0f} kN/m ({sc_v.get('label','Studs')} @{sc_v.get('pitch_end_mm',150)} c/c)"),
                ("Bearing Stiffener", _safe_float(stf.get("bearing_dc"), 0.0), f"Pd={_safe_float(stf.get('bearing_cap_kN'),0):.0f} kN"),
                ("SAW Weld & Splice", max(_safe_float(ws.get("weld_dc"), 0.0), _safe_float(ws.get("splice_dc"), 0.0)), f"{ws.get('weld_leg_mm',8)}mm Weld / {ws.get('n_bolts_flange_side',8)}×M24"),
                ("40t Fatigue (Cat 71)", _safe_float(fat.get("dc"), 0.0), f"Δσ={_safe_float(fat.get('dsigma_MPa'),0):.1f}/{_safe_float(fat.get('limit_MPa'),61.7):.1f} MPa"),
            ]
            # Scale ALL composite sub-checks by st_fos_c BEFORE computing governing D/C & status!
            sub_items_scaled = [(n, round(d, 3), round(d * st_fos_c, 3), t) for n, d, t in sub_items_base]
            gov_lbl, gov_dc_base_raw, gov_dc, gov_txt = max(sub_items_scaled, key=lambda x: x[2])
            det_dc_base = round(max((x[1] for x in sub_items_scaled), default=0.0), 3)
            det_status = "FAIL" if gov_dc > 1.0 else "OK"
            cs2_dc_eff = round(_safe_float(cs2.get("dc"), 0.0) * st_fos_c, 3)
            wsh_dc_eff = round(_safe_float(wsh.get("dc"), 0.0) * st_fos_c, 3)
            cs2_bump = 1 if st_fos_c <= 1.0 else max(1, int(math.ceil(max(0.0, cs2_dc_eff - 1.0) / 0.18)))
            wsh_bump = 1 if st_fos_c <= 1.0 else max(1, int(math.ceil(max(0.0, wsh_dc_eff - 1.0) / 0.18)))
            rec_bft = min(850, bft_mm + (50 * cs2_bump if cs2_dc_eff > 1.0 else (25 if (det_status == "FAIL" and st_fos_c > 1.0) else 0)))
            rec_tft = min(50, tft_mm + (4 * cs2_bump if cs2_dc_eff > 1.0 else (2 if (det_status == "FAIL" and st_fos_c > 1.0) else 0)))
            rec_tw2 = min(40, tw_mm + (4 * wsh_bump if wsh_dc_eff > 1.0 else (2 if (det_status == "FAIL" and st_fos_c > 1.0) else 0)))
            rows.append({
                "row_id": f"{st}:steel:composite_stability",
                "category": "structural_steel",
                "component": bt,
                "bridge_component": "main_girder",
                "component_name": f"Steel Girder LTB, Web Buckling, Studs & Fatigue ({steel_grade})",
                "check_name": "IRC:22 / IRC:24 / IS:800 CS2 LTB + Slender Web + Studs + Splice + Fatigue",
                "status": det_status,
                "dc_base": det_dc_base,
                "fos_applied": st_fos_c,
                "dc": round(gov_dc, 3),
                "demand_text": f"Gov: {gov_lbl} ({gov_txt})",
                "capacity_text": f"Top Flg {bft_mm}×{tft_mm} · Web {int(hw_m*1000)}×{tw_mm} · Studs @{sc_v.get('pitch_end_mm',150)}/{sc_v.get('pitch_mid_mm',225)} c/c",
                "source_label": source_tag,
                "statement": (
                    f"Composite steel detail check FAILS at {gov_lbl} (D/C = {gov_dc:.2f}). "
                    f"Increase top flange to {rec_bft}×{rec_tft} mm and/or web thickness to {rec_tw2} mm and click Apply."
                    if det_status == "FAIL" else
                    f"All 6 composite steel checks (CS2 LTB, Web Shear, Shear Studs, Stiffeners, Weld/Splice, Fatigue) are SAFE (governing {gov_lbl} D/C = {gov_dc:.2f})."
                ),
                "editable_fields": [
                    {"key": "stTopFlgWMm", "label": "Top Flg W (mm)", "unit": "mm", "type": "number", "current_value": bft_mm, "recommended_value": rec_bft, "min": 250, "max": 900, "step": 25},
                    {"key": "stTopFlgThkMm", "label": "Top Flg t (mm)", "unit": "mm", "type": "number", "current_value": tft_mm, "recommended_value": rec_tft, "min": 12, "max": 50, "step": 2},
                    {"key": "stWebThkMm", "label": "Web tw (mm)", "unit": "mm", "type": "number", "current_value": tw_mm, "recommended_value": rec_tw2, "min": 10, "max": 40, "step": 2},
                ],
                "cascade_note": "Auto-updates CS2 LTB stiffness, web slenderness d/tw, shear studs & steel tonnage live",
                "sub_checks": [{"name": n, "dc_base": d_b, "dc": d_e, "detail": t, "status": "PASS" if d_e <= 1.0 else "FAIL"} for n, d_b, d_e, t in sub_items_scaled],
            })
        elif bt == "truss" and isinstance(st_ver, dict) and st_ver.get("kind") == "steel_truss":
            sched = st_ver.get("member_schedule") or []
            gs = st_ver.get("gusset_summary") or {}
            worst_m = max(sched, key=lambda m: _safe_float(m.get("dc_pm"), 0.0)) if sched else {}
            tr_dc_base = round(_safe_float(worst_m.get("dc_pm"), 0.0), 3)
            tr_dc = round(tr_dc_base * st_fos_c, 3)
            tr_status = "FAIL" if tr_dc > 1.0 else "OK"
            rec_tr_grade = _next_steel_grade(steel_grade) if tr_status == "FAIL" else rec_sgrade
            rec_tr_depth = (
                _round_step(min(14.0, cur_depth * max(1.12, min(1.55, tr_dc ** 0.55))), 0.25)
                if (tr_status == "FAIL" and st_fos_c > 1.0) else rec_sdepth
            )
            rows.append({
                "row_id": f"{st}:steel:truss_members",
                "category": "structural_steel",
                "component": "truss",
                "bridge_component": "main_girder",
                "component_name": f"Steel Truss Member Buckling & Gussets ({len(sched)} Groups)",
                "check_name": "IS:800 Cl. 7.1.2 / 9.3 Member P-M, KL/r & M24 HSFG Gussets",
                "status": tr_status,
                "dc_base": tr_dc_base,
                "fos_applied": st_fos_c,
                "dc": tr_dc,
                "demand_text": f"Gov: {worst_m.get('member','Chord')} KL/r={_safe_float(worst_m.get('KL_r'),0):.1f}, χ={_safe_float(worst_m.get('chi'),1):.2f}",
                "capacity_text": f"Twin {gs.get('gusset_thk_mm',20)}mm Gusset · {gs.get('bolt_spec','M24 10.9 HSFG')} · Camber +{st_ver.get('camber_mm',45)}mm",
                "source_label": source_tag,
                "statement": (
                    f"Truss member {worst_m.get('member','Chord')} FAILS P-M/buckling (D/C = {tr_dc:.2f}). Upgrade steel grade to {rec_tr_grade} or deepen truss to {rec_tr_depth:.2f} m."
                    if tr_status == "FAIL" else
                    f"All {len(sched)} truss member groups & gusset connections are SAFE (worst {worst_m.get('member','Chord')} D/C = {tr_dc:.2f})."
                ),
                "editable_fields": [
                    {"key": "steelGrade", "label": "Steel Grade", "unit": "", "type": "select", "value_type": "string", "prefix": "", "current_value": steel_grade, "recommended_value": rec_tr_grade, "options": STD_STEEL_GRADES},
                    {"key": "Dman", "label": "Truss Depth (m)", "unit": "m", "type": "number", "current_value": cur_depth, "recommended_value": rec_tr_depth, "min": 3.0, "max": 14.0, "step": 0.25},
                ],
                "cascade_note": "Auto-updates Truss Chord/Diagonal axial forces, KL/r buckling, gusset bolts & tonnage",
            })
    else:
        # Concrete / PSC Superstructure
        sup_u_s1, sup_dem_s1, sup_cap_s1 = _find_s1_util(("superstructure", "girder", "slab", "flexure", "depth", "deflection", "l/d", "box"), exclude=("deck slab", "pier", "abutment", "foundation", "pile"))
        sup_studio = "psci_girder" if bt == "psci" else ("psc_box_1cell" if bt in ("box", "extra") else ("solid_slab" if bt == "slab" else ("box_2cell" if bt == "boxb" else "tbeam_3g")))
        midas_sup_ast = resolve_component_midas_ast(sup_studio, active_run=active_run, explicit_map=midas_ast_map, include_uploaded_store=(st == "post_midas"))

        if st == "post_midas":
            nx_sup_u, nx_sup_dem, nx_sup_cap, _ = _find_midas_check(ids=("girder_stress", "girder_shear", "deflection", "sls_crack_width"))
            sup_u = nx_sup_u
            if midas_sup_ast and midas_sup_ast.get("concrete_util_peak", 0) > 0:
                sup_u = max(sup_u, float(midas_sup_ast["concrete_util_peak"]))
            if midas_defl_mm > 0 and defl_lim_mm > 0:
                sup_u = max(sup_u, round(midas_defl_mm / defl_lim_mm, 3))
            # Backward-compatible fallback when caller passed only worst_dc without per-check list
            if sup_u <= 0 and midas_worst_dc > 0 and not fs_checks:
                sup_u = midas_worst_dc
            if sup_u <= 0:
                sup_u = max(sup_u_s1, round(req_depth / max(0.30, cur_depth), 3))
            sup_dem = nx_sup_dem or (f"Defl {midas_defl_mm:.1f} mm / D/C {sup_u:.2f}" if midas_defl_mm > 0 else (sup_dem_s1 or f"D/C = {sup_u:.2f}"))
            sup_cap = nx_sup_cap or sup_cap_s1
        else:
            sup_u = sup_u_s1 if sup_u_s1 > 0 else round(req_depth / max(0.30, cur_depth), 3)
            sup_dem, sup_cap = sup_dem_s1, sup_cap_s1

        sup_bcomp = "box_culvert" if bt == "boxb" else "main_girder"
        sup_fos_c = resolve_component_extra_fos(check_extra_fos, sup_bcomp, "conc")
        sup_dc_base = round(sup_u, 3)
        sup_u_eff = round(sup_dc_base * sup_fos_c, 3)
        sup_status = "FAIL" if sup_u_eff > 1.0 else ("EXCESS" if sup_u_eff < 0.58 and cur_depth > req_depth * 1.25 else "OK")
        if sup_status == "FAIL":
            sup_dfac = max(1.12, min(1.35, sup_u_eff ** 0.55)) if sup_fos_c <= 1.0 else max(1.12, min(1.80, sup_u_eff ** 0.72))
            rec_depth = _round_step(min(5.50, cur_depth * sup_dfac), 0.05)
        elif sup_status == "EXCESS":
            rec_depth = _round_step(max(req_depth, cur_depth * 0.90), 0.05)
        else:
            rec_depth = cur_depth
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
        rec_bw = _round_step(min(0.80, max(min_bw, cur_bw + (0.05 if sup_fos_c <= 1.0 else max(0.05, cur_bw * max(0.0, sup_u_eff - 1.0) * 0.5)))), 0.05) if (sup_status == "FAIL" or cur_bw < min_bw) else cur_bw
        sup_editable = [
            {"key": "Dman", "label": "Overall D (m)", "unit": "m", "type": "number", "current_value": cur_depth, "recommended_value": rec_depth, "min": 0.40, "max": 5.50, "step": 0.05},
            {"key": "fckG", "label": "Grade", "unit": "MPa", "type": "select", "prefix": "M", "current_value": fck_g, "recommended_value": rec_fck_g, "options": STD_GRADES},
        ]
        if is_girder_slab:
            sup_editable.insert(1, {"key": "bw", "label": "Web bw (m)", "unit": "m", "type": "number", "current_value": round(cur_bw, 2), "recommended_value": round(rec_bw, 2), "min": 0.20, "max": 0.80, "step": 0.05})
        rows.append({
            "row_id": f"{st}:concrete:superstructure",
            "category": "concrete",
            "component": sup_studio,
            "bridge_component": sup_bcomp,
            "component_name": f"Superstructure ({bt.upper()} · {span_m:.1f} m span)",
            "check_name": "Overall Depth (Dg + Slab), Web Width & Grade" if is_girder_slab else "Section Depth, Deflection & Concrete Grade",
            "status": sup_status,
            "dc_base": sup_dc_base,
            "fos_applied": sup_fos_c,
            "dc": sup_u_eff,
            "demand_text": sup_dem or (f"Defl {midas_defl_mm:.1f} mm / D/C {sup_u_eff:.2f}" if (st == "post_midas" and midas_defl_mm > 0) else f"Req Overall D ≥ {req_depth:.2f} m · M{min_grade}+"),
            "capacity_text": sup_cap or (f"Cur Overall D = {cur_depth:.2f} m (Dg {cur_dg:.2f} + Slab {ds_m:.2f}) · bw {cur_bw:.2f} m · M{fck_g}" if is_girder_slab else f"Cur D = {cur_depth:.2f} m · M{fck_g} (Lim {defl_lim_mm:.0f} mm)"),
            "source_label": (midas_sup_ast["source_label"] if (st == "post_midas" and midas_sup_ast) else source_tag),
            "statement": (
                f"Superstructure {cur_depth_desc} fails/near-limit (D/C = {sup_u_eff:.2f}). Increase Overall D to {rec_depth_desc} "
                f"and/or upgrade grade M{fck_g} → M{rec_fck_g} (editable below), then click Apply."
                if sup_status == "FAIL" else
                (f"Superstructure {cur_depth_desc} is oversized (D/C = {sup_u_eff:.2f}). Overall D can optionally be economized to {rec_depth_desc}."
                 if sup_status == "EXCESS" else
                 f"{cur_depth_desc} & grade (M{fck_g}) are SAFE (D/C = {sup_u_eff:.2f}). You may still edit Overall D, bw & Apply.")
            ),
            "editable_fields": sup_editable,
            "cascade_note": "Auto-updates Stage-1 Dman/bw (Girder Dg = D − Slab), 3D Concrete, 3D Rebar Cage, Paired 2D Sheets (01..04), BBS & BOQ",
        })

        # 1B. PSC Prestress Transfer (CS1) & SLS Compression / Crack-Width Check (psci / box / extra)
        if bt in ("psci", "box", "extra"):
            fci_r = max(0.65, min(0.95, _safe_float(P.get("fciRatio"), 0.80)))
            fci_mpa = round(fci_r * fck_g, 1)
            lim_tr = round(0.50 * fci_mpa, 2)
            lim_sls = round(0.48 * fck_g, 2)
            psc_nx_u, psc_nx_dem, psc_nx_lim, psc_nx_lbl = _find_midas_check(ids=("psc_transfer_stress", "psc_stage2_stress", "psc_sls_rare_comp", "sls_crack_width")) if st == "post_midas" else (0.0, "", "", "")
            psc_s1_u, psc_s1_dem, psc_s1_cap = _find_s1_util(("prestress", "transfer", "tendon", "fibre", "crack", "tension"))
            if st == "post_midas" and psc_nx_u > 0:
                psc_u, psc_dem, psc_cap = psc_nx_u, psc_nx_dem, psc_nx_lim
            elif psc_s1_u > 0:
                psc_u, psc_dem, psc_cap = psc_s1_u, psc_s1_dem, psc_s1_cap
            else:
                # Honest analytical PSC fibre stress ratio vs span/depth & concrete grade
                est_sig_sls = round(min(lim_sls * 1.15, 0.36 * fck_g * (req_depth / max(0.50, cur_depth)) ** 1.3), 2)
                psc_u = round(est_sig_sls / max(1.0, lim_sls), 3)
                psc_dem = f"Est. σ_c = {est_sig_sls:.1f} MPa (f_ci={fci_mpa:.1f} MPa)"
                psc_cap = f"≤ 0.48·fck = {lim_sls:.1f} MPa (CS1 ≤ {lim_tr:.1f} MPa)"
            if fck_g < 40:
                psc_u = max(psc_u, round(40.0 / max(20.0, fck_g), 3))
            psc_dc_base = round(psc_u, 3)
            psc_u_eff = round(psc_dc_base * sup_fos_c, 3)
            psc_status = "FAIL" if psc_u_eff > 1.0 else "OK"
            if psc_status == "FAIL":
                min_psc_g = max(45 if span_m >= 30 else 40, math.ceil(fck_g * psc_u_eff / 5.0) * 5 if sup_fos_c > 1.0 else 0)
                rec_fck_psc = _next_grade(fck_g, min(60.0, float(min_psc_g)))
                rec_fci = round(min(0.92, fci_r + (0.05 if sup_fos_c <= 1.0 else min(0.12, max(0.05, (psc_u_eff - 1.0) * 0.20)))), 2)
            else:
                rec_fck_psc = fck_g
                rec_fci = fci_r
            rows.append({
                "row_id": f"{st}:concrete:psc_prestress",
                "category": "concrete",
                "component": sup_studio,
                "bridge_component": "main_girder",
                "component_name": f"PSC Fibre Stress & Transfer Check (M{fck_g}, f_ci={fci_mpa:.0f} MPa)",
                "check_name": "IRC:112 Cl. 7.9.2 Transfer (0.50·fci) & Cl. 12.2 SLS Rare (0.48·fck)",
                "status": psc_status,
                "dc_base": psc_dc_base,
                "fos_applied": sup_fos_c,
                "dc": psc_u_eff,
                "demand_text": psc_dem,
                "capacity_text": psc_cap,
                "source_label": source_tag,
                "statement": (
                    f"PSC prestress/SLS fibre compression check FAILS (D/C = {psc_u_eff:.2f}). Upgrade girder grade M{fck_g} → M{rec_fck_psc} or release ratio f_ci/f_ck → {rec_fci:.2f}."
                    if psc_status == "FAIL" else
                    f"PSC transfer (CS1) & serviceability (SLS Rare) concrete stresses are SAFE (D/C = {psc_u_eff:.2f}, M{fck_g}, f_ci={fci_r:.2f}·fck)."
                ),
                "editable_fields": [
                    {"key": "fckG", "label": "Girder Grade", "unit": "MPa", "type": "select", "prefix": "M", "current_value": fck_g, "recommended_value": rec_fck_psc, "options": [40, 45, 50, 55, 60]},
                    {"key": "fciRatio", "label": "f_ci / f_ck", "unit": "", "type": "number", "current_value": fci_r, "recommended_value": rec_fci, "min": 0.70, "max": 0.92, "step": 0.02},
                ],
                "cascade_note": "Auto-updates PSC Transfer f_ci, Stage-1/Stage-2 stressing stresses, cable losses & Checks",
            })

        # 1C. Box Culvert Soil Bearing & Wall/Slab Thickness Check (boxb)
        if bt == "boxb":
            box_u_nx, box_dem_nx, box_lim_nx, _ = _find_midas_check(ids=("abut_foundation",), keywords=("box raft", "soil bearing", "sbc")) if st == "post_midas" else (0.0, "", "", "")
            box_u_s1, box_dem_s1, box_cap_s1 = _find_s1_util(("bearing", "sbc", "soil", "raft", "wall"))
            q_est_box = round((cur_depth * 25.0 * 0.45 + 22.0 + 35.0), 1)
            box_u = box_u_nx if (st == "post_midas" and box_u_nx > 0) else (box_u_s1 if box_u_s1 > 0 else round(q_est_box / max(100.0, 1.25 * sbc_kpa), 3))
            box_fos_c = resolve_component_extra_fos(check_extra_fos, "box_culvert", "conc")
            box_dc_base = round(box_u, 3)
            box_u_eff = round(box_dc_base * box_fos_c, 3)
            box_status = "FAIL" if box_u_eff > 1.0 else "OK"
            rows.append({
                "row_id": f"{st}:concrete:box_bearing",
                "category": "concrete",
                "component": "box_2cell",
                "bridge_component": "box_culvert",
                "component_name": "Box Culvert Base Raft Soil Bearing (IRC:78 Winkler)",
                "check_name": "Base Raft Bearing Pressure vs Safe Bearing Capacity",
                "status": box_status,
                "dc_base": box_dc_base,
                "fos_applied": box_fos_c,
                "dc": box_u_eff,
                "demand_text": box_dem_nx or box_dem_s1 or f"q_base ≈ {q_est_box:.0f} kPa",
                "capacity_text": box_lim_nx or box_cap_s1 or f"≤ {1.25 * sbc_kpa:.0f} kPa (1.25×SBC)",
                "source_label": source_tag,
                "statement": (
                    f"Box culvert base soil pressure exceeds SBC (D/C = {box_u_eff:.2f}). Increase box grade or widen barrel/apron."
                    if box_status == "FAIL" else
                    f"Box culvert base raft bearing pressure is SAFE (D/C = {box_u_eff:.2f})."
                ),
                "editable_fields": [
                    {"key": "fckG", "label": "Box Grade", "unit": "MPa", "type": "select", "prefix": "M", "current_value": fck_g, "recommended_value": _next_grade(fck_g, 35) if box_status == "FAIL" else fck_g, "options": STD_GRADES},
                ],
                "cascade_note": "Auto-updates Box Culvert concrete grade, Winkler soil check & 3D/2D Rebar",
            })

    # =========================================================================
    # 2. DECK SLAB THICKNESS & CONCRETE GRADE (ALL GIRDER / STEEL / TRUSS BRIDGES)
    # =========================================================================
    if bt in ("tbeam", "psci", "splate", "sbox", "truss", "arch", "cs", "susp"):
        ds_u_s1, ds_dem_s1, ds_cap_s1 = _find_s1_util(("deck slab", "punching", "slab thickness"))
        ds_u_nx, ds_dem_nx, ds_lim_nx, _ = _find_midas_check(ids=("slab_stress",), keywords=("part 2 deck slab", "deck slab")) if st == "post_midas" else (0.0, "", "", "")
        midas_ds_ast = resolve_component_midas_ast("solid_slab", active_run=active_run, explicit_map=midas_ast_map, bridge_comp="deck_slab", include_uploaded_store=(st == "post_midas"))
        min_ds = 0.22 if (deck_w >= 8.5 or sp_m >= 2.6) else 0.20
        min_fck_d = 35 if bt in ("psci", "splate", "sbox") else 30
        if st == "post_midas" and (ds_u_nx > 0 or (midas_ds_ast and midas_ds_ast.get("concrete_util_peak", 0) > 0)):
            ds_u = max(ds_u_nx, float((midas_ds_ast or {}).get("concrete_util_peak") or 0.0), round(min_ds / max(0.15, ds_m), 3) if ds_m < min_ds else 0.0)
            ds_dem = ds_dem_nx or f"Min t ≥ {min_ds*1000:.0f} mm · M{min_fck_d}+"
            ds_cap = ds_lim_nx or f"Cur t = {ds_m*1000:.0f} mm · M{fck_d}"
        else:
            ds_u = ds_u_s1 if ds_u_s1 > 0 else round(min_ds / max(0.15, ds_m), 3)
            ds_dem = ds_dem_s1 or f"Min t ≥ {min_ds*1000:.0f} mm · M{min_fck_d}+"
            ds_cap = ds_cap_s1 or f"Cur t = {ds_m*1000:.0f} mm · M{fck_d}"
        ds_fos_c = resolve_component_extra_fos(check_extra_fos, "deck_slab", "conc")
        ds_dc_base = round(ds_u, 3)
        ds_u_eff = round(ds_dc_base * ds_fos_c, 3)
        ds_status = "FAIL" if (ds_u_eff > 1.0 or ds_m < 0.20 or fck_d < min_fck_d) else ("EXCESS" if ds_m > 0.30 and ds_u_eff < 0.65 else "OK")
        if ds_u_eff > 1.0 or ds_m < 0.20:
            rec_ds = _round_step(max(min_ds, ds_m + 0.025), 0.01) if ds_fos_c <= 1.0 else _round_step(min(0.45, max(min_ds, ds_m + 0.025, ds_m * ds_u_eff)), 0.01)
        elif ds_status == "EXCESS":
            rec_ds = 0.25
        else:
            rec_ds = ds_m
        rec_fck_d = _next_grade(fck_d, min_fck_d) if (ds_status == "FAIL" or fck_d < min_fck_d) else fck_d
        rows.append({
            "row_id": f"{st}:concrete:deck_slab",
            "category": "concrete",
            "component": "solid_slab",
            "bridge_component": "deck_slab",
            "component_name": f"RCC Deck Slab (IRC:112 / Class 70R Punching · M{fck_d})",
            "check_name": "Deck Slab Thickness, Compression & Concrete Grade",
            "status": ds_status,
            "dc_base": ds_dc_base,
            "fos_applied": ds_fos_c,
            "dc": ds_u_eff,
            "demand_text": ds_dem,
            "capacity_text": ds_cap,
            "source_label": (midas_ds_ast["source_label"] if (st == "post_midas" and midas_ds_ast) else source_tag),
            "statement": (
                f"Deck slab ({ds_m*1000:.0f} mm, M{fck_d}) is inadequate (D/C = {ds_u_eff:.2f}). Increase to {rec_ds*1000:.0f} mm and/or M{rec_fck_d} and click Apply."
                if ds_status == "FAIL" else
                f"Deck slab ({ds_m*1000:.0f} mm, M{fck_d}) is SAFE (D/C = {ds_u_eff:.2f}). Edit thickness or grade if desired."
            ),
            "editable_fields": [
                {"key": "ds", "label": "Slab t (m)", "unit": "m", "type": "number", "current_value": round(ds_m, 3), "recommended_value": round(rec_ds, 3), "min": 0.18, "max": 0.45, "step": 0.01},
                {"key": "fckD", "label": "Deck Grade", "unit": "MPa", "type": "select", "prefix": "M", "current_value": fck_d, "recommended_value": rec_fck_d, "options": STD_GRADES},
            ],
            "cascade_note": "Auto-updates 3D Deck Concrete, Deck Slab Rebar (SL-06), Superstructure DL, Paired 2D Sheets & BOQ",
        })

    # =========================================================================
    # 3A. PIER CAP / HAMMERHEAD CONCRETE CHECK (MULTI-SPAN NON-BOXB — K-258 SPLIT)
    # 3B. PIER SHAFT / COLUMN CONCRETE CHECK (KEEPS IDENTICAL `:pier` ROW_ID!)
    # =========================================================================
    if n_spans > 1 and bt != "boxb":
        pier_type = str(P.get("pier") or P.get("pierType") or "circ").lower()
        pier_sc = "pier_rect" if pier_type in ("wall", "hammer", "rect") else "pier_circ"
        pier_dia = _safe_float(P.get("pierD") or P.get("pDia") or P.get("_livePierD"), 1.2)
        if pier_dia > 10.0:
            pier_dia = round(pier_dia / 1000.0, 2)

        # --- 3A. Dedicated Pier Cap Concrete Check (`{st}:concrete:pier_cap`) ---
        raw_capd = P.get("capD") if P.get("capD") not in (None, "") else (P.get("_liveCapD") or P.get("pierCapD"))
        if raw_capd not in (None, ""):
            cur_capd = _safe_float(raw_capd, 1.35)
        else:
            cur_capd = 1.65 if pier_type == "hammer" else (1.00 if pier_type == "wall" else 1.35)
        if cur_capd > 10.0:
            cur_capd = round(cur_capd / 1000.0, 2)
        cur_capd = max(0.50, round(cur_capd, 2))

        pcap_u_s1, pcap_dem_s1, pcap_cap_s1 = _find_s1_util(("pier cap", "hammerhead", "cap depth", "cap shear"), exclude=("foundation", "pile", "footing", "abutment"))
        pcap_u_nx, pcap_dem_nx, pcap_lim_nx, _ = (
            _find_midas_check(ids=("pier_cap_stress", "pier_cap_shear", "pier_cap"), keywords=("pier cap", "hammerhead"), exclude=("foundation", "pile", "footing", "abutment"))
            if st == "post_midas" else (0.0, "", "", "")
        )
        midas_pcap_ast = resolve_component_midas_ast("pier_cap", active_run=active_run, explicit_map=midas_ast_map, bridge_comp="pier_cap", include_uploaded_store=(st == "post_midas"))

        if st == "post_midas" and (pcap_u_nx > 0 or (midas_pcap_ast and midas_pcap_ast.get("concrete_util_peak", 0) > 0)):
            pcap_u = max(pcap_u_nx, float((midas_pcap_ast or {}).get("concrete_util_peak") or 0.0))
            pcap_dem = pcap_dem_nx or f"MIDAS Pier Cap D/C = {pcap_u:.2f}"
            pcap_cap = pcap_lim_nx or f"Cap Depth {cur_capd:.2f} m · M{fck_s}"
        elif pcap_u_s1 > 0:
            pcap_u, pcap_dem, pcap_cap = pcap_u_s1, pcap_dem_s1, pcap_cap_s1
        else:
            cap_w_m = max(1.8, pier_dia + 0.70)
            pu_pier_tot = 1.45 * (span_m * deck_w * (22.0 + 4.5 * cur_depth) + 1800.0)
            if pier_type == "wall":
                l_cant_m = max(0.55, 0.5 * (cap_w_m - pier_dia))
                v_cap_kn = 0.50 * pu_pier_tot / max(3.5, deck_w * 0.80)
                b_sh_m = 1.0
                req_capd_m = max(0.70, 0.65 * l_cant_m + 0.35)
            else:
                n_cols_c = 2 if (pier_sc == "pier_circ" and deck_w >= 8.5) else 1
                l_cant_m = max(1.2, (0.20 if n_cols_c >= 2 else 0.34) * deck_w)
                v_cap_kn = (0.26 if n_cols_c >= 2 else 0.42) * pu_pier_tot
                b_sh_m = cap_w_m
                req_capd_m = max(0.85, (0.36 if n_cols_c >= 2 else 0.32) * l_cant_m + 0.22)
            d_cap_m = max(0.40, cur_capd - 0.08)
            fcd_c = 0.446 * fck_s
            nu_c = max(0.40, 0.60 * (1.0 - fck_s / 310.0))
            v_rdmax_kn = 0.90 * b_sh_m * d_cap_m * nu_c * fcd_c * 0.457 * 1000.0
            m_cap_knm = v_cap_kn * max(0.50, 0.70 * l_cant_m)
            m_rdc_knm = 0.138 * fck_s * b_sh_m * (d_cap_m ** 2) * 1000.0
            u_cap_sh = v_cap_kn / max(200.0, v_rdmax_kn)
            u_cap_fl = m_cap_knm / max(200.0, m_rdc_knm)
            u_cap_dp = req_capd_m / max(0.40, cur_capd)
            pcap_u = round(min(2.5, max(u_cap_sh, u_cap_fl, u_cap_dp)), 3)
            pcap_dem = f"Req D ≥ {req_capd_m:.2f} m · Vu={v_cap_kn:.0f} kN{'/m' if pier_type == 'wall' else ''}"
            pcap_cap = f"Cur capD={cur_capd:.2f} m · M{fck_s} (VRd,max={v_rdmax_kn:.0f} kN{'/m' if pier_type == 'wall' else ''})"

        pcap_fos_c = resolve_component_extra_fos(check_extra_fos, "pier_cap", "conc")
        pcap_dc_base = round(pcap_u, 3)
        pcap_u_eff = round(pcap_dc_base * pcap_fos_c, 3)
        pcap_status = "FAIL" if pcap_u_eff > 1.0 else ("EXCESS" if pcap_u_eff < 0.45 and cur_capd > 1.80 else "OK")
        if pcap_status == "FAIL":
            rec_capd = _round_step(min(3.50, cur_capd * max(1.10, min(1.85, pcap_u_eff * 1.05))), 0.05)
        elif pcap_status == "EXCESS":
            rec_capd = _round_step(max(0.85, cur_capd - 0.15), 0.05)
        else:
            rec_capd = cur_capd
        rec_fck_pcap = _next_grade(fck_s, 35) if pcap_status == "FAIL" else fck_s
        rows.append({
            "row_id": f"{st}:concrete:pier_cap",
            "category": "concrete",
            "component": "pier_cap",
            "bridge_component": "pier_cap",
            "component_name": f"Pier Cap / Hammerhead ({n_spans - 1} Pier{'s' if n_spans > 2 else ''})",
            "check_name": "Pier Cap Cantilever Depth, Strut Shear & Grade (IRC:112)",
            "status": pcap_status,
            "dc_base": pcap_dc_base,
            "fos_applied": pcap_fos_c,
            "dc": pcap_u_eff,
            "demand_text": pcap_dem or f"D/C = {pcap_u_eff:.2f}",
            "capacity_text": pcap_cap or f"Cap Depth {cur_capd:.2f} m · M{fck_s}",
            "source_label": (midas_pcap_ast["source_label"] if (st == "post_midas" and midas_pcap_ast) else source_tag),
            "statement": (
                f"Pier cap concrete depth/shear check FAILS (D/C = {pcap_u_eff:.2f}). Increase pier cap depth {cur_capd:.2f} m → {rec_capd:.2f} m "
                f"and/or grade M{fck_s} → M{rec_fck_pcap}, then click Apply."
                if pcap_status == "FAIL" else
                f"Pier cap / hammerhead concrete depth ({cur_capd:.2f} m, M{fck_s}) is SAFE (D/C = {pcap_u_eff:.2f}). Edit cap depth or grade freely."
            ),
            "editable_fields": [
                {"key": "capD", "label": "Pier Cap Depth (m)", "unit": "m", "type": "number", "current_value": cur_capd, "recommended_value": rec_capd, "min": 0.60, "max": 3.50, "step": 0.05},
                {"key": "fckS", "label": "Sub Grade", "unit": "MPa", "type": "select", "prefix": "M", "current_value": fck_s, "recommended_value": rec_fck_pcap, "options": STD_GRADES},
            ],
            "cascade_note": "Auto-updates 3D Pier Cap Concrete, Pier Cap Rebar (PC-01/PC-05), Pedestal RL, Paired 2D Sheets & BOQ",
        })

        # --- 3B. Pier Shaft / Column Concrete Check (`{st}:concrete:pier` — exact backward-compatible row_id!) ---
        pier_u_s1, pier_dem_s1, pier_cap_s1 = _find_s1_util(("pier", "column", "p-m", "slenderness"), exclude=("foundation", "pile", "footing", "bearing", "scour", "pier cap", "hammerhead"))
        pier_u_nx, pier_dem_nx, pier_lim_nx, _ = _find_midas_check(ids=("pier_strength",), keywords=("pier", "biaxial p-m", "wall pier"), exclude=("foundation", "pile", "footing", "pier cap", "hammerhead")) if st == "post_midas" else (0.0, "", "", "")
        midas_pier_ast = resolve_component_midas_ast(pier_sc, active_run=active_run, explicit_map=midas_ast_map, bridge_comp="pier_stem", include_uploaded_store=(st == "post_midas"))

        if st == "post_midas" and (pier_u_nx > 0 or (midas_pier_ast and midas_pier_ast.get("concrete_util_peak", 0) > 0)):
            pier_u = max(pier_u_nx, float((midas_pier_ast or {}).get("concrete_util_peak") or 0.0))
            pier_dem = pier_dem_nx or f"MIDAS Pier P-M D/C = {pier_u:.2f}"
            pier_cap = pier_lim_nx or f"Dia/Thk {pier_dia:.2f} m · M{fck_s}"
        elif pier_u_s1 > 0:
            pier_u, pier_dem, pier_cap = pier_u_s1, pier_dem_s1, pier_cap_s1
        else:
            # Honest analytical IRC:112 axial + seismic bending concrete utilization (NO hardcoded 0.72!)
            ag_pier = (math.pi * pier_dia * pier_dia / 4.0) if pier_sc == "pier_circ" else (pier_dia * max(3.0, deck_w * 0.7))
            n_cols = 2 if (pier_sc == "pier_circ" and deck_w >= 8.5) else 1
            pu_est_kn = 1.45 * (span_m * deck_w * (22.0 + 4.5 * cur_depth) + 1800.0) / n_cols
            mu_est_knm = pu_est_kn * (0.04 * zone_i) * max(3.0, h_pier_m * 0.65)
            fcd_s = 0.446 * fck_s
            n_rd_kn = 0.48 * fcd_s * ag_pier * 1000.0
            m_rd_knm = 0.14 * fcd_s * ag_pier * pier_dia * 1000.0
            pier_u = round(min(2.5, (pu_est_kn / max(100.0, n_rd_kn)) ** 1.2 + (mu_est_knm / max(100.0, m_rd_knm)) ** 1.2), 3)
            pier_dem = f"Est. Pu={pu_est_kn:.0f} kN, Mu={mu_est_knm:.0f} kNm (Z{zone_i})"
            pier_cap = f"{n_cols}×{pier_dia:.2f} m · M{fck_s} (NRd={n_rd_kn:.0f} kN)"

        pier_fos_c = resolve_component_extra_fos(check_extra_fos, "pier_stem", "conc")
        pier_dc_base = round(pier_u, 3)
        pier_u_eff = round(pier_dc_base * pier_fos_c, 3)
        pier_status = "FAIL" if pier_u_eff > 1.0 else ("EXCESS" if pier_u_eff < 0.45 and pier_dia > 1.5 else "OK")
        if pier_status == "FAIL":
            pd_fac = max(1.12, min(1.30, pier_u_eff ** 0.5)) if pier_fos_c <= 1.0 else max(1.12, min(1.75, pier_u_eff ** 0.60))
            rec_pdia = _round_step(min(3.50, pier_dia * pd_fac), 0.1)
        elif pier_status == "EXCESS":
            rec_pdia = _round_step(max(1.0, pier_dia - 0.2), 0.1)
        else:
            rec_pdia = pier_dia
        rec_fck_s = _next_grade(fck_s, 35) if pier_status == "FAIL" else fck_s
        rows.append({
            "row_id": f"{st}:concrete:pier",
            "category": "concrete",
            "component": pier_sc,
            "bridge_component": "pier_stem",
            "component_name": f"Pier Shaft / Column ({n_spans - 1} Pier{'s' if n_spans > 2 else ''})",
            "check_name": "Pier Concrete Section & Grade (IRC:112 Biaxial P-M)",
            "status": pier_status,
            "dc_base": pier_dc_base,
            "fos_applied": pier_fos_c,
            "dc": pier_u_eff,
            "demand_text": pier_dem or f"D/C = {pier_u_eff:.2f}",
            "capacity_text": pier_cap or f"Dia/Thk {pier_dia:.2f} m · M{fck_s}",
            "source_label": (midas_pier_ast["source_label"] if (st == "post_midas" and midas_pier_ast) else source_tag),
            "statement": (
                f"Pier concrete section fails (D/C = {pier_u_eff:.2f}). Increase pier dia/thickness {pier_dia:.2f} m → {rec_pdia:.2f} m "
                f"and/or grade M{fck_s} → M{rec_fck_s}, then click Apply."
                if pier_status == "FAIL" else
                f"Pier concrete section ({pier_dia:.2f} m, M{fck_s}) is SAFE (D/C = {pier_u_eff:.2f}). Edit freely if needed."
            ),
            "editable_fields": [
                {"key": "pierD", "label": "Pier Dia (m)", "unit": "m", "type": "number", "current_value": pier_dia, "recommended_value": rec_pdia, "min": 0.80, "max": 3.50, "step": 0.10},
                {"key": "fckS", "label": "Sub Grade", "unit": "MPa", "type": "select", "prefix": "M", "current_value": fck_s, "recommended_value": rec_fck_s, "options": STD_GRADES},
            ],
            "cascade_note": "Auto-updates 3D Pier Shaft Concrete, Pier Rebar Cage, Seismic Stiffness, Paired 2D Sheets & BOQ",
        })

    # =========================================================================
    # 4. ABUTMENT CONCRETE STEM & EARTH-PRESSURE STABILITY (NON-BOXB)
    # =========================================================================
    if bt != "boxb":
        cur_abt = _safe_float(P.get("abT") or P.get("_liveAbT"), 1.5 if bt == "psci" else 1.0)
        if cur_abt > 10.0:
            cur_abt = round(cur_abt / 1000.0, 2)
        cur_abh = max(3.5, _safe_float(P.get("_liveAbH") or P.get("abH") or P.get("H"), 7.2))
        if cur_abh > 40.0:
            cur_abh = round(cur_abh / 1000.0, 2)
        ab_u_s1, ab_dem_s1, ab_cap_s1 = _find_s1_util(("abutment", "sliding", "overturning", "stem"))
        ab_u_nx, ab_dem_nx, ab_lim_nx, _ = _find_midas_check(ids=("abut_strength", "abut_sliding", "abut_overturning"), keywords=("abutment stem", "sliding", "overturning")) if st == "post_midas" else (0.0, "", "", "")
        midas_ab_ast = resolve_component_midas_ast("abutment", active_run=active_run, explicit_map=midas_ast_map, bridge_comp="abutment", include_uploaded_store=(st == "post_midas"))
        if st == "post_midas" and (ab_u_nx > 0 or (midas_ab_ast and midas_ab_ast.get("concrete_util_peak", 0) > 0)):
            ab_u = max(ab_u_nx, float((midas_ab_ast or {}).get("concrete_util_peak") or 0.0))
            ab_dem = ab_dem_nx or f"MIDAS Abutment D/C = {ab_u:.2f}"
            ab_cap = ab_lim_nx or f"Stem t = {cur_abt:.2f} m · M{fck_s}"
        elif ab_u_s1 > 0:
            ab_u, ab_dem, ab_cap = ab_u_s1, ab_dem_s1, ab_cap_s1
        else:
            # Honest analytical IRC:6 / IRC:78 Rankine active earth pressure shear & concrete crushing check (IRC:112-2020 Cl. 10.3.2(2) uses 80*rho*fck)
            v_ep = 1.50 * (0.5 * 0.33 * 18.0 * cur_abh * cur_abh + 0.33 * 21.6 * cur_abh + 25.0)
            d_ab = max(0.45, cur_abt - 0.09)
            v_rdc_ab = (0.12 * min(2.0, 1.0 + math.sqrt(200.0 / (d_ab * 1000.0))) * ((80.0 * 0.004 * fck_s) ** (1.0 / 3.0))) * 1000.0 * d_ab
            ab_u = round(min(2.2, v_ep / max(80.0, v_rdc_ab)), 3)
            ab_dem = f"V_ep = {v_ep:.0f} kN/m (H={cur_abh:.1f} m)"
            ab_cap = f"VRd,c = {v_rdc_ab:.0f} kN/m (t={cur_abt:.2f} m, M{fck_s})"
        ab_fos_c = resolve_component_extra_fos(check_extra_fos, "abutment", "conc")
        ab_dc_base = round(ab_u, 3)
        ab_u_eff = round(ab_dc_base * ab_fos_c, 3)
        ab_status = "FAIL" if ab_u_eff > 1.0 else "OK"
        if ab_status == "FAIL":
            rec_abt = _round_step(cur_abt + 0.2, 0.1) if ab_fos_c <= 1.0 else _round_step(min(3.0, max(cur_abt + 0.2, cur_abt * ab_u_eff * 1.05)), 0.1)
        else:
            rec_abt = cur_abt
        rec_fck_ab = _next_grade(fck_s, 35) if ab_status == "FAIL" else fck_s
        rows.append({
            "row_id": f"{st}:concrete:abutment",
            "category": "concrete",
            "component": "abutment",
            "bridge_component": "abutment",
            "component_name": f"Abutment Stem & Cap (H={cur_abh:.1f} m, t={cur_abt:.2f} m)",
            "check_name": "IRC:6 / IRC:78 Earth Pressure Shear, Sliding & Overturning",
            "status": ab_status,
            "dc_base": ab_dc_base,
            "fos_applied": ab_fos_c,
            "dc": ab_u_eff,
            "demand_text": ab_dem,
            "capacity_text": ab_cap,
            "source_label": (midas_ab_ast["source_label"] if (st == "post_midas" and midas_ab_ast) else source_tag),
            "statement": (
                f"Abutment stem/stability check FAILS (D/C = {ab_u_eff:.2f}). Increase stem thickness {cur_abt:.2f} m → {rec_abt:.2f} m or grade M{fck_s} → M{rec_fck_ab}."
                if ab_status == "FAIL" else
                f"Abutment stem & stability check is SAFE (D/C = {ab_u_eff:.2f}, t={cur_abt:.2f} m, M{fck_s})."
            ),
            "editable_fields": [
                {"key": "abT", "label": "Abut Stem t (m)", "unit": "m", "type": "number", "current_value": round(cur_abt, 2), "recommended_value": round(rec_abt, 2), "min": 0.6, "max": 3.0, "step": 0.1},
                {"key": "fckS", "label": "Sub Grade", "unit": "MPa", "type": "select", "prefix": "M", "current_value": fck_s, "recommended_value": rec_fck_ab, "options": STD_GRADES},
            ],
            "cascade_note": "Auto-updates 3D Abutment Shaft/Cap, Abutment Rebar (AB-01), Paired 2D Sheets & BOQ",
        })

    # =========================================================================
    # 5. FOUNDATION BEARING / PILE / WELL & SCOUR GRIP CHECK (NON-BOXB)
    #    Multi-span bridges expose BOTH Pier Foundation (`:foundation`) AND
    #    Abutment Foundation (`:abut_foundation`); 1-span bridges expose Abutment
    #    Foundation (`:foundation`) with canonical `af*` editable keys!
    # =========================================================================
    if bt != "boxb":
        from app.component_shape_settings import resolve_live_foundation_dims

        soil_str = str(P.get("soil") or P.get("soilType") or "").strip()
        is_river = bool(P.get("river", False))
        scour_raw = _safe_float(P.get("scour") or P.get("scourD") or P.get("dsm"), -1.0)

        def _append_foundation_row(is_abut_fnd: bool, row_slot: str) -> None:
            fdims = resolve_live_foundation_dims(app_P=P, is_abut=is_abut_fnd)
            fkind = str(fdims.get("kind") or "pile").lower()
            fdn_comp = "well_caisson" if fkind == "well" else ("open_footing" if fkind in ("open", "raft") else "pile_cap")
            pfx = "af" if is_abut_fnd else "pf"
            sup_lbl = "Abutment Foundation" if is_abut_fnd else "Pier Foundation"
            raw_sel_f = str(P.get("foundAbut" if is_abut_fnd else "foundPier") or P.get("found") or fkind).strip()
            if raw_sel_f.lower() in ("", "auto"):
                raw_sel_f = fkind
            scour_eff = scour_raw if scour_raw >= 0.0 else (3.0 if (is_river and not is_abut_fnd) else (1.5 if is_river else 0.0))

            if is_abut_fnd:
                s1_kw = ("abutment foundation", "abutment bearing", "abutment pile", "abutment footing", "abutment well")
                s1_ex = ("pier",)
                nx_ids = ("abut_foundation", "bearing_uplift", "pier_foundation") if n_spans <= 1 else ("abut_foundation",)
                nx_kw = ("abutment", "bearing pressure", "pile safe load", "well caisson") if n_spans <= 1 else ("abutment pile", "abutment raft", "abutment bearing", "abutment well")
                nx_ex = () if n_spans <= 1 else ("pier",)
            else:
                s1_kw = ("pier foundation", "pier bearing", "pier pile", "pier footing", "pier well", "foundation", "bearing", "pile", "scour", "well", "uplift")
                s1_ex = ("abutment",)
                nx_ids = ("pier_foundation", "bearing_uplift")
                nx_kw = ("pier pile", "pier bearing", "pier foundation", "pier well", "pile safe load", "well caisson")
                nx_ex = ("abutment",)

            fdn_u_s1, fdn_dem_s1, fdn_cap_s1 = _find_s1_util(s1_kw, exclude=s1_ex)
            if fdn_u_s1 <= 0.0 and n_spans <= 1:
                fdn_u_s1, fdn_dem_s1, fdn_cap_s1 = _find_s1_util(("foundation", "bearing", "footing", "pile", "scour", "well", "uplift"))
            fdn_u_nx, fdn_dem_nx, fdn_lim_nx, _ = (
                _find_midas_check(ids=nx_ids, keywords=nx_kw, exclude=nx_ex) if st == "post_midas" else (0.0, "", "", "")
            )
            midas_fdn_ast = resolve_component_midas_ast(
                fdn_comp,
                active_run=active_run,
                explicit_map=midas_ast_map,
                bridge_comp=row_slot,
                include_uploaded_store=(st == "post_midas"),
            )

            # Analytical SLS support load (distinct for Pier vs Abutment)
            p_sup_sls = (
                (0.55 * span_m * deck_w * (22.0 + 4.5 * cur_depth) + 1200.0)
                if is_abut_fnd
                else (1.00 * span_m * deck_w * (22.0 + 4.5 * cur_depth) + 1800.0)
            )
            h_sup_m = max(3.5, _safe_float(P.get("_liveAbH") or P.get("abH") or P.get("H"), 7.2) if is_abut_fnd else h_pier_m)

            if st == "post_midas" and (fdn_u_nx > 0 or (midas_fdn_ast and midas_fdn_ast.get("concrete_util_peak", 0) > 0)):
                fdn_u = max(fdn_u_nx, float((midas_fdn_ast or {}).get("concrete_util_peak") or 0.0))
                fdn_dem = fdn_dem_nx or f"MIDAS {sup_lbl} D/C = {fdn_u:.2f}"
                fdn_cap = fdn_lim_nx or "IRC:78 Safe Bearing / Pile Capacity"
            elif fdn_u_s1 > 0:
                fdn_u, fdn_dem, fdn_cap = fdn_u_s1, fdn_dem_s1, fdn_cap_s1
            else:
                if fdn_comp == "open_footing":
                    b_f = max(
                        3.6,
                        (float(fdims["cap_w_long_mm"]) / 1000.0) if float(fdims["cap_w_long_mm"]) > 0 else (
                            _safe_float(P.get(f"{pfx}B"), 0.55 * max(5.0, h_sup_m) + 2.5)
                        ),
                    )
                    l_f = max(
                        deck_w,
                        (float(fdims["cap_l_trans_mm"]) / 1000.0) if float(fdims["cap_l_trans_mm"]) > 0 else (
                            _safe_float(P.get(f"{pfx}L"), deck_w + 1.5)
                        ),
                    )
                    # Include eccentric earth-pressure / seismic moment amplification
                    m_ot_sls = (0.5 * 0.33 * 18.0 * (h_sup_m ** 3) / 3.0 * l_f) if is_abut_fnd else (p_sup_sls * 0.04 * zone_i * h_sup_m * 0.65)
                    q_avg = p_sup_sls / max(10.0, b_f * l_f)
                    dq_ecc = 6.0 * m_ot_sls / max(10.0, l_f * b_f * b_f)
                    q_app = round(q_avg + dq_ecc, 1)
                    fdn_u = round(min(2.5, q_app / max(80.0, sbc_kpa)), 3)
                    fdn_dem = f"q_max ≈ {q_app:.0f} kPa ({b_f:.1f}×{l_f:.1f} m)"
                    fdn_cap = f"≤ SBC {sbc_kpa:.0f} kPa (IRC:78)"
                elif fdn_comp == "well_caisson":
                    w_d = max(
                        4.0,
                        (float(fdims["well_outer_d_mm"]) / 1000.0) if float(fdims["well_outer_d_mm"]) > 0 else _safe_float(P.get(f"{pfx}D"), 6.5),
                    )
                    n_w = max(1, int(fdims.get("n_wells") or 1))
                    q_well = round((p_sup_sls * 1.25 / n_w) / max(12.0, math.pi * w_d * w_d / 4.0), 1)
                    fdn_u = round(min(2.5, q_well / max(120.0, 1.4 * sbc_kpa)), 3)
                    fdn_dem = f"q_base ≈ {q_well:.0f} kPa ({n_w}×Ø{w_d:.1f} m)"
                    fdn_cap = f"≤ {1.4 * sbc_kpa:.0f} kPa (IRC:78 Cl. 708)"
                else:
                    cur_piled_est = round(float(fdims["pile_dia_mm"]) / 1000.0, 2) if float(fdims["pile_dia_mm"]) > 0 else _safe_float(P.get(f"{pfx}D") or P.get("pileD"), 1.0 if is_abut_fnd else 1.2)
                    cur_pilen_est = max(2, int(fdims.get("n_total") or _safe_float(P.get(f"{pfx}N") or P.get("nPiles"), 6 if is_abut_fnd else 4)))
                    cur_pilen_len = (float(fdims["pile_len_mm"]) / 1000.0) if float(fdims["pile_len_mm"]) > 0 else _safe_float(P.get(f"{pfx}Len"), max(12.0 if is_abut_fnd else 15.0, scour_eff + 9.0))
                    q_pile_safe = _calc_irc78_pile_safe_kn(cur_piled_est, cur_pilen_len, soil_str=soil_str, sbc_kpa=sbc_kpa, scour_m=scour_eff, fck_s=fck_s)
                    # Include corner-pile moment amplification (1.18x-1.28x concentric axial)
                    ecc_fac = 1.22 if is_abut_fnd else (1.15 + 0.04 * max(0, zone_i - 2))
                    p_per_pile = round(p_sup_sls * ecc_fac / cur_pilen_est, 0)
                    fdn_u = round(min(2.5, p_per_pile / max(200.0, q_pile_safe)), 3)
                    fdn_dem = f"{p_per_pile:.0f} kN/pile ({cur_pilen_est}×Ø{cur_piled_est:.2f}m, L={cur_pilen_len:.0f}m)"
                    fdn_cap = f"≤ Q_safe {q_pile_safe:.0f} kN/pile (IS:2911 / IRC:78)"

            fdn_fos_c = resolve_component_extra_fos(check_extra_fos, row_slot, "conc")
            fdn_dc_base = round(fdn_u, 3)
            fdn_u_eff = round(fdn_dc_base * fdn_fos_c, 3)
            fdn_status = "FAIL" if fdn_u_eff > 1.0 else "OK"

            if fdn_comp == "open_footing":
                cur_df = _safe_float(P.get(f"{pfx}Df"), 3.0)
                rec_df = (
                    (_round_step(cur_df + 1.0, 0.5) if fdn_fos_c <= 1.0 else _round_step(min(15.0, cur_df + max(1.0, (fdn_u_eff - 1.0) * 3.0)), 0.5))
                    if fdn_status == "FAIL" else cur_df
                )
                cur_ft = (float(fdims["cap_h_mm"]) / 1000.0) if float(fdims["cap_h_mm"]) > 0 else _safe_float(P.get(f"{pfx}T") or (P.get("_liveFndD") if not is_abut_fnd else None), 1.2)
                rec_ft = (
                    (_round_step(cur_ft + 0.25, 0.1) if fdn_fos_c <= 1.0 else _round_step(min(3.0, max(cur_ft + 0.25, cur_ft * fdn_u_eff)), 0.1))
                    if fdn_status == "FAIL" else cur_ft
                )
                fdn_fields = [
                    {"key": f"{pfx}Df", "label": "Founding Depth (m)", "unit": "m", "type": "number", "current_value": cur_df, "recommended_value": rec_df, "min": 1.5, "max": 15.0, "step": 0.25},
                    {"key": f"{pfx}T", "label": "Footing Thk (m)", "unit": "m", "type": "number", "current_value": round(cur_ft, 2), "recommended_value": round(rec_ft, 2), "min": 0.6, "max": 3.0, "step": 0.1},
                ]
            elif fdn_comp == "well_caisson":
                cur_wd = (float(fdims["well_outer_d_mm"]) / 1000.0) if float(fdims["well_outer_d_mm"]) > 0 else _safe_float(P.get(f"{pfx}D"), 6.5)
                rec_wd = (
                    (_round_step(cur_wd + 0.5, 0.5) if fdn_fos_c <= 1.0 else _round_step(min(12.0, max(cur_wd + 0.5, cur_wd * (fdn_u_eff ** 0.5))), 0.5))
                    if fdn_status == "FAIL" else cur_wd
                )
                cur_wdf = (float(fdims["well_len_mm"]) / 1000.0) if float(fdims["well_len_mm"]) > 0 else _safe_float(P.get(f"{pfx}Df"), 12.0)
                rec_wdf = (
                    (_round_step(cur_wdf + 1.5, 0.5) if fdn_fos_c <= 1.0 else _round_step(min(35.0, cur_wdf + max(1.5, (fdn_u_eff - 1.0) * 5.0)), 0.5))
                    if fdn_status == "FAIL" else cur_wdf
                )
                fdn_fields = [
                    {"key": f"{pfx}D", "label": "Well Dia (m)", "unit": "m", "type": "number", "current_value": round(cur_wd, 2), "recommended_value": round(rec_wd, 2), "min": 4.0, "max": 12.0, "step": 0.5},
                    {"key": f"{pfx}Df", "label": "Sinking Depth (m)", "unit": "m", "type": "number", "current_value": round(cur_wdf, 2), "recommended_value": round(rec_wdf, 2), "min": 6.0, "max": 35.0, "step": 0.5},
                ]
            else:
                cur_piled = round(float(fdims["pile_dia_mm"]) / 1000.0, 2) if float(fdims["pile_dia_mm"]) > 0 else _safe_float(P.get(f"{pfx}D") or P.get("pileD"), 1.2)
                rec_piled = _round_step(min(2.5, cur_piled + 0.2), 0.1) if fdn_status == "FAIL" else cur_piled
                cur_pilen = max(2, int(fdims.get("n_total") or _safe_float(P.get(f"{pfx}N") or P.get("nPiles"), 6 if is_abut_fnd else 4)))
                rec_pilen = (
                    (cur_pilen + 2 if fdn_fos_c <= 1.0 else min(24, max(cur_pilen + 2, int(math.ceil(cur_pilen * fdn_u_eff)))))
                    if fdn_status == "FAIL" else cur_pilen
                )
                cur_plen = (float(fdims["pile_len_mm"]) / 1000.0) if float(fdims["pile_len_mm"]) > 0 else _safe_float(P.get(f"{pfx}Len"), max(12.0 if is_abut_fnd else 15.0, scour_eff + 9.0))
                rec_plen = (
                    (_round_step(cur_plen + 2.0, 1.0) if fdn_fos_c <= 1.0 else _round_step(min(45.0, max(cur_plen + 2.0, cur_plen * fdn_u_eff)), 1.0))
                    if fdn_status == "FAIL" else cur_plen
                )
                fdn_fields = [
                    {"key": f"{pfx}D", "label": "Pile Dia (m)", "unit": "m", "type": "number", "current_value": round(cur_piled, 2), "recommended_value": round(rec_piled, 2), "min": 0.6, "max": 2.5, "step": 0.1},
                    {"key": f"{pfx}N", "label": "Piles / Support", "unit": "Nos", "type": "number", "current_value": cur_pilen, "recommended_value": rec_pilen, "min": 2, "max": 24, "step": 1},
                    {"key": f"{pfx}Len", "label": "Pile Length (m)", "unit": "m", "type": "number", "current_value": round(cur_plen, 1), "recommended_value": round(rec_plen, 1), "min": 6.0, "max": 45.0, "step": 1.0},
                ]

            rows.append({
                "row_id": f"{st}:concrete:{row_slot}",
                "category": "concrete",
                "component": fdn_comp,
                "bridge_component": row_slot,
                "component_name": f"{sup_lbl} ({raw_sel_f.upper()} · IRC:78)",
                "check_name": f"{sup_lbl} Bearing Pressure / Pile Load & Scour Grip",
                "status": fdn_status,
                "dc_base": fdn_dc_base,
                "fos_applied": fdn_fos_c,
                "dc": fdn_u_eff,
                "demand_text": fdn_dem,
                "capacity_text": fdn_cap,
                "source_label": (midas_fdn_ast["source_label"] if (st == "post_midas" and midas_fdn_ast) else source_tag),
                "statement": (
                    f"{sup_lbl} check FAILS (D/C = {fdn_u_eff:.2f}). Pre-filled safe increase ready below — edit if desired and click Apply."
                    if fdn_status == "FAIL" else
                    f"{sup_lbl} bearing/capacity check is SAFE (D/C = {fdn_u_eff:.2f}). Edit dimensions anytime."
                ),
                "editable_fields": fdn_fields,
                "cascade_note": "Auto-updates 3D Foundation & Pile/Footing Rebar (OF-01/PL-01), Scour Levels, Paired 2D Sheets, BBS & BOQ",
            })

        if n_spans > 1:
            _append_foundation_row(is_abut_fnd=False, row_slot="foundation")
            _append_foundation_row(is_abut_fnd=True, row_slot="abut_foundation")
        else:
            _append_foundation_row(is_abut_fnd=True, row_slot="foundation")

    n_fail = sum(1 for r in rows if r["status"] == "FAIL")
    n_excess = sum(1 for r in rows if r["status"] == "EXCESS")
    n_ok = sum(1 for r in rows if r["status"] == "OK")
    st_rows = [r for r in rows if r.get("category") == "structural_steel"]
    st_fail = sum(1 for r in st_rows if r["status"] == "FAIL")

    return {
        "stage": st,
        "source_label": source_tag,
        "has_live_midas_run": has_midas,
        "is_steel_superstructure": is_steel_super,
        "summary": {
            "total_checks": len(rows),
            "fail_count": n_fail,
            "excess_count": n_excess,
            "ok_count": n_ok,
            "structural_steel_count": len(st_rows),
            "structural_steel_fail_count": st_fail,
        },
        "rows": rows,
    }
