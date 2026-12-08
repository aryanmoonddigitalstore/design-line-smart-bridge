"""Raw-View Drawing Composer AI (K-176.2).

A dedicated, reliable drawing-composer for the raw 3D->2D views: it understands a plain-language
request (English / Hindi / Hinglish), selects the required components + views, chooses layout
(exploded CAD entities or blocks), dimensions + RL flags, sheet scale hints, then builds the final
DXF through app.bridge_3d_raw_views_exporter and explains what it did.

It is intentionally deterministic (rule + keyword engine over the project's own knowledge), so it
never silently guesses: every request is converted into an explicit DRAWING_SPEC JSON that is
returned with the DXF and can be reviewed / edited by the user or an external LLM.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

GROUPS = {
    "superstructure": ("superstructure", "girder", "deck", "girder+deck", "super"),
    "cross_girder": ("cross girder", "cross-girder", "diaphragm", "crossgirder"),
    "deck_furniture": ("furniture", "crash barrier", "barrier", "wearing coat"),
    "bearings": ("bearing", "pedestal"),
    "pier": ("pier", "pier cap", "shaft", "column"),
    "foundation": ("foundation", "pile", "raft", "footing", "pcc", "well", "caisson"),
    "abutment": ("abutment", "return wall", "toe wall", "dirt wall"),
    "pitching": ("pitching", "apron", "quarter cone", "quarter-cone", "boulder"),
}
VIEWS = {
    "elevation_long": ("elevation", "elev", "longitudinal", "side view", "long section elevation"),
    "top_plan": ("plan", "top", "top view", "top plan"),
    "end_elevation": ("end view", "end elevation", "transverse", "cross view", "section through width"),
    "sections": ("section", "sections", "cross section", "cross-section", "cut"),
}
SYSTEM_PROMPT = (
    "You are the Design Line Smart Bridge RAW-VIEW DRAWING COMPOSER. You arrange only real 1:1 mm "
    "geometry projected from the actual 3D concrete. You never invent geometry. You may: choose which "
    "components appear, choose which views (longitudinal elevation, top plan, end elevation, cross "
    "sections at given station ratios, longitudinal section, plan cut), choose A1/A2/A3 sheet scale, "
    "place dimensions + RL level flags, keep labels collision-free, and output a DRAWING_SPEC. "
    "Codes: IRC:5/6/22/78/83/112, IS:2502, SP:34. If a requested component is absent, say so honestly."
)


def _match_groups(text: str) -> list[str] | None:
    t = text.lower()
    found = []
    for g, keys in GROUPS.items():
        if any(k in t for k in keys):
            found.append(g)
    if not found or any(k in t for k in ("all component", "sab component", "everything", "pura", "full bridge")):
        return None  # all
    return found


def _match_views(text: str) -> list[str] | None:
    t = text.lower()
    found = []
    for v, keys in VIEWS.items():
        if any(k in t for k in keys):
            found.append(v)
    if not found:
        return None
    out = [v for v in found if v != "sections"]
    if "sections" in found:
        out.append("sections")
    return out


def compose_from_request(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload if isinstance(payload, dict) else {}
    req = str(payload.get("request") or "").strip()

    from app.bridge_3d_raw_views_exporter import COMPONENT_GROUPS, GROUP_LABELS, export_raw_3d_views_dxf

    comps = _match_groups(req)
    views = _match_views(req)
    sheet = "A1" if "a1" in req.lower() else ("A2" if "a2" in req.lower() else ("A3" if "a3" in req.lower() else "A1"))
    explode = not any(k in req.lower() for k in ("block", "keep block"))
    ratios = [0.08, 0.25, 0.50, 0.75]
    for r in (0.10, 0.125, 0.20, 0.33, 0.50, 0.66, 0.75, 0.90):
        if ("%.2f" % r).replace("0.", ".") in req or ("%d" % int(r * 100)) + "%" in req:
            ratios = sorted(set(ratios + [r]))

    spec = {
        "schema": "drawing_spec/v1",
        "request": req,
        "components": comps if comps is not None else list(COMPONENT_GROUPS.keys()),
        "components_mode": "explicit" if comps is not None else "all",
        "views": views if views is not None else ["elevation_long", "top_plan", "end_elevation", "sections"],
        "sections_at_ratios": ratios,
        "sheet": sheet,
        "mode": "exploded CAD entities" if explode else "blocks",
        "dimensions": True,
        "level_flags": True,
        "hidden_lines": not any(k in req.lower() for k in ("no hidden", "hidden nahi", "without hidden")),
        "units": "1:1 mm",
        "rules": ["real 3D concrete only", "labels collision-free", "dimensions outside geometry",
                  "IRC:112 / IS:2502 annotation practice", "no invented geometry"],
    }

    rl = req.lower()
    if "no dim" in rl or "bina dimension" in rl or "without dimension" in rl:
        spec["dimensions"] = False

    payload2 = dict(payload)
    payload2["include_components"] = spec["components"] if spec["components_mode"] == "explicit" else None
    payload2["include_hidden"] = spec["hidden_lines"]
    payload2["explode_views"] = explode
    payload2["include_long_section"] = "long section" in rl or "longitudinal section" in rl or views is None
    payload2["sections"] = ratios
    payload2["views"] = None if views is None else list(views)
    payload2["preview"] = bool(payload.get("preview", False))
    payload2["add_dimensions"] = spec["dimensions"]

    res = export_raw_3d_views_dxf(payload2, out_dir=payload.get("out_dir"), dpi=int(payload.get("dpi") or 110))
    included = (res.get("component_filter") or {}).get("included") or spec["components"]
    reply_lines = [
        "DRAWING COMPOSER — spec applied:",
        "• Components: " + ", ".join((GROUP_LABELS.get(g, g) if 'GROUP_LABELS' in globals() else g) for g in included),
        "• Views: " + ", ".join(v["id"] for v in (res.get("views") or [])),
        "• Mode: " + spec["mode"] + " | Sheet hint: " + sheet + " | Units: 1:1 mm",
        "• Dimensions: " + ("yes" if spec["dimensions"] else "no") + " | RL level flags: on | Hidden lines: " + ("on" if spec["hidden_lines"] else "off"),
        "• Output: ONE DXF (" + str(res.get("segments_visible", 0)) + " visible + " + str(res.get("segments_hidden", 0)) + " hidden lines, " + str(res.get("view_count", 0)) + " views) + view manifest JSON.",
        ("• NOTE: requested component not found in this 3D model: " + ", ".join(set(spec["components"]) - set(included))) if set(spec["components"]) - set(included) else "",
    ]
    return {
        "ok": bool(res.get("ok")),
        "reply": "\n".join([ln for ln in reply_lines if ln]),
        "spec": spec,
        "system_prompt": SYSTEM_PROMPT,
        "result": res,
    }
