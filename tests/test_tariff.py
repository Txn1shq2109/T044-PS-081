from decimal import Decimal as D
import pytest

from ps081.models import Category
from ps081.engines import TariffEngine, energy_charge, fixed_charge, electricity_duty


def test_br02_domestic_slab_boundary_100():
    """BR-02: Exactly 100 kWh billed -> 100 * 4.00 = Rs 400.00."""
    charge = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("100.00"))
    assert charge == D("400.00")


def test_br02_domestic_slab_boundary_101():
    """BR-02: 101 kWh billed -> (100 * 4.00) + (1 * 5.50) = Rs 405.50."""
    charge = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("101.00"))
    assert charge == D("405.50")


def test_br02_domestic_slab_boundary_200():
    """BR-02: 200 kWh billed -> (100 * 4.00) + (100 * 5.50) = Rs 950.00."""
    charge = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("200.00"))
    assert charge == D("950.00")


def test_br02_domestic_slab_boundary_201():
    """BR-02: 201 kWh billed -> 950.00 + (1 * 7.00) = Rs 957.00."""
    charge = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("201.00"))
    assert charge == D("957.00")


def test_br02_domestic_slab_boundary_300():
    """BR-02: 300 kWh billed -> (100 * 4) + (100 * 5.5) + (100 * 7) = Rs 1,650.00."""
    charge = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("300.00"))
    assert charge == D("1650.00")


def test_br02_domestic_slab_boundary_301():
    """BR-02: 301 kWh billed -> 1,650.00 + (1 * 8.00) = Rs 1,658.00."""
    charge = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("301.00"))
    assert charge == D("1658.00")


def test_br02_domestic_slab_350():
    """BR-02: 350 kWh billed -> 1,650.00 + (50 * 8.00) = Rs 2,050.00."""
    charge = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("350.00"))
    assert charge == D("2050.00")


def test_br02_commercial_flat_tariff():
    """BR-02: 250 kWh net billed -> 250 * 9.00 = Rs 2,250.00."""
    charge = TariffEngine.calculate_energy_charges(Category.COMMERCIAL, D("250.00"))
    assert charge == D("2250.00")


def test_br02_zero_net_billed_zero_energy_charge():
    """BR-02: 0 kWh net billed -> Energy charge = Rs 0.00."""
    charge_dom = TariffEngine.calculate_energy_charges(Category.DOMESTIC, D("0.00"))
    charge_com = TariffEngine.calculate_energy_charges(Category.COMMERCIAL, D("0.00"))
    assert charge_dom == D("0.00")
    assert charge_com == D("0.00")


def test_br04_fixed_charges_domestic_load_dominant():
    """BR-04: Load 5kW, Solar 3kW -> 5 * 50 = Rs 250.00."""
    charge = TariffEngine.calculate_fixed_charges(Category.DOMESTIC, D("5.0"), D("3.0"))
    assert charge == D("250.00")


def test_br04_fixed_charges_solar_dominant():
    """BR-04: Load 3kW, Solar 6kW -> 6 * 50 = Rs 300.00."""
    charge = TariffEngine.calculate_fixed_charges(Category.DOMESTIC, D("3.0"), D("6.0"))
    assert charge == D("300.00")


def test_br04_fixed_charges_commercial():
    """BR-04: Load 4kW, Solar 2kW -> 4 * 150 = Rs 600.00."""
    charge = TariffEngine.calculate_fixed_charges(Category.COMMERCIAL, D("4.0"), D("2.0"))
    assert charge == D("600.00")


def test_br07_domestic_duty_calculation():
    """BR-07: Energy Rs 1,000, Fixed Rs 250 -> Duty = 1000 * 0.09 = Rs 90.00."""
    duty = TariffEngine.calculate_electricity_duty(Category.DOMESTIC, D("1000.00"))
    assert duty == D("90.00")


def test_br07_commercial_duty_calculation():
    """BR-07: Energy Rs 1,000, Fixed Rs 600 -> Duty = 1000 * 0.06 = Rs 60.00."""
    duty = TariffEngine.calculate_electricity_duty(Category.COMMERCIAL, D("1000.00"))
    assert duty == D("60.00")


def test_br07_duty_on_zero_energy_minimum_bill():
    """BR-07: Energy Rs 0.00, Fixed Rs 250 -> Duty Rs 0.00, Gross bill Rs 250.00."""
    duty = TariffEngine.calculate_electricity_duty(Category.DOMESTIC, D("0.00"))
    fixed = TariffEngine.calculate_fixed_charges(Category.DOMESTIC, D("5.0"), D("3.0"))
    gross = D("0.00") + fixed + duty
    assert duty == D("0.00")
    assert fixed == D("250.00")
    assert gross == D("250.00")
