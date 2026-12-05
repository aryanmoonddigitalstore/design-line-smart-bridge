"""Silent Open REST API connector for MIDAS Civil NX (v975 / 2026+).

Reads runtime connection settings (URI, PORT, Key) silently in-memory from
Windows Registry (HKCU\\Software\\MIDAS\\CVLwNX_*\\CONNECTION) or caller args.
NEVER prints, logs, or persists MAPI-Key values anywhere.
"""

from __future__ import annotations

import json
from typing import Any
import requests

try:
    import winreg
except ImportError:
    winreg = None  # type: ignore[assignment]


class MidasConnectorError(RuntimeError):
    """Raised when MIDAS Civil NX connection or API request fails."""


def read_registry_connection() -> tuple[str, str]:
    """Silently discover active MIDAS Civil NX Base URL and MAPI-Key from HKCU Registry."""
    if winreg is None:
        raise MidasConnectorError(
            "Windows Registry is not available on this OS. Configure MIDAS Civil NX URL & MAPI-Key manually in Settings."
        )
    candidates = [
        r"Software\MIDAS\CVLwNX_US\CONNECTION",
        r"Software\MIDAS\CVLwNX_IN\CONNECTION",
        r"Software\MIDAS\CVLwNX_KR\CONNECTION",
        r"Software\MIDAS\CVLwNX_CH\CONNECTION",
        r"Software\MIDAS\CVLwNX_JP\CONNECTION",
    ]
    # Also scan Software\MIDAS dynamically in case of another country suffix
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\MIDAS", 0, winreg.KEY_READ) as root:
            idx = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, idx)
                    p = f"Software\\MIDAS\\{sub}\\CONNECTION"
                    if p not in candidates:
                        candidates.append(p)
                    idx += 1
                except OSError:
                    break
    except OSError:
        pass

    for reg_path in candidates:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ) as k:
                uri, _ = winreg.QueryValueEx(k, "URI")
                port, _ = winreg.QueryValueEx(k, "PORT")
                key, _ = winreg.QueryValueEx(k, "Key")
                if uri and key:
                    base_url = f"https://{uri}:{port}/civil" if port else f"https://{uri}/civil"
                    return base_url, str(key)
        except OSError:
            continue

    raise MidasConnectorError(
        "MIDAS Civil NX connection not found in Registry. Open Civil NX -> New Project -> [Apps] > [API] > API Settings -> Connect."
    )


