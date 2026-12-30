import csv
from datetime import date
from decimal import Decimal as D
from pathlib import Path
import pytest

from ps081.models import Category, SubsidyStatus
from ps081.dashboard_data import (
    get_dashboard_summary,
    add_consumer_and_installation,
    add_meter_reading_and_recompute,
    record_dashboard_inspection,
)
from ps081.storage import load_state
from ps081.subsidy import SubsidyManager
import main


def test_get_dashboard_summary_on_project_data():
    summary = get_dashboard_summary(Path("data"))
    assert summary["total_consumers"] >= 2
    assert summary["domestic_consumers"] >= 1
    assert summary["commercial_consumers"] >= 1
    assert summary["total_solar_capacity_kwp"] > D("0")
    assert summary["total_import_kwh"] > D("0")
    assert summary["total_export_kwh"] > D("0")
    assert "total_banked_kwh" in summary
    assert "total_subsidy_pending" in summary
    assert "total_subsidy_disbursed" in summary


def test_add_consumer_and_installation_service(tmp_path: Path):
    # Setup initial valid files
    (tmp_path / "consumers.csv").write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,User One,DOMESTIC,3\n",
        encoding="utf-8"
    )
    (tmp_path / "installations.csv").write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C001,2.5,2026-04-10\n",
        encoding="utf-8"
    )
    (tmp_path / "readings.csv").write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,100,50\n",
        encoding="utf-8"
    )
    main.run(tmp_path)

    # Add new domestic consumer C002 with 3 kWp
    c, inst = add_consumer_and_installation(
        data_dir=tmp_path,
        consumer_id="C002",
        name="New Green Home",
        category="DOMESTIC",
        sanctioned_load_kw=D("5.0"),
        plant_id="P002",
        capacity_kwp=D("3.0"),
        commissioning_date=date(2026, 4, 15),
    )
    assert c.consumer_id == "C002"
    assert inst.capacity_kwp == D("3.0")

    # Verify persistent files updated
    mgr = SubsidyManager(ledger_file=tmp_path / "subsidy_ledger.json")
    app = mgr.get_application("SUB-C002-P002")
    assert app is not None
    assert app.status == SubsidyStatus.PENDING_INSPECTION
    assert app.base_subsidy_amount == D("78000.00")


def test_add_meter_reading_and_recompute_service(tmp_path: Path):
    (tmp_path / "consumers.csv").write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,User One,DOMESTIC,3\n",
        encoding="utf-8"
    )
    (tmp_path / "installations.csv").write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C001,2.5,2026-04-10\n",
        encoding="utf-8"
    )
    (tmp_path / "readings.csv").write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,100,250\n",  # Net -150 -> 150 kWh banked
        encoding="utf-8"
    )
    main.run(tmp_path)

    # Add month 5 reading (import 200, export 50 -> net 150)
    add_meter_reading_and_recompute(
        data_dir=tmp_path,
        consumer_id="C001",
        year=2026,
        month=5,
        import_kwh=D("200.00"),
        export_kwh=D("50.00"),
    )

    # Verify bills_output.csv has 2 rows and bank was drawn down
    with (tmp_path / "bills_output.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 2
        # Month 5 drew down 150 units from bank
        assert D(rows[1]["bank_opening_kwh"]) == D("150.00")
        assert D(rows[1]["bank_drawdown_kwh"]) == D("150.00")
        assert D(rows[1]["net_billed_units"]) == D("0.00")


def test_record_dashboard_inspection_service(tmp_path: Path):
    (tmp_path / "consumers.csv").write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,User One,DOMESTIC,3\n",
        encoding="utf-8"
    )
    (tmp_path / "installations.csv").write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C001,2.5,2026-04-10\n",
        encoding="utf-8"
    )
    (tmp_path / "readings.csv").write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,100,50\n",
        encoding="utf-8"
    )
    main.run(tmp_path)

    updated = record_dashboard_inspection(
        data_dir=tmp_path,
        identifier="SUB-C001-P001",
        inspection_date=date(2026, 5, 10),
        passed=True,
        is_refiled=False,
        remarks="Field inspector verified",
    )
    assert updated.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT
    assert updated.approved_subsidy_amount == D("69000.00")
    assert updated.disbursement_date == date(2026, 6, 9)


