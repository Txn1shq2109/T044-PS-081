from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4
from .models import Category, ZERO, Bill, ReadingStatus, ConsumerLedgerEntry

CENT = Decimal('0.01')
D = Decimal

def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)

def validate_nonnegative(**values: Decimal) -> None:
    for name, value in values.items():
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{name} must be a finite, non-negative Decimal')

def validate_export(capacity_kwp: Decimal, days: int, reported_export: Decimal,
                    accepted_history: list[Decimal]) -> tuple[Decimal, bool]:
    validate_nonnegative(capacity_kwp=capacity_kwp, reported_export=reported_export)
    if days < 1 or days > 31:
        raise ValueError('days must be between 1 and 31')
    ceiling = capacity_kwp * D(24) * D(days) * D('0.25')
    if reported_export <= ceiling:
        return reported_export, False
    # Documented default: average all available accepted months (up to the latest 3).
    history = accepted_history[-3:]
    if history:
        estimate = sum(history, ZERO) / D(len(history))
    else:
        # Explicit fallback assumption where no accepted month exists: 15% CUF.
        estimate = capacity_kwp * D(24) * D(days) * D('0.15')
    return estimate, True

def apply_forfeiture(capacity_kwp: Decimal, sanctioned_load_kw: Decimal,
                     import_kwh: Decimal, export_kwh: Decimal) -> tuple[Decimal, Decimal]:
    validate_nonnegative(capacity_kwp=capacity_kwp, sanctioned_load_kw=sanctioned_load_kw,
                         import_kwh=import_kwh, export_kwh=export_kwh)
    if capacity_kwp > sanctioned_load_kw:
        eligible = min(export_kwh, import_kwh)
        return eligible, export_kwh - eligible
    return export_kwh, ZERO

