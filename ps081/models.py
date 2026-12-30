from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

ZERO = Decimal('0.00')

class Category(str, Enum):
    DOMESTIC = 'DOMESTIC'
    COMMERCIAL = 'COMMERCIAL'

class ReadingStatus(str, Enum):
    ACCEPTED = 'ACCEPTED'
    REJECTED_ESTIMATED = 'REJECTED_ESTIMATED'

class SubsidyStatus(str, Enum):
    NOT_ELIGIBLE = 'NOT_ELIGIBLE'
    PREVIOUS_YEAR_SCHEME_APPLIES = 'PREVIOUS_YEAR_SCHEME_APPLIES'
    PENDING_INSPECTION = 'PENDING_INSPECTION'
    INSPECTION_FAILED = 'INSPECTION_FAILED'
    LAPSED = 'LAPSED'
    REFILED = 'REFILED'
    INSPECTION_PASSED = 'INSPECTION_PASSED'
    PASSED_WAITING_DISBURSEMENT = 'PASSED_WAITING_DISBURSEMENT'
    DISBURSED = 'DISBURSED'

@dataclass(frozen=True)
class Consumer:
    consumer_id: str
    name: str
    category: Category
    sanctioned_load_kw: Decimal

@dataclass(frozen=True)
class SolarInstallation:
    plant_id: str
    consumer_id: str
    capacity_kwp: Decimal
    commissioning_date: date

@dataclass(frozen=True)
class MeterReading:
    consumer_id: str
    year: int
    month: int
    import_kwh: Decimal
    export_kwh: Decimal

@dataclass(frozen=True)
class Bill:
    consumer_id: str
    year: int
    month: int
    import_kwh: Decimal
    reported_export_kwh: Decimal
    effective_export_kwh: Decimal
    net_units: Decimal
    bank_opening_kwh: Decimal
    bank_drawdown_kwh: Decimal
    bank_added_kwh: Decimal
    bank_closing_kwh: Decimal
    forfeited_kwh: Decimal
    net_billed_units: Decimal
    energy_charges: Decimal
    fixed_charges: Decimal
    electricity_duty: Decimal
    gross_amount: Decimal
    credit_applied: Decimal
    late_interest: Decimal = ZERO
    net_payable: Decimal = ZERO
    reading_status: ReadingStatus = ReadingStatus.ACCEPTED
    estimated_export: bool = False

@dataclass(frozen=True)
class CreditNote:
    credit_note_id: str
    consumer_id: str
    issue_date: date
    settled_units: Decimal
    amount: Decimal
    remaining_amount: Decimal

@dataclass
class SubsidyApplication:
    application_id: str
    consumer_id: str
    plant_id: str
    category: Category
    capacity_kwp: Decimal
    commissioning_date: date
    application_date: date
    inspection_deadline: date | None
    status: SubsidyStatus
    base_subsidy_amount: Decimal = ZERO
    approved_subsidy_amount: Decimal = ZERO
    inspection_date: date | None = None
    disbursement_date: date | None = None
    is_refiled: bool = False
    remarks: str = ""

@dataclass(frozen=True)
class ConsumerLedgerEntry:
    consumer_id: str
    year: int
    month: int
    imported_units: Decimal
    exported_units: Decimal
    banked_units_opening: Decimal
    banked_units_closing: Decimal
    billed_units: Decimal
    billed_amount: Decimal
    credit_note_balance: Decimal


