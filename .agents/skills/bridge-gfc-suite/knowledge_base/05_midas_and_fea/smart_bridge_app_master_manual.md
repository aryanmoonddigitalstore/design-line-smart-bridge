# Design Line Smart Bridge Studio v4.0 — Master App & Engineering Manual

## 1. Studio Overview & Three-Stage Workflow
Design Line Smart Bridge v4.0 runs an integrated private civil-engineering consultancy workflow across three stages:
- **Stage 1 (Survey-Driven SETU & PSC Detailed Concept):** Evaluates 12 IRC highway bridge types across Crossing topography, Hydraulics, Approaches, Deck geometry, Borehole geotechnical logs, Substructure/Foundations/Bearings, Materials/Exposure, and MIDAS Smart Defaults.
- **Stage 2 (Live Silent MIDAS Civil NX v9.7.5 Open REST API):** Builds full 3D FE models in KN/M/KJ/C units, runs static/moving/modal/seismic/construction-stage analysis, extracts `/post/TABLE` checks, refines failing sections automatically, and exports `.mcb`/`.mct`.
- **Stage 3 (Manual MIDAS CIM V210 + CAD INFRA-DESIGN V210):** Generates verified IFC4 solids (`bad_geo=0`), official CIM CSV user sections, alignment CSV/LandXML, 1:1 mm DXFs, Params & BOQ Excel, and optional APPLOAD LISP helpers for manual CAD sheet assembly.

## 2. Stage-1 Six Input Sections & MIDAS Smart Defaults
### 2.1 Crossing (Simple Flat Bed vs Survey Profile Chainage–RL)
- **Simple Mode:** Rapid sizing from total length `8–400 m`, `1–12` spans (`Equal` or `Custom, span by span`), longitudinal profile (`Level`, `Constant grade %`, `Approach inclined`), deck height `H`, and `River` (scour depth) vs `Dry gap`.
- **Survey Profile Mode:** Chainage vs GL/Bed RL vs Proposed FRL cross-section + Hydraulics (`HFL`, `LWL`, `Discharge Q`, `Silt factor f`, `Flood velocity V`, `Afflux`).
  - Automatic IRC:5 minimum vertical clearance: `0.60 m` (`Q <= 30`), `0.90 m` (`30 < Q <= 300`), `1.20 m` (`300 < Q <= 3000`), `1.50 m` (`Q > 3000`), or `5.50 m` for dry road crossings.
  - Lacey regime width `Lw = 4.8 * sqrt(Q)` and normal scour `d_sm = 1.34 * (q^2 / f)^(1/3)`, pier max scour `2.0 * d_sm` below HFL.

### 2.2 Approach Retaining Walls
- Supports `None`, `RCC Cantilever` (economical up to ~6.5–7.0 m), and `RE Wall (IRC:SP:102)` (up to ~12 m).
- When Survey Profile includes left/right approach chainages (`FRL - GL > 1.5 m`), computes approach fill heights and offers 1-click Survey Wall Auto-Suggestion.

### 2.3 Deck & Live Load
- **12 Superstructure Types:** `slab` (4–12 m), `tbeam` (10–25 m), `psci` (24–45 m), `box` (35–100 m), `splate` (20–70 m), `sbox` (40–150 m), `truss` (30–150 m), `boxb` (3–14 m per cell, max 8 cells), plus long-span `cs`, `extra`, `susp`, `arch`.
- **Skew Angle (`0°–45°`):** Effective skewed span scales as `L / cos(theta)`, increasing girder demand, obtuse-corner shear warnings above `15°`, expansion joint length, and abutment width.
- **IRC Live Load Class:** `std` (Class A + 70R), `heavy` (Class A + 70R + Special Vehicle SV 385 t), or `rural` (Class A only).
- Footpath live load (`4 kN/m²`, IRC:6) applies when footpaths `> 0`.

