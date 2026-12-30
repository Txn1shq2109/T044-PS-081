import csv
from datetime import date
from decimal import Decimal as D
from pathlib import Path
import pytest

from ps081.models import Category
from ps081.validators import (
    CSVValidationError,
    validate_and_load_consumers,
    validate_and_load_installations,
    validate_and_load_readings,
    validate_and_load_inspections,
    validate_all_inputs,
)
from main import run


def test_missing_required_columns(tmp_path: Path):
    bad_consumers = tmp_path / "consumers.csv"
    # Missing 'sanctioned_load_kw'
    bad_consumers.write_text("consumer_id,name,category\nC001,John,DOMESTIC\n", encoding="utf-8")

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_consumers(bad_consumers)

    assert "Missing required column(s)" in str(exc_info.value)
    assert "sanctioned_load_kw" in str(exc_info.value)


def test_empty_consumer_fields(tmp_path: Path):
    bad_consumers = tmp_path / "consumers.csv"
    bad_consumers.write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,,DOMESTIC,5\n"
        ",Alice,COMMERCIAL,10\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_consumers(bad_consumers)

    err_msg = str(exc_info.value)
    assert "[consumers.csv: Row 2] 'name' cannot be empty" in err_msg
    assert "[consumers.csv: Row 3] 'consumer_id' cannot be empty" in err_msg


def test_duplicate_consumer_id(tmp_path: Path):
    bad_consumers = tmp_path / "consumers.csv"
    bad_consumers.write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,User One,DOMESTIC,5\n"
        "C001,User Two,COMMERCIAL,10\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_consumers(bad_consumers)

    assert "Duplicate consumer_id 'C001'" in str(exc_info.value)


def test_invalid_category_and_negative_load(tmp_path: Path):
    bad_consumers = tmp_path / "consumers.csv"
    bad_consumers.write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,User One,INDUSTRIAL,5\n"
        "C002,User Two,DOMESTIC,-3\n"
        "C003,User Three,DOMESTIC,0\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_consumers(bad_consumers)

    err_msg = str(exc_info.value)
    assert "Invalid category 'INDUSTRIAL'" in err_msg
    assert "Row 3" in err_msg and "must be strictly positive" in err_msg
    assert "Row 4" in err_msg and "must be strictly positive" in err_msg


def test_installation_unknown_consumer_and_duplicate_plant(tmp_path: Path):
    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,User One,DOMESTIC,5\n",
        encoding="utf-8"
    )
    consumers = validate_and_load_consumers(consumers_csv)

    bad_installations = tmp_path / "installations.csv"
    bad_installations.write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C999,3.0,2026-04-10\n"
        "P001,C001,3.0,2026-04-10\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_installations(bad_installations, consumers)

    err_msg = str(exc_info.value)
    assert "consumer_id 'C999' does not exist in consumers.csv" in err_msg
    assert "Duplicate plant_id 'P001'" in err_msg


def test_installation_invalid_capacity_and_date(tmp_path: Path):
    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C001,User One,DOMESTIC,5\n"
        "C002,User Two,DOMESTIC,5\n",
        encoding="utf-8"
    )
    consumers = validate_and_load_consumers(consumers_csv)

    bad_installations = tmp_path / "installations.csv"
    bad_installations.write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P001,C001,-2.5,2026-04-10\n"
        "P002,C002,3.0,2026-02-30\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_installations(bad_installations, consumers)

    err_msg = str(exc_info.value)
    assert "must be strictly positive" in err_msg
    assert "Invalid date '2026-02-30'" in err_msg


