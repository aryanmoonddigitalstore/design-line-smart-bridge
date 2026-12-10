# KB-01: Indian IRC Bridge Type & Sizing Decision Matrix

## 1. Superstructure Selection Matrix (All 12 Bridge Types)

| Code | Bridge Type | Economic Span (m) | Typical L/D Ratio | Min Concrete / Steel | Skew Limit (deg) | Primary Governing Code |
|---|---|---|---|---|---|---|
| `slab` | RCC Solid Slab | 6 – 12 | 12 – 15 | M30 / Fe500D | 0 – 45 | IRC:112-2020 |
| `boxb` | Multi-Cell RCC Box Culvert | 2 – 8 (per cell) | 10 – 12 | M30 / Fe500D | 0 – 35 | IRC:112-2020, IRC:SP:13-2022 |
| `tbeam` | RCC T-Beam & Slab | 12 – 24 | 11 – 14 | M35 / Fe500D | 0 – 30 | IRC:112-2020 |
| `splate` | Composite Steel Plate Girder | 20 – 45 | 16 – 20 | M40 / E350 | 0 – 35 | IRC:22-2015, IRC:24-2010 |
| `psci` | PSC I-Girder Composite | 25 – 45 | 16 – 19 | M45–M50 / 1860 MPa | 0 – 30 | IRC:112-2020 |
| `sbox` | Composite Steel Box/Tub | 35 – 70 | 20 – 25 | M40 / E350 | 0 – 30 | IRC:22-2015, IRC:24-2010 |
| `box` | PSC Box Girder (1/2 Cell) | 35 – 120 | 18 – 22 (const), 16–35 (haunch) | M45–M60 / 1860 MPa | 0 – 25 | IRC:112-2020 |
| `truss` | Steel Truss (Warren/Pratt/Howe) | 45 – 100 | 7 – 10 | M40 deck / E350 | 0 – 15 | IRC:24-2010, IRC:22-2015 |
| `arch` | Bowstring / Tied Arch | 50 – 150 | Rise f = L/5 to L/6 | M40 deck / E350 | 0 – 10 | IRC:24-2010, IRC:22-2015 |
| `extra` | Extradosed Bridge | 100 – 200 | L/30 – L/40 (deck), H_p = L/8–L/12 | M55–M60 / 1860 MPa | 0 – 5 | IRC:112-2020, fib/SETRA |
| `cs` | Cable-Stayed Bridge | 150 – 500 | L/60 – L/100 (deck), H_p = L/4.5–L/5.5 | M50–M60 / E350 / 1860 MPa | 0 | IRC:112-2020, IRC:SP:114 |
| `susp` | Suspension Bridge | 300 – 1200 | Sag f = L/9 to L/11 | E350 / 1860 MPa | 0 | IRC:24-2010, IRC:6-2017 |

## 2. Hydraulic Clearance & Scour Rules (IRC:5-2015 & IRC:78-2014)

### Vertical Clearance Above Affluxed HFL (IRC:5-2015 Cl. 106.8.2)
| Design Discharge Q (m³/s) | Min Vertical Clearance (mm) | Notes |
|---|---|---|
| Up to 0.3 | 150 | Culverts / minor drains |
| > 0.3 to 3.0 | 450 | Minor culverts |
| > 3.0 to 30.0 | 600 | Small streams |
| > 30.0 to 300 | 900 | Minor/Medium bridges |
| > 300 to 3000 | 1200 | Major bridges |
| Above 3000 | 1500 | Major rivers (verify navigational clearance if IWAI) |

### Lacey Mean & Maximum Scour Depth (IRC:78-2014 Cl. 703.2–703.3)
- Mean scour depth: `d_sm = 1.34 * (D_b^2 / K_sf)^(1/3)` where `D_b = Q_design / L_eff` (discharge per meter width) and `K_sf = 1.76 * sqrt(d_50_mm)` (silt factor).
- Design discharge for foundation scour = `1.30 * Q_design` (30% increase per IRC:78 Cl. 703.1.1 for catchments <= 5000 km², stepping down to 10% for > 25000 km²).
- Maximum Scour Depth below HFL: `2.0 * d_sm` around piers; `1.27 * d_sm` at abutments with approach embankment protection.

## 3. Foundation Selection Matrix (IRC:78-2014 & IS:2911)

### Decision Criteria
- **Open Footing (`open`)**: Use when hard stratum/rock (SBC >= 250 kPa, SPT N >= 30) is within 3.0 m below max scour RL (non-erodible rock: minimum 0.6 m embedment into sound rock; erodible soil: min 2.0 m below MSL).
- **Raft Foundation (`raft`)**: Use for box culverts (`boxb`) or wide spill-through abutments on moderate soil (SBC 120–250 kPa) with negligible scour.
- **Bored Cast-in-Situ Piles (`pile10`/`12`/`15`/`20`)**: Default for deep alluvium, liquefiable upper strata, or high scour (MSL > 4 m below bed). Socket minimum `1.0*D` to `2.0*D` into sound rock (RQD >= 50%) or extend to dense sand/stiff clay per IS:2911 Pt-1 Sec-2.
- **Well Foundation (`well`)**: Preferred for major alluvial rivers with `d_sm > 10 m`, high flood velocity `V > 3.5 m/s`, and boulder/cobble strata where piling is impractical. Minimum grip length below MSL = `1/3` of max scour depth (IRC:78 Cl. 705.2).

## 4. Approach Retaining Wall Auto-Selection (IRC:SP:102-2014)
- `H_approach = FRL - NGL <= 2.5 m`: Earth embankment with 1V:2H pitching (`None`).
- `2.5 m < H_approach <= 5.5 m`: RCC Cantilever Retaining Wall (or Counterfort if > 6 m) where right-of-way is restricted.
- `H_approach > 5.5 m` (up to 15+ m): Reinforced Earth (RE) Wall per IRC:SP:102-2014 with precast fascia panels, geogrid/metallic strips, and granular backfill (phi >= 30 deg).