### 2.4 Ground, Borehole Log & Seismic
- **Simple Stratum** (`rock`, `dense`, `medium`, `soft`) + custom overrides (`sbcOv`, `phiOv`, `cOv`).
- **Borehole Log Mode:** Multi-layer depth strata (`From–To m`, soil/rock description, `SPT N`, unit weight `gamma`, `phi`, `c`, `SBC`, `RQD %`, `GWT` depth) driving foundation bearing/pile friction, liquefaction risk flag (`SPT N < 15` saturated sand/silt within top 15 m below GWT), open/raft buoyancy, Seismic Zone `II–V`, Importance `1.0 / 1.2`, and Basic Wind Speed `Vb` (`33–50 m/s`).

### 2.5 Substructure, Bearings & Materials
- **Piers:** Multi-column circular, Single column, Hammerhead, Solid wall.
- **Abutments:** Cantilever/Solid Wall, Spill-through (open columns), Counterfort.
- **Separate Pier & Abutment Foundations:** Select `Auto` (cheapest passing among Open, Raft, Ø1.0/1.2/1.5/2.0 m Piles, Well) or specify distinct foundations for Piers and Abutments.
- **Bearings (IRC:83):** `Auto`, `Elastomeric`, `POT-PTFE`, or `Spherical`.
- **Approach Slabs:** Standard `2 × 3.5 m × 300 mm` RCC over `150 mm` M15 PCC included by default.
- **Materials & Exposure (IRC:112 Table 14.2):** `M25–M60` concrete, `Fe500D / Fe550D` rebar, `E250 / E350` structural steel; enforces minimum concrete grade by Exposure (`Moderate`, `Severe`, `Very Severe`, `Extreme`).

### 2.6 Five MIDAS Smart Defaults
- Span End Overhang (`c/c EJ - c/c Bearing` / 2, default `0.60 m`), Bearing Restraint Scheme (`Auto / Elastomeric Spring / Fixed Centre Pier`), Uniform Thermal Range (`±20°C`), Intermediate Diaphragms (`0=Auto`), Deck Slab thickness / Wearing Coat (`65 mm`) / Pedestal+Bearing Height (`0.55 m`), Horizontal Curve Radius `R` & Crossfall/Superelevation (`2.5%`).

## 3. Sample Inputs, Universal Upload & Tabs 1–8
- **Without AI (100% Deterministic):** Download 6-sheet Excel template (`Sample Excel Input`) or CSV (`Chainage_m, Natural_GL_or_Bed_RL_m, Proposed_FRL_m`), fill completely OR partially, and click `Upload Survey / Input`.
- **With AI (DeepSeek Server-Side):** Upload any PDF/DOCX/TXT/CSV geotechnical, hydraulic, survey, or SOR document inside Toolbar or Bottom-Right Expert AI Chat; AI extracts fields into Stage-1 schema cleanly without inventing values.
- **Decision Tabs:** `Checks` (+ Hydraulics, Skew, Exposure, Borehole, Pro P–M plot), `Loads` (+ Footpath LL, Buoyancy, Stage-2 markers), `Foundation` (Pier vs Abutment buttons + Founding RL schedule + Pro plan/section), `Fix it` (guardrailed optimizer testing span increase/decrease, FRL, depth goals, exposure grades, separate foundations), `Design summary` (+ Support Levels Schedule & 1-click `Send to PSC detailed`), `Cost` (Approach Slab + M55/M60 + Rate Analysis), `Rates` (SOR reference + reset fix), `Compare A/B` (preserved).

## 4. Autonomous Expert AI (Bottom-Right Copilot)
- Uses server-side DeepSeek AI + SQLite FTS5 Knowledge Base + live app state.
- Supports **Find Best Bridge & Dimensions** multi-option sweep testing candidate bridge types, span counts, depth goals, and foundations under Hydraulic Clearance & Exposure rules, ranking passing solutions by `(fails, warnings, cost)` and applying the winner with 1-click alternatives.
