import json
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


class FakeBlocklistDatabase:
    def __init__(self) -> None:
        self.names: set[str] = set()

    def rows(self, _query: str, _params: tuple[object, ...] = ()):
        return [(name,) for name in sorted(self.names)]

    def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
        name = str(params[0])
        if query.lstrip().startswith("INSERT"):
            self.names.add(name)
            return 1
        if query.lstrip().startswith("DELETE") and name in self.names:
            self.names.remove(name)
            return 1
        return None


def test_consent_is_explicit(tmp_path: Path) -> None:
    store = ConsentStore(tmp_path / "consent.json")
    assert store.is_granted() is False
    store.grant()
    assert store.is_granted() is True


def test_blocklist_is_database_backed_and_editable() -> None:
    database = FakeBlocklistDatabase()
    blocklist = Blocklist(database)

    assert blocklist.add("Acme Internal") == "acme internal"
    assert blocklist.names() == ("acme internal",)
    assert blocklist.remove("ACME INTERNAL") is True
    assert blocklist.names() == ()


def test_blocklist_imports_legacy_json_as_idempotent_seed(tmp_path: Path) -> None:
    path = tmp_path / "legacy.json"
    path.write_text(
        json.dumps({"blocked_names": ["Acme Internal", "Contoso"]}),
        encoding="utf-8",
    )
    blocklist = Blocklist(FakeBlocklistDatabase())

    assert blocklist.import_json(path) == 2
    assert blocklist.import_json(path) == 2
    assert blocklist.names() == ("acme internal", "contoso")


def test_blocklist_cache_recompiles_only_after_database_changes() -> None:
    database = FakeBlocklistDatabase()
    blocklist = Blocklist(database)

    assert blocklist.refresh() == ()
    database.names.add("acme labs")
    updated = blocklist.refresh()

    assert updated[0].search("Acme Labs launch")
    assert blocklist.refresh()[0] is updated[0]


def test_redaction_log_contains_only_rule_and_count(tmp_path: Path) -> None:
    secret = "person@example.test"
    sink = RecordingSink()
    logger = RedactionLogger(sink)
    logger.log_counts({"email": 1})

    assert sink.calls[0][1] == ("email", 1)
    assert secret not in sink.calls[0][1][0]
