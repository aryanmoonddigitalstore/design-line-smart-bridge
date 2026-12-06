# -*- coding: utf-8 -*-
"""K-139 (v6.39.0): 3-Tier Modular Consultant AutoLISP Suite (45 m PSC I-Girder reference pack).

Tier 1  Superstructure : S01..S10 consultant sheets (PSC I-girder) + parametric component SDs
Tier 2  Substructure   : SUB01..SUB03 consultant abutment sheets + parametric Pier Cap / Pier Shaft SDs (n_spans >= 2)
Tier 3  GAD+Foundation : GAD01, GAD02 + swappable foundation module
                         open/raft -> FDN01 consultant raft module, pile -> Pile Cap SD, well -> Well Caisson SD

Every consultant template was audited side-by-side against the original consultant PDFs (K-138/K-139) and every
reinforcement sheet has 100% view-bar-mark <-> BAR SHAPE schedule <-> *DL_BARS* parity.

Geometry basis
--------------
The consultant sheets are the verified 45 m PSC I-girder standard. Their geometry and auto-measured dimensions are
NOT silently re-scaled to another span (that would print wrong numbers). For a PSC I-girder bridge with a 45 m span
(+-0.5 m) they are flagged ``EXACT``; otherwise ``REFERENCE_45M`` and the parametric component SDs carry the live
geometry. Title block (client, project, chainage, drawing no., date, drawn/checked) is always taken from the active
bridge's ``title_meta``.
"""
from __future__ import annotations

import io
import re
import textwrap
import zipfile
from pathlib import Path
from typing import Any

TEMPLATE_DIR = Path(__file__).resolve().parent / "lsp_templates_psc45m"

TIER_NAMES = {1: "Superstructure", 2: "Substructure", 3: "GAD & Foundation"}

