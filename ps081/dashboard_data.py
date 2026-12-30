import csv
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from .models import Category, Consumer, MeterReading, SolarInstallation, SubsidyStatus, SubsidyApplication, ZERO
from .engines import late_interest, money
from .storage import load_state
from .subsidy import SubsidyManager
from .validators import (
    validate_all_inputs,
    validate_and_load_consumers,
    validate_and_load_installations,
    validate_and_load_readings,
    _parse_decimal,
    _parse_iso_date,
    _parse_int,
    CSVValidationError,
)
import main


def get_dashboard_summary(data_dir: Path | str) -> dict[str, Any]:
    """Calculate executive metrics and summaries for the SolarSettle dashboard."""
    path = Path(data_dir)
    consumers, installations, readings, _ = validate_all_inputs(path)

    total_consumers = len(consumers)
    domestic_consumers = sum(1 for c in consumers.values() if c.category == Category.DOMESTIC)
    commercial_consumers = sum(1 for c in consumers.values() if c.category == Category.COMMERCIAL)
    total_solar_capacity_kwp = sum((inst.capacity_kwp for inst in installations.values()), ZERO)

    total_import_kwh = sum((r.import_kwh for r in readings), ZERO)
    total_export_kwh = sum((r.export_kwh for r in readings), ZERO)

    # Active banked units from persistent state or billing output
    total_banked_kwh = ZERO
    state_file = path / "billing_state.json"
    if state_file.is_file():
        try:
            banks, _, _ = load_state(state_file)
            total_banked_kwh = sum(banks.values(), ZERO)
        except Exception:
            pass

    # Subsidy metrics from persistent subsidy ledger
    subsidy_manager = SubsidyManager(ledger_file=path / "subsidy_ledger.json")
    all_subsidies = subsidy_manager.get_all_applications()

    total_subsidy_pending = sum(
        (app.base_subsidy_amount for app in all_subsidies if app.status in (SubsidyStatus.PENDING_INSPECTION, SubsidyStatus.PASSED_WAITING_DISBURSEMENT)),
        ZERO,
    )
    total_subsidy_disbursed = sum(
        (app.approved_subsidy_amount for app in all_subsidies if app.status == SubsidyStatus.DISBURSED),
        ZERO,
    )
    total_subsidy_approved = sum(
        (app.approved_subsidy_amount for app in all_subsidies if app.status in (SubsidyStatus.PASSED_WAITING_DISBURSEMENT, SubsidyStatus.DISBURSED)),
        ZERO,
    )

    return {
        "total_consumers": total_consumers,
        "domestic_consumers": domestic_consumers,
        "commercial_consumers": commercial_consumers,
        "total_solar_capacity_kwp": total_solar_capacity_kwp,
        "total_import_kwh": total_import_kwh,
        "total_export_kwh": total_export_kwh,
        "total_banked_kwh": total_banked_kwh,
        "total_subsidy_pending": total_subsidy_pending,
        "total_subsidy_disbursed": total_subsidy_disbursed,
        "total_subsidy_approved": total_subsidy_approved,
        "total_subsidy_applications": len(all_subsidies),
    }


def add_consumer_and_installation(
    data_dir: Path | str,
    consumer_id: str,
    name: str,
    category: Category | str,
    sanctioned_load_kw: Decimal | str | float,
    plant_id: str,
    capacity_kwp: Decimal | str | float,
    commissioning_date: date | str,
) -> tuple[Consumer, SolarInstallation]:
    """Validate, append new consumer & installation to CSV files, and register subsidy application."""
    path = Path(data_dir)
    cid = str(consumer_id).strip()
    cname = str(name).strip()
    cat = Category(category) if isinstance(category, str) else category
    load = Decimal(str(sanctioned_load_kw))
    pid = str(plant_id).strip()
    cap = Decimal(str(capacity_kwp))
    comm_date = date.fromisoformat(commissioning_date) if isinstance(commissioning_date, str) else commissioning_date

    # Validate values
    if not cid:
        raise ValueError("Consumer ID cannot be empty")
    if not cname:
        raise ValueError("Consumer name cannot be empty")
    if load <= 0:
        raise ValueError("Sanctioned load must be strictly positive")
    if not pid:
        raise ValueError("Plant ID cannot be empty")
    if cap <= 0:
        raise ValueError("Solar capacity must be strictly positive")

    # Check duplicates in existing data
    existing_consumers = validate_and_load_consumers(path / "consumers.csv")
    if cid in existing_consumers:
        raise ValueError(f"Consumer ID '{cid}' already exists")

    existing_installations = validate_and_load_installations(path / "installations.csv", existing_consumers)
    if any(inst.plant_id == pid for inst in existing_installations.values()):
        raise ValueError(f"Plant ID '{pid}' already exists")

    # Append to consumers.csv
    consumers_file = path / "consumers.csv"
    with consumers_file.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([cid, cname, cat.value, f"{load:.2f}"])

    # Append to installations.csv
    installations_file = path / "installations.csv"
    with installations_file.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([pid, cid, f"{cap:.2f}", comm_date.isoformat()])

    # Automatically register subsidy application if domestic
    subsidy_ledger_file = path / "subsidy_ledger.json"
    subsidy_manager = SubsidyManager(ledger_file=subsidy_ledger_file)
    if not subsidy_manager.has_application(cid, pid):
        subsidy_manager.register_application(
            consumer_id=cid,
            plant_id=pid,
            category=cat,
            capacity_kwp=cap,
            commissioning_date=comm_date,
            application_date=comm_date,
        )
        subsidy_manager.save_ledger(subsidy_ledger_file)
        subsidy_manager.export_report_csv(path / "subsidy_report.csv")

    consumer = Consumer(consumer_id=cid, name=cname, category=cat, sanctioned_load_kw=load)
    installation = SolarInstallation(plant_id=pid, consumer_id=cid, capacity_kwp=cap, commissioning_date=comm_date)
    return consumer, installation