def drawdown_bank(net_units: Decimal, bank: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    validate_nonnegative(bank=bank)
    if net_units > 0:
        draw = min(net_units, bank)
        return draw, net_units - draw, bank - draw, ZERO
    if net_units < 0:
        added = abs(net_units)
        return ZERO, ZERO, bank, added
    return ZERO, ZERO, bank, ZERO

def energy_charge(category: Category, units: Decimal) -> Decimal:
    validate_nonnegative(units=units)
    if category == Category.COMMERCIAL:
        return money(units * D('9.00'))
    remaining = units
    total = ZERO
    for width, rate in [(D(100), D('4.00')), (D(100), D('5.50')),
                        (D(100), D('7.00'))]:
        slice_units = min(remaining, width)
        total += slice_units * rate
        remaining -= slice_units
        if remaining <= 0:
            break
    if remaining > 0:
        total += remaining * D('8.00')
    return money(total)

def fixed_charge(category: Category, sanctioned_load_kw: Decimal, capacity_kwp: Decimal) -> Decimal:
    validate_nonnegative(sanctioned_load_kw=sanctioned_load_kw, capacity_kwp=capacity_kwp)
    rate = D('50') if category == Category.DOMESTIC else D('150')
    return money(max(sanctioned_load_kw, capacity_kwp) * rate)

def electricity_duty(category: Category, energy: Decimal) -> Decimal:
    rate = D('0.09') if category == Category.DOMESTIC else D('0.06')
    return money(energy * rate)

def calculate_subsidy(category: Category, capacity_kwp: Decimal, commissioning_date: date,
                      scheme_year_start: date = date(2026, 4, 1)) -> tuple[Decimal, str]:
    validate_nonnegative(capacity_kwp=capacity_kwp)
    if category == Category.COMMERCIAL:
        return ZERO, 'NOT_ELIGIBLE'
    if commissioning_date < scheme_year_start:
        return ZERO, 'PREVIOUS_YEAR_SCHEME_APPLIES'
    if capacity_kwp <= D(2):
        amount = capacity_kwp * D(30000)
    elif capacity_kwp <= D(3):
        amount = D(60000) + (capacity_kwp - D(2)) * D(18000)
    else:
        amount = D(78000)
    return money(amount), 'PENDING_INSPECTION'

def inspect_subsidy(commissioning_date: date, inspection_date: date, passed: bool,
                    base_amount: Decimal, is_refiled: bool = False) -> dict:
    if inspection_date < commissioning_date:
        raise ValueError('inspection cannot precede commissioning')
    days = (inspection_date - commissioning_date).days
    if days > 90:
        return {'status': 'LAPSED', 'amount': ZERO, 'disbursement_date': None}
    if not passed:
        return {'status': 'INSPECTION_FAILED', 'amount': ZERO, 'disbursement_date': None}
    payable = base_amount * (D('0.90') if is_refiled else D('1'))
    return {'status': 'PASSED_WAITING_DISBURSEMENT', 'amount': money(payable),
            'disbursement_date': inspection_date + timedelta(days=30)}

def late_interest(bill_date: date, payment_date: date, energy: Decimal, fixed: Decimal) -> Decimal:
    validate_nonnegative(energy=energy, fixed=fixed)
    overdue_days = max(0, (payment_date - (bill_date + timedelta(days=15))).days)
    base = energy + fixed
    return money(base * D('0.015') / D(30) * D(overdue_days))

def apply_credit(gross_bill: Decimal, credit_balance: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Default: credit offsets the whole gross bill (energy+fixed+duty), never interest."""
    validate_nonnegative(gross_bill=gross_bill, credit_balance=credit_balance)
    applied = min(gross_bill, credit_balance)
    return money(gross_bill - applied), money(credit_balance - applied), money(applied)

def march_true_up(consumer_id: str, year: int, month: int, closing_bank: Decimal) -> tuple[dict | None, Decimal]:
    validate_nonnegative(closing_bank=closing_bank)
    if month != 3 or closing_bank == 0:
        return None, closing_bank
    issue_date = date(year, 3, monthrange(year, 3)[1])
    amount = money(closing_bank * D('3.00'))
    note = {'credit_note_id': str(uuid4()), 'consumer_id': consumer_id,
            'issue_date': issue_date, 'settled_units': closing_bank, 'amount': amount}
    return note, ZERO


def reset_bank_on_april_first(bank: Decimal = ZERO) -> Decimal:
    """Annual bank reset to zero on 1 April following March true-up (BR-06)."""
    return ZERO



# -----------------------------------------------------------------------------
# Architecture v3 Specification Engine Classes (Stateless Service Interfaces)
# -----------------------------------------------------------------------------

class MeterValidationEngine:
    @staticmethod
    def compute_max_plausible_export(capacity_kwp: Decimal, days: int) -> Decimal:
        """25% CUF maximum plausible export ceiling."""
        validate_nonnegative(capacity_kwp=capacity_kwp)
        return capacity_kwp * D(24) * D(days) * D('0.25')

    @staticmethod
    def validate_export(capacity_kwp: Decimal, days: int, reported_export: Decimal,
                        accepted_history: list[Decimal]) -> tuple[Decimal, bool]:
        return validate_export(capacity_kwp, days, reported_export, accepted_history)


class NetMeteringEngine:
    @staticmethod
    def compute_net_units(import_kwh: Decimal, export_kwh: Decimal) -> Decimal:
        """Calculate net units: import - export."""
        validate_nonnegative(import_kwh=import_kwh, export_kwh=export_kwh)
        return import_kwh - export_kwh

    @staticmethod
    def apply_forfeiture(capacity_kwp: Decimal, sanctioned_load_kw: Decimal,
                         import_kwh: Decimal, export_kwh: Decimal) -> tuple[Decimal, Decimal]:
        return apply_forfeiture(capacity_kwp, sanctioned_load_kw, import_kwh, export_kwh)

    @staticmethod
    def drawdown_bank(net_units: Decimal, bank: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
        return drawdown_bank(net_units, bank)


class TariffEngine:
    @staticmethod
    def calculate_energy_charges(category: Category, net_billed_units: Decimal) -> Decimal:
        return energy_charge(category, net_billed_units)

    @staticmethod
    def calculate_fixed_charges(category: Category, sanctioned_load_kw: Decimal,
                                solar_capacity_kwp: Decimal) -> Decimal:
        return fixed_charge(category, sanctioned_load_kw, solar_capacity_kwp)

    @staticmethod
    def calculate_electricity_duty(category: Category, energy_charges: Decimal) -> Decimal:
        return electricity_duty(category, energy_charges)


class AnnualSettlementEngine:
    @staticmethod
    def settle_banked_units(consumer_id: str, year: int, month: int, closing_bank: Decimal) -> tuple[dict | None, Decimal]:
        return march_true_up(consumer_id, year, month, closing_bank)

    @staticmethod
    def reset_bank_on_april_first() -> Decimal:
        return reset_bank_on_april_first()


class SubsidyEngine:
    @staticmethod
    def evaluate_subsidy(category: Category, capacity_kwp: Decimal, commissioning_date: date,
                         scheme_year_start: date = date(2026, 4, 1)) -> tuple[Decimal, str]:
        return calculate_subsidy(category, capacity_kwp, commissioning_date, scheme_year_start)

    @staticmethod
    def verify_inspection_window(commissioning_date: date, inspection_date: date) -> bool:
        if inspection_date < commissioning_date:
            raise ValueError('inspection cannot precede commissioning')
        return (inspection_date - commissioning_date).days <= 90

    @staticmethod
    def apply_refile_penalty(base_subsidy: Decimal) -> Decimal:
        return money(base_subsidy * D('0.90'))

    @staticmethod
    def compute_disbursement_date(inspection_date: date) -> date:
        return inspection_date + timedelta(days=30)


class LatePaymentEngine:
    @staticmethod
    def calculate_interest(bill_date: date, payment_date: date,
                           energy_charges: Decimal, fixed_charges: Decimal) -> Decimal:
        return late_interest(bill_date, payment_date, energy_charges, fixed_charges)


class BillingOrchestrator:
    """Decoupled workflow coordinator matching Architecture v3 Section 4."""

    def __init__(self):
        self.meter_engine = MeterValidationEngine()
        self.net_engine = NetMeteringEngine()
        self.tariff_engine = TariffEngine()
        self.settlement_engine = AnnualSettlementEngine()
        self.late_engine = LatePaymentEngine()

    def apply_credit_note_balance(self, gross_bill: Decimal, credit_balance: Decimal) -> tuple[Decimal, Decimal, Decimal]:
        return apply_credit(gross_bill, credit_balance)

    def build_ledger_entry(self, bill: Bill, credit_balance: Decimal) -> ConsumerLedgerEntry:
        return ConsumerLedgerEntry(
            consumer_id=bill.consumer_id,
            year=bill.year,
            month=bill.month,
            imported_units=bill.import_kwh,
            exported_units=bill.effective_export_kwh,
            banked_units_opening=bill.bank_opening_kwh,
            banked_units_closing=bill.bank_closing_kwh,
            billed_units=bill.net_billed_units,
            billed_amount=bill.net_payable,
            credit_note_balance=credit_balance,
        )

