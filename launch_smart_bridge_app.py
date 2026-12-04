"""Universal Windows Desktop Application Launcher for Design Line Smart Bridge v6.0.

Works seamlessly in BOTH:
  - Installed Standalone Windows `.exe` (`DesignLineSmartBridge.exe`, zero Python required on target PC)
  - Source / Development Python mode (`python launch_smart_bridge_app.py`)

Features:
  - Single-instance detection: if Design Line Smart Bridge is already running on localhost,
    focuses/opens the browser immediately instead of starting a duplicate server.
  - Automatic free-port fallback (`8769` -> `8770..8799`) if another program uses port 8769.
  - Launches cleanly in Chrome/Edge desktop app window (full WebGL 3D, Microphone Speech Input,
    Audio Output, and AutoCAD DXF/PDF downloads) with automatic default-browser fallback.
  - Lightweight native Windows status/control window so closing it shuts down the local
    server cleanly with zero zombie background processes.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import json
import webbrowser
from pathlib import Path


def _bootstrap_paths() -> None:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and meipass not in sys.path:
            sys.path.insert(0, meipass)
    else:
        root = str(Path(__file__).resolve().parent)
        if root not in sys.path:
            sys.path.insert(0, root)


_bootstrap_paths()


def _check_our_server(port: int, timeout: float = 1.2) -> bool:
    """Return True ONLY if Design Line Smart Bridge itself is healthy on `127.0.0.1:port`."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=timeout) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            return bool(data.get("ok")) and "Design Line Smart Bridge" in str(data.get("service", ""))
    except Exception:
        return False


def _port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _choose_port(preferred: int) -> tuple[int, bool]:
    """Return `(port, already_running_our_app)`."""
    if _check_our_server(preferred):
        return preferred, True
    if _port_is_free(preferred):
        return preferred, False
    for p in range(preferred + 1, preferred + 31):
        if _check_our_server(p):
            return p, True
        if _port_is_free(p):
            return p, False
    return preferred, False


def _find_chromium_browser() -> str | None:
    """Find installed Edge or Chrome on Windows for clean desktop app window launch."""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]
    for c in candidates:
        try:
            if c.is_file():
                return str(c)
        except OSError:
            continue
    return shutil.which("msedge") or shutil.which("chrome")


