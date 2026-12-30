import csv
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path
import pytest

from ps081.models import Category, SubsidyStatus, ZERO
from ps081.subsidy import SubsidyManager, save_subsidy_ledger, load_subsidy_ledger


def test_subsidy_eligibility_commercial():
    manager = SubsidyManager()
    app = manager.register_application(
        consumer_id="C_COMM",
        plant_id="P_COMM",
        category=Category.COMMERCIAL,
        capacity_kwp=D("5.0"),
        commissioning_date=date(2026, 4, 15),
    )
    assert app.status == SubsidyStatus.NOT_ELIGIBLE
    assert app.base_subsidy_amount == ZERO
    assert app.approved_subsidy_amount == ZERO
    assert app.inspection_deadline is None


def test_subsidy_eligibility_previous_year_scheme():
    manager = SubsidyManager(scheme_year_start=date(2026, 4, 1))
    app = manager.register_application(
        consumer_id="C_OLD",
        plant_id="P_OLD",
        category=Category.DOMESTIC,
        capacity_kwp=D("3.0"),
        commissioning_date=date(2026, 3, 31),
    )
    assert app.status == SubsidyStatus.PREVIOUS_YEAR_SCHEME_APPLIES
    assert app.base_subsidy_amount == ZERO
    assert app.approved_subsidy_amount == ZERO
    assert app.inspection_deadline is None


def test_subsidy_eligibility_domestic_slabs():
    manager = SubsidyManager(scheme_year_start=date(2026, 4, 1))
    comm_date = date(2026, 4, 10)

    # <= 2 kWp @ 30,000/kWp
    app1 = manager.register_application("C1", "P1", Category.DOMESTIC, D("1.5"), comm_date)
    assert app1.status == SubsidyStatus.PENDING_INSPECTION
    assert app1.base_subsidy_amount == D("45000.00")

    app2 = manager.register_application("C2", "P2", Category.DOMESTIC, D("2.0"), comm_date)
    assert app2.base_subsidy_amount == D("60000.00")

    # 2 to 3 kWp: 60,000 + (capacity - 2) * 18,000
    app3 = manager.register_application("C3", "P3", Category.DOMESTIC, D("2.5"), comm_date)
    assert app3.base_subsidy_amount == D("69000.00")

    app4 = manager.register_application("C4", "P4", Category.DOMESTIC, D("3.0"), comm_date)
    assert app4.base_subsidy_amount == D("78000.00")

    # > 3 kWp: flat ₹78,000 ceiling
    app5 = manager.register_application("C5", "P5", Category.DOMESTIC, D("5.0"), comm_date)
    assert app5.base_subsidy_amount == D("78000.00")


def test_inspection_deadline_tracking_and_outcomes():
    comm_date = date(2026, 1, 1)
    manager = SubsidyManager(scheme_year_start=comm_date)

    app = manager.register_application(
        consumer_id="C1",
        plant_id="P1",
        category=Category.DOMESTIC,
        capacity_kwp=D("3.0"),
        commissioning_date=comm_date,
    )
    # Inspection deadline is exactly 90 days from commissioning
    assert app.inspection_deadline == comm_date + timedelta(days=90)
    assert app.inspection_deadline == date(2026, 4, 1)

    # Day 90: inspection passes on the deadline day
    updated = manager.record_inspection(app.application_id, date(2026, 4, 1), passed=True)
    assert updated.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT
    assert updated.approved_subsidy_amount == D("78000.00")
    assert updated.disbursement_date == date(2026, 5, 1)  # 30 days later


def test_inspection_on_day_91_lapses():
    comm_date = date(2026, 1, 1)
    manager = SubsidyManager(scheme_year_start=comm_date)
    app = manager.register_application("C1", "P1", Category.DOMESTIC, D("3.0"), comm_date)

    # Day 91: 91 days > 90 days -> LAPSED
    updated = manager.record_inspection(app.application_id, date(2026, 4, 2), passed=True)
    assert updated.status == SubsidyStatus.LAPSED
    assert updated.approved_subsidy_amount == ZERO
    assert updated.disbursement_date is None


def test_inspection_failed():
    manager = SubsidyManager()
    comm_date = date(2026, 4, 1)
    app = manager.register_application("C1", "P1", Category.DOMESTIC, D("2.5"), comm_date)

    updated = manager.record_inspection(app.application_id, date(2026, 5, 1), passed=False, remarks="Inverter failed standards")
    assert updated.status == SubsidyStatus.INSPECTION_FAILED
    assert updated.approved_subsidy_amount == ZERO
    assert updated.disbursement_date is None
    assert updated.remarks == "Inverter failed standards"