# id, tier, file, command, title, has_bbs, scope ("psci" = PSC I-girder only, "any" = any girder bridge)
CONSULTANT_SHEETS: list[dict[str, Any]] = [
    {"id": "S01", "tier": 1, "file": "S01_DIMENSION_DETAIL_OF_LONGITUDINAL_GIRDER.lsp", "cmd": "LGIRDERDIM", "title": "Dimension Detail of Longitudinal Girder", "has_bbs": False, "scope": "psci"},
    {"id": "S02", "tier": 1, "file": "S02_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH1.lsp", "cmd": "SUPERDIM1", "title": "Dimension Detail of Superstructure Sh-1", "has_bbs": False, "scope": "psci"},
    {"id": "S03", "tier": 1, "file": "S03_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH2.lsp", "cmd": "SUPERDIM2", "title": "Dimension Detail of Superstructure Sh-2", "has_bbs": False, "scope": "psci"},
    {"id": "S04", "tier": 1, "file": "S04_CABLE_PROFILE_SH1.lsp", "cmd": "CABLEPROF1", "title": "Cable Profile Sh-1", "has_bbs": False, "scope": "psci"},
    {"id": "S05", "tier": 1, "file": "S05_CABLE_PROFILE_SH2_END_BLOCK.lsp", "cmd": "ENDBLOCK", "title": "Cable Profile Sh-2 / End Block Reinf.", "has_bbs": True, "scope": "psci"},
    {"id": "S06", "tier": 1, "file": "S06_RF_DETAILS_OF_L_GIRDER.lsp", "cmd": "LGIRDER", "title": "RF Details of L-Girder", "has_bbs": True, "scope": "psci"},
    {"id": "S07", "tier": 1, "file": "S07_RF_DETAILS_OF_DECK_SLAB.lsp", "cmd": "DECKSLAB", "title": "RF Details of Deck Slab", "has_bbs": True, "scope": "psci"},
    {"id": "S08", "tier": 1, "file": "S08_RF_DETAILS_OF_END_CROSS_GIRDER.lsp", "cmd": "ENDXGIRDER", "title": "RF Details of End Cross Girder", "has_bbs": True, "scope": "psci"},
    {"id": "S09", "tier": 1, "file": "S09_RF_DETAILS_OF_INTERMEDIATE_CROSS_GIRDER.lsp", "cmd": "INTXGIRDER", "title": "RF Details of Intermediate Cross Girder", "has_bbs": True, "scope": "psci"},
    {"id": "S10", "tier": 1, "file": "S10_BEARING_FORCE_AND_LAYOUT.lsp", "cmd": "BRGFORCE", "title": "Bearing Force & Layout", "has_bbs": False, "scope": "psci"},
    {"id": "SUB01", "tier": 2, "file": "SUB01_DIMENSION_DETAIL_OF_ABUTMENT.lsp", "cmd": "ABUTDIM", "title": "Dimension Detail of Abutment", "has_bbs": False, "scope": "any"},
    {"id": "SUB02", "tier": 2, "file": "SUB02_RF_DETAIL_OF_ABUTMENT_SH1.lsp", "cmd": "ABUTRF1", "title": "RF Detail of Abutment Sh-1", "has_bbs": True, "scope": "any"},
    {"id": "SUB03", "tier": 2, "file": "SUB03_RF_DETAIL_OF_ABUTMENT_SH2.lsp", "cmd": "ABUTRF2", "title": "RF Detail of Abutment Sh-2 (Return Wall & Stoppers)", "has_bbs": True, "scope": "any"},
    {"id": "GAD01", "tier": 3, "file": "GAD01_45M_SPAN_PSC_GIRDER_GAD_SH1.lsp", "cmd": "GADSH1", "title": "General Arrangement Drawing Sh-1", "has_bbs": False, "scope": "psci"},
    {"id": "GAD02", "tier": 3, "file": "GAD02_45M_SPAN_PSC_GIRDER_GAD_SH2.lsp", "cmd": "GADSH2", "title": "General Arrangement Drawing Sh-2", "has_bbs": False, "scope": "psci"},
    {"id": "FDN01", "tier": 3, "file": "FDN01_RAFT_OPEN_FOUNDATION_MODULE.lsp", "cmd": "RAFTFDN", "title": "Raft / Open Foundation of Abutment", "has_bbs": True, "scope": "any"},
]
SHEET_BY_ID = {s["id"]: s for s in CONSULTANT_SHEETS}

# Reference title-block strings inside every consultant template (replaced by the active project's title_meta)
_REF_CLIENT = ["EXECUTIVE ENGINEER", "PWD R&B DIVISION KATRA", "JAMMU"]
_REF_PROJECT = ["CONSTRUCTION OF 45 m SPAN PSC I-GIRDER", "DOUBLE LANE STANDALONE BRIDGE NEAR",
                "UPGRADATION OF ROAD OF KOTLI TO SHIKARI", "Km 6th RD 925-975"]
_REF_PEOPLE = {"ALI": "drawn", "HT": "designed", "AK": "checked"}


def _lisp_str(s: str) -> str:
    return str(s).replace("\\", "/").replace('"', "'")


def _wrap(text: str, width: int, n: int) -> list[str]:
    lines = textwrap.wrap(" ".join(str(text or "").split()), width=width) or [""]
    if len(lines) > n:
        lines = lines[: n - 1] + [" ".join(lines[n - 1:])[: width + 6]]
    return lines + [""] * (n - len(lines))


def _short_initials(v: str, fallback: str) -> str:
    v = " ".join(str(v or "").split())
    if not v:
        return fallback
    if len(v) <= 10:
        return v.upper()
    ini = "".join(w[0] for w in re.findall(r"[A-Za-z]+", v))[:4]
    return ini.upper() or fallback