def test_readings_negative_units_and_invalid_period(tmp_path: Path):
    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text("consumer_id,name,category,sanctioned_load_kw\nC001,User One,DOMESTIC,5\n", encoding="utf-8")
    consumers = validate_and_load_consumers(consumers_csv)

    inst_csv = tmp_path / "installations.csv"
    inst_csv.write_text("plant_id,consumer_id,capacity_kwp,commissioning_date\nP001,C001,5,2026-01-01\n", encoding="utf-8")
    installations = validate_and_load_installations(inst_csv, consumers)

    bad_readings = tmp_path / "readings.csv"
    bad_readings.write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,-150,100\n"
        "C001,2026,5,200,-50\n"
        "C001,2026,13,100,50\n"
        "C001,1995,4,100,50\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_readings(bad_readings, consumers, installations)

    err_msg = str(exc_info.value)
    assert "import_kwh' cannot be negative, got '-150'" in err_msg
    assert "export_kwh' cannot be negative, got '-50'" in err_msg
    assert "month' must be at most 12, got 13" in err_msg
    assert "year' must be at least 2000, got 1995" in err_msg


def test_readings_duplicate_billing_period(tmp_path: Path):
    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text("consumer_id,name,category,sanctioned_load_kw\nC001,User One,DOMESTIC,5\n", encoding="utf-8")
    consumers = validate_and_load_consumers(consumers_csv)

    inst_csv = tmp_path / "installations.csv"
    inst_csv.write_text("plant_id,consumer_id,capacity_kwp,commissioning_date\nP001,C001,5,2026-01-01\n", encoding="utf-8")
    installations = validate_and_load_installations(inst_csv, consumers)

    bad_readings = tmp_path / "readings.csv"
    bad_readings.write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,150,100\n"
        "C001,2026,4,200,80\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_readings(bad_readings, consumers, installations)

    assert "Duplicate reading for consumer 'C001' in period 2026-04" in str(exc_info.value)


def test_inspection_date_preceding_commissioning(tmp_path: Path):
    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text("consumer_id,name,category,sanctioned_load_kw\nC001,User One,DOMESTIC,5\n", encoding="utf-8")
    consumers = validate_and_load_consumers(consumers_csv)

    inst_csv = tmp_path / "installations.csv"
    inst_csv.write_text("plant_id,consumer_id,capacity_kwp,commissioning_date\nP001,C001,5,2026-04-10\n", encoding="utf-8")
    installations = validate_and_load_installations(inst_csv, consumers)

    bad_inspections = tmp_path / "inspections.csv"
    # Commissioning is 2026-04-10, inspection cannot be 2026-03-01
    bad_inspections.write_text(
        "consumer_id,inspection_date,passed,is_refiled,remarks\n"
        "C001,2026-03-01,true,false,Too early\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_inspections(bad_inspections, consumers, installations)

    assert "cannot precede solar commissioning_date (2026-04-10)" in str(exc_info.value)


def test_invalid_input_does_not_modify_state_or_outputs(tmp_path: Path):
    """Verify that invalid inputs fail immediately without partially overwriting outputs or state."""
    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text("consumer_id,name,category,sanctioned_load_kw\nC001,User One,DOMESTIC,5\n", encoding="utf-8")
    inst_csv = tmp_path / "installations.csv"
    inst_csv.write_text("plant_id,consumer_id,capacity_kwp,commissioning_date\nP001,C001,5,2026-01-01\n", encoding="utf-8")

    # Pre-existing state and output files
    bills_output = tmp_path / "bills_output.csv"
    bills_output.write_text("PRE_EXISTING_BILLS_DATA\n", encoding="utf-8")
    state_file = tmp_path / "billing_state.json"
    state_file.write_text('{"version": 1, "consumers": {"C001": {"energy_bank_kwh": "999.00"}}}', encoding="utf-8")

    # Invalid readings CSV (negative reading)
    readings_csv = tmp_path / "readings.csv"
    readings_csv.write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C001,2026,4,-200,100\n",
        encoding="utf-8"
    )

    with pytest.raises(CSVValidationError):
        run(tmp_path, state_file=state_file)

    # Verify existing files are intact and uncorrupted
    assert bills_output.read_text(encoding="utf-8") == "PRE_EXISTING_BILLS_DATA\n"
    assert "999.00" in state_file.read_text(encoding="utf-8")
    assert not (tmp_path / "subsidy_report.csv").exists()
