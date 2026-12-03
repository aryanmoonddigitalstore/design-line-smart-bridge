"""Build Universal Self-Contained Windows Installer + Portable ZIP for Design Line Smart Bridge v6.9.

Produces inside `C:\\Users\\LAPTOP PC\\Downloads\\Design_Line_Smart_Bridge_Installer_v6.9\\`:
  1. `Design_Line_Smart_Bridge_Setup_v6.9.exe`    — Single-file Windows 10/11 GUI Installer (no Python/Admin needed!)
  2. `Design_Line_Smart_Bridge_Portable_v6.9.zip` — Extract-and-run portable folder
  3. `README_Install_Guide.txt`                   — Simple Hindi + English Setup & First-Run Guide

Strictly excludes ALL private developer files (`.env`, API keys, `KAPIL_SIR_INSTRUCTIONS.md`,
private client `user_docs/`, `runs/`, `Start_Public_Link_bridge_aakalaninfra.bat`).
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUILD_WORK = PROJECT_ROOT / "build_release_v6"
RELEASE_DIR = Path(r"C:\Users\LAPTOP PC\Downloads\Design_Line_Smart_Bridge_Installer_v6.9")

EXCLUDED_DOCS = {
    "kapil_sir_instructions.md",
    "00_project_guidelines_and_decisions.md",
    "08_gemini_web_civil_nx_api_training_prompt.md",
}

HIDDEN_IMPORTS = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "anyio._backends._asyncio",
    "starlette.responses",
    "starlette.staticfiles",
    "multipart",
    "python_multipart",
    "email.mime.multipart",
    "email.mime.text",
    "ezdxf",
    "ezdxf.addons.drawing",
    "ezdxf.addons.drawing.matplotlib",
    "matplotlib.backends.backend_agg",
    "matplotlib.backends.backend_pdf",
    "PIL._tkinter_finder",
    "gtts",
    "openpyxl",
    "pypdf",
    "docx",
    "reportlab",
    "reportlab.platypus",
    "reportlab.lib",
    "reportlab.pdfgen",
    "fitz",
    "psutil",
    "httpx",
    "requests",
    "sqlite3",
    "tkinter",
    "tkinter.ttk",
    "app.server",
    "app.app_paths",
    "app.user_settings",
    "app.ai_voice",
    "app.ai_copilot",
    "app.ai_closed_loop",
    "app.bridge_3d_pure_dxf_exporter",
    "app.bridge_schema",
    "app.cim_connector",
    "app.cim_pack_generator",
    "app.design_report_generator",
    "app.html_wrapper",
    "app.kb_index",
    "app.llm_provider",
    "app.parametric_gfc_context",
    "app.parametric_gfc_dxf_engine",
    "app.rebar_ai_architect",
    "app.rebar_auto_optimizer",
    "app.rebar_builtin_catalog",
    "app.rebar_section_slicer_dxf",
    "app.rebar_spec_v2",
    "app.rebar_spray_engine",
    "app.rebar_studio_engine",
    "app.rebar_template_store",
    "app.segment_ast_checker",
    "app.survey_intake",
    "app.civil_nx_builders",
    "app.civil_nx_builders.common",
    "app.civil_nx_builders.psc_bridges",
    "app.civil_nx_builders.rcc_bridges",
    "app.civil_nx_builders.steel_composite",
    "app.civil_nx_builders.steel_truss_longspan",
    "app.civil_nx_builders.substructure_3d",
    "app.civil_nx_builders.tbeam_full_3d",
    "backend.midas_connector",
]

EXCLUDED_MODULES = [
    "torch",
    "torchaudio",
    "torchvision",
    "tensorflow",
    "scipy",
    "pandas",
    "sklearn",
    "cv2",
    "playwright",
    "pytest",
    "IPython",
    "jupyter",
    "notebook",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "wx",
    "faster_whisper",
    "ctranslate2",
    "onnxruntime",
    "av",
    "tokenizers",
    "huggingface_hub",
    "sympy",
    "numba",
    "lxml",
    "google.genai",
    "anthropic",
    "openai",
    "chromadb",
]


def _stage_clean_docs(dst_docs: Path) -> int:
    dst_docs.mkdir(parents=True, exist_ok=True)
    src_docs = PROJECT_ROOT / "docs"
    count = 0
    if src_docs.is_dir():
        for p in sorted(src_docs.glob("*.md")):
            if p.name.lower() in EXCLUDED_DOCS:
                continue
            shutil.copy2(p, dst_docs / p.name)
            count += 1
    return count


def _run_pyinstaller(args: list[str]) -> None:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", *args]
    print(">> Running:", " ".join(cmd[:10]), "...")
    cp = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if cp.returncode != 0:
        raise RuntimeError(f"PyInstaller failed with exit code {cp.returncode}")


def main() -> int:
    # 1. Verify bundled read-only Base HTML matches Downloads master (809,216 B)
    bundled_html = PROJECT_ROOT / "assets" / "Design Line Smart Bridge.html"
    if not bundled_html.is_file() or bundled_html.stat().st_size != 809_216:
        raise FileNotFoundError(f"Bundled Base HTML missing or wrong size: {bundled_html}")

    # 2. Generate crisp Bridge .ico icon
    sys.path.insert(0, str(PROJECT_ROOT / "installer"))
    from make_icon import generate_bridge_icon

    ico_path = generate_bridge_icon(PROJECT_ROOT / "assets" / "app_icon.ico")
    print(f"[1/5] Icon ready: {ico_path}")

    # 3. Prepare clean staging directory
    if BUILD_WORK.exists():
        shutil.rmtree(BUILD_WORK, ignore_errors=True)
    BUILD_WORK.mkdir(parents=True, exist_ok=True)
    stage_docs = BUILD_WORK / "clean_docs"
    n_docs = _stage_clean_docs(stage_docs)
    print(f"[2/5] Staged {n_docs} clean technical docs (0 personal/internal files)")

    # 4. Build Standalone Desktop App (`DesignLineSmartBridge.exe` + `_internal/`)
    app_dist = BUILD_WORK / "app_dist"
    app_work = BUILD_WORK / "app_build"
    app_spec = BUILD_WORK / "spec"
    app_args = [
        "--onedir",
        "--windowed",
        "--name", "DesignLineSmartBridge",
        "--icon", str(ico_path),
        "--distpath", str(app_dist),
        "--workpath", str(app_work),
        "--specpath", str(app_spec),
        "--add-data", f"{PROJECT_ROOT / 'frontend'};frontend",
        "--add-data", f"{PROJECT_ROOT / 'assets'};assets",
        "--add-data", f"{PROJECT_ROOT / 'knowledge_base' / 'seed_corpus'};knowledge_base/seed_corpus",
        "--add-data", f"{stage_docs};docs",
        "--collect-data", "ezdxf",
        "--collect-data", "gtts",
    ]
    for hi in HIDDEN_IMPORTS:
        app_args.extend(["--hidden-import", hi])
    for ex in EXCLUDED_MODULES:
        app_args.extend(["--exclude-module", ex])
    app_args.append(str(PROJECT_ROOT / "launch_smart_bridge_app.py"))

    print("[3/5] Building standalone DesignLineSmartBridge.exe (PyInstaller onedir)...")
    _run_pyinstaller(app_args)

    app_folder = app_dist / "DesignLineSmartBridge"
    if not (app_folder / "DesignLineSmartBridge.exe").is_file():
        raise RuntimeError("DesignLineSmartBridge.exe was not produced!")

    # Verify ZERO secrets/personal files leaked into standalone bundle!
    for forbidden in (".env", "KAPIL_SIR_INSTRUCTIONS.md", "super_instructions.json", "rebar_templates_store.json"):
        matches = list(app_folder.rglob(forbidden))
        if matches:
            raise RuntimeError(f"SECURITY VIOLATION: Forbidden file found in bundle: {matches}")

    # 5. Compress standalone app into LZMA payload.zip (and also Portable ZIP)
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    payload_zip = BUILD_WORK / "payload.zip"
    portable_zip = RELEASE_DIR / "Design_Line_Smart_Bridge_Portable_v6.9.zip"
    print("[4/5] Compressing LZMA installer payload & Portable ZIP...")
    with zipfile.ZipFile(payload_zip, "w", compression=zipfile.ZIP_LZMA, compresslevel=6) as zf_pay, \
         zipfile.ZipFile(portable_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf_port:
        for f in sorted(app_folder.rglob("*")):
            if f.is_file():
                rel = f.relative_to(app_folder).as_posix()
                zf_pay.write(f, arcname=rel)
                zf_port.write(f, arcname=f"Design_Line_Smart_Bridge_v6.9/{rel}")

    print(f"    Payload LZMA size: {payload_zip.stat().st_size / (1024 * 1024):.2f} MB")
    print(f"    Portable ZIP size: {portable_zip.stat().st_size / (1024 * 1024):.2f} MB")

    # 6. Build Single-File Windows Setup Wizard (`Design_Line_Smart_Bridge_Setup_v6.9.exe`)
    setup_dist = BUILD_WORK / "setup_dist"
    setup_work = BUILD_WORK / "setup_build"
    setup_args = [
        "--onefile",
        "--windowed",
        "--name", "Design_Line_Smart_Bridge_Setup_v6.9",
        "--icon", str(ico_path),
        "--distpath", str(setup_dist),
        "--workpath", str(setup_work),
        "--specpath", str(app_spec),
        "--add-data", f"{payload_zip};.",
        "--add-data", f"{ico_path};.",
        str(PROJECT_ROOT / "installer" / "setup_wizard.py"),
    ]
    print("[5/5] Building single-file Design_Line_Smart_Bridge_Setup_v6.9.exe...")
    _run_pyinstaller(setup_args)

    setup_exe_src = setup_dist / "Design_Line_Smart_Bridge_Setup_v6.9.exe"
    setup_exe_dst = RELEASE_DIR / "Design_Line_Smart_Bridge_Setup_v6.9.exe"
    shutil.copy2(setup_exe_src, setup_exe_dst)

    # Write clean Hindi + English Install & Usage Guide
    readme_txt = """========================================================================
  DESIGN LINE SMART BRIDGE v6.9 — UNIVERSAL WINDOWS 10 / 11 INSTALLER