def _ctx_title_meta(ctx: Any) -> dict[str, str]:
    tm = getattr(ctx, "title_meta", None)
    g = (lambda k, d="": str(getattr(tm, k, "") or d)) if tm is not None else (lambda k, d="": d)
    sp = getattr(ctx, "spans_mm", None) or [45000.0]
    n_sp = len(sp)
    proj = g("project_title") or str(getattr(ctx, "project_title", "") or "")
    if not proj or proj.upper().startswith("CONSTRUCTION OF MAJOR / MINOR BRIDGE"):
        proj = f"CONSTRUCTION OF {n_sp}x{float(sp[0]) / 1000.0:.1f} m SPAN BRIDGE"
    return {
        "client": g("client_name") or str(getattr(ctx, "client_name", "") or "PROJECT AUTHORITY / CLIENT"),
        "project": proj,
        "subtitle": g("bridge_subtitle"),
        "chainage": g("chainage_km", "Ch. 0+000"),
        "prefix": g("drawing_prefix", "DLCS/BRG/2026"),
        "consultant": g("consultant_name", "DESIGN LINE CONSULTANCY SERVICES"),
        "drawn": _short_initials(g("designed_by"), "DLCS"),
        "designed": _short_initials(g("designed_by"), "DLCS"),
        "checked": _short_initials(g("checked_by"), "SBE"),
        "approved": _short_initials(g("approved_by"), "CC"),
        "date": g("issue_date", "2026").upper(),
    }


def geometry_basis(ctx: Any) -> str:
    bt = str(getattr(ctx, "bridge_type", "") or "").lower()
    sp = getattr(ctx, "spans_mm", None) or [0.0]
    if bt == "psci" and abs(float(sp[0]) - 45000.0) <= 500.0:
        return "EXACT"
    return "REFERENCE_45M"


def adapt_consultant_lsp(sheet_id: str, ctx: Any, drawing_no: str | None = None) -> str:
    """Return the verified consultant `.lsp` with the active project's title block injected."""
    sh = SHEET_BY_ID[sheet_id]
    src = (TEMPLATE_DIR / sh["file"]).read_text(encoding="utf-8")
    tm = _ctx_title_meta(ctx)
    client = _wrap(tm["client"], 26, 3)
    proj_txt = " ".join(x for x in (tm["project"], tm["subtitle"]) if x)
    proj = _wrap(proj_txt, 40, 3) + [tm["chainage"][:40]]
    drg = drawing_no or f"{tm['prefix']}/{sheet_id}"

    out_lines = []
    for line in src.splitlines(keepends=True):
        if line.lstrip().startswith(";;") and any(k in line for k in ("KOTLI", "KATRA", "REASI", "925-975")):
            line = f";;           PROJECT : {_lisp_str(proj_txt)[:90]}\n"
        if "TITLEBLOCK_TEXT" in line and "(dl-text" in line:
            for ref, new in zip(_REF_CLIENT, client):
                line = line.replace(f'"{ref}"', f'"{_lisp_str(new)}"')
            for ref, new in zip(_REF_PROJECT, proj):
                line = line.replace(f'"{ref}"', f'"{_lisp_str(new)}"')
            line = line.replace('"NOVEMBER 2026"', f'"{_lisp_str(tm["date"])}"')
            line = line.replace('"DESIGN LINE CONSULTANCY SERVICES"', f'"{_lisp_str(tm["consultant"][:34])}"')
            for ref, key in _REF_PEOPLE.items():
                if f'"{ref}"' in line:
                    # second "AK" row is APPROVED BY
                    line = line.replace(f'"{ref}"', f'"{_lisp_str(tm[key])}"', 1)
            line = line.replace('"REASI J&K"', '"GFC ISSUE"')
        out_lines.append(line)
    out = "".join(out_lines)
    out = _inject_drawing_no(out, _lisp_str(drg))
    hdr = (f";; ---- Design Line Smart Bridge v6.39.0 | K-139 3-Tier Modular Pack | sheet {sheet_id} | DRG {drg}\n"
           f";; ---- geometry basis: {geometry_basis(ctx)} (verified 45 m PSC I-girder consultant standard)\n")
    return hdr + out


