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
        "mcp",
        "seed",
        "record",
        "consent",
        "blocklist",
        "today",
        "day",
        "apps",
        "patterns",
        "context",
        "compile",
        "search",
    ):
        args = parser.parse_args(
            [command, "test"]
            if command == "search"
            else [command, "2026-12-04"]
            if command == "day"
            else [command, "list"]
            if command == "blocklist"
            else [command]
        )
        assert args.command == command


def test_mcp_command_starts_stdio_server(monkeypatch) -> None:
    import cortex.mcp_server
    from cortex.cli import main

    calls = []
    monkeypatch.setattr(cortex.mcp_server, "main", lambda: calls.append("started"))

    assert main(["mcp"]) == 0
    assert calls == ["started"]


def test_blocklist_cli_exposes_add_remove_list_and_legacy_import() -> None:
    parser = build_parser()

    assert parser.parse_args(["blocklist", "add", "Acme Labs"]).name == "Acme Labs"
    assert parser.parse_args(["blocklist", "remove", "Acme Labs"]).name == "Acme Labs"
    assert parser.parse_args(["blocklist", "list"]).blocklist_command == "list"
    assert parser.parse_args(
        ["blocklist", "import-json", "legacy.json"]
    ).path.name == "legacy.json"


def test_search_supports_top_k_day_and_app_filters() -> None:
    parser = build_parser()

    args = parser.parse_args(
        [
            "search",
            "array problem",
            "--top-k",
            "3",
            "--day",
            "2026-12-04",
            "--app",
            "Visual Studio Code",
        ]
    )

    assert args.top_k == 3
    assert str(args.day) == "2026-12-04"
    assert args.app == "Visual Studio Code"


def test_search_warns_and_skips_vectors_from_a_different_model(
    monkeypatch,
    capsys,
) -> None:
    import cortex.cli
    import cortex.compile.embeddings

    class FakeDatabase:
        def __init__(self, _dsn: str) -> None:
            pass

        def rows(self, query: str, _params=()):
            if "DISTINCT embedding_model" in query:
                return [("old-model",)]
            return []

    class FakeSettings:
        database_readonly_dsn = "postgresql://test"
        embedding_model = "sentence-transformers/all-MiniLM-L6-v2"

    class UnexpectedEmbedder:
        def __init__(self, _model_name: str) -> None:
            raise AssertionError("there are no compatible vectors to query")

    monkeypatch.setattr(cortex.cli, "PostgresDatabase", FakeDatabase)
    monkeypatch.setattr(cortex.cli, "get_settings", lambda: FakeSettings())
    monkeypatch.setattr(
        cortex.compile.embeddings,
        "SentenceTransformerEmbedder",
        UnexpectedEmbedder,
    )

    assert cortex.cli.main(["search", "a query"]) == 0
    captured = capsys.readouterr()
    assert "No compatible episode embeddings found." in captured.out
    assert "skipping episode vectors from old-model" in captured.err


def test_search_returns_top_episode_with_filters(monkeypatch, capsys) -> None:
    from datetime import UTC, datetime

    import cortex.cli
    import cortex.compile.embeddings

    class FakeDatabase:
        def __init__(self, _dsn: str) -> None:
            self.search_params = ()

        def rows(self, query: str, params=()):
            if "DISTINCT embedding_model" in query:
                return [("sentence-transformers/all-MiniLM-L6-v2",)]
            self.search_params = params
            return [
                (
                    "Visual Studio Code",
                    datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
                    datetime(2026, 12, 4, 9, 5, tzinfo=UTC),
                    "Worked on an array algorithm",
                    "[1,0]",
                )
            ]

    database = FakeDatabase("postgresql://test")

    class FakeSettings:
        database_readonly_dsn = "postgresql://test"
        embedding_model = "sentence-transformers/all-MiniLM-L6-v2"

    class FakeEmbedder:
        def __init__(self, model_name: str) -> None:
            assert model_name == FakeSettings.embedding_model

        def embed(self, _query: str) -> list[float]:
            return [1.0, 0.0]

    monkeypatch.setattr(
        cortex.cli,
        "PostgresDatabase",
        lambda _dsn: database,
    )
    monkeypatch.setattr(cortex.cli, "get_settings", lambda: FakeSettings())
    monkeypatch.setattr(
        cortex.compile.embeddings,
        "SentenceTransformerEmbedder",
        FakeEmbedder,
    )

    assert (
        cortex.cli.main(
            [
                "search",
                "array problem",
                "--top-k",
                "1",
                "--day",
                "2026-12-04",
                "--app",
                "Visual Studio Code",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert "1.0000 | Visual Studio Code |" in captured.out
    assert "Worked on an array algorithm" in captured.out
    assert database.search_params[0] == FakeSettings.embedding_model
    assert database.search_params[1] == datetime(
        2026,
        12,
        4,
        tzinfo=UTC,
    )
    assert database.search_params[2] == datetime(
        2026,
        12,
        5,
        tzinfo=UTC,
    )
    assert database.search_params[-1] == "Visual Studio Code"