========================================================================

1. किसी भी Windows 10 / 11 (64-bit) PC पर इंस्टॉल कैसे करें:
   - केवल `Design_Line_Smart_Bridge_Setup_v6.9.exe` पर डबल-क्लिक करें।
   - Python, pip, Git या Administrator Password की कोई आवश्यकता नहीं है।
   - `Install Now` दबाएँ -> Desktop और Start Menu पर आइकन अपने-आप बन जाएगा।
   - Windows Settings -> Apps -> Installed Apps से कभी भी साफ़ Uninstall कर सकते हैं।

2. पोर्टेबल (बिना इंस्टॉल किए पेनड्राइव / फ़ोल्डर से चलाना):
   - `Design_Line_Smart_Bridge_Portable_v6.9.zip` को किसी भी फ़ोल्डर में Extract करें
     और अंदर मौजूद `DesignLineSmartBridge.exe` पर डबल-क्लिक करें।

3. पहली बार चलाने पर वैकल्पिक सेटिंग्स (ऊपर दाईं ओर `⚙ Settings` बटन):
   - AI Assistant (DeepSeek / Gemini): ऑनलाइन AI चैट के लिए अपनी DeepSeek या Gemini
     API Key `⚙ Settings` में डालकर Save करें (`Test AI Connection` से तुरंत जाँचें)।
     (बिना API Key के भी Stage-1 डिज़ाइन, 3D मॉडल, 53 Rebar Templates, AutoCAD DXF/PDF
     और लोकल Knowledge Base 100% ऑफ़लाइन चलते हैं।)
   - MIDAS Civil NX (वैकल्पिक): यदि इस PC पर MIDAS Civil NX इंस्टॉल है, तो Civil NX में
     New Project खोलकर `Apps -> API -> API Settings -> Connect` चालू करें — ऐप अपने-आप
     कनेक्ट हो जाएगा (या `⚙ Settings` में मैनुअल URL/MAPI-Key डाल सकते हैं)।
   - Firm / Drawing Titleblock: अपनी कंपनी/कंसल्टेंसी का नाम `⚙ Settings` में सेव करें
     ताकि Stage-3 की सभी AutoCAD DXF/PDF शीट्स पर आपका नाम प्रिंट हो।

4. आपका डेटा कहाँ सेव होता है:
   - `%LOCALAPPDATA%\\DesignLineSmartBridge` (हर यूज़र का सुरक्षित निजी फ़ोल्डर —
     ऐप अपडेट या अनइंस्टॉल करने पर भी आपके प्रोजेक्ट्स और टेम्पलेट्स सुरक्षित रहते हैं।)
"""
    (RELEASE_DIR / "README_Install_Guide.txt").write_text(readme_txt, encoding="utf-8")

    sha_setup = hashlib.sha256(setup_exe_dst.read_bytes()).hexdigest()
    print("\n=== BUILD COMPLETE ===")
    print(f"Setup EXE : {setup_exe_dst} ({setup_exe_dst.stat().st_size / (1024 * 1024):.2f} MB)")
    print(f"SHA-256   : {sha_setup}")
    print(f"Portable  : {portable_zip} ({portable_zip.stat().st_size / (1024 * 1024):.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
