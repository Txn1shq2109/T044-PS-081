import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .models import Category, Consumer, MeterReading, SolarInstallation


class CSVValidationError(ValueError):
    """Raised when one or more validation errors are found in input CSV files."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        formatted = "\n".join(f"  - {err}" for err in errors)
        super().__init__(f"Input validation failed with {len(errors)} error(s):\n{formatted}")


def _parse_decimal(raw: str, field_name: str, filename: str, row_num: int, allow_zero: bool = True) -> Decimal:
    """Parse a Decimal string with strict finiteness and positivity/non-negativity checks."""
    trimmed = raw.strip() if raw is not None else ""
    if not trimmed:
        raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' cannot be empty")
    try:
        val = Decimal(trimmed)
    except (InvalidOperation, TypeError):
        raise ValueError(f"[{filename}: Row {row_num}] Invalid numeric value '{trimmed}' for '{field_name}'")

    if not val.is_finite():
        raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' must be a finite number")

    if allow_zero:
        if val < 0:
            raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' cannot be negative, got '{trimmed}'")
    else:
        if val <= 0:
            raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' must be strictly positive (> 0), got '{trimmed}'")

    return val


def _parse_iso_date(raw: str, field_name: str, filename: str, row_num: int) -> date:
    """Parse an ISO format date (YYYY-MM-DD)."""
    trimmed = raw.strip() if raw is not None else ""
    if not trimmed:
        raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' cannot be empty")
    try:
        return date.fromisoformat(trimmed)
    except (ValueError, TypeError):
        raise ValueError(f"[{filename}: Row {row_num}] Invalid date '{trimmed}' for '{field_name}': expected YYYY-MM-DD")


def _parse_int(raw: str, field_name: str, filename: str, row_num: int, min_val: int | None = None, max_val: int | None = None) -> int:
    """Parse an integer with optional range bounds."""
    trimmed = raw.strip() if raw is not None else ""
    if not trimmed:
        raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' cannot be empty")
    try:
        val = int(trimmed)
    except ValueError:
        raise ValueError(f"[{filename}: Row {row_num}] Invalid integer '{trimmed}' for '{field_name}'")

    if min_val is not None and val < min_val:
        raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' must be at least {min_val}, got {val}")
    if max_val is not None and val > max_val:
        raise ValueError(f"[{filename}: Row {row_num}] '{field_name}' must be at most {max_val}, got {val}")

    return val


def _parse_bool(raw: str, field_name: str, filename: str, row_num: int, default: bool = False) -> bool:
    """Parse a flexible boolean string."""
    trimmed = raw.strip().lower() if raw is not None else ""
    if not trimmed:
        return default
    if trimmed in ("true", "1", "yes", "pass", "passed", "y"):
        return True
    if trimmed in ("false", "0", "no", "fail", "failed", "n"):
        return False
    raise ValueError(f"[{filename}: Row {row_num}] Invalid boolean value '{raw}' for '{field_name}'")


def validate_and_load_consumers(filepath: Path | str) -> dict[str, Consumer]:
    """Validate and load consumers.csv."""
    path = Path(filepath)
    filename = path.name
    if not path.is_file():
        raise CSVValidationError([f"File not found: {path}"])

    errors: list[str] = []
    consumers: dict[str, Consumer] = {}
    required_cols = {"consumer_id", "name", "category", "sanctioned_load_kw"}

    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise CSVValidationError([f"[{filename}: Row 1] CSV file is empty or missing header row"])

        missing = required_cols - set(reader.fieldnames)
        if missing:
            raise CSVValidationError([f"[{filename}: Row 1] Missing required column(s): {', '.join(sorted(missing))}"])

        for row_num, row in enumerate(reader, start=2):
            cid = row.get("consumer_id", "").strip()
            name = row.get("name", "").strip()
            raw_cat = row.get("category", "").strip()
            raw_load = row.get("sanctioned_load_kw", "").strip()

            if not cid:
                errors.append(f"[{filename}: Row {row_num}] 'consumer_id' cannot be empty")
                continue

            if cid in consumers:
                errors.append(f"[{filename}: Row {row_num}] Duplicate consumer_id '{cid}'")
                continue

            if not name:
                errors.append(f"[{filename}: Row {row_num}] 'name' cannot be empty for consumer '{cid}'")

            category = None
            try:
                category = Category(raw_cat.upper())
            except ValueError:
                errors.append(
                    f"[{filename}: Row {row_num}] Invalid category '{raw_cat}' for consumer '{cid}': must be 'DOMESTIC' or 'COMMERCIAL'"
                )

            load = None
            try:
                load = _parse_decimal(raw_load, "sanctioned_load_kw", filename, row_num, allow_zero=False)
            except ValueError as e:
                errors.append(str(e))

            if category and load is not None and name:
                consumers[cid] = Consumer(consumer_id=cid, name=name, category=category, sanctioned_load_kw=load)

    if errors:
        raise CSVValidationError(errors)

    if not consumers:
        raise CSVValidationError([f"[{filename}] File contains no consumer records"])

    return consumers


def validate_and_load_installations(filepath: Path | str, consumers: dict[str, Consumer]) -> dict[str, SolarInstallation]:
    """Validate and load installations.csv."""
    path = Path(filepath)
    filename = path.name
    if not path.is_file():
        raise CSVValidationError([f"File not found: {path}"])

    errors: list[str] = []
    installations: dict[str, SolarInstallation] = {}
    seen_plants: set[str] = set()
    required_cols = {"plant_id", "consumer_id", "capacity_kwp", "commissioning_date"}

    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise CSVValidationError([f"[{filename}: Row 1] CSV file is empty or missing header row"])

        missing = required_cols - set(reader.fieldnames)
        if missing:
            raise CSVValidationError([f"[{filename}: Row 1] Missing required column(s): {', '.join(sorted(missing))}"])

        for row_num, row in enumerate(reader, start=2):
            plant_id = row.get("plant_id", "").strip()
            cid = row.get("consumer_id", "").strip()
            raw_cap = row.get("capacity_kwp", "").strip()
            raw_date = row.get("commissioning_date", "").strip()

            if not plant_id:
                errors.append(f"[{filename}: Row {row_num}] 'plant_id' cannot be empty")
                continue

            if plant_id in seen_plants:
                errors.append(f"[{filename}: Row {row_num}] Duplicate plant_id '{plant_id}'")
                continue
            seen_plants.add(plant_id)

            if not cid:
                errors.append(f"[{filename}: Row {row_num}] 'consumer_id' cannot be empty for plant '{plant_id}'")
                continue

            if cid not in consumers:
                errors.append(f"[{filename}: Row {row_num}] consumer_id '{cid}' does not exist in consumers.csv")

            if cid in installations:
                errors.append(f"[{filename}: Row {row_num}] Duplicate solar installation for consumer '{cid}' (already has plant '{installations[cid].plant_id}')")
                continue

            cap = None
            try:
                cap = _parse_decimal(raw_cap, "capacity_kwp", filename, row_num, allow_zero=False)
            except ValueError as e:
                errors.append(str(e))

            comm_date = None
            try:
                comm_date = _parse_iso_date(raw_date, "commissioning_date", filename, row_num)
            except ValueError as e:
                errors.append(str(e))

            if cap is not None and comm_date is not None and cid in consumers:
                installations[cid] = SolarInstallation(
                    plant_id=plant_id,
                    consumer_id=cid,
                    capacity_kwp=cap,
                    commissioning_date=comm_date,
                )

    if errors:
        raise CSVValidationError(errors)

    if not installations:
        raise CSVValidationError([f"[{filename}] File contains no installation records"])

    return installations


def validate_and_load_readings(
    filepath: Path | str,
    consumers: dict[str, Consumer],
    installations: dict[str, SolarInstallation],
) -> list[MeterReading]:
    """Validate and load readings.csv."""
    path = Path(filepath)
    filename = path.name
    if not path.is_file():
        raise CSVValidationError([f"File not found: {path}"])

    errors: list[str] = []
    readings: list[MeterReading] = []
    seen_periods: set[tuple[str, int, int]] = set()
    required_cols = {"consumer_id", "year", "month", "import_kwh", "export_kwh"}

    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise CSVValidationError([f"[{filename}: Row 1] CSV file is empty or missing header row"])

        missing = required_cols - set(reader.fieldnames)
        if missing:
            raise CSVValidationError([f"[{filename}: Row 1] Missing required column(s): {', '.join(sorted(missing))}"])

        for row_num, row in enumerate(reader, start=2):
            cid = row.get("consumer_id", "").strip()
            raw_year = row.get("year", "").strip()
            raw_month = row.get("month", "").strip()
            raw_import = row.get("import_kwh", "").strip()
            raw_export = row.get("export_kwh", "").strip()

            if not cid:
                errors.append(f"[{filename}: Row {row_num}] 'consumer_id' cannot be empty")
                continue

            if cid not in consumers:
                errors.append(f"[{filename}: Row {row_num}] consumer_id '{cid}' does not exist in consumers.csv")

            if cid not in installations:
                errors.append(f"[{filename}: Row {row_num}] consumer_id '{cid}' has no installation in installations.csv")

            year = None
            try:
                year = _parse_int(raw_year, "year", filename, row_num, min_val=2000, max_val=2100)
            except ValueError as e:
                errors.append(str(e))

            month = None
            try:
                month = _parse_int(raw_month, "month", filename, row_num, min_val=1, max_val=12)
            except ValueError as e:
                errors.append(str(e))

            if cid and year is not None and month is not None:
                period_key = (cid, year, month)
                if period_key in seen_periods:
                    errors.append(f"[{filename}: Row {row_num}] Duplicate reading for consumer '{cid}' in period {year}-{month:02d}")
                else:
                    seen_periods.add(period_key)

            import_kwh = None
            try:
                import_kwh = _parse_decimal(raw_import, "import_kwh", filename, row_num, allow_zero=True)
            except ValueError as e:
                errors.append(str(e))

            export_kwh = None
            try:
                export_kwh = _parse_decimal(raw_export, "export_kwh", filename, row_num, allow_zero=True)
            except ValueError as e:
                errors.append(str(e))

            if (
                cid in consumers
                and cid in installations
                and year is not None
                and month is not None
                and import_kwh is not None
                and export_kwh is not None
            ):
                readings.append(MeterReading(
                    consumer_id=cid,
                    year=year,
                    month=month,
                    import_kwh=import_kwh,
                    export_kwh=export_kwh,
                ))

    if errors:
        raise CSVValidationError(errors)

    if not readings:
        raise CSVValidationError([f"[{filename}] File contains no meter reading records"])

    readings.sort(key=lambda r: (r.consumer_id, r.year, r.month))
    return readings


def validate_and_load_inspections(
    filepath: Path | str,
    consumers: dict[str, Consumer],
    installations: dict[str, SolarInstallation],
) -> list[dict[str, Any]]:
    """Validate and load optional inspections.csv."""
    path = Path(filepath)
    filename = path.name
    if not path.is_file():
        return []

    errors: list[str] = []
    inspections: list[dict[str, Any]] = []

    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise CSVValidationError([f"[{filename}: Row 1] CSV file is empty or missing header row"])

        has_id = "consumer_id" in reader.fieldnames or "application_id" in reader.fieldnames
        if not has_id:
            raise CSVValidationError([f"[{filename}: Row 1] Missing required identifier column: must contain 'consumer_id' or 'application_id'"])

        if "inspection_date" not in reader.fieldnames:
            raise CSVValidationError([f"[{filename}: Row 1] Missing required column: 'inspection_date'"])

        for row_num, row in enumerate(reader, start=2):
            identifier = (row.get("application_id") or row.get("consumer_id") or "").strip()
            raw_date = row.get("inspection_date", "").strip()
            raw_passed = row.get("passed", "true")
            raw_refiled = row.get("is_refiled", "false")
            remarks = row.get("remarks", "").strip()

            if not identifier:
                errors.append(f"[{filename}: Row {row_num}] Identifier (consumer_id/application_id) cannot be empty")
                continue

            # If identifier is consumer_id, verify existence
            if identifier in consumers:
                cid = identifier
            else:
                # May be application_id like SUB-C001-P001
                matching_cids = [c for c in consumers if c in identifier]
                cid = matching_cids[0] if len(matching_cids) == 1 else None

            if cid and cid not in installations:
                errors.append(f"[{filename}: Row {row_num}] Consumer '{cid}' has no installation to inspect")

            insp_date = None
            try:
                insp_date = _parse_iso_date(raw_date, "inspection_date", filename, row_num)
            except ValueError as e:
                errors.append(str(e))

            if insp_date and cid and cid in installations:
                comm_date = installations[cid].commissioning_date
                if insp_date < comm_date:
                    errors.append(
                        f"[{filename}: Row {row_num}] inspection_date ({insp_date}) cannot precede solar commissioning_date ({comm_date}) for consumer '{cid}'"
                    )

            passed = False
            try:
                passed = _parse_bool(raw_passed, "passed", filename, row_num, default=True)
            except ValueError as e:
                errors.append(str(e))

            is_refiled = False
            try:
                is_refiled = _parse_bool(raw_refiled, "is_refiled", filename, row_num, default=False)
            except ValueError as e:
                errors.append(str(e))

            if insp_date and not any(f"[{filename}: Row {row_num}]" in err for err in errors):
                inspections.append({
                    "identifier": identifier,
                    "inspection_date": insp_date,
                    "passed": passed,
                    "is_refiled": is_refiled,
                    "remarks": remarks,
                })

    if errors:
        raise CSVValidationError(errors)

    return inspections


def validate_all_inputs(data_dir: Path | str) -> tuple[
    dict[str, Consumer],
    dict[str, SolarInstallation],
    list[MeterReading],
    list[dict[str, Any]],
]:
    """Validate all required and optional input CSVs before any processing begins.
    
    Raises CSVValidationError with all discovered issues across files.
    """
    path = Path(data_dir)
    if not path.is_dir():
        raise CSVValidationError([f"Data directory does not exist: {path}"])

    all_errors: list[str] = []

    # 1. Validate consumers.csv
    consumers: dict[str, Consumer] = {}
    consumers_file = path / "consumers.csv"
    try:
        consumers = validate_and_load_consumers(consumers_file)
    except CSVValidationError as e:
        all_errors.extend(e.errors)

    # 2. Validate installations.csv (needs consumers)
    installations: dict[str, SolarInstallation] = {}
    installations_file = path / "installations.csv"
    try:
        installations = validate_and_load_installations(installations_file, consumers)
    except CSVValidationError as e:
        all_errors.extend(e.errors)

    # 3. Validate readings.csv (needs consumers & installations)
    readings: list[MeterReading] = []
    readings_file = path / "readings.csv"
    try:
        readings = validate_and_load_readings(readings_file, consumers, installations)
    except CSVValidationError as e:
        all_errors.extend(e.errors)

    # 4. Validate optional inspections.csv
    inspections: list[dict[str, Any]] = []
    inspections_file = path / "inspections.csv"
    if inspections_file.is_file():
        try:
            inspections = validate_and_load_inspections(inspections_file, consumers, installations)
        except CSVValidationError as e:
            all_errors.extend(e.errors)

    if all_errors:
        raise CSVValidationError(all_errors)

    return consumers, installations, readings, inspections
