"""Server-side Unlimited Rebar Template & Default-Template Store (`v5.0` — K-46 & K-47).

Eliminates browser `localStorage` 5 MB `QuotaExceededError` freezes when saving multi-polyline 3D
custom templates (`customGroups3D`), persists user-chosen Default Templates (`★ Set as Default`)
per bridge component across all sessions/projects, and pre-computes dimensionless normalized 3D
coordinates (`polylines_norm_3d`) so `bridge_3d_viewer.js` maps any custom cage 1:1 onto the
Main Full-Bridge 3D View across all spans, piers, caps, abutments, foundations, and skew angles!
"""
from __future__ import annotations

import copy
import json
import threading
import time
from pathlib import Path
from typing import Any

from app.app_paths import BUNDLE_ROOT, REBAR_STORE_PATH, ensure_runtime_dirs
from app.cloud_user_context import scoped_store_path

PROJECT_ROOT = BUNDLE_ROOT
STORE_PATH = REBAR_STORE_PATH
_STORE_LOCK = threading.Lock()

VALID_BRIDGE_COMPONENTS = (
    "deck_slab",
    "rcc_girder",
    "cross_girder",
    "cross_girder_int",
    "box_culvert",
    "pier_cap",
    "pier_stem",
    "foundation",
    "abut_foundation",
    "abutment",
)


def component_envelope_mm(studio_comp: str, params: dict[str, Any] | None) -> tuple[float, float, float]:
    """Return `(W_x_mm, L_y_mm, H_z_mm)` reference envelope for normalizing custom 3D bar polylines (all 13 components)."""
    p = params or {}
    cid = str(studio_comp or "tbeam_3g")
    if cid == "pier_rect":
        return float(p.get("bx", 1200)), float(p.get("by", 1000)), float(p.get("hz", 6000))
    if cid == "pier_circ":
        d = float(p.get("dia", 1400))
        return d, d, float(p.get("hz", 6500))
    if cid == "tbeam_3g":
        return float(p.get("deckW", 8500)), float(p.get("span", 18000)), float(p.get("girderD", 1600))
    if cid == "psci_girder":
        return float(p.get("deckW", 8500)), float(p.get("span", 28000)), float(p.get("girderD", 1850))
    if cid == "psc_box_1cell":
        return float(p.get("deckW", 10500)), float(p.get("span", 35000)), float(p.get("boxD", 2100))
    if cid == "cross_girder":
        return float(p.get("cgL", 6200)), float(p.get("cgW", 350)), float(p.get("cgD", 1350))
    if cid == "box_2cell":
        n_c = max(1, int(round(float(p.get("nCells", 2)))))
        cw, ch, wt = float(p.get("cellW", 4000)), float(p.get("cellH", 3500)), float(p.get("wallT", 450))
        return n_c * cw + (n_c + 1) * wt, float(p.get("barrel", 12000)), ch + 2.0 * wt
    if cid == "pier_cap":
        return float(p.get("capL", 8500)), float(p.get("capW", 2100)), float(p.get("capD", 1600))
    if cid == "pile_cap":
        return float(p.get("pcX", 5400)), float(p.get("pcY", 5400)), float(p.get("pcD", 1600))
    if cid == "open_footing":
        return float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
    if cid == "well_caisson":
        wd = float(p.get("wellDia", 7000))
        return wd, wd, float(p.get("wellH", 14000)) + float(p.get("capD", 1800))
    if cid == "abutment":
        return float(p.get("abT", 1000)), float(p.get("abL", 8500)), float(p.get("abH", 5000))
    # solid_slab
    return float(p.get("slW", 8500)), float(p.get("slL", 10000)), float(p.get("slD", 750))


