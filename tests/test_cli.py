from cortex.cli import build_parser


def test_migrate_command_applies_database_migrations(monkeypatch, capsys) -> None:
    import cortex.cli

    calls = []

    class FakeDatabase:
        def __init__(self, dsn: str) -> None:
            assert dsn == "postgresql://test"

        def migrate(self) -> None:
            calls.append("migrated")

    class FakeSettings:
        database_dsn = "postgresql://test"

    monkeypatch.setattr(cortex.cli, "PostgresDatabase", FakeDatabase)
    monkeypatch.setattr(cortex.cli, "get_settings", lambda: FakeSettings())

    assert cortex.cli.main(["migrate"]) == 0
    assert calls == ["migrated"]
    assert capsys.readouterr().out == "Database migrations applied\n"


def test_record_requires_consent_before_starting(monkeypatch, capsys) -> None:
    import cortex.capture.recording
    import cortex.privacy.consent
    from cortex.cli import main

    class FakeConsentStore:
        def __init__(self, _path) -> None:
            pass

        def is_granted(self) -> bool:
            return False

    class FakeRecorderProcess:
        def __init__(self, _path) -> None:
            pass

        def start(self) -> int:
            raise AssertionError("recorder must not start without consent")

    monkeypatch.setattr(cortex.privacy.consent, "ConsentStore", FakeConsentStore)
    monkeypatch.setattr(
        cortex.capture.recording, "RecorderProcess", FakeRecorderProcess
    )

    assert main(["record"]) == 1
    assert "consent is not granted" in capsys.readouterr().out


def test_cli_exposes_all_checkpoint_commands() -> None:
    parser = build_parser()

    for command in (
        "doctor",
        "migrate",
        "seed",
        "record",
        "consent",
        "today",
        "day",
        "apps",
        "patterns",
        "context",
        "search",
    ):
        args = parser.parse_args(
            [command, "test"]
            if command == "search"
            else [command, "2026-12-04"]
            if command == "day"
            else [command]
        )
        assert args.command == command
