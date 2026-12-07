import json
import re
from pathlib import Path
from threading import Lock
from typing import Protocol


class BlocklistDatabase(Protocol):
    def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
        """Execute a blocklist write."""

    def rows(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[object, ...]]:
        """Read enabled blocklist entries."""


class Blocklist:
    """Database-backed blocklist with compiled patterns cached until names change."""

    def __init__(self, database: BlocklistDatabase) -> None:
        self.database = database
        self._names: tuple[str, ...] = ()
        self._patterns: tuple[re.Pattern[str], ...] = ()
        self._lock = Lock()

    def refresh(self) -> tuple[re.Pattern[str], ...]:
        with self._lock:
            rows = self.database.rows(
                """
                SELECT pattern
                FROM exclusions
                WHERE kind = 'blocklist' AND enabled IS TRUE
                ORDER BY lower(pattern), pattern
                """
            )
            names = tuple(
                sorted(
                    {
                        str(row[0]).strip().casefold()
                        for row in rows
                        if str(row[0]).strip()
                    }
                )
            )
            if names != self._names:
                self._names = names
                self._patterns = tuple(
                    re.compile(
                        rf"(?<!\w){re.escape(name)}(?!\w)",
                        re.IGNORECASE,
                    )
                    for name in names
                )
            return self._patterns

    def names(self) -> tuple[str, ...]:
        self.refresh()
        with self._lock:
            return self._names

    def add(self, name: str) -> str:
        normalized = name.strip().casefold()
        if not normalized:
            raise ValueError("blocklist name cannot be empty")
        self.database.execute(
            """
            INSERT INTO exclusions (kind, pattern, enabled)
            VALUES ('blocklist', %s, TRUE)
            ON CONFLICT (kind, pattern) DO UPDATE SET enabled = TRUE
            RETURNING id
            """,
            (normalized,),
        )
        self.refresh()
        return normalized

    def remove(self, name: str) -> bool:
        normalized = name.strip().casefold()
        if not normalized:
            raise ValueError("blocklist name cannot be empty")
        removed = self.database.execute(
            """
            DELETE FROM exclusions
            WHERE kind = 'blocklist' AND lower(pattern) = %s
            RETURNING id
            """,
            (normalized,),
        )
        self.refresh()
        return removed is not None

    def import_json(self, path: Path) -> int:
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise TypeError("legacy blocklist JSON must be an object")
        values = document.get("blocked_names", [])
        if not isinstance(values, list):
            raise TypeError("legacy blocklist blocked_names must be a list")
        names = {
            str(value).strip().casefold()
            for value in values
            if str(value).strip()
        }
        for name in sorted(names):
            self.add(name)
        self.refresh()
        return len(names)
