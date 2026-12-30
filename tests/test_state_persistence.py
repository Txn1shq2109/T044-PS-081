import csv
from datetime import date
from decimal import Decimal as D
from pathlib import Path
import pytest
from ps081.models import Category, MeterReading, SolarInstallation, ZERO
from ps081.billing import BillingEngine
from ps081.storage import save_state, load_state, serialize_state, deserialize_state


def test_serialize_deserialize_roundtrip():
    banks = {"C001": D("125.50"), "C002": D("0.00")}
    credits = {"C001": D("650.00"), "C002": D("12.75")}
    history = {"C001": [D("100"), D("150"), D("200")], "C002": [D("50")]}

    payload = serialize_state(banks, credits, history)
    loaded_banks, loaded_credits, loaded_history = deserialize_state(payload)

    assert loaded_banks == banks
    assert loaded_credits == credits
    assert loaded_history == history
    assert isinstance(loaded_banks["C001"], D)
    assert isinstance(loaded_credits["C001"], D)
    assert all(isinstance(x, D) for x in loaded_history["C001"])


def test_save_and_load_state_file(tmp_path: Path):
    state_file = tmp_path / "billing_state.json"
    banks = {"C001": D("250.00")}
    credits = {"C001": D("100.50")}
    history = {"C001": [D("110.00"), D("120.00")]}

    save_state(state_file, banks, credits, history)
    assert state_file.exists()

    loaded_banks, loaded_credits, loaded_history = load_state(state_file)
    assert loaded_banks == banks
    assert loaded_credits == credits
    assert loaded_history == history


def test_bank_balance_persisted_and_restored_across_runs(tmp_path: Path):
    """Verify that banked energy from Month 1 survives application restart and is drawn down in Month 2."""
    state_file = tmp_path / "billing_state.json"
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))

    # --- Session 1: Month 4 reading with surplus generation (+150 kWh surplus) ---
    engine1 = BillingEngine(state_file=state_file)
    reading1 = MeterReading("C1", 2026, 4, D("100"), D("250"))
    bill1 = engine1.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading1)

    assert bill1.bank_opening_kwh == D("0.00")
    assert bill1.bank_added_kwh == D("150.00")
    assert bill1.bank_closing_kwh == D("150.00")

    # Persist state and simulate shutting down the application
    engine1.save_state()
    del engine1

    # --- Session 2: Application restarted, Month 5 reading with deficit (import 200, export 50 -> net 150) ---
    engine2 = BillingEngine(state_file=state_file)
    assert engine2.energy_banks["C1"] == D("150.00")

    reading2 = MeterReading("C1", 2026, 5, D("200"), D("50"))
    bill2 = engine2.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading2)

    # The 150 kWh banked in Month 4 must be drawn down in Month 5
    assert bill2.bank_opening_kwh == D("150.00")
    assert bill2.bank_drawdown_kwh == D("150.00")
    assert bill2.net_billed_units == D("0.00")
    assert bill2.bank_closing_kwh == D("0.00")
    assert bill2.energy_charges == D("0.00")


def test_credit_balance_persisted_across_march_trueup(tmp_path: Path):
    """Verify that March true-up cash credit notes survive restart and offset April bills."""
    state_file = tmp_path / "billing_state.json"
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))

    # --- Session 1: Pre-populate bank in Feb, then March true-up clears bank to create credit note ---
    engine1 = BillingEngine(state_file=state_file)
    # Manually set 200 kWh in bank prior to March run
    engine1.energy_banks["C1"] = D("200.00")

    # March reading: net 0 (import 100, export 100) -> 200 banked units settled at ₹3.00/unit = ₹600.00 credit
    reading_mar = MeterReading("C1", 2026, 3, D("100"), D("100"))
    bill_mar = engine1.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading_mar)

    assert bill_mar.bank_closing_kwh == D("0.00")
    assert engine1.credit_balances["C1"] == D("600.00")

    engine1.save_state()
    del engine1

    # --- Session 2: Application restart in April ---
    engine2 = BillingEngine(state_file=state_file)
    assert engine2.credit_balances["C1"] == D("600.00")

    # April reading: net 150 units -> energy charges = 400 + 50*5.5 = 675.00, fixed = 250.00, duty = 60.75, gross = 985.75
    reading_apr = MeterReading("C1", 2026, 4, D("200"), D("50"))
    bill_apr = engine2.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading_apr)

    assert bill_apr.credit_applied == D("600.00")
    assert bill_apr.net_payable == bill_apr.gross_amount - D("600.00")
    assert engine2.credit_balances["C1"] == D("0.00")


