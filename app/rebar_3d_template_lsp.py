# -*- coding: utf-8 -*-
"""Pure 3D Component Concrete Shape + 3D Rebar Arrangement AutoLISP Engine (`K-160`, `v6.51.0`).

Format: `DL-3D-TEMPLATE-LSP-2.0` (100% Pure 3D `1:1 mm` ModelSpace `(X, Y, Z)` — ZERO 2D Paper Sheets!)

Every exported `.lsp` file is a complete, self-contained 3D CAD & App Round-Trip Template containing:
  1. `*DL_META*`     — Template identity, component key, material grades, cover, pattern & zoning.
  2. `*DL_PARAMS*`   — Exact parametric concrete dimensions (incl. SUB01 abutment & sloped raft params).
  3. `*DL_SHAPE_3D*` — Explicit 3D Concrete Component Shape Solids (`BOX`, `EXTRUDE_Y`, `EXTRUDE_X`,
                       `CYLINDER`, `ANNULAR_CYL`) in `1:1 mm` `(X, Y, Z)` with `Z = UP`.
  4. `*DL_BARS*`     — Layer-level rebar schedule summary (mark, role, dia, spacing/count, shape, color).
  5. `*DL_SPRAY_3D*` — Exact 3D Rebar `Bar Line + Array Path + Gap` definitions for 100% lossless
                       round-trip re-import & parametric re-spraying onto any bridge span/width.
  6. Executable AutoCAD 3D Program (`c:DL3D` + `c:<COMP>3D`):
       - Draws every 3D concrete solid on `CONC_3D_*` layers via native `3DFACE` + `3DPOLY` edges.
       - Draws every evaluated 3D rebar cage bar on `REBAR_3D_<MARK>_T<DIA>` layers via `3DPOLY`.
       - Switches to SW Isometric 3D view (`_.-VIEW _SWISO` + `_.ZOOM _E`).
"""
from __future__ import annotations

import math
import re
import uuid
from typing import Any

from app.rebar_builtin_catalog import COMPONENT_DEFAULT_PARAMS, get_default_builtin_for_component
from app.rebar_spec_v2 import STUDIO_TO_BRIDGE_KEY, nearest_dia, normalize_shape
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d

# Map hex rebar colors to AutoCAD ACI color index
_HEX_TO_ACI: list[tuple[tuple[int, int, int], int]] = [
    ((239, 68, 68), 1),    # Red
    ((220, 38, 38), 1),    # Dark Red
    ((225, 29, 72), 1),    # Crimson
    ((245, 158, 11), 40),  # Amber
    ((234, 179, 8), 2),    # Yellow
    ((249, 115, 22), 30),  # Orange
    ((16, 185, 129), 3),   # Green
    ((132, 204, 22), 92),  # Lime
    ((20, 184, 166), 4),   # Teal/Cyan
    ((6, 182, 212), 4),    # Cyan
    ((14, 165, 233), 140), # Sky
    ((59, 130, 246), 5),   # Blue
    ((37, 99, 235), 5),    # Royal Blue
    ((139, 92, 246), 200), # Violet
    ((168, 85, 247), 200), # Purple
    ((217, 70, 239), 6),   # Magenta (PT Tendons)
    ((236, 72, 153), 6),   # Pink/Magenta
]


def _hex_to_aci(hex_col: str, fallback: int = 1) -> int:
    s = str(hex_col or "").strip().lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return fallback
    best_aci, best_d = fallback, 10**9
    for (cr, cg, cb), aci in _HEX_TO_ACI:
        d = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if d < best_d:
            best_d, best_aci = d, aci
    return best_aci


def _lsp_str(val: Any) -> str:
    s = str(val if val is not None else "")
    s = s.replace("\\", "\\\\").replace('"', "'").replace("\r", " ").replace("\n", " ")
    return f'"{s}"'


def _lsp_num(val: Any) -> str:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return "0.0"
    if abs(f - round(f)) < 1e-4:
        return str(int(round(f)))
    return f"{f:.3f}".rstrip("0").rstrip(".")


def _clean_layer_token(txt: str) -> str:
    t = re.sub(r"[^A-Za-z0-9_]+", "_", str(txt or "BAR").upper()).strip("_")
    return t[:24] or "BAR"


# =============================================================================
# 1. PARAMETRIC 3D CONCRETE COMPONENT SHAPE SOLIDS (ALL 13 BRIDGE COMPONENTS)
# =============================================================================
def _box(part: str, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, aci: int = 3) -> dict[str, Any]:
    return {
        "type": "BOX",
        "part": part,
        "layer": f"CONC_3D_{_clean_layer_token(part)}",
        "aci": aci,
        "x0": round(float(x0), 1), "y0": round(float(y0), 1), "z0": round(float(z0), 1),
        "x1": round(float(x1), 1), "y1": round(float(y1), 1), "z1": round(float(z1), 1),
    }


def _extrude_y(part: str, profile_xz: list[list[float]], y0: float, y1: float, aci: int = 3) -> dict[str, Any]:
    return {
        "type": "EXTRUDE_Y",
        "part": part,
        "layer": f"CONC_3D_{_clean_layer_token(part)}",
        "aci": aci,
        "y0": round(float(y0), 1),
        "y1": round(float(y1), 1),
        "profile": [[round(float(a), 1), round(float(b), 1)] for a, b in profile_xz],
    }


def _extrude_x(part: str, profile_yz: list[list[float]], x0: float, x1: float, aci: int = 3) -> dict[str, Any]:
    return {
        "type": "EXTRUDE_X",
        "part": part,
        "layer": f"CONC_3D_{_clean_layer_token(part)}",
        "aci": aci,
        "x0": round(float(x0), 1),
        "x1": round(float(x1), 1),
        "profile": [[round(float(a), 1), round(float(b), 1)] for a, b in profile_yz],
    }


def _extrude_z(part: str, profile_xy: list[list[float]], z0: float, z1: float, aci: int = 3) -> dict[str, Any]:
    return {
        "type": "EXTRUDE_Z",
        "part": part,
        "layer": f"CONC_3D_{_clean_layer_token(part)}",
        "aci": aci,
        "z0": round(float(z0), 1),
        "z1": round(float(z1), 1),
        "profile": [[round(float(a), 1), round(float(b), 1)] for a, b in profile_xy],
    }


def _cylinder(part: str, cx: float, cy: float, z0: float, z1: float, radius: float, segs: int = 24, aci: int = 3) -> dict[str, Any]:
    return {
        "type": "CYLINDER",
        "part": part,
        "layer": f"CONC_3D_{_clean_layer_token(part)}",
        "aci": aci,
        "cx": round(float(cx), 1), "cy": round(float(cy), 1),
        "z0": round(float(z0), 1), "z1": round(float(z1), 1),
        "radius": round(float(radius), 1), "segs": int(segs),
    }


def _annular_cyl(part: str, cx: float, cy: float, z0: float, z1: float, r_out: float, r_in: float, segs: int = 28, aci: int = 3) -> dict[str, Any]:
    return {
        "type": "ANNULAR_CYL",
        "part": part,
        "layer": f"CONC_3D_{_clean_layer_token(part)}",
        "aci": aci,
        "cx": round(float(cx), 1), "cy": round(float(cy), 1),
        "z0": round(float(z0), 1), "z1": round(float(z1), 1),
        "r_out": round(float(r_out), 1), "r_in": round(float(r_in), 1), "segs": int(segs),
    }


def _crash_barrier_solids(deck_w: float, span_y: float, z_top: float, cb_w: float = 450.0, cb_h: float = 950.0) -> list[dict[str, Any]]:
    solids: list[dict[str, Any]] = []
    hw = 0.5 * deck_w
    for idx, side in enumerate((-1.0, +1.0), 1):
        # IRC:5 New Jersey profile in XZ plane
        x_out = side * hw
        x_in = side * (hw - cb_w)
        x_top_in = side * (hw - 0.38 * cb_w)
        x_kn = side * (hw - 0.52 * cb_w)
        x_toe = side * (hw - cb_w)
        prof = [
            [x_out, z_top],
            [x_out, z_top + cb_h],
            [x_top_in, z_top + cb_h],
            [x_kn, z_top + 325.0],
            [x_toe, z_top + 75.0],
            [x_toe, z_top],
        ]
        if side < 0:
            prof.reverse()
        solids.append(_extrude_y(f"CRASH_BARRIER_{idx}", prof, -0.5 * span_y, 0.5 * span_y, aci=8))
    return solids


