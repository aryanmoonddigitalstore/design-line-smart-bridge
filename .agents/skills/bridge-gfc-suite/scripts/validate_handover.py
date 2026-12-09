# -*- coding: utf-8 -*-
"""Gate 0 Validator for Bridge_Handover_Pack (bridge_3d_handover.json + 3D DXF + MIDAS raw).

Supports ALL 12 Indian Highway Bridge Families + future custom bridge types cleanly:
  - Concrete / RCC: rcc_box_culvert, rcc_solid_slab, rcc_tbeam
  - Prestressed Concrete: psc_igirder, psc_box_girder, extradosed, cable_stayed
  - Steel & Composite: steel_plate_girder, steel_box_girder, steel_truss, bowstring_arch, suspension
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_TOP = (
    "schema_version",
    "bridge_family",
    "project_meta",
    "geometry_3d",
    "materials_and_soil",
    "pt_tendons",
    "midas_analysis",
    "estimate_inputs",
)

BRIDGE_FAMILY_ALIASES: dict[str, str] = {
    "psci": "psc_igirder",
    "psc_igirder": "psc_igirder",
    "psc_i_girder": "psc_igirder",
    "tbeam": "rcc_tbeam",
    "rcc_tbeam": "rcc_tbeam",
    "slab": "rcc_solid_slab",
    "rcc_solid_slab": "rcc_solid_slab",
    "solid_slab": "rcc_solid_slab",
    "box": "psc_box_girder",
    "psc_box": "psc_box_girder",
    "psc_box_girder": "psc_box_girder",
    "boxb": "rcc_box_culvert",
    "box_culvert": "rcc_box_culvert",
    "rcc_box_culvert": "rcc_box_culvert",
    "splate": "steel_plate_girder",
    "steel_plate": "steel_plate_girder",
    "steel_plate_girder": "steel_plate_girder",
    "sbox": "steel_box_girder",
    "steel_box": "steel_box_girder",
    "steel_box_girder": "steel_box_girder",
    "truss": "steel_truss",
    "steel_truss": "steel_truss",
    "arch": "bowstring_arch",
    "bowstring_arch": "bowstring_arch",
    "extra": "extradosed",
    "extradosed": "extradosed",
    "cs": "cable_stayed",
    "cable_stayed": "cable_stayed",
    "susp": "suspension",
    "suspension": "suspension",
}

# (min_span_m, max_span_m, min_fck_mpa, requires_pt, requires_multi_girder, requires_bearings)
FAMILY_LIMITS: dict[str, tuple[float, float, float, bool, bool, bool]] = {
    "rcc_box_culvert":    (1.5,   15.0, 25.0, False, False, False),
    "rcc_solid_slab":     (3.0,   24.0, 25.0, False, False, True),
    "rcc_tbeam":          (8.0,   35.0, 25.0, False, True,  True),
    "psc_igirder":        (15.0,  65.0, 35.0, True,  True,  True),
    "psc_box_girder":     (22.0, 160.0, 40.0, True,  False, True),
    "steel_plate_girder": (12.0,  65.0, 25.0, False, True,  True),
    "steel_box_girder":   (18.0, 130.0, 30.0, False, False, True),
    "steel_truss":        (20.0, 180.0, 25.0, False, False, True),
    "bowstring_arch":     (25.0, 260.0, 30.0, False, False, True),
    "extradosed":         (50.0, 320.0, 40.0, True,  False, True),
    "cable_stayed":       (80.0, 700.0, 40.0, True,  False, True),
    "suspension":        (120.0, 2200.0, 30.0, False, False, True),
}


def canonical_bridge_family(raw_family: str, bridge_type_code: str = "") -> str:
    raw_c = (bridge_type_code or "").strip().lower()
    raw_f = (raw_family or "").strip().lower()
    if raw_c in BRIDGE_FAMILY_ALIASES:
        return BRIDGE_FAMILY_ALIASES[raw_c]
    if raw_f in BRIDGE_FAMILY_ALIASES:
        return BRIDGE_FAMILY_ALIASES[raw_f]
    return raw_f or raw_c or "psc_igirder"


def validate_handover_dict(data: dict[str, Any], base_dir: Path | None = None) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(data, dict):
        return {"ok": False, "errors": ["Root JSON is not an object"], "warnings": []}

    for k in REQUIRED_TOP:
        if k not in data or data[k] is None:
            errors.append(f"Missing required top-level key: '{k}'")

    if str(data.get("schema_version") or "") not in ("1.0", "1.1", "1.2"):
        errors.append(f"Unsupported schema_version: {data.get('schema_version')!r} (expected '1.0', '1.1', or '1.2')")

    has_demand = isinstance(data.get("component_registry_mm"), dict) and isinstance(data.get("segment_steel_demand"), dict)
    if not has_demand and ("rebar_3d" not in data or data.get("rebar_3d") is None):
        errors.append("Missing 'rebar_3d' (required unless v1.2 'component_registry_mm' + 'segment_steel_demand' are supplied)")
    if has_demand:
        reg_mm = data.get("component_registry_mm") or {}
        present_keys = [k for k, v in reg_mm.items() if isinstance(v, dict) and v.get("present")]
        if not present_keys:
            errors.append("component_registry_mm defines zero present components")
        dem_map = data.get("segment_steel_demand") or {}
        for pk in present_keys:
            if pk == "deck_slab":
                continue
            if pk not in dem_map or not ((dem_map.get(pk) or {}).get("segments")):
                warnings.append(f"segment_steel_demand missing segments[] for present component '{pk}'")

    raw_fam = str(data.get("bridge_family") or "").lower().strip()
    raw_code = str(data.get("bridge_type_code") or "").lower().strip()
    fam = canonical_bridge_family(raw_fam, raw_code)
    is_known_fam = fam in FAMILY_LIMITS
    if not is_known_fam:
        warnings.append(f"Custom/future bridge_family={fam!r}; using dynamic 3D-BIM sliced drawing pipeline.")
    min_sp, max_sp, min_fck, req_pt, req_multi_g, req_brgs = FAMILY_LIMITS.get(
        fam, (1.5, 2500.0, 25.0, False, False, False)
    )

    pm = data.get("project_meta") or {}
    for f in ("project_title", "client_name", "consultant_name", "drawing_prefix"):
        if not str(pm.get(f) or "").strip():
            errors.append(f"project_meta.{f} is empty")

    g = data.get("geometry_3d") or {}
    span_exp = float(g.get("span_exp_m") or 0)
    if not (min_sp <= span_exp <= max_sp):
        errors.append(f"geometry_3d.span_exp_m={span_exp} out of valid range ({min_sp:g}..{max_sp:g} m) for '{fam}'")
    if float(g.get("deck_width_m") or 0) < 3.5:
        errors.append("geometry_3d.deck_width_m < 3.5 m")
    if req_multi_g and int(g.get("n_girders") or 0) < 2:
        errors.append(f"geometry_3d.n_girders < 2 for multi-girder family '{fam}'")

    ms = data.get("materials_and_soil") or {}
    fck_g = float(ms.get("fck_girder_mpa") or 0)
    if fck_g < min_fck:
        errors.append(f"materials_and_soil.fck_girder_mpa={fck_g} < {min_fck:g} MPa (IRC minimum for '{fam}')")
    if not (ms.get("soil") or {}).get("sbc_net_kpa"):
        warnings.append("materials_and_soil.soil.sbc_net_kpa not set; default will be used")

    pt = data.get("pt_tendons") or {}
    if req_pt and (int(pt.get("n_cables") or 0) < 1 or not (pt.get("cables") or [])):
        errors.append(f"pt_tendons must define n_cables >= 1 and non-empty cables[] list for prestressed family '{fam}'")

    ma = data.get("midas_analysis") or {}
    midas_live = bool(ma.get("midas_live_verified", ma.get("verified", False)))
    if not midas_live:
        warnings.append("MIDAS Civil NX live FEA run not attached (Stage-1/Analytical handover mode — valid for GAD & preliminary GFC).")

    brgs = ((ma.get("bearing_schedule") or {}).get("bearings")) or []
    if req_brgs and not brgs:
        errors.append("midas_analysis.bearing_schedule.bearings is empty (required for bearing layout & Vol 3 report)")
    sup_env = ma.get("superstructure_envelopes") or {}
    if not sup_env.get("max_uls_My_kNm"):
        if midas_live:
            errors.append("midas_analysis.superstructure_envelopes.max_uls_My_kNm missing")
        else:
            warnings.append("midas_analysis.superstructure_envelopes.max_uls_My_kNm not populated yet (Stage-1 mode).")
    if not (sup_env.get("outer_girder_stations") and sup_env.get("inner_girder_stations")):
        warnings.append("Outer/Inner girder station arrays missing; report will derive distribution split from envelope")

    est = data.get("estimate_inputs") or {}
    if not (est.get("concrete_volumes_cum") and est.get("steel_quantities_mt")):
        errors.append("estimate_inputs.concrete_volumes_cum and steel_quantities_mt are required")

    # Surface any component-shape combination warnings saved by the app
    for sw in (data.get("shape_combination_warnings") or []):
        msg_w = sw.get("message") if isinstance(sw, dict) else str(sw)
        if msg_w:
            warnings.append(f"Component Shape Check: {msg_w}")

    art = data.get("artifacts") or {}
    dxf_rel = art.get("dxf_3d_file")
    dxf_conc_rel = art.get("dxf_3d_concrete_only_file")
    dxf_found = False
    dxf_conc_found = False
    if base_dir and dxf_rel:
        dp = (base_dir / dxf_rel).resolve()
        if dp.is_file() and dp.stat().st_size > 1000:
            dxf_found = True
        else:
            warnings.append(f"3D BIM DXF not found at {dp}")
    if base_dir and dxf_conc_rel:
        dcp = (base_dir / dxf_conc_rel).resolve()
        if dcp.is_file() and dcp.stat().st_size > 500:
            dxf_conc_found = True

    if base_dir:
        for ak, av in art.items():
            if isinstance(av, str) and av.strip():
                ap_chk = (base_dir / av).resolve()
                if ak.endswith("_dir"):
                    if not ap_chk.is_dir():
                        errors.append(f"Artifact dir '{ak}' points to missing directory: {av}")
                elif not ap_chk.is_file():
                    errors.append(f"Artifact file '{ak}' points to missing path: {av}")
            elif isinstance(av, list):
                for rel_item in av:
                    if isinstance(rel_item, str) and rel_item.strip():
                        if not (base_dir / rel_item).resolve().is_file():
                            errors.append(f"Artifact list '{ak}' points to missing path: {rel_item}")

    an_brg = int(((est.get("ancillary_quantities") or {}).get("n_bearings")) or 0)
    if req_brgs and brgs and an_brg and an_brg != len(brgs):
        errors.append(f"Bearing count mismatch: bearing_schedule has {len(brgs)} bearings vs estimate ancillary_quantities.n_bearings={an_brg}")

    if fam == "psc_igirder" and abs(span_exp - 45.0) <= 0.5 and int(g.get("n_girders") or 3) == 3 and int(g.get("n_spans") or 1) == 1:
        geometry_mode = "EXACT_45M"
    elif fam == "psc_igirder":
        geometry_mode = "PARAMETRIC_PSC"
    else:
        geometry_mode = f"DYNAMIC_3D_BIM_{fam.upper()}"

    return {
        "ok": len(errors) == 0,
        "schema_version": data.get("schema_version"),
        "bridge_family": fam,
        "bridge_type_code": raw_code or fam,
        "geometry_mode": geometry_mode,
        "span_exp_m": span_exp,
        "n_spans": int(g.get("n_spans") or 1),
        "abut_foundation": str(((g.get("foundation") or {}).get("abut_kind")) or "open"),
        "n_bearings": len(brgs),
        "is_prestressed": req_pt,
        "midas_live_verified": midas_live,
        "midas_all_pass": bool(ma.get("all_pass", False)),
        "dxf_3d_verified": dxf_found,
        "dxf_3d_concrete_verified": dxf_conc_found,
        "demand_driven_rebar": has_demand,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate bridge_3d_handover.json against Contract v1.0/v1.1 (All 12+ Bridge Types)")
    ap.add_argument("handover_json", help="Path to bridge_3d_handover.json")
    args = ap.parse_args()
    p = Path(args.handover_json).resolve()
    data = json.loads(p.read_text(encoding="utf-8"))
    res = validate_handover_dict(data, base_dir=p.parent.parent if p.parent.name == "02_Master_Handover" else p.parent)
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
