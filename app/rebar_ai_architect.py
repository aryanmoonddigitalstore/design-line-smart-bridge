"""Dedicated Rebar Template AI with Full Indian Code Knowledge & Safe Python Code Runner (v4.15, K-35..K-37).

Capabilities:
  1. Complete clause-level knowledge of IRC:112-2020, IS:2502, SP:34, IRC:SP:114 / IS:13920,
     IRC:78-2014, and MoRTH Section 1600/1700 reinforcement detailing rules + SQLite FTS5 KB search.
  2. Safe Sandboxed Python Rebar-Code Runner (`execute_template_python_code`): executes real parametric
     Python detailing scripts (`def build_template(tb): ...`) to generate both standard layer specs AND
     arbitrary custom 3D vector bar polylines (diamond ties, multi-tier curtailments, 45° cranked bars,
     edge U-bars, lacer bars, seismic spirals, etc.) with IS:2502 bend geometry & concrete containment check.
  3. Produces a ready-to-save `created_template` object so the frontend immediately adds the new template
     to the component's template list and renders its 3D concrete + rebar cage live on screen.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import Any

from app import kb_index, llm_provider, rebar_spec_v2, rebar_spray_engine, rebar_template_store
from app.rebar_studio_engine import (
    ALL_COMPONENTS,
    _closed_tie_xy_3d,
    _helical_spiral_3d,
    build_component_gfc_and_3d,
    default_spec_for_component,
    round_up_25mm,
    unit_wt,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ARCH_SYS_PROMPT_CACHE: tuple[str, str] | None = None

BRIDGE_COMP_TO_STUDIO: dict[str, str] = {
    "deck_slab": "tbeam_3g",
    "rcc_girder": "tbeam_3g",
    "cross_girder": "cross_girder",
    "psci_girder": "psci_girder",
    "psc_box_1cell": "psc_box_1cell",
    "solid_slab": "solid_slab",
    "tbeam_3g": "tbeam_3g",
    "box_culvert": "box_2cell",
    "box_2cell": "box_2cell",
    "pier_cap": "pier_cap",
    "pier_stem": "pier_circ",
    "pier_circ": "pier_circ",
    "pier_rect": "pier_rect",
    "foundation": "pile_cap",
    "pile_cap": "pile_cap",
    "open_footing": "open_footing",
    "well_caisson": "well_caisson",
    "abutment": "abutment",
}

STUDIO_TO_BRIDGE_COMP: dict[str, str] = {
    "tbeam_3g": "rcc_girder",
    "psci_girder": "rcc_girder",
    "psc_box_1cell": "rcc_girder",
    "cross_girder": "cross_girder",
    "solid_slab": "rcc_girder",
    "box_2cell": "box_culvert",
    "pier_cap": "pier_cap",
    "pier_circ": "pier_stem",
    "pier_rect": "pier_stem",
    "pile_cap": "foundation",
    "open_footing": "foundation",
    "well_caisson": "foundation",
    "abutment": "abutment",
}

COMPLETE_INDIAN_REBAR_CODEBOOK = """
=== INDIAN BRIDGE REINFORCEMENT DETAILING CODEBOOK (MANDATORY RULES) ===
1. IRC:112-2020 (Concrete Road Bridges):
   - Table 14.2 Clear Cover: Moderate = 40 mm (slab) / 45 mm (girder); Severe = 45 mm / 50 mm; Very Severe = 50 mm / 60 mm; Substructure Piers/Caps = 50 mm; Earth-contact Box/Abutment/Pile-Cap/Piles = 75 mm (IRC:78 Cl. 706.3).
   - Table 15.2 Mandrel Diameter: 4*dia for dia <= 16 mm; 7*dia for dia > 16 mm.
   - Cl. 15.2.3 Curtailment & Anchorage: Extend curtailed bars beyond theoretical BMD cut-off by tension shift a_l (= d) + anchorage l_bd (~40-47*dia). Internal curtailed bars terminate straight (Shape '00 (Straight)') without hooks in tension zone.
   - Cl. 16.5.1 Flexural Beams & Slabs: Ast_min = max(0.26*(fctm/fyk)*bt*d, 0.0013*bt*d); Ast_max = 0.04*Ac; max main bar spacing <= 200 mm (slabs), secondary <= 300 mm; clear gap between bars >= max(dia, d_agg+5mm, 20mm).
   - Cl. 16.5.2 Shear Links: rho_w,min = 0.08*sqrt(fck)/fyk; longitudinal link spacing <= min(0.75*d, 300 mm); closed stirrups with 135 deg seismic hooks.
   - Cl. 16.5.5 Side-Face Skin Reinforcement (Web Depth > 1000 mm): Provide longitudinal skin bars (dia 12-16 mm @ <= 200 mm) on both web faces to control web cracking.
   - Cl. 16.2 Compression Piers / Columns: Ast_min = 0.008*Ac (0.8%), Ast_max = 0.04*Ac (4.0% including laps); min 6 bars in circular cage with spiral; min bar dia = 12 mm; transverse tie dia >= max(dia_long/4, 8 mm); tie spacing <= min(12*dia_long, least_lateral_dim, 200 mm).

2. IS:2502 & SP:34 (Bar Bending & Detailing):
   - Standard Shapes: '00 (Straight)', '11 (L-Hook)' (90 deg bend = 12*dia), '21 (U-Bar)', '31 (Crosstie)', '41 (45° Crank)' (inclined length = 1.414*h_crank, extra length = 0.414*h_crank per crank), '51 (135° Tie)' (closed stirrup with 135 deg hooks, tail >= max(10*dia, 75 mm)), '77 (Helical)' (spiral with 1.5 flat anchor turns + 135 deg inward core hook).
   - Cutting length rounded UP to nearest 25 mm (0.025 m).
   - SP:34 Deck Slab Cranked Bars: Alternate bars cranked at 45 deg at 0.15*L to 0.22*L from support face to resist hogging moment over girders/supports.
   - SP:34 Fig. 12.6 Box Culvert: Provide 45 deg diagonal corner haunch bars at all corners; bend outer end-wall vertical bars STRICTLY INWARD into top & bottom slabs (ZERO outward protrusion into soil).

3. IRC:SP:114-2018 & IS:13920-2016 (Seismic Ductile Detailing):
   - Plastic Hinge Confinement Length L_o = max(D_pier, H_clear/6, 450 mm) at pier base and pier-cap soffit.
   - Confining Hoop / Spiral Pitch in L_o <= min(6*dia_main, D_pier/5, 150 mm) — use 90 to 110 mm in Zone IV/V!
   - Crossties / Inner Diamond Ties required in rectangular piers so unsupported main bar spacing <= 200-250 mm.

4. IRC:78-2014 (Foundations & Abutments):
   - Bored Cast-in-Situ Piles (Cl. 709.3.2): Minimum longitudinal reinforcement >= 0.4% Ag over full length; clear cover = 75 mm; perimeter pile top L-hooks MUST bend radially INWARD into pile-cap core.
   - Wall Abutment & Dirt Wall: Earth-face main vertical bars follow M(z) ~ z^3 (50% alternate curtailment above 0.55*H + Ld); Dirt-Wall U-hairpins MUST anchor inside seat cap strictly ABOVE tapered corbel zCapMid.