def _open_app_ui(url: str, app_window: bool = True) -> None:
    """Open the Bridge Studio UI cleanly in Chrome/Edge desktop mode or default browser."""
    if app_window:
        exe = _find_chromium_browser()
        if exe:
            try:
                subprocess.Popen(
                    [exe, f"--app={url}", "--start-maximized"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                pass
    webbrowser.open(url)


def _run_control_window(url: str, data_dir: Path, version: str, stop_cb) -> None:
    """Show a clean lightweight native desktop status window so user can reopen/quit cleanly."""
    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception:
        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            stop_cb()
        return

    root = tk.Tk()
    root.title(f"Design Line Smart Bridge v{version}")
    root.geometry("430x255")
    root.resizable(False, False)
    root.configure(bg="#f4f7f5")

    # Apply icon if available
    try:
        from app.app_paths import ASSETS_DIR
        ico = ASSETS_DIR / "app_icon.ico"
        if ico.is_file():
            root.iconbitmap(str(ico))
    except Exception:
        pass

    hdr = tk.Frame(root, bg="#0f5132", height=62)
    hdr.pack(fill="x")
    hdr.pack_propagate(False)
    tk.Label(
        hdr,
        text="Design Line Smart Bridge",
        font=("Segoe UI", 14, "bold"),
        bg="#0f5132",
        fg="#ffffff",
    ).pack(anchor="w", padx=16, pady=(10, 0))
    tk.Label(
        hdr,
        text=f"Version {version} · IRC Bridge Design, 3D Rebar & MIDAS Suite",
        font=("Segoe UI", 9),
        bg="#0f5132",
        fg="#d1fae5",
    ).pack(anchor="w", padx=16, pady=(0, 6))

    body = tk.Frame(root, bg="#f4f7f5", padx=16, pady=14)
    body.pack(fill="both", expand=True)

    tk.Label(
        body,
        text=f"●  Local Studio Running at {url}",
        font=("Segoe UI", 10, "bold"),
        bg="#f4f7f5",
        fg="#0f5132",
    ).pack(anchor="w")

    tk.Label(
        body,
        text=f"Data Folder: {data_dir}",
        font=("Segoe UI", 9),  # whole sizes only: Tk 9.0 rejects fractional sizes like 8.5
        bg="#f4f7f5",
        fg="#475569",
        wraplength=395,
        justify="left",
    ).pack(anchor="w", pady=(4, 14))

    btn_row = tk.Frame(body, bg="#f4f7f5")
    btn_row.pack(fill="x", pady=(2, 8))

    style = ttk.Style()
    try:
        style.theme_use("vista")
    except Exception:
        pass

    tk.Button(
        btn_row,
        text="Open Bridge Studio",
        font=("Segoe UI", 10, "bold"),
        bg="#0f766e",
        fg="#ffffff",
        activebackground="#115e59",
        activeforeground="#ffffff",
        relief="flat",
        padx=14,
        pady=7,
        cursor="hand2",
        command=lambda: _open_app_ui(url, app_window=True),
    ).pack(side="left", padx=(0, 8))

    tk.Button(
        btn_row,
        text="Open in Browser Tab",
        font=("Segoe UI", 9),
        bg="#ffffff",
        fg="#0f172a",
        relief="solid",
        bd=1,
        padx=10,
        pady=6,
        cursor="hand2",
        command=lambda: webbrowser.open(url),
    ).pack(side="left", padx=(0, 8))

    def _open_data() -> None:
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(data_dir))
        except Exception:
            pass

    btn_row2 = tk.Frame(body, bg="#f4f7f5")
    btn_row2.pack(fill="x", pady=(4, 0))

    tk.Button(
        btn_row2,
        text="Open Data Folder",
        font=("Segoe UI", 9),
        bg="#ffffff",
        fg="#0f172a",
        relief="solid",
        bd=1,
        padx=10,
        pady=5,
        cursor="hand2",
        command=_open_data,
    ).pack(side="left")

    def _quit_clean() -> None:
        try:
            stop_cb()
        finally:
            root.destroy()

    tk.Button(
        btn_row2,
        text="Stop Server & Quit",
        font=("Segoe UI", 9, "bold"),
        bg="#fee2e2",
        fg="#991b1b",
        relief="flat",
        padx=12,
        pady=6,
        cursor="hand2",
        command=_quit_clean,
    ).pack(side="right")

    root.protocol("WM_DELETE_WINDOW", _quit_clean)
    # Keep window tidy & minimized-friendly after browser launches
    root.mainloop()


def main() -> int:
    multiprocessing.freeze_support()

    parser = argparse.ArgumentParser(description="Design Line Smart Bridge Desktop Application")
    parser.add_argument("--port", type=int, default=8769, help="Preferred localhost port (default: 8769)")
    parser.add_argument("--server-only", action="store_true", help="Run HTTP backend only without opening browser/GUI")
    parser.add_argument("--browser", action="store_true", help="Open in standard browser tab instead of app window")
    parser.add_argument("--no-gui", action="store_true", help="Do not show desktop status window (CLI/background mode)")
    parser.add_argument("--data-dir", type=str, default="", help="Override writable per-user data directory")
    args = parser.parse_args()

    if args.data_dir:
        os.environ["DL_DATA_DIR"] = args.data_dir

    port, already_ours = _choose_port(args.port)
    url = f"http://127.0.0.1:{port}"

    if already_ours:
        if not args.server_only:
            _open_app_ui(url, app_window=not args.browser)
        return 0

    import uvicorn
    from app.app_paths import APP_VERSION, DATA_ROOT, ensure_runtime_dirs
    from app.server import app as fastapi_app

    ensure_runtime_dirs()

    if args.server_only:
        uvicorn.run(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
        return 0

    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)

    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()

    # Wait up to 20s for healthy boot
    ready = False
    for _ in range(130):
        if _check_our_server(port, timeout=1.0):
            ready = True
            break
        if not srv_thread.is_alive():
            break
        time.sleep(0.15)

    if not ready:
        return 1

    _open_app_ui(url, app_window=not args.browser)

    def _stop_server() -> None:
        server.should_exit = True

    if args.no_gui:
        try:
            while srv_thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            _stop_server()
        return 0

    _run_control_window(url, DATA_ROOT, APP_VERSION, _stop_server)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
