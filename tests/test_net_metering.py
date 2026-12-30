from datetime import date
from decimal import Decimal as D
import pytest

from ps081.models import Category, MeterReading, SolarInstallation, ZERO
from ps081.billing import BillingEngine
from ps081.engines import NetMeteringEngine


def test_br01_positive_net_is_billed():
    """BR-01: Import 250, Export 100 -> Net 150 (billed); Bank addition = 0."""
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))
    reading = MeterReading("C1", 2026, 4, D("250.00"), D("100.00"))

    bill = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading)

    assert bill.net_units == D("150.00")
    assert bill.bank_added_kwh == D("0.00")
    assert bill.bank_drawdown_kwh == D("0.00")
    assert bill.net_billed_units == D("150.00")
    assert bill.bank_closing_kwh == D("0.00")


def test_br01_negative_net_is_banked():
    """BR-01: Import 100, Export 250 -> Net -150; Bank addition = 150."""
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))
    reading = MeterReading("C1", 2026, 4, D("100.00"), D("250.00"))

    bill = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading)

    assert bill.net_units == D("-150.00")
    assert bill.bank_added_kwh == D("150.00")
    assert bill.bank_closing_kwh == D("150.00")
    assert bill.net_billed_units == D("0.00")
    assert bill.energy_charges == D("0.00")
    assert engine.get_bank_balance("C1") == D("150.00")


def test_br01_bank_carryforward_across_months():
    """BR-01: Bank accumulated in May carries into June unbroken."""
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("5.0"), date(2026, 1, 1))

    # May (Month 5): Net surplus of 120 kWh added to bank
    reading_may = MeterReading("C1", 2026, 5, D("80.00"), D("200.00"))
    bill_may = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading_may)
    assert bill_may.bank_closing_kwh == D("120.00")

    # June (Month 6): Net deficit of 50 kWh consumes 50 kWh from bank, leaving 70 kWh
    reading_jun = MeterReading("C1", 2026, 6, D("150.00"), D("100.00"))
    bill_jun = engine.create_monthly_bill(Category.DOMESTIC, D("5.0"), installation, reading_jun)
    assert bill_jun.bank_opening_kwh == D("120.00")
    assert bill_jun.bank_drawdown_kwh == D("50.00")
    assert bill_jun.bank_closing_kwh == D("70.00")
    assert bill_jun.net_billed_units == D("0.00")


def test_br03_bank_drawdown_partial():
    """BR-03: Net 120, Bank 50 -> Drawdown 50, Billed 70, Bank 0."""
    draw, billed, remaining_bank, added = NetMeteringEngine.drawdown_bank(D("120.00"), D("50.00"))
    assert draw == D("50.00")
    assert billed == D("70.00")
    assert remaining_bank == D("0.00")
    assert added == D("0.00")


def test_br03_bank_drawdown_capped_at_net():
    """BR-03: Net 60, Bank 100 -> Drawdown 60, Billed 0, Bank 40."""
    draw, billed, remaining_bank, added = NetMeteringEngine.drawdown_bank(D("60.00"), D("100.00"))
    assert draw == D("60.00")
    assert billed == D("0.00")
    assert remaining_bank == D("40.00")
    assert added == D("0.00")


def test_br05_oversized_forfeiture_exceeding_import():
    """BR-05: Solar 5kW > Load 3kW; Import 100, Export 250 -> Forfeited 150, Eligible 100, Net 0."""
    eligible, forfeited = NetMeteringEngine.apply_forfeiture(
        capacity_kwp=D("5.0"),
        sanctioned_load_kw=D("3.0"),
        import_kwh=D("100.00"),
        export_kwh=D("250.00"),
    )
    assert eligible == D("100.00")
    assert forfeited == D("150.00")

    # In monthly billing
    engine = BillingEngine()
    installation = SolarInstallation("P_OVER", "C_OVER", D("5.0"), date(2026, 1, 1))
    reading = MeterReading("C_OVER", 2026, 5, D("100.00"), D("250.00"))
    bill = engine.create_monthly_bill(Category.DOMESTIC, D("3.0"), installation, reading)

    assert bill.forfeited_kwh == D("150.00")
    assert bill.effective_export_kwh == D("250.00")
    assert bill.net_units == D("0.00")
    assert bill.bank_added_kwh == D("0.00")
    assert bill.bank_closing_kwh == D("0.00")


def test_br05_no_forfeiture_when_load_greater():
    """BR-05: Solar 3kW <= Load 5kW; Import 100, Export 250 -> Forfeited 0, Bank 150."""
    eligible, forfeited = NetMeteringEngine.apply_forfeiture(
        capacity_kwp=D("3.0"),
        sanctioned_load_kw=D("5.0"),
        import_kwh=D("100.00"),
        export_kwh=D("250.00"),
    )
    assert eligible == D("250.00")
    assert forfeited == D("0.00")


def test_multi_month_consecutive_billing_cycle():
    """Verify continuous 4-month lifecycle from April to July."""
    engine = BillingEngine()
    installation = SolarInstallation("P1", "C1", D("4.0"), date(2026, 1, 1))

    # Month 4: High export surplus (+100 banked)
    b4 = engine.create_monthly_bill(Category.DOMESTIC, D("4.0"), installation, MeterReading("C1", 2026, 4, D("100"), D("200")))
    assert b4.bank_closing_kwh == D("100.00")

    # Month 5: More surplus (+50 banked -> total 150)
    b5 = engine.create_monthly_bill(Category.DOMESTIC, D("4.0"), installation, MeterReading("C1", 2026, 5, D("150"), D("200")))
    assert b5.bank_closing_kwh == D("150.00")

    # Month 6: Deficit of 80 (draw 80 -> remaining 70)
    b6 = engine.create_monthly_bill(Category.DOMESTIC, D("4.0"), installation, MeterReading("C1", 2026, 6, D("200"), D("120")))
    assert b6.bank_drawdown_kwh == D("80.00")
    assert b6.bank_closing_kwh == D("70.00")

    # Month 7: Deficit of 120 (draw 70 -> net billed 50, bank 0)
    b7 = engine.create_monthly_bill(Category.DOMESTIC, D("4.0"), installation, MeterReading("C1", 2026, 7, D("220"), D("100")))
    assert b7.bank_drawdown_kwh == D("70.00")
    assert b7.net_billed_units == D("50.00")
    assert b7.bank_closing_kwh == D("0.00")


def test_multiple_consumers_independent_metering():
    """Verify independent billing cycles for domestic and commercial consumers."""
    engine = BillingEngine()
    inst_dom = SolarInstallation("P_DOM", "C_DOM", D("3.0"), date(2026, 1, 1))
    inst_com = SolarInstallation("P_COM", "C_COM", D("10.0"), date(2026, 1, 1))

    # Month 4 readings
    b_dom = engine.create_monthly_bill(Category.DOMESTIC, D("3.0"), inst_dom, MeterReading("C_DOM", 2026, 4, D("80"), D("180")))
    b_com = engine.create_monthly_bill(Category.COMMERCIAL, D("10.0"), inst_com, MeterReading("C_COM", 2026, 4, D("500"), D("200")))

    assert b_dom.bank_closing_kwh == D("100.00")
    assert b_com.bank_closing_kwh == D("0.00")
    assert b_com.net_billed_units == D("300.00")
    assert b_com.energy_charges == D("2700.00")  # 300 * Rs 9.00
    assert engine.get_bank_balance("C_DOM") == D("100.00")
    assert engine.get_bank_balance("C_COM") == D("0.00")
