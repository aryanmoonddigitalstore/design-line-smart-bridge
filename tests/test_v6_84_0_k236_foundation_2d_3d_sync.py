"""Regression & parity tests for v6.84.0 (K-236):
Complete Foundation & Substructure Synchronization across Stage-1 2D/3D,
Pure 3D CAD DXF, 3D->2D Projected GAD, Standard 2D GAD, Component 2D CAD,
Native 3D Rebar Cages, and Dual Steel Decision Engine.
"""

from __future__ import annotations

from pathlib import Path
import ezdxf


def _extract_pile_cylinders(dxf_path: Path) -> list[dict[str, float]]:
    """Inspect CONC_PILES MESH entities in a Pure 3D DXF and return center, diameter, and Z bounds."""
    doc = ezdxf.readfile(str(dxf_path))
    cyls: list[dict[str, float]] = []
    for m in doc.modelspace().query('MESH[layer=="CONC_PILES"]'):
        with m.edit_data() as md:
            vs = list(md.vertices)
        if not vs:
            continue
        xs = [float(v[0]) for v in vs]
        ys = [float(v[1]) for v in vs]
        zs = [float(v[2]) for v in vs]
        cyls.append({
            "cx": 0.5 * (min(xs) + max(xs)),
            "cy": 0.5 * (min(ys) + max(ys)),
            "dx": max(xs) - min(xs),
            "dy": max(ys) - min(ys),
            "z_min": min(zs),
            "z_max": max(zs),
            "height": max(zs) - min(zs),
        })
    return cyls