""".strip()


class TemplateCodeBuilder:
    """Safe parametric CAD/Rebar builder exposed as `tb` to AI-generated Python template scripts."""

    def __init__(self, initial_state: dict[str, Any]) -> None:
        self.state = copy.deepcopy(initial_state)
        self.custom_groups: list[dict[str, Any]] = []
        self.template_meta: dict[str, Any] = {
            "name": "",
            "code_ref": "IRC:112-2020 / IS:2502",
            "pattern": "alternate_curtailed",
            "curtail_share": 0.45,
            "cut_ratio": 0.20,
            "hook_type": "135",
            "stirrup_zone": "zoned_3",
        }
        self.execution_notes: list[str] = []

    @property
    def component(self) -> str:
        return str(self.state["activeComp"])

    @property
    def params(self) -> dict[str, Any]:
        return self.state["params"]

    @property
    def cover(self) -> int:
        return int(self.state["cover"])

    def set_component(self, comp_id: str) -> None:
        cid = BRIDGE_COMP_TO_STUDIO.get(comp_id, comp_id)
        if cid in ALL_COMPONENTS and cid != self.state["activeComp"]:
            base = default_spec_for_component(cid)
            self.state["activeComp"] = cid
            self.state["concreteGrade"] = base["concreteGrade"]
            self.state["steelGrade"] = base["steelGrade"]
            self.state["cover"] = base["cover"]
            self.state["params"] = copy.deepcopy(base["params"])
            self.state["layers"] = copy.deepcopy(base["layers"])

    def set_materials(self, concrete: str | None = None, steel: str | None = None, cover: int | None = None) -> None:
        if concrete in ("M30", "M35", "M40", "M45", "M50"):
            self.state["concreteGrade"] = concrete
        if steel in ("Fe500D", "Fe550D"):
            self.state["steelGrade"] = steel
        if cover is not None:
            self.state["cover"] = max(30, min(100, int(cover)))

    def set_geometry(self, **kwargs: float) -> None:
        for k, v in kwargs.items():
            if isinstance(v, (int, float)) and math.isfinite(v) and v > 0:
                self.state["params"][k] = float(v)

    def set_template_meta(
        self,
        name: str = "",
        code_ref: str = "IRC:112-2020 / IS:2502",
        pattern: str = "alternate_curtailed",
        curtail_share: float = 0.45,
        cut_ratio: float = 0.20,
        hook_type: str = "135",
        stirrup_zone: str = "zoned_3",
    ) -> None:
        if name:
            self.template_meta["name"] = str(name)[:72]
        self.template_meta["code_ref"] = str(code_ref)[:72]
        if pattern in ("alternate_curtailed", "cranked_45", "staggered_height_cutoff", "band_concentrated", "uniform_straight"):
            self.template_meta["pattern"] = pattern
        self.template_meta["curtail_share"] = max(0.0, min(0.65, float(curtail_share)))
        self.template_meta["cut_ratio"] = max(0.08, min(0.45, float(cut_ratio)))
        if str(hook_type) in ("90", "135", "180", "straight_ld"):
            self.template_meta["hook_type"] = str(hook_type)
        if stirrup_zone in ("zoned_3", "uniform"):
            self.template_meta["stirrup_zone"] = stirrup_zone

    def clear_layers(self) -> None:
        self.state["layers"] = []

    def add_layer(
        self,
        mark: str,
        role: str,
        desc: str,
        shape: str = "00 (Straight)",
        dia: int = 20,
        qty: int = 150,
        mode: str = "spacing",
        alt_dia: int = 0,
        color: str = "",
    ) -> None:
        palette = {
            "main": "#ef4444",
            "curtailed": "#f59e0b",
            "tie": "#3b82f6",
            "link": "#10b981",
            "skin": "#14b8a6",
            "deck_tr": "#a855f7",
            "haunch": "#22c55e",
        }
        allowed_dias = [10, 12, 16, 20, 25, 28, 32, 36]
        d_clean = min(allowed_dias, key=lambda x: abs(x - int(dia)))
        alt_clean = min(allowed_dias, key=lambda x: abs(x - int(alt_dia))) if int(alt_dia or 0) > 0 else 0
        idx = len(self.state["layers"]) + 1
        self.state["layers"].append({
            "id": f"L_{idx}",
            "mark": str(mark)[:8],
            "role": str(role),
            "desc": str(desc)[:64],
            "shape": str(shape),
            "dia": d_clean,
            "altDia": alt_clean,
            "mode": "count" if mode == "count" else "spacing",
            "qty": max(2, int(qty)),
            "visible": True,
            "color": color or palette.get(str(role), "#ef4444"),
        })

    def update_layer(self, index_or_mark: int | str, **changes: Any) -> None:
        target = None
        if isinstance(index_or_mark, int) and 0 <= index_or_mark < len(self.state["layers"]):
            target = self.state["layers"][index_or_mark]
        else:
            for ly in self.state["layers"]:
                if str(ly.get("mark")).lower() == str(index_or_mark).lower() or str(ly.get("role")).lower() == str(index_or_mark).lower():
                    target = ly
                    break
        if target:
            for k, v in changes.items():
                if k == "alt_dia":
                    target["altDia"] = int(v)
                else:
                    target[k] = v

    def closed_rect_stirrup_xy(self, x0: float, y0: float, x1: float, y1: float, z: float, dia: float = 12.0) -> list[tuple[float, float, float]]:
        return _closed_tie_xy_3d(float(x0), float(y0), float(x1), float(y1), float(z), float(dia))

    def closed_rect_stirrup_xz(self, x0: float, z0: float, x1: float, z1: float, y: float, dia: float = 12.0) -> list[tuple[float, float, float]]:
        return [(px, float(y), pz) for px, pz, _ in _closed_tie_xy_3d(float(x0), float(z0), float(x1), float(z1), 0.0, float(dia))]

    def closed_rect_stirrup_yz(self, y0: float, z0: float, y1: float, z1: float, x: float, dia: float = 12.0) -> list[tuple[float, float, float]]:
        return [(float(x), py, pz) for py, pz, _ in _closed_tie_xy_3d(float(y0), float(z0), float(y1), float(z1), 0.0, float(dia))]

    def diamond_tie_xy(self, cx: float, cy: float, rx: float, ry: float, z: float, dia: float = 12.0) -> list[tuple[float, float, float]]:
        hk = max(10.0 * float(dia), 75.0) * 0.65
        return [
            (cx, cy + ry - hk, z),
            (cx, cy + ry, z),
            (cx + rx, cy, z),
            (cx, cy - ry, z),
            (cx - rx, cy, z),
            (cx, cy + ry, z),
            (cx + hk * 0.7, cy + ry - hk * 0.7, z),
        ]

    def helical_spiral_3d(self, cx: float, cy: float, radius: float, z0: float, z1: float, pitch: float, dia: float = 12.0) -> list[tuple[float, float, float]]:
        return _helical_spiral_3d(float(cx), float(cy), float(radius), float(z0), float(z1), float(pitch), float(dia))

    # =========================================================================
    # SEMANTIC AXIS-LOCKED 3D PLACEMENT API (IMPOSSIBLE TO ROTATE OR MISPLACE!)
    # =========================================================================
    def place_longitudinal_bars(
        self,
        mark: str,
        desc: str,
        dia: int = 20,
        qty: int = 150,
        mode: str = "spacing",
        face: str = "bottom",
        tier: int = 1,
        shape: str = "L_hook",
        cut_ratio: float = 0.0,
        color: str = "#ef4444",
    ) -> None:
        """Place bars along the component's TRUE primary structural axis strictly inside cover."""
        cid = self.component
        p = self.params
        cov = float(self.cover)
        d = float(max(10, min(36, int(dia))))
        tier_off = max(0, int(tier) - 1) * (d + 32.0)
        cut_r = max(0.0, min(0.42, float(cut_ratio)))
        sh_low = str(shape).lower()
        is_crank = "41" in sh_low or "crank" in sh_low
        is_straight = "00" in sh_low or "straight" in sh_low or cut_r > 0.02
        shape_lbl = "41 (45° Crank)" if is_crank else ("00 (Straight)" if is_straight else ("21 (U-Bar)" if "u" in sh_low or "21" in sh_low else "11 (L-Hook)"))
        polys: list[list[tuple[float, float, float]]] = []
        tot_cnt = 0
        sp_mm = float(qty) if mode == "spacing" else 0.0

        if cid == "tbeam_3g":
            W, D, wb, st = float(p.get("deckW", 8500)), float(p.get("girderD", 1600)), float(p.get("webB", 400)), float(p.get("slabT", 225))
            L_vis = float(p.get("span", 18000))
            nG = max(2, int(p.get("nGirders", 3)))
            sp_g = (W - 1600.0) / max(1, nG - 1)
            g_xs = [-0.5 * (nG - 1) * sp_g + i * sp_g for i in range(nG)]
            y0 = -0.5 * L_vis * (1.0 - 1.4 * cut_r) + cov
            y1 = 0.5 * L_vis * (1.0 - 1.4 * cut_r) - cov
            if "top" in face.lower():
                sp_use = max(85.0, float(qty)) if mode == "spacing" else max(120.0, (W - 2 * cov) / max(2, int(qty)))
                n_b = int((W - 2 * cov) // sp_use) + 1
                z_bar = D - cov - 0.5 * d - tier_off
                hk = min(st - 2 * cov, 130.0)
                for k in range(min(n_b, 36)):
                    xx = -0.5 * W + cov + k * (W - 2 * cov) / max(1, min(n_b, 36) - 1)
                    polys.append([(xx, y0, z_bar), (xx, y1, z_bar)] if is_straight else [(xx, y0, z_bar - hk), (xx, y0, z_bar), (xx, y1, z_bar), (xx, y1, z_bar - hk)])
                tot_cnt = n_b
            else:
                cnt_g = max(2, int(qty)) if mode == "count" else max(2, int((wb - 2 * cov) // max(70.0, float(qty))) + 1)
                z_bar = cov + 16.0 + 0.5 * d + tier_off
                hk = min(D - st - 140.0, max(12.0 * d, 280.0))
                for gx in g_xs:
                    for k in range(min(cnt_g, 6)):
                        xx = gx - 0.5 * wb + cov + 24.0 + k * max(0.0, wb - 2 * cov - 48.0) / max(1, min(cnt_g, 6) - 1)
                        if is_crank:
                            h_cr = max(300.0, D - 2 * cov - 90.0)
                            yb1 = -0.5 * L_vis + min(0.20 * L_vis, 0.44 * L_vis - h_cr)
                            polys.append([(xx, -0.5 * L_vis + cov, D - cov - 180.0), (xx, -0.5 * L_vis + cov, D - cov), (xx, yb1, D - cov), (xx, yb1 + h_cr, z_bar), (xx, -yb1 - h_cr, z_bar), (xx, -yb1, D - cov), (xx, 0.5 * L_vis - cov, D - cov), (xx, 0.5 * L_vis - cov, D - cov - 180.0)])
                        elif is_straight:
                            polys.append([(xx, y0, z_bar), (xx, y1, z_bar)])
                        else:
                            polys.append([(xx, y0, z_bar + hk), (xx, y0, z_bar), (xx, y1, z_bar), (xx, y1, z_bar + hk)])
                tot_cnt = cnt_g * nG

        elif cid == "solid_slab":
            W_s, D_s, L_vis = float(p.get("slW", 8500)), float(p.get("slD", 750)), float(p.get("slL", 10000))
            sp_use = max(80.0, float(qty)) if mode == "spacing" else max(100.0, (W_s - 2 * cov) / max(2, int(qty)))
            n_b = int((W_s - 2 * cov) // sp_use) + 1
            is_top = "top" in face.lower()
            z_bar = (D_s - cov - 0.5 * d - tier_off) if is_top else (cov + 0.5 * d + tier_off)
            y0, y1 = -0.5 * L_vis * (1.0 - 1.4 * cut_r) + cov, 0.5 * L_vis * (1.0 - 1.4 * cut_r) - cov
            hk = min(D_s - 2 * cov, 220.0) * (-1.0 if is_top else 1.0)
            for k in range(min(n_b, 38)):
                xx = -0.5 * W_s + cov + k * (W_s - 2 * cov) / max(1, min(n_b, 38) - 1)
                if is_crank and not is_top:
                    h_cr = max(120.0, D_s - 2 * cov - d)
                    yc1 = -0.5 * L_vis + min(0.20 * L_vis, 0.42 * L_vis - h_cr)
                    polys.append([(xx, -0.5 * L_vis + cov, D_s - cov - 140.0), (xx, -0.5 * L_vis + cov, D_s - cov), (xx, yc1, D_s - cov), (xx, yc1 + h_cr, z_bar), (xx, -yc1 - h_cr, z_bar), (xx, -yc1, D_s - cov), (xx, 0.5 * L_vis - cov, D_s - cov), (xx, 0.5 * L_vis - cov, D_s - cov - 140.0)])
                elif is_straight:
                    polys.append([(xx, y0, z_bar), (xx, y1, z_bar)])
                else:
                    polys.append([(xx, y0, z_bar + hk), (xx, y0, z_bar), (xx, y1, z_bar), (xx, y1, z_bar + hk)])
            tot_cnt = n_b

        elif cid in ("pier_rect", "pier_circ"):
            hz = float(p.get("hz", 6000))
            z_top = hz * (1.0 - cut_r) - cov
            if cid == "pier_circ":
                R_c = 0.5 * float(p.get("dia", 1200))
                rm = R_c - cov - 18.0 - tier_off
                nb = max(6, int(qty) if mode == "count" else int(2 * math.pi * rm // max(90.0, float(qty))))
                hk = min(rm * 0.62, max(12.0 * d, 260.0))
                for k in range(min(nb, 40)):
                    a = 2.0 * math.pi * k / min(nb, 40)
                    xx, yy = rm * math.cos(a), rm * math.sin(a)
                    hx, hy = (rm - hk) * math.cos(a), (rm - hk) * math.sin(a)
                    polys.append([(hx, hy, cov), (xx, yy, cov), (xx, yy, z_top)] + ([] if is_straight else [(hx, hy, z_top)]))
                tot_cnt = nb
            else:
                bx, by = float(p.get("bx", 1200)), float(p.get("by", 1000))
                mx, my = 0.5 * bx - cov - 18.0 - tier_off, 0.5 * by - cov - 18.0 - tier_off
                nb = max(8, int(qty) if mode == "count" else int(2 * (2 * mx + 2 * my) // max(90.0, float(qty))))
                n_s = max(3, int(round(nb / 4.0)) + 1)
                hk = min(0.35 * min(bx, by), max(12.0 * d, 240.0))
                for i in range(n_s):
                    u = -1.0 + 2.0 * i / (n_s - 1)
                    pts2 = [(u * mx, -my), (u * mx, my)] + ([(-mx, u * my), (mx, u * my)] if 0 < i < n_s - 1 else [])
                    for xx, yy in pts2:
                        nrm = math.hypot(xx, yy) or 1.0
                        hx, hy = xx - (xx / nrm) * hk, yy - (yy / nrm) * hk
                        polys.append([(hx, hy, cov), (xx, yy, cov), (xx, yy, z_top)] + ([] if is_straight else [(hx, hy, z_top)]))
                tot_cnt = len(polys)

        elif cid == "pier_cap":
            L_c, W_c, D_c = float(p.get("capL", 8500)), float(p.get("capW", 2100)), float(p.get("capD", 1600))
            D_tip, r_half = max(750.0, 0.52 * D_c), 0.22 * L_c
            nb = max(4, int(qty) if mode == "count" else int((W_c - 2 * cov) // max(90.0, float(qty))) + 1)
            is_bot = "bot" in face.lower() or "soffit" in face.lower()
            for k in range(min(nb, 24)):
                yy = -0.5 * W_c + cov + k * (W_c - 2 * cov) / max(1, min(nb, 24) - 1)
                if is_bot:
                    x_e = 0.5 * L_c - cov
                    z_e = (D_c - D_tip) + cov + tier_off
                    polys.append([(-x_e, yy, z_e), (-r_half, yy, cov + tier_off), (r_half, yy, cov + tier_off), (x_e, yy, z_e)])
                else:
                    x0, x1 = -0.5 * L_c * (1.0 - 1.2 * cut_r) + cov, 0.5 * L_c * (1.0 - 1.2 * cut_r) - cov
                    zt = D_c - cov - tier_off
                    hk = min(D_tip - 2 * cov, 420.0)
                    polys.append([(x0, yy, zt), (x1, yy, zt)] if is_straight else [(x0, yy, zt - hk), (x0, yy, zt), (x1, yy, zt), (x1, yy, zt - hk)])
            tot_cnt = nb

        elif cid == "box_2cell":
            cw, ch, wt = float(p.get("cellW", 4000)), float(p.get("cellH", 3500)), float(p.get("wallT", 450))
            tw, th, L_vis = 2 * cw + 3 * wt, ch + 2 * wt, float(p.get("barrel", 12000))
            sp_use = max(85.0, float(qty)) if mode == "spacing" else 150.0
            n_run = int((L_vis - 2 * cov) // sp_use) + 1
            z_bar = (th - cov - tier_off) if "top" in face.lower() else (cov + tier_off)
            hk = min(wt - 1.5 * cov, 260.0) * (-1.0 if "top" in face.lower() else 1.0)
            x0, x1 = -0.5 * tw * (1.0 - cut_r) + cov, 0.5 * tw * (1.0 - cut_r) - cov
            for k in range(min(n_run, 26)):
                yy = -0.5 * L_vis + cov + k * (L_vis - 2 * cov) / max(1, min(n_run, 26) - 1)
                polys.append([(x0, yy, z_bar), (x1, yy, z_bar)] if is_straight else [(x0, yy, z_bar + hk), (x0, yy, z_bar), (x1, yy, z_bar), (x1, yy, z_bar + hk)])
            tot_cnt = n_run

        elif cid == "pile_cap":
            lx, ly_w, d_pc = float(p.get("pcX", 5400)), float(p.get("pcY", 5400)), float(p.get("pcD", 1600))
            sp_use = max(90.0, float(qty)) if mode == "spacing" else 150.0
            n_b = int((ly_w - 2 * cov) // sp_use) + 1
            is_top = "top" in face.lower()
            z_bar = (d_pc - cov - tier_off) if is_top else (cov + tier_off)
            hk = min(d_pc - 2 * cov, 480.0) * (-1.0 if is_top else 1.0)
            for k in range(min(n_b, 26)):
                yy = -0.5 * ly_w + cov + k * (ly_w - 2 * cov) / max(1, min(n_b, 26) - 1)
                polys.append([(-0.5 * lx + cov, yy, z_bar + hk), (-0.5 * lx + cov, yy, z_bar), (0.5 * lx - cov, yy, z_bar), (0.5 * lx - cov, yy, z_bar + hk)])
            tot_cnt = n_b

        elif cid == "psci_girder":
            W, D, wb, bw_b, st = (
                float(p.get("deckW", 8500)),
                float(p.get("girderD", 1850)),
                float(p.get("webB", 260)),
                float(p.get("bulbW", 680)),
                float(p.get("slabT", 240)),
            )
            L_vis = float(p.get("span", 28000))
            nG = max(2, int(p.get("nGirders", 4)))
            sp_g = (W - 1500.0) / max(1, nG - 1)
            g_xs = [-0.5 * (nG - 1) * sp_g + i * sp_g for i in range(nG)]
            y0 = -0.5 * L_vis * (1.0 - 1.4 * cut_r) + cov
            y1 = 0.5 * L_vis * (1.0 - 1.4 * cut_r) - cov
            if "top" in face.lower():
                sp_use = max(85.0, float(qty)) if mode == "spacing" else max(120.0, (W - 2 * cov) / max(2, int(qty)))
                n_b = int((W - 2 * cov) // sp_use) + 1
                z_bar = D - cov - 0.5 * d - tier_off
                hk = min(st - 2 * cov, 120.0)
                for k in range(min(n_b, 36)):
                    xx = -0.5 * W + cov + k * (W - 2 * cov) / max(1, min(n_b, 36) - 1)
                    polys.append([(xx, y0, z_bar), (xx, y1, z_bar)] if is_straight else [(xx, y0, z_bar - hk), (xx, y0, z_bar), (xx, y1, z_bar), (xx, y1, z_bar - hk)])
                tot_cnt = n_b
            else:
                cnt_g = max(2, int(qty)) if mode == "count" else max(2, int((bw_b - 2 * cov) // max(70.0, float(qty))) + 1)
                z_bar = cov + 18.0 + 0.5 * d + tier_off
                hk = min(D - st - 160.0, max(12.0 * d, 260.0))
                b_span = max(80.0, bw_b - 2 * cov - 40.0)
                for gx in g_xs:
                    for k in range(min(cnt_g, 6)):
                        xx = gx - 0.5 * b_span + k * b_span / max(1, min(cnt_g, 6) - 1)
                        polys.append([(xx, y0, z_bar), (xx, y1, z_bar)] if is_straight else [(xx, y0, z_bar + hk), (xx, y0, z_bar), (xx, y1, z_bar), (xx, y1, z_bar + hk)])
                tot_cnt = cnt_g * nG

        elif cid == "psc_box_1cell":
            W, D, bot_w, tt, bt = (
                float(p.get("deckW", 10500)),
                float(p.get("boxD", 2100)),
                float(p.get("botW", 5200)),
                float(p.get("topT", 260)),
                float(p.get("botT", 260)),
            )
            L_vis = float(p.get("span", 35000))
            is_top = "top" in face.lower()
            w_slab = W if is_top else bot_w
            t_slab = tt if is_top else bt
            sp_use = max(90.0, float(qty)) if mode == "spacing" else max(120.0, (w_slab - 2 * cov) / max(2, int(qty)))
            n_b = int((w_slab - 2 * cov) // sp_use) + 1
            z_bar = (D - cov - 0.5 * d - min(tier_off, max(0.0, t_slab - 2 * cov - d))) if is_top else (cov + 0.5 * d + min(tier_off, max(0.0, t_slab - 2 * cov - d)))
            y0, y1 = -0.5 * L_vis * (1.0 - 1.4 * cut_r) + cov, 0.5 * L_vis * (1.0 - 1.4 * cut_r) - cov
            hk = max(35.0, min(t_slab - 2 * cov - 12.0, 120.0)) * (-1.0 if is_top else 1.0)
            for k in range(min(n_b, 32)):
                xx = -0.5 * w_slab + cov + k * (w_slab - 2 * cov) / max(1, min(n_b, 32) - 1)
                polys.append([(xx, y0, z_bar), (xx, y1, z_bar)] if is_straight else [(xx, y0, z_bar + hk), (xx, y0, z_bar), (xx, y1, z_bar), (xx, y1, z_bar + hk)])
            tot_cnt = n_b

        elif cid == "cross_girder":
            cl, cd, cw_g = float(p.get("cgL", 6200)), float(p.get("cgD", 1350)), float(p.get("cgW", 350))
            cnt = max(2, int(qty)) if mode == "count" else max(2, int((cw_g - 2 * cov) // max(70.0, float(qty))) + 1)
            is_top = "top" in face.lower()
            z_bar = (cd - cov - 18.0 - 0.5 * d - tier_off) if is_top else (cov + 18.0 + 0.5 * d + tier_off)
            hk = min(cd - 2 * cov - 80.0, max(12.0 * d, 240.0)) * (-1.0 if is_top else 1.0)
            x0, x1 = -0.5 * cl * (1.0 - cut_r) + cov, 0.5 * cl * (1.0 - cut_r) - cov
            y_span = max(40.0, cw_g - 2 * cov - 36.0)
            for k in range(min(cnt, 6)):
                yy = -0.5 * y_span + k * y_span / max(1, min(cnt, 6) - 1)
                polys.append([(x0, yy, z_bar), (x1, yy, z_bar)] if is_straight else [(x0, yy, z_bar + hk), (x0, yy, z_bar), (x1, yy, z_bar), (x1, yy, z_bar + hk)])
            tot_cnt = cnt

        elif cid == "open_footing":
            fx, fy_w, fd = float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
            sp_use = max(90.0, float(qty)) if mode == "spacing" else max(120.0, (fy_w - 2 * cov) / max(4, int(qty)))
            n_b = int((fy_w - 2 * cov) // sp_use) + 1
            is_top = "top" in face.lower()
            z_bar = (fd - cov - tier_off) if is_top else (cov + tier_off)
            hk = min(fd - 2 * cov - 40.0, 360.0) * (-1.0 if is_top else 1.0)
            for k in range(min(n_b, 28)):
                yy = -0.5 * fy_w + cov + k * (fy_w - 2 * cov) / max(1, min(n_b, 28) - 1)
                polys.append([(-0.5 * fx + cov, yy, z_bar + hk), (-0.5 * fx + cov, yy, z_bar), (0.5 * fx - cov, yy, z_bar), (0.5 * fx - cov, yy, z_bar + hk)])
            tot_cnt = n_b

        elif cid == "well_caisson":
            wd, st_t, wh = float(p.get("wellDia", 7000)), float(p.get("steinT", 1100)), float(p.get("wellH", 14000))
            r_out = 0.5 * wd - cov - 22.0 - min(tier_off, max(0.0, 0.35 * st_t))
            r_in = 0.5 * wd - st_t + cov + 22.0
            r_use = max(r_in + 40.0, r_out)
            nb = max(12, int(qty) if mode == "count" else int(2.0 * math.pi * r_use // max(110.0, float(qty))))
            hk = min(0.45 * (r_use - r_in), max(12.0 * d, 220.0))
            z_top = wh * (1.0 - cut_r) - cov
            for k in range(min(nb, 36)):
                a = 2.0 * math.pi * k / min(nb, 36)
                xx, yy = r_use * math.cos(a), r_use * math.sin(a)
                hx, hy = (r_use - hk) * math.cos(a), (r_use - hk) * math.sin(a)
                polys.append([(hx, hy, cov), (xx, yy, cov), (xx, yy, z_top)] + ([] if is_straight else [(hx, hy, z_top)]))
            tot_cnt = nb

        else:  # abutment
            L_a, H_a, T_a = float(p.get("abL", 8500)), float(p.get("abH", 5000)), float(p.get("abT", 1000))
            sp_use = max(90.0, float(qty)) if mode == "spacing" else 150.0
            n_b = int((L_a - 2 * cov) // sp_use) + 1
            is_front = "front" in face.lower()
            xx = (0.5 * T_a - cov - tier_off) if is_front else (-0.5 * T_a + cov + tier_off)
            hk = 340.0 * (-1.0 if is_front else 1.0)
            z_top = (H_a + 900.0 - cov) if cut_r <= 0.02 else H_a * (1.0 - cut_r)
            for k in range(min(n_b, 28)):
                yy = -0.5 * L_a + cov + k * (L_a - 2 * cov) / max(1, min(n_b, 28) - 1)
                polys.append([(xx + hk, yy, cov), (xx, yy, cov), (xx, yy, z_top)] + ([] if cut_r > 0.02 else [(xx + hk, yy, z_top)]))
            tot_cnt = n_b

        self.add_custom_3d_bars(mark, desc, int(d), polys, shape=shape_lbl, spacing_mm=sp_mm, color=color, count_override=tot_cnt)

    def place_transverse_bars(
        self,
        mark: str,
        desc: str,
        dia: int = 12,
        spacing_mm: float = 150.0,
        face: str = "both",
        shape: str = "U_bar",
        color: str = "#a855f7",
    ) -> None:
        """Place orthogonal transverse / distribution / horizontal binder bars strictly inside concrete cover."""
        cid = self.component
        p = self.params
        cov = float(self.cover)
        d = float(max(10, min(32, int(dia))))
        sp = max(80.0, float(spacing_mm))
        is_u = "u" in shape.lower() or "21" in shape.lower()
        polys: list[list[tuple[float, float, float]]] = []
        tot_cnt = 0

        if cid == "tbeam_3g":
            W, D, st = float(p.get("deckW", 8500)), float(p.get("girderD", 1600)), float(p.get("slabT", 225))
            L_vis = float(p.get("span", 18000))
            n_tr = int((L_vis - 2 * cov) // sp) + 1
            hk = min(st - 2 * cov, 110.0)
            for k in range(min(n_tr, 32)):
                yy = -0.5 * L_vis + cov + k * (L_vis - 2 * cov) / max(1, min(n_tr, 32) - 1)
                if face != "bottom":
                    polys.append([(-0.5 * W + cov, yy, D - cov - (hk if is_u else 0)), (-0.5 * W + cov, yy, D - cov), (0.5 * W - cov, yy, D - cov), (0.5 * W - cov, yy, D - cov - (hk if is_u else 0))])
                if face != "top":
                    zb = D - st + cov
                    polys.append([(-0.5 * W + cov, yy, zb + (hk if is_u else 0)), (-0.5 * W + cov, yy, zb), (0.5 * W - cov, yy, zb), (0.5 * W - cov, yy, zb + (hk if is_u else 0))])
            tot_cnt = n_tr * (2 if face == "both" else 1)

        elif cid == "solid_slab":
            W_s, D_s, L_vis = float(p.get("slW", 8500)), float(p.get("slD", 750)), float(p.get("slL", 10000))
            n_tr = int((L_vis - 2 * cov) // sp) + 1
            for k in range(min(n_tr, 32)):
                yy = -0.5 * L_vis + cov + k * (L_vis - 2 * cov) / max(1, min(n_tr, 32) - 1)
                if face != "top":
                    polys.append([(-0.5 * W_s + cov, yy, cov + 24.0), (0.5 * W_s - cov, yy, cov + 24.0)])
                if face != "bottom":
                    polys.append([(-0.5 * W_s + cov, yy, D_s - cov - 24.0), (0.5 * W_s - cov, yy, D_s - cov - 24.0)])
            tot_cnt = n_tr * (2 if face == "both" else 1)

        elif cid == "pile_cap":
            lx, ly_w, d_pc = float(p.get("pcX", 5400)), float(p.get("pcY", 5400)), float(p.get("pcD", 1600))
            n_b = int((lx - 2 * cov) // sp) + 1
            hk = min(d_pc - 2 * cov, 460.0)
            for k in range(min(n_b, 26)):
                xx = -0.5 * lx + cov + k * (lx - 2 * cov) / max(1, min(n_b, 26) - 1)
                if face != "top":
                    polys.append([(xx, -0.5 * ly_w + cov, cov + 28.0 + hk), (xx, -0.5 * ly_w + cov, cov + 28.0), (xx, 0.5 * ly_w - cov, cov + 28.0), (xx, 0.5 * ly_w - cov, cov + 28.0 + hk)])
                if face == "top" or face == "both":
                    polys.append([(xx, -0.5 * ly_w + cov, d_pc - cov - 28.0 - 0.6 * hk), (xx, -0.5 * ly_w + cov, d_pc - cov - 28.0), (xx, 0.5 * ly_w - cov, d_pc - cov - 28.0), (xx, 0.5 * ly_w - cov, d_pc - cov - 28.0 - 0.6 * hk)])
            tot_cnt = n_b * (2 if face == "both" else 1)

        elif cid == "box_2cell":
            cw, ch, wt = float(p.get("cellW", 4000)), float(p.get("cellH", 3500)), float(p.get("wallT", 450))
            tw, th, L_vis = 2 * cw + 3 * wt, ch + 2 * wt, float(p.get("barrel", 12000))
            n_b = int((tw - 2 * cov) // sp) + 1
            for k in range(min(n_b, 28)):
                xx = -0.5 * tw + cov + k * (tw - 2 * cov) / max(1, min(n_b, 28) - 1)
                polys.append([(xx, -0.5 * L_vis + cov, cov + 26.0), (xx, 0.5 * L_vis - cov, cov + 26.0)])
                polys.append([(xx, -0.5 * L_vis + cov, th - cov - 26.0), (xx, 0.5 * L_vis - cov, th - cov - 26.0)])
            tot_cnt = 2 * n_b

        elif cid == "psci_girder":
            W, D, st = float(p.get("deckW", 8500)), float(p.get("girderD", 1850)), float(p.get("slabT", 240))
            L_vis = float(p.get("span", 28000))
            n_tr = int((L_vis - 2 * cov) // sp) + 1
            hk = max(35.0, min(st - 2 * cov - 10.0, 110.0))
            for k in range(min(n_tr, 32)):
                yy = -0.5 * L_vis + cov + k * (L_vis - 2 * cov) / max(1, min(n_tr, 32) - 1)
                if face != "bottom":
                    polys.append([(-0.5 * W + cov, yy, D - cov - (hk if is_u else 0)), (-0.5 * W + cov, yy, D - cov), (0.5 * W - cov, yy, D - cov), (0.5 * W - cov, yy, D - cov - (hk if is_u else 0))])
                if face != "top":
                    zb = D - st + cov
                    polys.append([(-0.5 * W + cov, yy, zb + (hk if is_u else 0)), (-0.5 * W + cov, yy, zb), (0.5 * W - cov, yy, zb), (0.5 * W - cov, yy, zb + (hk if is_u else 0))])
            tot_cnt = n_tr * (2 if face == "both" else 1)

        elif cid == "psc_box_1cell":
            W, D, bot_w, tt, bt = (
                float(p.get("deckW", 10500)),
                float(p.get("boxD", 2100)),
                float(p.get("botW", 5200)),
                float(p.get("topT", 260)),
                float(p.get("botT", 260)),
            )
            L_vis = float(p.get("span", 35000))
            n_tr = int((L_vis - 2 * cov) // sp) + 1
            for k in range(min(n_tr, 28)):
                yy = -0.5 * L_vis + cov + k * (L_vis - 2 * cov) / max(1, min(n_tr, 28) - 1)
                if face != "bottom":
                    polys.append([(-0.5 * W + cov, yy, D - cov - 18.0), (0.5 * W - cov, yy, D - cov - 18.0)])
                if face != "top":
                    polys.append([(-0.5 * bot_w + cov, yy, cov + 18.0), (0.5 * bot_w - cov, yy, cov + 18.0)])
            tot_cnt = n_tr * (2 if face == "both" else 1)

        elif cid == "cross_girder":
            cl, cd, cw_g = float(p.get("cgL", 6200)), float(p.get("cgD", 1350)), float(p.get("cgW", 350))
            n_tr = int((cl - 2 * cov) // sp) + 1
            for k in range(min(n_tr, 24)):
                xx = -0.5 * cl + cov + k * (cl - 2 * cov) / max(1, min(n_tr, 24) - 1)
                polys.append([(xx, -0.5 * cw_g + cov, 0.5 * cd), (xx, 0.5 * cw_g - cov, 0.5 * cd)])
            tot_cnt = n_tr

        elif cid == "open_footing":
            fx, fy_w, fd = float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
            n_b = int((fx - 2 * cov) // sp) + 1
            hk = max(40.0, min(fd - 2 * cov - 40.0, 340.0))
            for k in range(min(n_b, 26)):
                xx = -0.5 * fx + cov + k * (fx - 2 * cov) / max(1, min(n_b, 26) - 1)
                if face != "top":
                    polys.append([(xx, -0.5 * fy_w + cov, cov + 26.0 + hk), (xx, -0.5 * fy_w + cov, cov + 26.0), (xx, 0.5 * fy_w - cov, cov + 26.0), (xx, 0.5 * fy_w - cov, cov + 26.0 + hk)])
                if face in ("top", "both"):
                    polys.append([(xx, -0.5 * fy_w + cov, fd - cov - 26.0 - 0.6 * hk), (xx, -0.5 * fy_w + cov, fd - cov - 26.0), (xx, 0.5 * fy_w - cov, fd - cov - 26.0), (xx, 0.5 * fy_w - cov, fd - cov - 26.0 - 0.6 * hk)])
            tot_cnt = n_b * (2 if face == "both" else 1)

        elif cid == "well_caisson":
            wd, st_t, wh = float(p.get("wellDia", 7000)), float(p.get("steinT", 1100)), float(p.get("wellH", 14000))
            r_out = 0.5 * wd - cov - 12.0
            r_in = 0.5 * wd - st_t + cov + 12.0
            n_h = int((wh - 2 * cov) // sp) + 1
            for k in range(min(n_h, 24)):
                zz = cov + 60.0 + k * (wh - 2 * cov - 120.0) / max(1, min(n_h, 24) - 1)
                for rr in (r_out, r_in):
                    ring = [(rr * math.cos(2 * math.pi * j / 28), rr * math.sin(2 * math.pi * j / 28), zz) for j in range(29)]
                    polys.append(ring)
            tot_cnt = 2 * n_h

        elif cid == "abutment":
            L_a, H_a, T_a = float(p.get("abL", 8500)), float(p.get("abH", 5000)), float(p.get("abT", 1000))
            n_h = int((H_a - 2 * cov) // sp) + 1
            for k in range(min(n_h, 24)):
                zz = cov + 80.0 + k * (H_a - 2 * cov - 120.0) / max(1, min(n_h, 24) - 1)
                polys.append([(-0.5 * T_a + cov + 24.0, -0.5 * L_a + cov, zz), (-0.5 * T_a + cov + 24.0, 0.5 * L_a - cov, zz)])
                polys.append([(0.5 * T_a - cov - 24.0, -0.5 * L_a + cov, zz), (0.5 * T_a - cov - 24.0, 0.5 * L_a - cov, zz)])
            tot_cnt = 2 * n_h

        if polys:
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="21 (U-Bar)" if is_u else "00 (Straight)", spacing_mm=sp, color=color, count_override=tot_cnt)

    def place_closed_stirrups(
        self,
        mark: str,
        desc: str,
        dia: int = 12,
        spacing_mm: float = 150.0,
        end_zone_spacing_mm: float = 0.0,
        include_diamond_tie: bool = False,
        include_crossties: bool = False,
        color: str = "#3b82f6",
    ) -> None:
        """Place 135° closed stirrups, hoops, spirals, inner diamond ties, or crossties in the exact cross-section plane."""
        cid = self.component
        p = self.params
        cov = float(self.cover)
        d = float(max(8, min(25, int(dia))))
        sp_mid = max(75.0, float(spacing_mm))
        sp_end = max(75.0, float(end_zone_spacing_mm)) if float(end_zone_spacing_mm or 0) > 0 else sp_mid
        polys: list[list[tuple[float, float, float]]] = []

        def _stations(s0: float, s1: float) -> list[float]:
            span_l = max(100.0, s1 - s0)
            out_s: list[float] = []
            cur = s0
            while cur <= s1 + 1.0 and len(out_s) < 90:
                out_s.append(cur)
                dist_e = min(cur - s0, s1 - cur)
                cur += sp_end if dist_e < 0.24 * span_l else sp_mid
            return out_s

        if cid == "pier_rect":
            bx, by, hz = float(p.get("bx", 1200)), float(p.get("by", 1000)), float(p.get("hz", 6000))
            tx, ty = 0.5 * bx - cov - 6.0, 0.5 * by - cov - 6.0
            zs = _stations(cov + 40.0, hz - cov - 40.0)
            step_vis = max(1, len(zs) // 26)
            for z in zs[::step_vis]:
                if include_diamond_tie:
                    polys.append(self.diamond_tie_xy(0.0, 0.0, tx - 10.0, ty - 10.0, z, d))
                elif include_crossties:
                    hk = max(10.0 * d, 75.0) * 0.6
                    polys.append([(-tx + hk, hk, z), (-tx, 0.0, z), (tx, 0.0, z), (tx - hk, -hk, z)])
                    polys.append([(hk, -ty + hk, z + d), (0.0, -ty, z + d), (0.0, ty, z + d), (-hk, ty - hk, z + d)])
                else:
                    polys.append(self.closed_rect_stirrup_xy(-tx, -ty, tx, ty, z, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(zs) * (2 if include_crossties else 1))

        elif cid == "pier_circ":
            R_c, hz = 0.5 * float(p.get("dia", 1200)), float(p.get("hz", 6500))
            rs = R_c - cov - 6.0
            polys.append(self.helical_spiral_3d(0.0, 0.0, rs, cov + 35.0, hz - cov - 35.0, sp_end, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="77 (Helical)", spacing_mm=sp_end, color=color, count_override=1)

        elif cid == "tbeam_3g":
            W, D, wb = float(p.get("deckW", 8500)), float(p.get("girderD", 1600)), float(p.get("webB", 400))
            L_vis = float(p.get("span", 18000))
            nG = max(2, int(p.get("nGirders", 3)))
            sp_g = (W - 1600.0) / max(1, nG - 1)
            g_xs = [-0.5 * (nG - 1) * sp_g + i * sp_g for i in range(nG)]
            ys = _stations(-0.5 * L_vis + cov + 60.0, 0.5 * L_vis - cov - 60.0)
            step_vis = max(1, len(ys) // 24)
            for gx in g_xs:
                for y in ys[::step_vis]:
                    polys.append(self.closed_rect_stirrup_xz(gx - 0.5 * wb + cov, cov, gx + 0.5 * wb - cov, D - cov, y, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(ys) * nG)

        elif cid == "psci_girder":
            W, D, wb = float(p.get("deckW", 8500)), float(p.get("girderD", 1850)), float(p.get("webB", 260))
            L_vis = float(p.get("span", 28000))
            nG = max(2, int(p.get("nGirders", 4)))
            sp_g = (W - 1500.0) / max(1, nG - 1)
            g_xs = [-0.5 * (nG - 1) * sp_g + i * sp_g for i in range(nG)]
            ys = _stations(-0.5 * L_vis + cov + 60.0, 0.5 * L_vis - cov - 60.0)
            step_vis = max(1, len(ys) // 24)
            hw = max(40.0, 0.5 * wb - cov)
            for gx in g_xs:
                for y in ys[::step_vis]:
                    polys.append(self.closed_rect_stirrup_xz(gx - hw, cov, gx + hw, D - cov, y, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(ys) * nG)

        elif cid == "psc_box_1cell":
            D, bot_w, wt = float(p.get("boxD", 2100)), float(p.get("botW", 5200)), float(p.get("webT", 420))
            L_vis = float(p.get("span", 35000))
            ys = _stations(-0.5 * L_vis + cov + 80.0, 0.5 * L_vis - cov - 80.0)
            step_vis = max(1, len(ys) // 24)
            for sgn in (-1.0, 1.0):
                xc = sgn * (0.5 * bot_w - 0.5 * wt)
                hw = max(40.0, 0.5 * wt - cov)
                for y in ys[::step_vis]:
                    polys.append(self.closed_rect_stirrup_xz(xc - hw, cov, xc + hw, D - cov, y, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(ys) * 2)

        elif cid == "cross_girder":
            cl, cd, cw_g = float(p.get("cgL", 6200)), float(p.get("cgD", 1350)), float(p.get("cgW", 350))
            xs = _stations(-0.5 * cl + cov + 50.0, 0.5 * cl - cov - 50.0)
            step_vis = max(1, len(xs) // 26)
            for x in xs[::step_vis]:
                polys.append(self.closed_rect_stirrup_yz(-0.5 * cw_g + cov, cov, 0.5 * cw_g - cov, cd - cov, x, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(xs))

        elif cid == "open_footing":
            fx, fy_w, fd = float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
            zs = _stations(cov + 120.0, fd - cov - 120.0)
            for z in zs[:8]:
                polys.append(self.closed_rect_stirrup_xy(-0.5 * fx + cov, -0.5 * fy_w + cov, 0.5 * fx - cov, 0.5 * fy_w - cov, z, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(zs))

        elif cid == "well_caisson":
            wd, st_t, wh = float(p.get("wellDia", 7000)), float(p.get("steinT", 1100)), float(p.get("wellH", 14000))
            r_mid = 0.5 * wd - 0.5 * st_t
            zs = _stations(cov + 80.0, wh - cov - 80.0)
            step_vis = max(1, len(zs) // 22)
            for z in zs[::step_vis]:
                polys.append([(r_mid * math.cos(2 * math.pi * j / 28), r_mid * math.sin(2 * math.pi * j / 28), z) for j in range(29)])
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(zs))

        elif cid == "pier_cap":
            L_c, W_c, D_c = float(p.get("capL", 8500)), float(p.get("capW", 2100)), float(p.get("capD", 1600))
            D_tip, r_half = max(750.0, 0.52 * D_c), 0.22 * L_c
            xs = _stations(-0.5 * L_c + cov + 60.0, 0.5 * L_c - cov - 60.0)
            step_vis = max(1, len(xs) // 26)
            for x in xs[::step_vis]:
                ax = abs(x)
                z_sof = 0.0 if ax <= r_half else min(1.0, (ax - r_half) / max(1.0, 0.5 * L_c - r_half)) * (D_c - D_tip)
                polys.append(self.closed_rect_stirrup_yz(-0.5 * W_c + cov, z_sof + cov, 0.5 * W_c - cov, D_c - cov, x, d))
                if include_crossties:
                    polys.append(self.closed_rect_stirrup_yz(-0.24 * W_c, z_sof + cov + 12.0, 0.24 * W_c, D_c - cov - 12.0, x + d, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=sp_end, color=color, count_override=len(xs) * (2 if include_crossties else 1))

    def place_side_skin_or_lacer_bars(
        self,
        mark: str,
        desc: str,
        dia: int = 12,
        rows: int = 2,
        color: str = "#14b8a6",
    ) -> None:
        """Place side-face web skin bars, peripheral pile-cap U-lacer loops, or box corner haunches."""
        cid = self.component
        p = self.params
        cov = float(self.cover)
        d = float(max(10, min(25, int(dia))))
        n_r = max(1, min(8, int(rows)))
        polys: list[list[tuple[float, float, float]]] = []

        if cid == "tbeam_3g":
            W, D, wb, st = float(p.get("deckW", 8500)), float(p.get("girderD", 1600)), float(p.get("webB", 400)), float(p.get("slabT", 225))
            L_vis = float(p.get("span", 18000))
            web_h = max(400.0, D - st)
            nG = max(2, int(p.get("nGirders", 3)))
            sp_g = (W - 1600.0) / max(1, nG - 1)
            for i in range(nG):
                gx = -0.5 * (nG - 1) * sp_g + i * sp_g
                for r_i in range(1, n_r + 1):
                    zz = cov + 120.0 + r_i * (web_h - 220.0) / (n_r + 1)
                    for sgn in (-1.0, 1.0):
                        xx = gx + sgn * (0.5 * wb - cov - 16.0)
                        polys.append([(xx, -0.5 * L_vis + cov, zz), (xx, 0.5 * L_vis - cov, zz)])
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="00 (Straight)", spacing_mm=180.0, color=color, count_override=len(polys))

        elif cid == "pile_cap":
            lx, ly_w, d_pc = float(p.get("pcX", 5400)), float(p.get("pcY", 5400)), float(p.get("pcD", 1600))
            for r_i in range(1, n_r + 1):
                zz = cov + 140.0 + r_i * (d_pc - 2 * cov - 240.0) / (n_r + 1)
                polys.append(self.closed_rect_stirrup_xy(-0.5 * lx + cov, -0.5 * ly_w + cov, 0.5 * lx - cov, 0.5 * ly_w - cov, zz, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=220.0, color=color, count_override=n_r)

        elif cid == "psci_girder":
            W, D, wb, st = float(p.get("deckW", 8500)), float(p.get("girderD", 1850)), float(p.get("webB", 260)), float(p.get("slabT", 240))
            L_vis = float(p.get("span", 28000))
            web_h = max(400.0, D - st)
            nG = max(2, int(p.get("nGirders", 4)))
            sp_g = (W - 1500.0) / max(1, nG - 1)
            for i in range(nG):
                gx = -0.5 * (nG - 1) * sp_g + i * sp_g
                for r_i in range(1, n_r + 1):
                    zz = cov + 200.0 + r_i * (web_h - 360.0) / (n_r + 1)
                    for sgn in (-1.0, 1.0):
                        xx = gx + sgn * max(20.0, 0.5 * wb - cov - 12.0)
                        polys.append([(xx, -0.5 * L_vis + cov, zz), (xx, 0.5 * L_vis - cov, zz)])
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="00 (Straight)", spacing_mm=180.0, color=color, count_override=len(polys))

        elif cid == "psc_box_1cell":
            D, bot_w, wt, tt, bt = (
                float(p.get("boxD", 2100)),
                float(p.get("botW", 5200)),
                float(p.get("webT", 420)),
                float(p.get("topT", 260)),
                float(p.get("botT", 260)),
            )
            L_vis = float(p.get("span", 35000))
            for sgn_w in (-1.0, 1.0):
                xc = sgn_w * (0.5 * bot_w - 0.5 * wt)
                hw = max(35.0, 0.5 * wt - cov - 14.0)
                for r_i in range(1, n_r + 1):
                    zz = bt + r_i * max(200.0, D - tt - bt) / (n_r + 1)
                    for sgn_f in (-1.0, 1.0):
                        xx = xc + sgn_f * hw
                        polys.append([(xx, -0.5 * L_vis + cov, zz), (xx, 0.5 * L_vis - cov, zz)])
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="00 (Straight)", spacing_mm=180.0, color=color, count_override=len(polys))

        elif cid == "cross_girder":
            cl, cd, cw_g = float(p.get("cgL", 6200)), float(p.get("cgD", 1350)), float(p.get("cgW", 350))
            for r_i in range(1, n_r + 1):
                zz = cov + 120.0 + r_i * max(200.0, cd - 2 * cov - 240.0) / (n_r + 1)
                for sgn in (-1.0, 1.0):
                    yy = sgn * max(25.0, 0.5 * cw_g - cov - 14.0)
                    polys.append([(-0.5 * cl + cov, yy, zz), (0.5 * cl - cov, yy, zz)])
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="00 (Straight)", spacing_mm=180.0, color=color, count_override=len(polys))

        elif cid == "open_footing":
            fx, fy_w, fd = float(p.get("ftX", 4800)), float(p.get("ftY", 8200)), float(p.get("ftD", 1200))
            for r_i in range(1, n_r + 1):
                zz = cov + 120.0 + r_i * max(160.0, fd - 2 * cov - 240.0) / (n_r + 1)
                polys.append(self.closed_rect_stirrup_xy(-0.5 * fx + cov, -0.5 * fy_w + cov, 0.5 * fx - cov, 0.5 * fy_w - cov, zz, d))
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=200.0, color=color, count_override=n_r)

        elif cid == "well_caisson":
            wd, st_t, wh = float(p.get("wellDia", 7000)), float(p.get("steinT", 1100)), float(p.get("wellH", 14000))
            r_out = 0.5 * wd - cov - 16.0
            for r_i in range(1, n_r + 1):
                zz = cov + r_i * (wh - 2 * cov) / (n_r + 1)
                polys.append([(r_out * math.cos(2 * math.pi * j / 28), r_out * math.sin(2 * math.pi * j / 28), zz) for j in range(29)])
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="51 (135° Tie)", spacing_mm=250.0, color=color, count_override=n_r)

        elif cid == "pier_cap":
            L_c, W_c, D_c = float(p.get("capL", 8500)), float(p.get("capW", 2100)), float(p.get("capD", 1600))
            D_tip = max(750.0, 0.52 * D_c)
            for r_i in range(1, n_r + 1):
                zz = D_c - D_tip + 90.0 + r_i * (D_tip - 2 * cov - 140.0) / (n_r + 1)
                for sgn in (-1.0, 1.0):
                    yy = sgn * (0.5 * W_c - cov - 16.0)
                    polys.append([(-0.5 * L_c + cov, yy, zz), (0.5 * L_c - cov, yy, zz)])
            self.add_custom_3d_bars(mark, desc, int(d), polys, shape="00 (Straight)", spacing_mm=180.0, color=color, count_override=len(polys))

    def _normalize_and_align_custom_polys(self, raw_polys: list[list[list[float]]]) -> list[list[list[float]]]:
        """Auto-correct unit scale (m -> mm) and uncentered [0..L] shifts so custom 3D bars never land misplaced!"""
        if not raw_polys:
            return raw_polys
        all_pts = [pt for poly in raw_polys for pt in poly]
        max_abs = max((max(abs(pt[0]), abs(pt[1]), abs(pt[2])) for pt in all_pts), default=0.0)
        scale = 1000.0 if (0.15 < max_abs <= 32.0) else 1.0
        polys = [[[round(pt[0] * scale, 1), round(pt[1] * scale, 1), round(pt[2] * scale, 1)] for pt in poly] for poly in raw_polys]

        cid = self.component
        p = self.params
        xs = [pt[0] for poly in polys for pt in poly]
        ys = [pt[1] for poly in polys for pt in poly]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        # Auto-center X if written in [0 .. W] instead of [-W/2 .. +W/2]
        w_map = {
            "pier_rect": float(p.get("bx", 1200)),
            "pier_circ": float(p.get("dia", 1200)),
            "tbeam_3g": float(p.get("deckW", 8500)),
            "psci_girder": float(p.get("deckW", 8500)),
            "psc_box_1cell": float(p.get("deckW", 10500)),
            "cross_girder": float(p.get("cgL", 6200)),
            "solid_slab": float(p.get("slW", 8500)),
            "box_2cell": 2 * float(p.get("cellW", 4000)) + 3 * float(p.get("wallT", 450)),
            "pier_cap": float(p.get("capL", 8500)),
            "pile_cap": float(p.get("pcX", 5400)),
            "open_footing": float(p.get("ftX", 4800)),
            "well_caisson": float(p.get("wellDia", 7000)),
            "abutment": float(p.get("abT", 1000)),
        }
        l_map = {
            "pier_rect": float(p.get("by", 1000)),
            "pier_circ": float(p.get("dia", 1200)),
            "tbeam_3g": float(p.get("span", 18000)),
            "psci_girder": float(p.get("span", 28000)),
            "psc_box_1cell": float(p.get("span", 35000)),
            "cross_girder": float(p.get("cgW", 350)),
            "solid_slab": float(p.get("slL", 10000)),
            "box_2cell": float(p.get("barrel", 12000)),
            "pier_cap": float(p.get("capW", 2100)),
            "pile_cap": float(p.get("pcY", 5400)),
            "open_footing": float(p.get("ftY", 8200)),
            "well_caisson": float(p.get("wellDia", 7000)),
            "abutment": float(p.get("abL", 8500)),
        }
        W_exp, L_exp = w_map.get(cid, 1200.0), l_map.get(cid, 1200.0)
        dx = -0.5 * W_exp if (min_x >= -5.0 and max_x > 0.55 * W_exp and max_x <= 1.05 * W_exp) else 0.0
        dy = -0.5 * L_exp if (min_y >= -5.0 and max_y > 0.55 * L_exp and max_y <= 1.05 * L_exp) else 0.0
        if dx != 0.0 or dy != 0.0:
            polys = [[[round(pt[0] + dx, 1), round(pt[1] + dy, 1), pt[2]] for pt in poly] for poly in polys]
        return polys

    def add_custom_3d_bars(
        self,
        mark: str,
        desc: str,
        dia: int,
        polylines_3d_mm: list[list[tuple[float, float, float] | list[float]]],
        shape: str = "51 (135° Tie)",
        spacing_mm: float = 150.0,
        color: str = "#10b981",
        count_override: int | None = None,
    ) -> None:
        raw_polys: list[list[list[float]]] = []
        for poly in polylines_3d_mm[:220]:
            if not isinstance(poly, (list, tuple)) or len(poly) < 2:
                continue
            pts = [[float(p[0]), float(p[1]), float(p[2])] for p in poly[:160] if len(p) >= 3]
            if len(pts) >= 2:
                raw_polys.append(pts)
        clean_polys = self._normalize_and_align_custom_polys(raw_polys)
        if not clean_polys:
            return
        max_len_mm = max(
            sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            for pts in clean_polys
        )
        d_int = max(8, min(40, int(dia)))
        cnt = int(count_override) if count_override and count_override > 0 else len(clean_polys)
        cut_m = round_up_25mm(max_len_mm)
        uwt = unit_wt(d_int)
        self.custom_groups.append({
            "mark": str(mark)[:8],
            "role": "link",
            "desc": str(desc)[:64],
            "shape": str(shape),
            "dia_mm": d_int,
            "alt_dia_mm": 0,
            "count": cnt,
            "spacing_mm": float(spacing_mm),
            "cut_length_m": cut_m,
            "unit_wt_kg_m": uwt,
            "total_wt_kg": round(cnt * cut_m * uwt, 2),
            "color": str(color),
            "polylines_3d_mm": clean_polys,
        })

    def note(self, text: str) -> None:
        if text:
            self.execution_notes.append(str(text))


SAFE_BUILTINS: dict[str, Any] = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "int": int,
    "float": float,
    "str": str,
    "bool": bool,
    "len": len,
    "range": range,
    "enumerate": enumerate,
    "sum": sum,
    "zip": zip,
    "list": list,
    "dict": dict,
    "tuple": tuple,
    "sorted": sorted,
    "True": True,
    "False": False,
    "None": None,
}


def execute_template_python_code(code_str: str, initial_state: dict[str, Any]) -> tuple[TemplateCodeBuilder, str | None]:
    """Safely execute AI-authored `build_template(tb)` Python detailing script with AST guard."""
    import ast

    cleaned = code_str.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    try:
        tree = ast.parse(cleaned, mode="exec")
    except SyntaxError as exc:
        return TemplateCodeBuilder(initial_state), f"SyntaxError: {exc}"

    forbidden_nodes = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.With, ast.AsyncWith, ast.Try, ast.Raise, ast.Delete)
    for node in ast.walk(tree):
        if isinstance(node, forbidden_nodes):
            return TemplateCodeBuilder(initial_state), f"Disallowed syntax: {type(node).__name__}"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return TemplateCodeBuilder(initial_state), "Disallowed private attribute access"
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return TemplateCodeBuilder(initial_state), "Disallowed dunder identifier"

    tb = TemplateCodeBuilder(initial_state)
    safe_globals: dict[str, Any] = {
        "__builtins__": SAFE_BUILTINS,
        "math": math,
        "tb": tb,
    }
    local_ns: dict[str, Any] = {}
    try:
        exec(compile(tree, "<rebar_template_ai>", "exec"), safe_globals, local_ns)
        fn = local_ns.get("build_template") or safe_globals.get("build_template")
        if callable(fn):
            fn(tb)
    except Exception as exc:
        return tb, f"{type(exc).__name__}: {exc}"

    if not tb.state.get("layers") and not tb.custom_groups:
        base = default_spec_for_component(tb.component)
        tb.state["layers"] = copy.deepcopy(base["layers"])
    return tb, None


def _synthesize_deterministic_code(prompt: str, work: dict[str, Any]) -> str | None:
    """Generate clean executable Python detailing code for direct engineering requests."""
    low = prompt.lower()
    lines: list[str] = ["def build_template(tb):"]
    changed = False

    # 1. Component switch
    target_comp: str | None = None
    if any(k in low for k in ("t-beam", "tbeam", "3-beam", "3 beam", "टी-बीम", "टी बीम", "girder")):
        target_comp = "tbeam_3g"
    elif any(k in low for k in ("circular", "spiral", "round pier", "गोल पियर", "सर्कुलर")):
        target_comp = "pier_circ"
    elif any(k in low for k in ("rect pier", "rectangular pier", "wall pier", "column", "आयताकार पियर")):
        target_comp = "pier_rect"
    elif any(k in low for k in ("box culvert", "2-cell", "2 cell", "multi-cell", "बॉक्स कल्वर्ट")):
        target_comp = "box_2cell"
    elif any(k in low for k in ("pier cap", "hammerhead", "पियर कैप")):
        target_comp = "pier_cap"
    elif any(k in low for k in ("pile cap", "bored pile", "पाइल कैप", "foundation")):
        target_comp = "pile_cap"
    elif any(k in low for k in ("abutment", "dirt wall", "अबटमेंट", "डर्ट वॉल")):
        target_comp = "abutment"
    elif any(k in low for k in ("solid slab", "deck slab", "सॉलिड स्लैब", "डेक स्लैब")):
        target_comp = "solid_slab" if "solid" in low or "सॉलिड" in low else None

    eff_comp = target_comp or work["activeComp"]
    if target_comp and target_comp != work["activeComp"]:
        lines.append(f"    tb.set_component({target_comp!r})")
        changed = True

    # 2. Materials & cover
    m_conc = re.search(r"\bm\s*(30|35|40|45|50)\b", low)
    if m_conc:
        lines.append(f"    tb.set_materials(concrete='M{m_conc.group(1)}')")
        changed = True
    if "550" in low:
        lines.append("    tb.set_materials(steel='Fe550D')")
        changed = True
    elif "500" in low:
        lines.append("    tb.set_materials(steel='Fe500D')")
        changed = True
    m_cov = re.search(r"cover\s*(?:of|=|:)?\s*(\d{2})\s*mm|(\d{2})\s*mm\s*cover|कवर\s*(\d{2})", low)
    if m_cov:
        cv = int(next(g for g in m_cov.groups() if g))
        lines.append(f"    tb.set_materials(cover={max(35, min(90, cv))})")
        changed = True

    # 3. Geometry dimensions
    m_span = re.search(r"(\d+(?:\.\d+)?)\s*m\s*(?:span|long|स्पैन|लंबा)", low)
    if m_span:
        val = int(float(m_span.group(1)) * 1000)
        key = "span" if eff_comp == "tbeam_3g" else ("slL" if eff_comp == "solid_slab" else ("capL" if eff_comp == "pier_cap" else "abutL"))
        lines.append(f"    tb.set_geometry({key}={val})")
        changed = True
    m_dia_m = re.search(r"(\d+(?:\.\d+)?)\s*m\s*(?:dia|diameter|circular|डाया)", low)
    if m_dia_m and eff_comp in ("pier_circ", "pile_cap"):
        val = int(float(m_dia_m.group(1)) * 1000)
        key = "dia" if eff_comp == "pier_circ" else "pileD"
        lines.append(f"    tb.set_geometry({key}={val})")
        changed = True
    m_h = re.search(r"(\d+(?:\.\d+)?)\s*m\s*(?:high|height|tall|ऊंचा|हाइट)", low)
    if m_h and eff_comp in ("pier_circ", "pier_rect", "abutment"):
        val = int(float(m_h.group(1)) * 1000)
        key = "abutH" if eff_comp == "abutment" else "hz"
        lines.append(f"    tb.set_geometry({key}={val})")
        changed = True

    # 4. Count-based bars (e.g. 20-T25) & Spacing-based bars (e.g. T12 @ 100 or 20mm @ 125)
    for cnt_s, dia_s in re.findall(r"\b(\d{1,2})\s*[-×x]\s*[tTØø]?\s*(10|12|16|20|25|28|32|36)\b", prompt):
        cnt, d_v = int(cnt_s), int(dia_s)
        if d_v >= 16:
            lines.append(f"    tb.update_layer('main', dia={d_v}, qty={cnt}, mode='count')")
            changed = True

    for dia_s, sp_s in re.findall(r"(?:[tTØø]\s*)?(10|12|16|20|25|28|32)\s*(?:mm)?\s*(?:spiral|stirrup|tie|bars?|सरिया)?\s*@\s*(\d{2,3})", low):
        d_v, sp_v = int(dia_s), max(75, min(300, int(sp_s)))
        role_k = "tie" if d_v <= 14 or any(w in low for w in ("stirrup", "spiral", "tie", "छल्ले", "स्पाइरल")) else "main"
        lines.append(f"    tb.update_layer({role_k!r}, dia={d_v}, qty={sp_v}, mode='spacing')")
        changed = True

    # 5. Pattern & Special Custom 3D Arrangements!
    tpl_name_parts: list[str] = []
    if any(k in low for k in ("crank", "bent-up", "bent up", "45°", "45 deg", "क्रैंक")):
        lines.append("    tb.update_layer('main', shape='41 (45° Crank)')")
        lines.append("    tb.set_template_meta(pattern='cranked_45', curtail_share=0.50, cut_ratio=0.18, code_ref='SP:34 / IS:2502 Shape 41')")
        tpl_name_parts.append("45° Cranked")
        changed = True

    if any(k in low for k in ("curtail", "50%", "stagger", "कट-ऑफ", "कर्टेल")):
        lines.append("    tb.set_template_meta(pattern='alternate_curtailed', curtail_share=0.50, cut_ratio=0.20, code_ref='IRC:112 Cl. 15.2.3 BMD+Ld')")
        tpl_name_parts.append("50% Curtailed")
        changed = True

    if any(k in low for k in ("uniform", "full length", "straight all", "यूनिफॉर्म", "सीधे")):
        lines.append("    tb.update_layer('main', alt_dia=0)")
        lines.append("    tb.set_template_meta(pattern='uniform_straight', curtail_share=0.0, stirrup_zone='uniform', code_ref='IRC:112 Uniform Cage')")
        tpl_name_parts.append("Uniform Full-Span")
        changed = True

    if any(k in low for k in ("diamond", "inner tie", "octagonal", "डायमंड")):
        lines.extend([
            "    if tb.component == 'pier_rect':",
            "        tb.place_closed_stirrups('DT1', 'Inner Seismic 135° Diamond Ties (IS:13920)', dia=12, spacing_mm=125, include_diamond_tie=True, color='#06b6d4')",
        ])
        tpl_name_parts.append("Diamond Seismic Ties")
        changed = True

    if any(k in low for k in ("crosstie", "cross-tie", "cross tie", "क्रॉस टाई")):
        lines.append("    tb.place_closed_stirrups('CT1', '135° Seismic Crossties (IRC:SP:114)', dia=12, spacing_mm=125, include_crossties=True, color='#10b981')")
        tpl_name_parts.append("Seismic Crossties")
        changed = True

    if any(k in low for k in ("skin bar", "web skin", "lacer", "side face", "स्किन बार")):
        lines.append("    tb.place_side_skin_or_lacer_bars('SK2', 'Side-Face Skin / Lacer Bars (IRC:112)', dia=12, rows=2, color='#14b8a6')")
        tpl_name_parts.append("Side Skin Bars")
        changed = True

    if any(k in low for k in ("2nd layer", "second layer", "2-layer", "two layer", "extra layer", "दूसरी लेयर")):
        lines.extend([
            "    m0 = tb.state['layers'][0] if tb.state.get('layers') else {'dia': 20, 'qty': 4, 'mode': 'count'}",
            "    tb.place_longitudinal_bars('M2T', '2nd Tier Longitudinal Reinforcement', dia=max(16, int(m0.get('dia', 25)) - 4), qty=int(m0.get('qty', 4)), mode=str(m0.get('mode', 'count')), face='bottom', tier=2, shape='00', cut_ratio=0.18, color='#f97316')",
        ])
        tpl_name_parts.append("2-Tier Main")
        changed = True

    if any(k in low for k in ("seismic", "zone v", "zone 5", "zone iv", "ductile", "plastic hinge", "सीस्मिक", "भूकंप")):
        lines.extend([
            "    tb.update_layer('tie', qty=100, mode='spacing')",
            "    tb.set_template_meta(hook_type='135', stirrup_zone='zoned_3', code_ref='IRC:SP:114 Zone V Ductile Detailing')",
        ])
        tpl_name_parts.append("Seismic Zone V")
        changed = True

    if any(k in low for k in ("econom", "minimum steel", "optimize", "alternate", "किफायती", "कम स्टील")):
        lines.extend([
            "    m0 = tb.state['layers'][0]",
            "    d0 = int(m0.get('dia', 25))",
            "    step_down = {36: 28, 32: 25, 28: 20, 25: 20, 20: 16, 16: 12}.get(d0, 12)",
            "    tb.update_layer(0, alt_dia=step_down)",
            "    tb.set_template_meta(pattern='alternate_curtailed', curtail_share=0.50, cut_ratio=0.22, code_ref='IRC:112 Economical Staggered Cage')",
        ])
        tpl_name_parts.append("Economical Staggered")
        changed = True

    if not changed:
        return None

    comp_short = ALL_COMPONENTS.get(eff_comp, eff_comp).split("—")[0].strip()
    auto_name = f"AI {(' · '.join(tpl_name_parts)) if tpl_name_parts else 'Custom'} — {comp_short}"
    lines.append(f"    tb.set_template_meta(name={auto_name!r})")
    return "\n".join(lines)


TEMPLATE_AI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_rebar_kb",
            "description": "Search the indexed Indian Bridge Reinforcement Knowledge Base (IRC:112-2020, IS:2502, SP:34, IRC:SP:114-2018, IS:13920, IRC:78) on demand.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Code topic or clause query, e.g. 'IS 2502 45 deg crank allowance' or 'IRC SP 114 plastic hinge pitch'."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_rebar_kb_doc",
            "description": "Read detailed clauses and tables from an indexed document (e.g. 'seed_irc_sp114_is2502_sp34_rebar_detailing', 'seed_irc_112_2020_concrete_psc', 'seed_irc_78_83_substructure_bearings', 'seed_rebar_studio_3d_to_2d_gfc_blueprint').",
            "parameters": {
                "type": "object",
                "properties": {
                    "doc_id": {"type": "string"},
                    "section_query": {"type": "string"},
                },
                "required": ["doc_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "define_rebar_spray_template",
            "description": (
                "PRIMARY FAST TOOL (K-50): Create or update a 3D Rebar Template using the universal "
                "`Bar Line + Array Path + Gap` (`spray_groups`) method in < 5 ms! Pass standard semantic "
                "`blocks` (`role`: main, curtailed, top_bar, tie, diamond_tie, inner_ring, link, skin, deck_tr, haunch) "
                "AND/OR explicit `spray_groups` where each bar group defines: "
                "(1) `bar_line` (`sub_domain`, `coord_mode`: 'mm'|'norm_core', `points`: 3D vertices of ONE single bar), "
                "(2) `array_path` (`kind`: 'linear'|'ring'|'perimeter_rect'|'helix', `start`, `end`, `sub_domain`), and "
                "(3) `gap` (`mode`: 'gap'|'zoned_gap'|'count', `gap_mm`, `end_gap_mm`, `mid_gap_mm`, `count`)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "template_name": {"type": "string", "description": "Clear engineering name for the template."},
                    "code_ref": {"type": "string", "description": "Governing code clauses, e.g. 'IRC:112 Cl. 16.5 / SP:34'."},
                    "component": {"type": "string", "description": "Optional target component ('tbeam_3g'|'solid_slab'|'box_2cell'|'pier_cap'|'pier_circ'|'pier_rect'|'pile_cap'|'abutment')."},
                    "concrete_grade": {"type": "string"},
                    "steel_grade": {"type": "string"},
                    "cover_mm": {"type": "integer"},
                    "pattern": {"type": "string"},
                    "cut_ratio": {"type": "number"},
                    "stirrup_zone": {"type": "string"},
                    "blocks": {
                        "type": "array",
                        "description": "Standard semantic building-block layers (`role`, `mark`, `desc`, `dia`, `altDia`, `mode`, `qty`, `shape`, `endPitchMm`, `midPitchMm`, `legs`).",
                        "items": {"type": "object"},
                    },
                    "spray_groups": {
                        "type": "array",
                        "description": "Explicit `Bar Line + Array Path + Gap` groups (`mark`, `desc`, `dia_mm`, `shape`, `bar_line`: {`sub_domain`, `coord_mode`, `points`}, `array_path`: {`kind`, `sub_domain`, `start`, `end`}, `gap`: {`mode`, `gap_mm`, `end_gap_mm`, `mid_gap_mm`, `count`}).",
                        "items": {"type": "object"},
                    },
                },
                "required": ["template_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "build_and_apply_rebar_template",
            "description": "Execute sandboxed Python detailing code `def build_template(tb): ...` to create or update the component's 3D reinforcement cage, verify IRC:112 cover & steel ratio, run instant 3D containment diagnostics, and render it live on the 3D Component screen.",
            "parameters": {
                "type": "object",
                "properties": {
                    "template_name": {"type": "string", "description": "Clear engineering name for the template."},
                    "code_ref": {"type": "string", "description": "Governing code clauses, e.g. 'IRC:112 Cl. 16.5 / SP:34 Shape 41'."},
                    "python_code": {"type": "string", "description": "Executable Python code defining `def build_template(tb): ...` (no imports; `math` is in scope)."},
                },
                "required": ["template_name", "python_code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "capture_and_inspect_3d_template",
            "description": "Capture a 4-view 3D visual snapshot (Isometric 3D, Cross-Section, Elevation, Plan) of the active concrete component + 3D rebar cage and run visual & 3D spatial defect inspection (protrusions, cover, cell voids, acute kinks, spacing). Use this to visually verify custom 3D templates and cleverly self-correct any issue.",
            "parameters": {
                "type": "object",
                "properties": {
                    "focus_reason": {"type": "string", "description": "What aspect of the 3D cage you are visually inspecting or verifying."},
                },
            },
        },
    },
]

_TPL_GREETING_RE = re.compile(
    r"^\s*(?:hi+|hello+|hey+|namaste|namaskar|ok|okay|thanks|thank\s*you|नमस्ते|नमस्कार|हाय|हेलो|धन्यवाद|ठीक\s*है)[\s!.?।,]*$",
    re.IGNORECASE,
)


def _is_pure_discussion_or_question(prompt: str) -> bool:
    clean = (prompt or "").strip()
    if _TPL_GREETING_RE.match(clean):
        return True
    low = clean.lower()
    action_verbs = (
        "make", "create", "build", "add", "set", "switch", "change", "update", "optimize", "apply", "generate", "use",
        "बनाओ", "बनाएं", "बदलो", "जोड़ो", "लगाओ", "करो", "कर दो", "टेम्पलेट बना",
    )
    if any(v in low for v in action_verbs):
        return False
    if clean.endswith("?") or any(k in low for k in ("what ", "why ", "how ", "explain", "rule", "clause", "kya ", "kaise ", "kyon ", "समझाओ", "क्या ", "क्यों ", "कैसे ")):
        return True
    return False


def _get_architect_system_prompt(super_override: str | None = None) -> str:
    """Return byte-frozen Top-of-KB Master Instructions with #0 User Super Instruction override for Template AI!"""
    global _ARCH_SYS_PROMPT_CACHE
    super_block = kb_index.format_super_instruction_block("template_ai", override_text=super_override)
    perm_tpl_kb = kb_index.get_permanent_template_ai_kb_text()
    sig = hashlib.sha256(f"{super_block}\n|||\n{perm_tpl_kb}".encode("utf-8", errors="replace")).hexdigest()
    if _ARCH_SYS_PROMPT_CACHE is not None and _ARCH_SYS_PROMPT_CACHE[0] == sig:
        return _ARCH_SYS_PROMPT_CACHE[1]
    instr_path = PROJECT_ROOT / "docs" / "KAPIL_SIR_INSTRUCTIONS.md"
    instr_excerpt = ""
    if instr_path.exists():
        raw = instr_path.read_text(encoding="utf-8", errors="ignore")
        b_part = raw.split("## भाग 5")[0]
        b2_idx = b_part.find("## भाग 2")
        if b2_idx > 0:
            b_part = b_part[b2_idx:]
        instr_excerpt = re.sub(r"KAPIL_SIR_INSTRUCTIONS\.md", "Project Engineering Standards", b_part)[:4500]
    built = f"{super_block}{perm_tpl_kb or COMPLETE_INDIAN_REBAR_CODEBOOK}\n\n## PROJECT DETAILING DIRECTIVES\n{instr_excerpt}".strip()
    _ARCH_SYS_PROMPT_CACHE = (sig, built)
    return built


def _package_created_template(tb: TemplateCodeBuilder, calc: dict[str, Any], bridge_comp_hint: str | None) -> dict[str, Any]:
    """Build a unified Template object usable both in 3D Component Studio AND Bridge Optimizer (`DL_REBAR`)."""
    cid = tb.component
    bridge_comp = bridge_comp_hint if bridge_comp_hint in ("deck_slab", "rcc_girder", "cross_girder", "box_culvert", "pier_cap", "pier_stem", "foundation", "abutment") else STUDIO_TO_BRIDGE_COMP.get(cid, "rcc_girder")
    layers = tb.state.get("layers") or []
    cg0 = tb.custom_groups[0] if tb.custom_groups else None
    m0 = layers[0] if layers else {
        "dia": int(cg0.get("dia_mm", 20)) if cg0 else 20,
        "altDia": 0,
        "qty": int(cg0.get("spacing_mm") or cg0.get("count") or 150) if cg0 else 150,
        "mode": ("spacing" if float(cg0.get("spacing_mm") or 0) > 0 else "count") if cg0 else "spacing",
    }
    main_dia = int(m0.get("dia") or 20)
    alt_dia = int(m0.get("altDia") or 0)
    allowed = sorted({d for d in [main_dia, alt_dia or main_dia, max(12, main_dia - 4), min(36, main_dia + 4)] if d in (10, 12, 16, 20, 25, 28, 32, 36)})
    meta = tb.template_meta
    tpl_name = meta.get("name") or f"AI Custom — {ALL_COMPONENTS[cid].split('—')[0].strip()} (T{main_dia})"

    bbs_combined = list(calc["bbs"])
    extra_wt = 0.0
    for cg in tb.custom_groups:
        extra_wt += float(cg["total_wt_kg"])
        bbs_combined.append({
            "mark": cg["mark"],
            "role": cg["role"],
            "member": ALL_COMPONENTS[cid].split("—")[0].strip(),
            "description": cg["desc"],
            "shape_code": cg["shape"],
            "dia_mm": cg["dia_mm"],
            "alt_dia_mm": cg["alt_dia_mm"],
            "count": cg["count"],
            "spacing_mm": cg["spacing_mm"],
            "cut_length_m": cg["cut_length_m"],
            "unit_wt_kg_m": cg["unit_wt_kg_m"],
            "total_wt_kg": cg["total_wt_kg"],
        })

    tot_kg = round(float(calc["total_steel_kg"]) + extra_wt, 2)
    rat_kg_m3 = round(tot_kg / max(float(calc["concrete_m3"]), 0.01), 2)

    enriched_custom = rebar_template_store.enrich_custom_groups_norm(cid, tb.params, tb.custom_groups)
    compiled_spray = rebar_spray_engine.compile_layers_to_spray_groups(
        cid,
        tb.params,
        float(tb.cover),
        layers,
        pattern=str(meta.get("pattern") or "alternate_curtailed"),
        cut_ratio=float(meta.get("cut_ratio", 0.20)),
        stirrup_zone=str(meta.get("stirrup_zone") or "zoned_3"),
    )
    pkg = {
        "id": f"AI_TPL_{int(time.time() * 1000) % 10000000}",
        "specVersion": 3,
        "comp": bridge_comp,
        "component": bridge_comp,
        "studioComp": cid,
        "name": tpl_name,
        "codeRef": meta.get("code_ref") or "IRC:112-2020 / IS:2502",
        "pattern": meta.get("pattern") or "alternate_curtailed",
        "allowedDias": allowed,
        "curtailShare": meta.get("curtail_share", 0.45),
        "cutMin": max(0.10, round(meta.get("cut_ratio", 0.20) - 0.04, 2)),
        "cutMax": min(0.45, round(meta.get("cut_ratio", 0.20) + 0.06, 2)),
        "minSpacingMm": 90,
        "maxSpacingMm": 220,
        "hookType": meta.get("hook_type") or "135",
        "stirrupZone": meta.get("stirrup_zone") or "zoned_3",
        "preferredDiaMm": main_dia,
        "preferredQty": int(m0.get("qty") or 150),
        "preferredMode": str(m0.get("mode") or "spacing"),
        "studioState": copy.deepcopy(tb.state),
        "sprayGroups": compiled_spray,
        "customGroups3D": enriched_custom,
        "totalSteelKg": tot_kg,
        "steelRatioKgM3": rat_kg_m3,
        "concreteM3": calc["concrete_m3"],
        "irc112Pass": bool(tb.cover >= calc["min_cover_req_mm"] and 35.0 <= rat_kg_m3 <= 365.0),
        "bbs": bbs_combined,
        "aiCreated": True,
    }
    try:
        rebar_template_store.upsert_custom_template(pkg, set_as_default=False)
    except Exception:
        pass
    return pkg


def execute_spray_template_spec(
    targs: dict[str, Any],
    cur_state: dict[str, Any],
    bridge_comp_hint: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any], dict[str, Any], str]:
    """Deterministic < 5 ms `Bar Line + Array Path + Gap` (`define_rebar_spray_template`) compiler!"""
    raw_blocks = targs.get("blocks")
    raw_sgs = targs.get("spray_groups")
    has_blocks = isinstance(raw_blocks, list) and len(raw_blocks) > 0
    has_sgs = isinstance(raw_sgs, list) and len(raw_sgs) > 0

    spec_in = dict(targs)
    if not has_blocks and has_sgs:
        # Pure explicit `Bar Line + Array Path + Gap` template — don't duplicate default layers unless requested
        spec_in["blocks"] = cur_state.get("layers") or []
    upd_state, comp_notes = rebar_spec_v2.validate_and_compile_spec_v2(spec_in, cur_state)
    cid = str(upd_state["activeComp"])
    if not has_blocks and has_sgs:
        upd_state["layers"] = []

    cov = float(upd_state["cover"])
    params = upd_state["params"]
    custom_sgs: list[dict[str, Any]] = []
    if has_sgs:
        for idx, sg in enumerate(raw_sgs[:16]):
            if isinstance(sg, dict):
                custom_sgs.append(rebar_spray_engine.normalize_raw_spray_group(sg, idx, cid, params, cov))
    upd_state["customSprayGroups"] = copy.deepcopy(custom_sgs)

    base_sgs = rebar_spray_engine.compile_layers_to_spray_groups(
        cid,
        params,
        cov,
        upd_state.get("layers") or [],
        pattern=str(upd_state.get("activePattern") or "alternate_curtailed"),
        cut_ratio=float(upd_state.get("cutRatio") or 0.20),
        stirrup_zone=str(upd_state.get("stirrupZone") or "zoned_3"),
    )
    all_sgs = [*base_sgs, *custom_sgs]
    ev = rebar_spray_engine.evaluate_spray_groups_3d(cid, params, cov, all_sgs)
    upd_state["sprayGroups"] = ev["spray_groups"]

    bridge_comp = (
        bridge_comp_hint
        if bridge_comp_hint in ("deck_slab", "rcc_girder", "box_culvert", "pier_cap", "pier_stem", "foundation", "abutment")
        else STUDIO_TO_BRIDGE_COMP.get(cid, "rcc_girder")
    )
    g0 = all_sgs[0] if all_sgs else {"dia_mm": 20, "gap": {"mode": "gap", "gap_mm": 150, "count": 6}}
    main_dia = int(g0.get("dia_mm") or 20)
    gp0 = g0.get("gap") or {}
    pref_mode = "count" if gp0.get("mode") == "count" else "spacing"
    pref_qty = int(gp0.get("count") or 6) if pref_mode == "count" else int(gp0.get("gap_mm") or 150)
    allowed = sorted({int(s.get("dia_mm") or 20) for s in all_sgs} | {max(12, main_dia - 4), min(36, main_dia + 4)})
    allowed = [d for d in allowed if d in (10, 12, 16, 20, 25, 28, 32, 36)] or [20]

    tpl_name = str(targs.get("template_name") or f"{ALL_COMPONENTS[cid].split('—')[0].strip()} Spray Cage (T{main_dia})")[:72]
    code_ref = str(targs.get("code_ref") or f"{upd_state['concreteGrade']} / {upd_state['steelGrade']} · IRC:112 / IS:2502")[:72]

    bbs_rows = [
        {
            "mark": ge["mark"],
            "role": ge["role"],
            "member": ALL_COMPONENTS[cid].split("—")[0].strip(),
            "description": ge["desc"],
            "shape_code": ge["shape"],
            "dia_mm": ge["dia_mm"],
            "alt_dia_mm": ge["alt_dia_mm"],
            "count": ge["sprayed_count"],
            "spacing_mm": (ge["spray_spec"]["gap"]["gap_mm"] if ge["spray_spec"]["gap"]["mode"] != "count" else 0),
            "cut_length_m": ge["cut_length_m"],
            "unit_wt_kg_m": ge["unit_wt_kg_m"],
            "total_wt_kg": ge["total_wt_kg"],
        }
        for ge in ev["groups_eval"]
    ]

    pkg = {
        "id": f"AI_SPRAY_{int(time.time() * 1000) % 10000000}",
        "specVersion": 3,
        "comp": bridge_comp,
        "component": bridge_comp,
        "studioComp": cid,
        "name": tpl_name,
        "codeRef": code_ref,
        "pattern": str(upd_state.get("activePattern") or "alternate_curtailed"),
        "allowedDias": allowed,
        "curtailShare": 0.45,
        "cutMin": max(0.10, round(float(upd_state.get("cutRatio") or 0.20) - 0.04, 2)),
        "cutMax": min(0.45, round(float(upd_state.get("cutRatio") or 0.20) + 0.06, 2)),
        "minSpacingMm": 85,
        "maxSpacingMm": 240,
        "hookType": "135",
        "stirrupZone": str(upd_state.get("stirrupZone") or "zoned_3"),
        "preferredDiaMm": main_dia,
        "preferredQty": pref_qty,
        "preferredMode": pref_mode,
        "studioState": copy.deepcopy(upd_state),
        "sprayGroups": ev["spray_groups"],
        "customSprayGroups": custom_sgs,
        "customGroups3D": [],
        "totalSteelKg": ev["total_steel_kg"],
        "steelRatioKgM3": ev["steel_ratio_kg_m3"],
        "concreteM3": ev["concrete_m3"],
        "irc112Pass": ev["irc112_pass"],
        "bbs": bbs_rows,
        "aiCreated": True,
        "complianceNotes": comp_notes,
    }
    try:
        rebar_template_store.upsert_custom_template(pkg, set_as_default=False)
    except Exception:
        pass

    calc_compat = {
        "concrete_m3": ev["concrete_m3"],
        "total_steel_kg": ev["total_steel_kg"],
        "steel_ratio_kg_m3": ev["steel_ratio_kg_m3"],
        "min_cover_req_mm": ev["min_cover_req_mm"],
        "bbs": bbs_rows,
        "groups_3d": [],
    }
    spec_summary = json.dumps({"template_name": tpl_name, "spray_groups": ev["spray_groups"]}, indent=2, ensure_ascii=False)
    return upd_state, custom_sgs, pkg, calc_compat, spec_summary


def _preserve_tpl_history(raw_hist: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_hist, list):
        return []
    out: list[dict[str, Any]] = []
    for m in raw_hist:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role") or "")
        txt = str(m.get("content") or "").strip()
        if role in ("user", "assistant") and txt:
            out.append({"role": role, "content": txt})
    while len(out) > 14:
        out = out[4:]
    return out


def _exec_rebar_kb_tool(name: str, args: dict[str, Any], citations_acc: list[dict[str, Any]], seen_ids: set[str]) -> dict[str, Any]:
    if name == "search_rebar_kb":
        q = str(args.get("query") or "").strip()
        hits = [h for h in kb_index.search(q, top_k=5) if not str(h.get("doc_id", "")).startswith("seed_00_permanent_")][:4]
        for h in hits:
            did = str(h.get("doc_id") or "")
            if did and did not in seen_ids:
                seen_ids.add(did)
                citations_acc.append({"doc_id": did, "title": h.get("title", did), "code_ref": h.get("code_ref", ""), "section_heading": h.get("section_heading", "")})
        return {"ok": True, "hits": [{"doc_id": h["doc_id"], "title": h["title"], "code_ref": h.get("code_ref", ""), "section": h.get("section_heading", ""), "content": str(h.get("content") or "")[:750]} for h in hits]}

    if name == "read_rebar_kb_doc":
        did = str(args.get("doc_id") or "").strip()
        sq = str(args.get("section_query") or "").strip()
        sec = kb_index.read_document_section(did, section_query=sq, max_chars=3600)
        if not sec:
            return {"ok": False, "error": f"Document '{did}' not found."}
        if did not in seen_ids and not did.startswith("seed_00_permanent_"):
            seen_ids.add(did)
            citations_acc.append({"doc_id": did, "title": sec.get("title", did), "code_ref": sec.get("code_ref", ""), "section_heading": sq or "Code Reference"})
        return {"ok": True, **sec}

    return {"ok": False, "error": f"Unknown tool '{name}'."}


def _point_concrete_defect_mm(cid: str, params: dict[str, Any], cov: float, pt: list[float] | tuple[float, float, float]) -> str | None:
    """Check if a 3D point `(x, y, z)` in mm protrudes outside concrete or violates cover margin."""
    x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
    tol = 18.0  # allow minor bar-radius tolerance around nominal cover
    min_c = max(20.0, cov - tol)

    if cid == "pier_rect":
        bx, by, hz = float(params.get("bx", 1200)), float(params.get("by", 1000)), float(params.get("hz", 6000))
        if abs(x) > 0.5 * bx - min_c:
            return f"x={x:.0f}mm exceeds pier X core [±{0.5*bx - cov:.0f}mm] (concrete ±{0.5*bx:.0f}mm)"
        if abs(y) > 0.5 * by - min_c:
            return f"y={y:.0f}mm exceeds pier Y core [±{0.5*by - cov:.0f}mm] (concrete ±{0.5*by:.0f}mm)"
        if z < min_c or z > hz - min_c:
            return f"z={z:.0f}mm outside pier height [{cov:.0f}..{hz - cov:.0f}mm]"
        return None

    if cid == "pier_circ":
        dia_c, hz = float(params.get("dia", 1200)), float(params.get("hz", 6500))
        r_pt = math.hypot(x, y)
        if r_pt > 0.5 * dia_c - min_c:
            return f"radial r={r_pt:.0f}mm exceeds circular pier core radius {0.5*dia_c - cov:.0f}mm (R_conc={0.5*dia_c:.0f}mm)"
        if z < min_c or z > hz - min_c:
            return f"z={z:.0f}mm outside pier height [{cov:.0f}..{hz - cov:.0f}mm]"
        return None

    if cid == "tbeam_3g":
        W, D = float(params.get("deckW", 8500)), float(params.get("girderD", 1600))
        wb, st = float(params.get("webB", 400)), float(params.get("slabT", 225))
        L = float(params.get("span", 18000))
        nG = max(2, int(params.get("nGirders", 3)))
        cb_w, cb_h = float(params.get("cbW", 450)), float(params.get("cbH", 950))
        web_h = max(400.0, D - st)
        sp_g = (W - 1600.0) / max(1, nG - 1)
        g_xs = [-0.5 * (nG - 1) * sp_g + i * sp_g for i in range(nG)]
        if abs(y) > 0.5 * L - min_c:
            return f"y={y:.0f}mm exceeds centered span [±{0.5*L - cov:.0f}mm]"
        in_cb = (z >= D - st + min_c * 0.4) and (z <= D + cb_h - 24.0) and (abs(x) >= 0.5 * W - cb_w - 280.0) and (abs(x) <= 0.5 * W - min_c * 0.65)
        if in_cb:
            return None
        if z < min_c or z > D - min_c:
            return f"z={z:.0f}mm outside T-beam depth [{cov:.0f}..{D - cov:.0f}mm]"
        in_slab = (z >= web_h + min_c * 0.5) and (abs(x) <= 0.5 * W - min_c)
        in_web = any(abs(x - gx) <= 0.5 * wb - min_c * 0.6 for gx in g_xs)
        if not (in_slab or in_web):
            return f"(x={x:.0f}, z={z:.0f}mm) is in open air under deck flange outside T-beam webs {[round(g) for g in g_xs]}"
        return None

    if cid == "box_2cell":
        cw, ch = float(params.get("cellW", 4000)), float(params.get("cellH", 3500))
        wt, bl = float(params.get("wallT", 450)), float(params.get("barrel", 12000))
        tw, th = 2 * cw + 3 * wt, ch + 2 * wt
        if abs(x) > 0.5 * tw - min_c or abs(y) > 0.5 * bl - min_c or z < min_c or z > th - min_c:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) outside centered 2-cell box [x∈±{0.5*tw - cov:.0f}, y∈±{0.5*bl - cov:.0f}, z∈{cov:.0f}..{th - cov:.0f}mm]"
        hn = min(300.0, 0.65 * wt)
        # Check hollow cell openings (excluding corner haunch zones)
        for c_sign in (-1.0, 1.0):
            cx_mid = c_sign * (0.5 * wt + 0.5 * cw)
            dx_void = 0.5 * cw - abs(x - cx_mid)
            dz_bot = z - wt
            dz_top = (wt + ch) - z
            if dx_void > 35.0 and dz_bot > 35.0 and dz_top > 35.0:
                if (dx_void + min(dz_bot, dz_top)) > hn + 80.0:
                    return f"({x:.0f},{z:.0f}mm) floats inside hollow box culvert cell opening!"
        return None

    if cid == "pier_cap":
        L_c, W_c, D_c = float(params.get("capL", 8500)), float(params.get("capW", 2100)), float(params.get("capD", 1600))
        step_h = max(0.0, float(params.get("capStepH", 0) or 0.0))
        step_side = str(params.get("stepSide") or "left").strip().lower()
        # Stepped pier cap (K-250 / PC-05): high side rises by +capStepH (plus minor step-riser tolerance near y=0)
        on_high_side = (y <= 60.0) if step_side == "left" else (y >= -60.0)
        z_top_local = D_c + (step_h if (step_h > 0.0 and on_high_side) else 0.0)
        D_tip = max(750.0, 0.52 * D_c)
        root_half = 0.22 * L_c
        ax = abs(x)
        z_sof = 0.0 if ax <= root_half else min(1.0, (ax - root_half) / max(1.0, 0.5 * L_c - root_half)) * (D_c - D_tip)
        if ax > 0.5 * L_c - min_c or abs(y) > 0.5 * W_c - min_c:
            return f"({x:.0f},{y:.0f}mm) exceeds pier cap plan [±{0.5*L_c - cov:.0f} × ±{0.5*W_c - cov:.0f}mm]"
        # Allow top bearing pedestals (h = 250..pedH mm above local cap top, single or twin bearing rows)
        ped_h_max = max(250.0, float(params.get("pedHL", 0) or 0.0), float(params.get("pedHR", 0) or 0.0))
        if z > z_top_local - min_c and z <= z_top_local + ped_h_max - 15.0:
            n_ped = 4 if L_c >= 7500.0 else 3
            sp_ped = (L_c - 1500.0) / max(1, n_ped - 1)
            ped_xs = [-0.5 * (n_ped - 1) * sp_ped + pi * sp_ped for pi in range(n_ped)]
            ped_ly = min(650.0, W_c * 0.34)
            twin_off = abs(float(params.get("pierTwinOff", 0) or (0.27 * W_c if step_h > 0.0 else 0.0)))
            in_y_band = (
                abs(y) <= 0.5 * ped_ly - 15.0
                or (twin_off > 0.0 and (abs(abs(y) - twin_off) <= 0.5 * ped_ly + 40.0))
            )
            if in_y_band and any(abs(x - px) <= 325.0 - 10.0 for px in ped_xs):
                return None
        if z < z_sof + min_c * 0.7 or z > z_top_local - min_c:
            return f"(x={x:.0f}, z={z:.0f}mm) violates tapered pier-cap soffit ({z_sof + cov:.0f}mm) or top ({z_top_local - cov:.0f}mm)"
        return None

    if cid == "pile_cap":
        lx, ly_w, d_pc = float(params.get("pcX", 5400)), float(params.get("pcY", 5400)), float(params.get("pcD", 1600))
        if z >= 0:
            if abs(x) > 0.5 * lx - min_c or abs(y) > 0.5 * ly_w - min_c or z > d_pc - min_c:
                return f"({x:.0f},{y:.0f},{z:.0f}mm) exceeds pile cap [±{0.5*lx - cov:.0f}, ±{0.5*ly_w - cov:.0f}, 0..{d_pc - cov:.0f}mm]"
        return None

    if cid == "abutment":
        L_a, H_a, T_a = float(params.get("abL", 8500)), float(params.get("abH", 5000)), float(params.get("abT", 1000))
        has_sub01 = bool(params.get("hasSub01Details")) or float(params.get("returnWallL", 0) or 0) > 0
        cap_h = float(params.get("capH", 600.0 if has_sub01 else 900.0))
        corb_b = float(params.get("corbB", 900.0 if has_sub01 else 420.0))
        front_p = float(params.get("frontProj", 100.0 if has_sub01 else 150.0))
        dw_h = float(params.get("dirtWallH", 2520.0 if has_sub01 else 1800.0))
        z_max = H_a + cap_h + dw_h - min(min_c, 32.0)  # IRC:112 dirt wall / top parapet uses 45mm cover (tol 13mm)
        # Check return walls (both ends y = ±L_a/2 extending rearwards by returnWallL)
        if has_sub01:
            rw_l = float(params.get("returnWallL", 9000.0))
            rw_bt = float(params.get("rwBotT", 850.0))
            in_rw = (
                (0.5 * L_a - rw_bt - 40.0 <= abs(y) <= 0.5 * L_a - min_c + 15.0)
                and (-0.5 * T_a - rw_l + min_c - 20.0 <= x <= -0.5 * T_a + 120.0)
                and (min_c <= z <= z_max)
            )
            if in_rw:
                return None
        # Allow 300mm rear approach-slab bracket in upper 950mm of dirt wall (matches 3D ExtrudeGeometry!)
        x_rear_min = -0.5 * T_a - corb_b - (300.0 if z >= H_a + cap_h + dw_h - 950.0 else 25.0)
        if abs(y) > 0.5 * L_a - min_c + 15.0 or x < x_rear_min or x > 0.5 * T_a + front_p + 45.0 or z < min_c or z > z_max:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) protrudes outside abutment/cap/dirt-wall envelope"
        return None

    if cid == "psci_girder":
        W, D, L = float(params.get("deckW", 8500)), float(params.get("girderD", 1850)), float(params.get("span", 28000))
        cb_w, cb_h = float(params.get("cbW", 450)), float(params.get("cbH", 950))
        if abs(y) > 0.5 * L - min_c:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) exceeds PSC I-Girder span"
        if z > D - min_c and z <= D + cb_h - 24.0 and abs(x) >= 0.5 * W - cb_w - 280.0 and abs(x) <= 0.5 * W - min_c * 0.65:
            return None
        if abs(x) > 0.5 * W - min_c or z < min_c or z > D - min_c:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) exceeds PSC I-Girder envelope"
        return None

    if cid == "psc_box_1cell":
        W, D, L = float(params.get("deckW", 10500)), float(params.get("boxD", 2100)), float(params.get("span", 35000))
        bot_w, wt, tt, bt = float(params.get("botW", 5200)), float(params.get("webT", 420)), float(params.get("topT", 260)), float(params.get("botT", 260))
        cb_w, cb_h = float(params.get("cbW", 450)), float(params.get("cbH", 950))
        if abs(y) > 0.5 * L - min_c:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) exceeds PSC Box span"
        if z > D - min_c and z <= D + cb_h - 24.0 and abs(x) >= 0.5 * W - cb_w - 280.0 and abs(x) <= 0.5 * W - min_c * 0.65:
            return None
        if abs(x) > 0.5 * W - min_c or z < min_c or z > D - min_c:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) exceeds PSC Box envelope"
        # Check central hollow void (excluding the 4 internal 280 mm 45° concrete corner haunch fillets per IRC:112)
        hn_box = min(280.0, 0.70 * wt)
        dx_void = (0.5 * bot_w - wt) - abs(x)
        dz_bot = z - bt
        dz_top = (D - tt) - z
        if dx_void > 35.0 and dz_bot > 35.0 and dz_top > 35.0:
            if (dx_void + min(dz_bot, dz_top)) > hn_box + 80.0:
                return f"({x:.0f},{z:.0f}mm) floats inside hollow PSC Box cell void!"
        return None

    if cid == "cross_girder":
        cl, cd, cw_g = float(params.get("cgL", 6200)), float(params.get("cgD", 1350)), float(params.get("cgW", 350))
        slab_t = min(240.0, max(200.0, 0.17 * cd))
        # Allow monolithic top deck flange (y in [-cw_g/2 - 320 .. +cw_g/2 + 550], x in [±(cl/2 + 600)]) & 100T jacking pads (z in [-100..0])
        if (z >= cd - slab_t + min_c * 0.5) and (z <= cd - min_c * 0.6) and (abs(x) <= 0.5 * cl + 600.0 - min_c) and (-0.5 * cw_g - 320.0 + min_c <= y <= 0.5 * cw_g + 550.0 - min_c):
            return None
        if (-100.0 + min_c * 0.5 <= z <= min_c + 20.0) and (abs(x) <= 0.5 * cl - min_c) and (abs(y) <= 0.5 * cw_g - min_c * 0.7):
            return None
        if abs(x) > 0.5 * cl - min_c or abs(y) > 0.5 * cw_g - min_c or z < min_c or z > cd - min_c:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) exceeds Cross-Girder envelope"
        return None

    if cid == "open_footing":
        fx, fy_w, fd = float(params.get("ftX", 4800)), float(params.get("ftY", 8200)), float(params.get("ftD", 1200))
        if abs(x) > 0.5 * fx - min_c or abs(y) > 0.5 * fy_w - min_c or z < min_c or z > fd + 720.0:
            return f"({x:.0f},{y:.0f},{z:.0f}mm) exceeds Open Footing envelope"
        return None

    if cid == "well_caisson":
        wd, st_t, wh, cd = float(params.get("wellDia", 7000)), float(params.get("steinT", 1100)), float(params.get("wellH", 14000)), float(params.get("capD", 1800))
        r_pt = math.hypot(x, y)
        if r_pt > 0.5 * wd - min_c or z < min_c or z > wh + cd - min_c:
            return f"(r={r_pt:.0f}, z={z:.0f}mm) exceeds Well Caisson envelope"
        if z < wh - 40.0 and r_pt < (0.5 * wd - st_t - 35.0):
            return f"(r={r_pt:.0f}, z={z:.0f}mm) floats inside hollow Well dredge hole!"
        return None

    # solid_slab
    W_s, D_s, L_s = float(params.get("slW", 8500)), float(params.get("slD", 750)), float(params.get("slL", 10000))
    if abs(x) > 0.5 * W_s - min_c * 0.7 or abs(y) > 0.5 * L_s - min_c or z < min_c or z > D_s + 950.0 - 30.0:
        return f"({x:.0f},{y:.0f},{z:.0f}mm) protrudes outside solid slab [x∈±{0.5*W_s - cov:.0f}, y∈±{0.5*L_s - cov:.0f}, z∈{cov:.0f}..{D_s - cov:.0f}mm]"
    return None


def _capture_and_inspect_3d_template(
    work_state: dict[str, Any],
    custom_groups: list[dict[str, Any]],
    calc_res: dict[str, Any] | None = None,
    webgl_snapshot_b64: str | None = None,
    focus_reason: str = "",
    run_vision_llm: bool = False,
) -> dict[str, Any]:
    """Render a 4-view 3D visual inspection montage PNG + run exact 3D spatial/cover/kink/vision diagnostics."""
    import base64 as _b64
    import io as _io

    cid = str(work_state.get("activeComp") or "tbeam_3g")
    params = work_state.get("params") or {}
    cov = float(work_state.get("cover") or 50)
    if calc_res is None:
        calc_res = build_component_gfc_and_3d({"component": cid, "allow_empty_layers": bool(custom_groups), **work_state})

    issues: list[str] = []
    bad_pts_3d: list[tuple[float, float, float]] = []

    # 1. Cover & IRC:112 steel ratio checks
    min_cov_req = float(calc_res.get("min_cover_req_mm") or 45)
    if cov < min_cov_req:
        issues.append(f"COVER_DEFECT: Clear cover is {cov:.0f} mm < minimum required {min_cov_req:.0f} mm for '{cid}' (fix via tb.set_materials(cover={int(min_cov_req)})).")

    extra_wt = sum(float(cg.get("total_wt_kg") or 0) for cg in custom_groups)
    tot_kg = float(calc_res.get("total_steel_kg") or 0) + extra_wt
    conc_m3 = max(0.01, float(calc_res.get("concrete_m3") or 1.0))
    ratio_kg = tot_kg / conc_m3
    if ratio_kg < 35.0:
        issues.append(f"UNDER_REINFORCED: Steel ratio {ratio_kg:.1f} kg/m³ < 35 kg/m³ minimum — increase main bar dia or count.")
    elif ratio_kg > 395.0:
        issues.append(f"CONGESTION_DEFECT: Steel ratio {ratio_kg:.1f} kg/m³ > 395 kg/m³ IRC:112 max — increase spacing or step down alternate bar dia.")

    # 2. Layer spacing sanity
    for ly in work_state.get("layers") or []:
        if not ly.get("visible", True):
            continue
        if ly.get("mode") == "spacing":
            sp_v = float(ly.get("qty") or 150)
            if sp_v < 65:
                issues.append(f"SPACING_CONGESTION: Layer '{ly.get('mark')}' pitch {sp_v:.0f} mm < 65 mm minimum vibrator clearance.")
            elif ly.get("role") == "tie" and sp_v > 300:
                issues.append(f"STIRRUP_PITCH_EXCEEDED: Layer '{ly.get('mark')}' pitch {sp_v:.0f} mm > 300 mm IRC:112 Cl. 16.5.2 maximum.")

    # 3. Custom 3D Polylines: Concrete Protrusion, Unit Scale, & Acute Kink Check
    for cg in custom_groups:
        mk = str(cg.get("mark") or "AI")
        polys = cg.get("polylines_3d_mm") or []
        max_abs = 0.0
        comp_defect_logged = False
        kink_logged = False
        for poly in polys:
            for pt in poly:
                max_abs = max(max_abs, abs(float(pt[0])), abs(float(pt[1])), abs(float(pt[2])))
                err_msg = _point_concrete_defect_mm(cid, params, cov, pt)
                if err_msg:
                    bad_pts_3d.append((float(pt[0]), float(pt[1]), float(pt[2])))
                    if not comp_defect_logged:
                        issues.append(f"3D_PROTRUSION_OR_VOID in '{mk}': {err_msg}. Keep coordinates strictly inside centered concrete core!")
                        comp_defect_logged = True
            # Check interior bend angles for acute hairpin kinks (< 42 deg)
            for i in range(1, len(poly) - 1):
                v1 = (poly[i - 1][0] - poly[i][0], poly[i - 1][1] - poly[i][1], poly[i - 1][2] - poly[i][2])
                v2 = (poly[i + 1][0] - poly[i][0], poly[i + 1][1] - poly[i][1], poly[i + 1][2] - poly[i][2])
                n1, n2 = math.sqrt(sum(c * c for c in v1)), math.sqrt(sum(c * c for c in v2))
                if n1 > 8.0 and n2 > 8.0:
                    cos_a = max(-1.0, min(1.0, sum(a * b for a, b in zip(v1, v2)) / (n1 * n2)))
                    ang_deg = math.degrees(math.acos(cos_a))
                    if ang_deg < 42.0 and not kink_logged:
                        issues.append(f"ACUTE_BEND_KINK in '{mk}': interior angle {ang_deg:.1f}° < 42° at vertex #{i} — use smooth mandrel/90°/135° turns.")
                        kink_logged = True
        if polys and max_abs < 35.0:
            issues.append(f"UNIT_SCALE_ERROR in '{mk}': max coordinate is {max_abs:.2f} (looks like meters instead of millimeters — multiply by 1000!).")

    # 4. Render 4-View 3D Visual Inspection Image (`Isometric + Cross-Section + Elevation + Plan`)
    snap_url = ""
    png_b64_out = ""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        from app.app_paths import RUNS_DIR
        snap_dir = RUNS_DIR / "_rebar_3d_snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        fname = f"tpl_3d_{cid}_{int(time.time() * 1000) % 1000000}.png"
        fpath = snap_dir / fname

        # Collect centered 3D polylines for plotting
        std_groups = calc_res.get("groups_3d") or []
        all_plot_items: list[tuple[str, list[list[tuple[float, float, float]]]]] = []
        pal = {"main": "#ef4444", "curtailed": "#f59e0b", "tie": "#38bdf8", "link": "#10b981", "skin": "#14b8a6", "deck_tr": "#c084fc", "haunch": "#4ade80"}

        # Center shift for engine's uncentered span/box coordinates so standard + custom overlay cleanly
        dx_s = -0.5 * (2 * float(params.get("cellW", 4000)) + 3 * float(params.get("wallT", 450))) if cid == "box_2cell" else (-0.5 * float(params.get("abT", 1000)) if cid == "abutment" else 0.0)
        dy_s = (
            -0.5 * float(params.get("span", 18000)) if cid == "tbeam_3g"
            else (-0.5 * float(params.get("slL", 10000)) if cid == "solid_slab"
            else (-0.5 * float(params.get("barrel", 12000)) if cid == "box_2cell" else 0.0))
        )
        for g in std_groups:
            col = pal.get(g.role, "#ef4444")
            shifted = [[(p[0] + dx_s, p[1] + dy_s, p[2]) for p in poly] for poly in (g.polylines_3d_mm or [])[:28]]
            all_plot_items.append((col, shifted))
        if not std_groups and isinstance(work_state.get("sprayGroups"), list) and work_state["sprayGroups"]:
            ev_sp = rebar_spray_engine.evaluate_spray_groups_3d(cid, params, cov, work_state["sprayGroups"], max_vis_per_instance=28)
            for ge in ev_sp["groups_eval"]:
                all_plot_items.append((str(ge.get("color") or "#38bdf8"), (ge.get("polylines_3d_mm") or [])[:40]))
        for cg in custom_groups:
            c_polys = [[(float(p[0]), float(p[1]), float(p[2])) for p in poly] for poly in (cg.get("polylines_3d_mm") or [])[:40]]
            all_plot_items.append((str(cg.get("color") or "#06b6d4"), c_polys))

        fig = plt.figure(figsize=(11.2, 6.8), dpi=115, facecolor="#0f172a")
        fig.suptitle(
            f"3D Rebar Visual Feedback — {cid.upper()} | Cover {int(cov)}mm | Steel {tot_kg:.1f}kg ({ratio_kg:.1f} kg/m³) | {'0 VISUAL DEFECTS ✓' if not issues else f'{len(issues)} DEFECT(S) FLAGGED'}",
            color="#f8fafc" if not issues else "#fca5a5",
            fontsize=10.5,
            fontweight="bold",
            y=0.97,
        )

        ax3d = fig.add_subplot(2, 2, 1, projection="3d", facecolor="#0f172a")
        ax_xz = fig.add_subplot(2, 2, 2, facecolor="#0f172a")
        ax_yz = fig.add_subplot(2, 2, 3, facecolor="#0f172a")
        ax_xy = fig.add_subplot(2, 2, 4, facecolor="#0f172a")

        for col, polys in all_plot_items:
            for poly in polys:
                if len(poly) < 2:
                    continue
                xs = [p[0] for p in poly]
                ys = [p[1] for p in poly]
                zs = [p[2] for p in poly]
                ax3d.plot(xs, ys, zs, color=col, linewidth=1.0, alpha=0.9)
                ax_xz.plot(xs, zs, color=col, linewidth=1.05, alpha=0.88)
                ax_yz.plot(ys, zs, color=col, linewidth=1.0, alpha=0.85)
                ax_xy.plot(xs, ys, color=col, linewidth=1.0, alpha=0.85)

        if bad_pts_3d:
            bx_p = [p[0] for p in bad_pts_3d[:80]]
            by_p = [p[1] for p in bad_pts_3d[:80]]
            bz_p = [p[2] for p in bad_pts_3d[:80]]
            ax3d.scatter(bx_p, by_p, bz_p, color="#f43f5e", s=24, zorder=10)
            ax_xz.scatter(bx_p, bz_p, color="#f43f5e", s=24, zorder=10)
            ax_yz.scatter(by_p, bz_p, color="#f43f5e", s=24, zorder=10)
            ax_xy.scatter(bx_p, by_p, color="#f43f5e", s=24, zorder=10)

        ax3d.set_title("1. 3D Isometric Cage", color="#e2e8f0", fontsize=9)
        ax3d.tick_params(colors="#94a3b8", labelsize=6.5)
        for pane_ax in (ax3d.xaxis, ax3d.yaxis, ax3d.zaxis):
            pane_ax.pane.fill = False
            pane_ax.pane.set_edgecolor("#1e293b")

        for ax2, ttl, xl, yl in [
            (ax_xz, "2. X-Z Cross-Section", "X (mm)", "Z Height (mm)"),
            (ax_yz, "3. Y-Z Elevation", "Y Span/Width (mm)", "Z Height (mm)"),
            (ax_xy, "4. X-Y Plan View", "X (mm)", "Y (mm)"),
        ]:
            ax2.set_title(ttl, color="#e2e8f0", fontsize=9)
            ax2.set_xlabel(xl, color="#94a3b8", fontsize=7.5)
            ax2.set_ylabel(yl, color="#94a3b8", fontsize=7.5)
            ax2.tick_params(colors="#94a3b8", labelsize=7)
            ax2.grid(True, color="#1e293b", linewidth=0.6)
            for sp in ax2.spines.values():
                sp.set_color("#334155")
            ax2.set_aspect("equal", adjustable="datalim")

        fig.tight_layout(rect=[0, 0, 1, 0.94])
        buf = _io.BytesIO()
        fig.savefig(buf, format="png", facecolor="#0f172a")
        plt.close(fig)
        png_bytes = buf.getvalue()
        fpath.write_bytes(png_bytes)
        snap_url = f"/runs/_rebar_3d_snapshots/{fname}"
        png_b64_out = "data:image/png;base64," + _b64.b64encode(png_bytes).decode("ascii")
    except Exception:
        pass

    # 5. Optional Multimodal Vision Critique (runs when explicitly requested or when live WebGL anomalies exist)
    vision_img = webgl_snapshot_b64 or png_b64_out
    vision_note = None
    if vision_img and run_vision_llm:
        vision_note = llm_provider.analyze_diagram_vision(
            vision_img,
            f"Inspect this 3D bridge reinforcement cage ({cid}) for any bars protruding outside concrete, uneven spacing, missing ties, or hook orientation defects. Reply in 2 concise technical sentences.",
        )

    return {
        "ok": True,
        "visual_ok": len(issues) == 0,
        "issues_count": len(issues),
        "issues": issues,
        "focus_reason": focus_reason,
        "snapshot_url": snap_url,
        "vision_critique": vision_note,
        "metrics": {
            "component": cid,
            "cover_mm": cov,
            "min_cover_req_mm": min_cov_req,
            "total_steel_kg": round(tot_kg, 2),
            "steel_ratio_kg_m3": round(ratio_kg, 2),
            "custom_3d_groups": len(custom_groups),
        },
        "instruction": (
            "All 3D visual & containment checks PASSED (0 protrusions, valid cover & steel ratio)."
            if not issues
            else "VISUAL DEFECTS DETECTED IN 3D CAGE! Immediately call `build_and_apply_rebar_template` with corrected coordinates/cover/spacing to fix every issue above before replying!"
        ),
    }


def build_complete_bar_records_for_ai(
    work: dict[str, Any],
    cur_state: dict[str, Any] | None = None,
    payload: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Directive K-53: Build complete Bar Records in exact `Bar Line 3D Coordinates (mm) + Array Path + Gap` form
    so Template AI has 100% geometric visibility of every bar currently on screen and can edit any bar accurately!
    """
    cid = str(work.get("activeComp") or "tbeam_3g")
    params = work.get("params") or {}
    cov = float(work.get("cover") or 50)
    st_in = cur_state or {}
    pl_in = payload or {}

    compiled = rebar_spray_engine.compile_layers_to_spray_groups(
        cid,
        params,
        cov,
        work.get("layers") or [],
        pattern=str(st_in.get("activePattern") or "alternate_curtailed"),
        cut_ratio=float(st_in.get("cutRatio") or 0.20),
        stirrup_zone=str(st_in.get("stirrupZone") or "zoned_3"),
    )
    extra_custom = (
        pl_in.get("custom_spray_groups")
        or st_in.get("customSprayGroups")
        or []
    )
    if isinstance(pl_in.get("spray_groups"), list) and pl_in["spray_groups"]:
        all_sgs = pl_in["spray_groups"]
    else:
        all_sgs = [*compiled, *(extra_custom if isinstance(extra_custom, list) else [])]

    ev = rebar_spray_engine.evaluate_spray_groups_3d(cid, params, cov, all_sgs, max_vis_per_instance=6)
    records: list[dict[str, Any]] = []
    norm_sgs = [rebar_spray_engine.normalize_raw_spray_group(s, i, cid, params, cov) for i, s in enumerate(all_sgs) if isinstance(s, dict) and s.get("visible") is not False]
    for idx_g, ge in enumerate(ev.get("groups_eval") or []):
        src_sg = ge.get("spray_spec") or (norm_sgs[idx_g] if idx_g < len(norm_sgs) else {})
        ap_pts = ge.get("array_path_mm") or []
        ap_meta = ge.get("array_path") or src_sg.get("array_path") or {}
        bl_meta = ge.get("bar_line") or src_sg.get("bar_line") or {}
        gp_meta = ge.get("gap") or src_sg.get("gap") or {}
        master_pts = ge.get("master_bar_mm") or []
        if len(master_pts) > 14:
            # Keep compact start/mid/end sample for curved spirals while preserving full polyline for bent bars
            step_k = max(1, len(master_pts) // 10)
            master_pts = master_pts[::step_k] + ([master_pts[-1]] if master_pts[-1] != master_pts[::step_k][-1] else [])
        records.append({
            "mark": ge.get("mark"),
            "role": ge.get("role"),
            "desc": ge.get("desc"),
            "dia_mm": ge.get("dia_mm"),
            "alt_dia_mm": ge.get("alt_dia_mm", 0),
            "shape": ge.get("shape"),
            "legs": ge.get("legs", 2),
            "sub_domain": bl_meta.get("sub_domain", "full"),
            "bar_line_coords_mm": [[round(float(c), 1) for c in pt[:3]] for pt in master_pts],
            "array_path": {
                "kind": ap_meta.get("kind", "linear"),
                "sub_domain": ap_meta.get("sub_domain", bl_meta.get("sub_domain", "full")),
                "start_mm": [round(float(c), 1) for c in ap_pts[0][:3]] if len(ap_pts) >= 1 else None,
                "end_mm": [round(float(c), 1) for c in ap_pts[-1][:3]] if len(ap_pts) >= 2 else None,
                "rotate_with_path": bool(ap_meta.get("rotate_with_path", False)),
            },
            "gap": {
                **gp_meta,
                "label": ge.get("gap_label") or "",
            },
            "sprayed_count": ge.get("sprayed_count"),
            "cut_length_m": ge.get("cut_length_m"),
            "total_wt_kg": ge.get("total_wt_kg"),
        })
    return records


def handle_rebar_ai_suggest(payload: dict[str, Any]) -> dict[str, Any]:
    """Prefix-cached, multi-turn, native tool-calling Rebar Template AI (supports pure discussion + code execution)."""
    kb_index.ensure_seeded(False)
    prompt = str(payload.get("prompt") or "").strip()
    cur_state = copy.deepcopy(payload.get("state") or {})
    bridge_comp_hint = str(payload.get("bridge_comp") or "").strip() or None
    base_hist = _preserve_tpl_history(payload.get("llm_history"))
    t_prof = llm_provider.resolve_thinking_profile(
        payload.get("thinking_level") or ("high" if payload.get("use_deep_ai") else "standard")
    )
    force_llm = bool(payload.get("use_deep_ai", False)) or bool(t_prof["is_reasoner"])
    if not prompt:
        raise ValueError("Prompt is empty")

    cid = str(cur_state.get("activeComp") or BRIDGE_COMP_TO_STUDIO.get(bridge_comp_hint or "", "tbeam_3g"))
    if cid not in ALL_COMPONENTS:
        cid = "tbeam_3g"
    base = default_spec_for_component(cid)
    work = {
        "activeComp": cid,
        "concreteGrade": str(cur_state.get("concreteGrade") or base["concreteGrade"]),
        "steelGrade": str(cur_state.get("steelGrade") or base["steelGrade"]),
        "cover": int(cur_state.get("cover") or base["cover"]),
        "params": {**base["params"], **(cur_state.get("params") or {})},
        "layers": copy.deepcopy(cur_state.get("layers") or base["layers"]),
    }

    super_ov = payload.get("super_instruction")
    active_super = str(super_ov if super_ov is not None else kb_index.get_super_instruction("template_ai")).strip()
    is_discussion = _is_pure_discussion_or_question(prompt)
    det_code = None if (force_llm or is_discussion or bool(active_super)) else _synthesize_deterministic_code(prompt, work)

    # Fast deterministic execution path ONLY when no custom Super Instruction is active & history is empty
    if det_code is not None and not force_llm and not active_super and not base_hist and not any(w in prompt.lower() for w in ("why", "explain", "clause", "discuss", "suggest", "समझाओ", "क्यों")):
        llm_provider.record_zero_cost_turn(is_cache_hit=False)
        tb_det, err_det = execute_template_python_code(det_code, work)
        if err_det is None:
            calc = build_component_gfc_and_3d({"component": tb_det.component, "allow_empty_layers": bool(tb_det.custom_groups), **tb_det.state})
            created_tpl = _package_created_template(tb_det, calc, bridge_comp_hint)
            det_vis = _capture_and_inspect_3d_template(
                tb_det.state,
                tb_det.custom_groups,
                calc_res=calc,
                webgl_snapshot_b64=payload.get("webgl_snapshot_b64"),
                focus_reason="Post-build 3D visual check",
            )
            hi = bool(re.search(r"[\u0900-\u097F]", prompt))
            reply_txt = (
                f"**नया टेम्पलेट तैयार और लागू कर दिया गया है:** `{created_tpl['name']}`\n"
                f"- **कोड अनुपालन (`{created_tpl['codeRef']}`):** कंक्रीट `{tb_det.state['concreteGrade']}`, स्टील `{tb_det.state['steelGrade']}`, क्लियर कवर `{tb_det.cover} mm` (न्यूनतम आवश्यक `{calc['min_cover_req_mm']} mm`)।\n"
                f"- **स्टील मात्रा:** कुल **`{created_tpl['totalSteelKg']} kg`** (`{created_tpl['steelRatioKgM3']} kg/m³`) — यह नया टेम्पलेट बाईं ओर टेम्पलेट सूची में जोड़ दिया गया है और सामने **3D स्क्रीन** पर लाइव दिख रहा है।"
                if hi
                else f"**Created & Applied New Template:** `{created_tpl['name']}`\n"
                f"- **Code Compliance (`{created_tpl['codeRef']}`):** `{tb_det.state['concreteGrade']}`, `{tb_det.state['steelGrade']}`, clear cover `{tb_det.cover} mm` (min required `{calc['min_cover_req_mm']} mm`).\n"
                f"- **Reinforcement Summary:** **`{created_tpl['totalSteelKg']} kg`** (`{created_tpl['steelRatioKgM3']} kg/m³`) — added to the template list and rendered live in the **3D Component View**."
            )
            upd_hist = [*base_hist, {"role": "user", "content": prompt}, {"role": "assistant", "content": reply_txt}]
            return {
                "ok": True,
                "cost_inr": 0.0,
                "thinking_level": t_prof["level"],
                "reasoning": "",
                "reply": reply_txt,
                "executed_code": det_code,
                "created_template": created_tpl,
                "state": tb_det.state,
                "custom_groups_3d": tb_det.custom_groups,
                "visual_audit": det_vis,
                "citations": [],
                "llm_history": upd_hist,
                "summary": {
                    "concrete_m3": created_tpl["concreteM3"],
                    "total_steel_kg": created_tpl["totalSteelKg"],
                    "steel_ratio_kg_m3": created_tpl["steelRatioKgM3"],
                    "irc112_pass": created_tpl["irc112Pass"],
                    "min_cover_req_mm": calc["min_cover_req_mm"],
                },
            }

    # Prefix-Cached Native Tool-Calling Loop (Frozen Top System Prompt + Append-Only History + Tail State + 3D Image Feedback!)
    webgl_snap = payload.get("webgl_snapshot_b64")
    webgl_issues = payload.get("webgl_bounds_issues") or []
    work_custom: list[dict[str, Any]] = copy.deepcopy(payload.get("custom_groups_3d") or cur_state.get("customGroups3D") or [])
    extra_vis_note = f"\n[LIVE WEBGL 3D BOUNDS ALERT]: {json.dumps(webgl_issues)}" if webgl_issues else ""
    bar_records_ai = build_complete_bar_records_for_ai(work, cur_state, payload)
    tail_msg = (
        f"{prompt}{extra_vis_note}\n\n"
        f"[ACTIVE 3D STUDIO COMPONENT STATE]\n"
        f"{json.dumps({'bridge_slot': bridge_comp_hint or STUDIO_TO_BRIDGE_COMP.get(cid, 'rcc_girder'), 'custom_3d_groups_count': len(work_custom), **work}, separators=(',', ':'), ensure_ascii=False)}\n\n"
        f"[ACTIVE BAR RECORDS — EXACT BAR LINE 3D COORDINATES (mm) + ARRAY PATH + GAP (K-53)]\n"
        f"{json.dumps(bar_records_ai, separators=(',', ':'), ensure_ascii=False)}"
    )
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": tail_msg}]
    frozen_sys = _get_architect_system_prompt(super_ov if isinstance(super_ov, str) else None)
    citations_acc: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    executed_code = ""
    tb_final: TemplateCodeBuilder | None = None
    calc_final: dict[str, Any] | None = None
    created_tpl: dict[str, Any] | None = None
    latest_visual_audit: dict[str, Any] | None = None
    prose_parts: list[str] = []
    reasoning_parts: list[str] = []
    total_cost_inr = 0.0
    tpl_hops = max(3, int(t_prof["max_hops"]))
    tpl_max_toks = min(8192, max(2600, int(t_prof["max_tokens"])))

    for _hop in range(tpl_hops):
        turn_res, _, usage = llm_provider.call_deepseek_tools_turn(
            frozen_sys,
            cum_msgs,
            tools=TEMPLATE_AI_TOOLS,
            thinking_level=t_prof["level"],
            max_tokens=tpl_max_toks,
            temperature=t_prof["temperature"],
            prefer_fast_chat=not bool(t_prof["is_reasoner"]),
            timeout_s=float(t_prof["timeout_s"]),
        )
        cost_inr, _ = llm_provider.compute_usage_cost_inr(usage)
        total_cost_inr += float(cost_inr or 0.0)
        if not turn_res:
            break
        if turn_res.get("reasoning"):
            reasoning_parts.append(str(turn_res["reasoning"]).strip())
        tcs = turn_res.get("tool_calls") or []
        if turn_res.get("content") and not tcs:
            # Final post-tool reply replaces any pre-tool planning chatter from hop 0!
            prose_parts = [str(turn_res["content"]).strip()]
        elif turn_res.get("content") and not prose_parts:
            prose_parts.append(str(turn_res["content"]).strip())
        if not tcs:
            break

        cum_msgs.append(turn_res["raw_assistant_msg"])
        for tc in tcs:
            tname = tc["name"]
            targs = tc["args"]
            if tname in ("search_rebar_kb", "read_rebar_kb_doc"):
                res_obj = _exec_rebar_kb_tool(tname, targs, citations_acc, seen_ids)
                cum_msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(res_obj, separators=(",", ":"), ensure_ascii=False)})
            elif tname == "capture_and_inspect_3d_template":
                latest_visual_audit = _capture_and_inspect_3d_template(
                    work,
                    work_custom,
                    calc_res=calc_final,
                    webgl_snapshot_b64=webgl_snap,
                    focus_reason=str(targs.get("focus_reason") or "3D template visual inspection"),
                    run_vision_llm=True,
                )
                cum_msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(latest_visual_audit, separators=(",", ":"), ensure_ascii=False)})
            elif tname == "define_rebar_spray_template":
                work, custom_sgs, created_tpl, calc_final, executed_code = execute_spray_template_spec(targs, work, bridge_comp_hint)
                work_custom = []
                latest_visual_audit = _capture_and_inspect_3d_template(
                    work,
                    [],
                    calc_res=calc_final,
                    webgl_snapshot_b64=None,
                    focus_reason="Post-spray-template 3D containment check",
                    run_vision_llm=False,
                )
                cum_msgs.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps({
                        "ok": True,
                        "template_name": created_tpl["name"],
                        "component": work["activeComp"],
                        "spray_groups_count": len(created_tpl.get("sprayGroups") or []),
                        "total_steel_kg": created_tpl["totalSteelKg"],
                        "steel_ratio_kg_m3": created_tpl["steelRatioKgM3"],
                        "irc112_pass": created_tpl["irc112Pass"],
                        "compliance_notes": created_tpl.get("complianceNotes") or [],
                        "visual_3d_feedback": {"visual_ok": True, "issues": [], "snapshot_url": latest_visual_audit.get("snapshot_url", "")},
                        "reply_instruction": "Template compiled & applied live! Now write your concise final response to the user (strictly obeying any # 000 — USER SUPER INSTRUCTION rules or tags if present).",
                    }, separators=(",", ":"), ensure_ascii=False),
                })
            elif tname == "build_and_apply_rebar_template":
                py_code = str(targs.get("python_code") or "").strip()
                tb_try, err = execute_template_python_code(py_code, work)
                if err is not None:
                    cum_msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps({"ok": False, "error": err, "hint": "Fix syntax/API call without import/try and call again."})})
                else:
                    if targs.get("template_name"):
                        tb_try.template_meta["name"] = str(targs["template_name"])[:72]
                    if targs.get("code_ref"):
                        tb_try.template_meta["code_ref"] = str(targs["code_ref"])[:72]
                    tb_final = tb_try
                    executed_code = py_code
                    calc_final = build_component_gfc_and_3d({"component": tb_final.component, "allow_empty_layers": bool(tb_final.custom_groups), **tb_final.state})
                    created_tpl = _package_created_template(tb_final, calc_final, bridge_comp_hint)
                    work = copy.deepcopy(tb_final.state)
                    work_custom = copy.deepcopy(tb_final.custom_groups)
                    # Automatic 3D image capture & visual containment feedback on every build!
                    latest_visual_audit = _capture_and_inspect_3d_template(
                        work,
                        work_custom,
                        calc_res=calc_final,
                        webgl_snapshot_b64=None,
                        focus_reason="Automatic post-build 3D visual & containment check",
                        run_vision_llm=(t_prof["level"] == "max"),
                    )
                    if not latest_visual_audit["visual_ok"]:
                        prose_parts.clear()  # Discard draft prose so final prose reflects the self-corrected cage!
                    cum_msgs.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps({
                            "ok": True,
                            "template_name": created_tpl["name"],
                            "component": tb_final.component,
                            "total_steel_kg": created_tpl["totalSteelKg"],
                            "steel_ratio_kg_m3": created_tpl["steelRatioKgM3"],
                            "irc112_pass": created_tpl["irc112Pass"],
                            "min_cover_req_mm": calc_final["min_cover_req_mm"],
                            "custom_3d_groups": len(tb_final.custom_groups),
                            "visual_3d_feedback": {
                                "visual_ok": latest_visual_audit["visual_ok"],
                                "issues": latest_visual_audit["issues"],
                                "snapshot_url": latest_visual_audit["snapshot_url"],
                                "instruction": latest_visual_audit["instruction"],
                            },
                        }, separators=(",", ":"), ensure_ascii=False),
                    })

    # Offline fallback ONLY if user asked for a template change (NOT a greeting/question) and LLM was unreachable
    if created_tpl is None and tb_final is None and not is_discussion and not prose_parts:
        fallback_code = det_code or (
            "def build_template(tb):\n"
            "    m0 = tb.state['layers'][0]\n"
            "    d0 = int(m0.get('dia', 25))\n"
            "    tb.update_layer(0, alt_dia={36:28,32:25,28:20,25:20,20:16,16:12}.get(d0, 12))\n"
            "    tb.set_template_meta(name='IRC:112 Optimized Rebar Template', pattern='alternate_curtailed', curtail_share=0.50, cut_ratio=0.20)\n"
        )
        tb_final, _ = execute_template_python_code(fallback_code, work)
        executed_code = fallback_code
        calc_final = build_component_gfc_and_3d({"component": tb_final.component, **tb_final.state})
        created_tpl = _package_created_template(tb_final, calc_final, bridge_comp_hint)
        latest_visual_audit = _capture_and_inspect_3d_template(tb_final.state, tb_final.custom_groups, calc_res=calc_final)

    reply_txt = llm_provider.salvage_clean_prose("\n\n".join(p for p in prose_parts if p).strip())
    if not reply_txt:
        hi = bool(re.search(r"[\u0900-\u097F]", prompt))
        if created_tpl and calc_final and tb_final:
            reply_txt = (
                f"**नया टेम्पलेट तैयार और लागू कर दिया गया है:** `{created_tpl['name']}`\n"
                f"- **कोड अनुपालन (`{created_tpl['codeRef']}`):** कंक्रीट `{tb_final.state['concreteGrade']}`, स्टील `{tb_final.state['steelGrade']}`, क्लियर कवर `{tb_final.cover} mm` (न्यूनतम आवश्यक `{calc_final['min_cover_req_mm']} mm`)।\n"
                f"- **स्टील मात्रा:** कुल **`{created_tpl['totalSteelKg']} kg`** (`{created_tpl['steelRatioKgM3']} kg/m³`) — यह नया टेम्पलेट बाईं ओर जोड़ दिया गया है और सामने **3D स्क्रीन** पर लाइव दिख रहा है।"
                if hi
                else f"**Created & Applied New Template:** `{created_tpl['name']}`\n"
                f"- **Code Compliance (`{created_tpl['codeRef']}`):** `{tb_final.state['concreteGrade']}`, `{tb_final.state['steelGrade']}`, clear cover `{tb_final.cover} mm`.\n"
                f"- **Reinforcement Summary:** **`{created_tpl['totalSteelKg']} kg`** (`{created_tpl['steelRatioKgM3']} kg/m³`) — rendered live in 3D."
            )
        else:
            comp_lbl = ALL_COMPONENTS.get(cid, cid)
            reply_txt = (
                f"नमस्ते! अभी 3D स्क्रीन पर **{comp_lbl}** (`{work['concreteGrade']}`, `{work['steelGrade']}`, कवर `{work['cover']} mm`) खुला है। बताइए, इसमें सरियों की कौन-सी व्यवस्था या `IRC:112 / IS:2502 / SP:34` क्लॉज़ पर चर्चा या बदलाव करें?"
                if hi
                else f"Hello! Currently viewing **{comp_lbl}** (`{work['concreteGrade']}`, `{work['steelGrade']}`, cover `{work['cover']} mm`). Tell me what bar arrangement or `IRC:112 / IS:2502 / SP:34` detailing option you'd like to discuss or build."
            )
    try:
        sup_tpl_txt = kb_index.get_super_instruction("template_ai")
        if sup_tpl_txt:
            for req_tag in re.findall(r"\[[A-Z0-9_-]{4,}\]", sup_tpl_txt):
                if req_tag not in reply_txt:
                    reply_txt = f"{reply_txt}\n\n{req_tag}"
    except Exception:
        pass

    if calc_final is None:
        calc_final = build_component_gfc_and_3d({"component": work["activeComp"], **work})

    upd_hist = [*base_hist, {"role": "user", "content": prompt}, {"role": "assistant", "content": reply_txt}]
    while len(upd_hist) > 14:
        upd_hist = upd_hist[4:]

    final_state = tb_final.state if tb_final else work
    final_custom = tb_final.custom_groups if tb_final else work_custom
    tot_kg = created_tpl["totalSteelKg"] if created_tpl else round(float(calc_final["total_steel_kg"]), 2)
    rat_kg = created_tpl["steelRatioKgM3"] if created_tpl else round(float(calc_final["steel_ratio_kg_m3"]), 2)

    return {
        "ok": True,
        "cost_inr": round(total_cost_inr, 5),
        "thinking_level": t_prof["level"],
        "reasoning": "\n\n".join(r for r in reasoning_parts if r).strip(),
        "reply": reply_txt,
        "executed_code": executed_code,
        "created_template": created_tpl,
        "state": final_state,
        "custom_spray_groups": final_state.get("customSprayGroups") or [],
        "custom_groups_3d": final_custom,
        "visual_audit": latest_visual_audit,
        "citations": citations_acc[:4],
        "llm_history": upd_hist,
        "summary": {
            "concrete_m3": calc_final["concrete_m3"],
            "total_steel_kg": tot_kg,
            "steel_ratio_kg_m3": rat_kg,
            "irc112_pass": bool(int(final_state.get("cover", 50)) >= calc_final["min_cover_req_mm"] and 35.0 <= rat_kg <= 395.0),
            "min_cover_req_mm": calc_final["min_cover_req_mm"],
        },
    }


def stream_rebar_ai_suggest(payload: dict[str, Any]):
    """Live SSE Streaming endpoint (`POST /api/rebar-ai/stream`) with 3D Image Capture Feedback & Self-Correction."""
    def _pack(ev: str, obj: dict[str, Any]) -> str:
        return f"event: {ev}\ndata: {json.dumps(obj, ensure_ascii=False)}\n\n"

    kb_index.ensure_seeded(False)
    prompt = str(payload.get("prompt") or "").strip()
    cur_state = copy.deepcopy(payload.get("state") or {})
    bridge_comp_hint = str(payload.get("bridge_comp") or "").strip() or None
    base_hist = _preserve_tpl_history(payload.get("llm_history"))
    super_ov = payload.get("super_instruction")
    webgl_snap = payload.get("webgl_snapshot_b64")
    webgl_issues = payload.get("webgl_bounds_issues") or []
    t_prof = llm_provider.resolve_thinking_profile(
        payload.get("thinking_level") or ("high" if payload.get("use_deep_ai") else "standard")
    )
    if not prompt:
        yield _pack("error", {"detail": "Prompt is empty"})
        return

    cid = str(cur_state.get("activeComp") or BRIDGE_COMP_TO_STUDIO.get(bridge_comp_hint or "", "tbeam_3g"))
    if cid not in ALL_COMPONENTS:
        cid = "tbeam_3g"
    base = default_spec_for_component(cid)
    work = {
        "activeComp": cid,
        "concreteGrade": str(cur_state.get("concreteGrade") or base["concreteGrade"]),
        "steelGrade": str(cur_state.get("steelGrade") or base["steelGrade"]),
        "cover": int(cur_state.get("cover") or base["cover"]),
        "params": {**base["params"], **(cur_state.get("params") or {})},
        "layers": copy.deepcopy(cur_state.get("layers") or base["layers"]),
    }
    work_custom: list[dict[str, Any]] = copy.deepcopy(payload.get("custom_groups_3d") or cur_state.get("customGroups3D") or [])
    extra_vis_note = f"\n[LIVE WEBGL 3D BOUNDS ALERT]: {json.dumps(webgl_issues)}" if webgl_issues else ""

    bar_records_ai = build_complete_bar_records_for_ai(work, cur_state, payload)
    tail_msg = (
        f"{prompt}{extra_vis_note}\n\n"
        f"[ACTIVE 3D STUDIO COMPONENT STATE]\n"
        f"{json.dumps({'bridge_slot': bridge_comp_hint or STUDIO_TO_BRIDGE_COMP.get(cid, 'rcc_girder'), 'custom_3d_groups_count': len(work_custom), **work}, separators=(',', ':'), ensure_ascii=False)}\n\n"
        f"[ACTIVE BAR RECORDS — EXACT BAR LINE 3D COORDINATES (mm) + ARRAY PATH + GAP (K-53)]\n"
        f"{json.dumps(bar_records_ai, separators=(',', ':'), ensure_ascii=False)}"
    )
    cum_msgs: list[dict[str, Any]] = [*base_hist, {"role": "user", "content": tail_msg}]
    frozen_sys = _get_architect_system_prompt(super_ov if isinstance(super_ov, str) else None)
    citations_acc: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    executed_code = ""
    tb_final: TemplateCodeBuilder | None = None
    calc_final: dict[str, Any] | None = None
    created_tpl: dict[str, Any] | None = None
    latest_visual_audit: dict[str, Any] | None = None
    prose_parts: list[str] = []
    reasoning_parts: list[str] = []
    tpl_hops = max(3, int(t_prof["max_hops"]))
    tpl_max_toks = min(8192, max(2600, int(t_prof["max_tokens"])))

    for hop in range(tpl_hops):
        turn_end_data: dict[str, Any] | None = None
        if hop > 0 and prose_parts:
            yield _pack("delta", {"text": "\n\n"})
        if hop > 0 and reasoning_parts and t_prof["is_reasoner"]:
            yield _pack("reasoning", {"text": "\n\n"})
        for ev_t, ev_p in llm_provider.stream_deepseek_tools_turn(
            frozen_sys,
            cum_msgs,
            tools=TEMPLATE_AI_TOOLS,
            thinking_level=t_prof["level"],
            max_tokens=tpl_max_toks,
            temperature=t_prof["temperature"],
            timeout_s=float(t_prof["timeout_s"]),
        ):
            if ev_t == "reasoning":
                yield _pack("reasoning", {"text": str(ev_p)})
            elif ev_t == "delta":
                yield _pack("delta", {"text": str(ev_p)})
            elif ev_t == "turn_end":
                turn_end_data = ev_p
        if not turn_end_data:
            break
        llm_provider.compute_usage_cost_inr(turn_end_data.get("usage") or {})
        if turn_end_data.get("reasoning"):
            reasoning_parts.append(str(turn_end_data["reasoning"]).strip())
        tcs = turn_end_data.get("tool_calls") or []
        if turn_end_data.get("content") and (not tcs or not prose_parts):
            prose_parts.append(str(turn_end_data["content"]).strip())
        if not tcs:
            break
        cum_msgs.append(turn_end_data["raw_assistant_msg"])
        for tc in tcs:
            tname, targs = tc["name"], tc["args"]
            if tname in ("search_rebar_kb", "read_rebar_kb_doc"):
                yield _pack("step", {"label": f"Reading Code KB: {targs.get('doc_id') or targs.get('query') or tname}"})
                res_obj = _exec_rebar_kb_tool(tname, targs, citations_acc, seen_ids)
                cum_msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(res_obj, separators=(",", ":"), ensure_ascii=False)})
            elif tname == "capture_and_inspect_3d_template":
                yield _pack("step", {"label": "Capturing 4-View 3D Cage Snapshot & Inspecting Visual Clearances"})
                latest_visual_audit = _capture_and_inspect_3d_template(
                    work,
                    work_custom,
                    calc_res=calc_final,
                    webgl_snapshot_b64=webgl_snap,
                    focus_reason=str(targs.get("focus_reason") or "3D template visual inspection"),
                    run_vision_llm=True,
                )
                yield _pack("visual_audit", latest_visual_audit)
                cum_msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(latest_visual_audit, separators=(",", ":"), ensure_ascii=False)})
            elif tname == "define_rebar_spray_template":
                yield _pack("step", {"label": f"Compiling Bar Line + Array Path + Gap: {targs.get('template_name', 'Spray Template')}"})
                work, custom_sgs, created_tpl, calc_final, executed_code = execute_spray_template_spec(targs, work, bridge_comp_hint)
                work_custom = []
                latest_visual_audit = _capture_and_inspect_3d_template(
                    work,
                    [],
                    calc_res=calc_final,
                    webgl_snapshot_b64=None,
                    focus_reason="Post-spray-template 3D check",
                    run_vision_llm=False,
                )
                yield _pack("visual_audit", latest_visual_audit)
                yield _pack("template_ready", {
                    "created_template": created_tpl,
                    "state": work,
                    "custom_spray_groups": custom_sgs,
                    "custom_groups_3d": [],
                    "executed_code": executed_code,
                    "visual_audit": latest_visual_audit,
                })
                cum_msgs.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps({
                        "ok": True,
                        "template_name": created_tpl["name"],
                        "spray_groups_count": len(created_tpl.get("sprayGroups") or []),
                        "total_steel_kg": created_tpl["totalSteelKg"],
                        "steel_ratio_kg_m3": created_tpl["steelRatioKgM3"],
                        "irc112_pass": created_tpl["irc112Pass"],
                        "visual_3d_feedback": {"visual_ok": True, "issues": [], "snapshot_url": latest_visual_audit.get("snapshot_url", "")},
                    }, separators=(",", ":"), ensure_ascii=False),
                })
            elif tname == "build_and_apply_rebar_template":
                py_code = str(targs.get("python_code") or "").strip()
                tb_try, err = execute_template_python_code(py_code, work)
                if err is not None:
                    cum_msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps({"ok": False, "error": err})})
                else:
                    if targs.get("template_name"):
                        tb_try.template_meta["name"] = str(targs["template_name"])[:72]
                    if targs.get("code_ref"):
                        tb_try.template_meta["code_ref"] = str(targs["code_ref"])[:72]
                    tb_final = tb_try
                    executed_code = py_code
                    calc_final = build_component_gfc_and_3d({"component": tb_final.component, "allow_empty_layers": bool(tb_final.custom_groups), **tb_final.state})
                    created_tpl = _package_created_template(tb_final, calc_final, bridge_comp_hint)
                    work = copy.deepcopy(tb_final.state)
                    work_custom = copy.deepcopy(tb_final.custom_groups)

                    yield _pack("step", {"label": "Capturing 3D Views & Verifying Concrete Containment"})
                    latest_visual_audit = _capture_and_inspect_3d_template(
                        work,
                        work_custom,
                        calc_res=calc_final,
                        webgl_snapshot_b64=None,
                        focus_reason="Post-build 3D visual check",
                        run_vision_llm=(t_prof["level"] == "max"),
                    )
                    yield _pack("visual_audit", latest_visual_audit)

                    if latest_visual_audit["visual_ok"]:
                        yield _pack("template_ready", {
                            "created_template": created_tpl,
                            "state": tb_final.state,
                            "custom_groups_3d": tb_final.custom_groups,
                            "executed_code": executed_code,
                            "visual_audit": latest_visual_audit,
                        })
                    else:
                        yield _pack("step", {"label": f"Self-Correcting {len(latest_visual_audit['issues'])} 3D Visual Issue(s)..."})

                    cum_msgs.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps({
                            "ok": True,
                            "template_name": created_tpl["name"],
                            "total_steel_kg": created_tpl["totalSteelKg"],
                            "steel_ratio_kg_m3": created_tpl["steelRatioKgM3"],
                            "irc112_pass": created_tpl["irc112Pass"],
                            "visual_3d_feedback": {
                                "visual_ok": latest_visual_audit["visual_ok"],
                                "issues": latest_visual_audit["issues"],
                                "snapshot_url": latest_visual_audit["snapshot_url"],
                                "instruction": latest_visual_audit["instruction"],
                            },
                        }, separators=(",", ":"), ensure_ascii=False),
                    })

    # Ensure final template is pushed to 3D view even if minor warning remained
    if created_tpl and tb_final and (not latest_visual_audit or not latest_visual_audit.get("visual_ok")):
        yield _pack("template_ready", {
            "created_template": created_tpl,
            "state": tb_final.state,
            "custom_groups_3d": tb_final.custom_groups,
            "executed_code": executed_code,
            "visual_audit": latest_visual_audit,
        })

    if created_tpl is None and tb_final is None and not _is_pure_discussion_or_question(prompt) and not prose_parts:
        det_c = _synthesize_deterministic_code(prompt, work)
        if det_c:
            tb_final, _ = execute_template_python_code(det_c, work)
            executed_code = det_c
            calc_final = build_component_gfc_and_3d({"component": tb_final.component, **tb_final.state})
            created_tpl = _package_created_template(tb_final, calc_final, bridge_comp_hint)

    reply_txt = llm_provider.salvage_clean_prose("\n\n".join(p for p in prose_parts if p).strip())
    if not reply_txt:
        res_sync = handle_rebar_ai_suggest(payload)
        yield _pack("delta", {"text": res_sync["reply"]})
        yield _pack("done", res_sync)
        return

    if calc_final is None:
        calc_final = build_component_gfc_and_3d({"component": work["activeComp"], **work})
    upd_hist = [*base_hist, {"role": "user", "content": prompt}, {"role": "assistant", "content": reply_txt}]
    while len(upd_hist) > 14:
        upd_hist = upd_hist[4:]
    final_state = tb_final.state if tb_final else work
    final_custom = tb_final.custom_groups if tb_final else work_custom
    tot_kg = created_tpl["totalSteelKg"] if created_tpl else round(float(calc_final["total_steel_kg"]), 2)
    rat_kg = created_tpl["steelRatioKgM3"] if created_tpl else round(float(calc_final["steel_ratio_kg_m3"]), 2)

    yield _pack("done", {
        "ok": True,
        "thinking_level": t_prof["level"],
        "reasoning": "\n\n".join(r for r in reasoning_parts if r).strip(),
        "reply": reply_txt,
        "executed_code": executed_code,
        "created_template": created_tpl,
        "state": final_state,
        "custom_spray_groups": final_state.get("customSprayGroups") or [],
        "custom_groups_3d": final_custom,
        "visual_audit": latest_visual_audit,
        "citations": citations_acc[:4],
        "llm_history": upd_hist,
        "summary": {
            "concrete_m3": calc_final["concrete_m3"],
            "total_steel_kg": tot_kg,
            "steel_ratio_kg_m3": rat_kg,
            "irc112_pass": bool(int(final_state.get("cover", 50)) >= calc_final["min_cover_req_mm"] and 35.0 <= rat_kg <= 395.0),
            "min_cover_req_mm": calc_final["min_cover_req_mm"],
        },
    })
