"""Live MIDAS Civil NX Multi-Bridge Dispatcher supporting all 12 Design Line Smart Bridge types."""

from __future__ import annotations

from typing import Any

from backend.midas_connector import MidasConnector
from app.civil_nx_builders.common import BridgeSpec
from app.civil_nx_builders.psc_bridges import build_psc_bridge
from app.civil_nx_builders.rcc_bridges import build_box_culvert, build_rcc_grillage
from app.civil_nx_builders.steel_composite import build_steel_composite
from app.civil_nx_builders.steel_truss_longspan import build_longspan_bridge, build_steel_truss
from app.civil_nx_builders.tbeam_full_3d import build_tbeam_full_3d


VALID_BRIDGE_TYPES: frozenset[str] = frozenset({
    "splate", "sbox", "psci", "box", "tbeam", "slab", "boxb", "truss", "cs", "extra", "susp", "arch",
})


def build_bridge_model(mc: MidasConnector, spec: BridgeSpec, logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Dispatch Stage-1 normalized BridgeSpec cleanly to the specialized Civil NX builder (hard-fail on unknown type)."""
    t = str(spec.bridge_type or "").strip().lower()
    if t not in VALID_BRIDGE_TYPES:
        raise ValueError(
            f"Unsupported Stage-2 MIDAS Civil NX bridge_type={t!r}. Valid bridge types: {sorted(VALID_BRIDGE_TYPES)}"
        )
    if t in ("splate", "sbox"):
        out = build_steel_composite(mc, spec, logs)
    elif t in ("psci", "box"):
        out = build_psc_bridge(mc, spec, logs)
    elif t == "tbeam":
        out = build_tbeam_full_3d(mc, spec, logs)
    elif t == "slab":
        out = build_rcc_grillage(mc, spec, logs)
    elif t == "boxb":
        out = build_box_culvert(mc, spec, logs)
    elif t == "truss":
        out = build_steel_truss(mc, spec, logs)
    else:
        out = build_longspan_bridge(mc, spec, logs)
    out["instantiated_bridge_type"] = t
    return out
