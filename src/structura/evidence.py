"""Traceable evidence records for engineering tasks."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any


VALID_STATUSES = {
    "unverified",
    "passed",
    "failed",
    "review_required",
}


@dataclass
class EvidenceRecord:
    """A claim or input extracted from a traceable project source."""

    evidence_id: str
    source_file: str
    location: str
    claim: str
    value: Any = None
    unit: str | None = None
    calculation_method: str | None = None
    verification_status: str = "unverified"
    metadata: dict[str, Any] = field(default_factory=dict)


class EvidenceLedger:
    """Stores, validates, retrieves, and exports engineering evidence."""

    def __init__(self) -> None:
        self.records: dict[str, EvidenceRecord] = {}

    def add(self, record: EvidenceRecord) -> None:
        """Add a record, rejecting invalid or duplicate identifiers."""
        if not isinstance(record, EvidenceRecord):
            raise TypeError("record must be an EvidenceRecord.")

        if not isinstance(record.evidence_id, str) or not record.evidence_id.strip():
            raise ValueError("Evidence ID cannot be empty.")

        if not isinstance(record.source_file, str) or not record.source_file.strip():
            raise ValueError("Source file cannot be empty.")

        evidence_id = record.evidence_id.strip()

        if evidence_id in self.records:
            raise ValueError(f"Duplicate evidence ID: {evidence_id}")

        self.records[evidence_id] = record

    def get(self, evidence_id: str) -> EvidenceRecord:
        """Retrieve one record by its evidence ID."""
        return self.records[evidence_id]

    def validate(self) -> list[str]:
        """Return validation errors without modifying any records."""
        errors: list[str] = []

        for key, record in self.records.items():
            if key != record.evidence_id:
                errors.append(f"{key}: evidence ID mismatch")

            if not isinstance(record.claim, str) or not record.claim.strip():
                errors.append(f"{key}: missing claim")

            if not isinstance(record.location, str) or not record.location.strip():
                errors.append(f"{key}: missing source location")

            if (
                record.unit is not None
                and (not isinstance(record.unit, str) or not record.unit.strip())
            ):
                errors.append(f"{key}: unit must be non-empty text or None")

            if record.verification_status not in VALID_STATUSES:
                errors.append(
                    f"{key}: invalid verification status "
                    f"{record.verification_status!r}"
                )

            if not isinstance(record.metadata, dict):
                errors.append(f"{key}: metadata must be a dictionary")

            try:
                json.dumps(asdict(record), allow_nan=False)
            except (TypeError, ValueError):
                errors.append(f"{key}: record contains non-JSON-serializable data")

        return errors

    def export(self, path: str | Path) -> None:
        """Export all records as UTF-8 JSON after validating the ledger."""
        errors = self.validate()
        if errors:
            raise ValueError(
                "Cannot export an invalid evidence ledger: " + "; ".join(errors)
            )

        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)

        payload = [
            asdict(record)
            for record in self.records.values()
        ]

        temporary = destination.with_name(destination.name + ".tmp")
        temporary.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False),
            encoding="utf-8",
        )
        temporary.replace(destination)

    def __len__(self) -> int:
        return len(self.records)

    def __iter__(self):
        return iter(self.records.values())
