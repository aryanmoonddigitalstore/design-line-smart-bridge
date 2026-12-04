"""Firm branding used across the app, reports, estimates and drawing title blocks."""

from __future__ import annotations

from pathlib import Path

from app.app_paths import FRONTEND_DIR

FIRM_NAME = "Design Line Consultancy Services Pvt Ltd"
FIRM_NAME_UPPER = FIRM_NAME.upper()
FIRM_ADDRESS = "Plot No. 21, Advocate Colony, Kaimri Road, Hisar"
FIRM_ADDRESS_UPPER = FIRM_ADDRESS.upper()

# Transparent PNG logo, also served to the browser at /static/firm_logo.png
FIRM_LOGO_PATH: Path = FRONTEND_DIR / "firm_logo.png"


def firm_logo_path() -> Path | None:
    """Return the logo file path, or None if it is missing (callers then skip the logo)."""
    return FIRM_LOGO_PATH if FIRM_LOGO_PATH.is_file() else None


def is_firm(consultant_name: str | None) -> bool:
    """True when the document's consultant is this firm, so its logo and address belong on it.

    A user can type another consultant name in Settings; that document then gets no Design Line logo/address.
    """
    return "DESIGN LINE" in str(consultant_name or "").upper()


def branding_for(consultant_name: str | None) -> tuple[Path | None, str]:
    """Return (logo_path or None, address or '') for a document's consultant name."""
    if not is_firm(consultant_name):
        return None, ""
    return firm_logo_path(), FIRM_ADDRESS
