import csv
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
from uuid import uuid4

from .models import Category, SubsidyApplication, SubsidyStatus, ZERO
from .engines import calculate_subsidy, inspect_subsidy


def serialize_subsidy_application(app: SubsidyApplication) -> dict:
    """Serialize SubsidyApplication to a JSON-compatible dictionary."""
    return {
        "application_id": app.application_id,
        "consumer_id": app.consumer_id,
        "plant_id": app.plant_id,
        "category": app.category.value,
        "capacity_kwp": str(app.capacity_kwp),
        "commissioning_date": app.commissioning_date.isoformat(),
        "application_date": app.application_date.isoformat(),
        "inspection_deadline": app.inspection_deadline.isoformat() if app.inspection_deadline else None,
        "status": app.status.value,
        "base_subsidy_amount": str(app.base_subsidy_amount),
        "approved_subsidy_amount": str(app.approved_subsidy_amount),
        "inspection_date": app.inspection_date.isoformat() if app.inspection_date else None,
        "disbursement_date": app.disbursement_date.isoformat() if app.disbursement_date else None,
        "is_refiled": app.is_refiled,
        "remarks": app.remarks,
    }


def deserialize_subsidy_application(data: dict) -> SubsidyApplication:
    """Deserialize dictionary into typed SubsidyApplication object."""
    try:
        inspection_deadline_str = data.get("inspection_deadline")
        inspection_date_str = data.get("inspection_date")
        disbursement_date_str = data.get("disbursement_date")

        return SubsidyApplication(
            application_id=data["application_id"],
            consumer_id=data["consumer_id"],
            plant_id=data["plant_id"],
            category=Category(data["category"]),
            capacity_kwp=Decimal(str(data["capacity_kwp"])),
            commissioning_date=date.fromisoformat(data["commissioning_date"]),
            application_date=date.fromisoformat(data["application_date"]),
            inspection_deadline=date.fromisoformat(inspection_deadline_str) if inspection_deadline_str else None,
            status=SubsidyStatus(data["status"]),
            base_subsidy_amount=Decimal(str(data.get("base_subsidy_amount", "0.00"))),
            approved_subsidy_amount=Decimal(str(data.get("approved_subsidy_amount", "0.00"))),
            inspection_date=date.fromisoformat(inspection_date_str) if inspection_date_str else None,
            disbursement_date=date.fromisoformat(disbursement_date_str) if disbursement_date_str else None,
            is_refiled=bool(data.get("is_refiled", False)),
            remarks=str(data.get("remarks", "")),
        )
    except (KeyError, ValueError, InvalidOperation) as e:
        raise ValueError(f"Invalid subsidy application record: {e}") from e