def enrich_custom_groups_norm(
    studio_comp: str,
    params: dict[str, Any] | None,
    custom_groups: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Attach `polylines_norm_3d` (`u_x in [-0.5..0.5], u_y in [-0.5..0.5], u_z in [0..1]`) to every custom group."""
    if not isinstance(custom_groups, list) or not custom_groups:
        return []
    wx, ly, hz = component_envelope_mm(studio_comp, params)
    wx = max(200.0, wx)
    ly = max(200.0, ly)
    hz = max(150.0, hz)
    out: list[dict[str, Any]] = []
    for cg in custom_groups:
        if not isinstance(cg, dict):
            continue
        item = copy.deepcopy(cg)
        raw_polys = item.get("polylines_3d_mm") or []
        norm_polys: list[list[list[float]]] = []
        for poly in raw_polys:
            if not isinstance(poly, list) or len(poly) < 2:
                continue
            n_pts = [
                [
                    round(float(pt[0]) / wx, 5),
                    round(float(pt[1]) / ly, 5),
                    round(float(pt[2]) / hz, 5),
                ]
                for pt in poly
                if isinstance(pt, (list, tuple)) and len(pt) >= 3
            ]
            if len(n_pts) >= 2:
                norm_polys.append(n_pts)
        item["ref_dims_mm"] = {"W": round(wx, 1), "L": round(ly, 1), "H": round(hz, 1)}
        item["polylines_norm_3d"] = norm_polys
        out.append(item)
    return out


def _active_store_path() -> Path:
    return scoped_store_path(STORE_PATH)


def _read_raw_unlocked() -> dict[str, Any]:
    sp = _active_store_path()
    if not sp.exists():
        return {"custom_templates": [], "default_templates": {}, "auto_optimized": {}}
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"custom_templates": [], "default_templates": {}, "auto_optimized": {}}
        ct = data.get("custom_templates")
        dt = data.get("default_templates")
        ao = data.get("auto_optimized")
        return {
            "custom_templates": ct if isinstance(ct, list) else [],
            "default_templates": dt if isinstance(dt, dict) else {},
            "auto_optimized": ao if isinstance(ao, dict) else {},
        }
    except Exception:
        return {"custom_templates": [], "default_templates": {}, "auto_optimized": {}}


def _write_raw_unlocked(data: dict[str, Any]) -> None:
    sp = _active_store_path()
    sp.parent.mkdir(parents=True, exist_ok=True)
    tmp = sp.with_name(f"{sp.stem}_{int(time.time() * 1000) % 100000}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    for attempt in range(6):
        try:
            tmp.replace(sp)
            return
        except PermissionError:
            if attempt == 5:
                sp.write_text(tmp.read_text(encoding="utf-8"), encoding="utf-8")
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
                return
            time.sleep(0.06 * (attempt + 1))


def get_store_snapshot() -> dict[str, Any]:
    with _STORE_LOCK:
        data = _read_raw_unlocked()
    return {
        "ok": True,
        "custom_templates": data["custom_templates"],
        "default_templates": data["default_templates"],
        "auto_optimized": data["auto_optimized"],
    }


def _compile_template_record(tpl: dict[str, Any], is_custom: bool = True) -> tuple[str, str, dict[str, Any]]:
    """Normalize a template record & attach canonical `sprayGroups` without ever mutating input."""
    from app import rebar_spray_engine

    raw_comp = str(tpl.get("component") or tpl.get("comp") or "rcc_girder").strip()
    comp = raw_comp if raw_comp in VALID_BRIDGE_COMPONENTS else "rcc_girder"
    tid = str(tpl.get("id") or f"CUST-{int(time.time() * 1000) % 10000000}").strip()
    studio_comp = str(tpl.get("studioComp") or (tpl.get("studioState") or {}).get("activeComp") or "tbeam_3g")
    st_state = tpl.get("studioState") if isinstance(tpl.get("studioState"), dict) else None
    st_params = (st_state or {}).get("params") if isinstance(st_state, dict) else None
    st_layers = (st_state or {}).get("layers") if isinstance(st_state, dict) else None
    cov_mm = float((st_state or {}).get("cover") or tpl.get("coverMm") or 50.0)

    clean_tpl = copy.deepcopy(tpl)
    clean_tpl["id"] = tid
    clean_tpl["custom"] = is_custom
    clean_tpl["specVersion"] = int(clean_tpl.get("specVersion") or 3)
    clean_tpl["component"] = comp
    clean_tpl["comp"] = comp
    clean_tpl["studioComp"] = studio_comp
    clean_tpl["updatedAt"] = int(time.time())

    # Always attach canonical `Bar Line + Array Path + Gap` (`sprayGroups`) so Main 3D Bridge & 2D GFC re-spray at exact gap_mm!
    raw_spray = clean_tpl.get("sprayGroups") or (st_state or {}).get("sprayGroups")
    if isinstance(raw_spray, list) and len(raw_spray) > 0:
        clean_spray = [
            rebar_spray_engine.normalize_raw_spray_group(sg, idx, studio_comp, st_params, cov_mm)
            for idx, sg in enumerate(raw_spray)
            if isinstance(sg, dict)
        ]
    elif isinstance(st_layers, list) and len(st_layers) > 0:
        clean_spray = rebar_spray_engine.compile_layers_to_spray_groups(
            studio_comp,
            st_params,
            cov_mm,
            st_layers,
            pattern=str(clean_tpl.get("pattern") or (st_state or {}).get("activePattern") or "alternate_curtailed"),
            cut_ratio=float(clean_tpl.get("cutRatio") or clean_tpl.get("cutMin") or (st_state or {}).get("cutRatio") or 0.20),
            stirrup_zone=str(clean_tpl.get("stirrupZone") or (st_state or {}).get("stirrupZone") or "zoned_3"),
        )
    else:
        clean_spray = []

    clean_tpl["sprayGroups"] = clean_spray
    if isinstance(clean_tpl.get("studioState"), dict):
        clean_tpl["studioState"]["sprayGroups"] = copy.deepcopy(clean_spray)

    raw_cg = clean_tpl.get("customGroups3D") or []
    clean_tpl["customGroups3D"] = enrich_custom_groups_norm(studio_comp, st_params, raw_cg) if raw_cg else []
    return comp, tid, clean_tpl


def upsert_custom_template(tpl: dict[str, Any], set_as_default: bool = False) -> dict[str, Any]:
    """Save or update a user custom template on disk. NEVER allows overwriting any built-in standard template ID."""
    from app.rebar_builtin_catalog import get_builtin_by_id

    raw_id = str(tpl.get("id") or "").strip()
    if raw_id and get_builtin_by_id(raw_id) is not None:
        # Protect standard catalog immutability — derive a fresh custom ID instead of spoiling a standard template!
        tpl = copy.deepcopy(tpl)
        tpl["baseTemplateId"] = raw_id
        tpl["id"] = f"CUST-{raw_id}-{int(time.time() * 1000) % 100000}"

    comp, tid, clean_tpl = _compile_template_record(tpl, is_custom=True)

    with _STORE_LOCK:
        data = _read_raw_unlocked()
        src_tag = str(clean_tpl.get("source") or "")
        sc_tag = str(clean_tpl.get("studioComp") or "")
        nm_tag = str(clean_tpl.get("name") or "")
        items = [
            t for t in data["custom_templates"]
            if str(t.get("id")) != tid
            and not (
                src_tag == "autolisp_3d_import"
                and str(t.get("source") or "") == "autolisp_3d_import"
                and str(t.get("studioComp") or "") == sc_tag
                and str(t.get("name") or "") == nm_tag
            )
        ]
        items.insert(0, clean_tpl)
        data["custom_templates"] = items[:60]
        if set_as_default:
            data["default_templates"][comp] = tid
        _write_raw_unlocked(data)
        defaults_now = dict(data["default_templates"])

    return {"ok": True, "template": clean_tpl, "default_templates": defaults_now}


def set_auto_optimized_template(
    component: str,
    tpl: dict[str, Any],
    overwrite_manual_default: bool = False,
) -> dict[str, Any]:
    """Store an auto-optimized variable-tuned overlay in the dedicated `auto_optimized` slot.

    GUARANTEE (K-67):
      - NEVER mutates or overwrites any of the 53 built-in standard templates.
      - NEVER clutters `custom_templates`.
      - NEVER overwrites a user's manually pinned `★ Default` (`default_templates[comp]`)
        unless `overwrite_manual_default=True` is explicitly requested!
    """
    comp = str(component or tpl.get("component") or "rcc_girder").strip()
    if comp not in VALID_BRIDGE_COMPONENTS:
        raise ValueError(f"Invalid bridge component '{comp}'. Valid: {VALID_BRIDGE_COMPONENTS}")

    payload_tpl = copy.deepcopy(tpl)
    payload_tpl["component"] = comp
    payload_tpl["isAutoOptimized"] = True
    payload_tpl["midasOptimized"] = True
    _, tid, clean_tpl = _compile_template_record(payload_tpl, is_custom=False)

    with _STORE_LOCK:
        data = _read_raw_unlocked()
        data["auto_optimized"][comp] = clean_tpl
        prev_def = str(data["default_templates"].get(comp) or "")
        manual_default_present = bool(prev_def)
        # K-245 (v6.88.0): Clear earlier CUST-BARDEC-* pinned defaults (or any manual default when overwrite_manual_default=True)
        # so an explicit Apply Option / Auto-Correct rebar fix ALWAYS takes effect immediately on the next MIDAS pass!
        if manual_default_present and (overwrite_manual_default or prev_def.startswith("CUST-BARDEC-")):
            data["default_templates"].pop(comp, None)
            manual_default_present = False
        _write_raw_unlocked(data)
        auto_now = copy.deepcopy(data["auto_optimized"])
        defaults_now = dict(data["default_templates"])

    return {
        "ok": True,
        "component": comp,
        "template": clean_tpl,
        "auto_optimized": auto_now,
        "default_templates": defaults_now,
        "active_immediately": not manual_default_present,
        "manual_default_preserved": manual_default_present,
    }


def clear_auto_optimized_template(component: str | None = None) -> dict[str, Any]:
    """Clear auto-optimized overlay (and any CUST-BARDEC-* auto-pinned default) for one component or 'all'."""
    comp = str(component or "").strip()
    with _STORE_LOCK:
        data = _read_raw_unlocked()
        if not comp or comp.lower() == "all":
            data["auto_optimized"] = {}
            for ck, tid in list((data.get("default_templates") or {}).items()):
                if str(tid or "").startswith("CUST-BARDEC-"):
                    data["default_templates"].pop(ck, None)
        else:
            data["auto_optimized"].pop(comp, None)
            if str((data.get("default_templates") or {}).get(comp) or "").startswith("CUST-BARDEC-"):
                data["default_templates"].pop(comp, None)
        _write_raw_unlocked(data)
        return {
            "ok": True,
            "cleared": comp or "all",
            "auto_optimized": copy.deepcopy(data["auto_optimized"]),
            "default_templates": dict(data["default_templates"]),
        }


def delete_custom_template(tpl_id: str) -> dict[str, Any]:
    tid = str(tpl_id or "").strip()
    with _STORE_LOCK:
        data = _read_raw_unlocked()
        data["custom_templates"] = [t for t in data["custom_templates"] if str(t.get("id")) != tid]
        for ck in list(data["default_templates"].keys()):
            if data["default_templates"].get(ck) == tid:
                data["default_templates"].pop(ck, None)
        _write_raw_unlocked(data)
        return {
            "ok": True,
            "deleted_id": tid,
            "custom_templates": data["custom_templates"],
            "default_templates": data["default_templates"],
        }


def set_default_template(component: str, template_id: str | None) -> dict[str, Any]:
    """Set or clear (`""` / `None`) the user's permanent Default Template (`★ Default`) for a bridge component."""
    comp = str(component or "").strip()
    if comp not in VALID_BRIDGE_COMPONENTS:
        raise ValueError(f"Invalid bridge component '{comp}'. Valid: {VALID_BRIDGE_COMPONENTS}")
    tid = str(template_id or "").strip()
    with _STORE_LOCK:
        data = _read_raw_unlocked()
        if tid:
            data["default_templates"][comp] = tid
        else:
            data["default_templates"].pop(comp, None)
        _write_raw_unlocked(data)
        return {"ok": True, "component": comp, "template_id": tid, "default_templates": dict(data["default_templates"])}