def add_meter_reading_and_recompute(
    data_dir: Path | str,
    consumer_id: str,
    year: int,
    month: int,
    import_kwh: Decimal | str | float,
    export_kwh: Decimal | str | float,
) -> None:
    """Validate, append new meter reading to readings.csv, and re-run billing and subsidy cycle."""
    path = Path(data_dir)
    cid = str(consumer_id).strip()
    yr = int(year)
    mo = int(month)
    imp = Decimal(str(import_kwh))
    exp = Decimal(str(export_kwh))

    if imp < 0 or exp < 0:
        raise ValueError("Import and Export kWh must be non-negative")
    if mo < 1 or mo > 12:
        raise ValueError("Month must be between 1 and 12")

    consumers = validate_and_load_consumers(path / "consumers.csv")
    if cid not in consumers:
        raise ValueError(f"Consumer ID '{cid}' does not exist")

    installations = validate_and_load_installations(path / "installations.csv", consumers)
    if cid not in installations:
        raise ValueError(f"Consumer ID '{cid}' has no registered solar installation")

    readings = validate_and_load_readings(path / "readings.csv", consumers, installations)
    if any(r.consumer_id == cid and r.year == yr and r.month == mo for r in readings):
        raise ValueError(f"Reading already exists for consumer '{cid}' in period {yr}-{mo:02d}")

    # Append to readings.csv
    readings_file = path / "readings.csv"
    with readings_file.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([cid, yr, mo, f"{imp:.2f}", f"{exp:.2f}"])

    # Re-run full billing history from clean state to produce cumulative statements
    state_file = path / "billing_state.json"
    if state_file.exists():
        try:
            state_file.unlink()
        except OSError:
            pass
    main.run(path)


def record_dashboard_inspection(
    data_dir: Path | str,
    identifier: str,
    inspection_date: date | str,
    passed: bool,
    is_refiled: bool = False,
    remarks: str = "",
) -> SubsidyApplication:
    """Record inspection outcome, update persistent ledger, and regenerate subsidy report."""
    path = Path(data_dir)
    insp_date = date.fromisoformat(inspection_date) if isinstance(inspection_date, str) else inspection_date
    ledger_file = path / "subsidy_ledger.json"
    manager = SubsidyManager(ledger_file=ledger_file)

    app = manager.record_inspection(
        identifier=identifier,
        inspection_date=insp_date,
        passed=passed,
        is_refiled=is_refiled,
        remarks=remarks,
    )
    manager.save_ledger(ledger_file)
    manager.export_report_csv(path / "subsidy_report.csv")
    return app


def get_monthly_billing_summary(data_dir: Path | str) -> list[dict[str, Any]]:
    """Aggregate billing statements by billing cycle (year-month) for executive reports."""
    path = Path(data_dir)
    bills_file = path / "bills_output.csv"

    # If bills output doesn't exist yet, run engine if readings exist
    if not bills_file.is_file():
        readings_file = path / "readings.csv"
        if readings_file.is_file():
            main.run(path)

    if not bills_file.is_file():
        return []

    grouped: dict[tuple[int, int], list[dict[str, str]]] = {}
    with bills_file.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            yr = int(row["year"])
            mo = int(row["month"])
            grouped.setdefault((yr, mo), []).append(row)

    summaries = []
    # Sort chronologically
    for (yr, mo) in sorted(grouped.keys()):
        rows = grouped[(yr, mo)]
        summary = {
            "cycle": f"{yr}-{mo:02d}",
            "year": yr,
            "month": mo,
            "consumer_count": len(rows),
            "net_units": sum((Decimal(r["net_units"]) for r in rows), ZERO),
            "bank_drawdown_kwh": sum((Decimal(r["bank_drawdown_kwh"]) for r in rows), ZERO),
            "bank_added_kwh": sum((Decimal(r["bank_added_kwh"]) for r in rows), ZERO),
            "bank_closing_kwh": sum((Decimal(r["bank_closing_kwh"]) for r in rows), ZERO),
            "forfeited_kwh": sum((Decimal(r["forfeited_kwh"]) for r in rows), ZERO),
            "net_billed_units": sum((Decimal(r["net_billed_units"]) for r in rows), ZERO),
            "energy_charges": sum((Decimal(r["energy_charges"]) for r in rows), ZERO),
            "fixed_charges": sum((Decimal(r["fixed_charges"]) for r in rows), ZERO),
            "electricity_duty": sum((Decimal(r["electricity_duty"]) for r in rows), ZERO),
            "gross_amount": sum((Decimal(r["gross_amount"]) for r in rows), ZERO),
            "credit_applied": sum((Decimal(r["credit_applied"]) for r in rows), ZERO),
            "net_payable": sum((Decimal(r["net_payable"]) for r in rows), ZERO),
        }
        summaries.append(summary)

    return summaries


