"""Design Line Smart Bridge v6.91 — Verified 56-Template Multi-Arrangement Rebar & PSC PT Catalog (K-64 / K-98 / K-249 / K-250).

Single source of truth for ALL 13 bridge studio components × 4–6 genuinely distinct real-world
Indian PWD / NHAI / MoRTH / IRC:112-2020 / IRC:78-2014 / IRC:SP:114-2018 / IS:2502 / SP:34
bar & post-tensioning arrangements:
  1.  tbeam_3g      (5 templates: TB-01 .. TB-05)
  2.  psci_girder   (4 templates: PI-01 .. PI-04 — Parabolic LRPC PT Tendons + Precast Flange + Bulb Links + Deck)
  3.  psc_box_1cell (4 templates: PB-01 .. PB-04 — Twin-Web Parabolic 19T15.2 PT Tendons + 2-Way Slabs + Haunches)
  4.  cross_girder  (4 templates: CG-01 .. CG-04)
  5.  solid_slab    (6 templates: SL-01 .. SL-04 RCC + SL-05 Post-Tensioned PSC Slab + SL-06 Composite Deck!)
  6.  box_2cell     (4 templates: BX-01 .. BX-04)
  7.  pier_cap      (5 templates: PC-01 .. PC-05 — incl. Stepped-Seat Transition Pier Cap PC-05)
  8.  pier_rect     (4 templates: PR-01 .. PR-04)
  9.  pier_circ     (4 templates: CR-01 .. CR-04)
  10. pile_cap      (4 templates: PL-01 .. PL-04 — IRC:78 3.0D Pitch / pcD >= 1.5D / 75 mm Embedment)
  11. open_footing  (4 templates: OF-01 .. OF-04)
  12. well_caisson  (4 templates: WL-01 .. WL-04)
  13. abutment      (4 templates: AB-01 .. AB-04)
  Total = 56 verified templates.

Template #1 of every studio component is its verified default (`isDefault: True`) and feeds
`rebar_studio_engine.default_spec_for_component(cid)` directly so Python & JS can never drift.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any


# Reference concrete envelopes (mm) used for standalone preview / BBS defaults
COMPONENT_DEFAULT_PARAMS: dict[str, dict[str, Any]] = {
    "tbeam_3g": {"deckW": 8500, "girderD": 1600, "webB": 400, "slabT": 225, "span": 18000, "nGirders": 3},
    "psci_girder": {
        "deckW": 8400,
        "girderD": 3020,
        "webB": 300,
        "bulbW": 900,
        "topFlangeW": 1000,
        "slabT": 220,
        "span": 44500,
        "endBlockL": 2300,
        "taperL": 2000,
        "nGirders": 3,
    },
    "psc_box_1cell": {"deckW": 10500, "boxD": 2100, "botW": 5200, "webT": 420, "topT": 260, "botT": 260, "span": 35000},
    "cross_girder": {"cgL": 6200, "cgD": 1350, "cgW": 350},
    "solid_slab": {"slW": 8500, "slD": 750, "slL": 10000},
    "box_2cell": {"cellW": 4000, "cellH": 3500, "wallT": 450, "barrel": 12000},
    "pier_cap": {"capL": 8500, "capW": 2100, "capD": 1600},
    "pier_rect": {"bx": 1400, "by": 1000, "hz": 6000},
    "pier_circ": {"dia": 1400, "hz": 6500},
    "pile_cap": {"pcX": 5100, "pcY": 5100, "pcD": 1800, "pileDia": 1200, "pileLen": 12000},
    "open_footing": {"ftX": 4800, "ftY": 8200, "ftD": 1200, "pedW": 1600},
    "well_caisson": {"wellDia": 7000, "steinT": 1100, "wellH": 14000, "capD": 1800},
    "abutment": {"abL": 8400, "abH": 4243, "abT": 1000},
}


# Canonical primary default template IDs exposed in Single-Default UI mode (v6.93.0)
# All 56 templates remain intact in BUILTIN_REBAR_CATALOG; non-primary variants are tagged "internal_preset".
PRIMARY_DEFAULT_IDS: frozenset[str] = frozenset({
    "TB-01",
    "PI-01",
    "PB-01",
    "CG-01",
    "CG-03",
    "SL-01",
    "SL-06",
    "BX-01",
    "PC-01",
    "PC-05",
    "PR-01",
    "CR-01",
    "PL-01",
    "OF-01",
    "WL-01",
    "AB-01",
    "AB-02",
})


# Backward-compatible aliases for any saved projects / localStorage configs referencing v4.11 IDs
LEGACY_TEMPLATE_ALIASES: dict[str, str] = {
    "DS-T1": "SL-02",
    "DS-T2": "SL-01",
    "DS-T3": "SL-03",
    "GR-T1": "TB-02",
    "GR-T2": "TB-01",
    "GR-T3": "TB-03",
    "CG-T1": "CG-01",
    "BC-T1": "BX-01",
    "BC-T2": "BX-02",
    "PC-T1": "PC-01",
    "PC-T2": "PC-02",
    "PS-T1": "CR-01",
    "PS-T2": "CR-02",
    "FD-T1": "PL-01",
    "FD-T2": "PL-02",
    "AB-T1": "AB-02",
    "AB-T2": "AB-01",
}


def _ly(
    mark: str,
    role: str,
    desc: str,
    shape: str,
    dia: int,
    mode: str,
    qty: int,
    color: str,
    *,
    altDia: int = 0,
    endPitchMm: int | None = None,
    midPitchMm: int | None = None,
    legs: int | None = None,
    strandsPerCable: int | None = None,
    visible: bool = True,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "mark": mark,
        "role": role,
        "desc": desc,
        "shape": shape,
        "dia": dia,
        "altDia": altDia,
        "mode": mode,
        "qty": qty,
        "visible": visible,
        "color": color,
    }
    if endPitchMm is not None:
        row["endPitchMm"] = endPitchMm
    if midPitchMm is not None:
        row["midPitchMm"] = midPitchMm
    if legs is not None:
        row["legs"] = legs
    if strandsPerCable is not None:
        row["strandsPerCable"] = strandsPerCable
    return row


def _tpl(
    tid: str,
    studio_comp: str,
    bridge_comp: str,
    name: str,
    arrangement_tag: str,
    code_ref: str,
    pattern: str,
    *,
    is_default: bool = False,
    bridge_keys: list[str] | None = None,
    curtail_share: float = 0.0,
    cut_min: float = 0.0,
    cut_max: float = 0.0,
    cut_ratio: float = 0.20,
    crank_deg: int = 0,
    hook_type: str = "90",
    stirrup_zone: str = "zoned_3",
    allowed_dias: list[int] | None = None,
    min_sp: int = 100,
    max_sp: int = 200,
    concrete_grade: str = "M35",
    steel_grade: str = "Fe500D",
    cover: int = 45,
    desc: str = "",
    layers: list[dict[str, Any]],
    linked_lsp_templates: list[str] | None = None,
    lsp_sheet_ids: list[str] | None = None,
    consultant_pack_id: str = "",
    default_params_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    dp_out = copy.deepcopy(COMPONENT_DEFAULT_PARAMS[studio_comp])
    if isinstance(default_params_override, dict):
        dp_out.update(default_params_override)
    return {
        "id": tid,
        "studioComp": studio_comp,
        "component": bridge_comp,
        "bridgeKeys": list(bridge_keys) if bridge_keys else [bridge_comp],
        "isDefault": is_default,
        "uiVisibility": "primary_default" if tid in PRIMARY_DEFAULT_IDS else "internal_preset",
        "name": name,
        "arrangementTag": arrangement_tag,
        "codeRef": code_ref,
        "linkedLspTemplates": list(linked_lsp_templates or []),
        "lspSheetIds": list(lsp_sheet_ids or []),
        "consultantPackId": str(consultant_pack_id or ""),
        "pattern": pattern,
        "curtailShare": curtail_share,
        "cutMin": cut_min,
        "cutMax": cut_max,
        "cutRatio": cut_ratio,
        "crankDeg": crank_deg,
        "hookType": hook_type,
        "stirrupZone": stirrup_zone,
        "allowedDias": list(allowed_dias or [12, 16, 20, 25]),
        "minSpacingMm": min_sp,
        "maxSpacingMm": max_sp,
        "concreteGrade": concrete_grade,
        "steelGrade": steel_grade,
        "cover": cover,
        "desc": desc,
        "defaultParams": dp_out,
        "studioState": {
            "activeComp": studio_comp,
            "concreteGrade": concrete_grade,
            "steelGrade": steel_grade,
            "cover": cover,
            "activePattern": pattern,
            "cutRatio": cut_ratio,
            "stirrupZone": stirrup_zone,
            "layers": layers,
        },
    }


BUILTIN_REBAR_CATALOG: list[dict[str, Any]] = [
    # =========================================================================
    # 1. tbeam_3g — MULTI-GIRDER RCC T-BEAM SUPERSTRUCTURE (5 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "TB-01", "tbeam_3g", "rcc_girder",
        "Standard 2-Layer BMD Curtailed + 4-Leg Zoned Stirrups",
        "2-Layer BMD Curtailed",
        "IRC:112 Cl. 15.2.3 & MoRTH Std Plan (Default)",
        "alternate_curtailed",
        is_default=True, curtail_share=0.50, cut_min=0.14, cut_max=0.28, cut_ratio=0.20,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=45,
        desc="Complete IRC:112 / MoRTH T-Beam: 4-T32 L1 + 4-T25 curtailed L2 + 4L zoned stirrups + 2-mat deck + IRC:5 M40 crash barrier loops & longs.",
        layers=[
            _ly("B1", "main", "Bottom Layer-1 Through Flexural U-Bars", "21 (U-Bar)", 32, "count", 4, "#ef4444"),
            _ly("B2", "curtailed", "Bottom Layer-2 BMD Curtailed Bars (IRC:112)", "00 (Straight)", 25, "count", 4, "#f59e0b"),
            _ly("B3", "top_bar", "Top Web Hanger & Support Hogging U-Bars", "21 (U-Bar)", 20, "count", 4, "#06b6d4"),
            _ly("S1", "tie", "4-Legged 3-Zone Closed 135° Shear Stirrups", "51 (135° Tie)", 12, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=175, legs=4),
            _ly("B4", "skin", "Web Both-Face Skin Bars (IRC:112 Cl. 16.5.5)", "00 (Straight)", 16, "count", 6, "#10b981"),
            _ly("D1", "deck_tr", "Deck Slab Transverse 2-Mat Main U-Bars", "21 (U-Bar)", 16, "spacing", 140, "#a855f7"),
            _ly("D2", "link", "Deck Slab Longitudinal Distribution 2-Mat", "00 (Straight)", 12, "spacing", 150, "#14b8a6"),
            _ly("CB1", "cb_loop", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 125, "#ec4899"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (6/Side)", "00 (Straight)", 12, "count", 6, "#0ea5e9"),
        ],
    ),
    _tpl(
        "TB-02", "tbeam_3g", "rcc_girder",
        "Full-Length Uniform Straight Cage + Uniform 4L Stirrups",
        "Uniform Straight",
        "IRC:112 Baseline Full-Length Fabrication",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=45,
        desc="100% full-length Layer-1 & Layer-2 main bars with uniform 4-legged stirrups @ 125 mm c/c for fast error-free site tying.",
        layers=[
            _ly("B1", "main", "Bottom Layer-1 Full-Length Flexural U-Bars", "21 (U-Bar)", 32, "count", 4, "#ef4444"),
            _ly("B2", "curtailed", "Bottom Layer-2 Full-Length Straight Bars", "00 (Straight)", 25, "count", 4, "#f59e0b"),
            _ly("B3", "top_bar", "Top Web Hanger Full-Length U-Bars", "21 (U-Bar)", 20, "count", 4, "#06b6d4"),
            _ly("S1", "tie", "4-Legged Uniform Closed 135° Stirrups", "51 (135° Tie)", 12, "spacing", 125, "#3b82f6", endPitchMm=125, midPitchMm=125, legs=4),
            _ly("B4", "skin", "Web Both-Face Skin Bars (IRC:112 Cl. 16.5.5)", "00 (Straight)", 16, "count", 6, "#10b981"),
            _ly("D1", "deck_tr", "Deck Slab Transverse 2-Mat Main U-Bars", "21 (U-Bar)", 16, "spacing", 140, "#a855f7"),
            _ly("D2", "link", "Deck Slab Longitudinal Distribution 2-Mat", "00 (Straight)", 12, "spacing", 150, "#14b8a6"),
        ],
    ),
    _tpl(
        "TB-03", "tbeam_3g", "rcc_girder",
        "PWD 45° Cranked / Bent-Up Shear Bars + 4-Leg Zoned",
        "45° Cranked Shear",
        "IS:2502 Shape 41 / PWD Bent-Up Shear Practice",
        "cranked_45",
        curtail_share=0.50, cut_min=0.16, cut_max=0.26, cut_ratio=0.20, crank_deg=45,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=45,
        desc="Layer-2 bottom bars crank upward at 45° near supports to resist diagonal shear & end hogging, relaxing stirrup congestion.",
        layers=[
            _ly("B1", "main", "Bottom Layer-1 Through Flexural U-Bars", "21 (U-Bar)", 32, "count", 4, "#ef4444"),
            _ly("B2", "curtailed", "Bottom Layer-2 45° Cranked Bent-Up Shear Bars", "41 (45° Crank)", 25, "count", 4, "#f59e0b"),
            _ly("B3", "top_bar", "Top Web Hanger & Support U-Bars", "21 (U-Bar)", 20, "count", 4, "#06b6d4"),
            _ly("S1", "tie", "4-Legged 3-Zone Closed 135° Stirrups (Relaxed)", "51 (135° Tie)", 12, "spacing", 120, "#3b82f6", endPitchMm=120, midPitchMm=200, legs=4),
            _ly("B4", "skin", "Web Both-Face Skin Bars", "00 (Straight)", 16, "count", 6, "#10b981"),
            _ly("D1", "deck_tr", "Deck Slab Transverse 2-Mat Main U-Bars", "21 (U-Bar)", 16, "spacing", 140, "#a855f7"),
            _ly("D2", "link", "Deck Slab Longitudinal Distribution 2-Mat", "00 (Straight)", 12, "spacing", 150, "#14b8a6"),
        ],
    ),
    _tpl(
        "TB-04", "tbeam_3g", "rcc_girder",
        "Continuous Multi-Span Heavy Hogging Top + Curtailed Bottom",
        "Continuous Hogging",
        "IRC:112 Continuous Deck / Integral Bridge",
        "continuous_hogging",
        curtail_share=0.45, cut_min=0.16, cut_max=0.28, cut_ratio=0.22,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M40", cover=45,
        desc="Heavy 6-T28 top continuity hogging steel + denser deck longitudinal steel over intermediate piers with curtailed sagging bottom.",
        layers=[
            _ly("B1", "main", "Bottom Layer-1 Continuous Flexural U-Bars", "21 (U-Bar)", 28, "count", 4, "#ef4444"),
            _ly("B2", "curtailed", "Bottom Layer-2 Mid-Span Sagging Curtailed", "00 (Straight)", 25, "count", 4, "#f59e0b"),
            _ly("B3", "top_bar", "Heavy Top Continuity Hogging Over-Pier U-Bars", "21 (U-Bar)", 28, "count", 6, "#06b6d4"),
            _ly("S1", "tie", "4-Legged 3-Zone Continuity Shear Stirrups", "51 (135° Tie)", 12, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=160, legs=4),
            _ly("B4", "skin", "Web Both-Face Crack-Control Skin Bars", "00 (Straight)", 16, "count", 6, "#10b981"),
            _ly("D1", "deck_tr", "Deck Slab Transverse 2-Mat Main U-Bars", "21 (U-Bar)", 16, "spacing", 125, "#a855f7"),
            _ly("D2", "link", "Heavy Continuity Deck Longitudinal 2-Mat", "00 (Straight)", 16, "spacing", 150, "#14b8a6"),
        ],
    ),
    _tpl(
        "TB-05", "tbeam_3g", "rcc_girder",
        "Heavy Seismic Zone IV/V Long-Span (6-Leg Stirrups + Heavy Cage)",
        "6L Seismic Zone V",
        "IRC:SP:114-2018 Seismic Ductile Girder",
        "alternate_curtailed",
        curtail_share=0.40, cut_min=0.12, cut_max=0.22, cut_ratio=0.16,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[25, 28, 32, 36],
        concrete_grade="M40", cover=45,
        desc="High-capacity 5-T32 + 4-T28 flexural cage confined by 6-legged closed 135° seismic stirrups @ 85/140 mm + 8-T16 skin bars.",
        layers=[
            _ly("B1", "main", "Bottom Layer-1 Heavy Seismic U-Bars", "21 (U-Bar)", 32, "count", 5, "#ef4444"),
            _ly("B2", "curtailed", "Bottom Layer-2 Heavy Curtailed Bars", "00 (Straight)", 28, "count", 4, "#f59e0b"),
            _ly("B3", "top_bar", "Heavy Top Seismic Reversal Hogging U-Bars", "21 (U-Bar)", 25, "count", 4, "#06b6d4"),
            _ly("S1", "tie", "6-Legged 3-Zone Closed 135° Seismic Stirrups", "51 (135° Tie)", 12, "spacing", 85, "#3b82f6", endPitchMm=85, midPitchMm=140, legs=6),
            _ly("B4", "skin", "Dense Web Both-Face Torsion & Skin Bars", "00 (Straight)", 16, "count", 8, "#10b981"),
            _ly("D1", "deck_tr", "Deck Slab Transverse 2-Mat Heavy U-Bars", "21 (U-Bar)", 16, "spacing", 125, "#a855f7"),
            _ly("D2", "link", "Deck Slab Longitudinal Distribution 2-Mat", "00 (Straight)", 12, "spacing", 140, "#14b8a6"),
        ],
    ),

    # =========================================================================
    # 2. psci_girder — PURE PRECAST 3-ZONE PSC I-GIRDER / L-GIRDER (4 ARRANGEMENTS)
    #    Modeled 1:1 on Verified Consultant 45m PSC L-Girder GFC Standard (K-120):
    #      • Pure Precast Yard L-Girder (Deck Slab & Crash Barrier stay cleanly in `deck_slab`!)
    #      • 3-Zone Stepped Concrete Adaptation: Solid End-Block -> Web Taper -> Thin I-Web + Bulb + Top Flange
    #      • Complete Bar Set: PT1 (splayed parabolic tendons), a3/a2/a1 (4L->2L varying web stirrups),
    #        d3/d2/d1 (top-flange sloped hairpins), e3/e2/e1 (deck shear-connector loops),
    #        b1 (top flange 10 Nos), c1 (top-flange soffit 2x5 Nos), g1 (bulb soffit 6 Nos),
    #        k1/k1a (bulb side + 600+600 staggered splice), j3/j2/j1 (bulb splayed links),
    #        h1 (end-block/taper cranked outer bars), i1 (web both-face skin bars),
    #        m1 (8 dia @ 75 bearing serpentine mesh) & PB1 (20 dia helical bursting spirals).
    # =========================================================================
    _tpl(
        "PI-01", "psci_girder", "rcc_girder",
        "PSC L-Girder Consultant Std [S01/S04/S05/S06] — 6×19T15.2 Splayed PT + a1..a3, b1..k1a, m1",
        "6×19T15.2 3-Zone L-Girder [S06]",
        "IRC:112 Cl. 10.3/13.5 & Consultant 15-Sheet GFC Standard (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[10, 12, 16, 20, 25],
        concrete_grade="M50", cover=40,
        linked_lsp_templates=[
            "S01_DIMENSION_DETAIL_OF_LONGITUDINAL_GIRDER.lsp",
            "S04_CABLE_PROFILE_SH1.lsp",
            "S05_CABLE_PROFILE_SH2_END_BLOCK.lsp",
            "S06_RF_DETAILS_OF_L_GIRDER.lsp",
        ],
        lsp_sheet_ids=["S01", "S04", "S05", "S06"],
        consultant_pack_id="PSC_CONSULTANT_15SHEET_STD",
        desc="Authentic 3-Zone Precast PSC L-Girder (1:1 S04/S05/S06): 6×19T15.2 splayed parabolic LRPC tendons, 4L→2L size-varying web stirrups (a3/a2/a1), top-flange hairpins (d1..d3), deck shear loops (e1..e3), splayed bulb links (j1..j3), cranked end-block bars (h1), web skin (i1), bulb splice (k1/k1a), 8Ø bearing mesh 'm1' & T20 bursting spirals.",
        layers=[
            _ly("PT1", "pt_tendon", "Splayed Parabolic PT Cables (6×19T15.2 LRPC, ±200mm Bulb Splay)", "PT (Parabolic)", 16, "count", 6, "#d946ef", strandsPerCable=19),
            _ly("a1", "tie", "Web 3-Zone Stirrups: 4L Varying (a3 @100) → 2L (a2 @100 / a1 @150)", "51 (135° Tie)", 12, "spacing", 100, "#ec4899", endPitchMm=100, midPitchMm=150, legs=4),
            _ly("d1", "tf_hairpin", "Top-Flange Transverse Hairpins (d3 @100 / d2 @150 / d1 @200)", "21 (U-Bar)", 10, "spacing", 100, "#8b5cf6", endPitchMm=100, midPitchMm=200),
            _ly("e1", "shear_loop", "Composite Deck Shear-Connector Loops (e3 @100 / e2 @150 / e1 @200)", "51 (135° Tie)", 12, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=200, legs=2),
            _ly("b1", "top_bar", "Top Flange Top Longitudinal Bars (10 Nos)", "00 (Straight)", 12, "count", 10, "#06b6d4"),
            _ly("c1", "tf_soffit", "Top Flange Sloped Underside Bars (2×5 Nos)", "00 (Straight)", 10, "count", 10, "#0ea5e9"),
            _ly("g1", "main", "Bottom Bulb Soffit Main Longitudinal Bars (6 Nos)", "00 (Straight)", 16, "count", 6, "#ef4444"),
            _ly("k1", "bulb_side", "Bottom Bulb Side & End-Block Splice Bars (k1+k1a, 2×6 Nos, 600 Lap)", "00 (Straight)", 10, "count", 12, "#e11d48"),
            _ly("j1", "bulb_link", "Bottom Bulb Splayed Confinement Links (j3 @100 / j2 @150 / j1 @200)", "51 (135° Tie)", 10, "spacing", 100, "#f97316", endPitchMm=100, midPitchMm=200),
            _ly("h1", "eb_outer_skin", "End-Block & Taper Cranked Outer-Face Bars (2×12 Nos + 600 Ld)", "41 (45° Crank)", 12, "count", 24, "#dc2626"),
            _ly("i1", "skin", "Web Both-Face Continuous Longitudinal Skin Bars (2×12 Nos)", "00 (Straight)", 10, "count", 24, "#f59e0b"),
            _ly("m1", "bearing_mesh", "Bearing 2-Layer Serpentine Mesh Type 'm1' (8Ø @ 75 c/c, 675×675)", "21 (U-Bar)", 8, "spacing", 75, "#eab308"),
            _ly("PB1", "haunch", "End-Block T20 Helical Anchorage Bursting Spirals (IRC:SP:105)", "77 (Helical)", 20, "spacing", 60, "#10b981"),
        ],
    ),
    _tpl(
        "PI-02", "psci_girder", "rcc_girder",
        "Heavy Seismic Zone IV/V Precast PSC L-Girder (6×19T15.2 PT + Dense 4L Stirrups)",
        "6×19T15.2 Seismic Zone V",
        "IRC:112 Cl. 13.5 + IRC:SP:114 Seismic PSC",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[12, 16, 20, 25],
        concrete_grade="M50", cover=40,
        desc="Heavy seismic 3-zone PSC L-Girder: 6×19T15.2 splayed tendons, tighter T12 @ 85/125 mm 4L→2L stirrups, T16 shear loops, 8-T20 bulb main bars, T12 skin/cranked cage & T20 spirals.",
        layers=[
            _ly("PT1", "pt_tendon", "Heavy Splayed Parabolic PT Cables (6×19T15.2 LRPC)", "PT (Parabolic)", 16, "count", 6, "#d946ef", strandsPerCable=19),
            _ly("a1", "tie", "Heavy Seismic Web Stirrups: 4L (a3 @85) → 2L (a1 @125)", "51 (135° Tie)", 12, "spacing", 85, "#ec4899", endPitchMm=85, midPitchMm=125, legs=4),
            _ly("d1", "tf_hairpin", "Top-Flange Transverse Hairpins (d3 @90 / d1 @150)", "21 (U-Bar)", 12, "spacing", 90, "#8b5cf6", endPitchMm=90, midPitchMm=150),
            _ly("e1", "shear_loop", "Heavy Deck Shear-Connector Loops (e3 @90 / e1 @150)", "51 (135° Tie)", 16, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=150, legs=2),
            _ly("b1", "top_bar", "Top Flange Top Longitudinal Bars (10 Nos)", "00 (Straight)", 16, "count", 10, "#06b6d4"),
            _ly("c1", "tf_soffit", "Top Flange Sloped Underside Bars (2×5 Nos)", "00 (Straight)", 12, "count", 10, "#0ea5e9"),
            _ly("g1", "main", "Heavy Bottom Bulb Soffit Main Bars (8 Nos)", "00 (Straight)", 20, "count", 8, "#ef4444"),
            _ly("k1", "bulb_side", "Bottom Bulb Side & Splice Bars (k1+k1a, 2×6 Nos)", "00 (Straight)", 12, "count", 12, "#e11d48"),
            _ly("j1", "bulb_link", "Bottom Bulb Splayed Confinement Links (@90 / @150)", "51 (135° Tie)", 12, "spacing", 90, "#f97316", endPitchMm=90, midPitchMm=150),
            _ly("h1", "eb_outer_skin", "End-Block & Taper Cranked Outer Bars (2×12 Nos)", "41 (45° Crank)", 16, "count", 24, "#dc2626"),
            _ly("i1", "skin", "Web Both-Face Heavy Skin & Torsion Bars (2×12 Nos)", "00 (Straight)", 12, "count", 24, "#f59e0b"),
            _ly("m1", "bearing_mesh", "Bearing 2-Layer Mesh Type 'm1' (10Ø @ 75 c/c)", "21 (U-Bar)", 10, "spacing", 75, "#eab308"),
            _ly("PB1", "haunch", "End-Block T20 Helical Bursting Spirals", "77 (Helical)", 20, "spacing", 55, "#10b981"),
        ],
    ),
    _tpl(
        "PI-03", "psci_girder", "rcc_girder",
        "Medium-Span 28–36m Precast PSC L-Girder (4×12T15.2 Splayed PT + 3-Zone L-Cage)",
        "4×12T15.2 Medium Span",
        "IRC:112 Precast Viaduct / Flyover Girder (28–36m)",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[10, 12, 16, 20],
        concrete_grade="M45", cover=40,
        desc="Optimized 28–36m Precast PSC L-Girder: 4×12T15.2 splayed parabolic tendons, 4L→2L varying web stirrups @ 100/175 mm, d/e/j zoned links, 6-T16 bulb bars & T16 spirals.",
        layers=[
            _ly("PT1", "pt_tendon", "Splayed Parabolic PT Cables (4×12T15.2 LRPC)", "PT (Parabolic)", 16, "count", 4, "#d946ef", strandsPerCable=12),
            _ly("a1", "tie", "Web 3-Zone Stirrups: 4L (a3 @100) → 2L (a1 @175)", "51 (135° Tie)", 12, "spacing", 100, "#ec4899", endPitchMm=100, midPitchMm=175, legs=4),
            _ly("d1", "tf_hairpin", "Top-Flange Transverse Hairpins (@125 / @200)", "21 (U-Bar)", 10, "spacing", 125, "#8b5cf6", endPitchMm=125, midPitchMm=200),
            _ly("e1", "shear_loop", "Composite Deck Shear-Connector Loops (@125 / @200)", "51 (135° Tie)", 12, "spacing", 125, "#3b82f6", endPitchMm=125, midPitchMm=200, legs=2),
            _ly("b1", "top_bar", "Top Flange Top Longitudinal Bars (8 Nos)", "00 (Straight)", 12, "count", 8, "#06b6d4"),
            _ly("c1", "tf_soffit", "Top Flange Sloped Underside Bars (2×4 Nos)", "00 (Straight)", 10, "count", 8, "#0ea5e9"),
            _ly("g1", "main", "Bottom Bulb Soffit Main Bars (6 Nos)", "00 (Straight)", 16, "count", 6, "#ef4444"),
            _ly("k1", "bulb_side", "Bottom Bulb Side & Splice Bars (2×5 Nos)", "00 (Straight)", 10, "count", 10, "#e11d48"),
            _ly("j1", "bulb_link", "Bottom Bulb Splayed Confinement Links (@125 / @200)", "51 (135° Tie)", 10, "spacing", 125, "#f97316", endPitchMm=125, midPitchMm=200),
            _ly("h1", "eb_outer_skin", "End-Block & Taper Cranked Outer Bars (2×8 Nos)", "41 (45° Crank)", 12, "count", 16, "#dc2626"),
            _ly("i1", "skin", "Web Both-Face Longitudinal Skin Bars (2×8 Nos)", "00 (Straight)", 10, "count", 16, "#f59e0b"),
            _ly("m1", "bearing_mesh", "Bearing 2-Layer Mesh Type 'm1' (8Ø @ 75 c/c)", "21 (U-Bar)", 8, "spacing", 75, "#eab308"),
            _ly("PB1", "haunch", "End-Block T16 Helical Bursting Spirals", "77 (Helical)", 16, "spacing", 65, "#10b981"),
        ],
    ),
    _tpl(
        "PI-04", "psci_girder", "rcc_girder",
        "Economical Short/Medium 20–28m Precast PSC L-Girder (3×12T15.2 PT + Curtailed Bulb)",
        "3×12T15.2 Economical",
        "IRC:112 Economical Precast Span (20–28m)",
        "alternate_curtailed",
        curtail_share=0.50, cut_min=0.16, cut_max=0.28, cut_ratio=0.22,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[10, 12, 16, 20],
        concrete_grade="M45", cover=40,
        desc="Economical 20–28m Precast PSC L-Girder: 3×12T15.2 parabolic tendons, T10/T12 zoned 3-zone stirrups @ 110/200 mm, 50% curtailed nominal bulb bars & T16 bursting spirals.",
        layers=[
            _ly("PT1", "pt_tendon", "Parabolic PT Cables (3×12T15.2 LRPC)", "PT (Parabolic)", 16, "count", 3, "#d946ef", strandsPerCable=12),
            _ly("a1", "tie", "Web 3-Zone Stirrups: 4L (@110) → 2L (@200)", "51 (135° Tie)", 10, "spacing", 110, "#ec4899", endPitchMm=110, midPitchMm=200, legs=4),
            _ly("d1", "tf_hairpin", "Top-Flange Transverse Hairpins (@150 / @200)", "21 (U-Bar)", 10, "spacing", 150, "#8b5cf6", endPitchMm=150, midPitchMm=200),
            _ly("e1", "shear_loop", "Composite Deck Shear-Connector Loops (@150 / @200)", "51 (135° Tie)", 12, "spacing", 150, "#3b82f6", endPitchMm=150, midPitchMm=200, legs=2),
            _ly("b1", "top_bar", "Top Flange Top Longitudinal Bars (6 Nos)", "00 (Straight)", 12, "count", 6, "#06b6d4"),
            _ly("c1", "tf_soffit", "Top Flange Sloped Underside Bars (2×3 Nos)", "00 (Straight)", 10, "count", 6, "#0ea5e9"),
            _ly("g1", "main", "Bottom Bulb Soffit Bars (6 Nos, 50% Curtailed)", "00 (Straight)", 16, "count", 6, "#ef4444", altDia=12),
            _ly("k1", "bulb_side", "Bottom Bulb Side & Splice Bars (2×4 Nos)", "00 (Straight)", 10, "count", 8, "#e11d48"),
            _ly("j1", "bulb_link", "Bottom Bulb Splayed Confinement Links (@150 / @200)", "51 (135° Tie)", 10, "spacing", 150, "#f97316", endPitchMm=150, midPitchMm=200),
            _ly("h1", "eb_outer_skin", "End-Block & Taper Cranked Outer Bars (2×6 Nos)", "41 (45° Crank)", 12, "count", 12, "#dc2626"),
            _ly("i1", "skin", "Web Both-Face Minimum Skin Bars (2×6 Nos)", "00 (Straight)", 10, "count", 12, "#f59e0b"),
            _ly("m1", "bearing_mesh", "Bearing 2-Layer Mesh Type 'm1' (8Ø @ 75 c/c)", "21 (U-Bar)", 8, "spacing", 75, "#eab308"),
            _ly("PB1", "haunch", "End-Block T16 Helical Bursting Spirals", "77 (Helical)", 16, "spacing", 75, "#10b981"),
        ],
    ),

    # =========================================================================
    # 3. psc_box_1cell — SINGLE-CELL PSC BOX GIRDER + TWIN-WEB PARABOLIC PT (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "PB-01", "psc_box_1cell", "rcc_girder",
        "Standard Single-Cell PSC Box (8×19T15.2 Parabolic PT + 4L Web Stirrups + Haunches)",
        "8×19T15.2 Standard Box",
        "IRC:112 & NHAI Single-Cell Box Girder (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[12, 16, 20, 25],
        concrete_grade="M45", cover=45,
        desc="Complete NHAI/IRC:112 PSC Box: 4×19T15.2 parabolic PT tendons per web (8 total), void-safe twin-web 4L stirrups, 2-mat top/bottom slabs, 45° haunches, and IRC:5 M40 crash barrier.",
        layers=[
            _ly("PT1", "pt_tendon", "Twin-Web Parabolic PT Cables (4/Web = 8×19T15.2 LRPC)", "PT (Parabolic)", 16, "count", 4, "#d946ef", strandsPerCable=19),
            _ly("BX1", "main", "Bottom Soffit Slab Longitudinal 2-Mat Bars", "00 (Straight)", 16, "spacing", 150, "#ef4444"),
            _ly("BX2", "top_bar", "Top Deck & Cantilever Longitudinal 2-Mat", "00 (Straight)", 12, "spacing", 150, "#06b6d4"),
            _ly("BX3", "deck_tr", "Top Cantilever Deck Transverse 2-Mat U-Bars", "21 (U-Bar)", 16, "spacing", 140, "#a855f7"),
            _ly("BX4", "curtailed", "Bottom Soffit Slab Transverse 2-Mat U-Bars", "21 (U-Bar)", 16, "spacing", 150, "#f59e0b"),
            _ly("BX5", "tie", "Twin Web 4-Leg 3-Zone Closed 135° Stirrups", "51 (135° Tie)", 12, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=175, legs=4),
            _ly("BX6", "skin", "Twin Web Both-Face Longitudinal Skin Bars", "00 (Straight)", 16, "count", 12, "#10b981"),
            _ly("BX7", "haunch", "45° Internal Box Corner Haunch Bars (4 Nos)", "00 (Straight)", 16, "spacing", 150, "#ec4899"),
            _ly("CB1", "cb_loop", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 125, "#f43f5e"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (6/Side)", "00 (Straight)", 12, "count", 6, "#0ea5e9"),
        ],
    ),
    _tpl(
        "PB-02", "psc_box_1cell", "rcc_girder",
        "Balanced-Cantilever / Continuous Hogging PSC Box (10×19T15.2 PT + Heavy Deck)",
        "10×19T15.2 Cantilever",
        "IRC:112 Balanced-Cantilever / Continuous Box",
        "continuous_hogging",
        curtail_share=0.40, cut_min=0.16, cut_max=0.28, cut_ratio=0.22,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[16, 20, 25],
        concrete_grade="M50", cover=45,
        desc="10×19T15.2 twin-web parabolic PT tendons + upgraded T20 @ 125 mm top longitudinal & cantilever hogging mats + T16 4L web stirrups for continuous box spans.",
        layers=[
            _ly("PT1", "pt_tendon", "Twin-Web Heavy Parabolic PT Cables (5/Web = 10×19T15.2)", "PT (Parabolic)", 16, "count", 5, "#d946ef", strandsPerCable=19),
            _ly("BX1", "main", "Bottom Soffit Slab Longitudinal 2-Mat", "00 (Straight)", 16, "spacing", 150, "#ef4444"),
            _ly("BX2", "top_bar", "Heavy Top Cantilever Hogging Longitudinal 2-Mat", "00 (Straight)", 20, "spacing", 125, "#06b6d4"),
            _ly("BX3", "deck_tr", "Heavy Top Cantilever Transverse 2-Mat U-Bars", "21 (U-Bar)", 20, "spacing", 125, "#a855f7"),
            _ly("BX4", "curtailed", "Bottom Soffit Transverse 2-Mat U-Bars", "21 (U-Bar)", 16, "spacing", 150, "#f59e0b"),
            _ly("BX5", "tie", "Twin Web Heavy T16 4L 3-Zone Closed Stirrups", "51 (135° Tie)", 16, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=160, legs=4),
            _ly("BX6", "skin", "Twin Web Deep-Girder Longitudinal Skin Bars", "00 (Straight)", 16, "count", 16, "#10b981"),
            _ly("BX7", "haunch", "Heavy 45° Internal Box Corner Haunch Bars", "00 (Straight)", 16, "spacing", 125, "#ec4899"),
        ],
    ),
    _tpl(
        "PB-03", "psc_box_1cell", "rcc_girder",
        "Heavy Seismic Zone IV/V PSC Box (10×19T15.2 PT + 6-Leg Web Stirrups)",
        "6L Seismic Box",
        "IRC:SP:114-2018 High-Torsion Seismic Box",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[16, 20, 25],
        concrete_grade="M50", cover=45,
        desc="10×19T15.2 parabolic PT tendons + 6-legged closed 135° twin-web stirrups @ 90/150 mm + T20 bottom/haunch steel for curved or Seismic Zone IV/V box girders.",
        layers=[
            _ly("PT1", "pt_tendon", "Twin-Web Seismic Parabolic PT Cables (5/Web = 10×19T15.2)", "PT (Parabolic)", 16, "count", 5, "#d946ef", strandsPerCable=19),
            _ly("BX1", "main", "Bottom Soffit Heavy Torsion Longitudinal 2-Mat", "00 (Straight)", 20, "spacing", 140, "#ef4444"),
            _ly("BX2", "top_bar", "Top Deck & Cantilever Heavy Longitudinal 2-Mat", "00 (Straight)", 16, "spacing", 140, "#06b6d4"),
            _ly("BX3", "deck_tr", "Top Cantilever Transverse Heavy U-Bars", "21 (U-Bar)", 16, "spacing", 125, "#a855f7"),
            _ly("BX4", "curtailed", "Bottom Soffit Transverse Heavy U-Bars", "21 (U-Bar)", 16, "spacing", 140, "#f59e0b"),
            _ly("BX5", "tie", "Twin Web 6-Legged 3-Zone 135° Seismic Stirrups", "51 (135° Tie)", 12, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=150, legs=6),
            _ly("BX6", "skin", "Twin Web Both-Face Heavy Skin & Torsion Bars", "00 (Straight)", 16, "count", 16, "#10b981"),
            _ly("BX7", "haunch", "Heavy T20 45° Internal Box Corner Haunches", "00 (Straight)", 20, "spacing", 125, "#ec4899"),
        ],
    ),
    _tpl(
        "PB-04", "psc_box_1cell", "rcc_girder",
        "Economical Span-by-Span PSC Box (6×19T15.2 PT + Curtailed Bottom)",
        "6×19T15.2 Economical",
        "IRC:112 Simply-Supported Precast Segmental Box",
        "alternate_curtailed",
        curtail_share=0.45, cut_min=0.16, cut_max=0.28, cut_ratio=0.22,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[12, 16, 20],
        concrete_grade="M45", cover=45,
        desc="6×19T15.2 parabolic PT tendons (3/web) + 50% curtailed bottom soffit longitudinal bars + optimized 150–200 mm slab/stirrup pitch for simply-supported box viaducts.",
        layers=[
            _ly("PT1", "pt_tendon", "Twin-Web Economical Parabolic PT Cables (3/Web = 6×19T15.2)", "PT (Parabolic)", 16, "count", 3, "#d946ef", strandsPerCable=19),
            _ly("BX1", "main", "Bottom Soffit Longitudinal 2-Mat (50% Curtailed)", "00 (Straight)", 16, "spacing", 175, "#ef4444", altDia=12),
            _ly("BX2", "top_bar", "Top Deck & Cantilever Longitudinal 2-Mat", "00 (Straight)", 12, "spacing", 175, "#06b6d4"),
            _ly("BX3", "deck_tr", "Top Cantilever Transverse 2-Mat U-Bars", "21 (U-Bar)", 16, "spacing", 150, "#a855f7"),
            _ly("BX4", "curtailed", "Bottom Soffit Transverse 2-Mat U-Bars", "21 (U-Bar)", 12, "spacing", 150, "#f59e0b"),
            _ly("BX5", "tie", "Twin Web 4-Leg Economical 3-Zone Stirrups", "51 (135° Tie)", 12, "spacing", 110, "#3b82f6", endPitchMm=110, midPitchMm=200, legs=4),
            _ly("BX6", "skin", "Twin Web Both-Face Shrinkage Skin Bars", "00 (Straight)", 12, "count", 10, "#10b981"),
            _ly("BX7", "haunch", "45° Internal Box Corner Haunch Bars", "00 (Straight)", 12, "spacing", 150, "#ec4899"),
        ],
    ),

    # =========================================================================
    # 4. cross_girder — END / INTERMEDIATE CROSS-GIRDER & DIAPHRAGM (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "CG-01", "cross_girder", "cross_girder",
        "PSC End Cross Girder Consultant Std [S08] — c1/c1a, c2, c3/c3a, c4..c4c, c5/c5a, c6, m2",
        "End Jacking [S08]",
        "IRC:112 End Cross Girder & Bearing Jacking — Consultant S08 (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[12, 16, 20, 25, 32],
        concrete_grade="M40", cover=45,
        linked_lsp_templates=["S08_RF_DETAILS_OF_END_CROSS_GIRDER.lsp"],
        lsp_sheet_ids=["S08"],
        consultant_pack_id="PSC_CONSULTANT_15SHEET_STD",
        desc="1:1 Consultant S08 End Cross Girder: top c1(4-T32)/c1a(4-T25), overhang c2(4-T25), bottom dowels c3/c3a(2×3-T20), web face dowels c4..c4c(T12@200), 2L stirrups c5/c5a(T12@125), cross-ties c6(T10@300) & jacking pad 8Ø@65 MS mesh 'm2'.",
        layers=[
            _ly("c3", "main", "Bottom Main Tensile & Jacking Dowels (c3 Outer / c3a Central, 2×3 Nos)", "21 (U-Bar)", 20, "count", 6, "#ef4444"),
            _ly("c1", "top_bar", "Top Hogging Outer & 2nd Layer Bars (c1 4-T32 + c1a 4-T25)", "21 (U-Bar)", 32, "count", 4, "#06b6d4", altDia=25),
            _ly("c5", "tie", "2L Vertical Shear & Jacking Stirrups (c5 @125 c/c + c5a End-Block)", "51 (135° Tie)", 12, "spacing", 125, "#3b82f6", endPitchMm=125, midPitchMm=125, legs=2),
            _ly("c4", "skin", "Both-Face Horizontal Dowel Bars (c4/c4a Outer + c4b/c4c Central @200 c/c)", "00 (Straight)", 12, "count", 8, "#10b981"),
            _ly("c6", "link", "Horizontal 180° Web Cross-Tie Links (c6 @300 c/c Staggered)", "31 (Crosstie)", 10, "spacing", 300, "#f59e0b"),
            _ly("m2", "jack_mesh", "Jacking Pad 2-Layer MS S250 Bursting Mesh 'm2' (8Ø @ 65 c/c, 325×325)", "51 (135° Tie)", 8, "spacing", 65, "#a855f7"),
            _ly("c2", "deck_cont", "Outer Cantilever Overhang & Top Continuity Bars (c2 4-T25)", "21 (U-Bar)", 25, "count", 4, "#ec4899"),
        ],
        default_params_override={"cgW": 400},
    ),
    _tpl(
        "CG-02", "cross_girder", "cross_girder",
        "Heavy Skew / Prestressed End Diaphragm (6L Stirrups + Heavy Torsion)",
        "6L Skew / Heavy Jack",
        "IRC:112 Heavy Bearing Replacement & Skew Torsion",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M40", cover=45,
        desc="8-T28 heavy bottom jacking U-bars + 6-T25 top U-bars + 6-legged closed 135° stirrups @ 85/125 mm for skew & heavy-span jacking.",
        layers=[
            _ly("CG1", "main", "Bottom Heavy Jacking Flexural U-Bars", "21 (U-Bar)", 28, "count", 8, "#ef4444"),
            _ly("CG2", "top_bar", "Top Heavy Skew Torsion Continuity U-Bars", "21 (U-Bar)", 25, "count", 6, "#06b6d4"),
            _ly("CG3", "tie", "6-Legged 3-Zone Closed 135° Torsion Stirrups", "51 (135° Tie)", 12, "spacing", 85, "#3b82f6", endPitchMm=85, midPitchMm=125, legs=6),
            _ly("CG4", "skin", "Both-Face Heavy Torsional Longitudinal Skin", "00 (Straight)", 16, "count", 8, "#10b981"),
            _ly("CG5", "link", "Dense Horizontal 135° Web Cross-Links", "31 (Crosstie)", 12, "spacing", 125, "#f59e0b"),
        ],
    ),
    _tpl(
        "CG-03", "cross_girder", "cross_girder",
        "PSC Intermediate Cross Girder Consultant Std [S09] — i1/i1a, i2..i2c, i3..i3c, i4/i4a, i5",
        "Intermediate [S09]",
        "IRC:112 Mid-Span Load-Distribution Diaphragm — Consultant S09",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20, 25, 32],
        concrete_grade="M40", cover=45,
        linked_lsp_templates=["S09_RF_DETAILS_OF_INTERMEDIATE_CROSS_GIRDER.lsp"],
        lsp_sheet_ids=["S09"],
        consultant_pack_id="PSC_CONSULTANT_15SHEET_STD",
        desc="1:1 Consultant S09 Intermediate Cross Girder: top i1/i1a(2×3-T25), bottom dowels i2(3-T32)+i2a/i2b/i2c(T20), side dowels i3..i3c(T16@250), 2L stirrups i4/i4a(T12@125) & cross-ties i5(T10@300).",
        layers=[
            _ly("i2", "main", "Bottom Main Outer & Central Tensile Dowels (i2 T32 + i2a/i2b/i2c T20)", "21 (U-Bar)", 32, "count", 6, "#ef4444", altDia=20),
            _ly("i1", "top_bar", "Top Outer & 2nd Layer Transverse Hogging Bars (i1 + i1a, 2×3 Nos)", "21 (U-Bar)", 25, "count", 6, "#06b6d4"),
            _ly("i4", "tie", "2L Vertical Transverse Shear & Torsion Stirrups (i4 @125 + i4a Infill)", "51 (135° Tie)", 12, "spacing", 125, "#3b82f6", endPitchMm=125, midPitchMm=125, legs=2),
            _ly("i3", "skin", "Both-Face Horizontal Side Dowel Bars (i3/i3a Outer + i3b/i3c Central @250)", "00 (Straight)", 16, "count", 8, "#10b981"),
            _ly("i5", "link", "Horizontal 180° Web Cross-Tie Links (i5 @300 c/c Staggered)", "31 (Crosstie)", 10, "spacing", 300, "#f59e0b"),
        ],
    ),
    _tpl(
        "CG-04", "cross_girder", "cross_girder",
        "Continuous Pier Diaphragm (45° Bent-Up Shear + Heavy Top Hogging)",
        "45° Cranked Diaphragm",
        "IS:2502 Shape 41 Continuous Pier Diaphragm",
        "cranked_45",
        curtail_share=0.50, cut_min=0.16, cut_max=0.26, cut_ratio=0.20, crank_deg=45,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28],
        concrete_grade="M40", cover=45,
        desc="50% alternate bottom bars crank up at 45° over main girders combined with 6-T25 top hogging U-bars for integral pier diaphragms.",
        layers=[
            _ly("CG1", "main", "Bottom Main (50% 45° Cranked Bent-Up Shear)", "41 (45° Crank)", 25, "count", 6, "#ef4444"),
            _ly("CG2", "top_bar", "Heavy Top Continuity Over-Girder U-Bars", "21 (U-Bar)", 25, "count", 6, "#06b6d4"),
            _ly("CG3", "tie", "4-Legged 3-Zone Closed 135° Shear Stirrups", "51 (135° Tie)", 12, "spacing", 95, "#3b82f6", endPitchMm=95, midPitchMm=150, legs=4),
            _ly("CG4", "skin", "Both-Face Side Crack-Control Skin Bars", "00 (Straight)", 16, "count", 6, "#10b981"),
            _ly("CG5", "link", "Horizontal 135° Diaphragm Web Cross-Links", "31 (Crosstie)", 12, "spacing", 150, "#f59e0b"),
        ],
    ),

    # =========================================================================
    # 5. solid_slab — RCC SOLID SLAB / DECK SLAB + CRASH BARRIER (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "SL-01", "solid_slab", "deck_slab",
        "PWD Alternate 45° Cranked / Bent-Up Main + Kerb + Crash Barrier",
        "45° Cranked PWD",
        "MORTH / PWD Std Slab Bridge + IS:2502 Shape 41 (Default)",
        "cranked_45",
        is_default=True, bridge_keys=["deck_slab", "rcc_girder"],
        curtail_share=0.50, cut_min=0.16, cut_max=0.26, cut_ratio=0.20, crank_deg=45,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20, 25],
        min_sp=90, max_sp=200, concrete_grade="M35", cover=45,
        desc="50% alternate bottom main bars crank upward at 45° near supports to resist top hogging + edge kerb beam + M40 crash barrier loops.",
        layers=[
            _ly("SL1", "main", "Bottom Main Longitudinal (50% 45° Cranked)", "41 (45° Crank)", 25, "spacing", 100, "#ef4444"),
            _ly("SL2", "curtailed", "Top Longitudinal Continuity & Hogging U-Mat", "21 (U-Bar)", 16, "spacing", 125, "#f59e0b"),
            _ly("SL3", "deck_tr", "Top & Bot Transverse Dist. 2-Mat (>=20% Main)", "00 (Straight)", 16, "spacing", 150, "#3b82f6"),
            _ly("SL4", "top_bar", "Free-Edge / Kerb Stiffening Beam Bars", "21 (U-Bar)", 20, "count", 6, "#06b6d4"),
            _ly("CB1", "haunch", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 125, "#10b981"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (8/Side)", "00 (Straight)", 12, "count", 8, "#0ea5e9"),
        ],
    ),
    _tpl(
        "SL-02", "solid_slab", "deck_slab",
        "Uniform Straight Double-Mat U-Bars + Distribution + Crash Barrier",
        "Uniform Double Mat",
        "IRC:112 Cl. 16.5 Standard Straight Double Mesh",
        "uniform_straight",
        bridge_keys=["deck_slab", "rcc_girder"],
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20, 25],
        min_sp=95, max_sp=200, concrete_grade="M35", cover=45,
        desc="100% full-length straight bottom & top U-bars without crank bends — fastest to fabricate and ideal for mechanized rebar bending.",
        layers=[
            _ly("SL1", "main", "Bottom Main Longitudinal Full-Length U-Bars", "21 (U-Bar)", 25, "spacing", 100, "#ef4444"),
            _ly("SL2", "curtailed", "Top Longitudinal Full-Length Continuity U-Mat", "21 (U-Bar)", 16, "spacing", 125, "#f59e0b"),
            _ly("SL3", "deck_tr", "Top & Bot Transverse Dist. 2-Mat", "00 (Straight)", 16, "spacing", 150, "#3b82f6"),
            _ly("SL4", "top_bar", "Free-Edge / Kerb Stiffening Beam Bars", "21 (U-Bar)", 20, "count", 6, "#06b6d4"),
            _ly("CB1", "haunch", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 125, "#10b981"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (8/Side)", "00 (Straight)", 12, "count", 8, "#0ea5e9"),
        ],
    ),
    _tpl(
        "SL-03", "solid_slab", "deck_slab",
        "Economical Alternate Curtailed Mid-Span (0.18L) + Top Hogging U-Mat",
        "BMD Curtailed 0.18L",
        "IRC:112 Cl. 15.2.3 BMD + Ld Shift Rule",
        "alternate_curtailed",
        bridge_keys=["deck_slab", "rcc_girder"],
        curtail_share=0.50, cut_min=0.14, cut_max=0.28, cut_ratio=0.18,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20, 25],
        min_sp=95, max_sp=220, concrete_grade="M35", cover=45,
        desc="50% full-length U-bars alternating with 50% BMD-curtailed mid-span bars (cut @ 0.18L) saving 10–14% steel without 45° bending.",
        layers=[
            _ly("SL1", "main", "Bottom Main (50% Through + 50% Curtailed 0.18L)", "21 (U-Bar)", 25, "spacing", 100, "#ef4444", altDia=20),
            _ly("SL2", "curtailed", "Top Longitudinal Hogging & Temp. U-Mat", "21 (U-Bar)", 16, "spacing", 150, "#f59e0b"),
            _ly("SL3", "deck_tr", "Top & Bot Transverse Dist. 2-Mat", "00 (Straight)", 12, "spacing", 150, "#3b82f6"),
            _ly("SL4", "top_bar", "Free-Edge / Kerb Stiffening Beam Bars", "21 (U-Bar)", 20, "count", 6, "#06b6d4"),
            _ly("CB1", "haunch", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 140, "#10b981"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (8/Side)", "00 (Straight)", 12, "count", 8, "#0ea5e9"),
        ],
    ),
    _tpl(
        "SL-04", "solid_slab", "deck_slab",
        "Heavy Skew / Continuous Slab (Heavy Edge Band + Full Top Hogging)",
        "Skew / Continuous",
        "IRC:112 Skew (>20°) & Continuous Slab Deck",
        "continuous_hogging",
        bridge_keys=["deck_slab", "rcc_girder"],
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[16, 20, 25, 28],
        min_sp=85, max_sp=180, concrete_grade="M40", cover=45,
        desc="Heavy T20 @ 100 mm full top hogging mat + 8-T25 free-edge stiffening kerb bars + denser transverse steel for skewed or continuous decks.",
        layers=[
            _ly("SL1", "main", "Bottom Main Heavy Skew Flexural U-Bars", "21 (U-Bar)", 25, "spacing", 90, "#ef4444"),
            _ly("SL2", "curtailed", "Heavy Top Continuity & Obtuse-Corner Hogging", "21 (U-Bar)", 20, "spacing", 100, "#f59e0b"),
            _ly("SL3", "deck_tr", "Heavy Skew Transverse Torsion Dist. 2-Mat", "00 (Straight)", 16, "spacing", 125, "#3b82f6"),
            _ly("SL4", "top_bar", "Heavy Skew Edge / Kerb Stiffening Band (8 Nos)", "21 (U-Bar)", 25, "count", 8, "#06b6d4"),
            _ly("CB1", "haunch", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 125, "#10b981"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (8/Side)", "00 (Straight)", 12, "count", 8, "#0ea5e9"),
        ],
    ),
    _tpl(
        "SL-05", "solid_slab", "deck_slab",
        "Post-Tensioned PSC Solid / Voided Slab (Parabolic 7T15.2 PT + RCC Mats)",
        "PSC Post-Tensioned",
        "IRC:112 Cl. 13.5 Post-Tensioned PSC Slab (12–22m)",
        "uniform_straight",
        bridge_keys=["deck_slab", "rcc_girder"],
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20],
        min_sp=100, max_sp=500, concrete_grade="M45", cover=45,
        desc="Authentic Post-Tensioned PSC Slab: draped parabolic 7T15.2 LRPC tendons @ 450 c/c + untensioned T12 top/bot nominal mats + T16 transverse 2-mat + end-zone anchorage bursting ties + M40 crash barrier.",
        layers=[
            _ly("PT1", "pt_tendon", "Prestressed Parabolic Longitudinal PT Tendons (7T15.2)", "PT (Parabolic)", 16, "spacing", 450, "#d946ef", strandsPerCable=7),
            _ly("SL1", "main", "Bottom Untensioned Nominal Longitudinal Mat", "00 (Straight)", 12, "spacing", 150, "#ef4444"),
            _ly("SL2", "curtailed", "Top Untensioned Shrinkage & Hogging Mat", "00 (Straight)", 12, "spacing", 150, "#f59e0b"),
            _ly("SL3", "deck_tr", "Top & Bot Transverse Distribution 2-Mat (IRC:112)", "00 (Straight)", 16, "spacing", 150, "#3b82f6"),
            _ly("SL4", "top_bar", "Free-Edge / Kerb Stiffening Longitudinal Bars", "21 (U-Bar)", 16, "count", 6, "#06b6d4"),
            _ly("PB1", "end_burst", "End-Zone PT Anchorage Bursting Ties (135°)", "51 (135° Tie)", 12, "spacing", 125, "#8b5cf6"),
            _ly("CB1", "haunch", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 125, "#10b981"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (8/Side)", "00 (Straight)", 12, "count", 8, "#0ea5e9"),
        ],
    ),
    _tpl(
        "SL-06", "solid_slab", "deck_slab",
        "PSC Composite Deck Slab Consultant Std [S07] — d1..d8 + M40 Crash Barrier",
        "PSC Deck Slab [S07]",
        "IRC:112 Cast-in-Situ Composite Deck Slab — Consultant S07 (Default for PSC I-Girder)",
        "uniform_straight",
        bridge_keys=["deck_slab", "psci_deck"],
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[10, 12, 16, 20],
        min_sp=90, max_sp=200, concrete_grade="M40", cover=45,
        linked_lsp_templates=["S07_RF_DETAILS_OF_DECK_SLAB.lsp"],
        lsp_sheet_ids=["S07"],
        consultant_pack_id="PSC_CONSULTANT_15SHEET_STD",
        default_params_override={"slW": 8400, "slD": 230, "slL": 45000},
        desc="1:1 Consultant S07 Cast-in-Situ Deck Slab: transverse main d1(top)/d3(bot) T12@100, longitudinal dist d2/d2a/d2b(top) & d4/d4a(bot) T10@150, cantilever edge d5/d5a(4-T16) & end trimming d6/d6a(8/10-T16), end/edge U-bars d7/d7a/d8(T12) + M40 crash barrier.",
        layers=[
            _ly("d4", "main", "Bottom Longitudinal Distribution Mat (d4 @150 + d4a Cranked End Haunch)", "21 (U-Bar)", 10, "spacing", 150, "#ef4444"),
            _ly("d2", "curtailed", "Top Longitudinal Distribution Mat (d2 @150 + d2a End / d2b Mid Extra)", "21 (U-Bar)", 10, "spacing", 150, "#f59e0b"),
            _ly("d1", "deck_tr_top", "Top Transverse Main U-Bars (d1 T12 @100 c/c)", "21 (U-Bar)", 12, "spacing", 100, "#3b82f6"),
            _ly("d3", "deck_tr_bot", "Bottom Transverse Main U-Bars (d3 T12 @100 c/c)", "21 (U-Bar)", 12, "spacing", 100, "#6366f1"),
            _ly("d5", "top_bar", "Cantilever Edge Longitudinal Bars (d5 Top 4-T16 + d5a Bot 4-T16)", "21 (U-Bar)", 16, "count", 8, "#06b6d4"),
            _ly("d6", "top_bar", "Expansion-Joint End Trimming Bars (d6 8-T16 + d6a 10-T16)", "21 (U-Bar)", 16, "count", 8, "#8b5cf6"),
            _ly("d7", "end_edge", "Expansion-Joint End Edge U-Hairpins (d7/d7a T12 @150 c/c)", "21 (U-Bar)", 12, "spacing", 150, "#ec4899"),
            _ly("d8", "end_edge", "Cantilever Outer Edge Horizontal U-Hairpins (d8 T12 @200 c/c)", "21 (U-Bar)", 12, "spacing", 200, "#14b8a6"),
            _ly("CB1", "haunch", "M40 New Jersey Crash Barrier Profiled Loops (IRC:5)", "21 (U-Bar)", 16, "spacing", 125, "#10b981"),
            _ly("CB2", "cb_long", "M40 Crash Barrier Longitudinal Bars (8/Side)", "00 (Straight)", 12, "count", 8, "#0ea5e9"),
        ],
    ),

    # =========================================================================
    # 6. box_2cell — MULTI-CELL RCC BOX CULVERT (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "BX-01", "box_2cell", "box_culvert",
        "SP:34 Standard Monolithic Rigid Frame + 45° Haunches + 4-Zone Shear Links",
        "SP:34 Rigid Frame",
        "SP:34 Fig. 12.6 & IRC:112 Box Culvert (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20, 25],
        min_sp=100, max_sp=200, concrete_grade="M35", cover=75,
        desc="Complete SP:34 Box Culvert: outer U-mats, inner mats, symmetric T-hooked walls, 8 corner 45° haunches, 4-zone shear links, and wall horizontal distribution.",
        layers=[
            _ly("C1", "main", "Top & Bot Slab Outer-Face Main U-Mats", "21 (U-Bar)", 20, "spacing", 125, "#ef4444"),
            _ly("C2", "curtailed", "Top Soffit & Bot Raft Inner-Face Tension Mats", "00 (Straight)", 20, "spacing", 125, "#f59e0b"),
            _ly("C3", "tie", "Wall Verticals (Both Faces, SP:34 Inward Hook)", "21 (U-Bar)", 20, "spacing", 140, "#3b82f6"),
            _ly("C4", "haunch", "45° Diagonal Corner Haunch Bars (8 Corners)", "00 (Straight)", 16, "spacing", 125, "#10b981"),
            _ly("C5", "skin", "Barrel Longitudinal Distribution (4 Slab Mats)", "00 (Straight)", 16, "spacing", 150, "#a855f7"),
            _ly("C6", "link", "Support Shear-Zone Vertical Cross-Links (MNB)", "31 (Crosstie)", 12, "spacing", 150, "#06b6d4"),
            _ly("C7", "wall_dist", "Wall Both-Face Horizontal Distribution Bars", "00 (Straight)", 12, "spacing", 150, "#ec4899"),
        ],
    ),
    _tpl(
        "BX-02", "box_2cell", "box_culvert",
        "SP:34 Economical Curtailed Mid-Cell Tension & Corner Haunches",
        "Curtailed Mid-Cell",
        "SP:34 / IRC:112 Curtailed Box Frame",
        "alternate_curtailed",
        curtail_share=0.50, cut_min=0.14, cut_max=0.26, cut_ratio=0.20,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20],
        min_sp=100, max_sp=220, concrete_grade="M35", cover=75,
        desc="50% alternate curtailment on inner slab sagging mats (between wall contra-flexure points) with optimized outer & distribution pitches.",
        layers=[
            _ly("C1", "main", "Top & Bot Slab Outer-Face Main U-Mats", "21 (U-Bar)", 20, "spacing", 140, "#ef4444"),
            _ly("C2", "curtailed", "Top Soffit & Bot Raft Inner Mats (50% Curtailed)", "00 (Straight)", 20, "spacing", 125, "#f59e0b"),
            _ly("C3", "tie", "Wall Verticals (SP:34 Symmetric Inward Hook)", "21 (U-Bar)", 16, "spacing", 140, "#3b82f6"),
            _ly("C4", "haunch", "45° Diagonal Corner Haunch Bars (8 Corners)", "00 (Straight)", 16, "spacing", 140, "#10b981"),
            _ly("C5", "skin", "Barrel Longitudinal Distribution (4 Mats)", "00 (Straight)", 12, "spacing", 150, "#a855f7"),
            _ly("C6", "link", "Support Shear-Zone Vertical Cross-Links", "31 (Crosstie)", 12, "spacing", 175, "#06b6d4"),
        ],
    ),
    _tpl(
        "BX-03", "box_2cell", "box_culvert",
        "High-Fill / Heavy Highway MNB (>6m Overburden + Dense Shear Links)",
        "Heavy High-Fill MNB",
        "IRC:6 Class 70R + >6m Earth Cushion Box MNB",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[16, 20, 25],
        min_sp=90, max_sp=160, concrete_grade="M40", cover=75,
        desc="Heavy T25 slab & wall cages + T20 45° haunches + dense T16 @ 110 mm 4-zone support shear links for deep embankments or NHAI MNBs.",
        layers=[
            _ly("C1", "main", "Heavy Top & Bot Slab Outer-Face U-Mats", "21 (U-Bar)", 25, "spacing", 110, "#ef4444"),
            _ly("C2", "curtailed", "Heavy Top Soffit & Bot Raft Inner Tension Mats", "00 (Straight)", 25, "spacing", 120, "#f59e0b"),
            _ly("C3", "tie", "Heavy Earth-Pressure Wall Verticals (Inward Hook)", "21 (U-Bar)", 25, "spacing", 125, "#3b82f6"),
            _ly("C4", "haunch", "Heavy T20 45° Diagonal Corner Haunch Bars", "00 (Straight)", 20, "spacing", 110, "#10b981"),
            _ly("C5", "skin", "Heavy Barrel Longitudinal Distribution (4 Mats)", "00 (Straight)", 16, "spacing", 125, "#a855f7"),
            _ly("C6", "link", "Dense T16 4-Zone Support Shear Cross-Links", "31 (Crosstie)", 16, "spacing", 110, "#06b6d4"),
        ],
    ),
    _tpl(
        "BX-04", "box_2cell", "box_culvert",
        "PWD 45° Cranked / Bent-Up Top & Bottom Slab Bars + Haunches",
        "45° Cranked Slabs",
        "IS:2502 Shape 41 / PWD Multi-Cell Box Culvert",
        "cranked_45",
        curtail_share=0.50, cut_min=0.16, cut_max=0.26, cut_ratio=0.20, crank_deg=45,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[12, 16, 20, 25],
        min_sp=100, max_sp=200, concrete_grade="M35", cover=75,
        desc="50% alternate top & bottom inner slab bars crank at 45° into outer corner hogging zones near all 3 walls, boosting corner ductility.",
        layers=[
            _ly("C1", "main", "Top & Bot Slab Outer-Face Main U-Mats", "21 (U-Bar)", 20, "spacing", 130, "#ef4444"),
            _ly("C2", "curtailed", "Top & Bot Inner Mats (50% 45° Cranked to Corners)", "41 (45° Crank)", 20, "spacing", 125, "#f59e0b"),
            _ly("C3", "tie", "Wall Verticals (SP:34 Symmetric Inward Hook)", "21 (U-Bar)", 20, "spacing", 140, "#3b82f6"),
            _ly("C4", "haunch", "45° Diagonal Corner Haunch Bars (8 Corners)", "00 (Straight)", 16, "spacing", 125, "#10b981"),
            _ly("C5", "skin", "Barrel Longitudinal Distribution (4 Slab Mats)", "00 (Straight)", 16, "spacing", 150, "#a855f7"),
            _ly("C6", "link", "Support Shear-Zone Vertical Cross-Links", "31 (Crosstie)", 12, "spacing", 150, "#06b6d4"),
        ],
    ),

    # =========================================================================
    # 7. pier_cap — HAMMERHEAD / PORTAL PIER CAP (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "PC-01", "pier_cap", "pier_cap",
        "Hammerhead Cantilever 2-Layer Hogging + Tapered Soffit + 4L Zoned",
        "Hammerhead 2-Layer",
        "IRC:112 Cantilever Deep Beam + Bearing Mesh (Default)",
        "alternate_curtailed",
        is_default=True, curtail_share=0.40, cut_min=0.16, cut_max=0.28, cut_ratio=0.22,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=50,
        desc="Complete IRC:112 Pier Cap: 16-T32 L1 + 10-T25 L2 hogging + 12-T25 tapered soffit + 4L zoned stirrups + bursting mesh + 250 mm bearing pedestal cages.",
        layers=[
            _ly("PC1", "main", "Top Cantilever Hogging Layer-1 Main U-Bars", "21 (U-Bar)", 32, "count", 16, "#ef4444"),
            _ly("PC2", "top_bar", "Top Cantilever Hogging Layer-2 Over-Pier Bars", "00 (Straight)", 25, "count", 10, "#06b6d4"),
            _ly("PC3", "curtailed", "Bottom Tapered Soffit Main Flexural U-Bars", "21 (U-Bar)", 25, "count", 12, "#f59e0b"),
            _ly("PC4", "tie", "4-Legged 3-Zone Closed 135° Shear Stirrups", "51 (135° Tie)", 16, "spacing", 110, "#3b82f6", endPitchMm=110, midPitchMm=160, legs=4),
            _ly("PC5", "skin", "Both-Face Deep-Beam Side Crack-Control Bars", "00 (Straight)", 16, "count", 8, "#10b981"),
            _ly("PC6", "haunch", "Top Bearing Dispersion / Pedestal Bursting Mesh", "51 (135° Tie)", 10, "spacing", 100, "#a855f7"),
            _ly("PC7", "ped_cage", "250 mm Bearing Pedestal Closed Bursting Cages", "51 (135° Tie)", 12, "spacing", 100, "#ec4899"),
        ],
    ),
    _tpl(
        "PC-02", "pier_cap", "pier_cap",
        "Economical Curtailed Cantilever Top Tier-2 (0.28L Cut-Off) + 4L Zoned",
        "Economical Curtailed",
        "IRC:112 Cl. 15.2.3 Cantilever BMD Curtailment",
        "alternate_curtailed",
        curtail_share=0.50, cut_min=0.22, cut_max=0.34, cut_ratio=0.28,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28],
        concrete_grade="M35", cover=50,
        desc="Optimized 14-T28 Layer-1 + curtailed over-pier Layer-2 (0.28L cut-off) + 10-T20 soffit U-bars + T12 4L stirrups + bearing pedestal cages for moderate-span caps.",
        layers=[
            _ly("PC1", "main", "Top Cantilever Hogging Layer-1 U-Bars", "21 (U-Bar)", 28, "count", 14, "#ef4444"),
            _ly("PC2", "top_bar", "Top Layer-2 Over-Pier Curtailed (0.28L Cut-Off)", "00 (Straight)", 25, "count", 10, "#06b6d4"),
            _ly("PC3", "curtailed", "Bottom Tapered Soffit Economical U-Bars", "21 (U-Bar)", 20, "count", 10, "#f59e0b"),
            _ly("PC4", "tie", "4-Legged 3-Zone Closed 135° Stirrups", "51 (135° Tie)", 12, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=175, legs=4),
            _ly("PC5", "skin", "Both-Face Deep-Beam Side Crack-Control Bars", "00 (Straight)", 16, "count", 8, "#10b981"),
            _ly("PC6", "haunch", "Top Bearing Dispersion Bursting Mesh", "51 (135° Tie)", 10, "spacing", 100, "#a855f7"),
            _ly("PC7", "ped_cage", "250 mm Bearing Pedestal Closed Bursting Cages", "51 (135° Tie)", 12, "spacing", 100, "#ec4899"),
        ],
    ),
    _tpl(
        "PC-03", "pier_cap", "pier_cap",
        "Heavy Seismic Zone IV/V Hammerhead Cap (6-Leg Stirrups + Heavy Mesh)",
        "6L Seismic Cap",
        "IRC:SP:114-2018 Capacity-Protected Pier Cap",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[25, 28, 32, 36],
        concrete_grade="M40", cover=50,
        desc="Full-length 18-T32 + 12-T28 double hogging U-bars + 6-legged closed T16 @ 90/140 mm seismic stirrups + dense T12 bearing bursting mesh + bearing pedestal cages.",
        layers=[
            _ly("PC1", "main", "Top Heavy Seismic Hogging Layer-1 U-Bars", "21 (U-Bar)", 32, "count", 18, "#ef4444"),
            _ly("PC2", "top_bar", "Top Heavy Full-Length Layer-2 Hogging U-Bars", "21 (U-Bar)", 28, "count", 12, "#06b6d4"),
            _ly("PC3", "curtailed", "Bottom Heavy Seismic Reversal Soffit U-Bars", "21 (U-Bar)", 25, "count", 14, "#f59e0b"),
            _ly("PC4", "tie", "6-Legged 3-Zone Closed 135° Seismic Stirrups", "51 (135° Tie)", 16, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=140, legs=6),
            _ly("PC5", "skin", "Both-Face Heavy Deep-Beam Torsion Skin Bars", "00 (Straight)", 20, "count", 10, "#10b981"),
            _ly("PC6", "haunch", "Dense T12 Top Bearing Bursting Loop Mesh", "51 (135° Tie)", 12, "spacing", 80, "#a855f7"),
            _ly("PC7", "ped_cage", "250 mm Bearing Pedestal Closed Bursting Cages", "51 (135° Tie)", 12, "spacing", 100, "#ec4899"),
        ],
    ),
    _tpl(
        "PC-04", "pier_cap", "pier_cap",
        "Multi-Column Portal Frame Cap Beam (Continuous Top + Heavy Bottom)",
        "Portal Frame Cap",
        "IRC:112 Multi-Column Bent Frame Crosshead",
        "continuous_hogging",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M40", cover=50,
        desc="Balanced portal-frame detailing with full-length top hogging over columns, heavy 16-T28 bottom sagging steel between columns, and bearing pedestal cages.",
        layers=[
            _ly("PC1", "main", "Top Continuous Portal Hogging Layer-1 U-Bars", "21 (U-Bar)", 28, "count", 14, "#ef4444"),
            _ly("PC2", "top_bar", "Top Full-Length Portal Continuity Layer-2", "21 (U-Bar)", 25, "count", 10, "#06b6d4"),
            _ly("PC3", "curtailed", "Heavy Mid-Bay Sagging Bottom Soffit U-Bars", "21 (U-Bar)", 28, "count", 16, "#f59e0b"),
            _ly("PC4", "tie", "4-Legged 3-Zone Portal Shear Stirrups", "51 (135° Tie)", 16, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=150, legs=4),
            _ly("PC5", "skin", "Both-Face Deep-Beam Side Skin Bars", "00 (Straight)", 16, "count", 8, "#10b981"),
            _ly("PC6", "haunch", "Top Bearing Dispersion Bursting Mesh", "51 (135° Tie)", 10, "spacing", 100, "#a855f7"),
            _ly("PC7", "ped_cage", "250 mm Bearing Pedestal Closed Bursting Cages", "51 (135° Tie)", 12, "spacing", 100, "#ec4899"),
        ],
    ),
    _tpl(
        "PC-05", "pier_cap", "pier_cap",
        "Stepped-Seat Transition Pier Cap (Dual Span Depth · IRC:112 / IRC:78)",
        "Stepped Transition Cap",
        "IRC:112-2020 Cl. 10.6 Strut-and-Tie & IRC:78 Transition Pier Cap",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[16, 20, 25, 28, 32],
        concrete_grade="M35", cover=50,
        desc="Dual-depth stepped-seat transition pier cap (shallow + deep span seat): 2-layer T25 high-bench hogging, Ld-anchored T25 low-bench hogging into raised bench, separate closed 135° stirrup cages on high & low benches, IRC:112 step-riser suspension hangers (PC8) + step-face U-hairpins (PC9), stepped side skin, dual-bench top bearing dispersion mesh (PC6), and twin-row bearing pedestal cages (PC7).",
        default_params_override={
            "capL": 9200,
            "capW": 2600,
            "capD": 1500,
            "capStepH": 600,
            "stepSide": "right",
            "pedHL": 300,
            "pedHR": 300,
            "pierTwinOff": 650,
        },
        layers=[
            _ly("PC1A", "main_high", "High-Bench Top Hogging Bars (2 Layers, Raised Seat)", "21 (U-Bar)", 25, "count", 16, "#ef4444"),
            _ly("PC1B", "main_low", "Low-Bench Top Hogging Bars (Ld Anchored Into Raised Bench)", "21 (U-Bar)", 25, "count", 12, "#06b6d4"),
            _ly("PC3", "curtailed", "Bottom Tapered Soffit Main Flexural U-Bars", "21 (U-Bar)", 25, "count", 14, "#f59e0b"),
            _ly("PC4A", "tie_high", "High-Bench Closed 135° YZ Shear Stirrups (Full Depth)", "51 (135° Tie)", 16, "spacing", 110, "#3b82f6", endPitchMm=110, midPitchMm=150, legs=4),
            _ly("PC4B", "tie_low", "Low-Bench Closed 135° YZ Stirrups (Overlapping Past Riser)", "51 (135° Tie)", 16, "spacing", 110, "#60a5fa", endPitchMm=110, midPitchMm=150, legs=4),
            _ly("PC8", "step_hanger", "Step-Riser Vertical Suspension / Hanger Closed Stirrups (IRC:112)", "51 (135° Tie)", 16, "spacing", 125, "#f43f5e", endPitchMm=125, midPitchMm=125, legs=2),
            _ly("PC9", "step_u_bar", "Step-Face Horizontal Hairpin / U-Bars Anchoring Raised Shelf", "21 (U-Bar)", 16, "spacing", 150, "#a855f7"),
            _ly("PC5", "skin", "Both-Face Stepped Deep-Beam Side Crack-Control Skin Bars", "00 (Straight)", 16, "count", 10, "#10b981"),
            _ly("PC6", "haunch", "Dual-Bench Top Bearing Dispersion / Stepped Seat Bursting Mesh", "51 (135° Tie)", 10, "spacing", 100, "#c084fc"),
            _ly("PC7", "ped_cage", "Twin-Row Stepped Bearing Pedestal Closed Bursting Cages", "51 (135° Tie)", 12, "spacing", 100, "#ec4899"),
        ],
    ),

    # =========================================================================
    # 8. pier_rect — RECTANGULAR / WALL RCC PIER (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "PR-01", "pier_rect", "pier_stem",
        "IRC:SP:114 Ductile Wall/Rect Pier (Perimeter + 3-Zone Outer + Diamond + Links)",
        "Ductile 3-Zone + Diamond",
        "IRC:SP:114-2018 & IRC:112 Ductile Wall Pier (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=50,
        desc="Complete IRC:SP:114 Ductile Wall Pier: 28-T25 perimeter verticals, 3-zone hinge outer ties, segmented inner diamond ties, repeated core cross-links, base plastic-hinge confinement hoops, and top pier-to-cap anti-bursting grid.",
        layers=[
            _ly("M1", "main", "Perimeter Main Verticals (0.98% rho, Inward L)", "11 (L-Hook)", 25, "count", 28, "#ef4444"),
            _ly("T1", "tie", "Plastic-Hinge 3-Zone Outer Closed 135° Ties", "51 (135° Tie)", 12, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=150),
            _ly("T2", "diamond_tie", "Inner Overlapping 135° Seismic Diamond Ties", "51 (135° Tie)", 12, "spacing", 90, "#f59e0b", endPitchMm=90, midPitchMm=150),
            _ly("T3", "link", "Orthogonal 135° Seismic Core Cross-Links", "31 (Crosstie)", 12, "spacing", 90, "#10b981", endPitchMm=90, midPitchMm=150),
            _ly("M2", "cap_grid", "Top Pier-to-Cap Interface Anti-Bursting Grid", "51 (135° Tie)", 12, "spacing", 100, "#a855f7"),
            _ly("T4", "hinge_hoop", "Base Plastic-Hinge Extra Confinement Hoops (IRC:SP:114)", "51 (135° Tie)", 12, "spacing", 90, "#ec4899"),
        ],
    ),
    _tpl(
        "PR-02", "pier_rect", "pier_stem",
        "Economical Staggered Mid-Height Cut-Off (100% Base Hinge + 50% Upper Shaft)",
        "50% Height Cut-Off",
        "IRC:112 Cl. 16.2 Tall Pier Cantilever BMD Cut-Off",
        "staggered_height_cutoff",
        curtail_share=0.50, cut_min=0.25, cut_max=0.42, cut_ratio=0.35,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=50,
        desc="100% full vertical steel in the critical base moment zone, curtailing 50% alternate bars at 0.65H (+Ld) for tall pier economy.",
        layers=[
            _ly("M1", "main", "Perimeter Verticals (50% Full + 50% Cut-Off 0.65H)", "11 (L-Hook)", 25, "count", 28, "#ef4444"),
            _ly("T1", "tie", "Plastic-Hinge 3-Zone Outer Closed 135° Ties", "51 (135° Tie)", 12, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=160),
            _ly("T2", "diamond_tie", "Inner 135° Seismic Diamond Ties (3-Zone)", "51 (135° Tie)", 12, "spacing", 100, "#f59e0b", endPitchMm=100, midPitchMm=175),
            _ly("T3", "link", "Orthogonal 135° Core Cross-Links (3-Zone)", "31 (Crosstie)", 12, "spacing", 100, "#10b981", endPitchMm=100, midPitchMm=175),
        ],
    ),
    _tpl(
        "PR-03", "pier_rect", "pier_stem",
        "Heavy Seismic Zone IV/V Confined Wall Pier (75mm Hinge Ties + Heavy T28)",
        "75mm Seismic Zone V",
        "IRC:SP:114-2018 Zone IV/V Special Confinement",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[25, 28, 32],
        concrete_grade="M40", cover=50,
        desc="32-T28 heavy perimeter cage confined by tight T16 @ 75/125 mm outer ties + T12 @ 75 mm segmented hinge diamond ties, repeated cross-links, base plastic-hinge hoops, and top pier-to-cap anti-bursting grid.",
        layers=[
            _ly("M1", "main", "Heavy Seismic Perimeter Verticals (Inward L)", "11 (L-Hook)", 28, "count", 32, "#ef4444"),
            _ly("T1", "tie", "Tight 75mm Hinge Zone T16 Outer Closed Ties", "51 (135° Tie)", 16, "spacing", 75, "#3b82f6", endPitchMm=75, midPitchMm=125),
            _ly("T2", "diamond_tie", "Tight 75mm Inner Seismic Diamond Ties", "51 (135° Tie)", 12, "spacing", 75, "#f59e0b", endPitchMm=75, midPitchMm=125),
            _ly("T3", "link", "Tight 75mm Orthogonal Seismic Cross-Links", "31 (Crosstie)", 12, "spacing", 75, "#10b981", endPitchMm=75, midPitchMm=125),
            _ly("M2", "cap_grid", "Top Pier-to-Cap Interface Anti-Bursting Grid", "51 (135° Tie)", 12, "spacing", 85, "#a855f7"),
            _ly("T4", "hinge_hoop", "Base Plastic-Hinge Extra Confinement Hoops (IRC:SP:114)", "51 (135° Tie)", 12, "spacing", 75, "#ec4899"),
        ],
    ),
    _tpl(
        "PR-04", "pier_rect", "pier_stem",
        "Standard Low-Seismic / Short Wall Pier (Uniform Closed Ties + Links, No Diamond)",
        "Simple Ties + Links",
        "IRC:112 Zone II/III Non-Ductile Wall Pier",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[20, 25, 28],
        concrete_grade="M35", cover=50,
        desc="Streamlined 3-group wall-pier cage using uniform 135° outer ties + orthogonal cross-links @ 150 mm (no inner diamond congestion).",
        layers=[
            _ly("M1", "main", "Perimeter Main Verticals (Inward 90° L-Hook)", "11 (L-Hook)", 25, "count", 24, "#ef4444"),
            _ly("T1", "tie", "Uniform Closed 135° Outer Perimeter Ties", "51 (135° Tie)", 12, "spacing", 150, "#3b82f6", endPitchMm=150, midPitchMm=150),
            _ly("T3", "link", "Uniform Orthogonal 135° Core Cross-Links", "31 (Crosstie)", 12, "spacing", 150, "#10b981", endPitchMm=150, midPitchMm=150),
        ],
    ),

    # =========================================================================
    # 9. pier_circ — CIRCULAR RCC PIER COLUMN (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "CR-01", "pier_circ", "pier_stem",
        "IRC:SP:114 Ductile Circular Pier (Outer+Inner Rings + 3-Zone Spiral + Diamond)",
        "Double-Ring + Spiral",
        "IRC:SP:114-2018 Ductile Circular Column (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=50,
        desc="Complete IRC:SP:114 Circular Pier: 24-T28 outer + 12-T16 inner ring + 3-zone helical spiral + core diamond ties + extra plastic-hinge confinement hoops.",
        layers=[
            _ly("M1", "main", "Outer Radial Main Verticals (0.96% rho, L-Hook)", "11 (L-Hook)", 28, "count", 24, "#ef4444"),
            _ly("M2", "inner_ring", "Inner Core Secondary / Stiffener Vertical Ring", "00 (Straight)", 16, "count", 12, "#f59e0b"),
            _ly("T1", "tie", "Plastic-Hinge 3-Zone Confining Helical Spiral", "77 (Helical)", 12, "spacing", 85, "#3b82f6", endPitchMm=85, midPitchMm=150),
            _ly("T2", "diamond_tie", "Internal Core 135° Seismic Diamond Ties", "51 (135° Tie)", 12, "spacing", 100, "#10b981", endPitchMm=100, midPitchMm=175),
            _ly("T3", "hinge_hoop", "Plastic-Hinge Extra Master Confinement Hoops", "51 (135° Tie)", 12, "spacing", 100, "#a855f7"),
        ],
    ),
    _tpl(
        "CR-02", "pier_circ", "pier_stem",
        "Economical Staggered Mid-Height Cut-Off (100% Base Hinge + 50% Upper Shaft)",
        "50% Height Cut-Off",
        "IRC:112 Cl. 16.2 Tall Circular Pier Economy",
        "staggered_height_cutoff",
        curtail_share=0.50, cut_min=0.25, cut_max=0.42, cut_ratio=0.35,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=50,
        desc="Full 24-T28 outer ring in the base plastic hinge, cutting off 50% alternate bars above 0.65H (+Ld) with 3-zone spiral confinement.",
        layers=[
            _ly("M1", "main", "Outer Radial Verticals (50% Full + 50% Cut 0.65H)", "11 (L-Hook)", 28, "count", 24, "#ef4444"),
            _ly("M2", "inner_ring", "Inner Core Stiffener Vertical Ring", "00 (Straight)", 16, "count", 10, "#f59e0b"),
            _ly("T1", "tie", "Plastic-Hinge 3-Zone Confining Helical Spiral", "77 (Helical)", 12, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=165),
            _ly("T2", "diamond_tie", "Internal Core 135° Diamond Ties (3-Zone)", "51 (135° Tie)", 12, "spacing", 110, "#10b981", endPitchMm=110, midPitchMm=200),
        ],
    ),
    _tpl(
        "CR-03", "pier_circ", "pier_stem",
        "Heavy Seismic Zone IV/V Circular Column (75mm Hinge Spiral + Heavy Rings)",
        "75mm Seismic Spiral",
        "IRC:SP:114-2018 High-Ductility Circular Column",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[25, 28, 32, 36],
        concrete_grade="M40", cover=50,
        desc="28-T32 heavy outer ring + 16-T20 inner ring + tight T16 @ 75/125 mm helical spiral + dense diamond core ties + plastic-hinge confinement hoops for Seismic Zone IV/V.",
        layers=[
            _ly("M1", "main", "Heavy Seismic Outer Radial Verticals (L-Hook)", "11 (L-Hook)", 32, "count", 28, "#ef4444"),
            _ly("M2", "inner_ring", "Heavy Seismic Inner Core Vertical Ring", "00 (Straight)", 20, "count", 16, "#f59e0b"),
            _ly("T1", "tie", "Tight 75mm Hinge T16 Confining Helical Spiral", "77 (Helical)", 16, "spacing", 75, "#3b82f6", endPitchMm=75, midPitchMm=125),
            _ly("T2", "diamond_tie", "Dense Internal Core 135° Diamond Ties", "51 (135° Tie)", 12, "spacing", 85, "#10b981", endPitchMm=85, midPitchMm=150),
            _ly("T3", "hinge_hoop", "Plastic-Hinge Extra Master Confinement Hoops", "51 (135° Tie)", 12, "spacing", 85, "#a855f7"),
        ],
    ),
    _tpl(
        "CR-04", "pier_circ", "pier_stem",
        "Standard Single-Ring Circular Column (Single Ring + Uniform Circular Hoops)",
        "Single-Ring Hoops",
        "IRC:112 Standard Discrete Circular Hoops",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="uniform", allowed_dias=[20, 25, 28, 32],
        concrete_grade="M35", cover=50,
        desc="Clean 2-group cage (single 24-T28 outer ring + discrete uniform 135° lapped circular hoops @ 125 mm) for fast site construction.",
        layers=[
            _ly("M1", "main", "Single Outer Ring Main Verticals (Inward L)", "11 (L-Hook)", 28, "count", 24, "#ef4444"),
            _ly("T1", "tie", "Discrete Uniform Closed Circular Hoops (135° Lap)", "51 (135° Tie)", 12, "spacing", 125, "#3b82f6", endPitchMm=125, midPitchMm=125),
        ],
    ),

    # =========================================================================
    # 10. pile_cap — RCC PILE CAP & BORED PILES (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "PL-01", "pile_cap", "foundation",
        "IRC:78 Strut-and-Tie Heavy 2-Way U-Mats + Uplift Top + 3-Zone Bored Piles",
        "Strut-and-Tie Full",
        "IRC:78-2014 & IRC:112 Pile Cap + Piles (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        min_sp=100, max_sp=200, concrete_grade="M35", cover=75,
        desc="Complete IRC:78 Pile Cap + Piles: 2-way bottom/top U-mats, side bursting binders, vertical shear/mat chairs, and bored piles with 3-zone helical spirals.",
        layers=[
            _ly("F1", "main", "Bottom X-Dir Heavy Main U-Mat (Strut-Tie)", "21 (U-Bar)", 28, "spacing", 125, "#ef4444"),
            _ly("F2", "deck_tr", "Bottom Y-Dir Heavy Main U-Mat (Strut-Tie)", "21 (U-Bar)", 28, "spacing", 125, "#f59e0b"),
            _ly("F3", "curtailed", "Top X-Dir Uplift & Shrinkage U-Mat", "21 (U-Bar)", 20, "spacing", 125, "#a855f7"),
            _ly("F4", "top_bar", "Top Y-Dir Uplift & Shrinkage U-Mat", "21 (U-Bar)", 20, "spacing", 125, "#ec4899"),
            _ly("F5", "link", "Side-Face Perimeter Bursting & Shrinkage Binders", "51 (135° Tie)", 16, "spacing", 150, "#06b6d4"),
            _ly("F6", "chair_link", "Vertical Mat-Support & Punching Shear Chairs", "31 (Crosstie)", 12, "spacing", 300, "#84cc16"),
            _ly("PP1", "skin", "Bored Pile Main Longitudinal Bars (Full Depth + Cap Hook)", "11 (L-Hook)", 25, "count", 20, "#10b981"),
            _ly("PP2", "tie", "Bored Pile 3-Zone Confining Helical Spiral", "77 (Helical)", 12, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=175),
        ],
    ),
    _tpl(
        "PL-02", "pile_cap", "foundation",
        "Economical Pile-Line Banded Strips + 50% Lower Pile Cage Cut-Off",
        "Pile-Line Banded",
        "IRC:78 Banded Strut Strips + Soil Fixity Cut-Off",
        "band_concentrated",
        curtail_share=0.50, cut_min=0.20, cut_max=0.35, cut_ratio=0.25,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28],
        min_sp=95, max_sp=220, concrete_grade="M35", cover=75,
        desc="Concentrates bottom tie bars tightly over pile-head lines (relaxed mid-bay pitch) and curtails 50% bored-pile bars below soil fixity depth.",
        layers=[
            _ly("F1", "main", "Bottom X-Dir Pile-Line Banded U-Mat", "21 (U-Bar)", 28, "spacing", 125, "#ef4444"),
            _ly("F2", "deck_tr", "Bottom Y-Dir Pile-Line Banded U-Mat", "21 (U-Bar)", 28, "spacing", 125, "#f59e0b"),
            _ly("F3", "curtailed", "Top X-Dir Shrinkage & Uplift U-Mat", "21 (U-Bar)", 16, "spacing", 160, "#a855f7"),
            _ly("F4", "top_bar", "Top Y-Dir Shrinkage & Uplift U-Mat", "21 (U-Bar)", 16, "spacing", 160, "#ec4899"),
            _ly("F5", "link", "Side-Face Perimeter Shrinkage Binders", "51 (135° Tie)", 12, "spacing", 175, "#06b6d4"),
            _ly("F6", "chair_link", "Vertical Mat-Support & Punching Shear Chairs", "31 (Crosstie)", 12, "spacing", 300, "#84cc16"),
            _ly("PP1", "skin", "Bored Pile Main Longitudinal Bars (50% Cut-Off Below Fixity + Cap Hook)", "11 (L-Hook)", 25, "count", 20, "#10b981"),
            _ly("PP2", "tie", "Bored Pile 3-Zone Confining Helical Spiral", "77 (Helical)", 12, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=200),
        ],
    ),
    _tpl(
        "PL-03", "pile_cap", "foundation",
        "Heavy Seismic / Liquefiable Soil Pile Cap (Heavy Uplift + Tight Spiral)",
        "Seismic Liquefaction",
        "IRC:SP:114-2018 & IS:2911 Liquefiable Zone",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="uniform", allowed_dias=[25, 28, 32],
        min_sp=90, max_sp=160, concrete_grade="M40", cover=75,
        desc="Heavy T25 @ 125 mm top uplift mats + 24-T28 full-depth seismic piles + tight T12 @ 85 mm uniform full-depth helical confinement.",
        layers=[
            _ly("F1", "main", "Bottom X-Dir Heavy Seismic U-Mat", "21 (U-Bar)", 28, "spacing", 110, "#ef4444"),
            _ly("F2", "deck_tr", "Bottom Y-Dir Heavy Seismic U-Mat", "21 (U-Bar)", 28, "spacing", 110, "#f59e0b"),
            _ly("F3", "curtailed", "Heavy Top X-Dir Seismic Uplift U-Mat", "21 (U-Bar)", 25, "spacing", 125, "#a855f7"),
            _ly("F4", "top_bar", "Heavy Top Y-Dir Seismic Uplift U-Mat", "21 (U-Bar)", 25, "spacing", 125, "#ec4899"),
            _ly("F5", "link", "Heavy Side-Face Bursting Binders", "51 (135° Tie)", 16, "spacing", 125, "#06b6d4"),
            _ly("F6", "chair_link", "Vertical Mat-Support & Punching Shear Chairs", "31 (Crosstie)", 12, "spacing", 300, "#84cc16"),
            _ly("PP1", "skin", "Seismic Bored Pile Main Longitudinal Bars (Full Depth + Cap Hook)", "11 (L-Hook)", 28, "count", 24, "#10b981"),
            _ly("PP2", "tie", "Tight Full-Depth 85mm Seismic Helical Spiral", "77 (Helical)", 12, "spacing", 85, "#3b82f6", endPitchMm=85, midPitchMm=85),
        ],
    ),
    _tpl(
        "PL-04", "pile_cap", "foundation",
        "Deep Heavy Multi-Pile Cap (T32 Strut Bottom + Dense Bursting Binders)",
        "Deep T32 Strut Cap",
        "IRC:112 Deep Strut-and-Tie Major River Pier Cap",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[25, 28, 32, 36],
        min_sp=100, max_sp=180, concrete_grade="M40", cover=75,
        desc="Heavy T32 @ 125 mm bottom tie mats + dense T16 @ 110 mm perimeter splitting/bursting binders for deep major-bridge pile caps.",
        layers=[
            _ly("F1", "main", "Bottom X-Dir Deep T32 Strut-Tie U-Mat", "21 (U-Bar)", 32, "spacing", 125, "#ef4444"),
            _ly("F2", "deck_tr", "Bottom Y-Dir Deep T32 Strut-Tie U-Mat", "21 (U-Bar)", 32, "spacing", 125, "#f59e0b"),
            _ly("F3", "curtailed", "Top X-Dir Uplift & Thermal U-Mat", "21 (U-Bar)", 20, "spacing", 140, "#a855f7"),
            _ly("F4", "top_bar", "Top Y-Dir Uplift & Thermal U-Mat", "21 (U-Bar)", 20, "spacing", 140, "#ec4899"),
            _ly("F5", "link", "Dense Side-Face Perimeter Bursting Binders", "51 (135° Tie)", 16, "spacing", 110, "#06b6d4"),
            _ly("F6", "chair_link", "Vertical Mat-Support & Punching Shear Chairs", "31 (Crosstie)", 12, "spacing", 300, "#84cc16"),
            _ly("PP1", "skin", "Major-Bridge Bored Pile Main Longitudinal Bars (Full Depth + Cap Hook)", "11 (L-Hook)", 28, "count", 20, "#10b981"),
            _ly("PP2", "tie", "Bored Pile 3-Zone Confining Helical Spiral", "77 (Helical)", 12, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=160),
        ],
    ),

    # =========================================================================
    # 11. open_footing — RCC OPEN SPREAD FOOTING / RAFT (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "OF-01", "open_footing", "foundation",
        "PSC Open/Raft Footing Consultant Std [FDN01/SUB02] — f1..f7 + s1..s1b",
        "Raft / Open [FDN01]",
        "IRC:78 & IRC:112 Open/Raft Footing — Consultant FDN01/SUB02 (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[10, 12, 16, 20, 25, 32],
        min_sp=100, max_sp=290, concrete_grade="M35", cover=75,
        linked_lsp_templates=[
            "FDN01_RAFT_OPEN_FOUNDATION_MODULE.lsp",
            "SUB02_RF_DETAIL_OF_ABUTMENT_SH1.lsp",
        ],
        lsp_sheet_ids=["FDN01", "SUB02"],
        consultant_pack_id="PSC_CONSULTANT_15SHEET_STD",
        desc="1:1 Consultant FDN01/SUB02 Raft/Open Footing: bottom f2(T32)/f2a(T20)@290 alt + f1(T12@125), top haunch f4(T32)/f4a(T25)@145 alt + f3(T16@125), side skin f5/f6(T12), vertical shear links f7(T10@290) & stem starter dowels s1/s1a/s1b(T20@100).",
        default_params_override={
            "ftX": 12500, "ftY": 8400, "ftD": 2000, "edgeD": 1000,
            "toeL": 2500, "stemT": 1000, "isSlopedRaft": True,
        },
        layers=[
            _ly("f2", "main", "Bottom Transverse Main U-Mat (f2 T32 @290 alt. f2a T20 @290 = 145 c/c)", "21 (U-Bar)", 32, "spacing", 145, "#ef4444", altDia=20),
            _ly("f1", "deck_tr", "Bottom Longitudinal Distribution U-Mat (f1 T12 @125 c/c)", "21 (U-Bar)", 12, "spacing", 125, "#f59e0b"),
            _ly("f4", "curtailed", "Top Transverse Sloped Haunch Main U-Mat (f4 T32 alt. f4a T25 @145 c/c)", "21 (U-Bar)", 32, "spacing", 145, "#a855f7", altDia=25),
            _ly("f3", "top_bar", "Top Longitudinal Distribution U-Mat (f3 T16 @125 c/c)", "21 (U-Bar)", 16, "spacing", 125, "#ec4899"),
            _ly("f5", "link", "Toe/Heel & Transverse End-Face Perimeter Side Skin Bars (f5 + f6, T12)", "51 (135° Tie)", 12, "spacing", 150, "#06b6d4"),
            _ly("s1", "skin", "Abutment Stem Starter L-Dowels (s1/s1a Earth + s1b Front, T20 @100 c/c)", "11 (L-Hook)", 20, "spacing", 100, "#10b981"),
            _ly("f7", "ped_tie", "Vertical Two-Way Shear & Mat-Tie Links (f7 T10 @290×290 c/c)", "51 (135° Tie)", 10, "spacing", 290, "#3b82f6"),
        ],
    ),
    _tpl(
        "OF-02", "open_footing", "foundation",
        "Economical Column-Strip Banded Bottom Mat + Relaxed Outer Strips",
        "Column-Strip Banded",
        "IRC:112 Cl. 16.7 Central Band Concentration",
        "band_concentrated",
        curtail_share=0.35, cut_min=0.18, cut_max=0.28, cut_ratio=0.20,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[16, 20, 25],
        min_sp=95, max_sp=220, concrete_grade="M35", cover=75,
        desc="Packs bottom flexural steel densely under the central pier pedestal strip while widening outer-wing spacing to save footing steel.",
        layers=[
            _ly("OF1", "main", "Bottom X-Dir Column-Strip Banded U-Mat", "21 (U-Bar)", 25, "spacing", 125, "#ef4444"),
            _ly("OF2", "deck_tr", "Bottom Y-Dir Column-Strip Banded U-Mat", "21 (U-Bar)", 25, "spacing", 125, "#f59e0b"),
            _ly("OF3", "curtailed", "Top X-Dir Temperature Shrinkage U-Mat", "21 (U-Bar)", 16, "spacing", 175, "#a855f7"),
            _ly("OF4", "top_bar", "Top Y-Dir Temperature Shrinkage U-Mat", "21 (U-Bar)", 16, "spacing", 175, "#ec4899"),
            _ly("OF5", "link", "Perimeter Side-Face Binders", "51 (135° Tie)", 12, "spacing", 175, "#06b6d4"),
            _ly("OF6", "skin", "Pier Starter Dowels (90° L-Base on Bot Mat)", "11 (L-Hook)", 25, "count", 20, "#10b981"),
        ],
    ),
    _tpl(
        "OF-03", "open_footing", "foundation",
        "Heavy Seismic / Eccentric Raft Footing (Full-Strength Double Top & Bot)",
        "Heavy Seismic Raft",
        "IRC:78 Seismic Overturning & Uplift Raft",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[20, 25, 28, 32],
        min_sp=95, max_sp=160, concrete_grade="M40", cover=75,
        desc="Full-strength T28 bottom + T25 top mats + dense T16 side binders + 24-T28 heavy starter dowels for seismic overturning & soft-soil rafts.",
        layers=[
            _ly("OF1", "main", "Bottom X-Dir Heavy Raft Flexural U-Mat", "21 (U-Bar)", 28, "spacing", 115, "#ef4444"),
            _ly("OF2", "deck_tr", "Bottom Y-Dir Heavy Raft Flexural U-Mat", "21 (U-Bar)", 28, "spacing", 115, "#f59e0b"),
            _ly("OF3", "curtailed", "Top X-Dir Full-Strength Seismic Uplift U-Mat", "21 (U-Bar)", 25, "spacing", 125, "#a855f7"),
            _ly("OF4", "top_bar", "Top Y-Dir Full-Strength Seismic Uplift U-Mat", "21 (U-Bar)", 25, "spacing", 125, "#ec4899"),
            _ly("OF5", "link", "Dense Perimeter Side-Face Binders", "51 (135° Tie)", 16, "spacing", 125, "#06b6d4"),
            _ly("OF6", "skin", "Heavy Seismic Pier Starter Dowels (24-T28)", "11 (L-Hook)", 28, "count", 24, "#10b981"),
        ],
    ),
    _tpl(
        "OF-04", "open_footing", "foundation",
        "Shallow Spread Footing (Heavy Bottom 2-Way U-Mat + Dowels Only)",
        "Single Bottom Mat",
        "IRC:78 Rock / Hard-Strata Non-Uplift Footing",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[16, 20, 25],
        min_sp=95, max_sp=180, concrete_grade="M30", cover=75,
        desc="Pure-compression shallow pad footing on rock/hard strata with heavy T25 @ 110 mm bottom 2-way U-mats + starter dowels (no top mat).",
        layers=[
            _ly("OF1", "main", "Bottom X-Dir Heavy Bearing U-Mat", "21 (U-Bar)", 25, "spacing", 110, "#ef4444"),
            _ly("OF2", "deck_tr", "Bottom Y-Dir Heavy Bearing U-Mat", "21 (U-Bar)", 25, "spacing", 110, "#f59e0b"),
            _ly("OF5", "link", "Perimeter Side-Face Shrinkage Binders", "51 (135° Tie)", 12, "spacing", 150, "#06b6d4"),
            _ly("OF6", "skin", "Pier Starter Dowels (90° L-Base on Bot Mat)", "11 (L-Hook)", 25, "count", 20, "#10b981"),
        ],
    ),

    # =========================================================================
    # 12. well_caisson — CIRCULAR HOLLOW RCC WELL FOUNDATION (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "WL-01", "well_caisson", "foundation",
        "IRC:78 Standard Double-Face Steining + Full-Height Hoops + Full-Chord Well Cap",
        "IRC:78 Standard Well",
        "IRC:78-2014 Cl. 708 Hollow Well Foundation (Default)",
        "uniform_straight",
        is_default=True, curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[20, 25, 28],
        min_sp=100, max_sp=180, concrete_grade="M35", cover=75,
        desc="Complete IRC:78 Well Foundation: double-face steining verticals & hoops, full-chord well cap mats, 37° cutting-edge curb diagonals, and radial steining bond links.",
        layers=[
            _ly("WL1", "main", "Outer Steining Vertical Ring Bars (IRC:78)", "11 (L-Hook)", 25, "count", 64, "#ef4444"),
            _ly("WL2", "inner_ring", "Inner Steining Vertical Ring (Outward Cap L)", "11 (L-Hook)", 20, "count", 48, "#f59e0b"),
            _ly("WL3", "tie", "Outer Steining Full-Height Circular Hoops", "51 (135° Tie)", 16, "spacing", 125, "#3b82f6", endPitchMm=125, midPitchMm=125),
            _ly("WL4", "link", "Inner Steining Full-Height Circular Hoops", "51 (135° Tie)", 12, "spacing", 150, "#06b6d4"),
            _ly("WL5", "deck_tr", "Solid Well Cap X-Dir Heavy 2-Mat (Bot & Top)", "21 (U-Bar)", 28, "spacing", 125, "#10b981"),
            _ly("WL6", "top_bar", "Solid Well Cap Y-Dir Heavy 2-Mat (Bot & Top)", "21 (U-Bar)", 28, "spacing", 125, "#a855f7"),
            _ly("WL7", "curb_diag", "37° Tapered Well Curb Cutting-Edge Diagonals", "11 (L-Hook)", 16, "count", 32, "#ec4899"),
            _ly("WL8", "rad_link", "Radial Through-Steining Bond Cross-Links", "31 (Crosstie)", 12, "count", 24, "#84cc16"),
        ],
    ),
    _tpl(
        "WL-02", "well_caisson", "foundation",
        "Heavy Sinking & Deep-Scour Well Caisson (Heavy T28 Steining + Dense Hoops)",
        "Heavy Deep-Scour",
        "IRC:78 Major River Deep-Scour & Tilt-Correction",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[25, 28, 32],
        min_sp=90, max_sp=150, concrete_grade="M40", cover=75,
        desc="72-T28 outer & 56-T25 inner steining bars, dense T16 @ 90/140 mm curb & cap-junction hoops, and T32 @ 120 mm heavy well-cap mats.",
        layers=[
            _ly("WL1", "main", "Heavy Deep-Scour Outer Steining Ring (72-T28)", "11 (L-Hook)", 28, "count", 72, "#ef4444"),
            _ly("WL2", "inner_ring", "Heavy Inner Steining Vertical Ring (56-T25)", "11 (L-Hook)", 25, "count", 56, "#f59e0b"),
            _ly("WL3", "tie", "Dense Curb/Top 3-Zone Outer Steining Hoops", "51 (135° Tie)", 16, "spacing", 90, "#3b82f6", endPitchMm=90, midPitchMm=140),
            _ly("WL4", "link", "Heavy Inner Steining Circular Hoops", "51 (135° Tie)", 16, "spacing", 125, "#06b6d4"),
            _ly("WL5", "deck_tr", "Heavy T32 Well Cap X-Dir Full-Chord 2-Mat", "21 (U-Bar)", 32, "spacing", 120, "#10b981"),
            _ly("WL6", "top_bar", "Heavy T32 Well Cap Y-Dir Full-Chord 2-Mat", "21 (U-Bar)", 32, "spacing", 120, "#a855f7"),
            _ly("WL7", "curb_diag", "37° Tapered Well Curb Cutting-Edge Diagonals", "11 (L-Hook)", 16, "count", 32, "#ec4899"),
            _ly("WL8", "rad_link", "Radial Through-Steining Bond Cross-Links", "31 (Crosstie)", 12, "count", 24, "#84cc16"),
        ],
    ),
    _tpl(
        "WL-03", "well_caisson", "foundation",
        "Economical Stepped Upper-Steining Well (50% Verticals Cut-Off Above Scour)",
        "Stepped Above Scour",
        "IRC:78 Optimized River Well Steining",
        "staggered_height_cutoff",
        curtail_share=0.50, cut_min=0.24, cut_max=0.38, cut_ratio=0.32,
        hook_type="90", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28],
        min_sp=100, max_sp=180, concrete_grade="M35", cover=75,
        desc="Full double-face vertical steel in the high-moment grip & scour zone, curtailing 50% alternate upper verticals above max scour level.",
        layers=[
            _ly("WL1", "main", "Outer Steining Verticals (50% Cut-Off Upper)", "11 (L-Hook)", 25, "count", 64, "#ef4444"),
            _ly("WL2", "inner_ring", "Inner Steining Verticals (50% Cut-Off Upper)", "11 (L-Hook)", 20, "count", 48, "#f59e0b"),
            _ly("WL3", "tie", "3-Zone Outer Steining Circular Hoops", "51 (135° Tie)", 16, "spacing", 110, "#3b82f6", endPitchMm=110, midPitchMm=160),
            _ly("WL4", "link", "Inner Steining Circular Hoops", "51 (135° Tie)", 12, "spacing", 160, "#06b6d4"),
            _ly("WL5", "deck_tr", "Solid Well Cap X-Dir Full-Chord 2-Mat", "21 (U-Bar)", 28, "spacing", 125, "#10b981"),
            _ly("WL6", "top_bar", "Solid Well Cap Y-Dir Full-Chord 2-Mat", "21 (U-Bar)", 28, "spacing", 125, "#a855f7"),
            _ly("WL7", "curb_diag", "37° Tapered Well Curb Cutting-Edge Diagonals", "11 (L-Hook)", 16, "count", 32, "#ec4899"),
            _ly("WL8", "rad_link", "Radial Through-Steining Bond Cross-Links", "31 (Crosstie)", 12, "count", 24, "#84cc16"),
        ],
    ),
    _tpl(
        "WL-04", "well_caisson", "foundation",
        "Seismic Zone IV/V Ductile Well Foundation (Tight Top Hoops Under Cap)",
        "Seismic Ductile Well",
        "IRC:SP:114-2018 & IRC:78 Seismic Zone IV/V",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[20, 25, 28, 32],
        min_sp=85, max_sp=160, concrete_grade="M40", cover=75,
        desc="Tight 85 mm top-steining & cutting-curb confinement hoops + T16 inner hoops + heavier cap mats for seismic shear transfer under well cap.",
        layers=[
            _ly("WL1", "main", "Seismic Outer Steining Vertical Ring (68-T25)", "11 (L-Hook)", 25, "count", 68, "#ef4444"),
            _ly("WL2", "inner_ring", "Seismic Inner Steining Vertical Ring (52-T20)", "11 (L-Hook)", 20, "count", 52, "#f59e0b"),
            _ly("WL3", "tie", "Tight 85mm Top & Curb 3-Zone Seismic Hoops", "51 (135° Tie)", 16, "spacing", 85, "#3b82f6", endPitchMm=85, midPitchMm=150),
            _ly("WL4", "link", "Ductile T16 Inner Steining Circular Hoops", "51 (135° Tie)", 16, "spacing", 125, "#06b6d4"),
            _ly("WL5", "deck_tr", "Seismic Well Cap X-Dir Full-Chord 2-Mat", "21 (U-Bar)", 28, "spacing", 115, "#10b981"),
            _ly("WL6", "top_bar", "Seismic Well Cap Y-Dir Full-Chord 2-Mat", "21 (U-Bar)", 28, "spacing", 115, "#a855f7"),
            _ly("WL7", "curb_diag", "37° Tapered Well Curb Cutting-Edge Diagonals", "11 (L-Hook)", 16, "count", 32, "#ec4899"),
            _ly("WL8", "rad_link", "Radial Through-Steining Bond Cross-Links", "31 (Crosstie)", 12, "count", 24, "#84cc16"),
        ],
    ),

    # =========================================================================
    # 13. abutment — CONCENTRIC WALL ABUTMENT + SEAT CAP + DIRT WALL (4 ARRANGEMENTS)
    # =========================================================================
    _tpl(
        "AB-01", "abutment", "abutment",
        "PSC Abutment, Dirt Wall & Return Consultant Std [SUB01/SUB02/SUB03] — s1..s4, c1..c5, d1..d8, p1..p3, r1..r11",
        "Consultant Wall [SUB02/03]",
        "IRC:112 / IRC:78 Wall Abutment, Dirt Wall & Return — Consultant SUB02/SUB03 (Default)",
        "staggered_height_cutoff",
        is_default=True, curtail_share=0.50, cut_min=0.30, cut_max=0.46, cut_ratio=0.38,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[10, 12, 16, 20, 25, 32],
        min_sp=100, max_sp=200, concrete_grade="M35", cover=75,
        linked_lsp_templates=[
            "SUB01_DIMENSION_DETAIL_OF_ABUTMENT.lsp",
            "SUB02_RF_DETAIL_OF_ABUTMENT_SH1.lsp",
            "SUB03_RF_DETAIL_OF_ABUTMENT_SH2.lsp",
        ],
        lsp_sheet_ids=["SUB01", "SUB02", "SUB03"],
        consultant_pack_id="PSC_CONSULTANT_15SHEET_STD",
        desc="1:1 Consultant SUB02/SUB03 Wall Abutment: shaft s1/s1a(T20@100 earth cut-off), s1b(T20@100 front), s2(T16 end), s3/s3a(horz), s4(T10@200 links), cap c1..c4(T16) + c5(8L T12@150), dirt wall d1..d8, pedestal p1/p2(T32)+p3(T10)+m1(8Ø), return r1..r11 & stoppers Ts/Ls.",
        default_params_override={
            "abL": 8400, "abH": 4243, "abT": 1000,
            "capH": 600, "frontProj": 100, "corbB": 900,
            "dirtWallT": 300, "dirtWallH": 3522,
            "returnWallL": 9000, "rwTopT": 450, "rwBotT": 850,
            "hasSub01Details": True,
        },
        layers=[
            _ly("s1", "main", "Earth-Face Vertical Stem Bars (s1 1st Layer + s1a 2nd Layer Cut-Off, T20 @100)", "11 (L-Hook)", 20, "spacing", 100, "#ef4444", altDia=20),
            _ly("s1b", "curtailed", "Front/Other-Face Vertical Stem Bars (s1b T20 @100 c/c)", "11 (L-Hook)", 20, "spacing", 100, "#f59e0b"),
            _ly("s2", "end_vert", "Shaft Transverse End-Face Vertical C-Bars (s2 T16, 2×10 Nos)", "21 (U-Bar)", 16, "count", 20, "#fb923c"),
            _ly("s3", "earth_horz", "Earth-Face Horizontal Binder U-Bars (s3 T20 @100 c/c)", "11 (L-Hook)", 20, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=100),
            _ly("s3a", "front_horz", "Front/Other-Face Horizontal Binder U-Bars (s3a T12 @100 c/c)", "11 (L-Hook)", 12, "spacing", 100, "#60a5fa", endPitchMm=100, midPitchMm=100),
            _ly("s4", "link", "Through-Stem Horizontal Cross-Links (s4 T10 @200×200 c/c)", "31 (Crosstie)", 10, "spacing", 200, "#a855f7"),
            _ly("c1", "top_bar", "Abutment Cap Top & Bot Longitudinal U-Bars (c1 13 Nos + c2 13 Nos, T16)", "21 (U-Bar)", 16, "count", 26, "#06b6d4"),
            _ly("c3", "cap_side", "Abutment Cap Front & Rear Face Skin U-Bars (c3 3 Nos + c4 3 Nos, T16)", "21 (U-Bar)", 16, "count", 6, "#22d3ee"),
            _ly("c5", "cap_tie", "Abutment Cap 8-Legged Closed Shear Stirrups (c5 T12 @150 c/c)", "51 (135° Tie)", 12, "spacing", 150, "#ec4899"),
            _ly("d1", "haunch", "Dirt-Wall Earth-Face Verticals & Anchor Legs (d1 T16 @100 c/c)", "21 (U-Bar)", 16, "spacing", 100, "#10b981"),
            _ly("d2", "dw_front", "Dirt-Wall Front-Face Verticals & Bracket Diagonal (d2 T12 @100 + d8)", "11 (L-Hook)", 12, "spacing", 100, "#34d399"),
            _ly("d3", "dw_dist", "Dirt-Wall Horizontal Dist., Crown & Stirrups (d3/d4 T10 @150 + d5/d6/d7)", "00 (Straight)", 10, "spacing", 150, "#84cc16"),
            _ly("p1", "ped_vert", "Bearing Pedestal Orthogonal Vertical U-Bars (p1/p2 T32 @100 c/c)", "21 (U-Bar)", 32, "spacing", 100, "#e11d48"),
            _ly("p3", "ped_tie", "Bearing Pedestal Horizontal Ties & Mesh (p3 T10 @150 + m1 8Ø @75)", "51 (135° Tie)", 10, "spacing", 150, "#f43f5e"),
            _ly("r3", "ret_vert", "Return Wall Earth & Outer Face Verticals (r3 T20/r3a T25 + r2/r2a T12 @100)", "11 (L-Hook)", 20, "spacing", 100, "#14b8a6", altDia=25),
            _ly("r5", "ret_horz", "Return Wall Earth & Outer Face Horizontals (r5 T20/r4 T12 @100 + r1/r6/r7..r11)", "11 (L-Hook)", 20, "spacing", 100, "#0d9488", altDia=12),
            _ly("Ts1", "stopper_cage", "Seismic Stoppers Anchor & Stirrup Cages (Ts1..Ts4, Ls1..Ls4 T20/T10@150 + m2)", "51 (135° Tie)", 10, "spacing", 150, "#eab308"),
        ],
    ),
    _tpl(
        "AB-02", "abutment", "abutment",
        "Full-Height Uniform Earth & Stream Stem Verticals (Simple Site Fabrication)",
        "Uniform Full-Height",
        "IRC:112 Simple Full-Height Retaining Abutment",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[20, 25, 28, 32],
        min_sp=100, max_sp=180, concrete_grade="M35", cover=75,
        default_params_override={"hasSub01Details": False},
        desc="100% full-height uniform T28 earth-face bars without mid-height cut-offs — simplest BBS and ideal for shorter or surcharge-heavy abutments.",
        layers=[
            _ly("A1", "main", "Earth-Face Primary Full-Height Verticals (L-Hook)", "11 (L-Hook)", 28, "spacing", 125, "#ef4444"),
            _ly("A2", "curtailed", "Stream/Front-Face Full-Height Verticals (L-Hook)", "11 (L-Hook)", 20, "spacing", 150, "#f59e0b"),
            _ly("A3", "tie", "Both-Face Full-Height Horizontal Binders", "11 (L-Hook)", 16, "spacing", 125, "#3b82f6", endPitchMm=125, midPitchMm=125),
            _ly("A4", "link", "Through-Stem 135° Anti-Buckling Links", "31 (Crosstie)", 12, "spacing", 150, "#a855f7"),
            _ly("A5", "top_bar", "Abutment Seat Cap Longitudinal U-Bars", "21 (U-Bar)", 20, "count", 10, "#06b6d4"),
            _ly("DW1", "haunch", "Dirt-Wall U-Hairpin (Above Corbel) + Bracket", "21 (U-Bar)", 16, "spacing", 125, "#10b981"),
        ],
    ),
    _tpl(
        "AB-03", "abutment", "abutment",
        "Heavy Seismic / High-Fill Abutment (T32 Earth Face + Dense Grid Links)",
        "Seismic High-Fill",
        "IRC:6 Mononobe-Okabe Seismic Earth Pressure",
        "staggered_height_cutoff",
        curtail_share=0.45, cut_min=0.24, cut_max=0.38, cut_ratio=0.30,
        hook_type="135", stirrup_zone="zoned_3", allowed_dias=[25, 28, 32],
        min_sp=90, max_sp=150, concrete_grade="M40", cover=75,
        default_params_override={"hasSub01Details": False},
        desc="Heavy T32/T25 @ 110 mm earth face, T25 stream face, 3-zone horizontal binders, dense T12 @ 110 mm through-stem links & T20 dirt-wall hairpins.",
        layers=[
            _ly("A1", "main", "Heavy Seismic Earth-Face Verticals (Cut 0.70H)", "11 (L-Hook)", 32, "spacing", 110, "#ef4444", altDia=25),
            _ly("A2", "curtailed", "Heavy Stream/Front-Face Verticals (L-Hook)", "11 (L-Hook)", 25, "spacing", 135, "#f59e0b"),
            _ly("A3", "tie", "3-Zone Both-Face Seismic Horizontal Binders", "11 (L-Hook)", 16, "spacing", 100, "#3b82f6", endPitchMm=100, midPitchMm=140),
            _ly("A4", "link", "Dense 4-Column Through-Stem 135° Shear Links", "31 (Crosstie)", 12, "spacing", 110, "#a855f7"),
            _ly("A5", "top_bar", "Heavy Seismic Seat Cap Longitudinal U-Bars", "21 (U-Bar)", 25, "count", 12, "#06b6d4"),
            _ly("DW1", "haunch", "Heavy T20 Dirt-Wall & Approach-Slab Bracket", "21 (U-Bar)", 20, "spacing", 115, "#10b981"),
        ],
    ),
    _tpl(
        "AB-04", "abutment", "abutment",
        "Heavy Seat-Cap / Spill-Through Abutment (Balanced Stem + Heavy Cap U-Bars)",
        "Heavy Seat-Cap",
        "IRC:112 Heavy Bearing Seat & Balanced Stem",
        "uniform_straight",
        curtail_share=0.0, cut_min=0.0, cut_max=0.0, cut_ratio=0.0,
        hook_type="90", stirrup_zone="uniform", allowed_dias=[20, 25, 28],
        min_sp=100, max_sp=180, concrete_grade="M35", cover=75,
        default_params_override={"hasSub01Details": False},
        desc="Upgraded 14-T28 heavy longitudinal abutment seat-cap U-bars with balanced front/back stem faces for heavy POT-PTFE bearing reactions.",
        layers=[
            _ly("A1", "main", "Earth-Face Balanced Full-Height Verticals", "11 (L-Hook)", 25, "spacing", 135, "#ef4444"),
            _ly("A2", "curtailed", "Stream-Face Balanced Full-Height Verticals", "11 (L-Hook)", 20, "spacing", 135, "#f59e0b"),
            _ly("A3", "tie", "Both-Face Full-Height Horizontal Binders", "11 (L-Hook)", 16, "spacing", 135, "#3b82f6", endPitchMm=135, midPitchMm=135),
            _ly("A4", "link", "Through-Stem 135° Anti-Buckling Links", "31 (Crosstie)", 12, "spacing", 150, "#a855f7"),
            _ly("A5", "top_bar", "Heavy 14-T28 Bearing Seat Cap Longitudinal U-Bars", "21 (U-Bar)", 28, "count", 14, "#06b6d4"),
            _ly("DW1", "haunch", "Dirt-Wall U-Hairpin (Above Corbel) + Bracket", "21 (U-Bar)", 16, "spacing", 125, "#10b981"),
        ],
    ),
]


_BY_ID: dict[str, dict[str, Any]] = {t["id"]: t for t in BUILTIN_REBAR_CATALOG}


def resolve_legacy_id(tpl_id: str | None) -> str:
    tid = str(tpl_id or "").strip()
    return LEGACY_TEMPLATE_ALIASES.get(tid, tid)


def get_all_builtin_templates() -> list[dict[str, Any]]:
    return copy.deepcopy(BUILTIN_REBAR_CATALOG)


def get_builtin_by_id(tpl_id: str | None) -> dict[str, Any] | None:
    tid = resolve_legacy_id(tpl_id)
    hit = _BY_ID.get(tid)
    return copy.deepcopy(hit) if hit else None


def get_builtins_for_studio_comp(studio_comp: str) -> list[dict[str, Any]]:
    cid = str(studio_comp or "tbeam_3g").strip()
    return [copy.deepcopy(t) for t in BUILTIN_REBAR_CATALOG if t["studioComp"] == cid]


def get_builtins_for_bridge_comp(bridge_comp: str, studio_comp: str | None = None) -> list[dict[str, Any]]:
    bk = str(bridge_comp or "").strip()
    sc = str(studio_comp or "").strip()
    if sc:
        by_sc = [copy.deepcopy(t) for t in BUILTIN_REBAR_CATALOG if t["studioComp"] == sc]
        if by_sc:
            return by_sc
    return [copy.deepcopy(t) for t in BUILTIN_REBAR_CATALOG if bk in (t.get("bridgeKeys") or [t["component"]])]


def get_default_builtin_for_component(studio_comp: str) -> dict[str, Any]:
    cid = str(studio_comp or "tbeam_3g").strip()
    if cid in ("pile_abutment", "pile_pier"):
        cid = "pile_cap"
    for t in BUILTIN_REBAR_CATALOG:
        if t["studioComp"] == cid and t.get("isDefault"):
            return copy.deepcopy(t)
    for t in BUILTIN_REBAR_CATALOG:
        if t["studioComp"] == cid:
            return copy.deepcopy(t)
    return copy.deepcopy(BUILTIN_REBAR_CATALOG[0])


def resolve_active_default_template(
    bridge_comp: str,
    studio_comp: str,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve the single canonical active default template for `(bridge_comp, studio_comp, ctx)`."""
    bc = str(bridge_comp or "").strip().lower()
    sc = str(studio_comp or "").strip().lower()
    c = ctx if isinstance(ctx, dict) else {}
    if sc in ("pile_abutment", "pile_pier"):
        sc = "pile_cap"

    tid: str | None = None
    if sc == "pier_cap":
        try:
            step_h = float(c.get("capStepH") or 0.0)
        except (TypeError, ValueError):
            step_h = 0.0
        tid = "PC-05" if (
            step_h > 10.0
            or bool(c.get("is_stepped_cap"))
            or str(c.get("pier_cap_profile") or "").strip().lower() == "stepped"
        ) else "PC-01"
    elif sc == "pier_rect":
        tid = "PR-01"
    elif sc == "pier_circ":
        tid = "CR-01"
    elif sc == "pile_cap":
        tid = "PL-01"
    elif sc == "open_footing":
        tid = "OF-01"
    elif sc == "well_caisson":
        tid = "WL-01"
    elif sc == "abutment":
        tid = "AB-02" if bool(c.get("is_piled_abut")) else "AB-01"
    elif sc == "solid_slab":
        tid = "SL-06" if bc in ("deck_slab", "psci_deck") else "SL-01"
    elif sc == "cross_girder":
        tid = "CG-03" if bc == "cross_girder_int" else "CG-01"
    elif sc == "tbeam_3g":
        tid = "TB-01"
    elif sc == "psci_girder":
        tid = "PI-01"
    elif sc == "psc_box_1cell":
        tid = "PB-01"
    elif sc == "box_2cell":
        tid = "BX-01"

    if tid:
        hit = get_builtin_by_id(tid)
        if hit is not None:
            return hit
    return get_default_builtin_for_component(sc or "tbeam_3g")