def test_refiled_inspection_applies_reduction():
    manager = SubsidyManager()
    comm_date = date(2026, 4, 1)
    app = manager.register_application("C1", "P1", Category.DOMESTIC, D("3.0"), comm_date)

    # 10% penalty on refiling: 78,000 * 0.90 = 70,200.00
    updated = manager.record_inspection(app.application_id, date(2026, 5, 1), passed=True, is_refiled=True)
    assert updated.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT
    assert updated.approved_subsidy_amount == D("70200.00")
    assert updated.disbursement_date == date(2026, 5, 31)


def test_disbursement_lifecycle():
    manager = SubsidyManager()
    comm_date = date(2026, 4, 1)
    app = manager.register_application("C1", "P1", Category.DOMESTIC, D("2.0"), comm_date)
    insp_date = date(2026, 4, 20)
    manager.record_inspection(app.application_id, insp_date, passed=True)

    expected_disburse_date = insp_date + timedelta(days=30)  # 2026-05-20
    assert app.disbursement_date == expected_disburse_date
    assert app.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT

    # Before disbursement date
    disbursed = manager.process_disbursements(as_of_date=date(2026, 5, 19))
    assert len(disbursed) == 0
    assert app.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT

    # On or after disbursement date
    disbursed = manager.process_disbursements(as_of_date=date(2026, 5, 20))
    assert len(disbursed) == 1
    assert app.status == SubsidyStatus.DISBURSED


def test_check_deadlines_lapses_pending():
    comm_date = date(2026, 1, 1)
    manager = SubsidyManager(scheme_year_start=comm_date)
    app = manager.register_application("C1", "P1", Category.DOMESTIC, D("2.0"), comm_date)
    # Deadline is 2026-04-01

    lapsed = manager.check_deadlines(as_of_date=date(2026, 4, 2))
    assert len(lapsed) == 1
    assert app.status == SubsidyStatus.LAPSED
    assert app.approved_subsidy_amount == ZERO


def test_subsidy_ledger_persistence(tmp_path: Path):
    ledger_file = tmp_path / "subsidy_ledger.json"
    manager1 = SubsidyManager(ledger_file=ledger_file)

    # 1: Passed application
    app1 = manager1.register_application("C1", "P1", Category.DOMESTIC, D("2.5"), date(2026, 4, 1))
    manager1.record_inspection(app1.application_id, date(2026, 5, 10), passed=True, remarks="Approved by inspector")

    # 2: Ineligible commercial
    manager1.register_application("C2", "P2", Category.COMMERCIAL, D("5.0"), date(2026, 4, 1))

    # 3: Failed application
    app3 = manager1.register_application("C3", "P3", Category.DOMESTIC, D("3.0"), date(2026, 4, 1))
    manager1.record_inspection(app3.application_id, date(2026, 5, 10), passed=False, remarks="Cable gauge violation")

    # Save ledger
    manager1.save_ledger()
    assert ledger_file.exists()
    del manager1

    # Reload in fresh SubsidyManager
    manager2 = SubsidyManager(ledger_file=ledger_file)
    assert len(manager2.get_all_applications()) == 3

    restored_app1 = manager2.get_application(app1.application_id)
    assert restored_app1 is not None
    assert restored_app1.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT
    assert restored_app1.approved_subsidy_amount == D("69000.00")
    assert restored_app1.disbursement_date == date(2026, 6, 9)
    assert restored_app1.remarks == "Approved by inspector"

    restored_app2 = manager2.get_application("SUB-C2-P2")
    assert restored_app2 is not None
    assert restored_app2.status == SubsidyStatus.NOT_ELIGIBLE
    assert restored_app2.base_subsidy_amount == ZERO

    restored_app3 = manager2.get_application(app3.application_id)
    assert restored_app3 is not None
    assert restored_app3.status == SubsidyStatus.INSPECTION_FAILED
    assert restored_app3.approved_subsidy_amount == ZERO
    assert restored_app3.remarks == "Cable gauge violation"


def test_export_report_csv_and_inspections_loading(tmp_path: Path):
    manager = SubsidyManager()
    manager.register_application("C1", "P1", Category.DOMESTIC, D("2.5"), date(2026, 4, 10))

    # Write an inspections.csv
    inspections_csv = tmp_path / "inspections.csv"
    inspections_csv.write_text(
        "consumer_id,inspection_date,passed,is_refiled,remarks\n"
        "C1,2026-05-15,true,false,PV panels checked\n",
        encoding="utf-8"
    )

    manager.load_inspections_csv(inspections_csv)
    app = manager.get_application("SUB-C1-P1")
    assert app.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT
    assert app.approved_subsidy_amount == D("69000.00")

    # Export report CSV
    report_csv = tmp_path / "subsidy_report.csv"
    manager.export_report_csv(report_csv)
    assert report_csv.exists()

    with report_csv.open(newline="", encoding="utf-8") as f:
        reader = list(csv.DictReader(f))
        assert len(reader) == 1
        row = reader[0]
        assert row["consumer_id"] == "C1"
        assert row["plant_id"] == "P1"
        assert row["status"] == "PASSED_WAITING_DISBURSEMENT"
        assert row["base_subsidy_amount"] == "69000.00"
        assert row["approved_subsidy_amount"] == "69000.00"
        assert row["inspection_date"] == "2026-05-15"
        assert row["disbursement_date"] == "2026-06-14"
        assert row["remarks"] == "PV panels checked"


