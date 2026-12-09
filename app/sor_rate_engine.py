"""Structured Multi-State & Jammu SOR Rate Engine backed by SQLite Knowledge Base (v6.31.0 — K-102).

Capabilities:
  1. Seeds comprehensive Jammu & Kashmir PW(R&B) Jammu SOR (`jk_jammu_sor_2022_24`), Haryana HSR Ch. 27
     (`haryana_hsr_ch27`), and MoRTH 5th Rev. Reference (`morth_standard_2025`) directly into `kb_sor_items`.
  2. Automatically extracts structured `(item_code, description, unit, rate_inr, chapter)` entries whenever
     a user uploads ANY State SOR Excel (.xlsx/.xlsm), CSV/TSV, Word (.docx), PDF, or Markdown/Text file into
     the Knowledge Base — giving user-uploaded official departmental SOR rates HIGHEST priority!
  3. Provides exact, deterministic rate lookup tools (`lookup_sor_rate`, `list_sor_schedules`,
     `get_bridge_rate_card`) usable by BOTH the Dedicated Report & Estimate AI and Main Bridge AI so AI
     NEVER invents or hallucinates unit rates.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import openpyxl

from app.app_paths import KB_DATA_DIR, KB_DB_PATH, ensure_runtime_dirs

_UNIT_CANON = {
    "cum": "cum", "m3": "cum", "cu.m": "cum", "cu.m.": "cum", "cbm": "cum", "cubic meter": "cum", "cubic metre": "cum",
    "sqm": "sqm", "m2": "sqm", "sq.m": "sqm", "sq.m.": "sqm", "square meter": "sqm",
    "mt": "MT", "tonne": "MT", "tonnes": "MT", "t": "MT", "metric tonne": "MT", "quintal": "Qtl", "qtl": "Qtl",
    "kg": "kg", "kgs": "kg",
    "rm": "rm", "rmt": "rm", "m": "rm", "meter": "rm", "metre": "rm", "running meter": "rm",
    "no": "Nos", "nos": "Nos", "no.": "Nos", "nos.": "Nos", "each": "Nos", "unit": "Nos", "set": "Set",
    "ls": "LS", "l.s.": "LS", "lump sum": "LS", "job": "LS", "ha": "Ha",
}

# ---------------------------------------------------------------------------
# Built-in Seeded Schedules (Jammu PW(R&B) JKSOR Default + Haryana HSR + MoRTH)
# ---------------------------------------------------------------------------
_JK_JAMMU_SOR_ITEMS: list[dict[str, Any]] = [
    {"item_code": "JKSOR-11.01", "chapter": "Ch.11 Foundation Earthwork", "bridge_key": "excav_soil", "description": "Earthwork in excavation for bridge foundations in ordinary/alluvial soil up to 3.0m depth incl. shoring & dewatering", "unit": "cum", "rate_inr": 345.0, "morth_ref": "MoRTH Cl. 304"},
    {"item_code": "JKSOR-11.02", "chapter": "Ch.11 Foundation Earthwork", "bridge_key": "excav_hard_soil", "description": "Earthwork in excavation for bridge foundations in hard soil / boulder-mixed strata (3m–6m depth) incl. dewatering", "unit": "cum", "rate_inr": 585.0, "morth_ref": "MoRTH Cl. 304"},
    {"item_code": "JKSOR-11.03", "chapter": "Ch.11 Foundation Earthwork", "bridge_key": "excav_soft_rock", "description": "Excavation for bridge foundations in ordinary / weathered rock (mechanical / chiselling)", "unit": "cum", "rate_inr": 1120.0, "morth_ref": "MoRTH Cl. 304"},
    {"item_code": "JKSOR-11.04", "chapter": "Ch.11 Foundation Earthwork", "bridge_key": "excav_hard_rock", "description": "Excavation for bridge foundations in hard rock by controlled blasting / hydraulic rock breaker", "unit": "cum", "rate_inr": 1890.0, "morth_ref": "MoRTH Cl. 304"},
    {"item_code": "JKSOR-11.05", "chapter": "Ch.11 Backfill & Protection", "bridge_key": "backfill", "description": "Granular sandy / gravel backfilling behind abutments, return walls & wing walls in 150mm compacted layers (φ>=35°)", "unit": "cum", "rate_inr": 1380.0, "morth_ref": "MoRTH Cl. 305 / IRC:78"},
    {"item_code": "JKSOR-11.06", "chapter": "Ch.11 Backfill & Protection", "bridge_key": "filter_media", "description": "Providing and laying 600mm thick graded stone aggregate filter media behind abutments & return walls (IRC:78 App. 6)", "unit": "cum", "rate_inr": 2450.0, "morth_ref": "MoRTH Cl. 2504"},
    {"item_code": "JKSOR-11.07", "chapter": "Ch.11 Backfill & Protection", "bridge_key": "pitching", "description": "Boulder pitching / gabion slope protection (1:1.5) & river scour apron around abutments and approaches", "unit": "cum", "rate_inr": 2980.0, "morth_ref": "MoRTH Cl. 2504"},
    {"item_code": "JKSOR-11.10", "chapter": "Ch.11 Foundation Concrete", "bridge_key": "pcc_m15", "description": "Plain Cement Concrete M15 grade levelling course (100–150mm thick) under open foundations, pile caps & approach slabs", "unit": "cum", "rate_inr": 6450.0, "morth_ref": "MoRTH Cl. 1700"},
    {"item_code": "JKSOR-11.11", "chapter": "Ch.11 Foundation Concrete", "bridge_key": "rcc_fnd_m25", "description": "RCC M25 grade in open foundations / raft footings complete with formwork & curing (excl. reinforcement)", "unit": "cum", "rate_inr": 8150.0, "morth_ref": "MoRTH Cl. 2100"},
    {"item_code": "JKSOR-11.12", "chapter": "Ch.11 Foundation Concrete", "bridge_key": "rcc_fnd_m30", "description": "RCC M30 grade in open foundations / pile caps / raft complete with formwork & curing (excl. reinforcement)", "unit": "cum", "rate_inr": 8520.0, "morth_ref": "MoRTH Cl. 2100"},
    {"item_code": "JKSOR-11.13", "chapter": "Ch.11 Foundation Concrete", "bridge_key": "rcc_fnd_m35", "description": "RCC M35 grade in open foundations / pile caps / raft complete with formwork & curing (excl. reinforcement)", "unit": "cum", "rate_inr": 8950.0, "morth_ref": "MoRTH Cl. 2100"},
    {"item_code": "JKSOR-11.14", "chapter": "Ch.11 Foundation Concrete", "bridge_key": "rcc_fnd_m40", "description": "RCC M40 grade in heavy foundations / pile caps (severe exposure) complete with formwork & curing (excl. reinforcement)", "unit": "cum", "rate_inr": 9380.0, "morth_ref": "MoRTH Cl. 2100"},
    {"item_code": "JKSOR-11.15", "chapter": "Ch.11 Bored Piles & Wells", "bridge_key": "pile_1000", "description": "Bored cast-in-situ RCC piles Ø1000 mm in M35 grade concrete using rotary rig & tremie pour (excl. steel cage)", "unit": "rm", "rate_inr": 14200.0, "morth_ref": "MoRTH Cl. 1100"},
    {"item_code": "JKSOR-11.16", "chapter": "Ch.11 Bored Piles & Wells", "bridge_key": "pile_1200", "description": "Bored cast-in-situ RCC piles Ø1200 mm in M35 grade concrete using rotary rig & tremie pour (excl. steel cage)", "unit": "rm", "rate_inr": 18800.0, "morth_ref": "MoRTH Cl. 1100"},
    {"item_code": "JKSOR-11.17", "chapter": "Ch.11 Bored Piles & Wells", "bridge_key": "pile_1500", "description": "Bored cast-in-situ RCC piles Ø1500 mm in M35 grade concrete using rotary rig & tremie pour (excl. steel cage)", "unit": "rm", "rate_inr": 26500.0, "morth_ref": "MoRTH Cl. 1100"},
    {"item_code": "JKSOR-11.18", "chapter": "Ch.11 Bored Piles & Wells", "bridge_key": "pile_liner", "description": "Permanent MS casing liner (6–8mm thick) for bored piles in boulder/scour zone incl. welding & driving", "unit": "MT", "rate_inr": 96500.0, "morth_ref": "MoRTH Cl. 1100"},
    {"item_code": "JKSOR-11.19", "chapter": "Ch.11 Bored Piles & Wells", "bridge_key": "well_caisson", "description": "Well foundation RCC M35 in curb, steining, bottom plug & well cap incl. sinking in soil/boulder strata", "unit": "cum", "rate_inr": 11450.0, "morth_ref": "MoRTH Cl. 1200"},
    {"item_code": "JKSOR-11.20", "chapter": "Ch.11 Bored Piles & Wells", "bridge_key": "pile_test", "description": "Low-Strain Pile Integrity Testing (PIT) & Initial Pile Load Test (2.5x safe load) per IS:2911 Part 4", "unit": "Nos", "rate_inr": 185000.0, "morth_ref": "MoRTH Cl. 1117"},
    {"item_code": "JKSOR-11.25", "chapter": "Ch.11 Substructure", "bridge_key": "rcc_sub_m30", "description": "RCC M30 grade in bridge substructure (pier shafts, abutment stem, cap, dirt wall & return walls) incl. shuttering (excl. steel)", "unit": "cum", "rate_inr": 8850.0, "morth_ref": "MoRTH Cl. 2200"},
    {"item_code": "JKSOR-11.26", "chapter": "Ch.11 Substructure", "bridge_key": "rcc_sub_m35", "description": "RCC M35 grade in bridge substructure (pier shafts, pier caps, abutment stem, cap, dirt wall & return walls) incl. staging (excl. steel)", "unit": "cum", "rate_inr": 9280.0, "morth_ref": "MoRTH Cl. 2200"},
    {"item_code": "JKSOR-11.27", "chapter": "Ch.11 Substructure", "bridge_key": "rcc_sub_m40", "description": "RCC M40 grade in high-exposure bridge substructure, bearing pedestals & seismic stoppers complete (excl. steel)", "unit": "cum", "rate_inr": 9850.0, "morth_ref": "MoRTH Cl. 2200"},
    {"item_code": "JKSOR-11.28", "chapter": "Ch.11 Substructure", "bridge_key": "weep_hole", "description": "Providing & fixing Ø100 mm PVC weep holes @ 1.0m c/c staggered in abutments & return walls with geotextile filter", "unit": "rm", "rate_inr": 420.0, "morth_ref": "MoRTH Cl. 2206"},
    {"item_code": "JKSOR-11.30", "chapter": "Ch.11 Superstructure", "bridge_key": "rcc_super_m35", "description": "RCC M35 grade in superstructure (solid slab, T-beam girder, deck slab & diaphragms) incl. staging & shuttering (excl. steel)", "unit": "cum", "rate_inr": 10450.0, "morth_ref": "MoRTH Cl. 2300"},
    {"item_code": "JKSOR-11.31", "chapter": "Ch.11 Superstructure", "bridge_key": "rcc_super_m40", "description": "RCC M40 grade in cast-in-situ deck slab, diaphragms & composite slab incl. shuttering & staging (excl. steel)", "unit": "cum", "rate_inr": 10980.0, "morth_ref": "MoRTH Cl. 2300"},
    {"item_code": "JKSOR-11.32", "chapter": "Ch.11 Superstructure", "bridge_key": "psc_m45", "description": "PSC M45 grade in precast / cast-in-situ PSC I-girders / box girders incl. steel formwork, curing & launching (excl. steel & cables)", "unit": "cum", "rate_inr": 13200.0, "morth_ref": "MoRTH Cl. 1800/2300"},
    {"item_code": "JKSOR-11.33", "chapter": "Ch.11 Superstructure", "bridge_key": "psc_m50", "description": "PSC M50 grade in long-span (35–50m) PSC I-girders / box girders incl. precision formwork, curing & launching (excl. steel & cables)", "unit": "cum", "rate_inr": 14150.0, "morth_ref": "MoRTH Cl. 1800/2300"},
    {"item_code": "JKSOR-11.34", "chapter": "Ch.11 Superstructure", "bridge_key": "psc_m55", "description": "PSC M55 grade in extradosed / cable-stayed / long-span segmental box girders (excl. steel & cables)", "unit": "cum", "rate_inr": 15200.0, "morth_ref": "MoRTH Cl. 1800/2300"},
    {"item_code": "JKSOR-11.40", "chapter": "Ch.3 Steel & Reinforcement", "bridge_key": "rebar_hysd", "description": "Supplying, cutting, bending, fitting & placing HYSD/TMT Fe500D/Fe550D reinforcement bars (IS:1786) incl. binding wire", "unit": "MT", "rate_inr": 84500.0, "morth_ref": "MoRTH Cl. 1600"},
    {"item_code": "JKSOR-11.41", "chapter": "Ch.3 Steel & Reinforcement", "bridge_key": "pt_strands", "description": "High Tensile Low-Relaxation 7-Ply 15.2mm LRPC Prestressing Strands (1860 MPa, IS:14268) complete with HDPE ducts, anchorages, stressing & grouting", "unit": "MT", "rate_inr": 192000.0, "morth_ref": "MoRTH Cl. 1800"},
    {"item_code": "JKSOR-11.42", "chapter": "Ch.3 Steel & Reinforcement", "bridge_key": "steel_struct", "description": "Structural Steel IS:2062 E350BR/E250BR fabrication, SAW welding, NDT, epoxy painting & erection incl. HSFG bolts & shear studs", "unit": "MT", "rate_inr": 138500.0, "morth_ref": "MoRTH Cl. 1900"},
    {"item_code": "JKSOR-11.51", "chapter": "Ch.11 Bearings & Joints", "bridge_key": "brg_elastomeric", "description": "Supplying, testing & fixing Elastomeric Bearings conforming to IRC:83 (Part II) complete on epoxy mortar pad", "unit": "Nos", "rate_inr": 42500.0, "morth_ref": "MoRTH Cl. 2005"},
    {"item_code": "JKSOR-11.52", "chapter": "Ch.11 Bearings & Joints", "bridge_key": "brg_pot_spherical", "description": "Supplying, testing & fixing POT-PTFE / Spherical Bearings (Fixed, Guided & Free Sliding, 150–400T class) per IRC:83 Part III", "unit": "Nos", "rate_inr": 185000.0, "morth_ref": "MoRTH Cl. 2006"},
    {"item_code": "JKSOR-11.53", "chapter": "Ch.11 Bearings & Joints", "bridge_key": "exp_joint", "description": "Supplying & fixing Strip Seal Elastomeric Expansion Joint (up to 80mm movement) conforming to IRC:SP:69", "unit": "rm", "rate_inr": 16800.0, "morth_ref": "MoRTH Cl. 2607"},
    {"item_code": "JKSOR-11.54", "chapter": "Ch.11 Appurtenances", "bridge_key": "crash_barrier", "description": "RCC M40 grade IRC:5 New Jersey Crash Barrier incl. steel shuttering, curing & expansion gaps (excl. main steel)", "unit": "rm", "rate_inr": 5850.0, "morth_ref": "MoRTH Cl. 811"},
    {"item_code": "JKSOR-11.55", "chapter": "Ch.11 Appurtenances", "bridge_key": "wearing_coat", "description": "65mm thick Composite Wearing Coat (25mm Mastic Asphalt + 40mm Bituminous Concrete) with tack coat over bridge deck", "unit": "sqm", "rate_inr": 1680.0, "morth_ref": "MoRTH Cl. 2702"},
    {"item_code": "JKSOR-11.56", "chapter": "Ch.11 Appurtenances", "bridge_key": "waterproofing", "description": "4.5mm thick APP Torch-On / Polymeric Waterproofing Membrane over shot-blasted bridge deck slab", "unit": "sqm", "rate_inr": 690.0, "morth_ref": "MoRTH Cl. 2702"},
    {"item_code": "JKSOR-11.57", "chapter": "Ch.11 Appurtenances", "bridge_key": "drain_spout", "description": "Ø100 mm CI/GI Drainage Spouts with removable grating trap & downspout pipe per MoRTH Cl. 2705", "unit": "Nos", "rate_inr": 3450.0, "morth_ref": "MoRTH Cl. 2705"},
    {"item_code": "JKSOR-11.58", "chapter": "Ch.11 Approaches & Tests", "bridge_key": "approach_slab", "description": "RCC M30 grade Approach Slab (3.5m long x 300mm thick) over 150mm M15 PCC levelling course (excl. steel)", "unit": "cum", "rate_inr": 9150.0, "morth_ref": "MoRTH Cl. 2704"},
    {"item_code": "JKSOR-11.59", "chapter": "Ch.11 Approaches & Tests", "bridge_key": "load_test", "description": "Full-Scale Bridge Superstructure Proof Load Test (IRC:SP:51-2015) incl. instrumentation, loading trucks & report", "unit": "Nos", "rate_inr": 485000.0, "morth_ref": "IRC:SP:51"},
    {"item_code": "JKSOR-11.60", "chapter": "Ch.11 Approaches & Tests", "bridge_key": "road_furniture", "description": "Bridge Name Board, Reflective Studs, Chevrons, Thermoplastic Road Marking & Approach Safety Furniture", "unit": "LS", "rate_inr": 165000.0, "morth_ref": "MoRTH Cl. 800"},
]

_HARYANA_HSR_ITEMS: list[dict[str, Any]] = [
    {"item_code": "HSR-4.14(1)", "chapter": "Ch.4 Earthwork", "bridge_key": "excav_soil", "description": "Earth work in excavation by mechanical / manual means in foundation trenches in ordinary soil", "unit": "cum", "rate_inr": 145.0, "morth_ref": "HSR Ch.4"},
    {"item_code": "HSR-4.32", "chapter": "Ch.4 Earthwork", "bridge_key": "backfill", "description": "Filling available excavated earth / granular soil in trenches & behind abutments in compacted layers", "unit": "cum", "rate_inr": 890.0, "morth_ref": "HSR Ch.4"},
    {"item_code": "HSR-15.8(1)", "chapter": "Ch.15 Foundation", "bridge_key": "pcc_m15", "description": "Plain Cement Concrete M15 grade levelling course in open foundation complete", "unit": "cum", "rate_inr": 5480.0, "morth_ref": "HSR Ch.15"},
    {"item_code": "HSR-15.8(5.2)", "chapter": "Ch.15 Foundation", "bridge_key": "rcc_fnd_m35", "description": "Reinforced Cement Concrete M35 grade in Open Foundation / Pile Cap complete (excl. steel)", "unit": "cum", "rate_inr": 7650.0, "morth_ref": "HSR Ch.15"},
    {"item_code": "HSR-15.45", "chapter": "Ch.15 Foundation", "bridge_key": "rebar_hysd", "description": "Supplying, fitting and placing uncoated HYSD bar reinforcement Fe500D/Fe550D complete", "unit": "MT", "rate_inr": 74500.0, "morth_ref": "HSR Ch.15/27"},
    {"item_code": "HSR-27.10(1.1)", "chapter": "Ch.27 Bridges", "bridge_key": "rcc_sub_m35", "description": "RCC M35 grade in bridge sub-structure (piers, abutments, caps & dirt wall) complete (excl. steel)", "unit": "cum", "rate_inr": 8150.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.28(1.1)", "chapter": "Ch.27 Bridges", "bridge_key": "rcc_super_m40", "description": "Furnishing and placing RCC M40 grade in bridge superstructure incl. formwork & staging (excl. steel)", "unit": "cum", "rate_inr": 9450.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.32", "chapter": "Ch.27 Bridges", "bridge_key": "psc_m45", "description": "PSC M45/M50 grade in precast / cast-in-situ girders incl. shuttering & launching (excl. steel/cables)", "unit": "cum", "rate_inr": 11900.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.39", "chapter": "Ch.27 Bridges", "bridge_key": "pt_strands", "description": "High Tensile LRPC Strands (1860 MPa) with HDPE sheathing, anchorages, stressing & grouting", "unit": "MT", "rate_inr": 178000.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.40", "chapter": "Ch.27 Bridges", "bridge_key": "wearing_coat", "description": "Providing and laying 65mm wearing coat (Mastic Asphalt + BC / M30 CC) over bridge deck", "unit": "sqm", "rate_inr": 1480.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.45", "chapter": "Ch.27 Bridges", "bridge_key": "approach_slab", "description": "RCC M30 approach slab complete with formwork over M15 levelling course", "unit": "cum", "rate_inr": 8650.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.48", "chapter": "Ch.27 Bridges", "bridge_key": "brg_elastomeric", "description": "Elastomeric Bearings per IRC:83 Part II complete", "unit": "Nos", "rate_inr": 38500.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.49", "chapter": "Ch.27 Bridges", "bridge_key": "brg_pot_spherical", "description": "POT-PTFE / Spherical Bearings per IRC:83 Part III complete", "unit": "Nos", "rate_inr": 168000.0, "morth_ref": "HSR Ch.27"},
    {"item_code": "HSR-27.51", "chapter": "Ch.27 Bridges", "bridge_key": "exp_joint", "description": "Strip Seal Expansion Joint (80mm movement) per IRC:SP:69", "unit": "rm", "rate_inr": 15200.0, "morth_ref": "HSR Ch.27"},
]

_GMDA_HSR_FOB_ITEMS: list[dict[str, Any]] = [
    {"item_code": "HSR-15.1(i)", "chapter": "Ch.15 Foundation", "bridge_key": "excav_soil", "description": "Earth work in excavation of foundation of structures up to 3.0m depth incl. setting out & dressing (GMDA Verified BOQ)", "unit": "cum", "rate_inr": 79.0, "morth_ref": "MoRTH Cl. 304 / HSR"},
    {"item_code": "HSR-15.8.1", "chapter": "Ch.15 Foundation", "bridge_key": "pcc_m15", "description": "PCC Grade M15 in Open Foundation complete as per Drawing & MoRTH Cl. 1500, 1700 & 2100 (GMDA HSR 15.8.1)", "unit": "cum", "rate_inr": 3785.0, "morth_ref": "MoRTH Cl. 1700 / HSR 15.8.1"},
    {"item_code": "HSR-15.8.8.2", "chapter": "Ch.15 Foundation", "bridge_key": "rcc_fnd_m35", "description": "RCC Grade M35 in Open Foundation (Footings, Pedestals, Plinth Beams & Pits) complete per MoRTH Cl. 1500, 1700 & 2100 (GMDA HSR 15.8.8.2)", "unit": "cum", "rate_inr": 4042.0, "morth_ref": "MoRTH Cl. 2100 / HSR 15.8.8.2"},
    {"item_code": "HSR-15.45-GMDA", "chapter": "Ch.15 Foundation", "bridge_key": "rebar_hysd", "description": "Supplying, fitting & placing uncoated HYSD bar reinforcement Fe500/Fe500D in Foundation per MoRTH Cl. 1600 (GMDA HSR 15.45)", "unit": "MT", "rate_inr": 64781.0, "morth_ref": "MoRTH Cl. 1600 / HSR 15.45"},
    {"item_code": "HSR-27.28-M35", "chapter": "Ch.27 Superstructure", "bridge_key": "rcc_super_m35", "description": "RCC Grade M35 in Superstructure with Batching Plant, Transit Mixer & Concrete Pump per MoRTH Cl. 1500, 1700 & 2200 (GMDA HSR)", "unit": "cum", "rate_inr": 4910.0, "morth_ref": "MoRTH Cl. 2200 / HSR"},
    {"item_code": "HSR-27.38", "chapter": "Ch.27 Superstructure", "bridge_key": "rebar_super_hysd", "description": "Supplying, fitting & placing uncoated HYSD bar reinforcement in Superstructure per MoRTH Cl. 1600 (GMDA HSR 27.38)", "unit": "MT", "rate_inr": 62283.0, "morth_ref": "MoRTH Cl. 1600 / HSR 27.38"},
    {"item_code": "HSR-27.43", "chapter": "Ch.27 Appurtenances", "bridge_key": "ms_railing", "description": "Providing, fitting & fixing Mild Steel Railing complete as per drawing & MoRTH Specification (GMDA HSR 27.43)", "unit": "rm", "rate_inr": 2971.0, "morth_ref": "MoRTH Cl. 2703 / HSR 27.43"},
    {"item_code": "GMDA-FOB-SS350CR", "chapter": "GMDA FOB Steel", "bridge_key": "steel_struct", "description": "Stainless Steel Fabricated Sections/Structures (IRS 350CR, 350 MPa) incl. SHS/CHS trusses, columns, base plates, welding & erection", "unit": "MT", "rate_inr": 313000.0, "morth_ref": "IRS 350CR / IS:800"},
    {"item_code": "GMDA-FOB-SS350CR-KG", "chapter": "GMDA FOB Steel", "bridge_key": "fob_ss350cr_kg", "description": "Stainless Steel Fabricated Sections/Structures (IRS 350CR, 350 MPa) per kg (GMDA Verified FOB BOQ)", "unit": "kg", "rate_inr": 313.0, "morth_ref": "IRS 350CR / IS:800"},
    {"item_code": "GMDA-FOB-CHEQ6", "chapter": "GMDA FOB Deck", "bridge_key": "fob_chequered_plate", "description": "6mm thick Hot Rolled Annealed & Pickled SS Grade 409M Chequered Plate Flooring (IS:6911:2017)", "unit": "kg", "rate_inr": 215.0, "morth_ref": "IS:6911:2017"},
    {"item_code": "GMDA-FOB-ROOF", "chapter": "GMDA FOB Canopy", "bridge_key": "fob_arch_roof", "description": "Self-supported arch-shaped Galvalume/Zincalume steel sheet roofing 1.00mm BMT (1.075mm TCT) complete on FOB & stairs", "unit": "sqm", "rate_inr": 1276.0, "morth_ref": "GMDA FOB Spec"},
    {"item_code": "GMDA-FOB-SS304-RM", "chapter": "GMDA FOB Railing", "bridge_key": "fob_ss304_railing", "description": "Stainless Steel Grade 304 Tubular Railing (hollow tubes, channels, plates, buffing & polishing complete)", "unit": "rm", "rate_inr": 15823.96, "morth_ref": "GMDA FOB Spec"},
    {"item_code": "GMDA-FOB-KOTA", "chapter": "GMDA FOB Flooring", "bridge_key": "fob_kota_floor", "description": "Kota stone slab flooring over 20mm thick mortar base incl. rubbing & polishing", "unit": "sqm", "rate_inr": 790.0, "morth_ref": "HSR / DSR"},
    {"item_code": "GMDA-FOB-BRICK", "chapter": "GMDA FOB Masonry", "bridge_key": "fob_brickwork", "description": "Common burnt clay non-modular brick work Class 7.5 in CM 1:4 above plinth level", "unit": "cum", "rate_inr": 3642.94, "morth_ref": "HSR / DSR"},
    {"item_code": "GMDA-FOB-ESC", "chapter": "GMDA FOB MEP", "bridge_key": "fob_escalator", "description": "Design, manufacture, supply, installation, testing & commissioning of Heavy Duty 1000mm Step Width Escalator", "unit": "Nos", "rate_inr": 2500000.0, "morth_ref": "GMDA FOB MEP Spec"},
]

_SEED_SCHEDULES = [
    {
        "sor_id": "jk_jammu_sor_2022_24",
        "sor_name": "J&K PW(R&B) Jammu SOR (2022/2024 Bridge Ref.)",
        "state": "Jammu & Kashmir (Jammu)",
        "edition": "JKSOR-2022/2024",
        "items": _JK_JAMMU_SOR_ITEMS,
    },
    {
        "sor_id": "haryana_hsr_ch27",
        "sor_name": "Haryana PWD HSR (Ch. 4/15/27 Bridges)",
        "state": "Haryana",
        "edition": "HSR-2021/2024",
        "items": _HARYANA_HSR_ITEMS,
    },
    {
        "sor_id": "haryana_hsr_gmda_2024",
        "sor_name": "Haryana HSR & GMDA Gurugram FOB/Bridge SOR (July 2024 Verified)",
        "state": "Haryana (GMDA Gurugram)",
        "edition": "HSR/GMDA-2024",
        "items": _GMDA_HSR_FOB_ITEMS,
    },
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _conn() -> sqlite3.Connection:
    ensure_runtime_dirs()
    KB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(KB_DB_PATH), timeout=30.0, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def ensure_sor_schema_and_seed(force: bool = False) -> None:
    """Create `kb_sor_items` table inside `kb_index.sqlite` and seed Jammu SOR + Haryana HSR cleanly."""
    c = _conn()
    try:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS kb_sor_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sor_id TEXT NOT NULL,
                sor_name TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT '',
                edition TEXT NOT NULL DEFAULT '',
                chapter TEXT NOT NULL DEFAULT '',
                item_code TEXT NOT NULL,
                description TEXT NOT NULL,
                unit TEXT NOT NULL,
                rate_inr REAL NOT NULL,
                bridge_key TEXT NOT NULL DEFAULT '',
                morth_ref TEXT NOT NULL DEFAULT '',
                source_doc_id TEXT NOT NULL DEFAULT '',
                is_user_uploaded INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                UNIQUE(sor_id, item_code)
            );
            CREATE INDEX IF NOT EXISTS idx_sor_id ON kb_sor_items(sor_id);
            CREATE INDEX IF NOT EXISTS idx_sor_bkey ON kb_sor_items(bridge_key);
            CREATE INDEX IF NOT EXISTS idx_sor_code ON kb_sor_items(item_code);
            """
        )
        now = _utc_now()
        for sched in _SEED_SCHEDULES:
            cnt = c.execute("SELECT COUNT(*) FROM kb_sor_items WHERE sor_id = ? AND is_user_uploaded = 0", (sched["sor_id"],)).fetchone()[0]
            if not force and cnt >= len(sched["items"]):
                continue
            for it in sched["items"]:
                c.execute(
                    """
                    INSERT INTO kb_sor_items
                      (sor_id, sor_name, state, edition, chapter, item_code, description, unit, rate_inr, bridge_key, morth_ref, source_doc_id, is_user_uploaded, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    ON CONFLICT(sor_id, item_code) DO UPDATE SET
                      sor_name=excluded.sor_name, state=excluded.state, edition=excluded.edition,
                      chapter=excluded.chapter, description=excluded.description, unit=excluded.unit,
                      rate_inr=CASE WHEN kb_sor_items.is_user_uploaded=1 THEN kb_sor_items.rate_inr ELSE excluded.rate_inr END,
                      bridge_key=excluded.bridge_key, morth_ref=excluded.morth_ref, updated_at=excluded.updated_at
                    """,
                    (
                        sched["sor_id"],
                        sched["sor_name"],
                        sched["state"],
                        sched["edition"],
                        it.get("chapter", ""),
                        it["item_code"],
                        it["description"],
                        it["unit"],
                        float(it["rate_inr"]),
                        it.get("bridge_key", ""),
                        it.get("morth_ref", ""),
                        "seed_jk_jammu_sor_bridge_rates" if sched["sor_id"].startswith("jk_") else "seed_haryana_hsr",
                        now,
                    ),
                )
        c.commit()
    finally:
        c.close()