def build_component_3d_concrete_solids(cid: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Build exact 1:1 mm 3D concrete solids (`Z = UP`) matching the 3D Rebar Studio & 15-sheet reference PDFs."""
    c = str(cid or "abutment").strip().lower()
    p = dict(COMPONENT_DEFAULT_PARAMS.get(c, {}))
    if params:
        p.update(params)

    solids: list[dict[str, Any]] = []

    if c == "abutment":
        L = float(p.get("abL", 8400))
        H = float(p.get("abH", 3643))
        T = float(p.get("abT", 1000))
        has_sub01 = bool(p.get("hasSub01Details", True))
        cap_h = float(p.get("capH", 600 if has_sub01 else 900))
        dw_h = float(p.get("dirtWallH", 2520 if has_sub01 else 1800))
        dw_t = float(p.get("dirtWallT", 300 if has_sub01 else 350))
        corb_b = float(p.get("corbB", 900 if has_sub01 else 420))
        front_p = float(p.get("frontProj", 100 if has_sub01 else 150))
        hx = 0.5 * T
        hy = 0.5 * L
        x_cap_back = -hx - corb_b
        x_cap_front = +hx + front_p
        x_dw_front = x_cap_back + dw_t
        z_cap1 = H + cap_h
        z_dw1 = z_cap1 + dw_h
        # Strictly convex closed 3D solids (ZERO concave diagonal webbing in AutoCAD!)
        solids.append(_box("ABUT_SHAFT", -hx, -hy, 0.0, +hx, +hy, H, aci=3))
        solids.append(_box("ABUT_CAP", x_cap_back, -hy, H, x_cap_front, +hy, z_cap1, aci=3))
        solids.append(_box("DIRT_WALL", x_cap_back, -hy, z_cap1, x_dw_front, +hy, z_dw1, aci=3))
        # Approach-Slab 300x300 Bracket + 300 45-deg haunch on earth face (-X)
        solids.append(_extrude_y(
            "APPROACH_BRACKET",
            [[x_cap_back, z_dw1 - 900.0], [x_cap_back - 300.0, z_dw1 - 600.0], [x_cap_back - 300.0, z_dw1 - 300.0], [x_cap_back, z_dw1 - 300.0]],
            -hy, +hy, aci=3,
        ))
        if has_sub01:
            rw_l = float(p.get("returnWallL", 9000))
            rw_top_t = float(p.get("rwTopT", 450))
            rw_bot_t = float(p.get("rwBotT", 850))
            rw_h = z_dw1
            t_cap = rw_bot_t + (rw_top_t - rw_bot_t) * (H / max(1.0, rw_h))
            y_in_cap = max(200.0, hy - t_cap)
            rear_hx = min(570.0, max(150.0, corb_b - dw_t))
            # SUB01 SECTION A-A: 570 x 600 sloped rear under-cap haunch
            solids.append(_extrude_y(
                "ABUT_CAP_REAR_HAUNCH",
                [[-hx, H - 600.0], [-hx - rear_hx, H], [-hx, H]],
                -y_in_cap, +y_in_cap, aci=3,
            ))
            # 3 Bearing Pedestals (210/285/210 concrete) + 3 Live-Typed Bearings (POT-PTFE / Elastomeric / Spherical) = 350/425/350 mm
            sp_g = min(3000.0, (L - 2000.0) / 2.0)
            x_brg = x_cap_front - 650.0
            brg_raw = str(p.get("brgType") or "auto").lower()
            brg_kind = "elastomeric" if brg_raw == "elastomeric" else ("spherical" if brg_raw == "spherical" else "pot_ptfe")
            brg_h = 80.0 if brg_kind == "elastomeric" else (190.0 if brg_kind == "spherical" else 140.0)
            for i, (y_ped, h_tot) in enumerate(((-sp_g, 350.0), (0.0, 425.0), (+sp_g, 350.0)), 1):
                hp_c = max(150.0, h_tot - brg_h)
                z_pt = z_cap1 + hp_c
                solids.append(_box(f"BEARING_PEDESTAL_{i}", x_brg - 450.0, y_ped - 450.0, z_cap1, x_brg + 450.0, y_ped + 450.0, z_pt, aci=4))
                if brg_kind == "elastomeric":
                    solids.append(_box(f"BEARING_ELASTO_{i}", x_brg - 250.0, y_ped - 170.0, z_pt, x_brg + 250.0, y_ped + 170.0, z_pt + brg_h, aci=8))
                elif brg_kind == "spherical":
                    solids.append(_box(f"BEARING_SPH_BOT_{i}", x_brg - 340.0, y_ped - 340.0, z_pt, x_brg + 340.0, y_ped + 340.0, z_pt + 35.0, aci=8))
                    solids.append(_cylinder(f"BEARING_SPH_DOME_{i}", x_brg, y_ped, z_pt + 35.0, z_pt + brg_h - 35.0, 270.0, segs=24, aci=40))
                    solids.append(_box(f"BEARING_SPH_TOP_{i}", x_brg - 340.0, y_ped - 340.0, z_pt + brg_h - 35.0, x_brg + 340.0, y_ped + 340.0, z_pt + brg_h, aci=8))
                else:
                    solids.append(_box(f"BEARING_POT_BOT_{i}", x_brg - 300.0, y_ped - 300.0, z_pt, x_brg + 300.0, y_ped + 300.0, z_pt + 30.0, aci=8))
                    solids.append(_cylinder(f"BEARING_POT_DRUM_{i}", x_brg, y_ped, z_pt + 30.0, z_pt + brg_h - 30.0, 250.0, segs=22, aci=9))
                    solids.append(_box(f"BEARING_POT_TOP_{i}", x_brg - 300.0, y_ped - 300.0, z_pt + brg_h - 30.0, x_brg + 300.0, y_ped + 300.0, z_pt + brg_h, aci=8))
            # 2 Longitudinal Seismic Stoppers (520x750x1200) at Y = +-1500 flush against Dirt Wall + 14mm Elastomer Pad + Flat Jacking Zones
            for i, y_ls in enumerate((-0.5 * sp_g, +0.5 * sp_g), 1):
                solids.append(_box(f"SEISMIC_STOPPER_LONG_{i}", x_dw_front, y_ls - 375.0, z_cap1, x_dw_front + 520.0, y_ls + 375.0, z_cap1 + 1200.0, aci=40))
                solids.append(_box(f"ELASTOMER_LONG_{i}", x_dw_front + 520.0, y_ls - 345.0, z_cap1 + 1037.0, x_dw_front + 534.0, y_ls + 345.0, z_cap1 + 1175.0, aci=1))
                solids.append(_box(f"JACKING_PAD_ZONE_{i}", x_brg - 225.0, y_ls - 225.0, z_cap1, x_brg + 225.0, y_ls + 225.0, z_cap1 + 10.0, aci=6))
            # 2 Transverse Seismic Stoppers (800(X) x 700(Y) x 550(H)) at BOTH OUTER CAP ENDS + 14mm Inner Elastomer Pad
            for i, side in enumerate((-1.0, +1.0), 1):
                y_ts0 = min(side * hy, side * (hy - 700.0))
                y_ts1 = max(side * hy, side * (hy - 700.0))
                solids.append(_box(f"SEISMIC_STOPPER_TRANS_{i}", x_brg - 400.0, y_ts0, z_cap1, x_brg + 400.0, y_ts1, z_cap1 + 550.0, aci=2))
                y_imp = side * (hy - 700.0)
                solids.append(_box(f"ELASTOMER_TRANS_{i}", x_brg - 370.0, min(y_imp, y_imp - side * 14.0), z_cap1 + 387.0, x_brg + 370.0, max(y_imp, y_imp - side * 14.0), z_cap1 + 525.0, aci=1))
            # 2 Monolithic Tapered Return Walls (ZERO gap to Shaft earth face -hx) + 300x300 Corner Haunches
            for i, side in enumerate((-1.0, +1.0), 1):
                y_out = side * hy
                y_in_b = side * (hy - rw_bot_t)
                y_in_t = side * (hy - rw_top_t)
                y_in_c = side * (hy - t_cap)
                prof_main = [[y_out, 0.0], [y_in_b, 0.0], [y_in_t, rw_h], [y_out, rw_h]]
                prof_conn = [[y_out, 0.0], [y_in_b, 0.0], [y_in_c, H], [y_out, H]]
                prof_h = [[-hx, y_in_b], [-hx - 300.0, y_in_b], [-hx, y_in_b - side * 300.0]]
                if side < 0:
                    prof_main.reverse()
                    prof_conn.reverse()
                    prof_h.reverse()
                solids.append(_extrude_x(f"RETURN_WALL_{i}", prof_main, -hx - rw_l, x_cap_back, aci=9))
                solids.append(_extrude_x(f"RETURN_WALL_{i}_SHAFT_CONN", prof_conn, x_cap_back, -hx, aci=9))
                solids.append(_extrude_z(f"CORNER_HAUNCH_{i}", prof_h, 0.0, H, aci=9))
        return solids

    if c == "open_footing":
        fx = float(p.get("ftX", 12500))
        fy = float(p.get("ftY", 8400))
        fd = float(p.get("ftD", 2000))
        is_sloped = bool(p.get("isSlopedRaft", True))
        if is_sloped:
            ed = float(p.get("edgeD", 1000))
            toe_l = float(p.get("toeL", 2500))
            stem_t = float(p.get("stemT", 1000))
            x_st0 = -0.5 * fx + toe_l
            x_st1 = x_st0 + stem_t
            prof_xz = [
                [-0.5 * fx, 0.0],
                [+0.5 * fx, 0.0],
                [+0.5 * fx, ed],
                [x_st1, fd],
                [x_st0, fd],
                [-0.5 * fx, ed],
            ]
            solids.append(_extrude_y("SLOPED_RAFT_FOOTING", prof_xz, -0.5 * fy, 0.5 * fy, aci=3))
            solids.append(_box("PCC_LEVELING_COURSE", -0.5 * fx - 150.0, -0.5 * fy - 150.0, -100.0, 0.5 * fx + 150.0, 0.5 * fy + 150.0, 0.0, aci=8))
            solids.append(_box("ABUTMENT_STEM_STUB", x_st0, -0.5 * fy, fd, x_st1, 0.5 * fy, fd + 650.0, aci=9))
        else:
            solids.append(_box("OPEN_FOOTING_PAD", -0.5 * fx, -0.5 * fy, 0.0, 0.5 * fx, 0.5 * fy, fd, aci=3))
            ped_x, ped_y = min(1400.0, 0.35 * fx), min(1400.0, 0.35 * fy)
            solids.append(_box("PIER_PEDESTAL_STUB", -0.5 * ped_x, -0.5 * ped_y, fd, 0.5 * ped_x, 0.5 * ped_y, fd + 550.0, aci=9))
        return solids

    if c == "psci_girder":
        W = float(p.get("deckW", 8400))
        L = float(p.get("span", 44500))
        D = float(p.get("girderD", 3020))
        st = float(p.get("slabT", 220))
        wb = float(p.get("webB", 300))
        bw = float(p.get("bulbW", 900))
        tfw = float(p.get("topFlangeW", 1000))
        ebl = float(p.get("endBlockL", 2300))
        nG = max(2, int(p.get("nGirders", 3)))
        pre_h = max(800.0, D - st)
        sp_g = (W - 2400.0) / max(1, nG - 1) if nG > 1 else 0.0
        g_xs = [(-0.5 * (nG - 1) * sp_g + i * sp_g) for i in range(nG)]
        for i, gx in enumerate(g_xs, 1):
            # Solid end-blocks at both ends (bw wide x pre_h tall)
            solids.append(_box(f"GIRDER_{i}_ENDBLOCK_L", gx - 0.5 * bw, -0.5 * L, 0.0, gx + 0.5 * bw, -0.5 * L + ebl, pre_h, aci=3))
            solids.append(_box(f"GIRDER_{i}_ENDBLOCK_R", gx - 0.5 * bw, 0.5 * L - ebl, 0.0, gx + 0.5 * bw, 0.5 * L, pre_h, aci=3))
            # Midspan I-Girder extruded profile
            bh = min(400.0, 0.16 * pre_h)
            bh_tap = min(300.0, 0.12 * pre_h)
            tf_h = min(150.0, 0.07 * pre_h)
            tf_tap = min(150.0, 0.07 * pre_h)
            prof_i = [
                [gx - 0.5 * bw, 0.0],
                [gx + 0.5 * bw, 0.0],
                [gx + 0.5 * bw, bh],
                [gx + 0.5 * wb, bh + bh_tap],
                [gx + 0.5 * wb, pre_h - tf_h - tf_tap],
                [gx + 0.5 * tfw, pre_h - tf_h],
                [gx + 0.5 * tfw, pre_h],
                [gx - 0.5 * tfw, pre_h],
                [gx - 0.5 * tfw, pre_h - tf_h],
                [gx - 0.5 * wb, pre_h - tf_h - tf_tap],
                [gx - 0.5 * wb, bh + bh_tap],
                [gx - 0.5 * bw, bh],
            ]
            solids.append(_extrude_y(f"GIRDER_{i}_MAIN_I", prof_i, -0.5 * L + ebl, 0.5 * L - ebl, aci=3))
        solids.append(_box("COMPOSITE_DECK_SLAB", -0.5 * W, -0.5 * L, pre_h, 0.5 * W, 0.5 * L, D, aci=4))
        solids.extend(_crash_barrier_solids(W, L, D, float(p.get("cbW", 450)), float(p.get("cbH", 950))))
        return solids

    if c == "tbeam_3g":
        W = float(p.get("deckW", 8500))
        L = float(p.get("span", 18000))
        D = float(p.get("girderD", 1600))
        st = float(p.get("slabT", 225))
        wb = float(p.get("webB", 400))
        nG = max(2, int(p.get("nGirders", 3)))
        sp_g = (W - 1600.0) / max(1, nG - 1) if nG > 1 else 0.0
        for i in range(nG):
            gx = -0.5 * (nG - 1) * sp_g + i * sp_g
            solids.append(_box(f"TBEAM_WEB_{i+1}", gx - 0.5 * wb, -0.5 * L, 0.0, gx + 0.5 * wb, 0.5 * L, D - st, aci=3))
        solids.append(_box("DECK_SLAB", -0.5 * W, -0.5 * L, D - st, 0.5 * W, 0.5 * L, D, aci=4))
        solids.extend(_crash_barrier_solids(W, L, D, float(p.get("cbW", 450)), float(p.get("cbH", 950))))
        return solids

    if c == "psc_box_1cell":
        W = float(p.get("deckW", 10500))
        L = float(p.get("span", 35000))
        D = float(p.get("boxD", 2100))
        bw_bot = float(p.get("botW", 5200))
        wt = float(p.get("webT", 420))
        tt = float(p.get("topT", 260))
        bt = float(p.get("botT", 260))
        solids.append(_box("BOX_BOTTOM_SLAB", -0.5 * bw_bot, -0.5 * L, 0.0, 0.5 * bw_bot, 0.5 * L, bt, aci=3))
        solids.append(_box("BOX_WEB_LEFT", -0.5 * bw_bot, -0.5 * L, bt, -0.5 * bw_bot + wt, 0.5 * L, D - tt, aci=3))
        solids.append(_box("BOX_WEB_RIGHT", 0.5 * bw_bot - wt, -0.5 * L, bt, 0.5 * bw_bot, 0.5 * L, D - tt, aci=3))
        solids.append(_box("BOX_TOP_DECK", -0.5 * W, -0.5 * L, D - tt, 0.5 * W, 0.5 * L, D, aci=4))
        solids.extend(_crash_barrier_solids(W, L, D, float(p.get("cbW", 450)), float(p.get("cbH", 950))))
        return solids

    if c == "solid_slab":
        W = float(p.get("slW", 8400))
        L = float(p.get("slL", 10000))
        D = float(p.get("slD", 220))
        solids.append(_box("DECK_SOLID_SLAB", -0.5 * W, -0.5 * L, 0.0, 0.5 * W, 0.5 * L, D, aci=3))
        solids.extend(_crash_barrier_solids(W, L, D, float(p.get("cbW", 450)), float(p.get("cbH", 950))))
        return solids

    if c == "cross_girder":
        cl = float(p.get("cgL", 6200))
        cd = float(p.get("cgD", 1350))
        cw = float(p.get("cgW", 400))
        st = min(240.0, max(200.0, 0.17 * cd))
        solids.append(_box("CROSS_GIRDER_WEB", -0.5 * cl, -0.5 * cw, 0.0, 0.5 * cl, 0.5 * cw, cd - st, aci=3))
        solids.append(_box("MONOLITHIC_DECK_STRIP", -0.5 * cl - 600.0, -0.5 * cw - 320.0, cd - st, 0.5 * cl + 600.0, 0.5 * cw + 550.0, cd, aci=4))
        for i, sx in enumerate((-0.28 * cl, +0.28 * cl), 1):
            solids.append(_box(f"JACK_PAD_{i}", sx - 325.0, -0.5 * cw, -100.0, sx + 325.0, 0.5 * cw, 0.0, aci=40))
        return solids

    if c == "box_2cell":
        cw = float(p.get("cellW", 4000))
        ch = float(p.get("cellH", 3500))
        wt = float(p.get("wallT", 450))
        bl = float(p.get("barrel", 12000))
        tw, th = 2.0 * cw + 3.0 * wt, ch + 2.0 * wt
        solids.append(_box("BOX_BOT_RAFT", -0.5 * tw, -0.5 * bl, 0.0, 0.5 * tw, 0.5 * bl, wt, aci=3))
        solids.append(_box("BOX_TOP_SLAB", -0.5 * tw, -0.5 * bl, th - wt, 0.5 * tw, 0.5 * bl, th, aci=3))
        for name, x0 in (("OUTER_WALL_L", -0.5 * tw), ("CENTER_WALL", -0.5 * wt), ("OUTER_WALL_R", 0.5 * tw - wt)):
            solids.append(_box(name, x0, -0.5 * bl, wt, x0 + wt, 0.5 * bl, th - wt, aci=4))
        return solids

    if c == "pier_cap":
        L = float(p.get("capL", 8500))
        W = float(p.get("capW", 2100))
        D = float(p.get("capD", 1600))
        step_h = max(0.0, float(p.get("capStepH", 0) or 0))
        is_stepped = step_h > 10.0
        is_left_step = str(p.get("stepSide") or "right").strip().lower() == "left"
        d_high = D + (step_h if is_stepped else 0.0)
        d_left = d_high if is_left_step else D
        d_right = D if is_left_step else d_high
        ped_hl = max(120.0, float(p.get("pedHL", 250) or 250))
        ped_hr = max(120.0, float(p.get("pedHR", 250) or 250))
        twin_off = max(0.0, float(p.get("pierTwinOff", 0) or 0))
        d_tip = max(750.0, 0.52 * D)
        root_h = 0.22 * L
        n_ped = 4 if L >= 7500.0 else 3
        sp_p = (L - 1500.0) / max(1, n_ped - 1)
        if is_stepped:
            prof_l = [[-root_h, 0.0], [+root_h, 0.0], [+0.5 * L, D - d_tip], [+0.5 * L, d_left], [-0.5 * L, d_left], [-0.5 * L, D - d_tip]]
            prof_r = [[-root_h, 0.0], [+root_h, 0.0], [+0.5 * L, D - d_tip], [+0.5 * L, d_right], [-0.5 * L, d_right], [-0.5 * L, D - d_tip]]
            solids.append(_extrude_y("STEPPED_PIER_CAP_L", prof_l, -0.5 * W, 0.0, aci=3))
            solids.append(_extrude_y("STEPPED_PIER_CAP_R", prof_r, 0.0, 0.5 * W, aci=3))
            ped_y = min(600.0, max(280.0, 0.44 * W - 120.0))
            eff_twin = twin_off if twin_off > 50.0 else min(0.28 * W, max(350.0, 0.25 * W))
            eff_twin = min(eff_twin, max(0.5 * ped_y + 40.0, 0.5 * W - 0.5 * ped_y - 60.0))
            for i in range(n_ped):
                px = -0.5 * (n_ped - 1) * sp_p + i * sp_p
                solids.append(_box(f"BEARING_PEDESTAL_L_{i+1}", px - 325.0, -eff_twin - 0.5 * ped_y, d_left, px + 325.0, -eff_twin + 0.5 * ped_y, d_left + ped_hl, aci=4))
                solids.append(_box(f"BEARING_PEDESTAL_R_{i+1}", px - 325.0, eff_twin - 0.5 * ped_y, d_right, px + 325.0, eff_twin + 0.5 * ped_y, d_right + ped_hr, aci=4))
            return solids
        prof_xz = [
            [-root_h, 0.0],
            [+root_h, 0.0],
            [+0.5 * L, D - d_tip],
            [+0.5 * L, D],
            [-0.5 * L, D],
            [-0.5 * L, D - d_tip],
        ]
        solids.append(_extrude_y("TAPERED_PIER_CAP", prof_xz, -0.5 * W, 0.5 * W, aci=3))
        ped_y = min(650.0, 0.34 * W)
        for i in range(n_ped):
            px = -0.5 * (n_ped - 1) * sp_p + i * sp_p
            solids.append(_box(f"BEARING_PEDESTAL_{i+1}", px - 325.0, -0.5 * ped_y, D, px + 325.0, 0.5 * ped_y, D + ped_hl, aci=4))
        return solids

    if c == "pier_rect":
        bx, by, hz = float(p.get("bx", 1400)), float(p.get("by", 1000)), float(p.get("hz", 6500))
        solids.append(_box("RECT_PIER_SHAFT", -0.5 * bx, -0.5 * by, 0.0, 0.5 * bx, 0.5 * by, hz, aci=3))
        return solids

    if c == "pier_circ":
        dia, hz = float(p.get("dia", 1400)), float(p.get("hz", 6500))
        solids.append(_cylinder("CIRC_PIER_COLUMN", 0.0, 0.0, 0.0, hz, 0.5 * dia, 28, aci=3))
        return solids

    if c == "pile_cap":
        lx, ly, d_pc = float(p.get("pcX", 5400)), float(p.get("pcY", 5400)), float(p.get("pcD", 1800))
        dp = float(p.get("pileDia", 1200))
        p_len = float(p.get("pileLen", 6000))
        solids.append(_box("PILE_CAP", -0.5 * lx, -0.5 * ly, 0.0, 0.5 * lx, 0.5 * ly, d_pc, aci=3))
        edge_p = max(0.5 * dp + 150.0, 0.625 * dp)
        ox = max(0.0, min(1.5 * dp, 0.5 * lx - edge_p))
        oy = max(0.0, min(1.5 * dp, 0.5 * ly - edge_p))
        if isinstance(p.get("pileCentersMm"), list) and p["pileCentersMm"]:
            p_centers = [(float(pt_c[0]), float(pt_c[1])) for pt_c in p["pileCentersMm"]]
        else:
            xs_p = [0.0] if ox < 0.65 * dp else [-ox, +ox]
            ys_p = [0.0] if oy < 0.65 * dp else [-oy, +oy]
            p_centers = [(px, py) for py in ys_p for px in xs_p]
        for i, (px, py) in enumerate(p_centers, 1):
            solids.append(_cylinder(f"BORED_PILE_{i}", px, py, -p_len, 75.0, 0.5 * dp, 20, aci=4))
        return solids

    if c == "well_caisson":
        wd = float(p.get("wellDia", 7000))
        st_t = float(p.get("steinT", 1100))
        wh = float(p.get("wellH", 14000))
        cd = float(p.get("capD", 1800))
        solids.append(_annular_cyl("WELL_STEINING", 0.0, 0.0, 0.0, wh, 0.5 * wd, max(400.0, 0.5 * wd - st_t), 32, aci=3))
        solids.append(_cylinder("WELL_CAP", 0.0, 0.0, wh, wh + cd, 0.5 * wd, 32, aci=4))
        return solids

    return solids


# =============================================================================
# 2. SERIALIZERS TO LISP S-EXPRESSIONS
# =============================================================================
def _solid_to_lisp(s: dict[str, Any]) -> str:
    t = str(s.get("type") or "BOX").upper()
    parts = [
        f'("TYPE" . {_lsp_str(t)})',
        f'("PART" . {_lsp_str(s.get("part", "SOLID"))})',
        f'("LAYER" . {_lsp_str(s.get("layer", "CONC_3D_MAIN"))})',
        f'("ACI" . {int(s.get("aci", 3))})',
    ]
    if t == "BOX":
        for k in ("x0", "y0", "z0", "x1", "y1", "z1"):
            parts.append(f'("{k.upper()}" . {_lsp_num(s.get(k, 0.0))})')
    elif t == "EXTRUDE_Y":
        parts.append(f'("Y0" . {_lsp_num(s.get("y0", 0.0))})')
        parts.append(f'("Y1" . {_lsp_num(s.get("y1", 0.0))})')
        pts_s = " ".join(f"({_lsp_num(a)} {_lsp_num(b)})" for a, b in (s.get("profile") or []))
        parts.append(f'("PROFILE" . ({pts_s}))')
    elif t == "EXTRUDE_X":
        parts.append(f'("X0" . {_lsp_num(s.get("x0", 0.0))})')
        parts.append(f'("X1" . {_lsp_num(s.get("x1", 0.0))})')
        pts_s = " ".join(f"({_lsp_num(a)} {_lsp_num(b)})" for a, b in (s.get("profile") or []))
        parts.append(f'("PROFILE" . ({pts_s}))')
    elif t == "EXTRUDE_Z":
        parts.append(f'("Z0" . {_lsp_num(s.get("z0", 0.0))})')
        parts.append(f'("Z1" . {_lsp_num(s.get("z1", 0.0))})')
        pts_s = " ".join(f"({_lsp_num(a)} {_lsp_num(b)})" for a, b in (s.get("profile") or []))
        parts.append(f'("PROFILE" . ({pts_s}))')
    elif t == "CYLINDER":
        for k in ("cx", "cy", "z0", "z1", "radius", "segs"):
            parts.append(f'("{k.upper()}" . {_lsp_num(s.get(k, 0.0))})')
    elif t == "ANNULAR_CYL":
        for k in ("cx", "cy", "z0", "z1", "r_out", "r_in", "segs"):
            parts.append(f'("{k.upper()}" . {_lsp_num(s.get(k, 0.0))})')
    return "  '(" + " ".join(parts) + ")"


def _pts6_to_lisp(pts: list[list[float]] | None) -> str:
    if not pts:
        return "nil"
    return "(" + " ".join("(" + " ".join(_lsp_num(v) for v in pt) + ")" for pt in pts) + ")"


def _spray_group_to_lisp(sg: dict[str, Any]) -> str:
    bl = sg.get("bar_line") or {}
    ap = sg.get("array_path") or {}
    gp = sg.get("gap") or {}
    parts = [
        f'("ID" . {_lsp_str(sg.get("id", ""))})',
        f'("MARK" . {_lsp_str(sg.get("mark", "B1"))})',
        f'("ROLE" . {_lsp_str(sg.get("role", "main"))})',
        f'("DESC" . {_lsp_str(sg.get("desc", ""))})',
        f'("SHAPE" . {_lsp_str(sg.get("shape", "00 (Straight)"))})',
        f'("COLOR" . {_lsp_str(sg.get("color", "#ef4444"))})',
        f'("DIA" . {_lsp_num(sg.get("dia_mm", 16))})',
        f'("ALT_DIA" . {_lsp_num(sg.get("alt_dia_mm", 0))})',
        f'("STRANDS" . {int(sg.get("strands_per_cable") or 0)})',
        f'("LEGS" . {int(sg.get("legs") or 2)})',
        f'("SUB_DOMAIN" . {_lsp_str(bl.get("sub_domain", "full"))})',
        f'("DUAL_FACE_PAIR" . {1 if sg.get("dual_face_pair") else 0})',
        f'("MIRROR_DOM_X" . {1 if sg.get("mirror_dom_x") else 0})',
        f'("ADAPT_PSCI_3ZONE" . {1 if sg.get("adapt_psci_3zone") else 0})',
        f'("ADAPT_PIER_CAP_SOFFIT" . {1 if sg.get("adapt_pier_cap_soffit") else 0})',
        f'("ADAPT_PIER_CAP_STEP" . {1 if sg.get("adapt_pier_cap_step") else 0})',
        f'("BAR_LINE_PTS" . {_pts6_to_lisp(bl.get("points"))})',
        f'("ALT_BAR_LINE_PTS" . {_pts6_to_lisp(sg.get("alt_bar_line"))})',
        f'("PATH_KIND" . {_lsp_str(ap.get("kind", "linear"))})',
        f'("PATH_SUB_DOMAIN" . {_lsp_str(ap.get("sub_domain", bl.get("sub_domain", "full")))})',
        f'("PATH_START" . ({(" ".join(_lsp_num(v) for v in (ap.get("start") or [0, 0, 0, 0, 0, 0])))}))',
        f'("PATH_END" . ({(" ".join(_lsp_num(v) for v in (ap.get("end") or [0, 0, 0, 0, 0, 0])))}))',
        f'("PATH_RADIUS_OFFSET" . {_lsp_num(ap.get("radius_offset_mm", 0.0))})',
        f'("PATH_ROTATE" . {1 if ap.get("rotate_with_path") else 0})',
        f'("GAP_MODE" . {_lsp_str(gp.get("mode", "gap"))})',
        f'("GAP_MM" . {_lsp_num(gp.get("gap_mm", 150))})',
        f'("END_GAP_MM" . {_lsp_num(gp.get("end_gap_mm", gp.get("gap_mm", 150)))})',
        f'("MID_GAP_MM" . {_lsp_num(gp.get("mid_gap_mm", gp.get("gap_mm", 150)))})',
        f'("END_ZONE_RATIO" . {_lsp_num(gp.get("end_zone_ratio", 0.25))})',
        f'("COUNT" . {int(gp.get("count") or 0)})',
    ]
    if sg.get("grid_x_offsets"):
        gxs = " ".join(_lsp_num(x) for x in sg["grid_x_offsets"])
        parts.append(f'("GRID_X_OFFSETS" . ({gxs}))')
    return "  '(" + " ".join(parts) + ")"


# =============================================================================
# 3. PURE 3D COMPONENT SHAPE + 3D REBAR AUTOLISP GENERATOR (`DL-3D-TEMPLATE-LSP-2.0`)
# =============================================================================
def generate_component_3d_template_lsp(payload: dict[str, Any] | None = None) -> str:
    """Export 100% Pure 3D `1:1 mm` AutoLISP (.lsp) with 3D Concrete Shape + 3D Rebar Cage for ANY of the 13 components."""
    p_in = payload or {}
    cid = str(p_in.get("component") or p_in.get("activeComp") or "abutment").strip().lower()
    if cid not in COMPONENT_DEFAULT_PARAMS:
        cid = "abutment"
    def_tpl = get_default_builtin_for_component(cid)
    bridge_key = str(p_in.get("bridgeKey") or STUDIO_TO_BRIDGE_KEY.get(cid, cid)).strip()

    params = dict(COMPONENT_DEFAULT_PARAMS[cid])
    if isinstance(def_tpl.get("defaultParams"), dict):
        params.update(def_tpl["defaultParams"])
    if isinstance(p_in.get("params"), dict):
        params.update(p_in["params"])

    cover = float(p_in.get("cover") or p_in.get("cover_mm") or def_tpl.get("cover") or 50.0)
    conc_grade = str(p_in.get("concreteGrade") or def_tpl.get("concreteGrade") or "M35")
    steel_grade = str(p_in.get("steelGrade") or def_tpl.get("steelGrade") or "Fe500D")
    pattern = str(p_in.get("activePattern") or p_in.get("pattern") or def_tpl.get("pattern") or "uniform_straight")
    cut_ratio = float(p_in.get("cutRatio") if p_in.get("cutRatio") is not None else float(def_tpl.get("cutRatio") or 0.0))
    stirrup_zone = str(p_in.get("stirrupZone") or def_tpl.get("stirrupZone") or "uniform")
    tpl_id = str(p_in.get("templateId") or p_in.get("activeTemplateId") or def_tpl.get("id") or cid.upper())
    tpl_name = str(p_in.get("templateName") or def_tpl.get("name") or f"3D Template {cid}")
    code_ref = str(p_in.get("codeRef") or def_tpl.get("codeRef") or "IRC:112-2020 / IS:2502")

    layers = list(p_in.get("layers") or (def_tpl.get("studioState") or {}).get("layers") or [])
    custom_spray = list(p_in.get("customSprayGroups") or [])
    if custom_spray:
        spray_groups = custom_spray
    elif isinstance(p_in.get("sprayGroups"), list) and len(p_in["sprayGroups"]) > 0:
        spray_groups = list(p_in["sprayGroups"])
    else:
        spray_groups = compile_layers_to_spray_groups(
            cid, params, cover, layers,
            pattern=pattern, cut_ratio=cut_ratio, stirrup_zone=stirrup_zone,
        )

    custom_shape_3d = p_in.get("customShape3D")
    solids_3d = list(custom_shape_3d) if (isinstance(custom_shape_3d, list) and len(custom_shape_3d) > 0) else build_component_3d_concrete_solids(cid, params)

    ev = evaluate_spray_groups_3d(cid, params, cover, spray_groups, max_vis_per_instance=600)
    groups_eval = ev.get("groups_eval") or []

    cmd_name = re.sub(r"[^A-Z0-9]", "", cid.upper()) + "3D"
    lines: list[str] = [
        ";; ============================================================================",
        ";; DESIGN LINE SMART BRIDGE — PURE 3D COMPONENT SHAPE & 3D REBAR AUTOLISP (.LSP)",
        ";; FORMAT    : DL-3D-TEMPLATE-LSP-2.0 (100% Pure 3D 1:1 mm ModelSpace, ZERO 2D)",
        f";; COMPONENT : {cid}  |  TEMPLATE: {tpl_id} — {tpl_name}",
        f";; SUMMARY   : {len(solids_3d)} 3D Concrete Solids | {len(spray_groups)} 3D Rebar Groups | {ev.get('total_steel_kg', 0):.1f} kg ({ev.get('steel_ratio_kg_m3', 0):.1f} kg/m3)",
        f";; USAGE     : 1) AutoCAD 3D: APPLOAD -> Type Command: {cmd_name}  (or DL3D)",
        ";;             2) Smart Bridge App: Tab 2 (3D Rebar) -> Import 3D .LSP (1:1 Round-Trip!)",
        ";; ============================================================================",
        "",
        ";; ----------------------------------------------------------------------------",
        ";; 0. DECLARATIVE 3D METADATA, PARAMETERS, CONCRETE SHAPE & 3D REBAR ARRAYS",
        ";; ----------------------------------------------------------------------------",
        "(setq *DL_META*",
        "  '(",
        '    ("FORMAT" . "DL-3D-TEMPLATE-LSP-2.0")',
        '    ("MODE" . "3D_ONLY")',
        '    ("UNITS" . "MM")',
        f'    ("COMPONENT" . {_lsp_str(cid)})',
        f'    ("BRIDGE_KEY" . {_lsp_str(bridge_key)})',
        f'    ("TEMPLATE_ID" . {_lsp_str(tpl_id)})',
        f'    ("NAME" . {_lsp_str(tpl_name)})',
        f'    ("CODE_REF" . {_lsp_str(code_ref)})',
        f'    ("CONCRETE_GRADE" . {_lsp_str(conc_grade)})',
        f'    ("STEEL_GRADE" . {_lsp_str(steel_grade)})',
        f'    ("COVER_MM" . {_lsp_num(cover)})',
        f'    ("PATTERN" . {_lsp_str(pattern)})',
        f'    ("CUT_RATIO" . {_lsp_num(cut_ratio)})',
        f'    ("STIRRUP_ZONE" . {_lsp_str(stirrup_zone)})',
        "  ))",
        "",
        "(setq *DL_PARAMS*",
        "  '(",
    ]
    for k, v in params.items():
        if isinstance(v, bool):
            lines.append(f'    ({_lsp_str(k)} . {1 if v else 0})')
        elif isinstance(v, (int, float)):
            lines.append(f'    ({_lsp_str(k)} . {_lsp_num(v)})')
        elif isinstance(v, str):
            lines.append(f'    ({_lsp_str(k)} . {_lsp_str(v)})')
    lines.append("  ))")
    lines.append("")

    # 3D CONCRETE COMPONENT SHAPE SOLIDS
    lines.append(";; 3D COMPONENT CONCRETE SHAPE SOLIDS (1:1 mm, Z = UP)")
    lines.append("(setq *DL_SHAPE_3D*")
    lines.append("  (list")
    for s in solids_3d:
        lines.append(_solid_to_lisp(s))
    lines.append("  ))")
    lines.append("")

    # LAYER SUMMARY TABLE
    lines.append(";; REBAR LAYER SUMMARY (UI & SCHEDULE)")
    lines.append("(setq *DL_BARS*")
    lines.append("  (list")
    for ly in layers:
        lines.append(
            "  '("
            f'("MARK" . {_lsp_str(ly.get("mark", "B1"))}) '
            f'("ROLE" . {_lsp_str(ly.get("role", "main"))}) '
            f'("DIA" . {_lsp_num(ly.get("dia", 16))}) '
            f'("ALT_DIA" . {_lsp_num(ly.get("altDia", 0))}) '
            f'("MODE" . {_lsp_str(ly.get("mode", "spacing"))}) '
            f'("QTY" . {_lsp_num(ly.get("qty", 150))}) '
            f'("END_PITCH" . {_lsp_num(ly.get("endPitchMm", ly.get("qty", 150)))}) '
            f'("MID_PITCH" . {_lsp_num(ly.get("midPitchMm", ly.get("qty", 150)))}) '
            f'("LEGS" . {int(ly.get("legs") or 2)}) '
            f'("STRANDS" . {int(ly.get("strandsPerCable") or 0)}) '
            f'("SHAPE" . {_lsp_str(ly.get("shape", "00 (Straight)"))}) '
            f'("COLOR" . {_lsp_str(ly.get("color", "#ef4444"))}) '
            f'("DESC" . {_lsp_str(ly.get("desc", ""))})'
            ")"
        )
    lines.append("  ))")
    lines.append("")

    # EXACT 3D SPRAY GROUPS (BAR LINE + ARRAY PATH + GAP)
    lines.append(";; 3D REBAR ARRANGEMENT RULES (BAR LINE + ARRAY PATH + GAP — 100% LOSSLESS ROUND-TRIP)")
    lines.append("(setq *DL_SPRAY_3D*")
    lines.append("  (list")
    for sg in spray_groups:
        lines.append(_spray_group_to_lisp(sg))
    lines.append("  ))")
    lines.append("")

    # EXECUTABLE AUTOCAD 3D HELPERS
    lines.extend([
        ";; ----------------------------------------------------------------------------",
        ";; 1. PURE 3D AUTOCAD LAYER, 3DFACE & 3DPOLY ENGINE (1:1 MM, ZERO 2D SHEETS)",
        ";; ----------------------------------------------------------------------------",
        "(defun dl3d-make-layer (name col lw)",
        '  (if (not (tblsearch "LAYER" name))',
        '    (entmake (list \'(0 . "LAYER") \'(100 . "AcDbSymbolTableRecord") \'(100 . "AcDbLayerTableRecord")',
        '      (cons 2 name) \'(70 . 0) (cons 62 col) \'(6 . "CONTINUOUS") (cons 370 lw)))))',
        "",
        "(defun dl3d-face (lay p1 p2 p3 p4)",
        '  (entmake (list \'(0 . "3DFACE") (cons 8 lay) \'(62 . 256)',
        "    (cons 10 (mapcar 'float p1)) (cons 11 (mapcar 'float p2))",
        "    (cons 12 (mapcar 'float p3)) (cons 13 (mapcar 'float p4)))))",
        "",
        "(defun dl3d-poly3d (lay pts closed)",
        "  (if (>= (length pts) 2)",
        "    (progn",
        '      (entmake (list \'(0 . "POLYLINE") \'(100 . "AcDbEntity") (cons 8 lay) \'(62 . 256)',
        '        \'(100 . "AcDb3dPolyline") (cons 70 (if closed 9 8)) \'(10 0.0 0.0 0.0)))',
        "      (foreach pt pts",
        '        (entmake (list \'(0 . "VERTEX") \'(100 . "AcDbEntity") (cons 8 lay)',
        '          \'(100 . "AcDbVertex") \'(100 . "AcDb3dPolylineVertex")',
        "          (cons 10 (mapcar 'float pt)) '(70 . 32))))",
        '      (entmake (list \'(0 . "SEQEND") (cons 8 lay))))))',
        "",
        "(defun dl3d-box (lay x0 y0 z0 x1 y1 z1 / p0 p1 p2 p3 p4 p5 p6 p7)",
        "  (setq p0 (list x0 y0 z0) p1 (list x1 y0 z0) p2 (list x1 y1 z0) p3 (list x0 y1 z0)",
        "        p4 (list x0 y0 z1) p5 (list x1 y0 z1) p6 (list x1 y1 z1) p7 (list x0 y1 z1))",
        "  (dl3d-face lay p0 p1 p2 p3) (dl3d-face lay p4 p5 p6 p7)",
        "  (dl3d-face lay p0 p1 p5 p4) (dl3d-face lay p1 p2 p6 p5)",
        "  (dl3d-face lay p2 p3 p7 p6) (dl3d-face lay p3 p0 p4 p7)",
        "  (dl3d-poly3d lay (list p0 p1 p2 p3) T) (dl3d-poly3d lay (list p4 p5 p6 p7) T)",
        "  (dl3d-poly3d lay (list p0 p4) nil) (dl3d-poly3d lay (list p1 p5) nil)",
        "  (dl3d-poly3d lay (list p2 p6) nil) (dl3d-poly3d lay (list p3 p7) nil))",
        "",
        "(defun dl3d-extrude-y (lay prof y0 y1 / n i a b p0 p1 p2 p3 loop0 loop1)",
        "  (setq n (length prof) i 0 loop0 nil loop1 nil)",
        "  (while (< i n)",
        "    (setq a (nth i prof) b (nth (rem (1+ i) n) prof))",
        "    (setq p0 (list (car a) y0 (cadr a)) p1 (list (car b) y0 (cadr b))",
        "          p2 (list (car b) y1 (cadr b)) p3 (list (car a) y1 (cadr a)))",
        "    (dl3d-face lay p0 p1 p2 p3)",
        "    (dl3d-poly3d lay (list p0 p3) nil)",
        "    (setq loop0 (cons p0 loop0) loop1 (cons p3 loop1) i (1+ i)))",
        "  (dl3d-poly3d lay (reverse loop0) T) (dl3d-poly3d lay (reverse loop1) T))",
        "",
        "(defun dl3d-extrude-x (lay prof x0 x1 / n i a b p0 p1 p2 p3 loop0 loop1)",
        "  (setq n (length prof) i 0 loop0 nil loop1 nil)",
        "  (while (< i n)",
        "    (setq a (nth i prof) b (nth (rem (1+ i) n) prof))",
        "    (setq p0 (list x0 (car a) (cadr a)) p1 (list x0 (car b) (cadr b))",
        "          p2 (list x1 (car b) (cadr b)) p3 (list x1 (car a) (cadr a)))",
        "    (dl3d-face lay p0 p1 p2 p3)",
        "    (dl3d-poly3d lay (list p0 p3) nil)",
        "    (setq loop0 (cons p0 loop0) loop1 (cons p3 loop1) i (1+ i)))",
        "  (dl3d-poly3d lay (reverse loop0) T) (dl3d-poly3d lay (reverse loop1) T))",
        "",
        "(defun dl3d-extrude-z (lay prof z0 z1 / n i a b p0 p1 p2 p3 loop0 loop1)",
        "  (setq n (length prof) i 0 loop0 nil loop1 nil)",
        "  (while (< i n)",
        "    (setq a (nth i prof) b (nth (rem (1+ i) n) prof))",
        "    (setq p0 (list (car a) (cadr a) z0) p1 (list (car b) (cadr b) z0)",
        "          p2 (list (car b) (cadr b) z1) p3 (list (car a) (cadr a) z1))",
        "    (dl3d-face lay p0 p1 p2 p3)",
        "    (dl3d-poly3d lay (list p0 p3) nil)",
        "    (setq loop0 (cons p0 loop0) loop1 (cons p3 loop1) i (1+ i)))",
        "  (dl3d-poly3d lay (reverse loop0) T) (dl3d-poly3d lay (reverse loop1) T))",
        "",
        "(defun dl3d-cyl (lay cx cy z0 z1 rad segs / i a0 a1 p0 p1 p2 p3 loop0 loop1)",
        "  (setq i 0 loop0 nil loop1 nil)",
        "  (while (< i segs)",
        "    (setq a0 (* 2.0 pi (/ (float i) segs)) a1 (* 2.0 pi (/ (float (1+ i)) segs))",
        "          p0 (list (+ cx (* rad (cos a0))) (+ cy (* rad (sin a0))) z0)",
        "          p1 (list (+ cx (* rad (cos a1))) (+ cy (* rad (sin a1))) z0)",
        "          p2 (list (+ cx (* rad (cos a1))) (+ cy (* rad (sin a1))) z1)",
        "          p3 (list (+ cx (* rad (cos a0))) (+ cy (* rad (sin a0))) z1))",
        "    (dl3d-face lay p0 p1 p2 p3)",
        "    (setq loop0 (cons p0 loop0) loop1 (cons p3 loop1) i (1+ i)))",
        "  (dl3d-poly3d lay (reverse loop0) T) (dl3d-poly3d lay (reverse loop1) T))",
        "",
        "(defun dl3d-draw-concrete ( / s typ lay aci)",
        "  (foreach s *DL_SHAPE_3D*",
        '    (setq typ (cdr (assoc "TYPE" s)) lay (cdr (assoc "LAYER" s)) aci (cdr (assoc "ACI" s)))',
        "    (dl3d-make-layer lay (if aci aci 3) 25)",
        "    (cond",
        '      ((= typ "BOX")',
        '        (dl3d-box lay (cdr (assoc "X0" s)) (cdr (assoc "Y0" s)) (cdr (assoc "Z0" s))',
        '                      (cdr (assoc "X1" s)) (cdr (assoc "Y1" s)) (cdr (assoc "Z1" s))))',
        '      ((= typ "EXTRUDE_Y")',
        '        (dl3d-extrude-y lay (cdr (assoc "PROFILE" s)) (cdr (assoc "Y0" s)) (cdr (assoc "Y1" s))))',
        '      ((= typ "EXTRUDE_X")',
        '        (dl3d-extrude-x lay (cdr (assoc "PROFILE" s)) (cdr (assoc "X0" s)) (cdr (assoc "X1" s))))',
        '      ((= typ "EXTRUDE_Z")',
        '        (dl3d-extrude-z lay (cdr (assoc "PROFILE" s)) (cdr (assoc "Z0" s)) (cdr (assoc "Z1" s))))',
        '      ((= typ "CYLINDER")',
        '        (dl3d-cyl lay (cdr (assoc "CX" s)) (cdr (assoc "CY" s)) (cdr (assoc "Z0" s)) (cdr (assoc "Z1" s)) (cdr (assoc "RADIUS" s)) (cdr (assoc "SEGS" s))))',
        '      ((= typ "ANNULAR_CYL")',
        '        (dl3d-cyl lay (cdr (assoc "CX" s)) (cdr (assoc "CY" s)) (cdr (assoc "Z0" s)) (cdr (assoc "Z1" s)) (cdr (assoc "R_OUT" s)) (cdr (assoc "SEGS" s)))',
        '        (dl3d-cyl lay (cdr (assoc "CX" s)) (cdr (assoc "CY" s)) (cdr (assoc "Z0" s)) (cdr (assoc "Z1" s)) (cdr (assoc "R_IN" s)) (cdr (assoc "SEGS" s))))',
        "    )))",
        "",
        ";; ----------------------------------------------------------------------------",
        ";; 2. PURE 3D REBAR CAGE GEOMETRY (1:1 MM 3DPOLY ON SEMANTIC PER-MARK LAYERS)",
        ";; ----------------------------------------------------------------------------",
        "(defun dl3d-draw-rebar ()",
    ])

    # Emit semantic 3D rebar polylines (capped cleanly so even huge bridges stay crisp & fast in AutoCAD)
    for ge in groups_eval:
        mk = str(ge.get("mark") or "B1")
        role = str(ge.get("role") or "main")
        dia = int(round(float(ge.get("dia_mm") or 16)))
        col_hex = str(ge.get("color") or "#ef4444")
        aci = 6 if role == "pt_tendon" else _hex_to_aci(col_hex, 1)
        prefix = "PT_3D" if role == "pt_tendon" else "REBAR_3D"
        lay = f"{prefix}_{_clean_layer_token(mk)}_T{dia}"
        polys = ge.get("polylines_3d_mm") or []
        lines.append(f'  ;; Mark {mk} ({role}, T{dia}, {len(polys)} 3D bars, {ge.get("weight_kg", 0):.1f} kg)')
        lines.append(f'  (dl3d-make-layer "{lay}" {aci} 30)')
        for poly in polys:
            if len(poly) < 2:
                continue
            pts_str = " ".join(f"({_lsp_num(pt[0])} {_lsp_num(pt[1])} {_lsp_num(pt[2])})" for pt in poly)
            lines.append(f'  (dl3d-poly3d "{lay}" \'({pts_str}) nil)')

    lines.extend([
        ")",
        "",
        ";; ----------------------------------------------------------------------------",
        ";; 3. COMMAND ENTRYPOINTS (1:1 MM 3D MODELSPACE)",
        ";; ----------------------------------------------------------------------------",
        f"(defun c:{cmd_name} ( / oldcmd oldosm)",
        '  (setq oldcmd (getvar "CMDECHO") oldosm (getvar "OSMODE"))',
        '  (setvar "CMDECHO" 0) (setvar "OSMODE" 0)',
        "  (dl3d-draw-concrete)",
        "  (dl3d-draw-rebar)",
        '  (command "_.-VIEW" "_SWISO" "_.ZOOM" "_E")',
        '  (setvar "CMDECHO" oldcmd) (setvar "OSMODE" oldosm)',
        f'  (princ "\\n[Design Line 3D] Drawn {cid} ({tpl_id}): {len(solids_3d)} 3D Concrete Solids + {len(groups_eval)} 3D Rebar Groups (1:1 mm).\\n")',
        "  (princ))",
        "",
        f"(defun c:DL3D () (c:{cmd_name}))",
        f'(princ "\\nLoaded Design Line 3D Template ({cid} / {tpl_id}). Type {cmd_name} or DL3D to draw 1:1 mm 3D Concrete + Rebar.\\n")',
        "(princ)",
        "",
    ])
    return "\n".join(lines)


# =============================================================================
# 4. PURE 3D COMPONENT SHAPE + 3D REBAR AUTOLISP IMPORTER
# =============================================================================
def _alist_to_dict(raw: Any) -> dict[str, Any]:
    from app.rebar_autolisp_engine import DottedPair
    out: dict[str, Any] = {}
    if not isinstance(raw, list):
        return out
    for item in raw:
        if isinstance(item, DottedPair):
            out[str(item.car).upper()] = item.cdr
        elif isinstance(item, list) and len(item) >= 2:
            out[str(item[0]).upper()] = item[1]
    return out


def _parse_shape_3d_list(raw_list: Any) -> list[dict[str, Any]]:
    solids: list[dict[str, Any]] = []
    if not isinstance(raw_list, list):
        return solids
    for item in raw_list:
        d = _alist_to_dict(item)
        if not d:
            continue
        typ = str(d.get("TYPE") or "BOX").upper()
        part = str(d.get("PART") or "SOLID")
        lay = str(d.get("LAYER") or f"CONC_3D_{_clean_layer_token(part)}")
        aci = int(round(float(d.get("ACI") or 3)))
        rec: dict[str, Any] = {"type": typ, "part": part, "layer": lay, "aci": aci}
        if typ == "BOX":
            for k in ("X0", "Y0", "Z0", "X1", "Y1", "Z1"):
                rec[k.lower()] = float(d.get(k) or 0.0)
            solids.append(rec)
        elif typ in ("EXTRUDE_Y", "EXTRUDE_X", "EXTRUDE_Z"):
            if typ == "EXTRUDE_Y":
                rec["y0"] = float(d.get("Y0") or 0.0)
                rec["y1"] = float(d.get("Y1") or 0.0)
            elif typ == "EXTRUDE_X":
                rec["x0"] = float(d.get("X0") or 0.0)
                rec["x1"] = float(d.get("X1") or 0.0)
            else:
                rec["z0"] = float(d.get("Z0") or 0.0)
                rec["z1"] = float(d.get("Z1") or 0.0)
            prof_raw = d.get("PROFILE") or []
            rec["profile"] = [[float(pt[0]), float(pt[1])] for pt in prof_raw if isinstance(pt, list) and len(pt) >= 2]
            if len(rec["profile"]) >= 3:
                solids.append(rec)
        elif typ == "CYLINDER":
            for k in ("CX", "CY", "Z0", "Z1", "RADIUS"):
                rec[k.lower()] = float(d.get(k) or 0.0)
            rec["segs"] = int(round(float(d.get("SEGS") or 24)))
            solids.append(rec)
        elif typ == "ANNULAR_CYL":
            for k in ("CX", "CY", "Z0", "Z1", "R_OUT", "R_IN"):
                rec[k.lower()] = float(d.get(k) or 0.0)
            rec["segs"] = int(round(float(d.get("SEGS") or 28)))
            solids.append(rec)
    return solids


def _parse_pts6(raw_pts: Any) -> list[list[float]]:
    if not isinstance(raw_pts, list):
        return []
    out: list[list[float]] = []
    for pt in raw_pts:
        if isinstance(pt, list) and len(pt) >= 3:
            vals = [float(x) for x in pt[:6]]
            while len(vals) < 6:
                vals.append(0.0)
            out.append(vals)
    return out


def _parse_spray_3d_list(raw_list: Any) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    if not isinstance(raw_list, list):
        return groups
    for idx, item in enumerate(raw_list):
        d = _alist_to_dict(item)
        if not d:
            continue
        pts = _parse_pts6(d.get("BAR_LINE_PTS"))
        if len(pts) < 1:
            continue
        ap_start = [float(x) for x in (d.get("PATH_START") or [0, 0, 0, 0, 0, 0])[:6]]
        ap_end = [float(x) for x in (d.get("PATH_END") or [0, 0, 0, 0, 0, 0])[:6]]
        while len(ap_start) < 6:
            ap_start.append(0.0)
        while len(ap_end) < 6:
            ap_end.append(0.0)
        sg: dict[str, Any] = {
            "id": str(d.get("ID") or f"LSP3D_{idx+1}"),
            "mark": str(d.get("MARK") or f"B{idx+1}")[:10],
            "role": str(d.get("ROLE") or "main").lower(),
            "desc": str(d.get("DESC") or "Imported 3D Rebar Group")[:84],
            "shape": normalize_shape(d.get("SHAPE") or "00 (Straight)"),
            "color": str(d.get("COLOR") or "#ef4444"),
            "dia_mm": float(d.get("DIA") or 16.0),
            "alt_dia_mm": float(d.get("ALT_DIA") or 0.0),
            "legs": int(round(float(d.get("LEGS") or 2))),
            "strands_per_cable": int(round(float(d.get("STRANDS") or 0))),
            "dual_face_pair": bool(d.get("DUAL_FACE_PAIR")),
            "mirror_dom_x": bool(d.get("MIRROR_DOM_X")),
            "adapt_psci_3zone": bool(d.get("ADAPT_PSCI_3ZONE")),
            "adapt_pier_cap_soffit": bool(d.get("ADAPT_PIER_CAP_SOFFIT")),
            "adapt_pier_cap_step": bool(d.get("ADAPT_PIER_CAP_STEP")),
            "bar_line": {
                "sub_domain": str(d.get("SUB_DOMAIN") or "full"),
                "points": pts,
            },
            "array_path": {
                "kind": str(d.get("PATH_KIND") or "linear"),
                "sub_domain": str(d.get("PATH_SUB_DOMAIN") or d.get("SUB_DOMAIN") or "full"),
                "start": ap_start,
                "end": ap_end,
                "radius_offset_mm": float(d.get("PATH_RADIUS_OFFSET") or 0.0),
                "rotate_with_path": bool(d.get("PATH_ROTATE")),
            },
            "gap": {
                "mode": str(d.get("GAP_MODE") or "gap"),
                "gap_mm": float(d.get("GAP_MM") or 150.0),
                "end_gap_mm": float(d.get("END_GAP_MM") or d.get("GAP_MM") or 150.0),
                "mid_gap_mm": float(d.get("MID_GAP_MM") or d.get("GAP_MM") or 150.0),
                "end_zone_ratio": float(d.get("END_ZONE_RATIO") or 0.25),
                "count": int(round(float(d.get("COUNT") or 0))),
            },
        }
        alt_pts = _parse_pts6(d.get("ALT_BAR_LINE_PTS"))
        if alt_pts:
            sg["alt_bar_line"] = alt_pts
        gxs_raw = d.get("GRID_X_OFFSETS")
        if isinstance(gxs_raw, list) and gxs_raw:
            sg["grid_x_offsets"] = [float(x) for x in gxs_raw]
        groups.append(sg)
    return groups


def parse_imported_3d_template_lsp(
    lsp_text: str,
    filename: str = "imported_3d_template.lsp",
    fallback_comp: str = "abutment",
) -> dict[str, Any]:
    """Parse a Pure 3D `DL-3D-TEMPLATE-LSP-2.0` file (with graceful fallback for legacy `.lsp` files)."""
    from app.rebar_autolisp_engine import LispRuntime, parse_sexprs, tokenize_lisp, parse_imported_lsp_to_template

    src = str(lsp_text or "").strip()
    if not src:
        raise ValueError("Empty .lsp file provided.")

    is_v2_3d = ("DL-3D-TEMPLATE-LSP-2.0" in src) or ("*DL_SHAPE_3D*" in src) or ("*DL_SPRAY_3D*" in src)
    if not is_v2_3d:
        # Backward compatibility for legacy DL-SD-LSP-1.0 files — still returns pure 3D template data!
        legacy = parse_imported_lsp_to_template(src, filename=filename, fallback_comp=fallback_comp)
        cid_l = legacy["template"]["studioComp"]
        legacy["format"] = "DL-SD-LSP-1.0 (Converted to 3D)"
        legacy["shape_3d"] = build_component_3d_concrete_solids(cid_l, legacy.get("params") or {})
        legacy["template"]["customShape3D"] = legacy["shape_3d"]
        return legacy

    # Evaluate only top-level `setq` forms for fast, deterministic header parsing
    rt = LispRuntime(max_steps=500_000)
    exprs = parse_sexprs(tokenize_lisp(src))
    for ex in exprs:
        if isinstance(ex, list) and ex and str(ex[0]).upper() == "SETQ":
            rt.eval(ex)

    meta_raw = _alist_to_dict(rt.globals.get("*DL_META*"))
    prms_raw = _alist_to_dict(rt.globals.get("*DL_PARAMS*"))
    shape_raw = rt.globals.get("*DL_SHAPE_3D*")
    bars_raw = rt.globals.get("*DL_BARS*")
    spray_raw = rt.globals.get("*DL_SPRAY_3D*")

    imp_comp = str(meta_raw.get("COMPONENT") or fallback_comp or "abutment").strip().lower()
    if imp_comp not in COMPONENT_DEFAULT_PARAMS:
        imp_comp = str(fallback_comp or "abutment").strip().lower()
    if imp_comp not in COMPONENT_DEFAULT_PARAMS:
        imp_comp = "abutment"

    def_tpl = get_default_builtin_for_component(imp_comp)
    imp_bridge_key = str(meta_raw.get("BRIDGE_KEY") or STUDIO_TO_BRIDGE_KEY.get(imp_comp, imp_comp)).strip()

    # Preserve ALL params (including booleans like hasSub01Details / isSlopedRaft & custom shape keys!)
    params = dict(COMPONENT_DEFAULT_PARAMS[imp_comp])
    if isinstance(def_tpl.get("defaultParams"), dict):
        params.update(def_tpl["defaultParams"])
    bool_keys = {"HASSUB01DETAILS": "hasSub01Details", "ISSLOPEDRAFT": "isSlopedRaft"}
    # Keep original casing for known keys
    known_case = {k.upper(): k for k in params.keys()}
    known_case.update({
        "CAPH": "capH", "FRONTPROJ": "frontProj", "CORBB": "corbB",
        "DIRTWALLT": "dirtWallT", "DIRTWALLH": "dirtWallH",
        "RETURNWALLL": "returnWallL", "RWTOPT": "rwTopT", "RWBOTT": "rwBotT",
        "EDGED": "edgeD", "TOEL": "toeL", "STEMT": "stemT",
        "CAPSTEPH": "capStepH", "STEPSIDE": "stepSide",
        "PEDHL": "pedHL", "PEDHR": "pedHR", "PIERTWINOFF": "pierTwinOff",
    })
    for k_up, v in prms_raw.items():
        if v is None:
            continue
        if k_up in bool_keys:
            params[bool_keys[k_up]] = bool(int(round(float(v)))) if isinstance(v, (int, float)) else bool(v)
        else:
            k_real = known_case.get(k_up, k_up.lower())
            params[k_real] = round(float(v), 3) if isinstance(v, float) and abs(v - round(v)) > 1e-4 else (int(round(float(v))) if isinstance(v, (int, float)) else v)

    clean_stem = re.sub(r"\.lsp$", "", str(filename or f"3D_{imp_comp}"), flags=re.IGNORECASE).replace("_", " ").strip()
    tpl_name = str(meta_raw.get("NAME") or f"3D LSP: {clean_stem[:44]}").strip()
    code_ref = str(meta_raw.get("CODE_REF") or "Pure 3D AutoLISP (.lsp) Template Import").strip()
    conc_grade = str(meta_raw.get("CONCRETE_GRADE") or def_tpl.get("concreteGrade") or "M35").strip()
    steel_grade = str(meta_raw.get("STEEL_GRADE") or def_tpl.get("steelGrade") or "Fe500D").strip()
    cover_mm = int(round(float(meta_raw.get("COVER_MM") or def_tpl.get("cover") or 50)))
    pattern = str(meta_raw.get("PATTERN") or def_tpl.get("pattern") or "uniform_straight")
    cut_ratio = float(meta_raw.get("CUT_RATIO") if meta_raw.get("CUT_RATIO") is not None else float(def_tpl.get("cutRatio") or 0.0))
    stirrup_zone = str(meta_raw.get("STIRRUP_ZONE") or def_tpl.get("stirrupZone") or "uniform")

    shape_3d = _parse_shape_3d_list(shape_raw) or build_component_3d_concrete_solids(imp_comp, params)
    spray_groups = _parse_spray_3d_list(spray_raw)

    layers_out: list[dict[str, Any]] = []
    if isinstance(bars_raw, list) and bars_raw:
        for idx, b_item in enumerate(bars_raw):
            bd = _alist_to_dict(b_item)
            if not bd:
                continue
            role = str(bd.get("ROLE") or "main").lower()
            mode = "count" if str(bd.get("MODE") or "spacing").lower() == "count" else "spacing"
            qty = max(1, int(round(float(bd.get("QTY") or (6 if mode == "count" else 150)))))
            layers_out.append({
                "id": f"LSP3D_{idx + 1}",
                "mark": str(bd.get("MARK") or f"B{idx + 1}")[:10],
                "role": role,
                "desc": str(bd.get("DESC") or f"Imported 3D {role}")[:80],
                "shape": normalize_shape(bd.get("SHAPE") or "00 (Straight)"),
                "dia": nearest_dia(float(bd.get("DIA") or 16)),
                "altDia": nearest_dia(float(bd.get("ALT_DIA") or 0)) if float(bd.get("ALT_DIA") or 0) >= 8 else 0,
                "mode": mode,
                "qty": qty,
                "endPitchMm": max(50, int(round(float(bd.get("END_PITCH") or qty)))),
                "midPitchMm": max(50, int(round(float(bd.get("MID_PITCH") or qty)))),
                "legs": max(2, int(round(float(bd.get("LEGS") or 2)))),
                "strandsPerCable": int(round(float(bd.get("STRANDS") or 0))),
                "color": str(bd.get("COLOR") or "#ef4444"),
                "visible": True,
            })

    if not spray_groups and layers_out:
        spray_groups = compile_layers_to_spray_groups(
            imp_comp, params, cover_mm, layers_out,
            pattern=pattern, cut_ratio=cut_ratio, stirrup_zone=stirrup_zone,
        )
    if not layers_out and spray_groups:
        for idx, sg in enumerate(spray_groups):
            gp = sg.get("gap") or {}
            is_cnt = gp.get("mode") == "count"
            layers_out.append({
                "id": sg.get("id") or f"LSP3D_{idx + 1}",
                "mark": sg.get("mark") or f"B{idx + 1}",
                "role": sg.get("role") or "main",
                "desc": sg.get("desc") or "3D Spray Bar Group",
                "shape": sg.get("shape") or "00 (Straight)",
                "dia": nearest_dia(float(sg.get("dia_mm") or 16)),
                "altDia": nearest_dia(float(sg.get("alt_dia_mm") or 0)) if float(sg.get("alt_dia_mm") or 0) >= 8 else 0,
                "mode": "count" if is_cnt else "spacing",
                "qty": int(gp.get("count") or 6) if is_cnt else int(round(float(gp.get("gap_mm") or 150))),
                "endPitchMm": int(round(float(gp.get("end_gap_mm") or gp.get("gap_mm") or 150))),
                "midPitchMm": int(round(float(gp.get("mid_gap_mm") or gp.get("gap_mm") or 150))),
                "legs": int(sg.get("legs") or 2),
                "strandsPerCable": int(sg.get("strands_per_cable") or 0),
                "color": sg.get("color") or "#ef4444",
                "visible": True,
            })

    ev = evaluate_spray_groups_3d(imp_comp, params, cover_mm, spray_groups)
    tpl_id = f"LSP3D-{uuid.uuid4().hex[:6].upper()}"
    tpl_obj: dict[str, Any] = {
        "id": tpl_id,
        "studioComp": imp_comp,
        "component": imp_bridge_key,
        "name": tpl_name,
        "shortName": tpl_name[:28],
        "codeRef": code_ref,
        "source": "autolisp_3d_import",
        "sourceFilename": str(filename),
        "specVersion": 3,
        "concreteGrade": conc_grade,
        "steelGrade": steel_grade,
        "cover": cover_mm,
        "pattern": pattern,
        "cutRatio": cut_ratio,
        "stirrupZone": stirrup_zone,
        "defaultParams": params,
        "customShape3D": shape_3d,
        "customSprayGroups": spray_groups,
        "sprayGroups": spray_groups,
        "studioState": {
            "activeComp": imp_comp,
            "concreteGrade": conc_grade,
            "steelGrade": steel_grade,
            "cover": cover_mm,
            "activePattern": pattern,
            "cutRatio": cut_ratio,
            "stirrupZone": stirrup_zone,
            "params": params,
            "layers": layers_out,
            "customShape3D": shape_3d,
            "customSprayGroups": spray_groups,
            "specVersion": 3,
        },
        "totalSteelKg": round(float(ev.get("total_steel_kg") or 0.0), 1),
        "steelRatioKgM3": round(float(ev.get("steel_ratio_kg_m3") or 0.0), 1),
    }
    return {
        "ok": True,
        "format": "DL-3D-TEMPLATE-LSP-2.0",
        "mode": "3D_ONLY",
        "component": imp_comp,
        "bridge_component": imp_bridge_key,
        "params": params,
        "shape_3d": shape_3d,
        "shape_solids_count": len(shape_3d),
        "layers_count": len(layers_out),
        "spray_groups_count": len(spray_groups),
        "total_steel_kg": round(float(ev.get("total_steel_kg") or 0.0), 1),
        "steel_ratio_kg_m3": round(float(ev.get("steel_ratio_kg_m3") or 0.0), 1),
        "template": tpl_obj,
    }