def calculate_bill_late_fee(
    energy_charges: Decimal | str | float,
    fixed_charges: Decimal | str | float,
    net_payable: Decimal | str | float,
    bill_date: date,
    payment_date: date,
) -> dict[str, Any]:
    """Calculate late interest fee for overdue electricity bill using engine rules."""
    e = Decimal(str(energy_charges))
    f = Decimal(str(fixed_charges))
    p = Decimal(str(net_payable))
    due_date = bill_date + timedelta(days=15)
    overdue_days = max(0, (payment_date - due_date).days)
    interest = late_interest(bill_date, payment_date, e, f)
    total_payable = money(p + interest)
    return {
        "bill_date": bill_date,
        "due_date": due_date,
        "payment_date": payment_date,
        "overdue_days": overdue_days,
        "is_overdue": overdue_days > 0,
        "late_fee": interest,
        "base_net_payable": p,
        "adjusted_net_payable": total_payable,
    }


def get_inspection_deadline_tracker(
    data_dir: Path | str,
    as_of_date: date | None = None,
) -> list[dict[str, Any]]:
    """Get inspection deadline details and urgency status for all subsidy applications."""
    ref_date = as_of_date or date.today()
    path = Path(data_dir)
    manager = SubsidyManager(ledger_file=path / "subsidy_ledger.json")
    apps = manager.get_all_applications()

    tracker = []
    for app in apps:
        deadline = app.inspection_deadline
        days_remaining = (deadline - ref_date).days if deadline else None
        is_overdue = days_remaining < 0 if days_remaining is not None else False

        if app.status != SubsidyStatus.PENDING_INSPECTION:
            deadline_status = app.status.value
        elif is_overdue:
            deadline_status = "OVERDUE"
        elif days_remaining is not None and days_remaining <= 15:
            deadline_status = "EXPIRING_SOON"
        else:
            deadline_status = "ON_SCHEDULE"

        tracker.append({
            "application_id": app.application_id,
            "consumer_id": app.consumer_id,
            "plant_id": app.plant_id,
            "category": app.category.value,
            "capacity_kwp": app.capacity_kwp,
            "commissioning_date": app.commissioning_date,
            "inspection_deadline": deadline,
            "days_remaining": days_remaining,
            "status": app.status.value,
            "deadline_status": deadline_status,
            "base_subsidy_amount": app.base_subsidy_amount,
            "approved_subsidy_amount": app.approved_subsidy_amount,
        })
    return tracker


def get_disbursement_tracker(
    data_dir: Path | str,
    as_of_date: date | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Get categorized scheduled (pending 30-day payout) and completed disbursements."""
    ref_date = as_of_date or date.today()
    path = Path(data_dir)
    manager = SubsidyManager(ledger_file=path / "subsidy_ledger.json")
    apps = manager.get_all_applications()

    scheduled = []
    completed = []

    for app in apps:
        if app.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT:
            disb_date = app.disbursement_date
            days_left = (disb_date - ref_date).days if disb_date else None
            scheduled.append({
                "application_id": app.application_id,
                "consumer_id": app.consumer_id,
                "plant_id": app.plant_id,
                "capacity_kwp": app.capacity_kwp,
                "inspection_date": app.inspection_date,
                "scheduled_date": disb_date,
                "approved_amount": app.approved_subsidy_amount,
                "days_until_disbursement": days_left,
                "is_due": days_left is not None and days_left <= 0,
            })
        elif app.status == SubsidyStatus.DISBURSED:
            completed.append({
                "application_id": app.application_id,
                "consumer_id": app.consumer_id,
                "plant_id": app.plant_id,
                "capacity_kwp": app.capacity_kwp,
                "inspection_date": app.inspection_date,
                "disbursed_date": app.disbursement_date,
                "disbursed_amount": app.approved_subsidy_amount,
            })

    return {"scheduled": scheduled, "completed": completed}

