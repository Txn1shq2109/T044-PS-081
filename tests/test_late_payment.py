from datetime import date, timedelta
from decimal import Decimal as D
import pytest

from ps081.models import Category, MeterReading, SolarInstallation, ZERO
from ps081.billing import BillingEngine
from ps081.engines import LatePaymentEngine, late_interest


def test_br11_on_time_payment_zero_interest():
    """BR-11: Paid on day 15 following bill date -> Interest = Rs 0.00."""
    bill_date = date(2026, 4, 1)
    pay_on_due = bill_date + timedelta(days=15)  # Exactly day 15
    pay_early = bill_date + timedelta(days=5)

    interest_on_due = LatePaymentEngine.calculate_interest(bill_date, pay_on_due, D("1000.00"), D("250.00"))
    interest_early = LatePaymentEngine.calculate_interest(bill_date, pay_early, D("1000.00"), D("250.00"))

    assert interest_on_due == D("0.00")
    assert interest_early == D("0.00")


def test_br11_overdue_interest_calculation():
    """BR-11: Base Rs 1,000, 10 days overdue past grace -> 1000 * (0.015/30) * 10 = Rs 5.00."""
    bill_date = date(2026, 4, 1)
    payment_date = bill_date + timedelta(days=25)  # 25 - 15 = 10 overdue days

    interest = LatePaymentEngine.calculate_interest(
        bill_date=bill_date,
        payment_date=payment_date,
        energy_charges=D("800.00"),
        fixed_charges=D("200.00"),
    )
    # Base: 800 + 200 = 1000. Daily rate: 0.015 / 30 = 0.0005. Overdue days: 10. Interest = 1000 * 0.0005 * 10 = 5.00
    assert interest == D("5.00")


def test_br11_duty_excluded_from_interest_base():
    """BR-11: Electricity duty is strictly excluded from interest calculation base."""
    bill_date = date(2026, 4, 1)
    payment_date = bill_date + timedelta(days=25)  # 10 overdue days

    # Only energy and fixed are passed to late_interest; duty (e.g. Rs 90) must not be included
    energy = D("1000.00")
    fixed = D("200.00")
    # Base = 1200. Interest = 1200 * (0.015/30) * 10 = Rs 6.00
    interest = LatePaymentEngine.calculate_interest(bill_date, payment_date, energy, fixed)
    assert interest == D("6.00")


def test_br11_credit_note_cannot_offset_interest():
    """BR-11: Credit notes cannot offset late-payment interest."""
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))
    reading = MeterReading("C1", 2026, 4, D("200.00"), D("50.00"))

    # Give consumer a large credit note of Rs 5,000
    engine.credit_balances["C1"] = D("5000.00")
    bill = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading)

    # Net payable before late payment is 0.00 (gross Rs 985.75 fully covered by credit note)
    assert bill.gross_amount == D("985.75")
    assert bill.credit_applied == D("985.75")
    assert bill.net_payable == D("0.00")

    # Assess late payment: 10 days overdue
    bill_date = date(2026, 4, 1)
    pay_date = date(2026, 4, 26)  # 25 days after bill date = 10 days overdue
    overdue_bill = engine.assess_late_payment(bill, bill_date, pay_date)

    # Energy: 675.00, Fixed: 250.00 -> Base = 925.00
    # Interest = 925 * (0.015/30) * 10 = 4.625 -> Rs 4.63
    assert overdue_bill.late_interest == D("4.63")
    # Overdue interest MUST be added to net_payable and cannot be absorbed by the credit note!
    assert overdue_bill.net_payable == D("4.63")