def test_k236_pile15_pier_and_pile10_abut_full_stack_parity(tmp_path: Path) -> None:
    """Changing Pier to pile15 (pfN=8, pfLen=24) & Abutment to pile10 (afN=6, afLen=16) MUST sync 1:1 across every engine."""
    from app.component_shape_settings import resolve_live_foundation_dims
    from app.parametric_gfc_context import extract_unified_gfc_context
    from app.components.universal_standard_gad_parametric import build_standard_gad_spec
    from app.components.pile_pier_parametric import build_pile_pier_spec
    from app.components.pile_abutment_parametric import build_pile_abutment_spec
    from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf
    from app.bridge_3d_raw_views_exporter import export_3d_to_2d_formatted_gad
    from app.bar_steel_decision_engine import _resolve_active_bridge_targets

    P = {
        "type": "psci",
        "spans": 2,
        "total": 60.0,
        "W": 12.0,
        "pier": "wall",
        "foundPier": "pile15",
        "foundAbut": "pile10",
        "pfN": 8,
        "pfLen": 24.0,
        "afN": 6,
        "afLen": 16.0,
        "river": True,
        "FRL": 108.0,
        "HFL": 103.0,
        "GL": 98.0,
    }

    # 1. Canonical Foundation Resolver
    pf = resolve_live_foundation_dims(app_P=P, is_abut=False)
    af = resolve_live_foundation_dims(app_P=P, is_abut=True)
    assert pf["kind"] == "pile" and pf["pile_dia_mm"] == 1500.0
    assert pf["n_long"] == 2 and pf["n_trans"] == 4 and pf["n_total"] == 8
    assert pf["pile_len_mm"] == 24000.0
    assert af["kind"] == "pile" and af["pile_dia_mm"] == 1000.0
    assert af["n_long"] == 2 and af["n_trans"] == 3 and af["n_total"] == 6
    assert af["pile_len_mm"] == 16000.0

    # 2. Unified GFC Context
    ctx = extract_unified_gfc_context({"P": P}, skip_live_rebar_eval=True)
    assert ctx.pier_found_kind == "pile" and ctx.pier_pile_dia_mm == 1500.0
    assert ctx.pier_pile_n_long == 2 and ctx.pier_pile_n_trans == 4
    assert ctx.pier_pile_len_mm == 24000.0
    assert ctx.pier_pile_pitch_long_mm == 4500.0
    assert ctx.abut_found_kind == "pile" and ctx.abut_pile_dia_mm == 1000.0
    assert ctx.abut_pile_n_long == 2 and ctx.abut_pile_n_trans == 3
    assert ctx.abut_pile_len_mm == 16000.0
    assert ctx.abut_pile_pitch_long_mm == 3000.0

    # 3. Standard Parametric 2D GAD
    gad_spec = build_standard_gad_spec(app_P=P)
    assert gad_spec["pier_pile_dia_mm"] == 1500
    assert gad_spec["abut_pile_dia_mm"] == 1000
    assert gad_spec["pier_pile_len_m"] == 24.0
    assert gad_spec["abut_pile_len_m"] == 16.0
    assert gad_spec["pier_pile_n_long"] == 2 and gad_spec["pier_pile_n_trans"] == 4
    assert gad_spec["abut_pile_n_long"] == 2 and gad_spec["abut_pile_n_trans"] == 3

    # 4. Component 2D CAD Specs (Pile Pier & Pile Abutment)
    pp_spec = build_pile_pier_spec(app_P=P)
    pa_spec = build_pile_abutment_spec(app_P=P)
    assert pp_spec["D_pile"] == 1500 and pp_spec["L_pile"] == 24000
    assert pp_spec["N_px"] == 2 and pp_spec["N_py"] == 4
    assert pa_spec["D_pile"] == 1000 and pa_spec["L_pile"] == 16000
    assert pa_spec["N_px"] == 2 and pa_spec["N_py"] == 3

    # 5. Pure 3D Bridge CAD DXF (Exact 3D Concrete Pile Count, Diameters, Pitches & Lengths!)
    res_3d = export_pure_3d_bridge_dxf({"P": P, "include_rebar": True}, out_dir=tmp_path)
    assert res_3d["ok"] is True and res_3d["audit_errors"] == 0
    cyls = _extract_pile_cylinders(Path(res_3d["dxf_path"]))
    # 1 Pier * 8 piles + 2 Abutments * 6 piles = 20 pile cylinders
    assert len(cyls) == 20
    pier_cyls = [c for c in cyls if 20000.0 < c["cx"] < 40000.0]
    abut_cyls = [c for c in cyls if c["cx"] < 10000.0 or c["cx"] > 50000.0]
    assert len(pier_cyls) == 8
    assert len(abut_cyls) == 12
    # Diameter = 1500 mm at Pier (segs=12 polygon width == 1500 mm), 1000 mm at Abutment
    assert abs(pier_cyls[0]["dx"] - 1500.0) < 40.0
    assert abs(abut_cyls[0]["dx"] - 1000.0) < 40.0
    # Height = pile_len + 100 mm embedment into pile cap
    assert abs(pier_cyls[0]["height"] - 24100.0) < 50.0
    assert abs(abut_cyls[0]["height"] - 16100.0) < 50.0
    # Exact longitudinal pitch at Pier = 4500 mm (3.0 * 1500), NOT old cap_w - 2*D = 3400 mm!
    pier_xs = sorted({round(c["cx"], 1) for c in pier_cyls})
    assert len(pier_xs) == 2 and abs((pier_xs[1] - pier_xs[0]) - 4500.0) < 30.0

    # 6. 3D -> 2D Projected GAD (builds cleanly with zero DXF audit errors)
    res_3d2d = export_3d_to_2d_formatted_gad({"P": P}, out_dir=tmp_path)
    assert res_3d2d["ok"] is True and int(res_3d2d.get("audit_errors", 0)) == 0

    # 7. Dual Steel Decision Engine targets Pier Pile Cap with exact live 1500 mm dia & 24000 mm length
    targets, _ = _resolve_active_bridge_targets({"P": P})
    fnd_targets = [t for t in targets if t[1] == "foundation"]
    assert len(fnd_targets) == 1
    assert fnd_targets[0][0] == "pile_cap"
    assert fnd_targets[0][2]["pileDia"] == 1500
    assert fnd_targets[0][2]["pileLen"] == 24000


