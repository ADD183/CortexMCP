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