def _canon_unit(u: str) -> str:
    low = re.sub(r"\s+", " ", str(u or "").strip().lower())
    return _UNIT_CANON.get(low, str(u or "").strip() or "Unit")


def _infer_bridge_key(desc: str, unit: str) -> str:
    d = (desc or "").lower()
    u = (unit or "").lower()
    is_conc_item = (u == "cum") or ("concrete" in d and not any(k in d for k in ("strand", "tendon", "ht wire", "high tensile", "lrpc", "cable")))
    if not is_conc_item and any(k in d for k in ("lrpc", "strand", "high tensile", "ht wire", "tendon", "prestressing steel", "prestressing cable")):
        return "pt_strands"
    if not is_conc_item and "prestress" in d and u in ("mt", "kg"):
        return "pt_strands"
    if not is_conc_item and any(k in d for k in ("structural steel", "plate girder", "e350", "e250", "steel truss", "shear stud", "fabrication")):
        return "steel_struct"
    if not is_conc_item and any(k in d for k in ("reinforcement", "hysd", "tmt", "fe500", "fe550", "fe415", "steel bar")):
        return "rebar_hysd"
    if any(k in d for k in ("spherical bearing", "pot-ptfe", "pot ptfe", "pot bearing")):
        return "brg_pot_spherical"
    if "elastomeric" in d and "bearing" in d:
        return "brg_elastomeric"
    if "expansion joint" in d or "strip seal" in d:
        return "exp_joint"
    if "crash barrier" in d or "new jersey" in d or "parapet" in d:
        return "crash_barrier"
    if "wearing coat" in d or "mastic asphalt" in d or "bituminous concrete" in d:
        return "wearing_coat"
    if "waterproof" in d or "membrane" in d:
        return "waterproofing"
    if "drainage spout" in d or "drain spout" in d:
        return "drain_spout"
    if "weep hole" in d:
        return "weep_hole"
    if "approach slab" in d:
        return "approach_slab"
    if "filter media" in d:
        return "filter_media"
    if "backfill" in d or "back fill" in d or "filling available" in d:
        return "backfill"
    if "pitching" in d or "gabion" in d or "apron" in d:
        return "pitching"
    if "load test" in d and "pile" in d:
        return "pile_test"
    if "load test" in d:
        return "load_test"
    if "bored" in d and "pile" in d:
        if "1500" in d or "1.5" in d:
            return "pile_1500"
        if "1200" in d or "1.2" in d:
            return "pile_1200"
        return "pile_1000"
    if "well" in d and any(k in d for k in ("steining", "curb", "caisson", "sinking")):
        return "well_caisson"
    if "excavation" in d or "earthwork" in d or "earth work" in d:
        if "hard rock" in d or "blasting" in d:
            return "excav_hard_rock"
        if "soft rock" in d or "ordinary rock" in d or "weathered rock" in d:
            return "excav_soft_rock"
        if "hard soil" in d or "boulder" in d:
            return "excav_hard_soil"
        return "excav_soil"
    if ("pcc" in d or "plain cement concrete" in d or "levelling course" in d) and ("m15" in d or "m-15" in d or "m10" in d or "1:4:8" in d or "1:3:6" in d):
        return "pcc_m15"
    if "psc" in d or "prestressed" in d:
        if "m55" in d or "m-55" in d:
            return "psc_m55"
        if "m50" in d or "m-50" in d:
            return "psc_m50"
        return "psc_m45"
    if "super-structure" in d or "superstructure" in d or "deck slab" in d or "girder" in d:
        return "rcc_super_m40" if ("m40" in d or "m-40" in d) else "rcc_super_m35"
    if "sub-structure" in d or "substructure" in d or "pier" in d or "abutment" in d:
        if "m40" in d or "m-40" in d:
            return "rcc_sub_m40"
        return "rcc_sub_m30" if ("m30" in d or "m-30" in d) else "rcc_sub_m35"
    if "foundation" in d or "footing" in d or "pile cap" in d or "raft" in d:
        if "m40" in d or "m-40" in d:
            return "rcc_fnd_m40"
        if "m30" in d or "m-30" in d:
            return "rcc_fnd_m30"
        if "m25" in d or "m-25" in d:
            return "rcc_fnd_m25"
        return "rcc_fnd_m35"
    if u in ("cum",) and "m35" in d:
        return "rcc_sub_m35"
    if u in ("cum",) and "m40" in d:
        return "rcc_super_m40"
    return ""