def _inject_drawing_no(src: str, drg: str) -> str:
    """Put the drawing number into the title block.

    Most templates call ``(dl-draw-a1-border-and-titleblock "t1" "t2" ["t3"] "drgno")`` (multi-line) -> replace the
    LAST string argument. S06 prints a placeholder ``"---------------"`` directly on TITLEBLOCK_TEXT.
    """
    m = re.search(r"^\s*\(dl-draw-a1-border-and-titleblock\b", src, flags=re.M)
    if m:
        i, depth, j = m.start() + src[m.start():].index("("), 0, None
        k = i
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
    return re.sub(r'("TITLEBLOCK_TEXT"\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+)"-{6,}"', lambda mm: f'{mm.group(1)}"{drg}"', src, count=1)


def _component_entry(ctx: Any, cid: str, label: str, stem: str, tier: int, idx: int) -> dict[str, Any]:
    from app.rebar_autolisp_engine import build_component_lsp_payload_from_gfc_ctx

    pl = build_component_lsp_payload_from_gfc_ctx(ctx, cid, label, stem, idx)
    return {"id": f"C_{cid.upper()}", "tier": tier, "tier_name": TIER_NAMES[tier], "kind": "component",
            "component": cid, "title": label, "file_stem": stem, "has_bbs": True, "geometry_basis": "PARAMETRIC",
            "payload": pl}


def build_modular_lsp_pack(ctx: Any) -> list[dict[str, Any]]:
    """Assemble the active 3-Tier pack for the current bridge (manifest only; render lazily)."""
    bt = str(getattr(ctx, "bridge_type", "tbeam") or "tbeam").lower()
    n_sp = max(1, len(getattr(ctx, "spans_mm", None) or [1]))
    basis = geometry_basis(ctx)
    tm = _ctx_title_meta(ctx)
    out: list[dict[str, Any]] = []

    def consultant(sid: str) -> dict[str, Any]:
        sh = SHEET_BY_ID[sid]
        return {"id": sid, "tier": sh["tier"], "tier_name": TIER_NAMES[sh["tier"]], "kind": "consultant",
                "title": sh["title"], "file_stem": Path(sh["file"]).stem, "cmd": sh["cmd"], "has_bbs": sh["has_bbs"],
                "geometry_basis": basis, "drawing_no": f"{tm['prefix']}/{sid}"}

    if bt == "boxb":
        out.append(_component_entry(ctx, "box_2cell", "RCC Box Bridge / Culvert", "01_BOX_CULVERT_SD", 1, 1))
        return out

    # ---- Tier 1: Superstructure
    if bt == "psci":
        out += [consultant(s) for s in ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10")]
        out.append(_component_entry(ctx, "psci_girder", "Parametric PSC I-Girder SD (live span)", "01_PSC_L_GIRDER_SD", 1, 1))
    elif bt == "tbeam":
        out.append(_component_entry(ctx, "tbeam_3g", "RCC T-Beam Girder & Deck", "01_RCC_TBEAM_SD", 1, 1))
        out.append(_component_entry(ctx, "cross_girder", "End & Int. Cross Girder", "03_CROSS_GIRDER_SD", 1, 2))
    elif bt in ("box", "extra"):
        out.append(_component_entry(ctx, "psc_box_1cell", "PSC Box Girder & PT", "01_PSC_BOX_GIRDER_SD", 1, 1))
    elif bt == "slab":
        out.append(_component_entry(ctx, "solid_slab", "Solid / PSC Deck Slab", "01_SOLID_SLAB_SD", 1, 1))
    else:
        out.append(_component_entry(ctx, "solid_slab", "Composite RCC Deck & Barrier", "01_COMPOSITE_DECK_SD", 1, 1))
        out.append(_component_entry(ctx, "cross_girder", "End Diaphragm / Cross Beam", "02_CROSS_GIRDER_SD", 1, 2))

    # ---- Tier 2: Substructure
    out += [consultant(s) for s in ("SUB01", "SUB02", "SUB03")]
    if n_sp >= 2:
        out.append(_component_entry(ctx, "pier_cap", "RCC Pier Cap & Pedestals", "04_PIER_CAP_SD", 2, 4))
        p_type = str(getattr(ctx, "pier_type", "") or "circ").lower()
        if any(k in p_type for k in ("wall", "rect", "solid", "pylon", "portal")):
            out.append(_component_entry(ctx, "pier_rect", "Rectangular / Wall Pier", "05_PIER_SHAFT_SD", 2, 5))
        else:
            out.append(_component_entry(ctx, "pier_circ", "Circular RCC Pier Shaft", "05_PIER_SHAFT_SD", 2, 5))

    # ---- Tier 3: GAD + swappable foundation
    if bt == "psci":
        out += [consultant("GAD01"), consultant("GAD02")]
    fk = str(getattr(ctx, "abut_found_kind", "") or getattr(ctx, "found_kind", "") or "pile").lower()
    if any(k in fk for k in ("open", "raft", "spread", "shallow")):
        out.append(consultant("FDN01"))
    elif "well" in fk or "caisson" in fk:
        out.append(_component_entry(ctx, "well_caisson", "Well Caisson Foundation", "07_WELL_CAISSON_SD", 3, 7))
    else:
        out.append(_component_entry(ctx, "pile_cap", "RCC Pile Cap & Bored Piles", "07_PILE_CAP_SD", 3, 7))
    return out


def public_manifest(pack: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in e.items() if k != "payload"} for e in pack]


