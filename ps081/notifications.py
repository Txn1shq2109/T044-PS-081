"""
SolarSettle Notification and Alert System.
Detects compliance warnings, overdue inspection deadlines, and disbursement statuses.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from .models import SubsidyStatus, ReadingStatus
from .subsidy import SubsidyManager
from .validators import (
    validate_and_load_consumers,
    validate_and_load_installations,
    validate_and_load_readings,
)


def get_system_notifications(
    data_dir: Path | str,
    as_of_date: date | None = None,
) -> list[dict[str, Any]]:
    """Scan current data and persistent state to produce prioritized system notifications."""
    ref_date = as_of_date or date.today()
    path = Path(data_dir)
    notifications: list[dict[str, Any]] = []

    # 1. Subsidy Manager Checks
    subsidy_ledger_path = path / "subsidy_ledger.json"
    if subsidy_ledger_path.is_file():
        manager = SubsidyManager(ledger_file=subsidy_ledger_path)
        for app in manager.get_all_applications():
            # A. Overdue inspections
            if app.status == SubsidyStatus.PENDING_INSPECTION and app.inspection_deadline:
                days_left = (app.inspection_deadline - ref_date).days
                if days_left < 0:
                    notifications.append({
                        "id": f"notif-overdue-{app.application_id}",
                        "level": "critical",
                        "category": "Subsidy Inspection",
                        "title": f"Overdue Inspection: {app.application_id}",
                        "message": f"Application for Consumer {app.consumer_id} ({app.capacity_kwp} kWp) exceeded the 90-day inspection deadline by {abs(days_left)} day(s). Action required: Mark as LAPSED or certify outcome.",
                        "target_section": "Subsidy Management",
                    })
                elif days_left <= 15:
                    notifications.append({
                        "id": f"notif-expiring-{app.application_id}",
                        "level": "warning",
                        "category": "Subsidy Inspection",
                        "title": f"Inspection Expiring Soon: {app.application_id}",
                        "message": f"Inspection for Consumer {app.consumer_id} must be completed within {days_left} day(s) before the 90-day window expires on {app.inspection_deadline.isoformat()}.",
                        "target_section": "Subsidy Management",
                    })

            # B. Ready DBT Disbursements
            elif app.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT and app.disbursement_date:
                days_to_disb = (app.disbursement_date - ref_date).days
                if days_to_disb <= 0:
                    notifications.append({
                        "id": f"notif-disb-ready-{app.application_id}",
                        "level": "success",
                        "category": "DBT Disbursement",
                        "title": f"Disbursement Due: {app.application_id}",
                        "message": f"Subsidy of ₹{app.approved_subsidy_amount:,.2f} for Consumer {app.consumer_id} has completed the 30-day post-inspection waiting period and is ready for bank execution.",
                        "target_section": "Subsidy Management",
                    })

    # 2. Consumer & Installation Compliance Checks
    consumers_file = path / "consumers.csv"
    installations_file = path / "installations.csv"
    if consumers_file.is_file() and installations_file.is_file():
        try:
            consumers = validate_and_load_consumers(consumers_file)
            installations = validate_and_load_installations(installations_file, consumers)

            # Check capacity vs sanctioned load
            for cid, inst in installations.items():
                c = consumers[cid]
                if inst.capacity_kwp > c.sanctioned_load_kw:
                    notifications.append({
                        "id": f"notif-forfeit-{cid}",
                        "level": "info",
                        "category": "Capacity Compliance",
                        "title": f"Generation Forfeiture Active: {cid}",
                        "message": f"Consumer {cid} installed {inst.capacity_kwp} kWp solar against {c.sanctioned_load_kw} kW sanctioned load. Net-metering rules cap eligible export to monthly grid import.",
                        "target_section": "Consumer Management",
                    })

            # Check consumers without meter readings
            readings_file = path / "readings.csv"
            if readings_file.is_file():
                readings = validate_and_load_readings(readings_file, consumers, installations)
                cids_with_readings = {r.consumer_id for r in readings}
                for cid in consumers:
                    if cid not in cids_with_readings:
                        notifications.append({
                            "id": f"notif-unbilled-{cid}",
                            "level": "info",
                            "category": "Billing Alert",
                            "title": f"No Meter Readings: {cid}",
                            "message": f"Consumer {cid} ({consumers[cid].name}) has no recorded meter readings yet. Submit reading to generate initial settlement.",
                            "target_section": "Billing & Settlement",
                        })
        except Exception:
            pass

    # Sort notifications by priority: critical -> warning -> success -> info
    priority_order = {"critical": 0, "warning": 1, "success": 2, "info": 3}
    notifications.sort(key=lambda n: priority_order.get(n["level"], 4))
    return notifications
