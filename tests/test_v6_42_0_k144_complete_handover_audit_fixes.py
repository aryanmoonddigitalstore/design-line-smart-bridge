import json
import zipfile
from pathlib import Path

from app.app_paths import APP_VERSION
from app.bridge_handover_exporter import export_complete_bridge_handover_pack

MASTER_HTML = Path(r"C:\Users\LAPTOP PC\Downloads\Design Line Smart Bridge.html")


def test_v642_version_and_master_html_untouched():
    parts = tuple(int(x) for x in APP_VERSION.split("."))
    assert parts >= (6, 42, 0), f"Expected APP_VERSION >= 6.42.0, got {APP_VERSION}"
    if MASTER_HTML.exists():
        assert MASTER_HTML.stat().st_size == 809216, "Protected master HTML must remain exactly 809,216 bytes"


def test_v642_complete_handover_parity_5girders_dry_fe550d_hsr_and_3d_bbs(tmp_path: Path):
    """Verify all 5 K-144 fixes: nG=5 parity, Fe550D/Dry crossing/Project Name sync, Haryana HSR sync,
    honest artifacts + MIDAS captures, and PT_CABLES + Deck/Barrier/Cross-Girder 3D DXF & 1:1 BBS parity."""
    fake_live_run = {
        "run_id": "test_psci_45m_5g",
        "civil_nx_version": {"NAME": "MIDAS CIVIL NX 2026", "VERSION": "9.7.5"},
        "resolved_model": {"bridge_type": "psci", "span_lengths_m": [45.0], "skew_deg": 0.0},
        "final_spec": {
            "bridge_type": "psci",
            "project_name": "45m Span PSC I-Girder Bridge - Kotli to Shikari Road",
            "span_lengths_m": [45.0],
            "deck_width_m": 8.5,
            "cw_width_m": 7.5,
            "nG": 5,
            "girder_spacing_m": 1.65,
            "D_girder_m": 2.68,
            "ds_m": 0.22,
            "wc_m": 0.065,
            "bw_m": 0.30,
            "fckG": 55.0,
            "fckD": 40.0,
            "fckS": 35.0,
            "rebar_grade": "Fe550D",
            "exposure": "moderate",
            "river": False,
            "zone": 4,
            "sbc_kpa": 343.4,
            "abutment_type": "wall",
            "found_abut": "open",
            "abut_foot_b_m": 5.0,
            "abut_foot_l_m": 9.5,
            "abut_cap_thk_m": 2.0,
            "n_cables": 6,
            "strands_per_cable": 16,
            "support_levels": [
                {"name": "A1", "frl_m": 1553.32, "gl_m": 1546.803, "founding_rl_m": 1542.803, "scour_rl_m": None},
                {"name": "A2", "frl_m": 1553.32, "gl_m": 1546.803, "founding_rl_m": 1542.803, "scour_rl_m": None},
            ],
            "P": {"project_name": "45m Span PSC I-Girder Bridge - Kotli to Shikari Road", "type": "psci", "spans": 1, "total": 45.0, "nG": 5, "rebarGrade": "Fe550D", "river": False},
        },
        "final_summary": {
            "all_pass": True,
            "worst_dc": 0.945,
            "hand_dead_load_kN": 11934.56,
            "equilibrium_sum_Fz_kN": 11844.03,
            "equilibrium_diff_pct": 0.759,
            "bearings_by_support": {
                "A1": {"n_bearings": 5, "max_uls_V_kN": 2081.1, "max_sls_V_kN": 1507.9},
                "A2": {"n_bearings": 5, "max_uls_V_kN": 2081.1, "max_sls_V_kN": 1507.9},
            },
            "checks": [{"id": "equilibrium", "status": "PASS", "dc": 0.76}],
        },
    }

    res = export_complete_bridge_handover_pack(
        {
            "P": {"type": "psci", "spans": 1, "total": 45.0, "cw": 7.5, "nG": 5, "Dman": 2.9, "ds": 0.22, "fckG": 55, "fckD": 40, "fckS": 35, "rebarGrade": "Fe550D", "river": False, "frl": 1553.32, "gl": 1546.803, "afDf": 4.0, "project_name": "45m Span PSC I-Girder Bridge - Kotli to Shikari Road"},
            "R": {"D": 2.9, "nS": 1},
            "run_id": "test_psci_45m_5g",
            "active_run": fake_live_run,
            "sor_id": "haryana_hsr_2024",
            "title_meta": {"project_title": "Auto"},
        },
        out_root=tmp_path,
    )

    assert res["ok"] is True
    assert res["gate0_validation"]["ok"] is True, res["gate0_validation"]
    assert res["gate0_validation"]["errors"] == []

    zip_path = tmp_path / res["sub_dir"] / res["zip_filename"]
    assert zip_path.is_file()

    with zipfile.ZipFile(zip_path, "r") as zf:
        ho = json.loads(zf.read("Bridge_Handover_Pack/02_Master_Handover/bridge_3d_handover.json").decode("utf-8"))

    # 1. Exact 5-Girder & Bearing Parity
    assert ho["geometry_3d"]["n_girders"] == 5
    assert abs(ho["geometry_3d"]["overhang_m"] - 0.95) < 0.05
    assert ho["estimate_inputs"]["ancillary_quantities"]["n_bearings"] == 10

    # 2. Exact Project Title, Fe550D, Dry Crossing & Founding RL Parity
    assert "Kotli to Shikari" in ho["project_meta"]["project_title"]
    assert ho["materials_and_soil"]["rebar_grade"] == "Fe550D"
    assert ho["materials_and_soil"]["fyk_mpa"] == 550.0
    hyd = ho["geometry_3d"]["levels_and_hydraulics"]
    assert "Dry" in hyd["crossing_mode"]
    assert hyd["scour_rl_m"] is None
    assert abs(hyd["founding_rl_m"] - 1542.803) < 0.01

    # 3. Exact SOR Schedule & Embedded SOR Items
    assert ho["estimate_inputs"]["sor_schedule"] == "haryana_hsr_ch27"
    assert len(ho["estimate_inputs"].get("sor_items") or []) >= 20

    # 4. Honest Artifacts (zero broken model.mct pointer)
    assert ho["artifacts"]["midas_mct_file"] is None
    assert ho["artifacts"]["dxf_preview_png_file"] == "01_3D_BIM/Bridge_3D_Preview.png"

    # 5. Complete 3D DXF Layers (`PT_CABLES`, `REBAR_CRASH_BARRIER`, `REBAR_CROSS_GIRDER`) & 1:1 BBS <-> Estimate Steel Parity
    lyr_counts = ho["rebar_3d"]["layer_entity_counts"]
    assert lyr_counts.get("PT_CABLES", 0) > 0
    assert lyr_counts.get("REBAR_DECK_SLAB", 0) > 0
    assert lyr_counts.get("REBAR_CRASH_BARRIER", 0) > 0
    assert lyr_counts.get("REBAR_CROSS_GIRDER", 0) > 0
    assert "psci_girder" in ho["rebar_3d"]["bbs_by_component"]
    assert "solid_slab" in ho["rebar_3d"]["bbs_by_component"]
    assert "cross_girder" in ho["rebar_3d"]["bbs_by_component"]
    assert abs(ho["rebar_3d"]["total_hysd_rebar_kg"] / 1000.0 - ho["estimate_inputs"]["steel_quantities_mt"]["total_hysd_mt"]) < 0.01
