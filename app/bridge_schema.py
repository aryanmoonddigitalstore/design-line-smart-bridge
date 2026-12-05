"""Pydantic v2 data contracts and Indian IRC highway bridge presets."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class Stage2Options(BaseModel):
    max_iters: int = Field(default=2, ge=1, le=5)
    auto_optimize: bool = True
    auto_cim_pack: bool = True
    capture_views: bool = True
    use_ai_advisor: bool = True
    # Session-only secrets: NEVER serialized, printed, or persisted to disk.
    gemini_api_key: Optional[str] = Field(default=None, exclude=True)
    base_url_override: Optional[str] = Field(default=None, exclude=True)
    mapi_key_override: Optional[str] = Field(default=None, exclude=True)


class Stage1Payload(BaseModel):
    source: Literal["setu", "psc_detailed", "preset"] = "setu"
    project_name: str = "Design Line Bridge Project"
    P: dict[str, Any] = Field(default_factory=dict)
    R: dict[str, Any] = Field(default_factory=dict)
    A: dict[str, Any] = Field(default_factory=dict)
    res: dict[str, Any] = Field(default_factory=dict)
    psc_state: Optional[dict[str, Any]] = None
    geometry_3d: Optional[dict[str, Any]] = None
    overrides: dict[str, Any] = Field(default_factory=dict)
    options: Stage2Options = Field(default_factory=Stage2Options)


class SystemPathRequest(BaseModel):
    path: str


class CopilotChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: list[dict[str, str]] = Field(default_factory=list)
    stage1_snapshot: dict[str, Any] = Field(default_factory=dict)
    active_tab: str = "checks"
    active_run_id: Optional[str] = None
    allow_agent_loop: bool = False
    ai_budget_mode: Literal["eco", "deep"] = "eco"
    thinking_level: Literal["fast", "standard", "high", "max"] = "standard"
    loop_depth: int = Field(default=0, ge=0, le=6)
    llm_history: list[dict[str, Any]] = Field(default_factory=list)
    tool_feedback: Optional[list[dict[str, Any]]] = None
    diagram_image_b64: Optional[str] = None
    diagram_audit: Optional[dict[str, Any]] = None
    attached_file_ids: list[str] = Field(default_factory=list)
    # Optional per-call Super Instruction override (unbounded length; defaults to saved disk Super Instruction)
    super_instruction: Optional[str] = None
    # Session-only key: never logged or persisted to disk.
    gemini_api_key: Optional[str] = Field(default=None, exclude=True)


class SuperInstructionUpdateRequest(BaseModel):
    scope: Literal["main_ai", "template_ai", "report_ai"]
    content: str = ""  # Intentionally NO max_length small cap!


class ReportAIChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    llm_history: list[dict[str, Any]] = Field(default_factory=list)
    stage1_snapshot: dict[str, Any] = Field(default_factory=dict)
    active_run_id: Optional[str] = None
    midas_run: Optional[dict[str, Any]] = None
    require_midas_complete: bool = True
    sor_id: str = "jk_jammu_sor_2022_24"
    gst_pct: float = 18.0
    contingency_pct: float = 3.0
    qc_pct: float = 1.0
    carriage_lead_pct: float = 0.0
    report_meta: dict[str, Any] = Field(default_factory=dict)
    thinking_level: Literal["fast", "standard", "high", "max"] = "standard"
    super_instruction: Optional[str] = None
    cloud_non_admin: bool = False


class KBNoteRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    content: str = Field(..., min_length=5, max_length=100000)
    category: str = "Project Standard"
    code_ref: str = ""
    tags: str = ""
    request_id: Optional[str] = None


class KBGapStatusRequest(BaseModel):
    status: Literal["dismissed", "added"] = "dismissed"
    resolved_doc_id: Optional[str] = None


BASE_SETU_P: dict[str, Any] = {
    "total": 60,
    "spans": 2,
    "H": 8,
    "river": True,
    "scour": 4,
    "type": "psci",
    "cont": False,
    "lanes": 2,
    "foot": 0,
    "dAuto": True,
    "Dman": 1.8,
    "soil": "medium",
    "zone": 4,
    "imp": 1.2,
    "pier": "multi",
    "found": "auto",
    "fckG": 40,
    "fckD": 35,
    "fckS": 35,
    "tsub": "warren",
    "tdeck": "through",
    "main": 350,
    "sideR": 0.42,
    "csDeck": "psc",
    "csArr": "semi",
    "sag": 10,
    "rise": 6,
    "wind": 39,
    "boxH": 3.0,
    "cover": 0.6,
    "rwType": "none",
    "rwLen": 100,
    "rwH": 5,
    "goal": "cost",
    "sbcOv": None,
    "phiOv": None,
    "cOv": None,
    "floodV": 3.0,
    "floodH": None,
    "fm": 0,
    "fsel": "p",
    "spanMode": "equal",
    "typeMode": "same",
    "incline": False,
    "grade": 0,
    "profileMode": "level",
    "apprSpans": 2,
    "apprLen": 25,
    "centerSpans": 2,
    "centerLen": 40,
    "apprH0": 4,
}


def _make_p(**updates: Any) -> dict[str, Any]:
    out = dict(BASE_SETU_P)
    out.update(updates)
    return out


PRESETS: dict[str, dict[str, Any]] = {
    "baramullah_26m_splate": {
        "id": "baramullah_26m_splate",
        "title": "Baramullah 26m Steel Composite Plate Girder (Zone V Pilot)",
        "badge": "Phase-1 Verified Benchmark",
        "summary": "L_exp=26.0m (L_eff=24.8m c/c bearings), 3 E350 plate girders 1700x400x16/16, 220mm M35 deck, POT-PTFE, Seismic Zone V",
        "project_name": "Baramullah 26m Steel Composite Bridge (Zone V)",
        "P": _make_p(
            total=24.8,
            spans=1,
            H=9.0,
            river=True,
            scour=4.5,
            type="splate",
            cont=False,
            lanes=2,
            foot=0,
            dAuto=False,
            Dman=1.92,
            soil="medium",
            zone=5,
            imp=1.2,
            pier="multi",
            found="raft",
            fckG=35,
            fckD=35,
            fckS=35,
            sbcOv=300,
        ),
        "overrides": {
            "L_exp_m": 26.0,
            "L_eff_m": 24.8,
            "L_steel_m": 25.8,
            "nG": 3,
            "girder_spacing_m": 2.80,
            "deck_width_m": 8.50,
            "cw_width_m": 7.50,
            "ds_m": 0.220,
            "D_steel_m": 1.700,
            "hw_m": 1.668,
            "tw_m": 0.016,
            "bft_m": 0.400,
            "tft_m": 0.016,
            "bfb_m": 0.400,
            "tfb_m": 0.016,
            "xg_H_m": 1.400,
            "xg_B_m": 0.300,
            "xg_tf_m": 0.016,
            "xg_tw_m": 0.012,
            "n_panels": 16,
            "brg_h_m": 0.150,
            "ped_h_m": 0.400,
            "sole_t_m": 0.030,
            "exact_baramullah": True,
        },
    },
    "katra_32m_psci": {
        "id": "katra_32m_psci",
        "title": "Katra 32m 2-Lane PSC I-Girder Composite Bridge (Zone IV)",
        "badge": "PSC-I + Post-Tensioning",
        "summary": "L_eff=32.0m single span, 4 M45 PSC I-girders @ 2.2m c/c (D_g=1.85m), 220mm M35 deck, 3 parabolic 12T15.2 cables/girder",
        "project_name": "Katra 32m PSC I-Girder Composite Bridge",
        "P": _make_p(
            total=32.0,
            spans=1,
            H=8.5,
            river=True,
            scour=3.5,
            type="psci",
            cont=False,
            lanes=2,
            foot=0,
            dAuto=False,
            Dman=2.07,
            soil="dense",
            zone=4,
            imp=1.2,
            fckG=45,
            fckD=35,
            fckS=35,
        ),
        "overrides": {
            "nG": 4,
            "girder_spacing_m": 2.20,
            "deck_width_m": 8.50,
            "cw_width_m": 7.50,
            "ds_m": 0.220,
            "D_girder_m": 1.850,
            "n_cables_per_girder": 3,
            "strands_per_cable": 12,
        },
    },
    "hisar_18m_tbeam": {
        "id": "hisar_18m_tbeam",
        "title": "Hisar 18m 2-Lane RCC T-Beam & Deck Slab Bridge (Zone III)",
        "badge": "RCC T-Beam Grillage",
        "summary": "L_eff=18.0m single span, 3 M35 RCC T-girders @ 2.8m c/c (D=1.65m, bw=0.40m), 220mm deck, Zone III",
        "project_name": "Hisar 18m RCC T-Beam Canal Bridge",
        "P": _make_p(
            total=18.0,
            spans=1,
            H=6.5,
            river=True,
            scour=2.5,
            type="tbeam",
            cont=False,
            lanes=2,
            foot=0,
            dAuto=False,
            Dman=1.65,
            soil="medium",
            zone=3,
            imp=1.0,
            fckG=35,
            fckD=35,
            fckS=35,
        ),
        "overrides": {
            "nG": 3,
            "girder_spacing_m": 2.80,
            "deck_width_m": 8.50,
            "cw_width_m": 7.50,
            "ds_m": 0.220,
            "D_girder_m": 1.650,
            "bw_m": 0.400,
        },
    },
    "river_2x18m_tbeam": {
        "id": "river_2x18m_tbeam",
        "title": "Two-Span 2x18.0m (36m) RCC Bulb T-Girder River Bridge on Piles (Zone IV)",
        "badge": "3D + Civil NX Benchmark",
        "summary": "2 x 18.0m simply supported spans, 3 Bulb T-Girders @ 2.8m c/c (D=1.65m), Twin Ø1200 Pier + Bored Piles",
        "project_name": "2x18m RCC Bulb T-Girder River Bridge",
        "P": _make_p(
            total=36.0,
            spans=2,
            H=7.5,
            river=True,
            scour=4.3,
            type="tbeam",
            cont=False,
            lanes=2,
            foot=0,
            dAuto=False,
            Dman=1.65,
            soil="medium",
            zone=4,
            imp=1.2,
            pier="multi",
            found="pile12",
            fckG=35,
            fckD=35,
            fckS=35,
        ),
        "overrides": {
            "nG": 3,
            "girder_spacing_m": 2.80,
            "deck_width_m": 8.50,
            "cw_width_m": 7.50,
            "ds_m": 0.220,
            "D_girder_m": 1.650,
            "bw_m": 0.400,
        },
    },
    "narwana_2x4m_boxb": {
        "id": "narwana_2x4m_boxb",
        "title": "2x4.0m x 3.0m RCC Double-Cell Box Bridge (Zone III)",
        "badge": "Closed Box + NSPR Soil Springs",
        "summary": "2 cells x 4.0m clear width x 3.0m height, 450mm M35 slabs/walls, 0.60m earth cushion, Winkler NSPR springs",
        "project_name": "2x4.0m Double-Cell RCC Box Bridge",
        "P": _make_p(
            total=9.35,
            spans=2,
            H=4.5,
            river=True,
            scour=1.2,
            type="boxb",
            cont=False,
            lanes=2,
            foot=0,
            dAuto=True,
            soil="medium",
            zone=3,
            imp=1.0,
            fckG=35,
            fckD=35,
            fckS=35,
            boxH=3.0,
            cover=0.6,
        ),
        "overrides": {
            "n_cells": 2,
            "cell_width_m": 4.0,
            "cell_height_m": 3.0,
            "ts_m": 0.45,
            "tw_m": 0.45,
            "tb_m": 0.45,
            "cover_m": 0.60,
            "deck_width_m": 8.50,
        },
    },
    "expressway_45m_sbox": {
        "id": "expressway_45m_sbox",
        "title": "Expressway 45m Composite Steel Box/Tub Girder (Zone IV)",
        "badge": "Steel Tub Composite",
        "summary": "L_eff=45.0m single span, 2 E350 trapezoidal steel tub girders (D=2.10m) + 250mm M40 deck slab",
        "project_name": "Expressway 45m Composite Steel Tub Bridge",
        "P": _make_p(
            total=45.0,
            spans=1,
            H=10.0,
            river=False,
            scour=2.0,
            type="sbox",
            cont=False,
            lanes=2,
            foot=0,
            dAuto=False,
            Dman=2.35,
            soil="dense",
            zone=4,
            imp=1.2,
            fckG=40,
            fckD=40,
            fckS=35,
        ),
        "overrides": {
            "nG": 2,
            "girder_spacing_m": 4.25,
            "deck_width_m": 8.50,
            "cw_width_m": 7.50,
            "ds_m": 0.250,
            "D_steel_m": 2.100,
        },
    },
    "river_60m_truss": {
        "id": "river_60m_truss",
        "title": "60m Steel Warren Through-Truss Bridge (Zone IV)",
        "badge": "3D Steel Truss (IRC:24)",
        "summary": "60.0m single span, 10 panels @ 6.0m, 7.5m deep Warren through-truss with stringer-crossbeam deck",
        "project_name": "River 60m Steel Warren Through-Truss Bridge",
        "P": _make_p(
            total=60.0,
            spans=1,
            H=9.0,
            river=True,
            scour=5.0,
            type="truss",
            cont=False,
            lanes=2,
            foot=0,
            dAuto=False,
            Dman=7.5,
            soil="dense",
            zone=4,
            imp=1.2,
            tsub="warren",
            tdeck="through",
            fckG=35,
            fckD=35,
            fckS=35,
        ),
        "overrides": {
            "L_eff_m": 60.0,
            "n_panels": 10,
            "truss_h_m": 7.5,
            "truss_bt_m": 8.9,
            "deck_width_m": 8.50,
            "cw_width_m": 7.50,
            "ds_m": 0.220,
        },
    },
}
