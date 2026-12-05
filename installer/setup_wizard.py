"""Native Zero-Admin Windows Setup Wizard for Design Line Smart Bridge v6.0.

Compiled into a single self-contained executable (`Design_Line_Smart_Bridge_Setup_v6.0.exe`)
that installs Design Line Smart Bridge cleanly on ANY Windows 10/11 64-bit PC:
  - No Python required on the target PC
  - No Administrator / UAC prompt required (installs to `%LOCALAPPDATA%\\Programs\\Design Line Smart Bridge`)
  - Creates Desktop & Start Menu shortcuts with custom Bridge icon
  - Registers natively in Windows Settings -> Apps -> Installed Apps with a clean Uninstaller
  - Supports `--silent --install-dir "<dir>" --no-launch --no-shortcuts --no-registry` for automated QA
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import zipfile
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None  # type: ignore[assignment]

APP_NAME = "Design Line Smart Bridge"
APP_VERSION = "6.35.0"
PUBLISHER = "Design Line Consultancy Services Pvt Ltd"
EXE_NAME = "DesignLineSmartBridge.exe"
UNINSTALL_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\DesignLineSmartBridge"


def _bundle_base() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def _default_install_dir() -> Path:
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        return Path(local_app) / "Programs" / APP_NAME
    return Path.home() / APP_NAME


def _ps_escape(val: str) -> str:
    return val.replace("'", "''")


def _create_shortcut(lnk_path: Path, target_exe: Path, icon_path: Path, work_dir: Path, desc: str) -> None:
    lnk_path.parent.mkdir(parents=True, exist_ok=True)
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$sc = $ws.CreateShortcut('{_ps_escape(str(lnk_path))}'); "
        f"$sc.TargetPath = '{_ps_escape(str(target_exe))}'; "
        f"$sc.WorkingDirectory = '{_ps_escape(str(work_dir))}'; "
        f"$sc.IconLocation = '{_ps_escape(str(icon_path))},0'; "
        f"$sc.Description = '{_ps_escape(desc)}'; "
        "$sc.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _write_uninstaller(install_dir: Path) -> Path:
    """Create a clean PowerShell + CMD Uninstaller inside the installed directory."""
    ps1_path = install_dir / "uninstall.ps1"
    cmd_path = install_dir / "Uninstall_Design_Line_Smart_Bridge.cmd"

    ps1_src = f"""param([switch]$Silent)
$ErrorActionPreference = 'SilentlyContinue'
if (-not $Silent) {{
    Add-Type -AssemblyName PresentationFramework
    $ans = [System.Windows.MessageBox]::Show(
        "Uninstall {APP_NAME} v{APP_VERSION} from this computer?`n(Your saved projects & settings in %LOCALAPPDATA%\\DesignLineSmartBridge will be kept safe.)",
        "Uninstall {APP_NAME}",
        [System.Windows.MessageBoxButton]::YesNo,
        [System.Windows.MessageBoxImage]::Question
    )
    if ($ans -ne [System.Windows.MessageBoxResult]::Yes) {{ exit 0 }}
}}

Get-Process -Name "DesignLineSmartBridge" -ErrorAction SilentlyContinue | Stop-Process -Force

$deskLnk = Join-Path ([Environment]::GetFolderPath('Desktop')) "{APP_NAME}.lnk"
if (Test-Path $deskLnk) {{ Remove-Item -LiteralPath $deskLnk -Force }}

$smDir = Join-Path ([Environment]::GetFolderPath('Programs')) "{APP_NAME}"
if (Test-Path $smDir) {{ Remove-Item -LiteralPath $smDir -Recurse -Force }}

Remove-Item -Path "HKCU:\\{UNINSTALL_REG_KEY}" -Force -ErrorAction SilentlyContinue

$targetDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process cmd.exe -WindowStyle Hidden -ArgumentList "/c ping 127.0.0.1 -n 3 >nul & rmdir /s /q `"$targetDir`""

if (-not $Silent) {{
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show(
        "{APP_NAME} has been uninstalled cleanly.",
        "Uninstall Complete",
        [System.Windows.MessageBoxButton]::OK,
        [System.Windows.MessageBoxImage]::Information
    ) | Out-Null
}}
"""
    ps1_path.write_text(ps1_src, encoding="utf-8")

    cmd_src = (
        "@echo off\r\n"
        'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1" %*\r\n'
    )
    cmd_path.write_text(cmd_src, encoding="utf-8")
    return cmd_path


def _register_windows_uninstall(install_dir: Path, icon_path: Path, uninstaller_cmd: Path, size_kb: int) -> None:
    if winreg is None:
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY) as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, str(icon_path))
        winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, f'"{uninstaller_cmd}"')
        winreg.SetValueEx(k, "QuietUninstallString", 0, winreg.REG_SZ, f'"{uninstaller_cmd}" -Silent')
        winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, max(1024, int(size_kb)))
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)


def perform_install(
    install_dir: Path,
    create_desktop: bool = True,
    create_start_menu: bool = True,
    register_uninstall: bool = True,
    progress_cb=None,
) -> Path:
    """Extract embedded payload & finalize shortcuts + Windows Uninstall registration."""
    def _prog(pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb(pct, msg)

    payload_zip = _bundle_base() / "payload.zip"
    if not payload_zip.is_file():
        raise FileNotFoundError(f"Installer payload missing: {payload_zip}")

    _prog(4, "Preparing installation directory...")
    install_dir = install_dir.expanduser().resolve()

    # Stop any running older instance cleanly before overwriting files
    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", EXE_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass

    install_dir.mkdir(parents=True, exist_ok=True)

    total_bytes = 0
    with zipfile.ZipFile(payload_zip, "r") as zf:
        members = zf.infolist()
        n_total = max(1, len(members))
        for idx, info in enumerate(members, 1):
            # Guard against zip-slip
            dest = (install_dir / info.filename).resolve()
            if install_dir not in dest.parents and dest != install_dir:
                continue
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_f, open(dest, "wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f, length=262144)
                total_bytes += info.file_size
            if idx % 15 == 0 or idx == n_total:
                pct = 6 + int(78 * idx / n_total)
                _prog(pct, f"Extracting files ({idx}/{n_total})...")

    exe_path = install_dir / EXE_NAME
    if not exe_path.is_file():
        raise FileNotFoundError(f"Expected executable not found after extract: {exe_path}")

    ico_path = install_dir / "_internal" / "assets" / "app_icon.ico"
    if not ico_path.is_file():
        ico_path = exe_path

    _prog(88, "Creating Uninstaller...")
    uninst_cmd = _write_uninstaller(install_dir)

    if create_desktop:
        _prog(91, "Creating Desktop shortcut...")
        desk = Path(os.path.expandvars(r"%USERPROFILE%\Desktop"))
        _create_shortcut(
            desk / f"{APP_NAME}.lnk",
            exe_path,
            ico_path,
            install_dir,
            f"{APP_NAME} v{APP_VERSION} — IRC Bridge Design, 3D Rebar & MIDAS Suite",
        )

    if create_start_menu:
        _prog(94, "Creating Start Menu shortcuts...")
        sm_dir = Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs")) / APP_NAME
        _create_shortcut(
            sm_dir / f"{APP_NAME}.lnk",
            exe_path,
            ico_path,
            install_dir,
            f"Launch {APP_NAME} v{APP_VERSION}",
        )
        _create_shortcut(
            sm_dir / f"Uninstall {APP_NAME}.lnk",
            uninst_cmd,
            ico_path,
            install_dir,
            f"Uninstall {APP_NAME}",
        )

    if register_uninstall:
        _prog(97, "Registering in Windows Installed Apps...")
        _register_windows_uninstall(install_dir, ico_path, uninst_cmd, max(1024, total_bytes // 1024))

    _prog(100, "Installation Complete!")
    return exe_path


def run_gui_wizard() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(f"{APP_NAME} v{APP_VERSION} — Setup")
    root.geometry("540x390")
    root.resizable(False, False)
    root.configure(bg="#f4f7f5")

    try:
        ico = _bundle_base() / "app_icon.ico"
        if ico.is_file():
            root.iconbitmap(str(ico))
    except Exception:
        pass

    # Top brand header
    hdr = tk.Frame(root, bg="#0f5132", height=84)
    hdr.pack(fill="x")
    hdr.pack_propagate(False)
    tk.Label(
        hdr,
        text=APP_NAME,
        font=("Segoe UI", 16, "bold"),
        bg="#0f5132",
        fg="#ffffff",
    ).pack(anchor="w", padx=22, pady=(16, 2))
    tk.Label(
        hdr,
        text=f"Version {APP_VERSION} · Universal Windows 10/11 Setup (No Python or Admin Required)",
        font=("Segoe UI", 9.5),
        bg="#0f5132",
        fg="#d1fae5",
    ).pack(anchor="w", padx=22)

    body = tk.Frame(root, bg="#f4f7f5", padx=22, pady=16)
    body.pack(fill="both", expand=True)

    tk.Label(
        body,
        text="This wizard installs Design Line Smart Bridge on your computer — complete with\n"
             "IRC Stage-1 Design, 1:1 3D Bridge & Rebar Studio (53 Templates), MIDAS Civil NX\n"
             "Connector, AutoCAD R2018 DXF/PDF Drawings, and Voice-Enabled AI Assistants.",
        font=("Segoe UI", 9.5),
        bg="#f4f7f5",
        fg="#1e293b",
        justify="left",
    ).pack(anchor="w", pady=(0, 12))

    tk.Label(
        body,
        text="Installation Folder:",
        font=("Segoe UI", 9.5, "bold"),
        bg="#f4f7f5",
        fg="#0f172a",
    ).pack(anchor="w")

    dir_var = tk.StringVar(value=str(_default_install_dir()))
    dir_row = tk.Frame(body, bg="#f4f7f5")
    dir_row.pack(fill="x", pady=(4, 10))
    dir_entry = tk.Entry(dir_row, textvariable=dir_var, font=("Segoe UI", 9.5), relief="solid", bd=1)
    dir_entry.pack(side="left", fill="x", expand=True, ipady=4)

    def _browse() -> None:
        chosen = filedialog.askdirectory(initialdir=dir_var.get(), title="Select Installation Folder")
        if chosen:
            dir_var.set(chosen)

    browse_btn = tk.Button(dir_row, text="Browse...", font=("Segoe UI", 9), padx=10, command=_browse)
    browse_btn.pack(side="left", padx=(8, 0))

    desk_var = tk.BooleanVar(value=True)
    sm_var = tk.BooleanVar(value=True)
    launch_var = tk.BooleanVar(value=True)

    tk.Checkbutton(body, text="Create Desktop Shortcut", variable=desk_var, bg="#f4f7f5", font=("Segoe UI", 9.5)).pack(anchor="w")
    tk.Checkbutton(body, text="Create Start Menu Shortcut & Windows Uninstaller", variable=sm_var, bg="#f4f7f5", font=("Segoe UI", 9.5)).pack(anchor="w")
    tk.Checkbutton(body, text=f"Launch {APP_NAME} immediately after setup", variable=launch_var, bg="#f4f7f5", font=("Segoe UI", 9.5)).pack(anchor="w", pady=(0, 10))

    pbar = ttk.Progressbar(body, mode="determinate", maximum=100)
    pbar.pack(fill="x", pady=(2, 4))
    status_var = tk.StringVar(value="Ready to install.")
    tk.Label(body, textvariable=status_var, font=("Segoe UI", 9), bg="#f4f7f5", fg="#475569").pack(anchor="w")

    btn_bar = tk.Frame(root, bg="#e2e8f0", height=54, padx=22)
    btn_bar.pack(fill="x", side="bottom")
    btn_bar.pack_propagate(False)

    installed_exe: list[Path] = []

    def _start_install() -> None:
        install_btn.config(state="disabled")
        cancel_btn.config(state="disabled")
        browse_btn.config(state="disabled")
        dir_entry.config(state="disabled")

        def _worker() -> None:
            try:
                exe_p = perform_install(
                    install_dir=Path(dir_var.get()),
                    create_desktop=desk_var.get(),
                    create_start_menu=sm_var.get(),
                    register_uninstall=True,
                    progress_cb=lambda pct, msg: root.after(0, lambda p=pct, m=msg: (pbar.config(value=p), status_var.set(m))),
                )
                installed_exe.append(exe_p)
                root.after(0, _on_success)
            except Exception as exc:
                root.after(0, lambda e=exc: _on_fail(str(e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_success() -> None:
        install_btn.config(text="Finish", state="normal", command=_finish)
        cancel_btn.config(state="disabled")
        status_var.set("Installation complete! Click Finish to continue.")

    def _on_fail(msg: str) -> None:
        messagebox.showerror("Installation Failed", msg)
        install_btn.config(state="normal")
        cancel_btn.config(state="normal")
        browse_btn.config(state="normal")
        dir_entry.config(state="normal")
        status_var.set("Error: " + msg)

    def _finish() -> None:
        if launch_var.get() and installed_exe:
            try:
                subprocess.Popen([str(installed_exe[0])], cwd=str(installed_exe[0].parent))
            except Exception:
                pass
        root.destroy()

    cancel_btn = tk.Button(btn_bar, text="Cancel", font=("Segoe UI", 9.5), padx=14, pady=5, command=root.destroy)
    cancel_btn.pack(side="right", pady=10, padx=(8, 0))

    install_btn = tk.Button(
        btn_bar,
        text="Install Now",
        font=("Segoe UI", 9.5, "bold"),
        bg="#0f766e",
        fg="#ffffff",
        activebackground="#115e59",
        activeforeground="#ffffff",
        relief="flat",
        padx=18,
        pady=6,
        cursor="hand2",
        command=_start_install,
    )
    install_btn.pack(side="right", pady=10)

    root.mainloop()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} v{APP_VERSION} Setup")
    parser.add_argument("--silent", action="store_true", help="Install silently without GUI")
    parser.add_argument("--install-dir", type=str, default="", help="Target installation folder")
    parser.add_argument("--no-shortcuts", action="store_true", help="Do not create Desktop/Start Menu shortcuts")
    parser.add_argument("--no-registry", action="store_true", help="Do not write HKCU Uninstall registry key")
    parser.add_argument("--no-launch", action="store_true", help="Do not launch app after silent install")
    args = parser.parse_args()

    if args.silent:
        target = Path(args.install_dir) if args.install_dir else _default_install_dir()
        exe_p = perform_install(
            install_dir=target,
            create_desktop=not args.no_shortcuts,
            create_start_menu=not args.no_shortcuts,
            register_uninstall=not args.no_registry,
            progress_cb=lambda pct, msg: print(f"[{pct:3d}%] {msg}"),
        )
        print(f"INSTALLED_OK: {exe_p}")
        if not args.no_launch:
            subprocess.Popen([str(exe_p)], cwd=str(exe_p.parent))
        return 0

    return run_gui_wizard()


if __name__ == "__main__":
    raise SystemExit(main())