def render_pack_entry(entry: dict[str, Any], ctx: Any, theme: str = "white", include_pdf: bool = True) -> dict[str, Any]:
    from app.rebar_autolisp_engine import render_component_lsp_bundle, render_raw_lsp_bundle

    if entry["kind"] == "consultant":
        lsp = adapt_consultant_lsp(entry["id"], ctx, entry.get("drawing_no"))
        return render_raw_lsp_bundle(lsp, cmd_name=entry["cmd"], theme=theme, include_pdf=include_pdf, sheet_id=entry["id"])
    return render_component_lsp_bundle(entry["payload"], theme=theme, include_pdf=include_pdf)


def build_pack_zip(ctx: Any, theme: str = "white", pack: list[dict[str, Any]] | None = None) -> bytes:
    pack = pack if pack is not None else build_modular_lsp_pack(ctx)
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        idx_lines = ["DESIGN LINE SMART BRIDGE v6.39.0 - 3-TIER MODULAR AUTOLISP PACK (K-139)", ""]
        for e in pack:
            folder = f"{e['tier']:d}_{e['tier_name'].replace(' & ', '_').replace(' ', '_')}"
            r = render_pack_entry(e, ctx, theme=theme, include_pdf=True)
            stem = f"{e['id']}_{e['file_stem']}" if e["kind"] == "component" else e["file_stem"]
            zf.writestr(f"{folder}/{stem}.lsp", r["lsp_text"].encode("utf-8"))
            zf.writestr(f"{folder}/{stem}.dxf", r["dxf_bytes"])
            if r.get("pdf_bytes"):
                zf.writestr(f"{folder}/{stem}_{theme.upper()}.pdf", r["pdf_bytes"])
            idx_lines.append(f"[{e['tier_name']}] {e['id']:<14} {e['title']:<52} basis={e['geometry_basis']}")
        if (TEMPLATE_DIR / "AUTO_PLOT_PDF.lsp").exists():
            zf.writestr("AUTO_PLOT_PDF.lsp", (TEMPLATE_DIR / "AUTO_PLOT_PDF.lsp").read_bytes())
        idx_lines += ["", "AutoCAD: APPLOAD the .lsp, run its command, then PDFNOW (B/W A1) or PDFCOLOR."]
        zf.writestr("00_INDEX.txt", "\n".join(idx_lines).encode("utf-8"))
    return bio.getvalue()
