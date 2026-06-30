"""CSV storage with append-only writes, timestamping, and deduplication."""

import csv
import hashlib
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

META_FIELDS = ["scraped_at", "record_hash"]


class StorageError(Exception):
    """Raised for storage-level problems (I/O failures, schema mismatch)."""
    pass


def _record_hash(record: dict, key_fields) -> str:
    """Compute a stable hash of a record's key fields for deduplication."""
    key_str = "|".join(str(record.get(f, "")).strip().lower() for f in key_fields)
    return hashlib.sha256(key_str.encode("utf-8")).hexdigest()[:16]


class CSVStorage:
    """Handles append-only persistence of scraped records to a CSV file."""

    def append_records(self, records: list, filepath: str, key_fields=None) -> int:
        """Append new records to a CSV file, skipping exact duplicates.

        Args:
            records: list of dicts to write (all dicts should share the same keys)
            filepath: destination CSV path; created with a header if new
            key_fields: fields used to compute the dedup hash. Defaults to all
                fields present in the first record.

        Returns:
            The number of new (non-duplicate) records actually written.

        Raises:
            StorageError: on I/O failure.
        """
        if not records:
            return 0

        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)

        data_fields = list(records[0].keys())
        if key_fields is None:
            key_fields = data_fields
        fieldnames = data_fields + META_FIELDS

        existing_hashes = set()
        file_exists = path.exists()

        if file_exists:
            try:
                with open(path, "r", newline="", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        h = row.get("record_hash")
                        if h:
                            existing_hashes.add(h)
            except OSError as e:
                raise StorageError(f"Could not read existing file {path}: {e}")

        scraped_at = datetime.now().isoformat(timespec="seconds")
        new_rows = []
        for record in records:
            h = _record_hash(record, key_fields)
            if h in existing_hashes:
                continue
            existing_hashes.add(h)
            row = dict(record)
            row["scraped_at"] = scraped_at
            row["record_hash"] = h
            new_rows.append(row)

        if not new_rows:
            logger.info("No new records to write to %s (all duplicates)", path)
            return 0

        try:
            with open(path, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                if not file_exists:
                    writer.writeheader()
                for row in new_rows:
                    writer.writerow(row)
        except OSError as e:
            raise StorageError(f"Could not write to file {path}: {e}")

        logger.info("Wrote %d new record(s) to %s (%d duplicates skipped)",
                    len(new_rows), path, len(records) - len(new_rows))
        return len(new_rows)