def test_accepted_export_history_persisted_and_used_for_validation(tmp_path: Path):
    """Verify that accepted export history survives restart and is used for outlier estimation."""
    state_file = tmp_path / "billing_state.json"
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))

    # --- Session 1: 3 months of accepted exports (300, 320, 280 -> average 300) ---
    engine1 = BillingEngine(state_file=state_file)
    for m, exp in [(1, D("300")), (2, D("320")), (3, D("280"))]:
        reading = MeterReading("C1", 2026, m, D("400"), exp)
        bill = engine1.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading)
        assert not bill.estimated_export

    engine1.save_state()
    del engine1

    # --- Session 2: Restart engine and process month 4 with implausible spike (> 25% CUF ceiling) ---
    engine2 = BillingEngine(state_file=state_file)
    assert len(engine2.accepted_export_history["C1"]) == 3

    # For 5 kWp in 30 days (April), ceiling is 5 * 24 * 30 * 0.25 = 900 kWh.
    # Reading of 1500 kWh exceeds ceiling and must be rejected and estimated as average of history (300 kWh).
    spike_reading = MeterReading("C1", 2026, 4, D("400"), D("1500"))
    spike_bill = engine2.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, spike_reading)

    assert spike_bill.estimated_export is True
    assert spike_bill.effective_export_kwh == D("300.00")  # (300 + 320 + 280) / 3


def test_multi_consumer_independent_state(tmp_path: Path):
    state_file = tmp_path / "billing_state.json"
    engine1 = BillingEngine(state_file=state_file)
    engine1.energy_banks["C001"] = D("100.00")
    engine1.credit_balances["C001"] = D("50.00")
    engine1.accepted_export_history["C001"] = [D("150.00")]

    engine1.energy_banks["C002"] = D("0.00")
    engine1.credit_balances["C002"] = D("200.00")
    engine1.accepted_export_history["C002"] = [D("75.00"), D("85.00")]

    engine1.save_state()
    del engine1

    engine2 = BillingEngine(state_file=state_file)
    assert engine2.energy_banks["C001"] == D("100.00")
    assert engine2.energy_banks["C002"] == D("0.00")
    assert engine2.credit_balances["C001"] == D("50.00")
    assert engine2.credit_balances["C002"] == D("200.00")
    assert engine2.accepted_export_history["C001"] == [D("150.00")]
    assert engine2.accepted_export_history["C002"] == [D("75.00"), D("85.00")]


def test_invalid_and_corrupt_state_handling(tmp_path: Path):
    # Non-existent file
    with pytest.raises(FileNotFoundError):
        load_state(tmp_path / "missing.json")

    # Corrupt JSON file
    corrupt_file = tmp_path / "corrupt.json"
    corrupt_file.write_text("{ this is not valid json }", encoding="utf-8")
    with pytest.raises(ValueError, match="Corrupted or invalid JSON"):
        load_state(corrupt_file)

    # Invalid numeric value in state
    bad_data_file = tmp_path / "bad_data.json"
    bad_data_file.write_text('{"version": 1, "consumers": {"C1": {"energy_bank_kwh": "invalid_number"}}}', encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid numeric value"):
        load_state(bad_data_file)


def test_cli_monthly_run_persistence(tmp_path: Path):
    """End-to-end integration test with main.py run across two successive monthly batches."""
    from main import run

    # Setup consumers.csv and installations.csv
    consumers_csv = tmp_path / "consumers.csv"
    consumers_csv.write_text(
        "consumer_id,name,category,sanctioned_load_kw\n"
        "C100,Test User,DOMESTIC,5\n",
        encoding="utf-8"
    )
    installations_csv = tmp_path / "installations.csv"
    installations_csv.write_text(
        "plant_id,consumer_id,capacity_kwp,commissioning_date\n"
        "P100,C100,5,2026-01-01\n",
        encoding="utf-8"
    )

    # Month 1: surplus generation (+100 kWh to bank)
    readings_csv = tmp_path / "readings.csv"
    readings_csv.write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C100,2026,4,100,200\n",
        encoding="utf-8"
    )

    state_file = tmp_path / "billing_state.json"
    run(tmp_path, state_file=state_file)

    assert state_file.exists()
    # Read output bill for Month 1
    with (tmp_path / "bills_output.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 1
        assert D(rows[0]["bank_opening_kwh"]) == D("0.00")
        assert D(rows[0]["bank_closing_kwh"]) == D("100.00")

    # Month 2: deficit generation (net +50 kWh), should draw down from the 100 kWh banked
    readings_csv.write_text(
        "consumer_id,year,month,import_kwh,export_kwh\n"
        "C100,2026,5,150,100\n",
        encoding="utf-8"
    )

    run(tmp_path, state_file=state_file)

    # Read output bill for Month 2
    with (tmp_path / "bills_output.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 1
        assert D(rows[0]["bank_opening_kwh"]) == D("100.00")
        assert D(rows[0]["bank_drawdown_kwh"]) == D("50.00")
        assert D(rows[0]["net_billed_units"]) == D("0.00")
        assert D(rows[0]["bank_closing_kwh"]) == D("50.00")