def test_cli_subsidy_integration(tmp_path: Path):
    """Verify that main.run() generates both bills_output.csv and subsidy_report.csv."""
    from main import run

    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C1,Domestic User,DOMESTIC,3\n"
        "C2,Commercial User,COMMERCIAL,5\n",
        encoding="utf-8"
    )

    installations_csv = tmp_path / "installations.csv"
    installations_csv.write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P1,C1,2.5,2026-04-10\n"
        "P2,C2,4.0,2026-04-10\n",
        encoding="utf-8"
    )

    readings_csv = tmp_path / "readings.csv"
    readings_csv.write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C1,2026,4,200,100\n",
        encoding="utf-8"
    )

    run(tmp_path)

    # Verify both output files exist
    assert (tmp_path / "bills_output.csv").exists()
    assert (tmp_path / "billing_state.json").exists()
    assert (tmp_path / "subsidy_report.csv").exists()
    assert (tmp_path / "subsidy_ledger.json").exists()

    with (tmp_path / "subsidy_report.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 2
        # C1 is domestic 2.5 kWp -> eligible
        c1_row = next(r for r in rows if r["consumer_id"] == "C1")
        assert c1_row["status"] == "PENDING_INSPECTION"
        assert c1_row["base_subsidy_amount"] == "69000.00"

        # C2 is commercial -> not eligible
        c2_row = next(r for r in rows if r["consumer_id"] == "C2")
        assert c2_row["status"] == "NOT_ELIGIBLE"
        assert c2_row["base_subsidy_amount"] == "0.00"


def test_duplicate_application_prevention():
    """Verify that registering an application twice for the same consumer and plant raises ValueError."""
    manager = SubsidyManager()
    manager.register_application("C1", "P1", Category.DOMESTIC, D("2.5"), date(2026, 4, 10))

    with pytest.raises(ValueError) as exc_info:
        manager.register_application("C1", "P1", Category.DOMESTIC, D("2.5"), date(2026, 4, 10))

    assert "already registered" in str(exc_info.value)


def test_refile_lapsed_application_workflow():
    """Verify refiling a lapsed application with 10% penalty reduction, new deadline, and subsequent PASS."""
    comm_date = date(2026, 1, 1)
    manager = SubsidyManager(scheme_year_start=comm_date)
    app = manager.register_application("C1", "P1", Category.DOMESTIC, D("3.0"), comm_date)
    assert app.base_subsidy_amount == D("78000.00")

    # Day 91: causes lapse
    manager.record_inspection(app.application_id, date(2026, 4, 2), passed=True)
    assert app.status == SubsidyStatus.LAPSED

    # Refile application on 2026-04-10
    refile_date = date(2026, 4, 10)
    refiled_app = manager.refile_application(app.application_id, refile_date=refile_date)

    assert refiled_app.is_refiled is True
    assert refiled_app.status == SubsidyStatus.REFILED
    # Base amount discounted by 10%: 78,000 * 0.90 = Rs 70,200.00
    assert refiled_app.base_subsidy_amount == D("70200.00")
    # New inspection deadline: 90 days from refile date (2026-07-09)
    assert refiled_app.inspection_deadline == refile_date + timedelta(days=90)

    # Re-inspection on 2026-05-10 passes
    insp_date = date(2026, 5, 10)
    passed_app = manager.record_inspection(refiled_app.application_id, insp_date, passed=True)
    assert passed_app.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT
    assert passed_app.approved_subsidy_amount == D("70200.00")
    assert passed_app.disbursement_date == insp_date + timedelta(days=30)


def test_multiple_refilings_prohibited():
    """Verify that an application cannot be refiled more than once (Ambiguity A-11)."""
    comm_date = date(2026, 1, 1)
    manager = SubsidyManager(scheme_year_start=comm_date)
    app = manager.register_application("C1", "P1", Category.DOMESTIC, D("3.0"), comm_date)
    manager.record_inspection(app.application_id, date(2026, 4, 2), passed=True)
    assert app.status == SubsidyStatus.LAPSED

    manager.refile_application(app.application_id, refile_date=date(2026, 4, 10))

    with pytest.raises(ValueError) as exc_info:
        manager.refile_application(app.application_id, refile_date=date(2026, 5, 1))

    assert "already been refiled" in str(exc_info.value)

