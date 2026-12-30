from datetime import date
from decimal import Decimal as D
from pathlib import Path
import pytest

from ps081.models import Category, MeterReading, ReadingStatus, SolarInstallation, SubsidyStatus, ZERO
from ps081.engines import (
    validate_export,
    drawdown_bank,
    calculate_subsidy,
    inspect_subsidy,
    march_true_up,
    apply_credit,
)
from ps081.billing import BillingEngine


def test_ec01_net_exactly_zero():
    """EC-01: Net exactly zero: bill equals fixed charge plus zero duty."""
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))
    reading = MeterReading("C1", 2026, 5, D("150.00"), D("150.00"))

    bill = engine.create_monthly_bill(
        category=Category.DOMESTIC,
        sanctioned_load_kw=D("5.0"),
        installation=installation,
        reading=reading,
    )

    assert bill.net_units == D("0.00")
    assert bill.bank_added_kwh == D("0.00")
    assert bill.bank_drawdown_kwh == D("0.00")
    assert bill.net_billed_units == D("0.00")
    assert bill.energy_charges == D("0.00")
    assert bill.electricity_duty == D("0.00")
    # Fixed charges = 5 kW * Rs 50 = Rs 250.00
    assert bill.fixed_charges == D("250.00")
    assert bill.gross_amount == D("250.00")
    assert bill.net_payable == D("250.00")


def test_ec02_banked_equals_positive_net():
    """EC-02: Banked units exactly equal positive net units: billed energy is zero."""
    engine = BillingEngine()
    engine.energy_banks["C1"] = D("100.00")
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))
    # Import 200, Export 100 -> Net 100. Available bank = 100.
    reading = MeterReading("C1", 2026, 5, D("200.00"), D("100.00"))

    bill = engine.create_monthly_bill(
        category=Category.DOMESTIC,
        sanctioned_load_kw=D("5.0"),
        installation=installation,
        reading=reading,
    )

    assert bill.net_units == D("100.00")
    assert bill.bank_opening_kwh == D("100.00")
    assert bill.bank_drawdown_kwh == D("100.00")
    assert bill.net_billed_units == D("0.00")
    assert bill.energy_charges == D("0.00")
    assert bill.electricity_duty == D("0.00")
    assert bill.bank_closing_kwh == D("0.00")
    assert engine.get_bank_balance("C1") == D("0.00")


def test_ec03_subsidy_fractional_2_point_5_kw():
    """EC-03: 2.5 kW installation: subsidy = 2 * 30,000 + 0.5 * 18,000 = Rs 69,000.00."""
    amount, status = calculate_subsidy(
        category=Category.DOMESTIC,
        capacity_kwp=D("2.5"),
        commissioning_date=date(2026, 5, 1),
        scheme_year_start=date(2026, 4, 1),
    )
    assert status == "PENDING_INSPECTION"
    assert amount == D("69000.00")


def test_ec04_inspection_day_90_vs_91_boundary():
    """EC-04: Inspection on day 90 is allowed (PASS); day 91 causes lapse."""
    comm_date = date(2026, 1, 1)

    # Day 90: 2026-04-01 -> Allowed
    res_day_90 = inspect_subsidy(
        commissioning_date=comm_date,
        inspection_date=date(2026, 4, 1),
        passed=True,
        base_amount=D("78000.00"),
    )
    assert res_day_90["status"] == "PASSED_WAITING_DISBURSEMENT"
    assert res_day_90["amount"] == D("78000.00")
    assert res_day_90["disbursement_date"] == date(2026, 5, 1)

    # Day 91: 2026-04-02 -> Lapsed
    res_day_91 = inspect_subsidy(
        commissioning_date=comm_date,
        inspection_date=date(2026, 4, 2),
        passed=True,
        base_amount=D("78000.00"),
    )
    assert res_day_91["status"] == "LAPSED"
    assert res_day_91["amount"] == ZERO
    assert res_day_91["disbursement_date"] is None


def test_ec05_commissioning_31_march_previous_scheme():
    """EC-05: Commissioning on 31 March: previous year's subsidy rate applies."""
    amount, status = calculate_subsidy(
        category=Category.DOMESTIC,
        capacity_kwp=D("3.0"),
        commissioning_date=date(2026, 3, 31),
        scheme_year_start=date(2026, 4, 1),
    )
    assert status == "PREVIOUS_YEAR_SCHEME_APPLIES"
    assert amount == D("0.00")


def test_ec06_february_28_day_cuf_validation():
    """EC-06: Implausible export in a 28-day February: 4 kW * 24 * 28 * 0.25 = 672 kWh."""
    capacity = D("4.0")
    days = 28
    # Exact ceiling: 4 * 24 * 28 * 0.25 = 672.0 kWh
    effective, estimated = validate_export(capacity, days, D("672.00"), [])
    assert not estimated
    assert effective == D("672.00")

    # Exceeding ceiling by 1 unit -> Rejected & Estimated via fallback (15% CUF)
    effective_rej, estimated_rej = validate_export(capacity, days, D("673.00"), [])
    assert estimated_rej
    # Fallback 15% CUF: 4 * 24 * 28 * 0.15 = 403.20 kWh
    assert effective_rej == D("403.20")


def test_ec07_march_settlement_zero_bank_no_credit_note():
    """EC-07: March settlement with zero bank: no credit note printed or issued."""
    note, bank = march_true_up("C1", 2026, 3, D("0.00"))
    assert note is None
    assert bank == D("0.00")

    # In full billing engine
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))
    reading = MeterReading("C1", 2026, 3, D("100.00"), D("100.00"))
    bill = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading)

    assert bill.bank_closing_kwh == D("0.00")
    assert engine.get_credit_balance("C1") == D("0.00")


def test_ec08_credit_note_exceeds_bill_remainder_carries():
    """EC-08: Credit note larger than April bill: remainder carries forward."""
    gross_bill = D("600.00")
    credit_balance = D("1500.00")

    payable, remaining_credit, credit_applied = apply_credit(gross_bill, credit_balance)

    assert payable == D("0.00")
    assert credit_applied == D("600.00")
    assert remaining_credit == D("900.00")

    # In full billing engine: Month 4 has Rs 1500 credit note
    engine = BillingEngine()
    engine.credit_balances["C1"] = D("1500.00")
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))
    # Import 200, Export 50 -> Net 150. Energy = 675, Fixed = 250, Duty = 60.75 -> Gross = 985.75
    reading = MeterReading("C1", 2026, 4, D("200.00"), D("50.00"))
    bill = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading)

    assert bill.gross_amount == D("985.75")
    assert bill.credit_applied == D("985.75")
    assert bill.net_payable == D("0.00")
    # Remainder: 1500 - 985.75 = 514.25 carries forward
    assert engine.get_credit_balance("C1") == D("514.25")