def test_k236_mixed_open_pier_and_pile15_abutment_sync(tmp_path: Path) -> None:
    """Mixed Open Pier + Pile Ø1.5m Abutment must NEVER attach pile_pier cage or pier piles!"""
    from app.component_template_bundle import get_psc_complete_bridge_3d_rebar_cages
    from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf
    from app.bar_steel_decision_engine import _resolve_active_bridge_targets

    P = {
        "type": "psci",
        "spans": 2,
        "total": 60.0,
        "W": 12.0,
        "pier": "wall",
        "foundPier": "open",
        "foundAbut": "pile15",
        "afN": 8,
        "afLen": 18.0,
        "pfB": 5.5,
        "pfL": 11.5,
        "pfT": 1.6,
        "river": True,
        "FRL": 108.0,
        "GL": 98.0,
    }

    # Native 3D cages: NO pile_pier when pier is Open; Abutment IS AB-02+PF-01 with Ø1500!
    cages = get_psc_complete_bridge_3d_rebar_cages(app_P=P)
    assert cages["ok"] is True
    assert "pile_pier" not in cages["components"]
    ab_cage = cages["components"]["abutment"]
    assert ab_cage.get("abutment_engine") == "AB-02+PF-01"
    assert ab_cage["concrete_dims_mm"]["D_pile"] == 1500.0
    assert ab_cage["concrete_dims_mm"]["n_piles"] == 8

    # Pure 3D DXF: 0 pile cylinders at Pier (x ~ 30m), 16 pile cylinders across A1 + A2
    res_3d = export_pure_3d_bridge_dxf({"P": P, "include_rebar": True}, out_dir=tmp_path)
    assert res_3d["ok"] is True and res_3d["audit_errors"] == 0
    cyls = _extract_pile_cylinders(Path(res_3d["dxf_path"]))
    pier_cyls = [c for c in cyls if 20000.0 < c["cx"] < 40000.0]
    abut_cyls = [c for c in cyls if c["cx"] < 10000.0 or c["cx"] > 50000.0]
    assert len(pier_cyls) == 0
    assert len(abut_cyls) == 16
    assert abs(abut_cyls[0]["dx"] - 1500.0) < 40.0

    # Dual Steel Decision Engine picks open_footing for the multi-span bridge's open pier
    targets, _ = _resolve_active_bridge_targets({"P": P})
    fnd_targets = [t for t in targets if t[1] == "foundation"]
    assert fnd_targets[0][0] == "open_footing"
    assert fnd_targets[0][2]["ftX"] == 5500 and fnd_targets[0][2]["ftY"] == 11500 and fnd_targets[0][2]["ftD"] == 1600


