"""Safe local status & launcher helpers for MIDAS Civil NX, CIM V210, and CAD INFRA-DESIGN (Portable v6.0)."""

from __future__ import annotations

import csv
import io
import os
import subprocess
from pathlib import Path
from typing import Any

try:
    import winreg
except ImportError:
    winreg = None  # type: ignore[assignment]

from app.app_paths import BUNDLE_ROOT, DATA_ROOT

PROJECT_ROOT = BUNDLE_ROOT


def _process_running(names: list[str]) -> dict[str, bool]:
    """Check running Windows processes quickly via psutil (tasklist CSV fallback)."""
    res = {n: False for n in names}
    wanted = {n.strip().lower().removesuffix(".exe"): n for n in names}
    running_stems: set[str] = set()

    try:
        import psutil

        for proc in psutil.process_iter(["name"]):
            try:
                pname = (proc.info.get("name") or "").strip().lower().removesuffix(".exe")
                if pname:
                    running_stems.add(pname)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
    except ImportError:
        try:
            cp = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if cp.returncode == 0 and cp.stdout:
                for row in csv.reader(io.StringIO(cp.stdout)):
                    if row and row[0]:
                        running_stems.add(row[0].strip().lower().removesuffix(".exe"))
        except Exception:
            pass
    except Exception:
        pass

    for stem, orig_name in wanted.items():
        res[orig_name] = stem in running_stems
    return res


def _discover_midas_exe(exe_name: str, fallback_candidates: list[Path], reg_keywords: tuple[str, ...]) -> Path:
    """Discover MIDAS executable across standard drives & Windows Uninstall registry on any PC."""
    for c in fallback_candidates:
        try:
            if c.is_file():
                return c
        except OSError:
            continue

    if winreg is not None:
        uninstall_paths = (
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        )
        for hive, subkey in uninstall_paths:
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as root:
                    idx = 0
                    while True:
                        try:
                            name = winreg.EnumKey(root, idx)
                            idx += 1
                        except OSError:
                            break
                        try:
                            with winreg.OpenKey(root, name, 0, winreg.KEY_READ) as k:
                                disp, _ = winreg.QueryValueEx(k, "DisplayName")
                                d_low = str(disp or "").lower()
                                if not any(kw in d_low for kw in reg_keywords):
                                    continue
                                for val_name in ("InstallLocation", "DisplayIcon"):
                                    try:
                                        raw_v, _ = winreg.QueryValueEx(k, val_name)
                                        s_v = str(raw_v or "").strip().strip('"').split(",")[0]
                                        if not s_v:
                                            continue
                                        p = Path(s_v)
                                        if p.is_file() and p.name.lower() == exe_name.lower():
                                            return p
                                        if p.is_dir():
                                            direct = p / exe_name
                                            if direct.is_file():
                                                return direct
                                            nested = p / "MIDAS CIVIL NX" / exe_name
                                            if nested.is_file():
                                                return nested
                                    except OSError:
                                        continue
                        except OSError:
                            continue
            except OSError:
                continue

    return fallback_candidates[0]


def get_cim_cad_status() -> dict[str, Any]:
    appdata = Path(os.path.expandvars("%APPDATA%"))
    localappdata = Path(os.path.expandvars("%LOCALAPPDATA%"))
    prog_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    prog_x86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))

    civil_exe = _discover_midas_exe(
        "CVLw.exe",
        [
            prog_files / "MIDAS" / "MIDAS CIVIL NX" / "MIDAS CIVIL NX" / "CVLw.exe",
            prog_files / "MIDAS" / "MIDAS CIVIL NX" / "CVLw.exe",
            prog_files / "MIDAS" / "midas Civil" / "CVLw.exe",
            Path(r"D:\Program Files\MIDAS\MIDAS CIVIL NX\MIDAS CIVIL NX\CVLw.exe"),
            prog_x86 / "MIDAS" / "MIDAS CIVIL NX" / "CVLw.exe",
        ],
        ("civil nx", "midas civil"),
    )
    cim_exe = _discover_midas_exe(
        "CIM.exe",
        [
            appdata / "MIDAS" / "MIDAS CIM" / "CIM.exe",
            localappdata / "MIDAS" / "MIDAS CIM" / "CIM.exe",
            prog_files / "MIDAS" / "MIDAS CIM" / "CIM.exe",
        ],
        ("midas cim",),
    )
    cad_id_exe = _discover_midas_exe(
        "midasInfraDesign.exe",
        [
            appdata / "MIDAS" / "midas InfraDesign" / "midasInfraDesign.exe",
            localappdata / "MIDAS" / "midas InfraDesign" / "midasInfraDesign.exe",
            prog_files / "MIDAS" / "midas InfraDesign" / "midasInfraDesign.exe",
        ],
        ("infradesign", "infra-design", "cad infra"),
    )

    procs = _process_running(["CVLw", "CIM", "midasInfraDesign", "MDesk"])

    cim_api_enabled = False
    if winreg is not None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\MIDAS\midas CIM\APISetting", 0, winreg.KEY_READ) as k:
                val, _ = winreg.QueryValueEx(k, "ConnectAPIServer")
                cim_api_enabled = str(val).strip().lower() in ("yes", "1", "true")
        except OSError:
            pass

    return {
        "civil_nx": {
            "installed": civil_exe.exists(),
            "exe": str(civil_exe),
            "running": procs["CVLw"],
        },
        "cim_v210": {
            "installed": cim_exe.exists(),
            "exe": str(cim_exe),
            "running": procs["CIM"],
            "api_server_enabled": cim_api_enabled,
        },
        "cad_infra_design": {
            "installed": cad_id_exe.exists(),
            "exe": str(cad_id_exe),
            "running": procs["midasInfraDesign"],
        },
        "mdesk_running": procs["MDesk"],
    }


def open_project_subpath(target_path: str) -> dict[str, Any]:
    """Safely open a directory or file inside DATA_ROOT or BUNDLE_ROOT via Windows Explorer on explicit user click."""
    p = Path(target_path).resolve()
    allowed_roots = [DATA_ROOT.resolve(), BUNDLE_ROOT.resolve()]
    if not any(p == r or r in p.parents for r in allowed_roots):
        raise ValueError("Path outside application workspace is not allowed.")
    if not p.exists():
        raise FileNotFoundError(f"Path does not exist: {p}")
    if hasattr(os, "startfile"):
        os.startfile(str(p))  # noqa: S606 - user-initiated Explorer open within sandboxed root
    else:
        subprocess.Popen(["xdg-open", str(p)])
    return {"ok": True, "opened": str(p)}


def launch_desktop_app(which: str) -> dict[str, Any]:
    """Launch MIDAS CIM or CAD INFRA-DESIGN cleanly when explicitly clicked by user."""
    st = get_cim_cad_status()
    info = st.get(which)
    if not info or not info.get("installed"):
        return {"ok": False, "error": f"{which} executable is not installed on this PC."}
    if info.get("running"):
        return {"ok": True, "already_running": True, "exe": info["exe"]}
    subprocess.Popen([info["exe"]], cwd=str(Path(info["exe"]).parent))
    return {"ok": True, "started": True, "exe": info["exe"]}
