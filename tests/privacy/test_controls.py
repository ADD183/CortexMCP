from pathlib import Path

from cortex.privacy.blocklist import Blocklist
from cortex.privacy.consent import ConsentStore
from cortex.privacy.redaction_log import RedactionLogger


class RecordingSink:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
        self.calls.append((query, params))
        return None


def test_consent_is_explicit(tmp_path: Path) -> None:
    store = ConsentStore(tmp_path / "consent.json")
    assert store.is_granted() is False
    store.grant()
    assert store.is_granted() is True


def test_blocklist_is_editable(tmp_path: Path) -> None:
    blocklist = Blocklist(tmp_path / "blocklist.json")
    blocklist.save({"Acme Internal"})
    assert blocklist.matches("Chrome.exe", "Acme Internal project") is True
    assert blocklist.matches("Chrome.exe", "Public docs") is False


def test_redaction_log_contains_only_rule_and_count(tmp_path: Path) -> None:
    secret = "person@example.test"
    sink = RecordingSink()
    logger = RedactionLogger(sink)
    logger.log_counts({"email": 1})

    assert sink.calls[0][1] == ("email", 1)
    assert secret not in sink.calls[0][1][0]
