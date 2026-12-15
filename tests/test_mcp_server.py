from datetime import UTC, date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import cortex.mcp_server
from cortex.mcp_server import main, mcp


def test_get_context_is_scoped_to_configured_user_and_readonly_database(
    monkeypatch,
) -> None:
    timestamp = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
    calls = []

    class FakeDatabase:
        def __init__(self, dsn: str) -> None:
            assert dsn == "readonly-dsn"

        def rows(self, query: str, params=()):
            assert query == "SELECT id FROM users WHERE id = %s"
            assert params == ("aryan",)
            return [("aryan",)]

    def fake_recent_episodes(database, user_id, hours, limit):
        calls.append((user_id, hours, limit))
        return [
            {
                "id": "7",
                "time": timestamp,
                "app": "Visual Studio Code",
                "action_summary": "Reviewed a pull request",
            }
        ]

    monkeypatch.setattr(
        cortex.mcp_server,
        "get_settings",
        lambda: SimpleNamespace(
            mcp_user_id="aryan",
            database_readonly_dsn="readonly-dsn",
        ),
    )
    monkeypatch.setattr(cortex.mcp_server, "PostgresDatabase", FakeDatabase)
    monkeypatch.setattr(
        cortex.mcp_server,
        "recent_user_episodes",
        fake_recent_episodes,
    )

    result = cortex.mcp_server.get_context(hours=1.5)

    assert calls == [("aryan", 1.5, 26)]
    assert result == {
        "hours": 1.5,
        "episodes": [
            {
                "id": "7",
                "time": timestamp.isoformat(),
                "app": "Visual Studio Code",
                "action_summary": "Reviewed a pull request",
            }
        ],
        "has_more": False,
    }


def test_get_context_fails_closed_without_configured_profile(monkeypatch) -> None:
    monkeypatch.setattr(
        cortex.mcp_server,
        "get_settings",
        lambda: SimpleNamespace(mcp_user_id=None),
    )

    with pytest.raises(RuntimeError, match="CORTEX_MCP_USER_ID"):
        cortex.mcp_server.get_context()


def test_get_activity_normalizes_timezone_limits_results_and_scopes_user(
    monkeypatch,
) -> None:
    local_timezone = timezone(timedelta(hours=5, minutes=30))
    start_time = datetime(2026, 12, 4, 14, 30, tzinfo=local_timezone)
    end_time = datetime(2026, 12, 4, 15, 30, tzinfo=local_timezone)
    timestamp = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
    calls = []

    def fake_window_query(
        database,
        user_id,
        start,
        end,
        app_filter,
        limit,
    ):
        calls.append((user_id, start, end, app_filter, limit))
        return [
            {"id": "7", "time": timestamp, "action_summary": "First"},
            {"id": "6", "time": timestamp, "action_summary": "Second"},
        ]

    monkeypatch.setattr(
        cortex.mcp_server,
        "_scoped_readonly_database",
        lambda: (object(), "aryan"),
    )
    monkeypatch.setattr(
        cortex.mcp_server,
        "user_episodes_in_window",
        fake_window_query,
    )

    result = cortex.mcp_server.get_activity(
        start_time,
        end_time,
        " Visual Studio ",
        1,
    )

    assert calls == [
        (
            "aryan",
            datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
            datetime(2026, 12, 4, 10, 0, tzinfo=UTC),
            "Visual Studio",
            2,
        )
    ]
    assert result["app_filter"] == "Visual Studio"
    assert result["has_more"] is True
    assert result["episodes"] == [
        {
            "id": "7",
            "time": timestamp.isoformat(),
            "action_summary": "First",
        }
    ]


def test_get_activity_rejects_naive_and_oversized_windows(monkeypatch) -> None:
    monkeypatch.setattr(
        cortex.mcp_server,
        "_scoped_readonly_database",
        lambda: pytest.fail("invalid windows must fail before database access"),
    )

    with pytest.raises(ValueError, match="timezone offset"):
        cortex.mcp_server.get_activity(
            datetime(2026, 12, 4, 9, 0),
            datetime(2026, 12, 4, 10, 0, tzinfo=UTC),
        )

    with pytest.raises(ValueError, match="cannot exceed seven days"):
        cortex.mcp_server.get_activity(
            datetime(2026, 12, 1, tzinfo=UTC),
            datetime(2026, 12, 9, tzinfo=UTC),
        )


def test_get_day_summary_uses_configured_profile(monkeypatch) -> None:
    calls = []
    summary = {
        "day": "2026-12-04",
        "timezone": "UTC",
        "episode_count": 0,
        "active_time_seconds": 0,
        "redactions_applied": 0,
        "activities": [],
        "has_more_activities": False,
    }

    def fake_day_summary(database, user_id, selected_day):
        calls.append((user_id, selected_day))
        return summary

    monkeypatch.setattr(
        cortex.mcp_server,
        "_scoped_readonly_database",
        lambda: (object(), "aryan"),
    )
    monkeypatch.setattr(cortex.mcp_server, "user_day_summary", fake_day_summary)

    assert cortex.mcp_server.get_day_summary(date(2026, 12, 4)) == summary
    assert calls == [("aryan", date(2026, 12, 4))]


def test_get_patterns_uses_configured_profile_and_limits_results(monkeypatch) -> None:
    calls = []

    def fake_patterns(database, user_id, days, limit):
        calls.append((user_id, days, limit))
        return [
            {"app": "Visual Studio Code", "episode_count": 4},
            {"app": "Google Chrome", "episode_count": 2},
        ]

    monkeypatch.setattr(
        cortex.mcp_server,
        "_scoped_readonly_database",
        lambda: (object(), "aryan"),
    )
    monkeypatch.setattr(cortex.mcp_server, "user_usage_patterns", fake_patterns)

    result = cortex.mcp_server.get_patterns(days=30, limit=1)

    assert calls == [("aryan", 30, 2)]
    assert result == {
        "lookback_days": 30,
        "timezone": "UTC",
        "patterns": [{"app": "Visual Studio Code", "episode_count": 4}],
        "has_more": True,
    }


def test_mcp_server_uses_stdio_transport(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(
        mcp,
        "run",
        lambda *, transport: calls.append(transport),
    )

    main()

    assert calls == ["stdio"]
