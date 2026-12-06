# -*- coding: utf-8 -*-
"""Gate 0 Validator for Bridge_Handover_Pack (bridge_3d_handover.json + 3D DXF + MIDAS raw)."""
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
    "rebar_3d",
    "midas_analysis",
    "estimate_inputs",
)


def validate_handover_dict(data: dict[str, Any], base_dir: Path | None = None) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(data, dict):
        return {"ok": False, "errors": ["Root JSON is not an object"], "warnings": []}

    for k in REQUIRED_TOP:
        if k not in data or data[k] is None:
            errors.append(f"Missing required top-level key: '{k}'")

    if str(data.get("schema_version") or "") != "1.0":
        errors.append(f"Unsupported schema_version: {data.get('schema_version')!r} (expected '1.0')")

    fam = str(data.get("bridge_family") or "").lower().strip()
    if fam not in ("psc_igirder", "psci"):
        warnings.append(f"bridge_family={fam!r}; Phase-1 skill templates are verified for 'psc_igirder'.")

    pm = data.get("project_meta") or {}
    for f in ("project_title", "client_name", "consultant_name", "drawing_prefix"):
        if not str(pm.get(f) or "").strip():
            errors.append(f"project_meta.{f} is empty")

    g = data.get("geometry_3d") or {}
    span_exp = float(g.get("span_exp_m") or 0)
    if not (15.0 <= span_exp <= 65.0):
        errors.append(f"geometry_3d.span_exp_m={span_exp} out of PSC I-girder range (15..65 m)")
    if float(g.get("deck_width_m") or 0) < 4.0:
        errors.append("geometry_3d.deck_width_m < 4.0 m")
    if int(g.get("n_girders") or 0) < 2:
        errors.append("geometry_3d.n_girders < 2")

    ms = data.get("materials_and_soil") or {}
    if float(ms.get("fck_girder_mpa") or 0) < 35:
        errors.append("materials_and_soil.fck_girder_mpa < 35 MPa (IRC:112 PSC minimum)")
    if not (ms.get("soil") or {}).get("sbc_net_kpa"):
        warnings.append("materials_and_soil.soil.sbc_net_kpa not set; default will be used")

    pt = data.get("pt_tendons") or {}
    if int(pt.get("n_cables") or 0) < 2 or not (pt.get("cables") or []):
        errors.append("pt_tendons must define n_cables >= 2 and non-empty cables[] list")

    ma = data.get("midas_analysis") or {}
    brgs = ((ma.get("bearing_schedule") or {}).get("bearings")) or []
    if not brgs:
        errors.append("midas_analysis.bearing_schedule.bearings is empty (required for S10 & Vol 3 Bearing Report)")
    sup_env = ma.get("superstructure_envelopes") or {}
    if not sup_env.get("max_uls_My_kNm"):
        errors.append("midas_analysis.superstructure_envelopes.max_uls_My_kNm missing")
    if not (sup_env.get("outer_girder_stations") and sup_env.get("inner_girder_stations")):
        warnings.append("Outer/Inner girder station arrays missing; report will derive distribution split from MIDAS envelope")

    est = data.get("estimate_inputs") or {}
    if not (est.get("concrete_volumes_cum") and est.get("steel_quantities_mt")):
        errors.append("estimate_inputs.concrete_volumes_cum and steel_quantities_mt are required")

    art = data.get("artifacts") or {}
    dxf_rel = art.get("dxf_3d_file")
    dxf_found = False
    if base_dir and dxf_rel:
        dp = (base_dir / dxf_rel).resolve()
        if dp.is_file() and dp.stat().st_size > 1000:
            dxf_found = True
        else:
            warnings.append(f"3D BIM DXF not found at {dp}")

    if base_dir:
        for ak, av in art.items():
            if isinstance(av, str) and av.strip():
                ap_chk = (base_dir / av).resolve()
                if not ap_chk.is_file():
                    errors.append(f"Artifact file '{ak}' points to missing path: {av}")
            elif isinstance(av, list):
                for rel_item in av:
                    if isinstance(rel_item, str) and rel_item.strip():
                        if not (base_dir / rel_item).resolve().is_file():
                            errors.append(f"Artifact list '{ak}' points to missing path: {rel_item}")

    an_brg = int(((est.get("ancillary_quantities") or {}).get("n_bearings")) or 0)
    if brgs and an_brg and an_brg != len(brgs):
        errors.append(f"Bearing count mismatch: bearing_schedule has {len(brgs)} bearings vs estimate ancillary_quantities.n_bearings={an_brg}")

    geometry_mode = "EXACT_45M" if (abs(span_exp - 45.0) <= 0.5 and int(g.get("n_girders") or 3) == 3) else "PARAMETRIC_PSC"

    return {
        "ok": len(errors) == 0,
        "schema_version": data.get("schema_version"),
        "bridge_family": fam,
        "geometry_mode": geometry_mode,
        "span_exp_m": span_exp,
        "n_spans": int(g.get("n_spans") or 1),
        "abut_foundation": str(((g.get("foundation") or {}).get("abut_kind")) or "open"),
        "n_bearings": len(brgs),
        "midas_all_pass": bool(ma.get("all_pass", False)),
        "dxf_3d_verified": dxf_found,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate bridge_3d_handover.json against Contract v1.0")
    ap.add_argument("handover_json", help="Path to bridge_3d_handover.json")
    args = ap.parse_args()
    p = Path(args.handover_json).resolve()
    data = json.loads(p.read_text(encoding="utf-8"))
    res = validate_handover_dict(data, base_dir=p.parent.parent if p.parent.name == "02_Master_Handover" else p.parent)
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
