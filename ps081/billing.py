from decimal import Decimal
from calendar import monthrange
from pathlib import Path
from .models import Bill, Category, MeterReading, SolarInstallation, ZERO, ReadingStatus
from .engines import (validate_export, apply_forfeiture, drawdown_bank, energy_charge,
                      fixed_charge, electricity_duty, money, apply_credit, late_interest,
                      march_true_up)
from .storage import save_state, load_state, serialize_state, deserialize_state


class BillingEngine:
    def __init__(self, state_file: Path | str | None = None):
        self.accepted_export_history: dict[str, list[Decimal]] = {}
        self.energy_banks: dict[str, Decimal] = {}
        self.credit_balances: dict[str, Decimal] = {}
        self.state_file: Path | None = Path(state_file) if state_file else None
        if self.state_file and self.state_file.exists():
            self.load_state(self.state_file)

    def load_state(self, filepath: Path | str) -> None:
        """Load persistent billing state from a JSON file."""
        banks, credits, history = load_state(filepath)
        self.energy_banks = banks
        self.credit_balances = credits
        self.accepted_export_history = history
        self.state_file = Path(filepath)

    def save_state(self, filepath: Path | str | None = None) -> None:
        """Save current billing state to a JSON file."""
        target = Path(filepath) if filepath is not None else self.state_file
        if target is None:
            raise ValueError("No state file specified for saving.")
        save_state(target, self.energy_banks, self.credit_balances, self.accepted_export_history)
        self.state_file = target

    def get_state(self) -> dict:
        """Return the current in-memory billing state as a dictionary."""
        return serialize_state(self.energy_banks, self.credit_balances, self.accepted_export_history)

    def set_state(self, data: dict) -> None:
        """Set in-memory billing state from a dictionary."""
        banks, credits, history = deserialize_state(data)
        self.energy_banks = banks
        self.credit_balances = credits
        self.accepted_export_history = history

    def reset_state(self) -> None:
        """Clear all in-memory bank balances, credits, and export history."""
        self.energy_banks.clear()
        self.credit_balances.clear()
        self.accepted_export_history.clear()

    def create_monthly_bill(self, category: Category, sanctioned_load_kw: Decimal,
                            installation: SolarInstallation, reading: MeterReading,
                            credit_note_balance: Decimal = ZERO) -> Bill:
        consumer_id = reading.consumer_id
        if installation.consumer_id != consumer_id:
            raise ValueError('installation and reading consumer IDs must match')
        history = self.accepted_export_history.setdefault(consumer_id, [])
        days = monthrange(reading.year, reading.month)[1]
        effective_export, estimated = validate_export(installation.capacity_kwp, days,
                                                        reading.export_kwh, history)
        status = ReadingStatus.REJECTED_ESTIMATED if estimated else ReadingStatus.ACCEPTED
        if not estimated:
            history.append(reading.export_kwh)
            del history[:-3]
        eligible_export, forfeited = apply_forfeiture(installation.capacity_kwp,
            sanctioned_load_kw, reading.import_kwh, effective_export)
        net = reading.import_kwh - eligible_export
        opening_bank = self.energy_banks.get(consumer_id, ZERO)
        draw, billed_units, bank_after_draw, added = drawdown_bank(net, opening_bank)
        closing_bank = bank_after_draw + added
        energy = energy_charge(category, billed_units)
        fixed = fixed_charge(category, sanctioned_load_kw, installation.capacity_kwp)
        duty = electricity_duty(category, energy)
        gross = money(energy + fixed + duty)
        available_credit = self.credit_balances.get(consumer_id, credit_note_balance)
        payable, remaining_credit, credit_applied = apply_credit(gross, available_credit)
        self.credit_balances[consumer_id] = remaining_credit
        note, closing_bank = march_true_up(consumer_id, reading.year, reading.month, closing_bank)
        if note:
            self.credit_balances[consumer_id] = money(self.credit_balances[consumer_id] + note['amount'])
        self.energy_banks[consumer_id] = closing_bank
        return Bill(consumer_id, reading.year, reading.month, reading.import_kwh,
            reading.export_kwh, effective_export, net, opening_bank, draw, added,
            closing_bank, forfeited, billed_units, energy, fixed, duty, gross,
            credit_applied, ZERO, payable, status, estimated)

    def reset_annual_bank(self, consumer_id: str | None = None) -> None:
        """Reset banked units to zero on 1 April following March true-up (BR-06)."""
        if consumer_id:
            self.energy_banks[consumer_id] = ZERO
        else:
            for cid in list(self.energy_banks.keys()):
                self.energy_banks[cid] = ZERO

    def get_bank_balance(self, consumer_id: str) -> Decimal:
        """Return the current energy bank balance (kWh) for a consumer."""
        return self.energy_banks.get(consumer_id, ZERO)

    def get_credit_balance(self, consumer_id: str) -> Decimal:
        """Return the current settlement credit note balance (₹) for a consumer."""
        return self.credit_balances.get(consumer_id, ZERO)

    def assess_late_payment(self, bill: Bill, bill_date, payment_date) -> Bill:
        interest = late_interest(bill_date, payment_date, bill.energy_charges, bill.fixed_charges)
        return Bill(**{**bill.__dict__, 'late_interest': interest,
                       'net_payable': money(bill.net_payable + interest)})
