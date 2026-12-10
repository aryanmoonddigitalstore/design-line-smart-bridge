# -*- coding: utf-8 -*-
"""Extensible Bridge Drafting & Detailing Rules Engine (`drafting_rules_engine.py`).

Because slicing 3D concrete/rebar geometry alone is NOT sufficient for a professional
consultant-grade 2D engineering drawing, this engine maintains & queries Indian Bridge
drafting standards (IRC:5, IRC:6, IRC:22, IRC:24, IRC:78, IRC:83, IRC:89, IRC:112,
IRC:SP:114, IS:2502, SP:34, MoRTH 5th Rev) AND allows users/agents to acquire and
persist new drafting rules and future bridge types on demand!

CLI Usage:
  python drafting_rules_engine.py list
  python drafting_rules_engine.py rules-for psc_igirder gad
  python drafting_rules_engine.py general-notes <bridge_3d_handover.json> --drawing-type gad
  python drafting_rules_engine.py add-rule --category gad --id GAD-USER-01 --code "IRC:5" --title "..." --rule "..."
  python drafting_rules_engine.py add-bridge-type --id balanced_cantilever --name "Balanced Cantilever PSC Box" --min-span 60 --max-span 220 --prestressed
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
RULES_PATH = SKILL_DIR / "rules" / "DRAFTING_RULES_INDEX.json"

from validate_handover import canonical_bridge_family  # noqa: E402


def load_rules_index() -> dict[str, Any]:
    if RULES_PATH.is_file():
        return json.loads(RULES_PATH.read_text(encoding="utf-8"))
    return {
        "schema_version": "1.0",
        "clear_covers_mm": {"moderate": {"superstructure": 40, "deck": 40, "substructure": 50, "foundation": 75, "piles": 75}},
        "development_length_factors_ld_over_dia": {"M35": {"Fe500D": 47}, "M40": {"Fe500D": 43}, "M50": {"Fe500D": 38}},
        "gad_drafting_rules": [],
        "rebar_drafting_rules": [],
        "bridge_type_rules": {},
    }


def save_rules_index(data: dict[str, Any]) -> None:
    RULES_PATH.parent.mkdir(parents=True, exist_ok=True)
    RULES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def get_covers_for_exposure(exposure: str) -> dict[str, int]:
    idx = load_rules_index()
    covers = idx.get("clear_covers_mm") or {}
    key = (exposure or "moderate").strip().lower().replace(" ", "_")
    return dict(covers.get(key) or covers.get("moderate") or {"superstructure": 40, "deck": 40, "substructure": 50, "foundation": 75, "piles": 75})


def get_ld_factor(fck_mpa: float, rebar_grade: str = "Fe500D") -> int:
    idx = load_rules_index()
    tbl = idx.get("development_length_factors_ld_over_dia") or {}
    g_round = int(round(max(25.0, min(60.0, float(fck_mpa or 35.0))) / 5.0) * 5)
    grade_key = f"M{g_round}"
    row = tbl.get(grade_key) or tbl.get("M35") or {"Fe500D": 47, "Fe550D": 52, "Fe415": 39}
    r_clean = "Fe550D" if "550" in str(rebar_grade) else ("Fe415" if "415" in str(rebar_grade) else "Fe500D")
    return int(row.get(r_clean, 47))


def get_rules_for(bridge_type: str, drawing_type: str = "gad") -> dict[str, Any]:
    idx = load_rules_index()
    fam = canonical_bridge_family(bridge_type, bridge_type)
    dt = (drawing_type or "gad").strip().lower()
    bt_cfg = (idx.get("bridge_type_rules") or {}).get(fam) or {
        "display_name": fam.replace("_", " ").title(),
        "governing_codes": ["IRC:5", "IRC:6-2017", "IRC:112-2020", "IRC:78-2014", "IS:2502"],
        "is_prestressed": "psc" in fam or "cable" in fam or "extra" in fam,
        "has_bearings": fam != "rcc_box_culvert",
        "key_notes": [],
    }
    is_gad = dt == "gad"
    active_rules = [
        r for r in (idx.get("gad_drafting_rules" if is_gad else "rebar_drafting_rules") or [])
        if r.get("enabled", True)
    ]
    return {
        "bridge_family": fam,
        "drawing_type": dt,
        "bridge_profile": bt_cfg,
        "drafting_rules": active_rules,
    }


def build_engineering_general_notes(ho: dict[str, Any], drawing_type: str = "gad", unit_note: str = "") -> list[str]:
    """Generate IRC/IS/MoRTH-accurate, bridge-type & exposure-aware General Notes for any 2D sheet."""
    fam = canonical_bridge_family(str(ho.get("bridge_family") or ""), str(ho.get("bridge_type_code") or ""))
    info = get_rules_for(fam, drawing_type)
    bt = info["bridge_profile"]
    gm = ho.get("geometry_3d") or ho.get("geometry") or {}
    ms = ho.get("materials_and_soil") or {}
    hy = gm.get("levels_and_hydraulics") or ho.get("hydraulics_and_levels") or {}
    soil = ms.get("soil") or {}
    seis = ms.get("seismic") or {}
    cs = ho.get("component_shapes") or gm.get("component_shapes") or {}

    exposure = str(ms.get("exposure_class") or "Moderate").strip()
    covers = get_covers_for_exposure(exposure)
    fck_g = int(round(float(ms.get("fck_girder_mpa") or 35)))
    fck_d = int(round(float(ms.get("fck_deck_mpa") or fck_g)))
    fck_s = int(round(float(ms.get("fck_sub_mpa") or 35)))
    rebar = str(ms.get("rebar_grade") or "Fe500D").strip()
    ld_sup = get_ld_factor(fck_g, rebar)
    ld_sub = get_ld_factor(fck_s, rebar)
    zone = str(seis.get("zone") or "Zone IV").upper()
    sbc = float(soil.get("sbc_net_kpa") or 320.0)
    codes_str = ", ".join(bt.get("governing_codes") or ["IRC:5", "IRC:6", "IRC:112", "IRC:78"])

    notes: list[str] = [
        unit_note.strip() or "1. ALL DIMENSIONS ARE IN MILLIMETERS & LEVELS ARE IN METERS UNLESS NOTED OTHERWISE.",
        f"2. DESIGN CODES: {codes_str} | LIVE LOAD: IRC CLASS A / 70R (IRC:6-2017) | SEISMIC: {zone}.",
        f"3. CONCRETE GRADES: SUPERSTRUCTURE M{fck_g}/M{fck_d}, SUBSTRUCTURE & FDN M{fck_s}, LEVELLING PCC M15.",
        f"4. REINFORCEMENT: HYSD {rebar} (IS:1786). LAP/DEV LENGTH Ld={ld_sup}d (M{fck_g}) / {ld_sub}d (M{fck_s}); STAGGER LAPS <=50%.",
        f"5. CLEAR COVER ({exposure.upper()} EXPOSURE, IRC:112 TABLE 14.2): SUPER={covers['superstructure']}mm, DECK={covers['deck']}mm, SUB={covers['substructure']}mm, FDN={covers['foundation']}mm.",
    ]

    frl = hy.get("frl_m")
    hfl = hy.get("hfl_m")
    gl = hy.get("gl_m")
    fdn = hy.get("founding_rl_m")
    lvl_parts = []
    if frl is not None:
        lvl_parts.append(f"FRL={float(frl):.3f}m")
    if hfl is not None:
        lvl_parts.append(f"HFL={float(hfl):.3f}m")
    if gl is not None:
        lvl_parts.append(f"GL/BED={float(gl):.3f}m")
    if fdn is not None:
        lvl_parts.append(f"FDN RL={float(fdn):.3f}m")
    if lvl_parts:
        notes.append(f"6. KEY LEVELS: {' | '.join(lvl_parts)} | NET SBC = {sbc:.0f} kPa ({sbc / 10.0:.1f} t/m2).")

    if drawing_type.strip().lower() == "gad":
        f_prof = cs.get("footing_profile") or (cs.get("footing") or {}).get("profile")
        w_type = cs.get("wing_wall_type") or (cs.get("wing_wall") or {}).get("type")
        p_prof = cs.get("pier_cap_profile") or (cs.get("pier_cap") or {}).get("profile")
        if f_prof or w_type or p_prof:
            w_slope = cs.get("wing_slope_ratio")
            w_txt = str(w_type or "return_parallel").replace("_", " ").upper()
            if w_slope and "SPLAY" in w_txt:
                w_txt = f"{w_txt} (1:{w_slope:g})"
            notes.append(
                f"7. 3D COMPONENT SHAPES: FOOTING={str(f_prof or 'sloped').replace('_', ' ').upper()}, "
                f"PIER CAP={str(p_prof or 'curved_cantilever').replace('_', ' ').upper()}, "
                f"WING WALL={w_txt} (PROJECTED 1:1 FROM 3D CONCRETE DXF)."
            )
        notes.append("8. PROVIDE 600mm GRADED FILTER MEDIA & 100mm DIA PVC WEEP HOLES @ 1000mm C/C STAGGERED BEHIND ABUTMENTS.")
    else:
        notes.append("7. SEISMIC DETAILING: ALL CLOSED LINKS/STIRRUPS SHALL HAVE 135-DEG HOOKS WITH 10d (MIN 75mm) EXTENSION (IRC:SP:114).")

    for extra in (bt.get("key_notes") or [])[:2]:
        notes.append(f"{len(notes) + 1}. {extra}")

    return notes


def add_drafting_rule(category: str, rule_id: str, code_ref: str, title: str, rule_text: str) -> dict[str, Any]:
    idx = load_rules_index()
    key = "gad_drafting_rules" if category.strip().lower() == "gad" else "rebar_drafting_rules"
    arr = idx.setdefault(key, [])
    rec = {"id": rule_id.strip().upper(), "code_ref": code_ref.strip(), "title": title.strip(), "rule": rule_text.strip(), "enabled": True}
    arr = [r for r in arr if str(r.get("id")).upper() != rec["id"]]
    arr.append(rec)
    idx[key] = arr
    save_rules_index(idx)
    return rec


def add_bridge_type_rule(
    bridge_id: str,
    display_name: str,
    min_span_m: float,
    max_span_m: float,
    *,
    is_prestressed: bool = False,
    has_bearings: bool = True,
    governing_codes: list[str] | None = None,
    key_notes: list[str] | None = None,
) -> dict[str, Any]:
    idx = load_rules_index()
    bt_map = idx.setdefault("bridge_type_rules", {})
    slug = bridge_id.strip().lower().replace(" ", "_").replace("-", "_")
    rec = {
        "display_name": display_name.strip(),
        "governing_codes": governing_codes or ["IRC:5", "IRC:6-2017", "IRC:112-2020", "IRC:78-2014", "IS:2502"],
        "typical_span_m": [float(min_span_m), float(max_span_m)],
        "is_prestressed": bool(is_prestressed),
        "has_bearings": bool(has_bearings),
        "default_views_gad": ["elevation", "half_plan", "cross_section"],
        "key_notes": key_notes or [],
    }
    bt_map[slug] = rec
    save_rules_index(idx)
    return {slug: rec}


def main() -> int:
    ap = argparse.ArgumentParser(description="Extensible Indian Bridge Drafting & Detailing Rules Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List all registered bridge types & drafting rules")

    p_rf = sub.add_parser("rules-for", help="Query active drafting rules for a bridge type & drawing type")
    p_rf.add_argument("bridge_type")
    p_rf.add_argument("drawing_type", nargs="?", default="gad")

    p_gn = sub.add_parser("general-notes", help="Build IRC General Notes from a bridge_3d_handover.json")
    p_gn.add_argument("handover_json")
    p_gn.add_argument("--drawing-type", default="gad")

    p_ar = sub.add_parser("add-rule", help="Permanently save a new GAD or Rebar drafting rule")
    p_ar.add_argument("--category", choices=["gad", "rebar"], required=True)
    p_ar.add_argument("--id", required=True)
    p_ar.add_argument("--code", required=True)
    p_ar.add_argument("--title", required=True)
    p_ar.add_argument("--rule", required=True)

    p_ab = sub.add_parser("add-bridge-type", help="Register a new future bridge type with IRC rules")
    p_ab.add_argument("--id", required=True)
    p_ab.add_argument("--name", required=True)
    p_ab.add_argument("--min-span", type=float, default=10.0)
    p_ab.add_argument("--max-span", type=float, default=120.0)
    p_ab.add_argument("--prestressed", action="store_true")
    p_ab.add_argument("--no-bearings", action="store_true")
    p_ab.add_argument("--codes", default="IRC:5,IRC:6-2017,IRC:112-2020,IRC:78-2014,IS:2502")
    p_ab.add_argument("--note", action="append", default=[])

    args = ap.parse_args()
    if args.cmd == "list":
        idx = load_rules_index()
        print(json.dumps({
            "bridge_types": sorted((idx.get("bridge_type_rules") or {}).keys()),
            "gad_rules_count": len(idx.get("gad_drafting_rules") or []),
            "rebar_rules_count": len(idx.get("rebar_drafting_rules") or []),
            "rules_file": str(RULES_PATH),
        }, indent=2))
    elif args.cmd == "rules-for":
        print(json.dumps(get_rules_for(args.bridge_type, args.drawing_type), indent=2))
    elif args.cmd == "general-notes":
        ho = json.loads(Path(args.handover_json).read_text(encoding="utf-8"))
        print(json.dumps(build_engineering_general_notes(ho, args.drawing_type), indent=2))
    elif args.cmd == "add-rule":
        rec = add_drafting_rule(args.category, args.id, args.code, args.title, args.rule)
        print(json.dumps({"ok": True, "saved_rule": rec}, indent=2))
    elif args.cmd == "add-bridge-type":
        rec = add_bridge_type_rule(
            args.id,
            args.name,
            args.min_span,
            args.max_span,
            is_prestressed=args.prestressed,
            has_bearings=not args.no_bearings,
            governing_codes=[c.strip() for c in args.codes.split(",") if c.strip()],
            key_notes=args.note,
        )
        print(json.dumps({"ok": True, "saved_bridge_type": rec}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