def test_k236_multi_well_and_per_pier_depth_sync_in_3d_dxf(tmp_path: Path) -> None:
    """Twin wells (nW=2) and independent Per-Pier depths (P1 vs P2) MUST appear accurately in Pure 3D DXF."""
    from app.bridge_3d_pure_dxf_exporter import export_pure_3d_bridge_dxf

    # Case A: Twin Wells (nW=2, D=5.5m, Df=18m) on both Pier & Abutment
    P_well = {
        "type": "psci",
        "spans": 2,
        "total": 60.0,
        "W": 14.0,
        "pier": "wall",
        "foundPier": "well",
        "foundAbut": "well",
        "pfD": 5.5,
        "pfNW": 2,
        "pfDf": 18.0,
        "afD": 5.0,
        "afNW": 2,
        "afDf": 15.0,
        "river": True,
        "FRL": 110.0,
        "GL": 98.0,
    }
    res_w = export_pure_3d_bridge_dxf({"P": P_well, "include_rebar": True}, out_dir=tmp_path)
    assert res_w["ok"] is True and res_w["audit_errors"] == 0
    cyls_w = _extract_pile_cylinders(Path(res_w["dxf_path"]))
    # 1 Pier * 2 wells + 2 Abutments * 2 wells = 6 well cylinders
    assert len(cyls_w) == 6
    pier_wells = [c for c in cyls_w if 20000.0 < c["cx"] < 40000.0]
    abut_wells = [c for c in cyls_w if c["cx"] < 10000.0 or c["cx"] > 50000.0]
    assert len(pier_wells) == 2 and abs(pier_wells[0]["dx"] - 5500.0) < 120.0
    assert len(abut_wells) == 4 and abs(abut_wells[0]["dx"] - 5000.0) < 120.0

    # Case B: Per-Pier independent depths via geometry_3d (P1 pile_len=24m vs P2 pile_len=12m)
    P_pp = {
        "type": "tbeam",
        "spans": 3,
        "total": 60.0,
        "W": 12.0,
        "pier": "multi",
        "foundPier": "pile12",
        "foundAbut": "pile10",
        "FRL": 108.0,
        "GL": 100.0,
    }
    geo_pp = {
        "bridge_type": "tbeam",
        "num_spans": 3,
        "total_length_m": 60.0,
        "x0_chainage_m": 0.0,
        "deck": {"overall_width_m": 12.0, "carriageway_width_m": 11.0, "slab_thk_m": 0.22, "D_super_m": 1.65},
        "spans": [
            {"L_c2c_m": 20.0, "D_total_m": 1.65, "frl_start_m": 108.0, "frl_end_m": 108.0},
            {"L_c2c_m": 20.0, "D_total_m": 1.65, "frl_start_m": 108.0, "frl_end_m": 108.0},
            {"L_c2c_m": 20.0, "D_total_m": 1.65, "frl_start_m": 108.0, "frl_end_m": 108.0},
        ],
        "hydraulics_site": {"is_river": True, "hfl_rl_m": 104.0, "lowest_bed_rl_m": 100.0, "bank_gl_m": 101.0},
        "piers": [
            {
                "name": "P1", "chainage_m": 20.0, "pier_type": "multi", "n_cols": 3, "col_dia_m": 1.2,
                "gl_m": 100.0, "shaft_h_m": 5.0,
                "foundation": {
                    "kind": "pile", "Dp": 1.2, "n_long": 2, "n_trans": 3, "n_total": 6,
                    "pitch_long_m": 3.6, "pitch_trans_m": 3.6, "cap_w_long_m": 5.1, "cap_l_trans_m": 8.7,
                    "cap_h_m": 1.8, "cap_top_rl_m": 99.0, "pile_len_m": 24.0, "toe_rl_m": 73.2,
                },
            },
            {
                "name": "P2", "chainage_m": 40.0, "pier_type": "multi", "n_cols": 3, "col_dia_m": 1.2,
                "gl_m": 100.0, "shaft_h_m": 4.0,
                "foundation": {
                    "kind": "pile", "Dp": 1.2, "n_long": 2, "n_trans": 3, "n_total": 6,
                    "pitch_long_m": 3.6, "pitch_trans_m": 3.6, "cap_w_long_m": 5.1, "cap_l_trans_m": 8.7,
                    "cap_h_m": 1.8, "cap_top_rl_m": 100.0, "pile_len_m": 12.0, "toe_rl_m": 86.2,
                },
            },
        ],
        "abutments": [
            {
                "name": "A1", "chainage_m": 0.0, "abutment_type": "wall", "gl_m": 101.0,
                "foundation": {
                    "kind": "pile", "Dp": 1.0, "n_long": 2, "n_trans": 3, "n_total": 6,
                    "pitch_long_m": 3.0, "pitch_trans_m": 3.0, "cap_w_long_m": 4.3, "cap_l_trans_m": 7.3,
                    "cap_h_m": 1.5, "cap_top_rl_m": 101.0, "pile_len_m": 14.0, "toe_rl_m": 85.5,
                },
            },
            {
                "name": "A2", "chainage_m": 60.0, "abutment_type": "wall", "gl_m": 101.0,
                "foundation": {
                    "kind": "pile", "Dp": 1.0, "n_long": 2, "n_trans": 3, "n_total": 6,
                    "pitch_long_m": 3.0, "pitch_trans_m": 3.0, "cap_w_long_m": 4.3, "cap_l_trans_m": 7.3,
                    "cap_h_m": 1.5, "cap_top_rl_m": 101.0, "pile_len_m": 14.0, "toe_rl_m": 85.5,
                },
            },
        ],
    }
    res_pp = export_pure_3d_bridge_dxf({"P": P_pp, "geometry_3d": geo_pp, "include_rebar": False}, out_dir=tmp_path)
    assert res_pp["ok"] is True and res_pp["audit_errors"] == 0
    cyls_pp = _extract_pile_cylinders(Path(res_pp["dxf_path"]))
    p1_cyls = [c for c in cyls_pp if 15000.0 < c["cx"] < 25000.0]
    p2_cyls = [c for c in cyls_pp if 35000.0 < c["cx"] < 45000.0]
    assert len(p1_cyls) == 6 and len(p2_cyls) == 6
    # P1 piles are 24m long & cap 1m lower -> z_min much deeper (~13m deeper) than P2!
    assert abs(p1_cyls[0]["height"] - 24100.0) < 50.0
    assert abs(p2_cyls[0]["height"] - 12100.0) < 50.0
    assert p1_cyls[0]["z_min"] < p2_cyls[0]["z_min"] - 12000.0
