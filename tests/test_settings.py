from datetime import date
from decimal import Decimal
from pathlib import Path

from ps081.settings import (
    DEFAULT_SETTINGS,
    load_user_settings,
    save_user_settings,
    format_currency_value,
    format_date_value,
)
from ps081.notifications import get_system_notifications
import main


def test_load_and_save_user_settings(tmp_path: Path):
    settings_file = tmp_path / "user_settings.json"

    # 1. Non-existent file returns default settings
    loaded = load_user_settings(settings_file)
    assert loaded["theme"] == "light"
    assert loaded["layout_density"] == "comfortable"

    # 2. Save custom settings
    custom = {
        "theme": "dark",
        "layout_density": "compact",
        "show_kpi_cards": False,
        "date_format": "DD-MM-YYYY",
    }
    save_user_settings(settings_file, custom)

    # 3. Reload and verify persistence
    reloaded = load_user_settings(settings_file)
    assert reloaded["theme"] == "dark"
    assert reloaded["layout_density"] == "compact"
    assert reloaded["show_kpi_cards"] is False
    assert reloaded["date_format"] == "DD-MM-YYYY"
    assert reloaded["last_updated"] is not None


def test_format_helpers():
    # Currency
    assert format_currency_value(Decimal("12500.50"), "INR") == "₹12,500.50"
    assert format_currency_value(100.0, "USD") == "$100.00"

    # Date
    sample_date = date(2026, 4, 15)
    assert format_date_value(sample_date, "YYYY-MM-DD") == "2026-04-15"
    assert format_date_value(sample_date, "DD-MM-YYYY") == "15-04-2026"
    assert format_date_value(None) == "N/A"


def test_get_system_notifications(tmp_path: Path):
    (tmp_path / "consumers.csv").write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,Domestic User,DOMESTIC,3\n"
        "C002,Oversized Commercial,COMMERCIAL,3\n",
        encoding="utf-8"
    )
    (tmp_path / "installations.csv").write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C001,2.5,2026-04-10\n"
        "P002,C002,5.0,2026-04-10\n",  # Capacity 5.0 > load 3.0 -> forfeiture!
        encoding="utf-8"
    )
    (tmp_path / "readings.csv").write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,100,50\n",
        # C002 has no readings -> unbilled!
        encoding="utf-8"
    )
    main.run(tmp_path)

    notifs = get_system_notifications(tmp_path, as_of_date=date(2026, 4, 15))
    categories = [n["category"] for n in notifs]
    assert "Capacity Compliance" in categories  # C002 forfeiture
    assert "Billing Alert" in categories  # C002 unbilled
