"""
SolarSettle User Settings and Preference Management.
Provides persistent storage, retrieval, and formatting helpers for user preferences.
"""

from datetime import date, datetime
from decimal import Decimal
import json
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

DEFAULT_SETTINGS: dict[str, Any] = {
    "theme": "light",  # "light" | "dark"
    "layout_density": "comfortable",  # "comfortable" | "compact"
    "sidebar_style": "dark_navy",  # "dark_navy"
    "sidebar_collapsed": False,  # True | False
    "show_kpi_cards": True,
    "show_charts": True,
    "show_recent_activity": True,
    "show_notifications": True,
    "default_landing_page": "Dashboard",
    "currency_symbol": "INR",  # "INR" (₹)
    "date_format": "YYYY-MM-DD",  # "YYYY-MM-DD" | "DD-MM-YYYY"
    "number_format": "standard",  # "standard" | "indian"
    "last_updated": None,
}


def load_user_settings(filepath: Path | str) -> dict[str, Any]:
    """Load persistent user settings from JSON file with fallback to defaults."""
    path = Path(filepath)
    if not path.is_file():
        return dict(DEFAULT_SETTINGS)

    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                merged = dict(DEFAULT_SETTINGS)
                merged.update(data)
                return merged
    except Exception:
        pass
    return dict(DEFAULT_SETTINGS)


def save_user_settings(filepath: Path | str, settings: dict[str, Any]) -> None:
    """Save user settings atomically to JSON file."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f"{path.name}.tmp.{uuid4().hex[:8]}")

    payload = dict(DEFAULT_SETTINGS)
    payload.update(settings)
    payload["last_updated"] = datetime.now().isoformat()

    try:
        with temp_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def format_currency_value(value: Decimal | float | int, currency_code: str = "INR") -> str:
    """Format a monetary value according to currency preference."""
    try:
        num = float(value)
    except (ValueError, TypeError):
        num = 0.0

    symbol = "₹" if currency_code == "INR" else "$"
    return f"{symbol}{num:,.2f}"


def format_date_value(d: date | datetime | str | None, fmt: str = "YYYY-MM-DD") -> str:
    """Format a date according to user preference."""
    if d is None:
        return "N/A"

    if isinstance(d, str):
        try:
            d = date.fromisoformat(d)
        except ValueError:
            return d

    if fmt == "DD-MM-YYYY":
        return d.strftime("%d-%m-%Y")
    return d.strftime("%Y-%m-%d")
