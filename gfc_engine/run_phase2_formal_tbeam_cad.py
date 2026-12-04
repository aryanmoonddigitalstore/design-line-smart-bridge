r"""Phase 2 Standalone Runner & Strict Auditor for Formal 5-Sheet RCC Bulb T-Girder GFC CAD Suite.

Generates inside `C:\Users\LAPTOP PC\Downloads\GFC_Formal_Drawings_Phase2_RCC_TBeam_2026-11-25\`:
  • SH01_AIC_TB36_GAD_101.dxf + .pdf       (GAD-1: Elevation, Split Plan & Detail '1')
  • SH02_AIC_TB36_GAD_102.dxf + .pdf       (GAD-2: Midspan & Pier Sections, Bulb-T & Bearing Details)
  • SH03_AIC_TB36_RC_201_TGIRDER.dxf + .pdf (Main Bulb T-Girder, End-Block, Diaphragm R/F & Vector BBS)
  • SH04_AIC_TB36_RC_202_DECK.dxf + .pdf   (Split Top/Bottom Deck Slab, M40 Crash Barrier R/F & Vector BBS)
  • SH05_AIC_TB36_RC_203_SUB_PILE.dxf + .pdf (Pier P1, Concentric Abutment, Return Junction, Pile R/F & Vector BBS)
  • 00_COMPLETE_5_SHEET_FORMAL_GFC_SET_A3.pdf (Combined Master Vector A3 Binder)
  • 00_OPEN_SHEETS_IN_AUTOCAD.lsp          (Convenience AutoLISP helper for AutoCAD / midas iCAD)
  • phase2_strict_cad_audit.json           (Machine-verified 0-error / border / overlap audit report)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import pypdfium2 as pdfium

PROJ_ROOT = Path(r"C:\Users\LAPTOP PC\Desktop\Ajay Kundu app\Work_Done\Design_Line_Smart_Bridge_MIDAS")
sys.path.insert(0, str(PROJ_ROOT))

from gfc_engine.master_schema import BridgeGFCMaster  # noqa: E402
from gfc_engine.tbeam_sh01_sh02_gad import (  # noqa: E402
    build_formal_tbeam_sh01_gad1,
    build_formal_tbeam_sh02_gad2,
)
from gfc_engine.tbeam_sh03_sh04_sh05_rebar import (  # noqa: E402
    build_formal_tbeam_sh03_girder_rebar,
    build_formal_tbeam_sh04_deck_rebar,
    build_formal_tbeam_sh05_substructure_rebar,
)

MASTER_JSON = Path(r"C:\Users\LAPTOP PC\Downloads\GFC_Master_Engine_Phase1_2026-11-25\01_RCC_TBeam_2x18m_Bridge_GFC_Master.json")
OUT_DIR = Path(r"C:\Users\LAPTOP PC\Downloads\GFC_Formal_Drawings_Phase2_RCC_TBeam_2026-11-25")
SCR_PNG_DIR = Path(r"C:\Users\LAPTOP PC\.gemini\antigravity\brain\15c66a7d-0348-4643-9446-184e17bd0f87\scratch\phase2_png_audit")


def merge_pdfs(pdf_paths: list[Path], out_pdf: Path) -> None:
    merged = pdfium.PdfDocument.new()
    for p in pdf_paths:
        src = pdfium.PdfDocument(str(p))
        merged.import_pages(src)
        src.close()
    merged.save(str(out_pdf))
    merged.close()


def write_autolisp_helper(out_lsp: Path, dxf_names: list[str]) -> None:
    lines = [
        ";; DESIGN LINE CONSULTANCY SERVICES PVT LTD — Formal GFC Suite Quick Zoom/Layer Helper for AutoCAD / midas iCAD",
        "(defun c:AIC_PREP ()",
        "  (setvar \"CMDECHO\" 0)",
        "  (setvar \"LWDISPLAY\" 0)",
        "  (command \"_.ZOOM\" \"_E\")",
        "  (command \"_.REGENALL\")",
        "  (princ \"\\n[AIC GFC] Sheet extents zoomed and thin ISO lineweights set ready for plotting.\")",
        "  (princ)",
        ")",
        f";; Sheets in this Formal GFC Pack: {', '.join(dxf_names)}",
        "(princ \"\\nType AIC_PREP to zoom extents & refresh GFC sheet.\")(princ)",
    ]
    out_lsp.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SCR_PNG_DIR.mkdir(parents=True, exist_ok=True)

    master = BridgeGFCMaster.model_validate_json(MASTER_JSON.read_text(encoding="utf-8"))

    builders = [
        ("SH01_AIC_TB36_GAD_101", build_formal_tbeam_sh01_gad1),
        ("SH02_AIC_TB36_GAD_102", build_formal_tbeam_sh02_gad2),
        ("SH03_AIC_TB36_RC_201_TGIRDER", build_formal_tbeam_sh03_girder_rebar),
        ("SH04_AIC_TB36_RC_202_DECK", build_formal_tbeam_sh04_deck_rebar),
        ("SH05_AIC_TB36_RC_203_SUB_PILE", build_formal_tbeam_sh05_substructure_rebar),
    ]

    audit_list = []
    pdf_list: list[Path] = []
    dxf_names: list[str] = []

    for stem, fn in builders:
        sh = fn(master)
        dxf_p = OUT_DIR / f"{stem}.dxf"
        pdf_p = OUT_DIR / f"{stem}.pdf"
        png_p = SCR_PNG_DIR / f"{stem}.png"  # Keep scratch PNGs out of clean Downloads folder!
        res = sh.save_and_render(dxf_p, pdf_p, png_p, dpi=220)
        pdf_list.append(pdf_p)
        dxf_names.append(dxf_p.name)
        entry = {"sheet": stem, "dxf": str(dxf_p), "pdf": str(pdf_p), **res}
        audit_list.append(entry)
        print(
            f"[OK] {stem} | Dims={res['associative_dims']} | Err={res['dxf_audit_errors']} | "
            f"Border={res['within_a3_border']} {res['paper_bbox_mm']} | Overlaps={res['text_and_dim_overlaps']}"
        )
        if res["overlap_samples"]:
            print("   Overlap samples:", res["overlap_samples"])

    combined_pdf = OUT_DIR / "00_COMPLETE_5_SHEET_FORMAL_GFC_SET_A3.pdf"
    merge_pdfs(pdf_list, combined_pdf)
    write_autolisp_helper(OUT_DIR / "00_OPEN_SHEETS_IN_AUTOCAD.lsp", dxf_names)
    (OUT_DIR / "phase2_strict_cad_audit.json").write_text(json.dumps(audit_list, indent=2), encoding="utf-8")
    print(f"[OK] Combined 5-Sheet Master A3 PDF: {combined_pdf.name} ({combined_pdf.stat().st_size} B)")


if __name__ == "__main__":
    main()
