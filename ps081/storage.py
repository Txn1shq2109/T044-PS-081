import json
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4
from .models import ZERO


def serialize_state(
    energy_banks: dict[str, Decimal],
    credit_balances: dict[str, Decimal],
    accepted_export_history: dict[str, list[Decimal]],
) -> dict:
    """Convert billing state dictionaries to a JSON-serializable dictionary.
    
    Decimal values are serialized as formatted strings to preserve exact financial precision.
    """
    all_consumers = set(energy_banks.keys()) | set(credit_balances.keys()) | set(accepted_export_history.keys())
    consumers_dict = {}
    for cid in sorted(all_consumers):
        consumers_dict[cid] = {
            "energy_bank_kwh": str(energy_banks.get(cid, ZERO)),
            "credit_balance": str(credit_balances.get(cid, ZERO)),
            "accepted_export_history": [str(x) for x in accepted_export_history.get(cid, [])],
        }
    return {
        "version": 1,
        "consumers": consumers_dict,
    }


def deserialize_state(
    data: dict,
) -> tuple[dict[str, Decimal], dict[str, Decimal], dict[str, list[Decimal]]]:
    """Parse a state dictionary into typed Decimal billing state dictionaries.
    
    Supports both per-consumer structure and flat dictionary structures for compatibility.
    """
    if not isinstance(data, dict):
        raise ValueError("Invalid state format: root must be a JSON object")

    energy_banks: dict[str, Decimal] = {}
    credit_balances: dict[str, Decimal] = {}
    accepted_export_history: dict[str, list[Decimal]] = {}

    # Format 1: Per-consumer dictionary under 'consumers'
    if "consumers" in data:
        consumers = data.get("consumers")
        if not isinstance(consumers, dict):
            raise ValueError("Invalid state format: 'consumers' must be a dictionary")
        for cid, cdata in consumers.items():
            if not isinstance(cdata, dict):
                raise ValueError(f"Invalid consumer record for '{cid}': must be a dictionary")
            try:
                bank_val = (
                    cdata.get("energy_bank_kwh")
                    or cdata.get("bank_balance_kwh")
                    or cdata.get("bank_kwh")
                    or "0.00"
                )
                energy_banks[cid] = Decimal(str(bank_val))

                credit_val = (
                    cdata.get("credit_balance")
                    or cdata.get("credit_note_balance")
                    or "0.00"
                )
                credit_balances[cid] = Decimal(str(credit_val))

                history_list = cdata.get("accepted_export_history", [])
                if not isinstance(history_list, list):
                    raise ValueError(f"accepted_export_history for '{cid}' must be a list")
                accepted_export_history[cid] = [Decimal(str(x)) for x in history_list]
            except (InvalidOperation, TypeError) as e:
                raise ValueError(f"Invalid numeric value in state data for consumer '{cid}': {e}") from e

    # Format 2: Direct top-level dictionaries
    else:
        for cid, val in data.get("energy_banks", {}).items():
            try:
                energy_banks[cid] = Decimal(str(val))
            except (InvalidOperation, TypeError) as e:
                raise ValueError(f"Invalid energy bank value for '{cid}': {e}") from e
        for cid, val in data.get("credit_balances", {}).items():
            try:
                credit_balances[cid] = Decimal(str(val))
            except (InvalidOperation, TypeError) as e:
                raise ValueError(f"Invalid credit balance value for '{cid}': {e}") from e
        for cid, history in data.get("accepted_export_history", {}).items():
            if not isinstance(history, list):
                raise ValueError(f"accepted_export_history for '{cid}' must be a list")
            try:
                accepted_export_history[cid] = [Decimal(str(x)) for x in history]
            except (InvalidOperation, TypeError) as e:
                raise ValueError(f"Invalid export history value for '{cid}': {e}") from e

    return energy_banks, credit_balances, accepted_export_history


def save_state(
    filepath: Path | str,
    energy_banks: dict[str, Decimal],
    credit_balances: dict[str, Decimal],
    accepted_export_history: dict[str, list[Decimal]],
) -> None:
    """Save billing state atomically to a JSON file on disk.
    
    Uses a temporary file and atomic replace to guarantee file integrity against partial writes.
    """
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f"{path.name}.tmp.{uuid4().hex[:8]}")
    payload = serialize_state(energy_banks, credit_balances, accepted_export_history)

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


def load_state(
    filepath: Path | str,
) -> tuple[dict[str, Decimal], dict[str, Decimal], dict[str, list[Decimal]]]:
    """Load billing state from a JSON file.
    
    Raises:
        FileNotFoundError: If the specified file does not exist.
        ValueError: If JSON syntax or schema is invalid.
    """
    path = Path(filepath)
    if not path.is_file():
        raise FileNotFoundError(f"State file not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"Corrupted or invalid JSON state file ({path}): {e}") from e

    return deserialize_state(data)
