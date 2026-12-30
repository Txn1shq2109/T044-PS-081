import argparse
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
import sys

from ps081.models import Category, Consumer, MeterReading, SolarInstallation
from ps081.billing import BillingEngine
from ps081.subsidy import SubsidyManager
from ps081.validators import CSVValidationError, validate_all_inputs


def run(
    data_dir: Path,
    state_file: Path | None = None,
    persist_state: bool = True,
    subsidy_file: Path | None = None,
    subsidy_report: Path | None = None,
) -> None:
    # 1. Comprehensive input validation before any processing or file writes
    consumers, installations, readings, inspections = validate_all_inputs(data_dir)

    # ---------------- Billing Workflow ----------------
    state_path = None
    if persist_state:
        state_path = state_file if state_file is not None else data_dir / 'billing_state.json'
        engine = BillingEngine(state_file=state_path)
        if state_path.exists():
            print(f'Loaded billing state from: {state_path}')
        else:
            print(f'Starting fresh state. Will save to: {state_path}')
    else:
        engine = BillingEngine()

    output = []
    for reading in readings:
        cid = reading.consumer_id
        consumer = consumers[cid]
        installation = installations[cid]
        bill = engine.create_monthly_bill(consumer.category, consumer.sanctioned_load_kw, installation, reading)
        if bill.forfeited_kwh > Decimal('0.00'):
            print(f'FORFEITED: {bill.forfeited_kwh} kWh (Consumer: {cid}, Period: {bill.year}-{bill.month:02d})')
        output.append({'consumer_id': cid, 'year': bill.year, 'month': bill.month,
            'net_units': bill.net_units, 'bank_opening_kwh': bill.bank_opening_kwh,
            'bank_drawdown_kwh': bill.bank_drawdown_kwh, 'bank_added_kwh': bill.bank_added_kwh,
            'bank_closing_kwh': bill.bank_closing_kwh, 'forfeited_kwh': bill.forfeited_kwh,
            'net_billed_units': bill.net_billed_units, 'energy_charges': bill.energy_charges,
            'fixed_charges': bill.fixed_charges, 'electricity_duty': bill.electricity_duty,
            'gross_amount': bill.gross_amount, 'credit_applied': bill.credit_applied,
            'net_payable': bill.net_payable, 'reading_status': bill.reading_status.value,
            'estimated_export': bill.estimated_export})

    output_csv = data_dir / 'bills_output.csv'
    with output_csv.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(output[0].keys()) if output else ['consumer_id'])
        writer.writeheader()
        writer.writerows(output)
    print(f'Processed {len(output)} readings. Output: {output_csv}')

    if persist_state and state_path is not None:
        engine.save_state(state_path)
        print(f'Saved updated billing state to: {state_path}')

    # ---------------- Subsidy Workflow ----------------
    subsidy_ledger_path = None
    if persist_state:
        subsidy_ledger_path = subsidy_file if subsidy_file is not None else data_dir / 'subsidy_ledger.json'
        subsidy_manager = SubsidyManager(ledger_file=subsidy_ledger_path)
        if subsidy_ledger_path.exists():
            print(f'Loaded persistent subsidy ledger from: {subsidy_ledger_path}')
        else:
            print(f'Starting fresh subsidy ledger. Will save to: {subsidy_ledger_path}')
    else:
        subsidy_manager = SubsidyManager()

    for cid, installation in installations.items():
        if not subsidy_manager.has_application(cid, installation.plant_id):
            consumer = consumers[cid]
            subsidy_manager.register_application(
                consumer_id=cid,
                plant_id=installation.plant_id,
                category=consumer.category,
                capacity_kwp=installation.capacity_kwp,
                commissioning_date=installation.commissioning_date,
                application_date=installation.commissioning_date,
            )

    if inspections:
        for insp in inspections:
            subsidy_manager.record_inspection(
                identifier=insp["identifier"],
                inspection_date=insp["inspection_date"],
                passed=insp["passed"],
                is_refiled=insp["is_refiled"],
                remarks=insp["remarks"],
            )
        print(f'Applied {len(inspections)} validated inspection outcomes from inspections.csv')

    if persist_state and subsidy_ledger_path is not None:
        subsidy_manager.save_ledger(subsidy_ledger_path)
        print(f'Saved updated subsidy ledger to: {subsidy_ledger_path}')

    report_csv = subsidy_report if subsidy_report is not None else data_dir / 'subsidy_report.csv'
    subsidy_manager.export_report_csv(report_csv)
    print(f'Generated subsidy report ({len(subsidy_manager.get_all_applications())} applications). Output: {report_csv}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='PS-081 Rooftop Solar Billing and Subsidy Engine')
    parser.add_argument('--data-dir', default='data', help='Folder containing consumers.csv, installations.csv and readings.csv')
    parser.add_argument('--state-file', default=None, help='Custom path to persistent billing state JSON file (defaults to <data-dir>/billing_state.json)')
    parser.add_argument('--subsidy-file', default=None, help='Custom path to persistent subsidy ledger JSON file (defaults to <data-dir>/subsidy_ledger.json)')
    parser.add_argument('--subsidy-report', default=None, help='Custom path to output subsidy report CSV (defaults to <data-dir>/subsidy_report.csv)')
    parser.add_argument('--no-state', action='store_true', help='Disable persistent state (run purely in-memory)')
    args = parser.parse_args()
    try:
        run(
            Path(args.data_dir),
            state_file=Path(args.state_file) if args.state_file else None,
            persist_state=not args.no_state,
            subsidy_file=Path(args.subsidy_file) if args.subsidy_file else None,
            subsidy_report=Path(args.subsidy_report) if args.subsidy_report else None,
        )
    except CSVValidationError as e:
        print(f"Validation Error:\n{e}", file=sys.stderr)
        sys.exit(1)