def test_get_monthly_billing_summary(tmp_path: Path):
    (tmp_path / "consumers.csv").write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,Domestic User,DOMESTIC,3\n"
        "C002,Commercial User,COMMERCIAL,5\n",
        encoding="utf-8"
    )
    (tmp_path / "installations.csv").write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C001,2.5,2026-04-10\n"
        "P002,C002,4,2026-04-10\n",
        encoding="utf-8"
    )
    (tmp_path / "readings.csv").write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,250,100\n"
        "C002,2026,4,300,100\n"
        "C001,2026,5,100,250\n",
        encoding="utf-8"
    )
    main.run(tmp_path)

    from ps081.dashboard_data import get_monthly_billing_summary
    summaries = get_monthly_billing_summary(tmp_path)
    assert len(summaries) == 2
    assert summaries[0]["cycle"] == "2026-04"
    assert summaries[0]["consumer_count"] == 2
    assert summaries[0]["energy_charges"] > D("0")
    assert summaries[1]["cycle"] == "2026-05"
    assert summaries[1]["consumer_count"] == 1


def test_calculate_bill_late_fee():
    from ps081.dashboard_data import calculate_bill_late_fee
    bill_date = date(2026, 5, 1)
    # Payment within grace period (15 days -> due 2026-05-16)
    on_time = calculate_bill_late_fee(
        energy_charges=D("1000.00"),
        fixed_charges=D("150.00"),
        net_payable=D("1240.00"),
        bill_date=bill_date,
        payment_date=date(2026, 5, 15),
    )
    assert on_time["is_overdue"] is False
    assert on_time["overdue_days"] == 0
    assert on_time["late_fee"] == D("0.00")
    assert on_time["adjusted_net_payable"] == D("1240.00")

    # Payment 10 days late (payment on 2026-05-26)
    # base = 1000 + 150 = 1150
    # interest = 1150 * 0.015 / 30 * 10 = 5.75
    late = calculate_bill_late_fee(
        energy_charges=D("1000.00"),
        fixed_charges=D("150.00"),
        net_payable=D("1240.00"),
        bill_date=bill_date,
        payment_date=date(2026, 5, 26),
    )
    assert late["is_overdue"] is True
    assert late["overdue_days"] == 10
    assert late["late_fee"] == D("5.75")
    assert late["adjusted_net_payable"] == D("1245.75")


def test_deadline_and_disbursement_trackers(tmp_path: Path):
    from ps081.dashboard_data import get_inspection_deadline_tracker, get_disbursement_tracker
    (tmp_path / "consumers.csv").write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,Domestic User,DOMESTIC,3\n",
        encoding="utf-8"
    )
    (tmp_path / "installations.csv").write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C001,2.5,2026-04-10\n",
        encoding="utf-8"
    )
    (tmp_path / "readings.csv").write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,100,50\n",
        encoding="utf-8"
    )
    main.run(tmp_path)

    # 1. Inspection deadline tracker
    tracker = get_inspection_deadline_tracker(tmp_path, as_of_date=date(2026, 5, 1))
    assert len(tracker) == 1
    assert tracker[0]["application_id"] == "SUB-C001-P001"
    assert tracker[0]["deadline_status"] == "ON_SCHEDULE"
    assert tracker[0]["days_remaining"] > 0

    # 2. Record inspection to pass
    record_dashboard_inspection(
        data_dir=tmp_path,
        identifier="SUB-C001-P001",
        inspection_date=date(2026, 5, 10),
        passed=True,
    )

    # 3. Disbursement tracker
    disb_data = get_disbursement_tracker(tmp_path, as_of_date=date(2026, 5, 15))
    assert len(disb_data["scheduled"]) == 1
    assert disb_data["scheduled"][0]["application_id"] == "SUB-C001-P001"
    assert disb_data["scheduled"][0]["approved_amount"] == D("69000.00")
    assert disb_data["scheduled"][0]["is_due"] is False
