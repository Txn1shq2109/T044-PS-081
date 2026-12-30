from datetime import date
from decimal import Decimal as D
from ps081.models import Category
from ps081.engines import *

def test_domestic_slabs():
    assert energy_charge(Category.DOMESTIC, D('101')) == D('405.50')
    assert energy_charge(Category.DOMESTIC, D('200')) == D('950.00')
    assert energy_charge(Category.DOMESTIC, D('301')) == D('1658.00')

def test_commercial_flat():
    assert energy_charge(Category.COMMERCIAL, D('250')) == D('2250.00')

def test_bank_drawdown_exact():
    assert drawdown_bank(D('100'), D('100')) == (D('100'), D('0'), D('0'), D('0'))

def test_oversized_export_forfeiture():
    assert apply_forfeiture(D('5'), D('3'), D('100'), D('250')) == (D('100'), D('150'))

def test_subsidy_fractional():
    assert calculate_subsidy(Category.DOMESTIC, D('2.5'), date(2026, 4, 1), date(2026, 4, 1))[0] == D('69000.00')

def test_inspection_day_90_and_91():
    d = date(2026, 1, 1)
    assert inspect_subsidy(d, date(2026, 4, 1), True, D('78000'))['status'] == 'PASSED_WAITING_DISBURSEMENT'
    assert inspect_subsidy(d, date(2026, 4, 2), True, D('78000'))['status'] == 'LAPSED'

def test_export_validation_average_and_fallback():
    assert validate_export(D('5'), 30, D('950'), [D('400'), D('420'), D('380')]) == (D('400'), True)
    assert validate_export(D('5'), 30, D('950'), []) == (D('540.00'), True)

def test_late_interest():
    assert late_interest(date(2026, 1, 1), date(2026, 1, 26), D('700'), D('300')) == D('5.00')

def test_credit_note_carries_remainder():
    assert apply_credit(D('600'), D('1500')) == (D('0.00'), D('900.00'), D('600.00'))

def test_march_trueup():
    note, bank = march_true_up('C1', 2026, 3, D('200'))
    assert note['amount'] == D('600.00') and bank == D('0')
    assert march_true_up('C1', 2026, 3, D('0')) == (None, D('0'))