def _parse_float(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if (math.isnan(v) or math.isinf(v)) else float(v)
    s = str(v).strip().replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "")
    m = re.search(r"\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except Exception:
        return None


def _extract_sor_rows_from_tabular(rows: list[list[Any]], default_chapter: str = "") -> list[dict[str, Any]]:
    """Detect (Item Code, Description, Unit, Rate) columns from any Excel/CSV/Word SOR table."""
    if len(rows) < 2:
        return []
    header_idx = -1
    i_code = i_desc = i_unit = i_rate = -1
    for r_i, row in enumerate(rows[:15]):
        norm = [re.sub(r"[^a-z0-9]+", "_", str(c or "").strip().lower()).strip("_") for c in row]
        r_rate = next((i for i, h in enumerate(norm) if any(k in h for k in ("rate", "rs", "inr", "price", "cost")) and "amount" not in h), -1)
        r_desc = next((i for i, h in enumerate(norm) if any(k in h for k in ("desc", "particular", "item_of_work", "work", "name", "specification"))), -1)
        if r_rate >= 0 and r_desc >= 0:
            header_idx = r_i
            i_rate = r_rate
            i_desc = r_desc
            i_code = next((i for i, h in enumerate(norm) if i != i_desc and any(k in h for k in ("code", "item_no", "sor", "hsr", "dsr", "ref", "sr", "sl"))), 0 if r_desc > 0 else -1)
            i_unit = next((i for i, h in enumerate(norm) if any(k in h for k in ("unit", "uom", "per"))), -1)
            break

    if header_idx < 0:
        return []

    out: list[dict[str, Any]] = []
    cur_ch = default_chapter
    seq = 1
    for row in rows[header_idx + 1 :]:
        vals = [str(c or "").strip() for c in row]
        if not any(vals):
            continue
        desc = vals[i_desc] if i_desc < len(vals) else ""
        rate = _parse_float(row[i_rate] if i_rate < len(row) else None)
        if not desc or rate is None or rate <= 0:
            # Might be a chapter subheading row
            if desc and len(desc) < 110 and (rate is None or rate == 0):
                if any(k in desc.lower() for k in ("chapter", "part ", "section", "foundation", "substructure", "superstructure", "earthwork", "concrete", "steel", "bridge")):
                    cur_ch = desc[:70]
            continue
        code = vals[i_code] if (i_code >= 0 and i_code < len(vals) and vals[i_code]) else f"ITEM-{seq:03d}"
        seq += 1
        unit = _canon_unit(vals[i_unit] if (i_unit >= 0 and i_unit < len(vals)) else "Unit")
        out.append({
            "item_code": code[:42],
            "chapter": cur_ch[:70],
            "description": desc[:420],
            "unit": unit[:16],
            "rate_inr": round(rate, 2),
            "bridge_key": _infer_bridge_key(desc, unit),
            "morth_ref": "",
        })
    return out


def _extract_sor_rows_from_text(text: str, default_chapter: str = "") -> list[dict[str, Any]]:
    """Extract SOR rows from pipe tables or line-based PDF/MD/TXT SOR schedules."""
    out: list[dict[str, Any]] = []
    cur_ch = default_chapter
    # 1. Markdown pipe tables
    lines = (text or "").splitlines()
    for ln in lines:
        s = ln.strip()
        if s.startswith("#"):
            cur_ch = s.lstrip("#").strip()[:70]
            continue
        if "|" in s and not re.match(r"^\|?[\s:\-|]+\|?$", s):
            parts = [p.strip() for p in s.strip("|").split("|")]
            if len(parts) >= 4:
                rate = _parse_float(parts[3])
                if rate is not None and rate > 0 and len(parts[1]) >= 6:
                    code = parts[0][:42]
                    if code.lower() not in ("item code", "sr", "code", "s.no"):
                        unit = _canon_unit(parts[2])
                        out.append({
                            "item_code": code,
                            "chapter": cur_ch,
                            "description": parts[1][:420],
                            "unit": unit,
                            "rate_inr": round(rate, 2),
                            "bridge_key": _infer_bridge_key(parts[1], unit),
                            "morth_ref": parts[4][:40] if len(parts) >= 5 else "",
                        })
                        continue
        # 2. Freeform PDF line: "11.12  RCC M35 grade ...   cum   8950.00"
        m = re.match(
            r"^([A-Za-z]{0,8}[-.]?\d{1,3}(?:[.\-]\d{1,3}){0,3}(?:\([a-z0-9.]+\))?)\s+(.{12,260}?)\s+(cum|sqm|rm|rmt|mt|tonne|kg|nos\.?|no\.?|each|ls|ha|m3|m2|m)\s+(?:rs\.?\s*|₹\s*)?(\d[\d,]*(?:\.\d{1,2})?)\s*$",
            s,
            re.I,
        )
        if m:
            rate = _parse_float(m.group(4))
            if rate is not None and rate > 0:
                unit = _canon_unit(m.group(3))
                out.append({
                    "item_code": m.group(1)[:42],
                    "chapter": cur_ch,
                    "description": m.group(2).strip()[:420],
                    "unit": unit,
                    "rate_inr": round(rate, 2),
                    "bridge_key": _infer_bridge_key(m.group(2), unit),
                    "morth_ref": "",
                })
    return out


def import_sor_file_to_kb(
    filename: str,
    raw: bytes,
    *,
    sor_name: str = "",
    state: str = "Jammu & Kashmir",
    edition: str = "User Official SOR",
    source_doc_id: str = "",
) -> dict[str, Any]:
    """Parse ANY uploaded SOR file (Excel/CSV/DOCX/PDF/MD/TXT) and store structured items into `kb_sor_items`."""
    ensure_sor_schema_and_seed(False)
    ext = Path(filename or "sor.xlsx").suffix.lower()
    stem = Path(filename or "sor").stem
    clean_name = sor_name.strip() or f"Official SOR — {stem}"
    sor_id = "user_sor_" + re.sub(r"[^a-z0-9]+", "_", clean_name.lower()).strip("_")[:40]
    extracted: list[dict[str, Any]] = []

    if ext in (".xlsx", ".xlsm"):
        wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
        try:
            for sn in wb.sheetnames[:25]:
                ws = wb[sn]
                rows = [list(r) for r in ws.iter_rows(values_only=True, max_row=2500)]
                extracted.extend(_extract_sor_rows_from_tabular(rows, default_chapter=sn))
        finally:
            wb.close()
    elif ext in (".csv", ".tsv"):
        txt = raw.decode("utf-8-sig", errors="replace")
        delim = "\t" if ext == ".tsv" else ","
        rows = list(csv.reader(io.StringIO(txt), delimiter=delim))
        extracted.extend(_extract_sor_rows_from_tabular(rows, default_chapter=stem))
    elif ext == ".docx":
        import docx

        d = docx.Document(io.BytesIO(raw))
        for ti, tb in enumerate(d.tables[:40], 1):
            rows = [[c.text.strip().replace("\n", " ") for c in r.cells] for r in tb.rows]
            extracted.extend(_extract_sor_rows_from_tabular(rows, default_chapter=f"Table {ti}"))
        if not extracted:
            txt = "\n".join(p.text for p in d.paragraphs)
            extracted.extend(_extract_sor_rows_from_text(txt, default_chapter=stem))
    elif ext == ".pdf":
        try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
            import pymupdf as fitz
        except ImportError:
            import fitz

        doc = fitz.open(stream=raw, filetype="pdf")
        try:
            parts = [(doc[i].get_text("text") or "") for i in range(min(len(doc), 150))]
        finally:
            doc.close()
        extracted.extend(_extract_sor_rows_from_text("\n".join(parts), default_chapter=stem))
    else:
        txt = raw.decode("utf-8", errors="replace")
        extracted.extend(_extract_sor_rows_from_text(txt, default_chapter=stem))

    if not extracted:
        return {"ok": True, "sor_id": sor_id, "sor_name": clean_name, "items_imported": 0, "note": "No structured rate table rows detected; text still searchable via KB FTS."}

    now = _utc_now()
    c = _conn()
    try:
        saved = 0
        seen_codes: set[str] = set()
        for it in extracted:
            code = it["item_code"]
            if code in seen_codes:
                code = f"{code}_{saved + 1}"
            seen_codes.add(code)
            c.execute(
                """
                INSERT INTO kb_sor_items
                  (sor_id, sor_name, state, edition, chapter, item_code, description, unit, rate_inr, bridge_key, morth_ref, source_doc_id, is_user_uploaded, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(sor_id, item_code) DO UPDATE SET
                  sor_name=excluded.sor_name, state=excluded.state, edition=excluded.edition,
                  chapter=excluded.chapter, description=excluded.description, unit=excluded.unit,
                  rate_inr=excluded.rate_inr, bridge_key=excluded.bridge_key, morth_ref=excluded.morth_ref,
                  source_doc_id=excluded.source_doc_id, is_user_uploaded=1, updated_at=excluded.updated_at
                """,
                (
                    sor_id, clean_name, state, edition, it["chapter"], code, it["description"],
                    it["unit"], float(it["rate_inr"]), it.get("bridge_key", ""), it.get("morth_ref", ""),
                    source_doc_id, now,
                ),
            )
            saved += 1
        c.commit()
    finally:
        c.close()

    return {"ok": True, "sor_id": sor_id, "sor_name": clean_name, "state": state, "edition": edition, "items_imported": saved}


def list_sor_schedules() -> list[dict[str, Any]]:
    """List all SOR schedules currently indexed in the Knowledge Base (user-uploaded official SORs first)."""
    ensure_sor_schema_and_seed(False)
    c = _conn()
    try:
        rows = c.execute(
            """
            SELECT sor_id, sor_name, state, edition, MAX(is_user_uploaded) AS is_user_uploaded,
                   COUNT(*) AS item_count, MAX(updated_at) AS updated_at
            FROM kb_sor_items
            GROUP BY sor_id
            ORDER BY is_user_uploaded DESC, CASE WHEN sor_id = 'jk_jammu_sor_2022_24' THEN 0 ELSE 1 END, sor_name ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        c.close()


def lookup_sor_rate(
    query: str = "",
    *,
    sor_id: str = "",
    bridge_key: str = "",
    unit_hint: str = "",
    top_k: int = 12,
) -> dict[str, Any]:
    """Search exact SOR rates in the Knowledge Base (user-uploaded official SORs prioritized over Jammu SOR / HSR)."""
    ensure_sor_schema_and_seed(False)
    q = str(query or "").strip()
    bk = str(bridge_key or "").strip().lower()
    sid = str(sor_id or "").strip()
    u_hint = _canon_unit(unit_hint).lower() if unit_hint else ""
    top_k = max(1, min(40, int(top_k or 12)))

    c = _conn()
    try:
        sql = "SELECT * FROM kb_sor_items WHERE 1=1"
        params: list[Any] = []
        if sid:
            sql += " AND sor_id = ?"
            params.append(sid)
        if bk:
            sql += " AND bridge_key = ?"
            params.append(bk)
        rows = [dict(r) for r in c.execute(sql, params).fetchall()]
    finally:
        c.close()

    if not q and not bk:
        rows.sort(key=lambda r: (-int(r.get("is_user_uploaded") or 0), 0 if r["sor_id"] == "jk_jammu_sor_2022_24" else 1, r["item_code"]))
        return {"ok": True, "query": q, "sor_id": sid or "all", "count": len(rows[:top_k]), "items": rows[:top_k]}

    q_low = q.lower()
    q_toks = [t for t in re.findall(r"[a-z0-9]+", q_low) if len(t) >= 2]

    scored: list[tuple[float, dict[str, Any]]] = []
    for r in rows:
        code_l = str(r["item_code"]).lower()
        desc_l = str(r["description"]).lower()
        ch_l = str(r["chapter"]).lower()
        bk_l = str(r["bridge_key"]).lower()
        unit_l = str(r["unit"]).lower()

        score = 0.0
        if bk and bk_l == bk:
            score += 20.0
        if q_low and q_low == code_l:
            score += 30.0
        elif q_low and q_low in code_l:
            score += 14.0
        if q_low and q_low in desc_l:
            score += 10.0
        if q_toks:
            hits = sum(1 for t in q_toks if (t in desc_l or t in code_l or t in ch_l or t in bk_l))
            if hits == 0 and not bk:
                continue
            score += hits * 3.0 + (4.0 * hits / len(q_toks))
        if u_hint and unit_l == u_hint:
            score += 2.0
        # Priority boost: user-uploaded official SOR > Jammu SOR > other seed SORs
        if int(r.get("is_user_uploaded") or 0) == 1:
            score += 3.5
        elif r["sor_id"] == "jk_jammu_sor_2022_24":
            score += 1.5
        scored.append((round(score, 3), r))

    scored.sort(key=lambda x: (-x[0], x[1]["item_code"]))
    hits_out = [{**item, "match_score": sc} for sc, item in scored[:top_k]]

    # Also check general KB FTS documents if query mentions custom rate terms not in kb_sor_items
    kb_rate_snippets: list[dict[str, Any]] = []
    if q and len(hits_out) < 3:
        try:
            from app import kb_index

            for h in kb_index.search(q, top_k=4):
                txt = str(h.get("content") or "")
                if any(k in txt.lower() for k in ("rate", "sor", "rs", "₹", "cum", "mt")):
                    kb_rate_snippets.append({
                        "doc_id": h["doc_id"],
                        "title": h["title"],
                        "section": h.get("section_heading", ""),
                        "excerpt": txt[:420],
                    })
        except Exception:
            pass

    return {
        "ok": True,
        "query": q,
        "sor_id": sid or "all",
        "count": len(hits_out),
        "items": hits_out,
        "kb_text_rate_matches": kb_rate_snippets[:3],
    }


def get_bridge_rate_card(
    sor_id: str = "jk_jammu_sor_2022_24",
    *,
    rate_overrides: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Return complete resolved Bridge Rate Card for Estimate & Report Engine with exact SOR item codes & rates."""
    ensure_sor_schema_and_seed(False)
    scheds = list_sor_schedules()
    valid_ids = {s["sor_id"] for s in scheds}
    active_sor = sor_id if sor_id in valid_ids else "jk_jammu_sor_2022_24"

    c = _conn()
    try:
        # Base fallback: Jammu SOR (has all 40+ bridge keys)
        base_rows = [dict(r) for r in c.execute("SELECT * FROM kb_sor_items WHERE sor_id = ?", ("jk_jammu_sor_2022_24",)).fetchall()]
        sel_rows = [dict(r) for r in c.execute("SELECT * FROM kb_sor_items WHERE sor_id = ?", (active_sor,)).fetchall()] if active_sor != "jk_jammu_sor_2022_24" else base_rows
    finally:
        c.close()

    by_key: dict[str, dict[str, Any]] = {}
    for r in base_rows:
        if r.get("bridge_key"):
            by_key[r["bridge_key"]] = dict(r)
    for r in sel_rows:
        if r.get("bridge_key"):
            by_key[r["bridge_key"]] = dict(r)

    if isinstance(rate_overrides, dict):
        for k, v in rate_overrides.items():
            fv = _parse_float(v)
            if fv is not None and fv > 0 and k in by_key:
                by_key[k] = {**by_key[k], "rate_inr": round(fv, 2), "item_code": f"{by_key[k]['item_code']} (Ov)"}

    sched_meta = next((s for s in scheds if s["sor_id"] == active_sor), scheds[0] if scheds else {"sor_id": active_sor, "sor_name": "J&K PW(R&B) Jammu SOR"})
    return {
        "ok": True,
        "sor_id": active_sor,
        "sor_name": sched_meta.get("sor_name", "J&K PW(R&B) Jammu SOR"),
        "state": sched_meta.get("state", "Jammu & Kashmir (Jammu)"),
        "edition": sched_meta.get("edition", "JKSOR-2022/2024"),
        "is_user_uploaded": bool(sched_meta.get("is_user_uploaded")),
        "rates_by_key": by_key,
    }
