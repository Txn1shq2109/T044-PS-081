from datetime import date
from decimal import Decimal as D
import pytest

from ps081.models import Category, MeterReading, SolarInstallation, ZERO
from ps081.billing import BillingEngine
from ps081.engines import AnnualSettlementEngine, march_true_up, reset_bank_on_april_first, apply_credit


def test_br06_march_settlement_issues_credit_note():
    """BR-06: March closing bank 200 -> Credit note issued for Rs 600.00."""
    note, closing_bank = AnnualSettlementEngine.settle_banked_units("C1", 2026, 3, D("200.00"))
    assert note is not None
    assert note["amount"] == D("600.00")
    assert note["settled_units"] == D("200.00")
    assert closing_bank == D("0.00")


def test_br06_april_first_bank_reset():
    """BR-06: Following March settlement, energy bank resets to 0.00 on 1 April."""
    assert AnnualSettlementEngine.reset_bank_on_april_first() == D("0.00")
    assert reset_bank_on_april_first(D("150.00")) == D("0.00")

    # In BillingEngine
    engine = BillingEngine()
    engine.energy_banks["C1"] = D("250.00")
    engine.reset_annual_bank("C1")
    assert engine.get_bank_balance("C1") == D("0.00")


def test_br06_non_march_months_no_settlement():
    """BR-06: Bank 200 in November -> Credit note is None; Bank unchanged."""
    note, closing_bank = AnnualSettlementEngine.settle_banked_units("C1", 2026, 11, D("200.00"))
    assert note is None
    assert closing_bank == D("200.00")


def test_credit_note_offsets_gross_bill_components():
    """BR-06 / Ambiguity A-06: Credit note offsets energy + fixed + duty, never interest."""
    gross_bill = D("1200.00")  # Energy 800 + Fixed 300 + Duty 100
    credit_balance = D("500.00")

    payable, remaining_credit, credit_applied = apply_credit(gross_bill, credit_balance)

    assert credit_applied == D("500.00")
    assert payable == D("700.00")
    assert remaining_credit == D("0.00")


def test_march_trueup_then_april_fresh_banking_cycle():
    """Verify that March true-up clears bank to create credit note, then April opens at 0 and banks fresh surplus."""
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))

    # Pre-existing bank of 100 in March
    engine.energy_banks["C1"] = D("100.00")
    # March reading: import 50, export 50 -> net 0. Closing bank 100 settled @ Rs 3 -> Rs 300 credit note
    b_mar = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, MeterReading("C1", 2026, 3, D("50"), D("50")))
    assert b_mar.bank_closing_kwh == D("0.00")
    assert engine.get_bank_balance("C1") == D("0.00")
    assert engine.get_credit_balance("C1") == D("300.00")

    # April reading: import 80, export 180 -> net -100. Bank opens at 0, adds 100
    b_apr = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, MeterReading("C1", 2026, 4, D("80"), D("180")))
    assert b_apr.bank_opening_kwh == D("0.00")
    assert b_apr.bank_added_kwh == D("100.00")
    assert b_apr.bank_closing_kwh == D("100.00")
    # April gross bill is fixed charges 250 (energy 0, duty 0). Credit note Rs 300 offsets Rs 250 -> payable 0, remaining credit 50
    assert b_apr.fixed_charges == D("250.00")
    assert b_apr.gross_amount == D("250.00")
    assert b_apr.credit_applied == D("250.00")
    assert b_apr.net_payable == D("0.00")
    assert engine.get_credit_balance("C1") == D("50.00")
