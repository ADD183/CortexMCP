from collections.abc import Mapping
from typing import Protocol


class RedactionLogSink(Protocol):
    def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
        """Write one rule/count-only redaction record."""


class RedactionLogger:
    def __init__(self, sink: RedactionLogSink) -> None:
        self.sink = sink

    def log_counts(self, rule_counts: Mapping[str, int]) -> None:
        for rule_name, count in sorted(rule_counts.items()):
            if count > 0:
                self.sink.execute(
                    """
                    INSERT INTO redaction_log (rule_name, match_count)
                    VALUES (%s, %s)
                    """,
                    (rule_name, count),
                )
