"""Autonomous Stage-2 Closed-Loop MIDAS Civil NX Optimizer + Stage-3 CIM Pack Orchestrator."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import uuid
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

_USER_MIDAS_LOCKS_GUARD = threading.Lock()
_USER_MIDAS_LOCKS: dict[str, threading.Lock] = {}


def _get_midas_lock_for_key(mapi_key: str | None) -> threading.Lock:
    """In Cloud multi-user mode, lock per-MAPI-Key so multiple subscribers solve in parallel!"""
    k = str(mapi_key or "").strip()
    if not k:
        return CIVIL_NX_LOCK
    h = hashlib.sha256(k.encode("utf-8")).hexdigest()[:16]
    with _USER_MIDAS_LOCKS_GUARD:
        lk = _USER_MIDAS_LOCKS.get(h)
        if lk is None:
            lk = threading.Lock()
            _USER_MIDAS_LOCKS[h] = lk
        return lk

from app import llm_provider
from app.bridge_schema import Stage1Payload
from app.cim_pack_generator import build_cim_pack, write_irc_calculation_report
from app.civil_nx_builders import build_bridge_model
from app.civil_nx_builders.common import (
    CIVIL_NX_LOCK,
    BridgeSpec,
    capture_standard_views,
    extract_and_evaluate,
    log_step,
    open_connector,
    parse_stage1_to_spec,
)

from app.app_paths import BUNDLE_ROOT, RUNS_DIR, ensure_runtime_dirs

PROJECT_ROOT = BUNDLE_ROOT
ensure_runtime_dirs()


def _refine_spec_for_failures(spec: BridgeSpec, summary: dict[str, Any]) -> tuple[BridgeSpec, str, list[dict[str, str]]]:
    """Deterministic IRC closed-loop sizing adjuster for all superstructure, substructure & foundation checks."""
    next_spec = spec.copy()
    changes: list[str] = []
    fix_events: list[dict[str, str]] = []
    checks = {c["id"]: c for c in summary.get("checks", [])}
    bt = spec.bridge_type

    def _is_fail(cid: str) -> bool:
        return checks.get(cid, {}).get("status") == "FAIL"

    def _dem(cid: str) -> str:
        c = checks.get(cid, {})
        return f"{c.get('demand', '')} vs {c.get('limit', '')}".strip()

    if _is_fail("deflection"):
        if bt in ("splate", "sbox"):
            next_spec.hw_m = round(next_spec.hw_m + 0.25, 3)
            next_spec.D_girder_m = round(next_spec.hw_m + next_spec.tft_m + next_spec.tfb_m, 3)
            next_spec.D_total_m = round(next_spec.D_girder_m + next_spec.ds_m, 3)
            msg = f"Increased Steel Web Depth to {next_spec.hw_m:.2f} m (Total Depth {next_spec.D_total_m:.2f} m)"
        elif bt in ("psci", "box", "tbeam"):
            next_spec.D_girder_m = round(next_spec.D_girder_m + 0.20, 3)
            next_spec.D_total_m = round(next_spec.D_total_m + 0.20, 3)
            msg = f"Increased Girder Total Depth from {spec.D_total_m:.2f} m to {next_spec.D_total_m:.2f} m"
        elif bt == "slab":
            next_spec.D_total_m = round(next_spec.D_total_m + 0.10, 3)
            msg = f"Increased Slab Thickness to {next_spec.D_total_m:.2f} m"
        elif bt == "boxb":
            next_spec.ts_m = round(next_spec.ts_m + 0.10, 3)
            next_spec.tb_m = round(next_spec.tb_m + 0.10, 3)
            next_spec.tw_box_m = round(next_spec.tw_box_m + 0.10, 3)
            msg = f"Increased Box Wall/Slab Thickness to {next_spec.ts_m:.2f} m"
        else:
            next_spec.truss_h_m = round(next_spec.truss_h_m + 0.75, 2)
            msg = f"Increased Truss Depth to {next_spec.truss_h_m:.2f} m"
        changes.append(msg)
        fix_events.append({"component": "Main Span Deflection", "issue": _dem("deflection"), "fix": msg})

    if _is_fail("girder_stress"):
        if bt in ("splate", "sbox"):
            next_spec.tfb_m = round(min(0.060, next_spec.tfb_m + 0.006), 4)
            next_spec.tft_m = round(min(0.050, next_spec.tft_m + 0.004), 4)
            next_spec.bfb_m = round(min(0.90, next_spec.bfb_m + 0.08), 3)
            next_spec.D_girder_m = round(next_spec.hw_m + next_spec.tft_m + next_spec.tfb_m, 3)
            msg = f"Thickened Steel Flanges to {next_spec.tfb_m*1000:.0f} mm × {next_spec.bfb_m*1000:.0f} mm"
        elif bt in ("psci", "box"):
            next_spec.n_cables = min(6, next_spec.n_cables + 1)
            next_spec.D_girder_m = round(next_spec.D_girder_m + 0.15, 3)
            next_spec.D_total_m = round(next_spec.D_girder_m + (0.0 if bt == "box" else next_spec.ds_m), 3)
            msg = f"Added Prestress Cable ({next_spec.n_cables} Nos) & Depth {next_spec.D_total_m:.2f} m"
        elif bt in ("tbeam", "slab"):
            if not _is_fail("deflection"):
                next_spec.D_total_m = round(next_spec.D_total_m + 0.15, 3)
                next_spec.D_girder_m = round(max(0.6, next_spec.D_total_m - next_spec.ds_m), 3)
            next_spec.bw_m = round(min(0.65, next_spec.bw_m + 0.05), 3)
            next_spec.fckG = min(50.0, next_spec.fckG + 5.0)
            msg = f"Upgraded T-Girder to Depth {next_spec.D_total_m:.2f} m, Web {int(next_spec.bw_m*1000)} mm & M{int(next_spec.fckG)}"
        elif bt in ("truss", "arch"):
            next_spec.fy_mpa = min(450.0, next_spec.fy_mpa + 60.0)
            next_spec.truss_h_m = round(next_spec.truss_h_m + 0.60, 2)
            msg = f"Upgraded Structural Steel Grade to E{int(next_spec.fy_mpa)} & Depth {next_spec.truss_h_m:.2f} m"
        elif bt in ("cs", "extra", "susp"):
            next_spec.D_total_m = round(next_spec.D_total_m + 0.35, 2)
            next_spec.fckG = min(60.0, next_spec.fckG + 5.0)
            msg = f"Increased Long-Span Deck Spine Depth to {next_spec.D_total_m:.2f} m (M{int(next_spec.fckG)})"
        else:
            next_spec.ts_m = round(next_spec.ts_m + 0.10, 3)
            next_spec.tw_box_m = round(next_spec.tw_box_m + 0.10, 3)
            next_spec.tb_m = round(next_spec.tb_m + 0.10, 3)
            msg = f"Thickened Box Members to {next_spec.ts_m:.2f} m"
        changes.append(msg)
        fix_events.append({"component": "Main Girder Bending", "issue": _dem("girder_stress"), "fix": msg})

    if _is_fail("girder_shear"):
        next_spec.bw_m = round(min(0.70, next_spec.bw_m + 0.075), 3)
        next_spec.fckG = min(50.0, max(next_spec.fckG, spec.fckG + 5.0))
        msg = f"Widened T-Girder Web to {int(next_spec.bw_m*1000)} mm (M{int(next_spec.fckG)}) for Shear"
        changes.append(msg)
        fix_events.append({"component": "Main Girder Shear", "issue": _dem("girder_shear"), "fix": msg})

    if _is_fail("slab_stress"):
        slab_chk = checks.get("slab_stress") or {}
        slab_dc = float(slab_chk.get("dc") or 1.1)
        prev_ds = spec.ds_m
        prev_fckd = spec.fckD
        next_spec.ds_m = round(min(0.32, next_spec.ds_m + 0.03), 3)
        next_spec.fckD = min(50.0, next_spec.fckD + 5.0)
        # Keep overall depth synced with increased slab thickness when girder depth wasn't already shifted
        if bt in ("splate", "sbox", "psci", "tbeam") and not (_is_fail("deflection") or _is_fail("girder_stress")):
            next_spec.D_total_m = round(next_spec.D_girder_m + next_spec.ds_m, 3)

        slab_parts = [f"Deck Slab {int(next_spec.ds_m*1000)} mm (M{int(next_spec.fckD)})"]

        # Smart Composite & Transverse Fallback: when slab approaches/hits 300-320mm + M45/M50 OR compression D/C > 1.22,
        # escalate Girder Depth and/or add 1 Extra Girder to raise composite Z_top & cut transverse clear span!
        need_girder_assist = (prev_ds >= 0.28 and prev_fckd >= 45.0) or (prev_ds >= 0.31) or (slab_dc > 1.22)
        need_extra_girder = (prev_ds >= 0.30 and prev_fckd >= 50.0) or (slab_dc > 1.32) or (bt == "tbeam" and prev_ds >= 0.28)
        if need_girder_assist:
            if bt in ("splate", "sbox"):
                if not _is_fail("deflection"):
                    next_spec.hw_m = round(next_spec.hw_m + 0.20, 3)
                next_spec.tft_m = round(min(0.050, next_spec.tft_m + 0.004), 4)
                next_spec.D_girder_m = round(next_spec.hw_m + next_spec.tft_m + next_spec.tfb_m, 3)
                next_spec.D_total_m = round(next_spec.D_girder_m + next_spec.ds_m, 3)
                slab_parts.append(f"Steel Web {next_spec.hw_m:.2f} m (D={next_spec.D_total_m:.2f} m)")
                if need_extra_girder:
                    max_ng = 6 if bt == "sbox" else 10
                    if next_spec.nG < max_ng:
                        next_spec.nG += 1
                        next_spec.girder_spacing_m = round(
                            (next_spec.deck_width_m / next_spec.nG)
                            if bt == "sbox"
                            else ((next_spec.deck_width_m - 2.0) / max(1, next_spec.nG - 1)),
                            3,
                        )
                        slab_parts.append(f"+1 Girder ({next_spec.nG} Nos @ {next_spec.girder_spacing_m:.2f} m)")
            elif bt == "psci":
                if not (_is_fail("deflection") or _is_fail("girder_stress")):
                    next_spec.D_girder_m = round(next_spec.D_girder_m + 0.15, 3)
                    next_spec.D_total_m = round(next_spec.D_girder_m + next_spec.ds_m, 3)
                    slab_parts.append(f"PSC Girder Depth {next_spec.D_total_m:.2f} m")
                if need_extra_girder and next_spec.nG < 10:
                    next_spec.nG += 1
                    next_spec.girder_spacing_m = round((next_spec.deck_width_m - 1.9) / max(1, next_spec.nG - 1), 3)
                    slab_parts.append(f"+1 PSC Girder ({next_spec.nG} Nos @ {next_spec.girder_spacing_m:.2f} m)")
            elif bt == "tbeam":
                if not (_is_fail("deflection") or _is_fail("girder_stress")):
                    next_spec.D_girder_m = round(next_spec.D_girder_m + 0.10, 3)
                    next_spec.D_total_m = round(next_spec.D_girder_m + next_spec.ds_m, 3)
                    slab_parts.append(f"T-Girder Depth {next_spec.D_total_m:.2f} m")
                if need_extra_girder and next_spec.nG < 10:
                    next_spec.nG += 1
                    next_spec.girder_spacing_m = round((next_spec.deck_width_m - 1.9) / max(1, next_spec.nG - 1), 3)
                    slab_parts.append(f"+1 T-Girder ({next_spec.nG} Nos @ {next_spec.girder_spacing_m:.2f} m)")

        msg = "Upgraded " + " + ".join(slab_parts)
        changes.append(msg)
        fix_events.append({"component": "Deck Slab", "issue": _dem("slab_stress"), "fix": msg})

    if _is_fail("pier_strength"):
        if next_spec.pier_type in ("wall", "hammer"):
            next_spec.pier_wall_t_m = round(min(2.20, next_spec.pier_wall_t_m + 0.20), 2)
            msg = f"Increased Wall Pier Thickness to {int(next_spec.pier_wall_t_m*1000)} mm"
        else:
            next_spec.pier_col_dia_m = round(min(2.20, next_spec.pier_col_dia_m + 0.20), 2)
            msg = f"Increased Pier Column Diameter from Ø{int(spec.pier_col_dia_m*1000)} mm to Ø{int(next_spec.pier_col_dia_m*1000)} mm"
        next_spec.fckS = min(50.0, max(next_spec.fckS, spec.fckS + 5.0))
        changes.append(msg)
        fix_events.append({"component": "Pier Shaft / Columns", "issue": _dem("pier_strength"), "fix": msg})

    if _is_fail("pier_foundation"):
        if next_spec.pier_fnd_kind != "pile":
            next_spec.pier_fnd_kind = "pile"
            next_spec.pier_pile_dia_m = 1.20
            next_spec.pier_pile_n_long = 2
            next_spec.pier_pile_n_trans = 3
            next_spec.pier_pile_len_m = max(16.0, next_spec.pier_pile_len_m)
            next_spec.pier_pile_cap_kn = 1450.0
            msg = "Switched Pier Foundation to 6×Ø1200 mm Bored Piles below Scour MSL"
        else:
            if next_spec.pier_pile_n_trans < 4:
                next_spec.pier_pile_n_trans += 1
            else:
                next_spec.pier_pile_dia_m = round(min(1.50, next_spec.pier_pile_dia_m + 0.20), 2)
            next_spec.pier_pile_len_m = round(next_spec.pier_pile_len_m + 2.5, 1)
            next_spec.pier_pile_cap_kn = round(next_spec.pier_pile_cap_kn * 1.28, 0)
            n_tot = next_spec.pier_pile_n_long * next_spec.pier_pile_n_trans
            msg = f"Upgraded Pier Foundation to {n_tot}×Ø{int(next_spec.pier_pile_dia_m*1000)} mm Piles (Length {next_spec.pier_pile_len_m:.1f} m)"
        changes.append(msg)
        fix_events.append({"component": "Pier Foundation (Scour)", "issue": _dem("pier_foundation"), "fix": msg})

    if _is_fail("abut_foundation"):
        if next_spec.abut_fnd_kind != "pile":
            next_spec.abut_fnd_kind = "pile"
            next_spec.abut_pile_dia_m = 1.00
            next_spec.abut_pile_n_long = 2
            next_spec.abut_pile_n_trans = 3
            next_spec.abut_pile_len_m = max(14.0, next_spec.abut_pile_len_m)
            next_spec.abut_pile_cap_kn = 1150.0
            msg = "Switched Abutment Foundation to 6×Ø1000 mm Bored Piles"
        else:
            if next_spec.abut_pile_n_trans < 4:
                next_spec.abut_pile_n_trans += 1
            else:
                next_spec.abut_pile_dia_m = round(min(1.50, next_spec.abut_pile_dia_m + 0.20), 2)
            next_spec.abut_pile_len_m = round(next_spec.abut_pile_len_m + 2.5, 1)
            next_spec.abut_pile_cap_kn = round(next_spec.abut_pile_cap_kn * 1.28, 0)
            n_tot = next_spec.abut_pile_n_long * next_spec.abut_pile_n_trans
            msg = f"Upgraded Abutment Foundation to {n_tot}×Ø{int(next_spec.abut_pile_dia_m*1000)} mm Piles (Length {next_spec.abut_pile_len_m:.1f} m)"
        changes.append(msg)
        fix_events.append({"component": "Abutment Foundation", "issue": _dem("abut_foundation"), "fix": msg})

    if _is_fail("steel_cs2_ltb") or _is_fail("steel_fatigue"):
        if bt in ("splate", "sbox"):
            next_spec.bft_m = round(min(0.95, next_spec.bft_m + 0.12), 3)
            next_spec.tft_m = round(min(0.055, next_spec.tft_m + 0.006), 4)
            next_spec.bfb_m = round(min(1.05, next_spec.bfb_m + 0.10), 3)
            next_spec.tfb_m = round(min(0.065, next_spec.tfb_m + 0.006), 4)
            next_spec.hw_m = round(next_spec.hw_m + 0.15, 3)
            next_spec.D_girder_m = round(next_spec.hw_m + next_spec.tft_m + next_spec.tfb_m, 3)
            next_spec.D_total_m = round(next_spec.D_girder_m + next_spec.ds_m, 3)
            msg = f"Widened Steel Top/Bot Flanges ({int(next_spec.bft_m*1000)}×{int(next_spec.tft_m*1000)} / {int(next_spec.bfb_m*1000)}×{int(next_spec.tfb_m*1000)} mm) & Web {next_spec.hw_m:.2f} m for CS2 LTB / Fatigue"
            changes.append(msg)
            fix_events.append({"component": "Steel Girder LTB / Fatigue", "issue": _dem("steel_cs2_ltb") or _dem("steel_fatigue"), "fix": msg})

    if _is_fail("truss_pm_buckling"):
        if bt in ("truss", "arch"):
            next_spec.chord_b_m = round(min(1.80, max(0.75, (next_spec.chord_b_m or 0.68) + 0.12)), 2)
            next_spec.chord_tp_m = round(min(0.060, max(0.028, (next_spec.chord_tp_m or 0.026) + 0.006)), 3)
            next_spec.truss_h_m = round(next_spec.truss_h_m + 0.50, 2)
            msg = f"Upgraded Truss/Arch Box Chords to {int(next_spec.chord_b_m*1000)}×{int(next_spec.chord_tp_m*1000)} mm & Height {next_spec.truss_h_m:.2f} m"
            changes.append(msg)
            fix_events.append({"component": "Truss / Arch Buckling", "issue": _dem("truss_pm_buckling"), "fix": msg})

    if checks.get("modal_mass", {}).get("status") in ("WARN", "FAIL"):
        prev_m = int(getattr(next_spec, "eigv_modes", 42) or 42)
        next_spec.eigv_modes = min(96, prev_m + 28)
        msg = f"Increased Seismic Eigenvalue Modes from {prev_m} to {next_spec.eigv_modes} for ≥ 85% Mass Participation"
        changes.append(msg)
        fix_events.append({"component": "Seismic Modal Mass", "issue": _dem("modal_mass"), "fix": msg})

    if not changes:
        changes.append("Minor equilibrium / modal sensitivity refinement")
    return next_spec, "; ".join(changes), fix_events


def _build_stage1_sync_patch(init_s: BridgeSpec, final_s: BridgeSpec) -> dict[str, Any]:
    """Build exact Stage-1 `P` patch dictionary for any parameters auto-refined by Civil NX."""
    patch: dict[str, Any] = {}
    if abs(final_s.D_total_m - init_s.D_total_m) > 1e-3:
        patch["dAuto"] = False
        patch["Dman"] = round(final_s.D_total_m, 2)
    if final_s.bridge_type in ("truss",) and abs(final_s.truss_h_m - init_s.truss_h_m) > 1e-3:
        patch["dAuto"] = False
        patch["Dman"] = round(final_s.truss_h_m, 2)
    if abs(final_s.ds_m - init_s.ds_m) > 1e-3:
        patch["midasDsOv"] = round(final_s.ds_m, 3)
    if final_s.nG != init_s.nG and final_s.bridge_type in ("tbeam", "psci", "splate", "sbox"):
        patch["midasNgOv"] = int(final_s.nG)
    if abs(final_s.fy_mpa - init_s.fy_mpa) > 1.0:
        patch["steelGrade"] = "E450" if final_s.fy_mpa >= 440 else ("E410" if final_s.fy_mpa >= 400 else ("E250" if final_s.fy_mpa <= 260 else "E350"))
    if final_s.bridge_type in ("splate", "sbox") and (
        abs(final_s.tfb_m - init_s.tfb_m) > 5e-4
        or abs(final_s.tft_m - init_s.tft_m) > 5e-4
        or abs(final_s.bfb_m - init_s.bfb_m) > 1e-3
        or abs(final_s.tw_m - init_s.tw_m) > 5e-4
    ):
        patch["steelSecAuto"] = False
        patch["stWebThkMm"] = int(round(final_s.tw_m * 1000))
        patch["stTopFlgWMm"] = int(round(final_s.bft_m * 1000))
        patch["stTopFlgThkMm"] = int(round(final_s.tft_m * 1000))
        patch["stBotFlgWMm"] = int(round(final_s.bfb_m * 1000))
        patch["stBotFlgThkMm"] = int(round(final_s.tfb_m * 1000))
    if abs(final_s.fckG - init_s.fckG) > 0.5:
        patch["fckG"] = int(round(final_s.fckG))
    if abs(final_s.fckD - init_s.fckD) > 0.5:
        patch["fckD"] = int(round(final_s.fckD))
    if abs(final_s.fckS - init_s.fckS) > 0.5:
        patch["fckS"] = int(round(final_s.fckS))
    if abs(final_s.pier_col_dia_m - init_s.pier_col_dia_m) > 1e-3:
        patch["pColD"] = round(final_s.pier_col_dia_m, 2)
    if (
        final_s.pier_fnd_kind != init_s.pier_fnd_kind
        or final_s.pier_pile_n_trans != init_s.pier_pile_n_trans
        or abs(final_s.pier_pile_dia_m - init_s.pier_pile_dia_m) > 1e-3
        or abs(final_s.pier_pile_len_m - init_s.pier_pile_len_m) > 0.1
    ):
        if final_s.pier_fnd_kind == "pile":
            patch["foundPier"] = "pile12" if final_s.pier_pile_dia_m >= 1.15 else "pile10"
            patch["pfD"] = round(final_s.pier_pile_dia_m, 2)
            patch["pfN"] = int(final_s.pier_pile_n_long * final_s.pier_pile_n_trans)
            patch["pfLen"] = round(final_s.pier_pile_len_m, 1)
    if (
        final_s.abut_fnd_kind != init_s.abut_fnd_kind
        or final_s.abut_pile_n_trans != init_s.abut_pile_n_trans
        or abs(final_s.abut_pile_dia_m - init_s.abut_pile_dia_m) > 1e-3
        or abs(final_s.abut_pile_len_m - init_s.abut_pile_len_m) > 0.1
    ):
        if final_s.abut_fnd_kind == "pile":
            patch["foundAbut"] = "pile12" if final_s.abut_pile_dia_m >= 1.15 else "pile10"
            patch["afD"] = round(final_s.abut_pile_dia_m, 2)
            patch["afN"] = int(final_s.abut_pile_n_long * final_s.abut_pile_n_trans)
            patch["afLen"] = round(final_s.abut_pile_len_m, 1)
    return patch


def _compute_boq_reconciliation(spec: BridgeSpec, meta: dict[str, Any]) -> list[dict[str, Any]]:
    st2_steel = round(float(meta.get("computed_steel_mt", 0.0)), 2)
    st2_conc = round(float(meta.get("computed_conc_m3", 0.0)), 2)
    st2_str = round(float(meta.get("computed_strand_mt", 0.0)), 2)
    st2_brg = int(meta.get("n_bearings", 0))

    rows = [
        {"item": "Structural Steel (Superstructure)", "unit": "MT", "stage1_qty": round(spec.stage1_steel_mt, 2), "stage2_qty": st2_steel, "delta": round(st2_steel - spec.stage1_steel_mt, 2)},
        {"item": "Concrete Volume (Superstructure)", "unit": "m3", "stage1_qty": round(spec.stage1_conc_m3, 2), "stage2_qty": st2_conc, "delta": round(st2_conc - spec.stage1_conc_m3, 2)},
        {"item": "High-Tensile Prestressing Strand", "unit": "MT", "stage1_qty": round(spec.stage1_strand_mt, 2), "stage2_qty": st2_str, "delta": round(st2_str - spec.stage1_strand_mt, 2)},
        {"item": "Bearings (POT-PTFE / Elastomeric)", "unit": "Nos", "stage1_qty": st2_brg, "stage2_qty": st2_brg, "delta": 0},
    ]
    return rows


def _generate_engineering_commentary(spec: BridgeSpec, summary: dict[str, Any], gemini_key: str | None, use_ai: bool = False) -> str:
    """Economical Stage-2 engineering review: zero-token deterministic summary when all_pass=True; compact LLM review only on unresolved failures."""
    checks = summary.get("checks", [])
    n_pass = sum(1 for c in checks if c.get("status") == "PASS")
    base_txt = (
        f"MIDAS Civil NX 3D FEA verification completed for {spec.project_name} ({spec.bridge_type.upper()}, "
        f"Zone {spec.zone}, {spec.soil_key} soil, Skew {spec.skew_deg:.1f} deg, LL={spec.live_load_class}). "
        f"Governing ULS My = {summary.get('max_uls_My_kNm', {}).get('value', 'n/a')} kNm, "
        f"Live Load Deflection = {summary.get('max_ll_deflection_mm', 'n/a')} mm vs IRC limit {summary.get('deflection_limit_mm', 'n/a')} mm, "
        f"Fundamental Mode 1 = {summary.get('mode1_freq_hz', 'n/a')} Hz ({summary.get('mode1_period_s', 'n/a')} s). "
        f"Compliance: {n_pass}/{len(checks)} checks PASS — {'ALL IRC CHECKS SATISFIED' if summary.get('all_pass') else 'ACTION REQUIRED ON FLAGGED CHECKS'} (Worst D/C = {summary.get('worst_dc', 0.0)})."
    )
    # Zero-cost fast path whenever all checks pass (saves 100% LLM tokens on clean Civil NX runs!)
    if summary.get("all_pass") or not use_ai:
        return base_txt + " Ready for Stage-3 CIM/CAD deliverables and Stage-1 verified dimension sync."

    failed_only = [c for c in checks if c.get("status") != "PASS"]
    sys_p = (
        "As a Senior Indian Highway Bridge Reviewer (IRC:6, IRC:22, IRC:24, IRC:112, IRC:78, IRC:SP:114), "
        "write a concise 3-sentence practical fix note in plain language citing ONLY numbers in the telemetry."
    )
    usr_p = f"{base_txt}\nFlagged Checks: {json.dumps(failed_only)}"
    ds_txt = llm_provider.call_deepseek_text(sys_p, usr_p, max_tokens=400, timeout_s=25.0)
    if ds_txt:
        return ds_txt

    key = (gemini_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        return base_txt
    try:
        from google import genai
        client = genai.Client(api_key=key)
        resp = client.models.generate_content(model="gemini-2.5-flash", contents=f"{sys_p}\n\n{usr_p}")
        return (resp.text or "").strip() or base_txt
    except Exception:
        return base_txt


def _auto_apply_failing_rebar_fixes(cur_spec: BridgeSpec, summary: dict[str, Any]) -> list[dict[str, str]]:
    """K-245 (v6.88.0): When `auto_optimize=True` and `segment_ast_check` fails, apply passing rebar upgrades
    for every failing component (saving into the active user's scoped store) and return transparent `fix_events`."""
    seg_audit = summary.get("segment_ast_audit") if isinstance(summary.get("segment_ast_audit"), dict) else {}
    failing_comps = [
        c for c in (seg_audit.get("components") or [])
        if isinstance(c, dict) and not c.get("auto_winner_pass") and not c.get("all_pass")
    ]
    if not failing_comps:
        return []

    eco = summary.get("economical_rebar_optimization") if isinstance(summary.get("economical_rebar_optimization"), dict) else {}
    eco_by_pair: dict[tuple[str, str], dict[str, Any]] = {}
    for ec in (eco.get("components") or []):
        if isinstance(ec, dict):
            eco_by_pair[(str(ec.get("component_key") or ""), str(ec.get("studio_comp") or ""))] = ec

    fix_events: list[dict[str, str]] = []
    try:
        from app.rebar_auto_optimizer import apply_rebar_option
    except Exception:
        apply_rebar_option = None  # type: ignore[assignment]

    unresolved_keys: set[tuple[str, str]] = set()
    for fc in failing_comps:
        bk = str(fc.get("component_key") or "")
        sc = str(fc.get("studio_comp") or "")
        lbl = str(fc.get("label") or bk or sc)
        wdc = float(fc.get("worst_dc") or 0.0)
        n_bad = sum(1 for s in (fc.get("stations") or []) if s.get("status") != "PASS")
        ec = eco_by_pair.get((bk, sc))
        rec_opt = ec.get("recommended_option") if isinstance(ec, dict) else None
        if apply_rebar_option and isinstance(ec, dict) and bool(ec.get("all_pass")) and isinstance(rec_opt, dict) and rec_opt.get("layers"):
            try:
                apply_rebar_option({
                    "component": sc,
                    "bridge_component": bk,
                    "params": fc.get("params_used") or {},
                    "base_template_id": rec_opt.get("base_template_id") or ec.get("base_template_id"),
                    "base_template_name": rec_opt.get("base_template_name") or ec.get("winner_name"),
                    "name": rec_opt.get("name") or ec.get("winner_name"),
                    "code_ref": rec_opt.get("code_ref") or "IRC:112-2020",
                    "change_scope": rec_opt.get("change_scope") or ec.get("change_scope") or "Dia / Spacing",
                    "pattern": rec_opt.get("pattern"),
                    "cutRatio": rec_opt.get("cutRatio"),
                    "stirrupZone": rec_opt.get("stirrupZone"),
                    "layers": rec_opt.get("layers"),
                    "custom_spray_groups": rec_opt.get("custom_spray_groups") or [],
                    "worst_dc": rec_opt.get("worst_dc") if rec_opt.get("worst_dc") is not None else ec.get("worst_dc"),
                    "all_pass": True,
                    "tuned_changes": rec_opt.get("tuned_changes") or ec.get("tuned_changes") or [],
                    "source": "midas_nx_autocorrect",
                    "overwrite_manual_default": True,
                })
                tc_list = rec_opt.get("tuned_changes") or ec.get("tuned_changes") or []
                tc_txt = "; ".join(str(x) for x in tc_list[:3]) if tc_list else str(ec.get("winner_name") or ec.get("base_template_id") or "IRC:112 Passing Option")
                fix_events.append({
                    "component": f"{lbl} (Rebar Steel)",
                    "issue": f"Worst D/C = {wdc:.2f} ({n_bad} failing station{'s' if n_bad != 1 else ''})",
                    "fix": f"Upgraded Rebar → {tc_txt} (New D/C = {float(ec.get('worst_dc') or 0.0):.2f})",
                })
                continue
            except Exception:
                pass
        unresolved_keys.add((bk, sc))

    # Fallback: use Bar-by-Bar Steel Decision Engine for any remaining failing component(s)
    if unresolved_keys:
        try:
            from app.bar_steel_decision_engine import build_bridge_bar_decision_board, apply_bar_decisions
            st1_raw = getattr(cur_spec, "stage1_raw", None) if isinstance(getattr(cur_spec, "stage1_raw", None), dict) else {}
            board = build_bridge_bar_decision_board({
                "P": dict(st1_raw.get("P") or {}),
                "res": dict(st1_raw.get("res") or {}),
                "geometry_3d": dict(st1_raw.get("geometry_3d") or {}),
                "stage": "post_midas",
                "active_run": {"final_summary": summary, "final_spec": {"bridge_type": cur_spec.bridge_type}},
            })
            less_rows = [
                r for r in (board.get("rows") or [])
                if r.get("status") == "LESS" and r.get("proposed_action")
                and (str(r.get("bridge_component") or ""), str(r.get("component") or "")) in unresolved_keys
            ]
            if less_rows:
                apply_bar_decisions({"decisions": [
                    {
                        "component": r["component"],
                        "bridge_component": r["bridge_component"],
                        "template_id": r["template_id"],
                        "layer_id": r["layer_id"],
                        "mark": r["mark"],
                        "params_used": r.get("params_used") or {},
                        "proposed_action": r["proposed_action"],
                    }
                    for r in less_rows
                ]})
                marks_txt = ", ".join(f"{r.get('mark')} ({(r.get('proposed_action') or {}).get('change_label', 'upgraded')})" for r in less_rows[:4])
                fix_events.append({
                    "component": "Rebar Steel Bars (Bar Decision Auto-Fix)",
                    "issue": f"{len(less_rows)} deficient bar layer{'s' if len(less_rows) != 1 else ''}",
                    "fix": f"Applied bar upgrades → {marks_txt}",
                })
        except Exception:
            pass

    return fix_events


def execute_stage2_pipeline(
    payload: Stage1Payload,
    run_id: str | None = None,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run complete autonomous closed-loop Civil NX solve + Stage-3 CIM V210 pack."""
    opts = payload.options
    req_p_type = str((payload.P or {}).get("type") or "").strip().lower()
    spec = parse_stage1_to_spec(payload)
    if req_p_type and payload.source != "psc_detailed" and spec.bridge_type != req_p_type:
        raise RuntimeError(
            f"Stage-2 pre-flight assertion failed: requested P.type={req_p_type!r} but normalized spec.bridge_type={spec.bridge_type!r}"
        )
    rid = run_id or f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{spec.slug}_{uuid.uuid4().hex[:6]}"
    run_dir = RUNS_DIR / rid
    run_dir.mkdir(parents=True, exist_ok=True)

    logs: list[dict[str, Any]] = []
    iterations: list[dict[str, Any]] = []

    def emit(pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb({"progress_pct": pct, "message": msg, "logs": logs[-25:]})

    emit(6, "Step 1/5: Connecting to MIDAS Civil NX 2026...")
    all_fix_events: list[dict[str, str]] = []
    is_remote_cloud = (os.name != "nt") or (os.environ.get("DL_CLOUD_MODE", "").strip().lower() in ("1", "true", "yes"))
    midas_lock = _get_midas_lock_for_key(getattr(opts, "mapi_key_override", None))
    with midas_lock:
        mc = open_connector(opts)
        vinfo = mc.verify()
        if not vinfo.get("ok"):
            raise RuntimeError(
                "MIDAS Civil NX is not connected yet. Open MIDAS Civil NX → File → New Project → Apps → API → click Connect"
                + (" (and paste your MAPI-Key in '🔌 My MIDAS' at the top bar)." if is_remote_cloud else ".")
            )
        try:
            ver = mc.version(timeout=(6.0, 12.0)).get("VER", {})
        except Exception as exc:
            raise RuntimeError(
                "MIDAS Civil NX is Connected, but a popup dialog (like 'API Settings') is open or no project window is open. Click 'Close' on any Civil NX popup and open 'File → New Project', then retry."
            ) from exc

        final_meta: dict[str, Any] = {}
        final_summary: dict[str, Any] = {}
        cur_spec = spec

        for it in range(1, opts.max_iters + 1):
            model_lbl = (
                f"Complete 3D {cur_spec.bridge_type.upper()} Closed-Frame + Winkler Soil"
                if cur_spec.bridge_type == "boxb"
                else f"Complete 3D {cur_spec.bridge_type.upper()} Bridge (Superstructure + Piers/Towers + Solid Abutments + Piles < Scour)"
            )
            pass_tag = f"Verification Pass {it}" if opts.max_iters > 1 else "1-Pass Verification"
            emit(min(74, 16 + (it - 1) * 24), f"{pass_tag}: Sending {model_lbl} & IRC:6 loads to MIDAS Civil NX...")
            meta = build_bridge_model(mc, cur_spec, logs)
            inst_bt = str(meta.get("instantiated_bridge_type") or cur_spec.bridge_type).lower()
            if inst_bt != cur_spec.bridge_type:
                raise RuntimeError(
                    f"Stage-2 template dispatch mismatch: expected {cur_spec.bridge_type!r}, instantiated {inst_bt!r}"
                )

            mcb_path = run_dir / f"{cur_spec.slug}.mcb"
            mct_path = run_dir / f"{cur_spec.slug}.mct"
            remote_mcb = f"C:\\Users\\Public\\Documents\\DesignLine_{cur_spec.slug}.mcb" if is_remote_cloud else str(mcb_path)
            try:
                mc.save_as(remote_mcb)
                log_step(logs, "/doc/SAVEAS", True, 200, f"Pre-solve save -> {Path(remote_mcb).name}")
            except Exception as save_exc:
                log_step(logs, "/doc/SAVEAS", False, 0, f"Skipped remote save ({save_exc})")

            emit(min(78, 26 + (it - 1) * 24), f"{pass_tag}: Solving 3D FEA Matrix in MIDAS Civil NX...")
            mc.perform_analysis(timeout=(10, 300))
            log_step(logs, "/doc/ANAL", True, 200, f"Iteration {it} solver completed")

            emit(min(80, 34 + (it - 1) * 24), f"{pass_tag}: Evaluating Superstructure, Piers, Abutments & Piles per IRC:112 / IRC:78...")
            summary = extract_and_evaluate(mc, cur_spec, meta, logs)

            # K-245 (v6.88.0): When Auto-Resize/Auto-Correct is enabled and `segment_ast_check` (Rebar Steel) failed,
            # apply the passing rebar option into the user's scoped store and re-evaluate `segment_ast_check` on the live forces!
            if opts.auto_optimize and not summary["all_pass"]:
                seg_chk_now = next((c for c in (summary.get("checks") or []) if c.get("id") == "segment_ast_check"), None)
                if seg_chk_now and seg_chk_now.get("status") == "FAIL":
                    steel_fix_evts = _auto_apply_failing_rebar_fixes(cur_spec, summary)
                    if steel_fix_evts:
                        all_fix_events.extend(steel_fix_evts)
                        summary["checks"] = [c for c in (summary.get("checks") or []) if c.get("id") != "segment_ast_check"]
                        from app.segment_ast_checker import evaluate_civil_nx_segment_ast
                        evaluate_civil_nx_segment_ast(mc, cur_spec, meta, summary, summary["checks"])
                        summary["all_pass"] = all(c.get("status") == "PASS" for c in summary["checks"])
                        summary["worst_dc"] = round(max((float(c.get("dc") or 0.0) for c in summary["checks"]), default=0.0), 3)
                        log_step(logs, "OPTIMIZER_REBAR", True, 200, "; ".join(f"{e['component']}: {e['fix']}" for e in steel_fix_evts))

            final_meta = meta
            final_summary = summary

            if summary["all_pass"] or not opts.auto_optimize or it == opts.max_iters:
                action = "All Checks Passed (Converged)" if summary["all_pass"] else "Completed Verification"
                iterations.append({
                    "iteration": it,
                    "D_total_m": cur_spec.D_total_m,
                    "worst_dc": summary["worst_dc"],
                    "all_pass": summary["all_pass"],
                    "action_taken": action,
                    "checks": summary["checks"],
                })
                break

            next_spec, rationale, fix_evts = _refine_spec_for_failures(cur_spec, summary)
            # Zero-change convergence guard: never re-run identical FEA model if member bounds are already reached!
            if not fix_evts or next_spec == cur_spec:
                iterations.append({
                    "iteration": it,
                    "D_total_m": cur_spec.D_total_m,
                    "worst_dc": summary["worst_dc"],
                    "all_pass": summary["all_pass"],
                    "action_taken": "Converged (No further section change applicable)",
                    "checks": summary["checks"],
                })
                break
            all_fix_events.extend(fix_evts)
            iterations.append({
                "iteration": it,
                "D_total_m": cur_spec.D_total_m,
                "worst_dc": summary["worst_dc"],
                "all_pass": False,
                "action_taken": f"Auto-Fixed for Round {it + 1}: {rationale}",
                "fix_events": fix_evts,
                "checks": summary["checks"],
            })
            log_step(logs, "OPTIMIZER", True, 200, rationale)
            cur_spec = next_spec

        # Final post-analysis save + .mct export + viewport JPG captures
        try:
            remote_mcb = f"C:\\Users\\Public\\Documents\\DesignLine_{cur_spec.slug}.mcb" if is_remote_cloud else str(mcb_path)
            mc.save_as(remote_mcb)
            if not is_remote_cloud:
                mc.export_mct(str(mct_path))
                log_step(logs, "/doc/EXPORTMXT", True, 200, f"Exported {mct_path.name}")
        except Exception as exp_exc:
            log_step(logs, "/doc/EXPORTMXT", False, 0, f"Skipped remote file export ({exp_exc})")

        emit(82, "Step 5/5: Capturing 3D Model, Bending Moment & Deflection Views from MIDAS Civil NX...")
        captures = capture_standard_views(mc, cur_spec, run_dir, logs, model_meta=final_meta) if opts.capture_views else []

    emit(90, "Preparing Engineering Summary, Verified Rebar Schedule & Deliverable Files...")
    boq_rows = _compute_boq_reconciliation(cur_spec, final_meta)
    cim_pack = (
        build_cim_pack(cur_spec, run_dir / "cim_v210_pack", final_summary, mct_path, boq_rows)
        if opts.auto_cim_pack
        else {}
    )
    ai_comment = _generate_engineering_commentary(cur_spec, final_summary, opts.gemini_api_key, use_ai=bool(opts.use_ai_advisor)) if opts.use_ai_advisor else ""
    stage1_patch = _build_stage1_sync_patch(spec, cur_spec)
    resolved_model = {
        "bridge_type": cur_spec.bridge_type,
        "total_length_m": round(float(cur_spec.L_eff_m), 3),
        "n_spans": len(cur_spec.span_lengths_m),
        "span_lengths_m": [round(float(x), 3) for x in cur_spec.span_lengths_m],
        "deck_width_m": round(float(cur_spec.deck_width_m), 3),
        "D_total_m": round(float(cur_spec.D_total_m), 3),
        "pier_type": cur_spec.pier_type,
        "skew_deg": round(float(cur_spec.skew_deg), 2),
        "superstructure_material": (
            f"Structural Steel E{int(cur_spec.fy_mpa)} + M{int(cur_spec.fckD)} Deck"
            if cur_spec.bridge_type in ("splate", "sbox", "truss", "arch")
            else f"Concrete M{int(cur_spec.fckG)} ({'PSC Post-Tensioned' if cur_spec.bridge_type in ('box', 'psci', 'extra') else 'RCC'})"
        ),
    }
    final_summary["resolved_model"] = resolved_model
    final_summary["fix_events"] = all_fix_events
    final_summary["recommended_stage1_patch"] = stage1_patch

    run_result: dict[str, Any] = {
        "run_id": rid,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "civil_nx_version": ver,
        "resolved_model": resolved_model,
        "initial_spec": asdict(spec),
        "final_spec": asdict(cur_spec),
        "final_summary": final_summary,
        "fix_events": all_fix_events,
        "recommended_stage1_patch": stage1_patch,
        "iterations": iterations,
        "boq_reconciliation": boq_rows,
        "captures": captures,
        "mcb_path": str(mcb_path),
        "mct_path": str(mct_path),
        "mcb_available": mcb_path.is_file(),
        "mct_available": mct_path.is_file(),
        "remote_mcb_path": (f"C:\\Users\\Public\\Documents\\DesignLine_{cur_spec.slug}.mcb" if is_remote_cloud else ""),
        "cim_pack": cim_pack,
        "ai_commentary": ai_comment,
        "api_logs": logs,
    }
    report_html = write_irc_calculation_report(run_dir, run_result)
    run_result["report_html_path"] = str(report_html)

    summary_json = run_dir / "run_summary.json"
    summary_json.write_text(json.dumps(run_result, indent=2, ensure_ascii=False), encoding="utf-8")
    emit(100, f"Completed MIDAS Civil NX Verification for {cur_spec.project_name}!")
    return run_result
