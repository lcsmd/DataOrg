"""Schema management for OpenQM files.
Stores a JSON file on disk describing each QM file (table), its fields, and usage stats.

Schema structure example::

    {
        "DOCUMENTS": {
            "fields": {
                "title": {"type": "string", "importance": 0.6},
                "path": {"type": "string", "importance": 0.4}
            },
            "next_id": 42,
            "usage": 13,
            "importance": 0.7
        },
        ...
    }

Importance values are floats 0-1 and may be updated over time based on usage.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from threading import RLock
from typing import Dict, Any

SCHEMA_PATH = Path(__file__).with_suffix("").parent / "schema.json"
logger = logging.getLogger("qm_schema")
_lock = RLock()

_default_field_meta = {"type": "string", "importance": 0.5}


class SchemaManager:
    """Loads and manages the schema.json lazily."""

    def __init__(self, path: Path = SCHEMA_PATH):
        self.path = path
        self._schema: Dict[str, Any] | None = None

    # ---------- internal helpers ----------
    def _load(self):
        if self._schema is not None:
            return
        with _lock:
            if self._schema is None:
                if self.path.exists():
                    try:
                        self._schema = json.loads(self.path.read_text())
                    except Exception as e:  # noqa
                        logger.error("Failed to read schema file: %s", e)
                        self._schema = {}
                else:
                    self._schema = {}

    def _save(self):
        with _lock:
            self.path.write_text(json.dumps(self._schema, indent=2))

    # ---------- public API ----------
    def ensure_file(self, file_name: str, fields: Dict[str, Dict[str, Any]] | None = None):
        """Ensure an entry exists for *file_name* and optionally seed with *fields*."""
        self._load()
        file_name = file_name.upper()
        if file_name not in self._schema:
            self._schema[file_name] = {
                "fields": {},
                "next_id": 1,
                "usage": 0,
                "importance": 0.5,
            }
        if fields:
            for fld, meta in fields.items():
                self.add_field(file_name, fld, meta, save=False)
        self._save()

    def add_field(self, file_name: str, field_name: str, meta: Dict[str, Any] | None = None, *, save: bool = True):
        """Add a field definition if missing."""
        self._load()
        file_name = file_name.upper()
        meta = {**_default_field_meta, **(meta or {})}
        self._schema.setdefault(file_name, {"fields": {}, "next_id": 1, "usage": 0, "importance": 0.5})
        if field_name not in self._schema[file_name]["fields"]:
            self._schema[file_name]["fields"][field_name] = meta
            if save:
                self._save()

    def next_id(self, file_name: str) -> int:
        """Return and increment the next_id counter for the file."""
        self._load()
        file_name = file_name.upper()
        self.ensure_file(file_name)
        nxt = self._schema[file_name]["next_id"]
        self._schema[file_name]["next_id"] = nxt + 1
        self._save()
        return nxt

    def increment_usage(self, file_name: str, weight: float = 1.0):
        """Update usage stats and importance score."""
        self._load()
        file_name = file_name.upper()
        self.ensure_file(file_name)
        entry = self._schema[file_name]
        entry["usage"] += 1
        # simple importance heuristic: exponential moving average
        alpha = 0.1 * weight
        entry["importance"] = (1 - alpha) * entry["importance"] + alpha * 1.0
        self._save()

    def get_schema(self) -> Dict[str, Any]:
        self._load()
        return self._schema

    def get_file_meta(self, file_name: str) -> Dict[str, Any] | None:
        self._load()
        return self._schema.get(file_name.upper())


# singleton instance for convenience
schema_manager = SchemaManager()