def default_studio_spec_from_catalog(studio_comp: str) -> dict[str, Any]:
    """Return the canonical `default_spec_for_component` dictionary directly from Template #1 of `studio_comp`."""
    t = get_default_builtin_for_component(studio_comp)
    st = t["studioState"]
    return {
        "templateId": t["id"],
        "templateName": t["name"],
        "concreteGrade": st["concreteGrade"],
        "steelGrade": st["steelGrade"],
        "cover": st["cover"],
        "activePattern": st["activePattern"],
        "cutRatio": st["cutRatio"],
        "stirrupZone": st["stirrupZone"],
        "params": copy.deepcopy(t["defaultParams"]),
        "layers": copy.deepcopy(st["layers"]),
    }


def export_js_catalog_file(js_path: Path | None = None) -> Path:
    """Emit `frontend/rebar_builtin_catalog.js` deterministically from Python so JS & Python NEVER drift."""
    out_path = js_path or (Path(__file__).resolve().parent.parent / "frontend" / "rebar_builtin_catalog.js")
    payload_catalog = json.dumps(BUILTIN_REBAR_CATALOG, ensure_ascii=False, indent=2)
    payload_aliases = json.dumps(LEGACY_TEMPLATE_ALIASES, ensure_ascii=False, indent=2)
    payload_primary = json.dumps(sorted(PRIMARY_DEFAULT_IDS), ensure_ascii=False, indent=2)
    content = (
        "/* AUTO-GENERATED 1:1 FROM app/rebar_builtin_catalog.py — DO NOT HAND-EDIT.\n"
        " * Design Line Smart Bridge v6.93 — 56 Verified Multi-Arrangement IRC:112 / IS:2502 Templates (13 Components).\n"
        " */\n"
        "(function (root) {\n"
        '  "use strict";\n'
        f"  const BUILTIN_CATALOG = {payload_catalog};\n"
        f"  const LEGACY_ALIASES = {payload_aliases};\n"
        f"  const PRIMARY_DEFAULT_IDS = new Set({payload_primary});\n"
        "  function resolveActiveDefaultTemplate(bridgeComp, studioComp, ctx) {\n"
        '    const bc = String(bridgeComp || "").trim().toLowerCase();\n'
        '    let sc = String(studioComp || "").trim().toLowerCase();\n'
        '    const c = (ctx && typeof ctx === "object") ? ctx : {};\n'
        '    if (sc === "pile_abutment" || sc === "pile_pier") sc = "pile_cap";\n'
        "    let tid = null;\n"
        '    if (sc === "pier_cap") {\n'
        "      const stepH = Number(c.capStepH || 0);\n"
        '      tid = ((isFinite(stepH) && stepH > 10) || Boolean(c.is_stepped_cap) || String(c.pier_cap_profile || "").trim().toLowerCase() === "stepped") ? "PC-05" : "PC-01";\n'
        '    } else if (sc === "pier_rect") tid = "PR-01";\n'
        '    else if (sc === "pier_circ") tid = "CR-01";\n'
        '    else if (sc === "pile_cap") tid = "PL-01";\n'
        '    else if (sc === "open_footing") tid = "OF-01";\n'
        '    else if (sc === "well_caisson") tid = "WL-01";\n'
        '    else if (sc === "abutment") tid = c.is_piled_abut ? "AB-02" : "AB-01";\n'
        '    else if (sc === "solid_slab") tid = (bc === "deck_slab" || bc === "psci_deck") ? "SL-06" : "SL-01";\n'
        '    else if (sc === "cross_girder") tid = bc === "cross_girder_int" ? "CG-03" : "CG-01";\n'
        '    else if (sc === "tbeam_3g") tid = "TB-01";\n'
        '    else if (sc === "psci_girder") tid = "PI-01";\n'
        '    else if (sc === "psc_box_1cell") tid = "PB-01";\n'
        '    else if (sc === "box_2cell") tid = "BX-01";\n'
        "    if (tid) {\n"
        "      const hit = BUILTIN_CATALOG.find(t => t && t.id === tid);\n"
        "      if (hit) return JSON.parse(JSON.stringify(hit));\n"
        "    }\n"
        "    const defHit = BUILTIN_CATALOG.find(t => t && t.studioComp === (sc || \"tbeam_3g\") && t.isDefault)\n"
        "      || BUILTIN_CATALOG.find(t => t && t.studioComp === (sc || \"tbeam_3g\"))\n"
        "      || BUILTIN_CATALOG[0];\n"
        "    return JSON.parse(JSON.stringify(defHit));\n"
        "  }\n"
        "  root.DL_REBAR_BUILTIN_CATALOG = BUILTIN_CATALOG;\n"
        "  root.DL_REBAR_LEGACY_ALIASES = LEGACY_ALIASES;\n"
        "  root.DL_REBAR_PRIMARY_DEFAULT_IDS = PRIMARY_DEFAULT_IDS;\n"
        "  root.DL_REBAR_RESOLVE_ACTIVE_DEFAULT = resolveActiveDefaultTemplate;\n"
        '  if (typeof module !== "undefined" && module.exports) {\n'
        "    module.exports = { BUILTIN_CATALOG, LEGACY_ALIASES, PRIMARY_DEFAULT_IDS, resolveActiveDefaultTemplate };\n"
        "  }\n"
        '})(typeof window !== "undefined" ? window : globalThis);\n'
    )
    out_path.write_text(content, encoding="utf-8")
    return out_path