class MidasConnector:
    """Thread-safe HTTP session wrapper for MIDAS Civil NX Open REST API."""

    def __init__(self, base_url: str | None = None, mapi_key: str | None = None):
        if base_url and mapi_key:
            self.base_url = base_url.rstrip("/")
            self._mapi_key = mapi_key
        else:
            reg_url, reg_key = read_registry_connection()
            self.base_url = (base_url or reg_url).rstrip("/")
            self._mapi_key = mapi_key or reg_key

        self.session = requests.Session()

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "MAPI-Key": self._mapi_key,
        }

    def root_url(self) -> str:
        """Return API root without trailing '/civil' for '/mapikey/verify'."""
        if self.base_url.endswith("/civil"):
            return self.base_url[: -len("/civil")]
        return self.base_url

    def verify(self, timeout: int = 10) -> dict[str, Any]:
        """Verify live MAPI-Key and desktop Civil NX connection status."""
        url = f"{self.root_url()}/mapikey/verify"
        resp = self.session.get(url, headers=self._headers(), timeout=timeout)
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text}
        return {
            "ok": resp.status_code == 200 and bool(data.get("keyVerified")) and data.get("status") == "connected",
            "status_code": resp.status_code,
            "keyVerified": bool(data.get("keyVerified")),
            "status": data.get("status"),
            "program": data.get("program"),
        }

    def request(
        self,
        method: str,
        endpoint: str,
        payload: dict[str, Any] | None = None,
        timeout: tuple[int, int] = (10, 120),
    ) -> dict[str, Any]:
        """Execute an Open API request cleanly with structured error diagnostics (zero secret logging)."""
        ep = "/" + endpoint.lstrip("/")
        url = f"{self.base_url}{ep}"
        resp = None
        for _attempt in range(2):
            try:
                resp = self.session.request(
                    method=method.upper(),
                    url=url,
                    headers=self._headers(),
                    json=payload if payload is not None else None,
                    timeout=timeout,
                )
                break
            except requests.ConnectionError as exc:
                if _attempt == 0:
                    import time as _t
                    self.session.close()
                    self.session = requests.Session()
                    _t.sleep(1.2)
                    continue
                return {
                    "ok": False,
                    "status": 0,
                    "endpoint": ep,
                    "data": None,
                    "error": f"Network/timeout error on {method.upper()} {ep}: {exc}",
                }
            except requests.RequestException as exc:
                return {
                    "ok": False,
                    "status": 0,
                    "endpoint": ep,
                    "data": None,
                    "error": f"Network/timeout error on {method.upper()} {ep}: {exc}",
                }
        assert resp is not None

        try:
            body: Any = resp.json()
        except Exception:
            body = resp.text

        ok = 200 <= resp.status_code < 300
        err_msg: str | None = None
        if not ok:
            err_msg = f"HTTP {resp.status_code} on {method.upper()} {ep}: {json.dumps(body, ensure_ascii=False) if isinstance(body, (dict, list)) else str(body)[:500]}"
        elif isinstance(body, dict) and "error" in body and body["error"]:
            ok = False
            err_msg = f"API error on {method.upper()} {ep}: {body['error']}"

        return {
            "ok": ok,
            "status": resp.status_code,
            "endpoint": ep,
            "data": body,
            "error": err_msg,
        }

    def must(
        self,
        method: str,
        endpoint: str,
        payload: dict[str, Any] | None = None,
        timeout: tuple[int, int] = (10, 120),
    ) -> Any:
        """Execute request and raise MidasConnectorError on failure."""
        res = self.request(method, endpoint, payload=payload, timeout=timeout)
        if not res["ok"]:
            raise MidasConnectorError(res["error"] or f"Failed {method} {endpoint}")
        return res["data"]

    def version(self, timeout: tuple[float, float] = (3.0, 4.0)) -> Any:
        return self.must("GET", "/config/ver", timeout=timeout)

    def project_status(self) -> Any:
        return self.must("GET", "/ope/PROJECTSTATUS")

    def new_project(self) -> Any:
        return self.must("POST", "/doc/NEW", {"Argument": {}})

    def open_project(self, path: str) -> Any:
        return self.must("POST", "/doc/OPEN", {"Argument": str(path)})

    def save_as(self, path: str) -> Any:
        return self.must("POST", "/doc/SAVEAS", {"Argument": str(path)})

    def export_mct(self, path: str) -> Any:
        return self.must("POST", "/doc/EXPORTMXT", {"Argument": str(path)})

    def import_mct(self, path: str) -> Any:
        return self.must("POST", "/doc/IMPORTMXT", {"Argument": str(path)})

    def perform_analysis(self, timeout: tuple[int, int] = (10, 300)) -> Any:
        try:
            data = self.must("POST", "/doc/ANAL", {}, timeout=timeout)
        except MidasConnectorError as exc:
            if "10054" in str(exc) or "Connection aborted" in str(exc) or "Reset" in str(exc):
                import time as _t
                _t.sleep(2.0)
                data = self.must("POST", "/doc/ANAL", {}, timeout=timeout)
            else:
                raise
        if isinstance(data, dict) and "failed" in str(data.get("message", "")).lower():
            raise MidasConnectorError(f"MIDAS Civil NX Analysis failed: {data.get('message')}")
        return data

    def post_table(self, argument: dict[str, Any], timeout: tuple[int, int] = (10, 120)) -> dict[str, Any]:
        return self.request("POST", "/post/TABLE", {"Argument": argument}, timeout=timeout)

    def steel_code_check(self, argument: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.request("POST", "/post/STEELCODECHECK", {"Argument": argument or {}})

    def capture_view(self, argument: dict[str, Any], timeout: tuple[int, int] = (8, 25)) -> dict[str, Any]:
        return self.request("POST", "/view/CAPTURE", {"Argument": argument}, timeout=timeout)
