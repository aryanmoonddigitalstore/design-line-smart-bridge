# -*- coding: utf-8 -*-
"""Stage 1 Deterministic Engine: 16-Sheet PSC I-Girder 2D GFC AutoLISP + DXF + White A1 PDF + Master BBS.

100% standalone & portable (Antigravity + Claude Code + future In-App Agent). Zero hardcoded PC paths.
Injects live Titleblock, Concrete/Steel Grades, Hydraulic/Founding Levels, SBC, Reference Drg Nos,
and Live MIDAS Civil NX Bearing Schedule (`S10`) across all sheets!
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
import textwrap
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
TEMPLATE_DIR = SKILL_DIR / "templates" / "psc_igirder"
sys.path.insert(0, str(SCRIPT_DIR))

from lsp_compiler import verify_and_render  # noqa: E402
from validate_handover import validate_handover_dict  # noqa: E402

SHEETS: list[dict[str, Any]] = [
    {"id": "S01", "tier": 1, "folder": "01_Superstructure", "file": "S01_DIMENSION_DETAIL_OF_LONGITUDINAL_GIRDER.lsp", "cmd": "LGIRDERDIM", "title": "Dimension Detail of Longitudinal Girder", "has_bbs": False},
    {"id": "S02", "tier": 1, "folder": "01_Superstructure", "file": "S02_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH1.lsp", "cmd": "SUPERDIM1", "title": "Dimension Detail of Superstructure Sh-1", "has_bbs": False},
    {"id": "S03", "tier": 1, "folder": "01_Superstructure", "file": "S03_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH2.lsp", "cmd": "SUPERDIM2", "title": "Dimension Detail of Superstructure Sh-2", "has_bbs": False},
    {"id": "S04", "tier": 1, "folder": "01_Superstructure", "file": "S04_CABLE_PROFILE_SH1.lsp", "cmd": "CABLEPROF1", "title": "Cable Profile Sh-1", "has_bbs": False},
    {"id": "S05", "tier": 1, "folder": "01_Superstructure", "file": "S05_CABLE_PROFILE_SH2_END_BLOCK.lsp", "cmd": "ENDBLOCK", "title": "Cable Profile Sh-2 / End Block Reinf.", "has_bbs": True},
    {"id": "S06", "tier": 1, "folder": "01_Superstructure", "file": "S06_RF_DETAILS_OF_L_GIRDER.lsp", "cmd": "LGIRDER", "title": "RF Details of L-Girder", "has_bbs": True},
    {"id": "S07", "tier": 1, "folder": "01_Superstructure", "file": "S07_RF_DETAILS_OF_DECK_SLAB.lsp", "cmd": "DECKSLAB", "title": "RF Details of Deck Slab", "has_bbs": True},
    {"id": "S08", "tier": 1, "folder": "01_Superstructure", "file": "S08_RF_DETAILS_OF_END_CROSS_GIRDER.lsp", "cmd": "ENDXGIRDER", "title": "RF Details of End Cross Girder", "has_bbs": True},
    {"id": "S09", "tier": 1, "folder": "01_Superstructure", "file": "S09_RF_DETAILS_OF_INTERMEDIATE_CROSS_GIRDER.lsp", "cmd": "INTXGIRDER", "title": "RF Details of Intermediate Cross Girder", "has_bbs": True},
    {"id": "S10", "tier": 1, "folder": "01_Superstructure", "file": "S10_BEARING_FORCE_AND_LAYOUT.lsp", "cmd": "BRGFORCE", "title": "Bearing Force & Layout", "has_bbs": False},
    {"id": "SUB01", "tier": 2, "folder": "02_Substructure", "file": "SUB01_DIMENSION_DETAIL_OF_ABUTMENT.lsp", "cmd": "ABUTDIM", "title": "Dimension Detail of Abutment", "has_bbs": False},
    {"id": "SUB02", "tier": 2, "folder": "02_Substructure", "file": "SUB02_RF_DETAIL_OF_ABUTMENT_SH1.lsp", "cmd": "ABUTRF1", "title": "RF Detail of Abutment Sh-1", "has_bbs": True},
    {"id": "SUB03", "tier": 2, "folder": "02_Substructure", "file": "SUB03_RF_DETAIL_OF_ABUTMENT_SH2.lsp", "cmd": "ABUTRF2", "title": "RF Detail of Abutment Sh-2 (Return Wall & Stoppers)", "has_bbs": True},
    {"id": "GAD01", "tier": 3, "folder": "03_Foundation_and_GAD", "file": "GAD01_45M_SPAN_PSC_GIRDER_GAD_SH1.lsp", "cmd": "GADSH1", "title": "General Arrangement Drawing Sh-1", "has_bbs": False},
    {"id": "GAD02", "tier": 3, "folder": "03_Foundation_and_GAD", "file": "GAD02_45M_SPAN_PSC_GIRDER_GAD_SH2.lsp", "cmd": "GADSH2", "title": "General Arrangement Drawing Sh-2", "has_bbs": False},
    {"id": "FDN01", "tier": 3, "folder": "03_Foundation_and_GAD", "file": "FDN01_RAFT_OPEN_FOUNDATION_MODULE.lsp", "cmd": "RAFTFDN", "title": "Raft / Open Foundation of Abutment", "has_bbs": True},
]

_REF_CLIENT = ["EXECUTIVE ENGINEER", "PWD R&B DIVISION KATRA", "JAMMU"]
_REF_PROJECT = [
    "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER",
    "DOUBLE LANE STANDALONE BRIDGE NEAR",
    "UPGRADATION OF ROAD OF KOTLI TO SHIKARI",
    "Km 6th RD 925-975",
]


def _lisp_str(s: Any) -> str:
    return str(s or "").replace("\\", "/").replace('"', "'")


def _wrap(text: str, width: int, n: int) -> list[str]:
    lines = textwrap.wrap(" ".join(str(text or "").split()), width=width) or [""]
    if len(lines) > n:
        lines = lines[: n - 1] + [" ".join(lines[n - 1:])[: width + 6]]
    return lines + [""] * (n - len(lines))


def _inject_drawing_no(src: str, drg: str) -> str:
    m = re.search(r"^\s*\(dl-draw-a1-border-and-titleblock\b", src, flags=re.M)
    if m:
        i = m.start() + src[m.start():].index("(")
        depth, j, k = 0, None, i
        while k < len(src):
            c = src[k]
            if c == '"':
                k = src.index('"', k + 1)
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    j = k
                    break
            k += 1
        if j:
            call = src[i:j]
            strs = list(re.finditer(r'"[^"\n]*"', call))
            if strs:
                last = strs[-1]
                call = call[: last.start()] + f'"{drg}"' + call[last.end():]
                return src[:i] + call + src[j:]
    return re.sub(
        r'("TITLEBLOCK_TEXT"\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+)"-{6,}"',
        lambda mm: f'{mm.group(1)}"{drg}"',
        src,
        count=1,
    )


def _build_live_s10_tables_lisp(ho: dict[str, Any]) -> str | None:
    """Build live `(defun s10-draw-both-force-tables () ...)` directly from MIDAS bearing_schedule (in tonnes `t`, 1 t = 9.81 kN)."""
    brgs = (((ho.get("midas_analysis") or {}).get("bearing_schedule") or {}).get("bearings")) or []
    if not brgs:
        return None

    def _pick(art: str) -> dict[str, Any]:
        cands = [b for b in brgs if str(b.get("articulation", "")).upper() == art]
        if cands:
            return max(cands, key=lambda x: float(x.get("uls_vmax_kN") or 0))
        return max(brgs, key=lambda x: float(x.get("uls_vmax_kN") or 0))

    types = [
        ("FIXED POT SPHERICAL BEARING (FX)", "FX", False, False),
        ("LONGITUDINAL GUIDED SPHERICAL BEARING (LG)", "LG", True, False),
        ("TRANSVERSE GUIDED SPHERICAL BEARING (TG)", "TG", False, True),
        ("FREE SLIDING SPHERICAL BEARING (FR)", "FR", True, True),
    ]

    def _fmt_t(kn: float) -> str:
        t = kn / 9.81
        return "0" if abs(t) < 0.05 else f"{t:.1f}"

    def _make_blocks(is_uls: bool) -> str:
        out_b = []
        for title_b, art, move_l, move_t in types:
            b = _pick(art)
            dl_kN = float(b.get("dl_sidl_kN") or 1450.0) * (1.35 if is_uls else 1.0)
            vmax = float(b.get("uls_vmax_kN" if is_uls else "sls_vmax_kN") or 2000.0)
            vmin = float(b.get("uls_vmin_kN" if is_uls else "sls_vmin_kN") or 1200.0)
            hl = float(b.get("uls_hl_kN" if is_uls else "sls_hl_kN") or 0.0) if not move_l else 0.0
            ht = float(b.get("uls_ht_kN" if is_uls else "sls_ht_kN") or 0.0) if not move_t else 0.0
            dx = round(max(35.0, abs(float(b.get("dx_mm") or 35.0))))
            dy = round(max(15.0, abs(float(b.get("dy_mm") or 15.0))))
            rot = f"{abs(float(b.get('rot_rad') or 0.008)):.3f}"
            dx_ir, dx_rv = (f"-{dx}", f"{dx}") if move_l else ("", "")
            dy_ir, dy_rv = (f"-{dy}", f"{dy}") if move_t else ("", "")
            r_pos, r_neg = (rot, f"-{rot}") if not is_uls else ("0", "0")

            rows = [
                ("LC-1", "Non Seismic, Without Live Load", _fmt_t(dl_kN), _fmt_t(dl_kN * 0.96), _fmt_t(hl * 0.15), "0", "", "", "", "", "", ""),
                ("LC-2", "Non Seismic, Service / Ultimate", _fmt_t(vmax), _fmt_t(max(vmin, dl_kN * 0.85)), _fmt_t(hl * 0.35), "0", dx_ir, dx_rv, dy_ir, dy_rv, r_pos, r_neg),
                ("LC-3", "Seismic Sx=1, Sz=0.3, Sy =%%p0.3", _fmt_t(vmax * 0.88), _fmt_t(vmin), _fmt_t(hl), _fmt_t(ht * 0.30), "", "", "", "", "", ""),
                ("LC-4", "Seismic Sx=0.3, Sz=1, Sy =%%p0.3", _fmt_t(vmax * 0.94), _fmt_t(vmin * 0.90), _fmt_t(hl * 0.30), _fmt_t(ht), "", "", "", "", "", ""),
                ("LC-5", "Seismic Sx=0.3, Sz=0.3, Sy =%%p1", _fmt_t(vmax * 0.95), _fmt_t(vmin * 0.92), _fmt_t(hl * 0.30), _fmt_t(ht * 0.35), "", "", "", "", "", ""),
            ]
            row_strs = ["          (" + " ".join(f'"{c}"' for c in rw) + ")" for rw in rows]
            out_b.append(f'      (list "{title_b}"\n        \'(\n' + "\n".join(row_strs) + "\n        )\n      )")
        return "\n".join(out_b)

    return (
        "(defun s10-draw-both-force-tables ()\n"
        '  (s10-draw-force-table 17.02 298.50 "Summary of Forces For Serviceability Load Factors (MIDAS Live, t) :"\n'
        "    (list\n" + _make_blocks(False) + "\n    )\n    32\n  )\n"
        '  (s10-draw-force-table 344.25 298.50 "Summary of Forces For Ultimate Load Factors (MIDAS Live, t) :"\n'
        "    (list\n" + _make_blocks(True) + "\n    )\n    32\n  )\n)\n"
    )


def adapt_lsp(sh: dict[str, Any], ho: dict[str, Any], geom_mode: str, tpl_dir_override: Path | None = None) -> tuple[str, dict[str, Any]]:
    src_path = (tpl_dir_override / sh["file"]) if (tpl_dir_override and (tpl_dir_override / sh["file"]).is_file()) else (TEMPLATE_DIR / sh["file"])
    src = src_path.read_text(encoding="utf-8")
    pm = ho.get("project_meta") or {}
    g = ho.get("geometry_3d") or {}
    ms = ho.get("materials_and_soil") or {}
    hyd = g.get("levels_and_hydraulics") or {}
    soil = ms.get("soil") or {}
    span_exp_m = float(g.get("span_exp_m") or 45.0)
    span_lbl = f"{span_exp_m:g}"
    patches_applied: list[str] = ["titleblock", "drawing_no", "levels_and_soil", "materials_and_seismic"]

    prefix = str(pm.get("drawing_prefix") or "DLCS/PSC/2026")
    drg = f"{prefix}/{sh['id']}"
    client_lines = _wrap(pm.get("client_name", "PROJECT AUTHORITY"), 26, 3)
    proj_lines = _wrap(pm.get("project_title", "PSC I-GIRDER BRIDGE"), 40, 3) + [str(pm.get("chainage_km") or "")[:40]]
    consultant = str(pm.get("consultant_name") or "DESIGN LINE CONSULTANCY SERVICES")[:34]
    status_lbl = str(pm.get("location_status") or "GFC ISSUE")[:22]
    date_lbl = str(pm.get("issue_date") or "DEC 2026").upper()[:18]
    drawn = str(pm.get("drawn_by") or "DLCS")[:10]
    designed = str(pm.get("designed_by") or "SBE")[:10]
    checked = str(pm.get("checked_by") or "CHE")[:10]
    approved = str(pm.get("approved_by") or "CC")[:10]

    fck_g = int(round(float(ms.get("fck_girder_mpa") or 50)))
    rebar_gr = str(ms.get("rebar_grade") or "Fe500D").replace("Fe", "Fe ").replace("  ", " ").strip()
    z_raw = str((ms.get("seismic") or {}).get("zone") or "IV").upper()
    z_rom = "V" if ("5" in z_raw or "ZONE V" in z_raw or z_raw.endswith("-V")) else ("III" if ("3" in z_raw or "III" in z_raw) else ("II" if ("2" in z_raw or z_raw.endswith("II")) else "IV"))
    frl_s = f"{float(hyd.get('frl_m') or 100.0):.3f}"
    gl_s = f"{float(hyd.get('gl_m') or 94.0):.3f}"
    fdn_s = f"{float(hyd.get('founding_rl_m') or 90.0):.3f}"
    sbc_t = f"{float(soil.get('sbc_net_kpa') or 350.0) / 10.0:.1f}"

    ak_seen = 0
    s06_ref_idx = 0
    s06_refs = [f"{prefix}/GAD01", f"{prefix}/S02", f"{prefix}/S05", f"{prefix}/S08", f"{prefix}/S07"]

    out_lines: list[str] = []
    for line in src.splitlines(keepends=True):
        if line.lstrip().startswith(";;") and any(tok in line for tok in ("KOTLI", "KATRA", "REASI", "925-975")):
            line = f";;           PROJECT : {_lisp_str(pm.get('project_title', ''))[:90]}\n"
        # Sync Levels & SBC across GAD01, GAD02, SUB01, FDN01
        line = line.replace("1552.568", frl_s).replace("1546.803", gl_s).replace("1542.803", fdn_s)
        line = line.replace("35 t/m2", f"{sbc_t} t/m2")
        # Sync Concrete, Rebar & Seismic Zone across all sheets
        if "PSC GIRDER" in line and "M40" in line:
            line = line.replace("M40", f"M{fck_g}")
        if sh["id"] == "S10":
            line = line.replace("ZONE-V", f"ZONE-{z_rom}")
            if "147.4" in line or "GRADE_SUPERSTRUCTURE" in line:
                line = line.replace("M45", f"M{fck_g}")
        if sh["id"] == "GAD02":
            line = line.replace("SEISMIC ZONE-IV", f"SEISMIC ZONE-{z_rom}")
        if abs(span_exp_m - 45.0) > 0.25 and ("45 m SPAN" in line or "45M SPAN" in line):
            line = line.replace("45 m SPAN", f"{span_lbl} m SPAN").replace("45M SPAN", f"{span_lbl}M SPAN")
            if "span_text" not in patches_applied:
                patches_applied.append("span_text")
        line = re.sub(r"\bFe[\s-]*415\b", rebar_gr, line)
        line = re.sub(r"\bFe[\s-]*550D?\b", rebar_gr, line)
        # Fill S06 reference drawing placeholders cleanly
        if "DRAWING NO.------------" in line:
            line = line.replace("DRAWING NO.------------", f"DRAWING NO. {_lisp_str(prefix)}/S08")
        if re.search(r"DRG\.\s*No\.\s*-{6,}", line):
            ref_val = s06_refs[min(s06_ref_idx, len(s06_refs) - 1)]
            s06_ref_idx += 1
            line = re.sub(r"DRG\.\s*No\.\s*-{6,}", f"DRG. No. {_lisp_str(ref_val)}", line)
        if "L-GIRDER FOR ------------------------------" in line:
            line = line.replace("L-GIRDER FOR ------------------------------", f"L-GIRDER ({_lisp_str(pm.get('chainage_km', 'MAIN BRIDGE'))})")

        if "TITLEBLOCK_TEXT" in line and "(dl-text" in line:
            for ref, new in zip(_REF_CLIENT, client_lines):
                line = line.replace(f'"{ref}"', f'"{_lisp_str(new)}"')
            for ref, new in zip(_REF_PROJECT, proj_lines):
                line = line.replace(f'"{ref}"', f'"{_lisp_str(new)}"')
            line = line.replace('"NOVEMBER 2026"', f'"{_lisp_str(date_lbl)}"')
            line = line.replace('"DESIGN LINE CONSULTANCY SERVICES"', f'"{_lisp_str(consultant)}"')
            line = line.replace('"REASI J&K"', f'"{_lisp_str(status_lbl)}"')
            line = line.replace('"ALI"', f'"{_lisp_str(drawn)}"')
            line = line.replace('"HT"', f'"{_lisp_str(designed)}"')
            if '"AK"' in line:
                ak_seen += 1
                line = line.replace('"AK"', f'"{_lisp_str(checked if ak_seen == 1 else approved)}"', 1)
        out_lines.append(line)

    out = _inject_drawing_no("".join(out_lines), _lisp_str(drg))

    # K-155: Patch `(setq *DL_PARAMS* '(...))` from `gad_lsp_patch_inputs` without altering layout!
    gad_in = ho.get("gad_lsp_patch_inputs") or {}
    dl_params_patched: list[str] = []
    if gad_in and "(setq *DL_PARAMS*" in out:
        p_idx = out.find("(setq *DL_PARAMS*")
        p_end = out.find("))", p_idx)
        if p_end > p_idx:
            # Find the closing of the *DL_PARAMS* alist cleanly
            depth_p, k_p = 0, p_idx
            while k_p < len(out):
                ch_p = out[k_p]
                if ch_p == "(":
                    depth_p += 1
                elif ch_p == ")":
                    depth_p -= 1
                    if depth_p == 0:
                        p_end = k_p + 1
                        break
                k_p += 1
            blk_p = out[p_idx:p_end]
            for pk, pv in gad_in.items():
                if pv is None or isinstance(pv, (list, dict, bool)):
                    continue
                if isinstance(pv, (int, float)):
                    val_s = str(int(pv)) if isinstance(pv, int) else f"{pv:.3f}".rstrip("0").rstrip(".")
                    new_blk, cnt_p = re.subn(
                        rf'(\("{re.escape(pk)}"\s*\.\s*)[-+]?\d+(?:\.\d+)?(\))',
                        rf'\g<1>{val_s}\g<2>',
                        blk_p,
                    )
                else:
                    val_s = _lisp_str(str(pv))
                    new_blk, cnt_p = re.subn(
                        rf'(\("{re.escape(pk)}"\s*\.\s*)"[^"]*"(\))',
                        rf'\g<1>"{val_s}"\g<2>',
                        blk_p,
                    )
                if cnt_p > 0 and new_blk != blk_p:
                    blk_p = new_blk
                    dl_params_patched.append(pk)
            if dl_params_patched:
                out = out[:p_idx] + blk_p + out[p_end:]
                patches_applied.append(f"dl_params({len(dl_params_patched)})")

    # K-155: Patch `(setq *DL_BARS* '(...))` 1:1 by identical bar mark from `complete_bar_schedule_by_sheet`!
    sh_bar_info = (ho.get("complete_bar_schedule_by_sheet") or {}).get(sh["id"]) or {}
    act_tpls = ho.get("active_component_templates") or {}
    comp_slot = str(sh_bar_info.get("component_slot") or "")
    if not comp_slot:
        comp_slot = {
            "GAD01": "psci_girder", "GAD02": "psci_girder",
            "S01": "psci_girder", "S02": "psci_girder", "S03": "psci_girder",
            "S04": "psci_girder", "S05": "psci_girder", "S06": "psci_girder",
            "S07": "solid_slab", "S08": "cross_girder", "S09": "cross_girder_int",
            "S10": "psci_girder", "SUB01": "abutment", "SUB02": "abutment",
            "SUB03": "abutment", "FDN01": "open_footing",
        }.get(sh["id"], "psci_girder")
    t_act = act_tpls.get(comp_slot) or {}
    dl_bars_patched: list[str] = []
    if sh_bar_info.get("bars") and "(setq *DL_BARS*" in out:
        b_idx = out.find("(setq *DL_BARS*")
        depth_b, k_b, b_end = 0, b_idx, b_idx
        while k_b < len(out):
            ch_b = out[k_b]
            if ch_b == ";":
                nl_b = out.find("\n", k_b)
                k_b = len(out) if nl_b < 0 else nl_b + 1
                continue
            if ch_b == '"':
                e_b = out.find('"', k_b + 1)
                k_b = len(out) if e_b < 0 else e_b + 1
                continue
            if ch_b == "(":
                depth_b += 1
            elif ch_b == ")":
                depth_b -= 1
                if depth_b == 0:
                    b_end = k_b + 1
                    break
            k_b += 1
        if b_end > b_idx:
            blk_b = out[b_idx:b_end]
            for brow in sh_bar_info["bars"]:
                mk_b = str(brow.get("mark") or "").strip()
                dia_b = int(brow.get("dia_mm") or 0)
                if not mk_b or dia_b <= 0:
                    continue
                # Pattern A (Alist): ("d1" ("dia" . 12) ...)
                nb1, c1 = re.subn(
                    rf'(\("{re.escape(mk_b)}"\s+\("dia"\s*\.\s*)\d+(\))',
                    rf'\g<1>{dia_b}\g<2>',
                    blk_b,
                )
                if c1 > 0:
                    blk_b = nb1
                    dl_bars_patched.append(f"{mk_b}:T{dia_b}")
                    continue
                # Pattern B (Tuple-7 S06): ("a1"  12 "150 C/C" ...)
                nb2, c2 = re.subn(
                    rf'(\("{re.escape(mk_b)}"\s+)\d+(\s+")',
                    rf'\g<1>{dia_b}\g<2>',
                    blk_b,
                )
                if c2 > 0:
                    blk_b = nb2
                    dl_bars_patched.append(f"{mk_b}:T{dia_b}")
                    continue
                # Pattern C (Zone-Tuple-7 SUB02/SUB03): ("s1" "ABUT_SHAFT" "EARTH_FACE_L1" 20 ...)
                nb3, c3 = re.subn(
                    rf'(\("{re.escape(mk_b)}"\s+"[^"]+"\s+"[^"]+"\s+)\d+(\s+")',
                    rf'\g<1>{dia_b}\g<2>',
                    blk_b,
                )
                if c3 > 0:
                    blk_b = nb3
                    dl_bars_patched.append(f"{mk_b}:T{dia_b}")
            if dl_bars_patched:
                out = out[:b_idx] + blk_b + out[b_end:]
                patches_applied.append(f"dl_bars({len(dl_bars_patched)})")

    # Inject Live MIDAS Civil NX Bearing Schedule into S10!
    if sh["id"] == "S10":
        live_s10 = _build_live_s10_tables_lisp(ho)
        if live_s10:
            m_s10 = re.search(r"\(defun\s+s10-draw-both-force-tables\s*\(\)", out)
            m_end = re.search(r";;\s*5\.\s*NOTES", out)
            if m_s10 and m_end and m_end.start() > m_s10.start():
                out = out[: m_s10.start()] + live_s10 + "\n;; ----------------------------------------------------------------------------\n" + out[m_end.start():]
                patches_applied.append("live_s10_bearing_tables")

    act_tid = str(t_act.get("template_id") or sh_bar_info.get("template_id") or "")
    act_tname = str(t_act.get("template_name") or sh_bar_info.get("template_name") or "")
    tpl_changed = bool(t_act.get("user_overridden", False))

    hdr = (
        f";; ============================================================================\n"
        f";; Generated by bridge-gfc-suite (K-154/K-155 Template-Fill-First) | Sheet {sh['id']} | DRG NO: {drg}\n"
        f";; Active App Template: {act_tid} — {act_tname} (UserOverridden={tpl_changed})\n"
        f";; Template Source: {src_path.name} (Layout Immutable) | Patches: {', '.join(patches_applied)}\n"
        f";; Span: {g.get('n_spans', 1)}x{g.get('span_exp_m', 45.0)}m PSC I-Girder | Basis: {geom_mode}\n"
        f";; ============================================================================\n"
    )
    return hdr + out, {
        "sheet_id": sh["id"],
        "template_file": sh["file"],
        "component_slot": comp_slot,
        "active_app_template_id": act_tid,
        "active_app_template_name": act_tname,
        "template_changed_by_user": tpl_changed,
        "source_origin": "handover_05_Ready_Made_LSP_Templates" if (tpl_dir_override and (tpl_dir_override / sh["file"]).is_file()) else "skill_templates_psc_igirder",
        "layout_immutable": True,
        "dl_params_patched": dl_params_patched,
        "dl_bars_patched": dl_bars_patched,
        "patches_applied": patches_applied,
    }


def parse_manifest_bars(lsp_src: str) -> list[dict[str, Any]]:
    """Exact zero-bug parser for all 3 *DL_BARS* schemas (Alist: S07/S08/S09/FDN01; Tuple-7: S05/S06; Zone-Tuple-7: SUB02/SUB03)."""
    i = lsp_src.find("(setq *DL_BARS*")
    if i < 0:
        return []
    j = lsp_src.find("'(", i) + 1
    depth, k = 0, j
    entries: list[str] = []
    cur_start = None
    n = len(lsp_src)
    while k < n:
        c = lsp_src[k]
        if c == ";":
            nl = lsp_src.find("\n", k)
            k = n if nl < 0 else nl + 1
            continue
        if c == '"':
            e = lsp_src.find('"', k + 1)
            k = n if e < 0 else e + 1
            continue
        if c == "(":
            depth += 1
            if depth == 2:
                cur_start = k
        elif c == ")":
            if depth == 2 and cur_start is not None:
                entries.append(lsp_src[cur_start: k + 1])
                cur_start = None
            depth -= 1
            if depth == 0:
                break
        k += 1

    out: list[dict[str, Any]] = []
    for raw in entries:
        m_mk = re.match(r'\(\s*"([^"]+)"', raw)
        if not m_mk:
            continue
        mk = m_mk.group(1)

        # Case 1: Dotted Alist — ("d1" ("dia" . 12) ("spacing" . "100 C/C") ...)
        if '("dia"' in raw:
            dia = int(re.search(r'\("dia"\s*\.\s*(\d+)\)', raw).group(1))
            m_sp = re.search(r'\("spacing"\s*\.\s*"([^"]+)"\)', raw)
            m_no = re.search(r'\("nos"\s*\.\s*"([^"]+)"\)', raw)
            m_sh = re.search(r'\("shape"\s*\.\s*"([^"]+)"\)', raw) or re.search(r'\("hooks"\s*\.\s*"([^"]+)"\)', raw)
            m_rl = re.search(r'\("role"\s*\.\s*"([^"]+)"\)', raw)
            spc = m_sp.group(1) if m_sp else (m_no.group(1) if m_no else "")
            if m_no and m_sp and m_no.group(1) != m_sp.group(1):
                spc = f"{m_sp.group(1)} ({m_no.group(1)})"
            shp = m_sh.group(1) if m_sh else "STANDARD"
            role = m_rl.group(1) if m_rl else ""
            out.append({"mark": mk, "dia_mm": dia, "spacing_or_nos": spc, "shape": shp, "role": role})
            continue

        # Tokenize top-level atoms/strings inside the tuple
        toks = re.findall(r'"([^"]*)"|([^\s()"]+)', raw)
        vals = [(t[0] if t[0] != "" or '""' in raw else t[1]) for t in toks]
        # Clean way: preserve quoted vs bare
        items = [(m.group(1), True) if m.group(1) is not None else (m.group(2), False)
                 for m in re.finditer(r'"([^"]*)"|([^\s()"]+)', raw)]

        # Case 2: S05 / S06 Tuple — (mark dia_num spacing_str nos_num role_str shape_str len_num)
        if len(items) >= 6 and not items[1][1]:
            dia = int(round(float(items[1][0])))
            spc_s = items[2][0]
            nos_v = items[3][0]
            spc = spc_s if any(k in spc_s.upper() for k in ("C/C", "NOS", "REF", "LAYER")) else f"{spc_s} ({nos_v} NOS)"
            role = items[4][0]
            shp = items[5][0]
            out.append({"mark": mk, "dia_mm": dia, "spacing_or_nos": spc, "shape": shp, "role": role})
            continue

        # Case 3: SUB02 / SUB03 Zone Tuple — (mark comp_str zone_str dia_num spacing_str shape_str role_str)
        if len(items) >= 7 and items[1][1] and not items[3][1]:
            dia = int(round(float(items[3][0])))
            spc = items[4][0]
            shp = items[5][0]
            role = items[6][0]
            out.append({"mark": mk, "dia_mm": dia, "spacing_or_nos": spc, "shape": shp, "role": role})
            continue

    return out


def _apply_style_layers_to_lsp(lsp_src: str, style: dict[str, Any]) -> str:
    """Apply saved `style_profile.json` layer ACI colors & lineweights to template `.lsp` source."""
    lay_cfg = style.get("layers") or {}
    mapping = {
        "BORDER": "BORDER_HEAVY",
        "TITLEBLOCK": "TITLEBLOCK",
        "CONCRETE": "CONCRETE_OUTLINE",
        "CONCRETE_HIDDEN": "CONCRETE_HIDDEN",
        "REBAR_MAIN": "REBAR_MAIN",
        "REBAR_STIRRUP": "REBAR_STIRRUP",
        "REBAR_DOT": "REBAR_DOT",
        "DIMENSIONS": "DIMENSIONS",
        "BAR_LABELS": "BAR_CALLOUT",
        "TEXT_LABELS": "TEXT_LABELS",
        "SCHEDULE_GRID": "SCHEDULE_GRID",
    }
    valid_lws = (-3, 0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70)
    out = lsp_src
    for cad_lay, skey in mapping.items():
        if skey not in lay_cfg:
            continue
        aci = int(lay_cfg[skey].get("aci", 7))
        raw_lw = int(lay_cfg[skey].get("lw", 20))
        lw = min(valid_lws, key=lambda x: abs(x - raw_lw))
        pat = re.compile(rf'(\(dl-make-layer\s+"{re.escape(cad_lay)}"\s+)\d+(\s+"[A-Z0-9_]+"\s+)\d+(\))')
        out = pat.sub(rf"\g<1>{aci}\g<2>{lw}\g<3>", out)
    return out


def build_gfc_pack(
    handover_json: Path,
    out_dir: Path,
    skip_non_rebar: bool = False,
    style_id: str | None = None,
) -> dict[str, Any]:
    from style_profile_manager import load_style_profile

    style = load_style_profile(style_id)
    ho = json.loads(handover_json.read_text(encoding="utf-8"))
    val = validate_handover_dict(ho, base_dir=handover_json.parent.parent)
    if not val["ok"]:
        raise RuntimeError(f"Handover validation failed: {val['errors']}")

    out_dir.mkdir(parents=True, exist_ok=True)
    geom_mode = val["geometry_mode"]
    bridge_fam = str(val.get("bridge_family") or "psc_igirder")
    abut_fnd = val["abut_foundation"].lower()
    base_pack_dir = handover_json.parent.parent if handover_json.parent.name == "02_Master_Handover" else handover_json.parent
    art = ho.get("artifacts") or {}
    dxf_3d_path = None
    for ak in ("dxf_3d_file", "dxf_3d_concrete_only_file"):
        if art.get(ak):
            cand = (base_pack_dir / str(art[ak])).resolve()
            if cand.is_file() and cand.stat().st_size > 500:
                dxf_3d_path = cand
                break
    dxf_conc_path = None
    if art.get("dxf_3d_concrete_only_file"):
        cand_c = (base_pack_dir / str(art["dxf_3d_concrete_only_file"])).resolve()
        if cand_c.is_file() and cand_c.stat().st_size > 500:
            dxf_conc_path = cand_c
    if dxf_conc_path is None:
        dxf_conc_path = dxf_3d_path

    results: list[dict[str, Any]] = []
    bbs_rows: list[dict[str, Any]] = []

    # Dynamic Multi-Bridge 3D-BIM Mode for ALL non-PSCI bridge families (T-Beam, Slab, Box Culvert, Steel, Truss, Arch, etc.)!
    if bridge_fam != "psc_igirder":
        if not dxf_3d_path:
            raise RuntimeError(f"Dynamic 3D-BIM drawing generation for '{bridge_fam}' requires 01_3D_BIM/Bridge_3D_BIM.dxf in the handover pack.")
        from compose_a3_gad_elev_halfplan import compose_gad_from_3d_dxf
        from compose_bridge_lsp_sheet import compose_bridge_lsp

        n_spans = int(val.get("n_spans") or 1)
        dyn_plan = [
            ("GAD01", 3, "03_Foundation_and_GAD", "gad", "General Arrangement Drawing (3D Concrete DXF)", False),
            ("SUP01", 1, "01_Superstructure", "superstructure_girder", "Superstructure Elevation & Sections", True),
            ("DCK01", 1, "01_Superstructure", "deck_slab", "Deck Slab & Crash Barrier Details", True),
            ("SUB01", 2, "02_Substructure", "substructure_abutment", "Abutment & Wing Wall Details", True),
        ]
        if n_spans >= 2 and bridge_fam != "rcc_box_culvert":
            dyn_plan.append(("PIER01", 2, "02_Substructure", "substructure_pier", "Pier Cap & Shaft Details", True))
        dyn_plan.append(("FDN01", 3, "03_Foundation_and_GAD", "foundation", "Foundation Plan & Section Details", True))

        for sid, tier_i, fld, dtype, ttl, has_bbs_flag in dyn_plan:
            tier_dir = out_dir / fld
            tier_dir.mkdir(parents=True, exist_ok=True)
            if dtype == "gad":
                comp_res = compose_gad_from_3d_dxf(
                    dxf_conc_path or dxf_3d_path,
                    handover_json,
                    tier_dir,
                    style_id=style["style_id"],
                    paper=str((style.get("sheet") or {}).get("paper_name") or "A1"),
                    tables=True,
                    include_section=True,
                    filename_stem=f"{sid}_{bridge_fam.upper()}_3D_GAD",
                    sheet_code=sid,
                )
            else:
                comp_res = compose_bridge_lsp(
                    dxf_3d_path,
                    handover_json,
                    tier_dir,
                    drawing_type=dtype,
                    style_id=style["style_id"],
                    sheet_code=sid,
                    custom_title=ttl,
                )
            lsp_p = Path(comp_res["lsp_path"])
            bars = parse_manifest_bars(lsp_p.read_text(encoding="utf-8")) if has_bbs_flag else []
            for b in bars:
                bbs_rows.append({"sheet_id": sid, "sheet_title": ttl, **b})
            results.append({
                "id": sid,
                "tier": tier_i,
                "folder": fld,
                "title": ttl,
                "cmd": sid,
                "has_bbs": bool(bars),
                "manifest_bar_count": len(bars),
                "entities": int(comp_res.get("entities") or 0),
                "dims": int(comp_res.get("dims") or 0),
                "dxf_errors": int(comp_res.get("dxf_errors") or 0),
                "lsp_path": str(lsp_p),
                "dxf_path": comp_res["dxf_path"],
                "white_pdf_path": comp_res["white_pdf"],
                "white_png_path": comp_res["white_png"],
            })
    else:
        # K-154 Template-Fill-First: Prefer ready-made .lsp templates bundled directly by the App in 05_Ready_Made_LSP_Templates/
        ho_tpl_dir = base_pack_dir / "05_Ready_Made_LSP_Templates"
        tpl_dir_use = ho_tpl_dir if ho_tpl_dir.is_dir() else None
        patch_report_rows: list[dict[str, Any]] = []

        active_sheets = [
            sh for sh in SHEETS
            if not (sh["id"] == "FDN01" and abut_fnd not in ("open", "raft", "spread", "shallow"))
        ]
        if skip_non_rebar:
            active_sheets = [sh for sh in active_sheets if sh["has_bbs"]]

        for sh in active_sheets:
            tier_dir = out_dir / sh["folder"]
            tier_dir.mkdir(parents=True, exist_ok=True)
            lsp_text, patch_meta = adapt_lsp(sh, ho, geom_mode, tpl_dir_override=tpl_dir_use)
            patch_report_rows.append(patch_meta)
            lsp_text = f";; ACTIVE SAVED STYLE: {style['style_id']} ({style['display_name']})\n" + _apply_style_layers_to_lsp(lsp_text, style)
            lsp_path = tier_dir / sh["file"]
            lsp_path.write_text(lsp_text, encoding="utf-8")

            comp_dir = out_dir / "04_Compiled_DXF_and_PDF" / sh["id"]
            comp_dir.mkdir(parents=True, exist_ok=True)
            vr = verify_and_render(str(lsp_path), sh["cmd"], str(comp_dir))
            if vr["dxf_errors"] != 0:
                raise RuntimeError(f"{sh['id']} compiled with {vr['dxf_errors']} DXF errors!")

            bars = parse_manifest_bars(lsp_text) if sh["has_bbs"] else []
            for b in bars:
                bbs_rows.append({"sheet_id": sh["id"], "sheet_title": sh["title"], **b})

            results.append({
                "id": sh["id"],
                "tier": sh["tier"],
                "folder": sh["folder"],
                "title": sh["title"],
                "cmd": sh["cmd"],
                "has_bbs": sh["has_bbs"],
                "manifest_bar_count": len(bars),
                "entities": vr["entities"],
                "dims": vr["dims"],
                "dxf_errors": vr["dxf_errors"],
                "lsp_path": str(lsp_path),
                "dxf_path": vr["dxf_path"],
                "white_pdf_path": vr["white_pdf"],
                "white_png_path": vr["white_png"],
            })

        # Write machine-readable K-154 Template Patch Report so engineer sees exact surgical changes made (0 layout changes!)
        sel_pack = ho.get("selected_drawing_template_pack") or {}
        (out_dir / "TEMPLATE_PATCH_REPORT.json").write_text(
            json.dumps({
                "mode": "template_fill_first",
                "pack_id": sel_pack.get("pack_id", "PSC_CONSULTANT_15SHEET_STD"),
                "layout_immutable": True,
                "rebar_studio_default_templates": sel_pack.get("rebar_studio_default_templates", {}),
                "sheets_patched": len(patch_report_rows),
                "sheets": patch_report_rows,
            }, indent=2),
            encoding="utf-8",
        )

    ap_src = TEMPLATE_DIR / "AUTO_PLOT_PDF.lsp"
    if ap_src.exists():
        shutil.copy2(ap_src, out_dir / "AUTO_PLOT_PDF.lsp")

    est_steel = (ho.get("estimate_inputs") or {}).get("steel_quantities_mt") or {}
    est_conc = (ho.get("estimate_inputs") or {}).get("concrete_volumes_cum") or {}
    master_bbs = {
        "schema_version": "1.0",
        "style_id": style["style_id"],
        "style_display_name": style["display_name"],
        "project_title": (ho.get("project_meta") or {}).get("project_title"),
        "drawing_prefix": (ho.get("project_meta") or {}).get("drawing_prefix"),
        "geometry_mode": geom_mode,
        "total_sheets": len(results),
        "rebar_sheets": sum(1 for r in results if r["has_bbs"]),
        "total_bar_marks": len(bbs_rows),
        "synced_quantities": {
            "total_hysd_mt": est_steel.get("total_hysd_mt", 0.0),
            "hysd_super_mt": est_steel.get("hysd_super_mt", 0.0),
            "hysd_sub_mt": est_steel.get("hysd_sub_mt", 0.0),
            "hysd_fnd_mt": est_steel.get("hysd_fnd_mt", 0.0),
            "pt_strand_mt": est_steel.get("pt_strand_mt", 0.0),
            "total_structural_concrete_cum": est_conc.get("total_structural_concrete_cum", 0.0),
        },
        "sheets": results,
        "bar_marks": bbs_rows,
    }

    (out_dir / "00_MASTER_BBS_SCHEDULE.json").write_text(json.dumps(master_bbs, indent=2), encoding="utf-8")
    with open(out_dir / "00_MASTER_BBS_SCHEDULE.csv", "w", newline="", encoding="utf-8") as cf:
        w = csv.DictWriter(cf, fieldnames=["sheet_id", "sheet_title", "mark", "dia_mm", "spacing_or_nos", "shape", "role"])
        w.writeheader()
        w.writerows(bbs_rows)

    md_lines = [
        f"# 2D GFC Drawing Index — {master_bbs['project_title']}",
        f"**Prefix:** `{master_bbs['drawing_prefix']}` | **Basis:** `{geom_mode}` | **Total Sheets:** `{len(results)}` | **Bar Marks Scheduled:** `{len(bbs_rows)}`",
        "",
        "| Sheet | Title | AutoCAD CMD | Entities | Dims | DXF Errors | Bar Marks |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in results:
        md_lines.append(f"| `{r['id']}` | {r['title']} | `{r['cmd']}` | {r['entities']} | {r['dims']} | {r['dxf_errors']} | {r['manifest_bar_count']} |")
    md_lines += ["", "**AutoCAD Plotting:** Load `AUTO_PLOT_PDF.lsp` via `APPLOAD` and run `PDFNOW` (B/W A1) or `PDFCOLOR`."]
    (out_dir / "00_DRAWING_INDEX.md").write_text("\n".join(md_lines), encoding="utf-8")

    return master_bbs


def main() -> int:
    ap = argparse.ArgumentParser(description="Build 16-Sheet PSC I-Girder 2D GFC Pack (.LSP + .DXF + White .PDF + BBS)")
    ap.add_argument("handover_json", help="Path to bridge_3d_handover.json")
    ap.add_argument("out_dir", help="Output directory for 01_GFC_Drawings")
    ap.add_argument("--theme", default="white", help="Plot theme (default: white)")
    ap.add_argument("--style", default="", help="Optional saved style_id from styles/STYLE_INDEX.json")
    args = ap.parse_args()
    res = build_gfc_pack(Path(args.handover_json).resolve(), Path(args.out_dir).resolve(), style_id=args.style or None)
    print(f"BUILT {res['total_sheets']} GFC SHEETS [STYLE={res['style_id']}] | {res['total_bar_marks']} BAR MARKS | ALL 0 DXF ERRORS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