def save_subsidy_ledger(filepath: Path | str, applications: list[SubsidyApplication]) -> None:
    """Save subsidy applications atomically to a JSON file."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f"{path.name}.tmp.{uuid4().hex[:8]}")

    payload = {
        "version": 1,
        "applications": [serialize_subsidy_application(app) for app in applications],
    }

    try:
        with temp_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def load_subsidy_ledger(filepath: Path | str) -> list[SubsidyApplication]:
    """Load subsidy applications from a JSON file."""
    path = Path(filepath)
    if not path.is_file():
        raise FileNotFoundError(f"Subsidy ledger file not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"Corrupted or invalid JSON subsidy ledger ({path}): {e}") from e

    if not isinstance(data, dict) or "applications" not in data:
        raise ValueError(f"Invalid subsidy ledger format in {path}: expected 'applications' key")

    return [deserialize_subsidy_application(item) for item in data["applications"]]


class SubsidyManager:
    """Coordinates rooftop solar subsidy lifecycle, inspection tracking, and disbursement."""

    def __init__(
        self,
        ledger_file: Path | str | None = None,
        scheme_year_start: date = date(2026, 4, 1),
        inspection_window_days: int = 90,
        disbursement_delay_days: int = 30,
    ):
        self.scheme_year_start = scheme_year_start
        self.inspection_window_days = inspection_window_days
        self.disbursement_delay_days = disbursement_delay_days
        self.ledger_file: Path | None = Path(ledger_file) if ledger_file else None
        self.applications: dict[str, SubsidyApplication] = {}

        if self.ledger_file and self.ledger_file.exists():
            self.load_ledger(self.ledger_file)

    def register_application(
        self,
        consumer_id: str,
        plant_id: str,
        category: Category,
        capacity_kwp: Decimal,
        commissioning_date: date,
        application_date: date | None = None,
        application_id: str | None = None,
        remarks: str = "",
    ) -> SubsidyApplication:
        """Register a rooftop solar subsidy application and evaluate initial eligibility.
        
        Prevents duplicate application registrations for the same consumer and plant.
        """
        app_date = application_date if application_date is not None else commissioning_date
        app_id = application_id if application_id is not None else f"SUB-{consumer_id}-{plant_id}"

        if self.has_application(consumer_id, plant_id) or app_id in self.applications:
            raise ValueError(f"Subsidy application already registered for consumer '{consumer_id}' (plant '{plant_id}')")

        base_amount, status_str = calculate_subsidy(
            category=category,
            capacity_kwp=capacity_kwp,
            commissioning_date=commissioning_date,
            scheme_year_start=self.scheme_year_start,
        )
        status = SubsidyStatus(status_str)

        inspection_deadline = (
            app_date + timedelta(days=self.inspection_window_days)
            if status == SubsidyStatus.PENDING_INSPECTION
            else None
        )

        app = SubsidyApplication(
            application_id=app_id,
            consumer_id=consumer_id,
            plant_id=plant_id,
            category=category,
            capacity_kwp=capacity_kwp,
            commissioning_date=commissioning_date,
            application_date=app_date,
            inspection_deadline=inspection_deadline,
            status=status,
            base_subsidy_amount=base_amount,
            approved_subsidy_amount=ZERO,
            inspection_date=None,
            disbursement_date=None,
            is_refiled=False,
            remarks=remarks,
        )

        self.applications[app.application_id] = app
        return app

    def refile_application(
        self,
        identifier: str,
        refile_date: date | None = None,
        remarks: str = "",
    ) -> SubsidyApplication:
        """Refile a lapsed or failed subsidy application with a 10% penalty reduction (BR-09)."""
        app = self._resolve_application(identifier)
        if app is None:
            raise ValueError(f"Subsidy application not found for identifier: {identifier}")

        if app.is_refiled:
            raise ValueError(f"Application {app.application_id} has already been refiled once. Multiple refilings are prohibited.")

        if app.status not in (SubsidyStatus.LAPSED, SubsidyStatus.INSPECTION_FAILED):
            raise ValueError(
                f"Cannot refile application {app.application_id} with status {app.status.value}. "
                f"Only LAPSED or INSPECTION_FAILED applications can be refiled."
            )

        r_date = refile_date or date.today()
        app.is_refiled = True
        app.status = SubsidyStatus.REFILED
        app.application_date = r_date
        # Apply 10% penalty reduction to base subsidy amount (BR-09)
        from .engines import money
        app.base_subsidy_amount = money(app.base_subsidy_amount * Decimal("0.90"))
        app.approved_subsidy_amount = ZERO
        app.inspection_deadline = r_date + timedelta(days=self.inspection_window_days)
        app.inspection_date = None
        app.disbursement_date = None
        if remarks:
            app.remarks = remarks
        else:
            app.remarks = f"Refiled on {r_date.isoformat()} with 10% penalty reduction"
        return app

    def record_inspection(
        self,
        identifier: str,
        inspection_date: date,
        passed: bool,
        is_refiled: bool = False,
        remarks: str = "",
    ) -> SubsidyApplication:
        """Record the site inspection outcome for a subsidy application."""
        app = self._resolve_application(identifier)
        if app is None:
            raise ValueError(f"Subsidy application not found for identifier: {identifier}")

        if app.status in (SubsidyStatus.NOT_ELIGIBLE, SubsidyStatus.PREVIOUS_YEAR_SCHEME_APPLIES):
            raise ValueError(f"Cannot inspect application {app.application_id} with status {app.status.value}")

        effective_refiled = is_refiled or app.is_refiled
        # If application was already discounted via refile_application, pass is_refiled=False to inspect_subsidy to avoid double penalty
        if app.status == SubsidyStatus.REFILED:
            base_for_inspect = app.base_subsidy_amount
            inspect_refiled_flag = False
            # For refiled applications, inspection deadline is measured from the refiling date
            ref_date = app.application_date
        else:
            base_for_inspect = app.base_subsidy_amount
            inspect_refiled_flag = effective_refiled
            ref_date = app.commissioning_date

        result = inspect_subsidy(
            commissioning_date=ref_date,
            inspection_date=inspection_date,
            passed=passed,
            base_amount=base_for_inspect,
            is_refiled=inspect_refiled_flag,
        )

        app.status = SubsidyStatus(result["status"])
        app.approved_subsidy_amount = result["amount"]
        app.inspection_date = inspection_date
        app.disbursement_date = result["disbursement_date"]
        app.is_refiled = effective_refiled
        if remarks:
            app.remarks = remarks

        return app

    def check_deadlines(self, as_of_date: date) -> list[SubsidyApplication]:
        """Mark pending or refiled applications as LAPSED if their 90-day inspection deadline has expired."""
        lapsed: list[SubsidyApplication] = []
        for app in self.applications.values():
            if app.status in (SubsidyStatus.PENDING_INSPECTION, SubsidyStatus.REFILED) and app.inspection_deadline:
                if as_of_date > app.inspection_deadline:
                    app.status = SubsidyStatus.LAPSED
                    app.approved_subsidy_amount = ZERO
                    if not app.remarks:
                        app.remarks = f"Inspection deadline expired on {app.inspection_deadline.isoformat()}"
                    lapsed.append(app)
        return lapsed

    def process_disbursements(self, as_of_date: date) -> list[SubsidyApplication]:
        """Disburse pending subsidies whose 30-day post-inspection waiting period has elapsed."""
        disbursed: list[SubsidyApplication] = []
        for app in self.applications.values():
            if app.status == SubsidyStatus.PASSED_WAITING_DISBURSEMENT and app.disbursement_date:
                if as_of_date >= app.disbursement_date:
                    app.status = SubsidyStatus.DISBURSED
                    disbursed.append(app)
        return disbursed

    def has_application(self, consumer_id: str, plant_id: str | None = None) -> bool:
        """Check if an application already exists for the given consumer and plant."""
        for app in self.applications.values():
            if app.consumer_id == consumer_id:
                if plant_id is None or app.plant_id == plant_id:
                    return True
        return False

    def get_application(self, application_id: str) -> SubsidyApplication | None:
        """Retrieve application by application ID."""
        return self.applications.get(application_id)

    def get_by_consumer(self, consumer_id: str) -> list[SubsidyApplication]:
        """Retrieve all applications registered for a consumer."""
        return [app for app in self.applications.values() if app.consumer_id == consumer_id]

    def get_all_applications(self) -> list[SubsidyApplication]:
        """Retrieve all applications ordered by application ID."""
        return [self.applications[k] for k in sorted(self.applications.keys())]

    def save_ledger(self, filepath: Path | str | None = None) -> None:
        """Save active subsidy ledger to disk."""
        target = Path(filepath) if filepath is not None else self.ledger_file
        if target is None:
            raise ValueError("No ledger file specified for saving.")
        save_subsidy_ledger(target, self.get_all_applications())
        self.ledger_file = target

    def load_ledger(self, filepath: Path | str) -> None:
        """Load subsidy ledger from disk."""
        apps = load_subsidy_ledger(filepath)
        self.applications = {app.application_id: app for app in apps}
        self.ledger_file = Path(filepath)

    def export_report_csv(self, filepath: Path | str) -> None:
        """Export all subsidy records to a standard CSV report."""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        apps = self.get_all_applications()

        headers = [
            "application_id",
            "consumer_id",
            "plant_id",
            "category",
            "capacity_kwp",
            "commissioning_date",
            "application_date",
            "inspection_deadline",
            "status",
            "base_subsidy_amount",
            "approved_subsidy_amount",
            "inspection_date",
            "disbursement_date",
            "is_refiled",
            "remarks",
        ]

        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            for app in apps:
                writer.writerow({
                    "application_id": app.application_id,
                    "consumer_id": app.consumer_id,
                    "plant_id": app.plant_id,
                    "category": app.category.value,
                    "capacity_kwp": f"{app.capacity_kwp:.2f}",
                    "commissioning_date": app.commissioning_date.isoformat(),
                    "application_date": app.application_date.isoformat(),
                    "inspection_deadline": app.inspection_deadline.isoformat() if app.inspection_deadline else "",
                    "status": app.status.value,
                    "base_subsidy_amount": f"{app.base_subsidy_amount:.2f}",
                    "approved_subsidy_amount": f"{app.approved_subsidy_amount:.2f}",
                    "inspection_date": app.inspection_date.isoformat() if app.inspection_date else "",
                    "disbursement_date": app.disbursement_date.isoformat() if app.disbursement_date else "",
                    "is_refiled": app.is_refiled,
                    "remarks": app.remarks,
                })

    def load_inspections_csv(self, filepath: Path | str) -> list[SubsidyApplication]:
        """Load and apply inspection records from an external CSV file."""
        path = Path(filepath)
        if not path.is_file():
            raise FileNotFoundError(f"Inspections file not found: {path}")

        updated: list[SubsidyApplication] = []
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                identifier = row.get("application_id") or row.get("consumer_id")
                if not identifier:
                    continue
                inspection_date = date.fromisoformat(row["inspection_date"])
                passed_raw = row.get("passed", "true").strip().lower()
                passed = passed_raw in ("true", "1", "yes", "pass", "passed")
                is_refiled_raw = row.get("is_refiled", "false").strip().lower()
                is_refiled = is_refiled_raw in ("true", "1", "yes")
                remarks = row.get("remarks", "")

                app = self.record_inspection(
                    identifier=identifier,
                    inspection_date=inspection_date,
                    passed=passed,
                    is_refiled=is_refiled,
                    remarks=remarks,
                )
                updated.append(app)
        return updated

    def _resolve_application(self, identifier: str) -> SubsidyApplication | None:
        """Find an application by its application_id, or alternatively by consumer_id."""
        if identifier in self.applications:
            return self.applications[identifier]
        matching = [app for app in self.applications.values() if app.consumer_id == identifier]
        if len(matching) == 1:
            return matching[0]
        if len(matching) > 1:
            raise ValueError(f"Multiple applications found for consumer_id '{identifier}', specify application_id")
        return None
